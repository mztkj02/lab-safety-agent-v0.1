"""Persistence/queue glue for the default-pipeline AlertEscalationManager (PREFS-04).

The state machine itself stays in alert_escalation.py.  This runtime adds:
- a process-wide lock around ingest/tick/ack/resolve;
- atomic JSON persistence (``<alerts_dir>/escalation.json``) so state survives
  restarts and is shared across requests;
- an optional delivery callback for reminder/escalation messages (server uses
  the PREFS-01 webhook queue when the user enabled it; otherwise the reminder is
  still recorded in the in-app alert feed).
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

from alert_escalation import AlertEscalationManager, RecordingNotifier

RUNTIME_SCHEMA = "alert-escalation-runtime-v1"
STATE_FILENAME = "escalation.json"


class CallbackNotifier:
    """Notifier whose send() calls a callback; keeps sent/attempts for summary()."""

    def __init__(self, callback: Optional[Callable[[dict[str, Any]], bool]] = None):
        self.callback = callback
        self.sent: list[dict[str, Any]] = []
        self.attempts: list[dict[str, Any]] = []

    def send(self, message: dict[str, Any]) -> bool:
        self.attempts.append(copy.deepcopy(message))
        ok = True
        if self.callback is not None:
            try:
                ok = bool(self.callback(message))
            except Exception:  # noqa: BLE001
                ok = False
        if ok:
            self.sent.append(copy.deepcopy(message))
        return ok


class EscalationRuntime:
    """Thread-safe, JSON-persistent wrapper around AlertEscalationManager."""

    def __init__(
        self,
        base_dir: str | os.PathLike[str],
        *,
        first_reminder_s: float = 30.0,
        escalate_after_s: float = 120.0,
        max_reminders: int = 3,
        reminder_interval_s: Optional[float] = None,
        sender: Optional[Callable[[dict[str, Any]], bool]] = None,
        now_fn: Optional[Callable[[], float]] = None,
        max_send_attempts: int = 3,
    ):
        self.base_dir = Path(base_dir)
        self.state_path = self.base_dir / STATE_FILENAME
        self._lock = threading.RLock()
        notifier = CallbackNotifier(sender) if sender is not None else RecordingNotifier()
        self.manager = AlertEscalationManager(
            notifier,
            first_reminder_s=first_reminder_s,
            escalate_after_s=escalate_after_s,
            max_reminders=max_reminders,
            reminder_interval_s=reminder_interval_s,
            now_fn=now_fn,
            max_send_attempts=max_send_attempts,
        )
        self._load()

    # ---- persistence ------------------------------------------------------
    def _load(self) -> None:
        try:
            raw = self.state_path.read_text(encoding="utf-8")
            doc = json.loads(raw)
        except (OSError, json.JSONDecodeError, ValueError):
            return
        if not isinstance(doc, dict):
            return
        state = doc.get("manager") if isinstance(doc.get("manager"), dict) else doc
        self.manager.restore_state(state)

    def _save(self) -> None:
        try:
            self.base_dir.mkdir(parents=True, exist_ok=True)
            doc = {"schema": RUNTIME_SCHEMA, "saved_at": time.time(), "manager": self.manager.export_state()}
            fd, tmp_name = tempfile.mkstemp(prefix=".escalation.", suffix=".tmp", dir=str(self.base_dir))
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp_name, self.state_path)
            finally:
                try:
                    if os.path.exists(tmp_name):
                        os.remove(tmp_name)
                except OSError:
                    pass
        except OSError:
            # The escalation state is advisory; a failed disk write must not break analyze/API.
            return

    # ---- state machine operations ----------------------------------------
    def ingest_alert(self, alert: Mapping[str, Any], payload: Optional[Mapping[str, Any]] = None,
                     now_s: Optional[float] = None) -> dict[str, Any]:
        """Ingest a triggered mainpath alert (idempotent per source alert_id)."""
        if not alert.get("alert_triggered"):
            return {"ok": True, "skipped": "not_triggered", "events": []}
        alert_id = str(alert.get("alert_id") or "").strip()
        if not alert_id:
            return {"ok": False, "error": "missing_alert_id", "events": []}
        risk_types = [str(t) for t in (alert.get("risk_types") or []) if str(t).strip()]
        if not risk_types:
            risk_types = [str(alert.get("risk_type") or "aggregate")]
        frame = {
            "camera_id": str(alert.get("camera_id") or "unknown"),
            "track_id": alert_id,
            "candidate_results": [{"risk_type": t, "decision": "risk_candidate"} for t in risk_types],
            "alert_triggered_this_frame": True,
            "alert_candidate_after_debounce": True,
            "reasons": ["mainpath_alert_triggered"],
            "record_hash": alert.get("content_hash") or "",
            "source_alert_id": alert_id,
            "source_report_id": str((payload or {}).get("report_id") or alert.get("report_id") or ""),
            "wired_into_default_pipeline": True,
        }
        with self._lock:
            result = self.manager.ingest_frame(frame, now_s=now_s)
            if result.get("ok"):
                self._save()
            return result

    def tick(self, now_s: Optional[float] = None) -> dict[str, Any]:
        with self._lock:
            result = self.manager.tick(now_s=now_s)
            self._save()
            return result

    def acknowledge(self, alert_id: str, by: str, note: str = "",
                    now_s: Optional[float] = None) -> dict[str, Any]:
        with self._lock:
            result = self.manager.acknowledge(alert_id, by, note, now_s=now_s)
            if result.get("ok"):
                self._save()
            return result

    def resolve(self, alert_id: str, by: str, note: str = "",
                now_s: Optional[float] = None) -> dict[str, Any]:
        with self._lock:
            result = self.manager.resolve(alert_id, by, note, now_s=now_s)
            if result.get("ok"):
                self._save()
            return result

    # ---- views ------------------------------------------------------------
    def snapshot(self, now_s: Optional[float] = None) -> dict[str, Any]:
        """Tick first (so viewing advances timers) then return the persistent state."""
        with self._lock:
            tick_res = self.manager.tick(now_s=now_s)
            self._save()
            alerts = self.manager.alerts
            summary = self.manager.summary()
            summary["notifications_sent"] = sum(
                1 for entry in self.manager.audit if entry.get("kind") == "notification_sent"
            )
            return {
                "schema": RUNTIME_SCHEMA,
                "count": len(alerts),
                "alerts": alerts,
                "summary": summary,
                "audit_ok": bool(self.manager.verify_audit().get("ok")),
                "last_tick": tick_res,
                "thresholds": {
                    "first_reminder_s": self.manager.first_reminder_s,
                    "reminder_interval_s": self.manager.reminder_interval_s,
                    "escalate_after_s": self.manager.escalate_after_s,
                    "max_reminders": self.manager.max_reminders,
                },
            }


__all__ = ["EscalationRuntime", "CallbackNotifier", "RUNTIME_SCHEMA", "STATE_FILENAME"]

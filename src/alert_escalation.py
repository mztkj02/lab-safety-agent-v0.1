"""Shadow alert delivery / on-call escalation state machine (prototype).

Mock-only: RecordingNotifier never touches network/WeChat. Manual ack/resolve only;
never auto-confirms a finding. Not wired into default pipeline. Thresholds are
configurable prototype defaults, not validated SLAs.
"""
from __future__ import annotations
import copy, hashlib, json, time
from typing import Any, Callable, Mapping, Protocol

SCHEMA = "alert-escalation-v1"
GENESIS = "0" * 64


def canonical_json(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


class Notifier(Protocol):
    def send(self, message: dict[str, Any]) -> bool: ...


class RecordingNotifier:
    """In-memory mock sender; never sends network/WeChat messages."""
    def __init__(self, fail_attempts: int = 0):
        self.sent: list[dict[str, Any]] = []
        self.attempts: list[dict[str, Any]] = []
        self.fail_attempts = int(fail_attempts)

    def send(self, message: dict[str, Any]) -> bool:
        self.attempts.append(copy.deepcopy(message))
        if len(self.attempts) <= self.fail_attempts:
            return False
        self.sent.append(copy.deepcopy(message))
        return True


class AlertEscalationManager:
    def __init__(self, notifier: Notifier | None = None, *, first_reminder_s: float = 30.0,
                 escalate_after_s: float = 120.0, max_reminders: int = 3,
                 reminder_interval_s: float | None = None, now_fn: Callable[[], float] | None = None,
                 max_send_attempts: int = 3):
        if not (0 <= first_reminder_s <= 3600 and 0 <= escalate_after_s <= 86400 and max_reminders >= 0):
            raise ValueError("invalid thresholds")
        self.notifier = notifier or RecordingNotifier()
        self.first_reminder_s = float(first_reminder_s)
        self.escalate_after_s = float(escalate_after_s)
        self.max_reminders = int(max_reminders)
        self.reminder_interval_s = float(reminder_interval_s if reminder_interval_s is not None else first_reminder_s)
        self.now_fn = now_fn or time.time
        self.max_send_attempts = max(1, int(max_send_attempts))
        # Alerts are kept by alert_id for their whole lifetime; a resolved alert
        # must stay readable after the same track raises a new one.
        self._alerts: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []
        self._seq = 0
        self._audit: list[dict[str, Any]] = []
        self._last_now: float | None = None
        self.clock_error: str | None = None

    # ---- helpers ----------------------------------------------------------
    def _now(self, now_s: float | None) -> float:
        t = float(self.now_fn()) if now_s is None else float(now_s)
        if t != t or t in (float("inf"), float("-inf")):
            raise ValueError("invalid time")
        return t

    def _audit_append(self, kind: str, now_s: float | None, data: dict[str, Any]) -> dict[str, Any]:
        prev = self._audit[-1]["record_hash"] if self._audit else GENESIS
        body = {"seq": len(self._audit), "kind": kind, "time": now_s, "data": copy.deepcopy(data)}
        rec = sha256_hex(canonical_json(body) + prev)
        entry = {**body, "prev_hash": prev, "record_hash": rec}
        self._audit.append(entry)
        return entry

    def verify_audit(self) -> dict[str, Any]:
        prev = GENESIS
        for i, e in enumerate(self._audit):
            body = {k: e[k] for k in ("seq", "kind", "time", "data")}
            calc = sha256_hex(canonical_json(body) + prev)
            if e.get("seq") != i or e.get("prev_hash") != prev or e.get("record_hash") != calc:
                return {"ok": False, "n": len(self._audit), "first_bad": i}
            prev = e["record_hash"]
        return {"ok": True, "n": len(self._audit), "head_hash": prev}

    def _notify(self, alert: dict[str, Any], kind: str, now_s: float, message_extra: dict[str, Any] | None = None) -> dict[str, Any]:
        msg = {"schema": SCHEMA + "-message", "kind": kind, "alert_id": alert["alert_id"],
               "camera_id": alert["camera_id"], "track_id": alert["track_id"], "risk_type": alert["risk_type"],
               "status": alert["status"], "created_at": alert["created_at"], "time": now_s,
               "reason": alert.get("reasons"), "source_record_hash": alert.get("source_record_hash"),
               "mock_only": True, "confirmed": False, "confirmed_findings": 0, "auto_confirm": False}
        if message_extra:
            msg.update(message_extra)
        attempts = 0
        ok = False
        while attempts < self.max_send_attempts:
            attempts += 1
            try:
                ok = bool(self.notifier.send(copy.deepcopy(msg)))
            except Exception:
                ok = False
            if ok:
                break
        entry = self._audit_append("notification_sent" if ok else "notification_failed", now_s,
                                  {"alert_id": alert["alert_id"], "kind": kind, "attempts": attempts})
        return {"ok": ok, "attempts": attempts, "kind": kind, "alert_id": alert["alert_id"], "audit_hash": entry["record_hash"]}

    # ---- ingestion --------------------------------------------------------
    def ingest_frame(self, frame_result: Any, now_s: float | None = None) -> dict[str, Any]:
        """Consume one orchestrator frame result. Never raises; ignores non-alert frames."""
        try:
            t = self._now(now_s)
            if self._last_now is not None and t < self._last_now:
                return {"ok": False, "error": "clock_regression_fail_closed", "events": []}
            self._last_now = t
            if not isinstance(frame_result, Mapping):
                return {"ok": False, "error": "invalid_frame_result", "events": []}
            if not (frame_result.get("alert_triggered_this_frame") or frame_result.get("alert_candidate_after_debounce")):
                return {"ok": True, "events": [], "created": False}
            cam = str(frame_result.get("camera_id", "unknown")); trk = str(frame_result.get("track_id", "unknown"))
            cands = frame_result.get("candidate_results") or frame_result.get("candidates") or []
            rts = []
            for c in cands if isinstance(cands, list) else []:
                if isinstance(c, Mapping) and c.get("risk_type") and (c.get("decision") or c.get("gate_decision")) == "risk_candidate":
                    rts.append(str(c["risk_type"]))
            if not rts:
                rts = ["aggregate"]
            risk_key = "+".join(sorted(set(rts)))
            key = f"{cam}::{trk}::{risk_key}"
            existing = next(
                (a for a in self._alerts.values()
                 if a.get("alert_key") == key and a["status"] != "resolved"),
                None,
            )
            if existing is not None:
                existing["last_seen_at"] = t
                existing["seen_count"] = existing.get("seen_count", 0) + 1
                self._audit_append("dedup_seen", t, {"alert_id": existing["alert_id"], "count": existing["seen_count"]})
                return {"ok": True, "events": [], "created": False, "alert_id": existing["alert_id"], "deduplicated": True}
            self._seq += 1
            aid = f"ALERT-{self._seq:04d}"
            alert = {"alert_id": aid, "alert_key": key, "camera_id": cam, "track_id": trk, "risk_type": risk_key,
                     "risk_types": sorted(set(rts)), "status": "pending_ack", "created_at": t, "last_seen_at": t,
                     "first_reminder_s": self.first_reminder_s, "escalate_after_s": self.escalate_after_s,
                     "max_reminders": self.max_reminders, "reminders": 0, "last_reminder_at": None,
                     "escalated_at": None, "acknowledged_at": None, "acknowledged_by": None,
                     "resolved_at": None, "resolved_by": None, "resolution_note": None,
                     "reasons": frame_result.get("reasons"), "source_record_hash": frame_result.get("record_hash"),
                     "ledger_index": frame_result.get("ledger_index"), "seen_count": 1,
                     "confirmed": False, "confirmed_findings": 0, "auto_confirm": False,
                     "shadow_only": True,
                     "wired_into_default_pipeline": bool(frame_result.get("wired_into_default_pipeline", False)),
                     "source_alert_id": frame_result.get("source_alert_id"),
                     "source_report_id": frame_result.get("source_report_id")}
            self._alerts[aid] = alert; self._order.append(aid)
            self._audit_append("alert_created", t, {"alert_id": aid, "key": key, "source_record_hash": alert["source_record_hash"]})
            return {"ok": True, "events": ["created"], "created": True, "alert_id": aid}
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "events": []}

    # ---- timers -----------------------------------------------------------
    def tick(self, now_s: float | None = None) -> dict[str, Any]:
        """Trigger reminders/escalation for unacknowledged alerts; fail closed on clock issues."""
        events: list[dict[str, Any]] = []
        try:
            t = self._now(now_s)
            if self._last_now is not None and t < self._last_now:
                self.clock_error = "clock_regression_fail_closed"
                return {"ok": False, "error": self.clock_error, "events": []}
            self._last_now = t
            for alert_id in self._order:
                a = self._alerts[alert_id]
                if a["status"] in ("acknowledged", "resolved"):
                    continue
                age = t - a["created_at"]
                # first reminder at first_reminder_s; escalation at escalate_after_s; repeats bounded by max_reminders
                if a["first_reminder_s"] <= age and a["reminders"] < a["max_reminders"]:
                    last = a["last_reminder_at"]
                    if last is None or (t - last) >= max(self.reminder_interval_s, 1e-9):
                        a["reminders"] += 1
                        a["last_reminder_at"] = t
                        if a["status"] == "pending_ack":
                            a["status"] = "reminded"
                        r = self._notify(a, "reminder", t, {"reminder_index": a["reminders"]})
                        events.append(r)
                if a["status"] not in ("acknowledged", "resolved") and a["escalated_at"] is None and age >= a["escalate_after_s"]:
                    r = self._notify(a, "escalation", t, {"age_s": round(age, 3)})
                    events.append(r)
                    # R2-EV-04：只有真正送达后才算“已升级”；失败保持 pending，下个 tick 继续重试。
                    if r.get("ok"):
                        a["status"] = "escalated"; a["escalated_at"] = t
                        self._audit_append("alert_escalated", t, {"alert_id": a["alert_id"], "age_s": round(age, 3)})
            return {"ok": True, "events": events, "checked": len(self._order)}
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "events": events}

    def acknowledge(self, alert_id: str, by: str, note: str = "", now_s: float | None = None) -> dict[str, Any]:
        return self._manual(alert_id, "acknowledged", by, note, now_s)

    def resolve(self, alert_id: str, by: str, note: str = "", now_s: float | None = None) -> dict[str, Any]:
        return self._manual(alert_id, "resolved", by, note, now_s)

    def _manual(self, alert_id: str, new_status: str, by: str, note: str, now_s: float | None) -> dict[str, Any]:
        try:
            t = self._now(now_s)
            if self._last_now is not None and t < self._last_now:
                return {"ok": False, "error": "clock_regression_fail_closed"}
            self._last_now = t
            a = self._alerts.get(alert_id)
            if a is None:
                return {"ok": False, "error": "unknown_alert_id"}
            if a["status"] == "resolved":
                return {"ok": False, "error": "already_resolved"}
            if new_status == "acknowledged":
                if a["status"] == "acknowledged":
                    return {"ok": False, "error": "already_acknowledged"}
                a["status"] = "acknowledged"; a["acknowledged_at"] = t; a["acknowledged_by"] = by
            else:
                if a["status"] != "acknowledged":
                    return {"ok": False, "error": "must_acknowledge_before_resolve"}
                a["status"] = "resolved"; a["resolved_at"] = t; a["resolved_by"] = by; a["resolution_note"] = note
            self._audit_append("manual_" + new_status, t, {"alert_id": alert_id, "by": by, "note": note})
            return {"ok": True, "alert_id": alert_id, "status": a["status"]}
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    # ---- views ------------------------------------------------------------
    def get_alert(self, alert_id: str) -> dict[str, Any] | None:
        a = self._alerts.get(alert_id)
        return copy.deepcopy(a) if a is not None else None

    @property
    def alerts(self) -> list[dict[str, Any]]:
        return [copy.deepcopy(self._alerts[alert_id]) for alert_id in self._order]

    @property
    def audit(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._audit)

    # ---- persistence hooks (used by the default-pipeline runtime) ----------
    def export_state(self) -> dict[str, Any]:
        """Serializable snapshot of every stateful field (for atomic JSON persistence)."""
        return {
            "schema": SCHEMA + "-state-v1",
            "alerts": copy.deepcopy(self._alerts),
            "order": list(self._order),
            "seq": int(self._seq),
            "audit": copy.deepcopy(self._audit),
            "last_now": self._last_now,
        }

    def restore_state(self, state: Mapping[str, Any]) -> bool:
        """Restore an export_state() snapshot; returns False on malformed input."""
        try:
            alerts = state.get("alerts")
            order = state.get("order")
            if not isinstance(alerts, Mapping) or not isinstance(order, list):
                return False
            clean: dict[str, dict[str, Any]] = {}
            for alert_id in order:
                alert = alerts.get(alert_id)
                if not isinstance(alert, Mapping) or alert.get("alert_id") != alert_id:
                    return False
                clean[str(alert_id)] = copy.deepcopy(dict(alert))
            # ignore orphan entries not listed in order (defensive)
            seq = state.get("seq")
            if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
                seq = 0
                for alert_id in clean:
                    try:
                        seq = max(seq, int(str(alert_id).rsplit("-", 1)[-1]))
                    except (TypeError, ValueError):
                        pass
            audit = state.get("audit")
            self._alerts = clean
            self._order = [str(x) for x in order]
            self._seq = seq
            self._audit = copy.deepcopy(audit) if isinstance(audit, list) else []
            last_now = state.get("last_now")
            self._last_now = float(last_now) if isinstance(last_now, (int, float)) else None
            return True
        except (TypeError, ValueError):
            return False

    def summary(self) -> dict[str, Any]:
        from collections import Counter
        st = Counter(a["status"] for a in self._alerts.values())
        return {"alerts": len(self._alerts), "status_counts": dict(st), "notifications_sent": len(getattr(self.notifier, "sent", [])),
                "confirmed_findings": 0, "auto_confirm": False, "shadow_only": True}

"""Persistent incident lifecycle across frames, cameras and process restarts.

An incident is keyed by ``zone + risk_type + source``.  ``source`` is the
evidence channel (for example ``detector``, ``vlm`` or ``sensor_fusion``), not
the camera id; cameras are retained separately in ``camera_ids``.

SQLite is the supported persistent backend.  Every mutation uses
``BEGIN IMMEDIATE`` and a partial unique index allows only one active incident
per key across processes.  If no usable backend is configured, the service
explicitly degrades to process-local memory through :meth:`health`.

Integration::

    incidents = IncidentService(root / "reports" / "incidents.sqlite3",
                                cooldown_seconds=60)
    analyzer = StreamingAnalyzer(..., event_sink=incidents.observe)
    update = incidents.observe(event_store_observation(store.get_event(id)))

EventStore remains the per-report audit ledger.  The incident stores the
latest ``event_id`` and every escalation/transition records its triggering
event id, so the two stores can be correlated without changing EventStore.
"""

from __future__ import annotations

import copy
import json
import math
import time
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional


INCIDENT_STATES = ("open", "acknowledged", "resolved", "cooldown")
_ACTIVE_STATES = ("open", "acknowledged")
_SEVERITY_RANK = {"uncertain": 0, "low": 1, "medium": 2, "high": 3}
_STATUS_RANK = {"uncertain": 0, "candidate": 1, "analyzed": 2, "confirmed": 3}
_NORMAL_TYPES = {"normal", "no_anomaly", "safe", "normal_scene", "正常", "无异常"}
_NORMAL_STATUSES = {"normal", "safe", "no_anomaly", "正常", "无异常"}
_RESOLVED_STATUSES = {"resolved", "clear", "reset", "已解除", "解除", "恢复正常"}


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _key_text(value: Any) -> str:
    return re.sub(r"\s+", " ", _text(value).casefold())


def _parse_time(value: Any) -> datetime:
    if isinstance(value, bool):
        raise ValueError("timestamp 不能是布尔值")
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise ValueError("timestamp 必须是有限 Unix 秒数")
        parsed = datetime.fromtimestamp(value, tz=timezone.utc)
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        parsed = datetime.fromisoformat(text)
    else:
        raise ValueError("timestamp 必须为带时区 ISO 8601、datetime 或 Unix 秒数")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp 必须带时区")
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _severity(value: Any) -> str:
    severity = _text(value).casefold()
    return severity if severity in _SEVERITY_RANK else "uncertain"


def _status(value: Any) -> str:
    status = _text(value).casefold()
    if status == "active":
        status = "candidate"
    return status if status in _STATUS_RANK else "uncertain"


def _required_text(value: Any, label: str) -> str:
    text = _text(value)
    if not text:
        raise ValueError(f"{label}不能为空")
    return text


def _observation(event: Mapping[str, Any]) -> Dict[str, Any]:
    if not isinstance(event, Mapping):
        raise TypeError("event 必须是对象")
    risk_type = _text(event.get("risk_type") or event.get("type") or event.get("event_type"))
    if not risk_type:
        raise ValueError("risk_type 不能为空")
    zone = _text(event.get("zone") or event.get("location") or event.get("area")) or "unknown"
    sensor_id = _text(event.get("sensor_id"))
    kind = _text(event.get("kind")).casefold()
    source = _text(event.get("source")) or ("sensor" if sensor_id or kind == "sensor" else "visual")
    source_key = _key_text(source)
    sensor = kind == "sensor" if kind in {"sensor", "visual"} else (
        bool(sensor_id) or "sensor" in source_key or source_key.startswith("mqtt")
    )
    severity = _severity(event.get("severity"))
    raw_status = _text(event.get("status")).casefold()
    status = _status(raw_status)
    raw_lifecycle = _text(event.get("lifecycle")).casefold()
    lifecycle = raw_lifecycle or ("resolved" if raw_status in _RESOLVED_STATUSES else "active")
    if lifecycle in {"clear", "reset", "normal", "safe", "已解除", "解除", "恢复正常"}:
        lifecycle = "resolved"
    normal = _key_text(risk_type) in _NORMAL_TYPES or raw_status in _NORMAL_STATUSES
    ignored = raw_status in {"rejected", "simulated"}
    timestamp = event.get("timestamp") or event.get("observed_at") or event.get("created_at")
    observed_at = _parse_time(timestamp) if timestamp not in (None, "") else None
    incident_key = json.dumps(
        [_key_text(zone), _key_text(risk_type), source_key], ensure_ascii=False, separators=(",", ":"),
    )
    return {
        "incident_key": incident_key,
        "zone": zone,
        "risk_type": risk_type,
        "source": source,
        "severity": severity,
        "status": status,
        "sensor": sensor,
        "sensor_alarm": bool(sensor and severity == "high"),
        "normal": normal,
        "ignored": ignored,
        "clear": lifecycle == "resolved" and not normal and not ignored,
        "observed_at": observed_at,
        "event_id": _text(event.get("event_id") or event.get("id")),
        "evidence": _text(event.get("evidence") or event.get("observation") or event.get("value")),
        "camera_id": _text(event.get("camera_id")),
    }


def _history(at: datetime, action: str, from_state: str, to_state: str, **extra: Any) -> Dict[str, Any]:
    return {"at": _iso(at), "action": action, "from_state": from_state, "to_state": to_state, **extra}


def _touch(incident: Dict[str, Any], observation: Dict[str, Any], now: datetime) -> None:
    incident["event_count"] = int(incident["event_count"]) + 1
    observed_at = observation["observed_at"] or now
    if _parse_time(incident["first_seen_at"]) > observed_at:
        incident["first_seen_at"] = _iso(observed_at)
    if _parse_time(incident["last_seen_at"]) < observed_at:
        incident["last_seen_at"] = _iso(observed_at)
    incident["last_event_id"] = observation["event_id"] or incident["last_event_id"]
    incident["last_evidence"] = observation["evidence"] or incident["last_evidence"]
    camera_ids = set(incident["camera_ids"])
    if observation["camera_id"]:
        camera_ids.add(observation["camera_id"])
    incident["camera_ids"] = sorted(camera_ids)
    incident["updated_at"] = _iso(now)


def _new_incident(observation: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    seen_at = _iso(observation["observed_at"] or now)
    return {
        "incident_id": "inc_" + uuid.uuid4().hex[:24],
        "incident_key": observation["incident_key"],
        "zone": observation["zone"],
        "risk_type": observation["risk_type"],
        "source": observation["source"],
        "state": "open",
        "severity": observation["severity"],
        "observation_status": observation["status"],
        "sensor_alarm": observation["sensor_alarm"],
        "first_seen_at": seen_at,
        "last_seen_at": seen_at,
        "event_count": 1,
        "acknowledged_at": "",
        "acknowledged_by": "",
        "ack_note": "",
        "resolved_at": "",
        "cooldown_until": "",
        "resolution": "",
        "last_event_id": observation["event_id"],
        "last_evidence": observation["evidence"],
        "camera_ids": [observation["camera_id"]] if observation["camera_id"] else [],
        "history": [_history(now, "opened", "", "open", event_id=observation["event_id"])],
        "severity_history": [],
        "updated_at": _iso(now),
    }


def _result(
    action: str, incident: Optional[Dict[str, Any]], *, changed: bool = False,
    suppressed: bool = False, reason: str = "",
) -> Dict[str, Any]:
    return {
        "action": action,
        "incident": copy.deepcopy(incident),
        "is_new": action in {"created", "reopened"},
        "changed": changed,
        "suppressed": suppressed,
        "notify": action in {"created", "reopened", "upgraded", "resolved"},
        "reason": reason,
    }


def _apply_observation(
    existing: Optional[Dict[str, Any]], observation: Dict[str, Any], now: datetime, cooldown_seconds: float,
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    if observation["ignored"]:
        return _result("ignored", existing, reason="rejected or simulated observation"), []
    if observation["normal"]:
        return _result("ignored", existing, reason="normal visual observation is not an incident"), []
    if observation["clear"]:
        if existing is None or existing["state"] not in _ACTIVE_STATES:
            return _result("ignored", existing, reason="no active incident to resolve"), []
        if existing["sensor_alarm"] and not observation["sensor"]:
            return _result("ignored", existing, reason="visual normal cannot resolve a high sensor alarm"), []
        previous_state = existing["state"]
        _touch(existing, observation, now)
        existing["state"] = "resolved"
        existing["resolved_at"] = _iso(now)
        existing["cooldown_until"] = _iso(now + timedelta(seconds=cooldown_seconds))
        existing["resolution"] = observation["evidence"] or "sensor reported resolved"
        existing["history"].append(_history(
            now, "resolved", previous_state, "resolved", event_id=observation["event_id"],
            actor=observation["source"], note=existing["resolution"],
        ))
        return _result("resolved", existing, changed=True), [existing]

    if existing is not None and existing["state"] in _ACTIVE_STATES:
        _touch(existing, observation, now)
        action, changed, reason = "duplicate", False, ""
        # R2-EV-03：任何 active 分支都要锁存高传感器告警——同 severity 的 sensor 观测
        # 此前走 duplicate 不置 sensor_alarm，随后视觉 normal 就能把高传感器告警关掉。
        if observation.get("sensor_alarm") and not existing.get("sensor_alarm"):
            existing["sensor_alarm"] = True
            action, changed = "upgraded", True
        if _SEVERITY_RANK[observation["severity"]] > _SEVERITY_RANK[existing["severity"]]:
            previous = existing["severity"]
            existing["severity"] = observation["severity"]
            existing["sensor_alarm"] = existing["sensor_alarm"] or observation["sensor_alarm"]
            entry = {
                "at": _iso(now), "from": previous, "to": existing["severity"],
                "event_id": observation["event_id"], "source": observation["source"],
            }
            existing["severity_history"].append(entry)
            existing["history"].append(_history(
                now, "severity_upgraded", existing["state"], existing["state"],
                event_id=observation["event_id"], from_severity=previous, to_severity=existing["severity"],
            ))
            action, changed = "upgraded", True
        if _STATUS_RANK[observation["status"]] > _STATUS_RANK[existing["observation_status"]]:
            existing["observation_status"] = observation["status"]
            existing["history"].append(_history(
                now, "evidence_upgraded", existing["state"], existing["state"],
                event_id=observation["event_id"], status=observation["status"],
            ))
            action, changed = "upgraded", True
        return _result(action, existing, changed=changed, reason=reason), [existing]

    changes: List[Dict[str, Any]] = []
    if existing is not None and existing["state"] in {"resolved", "cooldown"}:
        if now < _parse_time(existing["cooldown_until"]):
            state_changed = existing["state"] == "resolved"
            if state_changed:
                existing["state"] = "cooldown"
                existing["history"].append(_history(
                    now, "cooldown_started", "resolved", "cooldown", event_id=observation["event_id"],
                ))
            _touch(existing, observation, now)
            return _result(
                "suppressed", existing, changed=state_changed,
                suppressed=True, reason="same key is inside post-resolution cooldown",
            ), [existing]
        if existing["state"] == "cooldown":
            existing["state"] = "resolved"
            existing["history"].append(_history(now, "cooldown_expired", "cooldown", "resolved"))
            changes.append(existing)

    incident = _new_incident(observation, now)
    changes.append(incident)
    action = "reopened" if existing is not None else "created"
    return _result(action, incident, changed=True), changes


def event_store_observation(event: Mapping[str, Any]) -> Dict[str, Any]:
    """Adapt an EventStore row/finding to the incident input schema.

    EventStore review status is retained as observation evidence.  A review
    ``resolved`` status can close a visual incident; it cannot close a protected
    high sensor alarm because this adapter marks non-fusion rows as visual.
    """
    if not isinstance(event, Mapping):
        raise TypeError("event 必须是对象")
    finding = event.get("finding")
    finding = finding if isinstance(finding, Mapping) else {}
    fusion = finding.get("fusion") if isinstance(finding.get("fusion"), Mapping) else {}
    source = _text(event.get("source") or finding.get("source")) or (
        "sensor_fusion" if fusion else "event_store"
    )
    # EventStore rows have no ``lifecycle`` column.  Do not force
    # ``lifecycle="active"`` here: _observation() derives the lifecycle from
    # the event status when lifecycle is absent, and review_event("resolve")
    # only updates events.status (finding_json.status stays at its original
    # value).  The event-level status is therefore authoritative after review.
    observation = {
        "event_id": event.get("event_id", ""),
        "risk_type": finding.get("risk_type") or event.get("risk_type", ""),
        "zone": finding.get("location") or finding.get("zone") or event.get("zone") or "unknown",
        "source": source,
        "severity": finding.get("severity") or event.get("severity", "uncertain"),
        "status": event.get("status") or finding.get("status") or "candidate",
        "timestamp": finding.get("created_at") or event.get("created_at") or finding.get("timestamp"),
        "evidence": finding.get("evidence") or event.get("evidence", ""),
        "camera_id": event.get("camera_id") or finding.get("camera_id", ""),
        "kind": "sensor" if "sensor" in _key_text(source) else "visual",
    }
    lifecycle = _text(event.get("lifecycle"))
    if lifecycle:
        observation["lifecycle"] = lifecycle
    return observation


class IncidentService:
    """Thread-safe incident state machine with optional SQLite persistence."""

    def __init__(
        self, path: Optional[str | Path] = None, *, cooldown_seconds: float = 60.0,
        now: Optional[Callable[[], datetime]] = None,
    ):
        if isinstance(cooldown_seconds, bool):
            raise ValueError("cooldown_seconds 必须是非负有限数")
        try:
            cooldown = float(cooldown_seconds)
        except (TypeError, ValueError) as exc:
            raise ValueError("cooldown_seconds 必须是非负有限数") from exc
        if not math.isfinite(cooldown) or cooldown < 0:
            raise ValueError("cooldown_seconds 必须是非负有限数")
        if now is not None and not callable(now):
            raise TypeError("now 必须是 callable")
        self.path = Path(path) if path is not None else None
        self.cooldown_seconds = cooldown
        self._clock = now or (lambda: datetime.now(timezone.utc))
        self._lock = threading.RLock()
        self._memory: Dict[str, Dict[str, Any]] = {}
        self._backend = "memory"
        self._degraded_reason = "no incident backend configured; state is process-local"
        if self.path is not None:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                deadline = time.monotonic() + 30
                while True:
                    try:
                        with self._connect() as conn:
                            conn.execute("PRAGMA journal_mode = WAL")
                            self._ensure_schema(conn)
                        break
                    except sqlite3.OperationalError as exc:
                        if "locked" not in str(exc).lower() or time.monotonic() >= deadline:
                            raise
                        time.sleep(0.1)
                self._backend = "sqlite"
                self._degraded_reason = ""
            except (OSError, sqlite3.Error) as exc:
                self._degraded_reason = f"SQLite backend unavailable; using process-local memory: {type(exc).__name__}: {exc}"

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _ensure_schema(conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                incident_id TEXT PRIMARY KEY,
                incident_key TEXT NOT NULL,
                zone TEXT NOT NULL,
                risk_type TEXT NOT NULL,
                source TEXT NOT NULL,
                state TEXT NOT NULL CHECK (state IN ('open','acknowledged','resolved','cooldown')),
                severity TEXT NOT NULL,
                observation_status TEXT NOT NULL,
                sensor_alarm INTEGER NOT NULL DEFAULT 0,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                event_count INTEGER NOT NULL,
                acknowledged_at TEXT NOT NULL DEFAULT '',
                acknowledged_by TEXT NOT NULL DEFAULT '',
                ack_note TEXT NOT NULL DEFAULT '',
                resolved_at TEXT NOT NULL DEFAULT '',
                cooldown_until TEXT NOT NULL DEFAULT '',
                resolution TEXT NOT NULL DEFAULT '',
                last_event_id TEXT NOT NULL DEFAULT '',
                last_evidence TEXT NOT NULL DEFAULT '',
                camera_ids_json TEXT NOT NULL DEFAULT '[]',
                history_json TEXT NOT NULL DEFAULT '[]',
                severity_history_json TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_incidents_active_key "
            "ON incidents(incident_key) WHERE state IN ('open','acknowledged')"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_incidents_key ON incidents(incident_key)")

    @staticmethod
    def _row_to_incident(row: sqlite3.Row) -> Dict[str, Any]:
        item = dict(row)
        item["sensor_alarm"] = bool(item["sensor_alarm"])
        for column, key in (
            ("camera_ids_json", "camera_ids"), ("history_json", "history"),
            ("severity_history_json", "severity_history"),
        ):
            try:
                item[key] = json.loads(item.pop(column))
            except (TypeError, json.JSONDecodeError):
                item[key] = []
        return item

    @staticmethod
    def _save(conn: sqlite3.Connection, incident: Dict[str, Any]) -> None:
        columns = (
            "incident_id", "incident_key", "zone", "risk_type", "source", "state", "severity",
            "observation_status", "sensor_alarm", "first_seen_at", "last_seen_at", "event_count",
            "acknowledged_at", "acknowledged_by", "ack_note", "resolved_at", "cooldown_until",
            "resolution", "last_event_id", "last_evidence", "camera_ids_json", "history_json",
            "severity_history_json", "updated_at",
        )
        values = dict(incident)
        values["sensor_alarm"] = int(incident["sensor_alarm"])
        values["camera_ids_json"] = json.dumps(incident["camera_ids"], ensure_ascii=False)
        values["history_json"] = json.dumps(incident["history"], ensure_ascii=False)
        values["severity_history_json"] = json.dumps(incident["severity_history"], ensure_ascii=False)
        names = ", ".join(columns)
        placeholders = ", ".join("?" for _ in columns)
        updates = ", ".join(f"{column} = excluded.{column}" for column in columns if column != "incident_id")
        conn.execute(
            f"INSERT INTO incidents ({names}) VALUES ({placeholders}) "
            f"ON CONFLICT(incident_id) DO UPDATE SET {updates}",
            tuple(values[column] for column in columns),
        )

    @staticmethod
    def _load_key(conn: sqlite3.Connection, key: str) -> Optional[Dict[str, Any]]:
        row = conn.execute(
            "SELECT * FROM incidents WHERE incident_key = ? "
            "ORDER BY CASE state WHEN 'open' THEN 0 WHEN 'acknowledged' THEN 1 ELSE 2 END, rowid DESC LIMIT 1",
            (key,),
        ).fetchone()
        return IncidentService._row_to_incident(row) if row is not None else None

    def _memory_key(self, key: str) -> Optional[Dict[str, Any]]:
        rows = [copy.deepcopy(row) for row in self._memory.values() if row["incident_key"] == key]
        if not rows:
            return None
        return max(
            rows,
            key=lambda row: (
                row["state"] in _ACTIVE_STATES,
                list(self._memory).index(row["incident_id"]),
            ),
        )

    def _now(self) -> datetime:
        return _parse_time(self._clock())

    def health(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "backend": self._backend,
                "persistent": self._backend == "sqlite",
                "degraded": self._backend != "sqlite",
                "reason": self._degraded_reason,
            }

    def observe(self, event: Mapping[str, Any]) -> Dict[str, Any]:
        """Ingest one observation and return its lifecycle update.

        ``changed`` means a safety-relevant state/severity/evidence change;
        ordinary duplicates still update count/last-seen but return ``False``.
        ``notify`` is true only for creations, upgrades and explicit resolutions.
        """
        observation = _observation(event)
        with self._lock:
            now = self._now()
            if self._backend == "sqlite":
                with self._connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    existing = self._load_key(conn, observation["incident_key"])
                    result, changes = _apply_observation(
                        existing, observation, now, self.cooldown_seconds,
                    )
                    for incident in changes:
                        self._save(conn, incident)
                    return result
            existing = self._memory_key(observation["incident_key"])
            result, changes = _apply_observation(existing, observation, now, self.cooldown_seconds)
            for incident in changes:
                self._memory[incident["incident_id"]] = copy.deepcopy(incident)
            return result

    def get_incident(self, incident_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            if self._backend == "sqlite":
                with self._connect() as conn:
                    row = conn.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
                return self._row_to_incident(row) if row is not None else None
            return copy.deepcopy(self._memory.get(incident_id))

    def list_incidents(self, state: str = "", limit: int = 200) -> List[Dict[str, Any]]:
        if state and state not in INCIDENT_STATES:
            raise ValueError("未知 incident 状态")
        limit = max(1, min(int(limit), 1000))
        with self._lock:
            if self._backend == "sqlite":
                where, params = (" WHERE state = ?", (state,)) if state else ("", ())
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT * FROM incidents" + where + " ORDER BY rowid DESC LIMIT ?", (*params, limit),
                    ).fetchall()
                return [self._row_to_incident(row) for row in rows]
            rows = [copy.deepcopy(row) for row in reversed(list(self._memory.values())) if not state or row["state"] == state]
            return rows[:limit]

    def _active(self, conn: Optional[sqlite3.Connection], incident_id: str) -> Dict[str, Any]:
        if conn is not None:
            row = conn.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
            if row is None:
                raise KeyError(incident_id)
            return self._row_to_incident(row)
        if incident_id not in self._memory:
            raise KeyError(incident_id)
        return copy.deepcopy(self._memory[incident_id])

    def acknowledge(self, incident_id: str, reviewer: str, note: str = "") -> Dict[str, Any]:
        reviewer = _required_text(reviewer, "复核人")
        note = _text(note)
        with self._lock:
            now = self._now()
            if self._backend == "sqlite":
                with self._connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    incident = self._active(conn, incident_id)
                    if incident["state"] == "acknowledged":
                        return incident
                    if incident["state"] != "open":
                        raise ValueError("只有 open incident 可以确认")
                    incident["state"] = "acknowledged"
                    incident["acknowledged_at"] = _iso(now)
                    incident["acknowledged_by"] = reviewer
                    incident["ack_note"] = note
                    incident["updated_at"] = _iso(now)
                    incident["history"].append(_history(
                        now, "acknowledged", "open", "acknowledged", actor=reviewer, note=note,
                    ))
                    self._save(conn, incident)
                    return incident
            incident = self._active(None, incident_id)
            if incident["state"] == "acknowledged":
                return incident
            if incident["state"] != "open":
                raise ValueError("只有 open incident 可以确认")
            incident["state"] = "acknowledged"
            incident["acknowledged_at"] = _iso(now)
            incident["acknowledged_by"] = reviewer
            incident["ack_note"] = note
            incident["updated_at"] = _iso(now)
            incident["history"].append(_history(
                now, "acknowledged", "open", "acknowledged", actor=reviewer, note=note,
            ))
            self._memory[incident_id] = incident
            return copy.deepcopy(incident)

    def resolve(self, incident_id: str, reviewer: str, resolution: str) -> Dict[str, Any]:
        """Explicit human reset; allowed even for a high sensor alarm."""
        reviewer = _required_text(reviewer, "复核人")
        resolution = _required_text(resolution, "处置记录")
        with self._lock:
            now = self._now()
            if self._backend == "sqlite":
                with self._connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    incident = self._active(conn, incident_id)
                    if incident["state"] not in _ACTIVE_STATES:
                        raise ValueError("只有活跃 incident 可以复位")
                    previous_state = incident["state"]
                    incident["state"] = "resolved"
                    incident["resolved_at"] = _iso(now)
                    incident["cooldown_until"] = _iso(now + timedelta(seconds=self.cooldown_seconds))
                    incident["resolution"] = resolution
                    incident["updated_at"] = _iso(now)
                    incident["history"].append(_history(
                        now, "resolved", previous_state, "resolved", actor=reviewer, note=resolution,
                    ))
                    self._save(conn, incident)
                    return incident
            incident = self._active(None, incident_id)
            if incident["state"] not in _ACTIVE_STATES:
                raise ValueError("只有活跃 incident 可以复位")
            previous_state = incident["state"]
            incident["state"] = "resolved"
            incident["resolved_at"] = _iso(now)
            incident["cooldown_until"] = _iso(now + timedelta(seconds=self.cooldown_seconds))
            incident["resolution"] = resolution
            incident["updated_at"] = _iso(now)
            incident["history"].append(_history(
                now, "resolved", previous_state, "resolved", actor=reviewer, note=resolution,
            ))
            self._memory[incident_id] = incident
            return copy.deepcopy(incident)

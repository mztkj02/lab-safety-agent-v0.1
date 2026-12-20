"""Persistent human review queue, verdict writeback, audit, and undo.

The original finding remains the machine output.  Reviewer corrections live in
the event row and ``finding.reviewed_risk_type(s)`` so report re-imports keep
their stable identity and cannot overwrite human decisions.
"""
from __future__ import annotations

import json
import math
import sqlite3
import uuid
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator, Mapping, Optional

from events import EVENT_COLUMNS, EventStore
from risk_registry import is_valid_risk_type


REVIEW_ACTIONS = ("confirm", "reject", "change-types", "note")
_ACTION_ALIASES = {
    "confirm": "confirm", "reject": "reject", "note": "note",
    "change-type": "change-types", "change-types": "change-types",
    "change_type": "change-types", "change_types": "change-types",
}
_ABSTAIN_VALUES = {
    "abstain", "abstained", "uncertain", "warning", "human_review",
    "human_review_required", "no_candidate_with_abstention",
}


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _review_text(value: Any, label: str, limit: int, required: bool = False) -> str:
    text = "" if value is None else str(value).strip()
    if required and not text:
        raise ValueError(f"{label}不能为空")
    if len(text) > limit:
        raise ValueError(f"{label}不能超过 {limit} 个字符")
    if any(ord(ch) < 32 and ch not in "\n\r\t" for ch in text):
        raise ValueError(f"{label}包含非法控制字符")
    return text


def _flag(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "required"}
    return bool(value)


def _finding(event: Mapping[str, Any]) -> dict[str, Any]:
    value = event.get("finding")
    return value if isinstance(value, dict) else {}


class HumanReviewLoop:
    """Single-database review writer; each call uses its own SQLite connection."""

    def __init__(self, event_store: EventStore, *, low_confidence_threshold: float = 0.85):
        threshold = float(low_confidence_threshold)
        if not math.isfinite(threshold) or not 0.0 <= threshold <= 1.0:
            raise ValueError("low_confidence_threshold must be in [0, 1]")
        self.event_store = event_store
        self.low_confidence_threshold = threshold
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS human_review_actions (
                    action_id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    reviewer TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    before_json TEXT NOT NULL,
                    after_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    undone_at TEXT NOT NULL DEFAULT '',
                    undone_by TEXT NOT NULL DEFAULT '',
                    undo_review_id TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_human_review_actions_event "
                "ON human_review_actions(event_id, created_at)"
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.event_store.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _reasons(self, event: Mapping[str, Any]) -> tuple[list[str], float, str]:
        finding = _finding(event)
        reasons: list[str] = []
        if _flag(finding.get("needs_human_review")) or _flag(event.get("needs_human_review")):
            reasons.append("needs_human_review")
        if str(finding.get("human_review_reason") or "").strip():
            reasons.append("human_review_reason")
        decision_values = (
            event.get("status"), finding.get("status"), finding.get("decision"),
            finding.get("frame_decision"), finding.get("review_verdict"),
        )
        if any(str(value or "").strip().lower() in _ABSTAIN_VALUES for value in decision_values):
            reasons.append("abstain")
        raw_confidence = finding.get("confidence", finding.get("conf", event.get("confidence")))
        confidence = 0.0
        confidence_problem = ""
        try:
            if raw_confidence is None or isinstance(raw_confidence, bool):
                raise ValueError("missing")
            confidence = float(raw_confidence)
            if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
                raise ValueError("invalid")
        except (TypeError, ValueError):
            confidence = 0.0
            confidence_problem = "confidence_missing" if raw_confidence is None else "confidence_invalid"
        if confidence_problem:
            reasons.append(confidence_problem)
        if confidence < self.low_confidence_threshold:
            reasons.append("low_confidence")
        return list(dict.fromkeys(reasons)), confidence, confidence_problem

    def list_pending(self, *, limit: int = 200) -> list[dict[str, Any]]:
        """Return actionable events with stable reason codes and source evidence."""
        limit = max(1, min(int(limit), 1000))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE status NOT IN ('rejected', 'resolved') "
                "ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
        pending = []
        for row in rows:
            event = self.event_store._row_to_dict(row)
            # A reviewed confirmed event stays closed even if its original confidence was low.
            if event["status"] == "confirmed" and (event["reviewed_at"] or event["reviewer"]):
                continue
            reasons, confidence, confidence_problem = self._reasons(event)
            if not reasons:
                continue
            finding = _finding(event)
            reason_detail = str(finding.get("human_review_reason") or "").strip()
            suggestion = str(
                finding.get("human_review_prompt") or finding.get("recommendation") or ""
            ).strip() or "请核对原始证据，然后确认、驳回或修改风险类型。"
            event.update({
                "confidence": confidence,
                "confidence_problem": confidence_problem,
                "review_reasons": reasons,
                "review_reason": reason_detail or ", ".join(reasons),
                "suggestion": suggestion,
                "review_suggestion": suggestion,
                "evidence_chain": finding.get("evidence_chain") or [],
            })
            pending.append(event)
            if len(pending) >= limit:
                break
        return pending

    @staticmethod
    def _risk_types(risk_type: Any, risk_types: Any) -> list[str]:
        values = []
        if risk_types is not None:
            if isinstance(risk_types, str):
                values.append(risk_types)
            elif isinstance(risk_types, (list, tuple)):
                values.extend(risk_types)
            else:
                raise ValueError("risk_types 必须是风险类型数组")
        if risk_type is not None:
            values.insert(0, risk_type)
        normalized = list(dict.fromkeys(str(value or "").strip() for value in values))
        normalized = [value for value in normalized if value]
        if not normalized:
            raise ValueError("修改风险类型必须填写 correct_risk_type 或 risk_types")
        invalid = [value for value in normalized if not is_valid_risk_type(value)]
        if invalid:
            raise ValueError("未注册的风险类型：" + ", ".join(invalid))
        return normalized

    @staticmethod
    def _row_json(row: Mapping[str, Any]) -> str:
        return json.dumps(dict(row), ensure_ascii=False, sort_keys=True)

    def submit(
        self,
        event_id: str,
        action: str,
        reviewer: Any,
        note: Any = "",
        *,
        risk_type: Any = None,
        risk_types: Any = None,
    ) -> Optional[dict[str, Any]]:
        normalized = _ACTION_ALIASES.get(str(action or "").strip().lower())
        if normalized is None:
            raise ValueError("复核动作必须是 confirm / reject / change-types / note / resolve")
        reviewer = _review_text(reviewer, "复核人", 50, required=True)
        note = _review_text(note, "复核说明", 500, required=normalized == "note")
        corrected_types = self._risk_types(risk_type, risk_types) if normalized == "change-types" else []
        reviewed_at = _now()
        review_id = "rev_" + uuid.uuid4().hex[:24]
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
            if row is None:
                return None
            before = dict(row)
            after = dict(before)
            if normalized != "note":
                status = "rejected" if normalized == "reject" else "confirmed"
                finding = _finding(self.event_store._row_to_dict(row))
                finding.update({
                    "status": status, "review_verdict": normalized,
                    "reviewer": reviewer, "review_note": note, "reviewed_at": reviewed_at,
                    "needs_human_review": False,
                })
                after.update({
                    "status": status, "reviewer": reviewer, "review_note": note,
                    "reviewed_at": reviewed_at,
                })
                if normalized == "change-types":
                    after["risk_type"] = corrected_types[0]
                    finding["reviewed_risk_type"] = corrected_types[0]
                    finding["reviewed_risk_types"] = corrected_types
                after["finding_json"] = json.dumps(finding, ensure_ascii=False, sort_keys=True)
                conn.execute(
                    "UPDATE events SET risk_type=?, status=?, reviewer=?, review_note=?, "
                    "reviewed_at=?, finding_json=? WHERE event_id=?",
                    (after["risk_type"], status, reviewer, note, reviewed_at,
                     after["finding_json"], event_id),
                )
            else:
                status = str(before["status"])
            conn.execute(
                "INSERT INTO event_reviews (review_id,event_id,action,status,reviewer,"
                "review_note,resolution,reviewed_at) VALUES (?,?,?,?,?,?,?,?)",
                (review_id, event_id, normalized, status, reviewer, note, "", reviewed_at),
            )
            conn.execute(
                "INSERT INTO human_review_actions (action_id,event_id,action,reviewer,note,"
                "before_json,after_json,created_at) VALUES (?,?,?,?,?,?,?,?)",
                (review_id, event_id, normalized, reviewer, note,
                 self._row_json(before), self._row_json(after), reviewed_at),
            )
        return {"event": self.event_store.get_event(event_id), "review_id": review_id,
                "action": normalized}

    def undo(self, event_id: str, reviewer: Any, note: Any = "", review_id: Any = "") -> Optional[dict[str, Any]]:
        """Undo only the latest audit entry, never a review superseded by another action."""
        reviewer = _review_text(reviewer, "复核人", 50, required=True)
        note = _review_text(note, "撤销说明", 500)
        requested_id = str(review_id or "").strip()
        undone_at = _now()
        undo_review_id = "rev_" + uuid.uuid4().hex[:24]
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            exists = conn.execute("SELECT 1 FROM events WHERE event_id=?", (event_id,)).fetchone()
            if exists is None:
                return None
            latest = conn.execute(
                "SELECT review_id FROM event_reviews WHERE event_id=? "
                "ORDER BY reviewed_at DESC, rowid DESC LIMIT 1", (event_id,),
            ).fetchone()
            target_id = requested_id or (latest["review_id"] if latest else "")
            if not target_id or (latest is not None and latest["review_id"] != target_id):
                raise ValueError("只能撤销最新一条复核记录")
            action = conn.execute(
                "SELECT * FROM human_review_actions WHERE action_id=? AND event_id=?",
                (target_id, event_id),
            ).fetchone()
            if action is None or action["undone_at"]:
                raise ValueError("找不到可撤销的复核记录")
            before = json.loads(action["before_json"])
            assignments = ",".join(f"{column}=?" for column in EVENT_COLUMNS)
            conn.execute(
                f"UPDATE events SET {assignments} WHERE event_id=?",
                tuple(before.get(column) for column in EVENT_COLUMNS) + (event_id,),
            )
            conn.execute(
                "INSERT INTO event_reviews (review_id,event_id,action,status,reviewer,"
                "review_note,resolution,reviewed_at) VALUES (?,?,?,?,?,?,?,?)",
                (undo_review_id, event_id, "undo", before["status"], reviewer, note,
                 before.get("resolution") or "", undone_at),
            )
            conn.execute(
                "UPDATE human_review_actions SET undone_at=?,undone_by=?,undo_review_id=? "
                "WHERE action_id=?", (undone_at, reviewer, undo_review_id, target_id),
            )
        return {"event": self.event_store.get_event(event_id), "review_id": undo_review_id,
                "undone_review_id": target_id}

    def history(self, event_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM human_review_actions WHERE event_id=? "
                "ORDER BY created_at,rowid", (event_id,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["before"] = json.loads(item.pop("before_json"))
            item["after"] = json.loads(item.pop("after_json"))
            item["undone"] = bool(item["undone_at"])
            result.append(item)
        return result

    def feedback(self, *, limit: int = 1000) -> dict[str, Any]:
        """Retain original and undo entries for later reviewer/agreement statistics."""
        limit = max(1, min(int(limit), 1000))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT r.*,a.undone_at,a.undone_by,a.undo_review_id "
                "FROM event_reviews r LEFT JOIN human_review_actions a ON a.action_id=r.review_id "
                "ORDER BY r.reviewed_at DESC,r.rowid DESC LIMIT ?", (limit,),
            ).fetchall()
        records = []
        for row in rows:
            item = dict(row)
            item["undone"] = bool(item.get("undone_at"))
            item["effective"] = not item["undone"] and item["action"] != "undo"
            records.append(item)
        return {"records": records, "count": len(records),
                "summary": {"by_action": dict(Counter(row["action"] for row in records)),
                            "undone": sum(row["undone"] for row in records),
                            "effective": sum(row["effective"] for row in records)}}


__all__ = ["HumanReviewLoop", "REVIEW_ACTIONS"]

"""Persistent human review queue, verdict writeback, audit, undo, and evidence binding.

The original finding remains the machine output.  Reviewer corrections live in
the event row and ``finding.reviewed_risk_type(s)`` so report re-imports keep
their stable identity and cannot overwrite human decisions.

r841 (reviewloop-fix): a successful review is no longer a dead end.
  * G1: confirm / reject / change-types automatically write a self-evolution
    case (carrying ``review_id`` + ``event_id``) and propose a strategy draft;
    the bridge is idempotent per review_id and can be re-run with
    ``ensure_review_feedback``.
  * G2: every review / undo / manual feedback appends a mirror record to the
    hash-chained ``ShadowEvidenceStore`` ledger (same ``sha256(prev+canonical)``
    chain).  ``verify_evidence()`` cross-checks the live EventStore row, the
    ``human_review_actions`` audit row, undo linkage, action coverage and the
    produced case/draft, so tampering a reviewed row makes verify fail.
  * G3: undo cascades: withdraw the linked case(s), mark the linked draft
    ``withdrawn`` (change_log gets an addendum), rewind the shadow queue item,
    and append an undo mirror; ``ShadowEvidenceStore.rollback_to`` rewinds the
    ledger + queue + queue status events together.
"""
from __future__ import annotations

import json
import math
import sqlite3
import threading
import uuid
from collections import Counter
from contextlib import contextmanager, nullcontext
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator, Mapping, Optional

from events import EVENT_COLUMNS, EventStore
from risk_registry import is_valid_risk_type
from shadow_evidence_store import (
    FEEDBACK_MIRROR_TYPE,
    REVIEW_MIRROR_TYPE,
    ShadowEvidenceStore,
    _exclusive_store_lock,
    case_core_digest,
    row_state_digest,
)

try:  # direct src/ on sys.path (server/tests)
    import self_evolution as _evo
except Exception:  # pragma: no cover
    _evo = None  # type: ignore[assignment]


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
_CORRECTION_ACTIONS = ("reject", "change-types")
_VERDICT_ACTIONS = ("confirm", "reject", "change-types")

# r896 R883-P3-11: the store's own RLock is per instance. Also share one RLock
# per ledger path inside this process so two HumanReviewLoop instances do not
# both predict the same next mirror index.
_REVIEW_LEDGER_LOCKS: dict[str, threading.RLock] = {}
_REVIEW_LEDGER_LOCKS_GUARD = threading.Lock()


def _review_ledger_lock(path: Any) -> threading.RLock:
    key = str(path)
    with _REVIEW_LEDGER_LOCKS_GUARD:
        lock = _REVIEW_LEDGER_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _REVIEW_LEDGER_LOCKS[key] = lock
        return lock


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
    if isinstance(value, dict):
        return value
    try:
        value = json.loads(event.get("finding_json") or "{}")
    except (TypeError, ValueError, json.JSONDecodeError):
        value = {}
    return value if isinstance(value, dict) else {}


def _mainpath(event: Mapping[str, Any]) -> dict[str, Any]:
    value = _finding(event).get("mainpath")
    return value if isinstance(value, dict) else {}


class HumanReviewLoop:
    """Single-database review writer; each call uses its own SQLite connection."""

    def __init__(
        self,
        event_store: EventStore,
        *,
        low_confidence_threshold: float = 0.85,
        project_root: str | Path | None = None,
        evidence_store: ShadowEvidenceStore | None = None,
        auto_evolve: bool = True,
        auto_dataset: bool = True,
    ):
        threshold = float(low_confidence_threshold)
        if not math.isfinite(threshold) or not 0.0 <= threshold <= 1.0:
            raise ValueError("low_confidence_threshold must be in [0, 1]")
        self.event_store = event_store
        self.low_confidence_threshold = threshold
        self.auto_evolve = bool(auto_evolve)
        self.auto_dataset = bool(auto_dataset)
        db_path = Path(event_store.path)
        if project_root is None:
            project_root = self._infer_project_root(db_path)
        self.project_root: Optional[Path] = Path(project_root) if project_root else None
        if evidence_store is None:
            # r841 G2: the review/feedback hash ledger lives next to events.sqlite3
            # (project_root/reports/review_ledger) and is bound to that DB.
            evidence_store = ShadowEvidenceStore(db_path.parent / "review_ledger", event_db=db_path)
        self.evidence_store = evidence_store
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
            # EA-05: an independent anchor in the live events DB. Truncating both local
            # ledger + store_audit tails still leaves this row, so a vanished review
            # mirror is reported instead of being classified as legacy.
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS evidence_review_anchors (
                    review_id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL DEFAULT '',
                    ledger_index INTEGER NOT NULL,
                    record_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def _infer_project_root(db_path: Path) -> Optional[Path]:
        db_path = Path(db_path)
        if db_path.parent.name == "reports":
            root = db_path.parent.parent
            if (root / "configs" / "strategy_current.json").exists():
                return root
        return None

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
        # r896 PIPE-08: record_only is the audited output of a frame that only
        # arrived while human review was disabled. Re-enabling review must not
        # surface those old rows as pending human work.
        if _flag(finding.get("record_only")):
            return [], 0.0, ""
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
            finding = _finding(event)
            if _flag(finding.get("record_only")):
                continue
            # A reviewed confirmed event stays closed even if its original confidence was low.
            if event["status"] == "confirmed" and (event["reviewed_at"] or event["reviewer"]):
                continue
            reasons, confidence, confidence_problem = self._reasons(event)
            if not reasons:
                continue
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

    # ------------------------------------------------------------ r841 evidence / evolution bridge
    def _append_mirror(self, record: dict[str, Any]) -> dict[str, Any]:
        try:
            res = self.evidence_store.append_mirror_record(record)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        if not res.get("ok"):
            return {"ok": False, "error": str(res.get("error") or "mirror_append_failed")}
        # EA-05: anchor a successful review mirror in the live events DB (not the two
        # append-only local tail files that an attacker can truncate together).
        if record.get("record_type") == REVIEW_MIRROR_TYPE:
            review_id = str(record.get("review_id") or "").strip()
            if review_id and res.get("index") is not None and res.get("record_hash"):
                try:
                    with self._connect() as conn:
                        conn.execute(
                            "INSERT OR REPLACE INTO evidence_review_anchors "
                            "(review_id,event_id,ledger_index,record_hash,created_at) VALUES (?,?,?,?,?)",
                            (review_id, str(record.get("event_id") or ""), int(res["index"]),
                             str(res["record_hash"]), _now()),
                        )
                except Exception as exc:  # noqa: BLE001
                    return {"ok": False, "error": f"anchor_write_failed: {type(exc).__name__}: {exc}"}
        return {
            "ok": True, "ledger_index": res.get("index"), "record_hash": res.get("record_hash"),
            "idempotent": bool(res.get("idempotent")),
        }

    @staticmethod
    def _anchor(row: Mapping[str, Any]) -> dict[str, Any]:
        mp = _mainpath(row)
        if not mp:
            return {}
        return {key: mp.get(key) for key in ("ledger_index", "record_hash", "queue_id", "alert_id",
                                             "route_origin") if mp.get(key) is not None}

    def verify_evidence(self, *, event_db: str | Path | None = None,
                        alert_state_dir: str | Path | None = None) -> dict[str, Any]:
        """Hash-chain + live-DB binding + EA-08 alert row binding verification."""
        result = self.evidence_store.verify_ledger(
            event_db=event_db if event_db is not None else self.event_store.path
        )
        try:
            entries, _ = self.evidence_store.load_ledger(recover_tail=False)
        except Exception as exc:  # noqa: BLE001
            result["ok"] = False
            result.setdefault("errors", []).append({"error": "ledger_read_failed", "detail": str(exc)})
            return result
        path = None
        if alert_state_dir is not None:
            path = Path(alert_state_dir) / "alerts.jsonl"
        elif self.project_root is not None:
            path = self.project_root / "reports" / "alerts_r884" / "alerts.jsonl"
        binding = self.evidence_store.verify_alert_bindings(entries=entries, alerts_path=path)
        result["alert_bindings"] = binding
        if not binding.get("ok"):
            result["ok"] = False
            result.setdefault("errors", []).append({"error": "alert_binding_failed", "detail": binding.get("errors")})
        return result

    def _shadow_queue_item(self, queue_id: str) -> Optional[dict[str, Any]]:
        if not queue_id:
            return None
        try:
            for item in self.evidence_store.export_human_review_queue():
                if item.get("queue_id") == queue_id:
                    return item
        except Exception:  # noqa: BLE001
            return None
        return None

    def _next_ledger_index(self) -> Optional[int]:
        """Index the review's own mirror record will occupy (queue marks anchor to it)."""
        try:
            return len(self.evidence_store.load_ledger(recover_tail=False)[0])
        except Exception:  # noqa: BLE001
            return None

    @contextmanager
    def _evidence_critical(self) -> Iterator[None]:
        """Serialise predict-index -> queue mark -> mirror append (R883-P3-11).

        Hold the per-path process RLock, the evidence store's new cross-process
        ``_exclusive_store_lock`` and its own RLock (all reentrant) so no review
        in this or another process can append between ``_next_ledger_index`` and
        ``append_mirror_record``. shadow store owner added the OS file lock in
        W3-SH-13; this is the audit-review side of that handoff.
        """
        store_lock = getattr(self.evidence_store, "_lock", None)
        ledger_path = getattr(self.evidence_store, "ledger_path", None)
        path_lock = _review_ledger_lock(ledger_path) if ledger_path is not None else None
        store_root = getattr(self.evidence_store, "root", None)
        store_os_lock = _exclusive_store_lock(store_root) if store_root is not None else None
        # R2-EV-01：锁序必须与 ShadowEvidenceStore 的写入口一致
        # （`with self._lock, _exclusive_store_lock(self.root)`），否则 review 与直接
        # append 并发时 ABBA 死锁。统一为 path RLock → store._lock → 跨进程 OS 锁。
        with (path_lock or nullcontext()):
            with (store_lock or nullcontext()):
                with (store_os_lock or nullcontext()):
                    yield

    def _mark_shadow_queue_closed(self, before: Mapping[str, Any], reviewer: str, note: str,
                                  action: str) -> dict[str, Any]:
        """Mirror a human verdict onto the shadow queue item referenced by mainpath.queue_id."""
        qid = str(_mainpath(before).get("queue_id") or "")
        if not qid:
            return {"ok": True, "skipped": "no_mainpath_queue_id"}
        item = self._shadow_queue_item(qid)
        if item is None:
            return {"ok": True, "skipped": "queue_id_not_in_review_ledger_store", "queue_id": qid}
        prev = str(item.get("status") or "pending")
        try:
            r = self.evidence_store.mark_human_review_status(
                qid, "closed", reviewer, f"[review:{action}] {note}".strip()[:300],
                ledger_index=self._next_ledger_index(),
            )
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "queue_id": qid, "error": f"{type(exc).__name__}: {exc}"}
        return {"ok": bool(r.get("ok")), "queue_id": qid, "before_status": prev,
                "after_status": "closed", "error": r.get("error", "")}

    def _restore_shadow_queue(self, target_id: str, event_id: str, reviewer: str,
                              note: str) -> dict[str, Any]:
        """On undo, put the shadow queue item back to the status captured before the review."""
        qinfo: dict[str, Any] = {}
        try:
            entries, _ = self.evidence_store.load_ledger(recover_tail=False)
            for entry in entries:
                rec = entry.get("record") or {}
                if (rec.get("record_type") == REVIEW_MIRROR_TYPE
                        and rec.get("review_id") == target_id and rec.get("action") != "undo"):
                    qinfo = rec.get("shadow_queue") or {}
        except Exception:  # noqa: BLE001
            qinfo = {}
        qid = str(qinfo.get("queue_id") or "")
        if not qid:
            return {"ok": True, "skipped": "no_shadow_queue_link"}
        if qinfo.get("skipped") or qinfo.get("error"):
            return {"ok": True, "skipped": "review_did_not_close_shadow_queue", "queue_id": qid}
        item = self._shadow_queue_item(qid)
        if item is None:
            return {"ok": True, "skipped": "queue_item_not_present", "queue_id": qid}
        prev = str(qinfo.get("before_status") or "pending")
        if prev not in ("pending", "in_review", "closed"):
            prev = "pending"
        try:
            r = self.evidence_store.mark_human_review_status(
                qid, prev, reviewer, f"[review undo] {note}".strip()[:300],
                ledger_index=self._next_ledger_index(),
            )
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "queue_id": qid, "error": f"{type(exc).__name__}: {exc}"}
        return {"ok": bool(r.get("ok")), "queue_id": qid, "restored_status": prev,
                "error": r.get("error", "")}

    def _apply_review_feedback(self, before: Mapping[str, Any], after: Mapping[str, Any],
                               action: str, review_id: str, reviewer: str, note: str,
                               corrected_types: list[str]) -> dict[str, Any]:
        """G1: auto case + draft for a successful review (idempotent per review_id)."""
        if action not in _VERDICT_ACTIONS:
            return {"ok": True, "skipped": True, "reason": "not_a_correction_action"}
        if _evo is None or self.project_root is None or not self.auto_evolve:
            return {"ok": True, "skipped": True, "reason": "auto_evolve_disabled_or_no_project_root"}
        root = self.project_root
        try:
            res = _evo.record_review_case(
                root, dict(after), dict(before), action, review_id, reviewer, note, corrected_types
            )
            case = res["case"]
            case_id = str(res.get("case_id") or "")
            case_sha = case_core_digest(case)
            draft = _evo.find_feedback_draft(root, review_id=review_id, case_ids=[case_id])
            created_draft = False
            if draft is None:
                path = _evo.propose_strategy_version(
                    root, root / "configs" / "strategy_current.json",
                    str(case.get("note") or f"复核 {action}"),
                    review_id=review_id, event_id=str(after.get("event_id") or ""),
                    case_ids=[case_id], origin=_evo.REVIEW_ORIGIN, feedback_kind=action,
                )
                try:
                    version = json.loads(path.read_text(encoding="utf-8")).get("version", "")
                except (OSError, json.JSONDecodeError):
                    version = ""
                draft = {"version": version, "path": str(path), "status": "pending_human_confirmation"}
                created_draft = True
            out: dict[str, Any] = {
                "ok": True, "skipped": False, "case_id": case_id,
                "created_case": bool(res.get("created")), "case_sha256": case_sha,
                "case_path": str(res.get("memory_path") or (root / "memory" / "cases.json")),
                "draft_version": draft.get("version"), "draft_path": str(draft.get("path") or ""),
                "created_draft": created_draft,
            }
            dataset_info: Any = None
            dataset_error = ""
            if self.auto_dataset and (root / "dataset").exists():
                try:
                    import experience_dataset as _ds  # noqa: PLC0415
                    dataset_info = _ds.record_correction(root)
                except Exception as exc:  # noqa: BLE001
                    dataset_error = f"{type(exc).__name__}: {exc}"
            out["dataset"] = dataset_info
            out["dataset_error"] = dataset_error
            return out
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "skipped": False, "error": f"{type(exc).__name__}: {exc}"}

    def ensure_review_feedback(self, review_id: str) -> dict[str, Any]:
        """Idempotently (re)apply the G1 self-evolution bridge for an existing review."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM human_review_actions WHERE action_id=?", (str(review_id),)
            ).fetchone()
        if row is None:
            raise ValueError("找不到该复核记录")
        action = dict(row)
        if action.get("undone_at"):
            return {"ok": True, "skipped": True, "reason": "review_was_undone"}
        before = json.loads(action.get("before_json") or "{}")
        after = json.loads(action.get("after_json") or "{}")
        corrected: list[str] = []
        if action.get("action") == "change-types":
            try:
                corrected = list(json.loads(after.get("finding_json") or "{}").get("reviewed_risk_types") or [])
            except (TypeError, ValueError, json.JSONDecodeError):
                corrected = []
            if not corrected and after.get("risk_type"):
                corrected = [after["risk_type"]]
        return self._apply_review_feedback(
            before, after, str(action.get("action") or ""), str(review_id),
            str(action.get("reviewer") or ""), str(action.get("note") or ""), corrected,
        )

    def mirror_feedback(self, *, feedback_id: str, case_id: str = "", sample_id: str = "",
                        report_id: str = "", original_risk_type: str = "",
                        correct_risk_type: Any = "", correct_severity: Any = "",
                        note: str = "", reviewer: str = "", draft_version: str = "",
                        draft_path: str = "", review_id: str = "",
                        extra: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        """G2: append a mirror for a manual /api/feedback correction."""
        case_sha = ""
        if self.project_root is not None and case_id:
            try:
                cases = json.loads(
                    (self.project_root / "memory" / "cases.json").read_text(encoding="utf-8")
                )
                for item in cases:
                    if isinstance(item, dict) and item.get("case_id") == case_id:
                        case_sha = case_core_digest(item)
                        break
            except (OSError, json.JSONDecodeError):
                pass
        record: dict[str, Any] = {
            "record_type": FEEDBACK_MIRROR_TYPE,
            "schema": "feedback-evidence-mirror-v1",
            "feedback_id": feedback_id, "case_id": case_id, "case_sha256": case_sha,
            "sample_id": sample_id, "report_id": report_id,
            "original_risk_type": original_risk_type,
            "correct_risk_type": "" if correct_risk_type is None else str(correct_risk_type),
            "correct_severity": "" if correct_severity is None else str(correct_severity),
            "note": note, "reviewer": reviewer,
            "draft_version": draft_version, "draft_path": str(draft_path or ""),
            "review_id": review_id,
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        if extra:
            record.update(dict(extra))
        return self._append_mirror(record)

    def record_draft_withdrawal(self, version: str, reviewer: str, reason: str = "") -> dict[str, Any]:
        """G2/G3: mirror an /api/rollback withdrawal of a feedback draft into the ledger."""
        root = self.project_root
        if root is None:
            return {"ok": True, "skipped": True, "reason": "no_project_root"}
        path = root / "versions" / f"strategy_{version}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return {"ok": False, "error": f"draft_unreadable:{exc}"}
        entry = next((e for e in (data.get("change_log") or [])
                      if isinstance(e, dict) and e.get("to") == version), {})
        review_id = str(entry.get("review_id") or "")
        feedback_id = str(entry.get("feedback_id") or "")
        case_ids = list(entry.get("case_ids") or [])
        if not review_id and not feedback_id and not case_ids:
            return {"ok": True, "skipped": True, "reason": "not_a_feedback_draft"}
        record = {
            "record_type": REVIEW_MIRROR_TYPE,
            "schema": "review-evidence-mirror-v1",
            "action": "withdraw",
            "review_id": "", "event_id": str(entry.get("event_id") or ""),
            "feedback_id": feedback_id, "withdrawn_review_id": review_id,
            "draft_version": version, "case_ids": case_ids,
            "reviewer": reviewer, "note": reason or f"/api/rollback 撤回反馈草案 {version}",
            "reviewed_at": _now(),
            "origin": str(entry.get("origin") or ""),
            "note_text": "post-hoc mirror of a feedback draft withdrawal into the hash-chained evidence ledger",
        }
        return self._append_mirror(record)

    # ------------------------------------------------------------ review writeback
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
        with self._evidence_critical():
        # R2-EV-02：SQLite 事务提交与 mirror 追加必须同一临界区（否则并发旧 mirror 后写导致 verify 失败）
            with self._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
                if row is None:
                    return None
                before = dict(row)
                after = dict(before)
                # r896 PREFS-08: a resolved disposition is terminal for submit too.
                # The UI path updates events directly and does not go through
                # EventStore.review_event, so enforce the same guard here. Notes and
                # undo remain allowed; undo is the supported way to reopen.
                if normalized != "note" and str(before.get("status") or "").strip().lower() == "resolved":
                    raise ValueError(
                        "事件已处置（resolved），不能再 confirm/reject/change-types；"
                        "请先撤销上次复核（undo）或重开后再操作"
                    )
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

            # ---- r841: post-commit bridge (never half-written inside the SQLite txn) ----
            feedback: dict[str, Any] = {"ok": True, "skipped": True, "reason": "note_only"}
            shadow_queue: dict[str, Any] = {"ok": True, "skipped": "note_only"}
            with self._evidence_critical():
                if normalized != "note":
                    feedback = self._apply_review_feedback(
                        before, after, normalized, review_id, reviewer, note, corrected_types
                    )
                    try:
                        shadow_queue = self._mark_shadow_queue_closed(before, reviewer, note, normalized)
                    except Exception as exc:  # noqa: BLE001
                        shadow_queue = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
                record = {
                    "record_type": REVIEW_MIRROR_TYPE,
                    "schema": "review-evidence-mirror-v1",
                    "action": normalized,
                    "review_id": review_id, "event_id": event_id,
                    "sample_id": after.get("sample_id"), "report_id": after.get("report_id"),
                    "reviewer": reviewer, "note": note, "reviewed_at": reviewed_at,
                    "before_sha256": row_state_digest(before), "after_sha256": row_state_digest(after),
                    "before_status": before.get("status"), "after_status": after.get("status"),
                    "before_risk_type": before.get("risk_type"), "after_risk_type": after.get("risk_type"),
                    "reviewed_risk_types": list(corrected_types),
                    "evidence_anchor": self._anchor(before),
                    "feedback": feedback,
                    "shadow_queue": shadow_queue,
                    "note_text": "post-hoc mirror of a human review action into the hash-chained evidence ledger",
                }
                evidence = self._append_mirror(record)
        result: dict[str, Any] = {
            "event": self.event_store.get_event(event_id), "review_id": review_id,
            "action": normalized, "self_evolution": feedback,
            "shadow_queue": shadow_queue, "evidence": evidence,
        }
        if normalized == "change-types":
            result["reviewed_risk_types"] = corrected_types
        return result

    def resolve(self, event_id: str, reviewer: Any, note: Any = "", resolution: Any = "") -> Optional[dict[str, Any]]:
        """Disposition (resolve) via EventStore, mirrored into the same evidence ledger (r841 G2)."""
        with self._evidence_critical():
        # R2-EV-02：SQLite 事务提交与 mirror 追加必须同一临界区（否则并发旧 mirror 后写导致 verify 失败）
            with self._connect() as conn:
                row = conn.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()
            if row is None:
                return None
            before = dict(row)
            after_event = self.event_store.review_event(
                event_id, "resolve", reviewer, note, resolution
            )
            if after_event is None:
                return None
            with self._connect() as conn:
                raw_after = conn.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()
                latest = conn.execute(
                    "SELECT * FROM event_reviews WHERE event_id=? ORDER BY reviewed_at DESC, rowid DESC LIMIT 1",
                    (event_id,),
                ).fetchone()
            after = dict(raw_after) if raw_after is not None else {
                column: after_event.get(column) for column in EVENT_COLUMNS
            }
            review_id = str(latest["review_id"]) if latest is not None else ""
            reviewed_at = str(latest["reviewed_at"]) if latest is not None else _now()
            reviewer_text = str(latest["reviewer"]) if latest is not None else str(reviewer or "").strip()
            note_text = str(latest["review_note"]) if latest is not None else str(note or "").strip()
            # r841: keep the unified human_review_actions audit row for resolve too, so the
            # ledger mirror is covered by the same before/after digest + coverage checks
            # (and resolve becomes undoable through the same path).
            action_row_error = ""
            try:
                with self._connect() as conn:
                    conn.execute(
                        "INSERT OR IGNORE INTO human_review_actions (action_id,event_id,action,reviewer,note,"
                        "before_json,after_json,created_at) VALUES (?,?,?,?,?,?,?,?)",
                        (review_id, event_id, "resolve", reviewer_text, note_text,
                         self._row_json(before), self._row_json(after), reviewed_at),
                    )
            except Exception as exc:  # noqa: BLE001
                action_row_error = f"{type(exc).__name__}: {exc}"
            with self._evidence_critical():
                shadow_queue = self._mark_shadow_queue_closed(before, reviewer_text, note_text, "resolve")
                record = {
                    "record_type": REVIEW_MIRROR_TYPE,
                    "schema": "review-evidence-mirror-v1",
                    "action": "resolve",
                    "review_id": review_id, "event_id": event_id,
                    "sample_id": after.get("sample_id"), "report_id": after.get("report_id"),
                    "reviewer": reviewer_text, "note": note_text, "reviewed_at": reviewed_at,
                    "before_sha256": row_state_digest(before), "after_sha256": row_state_digest(after),
                    "before_status": before.get("status"), "after_status": after.get("status"),
                    "before_risk_type": before.get("risk_type"), "after_risk_type": after.get("risk_type"),
                    "resolution": str(resolution or ""),
                    "evidence_anchor": self._anchor(before),
                    "feedback": {"ok": True, "skipped": True, "reason": "resolve_is_disposition_not_correction"},
                    "shadow_queue": shadow_queue,
                    "note_text": "post-hoc mirror of a human disposition action into the hash-chained evidence ledger",
                }
                evidence = self._append_mirror(record)
        return {"event": after_event, "review_id": review_id, "action": "resolve",
                "shadow_queue": shadow_queue, "evidence": evidence,
                "action_row_error": action_row_error}

    def undo(self, event_id: str, reviewer: Any, note: Any = "", review_id: Any = "") -> Optional[dict[str, Any]]:
        """Undo only the latest audit entry, never a review superseded by another action.

        r841 G3: the undo cascades to the review's case(s) / draft(s) / shadow queue
        state and appends an undo mirror to the evidence ledger.
        """
        reviewer = _review_text(reviewer, "复核人", 50, required=True)
        note = _review_text(note, "撤销说明", 500)
        requested_id = str(review_id or "").strip()
        undone_at = _now()
        undo_review_id = "rev_" + uuid.uuid4().hex[:24]
        with self._evidence_critical():
        # R2-EV-02：SQLite 事务提交与 mirror 追加必须同一临界区（否则并发旧 mirror 后写导致 verify 失败）
            with self._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                exists = conn.execute("SELECT 1 FROM events WHERE event_id=?", (event_id,)).fetchone()
                if exists is None:
                    return None
                # r896 HR-01: undo rows are audit history, not an undoable review.
                # Pick the latest non-undo event_reviews row whose action row has not
                # already been undone. This lets successive undo walk the remaining
                # effective reviews instead of getting stuck on the last undo row.
                latest = None
                for review_row in conn.execute(
                    "SELECT review_id FROM event_reviews WHERE event_id=? AND action<>'undo' "
                    "ORDER BY reviewed_at DESC, rowid DESC", (event_id,),
                ).fetchall():
                    action_row = conn.execute(
                        "SELECT undone_at FROM human_review_actions WHERE action_id=?",
                        (review_row["review_id"],),
                    ).fetchone()
                    if action_row is None:
                        # Legacy event_reviews row without an action snapshot: keep it
                        # as the latest barrier (old behaviour) instead of skipping it.
                        latest = review_row
                        break
                    if action_row["undone_at"]:
                        continue
                    latest = review_row
                    break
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
                current_row = conn.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()
                current = dict(current_row) if current_row is not None else dict(before)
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
            restored_row = {column: before.get(column) for column in EVENT_COLUMNS}

            # ---- r841 G3 cascade (post-commit; failures are reported, not hidden) ----
            cascade: dict[str, Any] = {"cases": [], "drafts": [], "error": ""}
            if _evo is not None and self.project_root is not None and self.auto_evolve:
                try:
                    w = _evo.withdraw_review_feedback(
                        self.project_root, review_id=target_id, reviewer=reviewer,
                        note=note, undo_review_id=undo_review_id,
                    )
                    cascade = {"cases": w.get("cases", []), "drafts": w.get("drafts", []), "error": ""}
                except Exception as exc:  # noqa: BLE001
                    cascade = {"cases": [], "drafts": [], "error": f"{type(exc).__name__}: {exc}"}
            shadow_queue: dict[str, Any] = {"ok": True, "skipped": True}
            with self._evidence_critical():
                try:
                    shadow_queue = self._restore_shadow_queue(target_id, event_id, reviewer, note)
                except Exception as exc:  # noqa: BLE001
                    shadow_queue = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
                record = {
                    "record_type": REVIEW_MIRROR_TYPE,
                    "schema": "review-evidence-mirror-v1",
                    "action": "undo",
                    "review_id": undo_review_id, "undone_review_id": target_id, "event_id": event_id,
                    "sample_id": restored_row.get("sample_id"), "report_id": restored_row.get("report_id"),
                    "reviewer": reviewer, "note": note, "reviewed_at": undone_at,
                    "before_sha256": row_state_digest(current), "after_sha256": row_state_digest(restored_row),
                    "before_status": current.get("status"), "after_status": restored_row.get("status"),
                    "before_risk_type": current.get("risk_type"), "after_risk_type": restored_row.get("risk_type"),
                    "undo_of_action": action["action"], "undo_of_reviewer": action["reviewer"],
                    "withdrawn_cases": cascade.get("cases", []),
                    "withdrawn_drafts": [
                        {"version": d.get("version"), "path": d.get("path"),
                         "already_withdrawn": d.get("already_withdrawn", False)}
                        for d in cascade.get("drafts", [])
                    ],
                    "cascade_error": cascade.get("error", ""),
                    "evidence_anchor": self._anchor(restored_row),
                    "shadow_queue": shadow_queue,
                    "note_text": "post-hoc mirror of a human review undo + cascade into the hash-chained evidence ledger",
                }
                evidence = self._append_mirror(record)
        return {
            "event": self.event_store.get_event(event_id), "review_id": undo_review_id,
            "undone_review_id": target_id, "cascade": cascade,
            "shadow_queue": shadow_queue, "evidence": evidence,
        }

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
        evidence_brief: dict[str, Any]
        try:
            ev = self.verify_evidence()
            rb = ev.get("review_bindings") or {}
            evidence_brief = {
                "ok": bool(ev.get("ok")),
                "ledger_records": ev.get("n_records"),
                "head_hash": ev.get("head_hash"),
                "review_mirrors": rb.get("review_mirrors"),
                "feedback_mirrors": rb.get("feedback_mirrors"),
                "first_bad_index": ev.get("first_bad_index"),
                "errors": (ev.get("errors") or [])[:5],
            }
        except Exception as exc:  # noqa: BLE001
            evidence_brief = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        return {"records": records, "count": len(records),
                "summary": {"by_action": dict(Counter(row["action"] for row in records)),
                            "undone": sum(row["undone"] for row in records),
                            "effective": sum(row["effective"] for row in records)},
                "evidence": evidence_brief}


__all__ = ["HumanReviewLoop", "REVIEW_ACTIONS"]

"""SQLite 事件库：报告 findings 的可追查事件与人工复核记录。"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


EVENT_COLUMNS = (
    "event_id", "report_id", "sample_id", "risk_type", "severity", "status",
    "evidence", "bbox", "track_id", "created_at", "reviewer", "review_note", "resolution",
    "finding_json", "reviewed_at",
)
SEVERITIES = {"low", "medium", "high", "uncertain"}
STATUSES = {
    "pending", "candidate", "analyzed", "confirmed", "uncertain",
    "warning", "rejected", "simulated", "resolved",
}
REVIEW_ACTIONS = {"confirm": "confirmed", "reject": "rejected", "resolve": "resolved"}


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def report_id_for_path(path: Path, sessions_dir: Path, data: Optional[Dict[str, Any]] = None) -> str:
    """新报告使用唯一目录名；旧报告用相对路径散列，避免同名样本互相覆盖。"""
    data = data or {}
    explicit = str(data.get("report_id") or "").strip()
    if explicit:
        return explicit
    sample_id = str(data.get("sample_id") or path.stem.removesuffix("_report"))
    if path.parent != sessions_dir and path.parent.name.endswith("_" + sample_id):
        return path.parent.name
    relative = path.relative_to(sessions_dir).as_posix()
    return "legacy_" + hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]


def _text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _bbox(value: Any) -> Optional[List[float]]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        box = [float(v) for v in value]
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in box):
        return None
    x1, y1, x2, y2 = box
    return box if x2 > x1 and y2 > y1 else None


def _review_text(value: Any, label: str, limit: int, required: bool = False) -> str:
    text = _text(value).strip()
    if required and not text:
        raise ValueError(f"{label}不能为空")
    if len(text) > limit:
        raise ValueError(f"{label}不能超过 {limit} 个字符")
    if any(ord(ch) < 32 and ch not in "\n\r\t" for ch in text):
        raise ValueError(f"{label}包含非法控制字符")
    return text


def _identifier(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _detection_link(finding: Dict[str, Any]):
    """优先使用 finding 直连字段，其次从常见检测结果容器取第一组有效坐标。"""
    direct_box = _bbox(finding.get("bbox") or finding.get("bbox_xyxy") or finding.get("xyxy"))
    direct_track = (_identifier(finding.get("track_id")) or _identifier(finding.get("tracker_id"))
                    or _identifier(finding.get("track")))
    direct_instance = _identifier(finding.get("instance_id")) or _identifier(finding.get("item_id"))
    if direct_box is not None or direct_track or direct_instance:
        return direct_box, direct_track or direct_instance, direct_instance

    containers = []
    for key in ("detection", "source_detection", "matched_detection", "primary_detection", "object"):
        value = finding.get(key)
        if isinstance(value, dict):
            containers.append(value)
    for key in ("detections", "source_detections", "matched_detections", "objects"):
        value = finding.get(key)
        if isinstance(value, list):
            containers.extend(item for item in value if isinstance(item, dict))
    for key in ("fusion", "arbitration", "rule_facts"):
        value = finding.get(key)
        if isinstance(value, dict):
            for nested_key in ("detection", "source_detection", "matched_detection", "visual_finding"):
                nested = value.get(nested_key)
                if isinstance(nested, dict):
                    containers.append(nested)
                elif isinstance(nested, list):
                    containers.extend(item for item in nested if isinstance(item, dict))
    chain = finding.get("evidence_chain")
    if isinstance(chain, list):
        containers.extend(
            entry["value"] for entry in chain
            if isinstance(entry, dict) and isinstance(entry.get("value"), dict)
        )
    for detection in containers:
        box = _bbox(detection.get("bbox") or detection.get("bbox_xyxy") or detection.get("xyxy"))
        track = _identifier(detection.get("track_id")) or _identifier(detection.get("tracker_id"))
        instance = (_identifier(detection.get("instance_id")) or _identifier(detection.get("item_id"))
                    or _identifier(detection.get("id")))
        if box is not None or track or instance:
            return box, track or instance, instance
    return None, "", ""


def _finding_signature(finding: Dict[str, Any]) -> str:
    """Return stable finding content without mutable status/evidence fields."""
    box, track_id, instance_id = _detection_link(finding)
    return json.dumps({
        "risk_type": _text(finding.get("risk_type"), "unknown"),
        "source_image": _text(finding.get("source_image")),
        "location": _text(finding.get("location")),
        "time_range": _text(finding.get("time_range")),
        "bbox": box,
        "track_id": track_id,
        "instance_id": instance_id,
        "rule_id": _text(finding.get("rule_id")),
    }, ensure_ascii=False, sort_keys=True, default=str)


def _finding_identity(finding: Dict[str, Any]) -> str:
    """Prefer an explicit finding ID; otherwise use the stable content signature."""
    return _identifier(finding.get("finding_id")) or _finding_signature(finding)


class EventStore:
    """每个操作独立连接 SQLite，避免 Flask 多线程共享连接。"""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # R12-SRV-01：sync_reports 的 stat→read→import 与 final import 必须同一临界区，
        # 否则读过旧报告的在途 sync 会在 final 导入之后把已豁免的 finding 写回。
        self._import_lock = threading.RLock()
        self._synced_mtimes: Dict[Path, int] = {}
        with self._connect() as conn:
            self._ensure_schema(conn)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=10)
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

    @staticmethod
    def _ensure_schema(conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                report_id TEXT NOT NULL DEFAULT '',
                sample_id TEXT NOT NULL,
                risk_type TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'uncertain',
                status TEXT NOT NULL DEFAULT 'pending',
                evidence TEXT NOT NULL DEFAULT '',
                bbox TEXT,
                track_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                reviewer TEXT NOT NULL DEFAULT '',
                review_note TEXT NOT NULL DEFAULT '',
                resolution TEXT NOT NULL DEFAULT '',
                finding_json TEXT NOT NULL DEFAULT '{}',
                reviewed_at TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS event_reviews (
                review_id TEXT PRIMARY KEY,
                event_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                reviewer TEXT NOT NULL,
                review_note TEXT NOT NULL DEFAULT '',
                resolution TEXT NOT NULL DEFAULT '',
                reviewed_at TEXT NOT NULL,
                FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE
            )
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(events)")}
        # 兼容早期事件库：逐列补齐，不删除已有复核数据。
        for name, ddl in (
            ("report_id", "TEXT NOT NULL DEFAULT ''"),
            ("finding_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("reviewed_at", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in columns:
                conn.execute(f"ALTER TABLE events ADD COLUMN {name} {ddl}")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_status ON events(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_sample ON events(sample_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_report ON events(report_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_event_reviews_event ON event_reviews(event_id)")

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        item = dict(row)
        try:
            item["bbox"] = json.loads(item["bbox"]) if item.get("bbox") else None
        except (TypeError, json.JSONDecodeError):
            item["bbox"] = None
        try:
            item["finding"] = json.loads(item.get("finding_json") or "{}")
        except (TypeError, json.JSONDecodeError):
            item["finding"] = {}
        return item

    def import_report(
        self,
        report: Dict[str, Any],
        report_id: str = "",
        report_path: Optional[Path] = None,
        sessions_dir: Optional[Path] = None,
    ) -> int:
        """按 report_id + finding 稳定身份幂等导入；已有人工复核不会被覆盖。"""
        with self._import_lock:
            return self._import_report_impl(report, report_id, report_path, sessions_dir)

    def _import_report_impl(
        self,
        report: Dict[str, Any],
        report_id: str = "",
        report_path: Optional[Path] = None,
        sessions_dir: Optional[Path] = None,
    ) -> int:
        if not isinstance(report, dict):
            return 0
        sample_id = _text(report.get("sample_id"), "unknown")
        if not report_id and report_path is not None and sessions_dir is not None:
            report_id = report_id_for_path(report_path, sessions_dir, report)
        report_id = report_id or sample_id
        findings = report.get("findings") or []
        if not isinstance(findings, list):
            return 0
        created_at = _text(report.get("generated_at")) or _now()
        rows = []
        signatures = {}
        for finding in findings:
            if not isinstance(finding, dict):
                continue
            identity = _finding_identity(finding)
            event_id = "evt_" + uuid.uuid5(
                uuid.NAMESPACE_URL, f"lab-safety-event:{report_id}:{identity}"
            ).hex[:24]
            signatures[event_id] = _finding_signature(finding)
            severity = _text(finding.get("severity"), "uncertain")
            status = _text(finding.get("status"), "pending")
            box, track_id, _instance_id = _detection_link(finding)
            rows.append((
                event_id,
                report_id,
                sample_id,
                _text(finding.get("risk_type"), "unknown"),
                severity if severity in SEVERITIES else "uncertain",
                status if status in STATUSES else "pending",
                _text(finding.get("evidence")),
                json.dumps(box) if box is not None else None,
                track_id,
                _text(finding.get("created_at"), created_at),
                json.dumps(finding, ensure_ascii=False, sort_keys=True, default=str),
            ))
        # R11-SRV-01：即使 rows 为空也要走 reconcile（见下），不能直接 return
        with self._connect() as conn:
            existing = {
                row["event_id"]: row
                for row in conn.execute(
                    "SELECT event_id, reviewer, reviewed_at, finding_json FROM events WHERE report_id = ?",
                    (report_id,),
                )
            }
            for row in rows:
                old = existing.get(row[0])
                if old is None:
                    continue
                has_review = conn.execute(
                    "SELECT 1 FROM event_reviews WHERE event_id = ? LIMIT 1", (row[0],)
                ).fetchone()
                if not (old["reviewer"] or old["reviewed_at"] or has_review):
                    continue
                try:
                    old_finding = json.loads(old["finding_json"] or "{}")
                except (TypeError, json.JSONDecodeError):
                    old_finding = {}
                if not isinstance(old_finding, dict):
                    old_finding = {}
                if _finding_signature(old_finding) != signatures[row[0]]:
                    raise ValueError(f"已复核事件的 finding 身份发生变化：{row[0]}")
            cursor = conn.executemany(
                """
                INSERT INTO events
                    (event_id, report_id, sample_id, risk_type, severity, status,
                     evidence, bbox, track_id, created_at, finding_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    report_id = excluded.report_id,
                    sample_id = excluded.sample_id,
                    risk_type = excluded.risk_type,
                    severity = excluded.severity,
                    status = excluded.status,
                    evidence = excluded.evidence,
                    bbox = excluded.bbox,
                    track_id = excluded.track_id,
                    created_at = excluded.created_at,
                    finding_json = excluded.finding_json
                WHERE COALESCE(events.reviewer, '') = ''
                  AND COALESCE(events.reviewed_at, '') = ''
                  AND NOT EXISTS (
                      SELECT 1 FROM event_reviews WHERE event_id = events.event_id
                  )
                """,
                rows,
            )
            # executemany 的 rowcount 只计真正 INSERT/UPDATE 的行；已复核行被
            # 上面 WHERE 守卫跳过时不计入（PREFS-09：不再把 skipped 当 imported）。
            changed = cursor.rowcount
            # R11-SRV-01：本次 report 的 findings 是权威集合 → 删除该 report 下已不在
            # 当前 findings、且未经人工复核的旧事件（并发 sync_reports 可能读过豁免前的原始报告）
            keep = {row[0] for row in rows}
            for eid in [e for e in existing if e not in keep]:
                old = existing[eid]
                has_review = conn.execute(
                    "SELECT 1 FROM event_reviews WHERE event_id = ? LIMIT 1", (eid,)
                ).fetchone()
                if old["reviewer"] or old["reviewed_at"] or has_review:
                    continue
                conn.execute("DELETE FROM events WHERE event_id = ?", (eid,))
        return int(changed) if changed is not None and changed >= 0 else len(rows)

    def sync_reports(self, sessions_dir: Path) -> int:
        """启动/显式同步时按 mtime 增量导入；损坏报告跳过，下次仍可重试。"""
        if not sessions_dir.exists():
            return 0
        imported = 0
        with self._import_lock:  # R12-SRV-01：整个 stat→read→import 串行化
            for path in sessions_dir.rglob("*_report.json"):
                try:
                    mtime = path.stat().st_mtime_ns
                except OSError:
                    continue
                if self._synced_mtimes.get(path) == mtime:
                    continue
                try:
                    report = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                imported += self.import_report(report, report_path=path, sessions_dir=sessions_dir)
                self._synced_mtimes[path] = mtime
        return imported

    def list_events(
        self,
        status: str = "",
        sample_id: str = "",
        severity: str = "",
        query: str = "",
        review_queue: bool = False,
        limit: int = 200,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        clauses, params = [], []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if sample_id:
            clauses.append("sample_id = ?")
            params.append(sample_id)
        if severity:
            clauses.append("severity = ?")
            params.append(severity)
        if query:
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            clauses.append("sample_id LIKE ? ESCAPE '\\'")
            params.append(f"%{escaped}%")
        if review_queue:
            clauses.append("reviewer = '' AND status NOT IN ('rejected', 'resolved')")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        limit = max(1, min(int(limit), 1000))
        offset = max(0, int(offset))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events" + where + " ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?",
                (*params, limit, offset),
            ).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def count_events(
        self,
        status: str = "",
        sample_id: str = "",
        severity: str = "",
        query: str = "",
        review_queue: bool = False,
    ) -> int:
        """r896 UI3-16：与 list_events 同筛选条件的 total（不受 limit/offset 截断）。"""
        clauses, params = [], []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if sample_id:
            clauses.append("sample_id = ?")
            params.append(sample_id)
        if severity:
            clauses.append("severity = ?")
            params.append(severity)
        if query:
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            clauses.append("sample_id LIKE ? ESCAPE '\\'")
            params.append(f"%{escaped}%")
        if review_queue:
            clauses.append("reviewer = '' AND status NOT IN ('rejected', 'resolved')")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM events" + where, params).fetchone()
        return int(row[0] if row is not None else 0)

    def count_duty_alerts(self) -> int:
        """R2-DUTY-01：与 UI dutyAlertEvent 同口径的全库 SQL 计数，不分页/不筛选。"""
        needs_review = """(
            json_type(finding_json, '$.needs_human_review') = 'true'
            OR (json_type(finding_json, '$.needs_human_review') IN ('integer', 'real')
                AND json_extract(finding_json, '$.needs_human_review') != 0)
            OR (json_type(finding_json, '$.needs_human_review') = 'text'
                AND json_extract(finding_json, '$.needs_human_review') != '')
            OR json_type(finding_json, '$.needs_human_review') IN ('array', 'object')
        )"""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM events WHERE severity IN ('high', 'uncertain') "
                "OR status = 'uncertain' OR (json_valid(finding_json) AND " + needs_review + ")"
            ).fetchone()
        return int(row[0] if row is not None else 0)

    def get_event(self, event_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
            if row is None:
                return None
            reviews = conn.execute(
                "SELECT * FROM event_reviews WHERE event_id = ? ORDER BY reviewed_at, rowid",
                (event_id,),
            ).fetchall()
        item = self._row_to_dict(row)
        item["reviews"] = [dict(review) for review in reviews]
        return item

    def review_event(
        self,
        event_id: str,
        action: str,
        reviewer: str,
        note: str = "",
        resolution: str = "",
    ) -> Optional[Dict[str, Any]]:
        if action not in REVIEW_ACTIONS:
            raise ValueError("处置动作必须是 confirm / reject / resolve")
        reviewer = _review_text(reviewer, "复核人", 50, required=True)
        note = _review_text(note, "复核说明", 500)
        resolution = _review_text(resolution, "处置记录", 500, required=action == "resolve")
        reviewed_at = _now()
        review_id = "rev_" + uuid.uuid4().hex[:24]
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
            if row is None:
                return None
            if row["status"] == "resolved" and action != "resolve":
                # PREFS-08：直接 API 也把 resolved 视为终态；要改判须由上层先撤销。
                raise ValueError("事件已处置（resolved），不能再 confirm/reject；请先撤销上次复核")
            conn.execute(
                """
                INSERT INTO event_reviews
                    (review_id, event_id, action, status, reviewer, review_note, resolution, reviewed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (review_id, event_id, action, REVIEW_ACTIONS[action], reviewer, note, resolution, reviewed_at),
            )
            conn.execute(
                """
                UPDATE events
                SET status = ?, reviewer = ?, review_note = ?, reviewed_at = ?,
                    resolution = CASE WHEN ? = 'resolve' THEN ? ELSE resolution END
                WHERE event_id = ?
                """,
                (REVIEW_ACTIONS[action], reviewer, note, reviewed_at, action, resolution, event_id),
            )
        return self.get_event(event_id)

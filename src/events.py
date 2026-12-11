"""SQLite 事件库：报告 findings 的可追查事件与人工复核记录。"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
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
    "rejected", "simulated", "resolved",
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


class EventStore:
    """每个操作独立连接 SQLite，避免 Flask 多线程共享连接。"""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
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
        """按 report_id + finding 序号幂等导入；已有人工复核不会被覆盖。"""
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
        for index, finding in enumerate(findings):
            if not isinstance(finding, dict):
                continue
            event_id = "evt_" + uuid.uuid5(
                uuid.NAMESPACE_URL, f"lab-safety-event:{report_id}:{index}"
            ).hex[:24]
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
        if not rows:
            return 0
        with self._connect() as conn:
            conn.executemany(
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
                    evidence = excluded.evidence,
                    bbox = excluded.bbox,
                    track_id = excluded.track_id,
                    created_at = excluded.created_at,
                    finding_json = excluded.finding_json
                """,
                rows,
            )
        return len(rows)

    def sync_reports(self, sessions_dir: Path) -> int:
        """启动/显式同步时按 mtime 增量导入；损坏报告跳过，下次仍可重试。"""
        if not sessions_dir.exists():
            return 0
        imported = 0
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
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events" + where + " ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
        return [self._row_to_dict(row) for row in rows]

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

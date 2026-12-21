"""Local-only accuracy estimation from the user's *own* review feedback (r890).

What this module answers
------------------------
"用我自己做出来的反馈，在本地估算这套配置的自动判定有多准。"  It is an
opt-in, local-only, descriptive estimate -- **not** an independent acceptance
test and **not** a recall measurement.

Privacy contract (see docs/PRIVACY_r890.md)
-------------------------------------------
* **Opt-in only.**  ``configs/ux_preferences.json`` -> ``accuracy_optin``
  (default ``false``).  :func:`is_optin` returns ``True`` only for an explicit
  boolean ``True``; missing / malformed preferences fail closed.  While the
  switch is off, :func:`estimate_accuracy` returns ``None`` *before* touching
  the review database or writing an estimate.
* **Local only.**  Standard library only (json / sqlite3 / argparse / ...).
  This file imports no HTTP client, no socket, no telemetry, no webhook.  It
  reads ``reports/events.sqlite3`` through a SQLite ``mode=ro`` URI and writes
  one local JSON file (``reports/accuracy_estimates_r890.json`` by default).
  Nothing is uploaded, and the estimator never calls a model API.
* **Honest scope.**  Only findings a human actually reviewed are counted.
  Undone reviews, ``note`` / ``resolve`` actions, simulated demo events and
  automated reviewers are excluded.  Unreviewed findings and missed detections
  (risks the model never reported) cannot be estimated from this data.

Method (transparent, reproducible)
----------------------------------
For every event with an effective human verdict:

* ``confirm``      -> confirmed            (the auto finding was accepted)
* ``reject``       -> rejected             (false alarm / not a real finding)
* ``change-types`` -> changed_type         (wrong risk type)

``auto_precision = confirmed / n_reviewed`` and
``correction_rate = (rejected + changed_type) / n_reviewed``.
Both are proportions; 95% Wilson score intervals are reported overall and per
model-reported risk type (the type the model *originally* reported, taken from
``before_json.risk_type`` for ``change-types``).  n < 10 is flagged
"样本太少，仅供参考".

Public API
----------
``is_optin(prefs=None, *, path=None)`` -> bool
``set_optin(enabled, *, path=None)`` -> dict (atomic patch of ux_preferences)
``wilson_interval(successes, n, *, level=0.95)`` -> dict | None
``compute_estimate(records, *, min_n=10, level=0.95)`` -> dict  (pure)
``load_reviewed_records(db_path, *, include_simulated=False)`` -> (records, diag)
``inspect_sources(project_root=None, ...)`` -> dict  (what local feedback exists)
``estimate_accuracy(prefs=None, *, db_path=None, output_path=None, ...)`` -> dict | None
``write_estimate(result, output_path=None)`` / ``load_estimate(...)``
``disabled_status(...)`` (opt-out marker, no metrics) / ``describe_result(result)``
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import NormalDist
from typing import Any, Iterable, Mapping, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PREFS_PATH = PROJECT_ROOT / "configs" / "ux_preferences.json"
DEFAULT_DB_PATH = PROJECT_ROOT / "reports" / "events.sqlite3"
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "reports" / "accuracy_estimates_r890.json"
DEFAULT_CASES_PATH = PROJECT_ROOT / "memory" / "cases.json"
DEFAULT_LEDGER_DIR = PROJECT_ROOT / "reports" / "review_ledger"

SCHEMA = "accuracy-estimate-r890-v1"
OPTIN_KEY = "accuracy_optin"
MIN_N = 10
CI_LEVEL = 0.95

CONFIRMED = "confirmed"
REJECTED = "rejected"
CHANGED_TYPE = "changed_type"
OUTCOMES = (CONFIRMED, REJECTED, CHANGED_TYPE)

NOTE = (
    "本地估算、非独立验收：仅基于本机已人工复核的自动判定；未复核样本与漏报不在分母内，"
    "不能当作模型泛化准确率或验收结论。"
)
MISSED_REASON = (
    "未被模型报告的风险无法从未复核数据估计；本估算只覆盖已被人工复核的自动判定，"
    "不包含漏报率/召回率。"
)
SAMPLE_WARNING_TEXT = "样本太少，仅供参考"
NO_SAMPLE_TEXT = "尚无已复核样本，无法估算"

_VERDICT_ACTIONS = {
    "confirm": CONFIRMED,
    "reject": REJECTED,
    "change-types": CHANGED_TYPE,
    "change_type": CHANGED_TYPE,
    "change-type": CHANGED_TYPE,
    "change_types": CHANGED_TYPE,
}
_NON_VERDICT_ACTIONS = {"note", "resolve"}

# A reviewer name that is clearly a machine/automation, not a person.  Empty
# names are treated the same way (fail closed: not counted as human review).
_AUTO_REVIEWER_EXACT = {
    "auto", "auto_dev_loop", "auto_review", "auto-review", "auto_reviewer",
    "system", "model", "llm", "bot", "machine", "script",
}
_AUTO_REVIEWER_PREFIXES = ("auto_", "auto-", "auto:", "system_", "system-", "bot_", "llm_", "model_", "script_")


# --------------------------------------------------------------------------- helpers
def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _resolved(path: Any) -> Path:
    return Path(path).expanduser().resolve()


def _display_path(path: Any, root: Optional[Path] = None) -> str:
    """Project-relative POSIX path when possible; never used for network/URL."""
    p = Path(path)
    try:
        return p.resolve().relative_to((root or PROJECT_ROOT).resolve()).as_posix()
    except (ValueError, OSError):
        return p.as_posix()


def _round6(value: Optional[float]) -> Optional[float]:
    return None if value is None else round(float(value), 6)


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _norm_action(value: Any) -> str:
    return _text(value).lower().replace(" ", "-")


def _is_auto_reviewer(value: Any) -> bool:
    """True for empty / obvious automation reviewer names (case-insensitive)."""
    low = _text(value).lower()
    if not low or low in _AUTO_REVIEWER_EXACT:
        return True
    return low.startswith(_AUTO_REVIEWER_PREFIXES)


def _json_dict(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str) or not value.strip():
        return {}
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _finding_of(state: Mapping[str, Any]) -> dict:
    """Return the finding dict from an events row / before/after snapshot."""
    for key in ("finding", "finding_json"):
        value = state.get(key) if isinstance(state, Mapping) else None
        parsed = _json_dict(value)
        if parsed:
            return parsed
    return {}


def _orig_risk_type(state: Mapping[str, Any]) -> str:
    """Model-reported risk type, before any human correction."""
    finding = _finding_of(state)
    for candidate in (finding.get("risk_type"), state.get("risk_type")):
        text = _text(candidate)
        if text:
            return text
    return "unknown"


def _state_is_simulated(state: Mapping[str, Any]) -> bool:
    if _text(state.get("status")) == "simulated":
        return True
    return _text(_finding_of(state).get("status")) == "simulated"


def _write_json_atomic(path: Path, document: Mapping[str, Any]) -> None:
    """Write one local JSON file atomically (tmp in same dir + fsync + replace)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    finally:
        try:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        except OSError:
            pass


# --------------------------------------------------------------------------- preferences (opt-in)
def _load_prefs_document(path: Any = None) -> dict:
    target = Path(path) if path is not None else DEFAULT_PREFS_PATH
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return {}
    return doc if isinstance(doc, dict) else {}


def is_optin(prefs: Any = None, *, path: Any = None) -> bool:
    """Return True only for an *explicit boolean* ``accuracy_optin: true``.

    ``prefs`` may be a mapping (e.g. the dict returned by preferences_r885) or a
    path to a preferences JSON file.  With ``prefs=None`` the default
    ``configs/ux_preferences.json`` (or ``path=``) is read.  Missing file,
    malformed JSON, ``"true"``, ``1``, ``None`` etc. all fail closed to False.
    """
    if isinstance(prefs, Mapping):
        return prefs.get(OPTIN_KEY) is True
    if isinstance(prefs, (str, os.PathLike)):
        doc = _load_prefs_document(prefs)
    elif prefs is None:
        doc = _load_prefs_document(path)
    else:
        return False
    return doc.get(OPTIN_KEY) is True


def set_optin(enabled: bool, *, path: Any = None, now: Optional[str] = None) -> dict:
    """Atomically set ``accuracy_optin`` in ux_preferences, preserving all keys.

    Only the opt-in flag (and ``updated_at``) is changed; ``_notes``,
    ``_disclaimer``, webhook/LLM-related preference fields are kept verbatim.
    Raises TypeError for non-bool input (no truthy coercion).
    """
    if not isinstance(enabled, bool):
        raise TypeError("accuracy_optin 必须是布尔值 true/false")
    target = Path(path) if path is not None else DEFAULT_PREFS_PATH
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError:
        doc = {}
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取偏好文件：{target}（{type(exc).__name__}）") from exc
    if not isinstance(doc, dict):
        raise ValueError(f"偏好文件顶层必须是 JSON 对象：{target}")
    doc[OPTIN_KEY] = enabled
    doc["updated_at"] = now or _now_iso()
    _write_json_atomic(target, doc)
    return doc


# --------------------------------------------------------------------------- statistics
def wilson_interval(successes: int, n: int, *, level: float = CI_LEVEL) -> Optional[dict]:
    """Wilson score interval for a binomial proportion; ``None`` when ``n == 0``.

    Returns ``{"low": float, "high": float}`` clipped to [0, 1] at full precision.
    Raises ValueError for impossible counts or a level outside (0, 1).
    """
    if (
        isinstance(successes, bool) or isinstance(n, bool)
        or not isinstance(successes, int) or not isinstance(n, int)
    ):
        raise ValueError("successes 和 n 必须是整数")
    k, total = successes, n
    if total < 0 or k < 0 or k > total:
        raise ValueError(f"无效计数：successes={successes}, n={n}")
    if not (0.0 < float(level) < 1.0):
        raise ValueError(f"置信水平必须在 (0, 1) 内：{level}")
    if total == 0:
        return None
    z = NormalDist().inv_cdf(0.5 + float(level) / 2.0)
    p = k / total
    denom = 1.0 + z * z / total
    centre = (p + z * z / (2.0 * total)) / denom
    margin = z * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total)) / denom
    return {"low": max(0.0, centre - margin), "high": min(1.0, centre + margin)}


def _prop_block(k: int, n: int, *, level: float) -> Optional[dict]:
    """Wilson block with point estimate; None when there is no sample."""
    if n <= 0:
        return None
    interval = wilson_interval(k, n, level=level)
    if interval is None:  # pragma: no cover - defensive
        return None
    point = k / n
    return {
        "point": _round6(point),
        "low": _round6(interval["low"]),
        "high": _round6(interval["high"]),
    }


def _sample_block(n: int, min_n: int) -> dict:
    if n <= 0:
        return {"sample_warning": True, "warning": NO_SAMPLE_TEXT}
    if n < min_n:
        return {"sample_warning": True, "warning": f"{SAMPLE_WARNING_TEXT}（n={n}<{min_n}）"}
    return {"sample_warning": False, "warning": ""}


def compute_estimate(
    records: Iterable[Mapping[str, Any]],
    *,
    min_n: int = MIN_N,
    level: float = CI_LEVEL,
) -> dict:
    """Pure calculation from normalized review records.

    Each record needs ``risk_type`` (model-reported original type) and
    ``outcome`` in {confirmed, rejected, changed_type}.  No I/O, no clock.
    The returned dict contains all fields the UI card / JSON needs except
    provenance (added by :func:`estimate_accuracy`).
    """
    rows = list(records)
    if isinstance(min_n, bool) or not isinstance(min_n, int) or min_n < 1:
        raise ValueError("min_n 必须是正整数")
    counts: Counter = Counter()
    grouped: dict[str, list[str]] = defaultdict(list)
    for index, record in enumerate(rows):
        if not isinstance(record, Mapping):
            raise ValueError(f"records[{index}] 必须是 dict")
        outcome = str(record.get("outcome") or "").strip().lower()
        if outcome not in OUTCOMES:
            raise ValueError(f"records[{index}].outcome 无效：{outcome!r}")
        risk = _text(record.get("risk_type")) or "unknown"
        counts[outcome] += 1
        grouped[risk].append(outcome)

    n = len(rows)
    n_confirmed = counts[CONFIRMED]
    n_rejected = counts[REJECTED]
    n_changed = counts[CHANGED_TYPE]
    corrections = n_rejected + n_changed

    auto_precision = None if n == 0 else n_confirmed / n
    correction_rate = None if n == 0 else corrections / n

    per_type = []
    for risk in sorted(grouped, key=lambda key: (-len(grouped[key]), key)):
        outcomes = grouped[risk]
        tn = len(outcomes)
        tc = outcomes.count(CONFIRMED)
        tr = outcomes.count(REJECTED)
        tch = outcomes.count(CHANGED_TYPE)
        by_type_ci = {
            "auto_precision": _prop_block(tc, tn, level=level),
            "correction_rate": _prop_block(tr + tch, tn, level=level),
        }
        per_type.append({
            "risk_type": risk,
            "n_reviewed": tn,
            "n_confirmed": tc,
            "n_rejected": tr,
            "n_changed_type": tch,
            "auto_precision": _round6(tc / tn) if tn else None,
            "correction_rate": _round6((tr + tch) / tn) if tn else None,
            "ci": by_type_ci,
            **_sample_block(tn, min_n),
        })

    ci = {
        "method": "wilson",
        "level": float(level),
        "auto_precision": _prop_block(n_confirmed, n, level=level),
        "correction_rate": _prop_block(corrections, n, level=level),
    }
    overall_sample = _sample_block(n, min_n)
    return {
        "optin": True,
        "status": "ok" if n else "no_reviewed_data",
        "n_reviewed": n,
        "n_confirmed": n_confirmed,
        "n_rejected": n_rejected,
        "n_changed_type": n_changed,
        "auto_precision": _round6(auto_precision),
        "correction_rate": _round6(correction_rate),
        "per_type": per_type,
        "ci": ci,
        "min_n": min_n,
        "sample_warning": overall_sample["sample_warning"],
        "warning": overall_sample["warning"],
        "note": NOTE,
        "missed_detections": {"estimable": False, "reason": MISSED_REASON},
    }


# --------------------------------------------------------------------------- local feedback loader (read-only)
def _connect_ro(db_path: Path) -> sqlite3.Connection:
    """Open SQLite strictly read-only through URI mode=ro (+ query_only)."""
    target = Path(db_path).resolve()
    uri = target.as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only = ON")
    except sqlite3.Error:  # pragma: no cover - defensive
        pass
    return conn


def _make_record(
    *,
    event_id: Any,
    risk_type: str,
    outcome: str,
    reviewer: Any,
    reviewed_at: Any,
    action: str,
    source: str,
    simulated: bool,
) -> dict:
    return {
        "event_id": _text(event_id),
        "risk_type": risk_type or "unknown",
        "outcome": outcome,
        "reviewer": _text(reviewer),
        "reviewed_at": _text(reviewed_at),
        "action": action,
        "source": source,
        "simulated": bool(simulated),
    }


def _filter_record(record: dict, diag: dict, *, include_simulated: bool) -> bool:
    """Apply the same exclusions to every source; bump diagnostics counters."""
    if not include_simulated and record["simulated"]:
        diag["excluded_simulated"] += 1
        return False
    if _is_auto_reviewer(record["reviewer"]):
        diag["excluded_auto_reviewer"] += 1
        return False
    return True


def load_reviewed_records(
    db_path: Any = None,
    *,
    include_simulated: bool = False,
) -> tuple[list[dict], dict]:
    """Read human review verdicts from ``events.sqlite3`` **read-only**.

    Returns ``(records, diagnostics)``.  Verdict source precedence per event:

    1. ``human_review_actions`` -- latest non-undone verdict action
       (``confirm`` / ``reject`` / ``change-types``); ``note`` and ``resolve``
       are not verdicts.  ``before_json.risk_type`` is the original model type.
    2. ``event_reviews`` fallback for legacy rows with no
       ``human_review_actions`` entry (walks back past ``note`` / ``resolve``;
       an ``undo`` wins).
    3. ``events`` fallback for rows with reviewer + reviewed_at + status
       ``confirmed`` / ``rejected`` and no other review rows at all.

    Excluded: simulated demo events (unless ``include_simulated=True``) and
    empty / automated reviewers (``auto_dev_loop``, ``system``, ...).
    """
    diag: dict[str, Any] = {
        "db_exists": False,
        "db_readable": False,
        "tables": [],
        "events_total": 0,
        "event_reviews_total": 0,
        "human_review_actions_total": 0,
        "human_review_verdicts": 0,
        "undo_actions": 0,
        "non_verdict_actions": 0,
        "unknown_actions": 0,
        "excluded_simulated": 0,
        "excluded_auto_reviewer": 0,
        "source_counts": {"human_review_actions": 0, "event_reviews": 0, "events": 0},
    }
    if db_path is None:
        return [], diag
    db = Path(db_path)
    if not db.is_file():
        return [], diag
    diag["db_exists"] = True
    try:
        conn = _connect_ro(db)
    except sqlite3.Error as exc:
        diag["error"] = f"{type(exc).__name__}: {exc}"
        return [], diag

    records: list[dict] = []
    try:
        tables = {
            str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        diag["tables"] = sorted(tables)
        diag["db_readable"] = True

        events: dict[str, dict] = {}
        if "events" in tables:
            events = {
                _text(row["event_id"]): dict(row)
                for row in conn.execute("SELECT * FROM events")
            }
            diag["events_total"] = len(events)

        # ---- 1) human_review_actions: the authoritative review audit log ----
        hra_events: set[str] = set()  # events with any HRA verdict row (even undone/excluded)
        if "human_review_actions" in tables:
            hra_rows = [
                dict(row)
                for row in conn.execute(
                    "SELECT rowid AS _rowid, * FROM human_review_actions ORDER BY created_at, rowid"
                )
            ]
            diag["human_review_actions_total"] = len(hra_rows)
            latest: dict[str, dict] = {}
            for row in hra_rows:
                event_id = _text(row.get("event_id"))
                action = _norm_action(row.get("action"))
                if row.get("undone_at"):
                    if action in _VERDICT_ACTIONS:
                        diag["undo_actions"] += 1
                        hra_events.add(event_id)
                    continue
                if action in _VERDICT_ACTIONS:
                    hra_events.add(event_id)
                    latest[event_id] = row
                elif action in _NON_VERDICT_ACTIONS:
                    diag["non_verdict_actions"] += 1
                else:
                    diag["unknown_actions"] += 1
            diag["human_review_verdicts"] = len(latest)
            for event_id, row in latest.items():
                action = _norm_action(row.get("action"))
                before = _json_dict(row.get("before_json"))
                risk = _orig_risk_type(before)
                record = _make_record(
                    event_id=event_id,
                    risk_type=risk,
                    outcome=_VERDICT_ACTIONS[action],
                    reviewer=row.get("reviewer"),
                    reviewed_at=row.get("created_at"),
                    action=action,
                    source="human_review_actions",
                    simulated=_state_is_simulated(before),
                )
                if _filter_record(record, diag, include_simulated=include_simulated):
                    records.append(record)
                    diag["source_counts"]["human_review_actions"] += 1

        # ---- 2) event_reviews fallback for legacy rows ----
        review_events: set[str] = set()
        if "event_reviews" in tables:
            review_rows = [
                dict(row)
                for row in conn.execute(
                    "SELECT rowid AS _rowid, * FROM event_reviews ORDER BY reviewed_at, rowid"
                )
            ]
            diag["event_reviews_total"] = len(review_rows)
            grouped_reviews: dict[str, list[dict]] = defaultdict(list)
            for row in review_rows:
                grouped_reviews[_text(row.get("event_id"))].append(row)
            for event_id, rows_for_event in grouped_reviews.items():
                review_events.add(event_id)
                if event_id in hra_events:
                    continue  # primary source already handled (or undid) this event
                verdict = None
                for row in reversed(rows_for_event):
                    action = _norm_action(row.get("action"))
                    if action in _VERDICT_ACTIONS:
                        verdict = row
                        break
                    if action == "undo":
                        diag["undo_actions"] += 1
                        break
                if verdict is None:
                    continue
                action = _norm_action(verdict.get("action"))
                event = events.get(event_id, {})
                finding = _finding_of(event)
                risk = _text(finding.get("risk_type")) or _text(event.get("risk_type")) or "unknown"
                record = _make_record(
                    event_id=event_id,
                    risk_type=risk,
                    outcome=_VERDICT_ACTIONS[action],
                    reviewer=verdict.get("reviewer"),
                    reviewed_at=verdict.get("reviewed_at"),
                    action=action,
                    source="event_reviews",
                    simulated=_state_is_simulated(event),
                )
                if _filter_record(record, diag, include_simulated=include_simulated):
                    records.append(record)
                    diag["source_counts"]["event_reviews"] += 1

        # ---- 3) events fallback: status/reviewer/reviewed_at with no review rows ----
        for event_id, event in events.items():
            if event_id in hra_events or event_id in review_events:
                continue
            reviewer = event.get("reviewer")
            if _is_auto_reviewer(reviewer) or not _text(event.get("reviewed_at")):
                continue
            status = _text(event.get("status"))
            finding = _finding_of(event)
            reviewed_types = finding.get("reviewed_risk_types")
            if status == "rejected":
                outcome = REJECTED
                action = "reject"
            elif status == "confirmed":
                if _text(finding.get("review_verdict")) == "change-types" or (
                    isinstance(reviewed_types, list) and len(reviewed_types) > 0
                ):
                    outcome = CHANGED_TYPE
                    action = "change-types"
                else:
                    outcome = CONFIRMED
                    action = "confirm"
            else:
                continue
            record = _make_record(
                event_id=event_id,
                risk_type=_orig_risk_type(event),
                outcome=outcome,
                reviewer=reviewer,
                reviewed_at=event.get("reviewed_at"),
                action=action,
                source="events",
                simulated=_state_is_simulated(event),
            )
            if _filter_record(record, diag, include_simulated=include_simulated):
                records.append(record)
                diag["source_counts"]["events"] += 1
    except sqlite3.Error as exc:
        diag["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        conn.close()
    return records, diag


# --------------------------------------------------------------------------- what other local feedback exists
def inspect_sources(
    project_root: Any = None,
    *,
    db_path: Any = None,
    cases_path: Any = None,
    ledger_dir: Any = None,
) -> dict:
    """Count local feedback sources so the report can say what was / wasn't used.

    * ``reports/events.sqlite3`` is the only source of reviewed verdicts.
    * ``memory/cases.json`` is labelled correction / missed-risk experience, not
      a per-finding accept/reject verdict; and today every case is produced by
      ``auto_dev_loop``.  It is reported for transparency, never counted.
    * ``reports/review_ledger`` is the hash-chained mirror of the same review
      actions; counting it would double count.  Reported for transparency only.
    """
    root = Path(project_root) if project_root is not None else PROJECT_ROOT
    db = Path(db_path) if db_path is not None else root / "reports" / "events.sqlite3"
    cases_file = Path(cases_path) if cases_path is not None else root / "memory" / "cases.json"
    ledger = Path(ledger_dir) if ledger_dir is not None else root / "reports" / "review_ledger"

    out: dict[str, Any] = {
        "events_sqlite3": {
            "path": _display_path(db, root),
            "exists": db.is_file(),
            "used_for_precision": True,
        },
        "memory_cases_json": {
            "path": _display_path(cases_file, root),
            "exists": cases_file.is_file(),
            "used_for_precision": False,
            "reason": "cases 是标注纠错 / 漏报经验，不是对某条自动 finding 的确认/驳回；当前由 auto_dev_loop 生成。",
        },
        "review_ledger": {
            "path": _display_path(ledger, root),
            "exists": ledger.is_dir(),
            "used_for_precision": False,
            "reason": "review_ledger 是同一批复核动作的哈希链镜像，计入会与 human_review_actions 重复计数。",
        },
    }

    # --- events db table counts ---
    try:
        if db.is_file():
            conn = _connect_ro(db)
            try:
                tables = {
                    str(row[0])
                    for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
                }
                counts = {}
                for table in ("events", "event_reviews", "human_review_actions"):
                    if table in tables:
                        counts[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                    else:
                        counts[table] = 0
                out["events_sqlite3"].update(counts)
                out["events_sqlite3"]["readable"] = True
            finally:
                conn.close()
    except (sqlite3.Error, OSError) as exc:
        out["events_sqlite3"]["readable"] = False
        out["events_sqlite3"]["error"] = f"{type(exc).__name__}: {exc}"

    # --- memory/cases.json ---
    try:
        if cases_file.is_file():
            raw = json.loads(cases_file.read_text(encoding="utf-8"))
            cases = raw if isinstance(raw, list) else []
            reviewer_counter = Counter(_text(c.get("reviewer")) or "(empty)" for c in cases if isinstance(c, dict))
            human_like = sum(
                1 for c in cases if isinstance(c, dict) and not _is_auto_reviewer(c.get("reviewer"))
            )
            out["memory_cases_json"].update({
                "total": len(cases),
                "reviewers": dict(reviewer_counter.most_common()),
                "human_like_reviewers": human_like,
            })
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        out["memory_cases_json"]["error"] = f"{type(exc).__name__}: {exc}"

    # --- reports/review_ledger ---
    try:
        if ledger.is_dir():
            files = sorted(p for p in ledger.iterdir() if p.is_file())
            out["review_ledger"].update({
                "files": {p.name: p.stat().st_size for p in files},
                "total_bytes": sum(p.stat().st_size for p in files),
            })
    except OSError as exc:
        out["review_ledger"]["error"] = f"{type(exc).__name__}: {exc}"

    return out


# --------------------------------------------------------------------------- estimate / persistence
def estimate_accuracy(
    prefs: Any = None,
    *,
    db_path: Any = None,
    output_path: Any = None,
    project_root: Any = None,
    prefs_path: Any = None,
    write: bool = True,
    include_simulated: bool = False,
    now: Optional[str] = None,
    inspect_other: bool = True,
) -> Optional[dict]:
    """Estimate accuracy from local review feedback -- only when opted in.

    Returns ``None`` (and reads/writes nothing) unless ``accuracy_optin`` is
    explicitly true.  ``prefs`` may be a dict or a path; if ``None``, the
    preferences file at ``prefs_path`` (or the default config) is read.
    With opt-in on, the local read-only SQLite review log is summarized and
    the result is atomically written to ``reports/accuracy_estimates_r890.json``
    (or ``output_path``) unless ``write=False``.  No network is used anywhere.
    """
    if not is_optin(prefs, path=prefs_path):
        return None
    root = Path(project_root) if project_root is not None else PROJECT_ROOT

    def _under_root(value: Any, default: Path) -> Path:
        if value is None:
            return default
        candidate = Path(value)
        return candidate if candidate.is_absolute() else (root / candidate)

    db = _under_root(db_path, root / "reports" / "events.sqlite3")
    out = _under_root(output_path, root / "reports" / "accuracy_estimates_r890.json")

    records, diagnostics = load_reviewed_records(db, include_simulated=include_simulated)
    _read_error = diagnostics.get("error") if isinstance(diagnostics, dict) else None
    # r896 AE-02：读到一半的 SQLite 错误不能把已 append 的部分样本当成正常估算。
    # 有 error 就不出示任何比例（n=0），明确 status=error；describe_result 会先报错。
    result = compute_estimate([] if _read_error else records)
    result.update({
        "schema": SCHEMA,
        "generated_at": now or _now_iso(),
        "optin": True,
        "db": _display_path(db, root),
        "generated_from": "local_events_sqlite_readonly",
        "diagnostics": diagnostics,
    })
    if _read_error:
        result.update({"status": "error", "error": str(_read_error),
                       "warning": "读取复核库失败；未使用部分样本计算准确率。"})
    if inspect_other and not _read_error:
        result["sources_checked"] = inspect_sources(
            root, db_path=db, cases_path=root / "memory" / "cases.json",
            ledger_dir=root / "reports" / "review_ledger",
        )
    if write:
        if _read_error:
            # 不用错误结果覆盖上一份有效文件，返回结果里也标清楚没写。
            result["write_skipped"] = True
        else:
            write_estimate(result, output_path=out, project_root=root)
    return result


def write_estimate(result: Mapping[str, Any], output_path: Any = None, *, project_root: Any = None) -> Path:
    """Atomically write a computed estimate (local file; no network)."""
    root = Path(project_root) if project_root is not None else PROJECT_ROOT
    if output_path is None:
        target = root / "reports" / "accuracy_estimates_r890.json"
    else:
        candidate = Path(output_path)
        target = candidate if candidate.is_absolute() else (root / candidate)
    _write_json_atomic(target, dict(result))
    return target


def disabled_status(*, now: Optional[str] = None) -> dict:
    """Opt-out marker: says "not enabled" and deliberately carries *no* metrics."""
    return {
        "schema": SCHEMA,
        "optin": False,
        "status": "not_enabled",
        "generated_at": now or _now_iso(),
        "note": "准确率估算未开启（accuracy_optin=false）：未读取本地复核记录，未计算任何指标，未上传任何数据。",
        "how_to_enable": "在设置里勾选「用我的复核反馈在本机估算准确率」，或运行 python src/accuracy_estimator_r890.py on",
    }


def load_estimate(
    prefs: Any = None,
    *,
    path: Any = None,
    prefs_path: Any = None,
) -> Optional[dict]:
    """Read the saved local estimate, but only while opt-in is currently on.

    Fail closed: if the switch is off (or prefs unreadable), returns None even
    if an older result file exists.  Missing / malformed result JSON -> None.
    """
    if not is_optin(prefs, path=prefs_path):
        return None
    target = Path(path) if path is not None else DEFAULT_OUTPUT_PATH
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(doc, dict):
        return None
    # r896 AE-01：文件可能是关闭时 CLI 写的 disabled_status() 标记。只验证当前
    # prefs 为开不够——必须同时确认文件本身就是一份“开启时的估算”，否则开启后
    # UI 会一直把旧 not_enabled 标记当缓存结果展示。
    if doc.get("optin") is not True or doc.get("status") == "not_enabled":
        return None
    schema = doc.get("schema")
    if schema is not None and schema != SCHEMA:
        return None
    return doc


def clear_estimate(path: Any = None, *, project_root: Any = None) -> bool:
    """Delete the local estimate file (e.g. when the user turns opt-in off).

    Only ever removes the estimate JSON, never the review database.  Returns
    True if a file was removed, False if it did not exist.
    """
    root = Path(project_root) if project_root is not None else PROJECT_ROOT
    if path is None:
        target = root / "reports" / "accuracy_estimates_r890.json"
    else:
        candidate = Path(path)
        target = candidate if candidate.is_absolute() else (root / candidate)
    try:
        target.unlink()
        return True
    except FileNotFoundError:
        return False


def describe_result(result: Optional[Mapping[str, Any]]) -> str:
    """Human-readable local card text (Chinese); ``None`` => opt-out notice."""
    if not result or result.get("optin") is not True:
        return "未开启：准确率估算只在本机用你的复核反馈计算，默认关闭；开启后也不会上传任何数据。"
    if result.get("status") == "not_enabled":
        return str(result.get("note") or "未开启：准确率估算未开启。")
    if result.get("status") == "error":
        _err = result.get("error") or (result.get("diagnostics") or {}).get("error") or "未知读取错误"
        return (f"读取复核库失败，未生成准确率估算：{_err}；请稍后重试，"
                "或确认 reports/events.sqlite3 可读。")
    n = int(result.get("n_reviewed") or 0)
    lines = ["本地准确率估算（本地估算、非独立验收）"]
    ci = result.get("ci") or {}
    try:
        _ci_label = f"{float(ci.get('level', CI_LEVEL)) * 100:g}% CI"
    except (TypeError, ValueError):
        _ci_label = "CI"
    if n == 0:
        lines.append("已开启，但还没有人工复核记录（n=0），暂时无法估算。")
    else:
        lines.append(
            f"已复核 n={n}：确认 {result.get('n_confirmed', 0)}，驳回 {result.get('n_rejected', 0)}，"
            f"改类型 {result.get('n_changed_type', 0)}"
        )
        for key, label in (("auto_precision", "自动判定精确率"), ("correction_rate", "人审纠正率")):
            point = result.get(key)
            block = ci.get(key) or {}
            if point is None:
                lines.append(f"{label}：—")
            elif block:
                lines.append(f"{label}：{point:.1%}（{_ci_label} {block['low']:.1%}–{block['high']:.1%}）")
            else:
                lines.append(f"{label}：{point:.1%}")
        if result.get("warning"):
            lines.append(str(result["warning"]))
        for item in result.get("per_type") or []:
            block = (item.get("ci") or {}).get("auto_precision") or {}
            detail = f"{item['auto_precision']:.1%}" if item.get("auto_precision") is not None else "—"
            if block:
                detail += f"（{_ci_label} {block['low']:.1%}–{block['high']:.1%}）"
            warn = " · " + SAMPLE_WARNING_TEXT if item.get("sample_warning") else ""
            lines.append(f"- {item['risk_type']}：n={item['n_reviewed']}，自动判定精确率 {detail}{warn}")
    lines.append("说明：" + str(result.get("note") or NOTE))
    missed = result.get("missed_detections") or {}
    lines.append("漏报：" + str(missed.get("reason") or MISSED_REASON))
    return "\n".join(lines)


# --------------------------------------------------------------------------- CLI (local only)
def _print_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="accuracy_estimator_r890",
        description="Local-only accuracy estimate from your own review feedback (opt-in; no network).",
    )
    sub = parser.add_subparsers(dest="command")

    status = sub.add_parser("status", help="显示开关与结果文件状态（不计算）")
    status.add_argument("--prefs", default=None)
    status.add_argument("--output", default=None)
    status.add_argument("--json", action="store_true")

    for name in ("on", "off"):
        toggle = sub.add_parser(name, help="开启/关闭 accuracy_optin（只改本地偏好文件）")
        toggle.add_argument("--prefs", default=None)

    run = sub.add_parser("run", help="已开启则本地估算并写 reports/accuracy_estimates_r890.json；未开启只写未开启标记")
    run.add_argument("--prefs", default=None)
    run.add_argument("--db", default=None)
    run.add_argument("--output", default=None)
    run.add_argument("--project-root", default=None)
    run.add_argument("--no-write", action="store_true")
    run.add_argument("--json", action="store_true")

    diagnose = sub.add_parser("diagnose", help="只读探查本机有哪些 feedback/review 数据（不计算准确率）")
    diagnose.add_argument("--project-root", default=None)
    diagnose.add_argument("--db", default=None)
    diagnose.add_argument("--cases", default=None)
    diagnose.add_argument("--ledger", default=None)
    diagnose.add_argument("--json", action="store_true")

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # --help returns 0; bad arguments return 2
        return int(exc.code) if isinstance(exc.code, int) else 2
    command = args.command or "status"

    if command == "status":
        prefs_arg = getattr(args, "prefs", None)
        output_arg = getattr(args, "output", None)
        prefs_path = Path(prefs_arg) if prefs_arg else DEFAULT_PREFS_PATH
        out_path = Path(output_arg) if output_arg else DEFAULT_OUTPUT_PATH
        on = is_optin(None, path=prefs_path)
        payload = {
            "optin": on,
            "prefs": str(prefs_path),
            "output_exists": out_path.is_file(),
            "output": str(out_path),
            "note": "准确率估算" + (
                "已开启（accuracy_optin=true，仅本机）" if on else "未开启（accuracy_optin=false，默认）"
            ) + "；本工具不访问网络。",
        }
        _print_json(payload) if getattr(args, "json", False) else print(payload["note"])
        return 0

    if command in ("on", "off"):
        prefs_path = Path(args.prefs) if args.prefs else DEFAULT_PREFS_PATH
        set_optin(command == "on", path=prefs_path)
        print(f"accuracy_optin = {'true' if command == 'on' else 'false'}（已写入 {prefs_path}；仅本机）")
        if command == "on":
            print("提示：开启后运行 `python src/accuracy_estimator_r890.py run` 生成本地估算；不会上传任何数据。")
        return 0

    if command == "run":
        prefs_path = Path(args.prefs) if args.prefs else DEFAULT_PREFS_PATH
        root = Path(args.project_root).resolve() if args.project_root else PROJECT_ROOT
        out = Path(args.output) if args.output else root / "reports" / "accuracy_estimates_r890.json"
        if not out.is_absolute():
            out = root / out
        if not is_optin(None, path=prefs_path):
            marker = disabled_status()
            if not args.no_write:
                _write_json_atomic(out, marker)
            if args.json:
                _print_json(marker)
            else:
                print("未开启：accuracy_optin=false。未读取复核库、未计算任何指标、未上传任何数据。")
                print(f"已写入未开启标记：{out}" if not args.no_write else "未写入文件。")
            return 0
        result = estimate_accuracy(
            None,
            db_path=args.db,
            output_path=args.output,
            project_root=root,
            prefs_path=prefs_path,
            write=not args.no_write,
        )
        if result is None:  # pragma: no cover - is_optin checked above
            print("未开启：accuracy_optin=false。")
            return 0
        if args.json:
            _print_json(result)
        else:
            print(describe_result(result))
        return 0

    if command == "diagnose":
        root = Path(args.project_root).resolve() if args.project_root else PROJECT_ROOT
        sources = inspect_sources(
            root, db_path=args.db, cases_path=args.cases, ledger_dir=args.ledger
        )
        records, diag = load_reviewed_records(
            Path(args.db) if args.db else root / "reports" / "events.sqlite3"
        )
        payload = {"sources": sources, "review_diagnostics": diag, "derived_records": len(records)}
        if args.json:
            _print_json(payload)
        else:
            print("本机 feedback / review 数据探查（只读；不计算准确率）")
            print("事件库：", json.dumps(sources["events_sqlite3"], ensure_ascii=False))
            print("memory/cases.json：", json.dumps(sources["memory_cases_json"], ensure_ascii=False))
            print("review_ledger：", json.dumps(sources["review_ledger"], ensure_ascii=False))
            print("可计入的已复核判定：", len(records), "；诊断：", json.dumps(diag, ensure_ascii=False))
        return 0

    parser.print_help()
    return 2


__all__ = [
    "SCHEMA", "OPTIN_KEY", "MIN_N", "CI_LEVEL", "NOTE", "MISSED_REASON",
    "CONFIRMED", "REJECTED", "CHANGED_TYPE", "OUTCOMES",
    "is_optin", "set_optin", "wilson_interval", "compute_estimate",
    "load_reviewed_records", "inspect_sources", "estimate_accuracy",
    "write_estimate", "disabled_status", "load_estimate", "clear_estimate",
    "describe_result", "main",
]


if __name__ == "__main__":
    sys.exit(main())

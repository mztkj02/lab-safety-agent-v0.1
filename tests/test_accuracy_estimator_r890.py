"""r890: local-only accuracy estimator from the user's own review feedback.

Covers:
* opt-in gate: only explicit boolean ``accuracy_optin: true`` computes;
  opt-out returns None, reads no review DB, writes no estimate;
* the on-disk fixture paths (human_review_actions, event_reviews fallback,
  events fallback), undo / note / resolve semantics, simulated + automated
  reviewer exclusions;
* transparent arithmetic (auto precision, correction rate, per original
  risk type, Wilson 95% CI, n<10 sample warning, missed detections unknown);
* read-only access to the real ``reports/events.sqlite3`` (bytes unchanged);
* local-only guarantee: no network-capable imports, no socket call at runtime;
* result JSON / CLI / opt-out marker.
"""

from __future__ import annotations

import ast
import hashlib
import json
import socket
import sqlite3
import sys
import urllib.request
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import accuracy_estimator_r890 as ae  # noqa: E402

REAL_DB = ROOT / "reports" / "events.sqlite3"
REAL_PREFS = ROOT / "configs" / "ux_preferences.json"
MODULE_FILE = SRC / "accuracy_estimator_r890.py"

SCHEMA_SQL = """
CREATE TABLE events (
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
);
CREATE TABLE event_reviews (
    review_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    review_note TEXT NOT NULL DEFAULT '',
    resolution TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT NOT NULL
);
CREATE TABLE human_review_actions (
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
    undo_review_id TEXT NOT NULL DEFAULT ''
);
"""


# --------------------------------------------------------------------------- fixture builders
def _new_db(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA_SQL)
    return conn


def _ts(minute: int, second: int = 0) -> str:
    return f"2026-12-21T12:{minute:02d}:{second:02d}+08:00"


def _insert_hra(
    conn: sqlite3.Connection,
    event_id: str,
    action: str,
    risk_type: str,
    *,
    reviewer: str = "alice",
    at: str = "2026-12-21T12:00:00+08:00",
    action_id: str | None = None,
    undone: bool = False,
    before_status: str = "pending",
    after_risk: str | None = None,
) -> str:
    """Insert one human_review_actions row (before/after snapshots like r841)."""
    action_id = action_id or ("act_" + uuid.uuid4().hex[:12])
    before_finding = {"risk_type": risk_type, "status": before_status}
    before = {
        "event_id": event_id,
        "risk_type": risk_type,
        "status": before_status,
        "finding_json": json.dumps(before_finding, ensure_ascii=False),
    }
    status_after = {
        "confirm": "confirmed", "reject": "rejected", "change-types": "confirmed",
        "note": before_status, "resolve": "resolved",
    }.get(action, before_status)
    corrected = after_risk if action == "change-types" else risk_type
    after_finding = {"risk_type": risk_type, "status": status_after, "review_verdict": action}
    if action == "change-types":
        after_finding["reviewed_risk_type"] = corrected
        after_finding["reviewed_risk_types"] = [corrected]
    after = {
        "event_id": event_id,
        "risk_type": corrected,
        "status": status_after,
        "finding_json": json.dumps(after_finding, ensure_ascii=False),
    }
    conn.execute(
        "INSERT INTO human_review_actions (action_id,event_id,action,reviewer,note,"
        "before_json,after_json,created_at,undone_at,undone_by,undo_review_id) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            action_id, event_id, action, reviewer, "",
            json.dumps(before, ensure_ascii=False), json.dumps(after, ensure_ascii=False),
            at, ("2026-12-21T12:59:00+08:00" if undone else ""),
            ("bob" if undone else ""), ("rev_undo_" + action_id if undone else ""),
        ),
    )
    return action_id


def _insert_review(
    conn: sqlite3.Connection,
    event_id: str,
    action: str,
    *,
    reviewer: str = "alice",
    at: str = "2026-12-21T12:00:00+08:00",
    status: str = "",
) -> None:
    conn.execute(
        "INSERT INTO event_reviews (review_id,event_id,action,status,reviewer,"
        "review_note,resolution,reviewed_at) VALUES (?,?,?,?,?,?,?,?)",
        ("rev_" + uuid.uuid4().hex[:12], event_id, action,
         status or {"confirm": "confirmed", "reject": "rejected", "resolve": "resolved"}.get(action, "pending"),
         reviewer, "", "", at),
    )


def _insert_event(
    conn: sqlite3.Connection,
    event_id: str,
    risk_type: str,
    *,
    status: str = "pending",
    reviewer: str = "",
    reviewed_at: str = "",
    finding: dict | None = None,
) -> None:
    payload = {"risk_type": risk_type, "status": status}
    if finding:
        payload.update(finding)
    conn.execute(
        "INSERT INTO events (event_id,report_id,sample_id,risk_type,severity,status,evidence,"
        "bbox,track_id,created_at,reviewer,review_note,resolution,finding_json,reviewed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (event_id, "rpt_" + event_id, "sample_" + event_id, risk_type, "medium", status,
         "", None, "", "2026-12-21T10:00:00+08:00", reviewer, "", "",
         json.dumps(payload, ensure_ascii=False), reviewed_at),
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- opt-in gate
def test_shipped_preference_defaults_off():
    doc = json.loads(REAL_PREFS.read_text(encoding="utf-8"))
    assert doc["accuracy_optin"] is False
    assert ae.is_optin(None) is False  # fail closed on the shipped default config
    assert ae.is_optin({}) is False


@pytest.mark.parametrize(
    "prefs, expected",
    [
        ({"accuracy_optin": True}, True),
        ({"accuracy_optin": False}, False),
        ({"accuracy_optin": "true"}, False),
        ({"accuracy_optin": "True"}, False),
        ({"accuracy_optin": 1}, False),
        ({"accuracy_optin": None}, False),
        ({"accuracy_optin": [True]}, False),
        ({}, False),
        (None, False),
        ("true", False),
        (123, False),
    ],
)
def test_is_optin_requires_explicit_boolean_true(prefs, expected):
    assert ae.is_optin(prefs) is expected


def test_is_optin_reads_preferences_file_and_fails_closed(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"accuracy_optin": True}), encoding="utf-8")
    assert ae.is_optin(good) is True
    assert ae.is_optin(str(good)) is True
    assert ae.is_optin(None, path=good) is True

    off = tmp_path / "off.json"
    off.write_text(json.dumps({"accuracy_optin": False}), encoding="utf-8")
    assert ae.is_optin(off) is False

    missing = tmp_path / "missing.json"
    assert ae.is_optin(missing) is False
    assert ae.is_optin(None, path=missing) is False

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert ae.is_optin(bad) is False

    empty = tmp_path / "empty.json"
    empty.write_text("{}", encoding="utf-8")
    assert ae.is_optin(empty) is False

    arr = tmp_path / "arr.json"
    arr.write_text("[true]", encoding="utf-8")
    assert ae.is_optin(arr) is False


def test_set_optin_preserves_other_keys_and_roundtrips(tmp_path):
    prefs = tmp_path / "ux_preferences.json"
    original = {
        "schema_version": 1,
        "updated_at": "2026-12-21T18:05:00+08:00",
        "human_review_enabled": True,
        "alert_debounce_frames": 2,
        "notify_webhook": "",
        "accuracy_optin": False,
        "_notes": {"accuracy_optin": "只在本机估算，不上传。"},
        "_disclaimer": "本地优先、无遥测。",
    }
    prefs.write_text(json.dumps(original, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    doc = ae.set_optin(True, path=prefs, now="2026-12-21T19:00:00+08:00")
    assert doc["accuracy_optin"] is True
    assert doc["updated_at"] == "2026-12-21T19:00:00+08:00"

    reloaded = json.loads(prefs.read_text(encoding="utf-8"))
    for key in ("schema_version", "human_review_enabled", "alert_debounce_frames",
                "notify_webhook", "_notes", "_disclaimer"):
        assert reloaded[key] == original[key]
    assert ae.is_optin(prefs) is True
    assert not list(tmp_path.glob(".ux_preferences*"))  # atomic write leaves no temp file

    ae.set_optin(False, path=prefs)
    assert ae.is_optin(prefs) is False
    assert json.loads(prefs.read_text(encoding="utf-8"))["accuracy_optin"] is False


def test_set_optin_rejects_non_bool(tmp_path):
    prefs = tmp_path / "ux_preferences.json"
    prefs.write_text('{"accuracy_optin": false}', encoding="utf-8")
    for bad in ("true", 1, 0, None, "yes", [True]):
        with pytest.raises(TypeError):
            ae.set_optin(bad, path=prefs)  # type: ignore[arg-type]
    assert json.loads(prefs.read_text(encoding="utf-8"))["accuracy_optin"] is False


def test_set_optin_creates_minimal_file_when_missing(tmp_path):
    prefs = tmp_path / "new" / "ux_preferences.json"
    doc = ae.set_optin(True, path=prefs)
    assert doc["accuracy_optin"] is True
    assert json.loads(prefs.read_text(encoding="utf-8"))["accuracy_optin"] is True


# --------------------------------------------------------------------------- opt-out behavior
def test_opt_out_returns_none_and_does_not_touch_db_or_output(tmp_path, monkeypatch):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "confirm", "ppe_missing")
    conn.commit()
    conn.close()
    before = _sha256(db)
    out = tmp_path / "estimate.json"

    def _boom(*args, **kwargs):
        raise AssertionError("opt-out must not read the review database or inspect sources")

    monkeypatch.setattr(ae, "load_reviewed_records", _boom)
    monkeypatch.setattr(ae, "inspect_sources", _boom)

    for prefs in ({"accuracy_optin": False}, {}, {"accuracy_optin": "true"}, {"accuracy_optin": 1}, None):
        assert ae.estimate_accuracy(prefs, db_path=db, output_path=out) is None
    assert not out.exists()
    assert _sha256(db) == before

    prefs_file = tmp_path / "ux_preferences.json"
    prefs_file.write_text('{"accuracy_optin": false}', encoding="utf-8")
    assert ae.estimate_accuracy(None, db_path=db, output_path=out, prefs_path=prefs_file) is None
    assert not out.exists()


def test_opt_out_cli_run_writes_not_enabled_marker_without_metrics(tmp_path, capsys):
    prefs = tmp_path / "ux_preferences.json"
    prefs.write_text('{"accuracy_optin": false, "human_review_enabled": true}', encoding="utf-8")
    out = tmp_path / "estimate.json"
    missing_db = tmp_path / "should_not_be_created.sqlite3"

    rc = ae.main(["run", "--prefs", str(prefs), "--db", str(missing_db),
                  "--output", str(out), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["optin"] is False
    assert payload["status"] == "not_enabled"
    assert "n_reviewed" not in payload
    assert "auto_precision" not in payload
    assert "per_type" not in payload
    assert "未读取" in payload["note"]
    assert json.loads(out.read_text(encoding="utf-8")) == payload
    assert not missing_db.exists()  # no DB was opened or created


def test_load_estimate_fails_closed_when_off(tmp_path):
    out = tmp_path / "estimate.json"
    out.write_text(json.dumps({"optin": True, "n_reviewed": 3}), encoding="utf-8")
    assert ae.load_estimate({"accuracy_optin": False}, path=out) is None
    assert ae.load_estimate({}, path=out) is None
    assert ae.load_estimate({"accuracy_optin": True}, path=out)["n_reviewed"] == 3
    assert ae.load_estimate({"accuracy_optin": True}, path=tmp_path / "missing.json") is None


# --------------------------------------------------------------------------- arithmetic
def test_fixture_estimate_overall_and_per_type(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    # ppe_missing: 7 confirm, 1 reject, 1 change-types -> 9
    for i in range(7):
        _insert_hra(conn, f"ppe_ok_{i}", "confirm", "ppe_missing", at=_ts(i))
    _insert_hra(conn, "ppe_bad", "reject", "ppe_missing", at=_ts(8))
    _insert_hra(conn, "ppe_chg", "change-types", "ppe_missing", at=_ts(9), after_risk="reagent_management")
    # reagent_management: 1 confirm, 1 reject -> 2
    _insert_hra(conn, "reag_ok", "confirm", "reagent_management", at=_ts(10))
    _insert_hra(conn, "reag_bad", "reject", "reagent_management", at=_ts(11))
    # spill_or_obstruction: 1 change-types -> 1
    _insert_hra(conn, "spill_chg", "change-types", "spill_or_obstruction", at=_ts(12), after_risk="ppe_missing")
    conn.commit()
    conn.close()

    out = tmp_path / "estimate.json"
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, output_path=out)
    assert result is not None
    assert result["optin"] is True
    assert result["status"] == "ok"
    assert result["n_reviewed"] == 12
    assert (result["n_confirmed"], result["n_rejected"], result["n_changed_type"]) == (8, 2, 2)
    assert result["auto_precision"] == pytest.approx(8 / 12, abs=1e-6)
    assert result["correction_rate"] == pytest.approx(4 / 12, abs=1e-6)
    assert result["auto_precision"] + result["correction_rate"] == pytest.approx(1.0)
    assert result["sample_warning"] is False
    assert result["warning"] == ""
    assert result["min_n"] == 10
    assert result["note"] == ae.NOTE
    assert "本地估算、非独立验收" in result["note"]

    # Wilson 95% reference values (computed independently from the closed form).
    assert result["ci"]["method"] == "wilson"
    assert result["ci"]["level"] == 0.95
    assert result["ci"]["auto_precision"] == pytest.approx(
        {"point": 0.666667, "low": 0.390622, "high": 0.86188}, abs=1e-6
    )
    assert result["ci"]["correction_rate"] == pytest.approx(
        {"point": 0.333333, "low": 0.13812, "high": 0.609378}, abs=1e-6
    )

    per_type = {item["risk_type"]: item for item in result["per_type"]}
    assert [item["risk_type"] for item in result["per_type"]] == [
        "ppe_missing", "reagent_management", "spill_or_obstruction",
    ]  # sorted by n desc, then name
    ppe = per_type["ppe_missing"]
    assert (ppe["n_reviewed"], ppe["n_confirmed"], ppe["n_rejected"], ppe["n_changed_type"]) == (9, 7, 1, 1)
    assert ppe["auto_precision"] == pytest.approx(7 / 9, abs=1e-6)
    assert ppe["correction_rate"] == pytest.approx(2 / 9, abs=1e-6)
    assert ppe["ci"]["auto_precision"] == {"point": 0.777778, "low": 0.452589, "high": 0.936775}
    assert ppe["sample_warning"] is True
    assert "样本太少，仅供参考" in ppe["warning"]

    reag = per_type["reagent_management"]
    assert (reag["n_reviewed"], reag["n_confirmed"], reag["n_rejected"], reag["n_changed_type"]) == (2, 1, 1, 0)
    assert reag["auto_precision"] == 0.5
    assert reag["ci"]["auto_precision"] == {"point": 0.5, "low": 0.094531, "high": 0.905469}
    assert reag["sample_warning"] is True

    spill = per_type["spill_or_obstruction"]
    assert (spill["n_reviewed"], spill["auto_precision"], spill["correction_rate"]) == (1, 0.0, 1.0)
    assert spill["ci"]["auto_precision"] == {"point": 0.0, "low": 0.0, "high": 0.793451}
    assert spill["sample_warning"] is True

    # structural invariants
    assert result["n_reviewed"] == sum(t["n_reviewed"] for t in result["per_type"])
    assert result["n_confirmed"] == sum(t["n_confirmed"] for t in result["per_type"])
    assert result["n_rejected"] == sum(t["n_rejected"] for t in result["per_type"])
    assert result["n_changed_type"] == sum(t["n_changed_type"] for t in result["per_type"])
    for item in result["per_type"]:
        for key in ("auto_precision", "correction_rate"):
            block = item["ci"][key]
            assert 0.0 <= block["low"] <= block["point"] <= block["high"] <= 1.0

    # missed detections are explicitly not estimable
    assert result["missed_detections"]["estimable"] is False
    assert "未被模型报告的风险" in result["missed_detections"]["reason"]
    assert "漏报" in result["missed_detections"]["reason"]

    # written locally with the required fields
    saved = json.loads(out.read_text(encoding="utf-8"))
    for key in ("optin", "n_reviewed", "auto_precision", "correction_rate", "per_type", "ci", "note"):
        assert key in saved
    assert saved["optin"] is True
    assert saved["n_reviewed"] == 12
    assert saved["sources_checked"]["events_sqlite3"]["used_for_precision"] is True
    assert saved["sources_checked"]["memory_cases_json"]["used_for_precision"] is False
    assert saved["sources_checked"]["review_ledger"]["used_for_precision"] is False
    assert saved["diagnostics"]["source_counts"]["human_review_actions"] == 12


def test_wilson_reference_values():
    assert ae.wilson_interval(0, 0) is None
    assert ae.wilson_interval(8, 10) == pytest.approx({"low": 0.490162, "high": 0.943318}, abs=1e-6)
    assert ae.wilson_interval(5, 10) == pytest.approx({"low": 0.236593, "high": 0.763407}, abs=1e-6)
    assert ae.wilson_interval(0, 10) == pytest.approx({"low": 0.0, "high": 0.277533}, abs=1e-6)
    assert ae.wilson_interval(10, 10) == pytest.approx({"low": 0.722467, "high": 1.0}, abs=1e-6)
    assert ae.wilson_interval(8, 12) == pytest.approx({"low": 0.390622, "high": 0.86188}, abs=1e-6)
    # narrower at 90% than at 95%; interval always covers the point estimate
    lo90 = ae.wilson_interval(8, 12, level=0.90)
    lo95 = ae.wilson_interval(8, 12, level=0.95)
    assert lo90["low"] > lo95["low"] and lo90["high"] < lo95["high"]
    assert lo95["low"] <= 8 / 12 <= lo95["high"]


def test_wilson_invalid_inputs():
    for k, n in [(-1, 10), (11, 10), (1, -1), (4, 0)]:
        if n == 0 and k == 0:
            continue
        with pytest.raises(ValueError):
            ae.wilson_interval(k, n)
    with pytest.raises(ValueError):
        ae.wilson_interval(1, 10, level=1.0)
    with pytest.raises(ValueError):
        ae.wilson_interval(1.5, 10)  # type: ignore[arg-type]


def test_compute_estimate_is_pure_and_validates():
    records = [
        {"risk_type": "a", "outcome": "confirmed"},
        {"risk_type": "a", "outcome": "rejected"},
        {"risk_type": "b", "outcome": "changed_type"},
    ]
    r1 = ae.compute_estimate(records)
    r2 = ae.compute_estimate(list(records))
    assert r1 == r2
    assert r1["n_reviewed"] == 3 and r1["n_confirmed"] == 1
    assert r1["auto_precision"] == pytest.approx(1 / 3, abs=1e-6)
    assert r1["correction_rate"] == pytest.approx(2 / 3, abs=1e-6)
    assert r1["sample_warning"] is True and "样本太少，仅供参考" in r1["warning"]
    assert [t["risk_type"] for t in r1["per_type"]] == ["a", "b"]
    assert r1["note"] == ae.NOTE
    with pytest.raises(ValueError):
        ae.compute_estimate([{"risk_type": "a", "outcome": "maybe"}])
    with pytest.raises(ValueError):
        ae.compute_estimate([{"risk_type": "a", "outcome": "confirmed"}], min_n=0)


def test_sample_warning_threshold_per_type_and_overall():
    records = [{"risk_type": "ppe_missing", "outcome": "confirmed"} for _ in range(10)]
    records += [{"risk_type": "reagent_management", "outcome": "confirmed"} for _ in range(9)]
    result = ae.compute_estimate(records)
    assert result["sample_warning"] is False and result["warning"] == ""  # n=19
    by_type = {t["risk_type"]: t for t in result["per_type"]}
    assert by_type["ppe_missing"]["sample_warning"] is False
    assert by_type["ppe_missing"]["warning"] == ""  # n == 10 is enough
    assert by_type["reagent_management"]["sample_warning"] is True
    assert "样本太少，仅供参考" in by_type["reagent_management"]["warning"]  # n == 9
    exactly_ten = ae.compute_estimate(records[:10])
    assert exactly_ten["sample_warning"] is False
    assert exactly_ten["per_type"][0]["sample_warning"] is False


def test_no_reviewed_data_shape(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    conn.commit()
    conn.close()
    out = tmp_path / "estimate.json"
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, output_path=out)
    assert result is not None
    assert result["status"] == "no_reviewed_data"
    assert result["optin"] is True
    assert result["n_reviewed"] == 0
    assert result["n_confirmed"] == result["n_rejected"] == result["n_changed_type"] == 0
    assert result["auto_precision"] is None
    assert result["correction_rate"] is None
    assert result["per_type"] == []
    assert result["ci"]["auto_precision"] is None
    assert result["ci"]["correction_rate"] is None
    assert result["ci"]["method"] == "wilson"
    assert result["sample_warning"] is True
    assert result["warning"] == ae.NO_SAMPLE_TEXT
    assert result["missed_detections"]["estimable"] is False
    assert "本地估算、非独立验收" in result["note"]
    assert json.loads(out.read_text(encoding="utf-8"))["n_reviewed"] == 0


def test_missing_db_is_empty_estimate_and_is_not_created(tmp_path):
    missing = tmp_path / "nope" / "events.sqlite3"
    out = tmp_path / "estimate.json"
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=missing, output_path=out)
    assert result is not None
    assert result["status"] == "no_reviewed_data"
    assert result["n_reviewed"] == 0
    assert result["diagnostics"]["db_exists"] is False
    assert not missing.exists()
    assert not missing.parent.exists()  # estimator never creates the review DB/dir
    assert out.is_file()


# --------------------------------------------------------------------------- verdict semantics
def test_change_types_attributed_to_original_type(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "change-types", "flammable_near_heat",
                at=_ts(1), after_risk="reagent_management")
    _insert_hra(conn, "e2", "change-types", "flammable_near_heat",
                at=_ts(2), after_risk="ppe_missing")
    conn.commit()
    conn.close()
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, write=False)
    assert result["n_reviewed"] == 2
    assert result["n_changed_type"] == 2
    assert result["auto_precision"] == 0.0
    assert result["correction_rate"] == 1.0
    assert [t["risk_type"] for t in result["per_type"]] == ["flammable_near_heat"]
    assert result["per_type"][0]["n_changed_type"] == 2


def test_undo_semantics_latest_effective_verdict(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    # e1: confirm, then change-types, then that change-types was undone -> confirmed
    _insert_hra(conn, "e1", "confirm", "ppe_missing", at=_ts(1))
    _insert_hra(conn, "e1", "change-types", "ppe_missing", at=_ts(2),
                after_risk="reagent_management", undone=True)
    # e2: confirm was undone -> no effective verdict, not counted
    _insert_hra(conn, "e2", "confirm", "spill_or_obstruction", at=_ts(3), undone=True)
    # e3: reject undone, then confirm -> confirmed
    _insert_hra(conn, "e3", "reject", "food_or_drink", at=_ts(4), undone=True)
    _insert_hra(conn, "e3", "confirm", "food_or_drink", at=_ts(5))
    # mirrored event_reviews, as HumanReviewLoop.submit()/undo() would write
    for eid, acts in {
        "e1": ["confirm", "change-types", "undo"],
        "e2": ["confirm", "undo"],
        "e3": ["reject", "undo", "confirm"],
    }.items():
        for i, a in enumerate(acts):
            _insert_review(conn, eid, a, at=_ts(10 + i))
    conn.commit()
    conn.close()

    records, diag = ae.load_reviewed_records(db)
    got = {r["event_id"]: r["outcome"] for r in records}
    assert got == {"e1": "confirmed", "e3": "confirmed"}
    assert diag["source_counts"]["human_review_actions"] == 2
    assert diag["source_counts"]["event_reviews"] == 0  # HRA is authoritative for these events
    assert diag["undo_actions"] == 3  # e1 change-types, e2 confirm, e3 reject

    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, write=False)
    assert result["n_reviewed"] == 2 and result["n_confirmed"] == 2
    assert result["auto_precision"] == 1.0


def test_note_and_resolve_are_not_verdicts(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "confirm", "ppe_missing", at=_ts(1))
    _insert_hra(conn, "e1", "note", "ppe_missing", at=_ts(2))
    _insert_hra(conn, "e1", "resolve", "ppe_missing", at=_ts(3))
    _insert_hra(conn, "e2", "resolve", "spill_or_obstruction", at=_ts(4))
    conn.commit()
    conn.close()
    records, diag = ae.load_reviewed_records(db)
    assert [(r["event_id"], r["outcome"]) for r in records] == [("e1", "confirmed")]
    assert diag["non_verdict_actions"] == 3
    assert diag["human_review_verdicts"] == 1


def test_auto_reviewer_and_simulated_are_excluded(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e_auto", "confirm", "ppe_missing", reviewer="auto_dev_loop", at=_ts(1))
    _insert_hra(conn, "e_empty", "confirm", "ppe_missing", reviewer="", at=_ts(2))
    _insert_hra(conn, "e_system", "confirm", "ppe_missing", reviewer="system", at=_ts(3))
    _insert_hra(conn, "e_sim", "confirm", "ppe_missing", reviewer="alice",
                at=_ts(4), before_status="simulated")
    _insert_hra(conn, "e_human", "confirm", "ppe_missing", reviewer="bob", at=_ts(5))
    conn.commit()
    conn.close()

    records, diag = ae.load_reviewed_records(db)
    assert [(r["event_id"], r["reviewer"]) for r in records] == [("e_human", "bob")]
    assert diag["excluded_auto_reviewer"] == 3
    assert diag["excluded_simulated"] == 1
    assert diag["human_review_verdicts"] == 5

    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, write=False)
    assert result["n_reviewed"] == 1
    assert result["diagnostics"]["excluded_auto_reviewer"] == 3
    assert result["diagnostics"]["excluded_simulated"] == 1

    with_sim = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, write=False,
                                    include_simulated=True)
    assert with_sim["n_reviewed"] == 2
    assert with_sim["diagnostics"]["excluded_auto_reviewer"] == 3
    assert with_sim["diagnostics"]["excluded_simulated"] == 0


# --------------------------------------------------------------------------- fallback sources
def test_event_reviews_fallback_legacy(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    for eid, rt in [("e1", "ppe_missing"), ("e2", "reagent_management"), ("e3", "spill_or_obstruction"),
                    ("e4", "food_or_drink"), ("e5", "flammable_near_heat")]:
        _insert_event(conn, eid, rt, status="pending")
    _insert_review(conn, "e1", "confirm", reviewer="alice", at=_ts(1))
    _insert_review(conn, "e2", "reject", reviewer="bob", at=_ts(2))
    _insert_review(conn, "e3", "confirm", reviewer="carol", at=_ts(3))
    _insert_review(conn, "e3", "resolve", reviewer="carol", at=_ts(4))  # disposition after confirm
    _insert_review(conn, "e4", "confirm", reviewer="dave", at=_ts(5))
    _insert_review(conn, "e4", "undo", reviewer="dave", at=_ts(6))  # undone -> excluded
    _insert_review(conn, "e5", "confirm", reviewer="auto_dev_loop", at=_ts(7))
    conn.commit()
    conn.close()

    records, diag = ae.load_reviewed_records(db)
    got = {r["event_id"]: (r["outcome"], r["risk_type"], r["source"]) for r in records}
    assert got == {
        "e1": ("confirmed", "ppe_missing", "event_reviews"),
        "e2": ("rejected", "reagent_management", "event_reviews"),
        "e3": ("confirmed", "spill_or_obstruction", "event_reviews"),
    }
    assert diag["source_counts"]["event_reviews"] == 3
    assert diag["undo_actions"] == 1
    assert diag["excluded_auto_reviewer"] == 1
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, write=False)
    assert (result["n_reviewed"], result["n_confirmed"], result["n_rejected"], result["n_changed_type"]) == (3, 2, 1, 0)
    assert result["auto_precision"] == pytest.approx(2 / 3, abs=1e-6)


def test_events_fallback(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_event(conn, "e1", "ppe_missing", status="confirmed", reviewer="alice",
                  reviewed_at=_ts(1), finding={"status": "pending"})
    _insert_event(conn, "e2", "flammable_near_heat", status="rejected", reviewer="bob",
                  reviewed_at=_ts(2), finding={"status": "pending"})
    _insert_event(conn, "e3", "spill_or_obstruction", status="confirmed", reviewer="carol",
                  reviewed_at=_ts(3),
                  finding={"status": "confirmed", "review_verdict": "change-types",
                           "reviewed_risk_types": ["ppe_missing"], "reviewed_risk_type": "ppe_missing"})
    _insert_event(conn, "e4", "ppe_missing", status="confirmed", reviewer="alice",
                  reviewed_at=_ts(4), finding={"status": "simulated"})
    _insert_event(conn, "e5", "ppe_missing", status="confirmed", reviewer="",
                  reviewed_at=_ts(5), finding={"status": "pending"})
    _insert_event(conn, "e6", "ppe_missing", status="pending", reviewer="alice",
                  reviewed_at=_ts(6), finding={"status": "pending"})
    conn.commit()
    conn.close()

    records, diag = ae.load_reviewed_records(db)
    got = {r["event_id"]: (r["outcome"], r["risk_type"], r["source"]) for r in records}
    assert got == {
        "e1": ("confirmed", "ppe_missing", "events"),
        "e2": ("rejected", "flammable_near_heat", "events"),
        "e3": ("changed_type", "spill_or_obstruction", "events"),
    }
    assert diag["source_counts"]["events"] == 3
    assert diag["excluded_simulated"] == 1
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, write=False)
    assert (result["n_reviewed"], result["n_confirmed"], result["n_rejected"], result["n_changed_type"]) == (3, 1, 1, 1)


def test_same_event_in_both_tables_counted_once(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_event(conn, "e1", "ppe_missing", status="confirmed", reviewer="alice",
                  reviewed_at=_ts(2), finding={"status": "pending"})
    _insert_hra(conn, "e1", "confirm", "ppe_missing", at=_ts(1))
    _insert_review(conn, "e1", "confirm", at=_ts(2))  # mirror row written by submit()
    # e2 has only legacy event_reviews rows
    _insert_event(conn, "e2", "reagent_management", status="rejected", reviewer="bob",
                  reviewed_at=_ts(4), finding={"status": "pending"})
    _insert_review(conn, "e2", "reject", reviewer="bob", at=_ts(4))
    conn.commit()
    conn.close()

    records, diag = ae.load_reviewed_records(db)
    got = {r["event_id"]: r["source"] for r in records}
    assert got == {"e1": "human_review_actions", "e2": "event_reviews"}
    assert len(records) == 2
    assert diag["source_counts"] == {"human_review_actions": 1, "event_reviews": 1, "events": 0}
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, write=False)
    assert (result["n_reviewed"], result["n_confirmed"], result["n_rejected"]) == (2, 1, 1)


# --------------------------------------------------------------------------- read-only guarantee
def test_db_is_not_modified_and_ro_connection_cannot_write(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "confirm", "ppe_missing")
    conn.commit()
    conn.close()
    before = _sha256(db)
    tables_before = sqlite3.connect(db).execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()

    out = tmp_path / "estimate.json"
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, output_path=out)
    assert result["n_reviewed"] == 1
    assert _sha256(db) == before  # estimator did not write to the review DB
    assert not list(tmp_path.glob("events.sqlite3-*"))  # no journal/-wal side files left behind

    ro = ae._connect_ro(db)
    try:
        with pytest.raises(sqlite3.OperationalError):
            ro.execute("UPDATE events SET status='rejected'")
    finally:
        ro.close()
    assert _sha256(db) == before
    tables_after = sqlite3.connect(db).execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    assert tables_after == tables_before


def test_real_workspace_db_read_only_and_sources(tmp_path):
    if not REAL_DB.is_file():
        pytest.skip("reports/events.sqlite3 not present in this workspace")
    before = _sha256(REAL_DB)
    out = tmp_path / "real_estimate.json"
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=REAL_DB, output_path=out)
    assert result is not None
    assert result["optin"] is True
    assert result["status"] in ("ok", "no_reviewed_data")
    assert isinstance(result["n_reviewed"], int) and result["n_reviewed"] >= 0
    assert result["n_reviewed"] == result["n_confirmed"] + result["n_rejected"] + result["n_changed_type"]
    assert result["n_reviewed"] == sum(t["n_reviewed"] for t in result["per_type"])
    if result["n_reviewed"] == 0:
        assert result["auto_precision"] is None and result["correction_rate"] is None
    else:
        assert 0.0 <= result["auto_precision"] <= 1.0
        assert result["auto_precision"] + result["correction_rate"] == pytest.approx(1.0)
    assert "本地估算、非独立验收" in result["note"]
    assert result["missed_detections"]["estimable"] is False
    assert _sha256(REAL_DB) == before  # real DB untouched (read-only)

    sources = result["sources_checked"]
    assert sources["events_sqlite3"]["path"] == "reports/events.sqlite3"
    assert sources["events_sqlite3"]["used_for_precision"] is True
    assert sources["memory_cases_json"]["used_for_precision"] is False
    assert sources["review_ledger"]["used_for_precision"] is False
    assert out.is_file()


def test_inspect_sources_counts_other_local_feedback(tmp_path):
    root = tmp_path / "proj"
    (root / "reports" / "review_ledger").mkdir(parents=True)
    (root / "memory").mkdir(parents=True)
    db = root / "reports" / "events.sqlite3"
    conn = _new_db(db)
    _insert_event(conn, "e1", "ppe_missing", status="confirmed", reviewer="alice", reviewed_at=_ts(1))
    conn.commit()
    conn.close()
    (root / "memory" / "cases.json").write_text(json.dumps([
        {"case_id": "c1", "reviewer": "auto_dev_loop", "original_risk_type": "x", "correct_risk_type": "normal"},
        {"case_id": "c2", "reviewer": "alice", "original_risk_type": "y", "correct_risk_type": "ppe_missing"},
    ], ensure_ascii=False), encoding="utf-8")
    ledger_file = root / "reports" / "review_ledger" / "ledger.jsonl"
    ledger_file.write_text('{"a":1}\n', encoding="utf-8")

    sources = ae.inspect_sources(root)
    assert sources["events_sqlite3"]["path"] == "reports/events.sqlite3"
    assert sources["events_sqlite3"]["events"] == 1
    assert sources["events_sqlite3"]["human_review_actions"] == 0
    assert sources["events_sqlite3"]["used_for_precision"] is True
    cases = sources["memory_cases_json"]
    assert cases["total"] == 2
    assert cases["reviewers"] == {"auto_dev_loop": 1, "alice": 1}
    assert cases["human_like_reviewers"] == 1
    assert cases["used_for_precision"] is False
    ledger = sources["review_ledger"]
    assert ledger["total_bytes"] == ledger_file.stat().st_size
    assert ledger["files"] == {"ledger.jsonl": ledger_file.stat().st_size}
    assert ledger["used_for_precision"] is False


# --------------------------------------------------------------------------- writing / text view
def test_write_estimate_is_atomic_and_creates_parent(tmp_path):
    target = tmp_path / "deep" / "dir" / "estimate.json"
    result = ae.compute_estimate([{"risk_type": "a", "outcome": "confirmed"}] * 10)
    written = ae.write_estimate(result, output_path=target)
    assert written == target
    assert json.loads(target.read_text(encoding="utf-8"))["n_reviewed"] == 10
    assert list(target.parent.iterdir()) == [target]  # no leftover .tmp files


def test_estimate_write_false_does_not_create_output(tmp_path):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "confirm", "ppe_missing")
    conn.commit()
    conn.close()
    out = tmp_path / "estimate.json"
    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db, output_path=out, write=False)
    assert result["n_reviewed"] == 1
    assert not out.exists()


def test_clear_estimate_only_removes_estimate_file(tmp_path):
    root = tmp_path / "proj"
    (root / "reports").mkdir(parents=True)
    out = root / "reports" / "accuracy_estimates_r890.json"
    out.write_text('{"optin": true}', encoding="utf-8")
    db = root / "reports" / "events.sqlite3"
    db.write_bytes(b"keep-me")

    assert ae.clear_estimate(project_root=root) is True
    assert not out.exists()
    assert db.read_bytes() == b"keep-me"  # never touches the review DB
    assert ae.clear_estimate(project_root=root) is False  # already gone
    assert ae.clear_estimate(tmp_path / "other.json") is False


def test_describe_result_states(tmp_path):
    assert "未开启" in ae.describe_result(None)
    assert "未开启" in ae.describe_result(ae.disabled_status())
    empty = ae.compute_estimate([])
    assert "n=0" in ae.describe_result(empty)
    assert "暂时无法估算" in ae.describe_result(empty)

    records = ([{"risk_type": "ppe_missing", "outcome": "confirmed"}] * 8
               + [{"risk_type": "ppe_missing", "outcome": "rejected"}] * 1
               + [{"risk_type": "spill_or_obstruction", "outcome": "changed_type"}] * 1
               + [{"risk_type": "spill_or_obstruction", "outcome": "rejected"}] * 2)
    result = ae.compute_estimate(records)
    text = ae.describe_result(result)
    assert "本地估算、非独立验收" in text
    assert "n=12" in text
    assert "66.7%" in text
    assert "33.3%" in text
    assert "95% CI" in text
    assert "样本太少，仅供参考" in text  # per-type n=9 < 10
    assert "ppe_missing" in text and "spill_or_obstruction" in text
    assert "漏报" in text and "未被模型报告的风险" in text


# --------------------------------------------------------------------------- local-only / no network
def _imported_roots() -> set[str]:
    tree = ast.parse(MODULE_FILE.read_text(encoding="utf-8"))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                roots.add(node.module.split(".")[0])
    return roots


def test_module_imports_no_network_libraries():
    roots = _imported_roots()
    forbidden = {
        "urllib", "requests", "httpx", "http", "socket", "aiohttp", "websocket",
        "websockets", "ftplib", "smtplib", "telnetlib", "xmlrpc", "webbrowser",
        "ssl", "asyncio", "subprocess",
    }
    assert roots.isdisjoint(forbidden), f"unexpected network/process imports: {roots & forbidden}"
    # pure standard library + no project module imports (fully standalone)
    assert roots <= {
        "argparse", "json", "math", "os", "re", "sqlite3", "sys", "tempfile",
        "collections", "datetime", "pathlib", "statistics", "typing", "__future__",
    }
    source = MODULE_FILE.read_text(encoding="utf-8")
    for needle in ("urlopen", "requests.get", "requests.post", "httpx.", "socket.socket", "subprocess."):
        assert needle not in source


def test_estimate_does_not_open_sockets(tmp_path, monkeypatch):
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "confirm", "ppe_missing")
    conn.commit()
    conn.close()

    def _no_socket(*args, **kwargs):
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket, "socket", _no_socket)
    monkeypatch.setattr(socket, "create_connection", _no_socket)
    monkeypatch.setattr(urllib.request, "urlopen", _no_socket)

    result = ae.estimate_accuracy({"accuracy_optin": True}, db_path=db,
                                  output_path=tmp_path / "estimate.json")
    assert result["n_reviewed"] == 1
    assert result["optin"] is True


# --------------------------------------------------------------------------- CLI
def test_cli_on_off_run_roundtrip(tmp_path, capsys):
    prefs = tmp_path / "ux_preferences.json"
    prefs.write_text(json.dumps({"accuracy_optin": False, "human_review_enabled": True}), encoding="utf-8")
    db = tmp_path / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "confirm", "ppe_missing")
    _insert_hra(conn, "e2", "reject", "ppe_missing")
    conn.commit()
    conn.close()
    out = tmp_path / "estimate.json"
    root = tmp_path / "projroot"
    root.mkdir()

    assert ae.main(["on", "--prefs", str(prefs)]) == 0
    capsys.readouterr()
    assert ae.is_optin(prefs) is True

    rc = ae.main(["run", "--prefs", str(prefs), "--db", str(db), "--output", str(out),
                  "--project-root", str(root), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["optin"] is True and payload["n_reviewed"] == 2
    assert payload["auto_precision"] == 0.5 and payload["correction_rate"] == 0.5
    assert json.loads(out.read_text(encoding="utf-8"))["n_reviewed"] == 2

    # status --json reflects the switch
    assert ae.main(["status", "--prefs", str(prefs), "--output", str(out), "--json"]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["optin"] is True and status["output_exists"] is True

    assert ae.main(["off", "--prefs", str(prefs)]) == 0
    capsys.readouterr()
    assert ae.is_optin(prefs) is False
    assert json.loads(prefs.read_text(encoding="utf-8"))["human_review_enabled"] is True


def test_cli_diagnose_json(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "reports").mkdir(parents=True)
    (root / "memory").mkdir(parents=True)
    db = root / "reports" / "events.sqlite3"
    conn = _new_db(db)
    _insert_hra(conn, "e1", "confirm", "ppe_missing")
    conn.commit()
    conn.close()
    (root / "memory" / "cases.json").write_text("[]", encoding="utf-8")

    rc = ae.main(["diagnose", "--project-root", str(root), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["derived_records"] == 1
    assert payload["review_diagnostics"]["source_counts"]["human_review_actions"] == 1
    assert payload["sources"]["events_sqlite3"]["events"] == 0
    assert payload["sources"]["memory_cases_json"]["total"] == 0


def test_cli_default_status_and_help(capsys):
    assert ae.main([]) == 0
    text = capsys.readouterr().out
    assert "accuracy_optin" in text and "不访问网络" in text
    assert ae.main(["status", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["optin"] is False
    assert payload["output"] == str(ae.DEFAULT_OUTPUT_PATH)
    assert ae.main(["no-such-command"]) == 2

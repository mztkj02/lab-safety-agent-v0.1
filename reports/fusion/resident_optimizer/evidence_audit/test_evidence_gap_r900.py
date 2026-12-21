"""r900 evidence-audit: online r884+ wiring — alert evidence integrity + rollback + verify.

All Flask calls use create_app() on tmp_path; fake pipeline payload gives
auto_candidate without model/network. EA-08 (ledger run <-> alert row digest/existence
binding) and EA-09 (rollback rewinds AlertDebouncer state + alerts) were fixed in
r911; EA-10 already passes after verify_ledger recover_tail=False default (r920).
No strict xfails remain in this file.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
for _p in (str(ROOT), str(ROOT / "src"), str(ROOT / "app")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _load_r884_helpers():
    spec = importlib.util.spec_from_file_location(
        "_r900_r884_test_helpers", ROOT / "tests" / "test_wiring_mainpath_r884.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rr = _load_r884_helpers()
from autonomous_risk_orchestrator import GENESIS_HASH, compute_record_hash  # noqa: E402
from server import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in rr.LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    yield


def _online(tmp_path):
    proj = rr._project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = rr._FakePool(
        rr._api_payload([copy.deepcopy(rr.REAGENT_AUTO)])
    )
    return proj, app, app.test_client()


def _frame_post(client, tag, camera_id="cam-x"):
    """Send distinct bytes per frame: r895 treats equal content_hash as the same frame."""
    original = rr.PNG
    try:
        rr.PNG = b"\x89PNG\r\n\x1a\n" + str(tag).encode("utf-8").ljust(80, b"_")
        return rr._post(client, camera_id=camera_id)
    finally:
        rr.PNG = original


def _two_auto(client):
    d1 = _frame_post(client, "frame-1").get_json()
    d2 = _frame_post(client, "frame-2").get_json()
    assert d1["decision"] == "auto_candidate" and d2["decision"] == "auto_candidate"
    assert d1["mainpath"]["alert"]["alert_active"] is False
    assert d2["mainpath"]["alert"]["alert_triggered"] is True
    assert d2["evidence_ledger"]["ok"] is True
    return d1, d2


def test_online_two_frame_alert_and_run_ledger_chain_positive(tmp_path):
    proj, app, client = _online(tmp_path)
    d1, d2 = _two_auto(client)
    assert [d1["evidence_ledger"]["index"], d2["evidence_ledger"]["index"]] == [0, 1]
    assert d2["evidence_ledger"]["prev_hash"] == d1["evidence_ledger"]["record_hash"]
    assert d2["mainpath"]["alert"]["consecutive_auto_frames"] == 2
    assert d2["mainpath"]["alert"]["required_frames"] == 2
    assert d2["mainpath"]["alert"]["alert_status"] == "pending_human_confirmation"
    assert d2["mainpath"]["alert"]["alert_id"].startswith("ALERT-")

    store = app.config["REVIEW_LOOP"].evidence_store
    entries, _ = store.load_ledger()
    assert len(entries) == 2
    prev = GENESIS_HASH
    for index, entry in enumerate(entries):
        assert entry["index"] == index and entry["record"]["seq"] == index
        assert entry["record"]["record_type"] == "analysis_run_r884"
        assert entry["prev_hash"] == prev
        assert entry["record_hash"] == compute_record_hash(prev, entry["record"])
        prev = entry["record_hash"]
    trigger = entries[1]["record"]["alert"]
    assert trigger["alert_id"] == d2["mainpath"]["alert"]["alert_id"]
    assert trigger["alert_triggered"] is True and trigger["alert_active"] is True
    alerts_dir = proj / "reports" / "alerts_r884"
    alert_rows = [json.loads(x) for x in (alerts_dir / "alerts.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(alert_rows) == 1
    assert alert_rows[0]["alert_id"] == trigger["alert_id"]
    assert alert_rows[0]["risk_types"] == ["reagent_management"]
    assert alert_rows[0]["confirmed"] is False and alert_rows[0]["auto_confirm"] is False
    verified = client.get("/api/evidence/verify").get_json()
    assert verified["ok"] is True and verified["n_records"] == 2
    assert client.get("/api/alerts").get_json()["count"] == 1


def test_r895_identical_frame_content_does_not_extend_streak(tmp_path):
    _proj, _app, client = _online(tmp_path)
    d1 = rr._post(client, camera_id="cam-x").get_json()  # original rr.PNG bytes
    d2 = rr._post(client, camera_id="cam-x").get_json()  # identical bytes again
    assert d1["mainpath"]["alert"]["consecutive_auto_frames"] == 1
    assert d2["mainpath"]["alert"]["alert_triggered"] is False
    assert d2["mainpath"]["alert"]["consecutive_auto_frames"] == 1
    assert d2["mainpath"]["alert"].get("duplicate_frame") is True
    assert client.get("/api/alerts").get_json()["count"] == 0

    # A genuinely new frame after the duplicate is still only frame 2 -> triggers.
    d3 = _frame_post(client, "new-frame-after-duplicate").get_json()
    assert d3["mainpath"]["alert"]["alert_triggered"] is True
    assert d3["mainpath"]["alert"]["consecutive_auto_frames"] == 2
    assert client.get("/api/alerts").get_json()["count"] == 1


# r911: EA-08 fixed — run ledger entry carries the canonical alert-row digest; verify
# recomputes it and fails on edits. (/api/alerts raw read is still server-side follow-up.)
def test_alert_record_tamper_is_detected_by_evidence_verify(tmp_path):
    proj, app, client = _online(tmp_path)
    _two_auto(client)
    alerts_path = proj / "reports" / "alerts_r884" / "alerts.jsonl"
    rows = alerts_path.read_text(encoding="utf-8").splitlines()
    row = json.loads(rows[0])
    row["risk_types"] = ["forged_risk"]
    row["status"] = "confirmed_by_tamper"
    row["confirmed"] = True
    alerts_path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    # r921 server handoff fixed: the row stays visible for diagnosis but is never trusted/confirmed.
    served = client.get("/api/alerts").get_json()
    assert served["evidence_ok"] is False
    assert served["alert_bindings"]["ok"] is False
    assert "alert_digest_mismatch" in {e["error"] for e in served["alert_bindings"]["errors"]}
    assert served["alerts"][0]["confirmed"] is False
    assert served["alerts"][0]["verified"] is False
    assert served["alerts"][0]["not_trusted"] is True and served["alerts"][0]["invalid"] is True
    assert served["alerts"][0]["status"] == "invalid_evidence"
    verified = client.get("/api/evidence/verify").get_json()
    assert verified["ok"] is False, "tampered alert evidence must not verify cleanly"


# r911: EA-08 fixed — every alert_id referenced by a run record must still exist.
def test_deleted_alert_record_is_detected_by_evidence_verify(tmp_path):
    proj, app, client = _online(tmp_path)
    d1, d2 = _two_auto(client)
    alerts_path = proj / "reports" / "alerts_r884" / "alerts.jsonl"
    alerts_path.write_text("", encoding="utf-8")
    assert client.get("/api/alerts").get_json()["count"] == 0
    verified = client.get("/api/evidence/verify").get_json()
    assert verified["ok"] is False, "triggered alert in ledger but alert store is empty"


# r911: EA-09 fixed — rollback_to also removes the removed runs' alert rows and resets
# the corresponding AlertDebouncer camera state.
def test_evidence_rollback_also_rewinds_online_alert_state(tmp_path):
    proj, app, client = _online(tmp_path)
    _d1, d2 = _two_auto(client)
    old_alert_id = d2["mainpath"]["alert"]["alert_id"]
    store = app.config["REVIEW_LOOP"].evidence_store
    rolled = store.rollback_to(0)
    assert rolled["ok"] is True and rolled["kept"] == 1
    assert client.get("/api/evidence/verify").get_json()["ok"] is True

    alerts = client.get("/api/alerts").get_json()
    assert alerts["count"] == 0, "rolled-back alert must not stay visible/active"
    state = json.loads((proj / "reports" / "alerts_r884" / "state.json").read_text(encoding="utf-8"))
    cam = (state.get("cameras") or {}).get("cam-x") or {}
    assert cam.get("alert_active") is not True and cam.get("streak", 0) == 0

    d3 = _frame_post(client, "frame-3-after-rollback").get_json()
    assert d3["ok"] is True
    alert3 = d3["mainpath"]["alert"]
    assert alert3.get("alert_active") is False, "first auto after rollback must not be active from stale pre-rollback streak"
    assert alert3.get("consecutive_auto_frames") == 1


# r920: EA-10 fixed by verify_ledger(recover_tail=False) default (r896 P2 W3-SH-03; 01:52).
# Was a strict xfail in r900; assertions unchanged plus no-quarantine check.
def test_evidence_verify_does_not_silently_recover_corrupt_ledger_tail(tmp_path):
    proj, app, client = _online(tmp_path)
    _two_auto(client)
    ledger = proj / "reports" / "review_ledger" / "ledger.jsonl"
    lines = ledger.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    lines[-1] = lines[-1][: len(lines[-1]) // 2]
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
    corrupted = ledger.read_bytes()
    response = client.get("/api/evidence/verify")
    payload = response.get_json()
    assert payload["ok"] is False, "malformed ledger tail must fail verification, not be auto-repaired"
    assert ledger.read_bytes() == corrupted, "read_only verification must not rewrite the ledger"
    quarantine = proj / "reports" / "review_ledger" / "quarantine"
    assert not (quarantine.exists() and any(quarantine.iterdir()))

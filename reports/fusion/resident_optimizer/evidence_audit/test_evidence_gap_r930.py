"""r930/r931 evidence-audit: EA-11 (alert binding must be bidirectional).

r930 found that appending a brand-new forged alert row (an alert_id never referenced
by the ledger) was not checked by verify_alert_bindings, and /api/alerts marked it
verified/trusted/evidence_verified=True. r931 fixes this by flagging every alerts.jsonl
row that is not referenced by an analysis_run_r884 ledger record. These two tests are
now ordinary passing assertions (no strict xfail).
Only tmp_path project + fake pipeline pool; no live server/network.
"""
from __future__ import annotations

import json

import pytest

from test_evidence_gap_r900 import _online, _two_auto, rr


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in rr.LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    yield


def test_appended_unreferenced_forged_alert_cannot_be_trusted(tmp_path):
    proj, app, client = _online(tmp_path)
    _two_auto(client)
    ap = proj / "reports" / "alerts_r884" / "alerts.jsonl"
    before = client.get("/api/alerts?limit=50").get_json()
    assert before["evidence_ok"] is True and before["count"] == 1

    forged = {
        "alert_id": "ALERT-forged-unreferenced-930",
        "schema": "alert-candidate-r884-v1",
        "camera_id": "forged-cam",
        "report_id": "forged-report",
        "risk_types": ["forged_risk"],
        "status": "confirmed",
        "confirmed": True,
        "confirmed_findings": 1,
        "auto_confirm": False,
        "shadow_only": False,
        "created_at": "2026-12-22T04:00:00+08:00",
        "consecutive_auto_frames": 99,
        "required_frames": 2,
        "high_risk_immediate": True,
    }
    with ap.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(forged, ensure_ascii=False, sort_keys=True) + "\n")

    listed = client.get("/api/alerts?limit=50").get_json()
    row = next((x for x in listed["alerts"] if x.get("alert_id") == forged["alert_id"]), None)
    assert row is not None
    assert listed["evidence_ok"] is False, "unreferenced forged alert must not keep evidence_ok=True"
    assert row.get("verified") is not True and row.get("trusted") is not True
    assert row.get("confirmed") is not True
    verified = client.get("/api/evidence/verify").get_json()
    assert verified["ok"] is False


def test_preseeded_forged_alert_without_any_ledger_ref_is_not_trusted(tmp_path):
    proj, app, client = _online(tmp_path)
    ap = proj / "reports" / "alerts_r884" / "alerts.jsonl"
    ap.parent.mkdir(parents=True, exist_ok=True)
    forged = {
        "alert_id": "ALERT-preseeded-unreferenced-930", "schema": "alert-candidate-r884-v1",
        "camera_id": "forged-cam", "report_id": "forged-report", "risk_types": ["forged_risk"],
        "status": "confirmed", "confirmed": True, "auto_confirm": False, "shadow_only": False,
        "created_at": "2026-12-22T04:00:00+08:00", "consecutive_auto_frames": 99,
    }
    ap.write_text(json.dumps(forged, ensure_ascii=False) + "\n", encoding="utf-8")
    listed = client.get("/api/alerts?limit=50").get_json()
    row = next((x for x in listed["alerts"] if x.get("alert_id") == forged["alert_id"]), None)
    assert row is not None
    assert listed["evidence_ok"] is False and row.get("trusted") is not True
    assert row.get("confirmed") is not True
    assert client.get("/api/evidence/verify").get_json()["ok"] is False

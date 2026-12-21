"""R896 P2 handoff: PREFS-04 (default-path escalation) + PREFS-10 (incident/ledger producers).

Flask test_client end-to-end against a tmp project copy (no network/LLM).
"""
from __future__ import annotations

import copy
import time

import pytest

from test_wiring_mainpath_r884 import PNG, REAGENT_AUTO, _FakePool, _api_payload, _post, _project
from server import create_app
from risk_ledger import RiskLedger


def _esc_finding():
    f = copy.deepcopy(REAGENT_AUTO)
    f.update({"location": "lab1", "instance_id": "inst-A", "bbox": [10, 10, 30, 30], "track_id": ""})
    return f


def _ledger_finding():
    return _esc_finding()


def _wait_escalated(client, alert_id, timeout=6.0):
    deadline = time.monotonic() + timeout
    snap = None
    while time.monotonic() < deadline:
        snap = client.get("/api/alerts/escalation").get_json()
        row = next((a for a in (snap.get("alerts") or []) if a.get("alert_id") == alert_id), None)
        if row and row.get("status") == "escalated" and row.get("escalated_at"):
            return snap
        time.sleep(0.03)
    assert snap is not None
    pytest.fail(f"escalation did not reach escalated within {timeout}s: {snap.get('alerts')}")


def test_default_path_alert_escalation_ack_stops_and_survives_restart(tmp_path, monkeypatch):
    """报警 → 未 ack → 重复提醒/升级 → ack 后停止；状态跨 create_app 重启保留。"""
    monkeypatch.setenv("SAFETY_ALERT_FIRST_REMINDER_S", "0.05")
    monkeypatch.setenv("SAFETY_ALERT_REMINDER_INTERVAL_S", "0.05")
    monkeypatch.setenv("SAFETY_ALERT_ESCALATE_AFTER_S", "0.12")
    monkeypatch.setenv("SAFETY_ALERT_MAX_REMINDERS", "3")
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([_ledger_finding()]))
    client = app.test_client()

    r1 = _post(client, name="esc-1.png", camera_id="cam-esc", file_bytes=PNG + b"-esc-1")
    assert r1.status_code == 200
    d1 = r1.get_json()
    assert d1["mainpath"]["alert"]["alert_triggered"] is False
    e0 = client.get("/api/alerts/escalation").get_json()
    assert e0["ok"] is True and e0["count"] == 0

    r2 = _post(client, name="esc-2.png", camera_id="cam-esc", file_bytes=PNG + b"-esc-2")
    assert r2.status_code == 200
    d2 = r2.get_json()
    assert d2["mainpath"]["alert"]["alert_triggered"] is True
    source_alert_id = d2["mainpath"]["alert"]["alert_id"]
    e1 = client.get("/api/alerts/escalation").get_json()
    assert e1["ok"] is True and e1["count"] == 1
    rec = e1["alerts"][0]
    eid = rec["alert_id"]
    assert rec["source_alert_id"] == source_alert_id
    assert rec["wired_into_default_pipeline"] is True
    assert rec["status"] in ("pending_ack", "reminded", "escalated")

    snap = _wait_escalated(client, eid)
    a = snap["alerts"][0]
    assert a["status"] == "escalated" and a["escalated_at"] is not None
    assert a["reminders"] >= 1
    assert snap["audit_ok"] is True
    assert snap["summary"]["notifications_sent"] >= 1
    reminders_before = a["reminders"]
    assert (proj / "reports" / "alerts_r884" / "escalation.json").exists()

    # "重启"：同一 project 再 create_app → 从 escalation.json 恢复。
    app2 = create_app(proj)
    client2 = app2.test_client()
    snap2 = client2.get("/api/alerts/escalation").get_json()
    assert snap2["count"] == 1
    row2 = snap2["alerts"][0]
    assert row2["alert_id"] == eid and row2["status"] == "escalated"
    # snapshot() ticks before returning; the still-unacked timer may legitimately fire once
    # between the first snapshot and this post-restart snapshot. Baseline for "ack stops it"
    # must be the reminder count immediately before the ack, not a stale pre-tick value.
    reminders_before = row2["reminders"]

    ack = client2.post(f"/api/alerts/escalation/{eid}/ack", json={"reviewer": "值班员", "note": "已收到"})
    assert ack.status_code == 200 and ack.get_json()["ok"] is True
    assert ack.get_json()["alert"]["status"] == "acknowledged"
    time.sleep(0.12)
    after_ack = client2.get("/api/alerts/escalation").get_json()["alerts"][0]
    assert after_ack["status"] == "acknowledged"
    assert after_ack["reminders"] == reminders_before, "ack 后 tick 不应再发提醒/升级"

    # ack 后才能 resolve（否则 manager 返 must_acknowledge_before_resolve）。
    res = client2.post(f"/api/alerts/escalation/{eid}/resolve", json={"reviewer": "值班员", "note": "已处置"})
    assert res.status_code == 200 and res.get_json()["alert"]["status"] == "resolved"
    time.sleep(0.08)
    done = client2.get("/api/alerts/escalation").get_json()["alerts"][0]
    assert done["status"] == "resolved"

    # 参数校验/错误码
    assert client2.post(f"/api/alerts/escalation/{eid}/ack", json={}).status_code == 400
    assert client2.post("/api/alerts/escalation/NO-SUCH/ack", json={"reviewer": "x"}).status_code == 404


def test_analyze_feeds_incidents_and_ledger_and_get_apis_show_records(tmp_path):
    """一次成功 analyze → incidents.sqlite3 + risk_ledger.sqlite3 → GET 只读 API 可见。"""
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([_esc_finding()]))
    client = app.test_client()

    r = _post(client, name="ledger-1.png", file_bytes=PNG + b"-ledger-1")
    assert r.status_code == 200, r.get_data(as_text=True)
    d = r.get_json()
    assert d["ok"] is True
    report_id = d["report_id"]
    assert d["p2_observers"]["incidents"]["ok"] is True
    assert d["p2_observers"]["incidents"]["seen_events"] >= 1
    assert d["p2_observers"]["ledger"]["ok"] is True
    assert d["p2_observers"]["ledger"]["observed"] >= 1

    inc = client.get("/api/incidents").get_json()
    assert inc["ok"] is True and inc["count"] >= 1
    row = inc["incidents"][0]
    assert row["risk_type"] == "reagent_management" and row["state"] == "open"
    assert row["zone"] == "lab1" and row["last_event_id"]
    assert inc["health"]["persistent"] is True

    led = client.get("/api/risk-ledger").get_json()
    assert led["ok"] is True and led["count"] >= 1
    ent = next(e for e in led["entries"] if e["container_id"].startswith(report_id + ":inst-A"))
    assert ent["status"] == "ok"
    evidence = ent["visible_image_evidence"]
    assert any(e.get("fingerprint") for e in evidence)
    assert ent["ledger_registered_facts"] == {}
    assert ent["last_decision"]["risk_type"] == "reagent_management"

    # 只读 GET 不重复生产；read only 不产生新版本
    version_before = ent["version"]
    assert client.get("/api/incidents").get_json()["count"] == inc["count"]
    assert client.get("/api/risk-ledger").get_json()["count"] == led["count"]
    led2 = client.get("/api/risk-ledger").get_json()
    ent2 = next(e for e in led2["entries"] if e["container_id"] == ent["container_id"])
    assert ent2["version"] == version_before

    assert client.get("/api/incidents?state=nonsense").status_code == 400
    assert client.get("/api/incidents?limit=0").status_code == 400


def test_analyze_survives_broken_incident_observer(tmp_path):
    """producer 失败不能拖垮 analyze；ledger producer 仍然工作。"""
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["INCIDENT_SERVICE"] = object()  # no .observe → observer collects error
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([_ledger_finding()]))
    client = app.test_client()
    r = _post(client, name="broken-obs.png", file_bytes=PNG + b"-broken-obs")
    assert r.status_code == 200
    d = r.get_json()
    assert d["ok"] is True and d["p2_observers"]["incidents"]["ok"] is False
    assert d["p2_observers"]["ledger"]["ok"] is True
    assert client.get("/api/risk-ledger").get_json()["count"] >= 1


def test_risk_ledger_merge_observation_preserves_registered_facts(tmp_path):
    ledger = RiskLedger(enabled=True, path=str(tmp_path / "ledger.sqlite3"))
    try:
        first = ledger.put("c1", ledger_registered_facts={"name": "ethanol", "hazard_class": "flammable"})
        merged = ledger.merge_observation(
            "c1", visible_image_evidence=[{"fingerprint": "fp-1", "summary": "bottle", "observed_at": "2026-12-11T06:00:00Z"}],
            last_decision={"risk_type": "reagent_management", "status": "confirmed"},
        )
        assert merged["applied"] is True and merged["entry"]["version"] == first["entry"]["version"] + 1
        got = ledger.get("c1")
        assert got["ledger_registered_facts"] == {"name": "ethanol", "hazard_class": "flammable"}
        assert [e["fingerprint"] for e in got["visible_image_evidence"]] == ["fp-1"]
        assert got["entry"]["last_decision"] == {"risk_type": "reagent_management", "status": "confirmed"}
        # same fingerprint again is idempotent in the evidence list (still one version bump)
        ledger.merge_observation("c1", visible_image_evidence=[
            {"fingerprint": "fp-1"}, {"fingerprint": "fp-2", "summary": "second"}])
        got2 = ledger.get("c1")
        assert [e["fingerprint"] for e in got2["visible_image_evidence"]] == ["fp-1", "fp-2"]
        assert got2["ledger_registered_facts"]["name"] == "ethanol"
    finally:
        ledger.close()

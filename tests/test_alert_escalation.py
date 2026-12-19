"""Tests for shadow alert escalation prototype (mock only; no network/WeChat)."""
import copy, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from alert_escalation import AlertEscalationManager, RecordingNotifier  # noqa: E402


def frame(cam="cam1", track="t1", risk="ppe_missing", *, triggered=True, record_hash="r0", reasons=None):
    return {"camera_id": cam, "track_id": track, "alert_triggered_this_frame": triggered,
            "alert_candidate_after_debounce": triggered, "record_hash": record_hash, "ledger_index": 0,
            "reasons": reasons or ["debounce_risk"], "candidate_results": [
                {"risk_type": risk, "decision": "risk_candidate", "reasons": ["test_reason"]}],
            "confirmed_findings": 0, "auto_confirm": False, "shadow_only": True}


def test_alert_lifecycle_reminder_escalation_ack_resolve():
    n = RecordingNotifier(); m = AlertEscalationManager(n, first_reminder_s=30, escalate_after_s=120, max_reminders=3)
    r = m.ingest_frame(frame(), now_s=0)
    assert r["created"] and r["alert_id"] == "ALERT-0001"
    a = m.get_alert("ALERT-0001"); assert a["status"] == "pending_ack"
    assert m.tick(now_s=29)["events"] == []
    t30 = m.tick(now_s=30); assert t30["ok"] and any(e["kind"] == "reminder" for e in t30["events"])
    assert m.get_alert("ALERT-0001")["status"] == "reminded"
    t120 = m.tick(now_s=120); kinds = [e["kind"] for e in t120["events"]]
    assert "reminder" in kinds and "escalation" in kinds
    a = m.get_alert("ALERT-0001"); assert a["status"] == "escalated" and a["escalated_at"] == 120.0
    assert m.acknowledge("ALERT-0001", "human-A", "looking", now_s=125)["ok"]
    before = len(n.sent); ev = m.tick(now_s=400)
    assert ev["events"] == [] and len(n.sent) == before
    assert m.resolve("ALERT-0001", "human-A", "false alarm / checked", now_s=410)["ok"]
    assert m.get_alert("ALERT-0001")["status"] == "resolved"
    assert m.verify_audit()["ok"]


def test_dedup_same_track_risk_and_separate_tracks():
    m = AlertEscalationManager(RecordingNotifier())
    assert m.ingest_frame(frame(), now_s=0)["created"]
    r2 = m.ingest_frame(frame(), now_s=1)
    assert not r2["created"] and r2["deduplicated"]
    assert m.ingest_frame(frame(track="t2"), now_s=2)["created"]
    assert m.ingest_frame(frame(risk="spill_or_obstruction"), now_s=2)["created"]
    assert len(m.alerts) == 3
    assert m.get_alert("ALERT-0001")["seen_count"] == 2


def test_resolved_alert_recurrence_creates_new():
    m = AlertEscalationManager(RecordingNotifier(), first_reminder_s=5)
    m.ingest_frame(frame(), now_s=0); m.acknowledge("ALERT-0001", "u", now_s=1); m.resolve("ALERT-0001", "u", "", now_s=2)
    r = m.ingest_frame(frame(record_hash="r-new"), now_s=100)
    assert r["created"] and r["alert_id"] == "ALERT-0002"


def test_non_alert_frame_ignored_and_malformed_fail_closed():
    m = AlertEscalationManager(RecordingNotifier())
    assert m.ingest_frame(frame(triggered=False), now_s=0)["events"] == []
    assert m.ingest_frame(None, now_s=1)["ok"] is False
    assert m.ingest_frame({"foo": "bar"}, now_s=2)["ok"] is True
    assert len(m.alerts) == 0


def test_threshold_configurable_and_boundaries():
    m = AlertEscalationManager(RecordingNotifier(), first_reminder_s=5, escalate_after_s=10, max_reminders=1)
    m.ingest_frame(frame(), now_s=0)
    assert m.tick(now_s=4.99)["events"] == []
    assert any(e["kind"] == "reminder" for e in m.tick(now_s=5)["events"])
    assert m.tick(now_s=9.99)["events"] == []  # max_reminders=1, not escalated yet
    ev = m.tick(now_s=10); assert [e["kind"] for e in ev["events"]] == ["escalation"]
    assert m.tick(now_s=50)["events"] == []


def test_max_reminders_bounded():
    m = AlertEscalationManager(RecordingNotifier(), first_reminder_s=10, escalate_after_s=100, max_reminders=2)
    m.ingest_frame(frame(), now_s=0)
    assert len([e for e in m.tick(now_s=10)["events"] if e["kind"] == "reminder"]) == 1
    assert len([e for e in m.tick(now_s=20)["events"] if e["kind"] == "reminder"]) == 1
    assert m.tick(now_s=30)["events"] == []
    a = m.get_alert("ALERT-0001"); assert a["reminders"] == 2 and a["status"] == "reminded"


def test_clock_regression_fail_closed():
    m = AlertEscalationManager(RecordingNotifier())
    m.ingest_frame(frame(), now_s=100)
    r = m.tick(now_s=50)
    assert r["ok"] is False and r["error"] == "clock_regression_fail_closed"
    assert m.get_alert("ALERT-0001")["status"] == "pending_ack"
    assert m.acknowledge("ALERT-0001", "u", now_s=90)["ok"] is False


def test_ack_requires_manual_and_resolve_requires_ack():
    m = AlertEscalationManager(RecordingNotifier())
    m.ingest_frame(frame(), now_s=0)
    assert m.resolve("ALERT-0001", "u", "", now_s=1)["ok"] is False
    assert m.acknowledge("ALERT-0001", "u", "", now_s=1)["ok"]
    assert m.acknowledge("ALERT-0001", "u", "", now_s=2)["ok"] is False
    assert m.resolve("ALERT-0001", "u", "done", now_s=3)["ok"]
    assert m.resolve("ALERT-0001", "u", "done", now_s=4)["ok"] is False
    assert m.acknowledge("no-such", "u", now_s=5)["ok"] is False


def test_sender_failure_retries_and_audit_records():
    n = RecordingNotifier(fail_attempts=3); m = AlertEscalationManager(n, first_reminder_s=10, max_send_attempts=3)
    m.ingest_frame(frame(), now_s=0)
    ev = m.tick(now_s=10)["events"][0]
    assert ev["kind"] == "reminder" and ev["ok"] is False and ev["attempts"] == 3
    assert n.sent == [] and len(n.attempts) == 3
    # next reminder attempt at t=20 succeeds (fail budget exhausted)
    ev2 = [e for e in m.tick(now_s=20)["events"] if e["kind"] == "reminder"][0]
    assert ev2["ok"] is True and len(n.sent) == 1
    assert any(a["kind"] == "notification_failed" for a in m.audit)


def test_input_not_mutated_and_never_auto_confirms():
    n = RecordingNotifier(); m = AlertEscalationManager(n)
    f = frame(); before = copy.deepcopy(f)
    m.ingest_frame(f, now_s=0); m.tick(now_s=30)
    assert f == before
    for a in m.alerts:
        assert a["confirmed"] is False and a["confirmed_findings"] == 0 and a["auto_confirm"] is False
        assert a["shadow_only"] is True and a["wired_into_default_pipeline"] is False
    for msg in n.sent:
        assert msg["mock_only"] is True and msg["confirmed"] is False and msg["auto_confirm"] is False
    assert m.summary()["confirmed_findings"] == 0 and m.summary()["auto_confirm"] is False
    assert m.verify_audit()["ok"]


def test_audit_chain_tamper_detected():
    m = AlertEscalationManager(RecordingNotifier())
    m.ingest_frame(frame(), now_s=0); m.tick(now_s=30)
    assert m.verify_audit()["ok"]
    m._audit[0]["data"]["alert_id"] = "TAMPER"
    v = m.verify_audit(); assert v["ok"] is False and v["first_bad"] == 0


def test_no_network_wechat_and_only_mock_notifier():
    import ast
    n = RecordingNotifier(); m = AlertEscalationManager(n, first_reminder_s=1, escalate_after_s=2)
    m.ingest_frame(frame(), now_s=0); m.tick(now_s=3)
    assert len(n.sent) >= 1
    # source module must not import network/wechat clients (AST import check, not docstring text)
    src = Path(ROOT / "src" / "alert_escalation.py").read_text(encoding="utf-8")
    mods = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0].lower() for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0].lower())
    for forbidden in ("requests", "urllib", "wechat", "smtplib", "socket", "http"):
        assert forbidden not in mods


def test_summary_counts():
    m = AlertEscalationManager(RecordingNotifier())
    m.ingest_frame(frame(cam="c1"), now_s=0); m.ingest_frame(frame(cam="c2"), now_s=0)
    m.tick(now_s=30); m.acknowledge("ALERT-0001", "u", now_s=31)
    s = m.summary(); assert s["alerts"] == 2 and s["status_counts"] == {"acknowledged": 1, "reminded": 1}
    assert s["notifications_sent"] == 2

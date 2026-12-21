"""R896 PREFS-02/03/06/07 回归测试（只读临时目录；不联网）。"""
from __future__ import annotations

import copy
import threading
import time
from datetime import datetime, timezone

import pytest

import preferences_r885 as prefs_mod
from alert_escalation import AlertEscalationManager, RecordingNotifier
from events import EventStore
from incidents import IncidentService, event_store_observation

T0 = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)


def _report():
    return {
        "sample_id": "s1",
        "generated_at": T0.isoformat(),
        "findings": [{
            "risk_type": "spill", "severity": "high", "status": "candidate",
            "location": "lab1", "evidence": "liquid spill", "bbox": [1, 1, 2, 2],
        }],
    }


def test_resolved_review_event_closes_incident(tmp_path):
    """PREFS-02: 已 review=resolved 的事件必须能把 open incident 关掉。"""
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(), report_id="r1")
    ev = store.list_events()[0]
    assert ev["status"] == "candidate"
    svc = IncidentService(tmp_path / "incidents.sqlite3", now=lambda: T0)
    created = svc.observe(event_store_observation(ev))
    assert created["action"] == "created"
    assert created["incident"]["state"] == "open"

    reviewed = store.review_event(ev["event_id"], "resolve", "tester", "note", "已切断气源并复测")
    assert reviewed["status"] == "resolved"
    # 原始 finding_json.status 仍是 candidate；适配器必须取事件复核后的状态。
    obs = event_store_observation(reviewed)
    assert obs["status"] == "resolved"
    assert obs.get("lifecycle") in (None, "", "resolved")

    update = svc.observe(obs)
    assert update["action"] == "resolved"
    assert update["incident"]["state"] == "resolved"
    assert update["incident"]["cooldown_until"]


def test_review_resolved_event_keeps_high_sensor_protection(tmp_path):
    """PREFS-02 修复不能放宽高传感器告警：视觉来源的 resolved 事件仍不能关闭它。"""
    from incidents import _observation

    payload = {
        "event_id": "evt-1", "risk_type": "gas_exposure", "zone": "bench",
        "source": "sensor_fusion", "kind": "sensor", "severity": "high",
        "status": "candidate", "timestamp": T0.isoformat(),
    }
    svc = IncidentService(tmp_path / "incidents.sqlite3", now=lambda: T0)
    opened = svc.observe(payload)
    assert opened["incident"]["sensor_alarm"] is True
    visual_resolved = {
        "event_id": "evt-2", "risk_type": "gas_exposure", "zone": "bench",
        "source": "sensor_fusion", "kind": "visual", "severity": "high",
        "status": "resolved", "timestamp": T0.isoformat(),
    }
    assert _observation(visual_resolved)["sensor"] is False
    outcome = svc.observe(visual_resolved)
    assert outcome["action"] == "ignored"
    assert outcome["incident"]["state"] == "open"


def _alert_frame():
    return {
        "camera_id": "c1", "track_id": "t1",
        "alert_triggered_this_frame": True, "alert_candidate_after_debounce": True,
        "candidate_results": [{"risk_type": "spill", "decision": "risk_candidate"}],
    }


def test_alert_recurrence_keeps_old_alert_and_unique_order():
    """PREFS-03: resolved 后同 key 复发必须保留旧 alert，alerts/summary 不重复。"""
    m = AlertEscalationManager(RecordingNotifier())
    assert m.ingest_frame(_alert_frame(), now_s=0)["alert_id"] == "ALERT-0001"
    assert m.acknowledge("ALERT-0001", "u", now_s=1)["ok"]
    assert m.resolve("ALERT-0001", "u", "done", now_s=2)["ok"]
    again = m.ingest_frame(_alert_frame(), now_s=3)
    assert again["created"] and again["alert_id"] == "ALERT-0002"

    old = m.get_alert("ALERT-0001")
    assert old is not None and old["status"] == "resolved"
    assert [a["alert_id"] for a in m.alerts] == ["ALERT-0001", "ALERT-0002"]
    assert m.summary()["alerts"] == 2
    assert m.tick(now_s=40)["checked"] == 2
    assert m.verify_audit()["ok"]


def test_preferences_concurrent_update_and_set_do_not_lose_fields(tmp_path, monkeypatch):
    """PREFS-06: update 与 set 并发时，两个字段都必须留下（用慢 save 放大竞态窗口）。"""
    target = tmp_path / "prefs.json"
    prefs_mod.save(copy.deepcopy(prefs_mod.DEFAULTS), target)
    real_save = prefs_mod.save

    def slow_save(prefs, path=None):
        time.sleep(0.05)
        return real_save(prefs, path=path)

    monkeypatch.setattr(prefs_mod, "save", slow_save)
    barrier = threading.Barrier(2)
    errors = []

    def run_update():
        try:
            barrier.wait()
            prefs_mod.update({"workers_default": 3}, target)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    def run_set():
        try:
            barrier.wait()
            prefs_mod.set("retention_days", 30, target)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=run_update), threading.Thread(target=run_set)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert not errors
    final = prefs_mod.load(target)
    assert final["workers_default"] == 3
    assert final["retention_days"] == 30


def test_invalid_ipv6_webhook_raises_preference_error_and_does_not_write(tmp_path):
    """PREFS-07: 非法 IPv6 URL 的 ValueError 必须被归一为 PreferenceError。"""
    target = tmp_path / "prefs.json"
    prefs_mod.save(copy.deepcopy(prefs_mod.DEFAULTS), target)
    before = target.read_text(encoding="utf-8")
    with pytest.raises(prefs_mod.PreferenceError):
        prefs_mod.update({"notify_webhook": "http://[::1"}, target)
    assert target.read_text(encoding="utf-8") == before


def test_unknown_pref_key_raises_preference_error_and_keeps_keyerror_compat(tmp_path):
    """PREFS-07: update 未知键既要是 PreferenceError（HTTP 400），也要兼容旧 KeyError 捕获。"""
    target = tmp_path / "prefs.json"
    prefs_mod.save(copy.deepcopy(prefs_mod.DEFAULTS), target)
    with pytest.raises(prefs_mod.PreferenceError) as excinfo:
        prefs_mod.update({"nope": 1}, target)
    assert isinstance(excinfo.value, KeyError)

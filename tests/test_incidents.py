"""Persistent incident lifecycle, backend degradation and concurrency tests."""

import concurrent.futures
import json
import os
import subprocess
import sys
import textwrap
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from incidents import IncidentService, event_store_observation


ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)


def event(event_id="e1", *, severity="medium", status="candidate", zone="bench",
          risk_type="gas_exposure", source="sensor_fusion", kind="sensor", **extra):
    return {
        "event_id": event_id,
        "risk_type": risk_type,
        "zone": zone,
        "source": source,
        "kind": kind,
        "severity": severity,
        "status": status,
        "timestamp": T0.isoformat(),
        "evidence": f"evidence-{event_id}",
        **extra,
    }


def service(tmp_path, clock=None, cooldown=60):
    return IncidentService(tmp_path / "incidents.sqlite3", cooldown_seconds=cooldown, now=clock or (lambda: T0))


def test_duplicate_aggregates_frames_and_cameras_but_key_dimensions_stay_separate(tmp_path):
    incidents = service(tmp_path)
    first = incidents.observe(event("cam-1-frame-1", camera_id="cam-1"))
    second = incidents.observe(event("cam-2-frame-9", camera_id="cam-2", zone="Bench"))

    assert first["action"] == "created" and first["is_new"]
    assert second["action"] == "duplicate" and not second["is_new"]
    assert second["incident"]["incident_id"] == first["incident"]["incident_id"]
    assert second["incident"]["event_count"] == 2
    assert second["incident"]["camera_ids"] == ["cam-1", "cam-2"]
    assert len(incidents.list_incidents()) == 1

    other_zone = incidents.observe(event("zone-2", zone="storage"))
    other_source = incidents.observe(event("source-2", source="vlm", kind="visual"))
    other_risk = incidents.observe(event("risk-2", risk_type="overheating"))
    assert len({row["incident"]["incident_id"] for row in (first, other_zone, other_source, other_risk)}) == 4
    assert len(incidents.list_incidents()) == 4


def test_severity_escalation_keeps_id_and_records_history_without_downgrade(tmp_path):
    incidents = service(tmp_path)
    first = incidents.observe(event("low", severity="low"))
    upgraded = incidents.observe(event("high", severity="high"))
    downgraded = incidents.observe(event("medium-again", severity="medium"))

    assert upgraded["action"] == "upgraded" and upgraded["notify"]
    assert upgraded["incident"]["incident_id"] == first["incident"]["incident_id"]
    assert upgraded["incident"]["severity"] == "high"
    assert upgraded["incident"]["severity_history"] == [{
        "at": T0.isoformat(), "from": "low", "to": "high", "event_id": "high", "source": "sensor_fusion",
    }]
    assert downgraded["action"] == "duplicate" and not downgraded["changed"]
    assert downgraded["incident"]["severity"] == "high"
    assert len(downgraded["incident"]["severity_history"]) == 1
    assert len(incidents.list_incidents()) == 1


def test_acknowledgement_and_resolution_survive_restart(tmp_path):
    clock = [T0]
    path = tmp_path / "incidents.sqlite3"
    incidents = IncidentService(path, now=lambda: clock[0])
    created = incidents.observe(event("e1"))
    incident_id = created["incident"]["incident_id"]
    acknowledged = incidents.acknowledge(incident_id, "张三", "现场确认")
    assert acknowledged["state"] == "acknowledged"

    restarted = IncidentService(path, now=lambda: clock[0])
    persisted = restarted.get_incident(incident_id)
    assert persisted["state"] == "acknowledged"
    assert persisted["acknowledged_by"] == "张三"
    assert persisted["ack_note"] == "现场确认"
    duplicate = restarted.observe(event("e2"))
    assert duplicate["incident"]["state"] == "acknowledged"

    resolved = restarted.resolve(incident_id, "李四", "已切断气源并复测")
    assert resolved["state"] == "resolved"
    assert resolved["resolution"] == "已切断气源并复测"
    again = IncidentService(path, now=lambda: clock[0]).get_incident(incident_id)
    assert again["state"] == "resolved"
    assert again["resolved_at"] == T0.isoformat()
    assert again["cooldown_until"] == (T0 + timedelta(seconds=60)).isoformat()
    assert [entry["action"] for entry in again["history"]][-2:] == ["acknowledged", "resolved"]


def test_resolved_incident_suppresses_cooldown_then_reopens_with_new_id(tmp_path):
    clock = [T0]
    incidents = service(tmp_path, lambda: clock[0], cooldown=60)
    first = incidents.observe(event("e1"))["incident"]
    incidents.resolve(first["incident_id"], " Reviewer ", "reset")

    clock[0] = T0 + timedelta(seconds=10)
    suppressed = incidents.observe(event("e2"))
    assert suppressed["action"] == "suppressed" and suppressed["suppressed"]
    assert not suppressed["notify"]
    assert suppressed["incident"]["incident_id"] == first["incident_id"]
    assert suppressed["incident"]["state"] == "cooldown"

    clock[0] = T0 + timedelta(seconds=59)
    still_suppressed = incidents.observe(event("e3"))
    assert still_suppressed["action"] == "suppressed"
    assert not still_suppressed["changed"]

    clock[0] = T0 + timedelta(seconds=60)
    reopened = incidents.observe(event("e4"))
    assert reopened["action"] == "reopened" and reopened["is_new"] and reopened["notify"]
    assert reopened["incident"]["incident_id"] != first["incident_id"]
    assert reopened["incident"]["state"] == "open"
    old = incidents.get_incident(first["incident_id"])
    assert old["state"] == "resolved"
    assert old["history"][-1]["action"] == "cooldown_expired"
    assert len(incidents.list_incidents()) == 2


def test_high_sensor_alarm_is_not_resolved_or_downgraded_by_visual_normal(tmp_path):
    incidents = service(tmp_path)
    created = incidents.observe(event("alarm", severity="high"))
    incident_id = created["incident"]["incident_id"]

    normal = incidents.observe(event(
        "normal", risk_type="normal", source="vlm", kind="visual", severity="low", status="confirmed",
    ))
    assert normal["action"] == "ignored" and normal["incident"] is None
    assert incidents.get_incident(incident_id)["state"] == "open"

    visual_clear = incidents.observe(event(
        "visual-clear", source="sensor_fusion", kind="visual", severity="low", lifecycle="resolved",
    ))
    assert visual_clear["action"] == "ignored"
    assert "visual normal" in visual_clear["reason"]
    assert incidents.get_incident(incident_id)["state"] == "open"

    weaker = incidents.observe(event("weaker", severity="low"))
    assert weaker["incident"]["severity"] == "high"
    assert weaker["incident"]["sensor_alarm"] is True

    sensor_clear = incidents.observe(event(
        "sensor-clear", severity="high", lifecycle="resolved", evidence="gas returned to normal",
    ))
    assert sensor_clear["action"] == "resolved"
    assert sensor_clear["incident"]["state"] == "resolved"

    manual = incidents.observe(event("manual-alarm", severity="high", zone="storage"))["incident"]
    assert incidents.resolve(manual["incident_id"], "安全员", "现场复核后人工复位")["state"] == "resolved"


def test_missing_or_unusable_backend_is_explicitly_degraded(tmp_path):
    memory = IncidentService()
    health = memory.health()
    assert health == {
        "backend": "memory", "persistent": False, "degraded": True,
        "reason": "no incident backend configured; state is process-local",
    }
    assert memory.observe(event())["action"] == "created"

    unusable = IncidentService(tmp_path)  # a directory cannot be opened as a SQLite file
    assert unusable.health()["persistent"] is False
    assert unusable.health()["degraded"] is True
    assert "SQLite backend unavailable" in unusable.health()["reason"]
    assert unusable.observe(event())["action"] == "created"


def test_thread_concurrency_creates_one_active_incident(tmp_path):
    incidents = service(tmp_path)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda index: incidents.observe(event(f"thread-{index}")), range(40)))
    assert sum(result["action"] == "created" for result in results) == 1
    assert all(result["action"] in {"created", "duplicate"} for result in results)
    rows = incidents.list_incidents()
    assert len(rows) == 1
    assert rows[0]["event_count"] == 40


CHILD_SCRIPT = textwrap.dedent(
    """
    import json
    import sys
    from datetime import datetime
    from incidents import IncidentService

    path, mode = sys.argv[1], sys.argv[2]
    now = lambda: datetime.fromisoformat("2026-12-11T06:00:00+00:00")
    incidents = IncidentService(path, cooldown_seconds=60, now=now)

    def event(event_id):
        return {
            "event_id": event_id, "risk_type": "gas_exposure", "zone": "bench",
            "source": "sensor_fusion", "kind": "sensor", "severity": "high",
            "status": "candidate", "timestamp": "2026-12-11T06:00:00+00:00",
        }

    if mode == "write":
        for index in range(5):
            incidents.observe(event(f"process-{sys.argv[3]}-{index}"))
        print(json.dumps(incidents.list_incidents()))
    elif mode == "cooldown":
        print(json.dumps(incidents.observe(event("after-restart"))))
    else:
        print(json.dumps(incidents.list_incidents()))
    """
)


def run_child(path, mode, worker=""):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    completed = subprocess.run(
        [sys.executable, "-c", CHILD_SCRIPT, str(path), mode, worker],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30, check=True,
    )
    return json.loads(completed.stdout)


def test_cross_process_restart_keeps_state_and_cooldown(tmp_path):
    path = tmp_path / "incidents.sqlite3"
    incidents = IncidentService(path, cooldown_seconds=60, now=lambda: T0)
    incident_id = incidents.observe(event("before-restart"))["incident"]["incident_id"]
    incidents.acknowledge(incident_id, "张三", "跨进程确认")
    incidents.resolve(incident_id, "李四", "跨进程复位")

    rows = run_child(path, "read")
    assert len(rows) == 1
    assert rows[0]["state"] == "resolved"
    assert rows[0]["acknowledged_by"] == "张三"
    assert rows[0]["resolution"] == "跨进程复位"
    suppressed = run_child(path, "cooldown")
    assert suppressed["action"] == "suppressed"
    assert suppressed["incident"]["incident_id"] == incident_id
    assert suppressed["incident"]["state"] == "cooldown"


def test_cross_process_concurrency_creates_one_active_incident(tmp_path):
    path = tmp_path / "incidents.sqlite3"
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(run_child, path, "write", str(worker)) for worker in range(6)]
        for future in futures:
            future.result()
    rows = IncidentService(path, now=lambda: T0).list_incidents()
    assert len(rows) == 1
    assert rows[0]["event_count"] == 30
    assert rows[0]["state"] == "open"


def test_event_store_adapter_links_report_event_without_schema_changes(tmp_path):
    from events import EventStore

    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report({
        "sample_id": "sample",
        "generated_at": T0.isoformat(),
        "findings": [{
            "risk_type": "gas_exposure", "severity": "high", "status": "uncertain",
            "location": "bench", "evidence": "sensor alarm",
            "fusion": {"rule_id": "HF-GAS-001", "evidence_ids": ["sensor:gas-1"]},
        }],
    }, report_id="report-1")
    stored = store.list_events()[0]
    update = service(tmp_path).observe(event_store_observation(stored))
    assert update["incident"]["source"] == "sensor_fusion"
    assert update["incident"]["zone"] == "bench"
    assert update["incident"]["last_event_id"] == stored["event_id"]
    assert update["incident"]["sensor_alarm"] is True


def test_validation_rejects_missing_risk_naive_time_and_bad_cooldown(tmp_path):
    with pytest.raises(ValueError, match="risk_type"):
        service(tmp_path).observe({"event_id": "bad"})
    with pytest.raises(ValueError, match="时区"):
        service(tmp_path).observe(event(timestamp="2026-12-11T06:00:00"))
    with pytest.raises(ValueError, match="cooldown_seconds"):
        IncidentService(tmp_path / "bad.sqlite3", cooldown_seconds=float("nan"))
    incidents = service(tmp_path)
    incident_id = incidents.observe(event())["incident"]["incident_id"]
    with pytest.raises(ValueError, match="复核人"):
        incidents.acknowledge(incident_id, "")
    with pytest.raises(ValueError, match="处置记录"):
        incidents.resolve(incident_id, "张三", "")

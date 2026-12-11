"""隐藏风险融合骨架测试：全部使用 fake events，不连接 MQTT、不调用模型。"""

import json
import sys
from datetime import datetime, timedelta, timezone

import pytest

from sensor_fusion import MQTTAdapter, SensorEvent, fuse_events


T0 = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)


def at(seconds):
    return (T0 + timedelta(seconds=seconds)).isoformat()


def gas_event(seconds=0, zone="fume_hood", quality=0.95, severity="high"):
    return SensorEvent(
        sensor_id="gas-1", type="gas_detector", value="alarm", unit="status",
        timestamp=at(seconds), zone=zone, severity=severity, source="fake_mqtt", quality=quality,
    )


def temperature_event(seconds=0, value=85.0, zone="bench", quality=0.95):
    return SensorEvent(
        sensor_id="temp-1", type="temperature", value=value, unit="°C",
        timestamp=at(seconds), zone=zone, severity="medium", source="fake_mqtt", quality=quality,
    )


def visual(event_type="visual_anomaly", seconds=5, zone="fume_hood", **kwargs):
    row = {
        "event_id": f"v-{event_type}", "type": event_type, "value": "可见白色雾气",
        "timestamp": at(seconds), "zone": zone, "severity": "high",
        "source": "fake_vlm", "quality": 0.9, "status": "confirmed",
    }
    row.update(kwargs)
    return row


def only_risk(result, risk_type):
    rows = [row for row in result["inferred_risks"] if row["risk_type"] == risk_type]
    assert len(rows) == 1, rows
    return rows[0]


def test_sensor_event_normalizes_time_and_round_trips():
    event = SensorEvent(
        sensor_id="gas-1", type="gas", value=123, unit="ppm",
        timestamp="2026-12-11T14:00:00+08:00", zone="hood", severity="high",
        source="fake", quality=0.9,
    )
    data = event.to_dict()
    assert set(data) == {
        "sensor_id", "type", "value", "unit", "timestamp", "zone", "severity", "source", "quality",
        "lifecycle", "alarm_id", "sample_id",
    }
    assert data["timestamp"] == "2026-12-11T06:00:00+00:00"
    assert SensorEvent.from_dict(data) == event


@pytest.mark.parametrize("kwargs", [
    {"quality": 1.1},
    {"timestamp": "2026-12-11T06:00:00"},
])
def test_sensor_event_rejects_ambiguous_or_invalid_data(kwargs):
    fields = {
        "sensor_id": "gas-1", "type": "gas", "value": "alarm", "unit": "status",
        "timestamp": at(0), "zone": "hood", "severity": "high", "source": "fake", "quality": 0.9,
    }
    fields.update(kwargs)
    with pytest.raises(ValueError):
        SensorEvent(**fields)


def test_gas_alarm_plus_visual_anomaly_fuses_in_same_window_and_zone():
    result = fuse_events([visual(seconds=5)], [gas_event(seconds=0)])
    risk = only_risk(result, "gas_exposure")
    assert risk["severity"] == "high"
    assert risk["status"] == "confirmed"
    assert risk["confidence"] >= 0.7
    assert risk["time_delta_seconds"] == 5.0
    assert risk["evidence_ids"] == ["sensor_1:gas-1", "v-visual_anomaly"]
    assert len(result["observed_facts"]) == 2
    assert result["recommended_check"]


@pytest.mark.parametrize("visuals", [
    [],
    [visual(severity="high", value="现场无异常", status="confirmed")],
])
def test_high_sensor_alarm_is_not_downgraded_by_missing_or_normal_vision(visuals):
    if visuals:
        visuals[0]["type"] = "normal"
    result = fuse_events(visuals, [gas_event()])
    risk = only_risk(result, "gas_exposure")
    assert risk["severity"] == "high"
    assert risk["status"] == "uncertain"
    assert risk["confidence"] <= 0.49
    assert any("佐证" in item for item in risk["missing_evidence"])


def test_low_quality_visual_clue_keeps_high_sensor_uncertain():
    result = fuse_events([visual(quality=0.4)], [gas_event()])
    risk = only_risk(result, "gas_exposure")
    assert risk["severity"] == "high"
    assert risk["status"] == "uncertain"
    assert any("质量或状态不足" in item for item in risk["missing_evidence"])


def test_temperature_plus_active_heat_source_fuses_to_overheating():
    heat = visual(
        event_type="heat_source", seconds=4, zone="bench", value="酒精灯正在燃烧",
        severity="medium", active=True,
    )
    result = fuse_events([heat], [temperature_event(seconds=0)])
    risk = only_risk(result, "overheating")
    assert risk["severity"] == "high"
    assert risk["status"] == "confirmed"
    assert risk["observed_temperature_c"] == 85.0
    assert risk["temperature_limit_c"] == 70.0
    assert risk["time_delta_seconds"] == 4.0


def test_no_sensor_events_produce_only_uncertain_visual_inference():
    result = fuse_events([
        visual(event_type="ppe_missing", value="人员未戴护目镜", severity="medium"),
    ], [])
    risk = only_risk(result, "visual_inferred_risk")
    assert risk["status"] == "uncertain"
    assert risk["severity"] == "medium"
    assert risk["confidence"] <= 0.49
    assert any("未提供传感器事件" in item for item in result["missing_evidence"])


@pytest.mark.parametrize("seconds,zone", [(31, "bench"), (5, "other_bench")])
def test_time_or_zone_mismatch_does_not_use_visual_evidence(seconds, zone):
    heat = visual(
        event_type="heat_source", seconds=seconds, zone=zone, value="酒精灯正在燃烧",
        severity="medium", active=True,
    )
    result = fuse_events([heat], [temperature_event(seconds=0)])
    risk = only_risk(result, "overheating")
    assert risk["status"] == "uncertain"
    assert risk["severity"] == "high"
    assert risk["evidence_ids"] == ["sensor_1:temp-1"]
    assert any("未关联到同区同时窗传感器" in item for item in result["missing_evidence"])


@pytest.mark.parametrize("sensor_zone,visual_zone", [
    ("fume hood 1", "通风橱1"),
    ("通风橱1", "fume_hood_1"),
    ("bench 2", "实验台2"),
])
def test_zone_aliases_and_instance_names_fuse(sensor_zone, visual_zone):
    result = fuse_events(
        [visual(seconds=5, zone=visual_zone)],
        [gas_event(seconds=0, zone=sensor_zone)],
    )
    risk = only_risk(result, "gas_exposure")
    assert risk["status"] == "confirmed"
    assert len(risk["evidence_ids"]) == 2


@pytest.mark.parametrize("sensor_zone,visual_zone", [
    ("fume hood 1", "fume hood 2"),
    ("通风橱1", "通风橱2"),
    ("bench", "other_bench"),
])
def test_zone_aliases_do_not_match_different_instances(sensor_zone, visual_zone):
    result = fuse_events(
        [visual(seconds=5, zone=visual_zone)],
        [gas_event(seconds=0, zone=sensor_zone)],
    )
    risk = only_risk(result, "gas_exposure")
    assert risk["status"] == "uncertain"
    assert risk["evidence_ids"] == ["sensor_1:gas-1"]


def test_alarm_lifecycle_deduplicates_until_resolved_and_respects_cooldown():
    events = []
    for seconds, lifecycle in [
        (0, "active"), (5, "active"), (10, "acknowledged"),
        (20, "resolved"), (25, "active"), (90, "active"),
    ]:
        row = gas_event(seconds=seconds).to_dict()
        row.update({"lifecycle": lifecycle, "alarm_id": "alarm-1"})
        events.append(row)

    result = fuse_events([], events, alarm_cooldown_seconds=60.0)

    risks = [row for row in result["inferred_risks"] if row["risk_type"] == "gas_exposure"]
    assert len(risks) == 2
    assert risks[0]["evidence_ids"] == ["sensor_1:gas-1"]
    assert risks[1]["evidence_ids"] == ["sensor_6:gas-1"]
    assert len(result["observed_facts"]) == 6


def test_resolved_normal_reading_resets_alarm_state():
    active = SensorEvent.from_dict(gas_event(seconds=0).to_dict())
    resolved_row = gas_event(seconds=20).to_dict()
    resolved_row.update({"lifecycle": "resolved", "value": "normal", "severity": "medium"})
    resolved = SensorEvent.from_dict(resolved_row)
    new_alarm = SensorEvent.from_dict(gas_event(seconds=90).to_dict())

    result = fuse_events([], [active, resolved, new_alarm], alarm_cooldown_seconds=60.0)

    risks = [row for row in result["inferred_risks"] if row["risk_type"] == "gas_exposure"]
    assert len(risks) == 2


def test_resolved_alarm_does_not_generate_risk():
    row = gas_event().to_dict()
    row["lifecycle"] = "resolved"
    result = fuse_events([], [row])
    assert result["inferred_risks"] == []


def test_unknown_high_sensor_alarm_also_resists_visual_downgrade():
    sensor = SensorEvent(
        sensor_id="pressure-1", type="pressure", value="alarm", unit="status",
        timestamp=at(0), zone="bench", severity="high", source="fake", quality=0.95,
    )
    result = fuse_events([visual(event_type="normal", seconds=5, zone="bench")], [sensor])
    risk = only_risk(result, "sensor_high_alarm")
    assert risk["severity"] == "high"
    assert risk["status"] == "uncertain"


def test_temperature_alarm_with_invalid_unit_stays_high_uncertain():
    sensor = SensorEvent(
        sensor_id="temp-1", type="temperature", value=85, unit="",
        timestamp=at(0), zone="bench", severity="high", source="fake", quality=0.95,
    )
    heat = visual(
        event_type="heat_source", seconds=4, zone="bench", value="酒精灯正在燃烧",
        severity="medium", active=True,
    )
    result = fuse_events([heat], [sensor])
    risk = only_risk(result, "overheating")
    assert risk["severity"] == "high"
    assert risk["status"] == "uncertain"
    assert any("单位无效" in item for item in risk["missing_evidence"])


def test_temperature_time_series_can_raise_uncertain_rising_risk():
    result = fuse_events([], [temperature_event(seconds=0, value=40), temperature_event(seconds=30, value=60)])
    risk = only_risk(result, "temperature_rising")
    assert risk["status"] == "uncertain"
    assert risk["severity"] == "medium"
    assert risk["time_series"]["readings"] == 2
    assert risk["time_series"]["direction"] == "rising"
    assert risk["time_series"]["rate_c_per_minute"] == 40.0


def test_mqtt_adapter_lazy_import_returns_unavailable_without_network(monkeypatch):
    monkeypatch.setitem(sys.modules, "paho.mqtt.client", None)
    adapter = MQTTAdapter()
    assert adapter.availability()["status"] == "unavailable"
    assert adapter.connect("broker.invalid")["status"] == "unavailable"


def test_mqtt_decode_message_returns_unified_sensor_event():
    payload = json.dumps({
        "sensor_id": "gas-1", "type": "gas_detector", "value": "alarm", "unit": "status",
        "timestamp": at(0), "zone": "fume_hood", "severity": "high", "quality": 0.95,
        "lifecycle": "acknowledged", "alarm_id": "alarm-7", "sample_id": "sample-a",
    }).encode("utf-8")
    event = MQTTAdapter.decode_message("lab/fume_hood/gas-1", payload)
    assert event.sensor_id == "gas-1"
    assert event.source == "mqtt:lab/fume_hood/gas-1"
    assert event.severity == "high"
    assert event.lifecycle == "acknowledged"
    assert event.alarm_id == "alarm-7"
    assert event.sample_id == "sample-a"


def test_mqtt_decode_rejects_incomplete_message():
    with pytest.raises(ValueError):
        MQTTAdapter.decode_message("lab/hood/gas", b'{"sensor_id": "gas-1"}')

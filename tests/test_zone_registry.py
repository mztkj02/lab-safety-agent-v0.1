"""统一区域注册表测试：只使用标准库与 fake tracker/event。"""

import builtins
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from sensor_fusion import SensorEvent, fuse_events
from tracking import TrackingEngine
from zone_registry import DEFAULT_CONFIG_PATH, ZoneRegistry, normalize_location


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def registry():
    return ZoneRegistry.load()


@pytest.mark.parametrize("text,expected", [
    ("通风橱1", "fume_hood_1"),
    ("通风橱 1", "fume_hood_1"),
    ("1号通风橱", "fume_hood_1"),
    ("一号通风橱", "fume_hood_1"),
    ("fume hood 1", "fume_hood_1"),
    ("fume_hood_1", "fume_hood_1"),
    ("fume-hood-1", "fume_hood_1"),
    ("FUME_HOOD_1", "fume_hood_1"),
    ("实验台2", "bench_2"),
    ("bench-2", "bench_2"),
    ("位于通风橱1附近", "fume_hood_1"),
])
def test_aliases_and_separator_variants_normalize(registry, text, expected):
    zone_id, confidence = registry.normalize_location(text)
    assert zone_id == expected
    assert confidence >= 0.85


def test_module_level_normalize_uses_default_config():
    assert normalize_location("实验台1")[0] == "bench_1"


@pytest.mark.parametrize("text,expected", [
    ("fume hood 1", "fume_hood_1"),
    ("fume hood 2", "fume_hood_2"),
    ("fume hood 3", "unknown"),
    ("通风橱1", "fume_hood_1"),
    ("通风橱2", "fume_hood_2"),
    ("通风橱3", "unknown"),
    ("实验台2", "bench_2"),
    ("实验台3", "unknown"),
])
def test_numbered_instances_are_isolated(registry, text, expected):
    assert registry.normalize_location(text)[0] == expected


@pytest.mark.parametrize("text", [
    "非通风橱1",
    "不是实验台1",
    "不在 fume hood 1",
    "other bench",
    "different fume hood 1",
    "outside bench 1",
    "not bench 1",
    "无实验台1",
    "其他实验台",
])
def test_negative_qualifiers_never_match(registry, text):
    assert registry.normalize_location(text) == ("unknown", 0.0)


def test_multiple_zone_mentions_are_ambiguous(registry):
    assert registry.normalize_location("fume hood 1 and bench 1") == ("unknown", 0.0)


def test_duplicate_alias_is_ambiguous_instead_of_guessed(tmp_path, registry):
    payload = json.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
    duplicate = dict(payload["zones"][0])
    duplicate["zone_id"] = "other_hood"
    duplicate["name"] = "另一个通风橱"
    payload["zones"].append(duplicate)
    path = tmp_path / "zones.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    ambiguous = ZoneRegistry.load(path)
    assert ambiguous.normalize_location("hood") == ("unknown", 0.0)
    assert ambiguous.normalize_location("at hood") == ("unknown", 0.0)
    assert registry.normalize_location("hood")[0] == "fume_hood"


def test_missing_config_means_unknown(tmp_path):
    missing = ZoneRegistry.load(tmp_path / "missing.json")
    assert len(missing) == 0
    assert missing.normalize_location("通风橱1") == ("unknown", 0.0)


def test_explicit_empty_registry_is_not_replaced_by_default():
    empty = ZoneRegistry()
    assert normalize_location("通风橱1", registry=empty) == ("unknown", 0.0)


def test_registry_does_not_require_optional_runtime_dependencies(monkeypatch, registry):
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name.split(".", 1)[0] in {"numpy", "supervision", "trackers", "paho", "cv2"}:
            raise ImportError(f"blocked optional dependency: {name}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert registry.normalize_location("通风橱1")[0] == "fume_hood_1"


def test_config_contains_required_zone_metadata_and_tracking_ids(registry):
    tracking = json.loads((PROJECT_ROOT / "configs" / "tracking.json").read_text(encoding="utf-8"))
    assert {row["name"] for row in tracking["zones"]} <= {zone.zone_id for zone in registry.zones}
    for zone in registry.zones:
        assert zone.zone_id and zone.name and zone.room and zone.zone_type
        assert zone.camera_id
        assert len(zone.polygon) >= 3
        assert zone.sensor_topic == "" or zone.sensor_topic.startswith("lab/")


def test_reference_resolution_is_used_by_tracking(registry):
    zone = registry.get("bench_1")
    assert zone.reference_size == (1280.0, 720.0)
    config = {
        "enabled": True,
        "classes": ["person"],
        "tracker": {"algorithm": "bytetrack"},
        "rules": {
            "restricted_area_entry": {
                "enabled": True,
                "classes": ["person"],
                "min_confidence": 0.0,
                "min_duration_seconds": 0.0,
                "cooldown_seconds": 0.0,
                "dedup_window_seconds": 0.0,
            },
        },
        "zones": [{"name": "实验台1", "rules": ["restricted_area_entry"]}],
    }

    class FakeTracker:
        def update(self, rows, timestamp=None):
            return [{
                "track_id": 1,
                "class_name": "person",
                "bbox": [900, 500, 1000, 600],
                "confidence": 0.9,
            }]

    engine = TrackingEngine(config=config, tracker=FakeTracker(), zone_registry=registry)
    result = engine.update([], timestamp=0, frame_size=(1280, 720))
    assert result.status == "ok"
    assert result.events[0].zone == "bench_1"
    assert engine.update([], timestamp=1).status == "unavailable"


def test_sensor_and_vlm_locations_share_registry_id(registry):
    start = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)
    sensor = SensorEvent(
        sensor_id="gas-1", type="gas_detector", value="alarm", unit="status",
        timestamp=start, zone="通风橱1", severity="high", quality=0.95,
    )
    visual = {
        "event_id": "vlm-1",
        "type": "visual_anomaly",
        "value": "可见白色雾气",
        "timestamp": (start + timedelta(seconds=5)).isoformat(),
        "location": "fume-hood-1",
        "severity": "high",
        "source": "fake_vlm",
        "quality": 0.9,
        "status": "confirmed",
    }

    result = fuse_events([visual], [sensor], zone_registry=registry)
    risk = next(row for row in result["inferred_risks"] if row["risk_type"] == "gas_exposure")
    assert risk["status"] == "confirmed"
    assert risk["zone"] == "fume_hood_1"
    sensor_fact = next(row for row in result["observed_facts"] if row["kind"] == "sensor")
    visual_fact = next(row for row in result["observed_facts"] if row["kind"] == "visual")
    assert sensor_fact["zone"] == visual_fact["zone"] == "fume_hood_1"
    assert sensor_fact["zone_raw"] == "通风橱1"
    assert visual_fact["zone_raw"] == "fume-hood-1"


def test_negated_sensor_zone_cannot_corroborate_vlm(registry):
    start = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)
    sensor = SensorEvent(
        sensor_id="gas-1", type="gas_detector", value="alarm", unit="status",
        timestamp=start, zone="非通风橱1", severity="high", quality=0.95,
    )
    visual = {
        "event_id": "vlm-1",
        "type": "visual_anomaly",
        "value": "可见白色雾气",
        "timestamp": (start + timedelta(seconds=5)).isoformat(),
        "location": "通风橱1",
        "severity": "high",
        "quality": 0.9,
        "status": "confirmed",
    }

    result = fuse_events([visual], [sensor], zone_registry=registry)
    risk = next(row for row in result["inferred_risks"] if row["risk_type"] == "gas_exposure")
    assert risk["status"] == "uncertain"
    assert risk["zone"] == "unknown"
    assert risk["evidence_ids"] == ["sensor_1:gas-1"]

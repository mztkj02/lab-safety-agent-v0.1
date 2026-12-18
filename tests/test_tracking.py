"""Tracking/zone tests use scripted fake trackers; no models or network calls."""

import json
from types import SimpleNamespace

import pytest

import tracking
from tracking import EVENT_TYPES, TrackEvent, TrackingEngine, load_tracking_config


POLYGONS = {
    "restricted": [[0, 0], [100, 0], [100, 100], [0, 100]],
    "aisle": [[100, 0], [200, 0], [200, 100], [100, 100]],
    "exit": [[200, 0], [300, 0], [300, 100], [200, 100]],
    "ppe": [[0, 100], [100, 100], [100, 200], [0, 200]],
}


class FakeTracker:
    def __init__(self, frames):
        self.frames = list(frames)
        self.calls = []

    def update(self, rows, timestamp=None):
        self.calls.append((rows, timestamp))
        return self.frames.pop(0) if self.frames else []


def detection(track_id=1, x=50, y=50, class_name="person", confidence=0.9, ppe_missing=(), bbox=None):
    return {
        "track_id": track_id,
        "class_name": class_name,
        "bbox": bbox if bbox is not None else [x - 10, y - 10, x + 10, y + 10],
        "confidence": confidence,
        "ppe_missing": ppe_missing,
    }


def make_config(zone_rules=None, rule_options=None, **overrides):
    zone_rules = zone_rules or {"restricted": ["restricted_area_entry"]}
    rules = {
        event_type: {
            "enabled": False,
            "classes": ["obstacle"] if event_type in {"path_obstruction", "exit_blocked"} else ["person"],
            "min_confidence": 0.0,
            "min_duration_seconds": 0.0,
            "min_area_ratio": 0.0,
            "cooldown_seconds": 0.0,
            "dedup_window_seconds": 0.0,
        }
        for event_type in EVENT_TYPES
    }
    for names in zone_rules.values():
        for event_type in names:
            rules[event_type]["enabled"] = True
    for event_type, options in (rule_options or {}).items():
        rules[event_type].update(options)
    config = {
        "enabled": True,
        "classes": ["person", "smoke", "flame", "obstacle"],
        "min_confidence": 0.0,
        "state_ttl_seconds": 2.0,
        "tracker": {"algorithm": "bytetrack"},
        "rules": rules,
        "zones": [
            {"name": name, "polygon": POLYGONS[name], "rules": names}
            for name, names in zone_rules.items()
        ],
    }
    config.update(overrides)
    return config


def test_track_event_serializes_class_alias_and_round_trips():
    event = TrackEvent(
        track_id=7,
        class_name="person",
        bbox=[40, 40, 60, 60],
        zone="restricted",
        entered_at=0,
        duration=2.5,
        event_type="restricted_area_entry",
        confidence=0.9,
    )
    data = event.to_dict()
    assert set(data) == {
        "track_id", "class", "bbox", "zone", "entered_at", "duration", "event_type", "confidence",
    }
    assert data["class"] == "person"
    assert data["entered_at"] == "1970-01-01T00:00:00+00:00"
    assert TrackEvent.from_dict(data) == event


def test_track_event_adapters_preserve_links_and_import_into_event_store(tmp_path):
    from events import EventStore
    from models import RiskFinding

    event = TrackEvent(
        track_id=7,
        class_name="person",
        bbox=[40, 140, 60, 160],
        zone="ppe_zone",
        entered_at="2026-12-11T06:00:00+00:00",
        duration=3.5,
        event_type="persistent_ppe_missing",
        confidence=0.9,
    )
    finding = event.to_risk_finding()
    assert isinstance(finding, RiskFinding)
    assert finding.risk_type == "ppe_missing"
    assert finding.bbox == [40.0, 140.0, 60.0, 160.0]
    assert finding.track_id == 7
    assert finding.rule_facts["event_type"] == "persistent_ppe_missing"
    assert finding.rule_facts["zone"] == "ppe_zone"
    assert finding.rule_facts["duration"] == 3.5

    payload = event.to_event_dict()
    assert payload["track_id"] == 7
    assert payload["bbox"] == [40.0, 140.0, 60.0, 160.0]
    assert payload["zone"] == "ppe_zone"
    assert payload["duration"] == 3.5
    assert payload["event_type"] == "persistent_ppe_missing"

    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report({"sample_id": "clip-1", "findings": [payload]}, report_id="report-1")
    stored = store.list_events()[0]
    assert stored["bbox"] == [40.0, 140.0, 60.0, 160.0]
    assert stored["track_id"] == "7"
    assert "ppe_zone" in stored["evidence"]
    assert "3.500s" in stored["evidence"]


def test_path_obstruction_maps_to_existing_obstruction_risk_type():
    event = TrackEvent(
        track_id=3,
        class_name="obstacle",
        bbox=[140, 40, 160, 60],
        zone="main_aisle",
        entered_at=0,
        duration=2.0,
        event_type="path_obstruction",
        confidence=0.8,
    )
    assert event.to_risk_finding().risk_type == "spill_or_obstruction"


def test_event_dicts_use_whitelisted_risk_types_in_reports(tmp_path):
    from evaluate import RISK_TYPE_WHITELIST, load_predictions

    events = [
        TrackEvent(
            track_id=index,
            class_name="person" if event_type != "path_obstruction" else "obstacle",
            bbox=[40, 40, 60, 60],
            zone="test_zone",
            entered_at=0,
            duration=1.0,
            event_type=event_type,
            confidence=0.9,
        )
        for index, event_type in enumerate(EVENT_TYPES)
    ]
    payloads = [event.to_event_dict() for event in events]
    assert all(payload["risk_type"] in RISK_TYPE_WHITELIST for payload in payloads)
    report_path = tmp_path / "clip_report.json"
    report_path.write_text(json.dumps({
        "sample_id": "clip",
        "findings": payloads,
    }), encoding="utf-8")
    predictions = load_predictions(tmp_path)
    assert predictions["clip"]["invalid"] == set()


def test_default_config_contains_all_rules_and_valid_zones():
    config = load_tracking_config()
    assert set(config["rules"]) == set(EVENT_TYPES)
    assert config["tracker"]["algorithm"] == "bytetrack"
    assert {zone["name"] for zone in config["zones"]} == {
        "restricted_area", "main_aisle", "emergency_exit", "ppe_zone",
    }
    assert all(zone["coordinates"] == "normalized" for zone in config["zones"])
    for event_type in ("path_obstruction", "exit_blocked"):
        assert "person" not in config["rules"][event_type]["classes"]
        assert config["rules"][event_type]["min_area_ratio"] >= 0.05
    engine = TrackingEngine(config=config, tracker=FakeTracker([[]]))
    assert engine.probe().status == "ok"


def test_constructor_does_not_import_optional_backends(monkeypatch):
    calls = []

    def guarded_import(name, *args, **kwargs):
        calls.append(name)
        raise AssertionError(f"unexpected lazy import: {name}")

    monkeypatch.setattr(tracking.importlib, "import_module", guarded_import)
    TrackingEngine(config=make_config())
    assert calls == []


def test_normalized_zone_scales_to_current_frame_size():
    config = make_config()
    config["zones"][0]["coordinates"] = "normalized"
    config["zones"][0]["polygon"] = [[0.5, 0.5], [1.0, 0.5], [1.0, 1.0], [0.5, 1.0]]

    inside = TrackingEngine(config=config, tracker=FakeTracker([[detection(x=150, y=75)]]))
    outside = TrackingEngine(config=config, tracker=FakeTracker([[detection(x=150, y=75)]]))
    assert len(inside.update([], timestamp=0, frame_size=(200, 100)).events) == 1
    assert outside.update([], timestamp=0, frame_size=(400, 100)).events == []


def test_reference_size_zone_scales_to_current_frame_size():
    config = make_config()
    config["zones"][0]["reference_size"] = [640, 480]
    config["zones"][0]["polygon"] = [[320, 240], [640, 240], [640, 480], [320, 480]]

    inside = TrackingEngine(config=config, tracker=FakeTracker([[detection(x=960, y=720)]]))
    outside = TrackingEngine(config=config, tracker=FakeTracker([[detection(x=960, y=720)]]))
    assert len(inside.update([], timestamp=0, frame_size=(1280, 960)).events) == 1
    assert outside.update([], timestamp=0, frame_size=(640, 480)).events == []


def test_scaled_zone_requires_frame_size():
    config = make_config()
    config["zones"][0]["coordinates"] = "normalized"
    config["zones"][0]["polygon"] = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
    engine = TrackingEngine(config=config, tracker=FakeTracker([[detection()]]))
    result = engine.update([], timestamp=0)
    assert result.status == "unavailable"
    assert "frame_size" in result.reason


def test_fake_tracker_keeps_id_and_zone_entry_across_frames_and_clears_on_exit():
    fake = FakeTracker([
        [detection(track_id=7)],
        [detection(track_id=7, x=52)],
        [detection(track_id=7, x=150, y=150)],
    ])
    engine = TrackingEngine(
        config=make_config(rule_options={
            "restricted_area_entry": {"cooldown_seconds": 100, "dedup_window_seconds": 100},
        }),
        tracker=fake,
    )

    first = engine.update([], timestamp=0)
    second = engine.update([], timestamp=1)
    third = engine.update([], timestamp=2)

    assert [event.track_id for event in first.events] == [7]
    assert first.events[0].zone == "restricted"
    assert second.events == []
    assert second.tracks[0]["track_id"] == 7
    assert second.tracks[0]["zone"] == "restricted"
    assert second.tracks[0]["entered_at"] == first.tracks[0]["entered_at"]
    assert second.tracks[0]["duration"] == 1.0
    assert third.events == []
    assert third.tracks[0]["zone"] is None
    assert third.tracks[0]["zones"] == []


@pytest.mark.parametrize(("dedup_window", "cooldown"), [(10.0, 0.0), (0.0, 10.0)])
def test_reentry_is_suppressed_by_dedup_or_cooldown_until_window_expires(dedup_window, cooldown):
    fake = FakeTracker([
        [detection()],
        [detection(x=150, y=150)],
        [detection()],
        [detection(x=150, y=150)],
        [detection()],
    ])
    engine = TrackingEngine(
        config=make_config(rule_options={
            "restricted_area_entry": {
                "dedup_window_seconds": dedup_window,
                "cooldown_seconds": cooldown,
            },
        }),
        tracker=fake,
    )

    assert len(engine.update([], timestamp=0).events) == 1
    assert engine.update([], timestamp=1).events == []
    assert engine.update([], timestamp=5).events == []
    assert engine.update([], timestamp=10).events == []
    reentry = engine.update([], timestamp=11)
    assert len(reentry.events) == 1
    assert reentry.events[0].entered_at == "1970-01-01T00:00:11+00:00"


def test_restricted_entry_is_edge_triggered_not_repeated_while_inside():
    fake = FakeTracker([[detection()], [detection()]])
    engine = TrackingEngine(
        config=make_config(rule_options={
            "restricted_area_entry": {"cooldown_seconds": 1, "dedup_window_seconds": 1},
        }),
        tracker=fake,
    )
    assert len(engine.update([], timestamp=0).events) == 1
    assert engine.update([], timestamp=2).events == []


def test_zone_dwell_waits_for_minimum_duration_then_deduplicates():
    fake = FakeTracker([[detection()] for _ in range(5)])
    engine = TrackingEngine(
        config=make_config(
            zone_rules={"restricted": ["zone_dwell"]},
            rule_options={"zone_dwell": {"min_duration_seconds": 3, "cooldown_seconds": 100}},
        ),
        tracker=fake,
    )

    assert engine.update([], timestamp=0).events == []
    assert engine.update([], timestamp=2).events == []
    dwell = engine.update([], timestamp=3)
    assert len(dwell.events) == 1
    assert dwell.events[0].event_type == "zone_dwell"
    assert dwell.events[0].duration == 3.0
    assert engine.update([], timestamp=4).events == []


@pytest.mark.parametrize(("event_type", "zone", "x"), [
    ("path_obstruction", "aisle", 150),
    ("exit_blocked", "exit", 250),
])
def test_path_obstruction_and_exit_blocked_emit_for_their_zones(event_type, zone, x):
    fake = FakeTracker([[detection(x=x, class_name="obstacle")]])
    engine = TrackingEngine(
        config=make_config(zone_rules={zone: [event_type]}),
        tracker=fake,
    )
    result = engine.update([], timestamp=0)
    assert len(result.events) == 1
    assert result.events[0].event_type == event_type
    assert result.events[0].zone == zone


@pytest.mark.parametrize(("event_type", "zone", "x"), [
    ("path_obstruction", "aisle", 150),
    ("exit_blocked", "exit", 250),
])
def test_person_passing_through_aisle_or_exit_does_not_emit(event_type, zone, x):
    fake = FakeTracker([[detection(x=x, class_name="person")]])
    engine = TrackingEngine(
        config=make_config(zone_rules={zone: [event_type]}),
        tracker=fake,
    )
    assert engine.update([], timestamp=0).events == []


def test_path_obstruction_requires_minimum_area_coverage():
    config = make_config(
        zone_rules={"aisle": ["path_obstruction"]},
        rule_options={"path_obstruction": {"min_area_ratio": 0.05}},
    )
    small = TrackingEngine(
        config=config,
        tracker=FakeTracker([[detection(x=150, class_name="obstacle")]]),
    )
    large_bbox = [110, 10, 190, 90]
    large = TrackingEngine(
        config=config,
        tracker=FakeTracker([[detection(x=150, class_name="obstacle", bbox=large_bbox)]]),
    )
    assert small.update([], timestamp=0).events == []
    assert len(large.update([], timestamp=0).events) == 1


def test_persistent_ppe_missing_requires_duration_and_resets_when_ppe_is_present():
    fake = FakeTracker([
        [detection(y=150, ppe_missing=["goggles"])],
        [detection(y=150, ppe_missing=["goggles"])],
        [detection(y=150, ppe_missing=["goggles"])],
        [detection(y=150, ppe_missing=[])],
        [detection(y=150, ppe_missing=["goggles"])],
        [detection(y=150, ppe_missing=["goggles"])],
    ])
    engine = TrackingEngine(
        config=make_config(
            zone_rules={"ppe": ["persistent_ppe_missing"]},
            rule_options={"persistent_ppe_missing": {"min_duration_seconds": 3}},
            state_ttl_seconds=5.0,
        ),
        tracker=fake,
    )

    assert engine.update([], timestamp=0).events == []
    assert engine.update([], timestamp=2).events == []
    first = engine.update([], timestamp=3)
    assert len(first.events) == 1
    assert first.events[0].event_type == "persistent_ppe_missing"
    assert engine.update([], timestamp=4).events == []
    assert engine.update([], timestamp=5).events == []
    second = engine.update([], timestamp=8)
    assert len(second.events) == 1
    assert second.events[0].entered_at == "1970-01-01T00:00:05+00:00"
    assert second.events[0].duration == 3.0


def test_ppe_zone_uses_bbox_overlap_for_full_body_boxes():
    engine = TrackingEngine(
        config=make_config(
            zone_rules={"ppe": ["persistent_ppe_missing"]},
            rule_options={"persistent_ppe_missing": {"min_duration_seconds": 0}},
        ),
        tracker=FakeTracker([[
            detection(bbox=[40, 150, 60, 300], ppe_missing=["goggles"]),
        ]]),
    )

    result = engine.update([], timestamp=0)
    assert len(result.events) == 1
    assert result.events[0].event_type == "persistent_ppe_missing"


def test_short_occlusion_preserves_zone_state_but_expired_state_restarts():
    fake = FakeTracker([
        [detection()],
        [],
        [detection()],
        [],
        [],
        [detection()],
    ])
    engine = TrackingEngine(
        config=make_config(
            zone_rules={"restricted": ["zone_dwell"]},
            rule_options={"zone_dwell": {"min_duration_seconds": 2}},
        ),
        tracker=fake,
    )

    assert engine.update([], timestamp=0).events == []
    assert engine.update([], timestamp=1).tracks == []
    assert len(engine.update([], timestamp=2).events) == 1
    engine.update([], timestamp=3)
    engine.update([], timestamp=5)
    restarted = engine.update([], timestamp=6)
    assert restarted.events == []
    assert restarted.tracks[0]["duration"] == 0.0


def test_unconfigured_classes_and_low_confidence_are_filtered_before_tracker():
    fake = FakeTracker([[]])
    engine = TrackingEngine(
        config=make_config(classes=["person"], min_confidence=0.5),
        tracker=fake,
    )
    result = engine.update([
        detection(track_id=1, class_name="smoke", confidence=0.9),
        detection(track_id=2, class_name="person", confidence=0.4),
        detection(track_id=3, class_name="person", confidence=0.8),
    ], timestamp=0)
    assert result.status == "ok"
    assert len(fake.calls[0][0]) == 1
    assert fake.calls[0][0][0]["track_id"] == 3


def test_detector_rows_without_track_id_reach_backend():
    class AssigningTracker:
        def __init__(self):
            self.received = None

        def update(self, rows, timestamp=None):
            self.received = rows
            return [{**row, "track_id": 42} for row in rows]

    fake = AssigningTracker()
    engine = TrackingEngine(config=make_config(), tracker=fake)
    row = detection()
    row.pop("track_id")
    result = engine.update([row], timestamp=0)
    assert result.status == "ok"
    assert len(fake.received) == 1
    assert fake.received[0]["track_id"] is None
    assert result.tracks[0]["track_id"] == 42
    assert result.events[0].track_id == 42


def test_default_backend_adapts_supervision_detections_and_preserves_ppe(monkeypatch):
    numpy = pytest.importorskip("numpy")

    class FakeDetections:
        def __init__(self, xyxy, confidence, class_id, data, tracker_id=None):
            self.xyxy = xyxy
            self.confidence = confidence
            self.class_id = class_id
            self.data = data
            self.tracker_id = tracker_id

        @classmethod
        def empty(cls):
            return cls([], [], [], {})

    class FakeByteTrackTracker:
        instance = None

        def __init__(self, **options):
            self.options = options
            self.received = None
            self.received_timestamp = None
            FakeByteTrackTracker.instance = self

        def update(self, detections, timestamp=None):
            self.received = detections
            self.received_timestamp = timestamp
            count = len(detections.xyxy)
            return FakeDetections(
                detections.xyxy,
                detections.confidence,
                detections.class_id,
                detections.data,
                tracker_id=numpy.arange(1, count + 1),
            )

    real_import = tracking.importlib.import_module

    def fake_import(name, *args, **kwargs):
        if name == "supervision":
            return SimpleNamespace(Detections=FakeDetections)
        if name == "trackers":
            return SimpleNamespace(ByteTrackTracker=FakeByteTrackTracker)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(tracking.importlib, "import_module", fake_import)
    engine = TrackingEngine(config=make_config())
    result = engine.update([detection(track_id=99, ppe_missing=["goggles"])], timestamp=0)

    assert result.status == "ok"
    assert result.events[0].track_id == 1
    backend = FakeByteTrackTracker.instance
    assert backend.received_timestamp == 0
    assert backend.received.data["class_name"][0] == "person"
    assert backend.received.data["ppe_missing"][0] == ("goggles",)


def test_missing_dependencies_return_unavailable_without_raising(monkeypatch):
    def missing_dependency(name, *args, **kwargs):
        raise ModuleNotFoundError(f"No module named '{name}'")

    monkeypatch.setattr(tracking.importlib, "import_module", missing_dependency)
    engine = TrackingEngine(config=make_config())
    probe = engine.probe()
    result = engine.update([detection()], timestamp=0)
    assert probe.status == "unavailable"
    assert "missing dependency" in probe.reason
    assert result.status == "unavailable"
    assert result.tracks == [] and result.events == []
    assert "supervision" in result.reason


def test_tracker_failure_returns_unavailable():
    class BrokenTracker:
        def update(self, rows, timestamp=None):
            raise RuntimeError("fake backend failure")

    engine = TrackingEngine(config=make_config(), tracker=BrokenTracker())
    result = engine.update([detection()], timestamp=0)
    assert result.status == "unavailable"
    assert "fake backend failure" in result.reason

"""r896 audit-fusion P1 regressions (TW-01 / TW-02 / TR-01).

These tests use only synthetic scenes and a scripted fake tracker. They do not
load models, access the network, or write outside pytest's tmp_path.
"""
import twin
from tracking import EVENT_TYPES, TrackingEngine


class _FakeTracker:
    def __init__(self, frames):
        self.frames = list(frames)

    def update(self, rows, timestamp=None):
        return self.frames.pop(0) if self.frames else []


def _det(confidence=0.9, x=50, y=50):
    return {
        "track_id": 1,
        "class_name": "person",
        "bbox": [x - 10, y - 10, x + 10, y + 10],
        "confidence": confidence,
        "ppe_missing": (),
    }


def _tracking_config(*, min_duration=0.0, global_conf=0.35, rule_conf=0.5,
                     cooldown=30.0, dedup=30.0, state_ttl=2.0):
    rules = {
        event_type: {
            "enabled": event_type == "restricted_area_entry",
            "classes": ["person"],
            "min_confidence": rule_conf if event_type == "restricted_area_entry" else 0.0,
            "min_duration_seconds": min_duration if event_type == "restricted_area_entry" else 0.0,
            "min_area_ratio": 0.0,
            "cooldown_seconds": cooldown,
            "dedup_window_seconds": dedup,
        }
        for event_type in EVENT_TYPES
    }
    return {
        "enabled": True,
        "classes": ["person"],
        "min_confidence": global_conf,
        "state_ttl_seconds": state_ttl,
        "tracker": {"algorithm": "bytetrack"},
        "rules": rules,
        "zones": [{
            "name": "restricted",
            "polygon": [[0, 0], [100, 0], [100, 100], [0, 100]],
            "rules": ["restricted_area_entry"],
        }],
    }


def _two_hazard_scene():
    data = {
        "sample_id": "tw02",
        "input_path": "synthetic",
        "findings": [
            {"risk_type": "food_drink", "location": "右侧实验台"},
            {"risk_type": "chemical_spill", "location": "地面/通道"},
        ],
    }
    return twin._build_scene(data, "synthetic")


def test_tw01_untriggered_in_window_is_not_reported_as_avoided():
    scene = twin.demo_scene()
    short = twin.counterfactual(scene, duration_s=2.0, dt=0.1)
    slow = next(row for row in short["rows"] if row["name"] == "减速（×0.5）")

    # In the 2 s window it has not triggered, but it triggers at 2.5 s when
    # allowed to run on. Calling that "avoided" is the TW-01 bug.
    assert slow["triggered"] is False
    assert slow["avoided"] is False
    assert slow["delayed_trigger_at_s"] == 2.5
    assert slow["delay_s"] == 1.2
    assert "避免" not in slow["verdict"]
    assert "窗口" in slow["verdict"]

    full = twin.counterfactual(scene, duration_s=8.0, dt=0.1)
    slow_full = next(row for row in full["rows"] if row["name"] == "减速（×0.5）")
    assert slow_full["triggered"] is True
    assert slow_full["delay_s"] == 1.2


def test_tw01_barrier_still_true_avoid_when_extended_confirmation_finds_none():
    scene = twin.demo_scene()
    short = twin.counterfactual(scene, duration_s=2.0, dt=0.1)
    barrier = next(row for row in short["rows"] if row["name"] == "隔离栏（阻挡路径）")
    assert barrier["triggered"] is False
    assert barrier["avoided"] is True
    assert "避免" in barrier["verdict"]


def test_tw02_barrier_midpoint_uses_the_persons_own_target_hazard():
    scene = _two_hazard_scene()
    assert [p.source_risk_type for p in scene.persons] == ["food_drink", "chemical_spill"]
    p2 = next(p for p in scene.persons if p.person_id == "P2")
    h2 = next(h for h in scene.hazards if h.hazard_id == "H2")
    spec = twin._suggest_barrier(scene)

    expected = (round((p2.x + h2.x) / 2, 3), round((p2.y + h2.y) / 2, 3))
    assert (spec["x"], spec["y"]) == expected == (3.5, 1.3)
    # The old cross-pair midpoint p1<->h2 was (6.55, 0.95): it blocked neither
    # route reliably and is not the most dangerous paired route's midpoint.
    assert (spec["x"], spec["y"]) != (6.55, 0.95)

    result = twin.simulate(scene, duration_s=8.0, dt=0.1, intervention={"type": "barrier", **spec})
    pair = next(hit for hit in result.hits if hit["person"] == "P2" and hit["hazard"] == "H2")
    assert pair["first_entry_s"] is None


def test_tr01_restricted_entry_retries_after_low_first_frame_confidence():
    config = _tracking_config(global_conf=0.35, rule_conf=0.5)
    engine = TrackingEngine(
        config=config,
        tracker=_FakeTracker([[_det(0.4)], [_det(0.8)], [_det(0.8)]]),
    )

    assert engine.update([], timestamp=0).events == []
    second = engine.update([], timestamp=1)
    assert [event.event_type for event in second.events] == ["restricted_area_entry"]
    assert second.events[0].duration == 1.0
    assert second.events[0].entered_at == "1970-01-01T00:00:00+00:00"
    assert engine.update([], timestamp=2).events == []


def test_tr01_restricted_entry_min_duration_emits_later_not_never():
    config = _tracking_config(min_duration=1.0)
    engine = TrackingEngine(
        config=config,
        tracker=_FakeTracker([[_det()], [_det()], [_det()]]),
    )

    assert engine.update([], timestamp=0).events == []
    second = engine.update([], timestamp=1)
    assert [event.event_type for event in second.events] == ["restricted_area_entry"]
    assert second.events[0].duration == 1.0
    assert engine.update([], timestamp=2).events == []


def test_tr01_suppressed_reentry_does_not_fire_mid_stay_when_window_expires():
    # t=0 emits; t=2 is a re-entry inside the suppressed window, so it must be
    # consumed as this stay's entry attempt. Staying inside after the window
    # expires must not produce a second event without leaving/re-entering.
    config = _tracking_config(cooldown=4.0, dedup=4.0, state_ttl=10.0)
    frames = [
        [_det()], [], [_det()], [_det()], [_det()], [_det(x=150, y=150)], [_det()],
    ]
    engine = TrackingEngine(config=config, tracker=_FakeTracker(frames))
    times = [0, 1, 2, 3, 5, 6, 11]

    assert [event.event_type for event in engine.update([], timestamp=times[0]).events] == ["restricted_area_entry"]
    assert engine.update([], timestamp=times[1]).events == []
    assert engine.update([], timestamp=times[2]).events == []
    assert engine.update([], timestamp=times[3]).events == []
    assert engine.update([], timestamp=times[4]).events == []
    assert engine.update([], timestamp=times[5]).events == []
    reentry = engine.update([], timestamp=times[6])
    assert [event.event_type for event in reentry.events] == ["restricted_area_entry"]
    assert reentry.events[0].entered_at == "1970-01-01T00:00:11+00:00"

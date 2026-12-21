"""r896 audit-fusion P1 regressions (TW-01 / TW-02 / TR-01).

These tests use only synthetic scenes and a scripted fake tracker. They do not
load models, access the network, or write outside pytest's tmp_path.
"""
import json

import pytest

import bbox_fusion as bf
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


# ---------------------------------------------------------------------------
# r896 P2 audit-fusion regressions (13 items; keep each ID visible in a name)
# ---------------------------------------------------------------------------


class _EchoTracker:
    def update(self, rows, timestamp=None):
        return [dict(row) for row in rows]


def test_tw03_bom_report_is_loaded_not_rejected(tmp_path):
    path = tmp_path / "bom_report.json"
    path.write_text(json.dumps(twin.DEMO_REPORT, ensure_ascii=False), encoding="utf-8-sig")

    scene = twin.load_scene_from_report(path)

    assert scene.sample_id == twin.DEMO_REPORT.get("sample_id")
    assert scene.meta["report_encoding"] == "utf-8-sig"
    assert len(scene.hazards) == len(twin.DEMO_REPORT["findings"])


@pytest.mark.parametrize(("duration", "dt"), [(1.0, 0.3), (1.1, 0.4), (8.0, 0.3)])
def test_tw04_last_step_ends_exactly_at_duration(duration, dt):
    result = twin.simulate(twin.demo_scene(), duration_s=duration, dt=dt)

    assert result.steps[-1].t == pytest.approx(duration, abs=1e-6)
    assert result.duration_s == pytest.approx(duration, abs=1e-6)
    assert all(step.t <= duration + 1e-6 for step in result.steps)


def test_tw05_clipped_detour_reports_actual_offset_in_row_and_label():
    data = {
        "sample_id": "tw05",
        "input_path": "synthetic",
        "findings": [{"risk_type": "spill", "location": "sink"}],
    }
    scene = twin._build_scene(data, "synthetic")
    cf = twin.counterfactual(scene, duration_s=8.0, dt=0.1)
    row = next(r for r in cf["rows"] if (r.get("intervention") or {}).get("type") == "detour")
    result = twin.simulate(scene, duration_s=8.0, dt=0.1, intervention=row["intervention"])

    assert row["intervention"]["offset"] == 1.3
    assert row["applied_detour_m"] == pytest.approx([0.65])
    assert row["detour_requested_m"] == pytest.approx(1.3)
    assert "0.65" in row["verdict"] and "1.30" in row["verdict"]
    assert "0.65" in result.label


def test_bf01_count_norm_keeps_documented_r813_box_count_contract():
    """wontfix: r813 explicitly counts every member box (see fuse_wbf docstring).

    Replacing this with distinct-source counting changes the frozen r813 anchor
    (.7411 -> .7433), so the legacy convention is kept and pinned here.
    """
    sources = {
        "A": {"s": [
            {"xyxy": [0, 0, 10, 10], "conf": 0.9, "label": "container"},
            {"xyxy": [0, 0, 10, 10], "conf": 0.8, "label": "container"},
        ]},
        "B": {"s": []},
    }
    out = bf.fuse_wbf(sources, iou_thr=0.5, conf_type="avg", count_norm=True)
    box = out["s"][0]

    assert box["n_sources"] == 1
    assert box["source_counts"] == {"A": 2}
    assert box["count_norm_factor"] == pytest.approx(1.0)
    assert box["conf"] == pytest.approx(0.85)


def test_bf02_expand_boxes_drops_boxes_clipped_to_negative_area():
    out = bf.expand_boxes(
        {"s": [{"xyxy": [200, 200, 220, 220], "conf": 0.9, "label": "container"}]},
        0.0,
        {"s": (100, 100)},
    )
    assert out == {"s": []}


def test_bf03_fuse_sources_rejects_unknown_method_like_fuse():
    preds = {"known": {"s": [{"xyxy": [0, 0, 10, 10], "conf": 0.9, "label": "container"}]}}
    specs = [{"name": "known", "weight": 1.0, "enabled": True}]

    with pytest.raises(ValueError, match="unsupported fusion method"):
        bf.fuse_sources(preds, specs, method="typo_method")
    with pytest.raises(ValueError, match="unsupported fusion method"):
        bf.fuse(preds, method="typo_method")


def test_bf04_concurrent_add_user_model_does_not_lose_updates(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import time

    cfg = tmp_path / "fusion_sources.json"
    cfg.write_text(json.dumps({"sources": [], "user_models": []}), encoding="utf-8")
    original = bf._load_raw_config

    def slow_load(path):
        data = original(path)
        time.sleep(0.03)
        return data

    monkeypatch.setattr(bf, "_load_raw_config", slow_load)
    names = ["concurrent_%02d" % i for i in range(12)]
    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(lambda name: bf.add_user_model(name, config_path=cfg), names))

    loaded = bf.load_config(cfg)
    assert {m["name"] for m in loaded.get("user_models", [])} == set(names)
    assert list(tmp_path.glob("*.tmp")) == []


def test_bf05_false_strings_are_false_for_enabled_tested_excluded_local(tmp_path):
    entry = bf._normalise_entry(
        {
            "name": "x",
            "enabled": "false",
            "tested": "false",
            "excluded": "true",
            "local": "false",
        },
        origin="config",
        default_weight=0.3,
        user_added=False,
    )
    assert entry["enabled"] is False
    assert entry["tested"] is False
    assert entry["excluded"] is True
    assert entry["local"] is False

    # count_norm's string "false" must not behave as bool("false") == True.
    preds = {"a": {"s": [{"xyxy": [0, 0, 10, 10], "conf": 0.9, "label": "container"}]}}
    specs = [{"name": "a", "weight": 1.0, "enabled": True}, {"name": "b", "weight": 1.0, "enabled": True}]
    out = bf.fuse_sources(preds, specs, config_path=tmp_path / "none.json", count_norm="false")
    assert out["s"][0]["count_norm_factor"] == pytest.approx(1.0)
    assert out["s"][0]["conf"] == pytest.approx(0.9)


def test_bf06_expand_boxes_keeps_supported_bbox_alias_in_sync():
    out = bf.expand_boxes(
        {"s": [{"bbox": [10, 10, 20, 20], "conf": 0.9, "label": "container"}]},
        2.0,
        {"s": (100, 100)},
    )
    box = out["s"][0]
    assert box["xyxy"] == [8.0, 8.0, 22.0, 22.0]
    assert box["bbox"] == [8.0, 8.0, 22.0, 22.0]


def test_tr02_ppe_bbox_overlap_does_not_trigger_other_zone_rules():
    config = _tracking_config(cooldown=0.0, dedup=0.0)
    config["rules"]["persistent_ppe_missing"].update({"enabled": True, "min_confidence": 0.0})
    config["zones"][0]["rules"] = ["persistent_ppe_missing", "restricted_area_entry"]
    detection = {
        "track_id": 1,
        "class_name": "person",
        # center y=-5 is outside [0,100]^2, but the box overlaps the zone top.
        "bbox": [40, -20, 60, 10],
        "confidence": 0.9,
        "ppe_missing": ["goggles"],
    }
    engine = TrackingEngine(config=config, tracker=_FakeTracker([[detection]]))

    result = engine.update([], timestamp=0)

    assert [event.event_type for event in result.events] == ["persistent_ppe_missing"]


def test_tr03_global_min_confidence_is_preserved_as_hard_prefilter():
    """wontfix: the engine-level min_confidence is an explicit pre-tracker floor."""
    config = _tracking_config(global_conf=0.5, rule_conf=0.2)
    engine = TrackingEngine(config=config, tracker=_EchoTracker())

    result = engine.update([_det(confidence=0.3)], timestamp=0)

    assert result.events == []


@pytest.mark.parametrize("timestamp", [1e300, 1e20, 1e12, float("inf")])
def test_tr04_out_of_range_timestamp_returns_unavailable(timestamp):
    engine = TrackingEngine(config=_tracking_config(), tracker=_FakeTracker([]))

    result = engine.update([], timestamp=timestamp)

    assert result.status == "unavailable"
    assert "timestamp" in result.reason


def test_tr05_tracking_config_with_utf8_bom_loads(tmp_path):
    import tracking

    path = tmp_path / "tracking_bom.json"
    path.write_bytes(
        b"\xef\xbb\xbf" + json.dumps(_tracking_config(), ensure_ascii=False).encode("utf-8")
    )

    config = tracking.load_tracking_config(path)

    assert config["zones"][0]["name"] == "restricted"

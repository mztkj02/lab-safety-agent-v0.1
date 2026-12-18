"""Fast/slow streaming tests: no network, no model downloads, no real camera."""

import json
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from streaming import LatestFrameQueue, StreamFrame, StreamingAnalyzer, _percentile
from tracking import TrackingEngine


np = pytest.importorskip("numpy")


class StableTracker:
    def update(self, rows, timestamp=None):
        return [{**row, "track_id": 7} for row in rows]


def tracking_config(*, classes=("person", "smoke", "flame"), zones=None, rules=None):
    return {
        "enabled": True,
        "classes": list(classes),
        "min_confidence": 0.0,
        "state_ttl_seconds": 2.0,
        "tracker": {"algorithm": "bytetrack"},
        "rules": rules or {},
        "zones": zones or [],
    }


def frame(index=0, width=160, height=120):
    image = np.full((height, width, 3), 240, dtype=np.uint8)
    observed = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc) + timedelta(seconds=index / 30)
    return StreamFrame(index, image, index / 30, observed)


def person_detector(frame_bgr):
    height, width = frame_bgr.shape[:2]
    return [{
        "class_name": "person",
        "bbox": [width * 0.05, height * 0.1, width * 0.2, height * 0.9],
        "confidence": 0.95,
    }]


def smoke_detector(frame_bgr):
    height, width = frame_bgr.shape[:2]
    return [{
        "class_name": "smoke",
        "bbox": [width * 0.1, height * 0.1, width * 0.3, height * 0.5],
        "confidence": 0.9,
    }]


def test_latest_frame_queue_drops_oldest_without_blocking():
    queue = LatestFrameQueue(2)
    started = time.monotonic()
    assert queue.offer(1)
    assert queue.offer(2)
    assert queue.offer(3)
    assert time.monotonic() - started < 0.1
    assert queue.get() == 2
    assert queue.get() == 3
    stats = queue.stats()
    assert stats["produced"] == 3
    assert stats["dropped"] == 1
    assert stats["drop_rate"] == pytest.approx(1 / 3)
    assert stats["producer_blocks_on_full"] is False
    queue.close()
    queue.close()
    assert queue.stats()["current"] == 0
    queue.get()
    assert queue.stats()["current"] == 0


def test_missing_detector_models_and_sensors_are_explicit_and_fabricate_nothing():
    analyzer = StreamingAnalyzer(None, tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()))
    try:
        result = analyzer.process_frame(frame())
        assert result.detector_status == "unavailable"
        assert result.tracking_status == "unavailable"
        assert result.fusion_status == "unavailable"
        assert result.tracks == [] and result.events == []
        stats = analyzer.stats()
        assert stats["event_count"] == 0
        assert set(stats["degradations"]) == {"detector", "sensors", "vlm", "ocr", "chemical_phase"}
        assert stats["counters"].get("detector_calls", 0) == 0
    finally:
        analyzer.close()


def test_frame_aware_detector_receives_source_timestamp():
    seen = []

    class FrameDetector:
        def detect_frame(self, current):
            seen.append((current.index, current.timestamp))
            return person_detector(current.image)

    analyzer = StreamingAnalyzer(
        FrameDetector(),
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config={"slow_path": {"tasks": []}},
    )
    try:
        result = analyzer.process_frame(frame(3))
        assert result.detector_status == "ok"
        assert seen == [(3, 3 / 30)]
    finally:
        analyzer.close()


def test_every_processed_frame_runs_detector_bytetrack_rules_and_sensor_fusion():
    rules = {
        "restricted_area_entry": {
            "enabled": True,
            "classes": ["person"],
            "min_duration_seconds": 0.0,
            "cooldown_seconds": 30.0,
            "dedup_window_seconds": 30.0,
        }
    }
    zones = [{
        "name": "right_half",
        "polygon": [[80, 0], [160, 0], [160, 120], [80, 120]],
        "rules": ["restricted_area_entry"],
    }]
    engine = TrackingEngine(config=tracking_config(zones=zones, rules=rules), tracker=StableTracker())
    sensor_calls = []

    def sensors(current):
        sensor_calls.append(current.index)
        return [{
            "sensor_id": "gas-1",
            "type": "gas_alarm",
            "value": "alarm",
            "unit": "",
            "timestamp": current.observed_at.isoformat(),
            "zone": "bench",
            "severity": "high",
            "quality": 1.0,
        }]

    def detector(image):
        index = len(sensor_calls) - 1
        x = 20 + index * 10
        return [{"class_name": "person", "bbox": [x - 8, 20, x + 8, 100], "confidence": 0.95}]

    analyzer = StreamingAnalyzer(
        detector,
        tracker=engine,
        sensor_provider=sensors,
        config={"queue": {"max_frames": 20}, "slow_path": {"tasks": []}},
    )
    try:
        stats = analyzer.run([frame(index) for index in range(12)])
        assert stats["frames_processed"] == 12
        assert stats["counters"]["detector_calls"] == 12
        assert stats["counters"]["tracker_calls"] == 12
        assert stats["counters"]["sensor_calls"] == 12
        assert stats["counters"]["fusion_status_ok"] == 12
        assert stats["event_count"] >= 2
        assert stats["events_by_type"]["spill_or_obstruction"] == 1
        assert stats["events_by_type"]["gas_exposure"] == 1
    finally:
        analyzer.close()


def test_slow_path_has_bounded_pending_jobs_and_never_blocks_fast_frames():
    entered = threading.Event()
    release = threading.Event()
    done = threading.Event()
    calls = []

    def vlm(image, context):
        calls.append(context["frame_index"])
        entered.set()
        assert release.wait(2.0)
        done.set()
        return {}

    analyzer = StreamingAnalyzer(
        smoke_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        vlm=vlm,
        config={
            "slow_path": {"tasks": ["vlm"], "max_workers": 1, "max_pending": 1, "cooldown_seconds": 0.0},
            "keyframes": {"interval_seconds": 100.0},
        },
    )
    try:
        first = analyzer.process_frame(frame(0))
        assert first.slow_scheduled == ["vlm"]
        assert entered.wait(1.0)
        second = analyzer.process_frame(frame(1))
        assert second.slow_scheduled == []
        assert calls == [0]
        assert analyzer.stats()["counters"]["slow_rejected"] == 1
        release.set()
        assert done.wait(1.0)
    finally:
        release.set()
        analyzer.close()
    assert analyzer.stats()["counters"]["slow_completed"] == 1


def test_slow_path_cooldown_uses_injected_clock():
    now = [0.0]
    done = threading.Event()
    calls = []

    def vlm(image, context):
        calls.append(context["frame_index"])
        done.set()
        return {}

    analyzer = StreamingAnalyzer(
        smoke_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        vlm=vlm,
        clock=lambda: now[0],
        config={
            "slow_path": {"tasks": ["vlm"], "max_workers": 1, "max_pending": 2, "cooldown_seconds": 10.0},
            "keyframes": {"interval_seconds": 100.0},
        },
    )
    try:
        assert analyzer.process_frame(frame(0)).slow_scheduled == ["vlm"]
        assert done.wait(1.0)
        done.clear()
        now[0] = 1.0
        assert analyzer.process_frame(frame(1)).slow_scheduled == []
        assert calls == [0]
        now[0] = 11.0
        assert analyzer.process_frame(frame(2)).slow_scheduled == ["vlm"]
        assert done.wait(1.0)
        assert calls == [0, 2]
    finally:
        analyzer.close()


def test_repeated_detector_observations_are_deduplicated():
    analyzer = StreamingAnalyzer(
        smoke_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config={"slow_path": {"tasks": []}, "events": {"dedup_window_seconds": 30.0}},
    )
    try:
        for index in range(3):
            analyzer.process_frame(frame(index))
        stats = analyzer.stats()
        assert stats["event_count"] == 1
        assert stats["events"][0]["count"] == 3
        assert stats["events"][0]["status"] == "candidate"
        assert "not a confirmed" in stats["events"][0]["evidence"]
    finally:
        analyzer.close()


def test_reader_keeps_decoding_while_slow_detector_drops_old_frames():
    calls = []

    def slow_detector(image):
        calls.append(len(calls))
        time.sleep(0.02)
        return person_detector(image)

    analyzer = StreamingAnalyzer(
        slow_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config={"queue": {"max_frames": 2}, "slow_path": {"tasks": []}},
    )
    try:
        stats = analyzer.run([frame(index) for index in range(30)])
        assert stats["queue"]["produced"] == 30
        assert stats["frames_processed"] < 30
        assert stats["queue"]["dropped"] > 0
        assert stats["queue"]["dropped"] == 30 - stats["frames_processed"]
        assert len(calls) == stats["frames_processed"]
    finally:
        analyzer.close()


def test_bad_sensor_schema_is_degraded_not_treated_as_normal():
    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        sensor_provider=lambda current: [{"not": "a sensor event"}],
        config={"slow_path": {"tasks": []}},
    )
    try:
        result = analyzer.process_frame(frame())
        assert result.fusion_status == "error"
        assert result.events == []
        assert "sensors" in analyzer.stats()["degradations"]
    finally:
        analyzer.close()


def test_slow_vlm_findings_become_deduplicated_events():
    done = threading.Event()

    def vlm(image, context):
        return {"findings": [{
            "risk_type": "ppe_missing",
            "severity": "medium",
            "status": "candidate",
            "confidence": 0.8,
            "evidence": "visible person without goggles",
            "location": "bench",
        }]}

    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        vlm=vlm,
        event_sink=lambda event: done.set(),
        config={"slow_path": {"tasks": ["vlm"], "cooldown_seconds": 0.0}},
    )
    try:
        analyzer.process_frame(frame(0))
        assert done.wait(1.0)
        stats = analyzer.stats()
        assert stats["event_count"] == 1
        assert stats["events"][0]["risk_type"] == "ppe_missing"
        assert stats["events"][0]["source"] == "vlm"
    finally:
        analyzer.close()


def test_ocr_and_chemical_phase_can_return_findings_without_vlm():
    emitted = []
    both_done = threading.Event()

    def ocr(image, context):
        return {"findings": [{
            "risk_type": "reagent_management", "severity": "medium", "status": "candidate",
            "confidence": 0.8, "evidence": "OCR label mismatch", "location": "bench",
        }]}

    def chemical_phase(image, context):
        return {"findings": [{
            "risk_type": "chemical_phase_candidate", "severity": "uncertain", "status": "candidate",
            "confidence": 0.7, "evidence": "unexpected phase", "location": "bench",
        }]}

    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        ocr=ocr,
        chemical_phase=chemical_phase,
        event_sink=lambda event: (emitted.append(event), both_done.set() if len(emitted) == 2 else None),
        config={"slow_path": {"tasks": ["ocr", "chemical_phase"], "max_workers": 2, "cooldown_seconds": 0.0}},
    )
    try:
        analyzer.process_frame(frame(0))
        assert both_done.wait(1.0)
        stats = analyzer.stats()
        assert stats["event_count"] == 2
        assert set(stats["events_by_type"]) == {"reagent_management", "chemical_phase_candidate"}
    finally:
        analyzer.close()


def test_queue_metrics_exclude_sentinel_and_stop_accounts_current_frame():
    queue = LatestFrameQueue(2)
    queue.offer("frame")
    queue.close()
    assert queue.stats()["current"] == 1
    assert queue.stats()["max"] == 1

    queue = LatestFrameQueue(2)
    queue.offer(1)
    queue.offer(2)
    current = queue.get()
    assert queue.discard_pending(current) == 2
    stats = queue.stats()
    assert stats["produced"] == 2
    assert stats["dropped"] == 2
    assert stats["current"] == 0


@pytest.mark.parametrize("timestamp", [0, "2020-01-01T00:00:00+00:00"])
def test_stale_sensor_alarm_is_ignored_instead_of_relabelled_as_current(timestamp):
    stale = {
        "sensor_id": "old-gas", "type": "gas_alarm", "value": "alarm", "unit": "",
        "timestamp": timestamp, "zone": "bench", "severity": "high", "quality": 1.0,
    }
    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        sensor_provider=lambda current: [stale],
        config={"slow_path": {"tasks": []}},
    )
    try:
        result = analyzer.process_frame(frame())
        assert result.fusion_status == "ok"
        assert result.events == []
        assert analyzer.stats()["counters"]["stale_sensor_events_ignored"] == 1
    finally:
        analyzer.close()


def test_rejected_nan_and_simulated_findings_cannot_confirm_sensor_alarm():
    emitted = []
    all_emitted = threading.Event()

    def vlm(image, context):
        return {"findings": [
            {"risk_type": "rejected_case", "severity": "high", "status": "rejected", "confidence": 0.99, "location": "bench"},
            {"risk_type": "nan_case", "severity": "high", "status": "candidate", "confidence": float("nan"), "location": "unknown"},
            {"risk_type": "gas_visual", "severity": "high", "status": "simulated", "confidence": 0.99,
             "evidence": "simulated smoke gas", "location": "bench"},
            {"risk_type": "gas_visual_invalid", "severity": "high", "status": True, "confidence": True,
             "evidence": "invalid gas smoke", "location": "bench"},
        ]}

    def sensors(current):
        if current.index == 0:
            return []
        return [{
            "sensor_id": "gas-1", "type": "gas_alarm", "value": "alarm", "unit": "",
            "timestamp": current.observed_at.isoformat(), "zone": "bench", "severity": "high", "quality": 1.0,
        }]

    def sink(event):
        emitted.append(event)
        if len(emitted) == 3:
            all_emitted.set()

    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        vlm=vlm,
        sensor_provider=sensors,
        event_sink=sink,
        config={"slow_path": {"tasks": ["vlm"], "cooldown_seconds": 30.0}},
    )
    try:
        analyzer.process_frame(frame(0))
        assert all_emitted.wait(1.0)
        analyzer.process_frame(frame(1))
        stats = analyzer.stats()
        assert "rejected_case" not in stats["events_by_type"]
        nan_event = next(row for row in stats["events"] if row["risk_type"] == "nan_case")
        assert nan_event["confidence"] == 0.0
        simulated = next(row for row in stats["events"] if row["risk_type"] == "gas_visual")
        assert simulated["status"] == "simulated" and simulated["confidence"] == 0.0
        invalid = next(row for row in stats["events"] if row["risk_type"] == "gas_visual_invalid")
        assert invalid["status"] == "uncertain" and invalid["confidence"] == 0.0
        gas = next(row for row in stats["events"] if row["risk_type"] == "gas_exposure")
        assert gas["status"] == "uncertain"
    finally:
        analyzer.close()


def test_event_dedup_preserves_and_notifies_safety_upgrades():
    notifications = []
    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        event_sink=notifications.append,
        config={"slow_path": {"tasks": []}, "events": {"dedup_window_seconds": 30.0}},
    )
    try:
        base = {
            "_dedup_key": "gas:bench", "risk_type": "gas_exposure", "type": "gas_exposure",
            "timestamp": "2026-12-11T06:00:00+00:00", "zone": "bench", "severity": "high",
            "source": "sensor_fusion", "quality": 0.49, "status": "uncertain", "evidence": "weak",
        }
        assert analyzer._emit_event(base)
        upgraded = analyzer._emit_event({**base, "status": "confirmed", "quality": 0.95, "evidence": "strong visual"})
        assert len(upgraded) == 1 and upgraded[0]["status"] == "confirmed"
        stats = analyzer.stats()
        assert stats["event_count"] == 1
        assert stats["events"][0]["status"] == "confirmed"
        assert stats["events"][0]["count"] == 2
        assert stats["counters"]["event_upgrades"] == 1
        analyzer.flush_events()
        assert len(notifications) == 2
    finally:
        analyzer.close()


def test_flush_events_after_close_returns_without_waiting():
    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        event_sink=lambda event: None,
        config={"slow_path": {"tasks": []}},
    )
    analyzer.close()
    analyzer.flush_events(timeout=0.01)


def test_event_sink_preserves_upgrade_order_when_first_callback_blocks():
    entered = threading.Event()
    release = threading.Event()
    notifications = []

    def sink(event):
        notifications.append((event["status"], event["severity"]))
        if event["severity"] == "medium":
            entered.set()
            assert release.wait(2.0)

    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        event_sink=sink,
        config={"slow_path": {"tasks": []}, "events": {"dedup_window_seconds": 30.0}},
    )
    try:
        base = {
            "_dedup_key": "gas:bench", "risk_type": "gas_exposure", "type": "gas_exposure",
            "timestamp": "2026-12-11T06:00:00+00:00", "zone": "bench", "severity": "medium",
            "source": "sensor_fusion", "quality": 0.9, "status": "confirmed", "evidence": "medium",
        }
        analyzer._emit_event(base)
        assert entered.wait(1.0)
        analyzer._emit_event({**base, "severity": "high", "evidence": "high"})
        release.set()
        analyzer.flush_events()
        assert notifications == [("confirmed", "medium"), ("confirmed", "high")]
    finally:
        release.set()
        analyzer.close()


def test_latency_includes_queue_wait_from_frame_capture():
    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config={"slow_path": {"tasks": []}},
    )
    try:
        current = frame()
        current.captured_at = time.perf_counter() - 0.05
        result = analyzer.process_frame(current)
        assert result.latency_ms >= 40.0
    finally:
        analyzer.close()


def test_close_waits_for_active_fast_worker_before_shutdown():
    entered = threading.Event()
    release = threading.Event()
    closed = threading.Event()

    def blocking_detector(image):
        entered.set()
        assert release.wait(2.0)
        return []

    analyzer = StreamingAnalyzer(
        blocking_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config={"queue": {"max_frames": 2}, "slow_path": {"tasks": []}},
    )
    analyzer.start([frame(0)])
    assert entered.wait(1.0)
    closer = threading.Thread(target=lambda: (analyzer.close(), closed.set()))
    closer.start()
    assert not closed.wait(0.05)
    release.set()
    closer.join(2.0)
    assert not closer.is_alive() and closed.is_set()


def test_slow_submit_after_shutdown_rolls_back_pending_slot():
    analyzer = StreamingAnalyzer(
        smoke_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        vlm=lambda image, context: {},
        config={"slow_path": {"tasks": ["vlm"], "cooldown_seconds": 0.0}},
    )
    analyzer.close()
    result = analyzer.process_frame(frame())
    assert result.slow_scheduled == []
    stats = analyzer.stats()
    assert stats["workers"]["slow_pending"] == 0
    assert stats["counters"]["slow_errors"] == 1


def test_partial_custom_config_path_is_merged_with_defaults(tmp_path):
    config_path = tmp_path / "partial.json"
    config_path.write_text(json.dumps({"queue": {"policy": "latest_wins"}}), encoding="utf-8")
    analyzer = StreamingAnalyzer(
        lambda image: [],
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config_path=config_path,
    )
    try:
        assert analyzer.config["queue"]["max_frames"] == 2
        assert analyzer.config["slow_path"]["max_workers"] == 2
    finally:
        analyzer.close()


def test_video_reader_processes_all_frames_with_fast_detector(tmp_path):
    cv2 = pytest.importorskip("cv2")
    video = tmp_path / "tiny.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (160, 120))
    assert writer.isOpened()
    try:
        for index in range(10):
            writer.write(np.full((120, 160, 3), 200 + index, dtype=np.uint8))
    finally:
        writer.release()

    analyzer = StreamingAnalyzer(
        person_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config={"queue": {"max_frames": 20}, "slow_path": {"tasks": []}},
    )
    try:
        stats = analyzer.run(video)
        assert stats["frames_processed"] == 10
        assert stats["queue"]["produced"] == 10
        assert stats["queue"]["dropped"] == 0
    finally:
        analyzer.close()


def test_realtime_paces_file_like_iterable_source():
    analyzer = StreamingAnalyzer(
        person_detector,
        tracker=TrackingEngine(config=tracking_config(), tracker=StableTracker()),
        config={"queue": {"max_frames": 4}, "slow_path": {"tasks": []}, "runtime": {"source_fps": 30}},
    )
    try:
        stats = analyzer.run([frame(index) for index in range(3)], realtime=True)
        assert stats["pacing"] == "realtime"
        assert stats["elapsed_seconds"] >= 0.05
        assert stats["frames_processed"] == 3
    finally:
        analyzer.close()


def test_percentile_interpolates_and_handles_empty():
    assert _percentile([], 0.95) == 0.0
    assert _percentile([1, 2, 3, 4], 0.5) == 2.5
    assert _percentile([1, 2, 3, 4], 0.95) == pytest.approx(3.85)

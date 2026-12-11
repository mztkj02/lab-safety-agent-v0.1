"""Sequential video path tests use tiny synthetic videos and a fake tracker."""

import json

import pytest

from tracking import TrackingEngine
from video_tracking import run_video_tracking


class StableTracker:
    def update(self, rows, timestamp=None):
        return [{**row, "track_id": 9} for row in rows]


def tracking_config():
    return {
        "enabled": True,
        "classes": ["person"],
        "min_confidence": 0.0,
        "state_ttl_seconds": 2.0,
        "tracker": {"algorithm": "bytetrack"},
        "rules": {
            "restricted_area_entry": {
                "enabled": True,
                "classes": ["person"],
                "min_duration_seconds": 0.0,
                "cooldown_seconds": 0.0,
                "dedup_window_seconds": 0.0,
            },
        },
        "zones": [{
            "name": "right_half",
            "polygon": [[80, 0], [160, 0], [160, 120], [80, 120]],
            "rules": ["restricted_area_entry"],
        }],
    }


def write_video(path, frame_count=12):
    cv2 = pytest.importorskip("cv2")
    numpy = pytest.importorskip("numpy")
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (160, 120))
    assert writer.isOpened()
    try:
        for index in range(frame_count):
            frame = numpy.full((120, 160, 3), 245, dtype=numpy.uint8)
            x = 20 + index * 10
            cv2.rectangle(frame, (x - 8, 40), (x + 8, 90), (40, 160, 40), -1)
            writer.write(frame)
    finally:
        writer.release()


def test_missing_detector_returns_unavailable_and_writes_json(tmp_path):
    output = tmp_path / "events.json"
    result = run_video_tracking(tmp_path / "missing.mp4", None, output)
    assert result["status"] == "unavailable"
    assert "detector" in result["reason"]
    assert json.loads(output.read_text(encoding="utf-8"))["status"] == "unavailable"


def test_sequential_video_path_calls_detector_every_frame_and_writes_events(tmp_path):
    video = tmp_path / "clip.mp4"
    output = tmp_path / "events.json"
    write_video(video)

    class Detector:
        def __init__(self):
            self.shapes = []

        def __call__(self, frame_bgr):
            index = len(self.shapes)
            self.shapes.append(frame_bgr.shape)
            x = 20 + index * 10
            return [{
                "class_name": "person",
                "bbox": [x - 8, 40, x + 8, 90],
                "confidence": 0.95,
            }]

    detector = Detector()
    engine = TrackingEngine(config=tracking_config(), tracker=StableTracker())
    result = run_video_tracking(video, detector, output, engine=engine)

    assert result["status"] == "ok"
    assert result["frames_processed"] == 12
    assert len(detector.shapes) == 12
    assert all(shape == (120, 160, 3) for shape in detector.shapes)
    assert result["track_ids"] == [9]
    assert len(result["events"]) == 1
    assert result["events"][0]["frame_index"] == 6
    assert result["events"][0]["event_type"] == "restricted_area_entry"
    assert result["events"][0]["risk_type"] == "spill_or_obstruction"
    assert json.loads(output.read_text(encoding="utf-8"))["events"] == result["events"]


def test_detector_failure_returns_unavailable_with_partial_progress(tmp_path):
    video = tmp_path / "clip.mp4"
    output = tmp_path / "events.json"
    write_video(video, frame_count=4)

    class BrokenDetector:
        def __init__(self):
            self.calls = 0

        def __call__(self, frame_bgr):
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("fake detector failure")
            return [{
                "class_name": "person",
                "bbox": [12, 40, 28, 90],
                "confidence": 0.95,
            }]

    engine = TrackingEngine(config=tracking_config(), tracker=StableTracker())
    result = run_video_tracking(video, BrokenDetector(), output, engine=engine)
    assert result["status"] == "unavailable"
    assert result["frames_processed"] == 1
    assert "frame 1" in result["reason"]
    assert json.loads(output.read_text(encoding="utf-8"))["status"] == "unavailable"


def test_missing_video_returns_unavailable(tmp_path):
    pytest.importorskip("cv2")
    result = run_video_tracking(tmp_path / "missing.mp4", lambda frame: [])
    assert result["status"] == "unavailable"
    assert "video not found" in result["reason"]

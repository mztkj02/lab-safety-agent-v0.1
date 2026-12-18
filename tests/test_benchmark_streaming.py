"""Streaming benchmark regressions without real models or network calls."""

import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

np = pytest.importorskip("numpy")

from streaming import StreamFrame, StreamingAnalyzer  # noqa: E402
from tracking import TrackingEngine, load_tracking_config  # noqa: E402


def _load_benchmark():
    spec = importlib.util.spec_from_file_location(
        "benchmark_streaming_under_test", ROOT / "scripts" / "benchmark_streaming.py",
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


benchmark = _load_benchmark()


def test_default_weights_prefer_person_capable_yolo():
    if not (ROOT / "models" / "yolo11n.pt").is_file():
        pytest.skip("local yolo11n.pt is unavailable")
    assert benchmark._local_yolo_weights("").name == "yolo11n.pt"


def _frame(index, timestamp):
    image = np.zeros((768, 1024, 3), dtype=np.uint8)
    observed = datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc) + timedelta(seconds=timestamp)
    return StreamFrame(index, image, timestamp, observed)


def test_sequence_ppe_ground_truth_detector_labels_by_source_time():
    class Detector:
        def __call__(self, image):
            return [
                {"class_name": "person", "bbox": [375, 316, 751, 767], "confidence": 0.95},
                {"class_name": "cup", "bbox": [1, 1, 10, 10], "confidence": 0.9},
            ]

    detector = benchmark.SequencePpeGroundTruthDetector(Detector(), ppe_start_seconds=3.0)
    normal = detector.detect_frame(_frame(0, 2.9))
    missing = detector.detect_frame(_frame(1, 3.0))

    assert normal[0]["ppe_missing"] == ()
    assert missing[0]["ppe_missing"] == ("goggles",)
    assert missing[0]["ppe_source"] == "benchmark_ground_truth"
    assert "ppe_missing" not in normal[1] and "ppe_missing" not in missing[1]


@pytest.mark.parametrize("events_by_type, expected", [({}, False), ({"ppe_missing": 1}, True)])
def test_ppe_project_ground_truth_is_a_hard_benchmark_check(events_by_type, expected):
    stats = {
        "source_error": "",
        "frames_processed": 1,
        "target_1fps_met": True,
        "counters": {"detector_status_ok": 1, "tracking_status_ok": 1},
        "events_by_type": events_by_type,
    }
    validation = benchmark._validate_case(
        "video_ppe_persist", stats, SimpleNamespace(no_slow=True), synthetic_sensors=False,
    )
    assert validation["project_ground_truth_events"] is expected
    assert stats["missing_expected_events"] == ([] if expected else ["ppe_missing"])


def test_ppe_ground_truth_stream_emits_persistent_event():
    class Detector:
        def __call__(self, image):
            return [{
                "class_name": "person",
                "bbox": [375, 316, 751, 767],
                "confidence": 0.95,
            }]

    class StableTracker:
        def update(self, rows, timestamp=None):
            return [{**row, "track_id": 7} for row in rows]

    detector = benchmark.SequencePpeGroundTruthDetector(Detector(), ppe_start_seconds=3.0)
    engine = TrackingEngine(config=load_tracking_config(), tracker=StableTracker())
    analyzer = StreamingAnalyzer(
        detector,
        tracker=engine,
        config={"queue": {"max_frames": 20}, "slow_path": {"tasks": []}},
    )
    try:
        stats = analyzer.run([_frame(index, float(index)) for index in range(13)])
        assert stats["events_by_type"]["ppe_missing"] == 1
        event = next(row for row in stats["events"] if row["risk_type"] == "ppe_missing")
        assert event["source"] == "tracking"
        assert event["status"] == "candidate"
    finally:
        analyzer.close()

"""Offline end-to-end acceptance runner tests with fake detectors/trackers."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from tracking import TrackingEngine, load_tracking_config  # noqa: E402


def _load_runner():
    spec = importlib.util.spec_from_file_location("acceptance_runner_under_test", ROOT / "scripts" / "run_acceptance.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = _load_runner()


class PersonDetector:
    class_names = {0: "person"}

    def __call__(self, image):
        height, width = image.shape[:2]
        return [{
            "class_name": "person",
            "bbox": [width * 0.366, height * 0.412, width * 0.734, height * 0.999],
            "confidence": 0.95,
        }]


class StableTracker:
    def update(self, rows, timestamp=None):
        return [{**row, "track_id": 1} for row in rows]


def _tracker_factory():
    return TrackingEngine(config=load_tracking_config(), tracker=StableTracker())


def _make_images(root: Path, count: int = 5) -> Path:
    directory = root / "frames"
    directory.mkdir()
    for index in range(count):
        ok, image = cv2.imencode(".png", np.zeros((768, 1024, 3), dtype=np.uint8))
        assert ok
        (directory / f"{index:03d}.png").write_bytes(image.tobytes())
    return directory


def _args(root: Path, images: Path, out: Path, *extra):
    return runner._build_parser().parse_args([
        "--input", str(images),
        "--out", str(out),
        "--no-realtime",
        "--fps", "1",
        "--min-fps", "0",
        "--max-drop-rate", "1",
        "--gt-ppe-start", "0",
        "--expect-event", "ppe_missing",
        *extra,
    ])


def _sensor_file(root: Path) -> Path:
    path = root / "sensors.jsonl"
    path.write_text(json.dumps({
        "sensor_id": "gas-1",
        "type": "gas_alarm",
        "value": "alarm",
        "unit": "",
        "timestamp": 0,
        "zone": "ppe_zone",
        "severity": "high",
        "quality": 1.0,
    }) + "\n", encoding="utf-8")
    return path


def test_evaluate_gates_checks_fps_events_and_sensor():
    stats = {
        "source_error": "",
        "frames_processed": 2,
        "analysis_fps": 2.0,
        "latency_ms": {"p95": 20.0},
        "queue": {"drop_rate": 0.1},
        "counters": {"detector_status_ok": 2, "tracking_status_ok": 2, "fusion_status_ok": 2},
        "events_by_type": {"ppe_missing": 1},
    }
    gates = runner.evaluate_gates(
        stats, ["ppe_missing"], min_fps=1.0, max_drop_rate=0.25, max_p95_ms=50.0, require_sensor=True,
    )
    assert all(gates.values())
    assert not runner.evaluate_gates(
        {**stats, "events_by_type": {}}, ["ppe_missing"],
        min_fps=1.0, max_drop_rate=0.25, max_p95_ms=50.0, require_sensor=True,
    )["expected_events"]
    assert not runner.evaluate_gates(
        {**stats, "analysis_fps": 0.5}, ["ppe_missing"],
        min_fps=1.0, max_drop_rate=0.25, max_p95_ms=50.0, require_sensor=True,
    )["fps"]


def test_acceptance_runner_writes_evidence_events_and_rollback(tmp_path):
    images = _make_images(tmp_path)
    sensors = _sensor_file(tmp_path)
    out = tmp_path / "acceptance"
    args = _args(tmp_path, images, out, "--sensor-jsonl", str(sensors), "--run-id", "pass")

    code, manifest_path, manifest = runner.run_acceptance(
        args,
        detector_factory=lambda _args: PersonDetector(),
        tracker_factory=_tracker_factory,
    )

    assert code == 0
    assert manifest["status"] == "passed"
    assert all(manifest["gates"].values())
    assert manifest["detector"]["class_names"] == ["person"]
    assert manifest["rules"]["events_by_type"]["ppe_missing"] == 1
    assert manifest["sensor"]["status_counts"] == {"ok": 5}
    events = json.loads((manifest_path.parent / "events.json").read_text(encoding="utf-8"))
    assert events["event_count"] >= 1
    evidence = [json.loads(line) for line in (manifest_path.parent / "evidence.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(evidence) == 5
    assert all({"detector", "tracker", "rules", "sensor"} <= set(row) for row in evidence)
    assert evidence[0]["detector"]["detections"][0]["class_name"] == "person"
    assert evidence[0]["sensor"]["events"][0]["sensor_id"] == "gas-1"
    assert json.loads((out / "rollback_pointer.json").read_text(encoding="utf-8"))["previous_pass"] is None
    assert json.loads((out / "last_pass.json").read_text(encoding="utf-8"))["manifest"] == str(manifest_path.resolve())


def test_failed_run_keeps_last_pass_as_rollback_target(tmp_path):
    images = _make_images(tmp_path)
    out = tmp_path / "acceptance"
    first_args = _args(tmp_path, images, out, "--run-id", "first")
    first_code, first_manifest, _ = runner.run_acceptance(
        first_args,
        detector_factory=lambda _args: PersonDetector(),
        tracker_factory=_tracker_factory,
    )
    assert first_code == 0

    failed_args = _args(tmp_path, images, out, "--run-id", "failed", "--expect-event", "food_or_drink")
    failed_code, _, manifest = runner.run_acceptance(
        failed_args,
        detector_factory=lambda _args: PersonDetector(),
        tracker_factory=_tracker_factory,
    )
    assert failed_code == 1
    assert manifest["status"] == "failed"
    assert manifest["gates"]["expected_events"] is False
    last_pass = json.loads((out / "last_pass.json").read_text(encoding="utf-8"))
    rollback = json.loads((out / "rollback_pointer.json").read_text(encoding="utf-8"))
    assert last_pass["manifest"] == str(first_manifest.resolve())
    assert rollback["previous_pass"] == str(first_manifest.resolve())

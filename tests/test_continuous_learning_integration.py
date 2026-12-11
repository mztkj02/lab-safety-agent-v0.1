"""持续学习硬覆盖与 YOLO 检测/CLI 的集成测试。"""
from __future__ import annotations

from pathlib import Path

import continuous_learning
from continuous_learning import CorrectionStore
from lab_yolo import LabYoloDetector
from main import build_parser


class _FakeTensor(list):
    def tolist(self):
        return list(self)


class _FakeBox:
    cls = [0]
    conf = [0.875]
    xyxy = [_FakeTensor([10.0, 20.0, 30.0, 40.0])]


class _FakeResult:
    names = {0: "beaker"}
    boxes = [_FakeBox()]


class _FakeModel:
    def predict(self, _image_path, conf, verbose):
        assert conf > 0
        assert verbose is False
        return [_FakeResult()]


def _detector(tmp_path: Path, store: CorrectionStore | None = None, overrides=None) -> LabYoloDetector:
    weights = tmp_path / "lab_yolo.pt"
    weights.write_bytes(b"fake")
    detector = LabYoloDetector(weights, correction_store=store, overrides=overrides)
    detector._model = _FakeModel()
    return detector


def _pending(store: CorrectionStore, corrected_label: str = "烧杯"):
    return store.record("lab.jpg", "beaker", corrected_label, [10, 20, 30, 40])


def test_pending_correction_does_not_change_detection(tmp_path):
    store = CorrectionStore(tmp_path / "corrections.json")
    _pending(store)
    detections = _detector(tmp_path, store).detect(tmp_path / "lab.jpg")
    assert detections[0]["label"] == "beaker"


def test_approved_correction_changes_detection_label(tmp_path):
    store = CorrectionStore(tmp_path / "corrections.json")
    record = _pending(store)
    detector = _detector(tmp_path, store)
    assert detector.detect(tmp_path / "lab.jpg")[0]["label"] == "beaker"

    store.approve(record.correction_id, "张三")
    detections = detector.detect(tmp_path / "lab.jpg")
    assert detections[0]["label"] == "烧杯"
    assert detections[0]["confidence"] == 0.875
    assert detections[0]["bbox_xyxy"] == [10.0, 20.0, 30.0, 40.0]


def test_conflicting_override_is_dropped(tmp_path):
    store = CorrectionStore(tmp_path / "corrections.json")
    first = _pending(store, "烧杯")
    second = _pending(store, "试管")
    store.approve(first.correction_id, "张三")
    store.approve(second.correction_id, "李四")

    detections = _detector(tmp_path, store).detect(tmp_path / "lab.jpg")
    assert detections[0]["label"] == "beaker"


def test_injected_override_replaces_label_before_output(tmp_path):
    detector = _detector(tmp_path, overrides={"  BEAKER  ": "烧杯"})
    detections = detector.detect(tmp_path / "lab.jpg")
    assert detections == [{
        "label": "烧杯",
        "confidence": 0.875,
        "bbox_xyxy": [10.0, 20.0, 30.0, 40.0],
        "source": "yolo",
    }]


def test_detector_loads_default_correction_store(tmp_path, monkeypatch):
    store = CorrectionStore(tmp_path / "memory" / "yolo_corrections.json")
    record = _pending(store)
    store.approve(record.correction_id, "张三")
    monkeypatch.setattr(continuous_learning, "DEFAULT_PATH", store.path)

    detections = _detector(tmp_path).detect(tmp_path / "lab.jpg")
    assert detections[0]["label"] == "烧杯"


def test_cli_correct_approve_list_roundtrip(tmp_path, capsys):
    store_path = tmp_path / "corrections.json"
    parser = build_parser()

    args = parser.parse_args([
        "correct", "--image", "lab.jpg", "--original-label", "beaker",
        "--corrected-label", "烧杯", "--bbox", "10", "20", "30", "40",
        "--aliases", "烧杯,beaker", "--store", str(store_path),
    ])
    args.func(args)
    record = CorrectionStore(store_path).records()[0]
    assert record.status == "pending"

    args = parser.parse_args([
        "approve-correction", "--id", record.correction_id,
        "--reviewer", "张三", "--store", str(store_path),
    ])
    args.func(args)
    assert CorrectionStore(store_path).records()[0].status == "approved"

    args = parser.parse_args(["list-corrections", "--status", "approved", "--store", str(store_path)])
    args.func(args)
    output = capsys.readouterr().out
    assert record.correction_id in output
    assert "beaker -> 烧杯" in output

"""LabYoloDetector 运行时优化测试，不加载 Ultralytics、不跑 GPU。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab_yolo import LabYoloDetector


class _FakeTensor(list):
    def tolist(self):
        return list(self)


class _FakeBox:
    def __init__(self, class_id: int, confidence: float, bbox):
        self.cls = [class_id]
        self.conf = [confidence]
        self.xyxy = [_FakeTensor(bbox)]


class _FakeResult:
    def __init__(self, rows):
        self.names = {idx: row[0] for idx, row in enumerate(rows)}
        self.boxes = [_FakeBox(idx, row[1], row[2]) for idx, row in enumerate(rows)]


class _FakeModel:
    def __init__(self, rows):
        self.rows = rows
        self.predict_conf = None

    def predict(self, _image_path, conf, verbose):
        self.predict_conf = conf
        assert verbose is False
        return [_FakeResult(self.rows)]


def _write_thresholds(tmp_path: Path, classes=None, default=0.25) -> Path:
    path = tmp_path / "thresholds.json"
    path.write_text(json.dumps({"default": default, "classes": classes or {}}), encoding="utf-8")
    return path


def _detector(tmp_path: Path, rows, **kwargs):
    weights = tmp_path / "lab_yolo.pt"
    weights.write_bytes(b"fake")
    thresholds_path = kwargs.pop("thresholds_path", None) or _write_thresholds(tmp_path)
    queue_path = kwargs.pop("review_queue_path", tmp_path / "review_queue.jsonl")
    detector = LabYoloDetector(
        weights,
        thresholds_path=thresholds_path,
        review_queue_path=queue_path,
        **kwargs,
    )
    detector._model = _FakeModel(rows)
    return detector


def _queue_rows(path: Path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_same_class_nms_keeps_highest_confidence_and_queues_conflict(tmp_path):
    rows = [
        ("beaker", 0.80, [0, 0, 100, 100]),
        ("beaker", 0.90, [0, 0, 100, 100]),
    ]
    detector = _detector(tmp_path, rows)
    detections = detector.detect(tmp_path / "lab.jpg")
    assert len(detections) == 1
    assert detections[0]["label"] == "beaker"
    assert detections[0]["confidence"] == 0.9
    queued = _queue_rows(tmp_path / "review_queue.jsonl")
    assert len(queued) == 1
    assert queued[0]["reason"] == "duplicate_suppressed"
    assert queued[0]["confidence"] == 0.8


def test_nms_can_be_disabled(tmp_path):
    rows = [
        ("beaker", 0.80, [0, 0, 100, 100]),
        ("beaker", 0.90, [0, 0, 100, 100]),
    ]
    detector = _detector(tmp_path, rows, nms=False)
    assert len(detector.detect(tmp_path / "lab.jpg")) == 2
    assert _queue_rows(tmp_path / "review_queue.jsonl") == []


def test_generic_vessel_is_dropped_when_specific_glassware_is_more_confident(tmp_path):
    rows = [
        ("vessel", 0.70, [0, 0, 100, 100]),
        ("beaker", 0.80, [0, 0, 100, 100]),
    ]
    detector = _detector(tmp_path, rows)
    detections = detector.detect(tmp_path / "lab.jpg")
    assert [row["label"] for row in detections] == ["beaker"]
    queued = _queue_rows(tmp_path / "review_queue.jsonl")
    assert len(queued) == 1
    assert queued[0]["reason"] == "generic_vessel_suppressed"
    assert queued[0]["label"] == "vessel"


def test_generic_vessel_stays_when_specific_glassware_is_not_more_confident(tmp_path):
    rows = [
        ("vessel", 0.80, [0, 0, 100, 100]),
        ("beaker", 0.70, [0, 0, 100, 100]),
    ]
    detector = _detector(tmp_path, rows)
    assert {row["label"] for row in detector.detect(tmp_path / "lab.jpg")} == {"vessel", "beaker"}


def test_per_class_thresholds_and_default_for_unconfigured_class(tmp_path):
    thresholds_path = _write_thresholds(tmp_path, {"beaker": 0.8, "vessel": 0.4})
    rows = [
        ("beaker", 0.50, [0, 0, 100, 100]),
        ("vessel", 0.30, [0, 0, 100, 100]),
        ("test_tube", 0.30, [120, 0, 140, 80]),
    ]
    detector = _detector(tmp_path, rows, thresholds_path=thresholds_path)
    detections = detector.detect(tmp_path / "lab.jpg")
    assert [row["label"] for row in detections] == ["test_tube"]
    assert detector._model.predict_conf == 0.05
    queued = _queue_rows(tmp_path / "review_queue.jsonl")
    assert {row["label"] for row in queued} == {"beaker", "vessel"}
    assert {row["label"]: row["threshold"] for row in queued} == {"beaker": 0.8, "vessel": 0.4}


def test_environment_threshold_file_and_constructor_override(tmp_path, monkeypatch):
    thresholds_path = _write_thresholds(tmp_path, {"beaker": 0.9})
    monkeypatch.setenv("SAFETY_LAB_YOLO_THRESHOLDS", str(thresholds_path))
    weights = tmp_path / "lab_yolo.pt"
    weights.write_bytes(b"fake")
    rows = [("beaker", 0.80, [0, 0, 100, 100])]

    detector = LabYoloDetector(weights, review_queue_path=tmp_path / "env_queue.jsonl")
    detector._model = _FakeModel(rows)
    assert detector.detect(tmp_path / "lab.jpg") == []

    detector = LabYoloDetector(
        weights,
        thresholds={"beaker": 0.7},
        review_queue_path=tmp_path / "override_queue.jsonl",
    )
    detector._model = _FakeModel(rows)
    assert detector.detect(tmp_path / "lab.jpg")[0]["label"] == "beaker"


def test_review_queue_size_limit_and_disable(tmp_path):
    rows = [(f"beaker_{idx}", 0.10, [idx * 10, 0, idx * 10 + 5, 5]) for idx in range(10)]
    detector = _detector(tmp_path, rows, review_queue_max_bytes=350)
    assert detector.detect(tmp_path / "lab.jpg") == []
    queue_path = tmp_path / "review_queue.jsonl"
    assert queue_path.exists()
    assert 0 < queue_path.stat().st_size <= 350

    disabled = _detector(
        tmp_path,
        rows,
        review_queue=False,
        review_queue_path=tmp_path / "disabled_queue.jsonl",
    )
    assert disabled.detect(tmp_path / "lab.jpg") == []
    assert not (tmp_path / "disabled_queue.jsonl").exists()

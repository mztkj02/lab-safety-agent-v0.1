"""Engineering audit tests for the combined expert config (base90 + chemeq25).

These tests do not change the detector. They pin down:
- real combined weights load with class names matching the config allowlists;
- cross-branch same-label NMS;
- per-class threshold application after branch union;
- expert-route failure fallback to the single model.

Two strict xfails document known non-blocking engineering bugs found by the
audit (stale ``_error`` after a later success; hard overrides skipped on the
expert-success path). ``strict=True`` makes them fail loudly when fixed so the
marks get removed.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab_yolo import LabYoloDetector

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "models" / "lab_items_yolo.expert_router_chemeq25.json"
BASE_WEIGHTS = ROOT / "models" / "lab_items_yolo.pt"


class _FakeTensor(list):
    """Baseline detect() calls box.xyxy[0].tolist(); expert path only iterates."""

    def tolist(self):
        return list(self)


class _FakeBox:
    def __init__(self, cls_id: int, confidence: float, xyxy: list[float]):
        self.cls = [cls_id]
        self.conf = [confidence]
        self.xyxy = [_FakeTensor(xyxy)]


class _FakeResult:
    def __init__(self, rows):
        self.names = {idx: row[0] for idx, row in enumerate(rows)}
        self.boxes = [_FakeBox(idx, row[1], row[2]) for idx, row in enumerate(rows)]


class _FakeModel:
    """Accepts both the expert predict signature and the single-model signature."""

    def __init__(self, rows):
        self.rows = rows
        self.names = {idx: row[0] for idx, row in enumerate(rows)}
        self.calls = []

    def predict(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return [_FakeResult(self.rows)]


class _BoomModel:
    names = {}

    def predict(self, *args, **kwargs):
        raise RuntimeError("boom from branch")


def _thresholds(tmp_path: Path, classes=None, default=0.25) -> Path:
    path = tmp_path / "thresholds.json"
    path.write_text(json.dumps({"default": default, "classes": classes or {}}), encoding="utf-8")
    return path


def _make_detector(tmp_path: Path, monkeypatch, *, thresholds=None,
                   default=0.25, overrides=None) -> LabYoloDetector:
    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_ROUTER", "1")
    monkeypatch.delenv("SAFETY_LAB_YOLO_EXPERT_CONFIG", raising=False)
    weights = tmp_path / "weights.pt"
    weights.write_bytes(b"fake-weights")
    return LabYoloDetector(
        weights,
        thresholds_path=_thresholds(tmp_path, thresholds, default),
        review_queue=True,
        review_queue_path=tmp_path / "queue.jsonl",
        overrides={} if overrides is None else overrides,
    )


def _queue_reasons(tmp_path: Path) -> list[str]:
    path = tmp_path / "queue.jsonl"
    if not path.exists():
        return []
    return [json.loads(line)["reason"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_real_combined_weights_load_and_names_match_config(monkeypatch):
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    weights = [Path(spec["weights"]) for spec in config["branches"].values()]
    if not all(path.is_file() for path in weights) or not BASE_WEIGHTS.is_file():
        pytest.skip("combined expert weights are not present in this checkout")

    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_ROUTER", "1")
    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_CONFIG", str(CONFIG))
    detector = LabYoloDetector(BASE_WEIGHTS, review_queue=False, overrides={})
    models = detector._load_expert()

    assert set(models) == {"base90", "chemeq25"}
    for branch, spec in config["branches"].items():
        kind, model, classes, augment, resolution = models[branch]
        assert kind == "yolo"
        assert augment is False
        assert resolution == 640
        names = {str(v).strip().casefold() for v in model.names.values()}
        assert len(names) == len(spec["classes"])
        assert names == {str(v).strip().casefold() for v in spec["classes"]}
        assert classes == names


def test_cross_branch_same_label_duplicate_suppressed_keeps_higher(tmp_path, monkeypatch):
    detector = _make_detector(tmp_path, monkeypatch, thresholds={"beaker": 0.34})
    base = _FakeModel([("beaker", 0.90, [0, 0, 100, 100])])
    chemeq = _FakeModel([("beaker", 0.80, [2, 0, 102, 100])])
    detector._expert_models = {
        "base90": ("yolo", base, {"beaker"}, False, 640),
        "chemeq25": ("yolo", chemeq, {"beaker"}, False, 640),
    }
    monkeypatch.setattr(detector, "_load", lambda: SimpleNamespace(names={0: "beaker"}))

    detections = detector.detect(tmp_path / "frame.jpg")
    assert len(detections) == 1
    assert detections[0]["label"] == "beaker"
    assert detections[0]["confidence"] == 0.9
    assert detections[0]["source"] == "expert:base90"
    # both branch models are called at the same 0.05 floor, with config resolution
    assert base.calls[0][1]["conf"] == 0.05
    assert base.calls[0][1]["imgsz"] == 640
    assert chemeq.calls[0][1]["conf"] == 0.05
    assert chemeq.calls[0][1]["imgsz"] == 640
    assert "duplicate_suppressed" in _queue_reasons(tmp_path)


def test_cross_label_overlap_is_not_suppressed_by_class_aware_nms(tmp_path, monkeypatch):
    """Documented limitation: different labels on one object survive together."""
    detector = _make_detector(tmp_path, monkeypatch)
    base = _FakeModel([("beaker", 0.90, [0, 0, 100, 100])])
    chemeq = _FakeModel([("conical_flask", 0.80, [0, 0, 100, 100])])
    detector._expert_models = {
        "base90": ("yolo", base, {"beaker"}, False, 640),
        "chemeq25": ("yolo", chemeq, {"conical_flask"}, False, 640),
    }
    monkeypatch.setattr(detector, "_load", lambda: SimpleNamespace(names={0: "beaker", 1: "conical_flask"}))

    detections = detector.detect(tmp_path / "frame.jpg")
    assert {d["label"] for d in detections} == {"beaker", "conical_flask"}
    assert len(detections) == 2


def test_thresholds_apply_after_branch_union_and_unconfigured_uses_default(tmp_path, monkeypatch):
    detector = _make_detector(tmp_path, monkeypatch,
                              thresholds={"beaker": 0.8, "test_tube": 0.3}, default=0.25)
    base = _FakeModel([
        ("beaker", 0.79, [0, 0, 100, 100]),       # below beaker threshold .8
        ("calorimeter", 0.31, [200, 200, 260, 260]),  # no class override -> default .25 -> pass
    ])
    chemeq = _FakeModel([
        ("beaker", 0.81, [10, 0, 110, 100]),      # above threshold -> wins over the below-threshold base box
        ("test_tube", 0.29, [300, 0, 350, 50]),   # below test_tube threshold .3
    ])
    detector._expert_models = {
        "base90": ("yolo", base, {"beaker", "calorimeter"}, False, 640),
        "chemeq25": ("yolo", chemeq, {"beaker", "test_tube"}, False, 640),
    }
    monkeypatch.setattr(detector, "_load", lambda: SimpleNamespace(names={0: "beaker"}))

    detections = detector.detect(tmp_path / "frame.jpg")
    by_label = {d["label"]: d for d in detections}
    assert set(by_label) == {"beaker", "calorimeter"}
    assert by_label["beaker"]["source"] == "expert:chemeq25"
    assert by_label["calorimeter"]["source"] == "expert:base90"
    # Below-threshold boxes from both branches are reviewed, not silently dropped.
    queued = [json.loads(line) for line in (tmp_path / "queue.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    below = {row["label"]: row["threshold"] for row in queued if row["reason"] == "below_threshold"}
    assert below == {"beaker": 0.8, "test_tube": 0.3}


def test_fallback_missing_expert_config_returns_single_model_detections(tmp_path, monkeypatch):
    detector = _make_detector(tmp_path, monkeypatch)
    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_CONFIG", str(tmp_path / "missing_config.json"))
    base = _FakeModel([("beaker", 0.90, [0, 0, 50, 50])])
    monkeypatch.setattr(detector, "_load", lambda: base)

    detections = detector.detect(tmp_path / "frame.jpg")
    assert len(detections) == 1
    assert detections[0]["label"] == "beaker"
    assert detections[0]["source"] == "yolo"
    assert "专家路由失败，已回退单模型" in detector.error


def test_fallback_on_branch_inference_error_discards_partial_expert_and_uses_base(tmp_path, monkeypatch):
    detector = _make_detector(tmp_path, monkeypatch)
    detector._expert_models = {
        "base90": ("yolo", _BoomModel(), {"beaker"}, False, 640),
        "chemeq25": ("yolo", _FakeModel([("beaker", 0.95, [0, 0, 60, 60])]), {"beaker"}, False, 640),
    }
    base = _FakeModel([("beaker", 0.72, [10, 10, 70, 70])])
    monkeypatch.setattr(detector, "_load", lambda: base)

    detections = detector.detect(tmp_path / "frame.jpg")
    assert len(detections) == 1
    assert detections[0]["source"] == "yolo"
    assert detections[0]["confidence"] == 0.72
    assert "已回退单模型" in detector.error


@pytest.mark.xfail(strict=True, reason="LabYoloDetector._error is never cleared after a later successful expert call")
def test_error_is_cleared_after_successful_expert_retry(tmp_path, monkeypatch):
    detector = _make_detector(tmp_path, monkeypatch)
    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_CONFIG", str(tmp_path / "missing_config.json"))
    base = _FakeModel([("beaker", 0.90, [0, 0, 50, 50])])
    monkeypatch.setattr(detector, "_load", lambda: base)
    detector.detect(tmp_path / "frame.jpg")
    assert detector.error != ""

    good = _FakeModel([("beaker", 0.90, [0, 0, 50, 50])])
    detector._expert_models = {"base90": ("yolo", good, {"beaker"}, False, 640)}
    out = detector.detect(tmp_path / "frame.jpg")
    assert out and out[0]["source"] == "expert:base90"
    assert detector.error == ""


@pytest.mark.xfail(strict=True, reason="expert success path never calls apply_override; hard overrides only work on the single-model path")
def test_hard_override_is_applied_on_expert_success_path(tmp_path, monkeypatch):
    detector = _make_detector(tmp_path, monkeypatch, overrides={"beaker": "conical_flask"})
    base = _FakeModel([("beaker", 0.90, [0, 0, 100, 100])])
    detector._expert_models = {"base90": ("yolo", base, {"beaker"}, False, 640)}
    monkeypatch.setattr(detector, "_load", lambda: SimpleNamespace(names={0: "beaker"}))

    out = detector.detect(tmp_path / "frame.jpg")
    assert out and out[0]["label"] == "conical_flask"

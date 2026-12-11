"""逐类阈值校准纯逻辑测试；不加载 YOLO、不访问数据集。"""
from __future__ import annotations

from pathlib import Path

import pytest

from calibrate_yolo_thresholds import (
    DEFAULT_THRESHOLD,
    ImageRecord,
    Prediction,
    Target,
    average_precision,
    decide_update,
    list_images,
    load_targets,
    match_predictions,
    metrics_at,
    recommend_threshold,
    resolve_dataset_paths,
)


def _predictions(tp_high: int, tp_low: int, fp_high: int, fp_low: int):
    rows = [(0.9, True)] * tp_high
    rows += [(0.2, True)] * tp_low
    rows += [(0.3, False)] * fp_high
    rows += [(0.2, False)] * fp_low
    return rows


def test_matching_ap_and_threshold_metrics():
    record = ImageRecord(
        path=Path("val.jpg"),
        shape=(100, 100),
        targets=[Target(0, (0, 0, 10, 10))],
        predictions=[
            Prediction(0, 0.9, (0, 0, 10, 10)),
            Prediction(0, 0.8, (20, 20, 30, 30)),
        ],
    )
    matched, gt_counts = match_predictions([record])
    assert gt_counts[0] == 1
    assert matched[0] == [(0.9, True), (0.8, False)]
    assert average_precision(matched[0], 1) == 1.0
    metrics = metrics_at(matched[0], 1, DEFAULT_THRESHOLD)
    assert (metrics.tp, metrics.fp, metrics.fn) == (1, 1, 0)
    assert metrics.precision == 0.5
    assert metrics.recall == 1.0
    assert metrics.f1 == pytest.approx(2 / 3)


def test_ap_uses_precision_envelope_after_early_false_positive():
    assert average_precision([(0.9, False), (0.8, True)], 1) == pytest.approx(0.5)
    assert average_precision([], 1) == 0.0
    assert average_precision([(0.9, True)], 0) is None


def test_recommend_threshold_accepts_clear_f1_gain():
    predictions = _predictions(tp_high=75, tp_low=0, fp_high=25, fp_low=5)
    result = recommend_threshold(predictions, gt_count=100)
    assert result["eligible"] is True
    assert result["threshold"] > DEFAULT_THRESHOLD
    assert result["metrics"].f1 > metrics_at(predictions, 100, DEFAULT_THRESHOLD).f1 + 0.01


def test_recommend_threshold_rejects_large_precision_drop():
    predictions = _predictions(tp_high=50, tp_low=30, fp_high=0, fp_low=50)
    baseline = metrics_at(predictions, 100, DEFAULT_THRESHOLD)
    lower = metrics_at(predictions, 100, 0.05)
    assert lower.f1 > baseline.f1 + 0.01
    assert lower.precision < baseline.precision - 0.02
    result = recommend_threshold(predictions, gt_count=100)
    assert result["eligible"] is False
    assert result["threshold"] == DEFAULT_THRESHOLD


def test_recommend_threshold_keeps_default_for_small_val_class():
    result = recommend_threshold([(0.9, True)] * 5, gt_count=5)
    assert result["eligible"] is False
    assert result["threshold"] == DEFAULT_THRESHOLD
    assert "样本不足" in result["reason"]


def test_update_requires_clear_aggregate_gain():
    baseline = {"precision": 0.8, "recall": 0.8, "f1": 0.8}
    tiny_gain = {"precision": 0.8, "recall": 0.802, "f1": 0.8005}
    accepted, reason = decide_update(baseline, tiny_gain, {"beaker": 0.3})
    assert accepted is False
    assert "未达到" in reason

    clear_gain = {"precision": 0.81, "recall": 0.81, "f1": 0.81}
    accepted, reason = decide_update(baseline, clear_gain, {"beaker": 0.3})
    assert accepted is True
    assert "F1" in reason


def test_val_path_resolution_handles_dataset_directory_name(tmp_path):
    root = tmp_path / "unified_v3_balanced"
    (root / "images" / "val").mkdir(parents=True)
    data = root / "data.yaml"
    data.write_text(
        "path: unified_v3_balanced\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/test\n"
        "names: [beaker]\n",
        encoding="utf-8",
    )
    resolved = resolve_dataset_paths(data)
    assert resolved["val"] == root / "images" / "val"
    assert resolved["labels"] == root / "labels" / "val"


def test_val_path_resolution_rejects_test_reuse(tmp_path):
    root = tmp_path / "dataset"
    (root / "images" / "val").mkdir(parents=True)
    data = root / "data.yaml"
    data.write_text(
        "path: .\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/val\n"
        "names: [beaker]\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="val 不能与 test"):
        resolve_dataset_paths(data)


def test_list_images_ignores_npy_cache(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"")
    (tmp_path / "b.png").write_bytes(b"")
    (tmp_path / "a.npy").write_bytes(b"")
    assert [path.name for path in list_images(tmp_path)] == ["a.jpg", "b.png"]


def test_load_targets_converts_normalized_xywh(tmp_path):
    label = tmp_path / "sample.txt"
    label.write_text("0 0.5 0.5 0.4 0.2\n", encoding="utf-8")
    targets = load_targets(label, (200, 100), 1)
    assert targets == [Target(0, (30.0, 80.0, 70.0, 120.0))]

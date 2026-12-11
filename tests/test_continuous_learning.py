"""持续学习闭环测试：人工纠错 -> approved 硬映射 -> YOLO 增量导出。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from continuous_learning import (
    CorrectionRecord,
    CorrectionStore,
    apply_override,
    export_yolo_dataset,
    load_hard_overrides,
)
from finetune_lab_yolo import metrics_not_declined, resolve_test_data


@pytest.fixture()
def store(tmp_path):
    return CorrectionStore(tmp_path / "memory" / "yolo_corrections.json")


def test_correction_record_persists_required_fields(store):
    record = store.record(
        "images/lab.jpg",
        "beaker",
        "烧杯",
        [10, 20, 30, 40],
        reviewer="张三",
        aliases=["烧杯"],
    )
    loaded = CorrectionStore(store.path).records()[0]
    assert loaded.correction_id == record.correction_id
    assert loaded.image_path == "images/lab.jpg"
    assert loaded.original_label == "beaker"
    assert loaded.corrected_label == "烧杯"
    assert loaded.bbox == [10.0, 20.0, 30.0, 40.0]
    assert loaded.reviewer == "张三"
    assert loaded.timestamp
    assert loaded.status == "pending"


def test_only_approved_with_reviewer_activates_override(store):
    record = store.record("a.jpg", "beaker", "烧杯", [1, 2, 3, 4])
    assert load_hard_overrides(store).mapping == {}

    with pytest.raises(ValueError):
        store.approve(record.correction_id, "")
    store.approve(record.correction_id, "李四")
    assert apply_override("beaker", load_hard_overrides(store)) == "烧杯"

    # 直接改 JSON 也不能绕过“人工确认人”门控。
    unconfirmed = CorrectionRecord(
        image_path="b.jpg", original_label="flask", corrected_label="锥形瓶",
        bbox=[1, 2, 3, 4], status="approved", reviewer="",
    )
    assert load_hard_overrides([unconfirmed]).mapping == {}


def test_alias_override_is_case_insensitive_and_conflicts_are_dropped(store):
    first = store.record("a.jpg", "beaker", "烧杯", [1, 2, 3, 4], aliases=["烧杯"])
    second = store.record("b.jpg", "flask", "锥形瓶", [1, 2, 3, 4], aliases=["common"])
    third = store.record("c.jpg", "tube", "试管", [1, 2, 3, 4], aliases=["common"])
    for record in (first, second, third):
        store.approve(record.correction_id, "王五")

    overrides = load_hard_overrides(store)
    assert apply_override("  BEAKER  ", overrides) == "烧杯"
    assert apply_override("烧杯", overrides) == "烧杯"
    assert apply_override("flask", overrides) == "锥形瓶"
    assert "common" not in overrides.mapping


def test_export_yolo_format_and_approved_filter(tmp_path, store):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 80), "white").save(image)
    approved = store.record(str(image), "beaker", "烧杯", [10, 10, 40, 40])
    store.approve(approved.correction_id, "张三")
    store.record(str(image), "flask", "锥形瓶", [50, 10, 90, 40])  # pending 不导出

    out = tmp_path / "yolo"
    result = export_yolo_dataset(store, out, class_names=["person", "烧杯"])
    assert result["images"] == 1
    assert result["annotations"] == 1
    assert result["classes"] == ["person", "烧杯"]

    labels = list((out / "labels" / "train").glob("*.txt"))
    images = list((out / "images" / "train").glob("*.jpg"))
    assert len(labels) == len(images) == 1
    assert labels[0].read_text(encoding="utf-8").strip() == "1 0.250000 0.312500 0.300000 0.375000"
    yaml_text = (out / "data.yaml").read_text(encoding="utf-8")
    assert "train: images/train" in yaml_text
    assert '0: "person"' in yaml_text
    assert '1: "烧杯"' in yaml_text
    assert (out / "classes.txt").read_text(encoding="utf-8").splitlines() == ["person", "烧杯"]


def test_export_rejects_when_nothing_is_approved(tmp_path, store):
    store.record("a.jpg", "beaker", "烧杯", [1, 2, 3, 4])
    with pytest.raises(ValueError, match="没有已批准"):
        export_yolo_dataset(store, tmp_path / "yolo")


def test_export_rejects_bbox_outside_image(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (20, 20), "white").save(image)
    record = CorrectionRecord(
        image_path=str(image), original_label="beaker", corrected_label="烧杯",
        bbox=[0, 0, 30, 10], status="approved", reviewer="张三",
    )
    with pytest.raises(ValueError, match="超出图片范围"):
        export_yolo_dataset([record], tmp_path / "yolo")


def test_finetune_gate_rejects_any_key_metric_decline():
    baseline = {"map50_95": 0.5, "map50": 0.7, "precision": 0.6, "recall": 0.8}
    assert metrics_not_declined(baseline, dict(baseline))[0] is True
    worse = dict(baseline, recall=0.79)
    accepted, reason = metrics_not_declined(baseline, worse)
    assert accepted is False
    assert "recall 下降" in reason
    assert metrics_not_declined(baseline, dict(baseline, map50_95=None))[0] is False


def test_independent_test_returns_yaml_and_cannot_reuse_train_directory(tmp_path):
    data = tmp_path / "data.yaml"
    data.write_text(
        "path: .\ntrain: train/images\nval: val/images\ntest: test/images\nnames:\n  0: beaker\n",
        encoding="utf-8",
    )
    for name in ("train", "val", "test"):
        (tmp_path / name / "images").mkdir(parents=True)
    assert resolve_test_data(data) == data

    separate_test = tmp_path / "test.yaml"
    separate_test.write_text(
        "path: .\ntest: test/images\nnames:\n  0: beaker\n",
        encoding="utf-8",
    )
    assert resolve_test_data(data, separate_test) == separate_test

    data.write_text(
        "path: .\ntrain: train/images\nval: val/images\ntest: train/images\nnames:\n  0: beaker\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="不能与 train"):
        resolve_test_data(data)


def test_independent_test_yaml_must_define_test_split(tmp_path):
    data = tmp_path / "data.yaml"
    data.write_text(
        "path: .\ntrain: train/images\nval: val/images\nnames:\n  0: beaker\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="必须设置 test"):
        resolve_test_data(data)


def test_store_file_is_valid_json(store):
    store.record("a.jpg", "beaker", "烧杯", [1, 2, 3, 4])
    payload = json.loads(store.path.read_text(encoding="utf-8"))
    assert payload["version"] == 1
    assert len(payload["corrections"]) == 1

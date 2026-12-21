"""W3-BR-01 回归：导出的 data.yaml 在非输出目录 cwd 下也必须能找到 images/train。"""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from continuous_learning import CorrectionRecord, export_yolo_dataset


def test_export_data_yaml_train_resolves_from_other_cwd(tmp_path, monkeypatch):
    pytest.importorskip("ultralytics")
    from ultralytics.data.utils import check_det_dataset

    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 80), "white").save(image)
    record = CorrectionRecord(
        image_path=str(image),
        original_label="bottle",
        corrected_label="bottle",
        bbox=[10, 10, 40, 40],
        status="approved",
        reviewer="reviewer",
    )
    out = tmp_path / "dataset" / "yolo_corrections"
    result = export_yolo_dataset([record], out, class_names=["bottle"])

    # 模拟用户按脚本默认的 cwd（项目根等任意非输出目录）启动训练/校验。
    other_cwd = tmp_path / "some_other_cwd"
    other_cwd.mkdir()
    monkeypatch.chdir(other_cwd)

    info = check_det_dataset(str(result["data_yaml"]))
    assert Path(info["train"]).resolve() == (out / "images" / "train").resolve()
    assert Path(info["val"]).resolve() == (out / "images" / "train").resolve()

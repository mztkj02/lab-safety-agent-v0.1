"""Regression tests for W3-LAB-01 / W3-LAB-02 (r896 P0 fixes).

W3-LAB-01: Chinese aliases must not match a longer, different chemical name
(e.g. 无水硫酸铜 -> 硫酸, 丙酮酸 -> 丙酮, 乙醇胺 -> 乙醇).
W3-LAB-02: A VLM self-reported reagent name is not an inventory confirmation,
even when the evidence mentions a generic bottle and the inventory has that
name. Only a local OCR label can confirm a reagent here and link inventory_id.
"""
import json
import sys
import types
from pathlib import Path

import pytest
from PIL import Image

from lab_items import LabItemRecognizer, _alias_hit

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "knowledge" / "lab_items_taxonomy.json"


class _FakeLLM:
    is_simulated = False

    def __init__(self, items=None):
        self.items = items or []
        self.calls = 0

    def analyze_images(self, prompt, image_paths, task="perception"):
        self.calls += 1
        assert task == "lab_inventory"
        return {"items": self.items}


def _image(tmp_path):
    path = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(path)
    return path


def _inventory(tmp_path):
    path = tmp_path / "inventory.json"
    path.write_text(json.dumps({"items": [{
        "item_id": "item_001", "name": "乙醇", "aliases": ["酒精", "ethanol"],
        "hazard_class": "flammable",
    }]}, ensure_ascii=False), encoding="utf-8")
    return path


def _label_box(x1, y1, x2, y2):
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def _install_fake_ocr(monkeypatch, rows):
    class _FakeRapidOCR:
        def __call__(self, _path):
            return rows, 0.01

    fake_module = types.ModuleType("rapidocr_onnxruntime")
    fake_module.RapidOCR = _FakeRapidOCR
    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime", fake_module)


@pytest.mark.parametrize(("text", "alias"), [
    ("无水硫酸铜 CuSO4", "硫酸"),
    ("无水硫酸铜", "硫酸"),
    ("丙酮酸", "丙酮"),
    ("乙醇胺", "乙醇"),
    ("硫酸铜溶液", "硫酸"),
    ("酒精灯", "酒精"),
    ("磷酸缓冲液", "磷酸"),
])
def test_chinese_alias_rejects_longer_different_chemical_name(text, alias):
    assert _alias_hit(text, alias) is False


@pytest.mark.parametrize(("text", "alias"), [
    ("无水乙醇", "乙醇"),
    ("乙醇（95%）", "乙醇"),
    ("乙醇溶液", "乙醇"),
    ("稀盐酸", "盐酸"),
    ("高锰酸钾标准溶液", "高锰酸钾"),
    ("医用酒精", "酒精"),
    ("Ethanol 99.5%", "ethanol"),
])
def test_chinese_alias_still_accepts_legit_labels_and_qualifiers(text, alias):
    assert _alias_hit(text, alias) is True


def test_canonical_reagent_does_not_map_other_chemicals_by_substring():
    recognizer = LabItemRecognizer(_FakeLLM(), TAXONOMY, None, use_ocr=False)
    assert recognizer._canonical_reagent("无水硫酸铜") is None
    assert recognizer._canonical_reagent("丙酮酸") is None
    assert recognizer._canonical_reagent("乙醇胺") is None
    # Legit forms of the taxonomy reagent must still resolve.
    assert recognizer._canonical_reagent("无水乙醇")["name"] == "乙醇"
    assert recognizer._canonical_reagent("稀盐酸")["name"] == "盐酸"


def test_ocr_does_not_confirm_copper_sulfate_as_sulfuric_acid(tmp_path, monkeypatch):
    image = _image(tmp_path)
    _install_fake_ocr(monkeypatch, [
        (_label_box(0, 0, 60, 20), "无水硫酸铜 CuSO4", 0.96),
    ])
    recognizer = LabItemRecognizer(_FakeLLM([]), TAXONOMY, None, use_ocr=True)
    items, note = recognizer.recognize(image)
    assert items == []
    assert "确认 0 个" in note


def test_ocr_still_confirms_ethanol_and_links_inventory(tmp_path, monkeypatch):
    image = _image(tmp_path)
    _install_fake_ocr(monkeypatch, [
        (_label_box(0, 0, 60, 20), "Ethanol 99.5%", 0.96),
    ])
    recognizer = LabItemRecognizer(_FakeLLM([]), TAXONOMY, _inventory(tmp_path), use_ocr=True)
    items, _ = recognizer.recognize(image)
    assert len(items) == 1
    assert items[0].name == "乙醇"
    assert items[0].source == "ocr_label"
    assert items[0].inventory_id == "item_001"


def test_vlm_container_cue_does_not_confirm_reagent_from_inventory(tmp_path):
    llm = _FakeLLM([{
        "name": "乙醇", "category": "试剂", "confidence": 0.91,
        "evidence": "台面上有一个透明玻璃瓶", "label_text": "",
        "bbox_xyxy": [10, 10, 40, 40],
    }])
    recognizer = LabItemRecognizer(
        llm, TAXONOMY, _inventory(tmp_path), use_ocr=False,
    )
    items, _ = recognizer.recognize(_image(tmp_path))
    assert len(items) == 1
    item = items[0]
    assert item.name == "未确认试剂"
    assert item.source == "vlm_unconfirmed"
    assert item.inventory_id == ""
    assert item.label_text == ""  # never fabricated from the inventory name
    assert "未经" in item.uncertainty


@pytest.mark.parametrize("vlm_label", ["", "Ethanol"])
def test_vlm_self_reported_label_is_not_confirmation(tmp_path, vlm_label):
    llm = _FakeLLM([{
        "name": "乙醇", "category": "试剂", "confidence": 0.95,
        "evidence": "瓶身标签清晰可见", "label_text": vlm_label,
        "bbox_xyxy": [10, 10, 40, 40],
    }])
    recognizer = LabItemRecognizer(
        llm, TAXONOMY, _inventory(tmp_path), use_ocr=False,
    )
    items, _ = recognizer.recognize(_image(tmp_path))
    assert len(items) == 1
    item = items[0]
    assert item.name == "未确认试剂"
    assert "vlm_unconfirmed" in item.source
    assert item.inventory_id == ""
    # VLM text may be retained as an observation, but it must not link/confirm.
    assert item.label_text == vlm_label

"""实验室物品识别单元测试。"""
import json
import sys
import types
from pathlib import Path

import pytest
from PIL import Image

from chemical_phase import merge_frame_states, render_prompt_block as render_process_block
from lab_items import LabItem, LabItemRecognizer, merge_frame_items, render_prompt_block
from llm import MockLLM
from pipeline import SafetyAnalysisPipeline


class _FakeLLM:
    is_simulated = False

    def __init__(self, items):
        self.items = items
        self.calls = 0

    def analyze_images(self, prompt, image_paths, task="perception"):
        self.calls += 1
        assert task == "lab_inventory"
        return {"items": self.items}


def _taxonomy(tmp_path):
    data = {
        "categories": ["玻璃与塑料器皿", "其他仪器"],
        "instruments": [
            {"name": "烧杯", "aliases": ["beaker"], "category": "玻璃与塑料器皿"},
            {"name": "试管", "aliases": ["test tube"], "category": "玻璃与塑料器皿"},
        ],
        "reagents": [
            {"name": "乙醇", "aliases": ["乙醇", "酒精", "ethanol"], "hazard_class": "flammable"},
        ],
        "safety_rules": ["不得猜测试剂名称"],
    }
    p = tmp_path / "taxonomy.json"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


def _inventory(tmp_path):
    p = tmp_path / "inventory.json"
    p.write_text(json.dumps({"items": [{
        "item_id": "item_001", "name": "乙醇", "aliases": ["酒精", "ethanol"],
        "hazard_class": "flammable",
    }]}, ensure_ascii=False), encoding="utf-8")
    return p


def test_taxonomy_has_broad_instrument_coverage(project_root):
    data = json.loads((project_root / "knowledge" / "lab_items_taxonomy.json").read_text(encoding="utf-8"))
    assert len(data["instruments"]) >= 100
    assert len(data["reagents"]) <= 20
    names = [x["name"] for x in data["instruments"]]
    assert len(names) == len(set(names))


def test_vlm_instruments_and_reagent_safety_gate(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (32, 32), "white").save(image)
    llm = _FakeLLM([
        {"name": "beaker", "category": "玻璃与塑料器皿", "confidence": 0.92, "evidence": "透明烧杯"},
        {"name": "奇怪设备", "category": "", "confidence": 0.7, "evidence": "方形带旋钮"},
        {"name": "乙醇", "category": "试剂", "confidence": 0.95, "label_text": "Ethanol"},
    ])
    recognizer = LabItemRecognizer(llm, _taxonomy(tmp_path), None, use_ocr=False)
    items, note = recognizer.recognize(image)
    by_name = {x.name: x for x in items}
    assert by_name["烧杯"].category == "玻璃与塑料器皿"
    assert by_name["奇怪设备"].category == "其他仪器"
    # VLM 自报标签不足以确认试剂；没有 OCR/登记表命中时必须降级。
    assert by_name["未确认试剂"].source == "vlm_unconfirmed"
    assert "未经" in by_name["未确认试剂"].uncertainty
    assert "视觉模型" in note


def test_ocr_label_confirms_reagent(tmp_path, monkeypatch):
    image = tmp_path / "label.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeRapidOCR:
        def __call__(self, _path):
            return [([[0, 0], [50, 0], [50, 20], [0, 20]], "Ethanol 99.5%", 0.96)], 0.01

    fake_module = types.ModuleType("rapidocr_onnxruntime")
    fake_module.RapidOCR = _FakeRapidOCR
    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime", fake_module)

    recognizer = LabItemRecognizer(_FakeLLM([]), _taxonomy(tmp_path), _inventory(tmp_path), use_ocr=True)
    items, note = recognizer.recognize(image)
    assert len(items) == 1
    assert items[0].name == "乙醇"
    assert items[0].source == "ocr_label"
    assert items[0].inventory_id == "item_001"
    assert "Ethanol" in items[0].label_text
    assert "OCR 完成" in note


def test_merge_frame_items_aggregates_sources():
    a = LabItem(name="烧杯", category="玻璃与塑料器皿", confidence=0.8, location="左侧", source_images=["f1"])
    b = LabItem(name="烧杯", category="玻璃与塑料器皿", confidence=0.9, location="右侧", source_images=["f2"])
    merged = merge_frame_items([("f1.jpg", [a]), ("f2.jpg", [b])])
    assert len(merged) == 1
    assert merged[0]["confidence"] == 0.9
    assert merged[0]["frames_seen"] == 2
    assert set(merged[0]["source_images"]) == {"f1.jpg", "f2.jpg"}


def test_prompt_block_warns_about_unidentified_reagent():
    items = [
        LabItem(name="烧杯", category="玻璃与塑料器皿", confidence=0.9),
        LabItem(name="未确认试剂", category="试剂", confidence=0.5, uncertainty="标签遮挡"),
    ]
    block = render_prompt_block(items)
    assert "烧杯" in block
    assert "未确认试剂" in block
    assert "不要猜测" in block
    assert "reagent_management" in block
    assert "标签确实缺失、脱落或无法辨认" in block


def test_yolo_detections_merge_into_lab_items(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [
                {"label": "beaker", "confidence": 0.9, "bbox_xyxy": [10, 10, 40, 40]},
                {"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [50, 50, 80, 80]},
            ]

    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=False, yolo_detector=_FakeYolo()
    )
    items, note = recognizer.recognize(image)
    by_name = {x.name: x for x in items}
    assert by_name["烧杯"].source == "yolo"
    assert by_name["烧杯"].bbox_xyxy == [10.0, 10.0, 40.0, 40.0]
    assert by_name["未确认试剂"].source == "yolo"
    assert "YOLO" in note


def test_process_states_merge_and_prompt():
    rows = [
        ("f1.jpg", [{"phase": "Homo", "confidence": 0.8, "bbox_xyxy": [1, 2, 3, 4]}]),
        ("f2.jpg", [{"phase": "Homo", "confidence": 0.9, "bbox_xyxy": [2, 3, 4, 5]}, {"phase": "Solid", "confidence": 0.7}]),
    ]
    merged = merge_frame_states(rows)
    assert merged[0]["phase"] == "Homo"
    assert merged[0]["confidence"] == 0.9
    assert merged[0]["frames_seen"] == 2
    block = render_process_block(merged)
    assert "不是试剂名称" in block
    assert "Homo" in block and "Solid" in block


def test_mock_pipeline_has_lab_item_fields(tmp_path, project_root):
    image = project_root / "data" / "synth" / "synth_flammable_near_heat_01.jpg"
    if not image.exists():
        pytest.skip("缺少样例图")
    pipeline = SafetyAnalysisPipeline(
        project_root=project_root,
        strategy_path=project_root / "configs" / "strategy_current.json",
        force_mock=True,
    )
    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")
    data = report.to_dict()
    assert data["lab_items"] == []
    assert "模拟模式" in data["lab_items_note"]
    assert data["process_states"] == []
    assert data["summary"]["lab_item_count"] == 0
    assert data["summary"]["process_state_count"] == 0


def test_mock_llm_lab_inventory_is_empty():
    llm = MockLLM()
    assert llm.analyze_images("x", [Path("a.jpg")], task="lab_inventory")["items"] == []

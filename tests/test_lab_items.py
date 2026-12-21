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
            {"name": "丙酮", "aliases": ["丙酮", "acetone"], "hazard_class": "flammable"},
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


def _install_fake_ocr(monkeypatch, rows):
    class _FakeRapidOCR:
        def __call__(self, _path):
            return rows, 0.01

    fake_module = types.ModuleType("rapidocr_onnxruntime")
    fake_module.RapidOCR = _FakeRapidOCR
    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime", fake_module)


def _label_box(x1, y1, x2, y2):
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def test_taxonomy_has_broad_instrument_coverage(project_root):
    data = json.loads((project_root / "knowledge" / "lab_items_taxonomy.json").read_text(encoding="utf-8"))
    assert len(data["instruments"]) >= 100
    assert len(data["reagents"]) <= 20
    names = [x["name"] for x in data["instruments"]]
    assert len(names) == len(set(names))


def test_chemeq25_labels_map_to_runtime_taxonomy(project_root):
    recognizer = LabItemRecognizer(
        MockLLM(), project_root / "knowledge" / "lab_items_taxonomy.json", None, use_ocr=False,
    )
    labels = [
        "beaker", "buchner_funnel", "burette_stand", "calorimeter", "conical_flask",
        "funnel", "glass_rod", "measuring_cylinder", "mechanical_balance_scale",
        "nessler_reagent_bottle", "pipette", "porcelain_mortar_pestle", "precision_weight_scale",
        "reagent_bottle", "round_bottom_flask_borosilicate_glass_1_neck",
        "round_bottom_flask_borosilicate_glass_2_neck", "round_bottom_flask_borosilicate_glass_3_neck",
        "separating_funnel", "spirit_lamp", "testtube_holder", "test_tube", "volumetric_flask",
        "volumetric_pipet", "wash_bottle", "weighing_bottle",
    ]
    missing = [label for label in labels if recognizer._canonical_instrument(label) is None]
    assert missing == []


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


def test_yolo_vlm_geometry_merge_preserves_same_name_instances(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [
                {"label": "beaker", "confidence": 0.8, "bbox_xyxy": [5, 5, 35, 45]},
                {"label": "beaker", "confidence": 0.8, "bbox_xyxy": [60, 5, 90, 45]},
            ]

    llm = _FakeLLM([
        {"name": "烧杯", "category": "玻璃与塑料器皿", "confidence": 0.9, "bbox_xyxy": [6, 6, 34, 44]},
        {"name": "烧杯", "category": "玻璃与塑料器皿", "confidence": 0.9, "bbox_xyxy": [61, 6, 89, 44]},
    ])
    recognizer = LabItemRecognizer(
        llm, _taxonomy(tmp_path), None, use_ocr=False, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    assert len(items) == 2
    assert {tuple(item.bbox_xyxy) for item in items} == {(5.0, 5.0, 35.0, 45.0), (60.0, 5.0, 90.0, 45.0)}
    assert all(item.source == "yolo+vlm" for item in items)
    assert len({item.instance_id for item in items}) == 2


def test_ocr_labels_link_to_multiple_containers_without_collapse(tmp_path, monkeypatch):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [
                {"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [10, 10, 40, 60]},
                {"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [60, 10, 90, 60]},
            ]

    _install_fake_ocr(monkeypatch, [
        (_label_box(15, 20, 35, 30), "Ethanol 99.5%", 0.96),
        (_label_box(65, 20, 85, 30), "Ethanol 95%", 0.94),
    ])
    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=True, yolo_detector=_FakeYolo()
    )
    items, note = recognizer.recognize(image)
    assert len(items) == 2
    assert {item.name for item in items} == {"乙醇"}
    assert {tuple(item.bbox_xyxy) for item in items} == {(10.0, 10.0, 40.0, 60.0), (60.0, 10.0, 90.0, 60.0)}
    assert {item.label_text for item in items} == {"Ethanol 99.5%", "Ethanol 95%"}
    assert all(item.source == "ocr_label" for item in items)
    assert all(item.to_dict()["id"] == item.instance_id for item in items)
    assert len({item.instance_id for item in items}) == 2
    assert "2 个试剂标签" in note


def test_occluded_containers_keep_distinct_geometry_and_labels(tmp_path, monkeypatch):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [
                {"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [10, 10, 55, 60]},
                {"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [40, 10, 85, 60]},
            ]

    _install_fake_ocr(monkeypatch, [
        (_label_box(15, 20, 30, 30), "Ethanol", 0.96),
        (_label_box(65, 20, 80, 30), "Acetone", 0.94),
    ])
    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=True, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    by_name = {item.name: item for item in items}
    assert len(items) == 2
    assert by_name["乙醇"].bbox_xyxy == [10.0, 10.0, 55.0, 60.0]
    assert by_name["丙酮"].bbox_xyxy == [40.0, 10.0, 85.0, 60.0]


def test_ocr_label_uses_nearest_containing_container(tmp_path, monkeypatch):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [
                {"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [10, 10, 50, 50]},
                {"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [35, 10, 75, 50]},
            ]

    _install_fake_ocr(monkeypatch, [(_label_box(40, 20, 46, 26), "Ethanol", 0.96)])
    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=True, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    by_name = {item.name: item for item in items}
    assert len(items) == 2
    assert by_name["乙醇"].bbox_xyxy == [35.0, 10.0, 75.0, 50.0]
    assert by_name["未确认试剂"].bbox_xyxy == [10.0, 10.0, 50.0, 50.0]


def test_unlinked_ocr_label_remains_independent(tmp_path, monkeypatch):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [{"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [10, 10, 40, 40]}]

    _install_fake_ocr(monkeypatch, [(_label_box(70, 70, 90, 90), "Ethanol", 0.96)])
    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=True, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    assert len(items) == 2
    unknown = next(item for item in items if item.name == "未确认试剂")
    independent = next(item for item in items if item.source == "ocr_label")
    assert unknown.bbox_xyxy == [10.0, 10.0, 40.0, 40.0]
    assert independent.name == "乙醇"
    assert independent.bbox_xyxy == [70.0, 70.0, 90.0, 90.0]
    assert "未关联" in independent.uncertainty


def test_missing_bbox_preserves_instances_and_stable_ids(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [
                {"label": "beaker", "confidence": 0.8},
                {"label": "beaker", "confidence": 0.7},
            ]

    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=False, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    assert len(items) == 2
    assert len({item.instance_id for item in items}) == 2
    merged = merge_frame_items([("f1.jpg", items), ("f2.jpg", items)])
    assert len(merged) == 2
    assert all(row["frames_seen"] == 2 for row in merged)


def test_missing_bbox_vlm_self_report_is_not_inventory_confirmed(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [{"label": "reagent_bottle", "confidence": 0.8}]

    llm = _FakeLLM([{"name": "乙醇", "category": "试剂", "confidence": 0.9, "label_text": "Ethanol"}])
    recognizer = LabItemRecognizer(
        llm, _taxonomy(tmp_path), _inventory(tmp_path), use_ocr=False, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    assert len(items) == 1
    assert items[0].name == "未确认试剂"
    assert "vlm_unconfirmed" in items[0].source
    assert items[0].inventory_id == ""
    assert items[0].label_text == "Ethanol"


def test_duplicate_boxes_are_deduplicated(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [
                {"label": "beaker", "confidence": 0.8, "bbox_xyxy": [10, 10, 40, 40]},
                {"label": "beaker", "confidence": 0.9, "bbox_xyxy": [10, 10, 40, 40]},
                {"label": "reagent_bottle", "confidence": 0.7, "bbox_xyxy": [50, 50, 80, 80]},
                {"label": "reagent_bottle", "confidence": 0.95, "bbox_xyxy": [50, 50, 80, 80]},
            ]

    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=False, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    by_name = {item.name: item for item in items}
    assert len(items) == 2
    assert by_name["烧杯"].confidence == 0.9
    assert by_name["未确认试剂"].confidence == 0.95


def test_instance_ids_are_stable_and_cross_frame_geometry_keeps_identity(tmp_path, monkeypatch):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [{"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [10, 10, 40, 40]}]

    _install_fake_ocr(monkeypatch, [(_label_box(15, 15, 35, 25), "Ethanol", 0.96)])
    recognizer = LabItemRecognizer(
        _FakeLLM([]), _taxonomy(tmp_path), None, use_ocr=True, yolo_detector=_FakeYolo()
    )
    first, _ = recognizer.recognize(image)
    second, _ = recognizer.recognize(image)
    assert [item.instance_id for item in first] == [item.instance_id for item in second]

    moved = LabItem(
        name="乙醇", category="试剂", confidence=0.9, instance_id="inst_new_geometry",
        bbox_xyxy=[11, 11, 41, 41], bbox_norm_xyxy=[0.11, 0.11, 0.41, 0.41],
    )
    merged = merge_frame_items([("f1.jpg", first), ("f2.jpg", [moved])])
    assert len(merged) == 1
    assert merged[0]["instance_id"] == first[0].instance_id
    assert merged[0]["source"] == "ocr_label"
    assert merged[0]["frames_seen"] == 2


def test_vlm_reagent_name_is_not_confirmed_by_geometry_alone(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(image)

    class _FakeYolo:
        available = True
        def detect(self, _path):
            return [{"label": "reagent_bottle", "confidence": 0.8, "bbox_xyxy": [10, 10, 40, 40]}]

    llm = _FakeLLM([{
        "name": "硫酸", "category": "试剂", "confidence": 0.95,
        "label_text": "硫酸", "bbox_xyxy": [10, 10, 40, 40],
    }])
    recognizer = LabItemRecognizer(
        llm, _taxonomy(tmp_path), None, use_ocr=False, yolo_detector=_FakeYolo()
    )
    items, _ = recognizer.recognize(image)
    assert len(items) == 1
    assert items[0].name == "未确认试剂"
    assert "vlm_unconfirmed" in items[0].source
    assert items[0].bbox_xyxy == [10.0, 10.0, 40.0, 40.0]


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


def test_vlm_inventory_json_failure_retries_once(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (32, 32), "white").save(image)

    class RetryLLM:
        is_simulated = False

        def __init__(self):
            self.calls = 0

        def analyze_images(self, prompt, image_paths, task="perception"):
            self.calls += 1
            if task == "lab_inventory":
                raise ValueError("无法从模型返回中解析 JSON：输出截断")
            assert task == "lab_inventory_retry"
            return {"items": [{
                "name": "烧杯", "category": "玻璃与塑料器皿", "confidence": 0.9,
                "evidence": "透明烧杯",
            }]}

    llm = RetryLLM()
    recognizer = LabItemRecognizer(llm, _taxonomy(tmp_path), None, use_ocr=False)
    items, note = recognizer.recognize(image)
    assert llm.calls == 2
    assert [item.name for item in items] == ["烧杯"]
    assert "视觉模型返回 1 项物品" in note


def test_inventory_name_match_does_not_confirm_flame_as_ethanol(tmp_path):
    image = tmp_path / "lab.jpg"
    Image.new("RGB", (32, 32), "white").save(image)
    llm = _FakeLLM([{
        "name": "乙醇", "category": "试剂", "confidence": 0.99,
        "evidence": "金属支架上的燃烧火焰", "label_text": "",
    }])
    recognizer = LabItemRecognizer(llm, _taxonomy(tmp_path), _inventory(tmp_path), use_ocr=False)
    items, _ = recognizer.recognize(image)
    assert len(items) == 1
    assert items[0].name == "未确认试剂"
    assert items[0].source == "vlm_unconfirmed"

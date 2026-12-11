"""链路提速回归：并行预处理、调用次数与工具缓存。"""

import threading
from pathlib import Path
from types import SimpleNamespace

from lab_items import LabItem, LabItemRecognizer, merge_frame_items
from pipeline import SafetyAnalysisPipeline
from toolkit import ToolRegistry
from tools import ToolLogger


class _BarrierRecognizer:
    llm = SimpleNamespace(is_simulated=False)

    def __init__(self, barrier: threading.Barrier):
        self.barrier = barrier
        self.calls = []

    def _wait(self, name: str):
        self.calls.append(name)
        self.barrier.wait(timeout=5)

    def _yolo_items(self, image_path: Path):
        self._wait("yolo")
        return [LabItem("烧杯", "玻璃与塑料器皿", 0.70, evidence="YOLO", source="yolo")], "yolo"

    def _ocr_reagents(self, image_path: Path):
        self._wait("ocr")
        return [LabItem("乙醇", "试剂", 0.95, label_text="乙醇", source="ocr_label")], "ocr"

    def _vlm_items(self, image_path: Path):
        self._wait("vlm")
        return [LabItem("烧杯", "玻璃与塑料器皿", 0.90, evidence="VLM", source="vlm")], "vlm"


class _BarrierPhaseDetector:
    available = True

    def __init__(self, barrier: threading.Barrier):
        self.barrier = barrier
        self.calls = 0

    def detect(self, image_path: Path):
        self.calls += 1
        self.barrier.wait(timeout=5)
        return [{"phase": "Residue", "confidence": 0.8}]


def _bare_pipeline(llm, recognizer, phase_detector):
    pipeline = object.__new__(SafetyAnalysisPipeline)
    pipeline.llm = llm
    pipeline.lab_item_recognizer = recognizer
    pipeline.chem_phase_detector = phase_detector
    return pipeline


def test_frame_preprocessing_runs_four_stages_concurrently(tmp_path):
    barrier = threading.Barrier(4)
    recognizer = _BarrierRecognizer(barrier)
    phase = _BarrierPhaseDetector(barrier)
    pipeline = _bare_pipeline(SimpleNamespace(is_simulated=False), recognizer, phase)
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"fake")

    items, note, states = pipeline._recognize_frame_items(image)

    assert sorted(recognizer.calls) == ["ocr", "vlm", "yolo"]
    assert phase.calls == 1
    assert note == "yolo；vlm；ocr"
    assert states == [{"phase": "Residue", "confidence": 0.8}]
    beaker = next(item for item in items if item.name == "烧杯")
    assert beaker.source == "yolo+vlm"
    assert beaker.confidence == 0.90
    assert beaker.evidence == "YOLO；VLM"
    ethanol = next(item for item in items if item.name == "乙醇")
    assert ethanol.source == "ocr_label" and ethanol.label_text == "乙醇"


def test_parallel_frame_fusion_keeps_two_bottles_with_ocr(tmp_path):
    class _TwoBottleRecognizer:
        llm = SimpleNamespace(is_simulated=False)

        def _yolo_items(self, image_path: Path):
            return [
                LabItem(
                    "未确认试剂", "试剂", 0.8, source="yolo",
                    bbox_xyxy=[10, 10, 40, 60], bbox_norm_xyxy=[0.1, 0.1, 0.4, 0.6],
                ),
                LabItem(
                    "未确认试剂", "试剂", 0.8, source="yolo",
                    bbox_xyxy=[60, 10, 90, 60], bbox_norm_xyxy=[0.6, 0.1, 0.9, 0.6],
                ),
            ], "yolo"

        def _vlm_items(self, image_path: Path):
            return [], "vlm"

        def _ocr_reagents(self, image_path: Path):
            return [
                LabItem(
                    "乙醇", "试剂", 0.96, source="ocr_label", label_text="Ethanol left",
                    bbox_xyxy=[15, 20, 35, 30], bbox_norm_xyxy=[0.15, 0.2, 0.35, 0.3],
                ),
                LabItem(
                    "乙醇", "试剂", 0.94, source="ocr_label", label_text="Ethanol right",
                    bbox_xyxy=[65, 20, 85, 30], bbox_norm_xyxy=[0.65, 0.2, 0.85, 0.3],
                ),
            ], "ocr"

    pipeline = _bare_pipeline(
        SimpleNamespace(is_simulated=False), _TwoBottleRecognizer(), _EmptyPhaseDetector(),
    )
    items, note, states = pipeline._recognize_frame_items(tmp_path / "frame.jpg")

    assert note == "yolo；vlm；ocr"
    assert states == []
    assert len(items) == 2
    assert {item.name for item in items} == {"乙醇"}
    assert {tuple(item.bbox_xyxy) for item in items} == {
        (10.0, 10.0, 40.0, 60.0), (60.0, 10.0, 90.0, 60.0),
    }
    assert {item.label_text for item in items} == {"Ethanol left", "Ethanol right"}
    assert all(item.source == "ocr_label" for item in items)
    assert len({item.instance_id for item in items}) == 2

    report_rows = merge_frame_items([("frame.jpg", items)])
    assert len(report_rows) == 2
    assert len({row["id"] for row in report_rows}) == 2


def test_mock_mode_keeps_single_fast_path(tmp_path):
    class _MockRecognizer:
        llm = SimpleNamespace(is_simulated=True)

        def __init__(self):
            self.calls = 0

        def recognize(self, image_path):
            self.calls += 1
            return [], "mock"

        def _yolo_items(self, image_path):
            raise AssertionError("mock 模式不应启动 YOLO")

        def _ocr_reagents(self, image_path):
            raise AssertionError("mock 模式不应启动 OCR")

        def _vlm_items(self, image_path):
            raise AssertionError("mock 模式不应启动 VLM")

    class _UnusedPhase:
        available = True

        def detect(self, image_path):
            raise AssertionError("mock 模式不应启动化学相检测")

    recognizer = _MockRecognizer()
    pipeline = _bare_pipeline(SimpleNamespace(is_simulated=True), recognizer, _UnusedPhase())

    items, note, states = pipeline._recognize_frame_items(tmp_path / "frame.jpg")

    assert recognizer.calls == 1
    assert (items, note, states) == ([], "mock", [])


class _CountingLLM:
    mode = "api"
    model = "stub"
    is_simulated = False

    def __init__(self):
        self.calls = 0
        self.tasks = []

    def analyze_images(self, prompt, image_paths, task="perception"):
        self.calls += 1
        self.tasks.append(task)
        if task == "lab_inventory":
            return {"items": [{
                "name": "烧杯", "category": "玻璃与塑料器皿", "confidence": 0.9,
                "location": "台面", "evidence": "透明烧杯", "label_text": "", "uncertainty": "",
            }]}
        if task == "perception_combined":
            return {
                "scene_description": "台面上有烧杯", "extra_items": [], "relations": [],
                "spills": [], "obstructions": [], "ppe_precheck": {"people": []},
                "reagent_checks": [], "tool_requests": [],
            }
        if task in {"perception_combined_followup", "perception_obstruction"}:
            return {"obstructions": []}
        raise AssertionError(f"unexpected task: {task}")

    def complete_json(self, system, user):
        self.calls += 1
        return {"results": []}


class _EmptyPhaseDetector:
    available = True

    def detect(self, image_path):
        return []


def test_parallel_preprocessing_keeps_mandatory_obstruction_second_pass(project_root: Path, tmp_path: Path):
    # 准确性优先：实验室场景必须额外做一次独立障碍物预检，不能再按两次调用写死成本。
    pipeline = SafetyAnalysisPipeline(
        project_root, project_root / "configs" / "strategy_current.json", force_mock=True,
        ablation={"use_agent_tools": False},
    )
    llm = _CountingLLM()
    pipeline.llm = llm
    pipeline.lab_item_recognizer = LabItemRecognizer(
        llm, project_root / "knowledge" / "lab_items_taxonomy.json", None,
        use_ocr=False, yolo_detector=None,
    )
    pipeline.chem_phase_detector = _EmptyPhaseDetector()
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")

    assert report.model_calls == 3
    assert llm.tasks == [
        "lab_inventory", "perception_combined", "perception_obstruction",
    ]
    assert report.tool_calls == 0
    assert report.lab_items[0]["name"] == "烧杯"
    assert report.config["risk_facts"][0]["facts"]["items"]


class _CountingRules:
    def __init__(self):
        self.calls = 0

    def retrieve(self, query, top_k=3):
        self.calls += 1
        return [{"rule_id": "R-1", "title": "规则", "default_severity": "high"}]


class _CountingMemory:
    def __init__(self):
        self.calls = 0

    def retrieve(self, risk_type, limit=3):
        self.calls += 1
        return [{"case_id": "c1", "original_risk_type": risk_type,
                 "correct_risk_type": risk_type, "note": "案例"}]


def test_tool_registry_caches_rule_and_case_queries(tmp_path):
    rules = _CountingRules()
    memory = _CountingMemory()
    registry = ToolRegistry(
        tmp_path, ToolLogger(tmp_path / "tools.jsonl"), rules, memory, tmp_path / "tools",
    )
    image = tmp_path / "sample.jpg"

    first = registry.execute({"tool": "search_rules", "args": {"query": "  PPE   MISSING "}}, image)
    second = registry.execute({"tool": "search_rules", "args": {"query": "ppe missing"}}, image)
    assert first.ok and second.ok
    assert rules.calls == 1

    first = registry.execute({"tool": "search_cases", "args": {"risk_type": "ppe_missing"}}, image)
    second = registry.execute({"tool": "search_cases", "args": {"risk_type": "ppe_missing"}}, image)
    assert first.ok and second.ok
    assert memory.calls == 1

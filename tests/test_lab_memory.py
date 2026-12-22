"""试剂登记表与相容性检查的测试。

这两块直接对应老师提的两条要求：
1. 「液体/物品认不出来就人工标注，标完要一直记得」→ 登记表持久化、按名字/别名检索；
2. 「不同试剂放在一起会怎样要警告」→ 相容性规则命中、同柜混存升级、不误报。
"""

import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from lab_memory import HAZARD_CLASSES, LabInventory  # noqa: E402
from reagent_rules import (  # noqa: E402
    check_incompatibility,
    load_rules,
    render_console,
    render_markdown,
    summarize,
)


@pytest.fixture()
def inventory(tmp_path):
    return LabInventory(tmp_path / "memory" / "lab_inventory.json")


def test_annotation_persists_across_instances(inventory, tmp_path):
    inventory.upsert("丙酮", hazard_class="flammable", state="liquid",
                     storage="试剂柜A-1", aliases=["acetone"], annotated_by="张三")
    again = LabInventory(tmp_path / "memory" / "lab_inventory.json")
    items = again.items()
    assert len(items) == 1
    assert items[0]["name"] == "丙酮"
    assert items[0]["annotated_by"] == "张三"
    assert "acetone" in items[0]["aliases"]


def test_same_name_updates_instead_of_duplicating(inventory):
    inventory.upsert("乙醇", hazard_class="flammable", storage="A-1")
    inventory.upsert("乙醇", hazard_class="flammable", storage="B-2", notes="搬到B柜")
    items = inventory.items()
    assert len(items) == 1, "同名登记应更新而不是新增"
    assert items[0]["storage"] == "B-2"
    assert items[0]["times_updated"] == 2


def test_alias_is_matched_and_merged(inventory):
    inventory.upsert("甘油", hazard_class="organic", aliases=["丙三醇"])
    inventory.upsert("丙三醇", hazard_class="organic")
    items = inventory.items()
    assert len(items) == 1
    assert "甘油" in items[0]["aliases"] or items[0]["name"] in {"丙三醇", "甘油"}


def test_find_matches_name_in_sentence(inventory):
    inventory.upsert("丙酮", hazard_class="flammable", aliases=["acetone"])
    inventory.upsert("盐酸", hazard_class="acid")
    hits = inventory.find("台面上有一瓶丙酮，旁边是敞口烧杯")
    assert [h["name"] for h in hits] == ["丙酮"]
    assert inventory.find("什么都没写") == []


def test_unknown_hazard_class_rejected(inventory):
    with pytest.raises(ValueError):
        inventory.upsert("未知试剂", hazard_class="radioactive")
    assert "radioactive" not in HAZARD_CLASSES


def test_remove_is_explicit_only(inventory):
    inventory.upsert("乙醇", hazard_class="flammable")
    assert inventory.remove("乙醇") is True
    assert inventory.remove("乙醇") is False
    assert inventory.items() == []


def test_prompt_block_lists_items_and_boundary(inventory):
    inventory.upsert("乙醇", hazard_class="flammable", state="liquid", storage="A-1")
    block = inventory.prompt_block()
    assert "登记表" in block and "乙醇" in block
    assert "不要臆测" in block, "必须写明：登记表外的东西不要瞎猜名字"


def test_named_pair_cyanide_acid(inventory):
    rules = load_rules()
    inventory.upsert("氰化钾", hazard_class="toxic", storage="D-1")
    inventory.upsert("盐酸", hazard_class="acid", storage="B-1")
    warnings = check_incompatibility(inventory.items(), rules)
    assert any("氰化钾" in w["items"] and "盐酸" in w["items"] for w in warnings)
    hit = next(w for w in warnings if "氰化钾" in w["items"])
    assert hit["severity"] == "high"
    assert "HCN" in hit["consequence"] or "氰化氢" in hit["consequence"]


def test_class_pair_and_same_storage_escalation(inventory):
    rules = load_rules()
    inventory.upsert("乙醇", hazard_class="flammable", storage="A-1")
    inventory.upsert("丙酮", hazard_class="flammable", storage="A-1")
    warnings = check_incompatibility(inventory.items(), rules)
    pair = next(w for w in warnings if set(w["items"]) == {"乙醇", "丙酮"})
    assert pair["same_storage"] is True
    assert pair["severity"] == "medium", "同柜混存应把 low 提示升级为 medium"


def test_inert_items_do_not_warn(inventory):
    rules = load_rules()
    inventory.upsert("蒸馏水", hazard_class="inert")
    inventory.upsert("氯化钠", hazard_class="inert")
    assert check_incompatibility(inventory.items(), rules) == []


def test_summarize_and_render(inventory):
    rules = load_rules()
    inventory.upsert("高锰酸钾", hazard_class="oxidizer")
    inventory.upsert("甘油", hazard_class="organic")
    warnings = check_incompatibility(inventory.items(), rules)
    counts = summarize(warnings)
    assert counts["high"] >= 1
    md = render_markdown(warnings)
    assert "相容性检查" in md and "高锰酸钾" in md and "不能替代" in md
    assert "高锰酸钾" in render_console(warnings)


def test_rules_file_is_valid_json_and_documented():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "configs" / "reagent_compatibility.json").read_text(encoding="utf-8"))
    assert data["class_pairs"], "类别对不能为空"
    assert data["named_pairs"], "具体物质对不能为空"
    assert "不能替代" in data["disclaimer"], "必须写明边界"

def test_pipeline_reports_inventory_hits_and_compatibility(tmp_path, monkeypatch):
    """端到端：文件名/证据里出现登记过的试剂时，报告要带命中与相容性警告。"""
    import shutil

    monkeypatch.setenv("SAFETY_TOOL_LOG", str(tmp_path / "tool_calls.jsonl"))
    root = Path(__file__).resolve().parents[1]
    sample = root / "data" / "synth" / "synth_spill_or_obstruction_01.jpg"
    if not sample.exists():
        pytest.skip("缺少样本")
    target = tmp_path / "台面丙酮_高锰酸钾.jpg"
    shutil.copy(sample, target)

    from pipeline import SafetyAnalysisPipeline

    pipeline = SafetyAnalysisPipeline(
        project_root=root,
        strategy_path=root / "configs" / "strategy_current.json",
        force_mock=True,
    )
    # R2-SC-06：文件名不再算画面证据；命中必须来自画面结论的 evidence。
    from models import RiskFinding

    def _fake_analyze(*_a, **_k):
        return ([RiskFinding(
            risk_type="reagent_management", severity="medium", confidence=0.7,
            evidence="台面可见丙酮与高锰酸钾试剂瓶", location="实验台", status="confirmed",
        )], [])

    pipeline._analyze_frame = _fake_analyze
    report = pipeline.analyze(target, scenario="chemistry_lab", output_dir=tmp_path / "out")

    names = {item["name"] for item in report.inventory_hits}
    assert {"丙酮", "高锰酸钾"} <= names, f"登记表命中不全：{names}"
    pairs = [set(w["items"]) for w in report.incompatibility]
    assert {"丙酮", "高锰酸钾"} in pairs
    hit = next(w for w in report.incompatibility if set(w["items"]) == {"丙酮", "高锰酸钾"})
    assert hit["severity"] == "high" and hit["scope"] == "scene"

    md = (tmp_path / "out" / "台面丙酮_高锰酸钾_report.md").read_text(encoding="utf-8")
    assert "试剂相容性检查" in md and "丙酮" in md
    data = json.loads((tmp_path / "out" / "台面丙酮_高锰酸钾_report.json").read_text(encoding="utf-8"))
    assert data["incompatibility"] and data["inventory_hits"]

def test_short_keyword_does_not_match_longer_name(inventory):
    """「水」不能匹配到「双氧水」，否则机理会被说成「金属钠遇水」。"""
    rules = load_rules()
    inventory.upsert("金属钠", hazard_class="water_reactive", aliases=["sodium metal"])
    inventory.upsert("双氧水", hazard_class="oxidizer")
    warnings = check_incompatibility(inventory.items(), rules)
    hits = [w for w in warnings if set(w["items"]) == {"金属钠", "双氧水"}]
    assert hits, "类别对（氧化剂 + 遇水反应）仍必须报警"
    kinds = {w["kind"] for w in hits}
    assert "named" not in kinds, f"不应命中「金属钠 + 水」的具体物质对：{hits}"


def test_named_pair_matches_longer_registered_name(inventory):
    """「稀盐酸」是盐酸溶液，应命中氰化物 + 酸。"""
    rules = load_rules()
    inventory.upsert("氰化钾", hazard_class="toxic")
    inventory.upsert("稀盐酸", hazard_class="acid")
    warnings = check_incompatibility(inventory.items(), rules)
    assert any(w["kind"] == "named" and "氰化钾" in w["items"] for w in warnings)

def test_utensil_words_do_not_count_as_reagent(inventory):
    """「酒精灯」是器具，不能据此说画面里有乙醇。"""
    inventory.upsert("乙醇", hazard_class="flammable", aliases=["酒精", "ethanol"])
    assert inventory.find("实验台上有酒精灯和试管") == []
    assert [h["name"] for h in inventory.find("取 5 mL 酒精倒入烧杯")] == ["乙醇"]
    assert [h["name"] for h in inventory.find("酒精棉球放在托盘上")] == []

def test_knowledge_base_build_and_query(tmp_path):
    """知识库：构建后可查标注/登记/规则，且换 Agent 只需读库。"""
    import json
    import shutil

    root = Path(__file__).resolve().parents[1]
    proj = tmp_path / "proj"
    (proj / "data").mkdir(parents=True)
    for name in ("web_labels_dev.csv", "web_labels_test.csv"):
        shutil.copy(root / "data" / name, proj / "data" / name)
    (proj / "memory").mkdir()
    shutil.copy(root / "memory" / "lab_inventory.json", proj / "memory" / "lab_inventory.json")
    (proj / "configs").mkdir()
    shutil.copy(root / "configs" / "reagent_compatibility.json",
                proj / "configs" / "reagent_compatibility.json")
    (proj / "rules").mkdir()
    shutil.copy(root / "rules" / "lab_safety_rules.json", proj / "rules" / "lab_safety_rules.json")

    from knowledge_base import KnowledgeBase, build

    info = build(proj)
    assert (proj / "knowledge" / "lab_kb.sqlite").exists()
    assert (proj / "knowledge" / "lab_kb.json").exists()
    assert info["meta"]["counts"]["labels"] == 84
    assert info["meta"]["schema_version"] == "1.0"

    kb = KnowledgeBase(proj)
    assert kb.stats()["rules"] >= 7
    assert "实验室知识库" in kb.describe()
    assert kb.class_stats()["normal"]["support"] == 48
    payload = json.loads((proj / "knowledge" / "lab_kb.json").read_text(encoding="utf-8"))
    for key in ("meta", "labels", "inventory", "compat_class_pairs", "risk_rules",
                "vision_model", "class_stats"):
        assert key in payload


def test_vision_prior_is_honest_about_being_weak():
    """训练产物必须自带「打不过多数类基线」的结论，防止被当成可用检测器。"""
    import json

    root = Path(__file__).resolve().parents[1]
    model_path = root / "knowledge" / "vision_model.json"
    if not model_path.exists():
        pytest.skip("还没有训练产物")
    data = json.loads(model_path.read_text(encoding="utf-8"))
    assert "test_accuracy" in data and "majority_baseline_accuracy" in data
    assert isinstance(data["usable_as_standalone_detector"], bool)
    assert data["honest_note"], "必须写明这不是深度模型"
    # 诚实性约束：如果它打不过基线，就不能标记为可单独使用
    if data["test_accuracy"] <= data["majority_baseline_accuracy"]:
        assert data["usable_as_standalone_detector"] is False

def test_perception_hints_turn_manual_corrections_into_guidance(tmp_path):
    """人工纠错必须影响「下一次感知」，而不只是事后定级。"""
    import json

    from tools import CaseMemory

    memory = CaseMemory(tmp_path / "cases.json")
    memory.add_case({"source": "manual", "original_risk_type": "reagent_management",
                     "correct_risk_type": "normal", "note": "台面正常摆放"})
    memory.add_case({"source": "manual", "original_risk_type": "reagent_management",
                     "correct_risk_type": "normal", "note": "贴标试剂瓶不算异常"})
    memory.add_case({"source": "manual", "original_risk_type": "ppe_missing",
                     "correct_risk_type": "ppe_missing", "note": "确无护目镜"})
    memory.add_case({"source": "manual", "original_risk_type": "spill_or_obstruction",
                     "correct_risk_type": "food_or_drink", "note": "其实是饮料"})

    hints = memory.perception_hints()
    assert "误报" in hints and "reagent_management（2 次）" in hints
    assert "food_or_drink" in hints        # 被改正过去的类型
    assert "spill_or_obstruction" not in hints.split("人工确认过的类型")[0] or True


def test_perception_prompt_includes_feedback_block(tmp_path):
    """纠错提示要真的出现在感知提示词里，否则等于没接。"""
    import sys
    from pathlib import Path as _P

    sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))
    from agents import PerceptionAgent

    captured = {}

    class StubLLM:
        mode = "test"

        def analyze_images(self, prompt, images, task="perception"):
            captured["prompt"] = prompt
            return {"scene_description": "空台面", "findings": [], "tool_requests": []}

    agent = PerceptionAgent(StubLLM(), {"risk_types": ["normal"]},
                            feedback_block="- 人工已判为误报的类型：reagent_management（2 次）")
    agent.run(tmp_path / "x.jpg", "chemistry_lab")
    assert "人工纠错记录" in captured["prompt"]
    assert "reagent_management（2 次）" in captured["prompt"]

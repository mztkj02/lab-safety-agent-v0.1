"""规则引擎、主流程、调度仲裁与缓存复用集成测试。"""

import json
from pathlib import Path

import pytest

from agents import EvidenceReviewAgent, PerceptionAgent, RiskAnalysisAgent
from models import RiskFinding
from pipeline import SafetyAnalysisPipeline
from risk_rules import arbitrate_findings, evaluate_risk, normalize_item_rows
from toolkit import ToolRegistry
from tools import CaseMemory, SafetyRuleRetriever, ToolLogger


def strategy():
    return {
        "risk_types": ["ppe_missing", "reagent_management", "flammable_near_heat",
                       "food_or_drink", "spill_or_obstruction"],
        "prompts": {},
        "agents": {
            "perception": {
                "combined_precheck": True,
                "max_tool_rounds": 1,
                "high_confidence_threshold": 0.85,
            },
            "analysis": {"use_llm": False},
            "review": {"use_llm": False, "skip_high_confidence": True},
        },
    }


def base_items():
    return [
        {"id": "heat", "kind": "heat_source", "name": "酒精灯", "active": True,
         "confidence": 0.95, "location": "台面左侧"},
        {"id": "fuel", "kind": "reagent_container", "name": "乙醇", "hazard_class": "flammable",
         "identity_source": "ocr_label", "confidence": 0.95, "location": "台面右侧"},
    ]


def combined_result(verified=True):
    return {
        "scene_description": "酒精灯旁有乙醇容器",
        "items": [],
        "relations": [{
            "left_id": "heat", "right_id": "fuel", "distance_cm": 30,
            "distance_verified": verified, "same_surface": True,
            "protective_barrier": False, "confidence": 0.95,
        }],
        "ppe_precheck": {"people": []},
        "reagent_checks": [],
        "tool_requests": [],
    }


class CombinedLLM:
    mode = "api"
    model = "fake"
    is_simulated = False

    def __init__(self, results):
        self.results = list(results)
        self.calls = 0
        self.prompts = []

    def analyze_images(self, prompt, images, task="perception"):
        self.calls += 1
        self.prompts.append(prompt)
        assert task in {"perception_combined", "perception_combined_followup"}
        return self.results.pop(0) if self.results else combined_result()

    def complete_json(self, system, user):
        self.calls += 1
        return {"results": []}


class RegistryStub:
    max_rounds = 1

    def __init__(self, new_images=None):
        self.requests = []
        self.new_images = new_images or []

    def manifest(self):
        return "可用工具：crop_region"

    def execute_all(self, requests, image_path):
        self.requests.extend(requests)
        return "已裁剪关键区域", self.new_images, [
            {"tool": "crop_region", "ok": True, "summary": "裁剪完成", "reason": "确认距离"}
        ]


def test_combined_precheck_high_confidence_skips_tools(tmp_path):
    llm = CombinedLLM([combined_result()])
    registry = RegistryStub()
    agent = PerceptionAgent(
        llm, strategy(), registry=registry, lab_items=base_items(),
        inventory_items=[], plan_tools=True,
    )
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    result, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 1
    assert registry.requests == []
    assert trace.tool_calls == []
    assert result["facts"]["items"]
    assert result["rule_findings"][0]["status"] == "confirmed"
    assert result["findings"][0]["rule_id"] == "RR-FLAMMABLE-HEAT-001"
    assert result["findings"][0]["evidence_chain"]


def test_combined_prompt_requires_decisive_visible_prechecks(tmp_path):
    agent = PerceptionAgent(CombinedLLM([]), strategy(), registry=RegistryStub(), lab_items=base_items())
    prompt = agent._combined_prompt("chemistry_lab")
    assert "人物及对应身体部位清晰可见时" in prompt
    assert "必须填 false" in prompt
    assert "容器正面完整可见且标签区域无字迹/无标签时" in prompt
    assert "必须填 missing 或 detached" in prompt
    assert "清晰可见给 0.8 及以上" in prompt


def test_low_confidence_uses_only_crop_and_one_followup(tmp_path):
    first = combined_result(verified=False)
    first["tool_requests"] = [
        {"tool": "crop_region", "args": {}, "reason": "确认距离"},
        {"tool": "search_rules", "args": {}, "reason": "重复检索"},
        {"tool": "detect_objects", "args": {}, "reason": "重复检测"},
    ]
    llm = CombinedLLM([first, combined_result(verified=True)])
    registry = RegistryStub(new_images=[tmp_path / "crop.jpg"])
    agent = PerceptionAgent(
        llm, strategy(), registry=registry, lab_items=base_items(),
        inventory_items=[], plan_tools=True,
    )
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    result, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 2
    assert [req["tool"] for req in registry.requests] == ["crop_region"]
    assert len(trace.tool_calls) == 1
    assert result["findings"][0]["status"] == "confirmed"


def test_missing_people_precheck_triggers_focused_followup(tmp_path):
    first = {
        "scene_description": "两名学生在实验台前操作", "items": [], "relations": [],
        "ppe_precheck": {"people": []}, "reagent_checks": [], "tool_requests": [],
    }
    second = {
        "ppe_precheck": {"people": [{
            "person_id": "p1", "location": "实验台前", "visible": True,
            "face_visible": True, "hands_visible": True, "body_visible": True,
            "goggles": False, "gloves": True, "coat": True,
            "confidence": 0.95, "check_type": "ppe", "source": "ppe_precheck",
        }]},
    }
    llm = CombinedLLM([first, second])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 2
    assert output["rule_findings"][0]["risk_type"] == "ppe_missing"
    assert output["rule_findings"][0]["status"] == "confirmed"
    assert any("预检查补漏" in note for note in trace.conflicts)


def test_rule_candidate_status_is_authoritative_over_analysis_llm(tmp_path):
    class AnalysisLLM(CombinedLLM):
        def complete_json(self, system, user):
            self.calls += 1
            return {"results": [{
                "index": 0, "recommendation": "LLM 建议", "severity": "high",
                "status": "confirmed", "confidence": 1.0,
            }]}

    llm = AnalysisLLM([])
    cfg = strategy()
    cfg["agents"]["analysis"]["use_llm"] = True
    agent = RiskAnalysisAgent(
        llm,
        SafetyRuleRetriever(Path(__file__).resolve().parents[1] / "rules" / "lab_safety_rules.json"),
        CaseMemory(tmp_path / "cases.json"),
        cfg,
    )
    row = {
        "risk_type": "flammable_near_heat", "rule_id": "RR-FLAMMABLE-HEAT-001",
        "matched_rule_ids": ["RR-FLAMMABLE-HEAT-001"], "severity": "uncertain",
        "confidence": 0.4, "status": "uncertain", "evidence": "距离不可靠",
        "location": "台面", "uncertainty": "缺少标定", "recommendation": "规则建议",
        "evidence_chain": [{"fact": "距离", "source": "structured_fact", "value": None}],
    }

    findings, _ = agent.run({"facts": {}, "rule_findings": [row]})

    assert llm.calls == 1
    assert findings[0].status == "uncertain"
    assert findings[0].severity == "uncertain"
    assert findings[0].confidence == 0.4
    assert findings[0].recommendation == "LLM 建议"
    assert findings[0].rule_id == "RR-FLAMMABLE-HEAT-001"
    assert findings[0].evidence_chain == row["evidence_chain"]


def test_review_cannot_upgrade_uncertain_rule_finding():
    class ReviewLLM(CombinedLLM):
        def complete_json(self, system, user):
            self.calls += 1
            return {"results": [{"index": 0, "verdict": "confirmed", "severity": "high",
                                 "reason": "我认为可以"}]}

    cfg = strategy()
    cfg["agents"]["review"]["use_llm"] = True
    cfg["agents"]["review"]["skip_high_confidence"] = False
    finding = RiskFinding(
        risk_type="ppe_missing", severity="uncertain", confidence=0.4,
        status="uncertain", evidence="人员看不清", rule_ids=["RR-PPE-MISSING-001"],
    )
    finding.rule_status = "uncertain"
    finding.rule_id = "RR-PPE-MISSING-001"

    reviewed, _ = EvidenceReviewAgent(ReviewLLM([]), cfg).run([finding])

    assert reviewed[0].status == "uncertain"
    assert reviewed[0].severity == "uncertain"
    assert reviewed[0].review_verdict == "upgrade_blocked"


def rule_row(status, confidence, rule_id="RR-PPE-MISSING-001"):
    return {
        "risk_type": "ppe_missing", "rule_id": rule_id, "matched_rule_ids": [rule_id],
        "severity": "medium" if status == "confirmed" else "uncertain",
        "confidence": confidence, "status": status, "evidence": "结构化证据",
        "location": "人物头部", "uncertainty": "", "recommendation": "补齐 PPE",
        "evidence_chain": [
            {"fact": "visible", "source": "ppe_precheck", "value": True},
            {"fact": "goggles", "source": "ppe_precheck", "value": False},
            {"fact": "confidence", "source": "ppe_precheck", "value": confidence},
        ],
    }


def test_arbitration_uses_rules_chain_and_review_opinion():
    local = rule_row("confirmed", 0.95)
    cloud = rule_row("uncertain", 0.4)
    review = [
        {"risk_type": "ppe_missing", "location": "人物头部", "verdict": "approve", "reason": "可见"},
        {"risk_type": "ppe_missing", "location": "人物头部", "verdict": "uncertain", "reason": "遮挡"},
    ]
    result = arbitrate_findings([local], [cloud], review=review)[0]
    assert result["status"] == "confirmed"
    assert result["arbitration"]["selected_source"] == "local"
    assert result["arbitration"]["local_opinion"]["verdict"] == "approve"


def test_arbitration_confirmed_vs_exclusion_is_uncertain():
    result = arbitrate_findings([rule_row("confirmed", 0.95)], [rule_row("rejected", 0.0)])[0]
    assert result["status"] == "uncertain"
    assert result["severity"] == "uncertain"
    assert result["arbitration"]["reason"]


def test_arbitration_complex_scene_prefers_cloud_only_when_stronger():
    local = rule_row("confirmed", 0.90)
    cloud = rule_row("confirmed", 0.93)
    result = arbitrate_findings([local], [cloud], facts={"scene_complexity": True})[0]
    assert result["status"] == "confirmed"
    assert result["arbitration"]["selected_source"] == "cloud"


def test_tool_registry_reuses_normalized_object_cache(tmp_path):
    registry = ToolRegistry(
        tmp_path,
        ToolLogger(tmp_path / "tools.jsonl"),
        SafetyRuleRetriever(Path(__file__).resolve().parents[1] / "rules" / "lab_safety_rules.json"),
        CaseMemory(tmp_path / "cases.json"),
        tmp_path / "tools",
    )
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    registry.set_object_results(image, [{
        "name": "beaker", "category": "玻璃与塑料器皿", "confidence": "0.90",
        "bbox_xyxy": [1, 2, 3, 4], "evidence": "透明烧杯", "source": "yolo",
    }])

    result = registry.execute({"tool": "detect_objects", "args": {}}, image)

    assert result.ok is True
    assert result.raw["cached"] is True
    row = result.raw["detections"][0]
    assert {"source", "class_id", "name", "category", "confidence", "bbox", "location", "evidence"} <= set(row)
    assert row["confidence"] == 0.9
    assert row["bbox"] == [1, 2, 3, 4]


def test_synonym_case_and_confidence_format_do_not_change_rule_result():
    canonical = {
        "items": base_items(),
        "relations": combined_result()["relations"],
    }
    alias = {
        "items": [
            {"id": "heat", "kind": "Heat_Source", "name": "Bunsen Burner", "active": True,
             "confidence": "0.95", "bbox_xyxy": [0, 0, 10, 10]},
            {"id": "fuel", "kind": "Reagent_Container", "name": "ethanol",
             "hazard_class": "flammable", "identity_source": "OCR_LABEL",
             "confidence": "0.95", "bbox": [10, 10, 20, 20]},
        ],
        "relations": canonical["relations"],
    }
    left = evaluate_risk(canonical)[0]
    right = evaluate_risk(alias)[0]
    assert (left["status"], left["severity"], left["rule_id"], left["confidence"]) == (
        right["status"], right["severity"], right["rule_id"], right["confidence"]
    )
    normalized = normalize_item_rows(alias["items"])
    assert normalized[0]["name"] == "Bunsen Burner"
    assert normalized[0]["confidence"] == 0.95
    assert normalized[1]["bbox"] == [10, 10, 20, 20]


def test_combined_prompt_requires_food_heat_and_path_impact_facts(tmp_path):
    agent = PerceptionAgent(CombinedLLM([]), strategy(), registry=RegistryStub(), lab_items=base_items())
    prompt = agent._combined_prompt("chemistry_lab")
    assert "保温杯、水杯、奶茶杯、咖啡杯" in prompt
    assert "kind=heat_source" in prompt
    assert "touching=true" in prompt
    assert "只有清楚看到占用或切断通行路径时" in prompt
    assert "不要输出 id/name 为空的占位对象" in prompt


def test_facts_from_result_updates_existing_food_and_drops_empty_placeholders(tmp_path):
    agent = PerceptionAgent(CombinedLLM([]), strategy(), lab_items=[{
        "id": "thermos", "kind": "其他仪器", "name": "不锈钢保温杯",
        "category": "其他仪器", "confidence": 0.99, "location": "台面",
    }])
    result = {
        "extra_items": [
            {"id": "thermos", "kind": "drink", "name": "不锈钢保温杯",
             "category": "饮料", "confidence": 0.95, "location": "台面"},
            {"id": "item_0", "kind": "食品", "name": "", "confidence": 0.0},
        ],
    }
    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    assert len(facts["items"]) == 1
    assert facts["items"][0]["kind"] == "drink"
    assert facts["items"][0]["category"] == "饮料"


def test_combined_precheck_confirms_food_and_obstruction_in_one_call(tmp_path):
    result = {
        "scene_description": "实验台有保温杯，通道有纸箱",
        "extra_items": [
            {"id": "thermos", "kind": "drink", "name": "不锈钢保温杯",
             "category": "饮料", "confidence": 0.95, "location": "实验台"},
        ],
        "obstructions": [{
            "id": "box", "kind": "障碍物", "confidence": 0.9,
            "obstructs": True, "in_walkway": True, "blocks_path": True,
        }],
        "tool_requests": [],
    }
    llm = CombinedLLM([result])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 1
    assert trace.tool_calls == []
    assert {row["risk_type"] for row in output["rule_findings"]} == {
        "food_or_drink", "spill_or_obstruction",
    }
    assert all(row["status"] == "confirmed" for row in output["rule_findings"])


def test_combined_prompt_uses_compact_inventory_and_completeness_checklist():
    agent = PerceptionAgent(
        CombinedLLM([]), strategy(), lab_items=base_items(),
        inventory_items=[{
            "item_id": "item_001", "name": "乙醇", "hazard_class": "flammable",
            "storage": "试剂柜A-1", "notes": "不应把长备注重复给模型",
        }],
    )
    prompt = agent._combined_prompt("chemistry_lab")
    assert "禁止抄入 extra_items" in prompt
    assert "不应把长备注重复给模型" not in prompt
    assert "每个可见试剂容器" in prompt
    assert "返回前逐项核对" in prompt
    assert "点燃的蜡烛" in prompt


def test_facts_from_result_drops_inventory_echo_and_accepts_alias_fields(tmp_path):
    agent = PerceptionAgent(
        CombinedLLM([]), strategy(), lab_items=[],
        inventory_items=[{"item_id": "item_001", "name": "乙醇", "hazard_class": "flammable"}],
    )
    result = {
        "extra_items": [
            {"id": "乙醇", "kind": "试剂", "name": "乙醇", "confidence": 0.99,
             "location": "试剂柜A-1"},
            {"id": "thermos", "kind": "drink", "name": "保温杯", "confidence": 0.95,
             "location": "台面"},
        ],
        "people": [{
            "person_id": "p1", "visible": True, "face_visible": True,
            "goggles": False, "gloves": True, "coat": True, "confidence": 0.9,
        }],
        "reagent_precheck": {"checks": [{
            "item_id": "thermos", "check_type": "label", "source": "label_precheck",
            "label_status": "present", "label_check_complete": True,
            "ghs_visible": False, "label_text": "", "confidence": 0.9,
        }]},
        "spatial_relations": [{"left_id": "a", "right_id": "b", "confidence": 0.9}],
        "spill_checks": [{"id": "s1", "kind": "spill", "confidence": 0.9}],
        "obstruction_checks": [{"id": "o1", "kind": "obstruction", "confidence": 0.9}],
    }
    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    assert [row["id"] for row in facts["items"]] == ["thermos"]
    assert facts["ppe_checks"][0]["person_id"] == "p1"
    assert facts["reagent_checks"][0]["item_id"] == "thermos"
    assert facts["relations"][0]["left_id"] == "a"
    assert facts["spills"][0]["id"] == "s1"
    assert facts["obstructions"][0]["id"] == "o1"


def test_pipeline_preserves_facts_and_rule_audit_with_one_call(tmp_path, project_root):
    image = tmp_path / "ppe.jpg"
    image.write_bytes(b"fake")
    pipeline = SafetyAnalysisPipeline(
        project_root, project_root / "configs" / "strategy_current.json", force_mock=True,
    )
    result = combined_result()
    result["relations"] = []
    result["ppe_precheck"] = {"people": [{
        "person_id": "p1", "location": "通风橱前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "confidence": 0.95, "check_type": "ppe", "source": "ppe_precheck",
    }]}
    pipeline.llm = CombinedLLM([result])
    pipeline.lab_item_recognizer = None

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")

    assert report.model_calls == 1
    assert report.findings[0].status == "confirmed"
    assert report.findings[0].rule_id == "RR-PPE-MISSING-001"
    assert report.findings[0].evidence_chain
    assert report.config["risk_facts"][0]["facts"]["ppe_checks"]
    assert report.config["rule_findings"][0]["findings"][0]["evidence_chain"]
    saved = json.loads((tmp_path / "out" / "ppe_report.json").read_text(encoding="utf-8"))
    assert saved["config"]["deterministic_risk_rules"] is True

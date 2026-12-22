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
        assert task in {
            "perception_combined", "perception_combined_followup",
            "perception_obstruction", "perception_obstruction_retry",
            "perception_combined_followup_retry", "perception_confidence_repair",
            "perception_confidence_repair_retry", "perception_flammable",
            "perception_flammable_retry", "perception_flammable_link_repair",
            "perception_flammable_fuel_repair", "ppe_zoom",
        }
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


def test_combined_precheck_high_confidence_skips_tools_but_runs_obstruction(tmp_path):
    llm = CombinedLLM([combined_result(), {"obstructions": []}])
    registry = RegistryStub()
    agent = PerceptionAgent(
        llm, strategy(), registry=registry, lab_items=base_items(),
        inventory_items=[], plan_tools=True,
    )
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    result, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 2
    assert registry.requests == []
    assert trace.tool_calls == []
    assert any("障碍物专项预检查" in note for note in trace.conflicts)
    assert result["facts"]["items"]
    assert result["rule_findings"][0]["status"] == "confirmed"
    assert result["findings"][0]["rule_id"] == "RR-FLAMMABLE-HEAT-001"
    assert result["findings"][0]["evidence_chain"]


def test_combined_prompt_requires_decisive_visible_prechecks(tmp_path):
    agent = PerceptionAgent(CombinedLLM([]), strategy(), registry=RegistryStub(), lab_items=base_items())
    prompt = agent._combined_prompt("chemistry_lab")
    assert "人物及对应身体部位清晰可见时" in prompt
    assert "必须填 false" in prompt
    assert "实验室人员的护目镜要求独立于任务类型" in prompt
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
    llm = CombinedLLM([first, {"obstructions": []}, combined_result(verified=True)])
    registry = RegistryStub(new_images=[tmp_path / "crop.jpg"])
    agent = PerceptionAgent(
        llm, strategy(), registry=registry, lab_items=base_items(),
        inventory_items=[], plan_tools=True,
    )
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    result, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 3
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
            "task_type": "chemical_handling", "chemical_handling": True,
            "confidence": 0.95, "check_type": "ppe", "source": "ppe_precheck",
        }]},
    }
    llm = CombinedLLM([first, {"obstructions": []}, second])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 3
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
        "confidence": confidence, "status": status, "evidence": "结构化预检查确认人员未佩戴护目镜",
        "location": "人物头部", "uncertainty": "", "recommendation": "补齐 PPE",
        "evidence_chain": [
            {"fact": "visible", "source": "ppe_precheck", "value": True},
            {"fact": "goggles", "source": "ppe_precheck", "value": False},
            {"fact": "confidence", "source": "ppe_precheck", "value": confidence},
        ],
    }


def analyzed_rule_finding(tmp_path, status="confirmed", confidence=0.95, row=None, facts=None):
    cfg = strategy()
    agent = RiskAnalysisAgent(
        CombinedLLM([]),
        SafetyRuleRetriever(Path(__file__).resolve().parents[1] / "rules" / "lab_safety_rules.json"),
        CaseMemory(tmp_path / "cases.json"),
        cfg,
    )
    findings, _ = agent.run({
        "facts": facts or {},
        "rule_findings": [row or rule_row(status, confidence)],
    })
    return findings[0]


def test_rule_candidate_copies_explicit_detection_fields(tmp_path):
    row = rule_row("confirmed", 0.95)
    row.update({
        "bbox_xyxy": [10, 20, 30, 40],
        "instance_id": "person-7",
        "track_id": 0,
    })
    finding = analyzed_rule_finding(tmp_path, row=row)
    assert finding.bbox == [10.0, 20.0, 30.0, 40.0]
    assert finding.instance_id == "person-7"
    assert finding.track_id == 0


@pytest.mark.parametrize("card_key", ["card", "rule_card"])
def test_rule_candidate_reads_detection_fields_from_card(tmp_path, card_key):
    row = rule_row("confirmed", 0.95)
    row[card_key] = {
        "bbox_xyxy": [2, 3, 4, 5], "instance_id": "card-1", "track_id": "card-track",
    }
    finding = analyzed_rule_finding(tmp_path, row=row)
    assert finding.bbox == [2.0, 3.0, 4.0, 5.0]
    assert finding.instance_id == "card-1"
    assert finding.track_id == "card-track"


def test_rule_candidate_reads_detection_fields_from_evidence_chain(tmp_path):
    row = rule_row("confirmed", 0.95)
    row["evidence_chain"] = [{
        "fact": "检测关联", "source": "structured_fact",
        "value": {"bbox_xyxy": [1, 2, 3, 4], "instance_id": "person-3", "track_id": "track-3"},
    }]
    finding = analyzed_rule_finding(tmp_path, row=row)
    assert finding.bbox == [1.0, 2.0, 3.0, 4.0]
    assert finding.instance_id == "person-3"
    assert finding.track_id == "track-3"


def test_rule_candidate_uses_facts_only_for_explicit_instance_match(tmp_path):
    row = rule_row("confirmed", 0.95)
    row["instance_id"] = "person-3"
    facts = {"ppe_checks": [
        {"person_id": "person-3", "bbox_xyxy": [5, 6, 7, 8], "track_id": 3},
        {"person_id": "person-9", "bbox_xyxy": [50, 60, 70, 80], "track_id": 9},
    ]}
    finding = analyzed_rule_finding(tmp_path, row=row, facts=facts)
    assert finding.bbox == [5.0, 6.0, 7.0, 8.0]
    assert finding.instance_id == "person-3"
    assert finding.track_id == 3


def test_rule_candidate_without_detection_leaves_fields_empty(tmp_path):
    finding = analyzed_rule_finding(tmp_path)
    assert finding.bbox == []
    assert finding.instance_id == ""
    assert finding.track_id == ""


def test_rule_candidate_with_conflicting_detection_sources_stays_empty(tmp_path):
    row = rule_row("confirmed", 0.95)
    row["evidence_chain"] = [
        {"fact": "检测 A", "value": {"bbox_xyxy": [1, 2, 3, 4], "instance_id": "a"}},
        {"fact": "检测 B", "value": {"bbox_xyxy": [5, 6, 7, 8], "instance_id": "b"}},
    ]
    finding = analyzed_rule_finding(tmp_path, row=row)
    assert finding.bbox == []
    assert finding.instance_id == ""
    assert finding.track_id == ""


def test_baseline_and_sensor_findings_keep_their_own_detection_fields(tmp_path):
    from agents import _is_rule_derived

    baseline = RiskFinding(
        risk_type="ppe_missing", status="confirmed", bbox=[1, 2, 3, 4],
        instance_id="baseline-1", track_id=1,
    )
    sensor = RiskFinding(
        risk_type="sensor_high_alarm", status="uncertain", fusion={"rule_id": "HF-GAS-001"},
    )
    reviewed, _ = EvidenceReviewAgent(CombinedLLM([]), strategy(), enabled=False).run([baseline, sensor])

    assert (reviewed[0].bbox, reviewed[0].instance_id, reviewed[0].track_id) == (
        [1, 2, 3, 4], "baseline-1", 1,
    )
    assert (reviewed[1].bbox, reviewed[1].instance_id, reviewed[1].track_id) == ([], "", "")
    assert not _is_rule_derived(reviewed[0])
    assert not _is_rule_derived(reviewed[1])


def test_default_strategy_enables_deterministic_review_and_scheduler(project_root):
    cfg = json.loads((project_root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert cfg["default_architecture"] == {
        "perception": "vlm_structured_facts",
        "analysis": "deterministic_rules",
        "review": "deterministic_evidence_review",
        "arbitration": "deterministic_scheduler",
        "note": "默认不是三个独立 LLM Agent；只有感知默认调用模型，分析与审核默认确定性执行。",
    }
    assert cfg["agents"]["analysis"]["use_llm"] is False
    assert cfg["agents"]["review"]["use_llm"] is False
    assert cfg["ablation"]["use_review_agent"] is True
    assert cfg["arbitration"]["mode"] == "deterministic_rules"
    assert cfg["arbitration"]["audit_fields"] == ["input", "review_opinion", "selected_source", "reason"]
    assert cfg["evaluation_status"] == {
        "state": "pending_api_evaluation",
        "approved": False,
        "note": "最终 API 评测完成并人工批准前，不得宣称当前策略已批准。",
    }


def test_default_review_runs_without_llm_and_records_arbitration(tmp_path):
    class NoModelCalls(CombinedLLM):
        def complete_json(self, system, user):
            raise AssertionError("默认确定性复核不应调用文本模型")

        def analyze_images(self, prompt, images, task="perception"):
            raise AssertionError("默认确定性复核不应调用视觉模型")

    llm = NoModelCalls([])
    finding = analyzed_rule_finding(tmp_path)
    reviewed, _ = EvidenceReviewAgent(llm, strategy()).run([finding])

    assert llm.calls == 0
    assert reviewed[0].status == "confirmed"
    assert reviewed[0].review_verdict == "confirmed"
    audit = reviewed[0].arbitration
    assert audit["input"]["rule_id"] == "RR-PPE-MISSING-001"
    assert audit["input"]["evidence_chain"] == finding.evidence_chain
    assert audit["review_opinion"] == {
        "verdict": "confirmed", "reason": "通过阈值复核", "source": "deterministic",
    }
    assert audit["selected_source"] == "rules"
    assert audit["reason"] == "复核未改变规则结论，调度保留确定性规则状态与等级"


def test_simulated_review_marks_arbitration_source_as_simulated(tmp_path):
    class SimulatedLLM(CombinedLLM):
        is_simulated = True

    finding = analyzed_rule_finding(tmp_path)
    reviewed, _ = EvidenceReviewAgent(SimulatedLLM([]), strategy()).run([finding])

    assert reviewed[0].status == "simulated"
    audit = reviewed[0].arbitration
    assert audit["review_opinion"]["source"] == "simulated"
    assert audit["selected_source"] == "simulated"
    assert "模拟模式不执行真实调度" in audit["reason"]


def test_deterministic_review_downgrades_and_scheduler_records_review_source(tmp_path):
    finding = analyzed_rule_finding(tmp_path, status="confirmed", confidence=0.4)
    reviewed, _ = EvidenceReviewAgent(CombinedLLM([]), strategy()).run([finding])

    assert reviewed[0].status == "uncertain"
    assert reviewed[0].severity == "uncertain"
    audit = reviewed[0].arbitration
    assert audit["review_opinion"]["verdict"] == "uncertain"
    assert audit["review_opinion"]["source"] == "deterministic"
    assert audit["selected_source"] == "review"
    assert "调度采纳复核降级" in audit["reason"]


def test_optional_llm_review_really_runs_and_scheduler_blocks_upgrade(tmp_path):
    class ReviewLLM(CombinedLLM):
        def complete_json(self, system, user):
            self.calls += 1
            return {"results": [{"index": 0, "verdict": "confirmed", "severity": "high",
                                 "reason": "我认为可以"}]}

    cfg = strategy()
    cfg["agents"]["review"]["use_llm"] = True
    cfg["agents"]["review"]["skip_high_confidence"] = False
    finding = analyzed_rule_finding(tmp_path, status="uncertain", confidence=0.4)
    llm = ReviewLLM([])

    reviewed, _ = EvidenceReviewAgent(llm, cfg).run([finding])

    assert llm.calls == 1
    assert reviewed[0].status == "uncertain"
    assert reviewed[0].review_verdict == "upgrade_blocked"
    audit = reviewed[0].arbitration
    assert audit["review_opinion"]["source"] == "llm"
    assert audit["selected_source"] == "rules"
    assert "禁止把 uncertain/rejected 升级" in audit["reason"]


def test_optional_vision_review_really_runs_and_can_reject(tmp_path):
    class VisionReviewLLM(CombinedLLM):
        def __init__(self):
            super().__init__([])
            self.tasks = []

        def analyze_images(self, prompt, images, task="perception"):
            self.calls += 1
            self.tasks.append(task)
            return {"results": [{"index": 0, "verdict": "rejected", "severity": "uncertain",
                                 "reason": "原图中没有可见缺失"}]}

        def complete_json(self, system, user):
            raise AssertionError("视觉复核成功时不应退回文本复核")

    cfg = strategy()
    cfg["agents"]["review"]["use_llm"] = True
    cfg["agents"]["review"]["skip_high_confidence"] = False
    finding = analyzed_rule_finding(tmp_path)
    llm = VisionReviewLLM()
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    reviewed, _ = EvidenceReviewAgent(llm, cfg).run([finding], image_path=image)

    assert llm.calls == 1
    assert llm.tasks == ["review"]
    assert reviewed[0].status == "rejected"
    audit = reviewed[0].arbitration
    assert audit["review_opinion"] == {
        "verdict": "rejected", "reason": "原图中没有可见缺失", "source": "llm",
    }
    assert audit["selected_source"] == "review"
    assert "调度采纳复核驳回" in audit["reason"]


@pytest.mark.parametrize("confidence", [True, False, "0.99", None, -0.1, 1.1, float("nan"), float("inf")])
def test_invalid_vlm_confidence_cannot_confirm_ppe(tmp_path, confidence):
    result = {"ppe_precheck": {"people": [{
        "person_id": "p1", "location": "实验台前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "confidence": confidence, "check_type": "ppe", "source": "ppe_precheck",
    }]}}
    agent = PerceptionAgent(CombinedLLM([]), strategy())

    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    findings = evaluate_risk(facts)

    assert facts["ppe_checks"][0]["confidence"] == 0.0
    assert facts["ppe_checks"][0]["validation_error"] == "invalid_confidence"
    assert agent._summarize_prechecks(facts) == ""
    assert findings[0]["status"] == "uncertain"
    assert findings[0]["confidence"] <= 0.49


def test_missing_vlm_confidence_cannot_confirm_ppe(tmp_path):
    result = {"ppe_precheck": {"people": [{
        "person_id": "p1", "location": "实验台前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "check_type": "ppe", "source": "ppe_precheck",
    }]}}
    agent = PerceptionAgent(CombinedLLM([]), strategy())

    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    findings = evaluate_risk(facts)

    assert facts["ppe_checks"][0]["confidence"] == 0.0
    assert facts["ppe_checks"][0]["validation_error"] == "missing_confidence"
    assert agent._summarize_prechecks(facts) == ""
    assert findings[0]["status"] == "uncertain"
    assert findings[0]["confidence"] <= 0.49


@pytest.mark.parametrize("check_type", ["confirmed", "label", "", None])
def test_invalid_vlm_check_type_cannot_confirm_ppe(tmp_path, check_type):
    result = {"ppe_precheck": {"people": [{
        "person_id": "p1", "location": "实验台前", "visible": True,
        "face_visible": True, "goggles": False, "gloves": True, "coat": True,
        "confidence": 0.99, "check_type": check_type, "source": "ppe_precheck",
    }]}}
    agent = PerceptionAgent(CombinedLLM([]), strategy())

    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    findings = evaluate_risk(facts)

    assert facts["ppe_checks"][0]["check_type"] == "invalid"
    assert facts["ppe_checks"][0]["source"] == "vlm_free_text"
    assert agent._summarize_prechecks(facts) == ""
    assert findings[0]["status"] == "uncertain"
    assert "不是逐人专用预检查" in findings[0]["evidence"]


def test_invalid_vlm_label_check_type_cannot_confirm_reagent_issue(tmp_path):
    agent = PerceptionAgent(CombinedLLM([]), strategy(), lab_items=[{
        "id": "bottle", "kind": "reagent_container", "name": "试剂瓶", "confidence": 0.95,
    }])
    result = {"reagent_checks": [{
        "item_id": "bottle", "check_type": "vision", "source": "label_precheck",
        "label_status": "missing", "label_check_complete": True,
        "ghs_visible": False, "label_text": "", "confidence": 0.99,
    }]}

    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    findings = evaluate_risk(facts)

    assert facts["reagent_checks"][0]["check_type"] == "invalid"
    assert findings[0]["status"] == "uncertain"
    assert "通用 VLM" in findings[0]["evidence"]


def test_boolean_vlm_item_confidence_cannot_confirm_food(tmp_path):
    result = {"extra_items": [{
        "id": "cup", "kind": "drink", "name": "水杯", "confidence": True,
        "location": "实验台", "evidence": "台面上可见透明水杯",
    }]}
    agent = PerceptionAgent(CombinedLLM([]), strategy())

    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    findings = evaluate_risk(facts)

    assert facts["items"][0]["confidence"] == 0.0
    assert findings[0]["status"] == "uncertain"
    assert findings[0]["confidence"] <= 0.49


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
    assert "不锈钢杯子、保温杯、水杯、饮料杯、奶茶杯、咖啡杯" in prompt
    assert "kind=heat_source" in prompt
    assert "touching=true" in prompt
    assert "只有清楚看到占用或切断通行路径时" in prompt
    assert "label_region_visible" in prompt
    assert "task_type/chemical_handling" in prompt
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


def test_combined_precheck_confirms_food_and_obstruction_with_mandatory_second_pass(tmp_path):
    result = {
        "scene_description": "实验台有保温杯，通道有纸箱",
        "extra_items": [
            {"id": "thermos", "kind": "drink", "name": "不锈钢保温杯",
             "category": "饮料", "confidence": 0.95, "location": "实验台"},
        ],
        "obstructions": [{
            "id": "纸箱", "kind": "障碍物", "confidence": 0.9,
            "obstructs": True, "in_walkway": True, "blocks_path": True,
        }],
        "tool_requests": [],
    }
    llm = CombinedLLM([result, {"obstructions": []}])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 2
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
    assert "只检查明确装有化学试剂的容器" in prompt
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


def test_pipeline_preserves_facts_and_rule_audit_with_obstruction_second_pass(tmp_path, project_root):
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
    pipeline.llm = CombinedLLM([
        result, {"obstructions": []}, {"items": [], "relations": []}, combined_result(),
    ])
    pipeline.lab_item_recognizer = None

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")

    assert report.model_calls == 4
    ppe_finding = next(row for row in report.findings if row.risk_type == "ppe_missing")
    assert ppe_finding.status == "warning"
    assert ppe_finding.rule_id == "RR-PPE-MISSING-001"
    assert ppe_finding.evidence_chain
    audit = ppe_finding.arbitration
    assert audit["input"]["rule_id"] == "RR-PPE-MISSING-001"
    assert audit["review_opinion"]["source"] == "deterministic"
    assert audit["selected_source"] == "rules"
    assert audit["reason"]
    assert report.config["risk_facts"][0]["facts"]["ppe_checks"]
    saved_ppe_row = next(
        row for row in report.config["rule_findings"][0]["findings"]
        if row["risk_type"] == "ppe_missing"
    )
    assert saved_ppe_row["evidence_chain"]
    saved = json.loads((tmp_path / "out" / "ppe_report.json").read_text(encoding="utf-8"))
    assert saved["config"]["deterministic_risk_rules"] is True
    saved_audit = next(
        row for row in saved["config"]["rule_findings"][0]["findings"]
        if row["risk_type"] == "ppe_missing"
    )["arbitration"]
    assert saved_audit["input"]["rule_id"] == "RR-PPE-MISSING-001"
    assert saved_audit["review_opinion"]["source"] == "deterministic"
    assert saved_audit["selected_source"] == "rules"
    assert saved_audit["reason"]


def test_rule_derived_detection_requires_nonempty_rule_status():
    from agents import _is_rule_derived

    baseline = RiskFinding(risk_type="ppe_missing", status="confirmed")
    sensor = RiskFinding(risk_type="gas_exposure", status="uncertain", rule_status="")
    assert not _is_rule_derived(baseline)
    assert not _is_rule_derived(sensor)

    baseline.rule_status = "confirmed"
    assert _is_rule_derived(baseline)


def only_status(facts, risk_type):
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == risk_type]
    assert len(rows) == 1
    return rows[0]["status"]


def test_complete_ppe_schema_normalizes_missing_check_type(tmp_path):
    result = {"ppe_precheck": {"people": [{
        "person_id": "p1", "location": "通风橱前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "task_type": "chemical_handling", "chemical_handling": True,
        "confidence": 0.95, "source": "vlm_free_text",
    }]}}
    agent = PerceptionAgent(CombinedLLM([]), strategy())
    facts = agent._facts_from_result(result, tmp_path / "a.jpg", "chemistry_lab")
    assert facts["ppe_checks"][0]["check_type"] == "ppe"
    assert facts["ppe_checks"][0]["source"] == "ppe_precheck"
    assert only_status(facts, "ppe_missing") == "confirmed"


def test_mandatory_obstruction_second_pass_recovers_blocked_path(tmp_path):
    first = {
        "scene_description": "实验台间通道被纸箱和推车堵死",
        "items": [{"id": "box", "kind": "other", "name": "纸箱", "confidence": 0.95}],
        "obstructions": [], "tool_requests": [],
    }
    second = {"obstructions": [{
        "id": "纸箱", "kind": "障碍物", "confidence": 0.95,
        "obstructs": True, "in_walkway": True, "blocks_path": True,
    }]}
    llm = CombinedLLM([first, second])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    output, trace = agent.run(image, "chemistry_lab")
    assert llm.calls == 2
    assert "只做实验室通道障碍物检查" in llm.prompts[1]
    assert only_status(output["facts"], "spill_or_obstruction") == "confirmed"
    assert any("独立必执行第二遍" in note for note in trace.conflicts)


def test_empty_obstruction_second_pass_retains_uncertain_candidate(tmp_path):
    first = {
        "scene_description": "通道被纸箱堵死", "items": [{
            "id": "box", "kind": "other", "name": "纸箱", "confidence": 0.95,
        }], "obstructions": [], "tool_requests": [],
    }
    llm = CombinedLLM([first, {"obstructions": []}])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    output, _ = agent.run(image, "chemistry_lab")
    assert only_status(output["facts"], "spill_or_obstruction") == "uncertain"


def test_non_lab_scene_keeps_single_combined_call(tmp_path):
    llm = CombinedLLM([combined_result()])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=base_items())
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    _, trace = agent.run(image, "office")
    assert llm.calls == 1
    assert not any("障碍物专项预检查" in note for note in trace.conflicts)


def test_missing_confidence_gets_one_targeted_retry(tmp_path):
    first = combined_result()
    first["extra_items"] = [{
        "id": "heat", "kind": "heat_source", "name": "酒精灯", "active": True,
        "location": "台面左侧", "evidence": "点燃的酒精灯",
    }, {
        "id": "fuel", "kind": "reagent_container", "name": "乙醇", "hazard_class": "flammable",
        "identity_source": "ocr_label", "confidence": 0.95,
        "location": "台面右侧", "evidence": "带可读标签的乙醇瓶",
    }]
    repair = {"items": [{
        "id": "heat", "kind": "heat_source", "name": "酒精灯", "active": True,
        "confidence": 0.95, "location": "台面左侧", "evidence": "点燃的酒精灯",
    }]}
    llm = CombinedLLM([first, {"obstructions": []}, repair])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    output, trace = agent.run(image, "chemistry_lab")
    assert llm.calls == 3
    assert only_status(output["facts"], "flammable_near_heat") == "confirmed"
    assert any("confidence 定点重试" in note for note in trace.conflicts)


def test_flammable_special_precheck_recovers_structured_relation(tmp_path):
    first = {
        "scene_description": "实验台上有加热设备",
        "extra_items": [{
            "id": "heat", "kind": "heat_source", "name": "加热板", "active": True,
            "confidence": 0.95, "location": "台面", "evidence": "加热指示灯亮",
        }],
        "relations": [], "ppe_precheck": {"people": []}, "reagent_checks": [],
        "tool_requests": [],
    }
    flammable = {
        "extra_items": [{
            "id": "paper", "kind": "combustible", "name": "纸巾", "material": "paper",
            "hazard_class": "combustible", "identity_source": "structured_fact",
            "confidence": 0.95, "location": "加热板旁", "evidence": "纸巾紧贴加热板",
        }],
        "relations": [{
            "left_id": "heat", "right_id": "paper", "distance_cm": 0,
            "distance_verified": True, "same_surface": True, "protective_barrier": False,
            "touching": True, "directly_adjacent": True, "confidence": 0.95,
        }],
    }
    llm = CombinedLLM([first, {"obstructions": []}, flammable])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 3
    assert only_status(output["facts"], "flammable_near_heat") == "confirmed"
    assert any("易燃近热专项预检" in note for note in trace.conflicts)


def test_ppe_zoom_structured_fact_confirms_lab_eye_protection(tmp_path, monkeypatch):
    import ppe_zoom

    monkeypatch.setattr(ppe_zoom, "scan_image", lambda *args, **kwargs: {
        "status": "ok", "people": 1, "any_without_goggles": True,
    })
    monkeypatch.setattr(ppe_zoom, "enabled", lambda strategy=None: True)  # R2-SC-04: zoom must be explicitly enabled
    first = {
        "scene_description": "实验台前有人操作", "items": [], "relations": [],
        "ppe_precheck": {"people": []}, "reagent_checks": [], "tool_requests": [],
    }
    llm = CombinedLLM([first, {"obstructions": []}])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 3
    assert output["facts"]["ppe_checks"][0]["source"] == "ppe_zoom"
    assert only_status(output["facts"], "ppe_missing") == "warning"
    assert any("PPE 头部裁剪复核" in note for note in trace.conflicts)


# ---------------------------------------------------------------------------
# FN 修复 3：zoom 见人但无结构化行 → 整图 ppe 补查
# FN 修复 4：有人员行 → food 补查任务
# ---------------------------------------------------------------------------

def test_missing_tasks_zoom_people_marker_triggers_ppe_and_food():
    agent = PerceptionAgent(CombinedLLM([]), strategy(), registry=RegistryStub(), lab_items=[])
    tasks = agent._missing_precheck_tasks(
        {"scene_description": "俯拍公共实验区", "ppe_zoom_people": 2},
        {"items": [], "ppe_checks": []},
        [],
    )
    assert tasks == ["ppe", "food"]


def test_missing_tasks_stay_empty_without_people_or_food_cues():
    agent = PerceptionAgent(CombinedLLM([]), strategy(), registry=RegistryStub(), lab_items=[])
    tasks = agent._missing_precheck_tasks(
        {"scene_description": "空实验台与几件玻璃器皿"},
        {"items": [], "ppe_checks": []},
        [],
    )
    assert tasks == []


def test_zoom_people_without_structured_row_triggers_full_ppe_followup(tmp_path, monkeypatch):
    import ppe_zoom

    monkeypatch.setattr(ppe_zoom, "scan_image", lambda *args, **kwargs: {
        "status": "ok", "people": 1, "any_without_goggles": False,
    })
    monkeypatch.setattr(ppe_zoom, "enabled", lambda strategy=None: True)  # R2-SC-04: zoom must be explicitly enabled
    first = {
        "scene_description": "公共实验室，几名学生俯身在实验台前操作", "items": [],
        "relations": [], "ppe_precheck": {"people": []}, "reagent_checks": [],
        "tool_requests": [],
    }
    followup = {
        "ppe_precheck": {"people": [{
            "person_id": "p1", "location": "实验台前", "visible": True,
            "face_visible": True, "hands_visible": True, "body_visible": True,
            "goggles": True, "gloves": False, "coat": True,
            "task_type": "chemical_handling", "chemical_handling": True,
            "confidence": 0.9, "check_type": "ppe", "source": "ppe_precheck",
        }]},
        "reagent_checks": [], "extra_items": [], "spills": [],
    }
    llm = CombinedLLM([first, {"obstructions": []}, followup])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 3
    assert "逐个检查画面中每个人" in llm.prompts[2]
    assert "食品或饮料" in llm.prompts[2]
    assert any("结构化预检查补漏：ppe、food" in note for note in trace.conflicts)
    assert output["facts"]["ppe_checks"][0]["person_id"] == "p1"
    assert only_status(output["facts"], "ppe_missing") == "confirmed"


def test_person_row_triggers_food_followup_and_confirms_drink_in_lab(tmp_path):
    first = {
        "scene_description": "学生坐在实验台前做记录", "items": [],
        "relations": [],
        "ppe_precheck": {"people": [{
            "person_id": "p1", "location": "实验台前", "visible": True,
            "face_visible": True, "hands_visible": True, "body_visible": True,
            "goggles": True, "gloves": True, "coat": True,
            "task_type": "data_recording", "chemical_handling": False,
            "confidence": 0.95, "check_type": "ppe", "source": "ppe_precheck",
        }]},
        "reagent_checks": [], "tool_requests": [],
    }
    followup = {
        "extra_items": [{
            "id": "cup1", "kind": "drink", "name": "咖啡杯", "location": "实验台右侧",
            "zone": "lab_bench", "confidence": 0.9,
        }],
    }
    llm = CombinedLLM([first, {"obstructions": []}, followup])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 3
    assert "检查实验台面、物品架与人员手中是否有清晰可见的食品或饮料" in llm.prompts[2]
    assert any("结构化预检查补漏：food" in note for note in trace.conflicts)
    assert only_status(output["facts"], "food_or_drink") == "confirmed"


def test_food_followup_empty_output_creates_no_food_finding(tmp_path):
    first = {
        "scene_description": "学生坐在实验台前做记录", "items": [],
        "relations": [],
        "ppe_precheck": {"people": [{
            "person_id": "p1", "location": "实验台前", "visible": True,
            "face_visible": True, "hands_visible": True, "body_visible": True,
            "goggles": True, "gloves": True, "coat": True,
            "task_type": "data_recording", "chemical_handling": False,
            "confidence": 0.95, "check_type": "ppe", "source": "ppe_precheck",
        }]},
        "reagent_checks": [], "tool_requests": [],
    }
    llm = CombinedLLM([first, {"obstructions": []}, {"extra_items": []}])
    agent = PerceptionAgent(llm, strategy(), registry=RegistryStub(), lab_items=[])
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")

    output, trace = agent.run(image, "chemistry_lab")

    assert llm.calls == 3
    assert not [row for row in evaluate_risk(output["facts"])
                if row["risk_type"] == "food_or_drink"]


def test_shelf_fastpath_audit_fields_survive_risk_agent_and_review(tmp_path):
    facts = {
        "items": [{
            "id": "bottle", "kind": "reagent_container", "name": "试剂瓶",
            "confidence": 0.95, "location": "台面", "source": "yolo",
        }],
        "reagent_checks": [{
            "item_id": "bottle", "check_type": "label", "source": "label_precheck",
            "confidence": 0.95, "label_status": "missing", "label_check_complete": False,
            "label_region_visible": True, "ghs_visible": False, "label_text": "",
            "placement": "shelf",
        }],
    }
    row = next(r for r in evaluate_risk(facts) if r["risk_type"] == "reagent_management")
    finding = analyzed_rule_finding(tmp_path, row=row, facts=facts)
    assert (finding.status, finding.severity, finding.confidence) == ("confirmed", "medium", 0.95)
    assert finding.fastpath == "shelf_visible_region"
    assert finding.label_check_complete is False
    assert finding.needs_human_review is True
    assert finding.human_review_reason == "shelf_fastpath_incomplete_label_check"
    assert finding.evidence_caveat == "visible_region_only_not_full_label_or_storage_mechanism_proof"

    reviewed, _ = EvidenceReviewAgent(CombinedLLM([]), strategy()).run([finding])
    after = reviewed[0]
    assert after.status == "confirmed"
    assert after.fastpath == "shelf_visible_region"
    assert after.label_check_complete is False
    assert after.needs_human_review is True
    assert after.human_review_reason == "shelf_fastpath_incomplete_label_check"
    assert after.arbitration["input"]["fastpath"] == "shelf_visible_region"
    assert any(e.get("fact") == "shelf 快通道审计" for e in after.evidence_chain)


def _ppe_pipeline_result():
    result = combined_result()
    result["relations"] = []
    result["ppe_precheck"] = {"people": [{
        "person_id": "p1", "location": "通风橱前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "chemical_handling": True, "task_type": "chemical_handling",
        "confidence": 0.95, "check_type": "ppe", "source": "ppe_precheck",
    }]}
    return result


def test_pipeline_goggles_veto_writes_post_arbitration_audit(tmp_path, project_root, monkeypatch):
    import ppe_zoom

    monkeypatch.setattr(ppe_zoom, "enabled", lambda strategy=None: True)
    monkeypatch.setattr(ppe_zoom, "scan_image", lambda *args, **kwargs: {
        "status": "ok", "people": 0, "any_without_goggles": False, "goggles_positions": [],
    })
    monkeypatch.setattr(ppe_zoom, "has_goggles", lambda image: True)
    image = tmp_path / "ppe.jpg"
    image.write_bytes(b"fake")
    pipeline = SafetyAnalysisPipeline(project_root, project_root / "configs" / "strategy_current.json", force_mock=True)
    pipeline.llm = CombinedLLM([_ppe_pipeline_result(), {"obstructions": []}, {"items": [], "relations": []}])
    pipeline.lab_item_recognizer = None

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")

    finding = next(row for row in report.findings if row.risk_type == "ppe_missing")
    assert (finding.status, finding.severity) == ("uncertain", "uncertain")
    assert finding.review_verdict == "goggles_detected_veto"
    assert finding.needs_human_review is True
    assert finding.confidence <= 0.49
    audit = finding.arbitration
    assert audit["selected_source"] == "goggles_detected_veto"
    assert audit["review_opinion"]["verdict"] == "uncertain"
    assert audit["post_arbitration"]["before"]["status"] == "confirmed"
    assert audit["post_arbitration"]["after"]["status"] == "uncertain"
    assert "检测器" in audit["reason"]


def test_pipeline_ppe_zoom_rule_reentry_has_audit(tmp_path, project_root, monkeypatch):
    import ppe_zoom

    monkeypatch.setattr(ppe_zoom, "enabled", lambda strategy=None: True)
    monkeypatch.setattr(ppe_zoom, "scan_image", lambda *args, **kwargs: {
        "status": "ok", "people": 1, "any_without_goggles": True, "goggles_positions": [],
    })
    monkeypatch.setattr(ppe_zoom, "has_goggles", lambda image: False)
    image = tmp_path / "ppe_zoom.jpg"
    image.write_bytes(b"fake")
    result = combined_result()
    result["relations"] = []
    result["ppe_precheck"] = {"people": []}
    pipeline = SafetyAnalysisPipeline(project_root, project_root / "configs" / "strategy_current.json", force_mock=True)
    pipeline.llm = CombinedLLM([result, {"obstructions": []}, {"items": [], "relations": []}])
    pipeline.lab_item_recognizer = None

    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")

    finding = next(row for row in report.findings if row.risk_type == "ppe_missing")
    assert finding.rule_id == "RR-PPE-MISSING-001"
    assert finding.status in ("confirmed", "warning")
    audit = finding.arbitration
    assert audit["selected_source"] == "ppe_zoom:rule_reentry"
    assert audit["post_arbitration"]["action"] == "rule_reentry"
    assert audit["review_opinion"]["source"] == "ppe_zoom:rule_reentry"

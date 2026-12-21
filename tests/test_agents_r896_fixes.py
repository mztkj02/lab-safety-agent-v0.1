# -*- coding: utf-8 -*-
"""r896 audit fixes for agents.py (A-01..A-04).

These tests are intentionally small and offline; they use scripted fake LLMs only.
"""
from pathlib import Path

import pytest

from agents import EvidenceReviewAgent, PerceptionAgent, RiskAnalysisAgent
from models import RiskFinding


RISK_TYPES = [
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
]


def _strategy(*, use_review_llm=False, use_analysis_llm=False):
    return {
        "risk_types": list(RISK_TYPES),
        "prompts": {},
        "agents": {
            "perception": {
                "combined_precheck": True,
                "max_tool_rounds": 1,
                "high_confidence_threshold": 0.85,
            },
            "analysis": {"use_llm": use_analysis_llm},
            "review": {"use_llm": use_review_llm, "skip_high_confidence": False},
        },
        "review": {"min_confidence": 0.45, "min_evidence_len": 8},
    }


def _make_agent(llm, registry, lab_items=None):
    agent = PerceptionAgent(llm, _strategy(), registry=registry, lab_items=lab_items or [])
    # ppe_zoom uses a real image detector; these scripted tests isolate the agent logic.
    agent._inspect_ppe_zoom = lambda image_path: ({}, "test skip", 0)
    return agent


class _CropRegistry:
    max_rounds = 1

    def __init__(self, crop_image):
        self.crop_image = crop_image
        self.requests = []

    def manifest(self):
        return "可用工具：crop_region"

    def execute_all(self, requests, image_path):
        self.requests.extend(requests)
        return "已裁剪关键区域", [self.crop_image], [
            {"tool": "crop_region", "ok": True, "summary": "裁剪完成", "reason": "看清眼部"}
        ]


class _CropLLM:
    is_simulated = False
    mode = "api"
    model = "fake"

    def __init__(self):
        self.tasks = []
        self.combined_calls = 0

    def analyze_images(self, prompt, images, task="perception"):
        self.tasks.append(task)
        if task == "perception_combined":
            self.combined_calls += 1
            if self.combined_calls == 1:
                return {
                    "scene_description": "实验台前一人未戴护目镜，正在操作",
                    "items": [],
                    "extra_items": [],
                    "relations": [],
                    "spills": [],
                    "obstructions": [],
                    "ppe_precheck": {"people": [{
                        "person_id": "p1", "location": "实验台前", "visible": True,
                        "face_visible": True, "hands_visible": True, "body_visible": True,
                        "goggles": False, "gloves": True, "coat": True,
                        "task_type": "chemical_handling", "chemical_handling": True,
                        "confidence": 0.80, "check_type": "ppe", "source": "ppe_precheck",
                    }]},
                    "reagent_checks": [],
                    "tool_requests": [{
                        "tool": "crop_region",
                        "args": {"left": 0.1, "top": 0.1, "right": 0.5, "bottom": 0.5},
                        "reason": "看清眼部",
                    }],
                }
            # A terse second-round answer: it omits ppe_precheck entirely.
            return {
                "scene_description": "局部放大：人物眼部清楚",
                "items": [], "extra_items": [], "relations": [], "spills": [],
                "obstructions": [], "ppe_precheck": {"people": []},
                "reagent_checks": [], "tool_requests": [],
            }
        if task == "perception_obstruction":
            return {"obstructions": []}
        return {}

    def complete_json(self, system, user):
        return {"results": []}


def test_a01_crop_followup_keeps_prior_confirmed_risk_and_facts(tmp_path):
    image = tmp_path / "a.jpg"
    crop = tmp_path / "crop.jpg"
    image.write_bytes(b"fake")
    crop.write_bytes(b"fake")
    llm = _CropLLM()
    registry = _CropRegistry(crop)
    agent = _make_agent(llm, registry)

    output, trace = agent.run(image, "chemistry_lab")

    ppe = [f for f in output["rule_findings"] if f["risk_type"] == "ppe_missing"]
    assert ppe, "crop follow-up must not erase the prior confirmed ppe risk"
    assert ppe[0]["status"] == "confirmed"
    assert ppe[0]["confidence"] == 0.8
    assert len(output["facts"].get("ppe_checks") or []) == 1, "merged crop reply must not duplicate rows"
    assert len(trace.tool_calls) == 1
    assert any("局部复核" in note for note in trace.conflicts)


def test_a01_merge_after_tool_dedupes_by_identity_and_keeps_old_fields():
    previous = {
        "items": [{"id": "bottle", "name": "旧名字", "confidence": 0.8, "note": "keep-me"}],
        "relations": [{"left_id": "a", "right_id": "b", "distance_cm": 20, "confidence": 0.8}],
        "ppe_checks": [{"person_id": "p1", "goggles": False, "confidence": 0.8}],
        "reagent_checks": [], "spills": [], "obstructions": [], "chemical_equalities": [],
        "zones": {"a": "bench"}, "scene_description": "旧描述",
    }
    current = {
        "items": [{"id": "bottle", "name": "新名字", "confidence": 0.9}],
        "relations": [{"left_id": "a", "right_id": "b", "distance_cm": 5, "confidence": 0.9}],
        "ppe_checks": [{"person_id": "p1", "goggles": False, "confidence": 0.9}],
        "reagent_checks": [], "spills": [], "obstructions": [], "chemical_equalities": [],
        "zones": {"b": "bench"}, "scene_description": "新描述",
    }

    merged = PerceptionAgent._merge_facts_after_tool(previous, current)

    assert len(merged["items"]) == 1
    assert merged["items"][0] == {"id": "bottle", "name": "新名字", "confidence": 0.9, "note": "keep-me"}
    assert len(merged["relations"]) == 1 and merged["relations"][0]["distance_cm"] == 5
    assert len(merged["ppe_checks"]) == 1 and merged["ppe_checks"][0]["confidence"] == 0.9
    assert merged["zones"] == {"a": "bench", "b": "bench"}
    assert "旧描述" in merged["scene_description"] and "新描述" in merged["scene_description"]


class _ReagentLLM:
    is_simulated = False
    mode = "api"
    model = "fake"

    def __init__(self, first, followup):
        self.first = first
        self.followup = followup
        self.tasks = []

    def analyze_images(self, prompt, images, task="perception"):
        self.tasks.append(task)
        if task == "perception_combined":
            return self.first
        if task == "perception_obstruction":
            return {"obstructions": []}
        if task == "perception_combined_followup":
            return self.followup
        return {}

    def complete_json(self, system, user):
        return {"results": []}


def _reagent_first():
    return {
        "scene_description": "实验台上有两个试剂瓶",
        "items": [{
            "id": "bottle", "kind": "reagent_container", "name": "试剂瓶",
            "confidence": 0.95, "location": "实验台",
        }],
        "extra_items": [{
            "id": "bottle2", "kind": "reagent_container", "name": "透明试剂瓶",
            "confidence": 0.95, "location": "实验台",
        }],
        "reagent_checks": [{
            "item_id": "bottle", "check_type": "label", "source": "label_precheck",
            "confidence": 0.95, "label_status": "missing", "label_check_complete": True,
            "label_region_visible": False, "ghs_visible": False, "label_text": "",
        }],
        "obstructions": [], "spills": [], "ppe_precheck": {"people": []},
        "tool_requests": [],
    }


def _reagent_status(output):
    rows = [f for f in output["rule_findings"] if f["risk_type"] == "reagent_management"]
    assert len(rows) == 1
    return rows[0]["status"]


def test_a03_truthy_followup_without_reagent_checks_does_not_set_rechecked(tmp_path):
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    # A second reagent-like item without a check triggers the "reagent" missing task.
    llm = _ReagentLLM(_reagent_first(), {"scene_description": "补充检查完成"})
    agent = _make_agent(llm, _CropRegistry(image))

    output, trace = agent.run(image, "chemistry_lab")

    assert "perception_combined_followup" in llm.tasks
    assert output["facts"].get("reagent_rechecked") is not True
    assert _reagent_status(output) == "uncertain"


def test_a03_model_supplied_reagent_rechecked_is_not_trusted(tmp_path):
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    first = _reagent_first()
    first.pop("extra_items")
    first["reagent_rechecked"] = True
    # No followup data is returned; the only source of the flag would be model JSON.
    llm = _ReagentLLM(first, {})
    agent = _make_agent(llm, _CropRegistry(image))

    output, _ = agent.run(image, "chemistry_lab")

    assert output["facts"].get("reagent_rechecked") is not True
    assert _reagent_status(output) == "uncertain"


class _ReviewLLM:
    is_simulated = False
    mode = "api"
    model = "fake"

    def __init__(self, severity):
        self.severity = severity

    def analyze_images(self, prompt, images, task="perception"):
        return {}

    def complete_json(self, system, user):
        return {"results": [{"index": 0, "verdict": "confirmed", "severity": self.severity, "reason": "ok"}]}


def _review_finding():
    return RiskFinding(
        risk_type="ppe_missing", severity="high",
        evidence="清楚看到实验台前的人未戴护目镜", location="实验台",
        confidence=0.9, recommendation="", uncertainty="", status="analyzed",
        rule_ids=["RR-TEST"], rule_status="confirmed",
    )


def test_a02_already_rejected_rule_finding_is_agreement_not_new_conflict(tmp_path):
    finding = RiskFinding(
        risk_type="ppe_missing", severity="uncertain",
        evidence="该人员仅记录数据，未进行化学操作，仅未戴手套不构成该风险",
        location="实验台", confidence=0.9, status="rejected",
        rule_ids=["RR-PPE-X"], rule_status="rejected",
    )
    reviewed, trace = EvidenceReviewAgent(_ReviewLLM("uncertain"), _strategy(), enabled=True).run([finding])

    item = reviewed[0]
    assert item.status == "rejected"
    assert item.needs_human_review is False
    assert item.disagreement == ""
    assert not any("[冲突]" in note for note in trace.conflicts)


@pytest.mark.parametrize("severity", ["critical", "严重", ["high"], {"level": "high"}, 7])
def test_a04_review_invalid_severity_is_ignored(severity):
    reviewed, _ = EvidenceReviewAgent(
        _ReviewLLM(severity), _strategy(use_review_llm=True), enabled=True,
    ).run([_review_finding()])

    assert reviewed[0].severity == "high"
    assert reviewed[0].status == "confirmed"


class _AnalysisLLM:
    is_simulated = False
    mode = "api"
    model = "fake"

    def __init__(self, severity):
        self.severity = severity

    def analyze_images(self, prompt, images, task="perception"):
        return {}

    def complete_json(self, system, user):
        return {"results": [{
            "index": 0, "severity": self.severity, "confidence": 0.9, "recommendation": "x",
        }]}


@pytest.mark.parametrize("severity", ["critical", ["high"], {"level": "high"}, 7])
def test_a04_legacy_analysis_invalid_severity_falls_back_to_default(severity):
    agent = RiskAnalysisAgent(
        _AnalysisLLM(severity), None, None, _strategy(use_analysis_llm=True),
        use_rules=False, use_memory=False, use_risk_rules=False,
    )
    findings, _ = agent.run({"findings": [{
        "risk_type": "ppe_missing", "severity": "high",
        "evidence": "清楚看到实验台前的人未戴护目镜", "confidence": 0.9,
        "location": "实验台",
    }]})

    assert findings[0].severity == "uncertain"

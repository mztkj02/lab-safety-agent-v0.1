# -*- coding: utf-8 -*-
"""P2 audit-agents regressions: A-08 obstruction placeholder, A-10 gate CLI hash."""
import json
from pathlib import Path

import pytest

import risk_policy_gate as gate
from agents import PerceptionAgent, RiskAnalysisAgent
from risk_policy_profile import effective_policy_hash, load_policy


def _strategy():
    return {
        "risk_types": ["ppe_missing", "reagent_management", "flammable_near_heat",
                       "food_or_drink", "spill_or_obstruction"],
        "prompts": {},
        "agents": {
            "perception": {"combined_precheck": True, "max_tool_rounds": 1,
                           "high_confidence_threshold": 0.85},
            "analysis": {"use_llm": False},
            "review": {"use_llm": False, "skip_high_confidence": True},
        },
    }


class _ObstructionLLM:
    is_simulated = False
    mode = "api"
    model = "fake"

    def __init__(self):
        self.tasks = []

    def analyze_images(self, prompt, images, task="perception"):
        self.tasks.append(task)
        if task == "perception_combined":
            return {
                "scene_description": "通道被纸箱堵死，地面有液体",
                "items": [{"id": "box", "kind": "other", "name": "纸箱",
                           "confidence": 0.95, "location": "通道"}],
                "obstructions": [], "spills": [], "reagent_checks": [],
                "ppe_precheck": {"people": []}, "tool_requests": [],
            }
        if task == "perception_obstruction":
            return {"obstructions": []}
        if task == "perception_combined_followup":
            return {"spills": []}
        return {}

    def complete_json(self, system, user):
        return {"results": []}


def _obstruction_agent():
    agent = PerceptionAgent(_ObstructionLLM(), _strategy(), registry=None, lab_items=[])
    agent._inspect_ppe_zoom = lambda image_path: ({}, "test skip", 0)
    return agent


def test_a08_obstruction_placeholder_survives_later_followup(tmp_path):
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    agent = _obstruction_agent()

    output, trace = agent.run(image, "chemistry_lab")

    assert "perception_combined_followup" in agent.llm.tasks
    assert output["facts"].get("obstructions"), "uncertain obstruction placeholder must survive merge"
    assert any(row.get("id") == "obstruction_precheck_unverified"
               for row in output["facts"]["obstructions"])
    rows = [f for f in output["rule_findings"] if f["risk_type"] == "spill_or_obstruction"]
    assert rows and any(row.get("status") == "uncertain" for row in rows)


def test_a08_real_obstruction_after_placeholder_replaces_placeholder():
    old = {"obstructions": [{
        "id": "obstruction_precheck_unverified", "validation_error": "missing_obstruction_precheck",
    }]}
    new = {"obstructions": [{"id": "real_box", "obstructs": True, "blocks_path": True}]}
    merged = PerceptionAgent._merge_precheck_results(old, new)
    assert [row.get("id") for row in merged["obstructions"]] == ["real_box"]


def test_a10_show_policy_hash_runs_without_candidate(capsys):
    rc = gate.main(["--show-policy-hash"])
    out = capsys.readouterr().out.strip()
    assert rc == 0
    assert out == effective_policy_hash(load_policy())


def test_a10_candidate_evaluation_still_works(capsys):
    candidate = json.dumps({"risk_type": "ppe_missing", "case_006": True})
    rc = gate.main(["--candidate-json", candidate])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["decision"] == "suppressed"
    assert payload["confirmed_findings"] == 0


class _EvidenceRetriever:
    def __init__(self):
        self.calls = []

    def retrieve_for_finding(self, risk_type, evidence="", top_k=2):
        self.calls.append((risk_type, evidence))
        if evidence == "left evidence":
            return [{"rule_id": "rule-left", "default_severity": "high",
                     "recommendation": "left recommendation", "source": "test-left"}]
        return [{"rule_id": "rule-right", "default_severity": "low",
                 "recommendation": "right recommendation", "source": "test-right"}]


def test_a07_rule_cache_key_distinguishes_evidence():
    retriever = _EvidenceRetriever()
    agent = RiskAnalysisAgent(
        None, retriever, None, {"risk_types": ["ppe_missing"], "prompts": {}},
        use_rules=True, use_memory=False, use_risk_rules=True,
    )

    left = agent._collect_context({"risk_type": "ppe_missing", "evidence": "left evidence"})
    right = agent._collect_context({"risk_type": "ppe_missing", "evidence": "right evidence"})

    assert len(retriever.calls) == 2, "cache must not reuse rules from different evidence"
    assert left["rule_ids"] == ["rule-left"] and left["default_severity"] == "high"
    assert right["rule_ids"] == ["rule-right"] and right["default_severity"] == "low"
    # Same evidence still hits the cache.
    agent._collect_context({"risk_type": "ppe_missing", "evidence": "left evidence"})
    assert len(retriever.calls) == 2


class _LegacyPPELLM:
    is_simulated = False
    mode = "api"
    model = "fake"

    def __init__(self):
        self.tasks = []
        self.prompts = []

    def analyze_images(self, prompt, images, task="perception"):
        self.tasks.append(task)
        self.prompts.append(prompt)
        if task == "ppe_check":
            return {"people": [{
                "goggles": False, "gloves": True, "coat": True, "note": "实验台前一人",
            }]}
        return {"scene_description": "实验台前一人", "findings": []}

    def complete_json(self, system, user):
        return {"results": []}


def _legacy_strategy(*, ppe_check, combined_precheck=False):
    return {
        "risk_types": ["ppe_missing", "reagent_management", "flammable_near_heat",
                       "food_or_drink", "spill_or_obstruction"],
        "prompts": {},
        "agents": {"perception": {
            "combined_precheck": combined_precheck,
            "ppe_check": ppe_check,
        }},
    }


def test_a09_legacy_ppe_check_runs_without_registry(tmp_path, monkeypatch):
    monkeypatch.delenv("SAFETY_PPE_CHECK", raising=False)
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    llm = _LegacyPPELLM()
    agent = PerceptionAgent(
        llm, _legacy_strategy(ppe_check=True), registry=None, plan_tools=True,
    )

    agent.run(image, "chemistry_lab")

    assert "ppe_check" in llm.tasks, "registry=None must not silently skip the independent PPE precheck"
    assert agent.last_verified
    assert "未戴护目镜" in agent.last_verified
    perception_prompts = [
        prompt for task, prompt in zip(llm.tasks, llm.prompts) if task == "perception"
    ]
    assert perception_prompts and "【PPE 预检查" in perception_prompts[0]


def test_a09_ppe_check_false_does_not_call(tmp_path, monkeypatch):
    monkeypatch.delenv("SAFETY_PPE_CHECK", raising=False)
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    llm = _LegacyPPELLM()
    agent = PerceptionAgent(
        llm, _legacy_strategy(ppe_check=False), registry=None, plan_tools=True,
    )

    agent.run(image, "chemistry_lab")

    assert "ppe_check" not in llm.tasks
    assert agent.last_verified == ""


def test_a09_ppe_check_still_requires_plan_tools(tmp_path, monkeypatch):
    monkeypatch.delenv("SAFETY_PPE_CHECK", raising=False)
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    llm = _LegacyPPELLM()
    agent = PerceptionAgent(
        llm, _legacy_strategy(ppe_check=True), registry=None, plan_tools=False,
    )

    agent.run(image, "chemistry_lab")

    assert "ppe_check" not in llm.tasks

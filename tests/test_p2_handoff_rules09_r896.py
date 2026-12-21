# -*- coding: utf-8 -*-
"""RULES-09 handoff 回归（p2-handoff-rules09）：旧 local/cloud 双候选仲裁接口废弃。

修前红：
- pipeline / RiskAnalysisAgent 仍 import 并调用 arbitrate_findings，但没有任何生产
  候选生产者给出 perception["arbitration"]，是死分支；
- 手工注入的 legacy arbitration（local confirmed vs cloud rejected）仍会把结果改写为
  uncertain / selected_source=none —— 证明旧分支仍在暗中生效；
- docs/AGENT_ARCHITECTURE.md 未标 deprecated。

修后：
- 两个模块不再绑定/调用 arbitrate_findings，旧 perception["arbitration"] 被忽略；
- 默认链路仍由 EvidenceReviewAgent._finalize_rule_arbitration 写调度审计
  （selected_source=rules/review/simulated），并明确不会走 local/cloud/none 旧口径；
- 旧函数本体保留在 risk_rules（其既有单测仍通过），文档标 DEPRECATED。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import agents as agents_mod  # noqa: E402
import pipeline as pipeline_mod  # noqa: E402
from agents import EvidenceReviewAgent, RiskAnalysisAgent  # noqa: E402


class _LLM:
    mode = "api"
    model = "fake"
    is_simulated = False

    def complete_json(self, system, user):  # noqa: ARG002
        return {"results": []}

    def analyze_images(self, prompt, images, task="perception"):  # noqa: ARG002
        raise AssertionError("本用例不应调用感知模型")


class _Retriever:
    def retrieve_for_finding(self, *a, **k):  # noqa: ARG002
        return []


class _Memory:
    def retrieve(self, *a, **k):  # noqa: ARG002
        return []


STRATEGY = {
    "risk_types": ["ppe_missing", "reagent_management", "flammable_near_heat",
                   "food_or_drink", "spill_or_obstruction", "packaging_damage", "container_bulging"],
    "prompts": {},
    "agents": {
        "analysis": {"use_llm": False},
        "review": {"use_llm": False, "skip_high_confidence": True},
    },
    "review": {},
}


def _rule_row(status="confirmed", confidence=0.95):
    return {
        "risk_type": "ppe_missing", "rule_id": "RR-PPE-MISSING-001",
        "matched_rule_ids": ["RR-PPE-MISSING-001"],
        "severity": "medium" if status == "confirmed" else "uncertain",
        "confidence": confidence, "status": status,
        "evidence": "结构化预检查确认人员未佩戴护目镜",
        "location": "人物头部", "uncertainty": "", "recommendation": "补齐 PPE",
        "evidence_chain": [
            {"fact": "visible", "source": "ppe_precheck", "value": True},
            {"fact": "goggles", "source": "ppe_precheck", "value": False},
            {"fact": "confidence", "source": "ppe_precheck", "value": confidence},
        ],
    }


def test_legacy_arbitrate_findings_is_not_imported_by_pipeline_or_agents():
    assert not hasattr(pipeline_mod, "arbitrate_findings"), (
        "pipeline 不应再 import 旧的 arbitrate_findings（RULES-09：无生产调用，死分支已删）"
    )
    assert not hasattr(agents_mod, "arbitrate_findings"), (
        "agents 不应再 import 旧的 arbitrate_findings（RiskAnalysisAgent.run 同构死分支已删）"
    )
    pipeline_src = (ROOT / "src" / "pipeline.py").read_text(encoding="utf-8")
    agents_src = (ROOT / "src" / "agents.py").read_text(encoding="utf-8")
    assert 'arbitration.get("local")' not in pipeline_src
    assert 'arbitration.get("local")' not in agents_src
    assert 'agent="调度 Agent"' not in pipeline_src


def test_legacy_injected_arbitration_is_ignored_and_default_rule_path_is_used(tmp_path):
    """旧 perception['arbitration'] 不再改变结果；真实 rule_findings 直接产出规则状态。"""
    agent = RiskAnalysisAgent(
        _LLM(), _Retriever(), _Memory(), copy.deepcopy(STRATEGY),
        use_rules=False, use_memory=False, use_risk_rules=True,
    )
    perception = {
        "facts": {},
        "rule_findings": [_rule_row("confirmed", 0.95)],
        "findings": [_rule_row("confirmed", 0.95)],
        # 旧 local/cloud 双候选接口的输入（若有调用会把 confirmed vs rejected 改判 uncertain）
        "arbitration": {
            "local": [_rule_row("confirmed", 0.95)],
            "cloud": [_rule_row("rejected", 0.0)],
        },
    }
    findings, _ = agent.run(perception)
    assert len(findings) == 1
    assert findings[0].status == "confirmed", (
        "旧 perception['arbitration'] 不应再被 arbitrate_findings 采纳（修前会被改判 uncertain）"
    )
    audit = findings[0].arbitration
    assert audit.get("selected_source") == "rules"
    assert audit.get("selected_source") not in {"local", "cloud", "none"}


def test_default_review_arbitration_audit_is_review_chain_not_legacy(tmp_path):
    """默认链路的调度审计来自 EvidenceReviewAgent 的规则型仲裁（selected_source=rules）。"""
    agent = RiskAnalysisAgent(
        _LLM(), _Retriever(), _Memory(), copy.deepcopy(STRATEGY),
        use_rules=False, use_memory=False, use_risk_rules=True,
    )
    findings, _ = agent.run({"facts": {}, "rule_findings": [_rule_row("confirmed", 0.95)]})
    reviewed, _ = EvidenceReviewAgent(_LLM(), copy.deepcopy(STRATEGY)).run(findings)
    audit = reviewed[0].arbitration
    assert reviewed[0].status == "confirmed"
    assert audit["selected_source"] == "rules"
    assert audit["review_opinion"]["source"] == "deterministic"
    assert audit["review_opinion"]["verdict"] == "confirmed"
    assert audit["input"]["rule_id"] == "RR-PPE-MISSING-001"


def test_docs_mark_local_cloud_arbitration_deprecated():
    doc = (ROOT / "docs" / "AGENT_ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "DEPRECATED" in doc
    assert "arbitrate_findings" in doc
    assert "local/cloud" in doc

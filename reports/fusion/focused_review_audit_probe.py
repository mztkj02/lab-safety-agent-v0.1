#!/usr/bin/env python3
"""只读内存探针：复核 focused_review 旁路与 evidence_rules 默认开关的实际行为。

不写业务代码、不访问网络、不跑 blind_v1、不改 configs/src/tests。
所有模型回答、上游 Agent 输出均为内存中的合成 fixture。

运行：
    .venv/Scripts/python.exe reports/fusion/focused_review_audit_probe.py
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import evidence_rules  # noqa: E402
import focused_review  # noqa: E402
import llm  # noqa: E402
import pipeline  # noqa: E402
from agents import EvidenceReviewAgent  # noqa: E402
from models import AgentTrace, RiskFinding  # noqa: E402
from risk_rules import arbitrate_findings  # noqa: E402

R1_TEXT = "酒精灯火焰直接加热烧杯中的液体"
R2_TEXT = "地面上有明显的水渍，可能是液体泄漏"
NEAR_HEAT_EVIDENCE = "实验台上的本生灯火焰旁约10cm处有纸巾，未见防火隔板"
FLAMMABLE_ANSWER = {
    "has_heat_source": True,
    "has_combustible_near_heat": True,
    "pairs": [{
        "heat": "本生灯", "heat_active": True, "fuel": "纸巾",
        "is_combustible": True, "same_surface": True, "distance_cm": 10,
        "distance_verified": True, "touching": False, "protective_barrier": False,
        "confidence": 0.9, "evidence": "本生灯火焰旁约10cm有纸巾，无隔板",
    }],
    "evidence": NEAR_HEAT_EVIDENCE,
}
FLAMMABLE_ANSWER_R1_TEXT = {
    **FLAMMABLE_ANSWER,
    "evidence": R1_TEXT,
}

ENV_KEYS = (
    "SAFETY_FOCUSED_DS_REVIEW", "SAFETY_FOCUSED_DS_INCLUDE_NEW",
    "SAFETY_RECHECK", "SAFETY_PPE_ZOOM",
)


def _saved_env() -> dict[str, str | None]:
    return {key: os.environ.get(key) for key in ENV_KEYS}


def _restore_env(saved: dict[str, str | None]) -> None:
    for key, value in saved.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


def _local_candidate(evidence: str) -> dict:
    return {
        "risk_type": "flammable_near_heat",
        "severity": "high",
        "evidence": evidence,
        "location": "通风橱",
        "confidence": 0.90,
        "recommendation": "移走可燃物或加装隔板。",
        "status": "confirmed",
        "rule_id": "RR-FLAMMABLE-HEAT-001",
        "matched_rule_ids": ["RR-FLAMMABLE-HEAT-001"],
        "rule_ids": ["RR-FLAMMABLE-HEAT-001"],
        "evidence_chain": [
            {"fact": "heat_active", "source": "facts", "value": True},
            {"fact": "combustible_near_heat", "source": "facts", "value": True},
            {"fact": "distance_cm", "source": "facts", "value": 10},
        ],
        "rule_status": "confirmed",
        "rule_facts": {},
        "arbitration": {},
    }


def _focus_summary(finding: dict) -> dict:
    return {
        "risk_type": finding.get("risk_type"),
        "severity": finding.get("severity"),
        "status": finding.get("status"),
        "confidence": finding.get("confidence"),
        "rule_id": finding.get("rule_id"),
        "rule_ids": finding.get("rule_ids"),
        "rule_status": finding.get("rule_status"),
        "review_verdict": finding.get("review_verdict"),
        "needs_human_review": finding.get("needs_human_review"),
        "disagreement": finding.get("disagreement"),
        "analysis_severity": finding.get("analysis_severity"),
        "arbitration": finding.get("arbitration"),
        "rule_facts": finding.get("rule_facts"),
        "evidence": finding.get("evidence"),
        "evidence_chain": finding.get("evidence_chain"),
        "human_review_reason": finding.get("human_review_reason"),
        "human_review_prompt": finding.get("human_review_prompt"),
    }


def _evidence_probe() -> dict:
    """直接单测 evidence_rules 的 R1/R2 命中与状态变更。"""
    def make(risk_type: str, evidence: str) -> RiskFinding:
        return RiskFinding(
            risk_type=risk_type, severity="high", confidence=0.85,
            evidence=evidence, location="通风橱", status="confirmed",
            rule_id="RR-FLAMMABLE-HEAT-001" if risk_type == "flammable_near_heat" else "RR-SPILL-001",
            rule_ids=["RR-FLAMMABLE-HEAT-001"] if risk_type == "flammable_near_heat" else ["RR-SPILL-001"],
            rule_status="confirmed", review_verdict="confirmed",
        )

    def run(enabled) -> dict:
        items = [
            make("flammable_near_heat", R1_TEXT),
            make("spill_or_obstruction", R2_TEXT),
        ]
        result, counts = evidence_rules.apply_rules(items, enabled)
        return {
            "enabled": list(enabled),
            "counts": counts,
            "status": [item.status for item in result],
            "severity": [item.severity for item in result],
            "review_verdict": [item.review_verdict for item in result],
            "rule_status_after": [item.rule_status for item in result],
            "uncertainty": [item.uncertainty for item in result],
        }

    return {
        "match_rule_R1_text": evidence_rules.match_rule("flammable_near_heat", R1_TEXT),
        "match_rule_R2_text": evidence_rules.match_rule("spill_or_obstruction", R2_TEXT),
        "module_DEFAULT_RULES": list(evidence_rules.DEFAULT_RULES),
        "pipeline_fallback_rules": ["R1", "R2"],
        "pipeline_call_with_current_config_equivalent": run(()),
        "pipeline_call_with_R1_R2_enabled": run(("R1", "R2")),
        "direct_apply_rules_default": run(evidence_rules.DEFAULT_RULES),
    }


def _arbitration_writeback_probe() -> dict:
    """独立验证：先仲裁保留 confirmed，再被 R1 降级，arbitration 是否回写。"""
    before_arb = arbitrate_findings(
        [_local_candidate(R1_TEXT)], [],
        review=[{"risk_type": "flammable_near_heat", "location": "通风橱",
                 "verdict": "confirmed", "reason": "合成 fixture：确认"}],
        facts={},
    )
    finding = pipeline._rule_finding_to_risk(before_arb[0], "probe.jpg", {})
    before = _focus_summary(finding.to_dict())
    _, counts = evidence_rules.apply_rules([finding], ("R1", "R2"))
    after = _focus_summary(finding.to_dict())
    return {
        "before": before,
        "after": after,
        "counts": counts,
        "arbitration_unchanged": before["arbitration"] == after["arbitration"],
        "rule_status_before": before["rule_status"],
        "rule_status_after": after["rule_status"],
    }


def _evidence_review_writeback_probe(strategy: dict) -> dict:
    """实际默认复核路径的 audit 形状：EvidenceReviewAgent 先写 arbitration，
    随后 apply_rules 若启用只改顶层状态，不回写 audit。"""
    finding = RiskFinding(
        risk_type="flammable_near_heat", severity="high", confidence=0.90,
        evidence=R1_TEXT, location="通风橱", status="confirmed",
        rule_id="RR-FLAMMABLE-HEAT-001", rule_ids=["RR-FLAMMABLE-HEAT-001"],
        rule_status="confirmed",
        evidence_chain=[
            {"fact": "heat_active", "source": "facts", "value": True},
            {"fact": "combustible_near_heat", "source": "facts", "value": True},
            {"fact": "distance_cm", "source": "facts", "value": 10},
        ],
    )
    stub_llm = SimpleNamespace(is_simulated=False, mode="api", calls=0)
    reviewed, _ = EvidenceReviewAgent(stub_llm, copy.deepcopy(strategy)).run([finding])
    before = _focus_summary(reviewed[0].to_dict())
    _, counts = evidence_rules.apply_rules(reviewed, ("R1", "R2"))
    after = _focus_summary(reviewed[0].to_dict())
    return {
        "before": before,
        "after": after,
        "counts": counts,
        "arbitration_unchanged": before["arbitration"] == after["arbitration"],
        "rule_status_before": before["rule_status"],
        "rule_status_after": after["rule_status"],
    }


def _make_pipeline_self(strategy: dict):
    return SimpleNamespace(
        memory=SimpleNamespace(perception_hints=lambda: ""),
        strategy=strategy,
        llm=SimpleNamespace(is_simulated=False, calls=0),
        flags={"use_rules": True, "use_memory": True, "use_review_agent": True,
               "use_agent_tools": False, "use_risk_rules": True},
        inventory_block="",
        analysis_mode="multi_agent",
        rules=None,
        tool_logger=SimpleNamespace(record=lambda *a, **k: None),
        _inventory_items=[],
        _frame_risk_facts=[],
        _frame_rule_findings=[],
    )


def _pipeline_scenario(strategy: dict, *, opinion_verdict: str, local_evidence: str,
                       focused_answer: dict) -> dict:
    """调用真实的 SafetyAnalysisPipeline._analyze_frame，仅替换上游 Agent 和模型回答。"""
    events: list[dict] = []
    focused_calls: list[dict] = []
    orig_perception = pipeline.PerceptionAgent
    orig_risk_agent = pipeline.RiskAnalysisAgent
    orig_review_agent = pipeline.EvidenceReviewAgent
    orig_arbitrate = pipeline.arbitrate_findings
    orig_apply = evidence_rules.apply_rules
    orig_review_image = focused_review.review_image
    orig_api_key = focused_review._api_key
    orig_analyze_images = llm.OpenAICompatibleVisionLLM.analyze_images

    class FakePerceptionAgent:
        last_facts: dict = {}
        last_rule_findings: list = []
        last_verified = ""

        def __init__(self, *args, **kwargs):
            pass

        def run(self, image_path, scenario):
            self.last_facts = {}
            self.last_rule_findings = []
            self.last_verified = ""
            candidate = _local_candidate(local_evidence)
            return {
                "scene_description": "合成审计探针画面",
                "facts": {},
                "rule_findings": [],
                "arbitration": {"local": [candidate], "cloud": []},
            }, AgentTrace(agent="感知 Agent", input_summary="fixture",
                          output_summary="合成候选")

    class FakeRiskAnalysisAgent:
        def __init__(self, *args, **kwargs):
            pass

        def set_verified(self, text):
            pass

        def run(self, perception):
            return [], AgentTrace(agent="风险分析 Agent", input_summary="fixture",
                                  output_summary="由仲裁 fixture 接管")

    class FakeEvidenceReviewAgent:
        def __init__(self, *args, **kwargs):
            self.last_opinions = []

        def set_verified(self, text):
            pass

        def run(self, findings, image_path=None):
            self.last_opinions = [{
                "risk_type": "flammable_near_heat", "location": "通风橱",
                "verdict": opinion_verdict, "reason": "合成 fixture 审核意见",
            }]
            return list(findings), AgentTrace(agent="证据复核 Agent",
                                               input_summary="fixture",
                                               output_summary="合成审核意见")

    def arbitrate_spy(local, cloud, **kwargs):
        out = orig_arbitrate(local, cloud, **kwargs)
        events.append({
            "stage": "arbitrate_findings",
            "local_arg_count": len(local),
            "cloud_arg_count": len(cloud),
            "output_count": len(out),
            "output_rule_ids": [row.get("rule_id") for row in out],
            "output_status": [row.get("status") for row in out],
        })
        return out

    def apply_spy(findings, enabled=evidence_rules.DEFAULT_RULES):
        before = [{"risk_type": f.risk_type, "status": f.status,
                   "arbitration": copy.deepcopy(f.arbitration)} for f in findings]
        out, counts = orig_apply(findings, enabled)
        after = [{"risk_type": f.risk_type, "status": f.status,
                  "review_verdict": f.review_verdict,
                  "arbitration": copy.deepcopy(f.arbitration)} for f in out]
        events.append({
            "stage": "apply_rules",
            "enabled_arg": list(enabled),
            "counts": counts,
            "before": before,
            "after": after,
        })
        return out, counts

    def review_image_spy(image_path, findings, lab_items):
        events.append({
            "stage": "focused_review.review_image:enter",
            "input_count": len(findings),
            "input_statuses": [f.status for f in findings],
            "input_rule_ids": [getattr(f, "rule_id", "") for f in findings],
        })
        out = orig_review_image(image_path, findings, lab_items)
        events.append({
            "stage": "focused_review.review_image:return",
            "added_count": len(out),
            "added_status": [f.status for f in out],
            "added_rule_ids": [f.rule_id for f in out],
        })
        return out

    def fake_analyze_images(self, prompt, images, task="perception"):
        focused_calls.append({
            "task": task,
            "model": getattr(self, "model", None),
            "base_url": getattr(self, "base_url", None),
        })
        if task == "focused_flammable_near_heat":
            return copy.deepcopy(focused_answer)
        return {}

    try:
        pipeline.PerceptionAgent = FakePerceptionAgent
        pipeline.RiskAnalysisAgent = FakeRiskAnalysisAgent
        pipeline.EvidenceReviewAgent = FakeEvidenceReviewAgent
        pipeline.arbitrate_findings = arbitrate_spy
        evidence_rules.apply_rules = apply_spy
        focused_review.review_image = review_image_spy
        focused_review._api_key = lambda: "probe-key"
        llm.OpenAICompatibleVisionLLM.analyze_images = fake_analyze_images

        os.environ["SAFETY_FOCUSED_DS_REVIEW"] = "triggered"
        os.environ.pop("SAFETY_FOCUSED_DS_INCLUDE_NEW", None)
        os.environ["SAFETY_RECHECK"] = "0"
        os.environ["SAFETY_PPE_ZOOM"] = "0"
        subject = _make_pipeline_self(copy.deepcopy(strategy))
        findings, traces = pipeline.SafetyAnalysisPipeline._analyze_frame(
            subject, Path("probe_focused_audit.jpg"), "chemistry_lab", None, 0,
            lab_items=[], lab_items_note="", process_states=[], sensor_fusion_prompt="",
        )
        return {
            "strategy_evidence_rules": strategy["agents"]["review"].get("evidence_rules"),
            "events": events,
            "focused_model_calls": focused_calls,
            "rule_counts_accumulated": getattr(subject, "rule_counts", {}),
            "frame_rule_findings_snapshot": copy.deepcopy(subject._frame_rule_findings),
            "findings": [_focus_summary(item.to_dict()) for item in findings],
            "num_findings": len(findings),
            "traces": [t.agent for t in traces],
        }
    finally:
        pipeline.PerceptionAgent = orig_perception
        pipeline.RiskAnalysisAgent = orig_risk_agent
        pipeline.EvidenceReviewAgent = orig_review_agent
        pipeline.arbitrate_findings = orig_arbitrate
        evidence_rules.apply_rules = orig_apply
        focused_review.review_image = orig_review_image
        focused_review._api_key = orig_api_key
        llm.OpenAICompatibleVisionLLM.analyze_images = orig_analyze_images


def _git_head() -> str:
    """只读记录运行时的分支 HEAD；审计基线仍固定为 466a2cf。"""
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=False,
        )
        return out.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def main() -> dict:
    saved_env = _saved_env()
    try:
        strategy = json.loads((ROOT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
        raw_config_value = strategy["agents"]["review"].get("evidence_rules")
        for key in ENV_KEYS:
            os.environ.pop(key, None)

        result = {
            "meta": {
                "audit_base_head": "466a2cf",
                "observed_head_at_run": _git_head(),
                "branch": "1218noon",
                "probe": "reports/fusion/focused_review_audit_probe.py",
                "synthetic_fixture": True,
                "network_calls": 0,
                "dotenv_loaded": False,
            },
            "config": {
                "agents.review.evidence_rules_raw": raw_config_value,
                "agents.review.evidence_rules_type": type(raw_config_value).__name__,
                "focused_review.enabled_without_env": focused_review.enabled(),
                "env_present_at_start": {key: saved_env[key] is not None for key in ENV_KEYS},
            },
            "evidence_rules_direct": _evidence_probe(),
            "arbitration_writeback_direct": _arbitration_writeback_probe(),
            "evidence_review_agent_writeback_direct": _evidence_review_writeback_probe(strategy),
        }

        # 场景 1：真实当前配置（evidence_rules=[]）；仲裁把候选降为 uncertain 后，
        # focused 在该候选之后被调用并直接补一个 confirmed。
        default_strategy = copy.deepcopy(strategy)
        result["pipeline_focused_default_config"] = _pipeline_scenario(
            default_strategy, opinion_verdict="uncertain",
            local_evidence=NEAR_HEAT_EVIDENCE, focused_answer=FLAMMABLE_ANSWER,
        )

        # 场景 2：仅在内存中把 evidence_rules 改为 ["R1","R2"]，证明 R1 会降级先有候选，
        # 但不会影响其后才 append 的 focused confirmed；且仲裁字段不回写。
        enabled_strategy = copy.deepcopy(strategy)
        enabled_strategy["agents"]["review"]["evidence_rules"] = ["R1", "R2"]
        result["pipeline_R1_R2_enabled_in_memory"] = _pipeline_scenario(
            enabled_strategy, opinion_verdict="confirmed",
            local_evidence=R1_TEXT, focused_answer=FLAMMABLE_ANSWER_R1_TEXT,
        )
        return result
    finally:
        _restore_env(saved_env)


if __name__ == "__main__":
    payload = main()
    target = Path(__file__).with_suffix(".json")
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

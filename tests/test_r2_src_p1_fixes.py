"""R2 复审 P1 回归：simulated 证据规则 / bool 配置 / judge 逐 claim / judge_error / verdict.

所有用例都是离线纯函数或临时对象，不调模型、不联网。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import active_evidence as ae  # noqa: E402
import experience_eval as ev  # noqa: E402
import mainpath_wiring_r884 as mw  # noqa: E402
import risk_judge_mainpath as rj  # noqa: E402
from evidence_rules import apply_rules  # noqa: E402
from models import RiskFinding  # noqa: E402


# ---------------------------------------------------------------------------
# R2-SRC-RULES-01：apply_rules 不得把 simulated 改成 uncertain+人审
# ---------------------------------------------------------------------------
def test_r2_rules_01_apply_rules_skips_simulated():
    f = RiskFinding(
        risk_type="flammable_near_heat", severity="high", confidence=0.8,
        evidence="酒精灯火焰直接加热烧杯中的液体", location="台面", status="simulated",
    )
    out, counts = apply_rules([f])
    assert counts == {}
    assert f.status == "simulated"
    assert not f.needs_human_review
    assert f.review_verdict != "rule_downgraded"
    # 对照组：confirmed 的同文案仍应被降级（规则本身没有被关掉）
    g = RiskFinding(
        risk_type="flammable_near_heat", severity="high", confidence=0.8,
        evidence="酒精灯火焰直接加热烧杯中的液体", location="台面", status="confirmed",
    )
    _, counts2 = apply_rules([g])
    assert counts2 == {"R1": 1} and g.status == "uncertain"


# ---------------------------------------------------------------------------
# R2F-02：active_evidence 布尔配置 "false"/"0"/"no"/"off" 不得当成 True
# ---------------------------------------------------------------------------
_ROWS = [{
    "risk_type": "spill_or_obstruction", "status": "uncertain", "confidence": 0.4,
    "bbox": [0, 0, 10, 10], "evidence": "疑似液体洒漏",
}]


@pytest.mark.parametrize("value", ["false", "0", "no", "off", "FALSE", " False "])
def test_r2f_02_active_evidence_false_strings_disable(value):
    out = ae.plan_active_evidence(copy.deepcopy(_ROWS), (100, 100), cfg={"enabled": value})
    assert out["enabled"] is False
    assert out["requests"] == []
    assert out["reason_code"] == "disabled"


def test_r2f_02_active_evidence_true_strings_and_trigger_flags():
    out = ae.plan_active_evidence(copy.deepcopy(_ROWS), (100, 100), cfg={"enabled": "true"})
    assert out["enabled"] is True and len(out["requests"]) == 1
    # trigger_on_uncertain="false" 时 uncertain 不再触发
    off = ae.plan_active_evidence(copy.deepcopy(_ROWS), (100, 100),
                                  cfg={"enabled": True, "trigger_on_uncertain": "false"})
    assert off["requests"] == []


# ---------------------------------------------------------------------------
# R2-MP-01：judge per_type 是聚合结果，wiring 必须用逐 claim 判定
# ---------------------------------------------------------------------------
def _claims_two_reagent():
    return [
        {"risk_type": "reagent_management", "prediction_status": "yes",
         "auto_decision_allowed": True, "confidence": 0.9, "evidence": "在用烧杯无标签",
         "facts": {"vessel_type": "beaker"}},
        {"risk_type": "reagent_management", "prediction_status": "yes",
         "auto_decision_allowed": True, "confidence": 0.9, "evidence": "试剂柜内试剂瓶标签缺失",
         "facts": {"vessel_type": "reagent_bottle", "label_state": "missing",
                   "storage_context": True}},
    ]


def test_r2_mp_01_judge_returns_per_claim_outcomes():
    res = rj.judge_risks(_claims_two_reagent())
    outcomes = res.get("claim_outcomes")
    assert isinstance(outcomes, list) and len(outcomes) == 2
    assert outcomes[0]["decision"] == "suppressed"
    assert outcomes[1]["decision"] == "auto_candidate"
    # 聚合 per_type 保留（向后兼容），但不再是唯一判定来源
    assert res["per_type"]["reagent_management"]["decision"] == "auto_candidate"


def test_r2_mp_01_wiring_does_not_let_auto_sibling_carry_suppressed_finding():
    findings = [
        {"risk_type": "reagent_management", "status": "confirmed", "confidence": 0.9,
         "auto_decision_allowed": True, "needs_human_review": False,
         "evidence": "在用烧杯无标签", "rule_facts": {"vessel_type": "beaker"}},
        {"risk_type": "reagent_management", "status": "confirmed", "confidence": 0.9,
         "auto_decision_allowed": True, "needs_human_review": False,
         "evidence": "试剂柜内试剂瓶标签缺失",
         "rule_facts": {"vessel_type": "reagent_bottle", "label_state": "missing",
                        "storage_context": True}},
    ]
    res = mw.judge_and_annotate(findings, mode="api", human_review_enabled=True)
    out = res["findings"]
    assert out[0]["frame_decision"] == mw.HUMAN
    assert out[0]["judge_decision"] == "suppressed"
    assert out[1]["frame_decision"] == mw.AUTO


# ---------------------------------------------------------------------------
# R2-MP-02：judge 抛异常时 ppe_missing 也必须 fail-closed 到人审
# ---------------------------------------------------------------------------
def test_r2_mp_02_judge_error_forces_ppe_human(monkeypatch):
    def boom(_claims):
        raise RuntimeError("judge boom")

    monkeypatch.setattr(mw, "judge_risks", boom)
    finding = {
        "risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9,
        "auto_decision_allowed": True, "needs_human_review": False,
        "evidence": "未戴护目镜",
    }
    res = mw.judge_and_annotate([finding], mode="api", human_review_enabled=True)
    f2 = res["findings"][0]
    assert f2["frame_decision"] == mw.HUMAN
    assert f2["judge_decision"] == "judge_error"
    assert "judge_error" in f2["decision_reasons"]
    assert res["decision"] == mw.HUMAN


# ---------------------------------------------------------------------------
# R2-EXP-01：accuracy 显著下降不能被 F1 单项收益 OR 成"受益"
# ---------------------------------------------------------------------------
def test_r2_exp_01_negative_accuracy_never_reported_as_benefit():
    text = ev._verdict(
        d_acc=-2 / 43, d_f1=0.02, d_fpr=0.0, n_total=43, n_normal=25, n_risk=18,
        ci_lo=-0.10, ci_hi=-0.005, d_miss=0, mc_p=0.5,
    )
    assert "变差" in text
    assert "受益" not in text
    assert "+-" not in text


def test_r2_exp_01_f1_only_benefit_requires_nonnegative_accuracy():
    ok = ev._verdict(d_acc=0.0, d_f1=0.03, d_fpr=0.0, n_total=43, n_normal=25,
                     n_risk=18, ci_lo=0.01, ci_hi=0.05, d_miss=0, mc_p=0.5)
    assert "受益" in ok
    # d_acc 仅 +1 张、F1 不涨：不应因 d_f1 分支被判受益（旧 OR 只在 d_f1>=.02 时）
    bad = ev._verdict(d_acc=-1 / 43, d_f1=0.03, d_fpr=0.0, n_total=43, n_normal=25,
                      n_risk=18, ci_lo=-0.05, ci_hi=-0.001, d_miss=0, mc_p=0.5)
    assert "受益" not in bad

# ---------------------------------------------------------------------------
# R2-SC-01 / SC-02：默认 combined prompt 必须真的带上用户模板 / 纠错 / 易混淆说明
# ---------------------------------------------------------------------------
def test_r2_sc_01_combined_prompt_contains_template_text(tmp_path):
    import prompt_templates as pt
    from pipeline import SafetyAnalysisPipeline
    from agents import PerceptionAgent
    import shutil as _sh

    store = tmp_path / "prompt_templates.json"
    _sh.copyfile(ROOT / "configs" / "prompt_templates.json", store)
    saved = pt.save_user_template("R2 模板", "risk", "MARKER_R2_TEMPLATE_TEXT", path=store)
    p = SafetyAnalysisPipeline(
        ROOT, ROOT / "configs" / "strategy_current.json", force_mock=True,
        template_id=saved["id"], prompt_template_path=store,
    )
    assert p._applied_template_prompt == "MARKER_R2_TEMPLATE_TEXT"
    pa = PerceptionAgent(p.llm, p.strategy, template_prompt=p._applied_template_prompt)
    assert "MARKER_R2_TEMPLATE_TEXT" in pa._combined_prompt("chemistry_lab")
    # 没有 template_id 时不得把默认 prompts.perception 当作模板追加
    p0 = SafetyAnalysisPipeline(
        ROOT, ROOT / "configs" / "strategy_current.json", force_mock=True,
        prompt_template_path=store,
    )
    assert p0._applied_template_prompt == ""
    pa0 = PerceptionAgent(p0.llm, p0.strategy, template_prompt=p0._applied_template_prompt)
    assert "MARKER_R2_TEMPLATE_TEXT" not in pa0._combined_prompt("chemistry_lab")


def test_r2_sc_02_combined_prompt_includes_feedback_and_notes():
    from agents import PerceptionAgent
    strategy = {"risk_type_notes": {"ppe_missing": "MARKER_RISK_TYPE_NOTE"}}
    pa = PerceptionAgent(None, strategy, feedback_block="MARKER_FEEDBACK_BLOCK")
    prompt = pa._combined_prompt("chemistry_lab")
    assert "MARKER_FEEDBACK_BLOCK" in prompt
    assert "MARKER_RISK_TYPE_NOTE" in prompt


# ---------------------------------------------------------------------------
# R2-AUX-01：gateway decision 为禁止/未识别值且无候选时必须 fail-closed 到人审
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("decision", ["confirmed", "verdict", "bogus_unrecognized"])
def test_r2_aux_01_unrecognized_gateway_decision_with_no_candidates_is_human(decision):
    import abstention_confidence_gate as g
    guard = {
        "status": "ok", "needs_human_review": False, "violations": {},
        "risk_candidates": [],
        "class_checks": {"flammable_near_heat": {"state": "checked_not_found"}},
        "inventory": [],
    }
    gw = {"decision": decision, "enabled": True, "candidates": []}
    out = g.apply_confidence_and_abstention(guard, gw)
    assert out["frame_decision"] != "no_candidate"
    assert out["human_review_required"] is True
    assert "gateway_decision_unrecognized_fail_closed" in out["frame_reasons"]

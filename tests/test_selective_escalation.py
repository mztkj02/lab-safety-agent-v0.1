"""A5 选择性升级级联路由原型单测：全离线、零模型调用、零网络。"""
from __future__ import annotations

import json
from dataclasses import asdict

import pytest

import selective_escalation as se
from models import RiskFinding


def fnd(**over):
    row = {"risk_type": "ppe_missing", "status": "confirmed", "severity": "high",
           "confidence": 0.93, "uncertainty": "", "evidence_caveat": "",
           "disagreement": "", "analysis_severity": "", "needs_human_review": False}
    row.update(over)
    return row


def unc(**over):
    row = fnd(status="uncertain", severity="uncertain", confidence=0.4,
              uncertainty="置信度不足")
    row.update(over)
    return row


def smp(*findings, **over):
    row = {"sample_id": over.pop("sample_id", "s1"), "findings": list(findings)}
    row.update(over)
    return row


CFG = lambda **kw: se.EscalationConfig(enabled=True, **kw)  # noqa: E731


def test_default_config_is_off_and_noop():
    p = se.route_sample(smp(unc()))
    assert p.enabled is False and p.tiers == [] and p.escalate is False
    assert p.reason_codes == ["disabled"] and p.est_calls == 0 and p.est_tokens == 0


def test_run_cascade_off_costs_nothing():
    res = se.run_cascade([smp(unc(), sample_id="a"), smp(sample_id="b")])
    s = res.summary()
    assert s["enabled_samples"] == 0 and s["planned_calls"] == 0.0
    assert s["escalated"] == 0 and all(not p.enabled for p in res.plans)


def test_uncertain_finding_plans_tier2_with_reason():
    p = se.route_sample(smp(unc()), CFG())
    assert p.tiers == ["tier0", "tier2"] and p.reused == ["tier1"]
    assert p.escalate is True and p.reason_codes == ["uncertain_status"]
    assert p.findings[0].target_tier == "tier2" and p.findings[0].escalate is True


@pytest.mark.parametrize("policy,escalate", [("A", False), ("B", True), ("E", True)])
def test_trigger_policy_controls_escalation(policy, escalate):
    p = se.route_sample(smp(fnd(confidence=0.6)), CFG(trigger_policy=policy))
    assert p.escalate is escalate


def test_clean_confirmed_finding_stays_at_tier0():
    p = se.route_sample(smp(fnd()), CFG())
    assert p.tiers == ["tier0"] and p.reused == ["tier1"] and p.escalate is False
    assert p.est_calls == 0.0 and p.abstain is False


def test_no_candidates_is_never_silent_normal():
    p = se.route_sample(smp(), CFG())
    assert "no_candidates_needs_tier1" in p.reason_codes
    assert "tier1" in p.tiers and "tier0" in p.tiers  # 空候选仍要跑主 VLM，不判安全


def test_evidence_boundary_and_conflict_codes_policy_c():
    p = se.route_sample(smp(fnd(confidence=0.9, disagreement="分析=high 复核=medium"),
                            fnd(risk_type="reagent_management", confidence=0.9,
                                evidence_caveat="标签区域遮挡，属证据边界"),
                            sample_id="s2"), CFG(trigger_policy="C"))
    assert set(p.reason_codes) >= {"agent_conflict", "evidence_boundary"}
    assert p.escalate is True and p.tiers == ["tier0", "tier2"]


def test_max_calls_per_sample_caps_escalation():
    p = se.route_sample(smp(*[unc(risk_type=f"t{i}") for i in range(5)]),
                        CFG(max_calls_per_sample=2))
    assert p.escalation_calls == 2 and p.est_calls == 2.0 and p.est_tokens == 6400
    assert p.est_cost_units == pytest.approx(6.0)


def test_budget_exceeded_degrades_to_abstain_not_normal():
    p = se.route_sample(smp(*[unc(risk_type=f"t{i}") for i in range(4)]),
                        CFG(max_calls_per_sample=2), budget_left=1)
    assert p.abstain is True and "budget_exceeded" in p.reason_codes
    assert "tier2" not in p.tiers and p.escalate is False  # 静默 normal 被禁止


def test_escalation_rate_cap_blocks_further_tier2():
    p = se.route_sample(smp(unc()), CFG(), escalation_quota=0)
    assert p.abstain is True and "escalation_rate_cap" in p.reason_codes


def test_tier1_replay_also_respects_budget():
    p = se.route_sample(smp(), CFG(), budget_left=0)  # 无 findings → 本应补跑 Tier1
    assert p.abstain is True and "budget_exceeded" in p.reason_codes
    assert p.tiers == ["tier0"] and p.est_calls == 0.0 and p.escalate is False
    p2 = se.route_sample(smp(), CFG(), budget_left=0, abstain_quota=0)
    assert p2.human_review is True and p2.tiers == ["tier0", "tier3"]  # 仍不静默 normal


def test_abstain_quota_full_falls_back_to_human_review():
    p = se.route_sample(smp(unc()), CFG(), budget_left=0, abstain_quota=0)
    assert p.abstain is False and p.human_review is True
    assert p.tiers == ["tier0", "tier3"]
    assert {"abstain_quota_full", "budget_exceeded"} <= set(p.reason_codes)


def test_needs_human_review_flag_routes_to_tier3():
    p = se.route_sample(smp(unc(needs_human_review=True)), CFG())
    assert p.human_review is True and p.tiers == ["tier0", "tier2", "tier3"]
    assert p.findings[0].target_tier == "tier3"


def test_consecutive_failures_open_the_circuit():
    cfg = CFG(failure_threshold=2)
    rows = [smp(unc(), sample_id=f"s{i}", call_log=[{"tier": "tier1", "ok": False}])
            for i in range(3)]
    res = se.run_cascade(rows, cfg)
    assert res.plans[0].abstain is False
    assert "circuit_open" in res.plans[1].reason_codes
    assert res.plans[2].human_review is True and "tier2" not in res.plans[2].tiers


def test_failed_tier1_call_is_not_reused():
    p = se.route_sample(smp(fnd(), unc()), CFG(),
                        budget_left=None)
    assert p.reused == ["tier1"]
    p2 = se.route_sample(smp(fnd(), unc(), call_log=[{"tier": "tier1", "ok": False}]), CFG())
    assert "tier1" not in p2.reused and "tier1" in p2.tiers and p2.est_calls >= 1.0


def test_analysis_errors_are_not_swallowed():
    p = se.route_sample(smp(sample_id="err", analysis_errors=["frame 3: timeout"]), CFG())
    assert "analysis_error" in p.reason_codes
    assert p.tiers == ["tier0", "tier1", "tier2"] and p.escalate is True


def test_routing_is_deterministic_and_llm_free():
    cfg = CFG()
    rows = [smp(unc(), sample_id="x"), smp(fnd(), sample_id="y"), smp(sample_id="z")]
    a, b = se.run_cascade(rows, cfg), se.run_cascade(rows, cfg)
    assert [p.to_dict() for p in a.plans] == [p.to_dict() for p in b.plans]
    assert not any(callable(v) for v in asdict(cfg).values())  # 配置里没有模型/回调
    assert json.dumps(a.summary(), ensure_ascii=False)  # 可序列化：路由不依赖模型输出


def test_dataclass_and_report_dict_inputs_both_work():
    obj = RiskFinding(risk_type="spill_or_obstruction", status="uncertain",
                      severity="uncertain", confidence=0.3, uncertainty="证据不足")
    p_obj = se.route_sample({"sample_id": "dc", "findings": [obj]}, CFG())
    p_dict = se.route_sample({"sample_id": "dc", "findings": [obj.to_dict()]}, CFG())
    assert p_obj.escalate is True and p_dict.tiers == p_obj.tiers
    assert p_obj.reason_codes == ["uncertain_status"]


def test_summary_respects_rate_caps():
    cfg = CFG(max_escalation_rate=0.25, max_abstain_rate=0.25)
    rows = [smp(unc(), sample_id=f"s{i}") for i in range(6)]
    rows += [smp(fnd(), sample_id=f"c{i}") for i in range(2)]
    s = se.run_cascade(rows, cfg).summary()
    assert s["samples"] == 8 and s["tier2_escalations"] == 2 and s["abstained"] == 2
    assert s["human_review"] == 2  # 弃权配额满 → 人审，而不是静默放过
    assert s["tier2_rate"] <= 0.25 and s["abstain_rate"] <= 0.25
    assert s["escalated"] == 4 and s["planned_calls"] == 2.0  # 人审不占模型额度
    assert s["by_reason"].get("uncertain_status") == 6


def test_dry_run_false_still_does_not_execute():
    res = se.run_cascade([smp(unc())], CFG(), dry_run=False)
    assert res.executed is False and res.dry_run is False and len(res.plans) == 1


def test_unknown_policy_rejected_and_from_dict_filters():
    with pytest.raises(ValueError):
        se.route_sample(smp(unc()), CFG(trigger_policy="Z"))
    cfg = se.EscalationConfig.from_dict({"enabled": True, "trigger_policy": "A", "junk": 1})
    assert cfg.enabled is True and cfg.trigger_policy == "A"


def test_shadow_dry_run_reuses_reported_trigger_counts():
    path = se.SHADOW_JSON
    if not path.exists():
        pytest.skip("second_opinion_trigger_shadow.json 不在仓库")
    expected = {"A": (118, 96), "B": (126, 103), "C": (336, 239), "D": (134, 111), "E": (355, 252)}
    for pol, (hits, calls) in expected.items():
        got = se.shadow_dev_dry_run(policy=pol)
        assert got["samples"] == 189 and got["findings"] == 437
        assert got["trigger_findings"] == hits, (pol, got)
        assert got["escalation_calls"] == calls, (pol, got)
    b = se.shadow_dev_dry_run(policy="B")
    assert b["rate_cap_respected"] is False and b["est_tokens"] == b["escalation_calls"] * 3200

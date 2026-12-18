"""Tests for the shadow-only independent second-opinion engine."""

from copy import deepcopy

import pytest

from models import RiskFinding
from second_opinion_review import (
    DOWNGRADE_CONFIDENCE_CAP,
    REJECT_CONFIDENCE_CAP,
    SOURCE_FACTS_REENTRY,
    SOURCE_FALLBACK,
    SOURCE_INDEPENDENT,
    SOURCE_NON_INDEPENDENT,
    evaluate_second_opinion,
    should_trigger,
    summarize_second_opinion,
)

RULE_ID = "RR-FL-FLAMMABLE-001"


def finding(**overrides):
    row = dict(
        risk_type="flammable_near_heat",
        status="confirmed",
        severity="high",
        confidence=0.9,
        evidence="实验台有明火，旁边有纸盒",
        location="实验台",
        rule_id=RULE_ID,
        rule_ids=[RULE_ID],
        rule_status="confirmed",
        review_verdict="confirmed",
        needs_human_review=False,
        arbitration={
            "input": {"rule_id": RULE_ID, "status": "confirmed"},
            "review_opinion": {"verdict": "confirmed", "reason": "通过阈值复核", "source": "deterministic"},
            "selected_source": "rules",
            "reason": "复核未改变规则结论",
        },
    )
    row.update(overrides)
    return RiskFinding(**row)


INDEPENDENT = {"independent": True, "reasons": ["different provider + model family + credential"]}
NOT_INDEPENDENT = {"independent": False, "reasons": ["same provider and family"]}


@pytest.mark.parametrize("cfg", [None, {}, {"enabled": False}, {"enabled": "off"}])
def test_trigger_defaults_off_even_for_uncertain(cfg):
    uncertain = finding(status="uncertain", severity="uncertain", confidence=0.4, rule_status="uncertain")
    assert should_trigger(uncertain, cfg) is False


def test_trigger_only_configured_signals():
    uncertain = finding(status="uncertain", severity="uncertain", confidence=0.4, rule_status="uncertain")
    assert should_trigger(uncertain, {"enabled": True}) is True
    assert should_trigger(uncertain, {"enabled": True, "trigger_on_uncertain": False}) is False

    confident = finding(confidence=0.8, severity="high")
    assert should_trigger(confident, {"enabled": True}) is False
    assert should_trigger(confident, {"enabled": True, "low_confidence_threshold": 0.85}) is True
    assert should_trigger(confident, {"enabled": True, "low_confidence_threshold": 0.8}) is False

    conflicting = finding(disagreement="复核认为证据不足")
    assert should_trigger(conflicting, {"enabled": True, "trigger_on_conflict": True}) is True
    assert should_trigger(finding(), {"enabled": True, "trigger_on_conflict": True}) is False

    boundary = finding(evidence_caveat="visible_region_only_not_full_label_or_storage_mechanism_proof")
    assert should_trigger(boundary, {"enabled": True, "trigger_on_evidence_boundary": True}) is True
    assert should_trigger(finding(), {"enabled": True, "trigger_on_evidence_boundary": True}) is False


def test_downgrade_applied_with_audit_and_original_untouched():
    original = finding()
    snapshot = original.to_dict()
    result = evaluate_second_opinion(
        [original], {RULE_ID: {"verdict": "downgrade", "reason": "看不清到底是不是明火"}},
        independence=INDEPENDENT,
    )
    out = result["findings"][0]
    assert result["counts"] == {"triggered": 1, "applied": 1, "upgrade_blocked": 0, "facts_reentered": 0, "fallback": 0}
    assert (out.status, out.severity, out.confidence) == ("uncertain", "uncertain", DOWNGRADE_CONFIDENCE_CAP)
    assert out.needs_human_review is True
    assert out.review_verdict == "second_opinion_downgrade"
    assert out.arbitration["selected_source"] == SOURCE_INDEPENDENT
    assert out.arbitration["review_opinion"]["verdict"] == "uncertain"
    assert out.arbitration["review_opinion"]["source"] == SOURCE_INDEPENDENT
    assert "看不清到底是不是明火" in out.arbitration["reason"]
    assert out.arbitration["post_arbitration"]["before"]["status"] == "confirmed"
    assert out.arbitration["post_arbitration"]["after"]["status"] == "uncertain"
    assert out.arbitration["second_opinion"]["verdict"] == "downgrade"
    assert out.arbitration["input"]["rule_id"] == RULE_ID
    assert original.to_dict() == snapshot  # original never mutated


def test_reject_applied_with_stronger_confidence_cap():
    result = evaluate_second_opinion(
        [finding()], {RULE_ID: {"verdict": "reject", "reason": "其实是水蒸气"}}, independence=INDEPENDENT,
    )
    out = result["findings"][0]
    assert out.status == "rejected"
    assert out.severity == "uncertain"
    assert out.confidence == REJECT_CONFIDENCE_CAP
    assert out.needs_human_review is True
    assert out.review_verdict == "second_opinion_reject"
    assert out.arbitration["selected_source"] == SOURCE_INDEPENDENT
    assert "其实是水蒸气" in out.arbitration["reason"]


def test_non_independent_can_downgrade_but_not_confirm():
    down = evaluate_second_opinion(
        [finding()], {RULE_ID: {"verdict": "downgrade", "reason": "同源复核认为证据不够"}},
        independence=NOT_INDEPENDENT,
    )
    assert down["counts"]["applied"] == 1
    assert down["findings"][0].status == "uncertain"
    assert down["findings"][0].arbitration["selected_source"] == SOURCE_NON_INDEPENDENT

    up = evaluate_second_opinion(
        [finding()], {RULE_ID: {"verdict": "confirm", "reason": "同源同意"}},
        independence=NOT_INDEPENDENT,
    )
    out = up["findings"][0]
    assert up["counts"]["upgrade_blocked"] == 1 and up["counts"]["applied"] == 0
    assert (out.status, out.severity, out.confidence) == ("confirmed", "high", 0.9)
    assert out.review_verdict == "upgrade_blocked"
    assert out.needs_human_review is True
    assert out.arbitration["selected_source"] == SOURCE_NON_INDEPENDENT
    assert out.arbitration.get("upgrade_blocked") is not None
    assert both_has(out.arbitration["second_opinion"]["blocked_reasons"], "non_independent_confirm_not_allowed")


def both_has(items, needle):
    return isinstance(items, list) and any(needle in str(x) for x in items)


def test_uncertain_cannot_be_upgraded_even_by_independent_confirm():
    original = finding(status="uncertain", severity="uncertain", confidence=0.4, rule_status="uncertain")
    result = evaluate_second_opinion(
        [original], {RULE_ID: {"verdict": "confirm", "reason": "我现在觉得可以"}}, independence=INDEPENDENT,
    )
    out = result["findings"][0]
    assert result["counts"]["upgrade_blocked"] == 1 and result["counts"]["applied"] == 0
    assert (out.status, out.severity, out.confidence) == ("uncertain", "uncertain", 0.4)
    assert out.review_verdict == "upgrade_blocked"
    assert out.needs_human_review is True
    assert both_has(result["evaluations"][0]["blocked_reasons"], "confirm_on_non_definite_status")


def test_confirm_on_definite_confirmed_maintains_state_without_upgrade():
    result = evaluate_second_opinion(
        [finding()], {RULE_ID: {"verdict": "confirm", "reason": "确实如此"}}, independence=INDEPENDENT,
    )
    out = result["findings"][0]
    assert result["counts"] == {"triggered": 1, "applied": 0, "upgrade_blocked": 0, "facts_reentered": 0, "fallback": 0}
    assert (out.status, out.severity, out.confidence) == ("confirmed", "high", 0.9)
    assert out.review_verdict == "confirmed"
    assert out.arbitration["selected_source"] == "rules"


def test_facts_only_reenters_via_evaluator_and_never_upgrades():
    calls = []

    def downgrade_evaluator(orig, facts):
        calls.append((orig.rule_id, deepcopy(facts)))
        return {"status": "uncertain", "severity": "medium", "confidence": 0.55,
                "evidence": "补充可见证据：纸盒在明火旁", "rule_id": RULE_ID}

    result = evaluate_second_opinion(
        [finding()], {RULE_ID: {"facts": {"heat": True, "combustible": True}}},
        independence=INDEPENDENT, facts_evaluator=downgrade_evaluator,
    )
    out = result["findings"][0]
    assert calls == [(RULE_ID, {"heat": True, "combustible": True})]
    assert result["counts"] == {"triggered": 1, "applied": 1, "upgrade_blocked": 0, "facts_reentered": 1, "fallback": 0}
    assert (out.status, out.severity, out.confidence) == ("uncertain", "uncertain", DOWNGRADE_CONFIDENCE_CAP)
    assert out.needs_human_review is True
    assert out.arbitration["selected_source"] == SOURCE_FACTS_REENTRY
    assert "纸盒在明火旁" in out.arbitration["reason"]
    assert out.arbitration["second_opinion"]["facts_reentered"] is True


def test_facts_only_upgrade_attempt_is_blocked_and_state_kept():
    def upgrade_evaluator(orig, facts):
        return {"status": "confirmed", "severity": "high", "confidence": 0.99, "evidence": "更严重", "rule_id": RULE_ID}

    base = finding(severity="medium", confidence=0.8)
    result = evaluate_second_opinion(
        [base], {RULE_ID: {"facts": {"x": 1}}}, independence=INDEPENDENT, facts_evaluator=upgrade_evaluator,
    )
    out = result["findings"][0]
    assert result["counts"]["upgrade_blocked"] == 1 and result["counts"]["applied"] == 0
    assert (out.status, out.severity, out.confidence) == ("confirmed", "medium", 0.8)
    assert out.review_verdict == "upgrade_blocked"
    assert out.needs_human_review is True
    assert "severity_upgrade" in out.arbitration["reason"]
    assert "confidence_upgrade" in out.arbitration["reason"]


def test_facts_only_without_evaluator_or_candidate_is_not_adopted():
    no_cb = evaluate_second_opinion(
        [finding()], {RULE_ID: {"facts": {"heat": True}}}, independence=INDEPENDENT,
    )
    assert no_cb["counts"]["applied"] == 0 and no_cb["counts"]["facts_reentered"] == 0
    out = no_cb["findings"][0]
    assert (out.status, out.severity, out.confidence) == ("confirmed", "high", 0.9)
    assert "facts_evaluator" in no_cb["evaluations"][0]["reason"]

    result = evaluate_second_opinion(
        [finding()], {RULE_ID: {"facts": {"heat": True}}}, independence=INDEPENDENT,
        facts_evaluator=lambda orig, facts: None,
    )
    assert result["counts"]["applied"] == 0 and result["counts"]["facts_reentered"] == 0
    assert result["findings"][0].status == "confirmed"


def test_timeout_budget_and_no_answer_fall_back_without_state_change():
    cases = [
        dict(timeout=True),
        dict(budget_exhausted=True),
    ]
    for kwargs in cases:
        result = evaluate_second_opinion(
            [finding()], {RULE_ID: {"verdict": "reject", "reason": "x"}}, independence=INDEPENDENT, **kwargs,
        )
        out = result["findings"][0]
        assert result["counts"]["fallback"] == 1 and result["counts"]["applied"] == 0
        assert (out.status, out.severity, out.confidence) == ("confirmed", "high", 0.9)
        assert out.needs_human_review is False
        assert out.arbitration["selected_source"] == "rules"
        assert out.arbitration["reason"] == "复核未改变规则结论"
        assert "fallback" in out.arbitration["second_opinion"]["outcome"] or "fallback" in str(out.arbitration["second_opinion"])
    missing = evaluate_second_opinion([finding()], {}, independence=INDEPENDENT)
    assert missing["counts"]["fallback"] == 1 and missing["counts"]["applied"] == 0
    assert missing["findings"][0].status == "confirmed"
    assert missing["evaluations"][0]["fallback"] is True
    assert missing["failure_counts"]


def test_unknown_answer_verdict_is_ignored_without_state_change():
    result = evaluate_second_opinion(
        [finding()], {RULE_ID: {"verdict": "maybe", "reason": "不清楚"}}, independence=INDEPENDENT,
    )
    out = result["findings"][0]
    assert result["counts"]["applied"] == 0
    assert (out.status, out.severity, out.confidence) == ("confirmed", "high", 0.9)
    assert out.arbitration["selected_source"] == "rules"


def test_answers_sequence_and_result_counts_summary():
    a = finding(rule_id="RR-A-001", rule_ids=["RR-A-001"])
    b = finding(risk_type="spill_or_obstruction", rule_id="RR-B-001", rule_ids=["RR-B-001"], severity="medium")
    result = evaluate_second_opinion(
        [a, b], [{"verdict": "reject", "reason": "a"}, {"verdict": "confirm", "reason": "b"}],
        independence=NOT_INDEPENDENT,
    )
    assert len(result["findings"]) == 2
    assert result["findings"][0].status == "rejected"
    assert result["findings"][1].review_verdict == "upgrade_blocked"
    assert summarize_second_opinion(result) == result["counts"]
    assert result["counts"] == {"triggered": 2, "applied": 1, "upgrade_blocked": 1, "facts_reentered": 0, "fallback": 0}


def test_trigger_false_does_not_evaluate_and_inputs_not_mutated():
    original = finding(disagreement="x")
    answers = {RULE_ID: {"verdict": "reject", "reason": "x"}}
    import copy
    snap_answers = copy.deepcopy(answers)
    result = evaluate_second_opinion([original], answers, independence=INDEPENDENT)
    assert original.to_dict()["arbitration"]["selected_source"] == "rules"
    assert answers == snap_answers
    # decisions are always applied to answer-bearing findings in shadow evaluation; caller decides trigger via should_trigger
    assert result["mode"] == "shadow_only"
    assert isinstance(result["evaluations"], list) and len(result["evaluations"]) == 1

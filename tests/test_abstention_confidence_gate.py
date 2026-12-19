"""合成测试：abstention_confidence_gate 原型（纯函数/零 API），覆盖 Gate1/Gate2/fail-closed/不变式。"""
from __future__ import annotations

import copy
import json

import pytest

from abstention_confidence_gate import (
    DEFAULT_MIN_CANDIDATE_CONFIDENCE,
    D_ABSTAIN,
    D_BLOCKED,
    D_HUMAN,
    D_REENTRY,
    F_ABSTAIN,
    F_BLOCKED,
    F_HUMAN,
    F_NO_CANDIDATE,
    F_NO_CANDIDATE_ABSTENTION,
    F_NO_CANDIDATE_GUARD_FLAGGED,
    F_REENTRY,
    REASON_CONFIRMED_BLOCKED,
    REASON_GATEWAY_ABSTAIN,
    REASON_GATEWAY_BLOCKED,
    REASON_GATEWAY_DISABLED,
    REASON_GATEWAY_MISMATCH,
    REASON_GATEWAY_MISSING,
    REASON_GUARD_NOT_OK,
    REASON_INCOMPLETE_CONFIDENCE,
    REASON_LOW_CONFIDENCE,
    REASON_NO_VALID_OBJECTS,
    REASON_UNRECOGNIZED_DECISION,
    apply_confidence_and_abstention,
    candidate_confidence_evidence,
)

RISK_TYPES = [
    "ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
    "spill_or_obstruction", "packaging_damage", "container_bulging",
]


# --------------------------------------------------------------------------- #
# 合成输入构造
# --------------------------------------------------------------------------- #
def make_guard(*, inventory=None, candidates=None, unable=None, state_overrides=None,
               status="ok", needs_human_review=False, violations=None,
               risk_candidates_override=None):
    """构造与 facts_v2_guard 输出同形的 guard mapping。

    candidates: {risk_type: [object_id, ...]} → state=candidate_objects；
    unable: 需要 unable_to_check 的 risk_type 列表；其余默认 checked_not_found。
    """
    inventory = list(inventory or [])
    candidates = dict(candidates or {})
    unable = set(unable or [])
    state_overrides = dict(state_overrides or {})
    class_checks = {}
    for rt in RISK_TYPES:
        if rt in candidates:
            class_checks[rt] = {
                "state": "candidate_objects",
                "valid_object_ids": list(candidates[rt]),
                "object_ids": list(candidates[rt]),
                "binding_missing": len(candidates[rt]) == 0,
                "weak_evidence": False,
            }
        elif rt in state_overrides:
            class_checks[rt] = {"state": state_overrides[rt], "valid_object_ids": []}
        elif rt in unable:
            class_checks[rt] = {"state": "unable_to_check", "valid_object_ids": []}
        else:
            class_checks[rt] = {"state": "checked_not_found", "valid_object_ids": []}
    for rt, st in state_overrides.items():
        if rt not in RISK_TYPES:
            class_checks[rt] = {"state": st, "valid_object_ids": []}
    risk_candidates = [rt for rt in RISK_TYPES if rt in candidates]
    for rt in candidates:
        if rt not in risk_candidates:
            risk_candidates.append(rt)
    if risk_candidates_override is not None:
        risk_candidates = list(risk_candidates_override)
    return {
        "schema": "facts-v2-guard-v1", "parse_ok": True, "complete": True,
        "accepted": True, "status": status, "reason": "ok",
        "inventory": inventory, "class_checks": class_checks,
        "risk_candidates": risk_candidates,
        "needs_human_review": bool(needs_human_review),
        "violations": dict(violations or {}),
    }


def obj(oid, confidence):
    return {"id": oid, "category": "container", "confidence": confidence}


def cand(rt, decision=D_REENTRY, *, reasons=None, a4_status="", confirmed=False):
    return {
        "risk_type": rt, "decision": decision, "reasons": list(reasons or []),
        "a4_status": a4_status, "confirmed": confirmed,
        "verification_required": True,
    }


def make_gateway(candidates, *, decision="candidates_processed", enabled=True):
    return {
        "schema": "fact-candidate-gateway.v1", "enabled": enabled, "decision": decision,
        "candidates": list(candidates),
        "summary": {"candidates_total": len(candidates), "confirmed_findings": 0},
    }


def _walk_confirmed_true(node):
    """递归查找任何 confirmed=True / confirmed_emitted=True。"""
    hits = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k in {"confirmed", "confirmed_emitted", "confirmed_findings"} and v is True:
                hits.append((k, v))
            hits.extend(_walk_confirmed_true(v))
    elif isinstance(node, list):
        for item in node:
            hits.extend(_walk_confirmed_true(item))
    return hits


def _by_rt(result):
    return {c["risk_type"]: c for c in result["candidates"]}


# --------------------------------------------------------------------------- #
# Gate 1：候选置信门
# --------------------------------------------------------------------------- #
def test_high_confidence_reentry_kept():
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]})
    gateway = make_gateway([cand("ppe_missing", D_REENTRY)])
    out = apply_confidence_and_abstention(guard, gateway)

    assert out["frame_decision"] == F_REENTRY
    assert out["human_review_required"] is False
    assert out["abstention_classes"] == []
    assert out["confirmed_findings"] == 0
    c = out["candidates"][0]
    assert c["risk_type"] == "ppe_missing"
    assert c["decision"] == D_REENTRY
    assert c["low_confidence_only"] is False
    assert c["confidence_support"] == "high"
    assert c["confidences"] == [0.9]
    assert c["bound_object_ids"] == ["o1"]
    assert c["max_confidence"] == 0.9
    assert c["confirmed"] is False
    assert c["reason"] == "gateway_rule_reentry_required"
    assert c["a4_status"] == ""
    assert out["summary"]["escalated_to_human_by_confidence"] == 0
    assert out["invariants"]["confirmed_findings_zero"] is True
    assert out["invariants"]["confirmed_emitted"] is False
    assert _walk_confirmed_true(out) == []


def test_low_confidence_only_reentry_escalated_to_human():
    guard = make_guard(inventory=[obj("o3", 0.5), obj("o4", 0.5)],
                       candidates={"reagent_management": ["o3", "o4"]})
    gateway = make_gateway([cand("reagent_management", D_REENTRY)])
    out = apply_confidence_and_abstention(guard, gateway)

    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    assert out["frame_reasons"] == [REASON_LOW_CONFIDENCE]
    assert out["confirmed_findings"] == 0
    c = out["candidates"][0]
    assert c["decision"] == D_HUMAN
    assert c["original_decision"] == D_REENTRY
    assert c["reason"] == REASON_LOW_CONFIDENCE
    assert REASON_LOW_CONFIDENCE in c["reasons"]
    assert c["low_confidence_only"] is True
    assert c["confidence_support"] == "low_only"
    assert c["confidences"] == [0.5, 0.5]
    assert c["max_confidence"] == 0.5
    assert c["needs_human_review"] is True
    assert c["tier_hint"] == "tier3"
    assert c["confirmed"] is False
    assert out["summary"]["low_confidence_only"] == 1
    assert out["summary"]["escalated_to_human_by_confidence"] == 1
    assert out["invariants"]["human_review_not_downgraded"] is True
    assert out["invariants"]["reentry_escalations_explained"] is True


def test_mixed_confidences_any_high_keeps_reentry_and_threshold_boundary():
    # 0.5 + 0.7（恰好等于默认阈值）→ 任一 >=0.7 即保留原 decision
    guard = make_guard(inventory=[obj("o2", 0.5), obj("o3", 0.7)],
                       candidates={"reagent_management": ["o2", "o3"]})
    gateway = make_gateway([cand("reagent_management", D_REENTRY)])
    out = apply_confidence_and_abstention(guard, gateway)
    c = out["candidates"][0]
    assert c["decision"] == D_REENTRY
    assert c["low_confidence_only"] is False
    assert c["confidence_support"] == "high"
    assert c["confidences"] == [0.5, 0.7]
    assert c["max_confidence"] == 0.7
    assert REASON_LOW_CONFIDENCE not in c["reasons"]
    assert out["frame_decision"] == F_REENTRY
    assert out["human_review_required"] is False

    # 0.69 严格低于阈值 → human_review
    low_guard = make_guard(inventory=[obj("o2", 0.5), obj("o3", 0.69)],
                           candidates={"reagent_management": ["o2", "o3"]})
    low_out = apply_confidence_and_abstention(low_guard, gateway)
    assert low_out["candidates"][0]["decision"] == D_HUMAN
    assert low_out["candidates"][0]["low_confidence_only"] is True
    assert low_out["candidates"][0]["confidence_support"] == "low_only"
    assert REASON_LOW_CONFIDENCE in low_out["candidates"][0]["reasons"]

    # 自定义阈值：0.7 在 0.8 阈值下不再算高
    strict_out = apply_confidence_and_abstention(guard, gateway, min_candidate_confidence=0.8)
    assert strict_out["min_candidate_confidence"] == 0.8
    assert strict_out["candidates"][0]["decision"] == D_HUMAN
    assert strict_out["candidates"][0]["confidence_threshold"] == 0.8
    assert strict_out["candidates"][0]["low_confidence_only"] is True
    assert strict_out["frame_decision"] == F_HUMAN

    # 默认阈值常量
    assert DEFAULT_MIN_CANDIDATE_CONFIDENCE == 0.7


def test_low_confidence_preserves_existing_a4_and_weak_reasons():
    guard = make_guard(inventory=[obj("o1", 0.5)], candidates={"ppe_missing": ["o1"]})
    gateway = make_gateway([cand("ppe_missing", D_HUMAN,
                                 reasons=["weak_evidence", "a4_divergence"], a4_status="differ")])
    out = apply_confidence_and_abstention(guard, gateway)
    c = out["candidates"][0]

    assert c["decision"] == D_HUMAN  # 不降级
    assert c["original_decision"] == D_HUMAN
    assert c["reason"] == "weak_evidence"  # 原有首要 reason 保留
    assert {"weak_evidence", "a4_divergence", REASON_LOW_CONFIDENCE} <= set(c["reasons"])
    assert c["a4_status"] == "differ"
    assert c["low_confidence_only"] is True
    assert c["confidence_support"] == "low_only"
    assert out["summary"]["low_confidence_already_human"] == 1
    assert out["summary"]["escalated_to_human_by_confidence"] == 0
    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    assert _walk_confirmed_true(out) == []


def test_a4_divergence_high_confidence_stays_human_without_low_conf_reason():
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]})
    gateway = make_gateway([cand("ppe_missing", D_HUMAN,
                                 reasons=["a4_divergence"], a4_status="only_b")])
    out = apply_confidence_and_abstention(guard, gateway)
    c = out["candidates"][0]

    assert c["decision"] == D_HUMAN
    assert c["a4_status"] == "only_b"
    assert "a4_divergence" in c["reasons"]
    assert REASON_LOW_CONFIDENCE not in c["reasons"]
    assert c["low_confidence_only"] is False
    assert c["confidence_support"] == "high"
    assert c["reason"] == "a4_divergence"
    assert out["human_review_required"] is True
    assert out["confirmed_findings"] == 0


def test_no_valid_objects_candidate_stays_human_and_never_gets_low_conf_reason():
    guard = make_guard(inventory=[], candidates={"ppe_missing": []})
    gateway = make_gateway([cand("ppe_missing", D_REENTRY)])  # 故意给不一致的 reentry
    out = apply_confidence_and_abstention(guard, gateway)
    c = out["candidates"][0]

    assert c["decision"] == D_HUMAN
    assert REASON_NO_VALID_OBJECTS in c["reasons"]
    assert REASON_LOW_CONFIDENCE not in c["reasons"]
    assert c["low_confidence_only"] is False
    assert c["confidence_support"] == "no_valid_objects"
    assert c["bound_object_ids"] == []
    assert c["confidences"] == []
    assert c["max_confidence"] is None
    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    assert out["confirmed_findings"] == 0


def test_missing_or_non_numeric_confidence_is_not_treated_as_high():
    # o1 有 0.5，o2 在 inventory 中缺失，o3 的 confidence 非数值 → 不能算 >=0.7
    guard = make_guard(inventory=[obj("o1", 0.5), obj("o3", "unknown")],
                       candidates={"reagent_management": ["o1", "o2", "o3"]})
    gateway = make_gateway([cand("reagent_management", D_REENTRY)])
    out = apply_confidence_and_abstention(guard, gateway)
    c = out["candidates"][0]
    assert c["decision"] == D_HUMAN
    assert c["confidence_support"] == "evidence_incomplete"
    assert c["low_confidence_only"] is False  # 不是"全部绑定对象都已知 <0.7"
    assert REASON_INCOMPLETE_CONFIDENCE in c["reasons"]
    assert REASON_LOW_CONFIDENCE not in c["reasons"]
    assert c["confidences"] == [0.5, None, None]
    assert c["max_confidence"] == 0.5
    assert c["bound_object_ids"] == ["o1", "o2", "o3"]
    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True


def test_mixed_candidate_frame_clean_v2_like_006():
    # 模拟 clean v2 commons_006：ppe 绑 o1 conf0.9；reagent 绑 o3/o4 均 conf0.5
    guard = make_guard(inventory=[obj("o1", 0.9), obj("o3", 0.5), obj("o4", 0.5)],
                       candidates={"ppe_missing": ["o1"], "reagent_management": ["o3", "o4"]})
    gateway = make_gateway([cand("ppe_missing", D_REENTRY),
                            cand("reagent_management", D_REENTRY)])
    out = apply_confidence_and_abstention(guard, gateway)
    by = _by_rt(out)

    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    assert by["ppe_missing"]["decision"] == D_REENTRY
    assert by["ppe_missing"]["confidences"] == [0.9]
    assert by["ppe_missing"]["low_confidence_only"] is False
    assert by["reagent_management"]["decision"] == D_HUMAN
    assert by["reagent_management"]["confidences"] == [0.5, 0.5]
    assert by["reagent_management"]["low_confidence_only"] is True
    assert REASON_LOW_CONFIDENCE in by["reagent_management"]["reasons"]
    assert out["summary"]["candidates_total"] == 2
    assert out["summary"]["by_decision"] == {D_REENTRY: 1, D_HUMAN: 1}
    assert out["summary"]["low_confidence_only"] == 1
    assert out["summary"]["escalated_to_human_by_confidence"] == 1
    assert out["abstention_classes"] == []
    assert out["confirmed_findings"] == 0
    assert _walk_confirmed_true(out) == []


def test_candidate_confidence_evidence_helper_direct():
    guard = make_guard(inventory=[obj("o1", 0.5), obj("o2", 0.9), obj("o3", None)],
                       candidates={"reagent_management": ["o1", "o2", "o3", "o2"]})
    ev = candidate_confidence_evidence(guard, "reagent_management")
    assert ev["valid_object_ids"] == ["o1", "o2", "o3"]  # 去重保序
    assert ev["confidences"] == [0.5, 0.9, None]
    assert ev["any_high_confidence"] is True
    assert ev["low_confidence_only"] is False
    assert ev["high_confidence_object_ids"] == ["o2"]
    assert ev["confidence_support"] == "high"
    assert ev["max_confidence"] == 0.9
    assert ev["min_confidence"] == 0.5
    assert ev["confidence_records"][2] == {"object_id": "o3", "found": True, "confidence": None}
    # 未知 risk_type 不发明绑定
    missing = candidate_confidence_evidence(guard, "unknown_type")
    assert missing["valid_object_ids"] == []
    assert missing["confidence_support"] == "no_valid_objects"


# --------------------------------------------------------------------------- #
# Gate 2：unable 弃权上报 / 干净 no_candidate
# --------------------------------------------------------------------------- #
def test_no_candidate_with_unable_becomes_abstention_and_lists_all_classes_sorted():
    # 模拟 clean v2 021/042：0 候选 + ppe/reagent unable，其余 checked
    guard = make_guard(inventory=[obj("e1", 0.9)], unable=["reagent_management", "ppe_missing"])
    gateway = make_gateway([], decision="no_candidate")
    out = apply_confidence_and_abstention(guard, gateway)

    assert out["frame_decision"] == F_NO_CANDIDATE_ABSTENTION
    assert out["abstention_classes"] == ["ppe_missing", "reagent_management"]  # 排序
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["confirmed_findings"] == 0
    assert out["frame_reasons"][0] == "unable_to_check:ppe_missing,reagent_management"
    assert out["summary"]["abstention_classes_total"] == 2
    assert out["invariants"]["confirmed_findings_zero"] is True
    assert _walk_confirmed_true(out) == []

    # gateway 缺失时，Gate 2 同样只看 guard 的 class_checks；不因缺 gateway 变 clean
    out_no_gw = apply_confidence_and_abstention(guard, None)
    assert out_no_gw["frame_decision"] == F_NO_CANDIDATE_ABSTENTION
    assert out_no_gw["human_review_required"] is True
    assert out_no_gw["abstention_classes"] == ["ppe_missing", "reagent_management"]


def test_all_classes_checked_not_found_is_clean_no_candidate():
    guard = make_guard(inventory=[obj("e1", 0.9)])
    for gateway in (make_gateway([], decision="no_candidate"), None):
        out = apply_confidence_and_abstention(guard, gateway)
        assert out["frame_decision"] == F_NO_CANDIDATE
        assert out["human_review_required"] is False
        assert out["abstention_classes"] == []
        assert out["frame_reasons"] == []
        assert out["candidates"] == []
        assert out["confirmed_findings"] == 0
        assert _walk_confirmed_true(out) == []


def test_no_candidate_but_guard_flagged_is_not_clean():
    # 模拟 B1f GLM ehs_044：无候选、全 checked，但 guard needs_human + violations
    guard = make_guard(inventory=[obj("e1", 0.9)], needs_human_review=True,
                       violations={"evidence_property_mismatch": 3})
    out = apply_confidence_and_abstention(guard, make_gateway([], decision="no_candidate"))

    assert out["frame_decision"] == F_NO_CANDIDATE_GUARD_FLAGGED
    assert out["human_review_required"] is True
    assert out["abstention_classes"] == []
    assert "guard_needs_human_review" in out["frame_reasons"]
    assert "guard_violations:evidence_property_mismatch" in out["frame_reasons"]
    assert out["candidates"] == []
    assert out["confirmed_findings"] == 0
    assert _walk_confirmed_true(out) == []

    # 只有 needs_human、无 violations 同样不能算 clean
    guard2 = make_guard(inventory=[obj("e1", 0.9)], needs_human_review=True)
    out2 = apply_confidence_and_abstention(guard2, make_gateway([], decision="no_candidate"))
    assert out2["frame_decision"] == F_NO_CANDIDATE_GUARD_FLAGGED
    assert out2["human_review_required"] is True
    assert out2["frame_reasons"] == ["guard_needs_human_review"]


def test_no_candidate_with_unable_and_guard_flags_stays_abstention_with_flags():
    guard = make_guard(inventory=[obj("e1", 0.9)], unable=["reagent_management"],
                       needs_human_review=True, violations={"dangling_object_ids": 1})
    out = apply_confidence_and_abstention(guard, make_gateway([], decision="no_candidate"))
    assert out["frame_decision"] == F_NO_CANDIDATE_ABSTENTION
    assert out["abstention_classes"] == ["reagent_management"]
    assert out["human_review_required"] is True
    assert "guard_needs_human_review" in out["frame_reasons"]
    assert "guard_violations:dangling_object_ids" in out["frame_reasons"]
    assert _walk_confirmed_true(out) == []


def test_no_candidates_but_inconsistent_class_states_or_missing_class_checks_fail_closed():
    # candidate_objects 却无 risk_candidates → 不一致，不能 clean
    guard = make_guard(inventory=[obj("o1", 0.9)],
                       state_overrides={"ppe_missing": "candidate_objects"},
                       risk_candidates_override=[])
    out = apply_confidence_and_abstention(guard, make_gateway([], decision="no_candidate"))
    assert out["frame_decision"] == F_NO_CANDIDATE_GUARD_FLAGGED
    assert out["human_review_required"] is True
    assert "class_state_unexpected:ppe_missing=candidate_objects" in out["frame_reasons"]

    # 无 class_checks → 不能假定全 checked_not_found
    guard_empty = make_guard(inventory=[obj("o1", 0.9)])
    guard_empty["class_checks"] = {}
    out_empty = apply_confidence_and_abstention(guard_empty, make_gateway([], decision="no_candidate"))
    assert out_empty["frame_decision"] == F_NO_CANDIDATE_GUARD_FLAGGED
    assert out_empty["human_review_required"] is True
    assert "class_checks_missing" in out_empty["frame_reasons"]


# --------------------------------------------------------------------------- #
# fail-closed：guard 非 ok / gateway abstain|blocked / gateway 缺失、禁用、不一致
# --------------------------------------------------------------------------- #
def test_guard_not_ok_fail_closed_abstain():
    guard = make_guard(inventory=[obj("o1", 0.9)], status="truncated")
    out = apply_confidence_and_abstention(guard, make_gateway([], decision="abstain"))
    assert out["frame_decision"] == F_ABSTAIN
    assert out["human_review_required"] is True
    assert out["confirmed_findings"] == 0
    assert any(REASON_GUARD_NOT_OK in r for r in out["frame_reasons"])
    assert _walk_confirmed_true(out) == []

    out_none = apply_confidence_and_abstention(guard, None)
    assert out_none["frame_decision"] == F_ABSTAIN
    assert out_none["human_review_required"] is True
    assert out_none["confirmed_findings"] == 0


def test_gateway_abstain_or_blocked_preserves_fail_closed_and_never_leaks_confirmed():
    # guard ok、高置信候选，但 gateway 帧级 abstain（候选列表里故意给 reentry）→ 仍人审、绝不 reentry
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]})
    abstain_gw = make_gateway([cand("ppe_missing", D_REENTRY)], decision=D_ABSTAIN)
    out = apply_confidence_and_abstention(guard, abstain_gw)
    assert out["frame_decision"] == F_ABSTAIN
    assert out["human_review_required"] is True
    c = out["candidates"][0]
    assert c["decision"] == D_HUMAN
    assert c["original_decision"] == D_REENTRY
    assert REASON_GATEWAY_ABSTAIN in c["reasons"]
    assert REASON_GATEWAY_ABSTAIN in out["frame_reasons"]
    assert out["confirmed_findings"] == 0
    assert _walk_confirmed_true(out) == []

    # 帧级 blocked：保留 blocked，人审必须为真；候选即使原 human 也不降级
    blocked_gw = make_gateway([cand("ppe_missing", D_HUMAN, reasons=["a4_divergence"])],
                              decision=D_BLOCKED)
    out_b = apply_confidence_and_abstention(guard, blocked_gw)
    assert out_b["frame_decision"] == F_BLOCKED
    assert out_b["human_review_required"] is True
    cb = out_b["candidates"][0]
    assert cb["decision"] == D_HUMAN
    assert cb["original_decision"] == D_HUMAN
    assert "a4_divergence" in cb["reasons"]
    assert REASON_GATEWAY_BLOCKED in cb["reasons"]
    assert out_b["confirmed_findings"] == 0
    assert _walk_confirmed_true(out_b) == []


def test_gateway_none_with_candidates_conservatively_human_not_reentry():
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]})
    out = apply_confidence_and_abstention(guard, None)
    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    c = out["candidates"][0]
    assert c["decision"] == D_HUMAN
    assert c["reason"] == REASON_GATEWAY_MISSING
    assert REASON_GATEWAY_MISSING in c["reasons"]
    assert c["original_decision"] == D_HUMAN
    assert c["low_confidence_only"] is False
    assert c["confidence_support"] == "high"
    assert c["confirmed"] is False
    assert out["confirmed_findings"] == 0
    assert _walk_confirmed_true(out) == []


def test_gateway_disabled_or_candidate_mismatch_conservatively_human():
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]})

    # gateway 被禁用（即使意外带了 reentry 候选，也不可当成权威）
    disabled_gw = make_gateway([cand("ppe_missing", D_REENTRY)], decision="candidates_processed",
                               enabled=False)
    out_d = apply_confidence_and_abstention(guard, disabled_gw)
    assert out_d["gateway_enabled"] is False
    assert out_d["frame_decision"] == F_HUMAN
    assert out_d["candidates"][0]["decision"] == D_HUMAN
    assert REASON_GATEWAY_DISABLED in out_d["candidates"][0]["reasons"]

    # gateway 报 no_candidate 但 guard 有 risk_candidates → 不一致，保守生成 human 候选（不丢候选）
    mismatch = make_gateway([], decision="no_candidate")
    out_m = apply_confidence_and_abstention(guard, mismatch)
    assert out_m["frame_decision"] == F_HUMAN
    assert out_m["human_review_required"] is True
    assert out_m["candidates"][0]["decision"] == D_HUMAN
    assert out_m["candidates"][0]["risk_type"] == "ppe_missing"
    assert REASON_GATEWAY_MISMATCH in out_m["candidates"][0]["reasons"]
    assert out_m["candidates"][0]["low_confidence_only"] is False
    assert out_m["confirmed_findings"] == 0

    # gateway 说 candidates_processed 但候选为空，guard 有候选 → 同样保守人审
    empty_processed = make_gateway([], decision="candidates_processed")
    out_e = apply_confidence_and_abstention(guard, empty_processed)
    assert out_e["frame_decision"] == F_HUMAN
    assert out_e["candidates"][0]["decision"] == D_HUMAN
    assert REASON_GATEWAY_MISMATCH in out_e["candidates"][0]["reasons"]

    # gateway candidates_processed 无候选且 guard 也无候选 → 不能 clean（不一致），fail-closed
    guard_clean = make_guard(inventory=[obj("o1", 0.9)])
    out_c = apply_confidence_and_abstention(guard_clean, empty_processed)
    assert out_c["frame_decision"] == F_NO_CANDIDATE
    assert out_c["human_review_required"] is False
    assert out_c["confirmed_findings"] == 0


def test_forbidden_confirmed_decision_is_rewritten_and_never_leaks():
    guard = make_guard(inventory=[obj("o1", 0.9), obj("o2", 0.5)],
                       candidates={"ppe_missing": ["o1"], "reagent_management": ["o2"]})
    gateway = make_gateway([
        cand("ppe_missing", "confirmed", confirmed=True),
        cand("reagent_management", "verdict", confirmed=False),
    ])
    out = apply_confidence_and_abstention(guard, gateway)
    by = _by_rt(out)

    for rt in ("ppe_missing", "reagent_management"):
        c = by[rt]
        assert c["decision"] == D_HUMAN
        assert c["confirmed"] is False
        assert c["original_decision"] == "invalid_forbidden_decision"
        assert REASON_CONFIRMED_BLOCKED in c["reasons"]
        assert REASON_CONFIRMED_BLOCKED in c["reason"]
        assert c["needs_human_review"] is True

    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    assert out["confirmed_findings"] == 0
    assert out["invariants"]["no_forbidden_candidate_decision"] is True
    assert out["invariants"]["confirmed_emitted"] is False
    assert _walk_confirmed_true(out) == []
    # 序列化后也不含 confirmed:true / "decision": "confirmed"
    blob = json.dumps(out, ensure_ascii=False)
    assert '"confirmed": true' not in blob
    assert '"confirmed": true' not in blob.lower()
    assert '"decision": "confirmed"' not in blob


def test_unrecognized_gateway_or_candidate_decision_fail_closed():
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]})

    # gateway 帧级未知 decision（非 abstain/blocked/no_candidate/candidates_processed）→ human
    odd_gw = make_gateway([cand("ppe_missing", D_REENTRY)], decision="something_new")
    out = apply_confidence_and_abstention(guard, odd_gw)
    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    c = out["candidates"][0]
    assert c["decision"] == D_HUMAN
    assert c["original_decision"] == D_REENTRY
    assert "gateway_decision_unrecognized_fail_closed" in c["reasons"]
    assert out["confirmed_findings"] == 0

    # 候选级未知 decision（如误塞 abstain）→ human，不冒充 reentry
    odd_cand_gw = make_gateway([cand("ppe_missing", D_ABSTAIN)], decision="candidates_processed")
    out2 = apply_confidence_and_abstention(guard, odd_cand_gw)
    c2 = out2["candidates"][0]
    assert c2["decision"] == D_HUMAN
    assert c2["original_decision"] == "invalid_unrecognized_decision"
    assert REASON_UNRECOGNIZED_DECISION in c2["reasons"]
    assert out2["human_review_required"] is True
    assert _walk_confirmed_true(out2) == []


def test_blocked_candidate_slot_is_never_downgraded():
    guard = make_guard(inventory=[obj("o1", 0.5), obj("o2", 0.9)],
                       candidates={"ppe_missing": ["o1"], "reagent_management": ["o2"]})
    gateway = make_gateway([
        cand("ppe_missing", D_BLOCKED, reasons=["conclusion_field_leak"]),
        cand("reagent_management", D_BLOCKED, reasons=["conclusion_field_leak"]),
    ])
    out = apply_confidence_and_abstention(guard, gateway)
    by = _by_rt(out)

    # 低置信 blocked：保持 blocked（比 human 更严），追加低置信 reason，不降级
    assert by["ppe_missing"]["decision"] == D_BLOCKED
    assert by["ppe_missing"]["original_decision"] == D_BLOCKED
    assert REASON_LOW_CONFIDENCE in by["ppe_missing"]["reasons"]
    assert by["ppe_missing"]["low_confidence_only"] is True
    # 高置信 blocked：保持 blocked，无低置信 reason
    assert by["reagent_management"]["decision"] == D_BLOCKED
    assert REASON_LOW_CONFIDENCE not in by["reagent_management"]["reasons"]
    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    assert out["summary"]["by_decision"] == {D_BLOCKED: 2}
    assert out["confirmed_findings"] == 0
    assert _walk_confirmed_true(out) == []


def test_a4_union_second_only_candidate_has_no_primary_binding_and_stays_human():
    # a4_candidate_union 的 second-only 候选：主 guard 无该 rt 的 class_check → 无 valid_object_ids
    guard = make_guard(inventory=[obj("o1", 0.9)])
    gateway = make_gateway([cand("reagent_management", D_HUMAN,
                                 reasons=["a4_divergence", "second_source_only_unverified"],
                                 a4_status="only_b")])
    out = apply_confidence_and_abstention(guard, gateway)
    c = out["candidates"][0]
    assert c["decision"] == D_HUMAN
    assert c["a4_status"] == "only_b"
    assert "a4_divergence" in c["reasons"]
    assert "second_source_only_unverified" in c["reasons"]
    assert REASON_NO_VALID_OBJECTS in c["reasons"]
    assert c["confidence_support"] == "no_valid_objects"
    assert c["low_confidence_only"] is False
    assert out["frame_decision"] == F_HUMAN
    assert out["human_review_required"] is True
    assert out["confirmed_findings"] == 0


def test_unable_class_on_candidate_frame_is_surfaced_but_does_not_override_gate1():
    # 候选帧（高置信 reentry）+ 其他类 unable：abstention_classes 如实列出；Gate2 只用于无候选帧
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]},
                       unable=["container_bulging"])
    gateway = make_gateway([cand("ppe_missing", D_REENTRY)], decision="candidates_processed")
    out = apply_confidence_and_abstention(guard, gateway)
    assert out["frame_decision"] == F_REENTRY
    assert out["candidates"][0]["decision"] == D_REENTRY
    assert out["abstention_classes"] == ["container_bulging"]
    assert out["human_review_required"] is False
    assert out["summary"]["abstention_classes_total"] == 1
    assert _walk_confirmed_true(out) == []


# --------------------------------------------------------------------------- #
# 输入不变性 / 输出隔离 / 参数校验
# --------------------------------------------------------------------------- #
def test_inputs_are_not_mutated_and_output_is_isolated():
    guard = make_guard(
        inventory=[obj("o1", 0.9), obj("o3", 0.5), obj("o4", 0.5), obj("u1", 0.7)],
        candidates={"ppe_missing": ["o1"], "reagent_management": ["o3", "o4"]},
        unable=["container_bulging"], needs_human_review=True,
        violations={"dangling_object_ids": 1},
    )
    gateway = make_gateway([
        cand("ppe_missing", D_REENTRY),
        cand("reagent_management", D_REENTRY, reasons=["weak_evidence"], a4_status="same"),
    ])
    snap_g, snap_gw = copy.deepcopy(guard), copy.deepcopy(gateway)
    out1 = apply_confidence_and_abstention(guard, gateway)

    assert guard == snap_g, "guard_result 被修改"
    assert gateway == snap_gw, "gateway_result 被修改"
    assert out1["frame_decision"] == F_HUMAN
    assert out1["human_review_required"] is True
    assert _walk_confirmed_true(out1) == []

    # 修改输出任意嵌套结构，输入及第二次输出都必须不受影响
    out1["candidates"][0]["reasons"].append("MUTATED")
    out1["candidates"][0]["bound_object_ids"].append("MUTATED")
    out1["abstention_classes"].append("MUTATED")
    out1["class_states"]["ppe_missing"] = "MUTATED"
    out1["frame_reasons"].append("MUTATED")
    assert guard == snap_g
    assert gateway == snap_gw

    out2 = apply_confidence_and_abstention(guard, gateway)
    assert out2["candidates"][0]["reasons"] == []
    assert "MUTATED" not in out2["candidates"][0]["reasons"]
    assert out2["abstention_classes"] == ["container_bulging"]
    assert out2["class_states"]["ppe_missing"] == "candidate_objects"
    assert _walk_confirmed_true(out2) == []
    assert out2["invariants"]["human_review_not_downgraded"] is True
    assert out2["invariants"]["blocked_not_downgraded"] is True


def test_invalid_threshold_and_nonmapping_guard_fail_safely():
    guard = make_guard(inventory=[obj("o1", 0.9)], candidates={"ppe_missing": ["o1"]})
    gateway = make_gateway([cand("ppe_missing", D_REENTRY)])
    for bad in (1.5, -0.1, True, "0.7", None, float("nan")):
        with pytest.raises(ValueError):
            apply_confidence_and_abstention(guard, gateway, min_candidate_confidence=bad)

    # guard 非 mapping → 当缺失处理，fail-closed abstain，不崩、不确认
    out = apply_confidence_and_abstention(None, None)
    assert out["frame_decision"] == F_ABSTAIN
    assert out["human_review_required"] is True
    assert out["confirmed_findings"] == 0
    assert _walk_confirmed_true(out) == []


def test_result_contains_required_top_level_fields_and_deterministic():
    guard = make_guard(inventory=[obj("o1", 0.9), obj("o3", 0.5)],
                       candidates={"ppe_missing": ["o1"], "reagent_management": ["o3"]})
    gateway = make_gateway([cand("ppe_missing", D_REENTRY),
                            cand("reagent_management", D_REENTRY)])
    out_a = apply_confidence_and_abstention(guard, gateway)
    out_b = apply_confidence_and_abstention(guard, gateway)
    assert out_a == out_b  # 纯函数、确定性
    for key in ("frame_decision", "candidates", "abstention_classes", "human_review_required",
                "confirmed_findings", "invariants", "summary", "gateway_decision_original"):
        assert key in out_a
    assert out_a["frame_decision"] == F_HUMAN
    for c in out_a["candidates"]:
        for key in ("risk_type", "decision", "reason", "a4_status", "confirmed"):
            assert key in c
    assert out_a["confirmed_findings"] == 0
    assert out_a["invariants"]["inputs_modified"] is False
    assert out_a["invariants"]["shadow_replay_only"] is True
    assert out_a["invariants"]["confirmed_emitted"] is False
    for key in ("confirmed_findings_zero", "no_forbidden_candidate_decision",
                "human_review_not_downgraded", "blocked_not_downgraded",
                "reentry_escalations_explained", "shadow_replay_only"):
        assert out_a["invariants"][key] is True
    assert out_a["invariants"]["confidence_threshold"] == 0.7

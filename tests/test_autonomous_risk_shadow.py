"""Synthetic tests for the shadow-only autonomous risk orchestrator.

覆盖：不修改入参、高置信自动候选、低置信/人审/无有效对象/禁止 decision -> 人审、
unable_to_check 弃权、干净无候选、人审优先于自动候选、缺 gateway 保守人审、
guard 非 ok / 非法阈值 / gate 异常 / 畸形入参 fail-closed、禁止字段零泄漏、
schema/audit/steps/frame_meta、confirmed 永远 False / 0。
不需要真实数据集，不调用任何 API。
"""
from __future__ import annotations

import copy
import json

import pytest

import autonomous_risk_shadow as shadow
from autonomous_risk_shadow import (
    CANDIDATE_AUTO,
    CANDIDATE_HUMAN,
    FRAME_AUTO_CANDIDATE,
    FRAME_DECISIONS,
    FRAME_HUMAN_REVIEW_REQUIRED,
    FRAME_NO_CANDIDATE,
    FRAME_NO_CANDIDATE_WITH_ABSTENTION,
    SHADOW_SCHEMA,
    SHADOW_VERSION,
    run_autonomous_risk_shadow,
)

RISK_TYPES = [
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
]


# --------------------------------------------------------------------------- #
# synthetic builders
# --------------------------------------------------------------------------- #
def make_guard(
    risk_type: str = "fire",
    confidence: float = 0.92,
    *,
    state: str = "present",
    object_id: str = "obj1",
    risk_candidates=None,
    extra_checks=None,
    extra_inventory=None,
):
    checks = {risk_type: {"state": state, "valid_object_ids": [object_id]}}
    checks.update(extra_checks or {})
    inventory = [{
        "id": object_id,
        "confidence": confidence,
        "bbox": [0.1, 0.2, 0.3, 0.4],
        "label": risk_type,
        "category": "synthetic",
    }]
    inventory.extend(extra_inventory or [])
    return {
        "status": "ok",
        "needs_human_review": False,
        "violations": {},
        "class_checks": checks,
        "risk_candidates": list(risk_candidates) if risk_candidates is not None else [risk_type],
        "inventory": inventory,
    }


def make_gateway(candidates, *, decision: str = "candidates_processed", enabled: bool = True):
    return {"enabled": enabled, "decision": decision, "candidates": candidates}


def make_candidate(risk_type: str = "fire", decision: str = "rule_reentry_required", **extra):
    cand = {
        "risk_type": risk_type,
        "decision": decision,
        "reasons": ["synthetic candidate reason"],
        "a4_status": "",
    }
    cand.update(extra)
    return cand


def cleanup_guard(checks=None, risk_candidates=None):
    if checks is None:
        checks = {rt: {"state": "checked_not_found"} for rt in RISK_TYPES}
    return {
        "status": "ok",
        "needs_human_review": False,
        "violations": {},
        "class_checks": checks,
        "risk_candidates": list(risk_candidates or []),
        "inventory": [],
    }


def assert_never_confirmed(output):
    """Recursively assert confirmed-ish fields are never true / never non-zero."""
    assert output["confirmed_findings"] == 0
    assert output["auto_confirm_allowed"] is False
    assert output.get("confirmed") is False
    assert output.get("confirmed_emitted") is False
    assert output["frame_decision"] in FRAME_DECISIONS
    assert output["schema"] == SHADOW_SCHEMA
    assert output["version"] == SHADOW_VERSION

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "confirmed":
                    assert value is False, f"confirmed must always be False at {key}"
                elif key == "confirmed_findings":
                    assert value == 0, "confirmed_findings must always be 0"
                elif key == "auto_confirm_allowed":
                    assert value is False, "auto_confirm_allowed must always be False"
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(output)
    for cand in output["candidates"]:
        assert cand["confirmed"] is False
        assert cand["verification_required"] is True
        assert cand["decision"] in (CANDIDATE_AUTO, CANDIDATE_HUMAN)


# --------------------------------------------------------------------------- #
# 1. high confidence rule_reentry_required -> auto_candidate (still not confirmed)
# --------------------------------------------------------------------------- #
def test_high_confidence_rule_reentry_becomes_auto_candidate_only():
    guard = make_guard("fire", 0.92)
    gateway = make_gateway([make_candidate("fire", "rule_reentry_required", reasons=["high conf fire"])])
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_AUTO_CANDIDATE
    assert out["human_review_required"] is False
    assert out["error"] is None and out["fail_closed"] is False
    assert len(out["candidates"]) == 1
    cand = out["candidates"][0]
    assert cand["risk_type"] == "fire"
    assert cand["decision"] == CANDIDATE_AUTO
    assert cand["gate_decision"] == "rule_reentry_required"
    assert cand["confirmed"] is False
    assert cand["verification_required"] is True
    assert cand["any_high_confidence"] is True
    assert cand["bound_object_ids"] == ["obj1"]
    assert cand["confidences"] == [0.92]
    assert cand["max_confidence"] == 0.92
    assert "high conf fire" in cand["reasons"]
    # evidence slots: object ids / bbox / conf / guard flags
    assert cand["evidence"]["bboxes"]["obj1"] == [0.1, 0.2, 0.3, 0.4]
    assert cand["evidence"]["objects"][0]["confidence"] == 0.92
    assert cand["evidence"]["objects"][0]["found"] is True
    assert cand["evidence"]["guard_flags"]["class_state"] == "present"
    assert cand["evidence"]["guard_flags"]["guard_risk_candidates"] == ["fire"]
    assert cand["evidence"]["source"]["gate_frame_decision"] == "rule_reentry_required"
    assert out["source_decisions"]["gate_frame_decision"] == "rule_reentry_required"
    assert out["source_decisions"]["gateway_decision_original"] == "candidates_processed"
    assert out["summary"]["auto_candidates"] == 1
    assert out["summary"]["candidates_total"] == 1
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 2. low confidence -> human_review_required (not auto)
# --------------------------------------------------------------------------- #
def test_low_confidence_candidate_routes_to_human_review():
    guard = make_guard("fire", 0.5)
    gateway = make_gateway([make_candidate("fire", "rule_reentry_required")])
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert len(out["candidates"]) == 1
    cand = out["candidates"][0]
    assert cand["decision"] == CANDIDATE_HUMAN
    assert cand["any_high_confidence"] is False
    assert cand["max_confidence"] == 0.5
    assert cand["confidence_support"] == "low_only"
    assert cand["low_confidence_only"] is True
    assert cand["needs_human_review"] is True
    assert any("low_confidence" in r for r in cand["reasons"])
    assert out["summary"]["auto_candidates"] == 0
    assert out["summary"]["human_review_candidates"] == 1
    assert_never_confirmed(out)


def test_threshold_is_passed_to_gate_and_can_escalate_auto_candidate():
    guard = make_guard("fire", 0.8)
    gateway = make_gateway([make_candidate("fire", "rule_reentry_required")])

    default_out = run_autonomous_risk_shadow(guard, gateway)
    assert default_out["frame_decision"] == FRAME_AUTO_CANDIDATE
    assert default_out["candidates"][0]["max_confidence"] == 0.8

    strict_out = run_autonomous_risk_shadow(guard, gateway, min_candidate_confidence=0.85)
    assert strict_out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert strict_out["human_review_required"] is True
    assert strict_out["candidates"][0]["decision"] == CANDIDATE_HUMAN
    assert strict_out["candidates"][0]["confidence_threshold"] == 0.85
    assert strict_out["source_decisions"]["min_candidate_confidence"] == 0.85
    assert_never_confirmed(strict_out)


# --------------------------------------------------------------------------- #
# 3. human_review decision stays human even with high confidence
# --------------------------------------------------------------------------- #
def test_high_confidence_human_review_candidate_never_becomes_auto():
    guard = make_guard("reagent_management", 0.95)
    gateway = make_gateway([make_candidate("reagent_management", "human_review")])
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    cand = out["candidates"][0]
    assert cand["decision"] == CANDIDATE_HUMAN
    assert cand["any_high_confidence"] is True  # evidence may be high...
    assert cand["gate_decision"] == "human_review"  # ...but gate decision stays human
    assert any("not_auto_eligible" in r for r in cand["reasons"])
    assert out["summary"]["auto_candidates"] == 0
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 4. rule_reentry_required without any valid bound object -> human, not auto
# --------------------------------------------------------------------------- #
def test_rule_reentry_without_valid_objects_is_human_review():
    guard = make_guard("fire", 0.92)
    guard["class_checks"]["fire"] = {"state": "checked_not_found", "valid_object_ids": []}
    gateway = make_gateway([make_candidate("fire", "rule_reentry_required")])
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    cand = out["candidates"][0]
    assert cand["decision"] == CANDIDATE_HUMAN
    assert cand["any_high_confidence"] is False
    assert cand["bound_object_ids"] == []
    assert cand["confidences"] == []
    assert cand["max_confidence"] is None
    assert cand["evidence"]["objects"] == []
    assert cand["evidence"]["bboxes"] == {}
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 5. unable_to_check + no candidates -> no_candidate_with_abstention
# --------------------------------------------------------------------------- #
def test_unable_to_check_without_candidates_abstains():
    guard = cleanup_guard(checks={"ppe_missing": {"state": "unable_to_check"}})
    gateway = make_gateway([], decision="no_candidate")
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_NO_CANDIDATE_WITH_ABSTENTION
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["abstention_classes"] == ["ppe_missing"]
    assert out["source_decisions"]["gate_frame_decision"] == "no_candidate_with_abstention"
    assert any("ppe_missing" in r for r in out["frame_reasons"])
    assert out["summary"]["abstention_classes_total"] == 1
    assert out["summary"]["candidates_total"] == 0
    assert out["error"] is None
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 6. clean frame -> no_candidate
# --------------------------------------------------------------------------- #
def test_clean_frame_yields_no_candidate():
    guard = cleanup_guard()
    gateway = make_gateway([], decision="no_candidate")
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_NO_CANDIDATE
    assert out["human_review_required"] is False
    assert out["candidates"] == []
    assert out["abstention_classes"] == []
    assert out["frame_reasons"] == []
    assert out["summary"]["candidates_total"] == 0
    assert out["summary"]["auto_candidates"] == 0
    assert out["summary"]["human_review_candidates"] == 0
    assert out["error"] is None and out["fail_closed"] is False
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 7. any human candidate takes precedence over an auto candidate
# --------------------------------------------------------------------------- #
def test_any_human_candidate_overrides_auto_candidate_at_frame_level():
    guard = make_guard(
        "fire", 0.92,
        risk_candidates=["fire", "spill_or_obstruction"],
        extra_checks={"spill_or_obstruction": {"state": "present", "valid_object_ids": ["obj2"]}},
        extra_inventory=[{"id": "obj2", "confidence": 0.9, "bbox": [0.5, 0.5, 0.6, 0.6]}],
    )
    gateway = make_gateway([
        make_candidate("fire", "rule_reentry_required"),
        make_candidate("spill_or_obstruction", "human_review"),
    ])
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert [(c["risk_type"], c["decision"]) for c in out["candidates"]] == [
        ("fire", CANDIDATE_AUTO),
        ("spill_or_obstruction", CANDIDATE_HUMAN),
    ]
    assert out["summary"]["auto_candidates"] == 1
    assert out["summary"]["human_review_candidates"] == 1
    assert out["candidates"][0]["confirmed"] is False
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 8. inputs are never mutated; output is detached from inputs
# --------------------------------------------------------------------------- #
def test_inputs_are_not_mutated_and_output_is_detached():
    guard = make_guard("fire", 0.92, risk_candidates=["fire"])
    gateway = make_gateway([
        make_candidate("fire", "rule_reentry_required", extra_nested={"items": [1, 2, 3]})
    ])
    meta = {"dataset": "synthetic_ds", "frame_id": "frame-001", "nested": {"tags": ["a", "b"]}}
    guard_snapshot = json.dumps(guard, sort_keys=True, ensure_ascii=False)
    gateway_snapshot = json.dumps(gateway, sort_keys=True, ensure_ascii=False)
    meta_snapshot = json.dumps(meta, sort_keys=True, ensure_ascii=False)

    out = run_autonomous_risk_shadow(guard, gateway, frame_meta=meta)

    assert json.dumps(guard, sort_keys=True, ensure_ascii=False) == guard_snapshot
    assert json.dumps(gateway, sort_keys=True, ensure_ascii=False) == gateway_snapshot
    assert json.dumps(meta, sort_keys=True, ensure_ascii=False) == meta_snapshot
    copied = copy.deepcopy(out["frame_meta"])
    assert copied == meta

    # mutate output; inputs must stay untouched
    out["candidates"][0]["reasons"].append("MUTATED_OUTPUT")
    out["candidates"][0]["bound_object_ids"].append("MUTATED_ID")
    out["frame_meta"]["nested"]["tags"].append("MUTATED_TAG")
    out["audit_trail"].append({"step": "MUTATED"})
    assert json.dumps(guard, sort_keys=True, ensure_ascii=False) == guard_snapshot
    assert json.dumps(gateway, sort_keys=True, ensure_ascii=False) == gateway_snapshot
    assert json.dumps(meta, sort_keys=True, ensure_ascii=False) == meta_snapshot

    # output is JSON-serializable and fresh
    fresh = run_autonomous_risk_shadow(guard, gateway, frame_meta=meta)
    assert fresh["frame_decision"] == FRAME_AUTO_CANDIDATE
    assert fresh["candidates"][0]["reasons"] == [
        "synthetic candidate reason",
        "shadow_rule_reentry_required_with_high_confidence",
    ]
    assert "MUTATED_OUTPUT" not in json.dumps(fresh)
    assert json.loads(json.dumps(fresh, ensure_ascii=False))["frame_decision"] == FRAME_AUTO_CANDIDATE


# --------------------------------------------------------------------------- #
# 9. forbidden/secret input keys never leak into output
# --------------------------------------------------------------------------- #
def test_forbidden_input_keys_do_not_leak_into_output():
    guard = make_guard("fire", 0.92)
    guard.update({
        "confirmed": True,
        "confirmed_finding": {"object_id": "obj1"},
        "finding": "LEAK_GUARD_FINDING_MARKER",
        "secret_token": "LEAK_GUARD_SECRET_MARKER",
    })
    gateway = make_gateway([
        make_candidate("fire", "rule_reentry_required", confirmed=True,
                       finding="LEAK_CANDIDATE_FINDING_MARKER",
                       secret="LEAK_CANDIDATE_SECRET_MARKER")
    ])
    gateway.update({
        "confirmed": True,
        "finding": "LEAK_GATEWAY_FINDING_MARKER",
        "api_key": "LEAK_GATEWAY_SECRET_MARKER",
    })
    meta = {
        "dataset": "synthetic_ds",
        "confirmed": True,
        "finding": "LEAK_META_FINDING_MARKER",
        "secret_token": "LEAK_META_SECRET_MARKER",
        "nested": {"finding_id": "LEAK_NESTED_FINDING_MARKER", "sample_id": "keep-me"},
    }
    out = run_autonomous_risk_shadow(guard, gateway, frame_meta=meta)
    text = json.dumps(out, ensure_ascii=False)

    for marker in (
        "LEAK_GUARD_FINDING_MARKER", "LEAK_GUARD_SECRET_MARKER",
        "LEAK_CANDIDATE_FINDING_MARKER", "LEAK_CANDIDATE_SECRET_MARKER",
        "LEAK_GATEWAY_FINDING_MARKER", "LEAK_GATEWAY_SECRET_MARKER",
        "LEAK_META_FINDING_MARKER", "LEAK_META_SECRET_MARKER",
        "LEAK_NESTED_FINDING_MARKER",
    ):
        assert marker not in text, f"forbidden marker leaked: {marker}"
    assert out["frame_meta"] == {"dataset": "synthetic_ds", "nested": {"sample_id": "keep-me"}}
    # even with a planted confirmed=True candidate, the shadow output never confirms
    for cand in out["candidates"]:
        assert cand["confirmed"] is False
        assert cand["decision"] == CANDIDATE_HUMAN
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 10. forbidden / unknown / unclear candidate decisions never become auto
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "raw_decision",
    ["confirmed", "confirmed_finding", "is_risk", "verdict", "unclear",
     "blocked", "human_review", "some_unknown_state", None, ""],
)
def test_forbidden_or_unknown_candidate_decisions_never_auto(raw_decision):
    guard = make_guard("fire", 0.99)
    cand = make_candidate("fire", "placeholder")
    if raw_decision is None:
        cand.pop("decision", None)
    else:
        cand["decision"] = raw_decision
    gateway = make_gateway([cand])
    out = run_autonomous_risk_shadow(guard, gateway)
    text = json.dumps(out, ensure_ascii=False).lower()

    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"], "gate should surface a conservative human candidate"
    assert all(c["decision"] == CANDIDATE_HUMAN for c in out["candidates"])
    assert out["summary"]["auto_candidates"] == 0
    assert out["human_review_required"] is True
    # no forbidden decision leaks as a candidate decision label
    for c in out["candidates"]:
        assert c["decision"] not in ("confirmed", "is_risk", "verdict", "unclear")
        assert c["decision"] == CANDIDATE_HUMAN
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 11. malformed inputs -> fail-closed human_review_required with error + abstain
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("bad_guard", [None, "not-a-mapping", 123, [], object()])
def test_malformed_guard_input_fails_closed(bad_guard):
    out = run_autonomous_risk_shadow(bad_guard, make_gateway([make_candidate()]))
    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["abstention_classes"] == ["malformed_guard_input"]
    assert out["error"]["code"] == "malformed_guard_input"
    assert out["error"]["message"]
    assert out["fail_closed"] is True
    steps = [s["step"] for s in out["audit_trail"]]
    assert steps[:2] == ["receive_inputs", "validate_inputs"]
    assert "fail_closed" in steps and "shadow_invariants" in steps
    assert_never_confirmed(out)


@pytest.mark.parametrize("bad_gateway", [["candidates"], "not-a-mapping", 7, []])
def test_malformed_gateway_input_fails_closed(bad_gateway):
    out = run_autonomous_risk_shadow(make_guard(), bad_gateway)
    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["abstention_classes"] == ["malformed_gateway_input"]
    assert out["error"]["code"] == "malformed_gateway_input"
    assert out["fail_closed"] is True
    assert "fail_closed" in [s["step"] for s in out["audit_trail"]]
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 12. exception from the gate -> fail-closed (error + abstain, confirmed 0)
# --------------------------------------------------------------------------- #
def test_gate_exception_fails_closed(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("synthetic gate explosion")

    monkeypatch.setattr(
        shadow.abstention_confidence_gate, "apply_confidence_and_abstention", boom
    )
    out = run_autonomous_risk_shadow(
        make_guard(), make_gateway([make_candidate()]), frame_meta={"dataset": "x"}
    )
    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["abstention_classes"] == ["gate_exception"]
    assert out["error"]["code"] == "gate_exception"
    assert out["error"]["type"] == "RuntimeError"
    assert "synthetic gate explosion" in out["error"]["message"]
    assert out["fail_closed"] is True
    assert any(s["status"] == "exception" for s in out["audit_trail"])
    assert out["frame_meta"] == {"dataset": "x"}
    assert_never_confirmed(out)


def test_malformed_gate_output_fails_closed(monkeypatch):
    monkeypatch.setattr(
        shadow.abstention_confidence_gate,
        "apply_confidence_and_abstention",
        lambda *a, **k: {"schema": "abstention-confidence-gate.v1", "frame_decision": "bogus",
                         "candidates": [], "abstention_classes": []},
    )
    out = run_autonomous_risk_shadow(make_guard(), make_gateway([make_candidate()]))
    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["abstention_classes"] == ["gate_exception"]
    assert out["error"]["code"] == "gate_exception"
    assert out["fail_closed"] is True
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 13. invalid threshold -> fail-closed human_review_required with error
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("bad_threshold", [1.5, -0.1, float("nan"), float("inf"), "0.7", None, True])
def test_invalid_threshold_fails_closed(bad_threshold):
    out = run_autonomous_risk_shadow(
        make_guard(), make_gateway([make_candidate()]), min_candidate_confidence=bad_threshold
    )
    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["abstention_classes"] == ["invalid_min_candidate_confidence"]
    assert out["error"]["code"] == "invalid_min_candidate_confidence"
    assert out["fail_closed"] is True
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 14. guard not ok -> fail-closed human (never auto / never clean)
# --------------------------------------------------------------------------- #
def test_guard_not_ok_fails_closed_human_review():
    guard = {"status": "error", "needs_human_review": False, "violations": {},
             "class_checks": {}, "risk_candidates": [], "inventory": []}
    gateway = make_gateway([], decision="no_candidate")
    out = run_autonomous_risk_shadow(guard, gateway)

    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["auto_confirm_allowed"] is False
    assert out["abstention_classes"] == ["gate_fail_closed:abstain"]
    assert out["source_decisions"]["guard_status"] == "error"
    assert out["error"] is None  # gate handled fail-closed; not an exception
    assert_never_confirmed(out)


def test_gateway_abstain_decision_fails_closed_human():
    guard = cleanup_guard(checks={"ppe_missing": {"state": "unable_to_check"}})
    gateway = make_gateway([], decision="abstain")
    out = run_autonomous_risk_shadow(guard, gateway)
    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["candidates"] == []
    assert out["abstention_classes"] == ["ppe_missing"]
    assert out["source_decisions"]["gate_frame_decision"] == "abstain"
    assert out["source_decisions"]["gateway_decision_original"] == "abstain"
    assert out["error"] is None
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 15. missing gateway with guard risk candidates -> conservative human candidates
# --------------------------------------------------------------------------- #
def test_missing_gateway_with_guard_risk_candidates_is_conservative_human():
    guard = make_guard("fire", 0.92, risk_candidates=["fire"])
    out = run_autonomous_risk_shadow(guard, None)

    assert out["frame_decision"] == FRAME_HUMAN_REVIEW_REQUIRED
    assert out["human_review_required"] is True
    assert out["error"] is None
    assert len(out["candidates"]) == 1
    cand = out["candidates"][0]
    assert cand["risk_type"] == "fire"
    assert cand["decision"] == CANDIDATE_HUMAN
    assert cand["gate_decision"] == "human_review"
    assert cand["confirmed"] is False
    assert any("gateway" in r for r in cand["reasons"])
    assert out["summary"]["auto_candidates"] == 0
    assert out["source_decisions"]["gateway_enabled"] is False
    assert_never_confirmed(out)


# --------------------------------------------------------------------------- #
# 16. schema / audit trail / candidate audit / frame_meta
# --------------------------------------------------------------------------- #
def test_schema_audit_trail_steps_and_frame_meta():
    guard = make_guard("fire", 0.92)
    gateway = make_gateway([make_candidate("fire", "rule_reentry_required")])
    meta = {"dataset": "synthetic_ds", "frame_id": "frame-042", "nested": {"keep": [1, 2]}}
    out = run_autonomous_risk_shadow(guard, gateway, frame_meta=meta)

    assert out["schema"] == SHADOW_SCHEMA == "autonomous-risk-shadow.v1"
    assert out["schema_version"] == out["version"] == SHADOW_VERSION
    assert out["mode"] == "shadow_only"
    assert out["shadow_only"] is True
    assert out["frame_meta"] == meta
    assert out["frame_decision"] == FRAME_AUTO_CANDIDATE
    assert out["frame_decision"] in FRAME_DECISIONS

    steps = [s["step"] for s in out["audit_trail"]]
    assert steps == [
        "receive_inputs",
        "validate_inputs",
        "confidence_and_abstention_gate",
        "map_candidates",
        "resolve_frame_decision",
        "shadow_invariants",
    ]
    assert all(isinstance(s["detail"], dict) for s in out["audit_trail"])
    gate_step = out["audit_trail"][2]["detail"]
    assert gate_step["gate_frame_decision"] == "rule_reentry_required"
    assert gate_step["gate_candidates_total"] == 1
    resolve_step = out["audit_trail"][4]["detail"]
    assert resolve_step["frame_decision"] == FRAME_AUTO_CANDIDATE

    cand = out["candidates"][0]
    cand_steps = [a["step"] for a in cand["audit"]]
    assert cand_steps == [
        "gate_candidate",
        "map_candidate_decision",
        "bind_evidence",
        "shadow_confirmed_guard",
    ]
    assert all(isinstance(a["detail"], dict) for a in cand["audit"])
    assert cand["audit"][1]["detail"]["output_decision"] == CANDIDATE_AUTO
    assert cand["audit"][2]["detail"]["bound_object_ids"] == ["obj1"]
    assert cand["audit"][2]["detail"]["bbox_count"] == 1
    assert out["summary"]["confirmed_findings"] == 0
    assert_never_confirmed(out)


def test_frame_meta_defaults_to_none_and_is_not_shared():
    guard = make_guard("fire", 0.92)
    gateway = make_gateway([make_candidate("fire", "rule_reentry_required")])
    out = run_autonomous_risk_shadow(guard, gateway)
    assert out["frame_meta"] is None
    out2 = run_autonomous_risk_shadow(guard, gateway, frame_meta={"dataset": "a", "nested": {"x": 1}})
    out2["frame_meta"]["nested"]["x"] = 999
    out3 = run_autonomous_risk_shadow(guard, gateway, frame_meta={"dataset": "a", "nested": {"x": 1}})
    assert out3["frame_meta"] == {"dataset": "a", "nested": {"x": 1}}

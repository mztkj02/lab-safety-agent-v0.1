"""Synthetic tests for the r761 extended hazard policy + separate shadow gate.

Covers: 7 extended risk categories (positive / clear-normal / missing evidence / gray),
pure_obstruction always non-risk observation, clutter_or_housekeeping excluded,
unknown types fail closed, policy tunability/override (immutably), non-mutation,
confirmed_findings always 0, batch summary, and separation from core7 r746.
No images, no API calls, no default pipeline changes.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import extended_hazard_policy as ehp  # noqa: E402
from extended_hazard_policy import (  # noqa: E402
    DECISIONS,
    EXCLUDED_CATEGORIES,
    EXCLUDED_CLUTTER_REASON,
    HUMAN,
    OBSERVATION,
    OBSERVATION_ONLY_CATEGORIES,
    PURE_OBSTRUCTION_REASON,
    RISK,
    RISK_TYPES,
    SUPPRESSED,
    PolicyValidationError,
    effective_policy_hash,
    evaluate_candidate,
    evaluate_candidates,
    get_rule,
    load_policy,
    save_policy,
    set_param,
    set_rule_enabled,
    update_rule,
    validate_policy,
)

POLICY = load_policy()
POLICY_HASH = effective_policy_hash(POLICY)

# Per-class evidence templates (field names come from config candidate_fields docs).
POSITIVE = {
    "power_strip_or_plug": {"visible_power_strip": True, "unsafe_condition": True},
    "cable_management": {"visible_cable": True, "trip_hazard": True},
    "chemical_container_storage": {"visible_chemical_container": True, "improper_storage": True},
    "oil_container_storage": {"visible_oil_container": True, "leak_risk": True},
    "dirty_floor": {"floor_visible": True, "obvious_dirt": True},
    "gas_cylinder_label_wear": {"visible_gas_cylinder": True, "label_state": "worn"},
    "open_liquid_container": {"visible_liquid_container": True, "open_container": True},
}
NORMAL = {
    "power_strip_or_plug": {"visible_power_strip": True, "properly_used": True},
    "cable_management": {"visible_cable": True, "properly_routed": True},
    "chemical_container_storage": {"visible_chemical_container": True, "properly_stored": True},
    "oil_container_storage": {"visible_oil_container": True, "properly_stored": True},
    "dirty_floor": {"floor_visible": True, "clean": True},
    "gas_cylinder_label_wear": {"visible_gas_cylinder": True, "label_state": "intact"},
    "open_liquid_container": {"visible_liquid_container": True, "sealed": True},
}
PRESENCE = {
    "power_strip_or_plug": "visible_power_strip",
    "cable_management": "visible_cable",
    "chemical_container_storage": "visible_chemical_container",
    "oil_container_storage": "visible_oil_container",
    "dirty_floor": "floor_visible",
    "gas_cylinder_label_wear": "visible_gas_cylinder",
    "open_liquid_container": "visible_liquid_container",
}
EXTRA_HAZARD_VARIANTS = {
    "power_strip_or_plug": ["overloaded", "damaged", "daisy_chained", "overheating_or_burning_smell"],
    "cable_management": ["damaged", "unsafe_routing", "crosses_walkway"],
    "chemical_container_storage": ["exposed", "unlabeled", "incompatible_storage", "leaking"],
    "oil_container_storage": ["improper_storage", "leaking", "uncontained", "near_heat_source"],
    "dirty_floor": ["liquid_puddle", "grease_or_oil_residue", "debris_or_spill"],
    "gas_cylinder_label_wear": ["label_worn", "label_wear", "label_missing", "label_illegible", "label_damaged"],
    "open_liquid_container": ["uncovered", "improper_storage", "exposed_liquid", "unsealed"],
}

RESULT_KEYS = {
    "schema",
    "risk_type",
    "routed_risk_type",
    "decision",
    "counts_as_risk",
    "observation_only",
    "reasons",
    "evidence_used",
    "missing_fields",
    "policy_hash",
    "policy_version",
    "policy_revision",
    "excluded_category",
    "audit",
    "shadow_only",
    "extended_only",
    "separate_from_core7",
    "in_core7_metrics",
    "auto_confirm_allowed",
    "confirmed",
    "confirmed_findings",
}


def ev(risk_type: str | None = None, *, policy=POLICY, context=None, **fields):
    candidate = {} if risk_type is None else {"risk_type": risk_type}
    candidate.update(fields)
    return evaluate_candidate(policy, candidate, context)


def base_fields(template: dict):
    out = {"risk_type": template["risk_type"]} if "risk_type" in template else {}
    return out


# --------------------------------------------------------------------------- #
# 1. Config / user decision / separation invariants
# --------------------------------------------------------------------------- #
def test_config_schema_user_decision_and_separation():
    assert POLICY["schema"] == "extended-hazard-policy-v1"
    assert POLICY["version"] == "r761"
    assert POLICY["status"] == "user_confirmed_policy_not_acceptance"
    assert POLICY["all_user_tunable"] is True
    assert POLICY["wired_into_default_pipeline"] is False
    assert POLICY["separate_from_core7"] is True
    assert POLICY["core7_policy_included"] is False
    assert POLICY["core7_policy_ref"] == "config/risk_policy_r746.json"
    assert validate_policy(POLICY) is True
    decision = POLICY["user_decision"]
    assert decision["ref"] == "reports/fusion/user_decisions_r761.md"
    assert (ROOT / decision["ref"]).exists()
    assert (ROOT / POLICY["source_report"]).exists()
    assert decision["raw_messages"] == ["1.可以新增，不算risk吧", "2.扩吧，杂物除外"]
    assert "pure_obstruction" in POLICY["observation_only_categories"]
    assert "clutter_or_housekeeping" in POLICY["excluded_categories"]
    assert set(POLICY["rules"].keys()) == set(RISK_TYPES)
    assert len(RISK_TYPES) == 7


def test_config_exact_category_membership():
    assert RISK_TYPES == (
        "power_strip_or_plug",
        "cable_management",
        "chemical_container_storage",
        "oil_container_storage",
        "dirty_floor",
        "gas_cylinder_label_wear",
        "open_liquid_container",
    )
    assert EXCLUDED_CATEGORIES == ("clutter_or_housekeeping",)
    assert OBSERVATION_ONLY_CATEGORIES == ("pure_obstruction",)
    for rt in RISK_TYPES:
        rule = POLICY["rules"][rt]
        assert rule["risk"] is True
        assert rule["enabled"] is True
        assert rule["user_editable"] is True
        assert rule["category_source"] == "user_confirmed_2026-12-20_r761"
        assert rule["params"]["candidate_fields"], f"{rt} needs candidate_fields docs"
    for cat in ("pure_obstruction", "clutter_or_housekeeping"):
        assert cat not in POLICY["rules"]
    assert POLICY["observation_only_categories"]["pure_obstruction"]["decision"] == OBSERVATION
    assert POLICY["observation_only_categories"]["pure_obstruction"]["user_editable"] is False
    assert POLICY["excluded_categories"]["clutter_or_housekeeping"]["decision"] == SUPPRESSED
    assert POLICY["excluded_categories"]["clutter_or_housekeeping"]["user_editable"] is False


def test_config_candidate_fields_documented_consistently():
    for rt in RISK_TYPES:
        params = POLICY["rules"][rt]["params"]
        docs = params["candidate_fields"]
        assert docs, f"{rt}: candidate_fields docs empty"
        bool_fields = set(params["presence_fields"]) | set(params["hazard_fields"]) | set(params["normal_fields"]) | set(params["gray_fields"])
        for field in bool_fields:
            assert field in docs, f"{rt}: decision field {field} is not documented"
            assert docs[field]["type"] == "bool"
            assert docs[field]["description"].strip()
        for field, spec in params["state_fields"].items():
            assert field in docs, f"{rt}: state field {field} is not documented"
            assert docs[field]["type"] == "enum"
            used = set(spec["hazard_states"]) | set(spec["normal_states"]) | set(spec.get("gray_states", []))
            assert used <= set(docs[field]["values"]), f"{rt}: state {field} uses undocumented values"
        for field, doc in docs.items():
            assert doc["description"].strip(), f"{rt}.{field} missing description"
            assert doc["type"] in {"bool", "enum", "string"}
        for key in ("presence_fields", "hazard_fields", "normal_fields", "gray_fields", "state_fields", "candidate_fields"):
            assert key in POLICY["rules"][rt]["param_sources"]


def test_core7_config_disjoint_and_not_embedded():
    core7_path = ROOT / POLICY["core7_policy_ref"]
    assert core7_path.exists()
    core7 = json.loads(core7_path.read_text(encoding="utf-8"))
    assert core7["schema"] == "risk-policy-profile-v1"
    assert core7["version"] == "r746"
    core_rules = set(core7["rules"].keys())
    assert core_rules == {
        "ppe_missing",
        "reagent_management",
        "flammable_near_heat",
        "food_or_drink",
        "spill_or_obstruction",
        "packaging_damage",
        "container_bulging",
    }
    assert core_rules.isdisjoint(set(POLICY["rules"].keys()))
    assert "pure_obstruction" not in core_rules
    assert "clutter_or_housekeeping" not in core_rules
    assert core_rules.isdisjoint({k for k in POLICY["excluded_categories"]})
    assert core_rules.isdisjoint({k for k in POLICY["observation_only_categories"]})
    # the extended module never imports/references the core7 gate/profile modules
    source = (ROOT / "src" / "extended_hazard_policy.py").read_text(encoding="utf-8")
    assert "risk_policy_r746.json" not in source.split('"""', 2)[2]  # only mentioned in docstring
    assert "risk_policy_gate" not in source


def test_load_policy_validates_and_rejects_tampered_structure():
    assert load_policy() == POLICY
    with pytest.raises(PolicyValidationError):
        validate_policy([])
    bad = copy.deepcopy(POLICY)
    bad["schema"] = "bogus"
    with pytest.raises(PolicyValidationError):
        validate_policy(bad)
    bad = copy.deepcopy(POLICY)
    del bad["excluded_categories"]["clutter_or_housekeeping"]
    with pytest.raises(PolicyValidationError):
        validate_policy(bad)
    bad = copy.deepcopy(POLICY)
    bad["observation_only_categories"]["pure_obstruction"]["reason"] = "anything"
    with pytest.raises(PolicyValidationError):
        validate_policy(bad)
    bad = copy.deepcopy(POLICY)
    bad["rules"]["dirty_floor"]["risk"] = False
    with pytest.raises(PolicyValidationError):
        validate_policy(bad)
    bad = copy.deepcopy(POLICY)
    bad["rules"]["dirty_floor"]["params"]["hazard_fields"] = ["normal_fields_typo"] * 0
    with pytest.raises(PolicyValidationError):
        validate_policy(bad)
    bad = copy.deepcopy(POLICY)
    bad["separate_from_core7"] = False
    with pytest.raises(PolicyValidationError):
        validate_policy(bad)


# --------------------------------------------------------------------------- #
# 2. Per-class positive / clear-normal / missing evidence
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rt", RISK_TYPES)
def test_each_extended_class_positive_is_risk(rt):
    fields = POSITIVE[rt]
    r = ev(rt, **fields)
    assert r["decision"] == RISK
    assert r["counts_as_risk"] is True
    assert r["observation_only"] is False
    assert r["excluded_category"] is False
    assert any(reason.startswith("hazard_evidence_observed:") for reason in r["reasons"])
    assert r["evidence_used"] == fields
    assert r["policy_hash"] == POLICY_HASH
    assert r["policy_version"] == "r761"
    assert r["confirmed"] is False
    assert r["confirmed_findings"] == 0
    assert r["in_core7_metrics"] is False


@pytest.mark.parametrize("rt", RISK_TYPES)
def test_each_extended_class_clear_normal_is_suppressed(rt):
    fields = NORMAL[rt]
    r = ev(rt, **fields)
    assert r["decision"] == SUPPRESSED
    assert r["counts_as_risk"] is False
    assert r["observation_only"] is False
    assert any(reason.startswith("clear_normal_evidence:") for reason in r["reasons"])
    assert r["confirmed_findings"] == 0


@pytest.mark.parametrize("rt", RISK_TYPES)
def test_each_extended_class_missing_evidence_goes_human(rt):
    r = ev(rt, **{PRESENCE[rt]: True})
    assert r["decision"] == HUMAN
    assert r["counts_as_risk"] is False
    assert r["observation_only"] is False
    assert r["reasons"][0] == "missing_or_ambiguous_evidence_fail_closed"
    assert any(x.startswith("missing_fields:") for x in r["reasons"])
    assert r["missing_fields"]
    assert r["confirmed_findings"] == 0


@pytest.mark.parametrize("rt", RISK_TYPES)
def test_each_extended_class_all_hazard_fields_explicit_false_is_suppressed(rt):
    params = POLICY["rules"][rt]["params"]
    fields = {PRESENCE[rt]: True}
    fields.update({f: False for f in params["hazard_fields"]})
    r = ev(rt, **fields)
    assert r["decision"] == SUPPRESSED
    assert r["counts_as_risk"] is False
    assert r["reasons"][0].startswith("explicit_no_hazard_observed:")


@pytest.mark.parametrize("rt", RISK_TYPES)
def test_each_extended_class_object_absent_is_suppressed(rt):
    r = ev(rt, **{PRESENCE[rt]: False})
    assert r["decision"] == SUPPRESSED
    assert r["counts_as_risk"] is False
    assert r["reasons"] == ["target_object_not_visible"]


@pytest.mark.parametrize("rt", RISK_TYPES)
def test_each_extra_hazard_variant_triggers_risk(rt):
    for field in EXTRA_HAZARD_VARIANTS[rt]:
        fields = {PRESENCE[rt]: True, field: True}
        r = ev(rt, **fields)
        assert r["decision"] == RISK, f"{rt}.{field} should be risk"
        assert r["counts_as_risk"] is True
        assert any(field in reason for reason in r["reasons"])
        assert r["confirmed_findings"] == 0


# --------------------------------------------------------------------------- #
# 3. Class-specific behavior (gray/conflict/state enum)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("field", ["slight_dust", "old_stain", "partially_occluded", "condition_unclear"])
def test_dirty_floor_gray_fields_go_human(field):
    r = ev("dirty_floor", floor_visible=True, **{field: True})
    assert r["decision"] == HUMAN
    assert r["counts_as_risk"] is False
    assert any(reason.startswith("gray_or_unclear_evidence_requires_human_review:") for reason in r["reasons"])


@pytest.mark.parametrize(
    "state,expected",
    [
        ("worn", RISK),
        ("missing", RISK),
        ("illegible", RISK),
        ("damaged", RISK),
        ("intact", SUPPRESSED),
        ("readable", SUPPRESSED),
        ("legible", SUPPRESSED),
        ("partially_visible", HUMAN),
        ("unclear", HUMAN),
        ("unknown", HUMAN),
        ("some_future_value", HUMAN),
    ],
)
def test_gas_cylinder_label_state_enum(state, expected):
    r = ev("gas_cylinder_label_wear", visible_gas_cylinder=True, label_state=state)
    assert r["decision"] == expected
    assert r["counts_as_risk"] is (expected == RISK)
    assert r["observation_only"] is False
    if expected == HUMAN:
        assert "label_state=" + state in " ".join(r["reasons"])
    assert r["confirmed_findings"] == 0


@pytest.mark.parametrize("field", ["label_worn", "label_wear", "label_missing", "label_illegible", "label_damaged"])
def test_gas_cylinder_label_boolean_hazards(field):
    r = ev("gas_cylinder_label_wear", visible_gas_cylinder=True, **{field: True})
    assert r["decision"] == RISK
    assert field in " ".join(r["reasons"])
    assert r["counts_as_risk"] is True


def test_gas_cylinder_label_partial_and_normal_booleans():
    assert ev("gas_cylinder_label_wear", visible_gas_cylinder=True, label_partially_visible=True)["decision"] == HUMAN
    assert ev("gas_cylinder_label_wear", visible_gas_cylinder=True, label_readable=True)["decision"] == SUPPRESSED
    assert ev("gas_cylinder_label_wear", visible_gas_cylinder=True, label_intact=True)["decision"] == SUPPRESSED


@pytest.mark.parametrize("field", ["properly_stored", "sealed", "covered", "closed"])
def test_open_liquid_container_normal_variants(field):
    r = ev("open_liquid_container", visible_liquid_container=True, **{field: True})
    assert r["decision"] == SUPPRESSED
    assert r["counts_as_risk"] is False
    assert any(field in reason for reason in r["reasons"])


def test_conflicting_evidence_goes_human_conservatively():
    r = ev("power_strip_or_plug", visible_power_strip=True, unsafe_condition=True, properly_used=True)
    assert r["decision"] == HUMAN
    assert r["counts_as_risk"] is False
    assert r["reasons"] == ["conflicting_hazard_and_normal_evidence"]

    r = ev("cable_management", visible_cable=True, trip_hazard=True, condition_unclear=True)
    assert r["decision"] == HUMAN
    assert r["reasons"] == ["hazard_evidence_with_unclear_or_gray_evidence"]

    r = ev("dirty_floor", floor_visible=False, obvious_dirt=True)
    assert r["decision"] == HUMAN
    assert r["reasons"] == ["conflicting_presence_and_condition_evidence"]

    r = ev("gas_cylinder_label_wear", visible_gas_cylinder=True, label_state="intact", label_worn=True)
    assert r["decision"] == HUMAN
    assert r["reasons"] == ["conflicting_hazard_and_normal_evidence"]
    assert r["counts_as_risk"] is False


# --------------------------------------------------------------------------- #
# 4. pure_obstruction non-risk observation + clutter exclusion
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"pure_obstruction": True},
        {"pure_obstruction": True, "blocks_aisle_or_exit": True, "obstacle_description": "纸箱挡住通道"},
        {"unsafe_condition": True, "obvious_dirt": True, "leaking": True, "improper_storage": True},
        {"pure_obstruction": "not-a-bool"},
    ],
)
def test_pure_obstruction_is_always_non_risk_observation(fields):
    r = ev("pure_obstruction", **fields)
    assert r["decision"] in (SUPPRESSED, OBSERVATION)
    assert r["decision"] == OBSERVATION
    assert r["counts_as_risk"] is False
    assert r["observation_only"] is True
    assert r["reasons"] == [PURE_OBSTRUCTION_REASON]
    assert r["excluded_category"] is False
    assert r["in_core7_metrics"] is False
    assert r["confirmed"] is False
    assert r["confirmed_findings"] == 0
    assert r["auto_confirm_allowed"] is False
    assert r["evidence_used"] == fields
    assert r["policy_hash"] == POLICY_HASH


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"clutter_or_housekeeping": True},
        {"obvious_dirt": True, "liquid_puddle": True, "unsafe_condition": True},
        {"clutter": True, "improper_storage": True, "note": "台面杂乱"},
    ],
)
def test_clutter_or_housekeeping_is_always_excluded_non_risk(fields):
    r = ev("clutter_or_housekeeping", **fields)
    assert r["decision"] == SUPPRESSED
    assert r["counts_as_risk"] is False
    assert r["observation_only"] is False
    assert r["reasons"] == [EXCLUDED_CLUTTER_REASON]
    assert r["excluded_category"] is True
    assert r["in_core7_metrics"] is False
    assert r["confirmed"] is False
    assert r["confirmed_findings"] == 0
    assert r["auto_confirm_allowed"] is False
    assert r["policy_hash"] == POLICY_HASH


@pytest.mark.parametrize(
    "rt",
    ["spill_or_obstruction", "ppe_missing", "reagent_management", "other", "clutter", "", None, 123],
)
def test_unknown_or_core7_type_fails_closed_to_human(rt):
    candidate = {} if rt is None else {"risk_type": rt}
    r = evaluate_candidate(POLICY, candidate)
    assert r["decision"] == HUMAN
    assert r["counts_as_risk"] is False
    assert r["observation_only"] is False
    assert r["reasons"] == ["unknown_or_missing_risk_type_fail_closed"]
    expected_rt = "unknown" if rt in (None, "") else str(rt)
    assert r["evidence_used"] == {"risk_type": expected_rt}
    assert r["confirmed_findings"] == 0


# --------------------------------------------------------------------------- #
# 5. Context / malformed evidence / fail closed
# --------------------------------------------------------------------------- #
def test_context_merge_and_candidate_precedence():
    candidate = {"risk_type": "cable_management"}
    context = {"visible_cable": True, "trip_hazard": True, "risk_type": "dirty_floor"}
    r = evaluate_candidate(POLICY, candidate, context)
    assert r["decision"] == RISK
    assert r["evidence_used"] == {"visible_cable": True, "trip_hazard": True}
    assert r["reasons"] == ["hazard_evidence_observed:trip_hazard"]

    # explicit candidate evidence wins over context. EV-01: only ALL hazard fields
    # observed false may suppress; a single false leaves the rest unobserved -> human.
    r = evaluate_candidate(POLICY, {"risk_type": "cable_management", "trip_hazard": False}, context)
    assert r["decision"] == HUMAN
    assert r["evidence_used"]["trip_hazard"] is False
    assert "missing_or_ambiguous_evidence_fail_closed" in r["reasons"]
    all_false = {f: False for f in POLICY["rules"]["cable_management"]["params"]["hazard_fields"]}
    r = evaluate_candidate(POLICY, {"risk_type": "cable_management", **all_false}, context)
    assert r["decision"] == SUPPRESSED
    assert r["reasons"] == ["explicit_no_hazard_observed:trip_hazard,damaged,unsafe_routing,crosses_walkway"]
    assert candidate == {"risk_type": "cable_management"}
    assert context == {"visible_cable": True, "trip_hazard": True, "risk_type": "dirty_floor"}


@pytest.mark.parametrize(
    "candidate",
    [
        {"risk_type": "power_strip_or_plug", "visible_power_strip": "yes", "unsafe_condition": True},
        {"risk_type": "dirty_floor", "obvious_dirt": 1},
        {"risk_type": "dirty_floor", "obvious_dirt": True, "clean": "false"},
        {"risk_type": "gas_cylinder_label_wear", "label_state": 123},
        {"risk_type": "open_liquid_container", "visible_liquid_container": ["yes"], "open_container": True},
    ],
)
def test_malformed_field_types_fail_closed_to_human(candidate):
    r = evaluate_candidate(POLICY, candidate)
    assert r["decision"] == HUMAN
    assert r["counts_as_risk"] is False
    assert r["observation_only"] is False
    assert r["reasons"][0] == "malformed_evidence_field_type_fail_closed"
    assert r["confirmed_findings"] == 0


def test_invalid_policy_and_non_mapping_inputs_fail_closed():
    for bad_policy in ({"schema": "bogus"}, [], None, "policy"):
        r = evaluate_candidate(bad_policy, {"risk_type": "dirty_floor", "obvious_dirt": True})
        assert r["decision"] == HUMAN
        assert r["counts_as_risk"] is False
        assert r["observation_only"] is False
        assert r["reasons"] == ["gate_exception_fail_closed"]
        assert "error" in r
        assert r["confirmed"] is False
        assert r["confirmed_findings"] == 0
        assert r["policy_hash"] in {"invalid_policy", POLICY_HASH}

    bad = copy.deepcopy(POLICY)
    bad["rules"]["cable_management"]["params"]["hazard_fields"] = ["trip_hazard", "trip_hazard"]
    r = evaluate_candidate(bad, {"risk_type": "cable_management", "trip_hazard": True})
    assert r["decision"] == HUMAN
    assert r["reasons"] == ["gate_exception_fail_closed"]
    assert r["confirmed_findings"] == 0

    for bad_candidate in ("not-a-mapping", None, ["risk_type"]):
        r = evaluate_candidate(POLICY, bad_candidate)
        assert r["decision"] == HUMAN
        assert r["counts_as_risk"] is False
        assert r["reasons"] == ["gate_exception_fail_closed"]
        assert r["confirmed_findings"] == 0

    r = evaluate_candidate(POLICY, {"risk_type": "dirty_floor", "obvious_dirt": True}, context="bad-context")
    assert r["decision"] == HUMAN
    assert r["reasons"] == ["gate_exception_fail_closed"]


# --------------------------------------------------------------------------- #
# 6. Policy tunability / override (immutable)
# --------------------------------------------------------------------------- #
def test_policy_tunable_reclassify_gray_field_to_hazard():
    before = ev("dirty_floor", floor_visible=True, slight_dust=True)
    assert before["decision"] == HUMAN
    tuned = set_param(POLICY, "dirty_floor", "gray_fields", ["old_stain", "partially_occluded", "condition_unclear"])
    tuned = set_param(
        tuned,
        "dirty_floor",
        "hazard_fields",
        ["obvious_dirt", "liquid_puddle", "grease_or_oil_residue", "debris_or_spill", "slight_dust"],
    )
    after = ev("dirty_floor", policy=tuned, floor_visible=True, slight_dust=True)
    assert after["decision"] == RISK
    assert after["counts_as_risk"] is True
    assert "slight_dust" in " ".join(after["reasons"])
    assert after["policy_revision"] == 2
    assert after["policy_hash"] != POLICY_HASH
    # original policy unchanged; original behaviour unchanged
    assert ev("dirty_floor", floor_visible=True, slight_dust=True)["decision"] == HUMAN
    assert POLICY["rules"]["dirty_floor"]["revision"] == 0
    assert POLICY["revision"] == 0
    assert POLICY["user_modified"] is False
    assert "slight_dust" in POLICY["rules"]["dirty_floor"]["params"]["gray_fields"]
    assert effective_policy_hash(POLICY) == POLICY_HASH
    assert tuned["rules"]["dirty_floor"]["user_modified"] is True
    assert tuned["user_modified"] is True


def test_policy_tunable_shrink_normal_fields_changes_suppressed_to_human():
    before = ev("open_liquid_container", visible_liquid_container=True, covered=True)
    assert before["decision"] == SUPPRESSED
    tuned = set_param(POLICY, "open_liquid_container", "normal_fields", ["properly_stored", "sealed", "closed"])
    after = ev("open_liquid_container", policy=tuned, visible_liquid_container=True, covered=True)
    assert after["decision"] == HUMAN
    assert after["reasons"][0] == "missing_or_ambiguous_evidence_fail_closed"
    assert "covered" not in tuned["rules"]["open_liquid_container"]["params"]["normal_fields"]
    assert "covered" in POLICY["rules"]["open_liquid_container"]["params"]["normal_fields"]
    assert effective_policy_hash(tuned) != POLICY_HASH


def test_policy_tunable_state_enum_override():
    state = copy.deepcopy(POLICY["rules"]["gas_cylinder_label_wear"]["params"]["state_fields"])
    state["label_state"]["hazard_states"].remove("worn")
    state["label_state"]["normal_states"].append("worn")
    tuned = set_param(POLICY, "gas_cylinder_label_wear", "state_fields", state)
    assert ev("gas_cylinder_label_wear", label_state="worn")["decision"] == RISK
    r = ev("gas_cylinder_label_wear", policy=tuned, label_state="worn")
    assert r["decision"] == SUPPRESSED
    assert r["reasons"] == ["clear_normal_evidence:label_state=worn"]
    assert effective_policy_hash(tuned) != POLICY_HASH
    assert "worn" in POLICY["rules"]["gas_cylinder_label_wear"]["params"]["state_fields"]["label_state"]["hazard_states"]


def test_update_rule_and_set_rule_enabled_are_immutable():
    snapshot = copy.deepcopy(POLICY)
    tuned = update_rule(POLICY, "power_strip_or_plug", {"gray_fields": []}, now="2026-12-20T03:30:00+08:00")
    assert tuned["rules"]["power_strip_or_plug"]["params"]["gray_fields"] == []
    assert POLICY == snapshot
    assert tuned is not POLICY
    assert tuned["rules"]["power_strip_or_plug"]["user_modified"] is True
    assert tuned["rules"]["power_strip_or_plug"]["revision"] == 1
    assert tuned["revision"] == 1
    assert tuned["updated_by"] == "user-wechat"
    assert tuned["updated_at"] == "2026-12-20T03:30:00+08:00"
    assert tuned["user_modified"] is True

    # disabling a rule turns hazard evidence into suppressed/non-risk; re-enable restores risk
    disabled = set_rule_enabled(POLICY, "cable_management", False, now="2026-12-20T03:31:00+08:00")
    r = ev("cable_management", policy=disabled, visible_cable=True, trip_hazard=True)
    assert r["decision"] == SUPPRESSED
    assert r["counts_as_risk"] is False
    assert r["observation_only"] is False
    assert r["reasons"] == ["rule_disabled_by_policy"]
    assert r["policy_revision"] == 1
    assert disabled["rules"]["cable_management"]["enabled"] is False
    assert disabled["rules"]["cable_management"]["risk"] is True
    assert POLICY["rules"]["cable_management"]["enabled"] is True
    assert ev("cable_management", visible_cable=True, trip_hazard=True)["decision"] == RISK
    reenabled = set_rule_enabled(disabled, "cable_management", True, now="2026-12-20T03:32:00+08:00")
    assert reenabled["rules"]["cable_management"]["enabled"] is True
    assert reenabled["rules"]["cable_management"]["revision"] == 2
    assert reenabled["revision"] == 2
    assert ev("cable_management", policy=reenabled, visible_cable=True, trip_hazard=True)["decision"] == RISK
    assert POLICY == snapshot


def test_override_rejects_unknown_params_and_invalid_values_without_mutation():
    snapshot = copy.deepcopy(POLICY)
    with pytest.raises(PolicyValidationError):
        set_param(POLICY, "dirty_floor", "nonexistent_param", True)
    with pytest.raises(PolicyValidationError):
        set_param(POLICY, "unknown_risk", "gray_fields", [])
    with pytest.raises(PolicyValidationError):
        set_param(POLICY, "dirty_floor", "hazard_fields", "obvious_dirt")
    with pytest.raises(PolicyValidationError):
        set_param(POLICY, "dirty_floor", "hazard_fields", [])
    with pytest.raises(PolicyValidationError):
        set_param(POLICY, "dirty_floor", "hazard_fields", ["obvious_dirt", "obvious_dirt"])
    with pytest.raises(PolicyValidationError):
        set_param(POLICY, "dirty_floor", "hazard_fields", ["clean"])  # overlap with normal_fields
    with pytest.raises(PolicyValidationError):
        set_param(POLICY, "dirty_floor", "candidate_fields", {"obvious_dirt": {"type": "bogus", "description": "x"}})
    with pytest.raises(PolicyValidationError):
        update_rule(POLICY, "dirty_floor")
    with pytest.raises(PolicyValidationError):
        set_rule_enabled(POLICY, "dirty_floor", "no")
    with pytest.raises(PolicyValidationError):
        set_rule_enabled(POLICY, "not_a_type", False)
    with pytest.raises(PolicyValidationError):
        get_rule(POLICY, "pure_obstruction")
    with pytest.raises(PolicyValidationError):
        get_rule(POLICY, "not_a_type")
    assert POLICY == snapshot
    assert effective_policy_hash(POLICY) == POLICY_HASH


def test_get_rule_returns_deep_copy():
    rule = get_rule(POLICY, "dirty_floor")
    rule["params"]["hazard_fields"].append("mutated")
    rule["enabled"] = False
    assert "mutated" not in POLICY["rules"]["dirty_floor"]["params"]["hazard_fields"]
    assert POLICY["rules"]["dirty_floor"]["enabled"] is True
    assert effective_policy_hash(POLICY) == POLICY_HASH


# --------------------------------------------------------------------------- #
# 7. Hash semantics, non-mutation, confirmed=0, summary
# --------------------------------------------------------------------------- #
def test_effective_policy_hash_deterministic_and_effective_only():
    assert re.fullmatch(r"[0-9a-f]{64}", POLICY_HASH)
    assert effective_policy_hash(copy.deepcopy(POLICY)) == POLICY_HASH
    meta = copy.deepcopy(POLICY)
    meta["updated_at"] = "2099-01-01T00:00:00Z"
    meta["updated_by"] = "someone-else"
    meta["revision"] = 77
    meta["user_modified"] = True
    meta["notes"].append("audit note only")
    meta["rules"]["dirty_floor"]["revision"] = 5
    meta["rules"]["dirty_floor"]["summary"] = "重新措辞的摘要，不属于有效判定参数"
    meta["rules"]["dirty_floor"]["params"]["candidate_fields"]["obvious_dirt"]["description"] = "改过的字段说明"
    assert effective_policy_hash(meta) == POLICY_HASH

    tuned = set_param(POLICY, "dirty_floor", "normal_fields", ["clean"])
    assert effective_policy_hash(tuned) != POLICY_HASH
    disabled = set_rule_enabled(POLICY, "oil_container_storage", False)
    assert effective_policy_hash(disabled) != POLICY_HASH
    assert effective_policy_hash(tuned) != effective_policy_hash(disabled)


def test_evaluate_never_mutates_policy_candidate_or_context():
    policy_snapshot = copy.deepcopy(POLICY)
    context = {"visible_power_strip": True, "unsafe_condition": True, "extra_list": [1, 2]}
    context_snapshot = copy.deepcopy(context)
    candidates = [
        {"risk_type": "power_strip_or_plug", "visible_power_strip": True},
        {"risk_type": "pure_obstruction", "pure_obstruction": True},
        {"risk_type": "clutter_or_housekeeping"},
        {"risk_type": "unknown_type"},
        {"risk_type": "power_strip_or_plug", "visible_power_strip": True, "unsafe_condition": True},
    ]
    candidates_snapshot = copy.deepcopy(candidates)
    for c in candidates:
        before = copy.deepcopy(c)
        evaluate_candidate(POLICY, c, context)
        assert c == before
    batch = evaluate_candidates(POLICY, candidates, context)
    assert len(batch["results"]) == len(candidates)
    assert candidates == candidates_snapshot
    assert context == context_snapshot
    assert POLICY == policy_snapshot
    assert effective_policy_hash(POLICY) == POLICY_HASH


def test_never_confirmed_and_result_invariants_everywhere():
    candidates = []
    for rt in RISK_TYPES:
        candidates.append({"risk_type": rt, **POSITIVE[rt]})
        candidates.append({"risk_type": rt, **NORMAL[rt]})
        candidates.append({"risk_type": rt, **{PRESENCE[rt]: True}})
    candidates += [
        {"risk_type": "pure_obstruction"},
        {"risk_type": "clutter_or_housekeeping"},
        {"risk_type": "unknown"},
        {},
        {"risk_type": "power_strip_or_plug", "visible_power_strip": "bad"},
    ]
    batch = evaluate_candidates(POLICY, candidates)
    for r in batch["results"]:
        assert RESULT_KEYS <= set(r.keys())
        assert r["schema"] == "extended-hazard-gate-v1"
        assert r["decision"] in DECISIONS
        assert r["counts_as_risk"] is (r["decision"] == RISK)
        assert r["observation_only"] is (r["decision"] == OBSERVATION)
        assert r["confirmed"] is False
        assert r["confirmed_findings"] == 0
        assert r["shadow_only"] is True
        assert r["extended_only"] is True
        assert r["separate_from_core7"] is True
        assert r["in_core7_metrics"] is False
        assert r["auto_confirm_allowed"] is False
        assert r["policy_hash"] == POLICY_HASH
        assert r["policy_version"] == "r761"
        assert isinstance(r["reasons"], list) and r["reasons"]
        assert isinstance(r["evidence_used"], dict)
        assert isinstance(r["missing_fields"], list)
        assert r["confirmed_findings"] == 0
    assert batch["confirmed_findings"] == 0
    assert batch["confirmed"] is False
    assert batch["auto_confirm_allowed"] is False
    assert batch["shadow_only"] is True
    assert batch["extended_only"] is True
    assert batch["separate_from_core7"] is True
    assert batch["in_core7_metrics"] is False
    assert batch["policy_hash"] == POLICY_HASH
    assert batch["n_candidates"] == len(candidates)


def test_batch_summary_counts_and_empty_batch():
    candidates = [
        {"risk_type": "power_strip_or_plug", **POSITIVE["power_strip_or_plug"]},
        {"risk_type": "cable_management", **NORMAL["cable_management"]},
        {"risk_type": "chemical_container_storage", "visible_chemical_container": True},
        {"risk_type": "oil_container_storage", **POSITIVE["oil_container_storage"]},
        {"risk_type": "dirty_floor", "floor_visible": True, "old_stain": True},
        {"risk_type": "gas_cylinder_label_wear", **POSITIVE["gas_cylinder_label_wear"]},
        {"risk_type": "open_liquid_container", **NORMAL["open_liquid_container"]},
        {"risk_type": "pure_obstruction", "pure_obstruction": True},
        {"risk_type": "clutter_or_housekeeping", "obvious_dirt": True},
        {"risk_type": "unknown_type"},
        {"risk_type": "clutter_or_housekeeping"},
        {"risk_type": "power_strip_or_plug", "visible_power_strip": True, "overloaded": True},
    ]
    batch = evaluate_candidates(POLICY, candidates)
    s = batch["summary"]
    assert batch["n_candidates"] == 12
    assert s["n_candidates"] == 12
    assert s["risk_candidate"] == 4
    assert s["human_review"] == 3
    assert s["suppressed"] == 4
    assert s["observation"] == 1
    assert s["counts_as_risk"] == 4
    assert s["observation_only"] == 1
    assert s["excluded_category"] == 2
    assert s["auto_confirm_allowed"] is False
    assert [r["decision"] for r in batch["results"]] == [
        RISK, SUPPRESSED, HUMAN, RISK, HUMAN, RISK, SUPPRESSED, OBSERVATION, SUPPRESSED, HUMAN, SUPPRESSED, RISK,
    ]

    empty = evaluate_candidates(POLICY, [])
    assert empty["n_candidates"] == 0
    assert empty["results"] == []
    assert empty["summary"]["n_candidates"] == 0
    for key in ("risk_candidate", "human_review", "suppressed", "observation", "counts_as_risk", "observation_only", "excluded_category"):
        assert empty["summary"][key] == 0
    assert empty["summary"]["auto_confirm_allowed"] is False
    assert empty["confirmed_findings"] == 0


def test_batch_pure_and_clutter_never_increment_risk_or_confirmed():
    candidates = [
        {"risk_type": "pure_obstruction", "unsafe_condition": True, "leaking": True},
        {"risk_type": "clutter_or_housekeeping", "obvious_dirt": True},
        {"risk_type": "pure_obstruction", "blocks_aisle_or_exit": True},
    ]
    batch = evaluate_candidates(POLICY, candidates)
    s = batch["summary"]
    assert s["risk_candidate"] == 0
    assert s["counts_as_risk"] == 0
    assert s["observation_only"] == 2
    assert s["observation"] == 2
    assert s["suppressed"] == 1
    assert s["human_review"] == 0
    assert s["excluded_category"] == 1
    assert batch["confirmed_findings"] == 0
    assert all(r["counts_as_risk"] is False for r in batch["results"])
    assert all(r["confirmed_findings"] == 0 for r in batch["results"])


def test_save_policy_roundtrip(tmp_path):
    target = tmp_path / "policy_copy.json"
    save_policy(POLICY, target)
    clone = load_policy(target)
    assert clone == POLICY
    assert effective_policy_hash(clone) == POLICY_HASH
    tuned = set_param(POLICY, "dirty_floor", "normal_fields", ["clean"])
    save_policy(tuned, target)
    reloaded = load_policy(target)
    assert effective_policy_hash(reloaded) == effective_policy_hash(tuned)
    assert effective_policy_hash(reloaded) != POLICY_HASH

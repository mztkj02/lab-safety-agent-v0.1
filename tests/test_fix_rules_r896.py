"""Regression tests for FIX_RULES_r896: RULES-01/02 and POLICY-01/02.

These tests were written before the source fix; they fail on the audited
snapshot and must stay green afterwards.  Gate tests are pure functions and
never call models/network.
"""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from risk_policy_gate import evaluate_candidate  # noqa: E402
from risk_policy_profile import load_policy, set_param  # noqa: E402
from risk_rules import _heat_active, _is_heat, evaluate_risk  # noqa: E402

POLICY = load_policy()
RISK = "risk_candidate"
HUMAN = "human_review"
SUPPRESSED = "suppressed"


def _changed(risk_type, param, value):
    return set_param(POLICY, risk_type, param, value)


# ---------------------------------------------------------------------------
# RULES-01: multiple confirmed reagent candidates must select the *highest*
# severity (SEVERITY_RANK high=0).  Before the fix max() selected medium.
# ---------------------------------------------------------------------------
def test_rules01_multiple_confirmed_reagent_candidates_pick_high_severity():
    facts = {
        "scene_zone": "wet_lab",
        "items": [{
            "id": "acid", "kind": "reagent_container", "name": "盐酸",
            "hazard_class": "acid", "identity_source": "ocr_label",
            "confidence": 0.95, "location": "通风橱", "open": True,
            "near_people": True, "on_floor": True, "in_aisle": True,
            "placement": "aisle", "blocks_path": True, "blocks_exit": True,
        }],
        "reagent_checks": [{
            "item_id": "acid", "check_type": "label", "source": "label_precheck",
            "label_status": "missing", "label_check_complete": True,
            "label_region_visible": True, "ghs_visible": False,
            "label_text": "", "confidence": 0.95,
        }],
    }
    finding = [f for f in evaluate_risk(facts) if f["risk_type"] == "reagent_management"]
    assert len(finding) == 1
    row = finding[0]
    # All three rules are confirmed; the most severe (OPEN, high) must be primary.
    assert row["status"] == "confirmed"
    assert row["severity"] == "high"
    assert row["rule_id"] == "RR-REAGENT-OPEN-001"
    assert set(row["matched_rule_ids"]) >= {
        "RR-REAGENT-LABEL-001", "RR-REAGENT-OPEN-001", "RR-REAGENT-PLACEMENT-001",
    }


# ---------------------------------------------------------------------------
# RULES-02: negated flame phrases must not be read as an active open flame.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("phrase", ["旁边无明火", "旁边没有明火", "周围无火焰", "没有火焰"])
def test_rules02_negated_flame_text_is_not_a_heat_source(phrase):
    facts = {
        "items": [
            {"id": "beaker", "kind": "beaker", "name": "烧杯", "confidence": 0.9,
             "evidence": phrase},
            {"id": "paper", "kind": "paper", "name": "纸巾", "confidence": 0.9,
             "material": "paper"},
        ],
        "relations": [{
            "left_id": "beaker", "right_id": "paper", "distance_cm": 10,
            "distance_verified": True, "same_surface": True,
            "protective_barrier": False, "confidence": 0.9,
        }],
    }
    rows = [f for f in evaluate_risk(facts) if f["rule_id"] == "RR-FLAMMABLE-HEAT-001"]
    assert not [f for f in rows if f["status"] == "confirmed"]
    assert _is_heat({"id": "beaker", "kind": "beaker", "name": "烧杯", "evidence": phrase}) is False
    assert _heat_active({"id": "beaker", "kind": "beaker", "name": "烧杯", "evidence": phrase}) is not True


def test_rules02_heat_source_with_negated_open_flame_is_not_auto_active():
    # A hot plate described as "无明火" is still a heat source by name/kind, but
    # that phrase alone must not prove it is working.
    row = {"id": "plate", "kind": "heat_source", "name": "电热板", "evidence": "无明火"}
    assert _is_heat(row) is True
    assert _heat_active(row) is None


def test_rules02_affirmative_flame_is_still_a_heat_source():
    row = {"id": "lamp", "kind": "other", "name": "酒精灯", "evidence": "正在燃烧，明火可见"}
    assert _is_heat(row) is True
    assert _heat_active(row) is True


# ---------------------------------------------------------------------------
# POLICY-02: allowed decision policy values must be honored as documented:
# risk->RISK, normal->SUPPRESSED, human_review->HUMAN.
# ---------------------------------------------------------------------------
DECISION_POLICY_CASES = [
    ("ppe_missing", "case_006",
     {"case_006": True, "hands_on_at_bench": True, "present_ppe": ["lab_coat"]}),
    ("reagent_management", "distant_or_cabinet_unclear_label_policy",
     {"label_visibility": "distant", "label_state": "missing"}),
    ("food_or_drink", "empty_or_packaging_only_policy", {"empty_packaging": True}),
    ("spill_or_obstruction", "old_stain_policy",
     {"visible_liquid_or_leak": True, "blocks_aisle_or_exit": True, "old_stain": True}),
    ("spill_or_obstruction", "bio_cabinet_brown_residue_policy",
     {"bio_cabinet_brown_residue": True}),
    ("container_bulging", "commons035_frame_policy",
     {"commons035_frame": True, "obvious_bulge": True}),
    ("container_bulging", "unclear_or_occluded_policy",
     {"occluded": True, "obvious_bulge": True}),
]


@pytest.mark.parametrize("risk_type,param,fields", DECISION_POLICY_CASES)
@pytest.mark.parametrize("value,expected", [("risk", RISK), ("human_review", HUMAN)])
def test_policy02_decision_policy_values_are_honored(risk_type, param, fields, value, expected):
    policy = _changed(risk_type, param, value)
    candidate = {"risk_type": risk_type, **fields}
    result = evaluate_candidate(policy, candidate)
    assert result["decision"] == expected, (param, value, result["reasons"])


@pytest.mark.parametrize("risk_type,param,fields", [
    case for case in DECISION_POLICY_CASES
    if case[1] in {
        "case_006", "distant_or_cabinet_unclear_label_policy", "empty_or_packaging_only_policy",
        "old_stain_policy", "bio_cabinet_brown_residue_policy",
        "commons035_frame_policy", "unclear_or_occluded_policy",
    }
])
def test_policy02_normal_value_suppresses(risk_type, param, fields):
    policy = _changed(risk_type, param, "normal")
    result = evaluate_candidate(policy, {"risk_type": risk_type, **fields})
    assert result["decision"] == SUPPRESSED, (param, result["reasons"])


def test_policy02_cabinet_bottle_boolean_false_is_human_not_silent_risk():
    policy = _changed(
        "reagent_management", "clearly_visible_unlabeled_bottle_in_cabinet", False
    )
    result = evaluate_candidate(policy, {
        "risk_type": "reagent_management", "in_cabinet": True,
        "label_visibility": "close", "label_state": "missing",
    })
    assert result["decision"] == HUMAN


# ---------------------------------------------------------------------------
# POLICY-01: every decision parameter must actually change the gate result.
# Before the fix 26 "user editable" params were validated but never read
# (25 unread + require_active_heat_source whose branch was unreachable).
# `configurable` is a schema-validated constant (must stay true), not a knob.
# ---------------------------------------------------------------------------
PARAM_EFFECT_CASES = [
    # (risk_type, param, value, candidate fields, default decision, changed decision)
    ("reagent_management", "clearly_visible_unlabeled_bottle_in_cabinet", False,
     {"in_cabinet": True, "label_visibility": "close", "label_state": "missing"},
     RISK, HUMAN),
    ("flammable_near_heat", "active_option", "A",
     {"heat_active": False, "residual_heat": True, "last_heat_off_age_s": 5,
      "distinct_flammable": True, "same_bench": True, "distance_cm": 10, "no_barrier": True},
     RISK, SUPPRESSED),
    ("flammable_near_heat", "require_active_heat_source", False,
     {"heat_active": False, "distinct_flammable": True, "same_bench": True,
      "distance_cm": 10, "no_barrier": True},
     SUPPRESSED, RISK),
    ("flammable_near_heat", "require_distinct_identifiable_flammable", False,
     {"heat_active": True, "distinct_flammable": False, "same_bench": True,
      "distance_cm": 10, "no_barrier": True},
     SUPPRESSED, RISK),
    ("flammable_near_heat", "require_same_bench", False,
     {"heat_active": True, "distinct_flammable": True, "same_bench": False,
      "distance_cm": 10, "no_barrier": True},
     SUPPRESSED, RISK),
    ("flammable_near_heat", "require_no_barrier", False,
     {"heat_active": True, "distinct_flammable": True, "same_bench": True,
      "distance_cm": 10, "no_barrier": False},
     SUPPRESSED, RISK),
    ("flammable_near_heat", "unknown_liquid_counts_as_flammable", True,
     {"heat_active": True, "distinct_flammable": False, "unknown_liquid": True,
      "same_bench": True, "distance_cm": 10, "no_barrier": True},
     SUPPRESSED, RISK),
    ("flammable_near_heat", "heat_source_only_counts", True,
     {"heat_active": True, "distinct_flammable": False, "same_bench": True,
      "distance_cm": 10, "no_barrier": True},
     SUPPRESSED, RISK),
    ("spill_or_obstruction", "visible_liquid_or_leak_counts", False,
     {"visible_liquid_or_leak": True, "blocks_aisle_or_exit": True},
     RISK, HUMAN),
    ("spill_or_obstruction", "blocks_aisle_or_exit_counts", False,
     {"visible_liquid_or_leak": True, "blocks_aisle_or_exit": True},
     RISK, HUMAN),
    ("spill_or_obstruction", "bio_cabinet_brown_residue_policy", "risk",
     {"bio_cabinet_brown_residue": True}, HUMAN, RISK),
    ("spill_or_obstruction", "reflection_shadow_texture_counts", True,
     {"reflection_shadow_texture": True, "blocks_aisle_or_exit": True},
     SUPPRESSED, RISK),
    ("spill_or_obstruction", "liquid_contained_in_tray_counts", True,
     {"liquid_contained_in_tray": True, "blocks_aisle_or_exit": True},
     SUPPRESSED, RISK),
    ("packaging_damage", "rupture_required", False,
     {"rupture": False, "barrier_breach": True}, SUPPRESSED, RISK),
    ("packaging_damage", "barrier_breach_or_content_exposed_required", False,
     {"rupture": True, "barrier_breach": False, "content_exposed": False},
     SUPPRESSED, RISK),
    ("packaging_damage", "crease_counts", True,
     {"rupture": False, "crease": True}, SUPPRESSED, RISK),
    ("packaging_damage", "stale_counts", True,
     {"rupture": False, "stale": True}, SUPPRESSED, RISK),
    ("packaging_damage", "label_damage_only_counts", True,
     {"rupture": False, "label_damage_only": True}, SUPPRESSED, RISK),
    ("packaging_damage", "exterior_box_only_counts", True,
     {"rupture": False, "exterior_box_only": True}, SUPPRESSED, RISK),
    ("container_bulging", "applies_to", "reagent_or_chemical_containers_only",
     {"obvious_bulge": True, "container_kind": "sealed_package"}, RISK, SUPPRESSED),
    ("container_bulging", "obvious_bulge_counts", False,
     {"obvious_bulge": True}, RISK, HUMAN),
    ("container_bulging", "severe_deformation_counts", False,
     {"severe_deformation": True}, RISK, HUMAN),
    ("container_bulging", "slight_dent_counts", True,
     {"slight_dent": True}, SUPPRESSED, RISK),
    ("container_bulging", "natural_wrinkle_counts", True,
     {"natural_wrinkle": True}, SUPPRESSED, RISK),
    ("container_bulging", "commons035_frame_policy", "risk",
     {"commons035_frame": True, "obvious_bulge": True}, HUMAN, RISK),
    ("container_bulging", "unclear_or_occluded_policy", "risk",
     {"occluded": True, "obvious_bulge": True}, HUMAN, RISK),
]


@pytest.mark.parametrize(
    "risk_type,param,value,fields,before,after",
    PARAM_EFFECT_CASES,
    ids=[f"{c[0]}.{c[1]}" for c in PARAM_EFFECT_CASES],
)
def test_policy01_each_decision_param_has_a_real_effect(
    risk_type, param, value, fields, before, after
):
    candidate = {"risk_type": risk_type, **fields}
    default_result = evaluate_candidate(POLICY, candidate)
    changed_result = evaluate_candidate(_changed(risk_type, param, value), candidate)
    assert default_result["decision"] == before, (param, default_result["reasons"])
    assert changed_result["decision"] == after, (param, changed_result["reasons"])
    assert changed_result["policy_hash"] != default_result["policy_hash"]


def test_policy01_every_profile_param_except_schema_constant_is_read_by_gate():
    source = (ROOT / "src" / "risk_policy_gate.py").read_text(encoding="utf-8")
    missing = []
    for rule in POLICY["rules"].values():
        for name in rule["params"]:
            if name == "configurable":  # validation-only constant, cannot be set false
                continue
            if f'"{name}"' not in source:
                missing.append(name)
    assert missing == []

"""Tests for labware label exemption policy r781 (user: unlabeled in-experiment glassware is normal)."""
import copy, json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from labware_label_policy import classify_labware, apply_labware_policy_to_claim, load_policy, POLICY_TAG  # noqa: E402


def test_config_user_quote_and_groups():
    p = load_policy()
    assert p["version"] == "r781" and p["confirmed_by_user"] is True
    assert "锥形瓶" in p["user_quote"] and "烧杯" in p["user_quote"] and "试管" in p["user_quote"]
    assert "beaker" in p["in_experiment_glassware"] and "test_tube" in p["in_experiment_glassware"]
    assert "reagent_bottle" in p["storage_reagent_containers"]
    assert "wash_bottle" in p["ambiguous_vessels"]


@pytest.mark.parametrize("vt", ["erlenmeyer_flask", "beaker", "test_tube", "vial", "round_bottom_flask", "graduated_cylinder"])
def test_in_experiment_glassware_unlabeled_is_exempt(vt):
    r = classify_labware(vt, in_experiment=True, label_state="missing", label_visibility="clearly_visible")
    assert r["decision"] == "exempt_no_risk" and r["risk_type"] is None
    assert r["reason"] == "unlabeled_in_experiment_glassware_is_normal"
    assert r["auto_positive_allowed"] is False


@pytest.mark.parametrize("vt", ["reagent_bottle", "amber_reagent_bottle", "stock_bottle", "storage_bottle", "reagent_cabinet_stock", "shelf_bottle"])
@pytest.mark.parametrize("ls", ["missing", "illegible"])
def test_storage_reagent_label_missing_or_illegible_is_risk(vt, ls):
    r = classify_labware(vt, label_state=ls, label_visibility="clearly_visible")
    assert r["decision"] == "reagent_label_risk" and r["risk_type"] == "reagent_management"


def test_storage_readable_or_unclear():
    assert classify_labware("reagent_bottle", label_state="readable", label_visibility="close")["decision"] == "no_label_issue"
    assert classify_labware("reagent_bottle", label_state="missing", label_visibility="distant")["decision"] == "human_review"
    assert classify_labware("reagent_bottle", label_state=None, label_visibility="clearly_visible")["decision"] == "human_review"


@pytest.mark.parametrize("vt", ["wash_bottle", "reagent_reservoir", "instrument_bottle", "fplc_bottle", "stoppered_bottle", "waste_bottle", "unknown", None, "spatula"])
def test_ambiguous_or_unknown_vessels_human_review(vt):
    r = classify_labware(vt, label_state="missing", label_visibility="clearly_visible")
    assert r["decision"] == "human_review" and r["risk_type"] is None
    assert r["policy"] == POLICY_TAG


def test_apply_claim_risk052_vial_exempt_to_no():
    rec = apply_labware_policy_to_claim("risk_052", ["reagent_management"], "vial", in_experiment=True, label_state="missing", label_visibility="clearly_visible", gold_status="partial")
    assert rec["action"] == "exempt_reagent_to_no" and rec["new_risk_types"] == [] and rec["new_status"] == "no"


def test_apply_claim_risk068_vial_exempt_to_no():
    rec = apply_labware_policy_to_claim("risk_068", ["reagent_management"], "vial", in_experiment=True, label_state="missing", label_visibility="clearly_visible", gold_status="yes")
    assert rec["new_status"] == "no" and rec["new_risk_types"] == []


def test_apply_claim_storage_still_risk_and_mixed_strip_only_reagent():
    keep = apply_labware_policy_to_claim("commons_311", ["reagent_management"], "amber_reagent_bottle", label_state="illegible", label_visibility="clearly_visible", gold_status="yes")
    assert keep["action"] == "keep_reagent_risk_under_storage_label_rule" and keep["new_risk_types"] == ["reagent_management"] and keep["new_status"] == "yes"
    mixed = apply_labware_policy_to_claim("x", ["reagent_management", "flammable_near_heat"], "beaker", in_experiment=True, label_state="missing", label_visibility="clearly_visible", gold_status="yes")
    assert mixed["action"] == "strip_reagent_only" and mixed["new_risk_types"] == ["flammable_near_heat"] and mixed["new_status"] == "yes"


def test_apply_claim_non_reagent_and_no_mutation():
    types = ["spill_or_obstruction"]; before = copy.deepcopy(types)
    rec = apply_labware_policy_to_claim("x", types, "beaker", label_state="missing", label_visibility="clearly_visible", gold_status="partial")
    assert rec["action"] == "not_reagent" and rec["new_risk_types"] == types and types == before
    rec2 = apply_labware_policy_to_claim("y", ["reagent_management"], "wash_bottle", label_state="missing", label_visibility="clearly_visible", gold_status="partial")
    assert rec2["action"] == "human_review" and rec2["new_risk_types"] == ["reagent_management"]

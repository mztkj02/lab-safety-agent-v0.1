"""Synthetic tests for the shadow policy gate (no images/data/default pipeline changes)."""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from risk_policy_profile import load_policy, set_param  # noqa: E402
from risk_policy_gate import evaluate_candidate, evaluate_candidates  # noqa: E402

POLICY = load_policy()
RISK = "risk_candidate"
HUMAN = "human_review"
SUPPRESSED = "suppressed"


def ev(risk_type, **fields):
    c = {"risk_type": risk_type}
    c.update(fields)
    return evaluate_candidate(POLICY, c)


# ---------------- PPE (1A + 006 normal) ----------------
def test_ppe_006_style_is_normal():
    r = ev("ppe_missing", case_006=True, hands_on_at_bench=True, present_ppe=["lab_coat"])
    assert r["decision"] == SUPPRESSED
    assert any("case_006" in x for x in r["reasons"])


def test_ppe_hands_on_missing_one_piece_is_risk():
    r = ev("ppe_missing", hands_on_at_bench=True, present_ppe=["lab_coat", "goggles"])
    assert r["decision"] == RISK
    assert "gloves" in " ".join(r["reasons"])


def test_ppe_hands_on_all_present_suppressed():
    r = ev("ppe_missing", hands_on_at_bench=True, present_ppe=["lab_coat", "goggles", "gloves"])
    assert r["decision"] == SUPPRESSED


def test_ppe_visitor_exempt():
    r = ev("ppe_missing", scene_mode="visitor", present_ppe=[])
    assert r["decision"] == SUPPRESSED


def test_ppe_unknown_context_human_review():
    r = ev("ppe_missing")
    assert r["decision"] == HUMAN


# ---------------- Reagent (2A) ----------------
@pytest.mark.parametrize("state,vis", [("missing", "close"), ("illegible", "clearly_visible"), ("damaged", "near")])
def test_reagent_close_visible_defect_is_risk(state, vis):
    r = ev("reagent_management", label_state=state, label_visibility=vis, ordinary_glassware=False, teaching_display=False)
    assert r["decision"] == RISK


def test_reagent_in_cabinet_clearly_visible_unlabeled_counts():
    r = ev("reagent_management", label_state="missing", label_visibility="close", in_cabinet=True, ordinary_glassware=False)
    assert r["decision"] == RISK
    assert "cabinet" in " ".join(r["reasons"])


@pytest.mark.parametrize("vis", ["distant", "cabinet_unclear", "unclear"])
def test_reagent_distant_or_cabinet_unclear_human_review(vis):
    r = ev("reagent_management", label_state="missing", label_visibility=vis)
    assert r["decision"] == HUMAN


@pytest.mark.parametrize("flag", ["ordinary_glassware", "teaching_display"])
def test_reagent_ordinary_or_teaching_excluded(flag):
    r = ev("reagent_management", label_state="missing", label_visibility="close", **{flag: True})
    assert r["decision"] == SUPPRESSED


def test_reagent_intact_label_suppressed():
    r = ev("reagent_management", label_state="readable", label_visibility="close")
    assert r["decision"] == SUPPRESSED


def test_reagent_missing_evidence_human_review():
    r = ev("reagent_management")
    assert r["decision"] == HUMAN


# ---------------- Active heat / flammable_neighbor (3B, 15s) ----------------
def _heat(**kw):
    base = dict(heat_active=False, residual_heat=True, last_heat_off_age_s=10,
                distinct_flammable=True, same_bench=True, distance_cm=20.0, no_barrier=True)
    base.update(kw)
    return ev("flammable_near_heat", **base)


def test_heat_residual_within_15s_is_active_risk():
    r = _heat(last_heat_off_age_s=15)
    assert r["decision"] == RISK
    assert any("residual_heat_within_15s" in x for x in r["reasons"])


def test_heat_residual_after_15s_suppressed():
    r = _heat(last_heat_off_age_s=15.1)
    assert r["decision"] == SUPPRESSED


def test_heat_residual_age_unknown_human_review():
    r = _heat(last_heat_off_age_s=None)
    assert r["decision"] == HUMAN


def test_heat_active_only_no_flammable_suppressed():
    r = _heat(heat_active=True, residual_heat=False, distinct_flammable=False)
    assert r["decision"] == SUPPRESSED


def test_heat_unknown_liquid_not_flammable():
    r = _heat(heat_active=True, residual_heat=False, unknown_liquid=True)
    assert r["decision"] == SUPPRESSED


def test_heat_distance_over_50_suppressed():
    r = _heat(heat_active=True, residual_heat=False, distance_cm=60.0)
    assert r["decision"] == SUPPRESSED


def test_heat_barrier_present_suppressed():
    r = _heat(heat_active=True, residual_heat=False, no_barrier=False)
    assert r["decision"] == SUPPRESSED


def test_heat_active_true_with_flammable_same_bench_no_barrier_risk():
    r = _heat(heat_active=True, residual_heat=False)
    assert r["decision"] == RISK


def test_override_active_window_to_30_changes_decision():
    c = dict(risk_type="flammable_near_heat", heat_active=False, residual_heat=True,
             last_heat_off_age_s=20, distinct_flammable=True, same_bench=True, distance_cm=20.0, no_barrier=True)
    before = evaluate_candidate(POLICY, c)
    p2 = set_param(POLICY, "flammable_near_heat", "residual_heat_active_window_s", 30)
    after = evaluate_candidate(p2, c)
    assert before["decision"] == SUPPRESSED
    assert after["decision"] == RISK
    assert after["policy_hash"] != before["policy_hash"]
    assert POLICY["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15


# ---------------- Food / drink (4B) ----------------
@pytest.mark.parametrize("state", ["opened", "consumed", "exposed"])
def test_food_qualifying_state_is_risk(state):
    assert ev("food_or_drink", state=state)["decision"] == RISK


@pytest.mark.parametrize("state", ["unopened", "sealed", "closed"])
def test_food_sealed_is_suppressed(state):
    assert ev("food_or_drink", state=state)["decision"] == SUPPRESSED


def test_food_in_reagent_cabinet_routes_to_reagent_management():
    r = ev("food_or_drink", state="opened", in_reagent_cabinet=True)
    assert r["decision"] == RISK
    assert r["risk_type"] == "food_or_drink"
    assert r["routed_risk_type"] == "reagent_management"


def test_food_empty_packaging_human_review():
    assert ev("food_or_drink", empty_packaging=True)["decision"] == HUMAN


def test_food_unknown_human_review():
    assert ev("food_or_drink")["decision"] == HUMAN


# ---------------- Spill / obstruction (5A) ----------------
def test_spill_liquid_and_block_is_risk():
    r = ev("spill_or_obstruction", visible_liquid_or_leak=True, blocks_aisle_or_exit=True)
    assert r["decision"] == RISK


@pytest.mark.parametrize("liq,blk", [(True, False), (False, True), (True, None), (False, None)])
def test_spill_single_or_unknown_evidence_human_review(liq, blk):
    # Current policy wording is ambiguous between "or" and both; conservative human review.
    r = ev("spill_or_obstruction", visible_liquid_or_leak=liq, blocks_aisle_or_exit=blk)
    assert r["decision"] == HUMAN


def test_spill_old_stain_human_review():
    r = ev("spill_or_obstruction", visible_liquid_or_leak=True, blocks_aisle_or_exit=True, old_stain=True)
    assert r["decision"] == HUMAN


def test_spill_explicit_none_suppressed():
    assert ev("spill_or_obstruction", visible_liquid_or_leak=False, blocks_aisle_or_exit=False)["decision"] == SUPPRESSED


# ---------------- Packaging (6A) and bulging (7A) ----------------
def test_packaging_rupture_with_breach_or_exposure_risk():
    assert ev("packaging_damage", rupture=True, barrier_breach=True)["decision"] == RISK
    assert ev("packaging_damage", rupture=True, content_exposed=True)["decision"] == RISK


def test_packaging_puffy_bag_routes_to_container_bulging():
    r = ev("packaging_damage", puffy_bag=True)
    assert r["decision"] == RISK
    assert r["routed_risk_type"] == "container_bulging"


@pytest.mark.parametrize("kw", [dict(crease=True), dict(stale=True), dict(label_damage_only=True), dict(exterior_box_only=True)])
def test_packaging_exclusions_suppressed(kw):
    r = ev("packaging_damage", rupture=False, **kw)
    assert r["decision"] == SUPPRESSED


def test_packaging_rupture_without_breach_or_exposure_suppressed():
    r = ev("packaging_damage", rupture=True, barrier_breach=False, content_exposed=False)
    assert r["decision"] == SUPPRESSED


def test_packaging_unknown_human_review():
    assert ev("packaging_damage")["decision"] == HUMAN


@pytest.mark.parametrize("kw", [dict(obvious_bulge=True), dict(severe_deformation=True)])
def test_bulging_obvious_or_severe_is_risk(kw):
    assert ev("container_bulging", **kw)["decision"] == RISK


@pytest.mark.parametrize("kw", [dict(slight_dent=True), dict(natural_wrinkle=True)])
def test_bulging_minor_excluded(kw):
    assert ev("container_bulging", **kw)["decision"] == SUPPRESSED


def test_bulging_occluded_or_unknown_human_review():
    assert ev("container_bulging", occluded=True)["decision"] == HUMAN
    assert ev("container_bulging")["decision"] == HUMAN


# ---------------- safety invariants / mutations / fail-closed ----------------
def test_no_mutation_and_never_confirmed():
    pol = copy.deepcopy(POLICY)
    cand = dict(risk_type="reagent_management", label_state="missing", label_visibility="close", ordinary_glassware=False)
    cand_before = copy.deepcopy(cand)
    r = evaluate_candidate(POLICY, cand)
    assert POLICY == pol
    assert cand == cand_before
    assert r["confirmed"] is False
    assert r["confirmed_findings"] == 0
    assert r["shadow_only"] is True
    assert r["policy_hash"]


def test_batch_and_unknown_type_fail_closed():
    batch = evaluate_candidates(POLICY, [
        {"risk_type": "food_or_drink", "state": "opened"},
        {"risk_type": "food_or_drink", "state": "sealed"},
        {"risk_type": "spill_or_obstruction", "visible_liquid_or_leak": True, "blocks_aisle_or_exit": True},
        {"risk_type": "made_up_type"},
    ])
    assert batch["confirmed_findings"] == 0
    assert batch["auto_confirm_allowed"] is False
    assert batch["summary"] == {RISK: 2, HUMAN: 1, SUPPRESSED: 1}
    assert batch["results"][3]["decision"] == HUMAN


def test_malformed_inputs_fail_closed_human_review():
    r = evaluate_candidate(None, {"risk_type": "ppe_missing"})
    assert r["decision"] == HUMAN
    assert r["confirmed_findings"] == 0
    r2 = evaluate_candidate(POLICY, "not a mapping")
    assert r2["decision"] == HUMAN

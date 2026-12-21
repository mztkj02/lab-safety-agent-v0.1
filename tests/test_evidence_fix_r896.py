# -*- coding: utf-8 -*-
"""R896 evidence fixes: EV-01 partial hazard false, EV-04 bare guard objects."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import extended_hazard_policy as ehp
from facts_v2_guard import guard_facts_response
from fact_candidate_gateway import gate_fact_candidates

POLICY = ehp.load_policy()
TYPES = ["ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
         "spill_or_obstruction", "packaging_damage", "container_bulging"]


def _presence(rt):
    return POLICY["rules"][rt]["params"]["presence_fields"][0]


def test_ev01_partial_hazard_false_is_human_review_not_suppressed():
    for rt in ehp.RISK_TYPES:
        params = POLICY["rules"][rt]["params"]
        first = params["hazard_fields"][0]
        r = ehp.evaluate_candidate(POLICY, {"risk_type": rt, _presence(rt): True, first: False})
        assert r["decision"] == ehp.HUMAN, (rt, r["decision"])
        assert r["counts_as_risk"] is False
        assert r["reasons"][0] == "missing_or_ambiguous_evidence_fail_closed"
        assert "explicit_no_hazard_observed" not in " ".join(r["reasons"])
        remaining = [f for f in params["hazard_fields"] if f != first]
        if remaining:
            assert set(remaining) <= set(r["missing_fields"]), rt


def test_ev01_all_hazard_fields_explicit_false_is_still_suppressed():
    for rt in ehp.RISK_TYPES:
        params = POLICY["rules"][rt]["params"]
        fields = {_presence(rt): True}
        fields.update({f: False for f in params["hazard_fields"]})
        r = ehp.evaluate_candidate(POLICY, {"risk_type": rt, **fields})
        assert r["decision"] == ehp.SUPPRESSED, rt
        assert r["reasons"][0].startswith("explicit_no_hazard_observed:")


def test_ev01_candidate_partial_false_does_not_confirm_context_but_does_not_suppress_either():
    context = {"visible_cable": True, "trip_hazard": True}
    r = ehp.evaluate_candidate(POLICY, {"risk_type": "cable_management", "trip_hazard": False}, context)
    assert r["decision"] == ehp.HUMAN
    assert r["counts_as_risk"] is False
    assert r["evidence_used"]["trip_hazard"] is False  # candidate still wins over context
    assert "missing_or_ambiguous_evidence_fail_closed" in r["reasons"]


def test_ev04_guard_bare_object_is_weak_evidence_and_needs_human():
    raw = {"inv": [{"id": "p1", "category": "person", "region": "center"}],
           "cls": {"ppe_missing": "candidate_objects:p1"}}
    g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["ppe_missing"])
    obj = g["inventory"][0]
    assert obj["evidence_missing"] is True
    assert g["violations"]["evidence_missing"] == 1
    assert g["class_checks"]["ppe_missing"]["weak_evidence"] is True
    assert g["needs_human_review"] is True


def test_ev04_gateway_does_not_promote_bare_object_to_rule_reentry():
    raw = {"inv": [{"id": "p1", "category": "person", "region": "center"}],
           "cls": {"ppe_missing": "candidate_objects:p1"}}
    g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["ppe_missing"])
    out = gate_fact_candidates(g, cfg={"enabled": True})
    cand = out["candidates"][0]
    assert cand["decision"] == "human_review", cand
    assert cand["decision"] != "rule_reentry_required"
    assert "evidence_missing" in cand["reasons"]
    assert "guard_needs_human_review" in cand["reasons"]
    assert cand["confirmed"] is False


def test_ev04_gateway_detects_missing_evidence_even_if_flag_is_false():
    # Defense in depth: a persisted / hand-built guard may have the flag wrong.
    g = {"status": "ok", "risk_candidates": ["ppe_missing"],
         "class_checks": {"ppe_missing": {"state": "candidate_objects", "valid_object_ids": ["p1"],
                                          "binding_missing": False, "weak_evidence": False}},
         "inventory": [{"id": "p1", "region": "center", "category": "person", "evidence": "",
                        "evidence_missing": False, "unsupported_properties": [], "confidence": 0.9}],
         "violations": {}, "needs_human_review": False}
    out = gate_fact_candidates(g, cfg={"enabled": True})
    cand = out["candidates"][0]
    assert cand["decision"] == "human_review"
    assert "evidence_missing" in cand["reasons"]


def test_ev04_object_without_flags_label_but_with_evidence_is_not_flagged():
    raw = {"inv": [{"id": "p1", "category": "person", "region": "center",
                    "ev": "人员面部可见但没有戴护目镜", "conf": 0.9}],
           "cls": {"ppe_missing": "candidate_objects:p1"}}
    g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["ppe_missing"])
    assert g["inventory"][0]["evidence_missing"] is False
    assert g["needs_human_review"] is False

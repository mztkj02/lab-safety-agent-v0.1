"""Tests for A4 dual-model slot divergence -> uncertainty (pure, no network)."""
import copy

import pytest

from claim_disagreement import (
    compare_claims,
    from_facts_v2,
    independence_note,
    pipeline_gate,
)


def test_identical_claims_all_agree():
    a = {"cls:gloves": "violated", "cls:goggles": "compliant", "n": 0.5}
    res = compare_claims(a, dict(a))
    assert res["summary"]["differ"] == 0
    assert res["summary"]["agree"] == 3
    assert res["summary"]["disagreement_rate"] == 0.0
    assert res["high_priority"] == []
    assert all(not s["uncertain"] for s in res["slots"].values())


def test_state_divergence_marks_uncertain_without_vote():
    res = compare_claims({"cls:gloves": "violated"}, {"cls:gloves": "compliant"})
    slot = res["slots"]["cls:gloves"]
    assert slot["status"] == "differ"
    assert slot["uncertain"] and slot["needs_human_review"]
    assert slot["priority"] > 0
    assert slot["value_a"] == "violated" and slot["value_b"] == "compliant"
    assert res["resolution"] == "none"  # no pick, no majority, no confidence winner
    assert res["high_priority"] == ["cls:gloves"]


def test_only_a_is_not_confirmed():
    res = compare_claims({"obj:3:flag:cracked": True}, {})
    slot = res["slots"]["obj:3:flag:cracked"]
    assert slot["status"] == "only_a"
    assert slot["uncertain"] and slot["needs_human_review"]
    assert "NOT confirmation" in slot["note"]
    assert res["summary"]["unmatched"] == ["obj:3:flag:cracked"]


def test_only_b_is_reported():
    res = compare_claims({}, {"cls:ventilation": "violated"})
    assert res["slots"]["cls:ventilation"]["status"] == "only_b"
    assert res["summary"]["disagreement_rate"] == 1.0


def test_empty_value_slot_is_missing_not_agree():
    res = compare_claims({"cls:shoes": "", "x": 1}, {"cls:shoes": "violated", "x": 1})
    assert res["slots"]["cls:shoes"]["status"] == "missing"
    assert res["slots"]["cls:shoes"]["uncertain"]
    assert res["slots"]["cls:shoes"]["value_a"] == ""


def test_empty_inputs_flag_human_review_insufficient():
    res = compare_claims({}, {})
    assert res["summary"]["total_slots"] == 0
    assert res["summary"]["insufficient_evidence"] is True
    assert res["summary"]["disagreement_rate"] is None
    assert res["needs_human_review"] is True


def test_alignment_is_order_and_shape_independent():
    map_a = {"b": 2, "a": 1}
    map_b = {"a": 1, "b": 2}
    assert compare_claims(map_a, map_b)["summary"]["agree"] == 2
    obj_a = [{"slot_id": "s1", "value": "violated"}, {"id": "s2", "value": "compliant"}]
    res = compare_claims(obj_a, {"s2": "compliant", "s1": "violated"})
    assert set(res["slots"]) == {"s1", "s2"}
    assert res["summary"]["differ"] == 0
    assert res["summary"]["unparsed"] == []


def test_weights_and_severity_reorder_priority():
    a = {"minor": "yes", "major": "yes", "plain": "yes"}
    b = {"minor": "no", "major": "no", "plain": "no"}
    res = compare_claims(a, b, cfg={"weights": {"minor": 0.25},
                                    "severity": {"major": "critical"}})
    assert res["high_priority"] == ["major", "plain", "minor"]
    assert res["slots"]["major"]["priority"] > res["slots"]["plain"]["priority"]
    assert res["slots"]["minor"]["priority"] < res["slots"]["plain"]["priority"]


def test_numeric_tolerance():
    a = {"obj:1:confidence": 0.61, "obj:2:confidence": 0.9}
    b = {"obj:1:confidence": 0.58, "obj:2:confidence": 0.5}
    tol = compare_claims(a, b, cfg={"tolerance": 0.05})
    assert tol["slots"]["obj:1:confidence"]["status"] == "agree"
    assert tol["slots"]["obj:2:confidence"]["status"] == "differ"
    strict = compare_claims(a, b)
    assert strict["slots"]["obj:1:confidence"]["status"] == "differ"


def test_normalize_and_unordered_for_values():
    res = compare_claims({"k": "  Violated "}, {"k": "violated"},
                         cfg={"normalize": lambda v: str(v).strip().lower()})
    assert res["slots"]["k"]["status"] == "agree"
    flags_a = {"f": ["goggles", "gloves"]}
    flags_b = {"f": ["gloves", "goggles"]}
    assert compare_claims(flags_a, flags_b)["slots"]["f"]["status"] == "differ"
    assert compare_claims(flags_a, flags_b, cfg={"unordered": True})["slots"]["f"]["status"] == "agree"


def test_from_facts_v2_compact_mapping():
    pa = {"inv": [{"id": "1", "category": "bottle", "flags": ["cracked"],
                   "confidence": 0.8}],
          "cls": {"gloves": {"state": "violated", "object_ids": ["1"]}}}
    pb = {"inv": [{"id": "1", "category": "bottle",
                   "confidence": 0.78}],
          "cls": {"gloves": {"state": "compliant", "object_ids": ["1"]},
                  "goggles": {"state": "violated", "object_ids": []}}}
    res = from_facts_v2(pa, pb, cfg={"tolerance": 0.05})
    assert res["slots"]["cls:gloves"]["status"] == "differ"
    assert res["slots"]["obj:1:flag:cracked"]["status"] == "only_a"
    assert res["slots"]["cls:goggles"]["status"] == "only_b"
    assert res["slots"]["obj:1:confidence"]["status"] == "agree"
    assert res["slots"]["obj:1:category"]["status"] == "agree"
    assert res["summary"]["unmatched_count"] == 2


def test_from_facts_v2_full_and_list_shapes():
    full_a = {"inventory": [{"id": "2", "region": "bench", "label": {"status": "hazard"}}],
              "class_checks": [{"risk_type": "SHARDS", "state": "checked_not_found"}]}
    full_b = {"inventory": [{"id": "2", "region": "bench", "label": "hazard"}],
              "class_checks": {"SHARDS": {"state": "violated"}}}
    res = from_facts_v2(full_a, full_b)
    assert res["slots"]["obj:2:label"]["status"] == "agree"  # label dict unwrapped
    assert res["slots"]["cls:shards"]["status"] == "differ"  # list + map cls align


def test_inputs_not_mutated_and_result_does_not_alias():
    a = {"s": ["x", {"deep": 1}]}
    b = {"s": ["y", {"deep": 2}]}
    snap_a, snap_b = copy.deepcopy(a), copy.deepcopy(b)
    res = compare_claims(a, b)
    assert a == snap_a and b == snap_b  # pure: inputs untouched
    res["slots"]["s"]["value_a"][0] = "MUTATED"
    assert a["s"][0] == "x"  # result never aliases the input


def test_summary_rates_mixed_grid():
    a = {"w1": "yes", "w2": "yes", "w3": "yes", "w4": "yes", "w5": "yes"}
    b = {"w1": "yes", "w2": "no", "w3": "yes", "w4": None, "w5": "yes"}
    b_extra = dict(b)
    b_extra["w6"] = "yes"
    res = compare_claims(a, b_extra)
    s = res["summary"]
    assert s["total_slots"] == 6
    assert (s["agree"], s["differ"], s["missing"], s["only_b"]) == (3, 1, 1, 1)
    assert s["disagreement_rate"] == pytest.approx(2 / 6, abs=1e-3)
    assert s["uncertain_rate"] == pytest.approx(3 / 6, abs=1e-3)


def test_feature_is_off_by_default():
    assert pipeline_gate()["enabled"] is False
    assert pipeline_gate()["action"] == "skip"
    assert pipeline_gate({"enabled": True})["action"] == "compare"


def test_independence_note_same_provider_not_independent():
    same = independence_note({"provider": "ark", "host": "x.com"},
                             {"provider": "ark", "host": "y.com"})
    assert same["independent"] is False
    assert "provider" in same["shared_factors"]
    diff = independence_note({"provider": "ark", "host": "a.com", "family": "fa", "credential": "k1"},
                             {"provider": "gemini", "host": "b.com", "family": "fb", "credential": "k2"})
    assert diff["independent"] is True
    assert diff["shared_factors"] == []


def test_unusable_source_and_duplicates_are_unparsed():
    res = compare_claims("garbage", ["scalar-row"])
    assert "<unusable-claims-source>" in res["summary"]["unparsed"]
    dup = compare_claims([{"slot_id": "s", "value": 1}, {"slot_id": "s", "value": 2}],
                         {"s": 1})
    assert any(x.startswith("duplicate-slot:") for x in dup["summary"]["unparsed"])
    assert dup["slots"]["s"]["status"] == "agree"

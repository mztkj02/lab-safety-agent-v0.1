"""Tests for fail-closed facts-v2/B1c response guard (no truncation->normal)."""
import json

from facts_v2_guard import guard_facts_response

TYPES = ["ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
         "spill_or_obstruction", "packaging_damage", "container_bulging"]


def compact_obj(**overrides):
    inv = [
        {"id": "o1", "region": "bottom_left", "category": "container", "flags": "liq", "ev": "敞口瓶见液面", "conf": 0.9},
        {"id": "o2", "region": "middle_right", "category": "glassware", "flags": "liq,heat", "ev": "量筒内有液体，上方有火焰", "conf": 0.7},
    ]
    cls = {rt: "checked_not_found" for rt in TYPES}
    cls["flammable_near_heat"] = "candidate_objects:o1,o2"
    obj = {"inv": inv, "cls": cls}
    obj.update(overrides)
    return obj


def test_length_truncation_rejected_even_if_text_looks_like_valid_json():
    obj = compact_obj()
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), finish_reason="length", risk_types=TYPES)
    assert r["status"] == "truncated" and r["complete"] is False and r["parse_ok"] is False
    assert r["inventory"] == [] and r["class_checks"] == {} and r["risk_candidates"] == []
    assert r["needs_human_review"] is True
    assert "never default to normal" in r["reason"]


def test_parse_failure_and_empty_never_become_normal():
    for text in ("", "   ", "not json at all", '{"inv": [}'):
        r = guard_facts_response(text, finish_reason="stop", risk_types=TYPES)
        assert r["parse_ok"] is False and r["risk_candidates"] == []
        assert r["needs_human_review"] is True
        assert r["status"] in ("empty_response", "parse_failed")


def test_valid_compact_b1c_preserved_and_candidates_found():
    r = guard_facts_response(json.dumps(compact_obj(), ensure_ascii=False), finish_reason="stop", risk_types=TYPES)
    assert r["parse_ok"] and r["accepted"] and r["complete"] and r["status"] == "ok"
    assert [x["id"] for x in r["inventory"]] == ["o1", "o2"]
    assert r["inventory"][1]["flags"] == ["liq", "heat"]
    assert r["class_checks"]["flammable_near_heat"]["state"] == "candidate_objects"
    assert r["class_checks"]["reagent_management"]["state"] == "checked_not_found"
    assert r["risk_candidates"] == ["flammable_near_heat"]
    assert r["class_checks"]["flammable_near_heat"]["valid_object_ids"] == ["o1", "o2"]
    assert r["class_checks"]["flammable_near_heat"]["binding_missing"] is False
    assert r["needs_human_review"] is False


def test_compact_candidate_without_ids_is_flagged_unbound_and_human_review():
    obj = compact_obj()
    obj["cls"]["flammable_near_heat"] = "candidate_objects"
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    cell = r["class_checks"]["flammable_near_heat"]
    assert cell["state"] == "candidate_objects" and cell["binding_missing"] is True
    assert r["risk_candidates"] == ["flammable_near_heat"]
    assert r["needs_human_review"] is True


def test_dangling_object_ids_dropped_and_only_ghost_becomes_unable():
    obj = compact_obj()
    obj["cls"]["flammable_near_heat"] = "candidate_objects:o1,ghost"
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    cell = r["class_checks"]["flammable_near_heat"]
    assert cell["valid_object_ids"] == ["o1"] and cell["dangling_object_ids"] == ["ghost"]
    assert r["violations"]["dangling_object_ids"] == 1 and r["needs_human_review"] is True

    obj["cls"]["flammable_near_heat"] = "candidate_objects:ghost"
    r2 = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    assert r2["class_checks"]["flammable_near_heat"]["state"] == "unable_to_check"
    assert r2["class_checks"]["flammable_near_heat"]["reason"] == "no_valid_object_reference"
    assert "flammable_near_heat" not in r2["risk_candidates"]


def test_empty_inventory_forces_checked_not_found_to_unable_not_normal():
    obj = compact_obj(inv=[])
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    assert r["inventory"] == []
    assert all(c["state"] == "unable_to_check" for c in r["class_checks"].values())
    checked = sum(1 for v in obj["cls"].values() if v == "checked_not_found")
    assert r["violations"]["empty_inventory_checked_not_found"] == checked
    assert r["risk_candidates"] == [] and r["needs_human_review"] is True


def test_missing_or_invalid_class_state_becomes_unable_to_check():
    obj = compact_obj()
    del obj["cls"]["ppe_missing"]
    obj["cls"]["reagent_management"] = "definitely_normal"
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    assert r["class_checks"]["ppe_missing"]["state"] == "unable_to_check"
    assert r["class_checks"]["ppe_missing"]["reason"] == "missing_class_check"
    assert r["class_checks"]["reagent_management"]["state"] == "unable_to_check"
    assert r["violations"]["state_offlist"] == 1 and r["violations"]["missing_class_check"] == 1
    assert r["needs_human_review"] is True


def test_evidence_missing_flags_weak_candidate_not_silent():
    obj = compact_obj()
    obj["inv"][0]["ev"] = ""
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    o1 = next(x for x in r["inventory"] if x["id"] == "o1")
    assert o1["evidence_missing"] is True
    cell = r["class_checks"]["flammable_near_heat"]
    assert cell["weak_evidence"] is True and cell["state"] == "candidate_objects"
    assert r["violations"]["evidence_missing"] == 1
    assert r["needs_human_review"] is True


def test_invalid_and_valid_normalized_bboxes():
    obj = compact_obj()
    obj["inv"][0]["bb"] = [0.1, 0.2, 0.3, 0.4]
    obj["inv"][1]["bb"] = [0.9, 0.2, 1.2, 0.4]  # x2 > 1 invalid
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    assert r["inventory"][0]["bb"] == [0.1, 0.2, 0.3, 0.4]
    assert r["inventory"][1]["bb"] is None
    assert r["violations"]["invalid_bbox"] == 1 and r["needs_human_review"] is True


def test_full_facts_v2_shape_with_attrs_and_list_class_checks():
    obj = {
        "inventory": [{"id": "p1", "region": "center", "category": "person", "ev": "操作台前人员未戴护目镜",
                       "attrs": {"label": {"status": "readable", "text": "x"}}, "confidence": 0.9}],
        "class_checks": [{"risk_type": rt, "state": "checked_not_found"} for rt in TYPES],
    }
    obj["class_checks"][0] = {"risk_type": "ppe_missing", "state": "candidate_objects", "object_ids": ["p1"]}
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    assert r["parse_ok"] and r["risk_candidates"] == ["ppe_missing"]
    assert r["inventory"][0]["label"] == "readable"
    assert r["class_checks"]["ppe_missing"]["valid_object_ids"] == ["p1"]


def test_conclusion_fields_are_flagged_and_not_emitted():
    obj = compact_obj()
    obj["findings"] = [{"risk_type": "flammable_near_heat", "status": "confirmed"}]
    obj["status"] = "confirmed"
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    # Guard never echoes leaked conclusion fields; its own status is the guard outcome only.
    assert "findings" not in r and r["status"] == "ok"
    assert r["violations"]["conclusion_field_leak"] == 2
    assert r["needs_human_review"] is True


def test_fenced_json_and_invalid_confidence_or_region_flagged():
    obj = compact_obj()
    obj["inv"][0]["conf"] = 0.85
    obj["inv"][0]["region"] = "somewhere_left"
    text = "```json\n" + json.dumps(obj, ensure_ascii=False) + "\n```"
    r = guard_facts_response(text, risk_types=TYPES)
    assert r["parse_ok"] is True
    assert r["inventory"][0]["region"] == "unknown"
    assert r["violations"]["confidence_offanchor"] == 1 and r["violations"]["region_offlist"] == 1


def test_unsupported_flags_and_label_are_demoted_but_claims_kept_for_audit():
    obj = compact_obj()
    obj["inv"][0].update({"flags": "liq,comb", "label": "illegible", "conf": 0.7})
    obj["cls"]["reagent_management"] = "candidate_objects:o1"
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    o1 = r["inventory"][0]
    # ev mentions liquid only -> liq kept; comb/label claims unsupported -> demoted in normalized facts
    assert o1["flags"] == ["liq"] and o1["label"] == ""
    assert o1["claimed_flags"] == ["liq", "comb"] and o1["claimed_label"] == "illegible"
    assert set(o1["unsupported_properties"]) == {"flag:comb", "label:illegible"}
    assert r["class_checks"]["reagent_management"]["weak_evidence"] is True
    assert "reagent_management" in r["risk_candidates"]


def test_present_ev_must_support_label_claim_else_weak_candidate():
    obj = compact_obj()
    obj["inv"][0].update({"label": "illegible", "ev": "透明玻璃瓶内有液体", "conf": 0.9})
    obj["cls"]["reagent_management"] = "candidate_objects:o1"
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    o1 = next(x for x in r["inventory"] if x["id"] == "o1")
    assert o1["evidence_missing"] is False  # ev is present...
    assert "label:illegible" in o1["unsupported_properties"]  # ...but it does not mention label/text basis
    cell = r["class_checks"]["reagent_management"]
    assert cell["weak_evidence"] is True and cell["state"] == "candidate_objects"
    assert r["violations"]["evidence_property_mismatch"] >= 1
    assert r["needs_human_review"] is True


def test_present_ev_with_label_cues_supports_illegible_claim():
    obj = compact_obj()
    obj["inv"][0].update({"label": "illegible", "ev": "瓶身标签字迹模糊看不清，瓶内有液体", "conf": 0.9})
    obj["cls"]["reagent_management"] = "candidate_objects:o1"
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    o1 = next(x for x in r["inventory"] if x["id"] == "o1")
    assert o1["unsupported_properties"] == []
    assert r["class_checks"]["reagent_management"]["weak_evidence"] is False
    assert r["violations"].get("evidence_property_mismatch", 0) == 0
    assert r["needs_human_review"] is False


def test_heat_flag_with_off_statement_or_comb_without_combustible_cue_is_mismatch():
    obj = compact_obj()
    obj["inv"][0].update({"flags": "heat", "ev": "设备显示 OFF 状态，表面有灰尘", "conf": 0.9})
    obj["inv"][1].update({"flags": "comb", "ev": "透明玻璃瓶内有液体", "conf": 0.9})
    r = guard_facts_response(json.dumps(obj, ensure_ascii=False), risk_types=TYPES)
    o1 = next(x for x in r["inventory"] if x["id"] == "o1")
    o2 = next(x for x in r["inventory"] if x["id"] == "o2")
    assert "flag:heat" in o1["unsupported_properties"]
    assert "flag:comb" in o2["unsupported_properties"]
    assert r["violations"]["evidence_property_mismatch"] >= 2 and r["needs_human_review"] is True

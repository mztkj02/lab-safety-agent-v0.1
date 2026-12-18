"""确定性风险规则引擎测试：只使用结构化事实，不调用模型或 GPU。"""

from copy import deepcopy

import pytest

from risk_rules import MAX_HEAT_DISTANCE_CM, RISK_TYPES, RULE_CARDS, arbitrate_findings, evaluate_risk, normalize_item_rows


def item(item_id, kind, name, **kwargs):
    return {
        "id": item_id,
        "kind": kind,
        "name": name,
        "confidence": 0.95,
        "location": "台面",
        **kwargs,
    }


def relation(distance=30, **kwargs):
    return {
        "left_id": "heat",
        "right_id": "fuel",
        "distance_cm": distance,
        "distance_verified": True,
        "same_surface": True,
        "protective_barrier": False,
        "confidence": 0.95,
        **kwargs,
    }


def heat_fuel_facts(**fuel_kwargs):
    fuel = item("fuel", "reagent_container", "乙醇", hazard_class="flammable",
                identity_source="ocr_label", location="台面右侧")
    fuel.update(fuel_kwargs)
    return {
        "items": [
            item("heat", "heat_source", "酒精灯", active=True, location="台面左侧"),
            fuel,
        ],
        "relations": [relation()],
    }


def reagent_label_facts(**check_kwargs):
    check = {
        "item_id": "bottle", "check_type": "label", "source": "label_precheck",
        "confidence": 0.95, "label_status": "missing", "label_check_complete": True, "label_region_visible": True,
        "ghs_visible": False, "label_text": "",
    }
    check.update(check_kwargs)
    return {
        "items": [item("bottle", "reagent_container", "试剂瓶", source="yolo")],
        "reagent_checks": [check],
    }


def only(findings, risk_type):
    rows = [row for row in findings if row["risk_type"] == risk_type]
    assert len(rows) == 1, rows
    return rows[0]


def test_rule_cards_cover_required_risk_types():
    assert {card["risk_type"] for card in RULE_CARDS.values()} == set(RISK_TYPES)
    for card in RULE_CARDS.values():
        assert card["trigger"]
        assert card["exclusions"]
        assert card["severity"] in {"low", "medium", "high"}
        assert card["required_facts"]


def test_flammable_confirmed_from_linked_ocr_with_evidence_chain():
    facts = heat_fuel_facts()
    facts["items"][1].update({
        "name": "未确认试剂", "hazard_class": "", "identity_source": "vlm_unconfirmed",
    })
    facts["ocr"] = [{
        "item_id": "fuel", "name": "乙醇", "hazard_class": "flammable",
        "label_text": "Ethanol 99.5%", "source": "ocr_label", "confidence": 0.96,
    }]
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"
    assert finding["rule_id"] == "RR-FLAMMABLE-HEAT-001"
    assert finding["confidence"] >= 0.7
    assert any(entry["fact"] == "距离与空间关系" and entry["value"]["distance_cm"] == 30
               for entry in finding["evidence_chain"])
    assert any(entry["fact"] == "化学身份" and entry["value"]["hazard_class"] == "flammable"
               for entry in finding["evidence_chain"])


@pytest.mark.parametrize("distance,expected", [
    (MAX_HEAT_DISTANCE_CM, "confirmed"),
    (MAX_HEAT_DISTANCE_CM + 0.01, "rejected"),
])
def test_flammable_distance_boundary(distance, expected):
    facts = heat_fuel_facts()
    facts["relations"] = [relation(distance)]
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == expected
    if expected == "rejected":
        assert finding["severity"] == "uncertain"
        assert finding["confidence"] == 0.0


def test_unknown_liquid_near_heat_is_uncertain_not_flammable():
    facts = heat_fuel_facts()
    facts["items"][1].update({
        "name": "未确认试剂", "hazard_class": "", "identity_source": "vlm_unconfirmed",
    })
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "uncertain"
    assert finding["severity"] == "uncertain"
    assert finding["confidence"] <= 0.49
    assert "未确认" in finding["uncertainty"]


def test_unverified_vlm_flammable_claim_is_uncertain():
    facts = heat_fuel_facts(identity_source="vlm")
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "uncertain"


@pytest.mark.parametrize("case", ["heat_off", "normal_heating", "other_surface", "barrier"])
def test_flammable_explicit_exclusions(case):
    facts = heat_fuel_facts()
    if case == "heat_off":
        facts["items"][0]["active"] = False
    elif case == "normal_heating":
        facts["items"][1].update({"being_heated": True, "reaction_vessel": True})
    elif case == "other_surface":
        facts["relations"][0]["same_surface"] = False
    else:
        facts["relations"][0]["protective_barrier"] = True
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "rejected"


@pytest.mark.parametrize("distance,verified", [(None, True), (30, False), (-1, True)])
def test_flammable_missing_or_invalid_distance_is_uncertain(distance, verified):
    facts = heat_fuel_facts()
    facts["relations"] = [relation(distance, distance_verified=verified)]
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "uncertain"


def test_flammable_low_confidence_is_uncertain():
    facts = heat_fuel_facts(confidence=0.69)
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "uncertain"
    assert "置信度" in finding["uncertainty"]


def test_unknown_liquid_without_heat_does_not_create_flammable_finding():
    facts = {"items": [item("unknown", "liquid", "未知液体", identity_source="vlm_unconfirmed")]}
    assert evaluate_risk(facts) == []


def test_food_in_lab_is_confirmed_and_sealed_is_low():
    facts = {
        "scene_zone": "wet_lab",
        "items": [item("coffee", "drink", "咖啡", open=True)],
    }
    finding = only(evaluate_risk(facts), "food_or_drink")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "medium"

    facts["items"][0].update({"sealed": True, "open": False})
    finding = only(evaluate_risk(facts), "food_or_drink")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "low"


def test_food_in_break_area_is_rejected():
    facts = {
        "scene_zone": "break_area",
        "items": [item("coffee", "drink", "咖啡")],
    }
    assert only(evaluate_risk(facts), "food_or_drink")["status"] == "rejected"


def test_food_without_zone_is_uncertain():
    facts = {"items": [item("coffee", "drink", "咖啡")]}
    finding = only(evaluate_risk(facts), "food_or_drink")
    assert finding["status"] == "uncertain"
    assert "区域" in finding["uncertainty"]


def test_non_consumable_experimental_sample_is_not_food_risk():
    facts = {
        "scene_zone": "wet_lab",
        "items": [item("sample", "food", "培养物", non_consumable=True)],
    }
    assert only(evaluate_risk(facts), "food_or_drink")["status"] == "rejected"


@pytest.mark.parametrize("chemical_handling,expected", [(False, "low"), (True, "high")])
def test_ppe_missing_confirmed_with_severity(chemical_handling, expected):
    facts = {"scene_zone": "wet_lab", "ppe_checks": [{
        "person_id": "p1", "location": "通风橱前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "chemical_handling": chemical_handling, "confidence": 0.95,
    }]}
    finding = only(evaluate_risk(facts), "ppe_missing")
    assert finding["status"] == ("warning" if expected == "low" else "confirmed")
    assert finding["severity"] == expected
    assert "护目镜" in finding["evidence"]
    if not chemical_handling:
        assert finding["evidence"].startswith("警告")


def test_chemical_task_type_escalates_goggles_only_to_high():
    facts = {"ppe_checks": [{
        "person_id": "p1", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "task_type": "chemical_handling", "chemical_handling": False, "confidence": 0.95,
    }]}
    finding = only(evaluate_risk(facts), "ppe_missing")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"


def test_chemical_task_type_goggles_only_high_even_when_hands_hidden():
    facts = {"ppe_checks": [{
        "person_id": "p1", "visible": True,
        "face_visible": True, "hands_visible": False, "body_visible": True,
        "goggles": False, "gloves": None, "coat": True,
        "task_type": "chemical_handling", "chemical_handling": False, "confidence": 0.95,
    }]}
    finding = only(evaluate_risk(facts), "ppe_missing")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"


def test_ppe_precheck_accepts_current_people_mapping():
    facts = {"scene_zone": "wet_lab", "ppe_precheck": {"people": [{
        "person_id": "p1", "location": "通风橱前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True,
        "check_type": "ppe", "source": "ppe_precheck", "confidence": 0.95,
    }]}}
    assert only(evaluate_risk(facts), "ppe_missing")["status"] == "warning"


def test_ppe_free_text_source_is_uncertain_not_confirmed():
    facts = {"ppe_checks": [{
        "visible": True, "face_visible": True, "goggles": False,
        "gloves": True, "coat": True, "source": "vlm_free_text", "confidence": 0.95,
    }]}
    finding = only(evaluate_risk(facts), "ppe_missing")
    assert finding["status"] == "uncertain"
    assert "自由文本" in finding["uncertainty"]


def test_structured_vlm_ppe_precheck_is_accepted():
    facts = {"ppe_checks": [{
        "visible": True, "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True, "check_type": "ppe", "source": "vlm",
        "task_type": "chemical_handling", "chemical_handling": True, "confidence": 0.95,
    }]}
    assert only(evaluate_risk(facts), "ppe_missing")["status"] == "confirmed"


@pytest.mark.parametrize("person", [
    {"visible": True, "face_visible": False, "goggles": False, "gloves": True, "coat": True},
    {"visible": True, "face_visible": True, "goggles": None, "gloves": True, "coat": True},
    {"visible": False, "face_visible": True, "goggles": False, "gloves": True, "coat": True},
])
def test_ppe_unknown_or_occluded_is_uncertain(person):
    finding = only(evaluate_risk({"ppe_checks": [person]}), "ppe_missing")
    assert finding["status"] == "uncertain"


def test_ordinary_glasses_do_not_confirm_missing_goggles():
    facts = {"ppe_checks": [{
        "visible": True, "face_visible": True, "goggles": None,
        "ordinary_glasses": True, "gloves": True, "coat": True,
    }]}
    assert only(evaluate_risk(facts), "ppe_missing")["status"] == "uncertain"


def test_ppe_all_present_has_no_finding():
    facts = {"ppe_checks": [{
        "visible": True, "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": True, "gloves": True, "coat": True,
    }]}
    assert evaluate_risk(facts) == []


def test_reagent_label_missing_confirmed_after_complete_dedicated_check():
    finding = only(evaluate_risk(reagent_label_facts()), "reagent_management")
    assert finding["status"] == "confirmed"
    assert finding["rule_id"] == "RR-REAGENT-LABEL-001"
    assert finding["severity"] == "medium"
    assert any(entry["fact"] == "逐容器标签预检查" and entry["source"] == "label_precheck"
               for entry in finding["evidence_chain"])


def test_label_back_facing_with_ghs_visible_is_rejected():
    facts = reagent_label_facts(label_status="back_facing", ghs_visible=True)
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "rejected"
    assert "GHS" in finding["evidence"]


def test_label_missing_claim_conflicts_with_visible_ghs_is_uncertain():
    facts = reagent_label_facts(ghs_visible=True)
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


def test_reagent_label_incomplete_check_is_uncertain():
    facts = reagent_label_facts(label_check_complete=False)
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


def test_generic_vlm_label_claim_is_uncertain_not_confirmed():
    facts = {"items": [item("bottle", "reagent_container", "未确认试剂", source="vlm",
                            label_status="missing", label_check_complete=True,
                            ghs_visible=False, label_text="")]}
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "uncertain"
    assert "自由文本" in finding["uncertainty"]


def test_free_text_label_evidence_without_precheck_creates_no_finding():
    facts = {"items": [item("bottle", "reagent_container", "未确认试剂", source="vlm",
                            evidence="试剂瓶没有标签")]}
    assert evaluate_risk(facts) == []


def test_reagent_label_precheck_low_confidence_is_uncertain():
    facts = reagent_label_facts(confidence=0.69)
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


def test_structured_vlm_label_precheck_is_accepted_but_free_text_is_not():
    facts = reagent_label_facts(source="vlm", check_type="label")
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "confirmed"


def test_reagent_precheck_containers_mapping_is_supported():
    facts = reagent_label_facts()
    facts["reagent_precheck"] = {"containers": facts.pop("reagent_checks")}
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "confirmed"


def test_reagent_precheck_links_generic_named_bottle():
    facts = {
        "items": [item("bottle", "container", "棕色瓶子", source="vlm", category="容器")],
        "reagent_checks": [{
            "item_id": "bottle", "check_type": "label", "source": "label_precheck",
            "label_status": "missing", "label_check_complete": True, "label_region_visible": True,
            "ghs_visible": False, "label_text": "", "confidence": 0.9,
        }],
    }
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "confirmed"


def test_dedicated_precheck_marks_material_identified_bottle_as_reagent():
    facts = {
        "items": [item("大容量塑料瓶", "container", "", source="structured_fact",
                       category="其他仪器")],
        "reagent_checks": [{
            "item_id": "大容量塑料瓶", "check_type": "label", "source": "label_precheck",
            "label_status": "missing", "label_check_complete": True, "label_region_visible": True,
            "ghs_visible": False, "label_text": "", "confidence": 0.99,
        }],
    }
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "confirmed"


def test_reagent_precheck_does_not_mark_glassware_as_reagent():
    facts = {
        "items": [item("beaker", "container", "烧杯", source="vlm", category="玻璃器皿")],
        "reagent_checks": [{
            "item_id": "beaker", "check_type": "label", "source": "label_precheck",
            "label_status": "missing", "label_check_complete": True, "label_region_visible": True,
            "ghs_visible": False, "label_text": "", "confidence": 0.9,
        }],
    }
    assert evaluate_risk(facts) == []


def test_readable_label_is_not_reported_as_missing():
    facts = {"items": [item("bottle", "reagent_container", "乙醇", source="ocr_label",
                            label_status="present", label_check_complete=True,
                            ghs_visible=True, label_text="Ethanol")]}
    assert evaluate_risk(facts) == []


def test_inventory_hit_alone_does_not_prove_missing_label():
    facts = {
        "items": [item("bottle", "reagent_container", "乙醇", source="yolo", inventory_id="inv1")],
        "inventory": [{"item_id": "inv1", "name": "乙醇", "hazard_class": "flammable"}],
    }
    assert evaluate_risk(facts) == []


def test_open_corrosive_reagent_near_people_is_high():
    facts = {"items": [item("bottle", "reagent_container", "盐酸", source="ocr_label",
                            hazard_class="acid", open=True, near_people=True)]}
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "confirmed"
    assert finding["rule_id"] == "RR-REAGENT-OPEN-001"
    assert finding["severity"] == "high"


def test_reagent_and_food_same_storage_is_confirmed():
    facts = {"items": [
        item("bottle", "reagent_container", "乙醇", source="inventory", storage="柜A"),
        item("food", "drink", "咖啡", storage="柜A"),
    ]}
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "confirmed"
    assert finding["rule_id"] == "RR-REAGENT-COSTORAGE-001"


def test_reagent_on_floor_blocking_path_is_high():
    facts = {"items": [item("bottle", "reagent_container", "乙醇", source="reagent_precheck",
                            on_floor=True, in_aisle=True, blocks_path=True)]}
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "confirmed"
    assert finding["rule_id"] == "RR-REAGENT-PLACEMENT-001"
    assert finding["severity"] == "high"


def test_reagent_on_floor_without_path_impact_is_uncertain():
    facts = {"items": [item("bucket", "reagent_container", "塑料桶", source="reagent_precheck",
                            on_floor=True, in_aisle=False, blocks_path=False)]}
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


@pytest.mark.parametrize("observation", [
    {"reflection_only": True},
    {"appearance": "shadow"},
    {"appearance": "floor_texture"},
])
def test_spill_reflection_shadow_and_texture_are_rejected(observation):
    facts = {"spills": [{"id": "s1", "kind": "liquid", "confidence": 0.95,
                         "liquid_visible": True, "bounded": True, **observation}]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "rejected"


@pytest.mark.parametrize("missing", ["bounded", "reflection_only"])
def test_spill_missing_boundary_or_reflection_check_is_uncertain(missing):
    row = {"id": "s1", "kind": "liquid", "confidence": 0.95,
           "liquid_visible": True, "bounded": True, "reflection_only": False}
    row.pop(missing)
    assert only(evaluate_risk({"spills": [row]}), "spill_or_obstruction")["status"] == "uncertain"


@pytest.mark.parametrize("in_walkway,expected", [(False, "medium"), (True, "high")])
def test_spill_confirmed_with_severity(in_walkway, expected):
    facts = {"spills": [{
        "id": "s1", "kind": "liquid", "confidence": 0.95, "location": "地面",
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "in_walkway": in_walkway,
    }]}
    finding = only(evaluate_risk(facts), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == expected


def test_contained_liquid_without_leak_is_rejected():
    facts = {"spills": [{
        "id": "s1", "kind": "liquid", "confidence": 0.95,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "contained": True, "leaking": False,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "rejected"


def test_powder_description_conflicts_with_liquid_spill():
    facts = {"spills": [{
        "id": "s1", "kind": "spill", "confidence": 0.8, "evidence": "白色粉末状物质",
        "liquid_visible": True, "bounded": True, "reflection_only": False,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_clothing_stain_is_not_a_liquid_spill():
    facts = {"spills": [{
        "id": "s1", "kind": "spill", "location": "实验服上", "confidence": 0.8,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "contained": False, "leaking": False,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "rejected"


def test_clothing_stain_kind_is_rejected_even_without_location_cue():
    facts = {"spills": [{
        "id": "s1", "kind": "衣物污渍", "location": "-", "confidence": 0.95,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "rejected"


def test_liquid_spill_story_mentioning_a_lab_coat_is_not_rejected():
    facts = {"spills": [{
        "id": "s1", "kind": "spill", "location": "实验台面", "confidence": 0.95,
        "evidence": "倾倒的烧杯流出液体，部分溅到旁边挂着的实验服",
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "contained": False, "leaking": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "confirmed"


def test_broken_glass_observation_with_bounded_liquid_stays_confirmed():
    facts = {"spills": [{
        "id": "s1", "kind": "broken glass", "location": "central-right", "confidence": 0.99,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "contained": False, "leaking": False, "in_walkway": False,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "confirmed"


def test_leaking_broken_bottle_spill_stays_high_confirmed():
    facts = {"spills": [{
        "id": "s1", "kind": "破碎玻璃瓶", "location": "地面中央偏左", "confidence": 0.99,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "contained": False, "leaking": True, "in_walkway": True,
    }]}
    finding = only(evaluate_risk(facts), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"


def test_isolated_maintenance_with_warning_is_rejected():
    facts = {"spills": [{
        "id": "s1", "kind": "liquid", "confidence": 0.95,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "maintenance": True, "isolated": True, "warning_sign": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "rejected"


def test_obstruction_blocking_exit_is_high():
    facts = {"items": [item("box", "other", "纸箱")], "obstructions": [{
        "id": "box", "kind": "纸箱", "confidence": 0.95,
        "obstructs": True, "blocks_exit": True,
    }]}
    finding = only(evaluate_risk(facts), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"


def test_obstruction_without_path_impact_is_uncertain():
    facts = {"items": [item("box", "other", "纸箱")], "obstructions": [{
        "id": "box", "kind": "纸箱", "confidence": 0.95, "obstructs": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_uncorroborated_box_obstruction_is_uncertain():
    facts = {"obstructions": [{
        "id": "box1", "kind": "纸箱", "confidence": 0.99,
        "obstructs": True, "in_walkway": True, "blocks_path": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_dedicated_obstruction_precheck_is_independent_corroboration():
    facts = {"scene_description": "两侧金属桌子之间的通道", "obstructions": [{
        "id": "cart", "kind": "推车", "confidence": 0.99, "source": "obstruction_precheck",
        "obstructs": True, "in_walkway": True, "blocks_path": True,
    }]}
    finding = only(evaluate_risk(facts), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert "独立障碍物专项预检" in finding["evidence"]


def test_wall_corner_storage_blocks_obstruction_confirmation():
    facts = {
        "scene_description": "走廊角落放有桶和折叠凳，走道畅通",
        "items": [item("stool", "other", "折叠凳", location="墙角")],
        "obstructions": [{
            "id": "stool", "kind": "凳子", "confidence": 0.99, "source": "obstruction_precheck",
            "obstructs": True, "in_walkway": True, "blocks_path": True,
        }],
    }
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_bottle_is_not_a_path_obstruction_candidate():
    facts = {"items": [item("bottle", "container", "玻璃瓶")], "obstructions": [{
        "id": "bottle", "kind": "玻璃瓶", "confidence": 0.99,
        "obstructs": True, "in_walkway": True, "blocks_path": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "rejected"


def test_in_walkway_flag_alone_does_not_confirm_without_route_blocking_evidence():
    facts = {
        "items": [item("box", "other", "纸箱", location="右侧工作台")],
        "obstructions": [{
            "id": "box", "kind": "纸箱", "location": "右侧工作台", "confidence": 1.0,
            "source": "obstruction_precheck", "obstructs": True, "in_walkway": True,
            "blocks_path": False, "blocks_exit": False,
        }],
    }
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_dedicated_row_location_cannot_corroborate_itself():
    facts = {
        "scene_description": "实验室中央有一个黄色主体配红色盖子的设备。",
        "items": [item("respirator", "安全与应急", "防毒面具", location="中心")],
        "obstructions": [{
            "id": "1", "kind": "仪器箱", "location": "化学实验室门口", "confidence": 1.0,
            "source": "obstruction_precheck", "obstructs": True,
            "in_walkway": True, "blocks_path": True, "blocks_exit": False,
        }],
    }
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_wall_located_dedicated_row_stays_uncertain_even_if_scene_mentions_a_path():
    facts = {
        "scene_description": "实验室墙边有一张折叠凳，房间另一侧是通道。",
        "items": [item("stool", "other", "折叠凳", location="墙角")],
        "obstructions": [{
            "id": "stool", "kind": "凳子", "location": "墙角", "confidence": 0.99,
            "source": "obstruction_precheck", "obstructs": True,
            "in_walkway": True, "blocks_path": True, "blocks_exit": False,
        }],
    }
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_context_path_word_and_matched_object_confirm_without_blocking_flag():
    facts = {
        "scene_description": "实验室走廊中有几个纸箱。",
        "items": [item("boxes", "other", "纸箱", location="右侧墙角")],
        "obstructions": [{
            "id": "box1", "kind": "纸箱", "location": "右侧墙壁旁", "confidence": 1.0,
            "source": "obstruction_precheck", "obstructs": True, "in_walkway": True,
            "blocks_path": False, "blocks_exit": False,
        }],
    }
    finding = only(evaluate_risk(facts), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "medium"


def test_trusted_chemical_equality_propagates_verified_identity():
    facts = heat_fuel_facts()
    facts["items"][1].update({
        "name": "未确认试剂", "hazard_class": "", "identity_source": "vlm_unconfirmed",
    })
    facts["items"].append(item("reference", "reagent_container", "乙醇", source="inventory",
                               hazard_class="flammable", inventory_id="inv1"))
    facts["inventory"] = [{"item_id": "inv1", "name": "乙醇", "hazard_class": "flammable"}]
    facts["chemical_equalities"] = [{
        "left_id": "fuel", "right_id": "reference", "equal": True,
        "source": "manual", "confidence": 0.95,
    }]
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


def test_untrusted_chemical_equality_does_not_confirm_identity():
    facts = heat_fuel_facts()
    facts["items"][1].update({
        "name": "未确认试剂", "hazard_class": "", "identity_source": "vlm_unconfirmed",
    })
    facts["items"].append(item("reference", "reagent_container", "乙醇", source="inventory",
                               hazard_class="flammable", inventory_id="inv1"))
    facts["inventory"] = [{"item_id": "inv1", "name": "乙醇", "hazard_class": "flammable"}]
    facts["chemical_equalities"] = [{
        "left_id": "fuel", "right_id": "reference", "equal": True,
        "source": "vlm", "confidence": 0.95,
    }]
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "uncertain"


def test_label_missing_with_unknown_ghs_visibility_is_uncertain():
    facts = reagent_label_facts(ghs_visible=None)
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


def test_contained_liquid_with_unknown_leak_status_is_uncertain():
    facts = {"spills": [{
        "id": "s1", "kind": "liquid", "confidence": 0.95,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "contained": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "uncertain"


def test_open_heated_vessel_is_not_dismissed_as_normal_heating():
    facts = heat_fuel_facts(being_heated=True, reaction_vessel=True, open=True)
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


@pytest.mark.parametrize("kind,category,name", [
    ("饮料", "食品", "珍珠奶茶"),
    ("其他仪器", "其他仪器", "不锈钢保温杯"),
    ("drink", "other", "water cup"),
    ("food/drink/beverage", "其他仪器", ""),
])
def test_food_chinese_and_container_names_are_structured_food_facts(kind, category, name):
    facts = {
        "scene_zone": "wet_lab",
        "items": [item("food", kind, name, category=category)],
    }
    assert only(evaluate_risk(facts), "food_or_drink")["status"] == "confirmed"


def test_combustible_plastic_touching_active_heat_is_confirmed():
    facts = heat_fuel_facts()
    facts["items"][1] = item(
        "fuel", "plastic", "塑料量筒", material="plastic", hazard_class="combustible",
        identity_source="structured_fact", location="热源旁",
    )
    facts["relations"] = [relation(
        None, distance_verified=True, touching=True, directly_adjacent=True,
    )]
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"
    assert "直接接触/紧贴" in finding["evidence"]


def test_untrusted_combustible_material_claim_remains_uncertain():
    facts = heat_fuel_facts()
    facts["items"][1] = item(
        "fuel", "plastic", "塑料量筒", material="plastic", source="vlm",
        location="热源旁",
    )
    facts["relations"] = [relation(None, distance_verified=True, touching=True)]
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "uncertain"


def test_chinese_obstruction_kind_is_confirmed():
    facts = {"items": [item("box", "other", "纸箱")], "obstructions": [{
        "id": "纸箱", "kind": "障碍物", "confidence": 0.9,
        "obstructs": True, "in_walkway": True, "blocks_path": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "confirmed"


def test_obstruction_field_overrides_object_kind():
    facts = {"items": [item("cable", "other", "电缆")], "obstructions": [{
        "id": "cable", "kind": "电缆", "confidence": 0.99,
        "obstructs": True, "in_walkway": True, "blocks_path": True,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "confirmed"


def test_heat_active_is_extracted_only_from_direct_observation_cues():
    facts = heat_fuel_facts()
    facts["items"][0].pop("active")
    facts["items"][0]["evidence"] = "点燃的火焰"
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"
    facts["items"][0]["evidence"] = "酒精灯未点燃，面板全暗"
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "rejected"


def test_chinese_liquid_leak_kind_is_confirmed():
    facts = {"spills": [{
        "id": "s1", "kind": "液体泄漏", "confidence": 0.9,
        "liquid_visible": True, "bounded": True, "reflection_only": False,
    }]}
    assert only(evaluate_risk(facts), "spill_or_obstruction")["status"] == "confirmed"


def test_chinese_hazard_and_inventory_source_aliases_are_normalized():
    facts = heat_fuel_facts(hazard_class="易燃", identity_source="库存", source="库存")
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


def test_engine_is_deterministic_and_does_not_mutate_facts():
    facts = heat_fuel_facts()
    before = deepcopy(facts)
    first = evaluate_risk(facts)
    second = evaluate_risk(facts)
    assert first == second
    assert facts == before


def test_reagent_precheck_links_object_name_stored_only_in_id():
    facts = {
        "items": [item("棕色瓶子", "container", "", source="vlm", category="其他仪器")],
        "reagent_checks": [{
            "item_id": "棕色瓶子", "check_type": "label", "source": "label_precheck",
            "label_status": "present", "label_check_complete": True, "label_region_visible": True,
            "ghs_visible": False, "label_text": "标签内容无法辨认", "confidence": 0.99,
        }],
    }
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "confirmed"
    assert finding["rule_id"] == "RR-REAGENT-LABEL-001"
    assert "无法辨认" in finding["evidence"]


def test_reagent_missing_label_links_transparent_bottle_id():
    facts = {
        "items": [item("透明瓶子", "container", "", source="vlm", category="其他仪器")],
        "reagent_checks": [{
            "item_id": "透明瓶子", "check_type": "label", "source": "label_precheck",
            "label_status": "missing", "label_check_complete": True, "label_region_visible": True,
            "ghs_visible": False, "label_text": "", "confidence": 0.99,
        }],
    }
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "confirmed"


def test_direct_contact_supplies_zero_distance_and_no_barrier():
    facts = heat_fuel_facts()
    facts["relations"] = [relation(
        None, distance_verified=False, touching=True,
    )]
    facts["relations"][0].pop("protective_barrier")
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "confirmed"
    relation_fact = next(row for row in finding["evidence_chain"] if row["fact"] == "距离与空间关系")
    assert relation_fact["value"]["distance_cm"] == 0
    assert relation_fact["value"]["protective_barrier"] is False
    assert relation_fact["value"]["contact_inferred_distance"] is True


def test_structured_flammable_claim_without_readable_label_is_uncertain():
    facts = heat_fuel_facts(
        name="圆底烧瓶", hazard_class="flammable", identity_source="structured_fact",
        label_text="",
    )
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "uncertain"
    assert "可读标签" in finding["uncertainty"]


def test_obvious_paper_is_normalized_to_combustible_without_liquid_label():
    facts = heat_fuel_facts(
        name="卫生纸卷", hazard_class="flammable", identity_source="structured_fact",
        material="paper", label_text="",
    )
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "confirmed"
    identity = next(row for row in finding["evidence_chain"] if row["fact"] == "化学身份")
    assert identity["value"]["hazard_class"] == "combustible"


def test_lit_candle_id_is_heat_and_touching_paper_is_confirmed():
    facts = {
        "items": [
            item("点燃的蜡烛", "其他仪器", "", source="structured_fact", location="台面"),
            item("纸巾", "其他仪器", "纸巾", source="structured_fact", location="台面"),
        ],
        "relations": [{
            "left_id": "点燃的蜡烛", "right_id": "纸巾", "distance_cm": 0,
            "distance_verified": True, "same_surface": True, "protective_barrier": False,
            "touching": True, "confidence": 0.95,
        }],
    }
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"


def test_boolean_confidence_is_normalized_to_minimum_clear_confidence():
    facts = {"items": [item("box", "other", "纸箱")], "obstructions": [{
        "id": "box", "kind": "纸箱", "confidence": True,
        "obstructs": True, "in_walkway": True, "blocks_path": True,
    }]}
    finding = only(evaluate_risk(facts), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert finding["confidence"] == 0.8


def test_duplicate_relation_prefers_more_complete_fact():
    facts = heat_fuel_facts()
    facts["relations"] = [
        relation(30, protective_barrier=None),
        relation(30, protective_barrier=False, touching=False, directly_adjacent=False),
    ]
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


def test_generic_followup_heat_id_links_to_single_specific_heat():
    facts = {
        "items": [
            item("点燃的蜡烛", "其他仪器", "点燃的蜡烛", source="structured_fact"),
            item("热源", "heat_source", "热源", active=True, source="structured_fact"),
            item("纸巾", "其他仪器", "纸巾", source="structured_fact"),
        ],
        "relations": [{
            "left_id": "热源", "right_id": "纸巾", "distance_cm": 0,
            "distance_verified": True, "same_surface": True, "protective_barrier": False,
            "touching": True, "confidence": 0.99,
        }],
    }
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


def test_generic_duplicate_heat_supplies_missing_active_state():
    facts = {
        "items": [
            item("heat-1", "heat_source", "加热板", location="底部中央", source="structured_fact"),
            item("heat_source", "heat_source", "加热板", active=True, location="底部中央", source="structured_fact"),
            item("plastic", "combustible", "塑料量筒", source="structured_fact"),
        ],
        "relations": [{
            "left_id": "heat_source", "right_id": "plastic", "distance_cm": 15,
            "distance_verified": True, "same_surface": True, "protective_barrier": False,
            "confidence": 0.9,
        }],
    }
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


def test_invalid_facts_type_is_rejected():
    with pytest.raises(TypeError):
        evaluate_risk([])


def test_reagent_label_conflict_is_uncertain_not_last_wins():
    facts = reagent_label_facts(label_status="present", label_text="Ethanol")
    facts["reagent_checks"].append({
        **facts["reagent_checks"][0], "label_status": "missing", "label_text": "",
        "confidence": 1.0,
    })
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "uncertain"
    assert "冲突" in finding["uncertainty"]


def test_reagent_label_conflict_present_vs_missing_detached():
    """Slash-combined statuses must participate in the conflict gate (risk_068)."""
    from risk_rules import _link_reagent_checks

    for missing_status in ("missing/detached", "detached/missing"):
        facts = reagent_label_facts(
            label_status="present", label_text="Ethanol", ghs_visible=True, confidence=0.99,
        )
        facts["reagent_checks"].append({
            **facts["reagent_checks"][0], "label_status": missing_status,
            "label_text": "", "ghs_visible": False, "confidence": 1.0,
        })
        linked = _link_reagent_checks(normalize_item_rows(facts["items"]), facts["reagent_checks"])
        assert linked[0]["label_check_conflict"] is True
        assert linked[0]["label_status"] == "conflict"
        finding = only(evaluate_risk(facts), "reagent_management")
        assert finding["status"] == "uncertain"
        assert "冲突" in finding["uncertainty"]


_UNCONFIRMED_LABEL_ENV = "SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION"


def _unconfirmed_label_facts(**check_overrides):
    check = {
        "item_id": "bottle", "check_type": "label", "source": "label_precheck",
        "confidence": 0.8, "label_status": "illegible", "label_check_complete": True,
        "label_region_visible": True, "ghs_visible": False, "label_text": "",
    }
    check.update(check_overrides)
    return {
        "items": [item(
            "bottle", "reagent", "未确认试剂", confidence=0.8, source="vlm_unconfirmed",
            evidence="棕色瓶子，蓝色盖子，白色标签", location="试剂柜",
        )],
        "reagent_checks": [check],
    }


def test_unconfirmed_reagent_label_exemption_default_off(monkeypatch):
    monkeypatch.delenv(_UNCONFIRMED_LABEL_ENV, raising=False)
    finding = only(evaluate_risk(_unconfirmed_label_facts()), "reagent_management")
    assert finding["rule_id"] == "RR-REAGENT-LABEL-001"
    assert finding["status"] == "uncertain"
    assert "身份未确认" in finding["evidence"]

    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "0")
    assert only(evaluate_risk(_unconfirmed_label_facts()), "reagent_management")["status"] == "uncertain"


@pytest.mark.parametrize("overrides", [
    {"label_status": "illegible"},
    {"label_status": "missing/detached"},
    {"label_status": "illegible", "label_check_complete": False, "all_sides_checked": True},
])
def test_unconfirmed_reagent_label_exemption_on_only_when_all_conditions_met(monkeypatch, overrides):
    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "1")
    finding = only(evaluate_risk(_unconfirmed_label_facts(**overrides)), "reagent_management")
    assert finding["rule_id"] == "RR-REAGENT-LABEL-001"
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "medium"


@pytest.mark.parametrize("overrides", [
    {"source": "manual"},
    {"source": "vlm", "check_type": "label"},
    {"source": "vlm", "check_type": "comment"},
])
def test_unconfirmed_reagent_label_exemption_requires_trusted_label_precheck(monkeypatch, overrides):
    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "1")
    finding = only(evaluate_risk(_unconfirmed_label_facts(**overrides)), "reagent_management")
    assert finding["status"] == "uncertain"


@pytest.mark.parametrize("overrides", [
    {"label_check_complete": False},
    {"label_region_visible": False},
    {"ghs_visible": True},
    {"ghs_visible": None},
    {"confidence": 0.69},
])
def test_unconfirmed_reagent_label_exemption_requires_each_completeness_condition(monkeypatch, overrides):
    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "1")
    finding = only(evaluate_risk(_unconfirmed_label_facts(**overrides)), "reagent_management")
    assert finding["status"] == "uncertain"


@pytest.mark.parametrize("evidence", [
    "烧杯内透明液体，标签模糊",
    "量筒内透明液体，标签模糊",
    "洗瓶，标签模糊",
    "喷雾瓶，标签模糊",
    "酒精喷壶，标签模糊",
    "塑料桶，标签模糊",
])
def test_unconfirmed_reagent_label_exemption_rejects_weak_or_fuel_like_containers(monkeypatch, evidence):
    from risk_rules import _fuel_like_container, _reagent_container_evidence

    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "1")
    facts = _unconfirmed_label_facts()
    facts["items"][0]["evidence"] = evidence
    facts["items"][0]["observation"] = evidence
    if any(cue in evidence for cue in ("烧杯", "量筒", "洗瓶")):
        assert _reagent_container_evidence(facts["items"][0]) is False
    else:
        assert _reagent_container_evidence(facts["items"][0]) is True
        assert _fuel_like_container(facts["items"][0]) is True
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


@pytest.mark.parametrize("state_fields", [
    {"open": True},
    {"sealed": False},
    {"container_state": "open"},
])
def test_unconfirmed_open_reagent_is_uncertain_not_swallowed(monkeypatch, state_fields):
    monkeypatch.delenv(_UNCONFIRMED_LABEL_ENV, raising=False)
    facts = _unconfirmed_label_facts(label_status="present", label_text="")
    facts["items"][0].update(state_fields)
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["rule_id"] == "RR-REAGENT-OPEN-001"
    assert finding["status"] == "uncertain"
    assert finding["matched_rule_ids"] == ["RR-REAGENT-OPEN-001"]
    assert "身份未确认" in finding["evidence"]


@pytest.mark.parametrize("overrides", [
    {"label_check_complete": False},
    {"label_region_visible": False},
    {"ghs_visible": True},
    {"confidence": 0.69},
])
def test_unconfirmed_open_reagent_stays_uncertain_when_narrow_exemption_conditions_fail(
    monkeypatch, overrides,
):
    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "1")
    facts = _unconfirmed_label_facts(**overrides)
    facts["items"][0]["open"] = True
    findings = evaluate_risk(facts)
    assert not any(row["status"] == "confirmed" for row in findings)
    finding = only(findings, "reagent_management")
    assert finding["status"] == "uncertain"
    assert "RR-REAGENT-OPEN-001" in finding["matched_rule_ids"]


def test_unconfirmed_open_reagent_emits_narrow_exempt_confirmed_label_when_conditions_met(monkeypatch):
    facts = _unconfirmed_label_facts()
    facts["items"][0]["open"] = True

    monkeypatch.delenv(_UNCONFIRMED_LABEL_ENV, raising=False)
    off = only(evaluate_risk(facts), "reagent_management")
    assert off["rule_id"] == "RR-REAGENT-LABEL-001"
    assert off["status"] == "uncertain"
    assert set(off["matched_rule_ids"]) == {"RR-REAGENT-LABEL-001", "RR-REAGENT-OPEN-001"}

    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "1")
    on = only(evaluate_risk(facts), "reagent_management")
    assert on["rule_id"] == "RR-REAGENT-LABEL-001"
    assert on["status"] == "confirmed"
    assert set(on["matched_rule_ids"]) == {"RR-REAGENT-LABEL-001", "RR-REAGENT-OPEN-001"}


def test_unconfirmed_open_reagent_does_not_expand_placement_or_storage(monkeypatch):
    monkeypatch.delenv(_UNCONFIRMED_LABEL_ENV, raising=False)
    facts = _unconfirmed_label_facts(label_status="present", label_text="")
    facts["items"][0].update(
        open=True, on_floor=True, in_aisle=True, placement="aisle", storage="柜A",
    )
    facts["items"].append(item("food", "drink", "饮料", storage="柜A", confidence=0.95, evidence="饮料"))
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["rule_id"] == "RR-REAGENT-OPEN-001"
    assert finding["status"] == "uncertain"
    assert finding["matched_rule_ids"] == ["RR-REAGENT-OPEN-001"]


def test_unconfirmed_reagent_label_exemption_does_not_bypass_conflict_gate(monkeypatch):
    monkeypatch.setenv(_UNCONFIRMED_LABEL_ENV, "1")
    facts = _unconfirmed_label_facts(
        label_status="present", label_text="Ethanol", ghs_visible=True, confidence=0.99,
    )
    facts["reagent_checks"].append({
        **facts["reagent_checks"][0], "label_status": "missing/detached",
        "label_text": "", "ghs_visible": False, "confidence": 1.0,
    })
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "uncertain"
    assert "冲突" in finding["uncertainty"]


def test_orphan_adoption_does_not_treat_slash_positive_as_negative():
    from risk_rules import _adopt_orphan_reagent_checks

    rows = [
        {"item_id": "bottle_1", "source": "label_precheck", "check_type": "label",
         "label_status": "present/readable", "label_text": "Ethanol", "confidence": 0.9,
         "placement": "shelf"},
        {"item_id": "bottle_1", "source": "label_precheck", "check_type": "label",
         "label_status": "missing/detached", "label_text": "", "ghs_visible": False,
         "confidence": 1.0, "placement": "shelf"},
    ]
    assert _adopt_orphan_reagent_checks([], rows) == []


def test_orphan_adoption_still_accepts_negative_slash_status():
    from risk_rules import _adopt_orphan_reagent_checks

    rows = [
        {"item_id": "bottle_1", "source": "label_precheck", "check_type": "label",
         "label_status": "missing/detached", "label_text": "", "ghs_visible": False,
         "confidence": 1.0, "placement": "shelf"},
    ]
    out = _adopt_orphan_reagent_checks([], rows)
    assert len(out) == 1 and out[0]["id"] == "bottle_1"
    assert out[0]["label_status"] == "missing/detached"


def test_spatial_ghs_blocks_missing_label_confirmation():
    facts = reagent_label_facts()
    facts["items"][0]["bbox_xyxy"] = [10, 10, 100, 100]
    facts["items"].append(item(
        "ghs", "other", "警告标志", confidence=0.99, location="瓶子中部",
        evidence="红色菱形 GHS 象形标志", bbox_xyxy=[40, 40, 60, 60],
    ))
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


def test_container_observation_ghs_blocks_missing_label_confirmation():
    facts = reagent_label_facts()
    facts["items"][0]["evidence"] = "透明玻璃瓶，瓶底有红色菱形 GHS 象形标志"
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


def test_flammable_risk_merges_label_only_reagent_candidate_to_uncertain():
    facts = heat_fuel_facts()
    facts["reagent_checks"] = [{
        "item_id": "fuel", "check_type": "label", "source": "label_precheck",
        "label_status": "missing", "label_check_complete": True,
        "label_region_visible": True, "ghs_visible": False, "label_text": "",
        "confidence": 0.99,
    }]
    findings = evaluate_risk(facts)
    assert only(findings, "flammable_near_heat")["status"] == "confirmed"
    assert only(findings, "reagent_management")["status"] == "uncertain"


def test_label_region_invisible_keeps_missing_label_uncertain():
    facts = reagent_label_facts(label_region_visible=False)
    finding = only(evaluate_risk(facts), "reagent_management")
    assert finding["status"] == "uncertain"
    assert "标签区域" in finding["uncertainty"]


def test_rechecked_missing_detached_alias_can_confirm():
    facts = reagent_label_facts(label_status="missing/detached", label_region_visible=False)
    facts["reagent_rechecked"] = True
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "confirmed"


@pytest.mark.parametrize("task_type", [
    "data_recording", "microscope_observation", "discussion", "chemical_handling", "unknown",
])
def test_lab_eye_protection_is_required_across_task_types(task_type):
    facts = {"scene_zone": "wet_lab", "ppe_checks": [{
        "person_id": "p1", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": False, "coat": True,
        "task_type": task_type, "chemical_handling": False, "confidence": 0.95,
    }]}
    expected = "confirmed" if task_type == "chemical_handling" else "uncertain"
    assert only(evaluate_risk(facts), "ppe_missing")["status"] == expected


def test_nonchemical_gloves_only_missing_is_rejected():
    facts = {"scene_zone": "wet_lab", "ppe_checks": [{
        "person_id": "p1", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": True, "gloves": False, "coat": True,
        "task_type": "data_recording", "chemical_handling": False, "confidence": 0.95,
    }]}
    assert only(evaluate_risk(facts), "ppe_missing")["status"] == "rejected"


def test_lab_coat_missing_is_confirmed_in_lab_zone_without_chemical_task():
    facts = {"scene_zone": "wet_lab", "ppe_checks": [{
        "person_id": "p1", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": True, "gloves": True, "coat": False,
        "task_type": "discussion", "chemical_handling": False, "confidence": 0.95,
    }]}
    finding = only(evaluate_risk(facts), "ppe_missing")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "medium"


def test_ppe_zoom_source_confirms_lab_eye_missing():
    facts = {"scene_zone": "wet_lab", "ppe_checks": [{
        "person_id": "ppe_zoom", "visible": True, "face_visible": True,
        "hands_visible": False, "body_visible": False,
        "goggles": False, "gloves": None, "coat": None,
        "task_type": "lab_presence", "chemical_handling": False,
        "confidence": 0.85, "check_type": "ppe", "source": "ppe_zoom",
    }]}
    finding = only(evaluate_risk(facts), "ppe_missing")
    assert finding["status"] == "warning"
    assert finding["evidence_chain"][0]["source"] == "ppe_zoom"


def test_visible_hands_operation_confirms_missing_gloves_without_face():
    facts = {
        "scene_zone": "wet_lab", "scene_description": "一些玻璃器皿正在被手部操作",
        "ppe_checks": [{
            "person_id": "p1", "visible": True, "face_visible": False,
            "hands_visible": True, "body_visible": False,
            "goggles": None, "gloves": False, "coat": None,
            "task_type": "chemical_handling", "confidence": 0.9,
            "check_type": "ppe", "source": "ppe_precheck",
        }],
    }
    assert only(evaluate_risk(facts), "ppe_missing")["status"] == "confirmed"


def test_chemical_task_with_visible_bare_hands_confirms_missing_gloves():
    facts = {"scene_zone": "wet_lab", "ppe_checks": [{
        "person_id": "p1", "visible": True, "face_visible": False,
        "hands_visible": True, "body_visible": False,
        "goggles": None, "gloves": False, "coat": None,
        "task_type": "chemical_handling", "confidence": 0.9,
        "check_type": "ppe", "source": "ppe_precheck",
    }]}
    assert only(evaluate_risk(facts), "ppe_missing")["status"] == "confirmed"


def test_food_container_alias_normalizes_kind():
    rows = normalize_item_rows([item("cup", "其他仪器", "饮料杯", category="其他仪器")])
    assert rows[0]["kind"] == "drink"
    assert rows[0]["is_drink"] is True
    facts = {"scene_zone": "wet_lab", "items": rows}
    assert only(evaluate_risk(facts), "food_or_drink")["status"] == "confirmed"


def test_flammable_liquid_hazard_prefix_and_readable_label_are_normalized():
    facts = heat_fuel_facts(
        name="乙醇", hazard_class="易燃液体", identity_source="structured_fact",
        label_text="Ethanol 99.5%",
    )
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


def test_structured_paper_evidence_is_combustible_near_heat():
    facts = heat_fuel_facts()
    facts["items"][1] = item(
        "fuel", "other", "文件", evidence="叠放的纸张", material="paper",
        hazard_class="combustible", identity_source="structured_fact",
    )
    facts["relations"] = [relation(None, distance_verified=True, touching=True)]
    assert only(evaluate_risk(facts), "flammable_near_heat")["status"] == "confirmed"


def test_illegible_label_without_visible_label_evidence_stays_uncertain():
    facts = reagent_label_facts(label_status="illegible")
    facts["items"][0]["evidence"] = "透明圆柱形容器，内有液体"
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "uncertain"


def test_material_evidence_marks_small_glass_cup_for_open_reagent_rule():
    facts = {
        "items": [item("cup", "container", "小玻璃杯", source="structured_fact",
                       evidence="透明玻璃材质，圆柱杯身")],
        "reagent_checks": [{
            "item_id": "cup", "check_type": "label", "source": "label_precheck",
            "label_status": "unknown", "label_check_complete": False,
            "label_region_visible": False, "ghs_visible": False,
            "open": False, "sealed": False, "confidence": 0.99,
        }],
    }
    assert only(evaluate_risk(facts), "reagent_management")["status"] == "confirmed"


# ---------------------------------------------------------------------------
# FN 修复 1：孤立 label_precheck 行兜底（恢复路径自造 id 挂不上 item）
# ---------------------------------------------------------------------------

def orphan_reagent_facts(**overrides):
    checks = [
        {"item_id": "bottle_1", "check_type": "label", "source": "label_precheck",
         "label_status": "missing", "label_check_complete": True,
         "label_region_visible": True, "ghs_visible": False, "label_text": "",
         "placement": "shelf", "sealed": True, "confidence": 1.0},
        {"item_id": "bottle_2", "check_type": "label", "source": "label_precheck",
         "label_status": "illegible", "label_check_complete": True,
         "label_region_visible": True, "ghs_visible": False, "label_text": "",
         "placement": "shelf", "sealed": True, "confidence": 1.0},
    ]
    for target, patch in overrides.items():
        checks[int(target.rsplit("_", 1)[-1]) - 1].update(patch)
    return {
        "items": [item("inst_1", "其他仪器", "棕色玻璃瓶", source="structured_fact")],
        "reagent_checks": checks,
    }


def test_orphan_label_precheck_row_confirms_missing_label():
    findings = evaluate_risk(orphan_reagent_facts())
    rows = [row for row in findings if row["risk_type"] == "reagent_management"]
    confirmed = [row for row in rows if row["status"] == "confirmed"]
    assert confirmed, rows
    assert confirmed[0]["rule_id"] == "RR-REAGENT-LABEL-001"
    assert any(
        entry["fact"] == "逐容器标签预检查"
        and entry["value"].get("label_status") == "missing"
        for entry in confirmed[0]["evidence_chain"]
    )


def test_orphan_label_row_with_visible_ghs_stays_uncertain():
    facts = orphan_reagent_facts(bottle_1={"ghs_visible": True})
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert not [row for row in rows if row["status"] == "confirmed"]


def test_orphan_label_row_incomplete_visible_shelf_confirms():
    facts = orphan_reagent_facts(bottle_1={"label_check_complete": False},
                                bottle_2={"label_check_complete": False})
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert [row for row in rows if row["status"] == "confirmed"]


def test_orphan_label_row_region_not_visible_stays_uncertain():
    facts = orphan_reagent_facts(bottle_1={"label_region_visible": False})
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert not [row for row in rows if row["status"] == "confirmed"]


def test_orphan_label_row_low_confidence_stays_uncertain():
    facts = orphan_reagent_facts(bottle_1={"confidence": 0.5},
                                bottle_2={"confidence": 0.5})
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert not [row for row in rows if row["status"] == "confirmed"]


def test_orphan_label_row_untrusted_source_is_not_adopted():
    facts = orphan_reagent_facts(bottle_1={"source": "vlm"}, bottle_2={"source": "vlm"})
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert rows == []


def test_orphan_label_row_outside_reagent_storage_is_not_adopted():
    facts = orphan_reagent_facts(bottle_1={"placement": "in_rack"}, bottle_2={"placement": "in_rack"})
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert rows == []


def test_orphan_positive_label_rows_are_not_adopted():
    facts = orphan_reagent_facts(
        bottle_1={"label_status": "present"}, bottle_2={"label_status": "present"},
    )
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert rows == []


def test_orphan_conflicting_label_group_is_not_adopted():
    facts = orphan_reagent_facts()
    facts["reagent_checks"].append({
        "item_id": "bottle_1", "check_type": "label", "source": "label_precheck",
        "label_status": "present", "label_text": "Ethanol", "confidence": 1.0,
    })
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert not [row for row in rows if row["status"] == "confirmed"]


def test_adoption_does_not_duplicate_linked_reagent_findings():
    # 既有挂接路径（check id == item id）行为不变：只有一条 reagent finding。
    facts = reagent_label_facts()
    rows = [row for row in evaluate_risk(facts) if row["risk_type"] == "reagent_management"]
    assert len(rows) == 1
    assert rows[0]["status"] == "confirmed"


# ---------------------------------------------------------------------------
# FN 修复 2：障碍物预检行自身 location 参与路径上下文判定
# ---------------------------------------------------------------------------

def mid_aisle_obstruction_facts(row_location="中间过道"):
    return {
        "scene_description": "试剂架和杂物堆放在房间右侧墙边",
        "items": [item("bags", "other", "编织袋", location="墙边"),
                  item("box_a", "other", "纸箱", location="角落")],
        "obstructions": [{
            "id": "box2", "kind": "纸箱", "location": row_location,
            "source": "obstruction_precheck", "confidence": 1.0,
            "obstructs": True, "in_walkway": True, "blocks_path": True,
        }],
    }


def test_dedicated_precheck_row_location_counts_as_path_context():
    finding = only(evaluate_risk(mid_aisle_obstruction_facts()), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"


def test_dedicated_precheck_accepts_zoudao_synonym():
    finding = only(evaluate_risk(mid_aisle_obstruction_facts(row_location="中间走道")), "spill_or_obstruction")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"


def test_row_location_against_wall_still_blocks_confirmation():
    finding = only(
        evaluate_risk(mid_aisle_obstruction_facts(row_location="靠墙的角落")),
        "spill_or_obstruction",
    )
    assert finding["status"] == "uncertain"


# ---------------------------------------------------------------------------
# FN 修复 5：归一化 bbox 像素级紧邻兜底（关系距离未验证时）
# ---------------------------------------------------------------------------

def flammable_bbox_facts(gap=0.055, barrier=None, active=True):
    return {
        "items": [
            item("heat", "heat_source", "磁力搅拌加热板", active=active,
                 source="structured_fact", location="台面中部",
                 bbox_norm_xyxy=[0.33, 0.12, 0.44, 0.23]),
            item("paper", "other", "卫生纸卷", source="structured_fact",
                 location="台面上", material="纸",
                 bbox_norm_xyxy=[0.44 + gap, 0.08, 0.55 + gap, 0.23]),
        ],
        "relations": [{
            "left_id": "heat", "right_id": "paper", "distance_cm": None,
            "distance_verified": False, "same_surface": True,
            "protective_barrier": barrier, "touching": False,
            "directly_adjacent": False, "confidence": 0.8,
        }],
    }


def test_pixel_adjacent_combustible_confirms_without_reliable_distance():
    finding = only(evaluate_risk(flammable_bbox_facts()), "flammable_near_heat")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"
    assert "像素级紧邻" in finding["evidence"]


def test_far_apart_boxes_do_not_confirm():
    finding = only(evaluate_risk(flammable_bbox_facts(gap=0.35)), "flammable_near_heat")
    assert finding["status"] == "uncertain"
    assert "缺少可靠的非负距离" in finding["uncertainty"]


def test_pixel_adjacency_with_barrier_stays_rejected():
    finding = only(evaluate_risk(flammable_bbox_facts(barrier=True)), "flammable_near_heat")
    assert finding["status"] == "rejected"


def test_pixel_adjacency_requires_active_heat():
    finding = only(evaluate_risk(flammable_bbox_facts(active=False)), "flammable_near_heat")
    assert finding["status"] == "rejected"


def test_pixel_adjacency_requires_missing_distance_fact():
    # 关系里有未验证的具体距离数字时不启用兜底，避免用不可靠数字拒绝。
    facts = flammable_bbox_facts()
    facts["relations"][0]["distance_cm"] = 90
    finding = only(evaluate_risk(facts), "flammable_near_heat")
    assert finding["status"] == "uncertain"


def test_packaging_damage_confirms_only_with_exposed_contents():
    facts = {"package_checks": [{
        "id": "pkg1", "packaging_intact": False, "contents_exposed": True,
        "confidence": 0.95, "location": "台面左侧", "source": "package_precheck",
    }]}
    finding = only(evaluate_risk(facts), "packaging_damage")
    assert finding["status"] == "confirmed"
    assert finding["rule_id"] == "RR-PACKAGE-DAMAGE-001"


def test_packaging_damage_unknown_is_uncertain():
    facts = {"package_checks": [{
        "id": "pkg1", "packaging_intact": False, "contents_exposed": None,
        "confidence": 0.95, "location": "台面左侧", "source": "package_precheck",
    }]}
    finding = only(evaluate_risk(facts), "packaging_damage")
    assert finding["status"] == "uncertain"


def test_container_bulging_confirms_and_normal_rejects():
    facts = {"container_checks": [{
        "id": "can1", "bulging": True, "deformed": True,
        "confidence": 0.95, "location": "台面右侧", "source": "container_precheck",
    }]}
    finding = only(evaluate_risk(facts), "container_bulging")
    assert finding["status"] == "confirmed"
    assert finding["severity"] == "high"
    facts["container_checks"][0].update(bulging=False, deformed=False)
    finding = only(evaluate_risk(facts), "container_bulging")
    assert finding["status"] == "rejected"


def test_new_safety_rules_require_trusted_precheck_source():
    facts = {"container_checks": [{
        "id": "can1", "bulging": True, "deformed": False,
        "confidence": 0.99, "location": "台面", "source": "vlm_free_text",
    }]}
    finding = only(evaluate_risk(facts), "container_bulging")
    assert finding["status"] == "uncertain"


# ---------------------------------------------------------------------------
# task-11：shelf 可见区域快通道审计字段（只改审计，不改判定）
# ---------------------------------------------------------------------------

SHELF_AUDIT_FACTS = {"placement": "shelf", "label_check_complete": False}


def _shelf_audit_entry(row):
    entries = [e for e in row["evidence_chain"] if e.get("fact") == "shelf 快通道审计"]
    assert len(entries) == 1
    return entries[0]


def test_attached_shelf_fastpath_emits_audit_without_changing_decision():
    facts = reagent_label_facts(**SHELF_AUDIT_FACTS)
    row = only(evaluate_risk(facts), "reagent_management")
    assert (row["status"], row["severity"], row["rule_id"]) == (
        "confirmed", "medium", "RR-REAGENT-LABEL-001")
    assert row["confidence"] == 0.95
    assert row["evidence"] == "逐容器预检查确认试剂容器标签缺失/脱落，标签区域可见、无 GHS 反证，且可见区域证据充分"
    assert row["uncertainty"] == ""
    assert row["recommendation"] == RULE_CARDS["RR-REAGENT-LABEL-001"]["recommendation"]

    assert row["fastpath"] == "shelf_visible_region"
    assert row["label_check_complete"] is False
    assert row["needs_human_review"] is True
    assert row["human_review_reason"] == "shelf_fastpath_incomplete_label_check"
    assert row["human_review_prompt"].endswith("此人审标记不改变本次 confirmed。")
    assert row["evidence_caveat"] == "visible_region_only_not_full_label_or_storage_mechanism_proof"

    assert [e["fact"] for e in row["evidence_chain"]] == ["容器", "逐容器标签预检查", "shelf 快通道审计"]
    value = _shelf_audit_entry(row)["value"]
    assert value["fastpath"] == "shelf_visible_region"
    assert value["label_check_complete"] is False
    assert value["label_region_visible"] is True
    assert value["ghs_visible"] is False
    assert value["label_confidence"] == 0.95
    assert value["linkage"] == "attached_item"
    assert value["precheck_item_id"] == "bottle"
    assert value["linked_item_id"] == "bottle"
    assert value["review_required"] is True
    assert value["decision_effect"] == "audit_only"


@pytest.mark.parametrize("ocr_complete", [None, False, True])
def test_shelf_fastpath_audit_does_not_gate_on_ocr_complete(ocr_complete):
    facts = reagent_label_facts(ocr_complete=ocr_complete, **SHELF_AUDIT_FACTS)
    row = only(evaluate_risk(facts), "reagent_management")
    assert row["status"] == "confirmed"
    assert row["fastpath"] == "shelf_visible_region"
    assert row["label_check_complete"] is False
    assert row["needs_human_review"] is True


@pytest.mark.parametrize("complete_kwargs", [
    {"label_check_complete": True},
    {"label_check_complete": False, "all_sides_checked": True},
])
def test_shelf_audit_is_only_added_when_normalized_checked_is_false(complete_kwargs):
    facts = reagent_label_facts(placement="shelf", **complete_kwargs)
    row = only(evaluate_risk(facts), "reagent_management")
    assert row["status"] == "confirmed"
    assert "fastpath" not in row
    assert row["needs_human_review"] is False
    assert not [e for e in row["evidence_chain"] if e.get("fact") == "shelf 快通道审计"]


@pytest.mark.parametrize("overrides", [
    {"placement": "bench"},
    {"placement": "in_rack"},
    {"confidence": 0.899},
    {"label_region_visible": False},
    {"ghs_visible": True},
    {"label_text": "Ethanol"},
    {"label_status": "present"},
    {"source": "vlm", "check_type": "unknown"},
])
def test_shelf_audit_absent_when_exception_is_not_triggered(overrides):
    kwargs = {"placement": "shelf", "label_check_complete": False, **overrides}
    rows = evaluate_risk(reagent_label_facts(**kwargs))
    for row in rows:
        assert "fastpath" not in row
        assert "label_check_complete" not in row
        assert not [e for e in row["evidence_chain"] if e.get("fact") == "shelf 快通道审计"]
    assert not [row for row in rows if row.get("status") == "confirmed"]


def test_orphan_shelf_fastpath_audit_records_orphan_linkage_and_original_id():
    facts = orphan_reagent_facts(bottle_1={"label_check_complete": False},
                                 bottle_2={"label_check_complete": False})
    rows = [r for r in evaluate_risk(facts) if r.get("status") == "confirmed"]
    assert len(rows) == 1
    row = rows[0]
    assert row["rule_id"] == "RR-REAGENT-LABEL-001"
    assert row["severity"] == "medium"
    assert row["fastpath"] == "shelf_visible_region"
    assert row["label_check_complete"] is False
    assert row["needs_human_review"] is True
    assert row["instance_id"] == "bottle_1"
    value = _shelf_audit_entry(row)["value"]
    assert value["linkage"] == "orphan_adopted"
    assert value["precheck_item_id"] == "bottle_1"
    assert value["linked_item_id"] is None
    assert value["label_confidence"] == 1.0


@pytest.mark.parametrize("overrides", [
    {"placement": "cabinet"},
    {"placement": "reagent_shelf"},
    {"label_region_visible": False},
    {"confidence": 0.5},
    {"ghs_visible": True},
])
def test_orphan_shelf_audit_absent_when_shelf_exception_not_hit(overrides):
    facts = orphan_reagent_facts(
        bottle_1={"label_check_complete": False, **overrides},
        bottle_2={"label_check_complete": False},
    )
    rows = evaluate_risk(facts)
    assert not [r for r in rows if r.get("status") == "confirmed"]
    for row in rows:
        assert "fastpath" not in row
        assert not [e for e in row["evidence_chain"] if e.get("fact") == "shelf 快通道审计"]


def test_shelf_audit_fields_survive_arbitration():
    facts = reagent_label_facts(**SHELF_AUDIT_FACTS)
    rows = [r for r in evaluate_risk(facts) if r["risk_type"] == "reagent_management"]
    decided = arbitrate_findings(rows, [], facts=facts)
    row = only(decided, "reagent_management")
    assert row["status"] == "confirmed"
    assert row["fastpath"] == "shelf_visible_region"
    assert row["label_check_complete"] is False
    assert row["needs_human_review"] is True
    assert row["human_review_reason"] == "shelf_fastpath_incomplete_label_check"
    assert row["evidence_caveat"] == "visible_region_only_not_full_label_or_storage_mechanism_proof"
    assert _shelf_audit_entry(row)["value"]["linkage"] == "attached_item"


def test_shelf_audit_fields_are_removed_when_fire_downgrades_label_finding():
    facts = reagent_label_facts(**SHELF_AUDIT_FACTS)
    facts["items"].append(item("heat", "heat_source", "酒精灯", active=True, location="台面左侧"))
    facts["items"].append(item("fuel", "reagent_container", "乙醇", hazard_class="flammable",
                                identity_source="ocr_label", location="台面右侧"))
    facts["relations"] = [relation()]
    rows = [r for r in evaluate_risk(facts) if r["risk_type"] == "reagent_management"]
    assert rows and all(r["status"] != "confirmed" for r in rows)
    for row in rows:
        assert "fastpath" not in row
        assert "label_check_complete" not in row
        assert row["needs_human_review"] is False
        assert not [e for e in row["evidence_chain"] if e.get("fact") == "shelf 快通道审计"]


def test_shelf_audit_fields_roundtrip_risk_finding():
    from models import RiskFinding

    row = only(evaluate_risk(reagent_label_facts(**SHELF_AUDIT_FACTS)), "reagent_management")
    finding = RiskFinding.from_dict(row)
    assert finding.fastpath == "shelf_visible_region"
    assert finding.label_check_complete is False
    assert finding.needs_human_review is True
    assert finding.human_review_reason == "shelf_fastpath_incomplete_label_check"
    assert RiskFinding.from_dict(finding.to_dict()).to_dict() == finding.to_dict()

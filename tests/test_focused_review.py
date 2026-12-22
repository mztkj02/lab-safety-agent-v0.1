from pathlib import Path

import pytest

from focused_review import REAGENT_LIQUID_PROMPT, _flammable_storage_hit, _hit, _ppe_status_severity, _reagent_liquid_hit, _trigger_types, enabled
from models import RiskFinding


def _flammable_answer(**changes):
    pair = {
        "heat": "本生灯",
        "heat_active": True,
        "fuel": "纸巾",
        "is_combustible": True,
        "same_surface": True,
        "distance_cm": 10,
        "distance_verified": True,
        "touching": False,
        "protective_barrier": False,
        "confidence": 0.9,
    }
    pair.update(changes)
    return {"has_heat_source": True, "has_combustible_near_heat": True, "pairs": [pair]}


def _food_answer(**changes):
    row = {
        "name": "香蕉",
        "is_food_or_drink": True,
        "in_lab_area": True,
        "is_lab_sample": False,
        "confidence": 0.9,
    }
    row.update(changes)
    return {"has_food_or_drink": True, "food_items": [row]}


def test_trigger_types_include_uncertain_and_special_cues():
    findings = [
        RiskFinding(risk_type="reagent_management", status="uncertain"),
        RiskFinding(risk_type="food_or_drink", status="uncertain"),
    ]
    triggers = _trigger_types(findings, [{"name": "显微镜"}, {"name": "加热板"}])
    assert {"reagent_management", "food_or_drink", "ppe_missing", "flammable_near_heat"} <= triggers


def test_confirmed_non_food_risk_does_not_trigger_food_review():
    triggers = _trigger_types([RiskFinding(risk_type="ppe_missing", status="confirmed")], [])
    assert "food_or_drink" not in triggers


def test_ppe_hit_accepts_misplaced_goggles():
    answer = {"people": [{"goggles": True, "goggles_position": "on_forehead"}]}
    assert _hit("ppe_missing", answer) is True


def test_ppe_goggles_only_is_warning():
    assert _ppe_status_severity({"people": [{"goggles": False, "gloves": True, "coat": True}]}) == ("warning", "low")


def test_ppe_missing_gloves_is_confirmed():
    assert _ppe_status_severity({"people": [{"goggles": True, "gloves": False, "coat": True, "chemical_handling": True}]}) == ("confirmed", "medium")


def test_ppe_missing_gloves_without_chemical_operation_is_warning():
    assert _ppe_status_severity({"people": [{"goggles": True, "gloves": False, "coat": True, "chemical_handling": False}]}) == ("warning", "low")


def test_ppe_chemical_goggles_only_is_confirmed_high():
    assert _ppe_status_severity({"people": [{"goggles": False, "gloves": True, "coat": True, "chemical_handling": True}]}) == ("confirmed", "high")


def test_flammable_requires_structured_pair_not_just_summary_booleans():
    assert _hit("flammable_near_heat", {"has_heat_source": True, "has_combustible_near_heat": True}) is False
    assert _hit("flammable_near_heat", {"has_heat_source": True, "has_combustible_near_heat": False}) is False


def test_flammable_structured_pair_passes_hard_gate():
    assert _hit("flammable_near_heat", _flammable_answer()) is True
    summary_off = _flammable_answer()
    summary_off["has_combustible_near_heat"] = False
    assert _hit("flammable_near_heat", summary_off) is False


@pytest.mark.parametrize("change", [
    {"heat_active": False},
    {"heat_active": None},
    {"is_combustible": False},
    {"is_combustible": None},
    {"same_surface": False},
    {"same_surface": None},
    {"protective_barrier": True},
    {"protective_barrier": None},
    {"distance_cm": None},
    {"distance_cm": -1},
    {"distance_cm": 51},
    {"confidence": 0.69},
    {"confidence": None},
])
def test_flammable_structured_pair_fails_closed(change):
    assert _hit("flammable_near_heat", _flammable_answer(**change)) is False


def test_flammable_structured_pair_boundaries():
    assert _hit("flammable_near_heat", _flammable_answer(distance_cm=50)) is True
    assert _hit(
        "flammable_near_heat",
        _flammable_answer(touching=True, distance_cm=None, distance_verified=False),
    ) is True
    assert _hit(
        "flammable_near_heat",
        _flammable_answer(touching=True, distance_cm=51, distance_verified=False),
    ) is False
    assert _hit(
        "flammable_near_heat",
        {"has_heat_source": True, "has_combustible_near_heat": True, "pairs": ["bad", None]},
    ) is False


def test_flammable_unverified_distance_requires_calibrated_confidence():
    assert _hit("flammable_near_heat", _flammable_answer(distance_verified=False, confidence=0.86)) is True
    assert _hit("flammable_near_heat", _flammable_answer(distance_verified=False, confidence=0.84)) is False


def test_flammable_storage_second_opinion_requires_visible_contact():
    # R2-SRC-LAB-05：storage 回退也要求逐项 confidence + evidence。
    assert _flammable_storage_hit({"heating_equipment": True, "combustible_on_equipment": True, "items": [{"is_combustible": True, "on_or_touching_equipment": True}]}) is False
    assert _flammable_storage_hit({"heating_equipment": True, "combustible_on_equipment": True, "items": [{"is_combustible": True, "on_or_touching_equipment": True, "confidence": 0.9, "evidence": "纸张贴在加热板表面"}]}) is True
    assert _flammable_storage_hit({"heating_equipment": True, "combustible_on_equipment": True, "items": [{"is_combustible": True, "on_or_touching_equipment": False}]}) is False


def test_review_image_skips_focused_hit_without_evidence(monkeypatch):
    import focused_review
    from llm import OpenAICompatibleVisionLLM

    monkeypatch.setenv("SAFETY_FOCUSED_DS_REVIEW", "all")
    monkeypatch.setenv("SAFETY_FOCUSED_DS_INCLUDE_NEW", "1")
    monkeypatch.setattr(focused_review, "_api_key", lambda: "test-key")
    monkeypatch.setattr(OpenAICompatibleVisionLLM, "analyze_images", lambda self, prompt, images, task: {"has_heat_source": True, "has_combustible_near_heat": True, "pairs": [{"heat_active": True, "is_combustible": True, "same_surface": True, "protective_barrier": False, "distance_cm": 10, "distance_verified": True, "confidence": 0.9}], "evidence": ""})
    assert focused_review.review_image(Path("unused.jpg"), [], []) == []


def test_food_requires_structured_item():
    assert _hit("food_or_drink", _food_answer()) is True
    assert _hit("food_or_drink", {"has_food_or_drink": True}) is False
    summary_off = _food_answer()
    summary_off["has_food_or_drink"] = False
    assert _hit("food_or_drink", summary_off) is False


@pytest.mark.parametrize("change", [
    {"is_food_or_drink": False},
    {"is_food_or_drink": None},
    {"in_lab_area": False},
    {"in_lab_area": None},
    {"is_lab_sample": True},
    {"is_lab_sample": None},
    {"confidence": 0.69},
    {"confidence": None},
])
def test_food_structured_item_fails_closed(change):
    assert _hit("food_or_drink", _food_answer(**change)) is False


def test_food_valid_row_wins_among_invalid_rows():
    answer = _food_answer()
    answer["food_items"].insert(0, {
        "is_food_or_drink": True,
        "in_lab_area": True,
        "is_lab_sample": True,
        "confidence": 0.99,
    })
    assert _hit("food_or_drink", answer) is True
    assert _hit("food_or_drink", {"has_food_or_drink": True, "food_items": ["香蕉"]}) is False


def test_triggered_mode_is_enabled(monkeypatch):
    monkeypatch.setenv("SAFETY_FOCUSED_DS_REVIEW", "triggered")
    assert enabled() is True


def test_new_safety_hit_parsers():
    packaging = {"items": [{"is_packaging": True, "sterile_barrier_damaged": True,
                            "confidence": 0.9, "evidence": "袋口破裂，内容物暴露"}]}
    assert _hit("packaging_damage", packaging) is True
    bulging = {"has_container_bulging": True, "items": [{
        "is_container": True, "bulging": True, "confidence": 0.9, "evidence": "瓶身明显鼓胀变形",
    }]}
    assert _hit("container_bulging", bulging) is True


def test_packaging_hit_rejects_broken_glass_and_bulging_container():
    assert _hit("packaging_damage", {"has_packaging_damage": True, "items": []}) is False
    assert _hit("packaging_damage", {"items": [{"is_packaging": False, "sterile_barrier_damaged": True}]}) is False


def test_reagent_hit_requires_explicit_chemical_identity():
    assert _hit("reagent_management", {"has_label_issue": True, "containers": []}) is False
    assert _hit("reagent_management", {"containers": [{"is_chemical_reagent": False, "label_status": "missing"}]}) is False
    assert _hit("reagent_management", {"containers": [{
        "is_chemical_reagent": True, "label_status": "missing",
        "confidence": 0.9, "evidence": "试剂瓶正面未见标签",
    }]}) is True


def test_reagent_hit_accepts_explicit_storage_issue():
    assert _hit("reagent_management", {"containers": [{
        "is_chemical_reagent": True, "label_status": "present", "storage_issue": True,
        "confidence": 0.9, "evidence": "强酸与强碱混放在同一柜体",
    }]}) is True
    assert _hit("reagent_management", {"containers": [{"is_chemical_reagent": False, "label_status": "missing", "storage_issue": True}]}) is False


def _reagent_liquid_answer(**changes):
    row = {
        "name": "白色塑料桶",
        "container_type": "bucket",
        "contains_liquid": True,
        "in_lab_area": True,
        "label_visible": False,
        "label_status": "missing",
        "is_chemical_reagent": False,
        "is_food_or_drink": False,
        "is_empty_glassware": False,
        "storage_issue": False,
        "confidence": 0.9,
        "evidence": "实验区货架上的白色塑料桶有明显液面，桶身未见标签",
    }
    row.update(changes)
    return {"has_unlabeled_liquid_container": True, "containers": [row], "evidence": ""}


def test_reagent_liquid_candidate_requires_all_visible_facts():
    answer = _reagent_liquid_answer()
    assert _reagent_liquid_hit(answer) is True
    assert _reagent_liquid_hit(_reagent_liquid_answer(confidence=0.8)) is True
    assert _hit("reagent_management", answer) is True


@pytest.mark.parametrize("change", [
    {"container_type": "glassware"},
    {"container_type": "tube"},
    {"container_type": "other"},
    {"contains_liquid": False},
    {"contains_liquid": None},
    {"in_lab_area": False},
    {"in_lab_area": None},
    {"label_visible": True},
    {"label_visible": None},
    {"label_status": "present"},
    {"label_status": "unknown"},
    {"is_food_or_drink": True},
    {"is_food_or_drink": None},
    {"is_empty_glassware": True},
    {"is_empty_glassware": None},
    {"confidence": 0.69},
    {"confidence": 0.79},
    {"confidence": None},
    {"confidence": True},
    {"evidence": ""},
])
def test_reagent_liquid_candidate_fails_closed(change):
    assert _reagent_liquid_hit(_reagent_liquid_answer(**change)) is False


def test_reagent_liquid_candidate_rejects_summary_off_and_empty_rows():
    answer = _reagent_liquid_answer()
    answer["has_unlabeled_liquid_container"] = False
    assert _reagent_liquid_hit(answer) is False
    assert _reagent_liquid_hit({"has_unlabeled_liquid_container": True, "containers": []}) is False
    assert _reagent_liquid_hit({"has_unlabeled_liquid_container": True, "containers": ["bad", None]}) is False


def test_reagent_liquid_valid_row_wins_among_invalid_rows():
    answer = _reagent_liquid_answer()
    answer["containers"].insert(0, _reagent_liquid_answer(is_food_or_drink=True)["containers"][0])
    assert _reagent_liquid_hit(answer) is True


def test_reagent_trigger_uses_generic_container_cues():
    assert "reagent_management" in _trigger_types([], [{"name": "白色塑料容器"}])
    assert "reagent_management" in _trigger_types([], [{"name": "plastic jug"}])
    assert "reagent_management" in _trigger_types([], [{"name": "未确认试剂"}])
    assert "reagent_management" not in _trigger_types([], [{"name": "显微镜"}])


def test_reagent_prompt_declares_structured_liquid_gate():
    for field in ("contains_liquid", "in_lab_area", "label_visible", "is_food_or_drink", "is_empty_glassware", "confidence"):
        assert field in REAGENT_LIQUID_PROMPT


def test_review_image_uses_reagent_row_evidence_and_specific_rule(monkeypatch):
    import focused_review
    from llm import OpenAICompatibleVisionLLM

    monkeypatch.setenv("SAFETY_FOCUSED_DS_REVIEW", "triggered")
    monkeypatch.setattr(focused_review, "_api_key", lambda: "test-key")
    monkeypatch.setattr(
        OpenAICompatibleVisionLLM,
        "analyze_images",
        lambda self, prompt, images, task: _reagent_liquid_answer(),
    )
    findings = focused_review.review_image(Path("unused.jpg"), [], [{"name": "塑料桶"}])
    assert len(findings) == 1
    assert findings[0].risk_type == "reagent_management"
    assert findings[0].rule_id == "FOCUSED-DS-REAGENT-UNLABELED-LIQUID"
    assert "明显液面" in findings[0].evidence
    # focused 是未经规则/统一仲裁的第二意见：不得直接 confirmed。
    assert findings[0].status == "uncertain"
    assert findings[0].severity == "uncertain"
    assert findings[0].needs_human_review is True
    assert findings[0].review_verdict == "second_opinion"
    assert findings[0].rule_status == "second_opinion"
    audit = findings[0].arbitration
    assert audit["selected_source"] == "focused_second_opinion"
    assert audit["review_opinion"]["verdict"] == "uncertain"
    assert audit["independent_verified"] is False
    assert audit["input"]["status"] == "candidate"
    assert audit["input"]["rule_id"] == "FOCUSED-DS-REAGENT-UNLABELED-LIQUID"
    assert "不得直接 confirmed" in audit["reason"] or "未经规则/统一仲裁" in audit["reason"]


def test_review_image_reagent_fallback_does_not_accept_broad_identity_only(monkeypatch):
    import focused_review
    from llm import OpenAICompatibleVisionLLM

    monkeypatch.setenv("SAFETY_FOCUSED_DS_REVIEW", "triggered")
    monkeypatch.setattr(focused_review, "_api_key", lambda: "test-key")

    def fake(self, prompt, images, task):
        if task == "focused_reagent_management":
            return {"containers": [], "evidence": ""}
        return _reagent_liquid_answer(is_chemical_reagent=True, label_visible=True, label_status="illegible")

    monkeypatch.setattr(OpenAICompatibleVisionLLM, "analyze_images", fake)
    assert focused_review.review_image(Path("unused.jpg"), [], [{"name": "试剂瓶"}]) == []

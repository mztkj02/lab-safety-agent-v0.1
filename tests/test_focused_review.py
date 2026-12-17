from focused_review import _hit, _ppe_status_severity, _trigger_types, enabled
from models import RiskFinding


def test_trigger_types_include_uncertain_and_special_cues():
    findings = [
        RiskFinding(risk_type="reagent_management", status="uncertain"),
        RiskFinding(risk_type="food_or_drink", status="confirmed"),
    ]
    triggers = _trigger_types(findings, [{"name": "显微镜"}, {"name": "加热板"}])
    assert {"reagent_management", "food_or_drink", "ppe_missing", "flammable_near_heat"} <= triggers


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


def test_flammable_requires_heat_and_fuel():
    assert _hit("flammable_near_heat", {"has_heat_source": True, "has_combustible_near_heat": True}) is True
    assert _hit("flammable_near_heat", {"has_heat_source": True, "has_combustible_near_heat": False}) is False


def test_triggered_mode_is_enabled(monkeypatch):
    monkeypatch.setenv("SAFETY_FOCUSED_DS_REVIEW", "triggered")
    assert enabled() is True


def test_new_safety_hit_parsers():
    assert _hit("packaging_damage", {"items": [{"is_packaging": True, "sterile_barrier_damaged": True}]}) is True
    assert _hit("container_bulging", {"has_container_bulging": True}) is True


def test_packaging_hit_rejects_broken_glass_and_bulging_container():
    assert _hit("packaging_damage", {"has_packaging_damage": True, "items": []}) is False
    assert _hit("packaging_damage", {"items": [{"is_packaging": False, "sterile_barrier_damaged": True}]}) is False


def test_reagent_hit_requires_explicit_chemical_identity():
    assert _hit("reagent_management", {"has_label_issue": True, "containers": []}) is False
    assert _hit("reagent_management", {"containers": [{"is_chemical_reagent": False, "label_status": "missing"}]}) is False
    assert _hit("reagent_management", {"containers": [{"is_chemical_reagent": True, "label_status": "missing"}]}) is True

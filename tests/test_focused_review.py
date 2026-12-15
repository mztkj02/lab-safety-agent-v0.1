from focused_review import _hit, _trigger_types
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


def test_flammable_requires_heat_and_fuel():
    assert _hit("flammable_near_heat", {"has_heat_source": True, "has_combustible_near_heat": True}) is True
    assert _hit("flammable_near_heat", {"has_heat_source": True, "has_combustible_near_heat": False}) is False

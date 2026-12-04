"""证据规则的单元测试：只看文字，不调用模型。"""

from evidence_rules import apply_rules, match_rule
from models import RiskFinding


def make(risk_type, evidence, status="confirmed"):
    return RiskFinding(
        risk_type=risk_type, severity="medium", confidence=0.8, evidence=evidence,
        location="台面", status=status,
    )


def test_flammable_normal_heating_is_downgraded():
    assert match_rule("flammable_near_heat", "酒精灯火焰直接加热烧杯中的液体") == "R1"
    finding = make("flammable_near_heat", "酒精灯火焰直接加热烧杯中的液体")
    _, counts = apply_rules([finding])
    assert counts == {"R1": 1}
    assert finding.status == "uncertain"
    assert finding.review_verdict == "rule_downgraded"


def test_flammable_with_nearby_fuel_is_kept():
    evidence = "酒精灯正在燃烧，周围有易燃的纸张和溶剂瓶"
    assert match_rule("flammable_near_heat", evidence) == ""
    finding = make("flammable_near_heat", evidence)
    apply_rules([finding])
    assert finding.status == "confirmed"


def test_spill_reflection_is_downgraded():
    assert match_rule("spill_or_obstruction", "地面上有明显的水渍，可能是液体泄漏") == "R2"
    assert match_rule("spill_or_obstruction", "多个玻璃器皿倾倒，液体泄漏形成大面积液流") == ""


def test_reagent_inference_is_downgraded():
    assert match_rule("reagent_management", "多个锥形瓶装有不明液体，部分未密封") == "R3"
    assert match_rule("reagent_management", "试剂瓶无标签，且与食品饮料混放") == ""


def test_rule_does_not_touch_other_types():
    finding = make("food_or_drink", "实验台上有一杯咖啡")
    _, counts = apply_rules([finding])
    assert counts == {}
    assert finding.status == "confirmed"


def test_guessed_flammable_substance_is_downgraded():
    evidence = "橙色液体位于加热装置旁边，可能是易燃物质，如乙醇或丙酮等"
    assert match_rule("flammable_near_heat", evidence) == "R4"
    finding = make("flammable_near_heat", evidence)
    _, counts = apply_rules([finding])
    assert counts == {"R4": 1}
    assert finding.status == "uncertain"


def test_visible_fuel_next_to_flame_is_kept():
    evidence = "酒精灯旁有一只敞口的乙醇瓶，瓶口无盖"
    assert match_rule("flammable_near_heat", evidence) == ""


def test_reagent_without_concrete_violation_is_downgraded():
    evidence = "注射器内有液体喷溅出来，表明可能有试剂管理不当"
    assert match_rule("reagent_management", evidence) == "R5"
    finding = make("reagent_management", evidence)
    _, counts = apply_rules([finding])
    assert counts == {"R5": 1}


def test_reagent_with_concrete_violation_is_kept():
    evidence = "试剂瓶无标签，且与食品饮料混放在台面"
    assert match_rule("reagent_management", evidence) == ""

"""W3-MISC-01..04（第三波补漏 P1）回归测试。

先写测试复现，再最小修：
- W3-MISC-01 zone_registry：中文「不确定/不清楚/未知/无法确定」在句中不能被当成确定区域。
- W3-MISC-02 evidence_rules：R1 不能把「酒精灯直热乙醇烧杯」这类真风险当规范加热降级。
- W3-MISC-03 evidence_rules：已 rejected 的误报不能被 apply_rules 复活成 uncertain。
- W3-MISC-04 lab_memory：登记表子串检索不能把「硫酸铜/硫酸钠/乙醇胺/丙酮酸」当硫酸/乙醇/丙酮。
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from evidence_rules import apply_rules, match_rule  # noqa: E402
from lab_memory import LabInventory  # noqa: E402
from models import RiskFinding  # noqa: E402
from zone_registry import ZoneRegistry  # noqa: E402


# ------------------------------------------------------------------ W3-MISC-01
@pytest.mark.parametrize("text", [
    "不确定在通风橱1",
    "不清楚是否在通风橱1",
    "未知在通风橱1附近",
    "无法确定，但看起来在通风橱1",
    "不确定，可能在实验台2",
])
def test_w3_misc_01_cjk_uncertain_location_stays_unknown(text):
    registry = ZoneRegistry.load()
    assert registry.normalize_location(text) == ("unknown", 0.0)


def test_w3_misc_01_confident_locations_still_resolve():
    registry = ZoneRegistry.load()
    assert registry.normalize_location("位于通风橱1附近")[0] == "fume_hood_1"
    assert registry.normalize_location("实验台2")[0] == "bench_2"
    assert registry.normalize_location("fume hood 1")[0] == "fume_hood_1"
    assert registry.normalize_location("unknown")[0] == "unknown"


# ------------------------------------------------------------------ W3-MISC-02
@pytest.mark.parametrize("evidence", [
    "用酒精灯直接加热盛有乙醇的烧杯",
    "用电热套加热烧瓶中的丙酮",
])
def test_w3_misc_02_flammable_heating_is_not_rule_r1(evidence):
    assert match_rule("flammable_near_heat", evidence) == ""
    finding = RiskFinding(risk_type="flammable_near_heat", evidence=evidence,
                          status="confirmed", severity="high", confidence=0.9)
    _, counts = apply_rules([finding])
    assert counts == {}
    assert finding.status == "confirmed"
    assert finding.confidence == 0.9


def test_w3_misc_02_plain_normal_heating_still_downgraded():
    evidence = "酒精灯火焰直接加热烧杯中的液体"
    assert match_rule("flammable_near_heat", evidence) == "R1"


# ------------------------------------------------------------------ W3-MISC-03
def test_w3_misc_03_rejected_finding_is_not_resurrected():
    finding = RiskFinding(risk_type="flammable_near_heat",
                          evidence="酒精灯火焰直接加热烧杯中的液体",
                          status="rejected", severity="uncertain", confidence=0.2,
                          review_verdict="rejected", needs_human_review=False)
    finding.uncertainty = "复核判定为误报"
    _, counts = apply_rules([finding], enabled=("R1",))
    assert counts == {}
    assert finding.status == "rejected"
    assert finding.severity == "uncertain"
    assert finding.review_verdict == "rejected"
    assert finding.needs_human_review is False
    assert finding.uncertainty == "复核判定为误报"


# ------------------------------------------------------------------ W3-MISC-04
@pytest.fixture()
def inventory(tmp_path):
    inv = LabInventory(tmp_path / "inv.json")
    inv.upsert("硫酸", hazard_class="acid")
    inv.upsert("乙醇", hazard_class="flammable", aliases=["酒精", "ethanol"])
    inv.upsert("乙酸", hazard_class="acid")
    inv.upsert("丙酮", hazard_class="flammable")
    return inv


@pytest.mark.parametrize("text,expected", [
    ("向烧杯中加入硫酸铜溶液", []),
    ("硫酸钠固体放在台面", []),
    ("硫酸钾和硫酸铵", []),
    ("用无水乙醇胺清洗", []),
    ("乙醇钠固体", []),
    ("丙酮酸溶液", []),
    ("乙酸钠放在柜子里", []),
    ("这是一瓶乙醇", ["乙醇"]),
    ("向烧杯中加入硫酸", ["硫酸"]),
    ("硫酸溶液放在台面", ["硫酸"]),
    ("乙醇溶液", ["乙醇"]),
    ("台面上有一瓶丙酮，旁边是敞口烧杯", ["丙酮"]),
])
def test_w3_misc_04_substring_false_friends(inventory, text, expected):
    assert [h["name"] for h in inventory.find(text)] == expected


def test_w3_misc_04_utensil_exclusion_still_works(inventory):
    assert inventory.find("实验台上有酒精灯和试管") == []
    assert inventory.find("酒精棉球放在托盘上") == []
    assert [h["name"] for h in inventory.find("取 5 mL 酒精倒入烧杯")] == ["乙醇"]

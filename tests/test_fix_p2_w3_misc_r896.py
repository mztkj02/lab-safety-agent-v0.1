"""W3-MISC-05..21（第三波补漏 P2，17 条）回归测试。

逐条对应 P2_TRIAGE_r896.md `## audit-w3-misc`：
05 zone 否定词作用域 / 06 中文数字崩溃 / 07 三索引歧义 / 08 audit 历史 /
09 启用规则遮罩 / 10 apply_rules 幂等 / 11 bbox 字段一致 / 12 ppe/spill/obstruction 索引 /
14 重复 instance_id / 15 EMPTY_STORE 浅拷贝 / 16 item_id 复用 / 17 items 校验 /
18 清空可选字段 / 19 文档与精确合并 / 20 prompt_block 上限 / 21 跨进程锁。
(W3-MISC-13 evidence_geometry 无生产调用者：跨 owner 接线问题，见 fix 报告 handoff，不在本测试。)
"""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import lab_memory  # noqa: E402
from lab_memory import InventoryDataError, LabInventory  # noqa: E402
from models import RiskFinding  # noqa: E402
from evidence_rules import apply_rules, match_rule  # noqa: E402
from evidence_geometry import SOURCE as GEOMETRY_SOURCE, enrich_findings_from_facts  # noqa: E402
from post_arbitration_audit import (  # noqa: E402
    annotate_post_arbitration,
    downgrade_with_audit,
    ensure_post_arbitration_audit,
)
from zone_registry import ZoneRegistry, _prepare_text  # noqa: E402


# ============================================================ W3-MISC-05
@pytest.mark.parametrize("text,expected", [
    ("通风橱1，无异常", "fume_hood_1"),
    ("非常靠近实验台2", "bench_2"),
    ("没有发现异常，位于实验台2", "bench_2"),
    ("无异常，在通风橱1", "fume_hood_1"),
    ("没有人在通风橱1", "fume_hood_1"),
])
def test_w3_misc_05_negation_only_applies_to_adjacent_zone(text, expected):
    registry = ZoneRegistry.load()
    assert registry.normalize_location(text)[0] == expected


@pytest.mark.parametrize("text", [
    "非通风橱1", "不是实验台1", "不在 fume hood 1", "other bench",
    "different fume hood 1", "outside bench 1", "not bench 1", "无实验台1", "其他实验台",
])
def test_w3_misc_05_real_negation_still_unknown(text):
    registry = ZoneRegistry.load()
    assert registry.normalize_location(text) == ("unknown", 0.0)


# ============================================================ W3-MISC-06
def test_w3_misc_06_malformed_chinese_number_does_not_crash():
    assert _prepare_text("十十号") == "十十号"
    registry = ZoneRegistry.load()
    assert registry.normalize_location("十十号通风橱") == ("unknown", 0.0)
    assert registry.normalize_location("二十十号通风橱") == ("unknown", 0.0)
    assert _prepare_text("第十二号") == "第12号"
    assert _prepare_text("二十号") == "20号"


# ============================================================ W3-MISC-07
def test_w3_misc_07_cross_index_same_text_is_ambiguous(tmp_path):
    payload = {"zones": [
        {"zone_id": "zone_a", "name": "甲区", "aliases": ["共用"], "coordinates": "pixel",
         "polygon": [[0, 0], [1, 0], [1, 1]]},
        {"zone_id": "zone_b", "name": "共用", "aliases": ["乙别名"], "coordinates": "pixel",
         "polygon": [[0, 0], [1, 0], [1, 1]]},
    ]}
    path = tmp_path / "zones.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    registry = ZoneRegistry.load(path)
    assert registry.normalize_location("共用") == ("unknown", 0.0)
    # 只属于一个 zone 的索引仍然正常
    assert registry.normalize_location("甲区")[0] == "zone_a"
    assert registry.normalize_location("乙别名")[0] == "zone_b"


# ============================================================ W3-MISC-08
def test_w3_misc_08_post_arbitration_keeps_history_on_ensure_then_downgrade():
    f = RiskFinding(risk_type="ppe_missing", status="confirmed", severity="medium", confidence=0.8)
    ensure_post_arbitration_audit(f, source="ppe_zoom:rule_reentry", action="rule_reentry",
                                  reason="zoom 新增")
    downgrade_with_audit(f, source="goggles_detected_veto", reason="goggles 否决",
                         review_verdict="goggles_detected_veto", confidence_cap=0.49)
    audit = f.arbitration
    assert audit["post_arbitration"]["source"] == "goggles_detected_veto"
    history = audit["post_arbitration_history"]
    assert any(h.get("source") == "ppe_zoom:rule_reentry"
               and h.get("action") == "rule_reentry"
               and h.get("reason") == "zoom 新增" for h in history)
    assert len(history) == 1


def test_w3_misc_08_post_arbitration_keeps_history_on_downgrade_then_annotate():
    f = RiskFinding(risk_type="flammable_near_heat", status="confirmed", severity="high", confidence=0.8)
    downgrade_with_audit(f, source="evidence_rule:R1", reason="规则降级", confidence_cap=0.49)
    annotate_post_arbitration(f, source="temporal_fusion:persistent", action="confidence_bonus",
                              reason="多数帧持续",
                              before={"confidence": 0.49, "status": f.status})
    audit = f.arbitration
    assert audit["post_arbitration"]["source"] == "temporal_fusion:persistent"
    history = audit["post_arbitration_history"]
    assert [h["source"] for h in history] == ["evidence_rule:R1"]
    assert history[0]["before"]["status"] == "confirmed"
    assert history[0]["after"]["status"] == "uncertain"


# ============================================================ W3-MISC-09
def test_w3_misc_09_enabled_r4_still_applies_alone():
    # P1 修复（R1_FLAMMABLE）之后 R1 与 R4 互斥；这条守住「只启 R4」仍生效。
    evidence = "加热板加热烧瓶，可能是乙醇"
    assert match_rule("flammable_near_heat", evidence) == "R4"
    f = RiskFinding(risk_type="flammable_near_heat", evidence=evidence,
                    status="confirmed", severity="high", confidence=0.8)
    _, counts = apply_rules([f], enabled=("R4",))
    assert counts == {"R4": 1}
    assert f.status == "uncertain"


def test_w3_misc_09_enabled_r5_not_masked_by_r3():
    evidence = "锥形瓶装有不明液体，可能管理不当"
    assert match_rule("reagent_management", evidence) == "R3"
    f = RiskFinding(risk_type="reagent_management", evidence=evidence,
                    status="confirmed", severity="medium", confidence=0.8)
    _, counts = apply_rules([f], enabled=("R5",))
    assert counts == {"R5": 1}
    assert f.status == "uncertain"


# ============================================================ W3-MISC-10
def test_w3_misc_10_apply_rules_is_idempotent():
    f = RiskFinding(risk_type="flammable_near_heat", evidence="酒精灯火焰直接加热烧杯中的液体",
                    status="confirmed", severity="high", confidence=0.9)
    _, first = apply_rules([f])
    assert first == {"R1": 1}
    uncertainty = f.uncertainty
    review_verdict = f.review_verdict
    _, second = apply_rules([f])
    assert second == {}
    assert f.uncertainty == uncertainty
    assert f.review_verdict == review_verdict
    assert f.uncertainty.count("证据规则降级（R1）") == 1


# ============================================================ W3-MISC-11
def test_w3_misc_11_enrich_replaces_invalid_bbox_xyxy():
    facts = {"items": [{"instance_id": "i1", "id": "i1", "name": "试剂瓶",
                        "bbox_xyxy": [10, 20, 100, 120]}]}
    f = {"risk_type": "reagent_management", "instance_id": "i1",
         "bbox_xyxy": [], "bbox": []}
    out = enrich_findings_from_facts([f], facts)
    row = out["findings"][0]
    assert row["bbox"] == [10, 20, 100, 120]
    assert row["bbox_xyxy"] == [10, 20, 100, 120]
    assert row["geometry_source"] == GEOMETRY_SOURCE
    assert out["enriched_count"] == 1


# ============================================================ W3-MISC-12
def test_w3_misc_12_enrich_indexes_ppe_checks_spills_obstructions():
    facts = {
        "items": [],
        "ppe_checks": [{"person_id": "p1", "bbox_xyxy": [1, 2, 3, 4]}],
        "spills": [{"instance_id": "s1", "bbox": [5, 6, 7, 8]}],
        "obstructions": [{"id": "o1", "bbox_xyxy": [9, 10, 11, 12]}],
    }
    findings = [
        {"risk_type": "ppe_missing", "instance_id": "p1"},
        {"risk_type": "spill_or_obstruction", "instance_id": "s1"},
        {"risk_type": "spill_or_obstruction", "instance_id": "o1"},
    ]
    out = enrich_findings_from_facts(findings, facts)
    assert out["enriched_count"] == 3
    assert out["unresolved_count"] == 0
    assert [r.get("bbox") for r in out["findings"]] == [
        [1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]]


# ============================================================ W3-MISC-14
def test_w3_misc_14_duplicate_instance_id_is_not_guessed():
    facts = {"items": [
        {"instance_id": "i1", "id": "i1", "name": "第一瓶", "bbox_xyxy": [1, 2, 3, 4]},
        {"instance_id": "i1", "id": "i1", "name": "第二瓶", "bbox_xyxy": [10, 20, 30, 40]},
    ]}
    out = enrich_findings_from_facts([{"risk_type": "reagent_management", "instance_id": "i1"}], facts)
    row = out["findings"][0]
    assert out["enriched_count"] == 0
    assert out["unresolved_count"] == 1
    assert "geometry_source" not in row
    assert not row.get("bbox")


def test_w3_misc_14_duplicate_id_same_box_is_still_ok():
    facts = {"items": [
        {"instance_id": "i1", "id": "i1", "name": "瓶A", "bbox_xyxy": [1, 2, 3, 4]},
        {"instance_id": "i1", "id": "i1", "name": "瓶A副本", "bbox_xyxy": [1, 2, 3, 4]},
    ]}
    out = enrich_findings_from_facts([{"risk_type": "reagent_management", "instance_id": "i1"}], facts)
    assert out["enriched_count"] == 1
    assert out["findings"][0]["bbox"] == [1, 2, 3, 4]


# ============================================================ W3-MISC-15
def test_w3_misc_15_empty_store_is_not_shared(tmp_path):
    before = list(lab_memory.EMPTY_STORE["items"])
    p1 = tmp_path / "a" / "inv.json"
    p2 = tmp_path / "b" / "inv.json"
    a = LabInventory(p1)
    p1.unlink()
    a.upsert("乙醇", hazard_class="flammable")
    assert lab_memory.EMPTY_STORE["items"] == before
    b = LabInventory(p2)
    assert b.items() == []
    p1.unlink(missing_ok=True)
    assert a.load()["items"] == []


# ============================================================ W3-MISC-16
def test_w3_misc_16_item_id_not_reused_after_remove(tmp_path):
    inv = LabInventory(tmp_path / "inv.json")
    inv.upsert("丙酮", hazard_class="flammable")
    inv.upsert("乙醚", hazard_class="flammable")
    inv.remove("丙酮")
    added = inv.upsert("甲醇", hazard_class="flammable")
    ids = [it.get("item_id") for it in inv.items()]
    assert len(ids) == 2 and len(set(ids)) == 2
    assert added.get("item_id") in ids
    updated = inv.upsert("乙醚", hazard_class="flammable")
    assert updated.get("item_id") == next(it["item_id"] for it in inv.items() if it["name"] == "乙醚")


# ============================================================ W3-MISC-17
@pytest.mark.parametrize("bad_items", [
    [{"aliases": ["x"]}],
    ["not-a-dict"],
    [{"name": "乙醇", "aliases": "酒精"}],
    [{"name": "", "aliases": []}],
])
def test_w3_misc_17_malformed_item_rows_raise_inventory_data_error(tmp_path, bad_items):
    path = tmp_path / "bad.json"
    original = json.dumps({"version": 1, "items": bad_items}, ensure_ascii=False)
    path.write_text(original, encoding="utf-8")
    inv = LabInventory(path)
    with pytest.raises(InventoryDataError):
        inv.load()
    with pytest.raises(InventoryDataError):
        inv.prompt_block()
    assert path.read_text(encoding="utf-8") == original  # 原文件不能被覆盖


# ============================================================ W3-MISC-18
def test_w3_misc_18_clear_fields_allows_empty_text(tmp_path):
    inv = LabInventory(tmp_path / "inv.json")
    inv.upsert("乙醚", hazard_class="flammable", storage="A柜", hazard="易挥发", notes="n1")
    out = inv.upsert("乙醚", hazard_class="flammable", clear_fields=("storage", "hazard", "notes"))
    assert out["storage"] == "" and out["hazard"] == "" and out["notes"] == ""
    # 不传 clear_fields 时，空串仍维持旧的「沿用」语义（兼容 API/UI）
    inv.upsert("乙醚", hazard_class="flammable", storage="B柜")
    kept = inv.upsert("乙醚", hazard_class="flammable", storage="")
    assert kept["storage"] == "B柜"
    with pytest.raises(ValueError):
        inv.upsert("乙醚", clear_fields=("name",))


# ============================================================ W3-MISC-19
def test_w3_misc_19_docstring_says_exact_alias_match():
    doc = LabInventory.upsert.__doc__ or ""
    assert "alias" in doc.lower() or "别名" in doc
    assert "互相包含" not in doc


# ============================================================ W3-MISC-20
def test_w3_misc_20_prompt_block_includes_more_than_12_items(tmp_path):
    inv = LabInventory(tmp_path / "inv.json")
    for i in range(15):
        inv.upsert(f"试剂{i:02d}", hazard_class="inert")
    block = inv.prompt_block()
    for i in range(15):
        assert f"试剂{i:02d}" in block
    assert "另有" not in block
    short = inv.prompt_block(limit=2)
    assert "另有 13 条未列出" in short


# ============================================================ W3-MISC-21
def test_w3_misc_21_cross_process_upsert_keeps_both(tmp_path):
    """子进程 A 拿到锁后在 save 前停 1s；子进程 B 此时 upsert。
    没有跨进程锁时 B 读到旧表、最后被 A 覆盖 → 只剩 A。有锁则 B 等到 A 完成后再读 → 两条都在。
    """
    script = tmp_path / "worker.py"
    script.write_text(
        "import sys, time\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from lab_memory import LabInventory\n"
        "inv = LabInventory(Path(sys.argv[2]))\n"
        "role = sys.argv[3]\n"
        "marker = Path(sys.argv[4])\n"
        "if role == 'slow':\n"
        "    orig = inv.save\n"
        "    def slow_save(data):\n"
        "        marker.write_text('in-save', encoding='utf-8')\n"
        "        time.sleep(1.0)\n"
        "        return orig(data)\n"
        "    inv.save = slow_save\n"
        "    inv.upsert('慢登记A', hazard_class='inert')\n"
        "else:\n"
        "    time.sleep(0.15)\n"
        "    inv.upsert('快登记B', hazard_class='inert')\n",
        encoding="utf-8",
    )
    inv_path = tmp_path / "memory" / "lab_inventory.json"
    LabInventory(inv_path)
    marker = tmp_path / "locked.marker"

    slow = subprocess.Popen([sys.executable, "-B", str(script), str(SRC), str(inv_path), "slow", str(marker)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    deadline = time.time() + 15
    while not marker.exists() and time.time() < deadline:
        if slow.poll() is not None:
            break
        time.sleep(0.02)
    assert marker.exists(), f"slow worker 没有进入 save: {slow.stderr.read().decode('utf-8', 'replace')}"
    fast = subprocess.Popen([sys.executable, "-B", str(script), str(SRC), str(inv_path), "fast", str(marker)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        slow_out, slow_err = slow.communicate(timeout=30)
        fast_out, fast_err = fast.communicate(timeout=30)
    finally:
        for proc in (slow, fast):
            if proc.poll() is None:
                proc.kill()
    assert slow.returncode == 0, slow_err.decode("utf-8", "replace")
    assert fast.returncode == 0, fast_err.decode("utf-8", "replace")
    names = {it["name"] for it in LabInventory(inv_path).items()}
    assert names == {"慢登记A", "快登记B"}

"""R3 src-facts P2 回归：guard 表外 flags/超大整数/重复 cls；gateway 缺 cell；adapter 人审门。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from facts_v2_guard import guard_facts_response  # noqa: E402
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402
from facts_v2_rule_adapter import run_rule_reentry_shadow  # noqa: E402


def test_r3_fact_01_offlist_flags_does_not_raise_keyerror():
    raw = {"inv": [{"id": "o1", "region": "center", "category": "container",
                    "flags": "liq,bogus", "evidence": "容器内有液体", "conf": 0.9}],
           "cls": {"reagent_management": "candidate_objects:o1"}}
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    assert r["status"] == "ok"
    assert r["violations"].get("flags_offlist") == 1


def test_r3_fact_02_huge_int_confidence_is_invalid_not_crash():
    raw = {"inv": [{"id": "o1", "region": "center", "category": "container",
                    "evidence": "容器", "conf": 10 ** 400}],
           "cls": {"reagent_management": "candidate_objects:o1"}}
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    assert r["status"] == "ok"
    assert r["violations"].get("confidence_invalid") == 1


def test_r3_fact_03_duplicate_class_check_is_not_silent():
    raw = {"inv": [{"id": "o1", "region": "center", "category": "container",
                    "label": "absent", "evidence": "标签缺失", "conf": 0.9}],
           "cls": [
               {"risk_type": "reagent_management", "state": "candidate_objects", "object_ids": ["o1"]},
               {"risk_type": "reagent_management", "state": "checked_not_found", "object_ids": []},
           ]}
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    assert r["violations"].get("duplicate_class_check", 0) >= 1
    assert r["needs_human_review"] is True


def test_r3_fact_04_known_rt_without_class_check_is_human():
    g = {"status": "ok", "risk_candidates": ["reagent_management"], "inventory": [],
         "class_checks": {}, "violations": {}, "needs_human_review": False}
    out = gate_fact_candidates(g, cfg={"enabled": True, "a5_enabled": False, "a8_enabled": False})
    c = out["candidates"][0]
    assert c["decision"] == "human_review"
    assert "class_check_missing" in c["reasons"]
    assert c["tier_hint"] == "tier3"


def test_r3_fact_05_adapter_does_not_upgrade_guard_needs_human_review():
    raw = {"inv": [{"id": "o1", "region": "center", "category": "food_drink",
                    "evidence": "实验台面上有一袋面包", "conf": 0.9}],
           "cls": {"food_or_drink": "candidate_objects:o1,ghost"}}
    g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["food_or_drink"])
    assert g["needs_human_review"] is True
    base = {"risk_type": "food_or_drink", "rule_id": "RR-FOOD-LAB-001",
            "status": "uncertain", "severity": "uncertain", "confidence": 0.5,
            "evidence": "原始不确定"}
    out = run_rule_reentry_shadow(base, {"scene_zone": "实验区"}, g, allow_rule_upgrade=True)
    assert out["outcome"] == "guard_needs_human_review"
    assert out["applied"] is False

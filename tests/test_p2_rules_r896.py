"""P2 regressions for audit-rules (RULES-03..08/10, POLICY-04).

Written before the minimal source fixes; the corresponding tests were red on
the triaged snapshot.  RULES-09 and POLICY-03 need another owner's files
(pipeline/agents/server) and are handed off in p2_status_audit-rules.json;
POLICY-05 is documented intended provenance behaviour and is wontfix there.
"""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import risk_policy_profile as rpp  # noqa: E402
from risk_rules import RULE_CARDS, evaluate_risk  # noqa: E402


def _by_rule(rows, rule_id):
    return [row for row in rows if row["rule_id"] == rule_id]


# ---------------------------------------------------------------------------
# RULES-03: OCR readable text + precheck "missing" is a conflict, not a
# confirmed missing label.
# ---------------------------------------------------------------------------
def test_rules03_ocr_readable_label_conflicts_with_missing_precheck():
    facts = {
        "scene_zone": "wet_lab",
        "items": [{
            "id": "bottle", "kind": "reagent_container", "name": "盐酸",
            "hazard_class": "acid", "identity_source": "ocr_label", "confidence": 0.95,
        }],
        "ocr": [{"item_id": "bottle", "label_text": "盐酸", "source": "ocr_label",
                 "confidence": 0.95}],
        "reagent_checks": [{
            "item_id": "bottle", "check_type": "label", "source": "label_precheck",
            "label_status": "missing", "label_check_complete": True,
            "label_region_visible": True, "ghs_visible": False, "label_text": "",
            "confidence": 0.9,
        }],
    }
    rows = evaluate_risk(facts)
    label_rows = _by_rule(rows, "RR-REAGENT-LABEL-001")
    assert len(label_rows) == 1
    row = label_rows[0]
    assert row["status"] == "uncertain"
    assert "冲突" in row["uncertainty"]


# ---------------------------------------------------------------------------
# RULES-04: explicit distance_verified=false must win over a trusted source.
# ---------------------------------------------------------------------------
def _heat_fuel_facts(relation_overrides=None):
    relation = {
        "left_id": "heat", "right_id": "fuel", "distance_cm": 30,
        "distance_verified": True, "same_surface": True,
        "protective_barrier": False, "confidence": 0.95,
    }
    relation.update(relation_overrides or {})
    return {
        "items": [
            {"id": "heat", "kind": "heat_source", "name": "电热板", "active": True,
             "confidence": 0.95, "location": "台面"},
            {"id": "fuel", "kind": "reagent_container", "name": "乙醇",
             "hazard_class": "flammable", "identity_source": "ocr_label",
             "confidence": 0.95, "location": "台面"},
        ],
        "relations": [relation],
    }


def test_rules04_explicit_distance_verified_false_overrides_source():
    facts = _heat_fuel_facts({"distance_verified": False, "source": "manual"})
    row = _by_rule(evaluate_risk(facts), "RR-FLAMMABLE-HEAT-001")[0]
    assert row["status"] == "uncertain"
    assert "可靠" in row["uncertainty"]


# ---------------------------------------------------------------------------
# RULES-05: contradictory facts must be uncertain, not rejected.
# ---------------------------------------------------------------------------
def test_rules05_package_intact_vs_content_exposed_is_uncertain():
    facts = {"package_checks": [{
        "packaging_intact": True, "contents_exposed": True,
        "source": "package_precheck", "confidence": 0.95,
    }]}
    row = _by_rule(evaluate_risk(facts), "RR-PACKAGE-DAMAGE-001")[0]
    assert row["status"] == "uncertain"
    assert "冲突" in row["uncertainty"] or "矛盾" in row["uncertainty"]


def test_rules05_reflection_only_vs_visible_bounded_liquid_is_uncertain():
    facts = {"spills": [{
        "id": "s1", "kind": "liquid_spill", "confidence": 0.95,
        "liquid_visible": True, "bounded": True, "reflection_only": True,
    }]}
    row = _by_rule(evaluate_risk(facts), "RR-SPILL-LIQUID-001")[0]
    assert row["status"] == "uncertain"
    assert "冲突" in row["uncertainty"] or "矛盾" in row["uncertainty"]


def test_rules05_liquid_invisible_vs_bounded_is_uncertain():
    facts = {"spills": [{
        "id": "s2", "kind": "liquid_spill", "confidence": 0.95,
        "liquid_visible": False, "bounded": True, "reflection_only": False,
    }]}
    row = _by_rule(evaluate_risk(facts), "RR-SPILL-LIQUID-001")[0]
    assert row["status"] == "uncertain"


def test_rules05_conflicting_multirow_open_state_is_uncertain():
    facts = {
        "scene_zone": "wet_lab",
        "items": [{
            "id": "bottle", "kind": "reagent_container", "name": "盐酸",
            "hazard_class": "acid", "identity_source": "ocr_label", "confidence": 0.95,
        }],
        "reagent_checks": [
            {"item_id": "bottle", "check_type": "reagent", "source": "reagent_precheck",
             "confidence": 0.95, "open": True},
            {"item_id": "bottle", "check_type": "reagent", "source": "reagent_precheck",
             "confidence": 0.95, "open": False},
        ],
    }
    rows = evaluate_risk(facts)
    open_rows = _by_rule(rows, "RR-REAGENT-OPEN-001")
    assert len(open_rows) == 1
    assert open_rows[0]["status"] == "uncertain"
    assert "冲突" in open_rows[0]["uncertainty"] or "矛盾" in open_rows[0]["uncertainty"]


# ---------------------------------------------------------------------------
# RULES-06: orphan adoption must merge all rows of the group, not group[0].
# ---------------------------------------------------------------------------
def _orphan_checks(*, later_placement=False):
    first = {
        "item_id": "bottle_1", "check_type": "label", "source": "label_precheck",
        "label_status": "missing", "label_check_complete": False,
        "label_region_visible": True, "ghs_visible": False, "label_text": "",
        "confidence": 0.95,
    }
    second = {
        "item_id": "bottle_1", "check_type": "label", "source": "label_precheck",
        "label_status": "missing", "label_check_complete": True,
        "label_region_visible": True, "ghs_visible": False, "label_text": "",
        "confidence": 0.95,
    }
    if later_placement:
        second["placement"] = "cabinet"
    else:
        first["placement"] = second["placement"] = "cabinet"
    return [first, second]


def test_rules06_orphan_group_uses_complete_row_not_only_first():
    facts = {"items": [], "reagent_checks": _orphan_checks()}
    rows = _by_rule(evaluate_risk(facts), "RR-REAGENT-LABEL-001")
    assert len(rows) == 1
    assert rows[0]["status"] == "confirmed"


def test_rules06_orphan_placement_from_later_row_is_not_dropped():
    facts = {"items": [], "reagent_checks": _orphan_checks(later_placement=True)}
    rows = _by_rule(evaluate_risk(facts), "RR-REAGENT-LABEL-001")
    assert len(rows) == 1
    assert rows[0]["status"] == "confirmed"


# ---------------------------------------------------------------------------
# RULES-07: rule-card prose must match the implemented (and tested) PPE logic.
# ---------------------------------------------------------------------------
def test_rules07_rule_card_matches_ppe_behavior():
    card = RULE_CARDS["RR-PPE-MISSING-001"]
    text = card["trigger"] + " " + " ".join(card["exclusions"])
    assert "手套/实验服缺失要求化学操作上下文" not in text
    assert "仅手套/实验服缺失且明确为" not in text
    assert "仅实验服缺失" in card["trigger"]
    assert "不要求化学操作上下文" in card["trigger"]


# ---------------------------------------------------------------------------
# RULES-08: obstruction object cues must include name/observation.
# ---------------------------------------------------------------------------
def test_rules08_obstruction_generic_kind_with_name_box_is_confirmed():
    facts = {
        "scene_description": "实验室走廊通道",
        "items": [{"id": "box", "name": "纸箱", "kind": "other", "confidence": 0.9}],
        "obstructions": [{
            "id": "box", "kind": "obstruction", "name": "纸箱", "location": "通道",
            "source": "obstruction_precheck", "confidence": 0.95,
            "obstructs": True, "in_walkway": True, "blocks_exit": True,
        }],
    }
    rows = _by_rule(evaluate_risk(facts), "RR-SPILL-OBSTRUCTION-001")
    assert len(rows) == 1
    assert rows[0]["status"] == "confirmed"
    assert rows[0]["severity"] == "high"


# ---------------------------------------------------------------------------
# RULES-10: the same person in both accepted PPE structures is evaluated once.
# ---------------------------------------------------------------------------
def test_rules10_duplicate_person_in_both_ppe_structures_is_counted_once():
    person = {
        "person_id": "p1", "visible": True, "face_visible": True,
        "hands_visible": True, "body_visible": True, "goggles": False,
        "gloves": True, "coat": True, "chemical_handling": True,
        "confidence": 0.95, "check_type": "ppe", "source": "ppe_precheck",
    }
    facts = {
        "scene_zone": "wet_lab",
        "ppe_checks": [dict(person)],
        "ppe_precheck": {"people": [dict(person)]},
    }
    rows = _by_rule(evaluate_risk(facts), "RR-PPE-MISSING-001")
    assert len(rows) == 1
    assert rows[0]["location"] == "第 1 人"


# ---------------------------------------------------------------------------
# POLICY-04: save_policy must be atomic (old file survives a replace failure)
# and keep a .bak before overwriting.
# ---------------------------------------------------------------------------
def test_policy04_save_policy_atomic_on_replace_failure(tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    old_text = '{"old": true}\n'
    target.write_text(old_text, encoding="utf-8")
    policy = rpp.load_policy()

    def boom(*args, **kwargs):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(rpp.os, "replace", boom)
    with pytest.raises(OSError):
        rpp.save_policy(policy, target)
    assert target.read_text(encoding="utf-8") == old_text


def test_policy04_save_policy_backs_up_existing_file_before_overwrite(tmp_path):
    target = tmp_path / "profile.json"
    first = rpp.load_policy()
    rpp.save_policy(first, target)
    second = rpp.set_param(first, "flammable_near_heat", "residual_heat_active_window_s", 30)
    rpp.save_policy(second, target)
    kept = rpp.load_policy(target)
    assert kept["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 30
    backup = target.with_name(target.name + ".bak")
    assert backup.exists()
    restored = rpp.load_policy(backup)
    assert restored == first

"""POLICY-03 final: wire the straightforward per-rule condition toggles into
default evaluate_risk, and lock the honest wired-vs-shadow-only contract."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import risk_policy_profile as rpp  # noqa: E402
from risk_rules import evaluate_risk  # noqa: E402


def _flammable_facts():
    return {
        "items": [
            {"id": "heat", "kind": "heat_source", "name": "酒精灯", "active": True,
             "confidence": 0.95, "location": "台面左侧"},
            {"id": "fuel", "kind": "reagent_container", "name": "乙醇",
             "hazard_class": "flammable", "identity_source": "ocr_label",
             "confidence": 0.95, "location": "台面右侧"},
        ],
        "relations": [{
            "left_id": "heat", "right_id": "fuel", "distance_cm": 20,
            "distance_verified": True, "same_surface": True,
            "protective_barrier": False, "confidence": 0.95,
        }],
    }


def _row(rows, rule_id):
    return next(row for row in rows if row["rule_id"] == rule_id)


@pytest.mark.parametrize("param,mutate", [
    ("require_active_heat_source", lambda f: f["items"][0].update(active=False)),
    ("require_same_bench", lambda f: f["relations"][0].update(same_surface=False)),
    ("require_no_barrier", lambda f: f["relations"][0].update(protective_barrier=True)),
])
def test_policy03_final_flammable_condition_flags_change_outcome(param, mutate):
    facts = _flammable_facts()
    mutate(facts)
    assert _row(evaluate_risk(facts), "RR-FLAMMABLE-HEAT-001")["status"] == "rejected"
    policy = rpp.set_param(rpp.load_policy(), "flammable_near_heat", param, False)
    row = _row(evaluate_risk(facts, risk_policy=policy), "RR-FLAMMABLE-HEAT-001")
    assert row["status"] == "confirmed", row


@pytest.mark.parametrize("param,field", [
    ("obvious_bulge_counts", "bulging"),
    ("severe_deformation_counts", "deformed"),
])
def test_policy03_final_container_shape_flags_change_outcome(param, field):
    row = {"id": "can1", "bulging": False, "deformed": False,
           "confidence": 0.95, "location": "台面右侧",
           "source": "container_precheck"}
    row[field] = True
    facts = {"container_checks": [row]}
    assert _row(evaluate_risk(facts), "RR-CONTAINER-BULGING-001")["status"] == "confirmed"
    policy = rpp.set_param(rpp.load_policy(), "container_bulging", param, False)
    changed = _row(evaluate_risk(facts, risk_policy=policy), "RR-CONTAINER-BULGING-001")
    assert changed["status"] == "rejected", changed


def test_policy03_final_visible_liquid_count_gate_changes_outcome():
    facts = {"spills": [{
        "id": "s1", "kind": "liquid", "confidence": 0.95, "location": "地面",
        "liquid_visible": True, "bounded": True, "reflection_only": False,
        "in_walkway": False,
    }]}
    assert _row(evaluate_risk(facts), "RR-SPILL-LIQUID-001")["status"] == "confirmed"
    policy = rpp.set_param(
        rpp.load_policy(), "spill_or_obstruction", "visible_liquid_or_leak_counts", False,
    )
    changed = _row(evaluate_risk(facts, risk_policy=policy), "RR-SPILL-LIQUID-001")
    assert changed["status"] == "rejected", changed


def test_policy03_final_aisle_block_count_gate_changes_outcome():
    facts = {
        "scene_description": "两侧金属桌子之间的通道",
        "obstructions": [{
            "id": "cart", "kind": "推车", "confidence": 0.99,
            "source": "obstruction_precheck", "obstructs": True,
            "in_walkway": True, "blocks_path": True,
        }],
    }
    assert _row(evaluate_risk(facts), "RR-SPILL-OBSTRUCTION-001")["status"] == "confirmed"
    policy = rpp.set_param(
        rpp.load_policy(), "spill_or_obstruction", "blocks_aisle_or_exit_counts", False,
    )
    changed = _row(evaluate_risk(facts, risk_policy=policy), "RR-SPILL-OBSTRUCTION-001")
    assert changed["status"] == "rejected", changed


def test_policy03_final_wiring_contract_is_honest_not_all_wired():
    contract = rpp.default_pipeline_wiring(rpp.load_policy())
    assert contract["wired_params"] == {
        "flammable_near_heat": [
            "same_bench_max_distance_cm", "require_active_heat_source",
            "require_same_bench", "require_no_barrier",
        ],
        "spill_or_obstruction": [
            "visible_liquid_or_leak_counts", "blocks_aisle_or_exit_counts",
        ],
        "container_bulging": [
            "obvious_bulge_counts", "severe_deformation_counts",
        ],
    }
    assert contract["wired_count"] == 8
    assert contract["total_param_count"] == 41
    assert contract["shadow_only_count"] == 33
    assert contract["fully_wired"] is False
    assert contract["shadow_only_params"]["ppe_missing"]
    assert contract["shadow_only_params"]["flammable_near_heat"] == [
        "active_option", "residual_heat_active_window_s",
        "require_distinct_identifiable_flammable",
        "unknown_liquid_counts_as_flammable", "heat_source_only_counts",
    ]
    assert all(contract["shadow_only_reasons"].values())

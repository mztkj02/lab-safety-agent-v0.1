"""POLICY-03 handoff round 2: the default deterministic rules consume the
user-editable risk profile threshold, fail closed on invalid profiles, and
the real pipeline (PerceptionAgent -> evaluate_risk) sees the change."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import risk_policy_profile as rpp  # noqa: E402
from risk_rules import evaluate_risk  # noqa: E402
from agents import PerceptionAgent  # noqa: E402
from test_risk_rules_integration import (  # noqa: E402
    CombinedLLM, RegistryStub, base_items, combined_result, strategy,
)


def _heat_fuel_facts(distance_cm):
    return {
        "items": [
            {"id": "heat", "kind": "heat_source", "name": "酒精灯", "active": True,
             "confidence": 0.95, "location": "台面左侧"},
            {"id": "fuel", "kind": "reagent_container", "name": "乙醇",
             "hazard_class": "flammable", "identity_source": "ocr_label",
             "confidence": 0.95, "location": "台面右侧"},
        ],
        "relations": [{
            "left_id": "heat", "right_id": "fuel", "distance_cm": distance_cm,
            "distance_verified": True, "same_surface": True,
            "protective_barrier": False, "confidence": 0.95,
        }],
    }


def _flammable(rows):
    return [row for row in rows if row["rule_id"] == "RR-FLAMMABLE-HEAT-001"]


def _write_policy(tmp_path, **updates):
    policy = rpp.load_policy()
    if updates:
        policy = rpp.update_rule(policy, "flammable_near_heat", updates)
    path = tmp_path / "risk_policy_r746.json"
    rpp.save_policy(policy, path)
    return path


def test_policy03_explicit_profile_threshold_changes_evaluate_risk():
    facts = _heat_fuel_facts(30)
    assert _flammable(evaluate_risk(facts))[0]["status"] == "confirmed"
    policy = rpp.set_param(
        rpp.load_policy(), "flammable_near_heat", "same_bench_max_distance_cm", 10,
    )
    row = _flammable(evaluate_risk(facts, risk_policy=policy))[0]
    assert row["status"] == "rejected"
    assert "10" in row["evidence"]


def test_policy03_default_profile_file_threshold_flows_into_evaluate_risk(tmp_path, monkeypatch):
    facts = _heat_fuel_facts(70)
    assert _flammable(evaluate_risk(facts))[0]["status"] == "rejected"
    path = _write_policy(tmp_path, same_bench_max_distance_cm=100.0)
    monkeypatch.setattr(rpp, "DEFAULT_POLICY_PATH", path)
    row = _flammable(evaluate_risk(facts))[0]
    assert row["status"] == "confirmed"


def test_policy03_invalid_policy_argument_is_rejected():
    policy = rpp.load_policy()
    policy["rules"]["flammable_near_heat"]["params"]["same_bench_max_distance_cm"] = 0
    with pytest.raises(rpp.PolicyValidationError):
        evaluate_risk(_heat_fuel_facts(30), risk_policy=policy)


def test_policy03_invalid_default_profile_file_fails_closed(tmp_path, monkeypatch):
    import json

    bad = rpp.load_policy()
    bad["rules"]["flammable_near_heat"]["params"]["same_bench_max_distance_cm"] = 0
    path = tmp_path / "bad_risk_policy.json"
    path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(rpp, "DEFAULT_POLICY_PATH", path)
    with pytest.raises(rpp.PolicyValidationError):
        evaluate_risk(_heat_fuel_facts(30))


def test_policy03_perception_rule_findings_use_modified_profile_threshold(
    tmp_path, monkeypatch
):
    path = _write_policy(tmp_path, same_bench_max_distance_cm=100.0)
    monkeypatch.setattr(rpp, "DEFAULT_POLICY_PATH", path)
    image = tmp_path / "heat_fuel.jpg"
    image.write_bytes(b"fake")
    result = combined_result()
    result["relations"][0]["distance_cm"] = 70
    agent = PerceptionAgent(
        CombinedLLM([result, {"obstructions": []}]), strategy(),
        registry=RegistryStub(), lab_items=base_items(), inventory_items=[],
        plan_tools=True,
    )
    result_payload, _trace = agent.run(image, "chemistry_lab")
    hits = [f for f in result_payload["rule_findings"]
            if f["rule_id"] == "RR-FLAMMABLE-HEAT-001"]
    assert hits and hits[0]["status"] == "confirmed", result_payload.get("rule_findings")


def test_policy03_full_pipeline_rule_finding_uses_modified_profile_threshold(
    tmp_path, project_root, monkeypatch
):
    from pipeline import SafetyAnalysisPipeline

    path = _write_policy(tmp_path, same_bench_max_distance_cm=100.0)
    monkeypatch.setattr(rpp, "DEFAULT_POLICY_PATH", path)
    image = tmp_path / "heat_fuel.jpg"
    image.write_bytes(b"fake")
    result = combined_result()
    result["items"] = [
        {"id": "heat", "kind": "heat_source", "name": "酒精灯", "active": True,
         "confidence": 0.95, "location": "台面左侧",
         "evidence": "台面左侧有工作中的酒精灯"},
        {"id": "fuel", "kind": "reagent_container", "name": "乙醇",
         "hazard_class": "flammable", "identity_source": "ocr_label",
         "confidence": 0.95, "location": "台面右侧",
         "evidence": "台面右侧有乙醇试剂瓶"},
    ]
    result["relations"][0]["distance_cm"] = 70

    pipeline = SafetyAnalysisPipeline(
        project_root, project_root / "configs" / "strategy_current.json", force_mock=True,
    )
    pipeline.llm = CombinedLLM([result, {"obstructions": []}])
    pipeline.lab_item_recognizer = None
    report = pipeline.analyze(image, "chemistry_lab", tmp_path / "out")
    hits = [f for f in report.findings if f.rule_id == "RR-FLAMMABLE-HEAT-001"]
    assert any(f.status == "confirmed" for f in hits), [
        (f.rule_id, f.status) for f in report.findings
    ]

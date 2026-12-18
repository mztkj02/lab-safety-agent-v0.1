"""Synthetic contract tests for the shadow-only structured storage rule."""

import copy
import json

import pytest

from reagent_storage_rules import RULE_ID, evaluate_storage_shadow
from storage_additive_shadow import evaluate_report, scan_reports
from storage_sidecar import observation_id


IMAGE_SHA = "a" * 64
IMAGE_SIZE = (1200, 900)


def make_observation(**overrides):
    obs = {
        "source": "storage_precheck",
        "check_type": "storage",
        "source_image": "frame.jpg",
        "frame_id": None,
        "zone": {"location": "下层中部", "bbox_xyxy": [120, 300, 520, 610]},
        "subject_instance_ids": [],
        "chemical_reagent_present": True,
        "co_storage_observed": True,
        "same_storage_zone": True,
        "mixed_storage_observed": True,
        "segregation_visible": False,
        "disordered_accumulation_observed": False,
        "bagged_containers_mixed": True,
        "zone_visibility_sufficient": True,
        "per_container_labels": [{"label_status": "present", "confidence": 0.9}],
        "evidence": "袋装试剂瓶与其他容器在同一层可见混放。",
        "uncertainty": "",
        "confidence": 0.86,
        "identity_verified": False,
        "hazard_class": None,
        "inventory_id": None,
    }
    obs.update(overrides)
    obs["observation_id"] = observation_id(
        IMAGE_SHA, obs["zone"], obs["subject_instance_ids"]
    )
    return obs


def shadow(observations, extra_facts=None):
    facts = dict(extra_facts or {})
    facts["storage_observations"] = observations
    return evaluate_storage_shadow(
        facts,
        image_sha256=IMAGE_SHA,
        source_image="frame.jpg",
        image_size=IMAGE_SIZE,
    )


@pytest.mark.parametrize(
    "bagged,disordered",
    [(True, False), (False, True), (True, True)],
)
def test_bagged_dense_and_both_positive_observations(bagged, disordered):
    obs = make_observation(
        bagged_containers_mixed=bagged,
        disordered_accumulation_observed=disordered,
    )
    result = shadow([obs])
    assert result["sidecar_valid"] is True
    assert result["observations"][0]["status"] == "confirmed"
    assert len(result["candidates"]) == 1
    candidate = result["candidates"][0]
    assert candidate["rule_id"] == RULE_ID
    assert candidate["risk_type"] == "reagent_management"
    assert candidate["status"] == "confirmed"
    assert candidate["severity"] == "medium"
    assert candidate["shadow_only"] is True
    assert candidate["observation_id"] == obs["observation_id"]
    value = candidate["evidence_chain"][0]["value"]
    assert value["zone"] == obs["zone"]
    assert value["relations"]["bagged_containers_mixed"] is bagged
    assert value["relations"]["disordered_accumulation_observed"] is disordered


@pytest.mark.parametrize(
    "field",
    [
        "zone_visibility_sufficient",
        "chemical_reagent_present",
        "co_storage_observed",
        "same_storage_zone",
        "mixed_storage_observed",
        "segregation_visible",
    ],
)
def test_unknown_required_field_is_never_confirmed(field):
    result = shadow([make_observation(**{field: None})])
    record = result["observations"][0]
    assert record["status"] == "not_confirmed"
    assert field in record["unknown_fields"]
    assert result["candidates"] == []


def test_unknown_accumulation_alternatives_are_not_confirmed():
    result = shadow([make_observation(
        disordered_accumulation_observed=None,
        bagged_containers_mixed=None,
    )])
    assert result["candidates"] == []
    assert set(result["observations"][0]["unknown_fields"]) == {
        "disordered_accumulation_observed", "bagged_containers_mixed"
    }


def test_missing_field_is_normalized_to_unknown_and_not_confirmed():
    obs = make_observation()
    del obs["mixed_storage_observed"]
    result = shadow([obs])
    assert result["candidates"] == []
    assert result["observations"][0]["unknown_fields"] == ["mixed_storage_observed"]
    assert result["field_completeness"]["mixed_storage_observed"]["unknown"] == 1


def test_occlusion_unknown_does_not_become_no_segregation():
    result = shadow([make_observation(segregation_visible="unknown")])
    assert result["candidates"] == []
    assert "segregation_visible_false" in result["observations"][0]["failed_conditions"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"chemical_reagent_present": False},
        {"chemical_reagent_present": "unknown"},
    ],
)
def test_non_reagent_or_uncertain_reagent_area_is_negative(overrides):
    obs = make_observation(
        evidence="纸盒、水杯、空玻璃器械；自由文本声称酸碱禁忌和泄漏。",
        **overrides,
    )
    result = shadow([obs])
    assert result["candidates"] == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"mixed_storage_observed": False, "segregation_visible": True},
        {"mixed_storage_observed": "unknown", "segregation_visible": True},
        {"co_storage_observed": True, "same_storage_zone": True,
         "mixed_storage_observed": False, "segregation_visible": False},
    ],
)
def test_neat_same_cabinet_is_not_mixed_storage(overrides):
    assert shadow([make_observation(**overrides)])["candidates"] == []


def test_bag_or_container_count_text_cannot_fill_missing_relations():
    obs = make_observation(
        mixed_storage_observed=None,
        same_storage_zone=None,
        disordered_accumulation_observed=False,
        evidence="只见塑料袋，瓶子数量多，文本声称有溢出风险。",
    )
    assert shadow([obs])["candidates"] == []


def test_missing_only_label_facts_do_not_prove_storage():
    facts = {
        "source_image": "frame.jpg",
        "reagent_checks": [{"check_type": "label", "label_status": "missing"}],
    }
    original = copy.deepcopy(facts)
    result = evaluate_storage_shadow(
        facts,
        image_sha256=IMAGE_SHA,
        source_image="frame.jpg",
        image_size=IMAGE_SIZE,
    )
    assert result["sidecar_present"] is False
    assert result["sidecar_valid"] is None
    assert result["candidates"] == []
    assert result["errors"] == []
    assert facts == original


def test_present_label_does_not_veto_storage():
    result = shadow([make_observation(
        per_container_labels=[{"label_status": "present", "confidence": 0.95}]
    )])
    assert len(result["candidates"]) == 1


def test_label_and_storage_double_positive_keep_independent_axes():
    facts = {
        "source_image": "frame.jpg",
        "reagent_checks": [{
            "source": "label_precheck", "check_type": "label", "label_status": "missing"
        }],
    }
    original = copy.deepcopy(facts)
    result = shadow([make_observation()], facts)
    assert len(result["candidates"]) == 1
    assert result["candidates"][0]["rule_id"] == RULE_ID
    assert facts == original
    assert facts["reagent_checks"][0]["label_status"] == "missing"
    assert "reagent_checks" not in result


def test_example_inventory_is_not_connected_or_used_for_compatibility():
    facts = {
        "inventory": [{"inventory_id": "example-acid", "name": "示例酸"}],
        "items": [{"instance_id": "visible-but-unconnected"}],
    }
    obs = make_observation(
        identity_verified=False,
        hazard_class="acid",
        inventory_id="example-acid",
        evidence="可见混放；示例库存身份未连接。",
    )
    result = shadow([obs], facts)
    candidate = result["candidates"][0]
    assert candidate["risk_type"] == "reagent_management"
    assert candidate["claim_scope"] == "visible_mixed_storage_only"
    assert "inventory_id" not in candidate
    assert "hazard_class" not in candidate
    assert "inventory_id" not in candidate["evidence_chain"][0]["value"]
    assert "hazard_class" not in candidate["evidence_chain"][0]["value"]


def test_multiple_observations_keep_separate_evidence_chains():
    first = make_observation()
    second = make_observation(
        zone={"location": "上层右侧", "bbox_xyxy": [10, 20, 100, 120]},
        mixed_storage_observed=None,
    )
    result = shadow([first, second])
    assert len(result["observations"]) == 2
    assert len(result["candidates"]) == 1
    candidate = result["candidates"][0]
    assert candidate["observation_id"] == first["observation_id"]
    assert candidate["evidence_chain"][0]["value"]["zone"] == first["zone"]
    assert result["observations"][1]["status"] == "not_confirmed"


def test_two_positive_observations_are_not_merged_into_anonymous_evidence():
    first = make_observation()
    second = make_observation(
        zone={"location": "上层右侧", "bbox_xyxy": [10, 20, 100, 120]},
        disordered_accumulation_observed=True,
        bagged_containers_mixed=False,
    )
    result = shadow([first, second])
    assert len(result["candidates"]) == 2
    assert {row["observation_id"] for row in result["candidates"]} == {
        first["observation_id"], second["observation_id"]
    }
    assert all(len(row["evidence_chain"]) == 1 for row in result["candidates"])


@pytest.mark.parametrize(
    "mutate,match",
    [
        (lambda obs: obs.update(source="vlm"), "source"),
        (lambda obs: obs.update(check_type="label"), "check_type"),
        (lambda obs: obs.update(source_image="other.jpg"), "source_image"),
        (lambda obs: obs.update(observation_id="obs_arbitrary"), "deterministic"),
        (lambda obs: obs.pop("observation_id"), "observation_id"),
        (lambda obs: obs.update(zone={
            "location": "下层", "bbox_xyxy": [-1, 300, 520, 610]
        }), "bbox_xyxy"),
        (lambda obs: obs.update(zone={
            "location": "unknown", "bbox_xyxy": [1, 2, 30, 40]
        }), "visible region"),
    ],
)
def test_orphan_invalid_binding_and_invalid_zone_reject_batch(mutate, match):
    obs = make_observation()
    mutate(obs)
    result = shadow([obs])
    assert result["sidecar_valid"] is False
    assert result["candidates"] == []
    assert match in result["errors"][0]
    assert result["observations"][0]["status"] == "invalid"


def test_one_invalid_record_rejects_whole_batch_without_partial_candidate():
    valid = make_observation()
    invalid = make_observation(
        zone={"location": "上层", "bbox_xyxy": [10, 20, 100, 120]},
        source="vlm",
    )
    result = shadow([valid, invalid])
    assert result["sidecar_valid"] is False
    assert result["candidates"] == []
    assert len(result["observations"]) == 2


def test_duplicate_observation_id_rejects_whole_batch():
    obs = make_observation()
    result = shadow([obs, copy.deepcopy(obs)])
    assert result["sidecar_valid"] is False
    assert result["candidates"] == []
    assert "duplicate observation_id" in result["errors"][0]


def test_wrong_image_context_rejects_otherwise_valid_observation():
    result = evaluate_storage_shadow(
        {"source_image": "frame.jpg", "storage_observations": [make_observation()]},
        image_sha256="b" * 64,
        source_image="frame.jpg",
        image_size=IMAGE_SIZE,
    )
    assert result["sidecar_valid"] is False
    assert result["candidates"] == []
    assert "deterministic" in result["errors"][0]


def test_facts_source_image_mismatch_is_rejected_by_the_same_adapter():
    result = evaluate_storage_shadow(
        {"source_image": "other.jpg", "storage_observations": [make_observation()]},
        image_sha256=IMAGE_SHA,
        source_image="frame.jpg",
        image_size=IMAGE_SIZE,
    )
    assert result["sidecar_valid"] is False
    assert result["candidates"] == []
    assert "facts.source_image" in result["errors"][0]


def test_rule_does_not_mutate_facts_or_observations():
    obs = make_observation(mixed_storage_observed=None)
    facts = {"source_image": "frame.jpg", "items": [{"id": "keep"}],
             "storage_observations": [obs]}
    original = copy.deepcopy(facts)
    result = evaluate_storage_shadow(
        facts,
        image_sha256=IMAGE_SHA,
        source_image="frame.jpg",
        image_size=IMAGE_SIZE,
    )
    assert facts == original
    assert result["candidates"] == []
    assert result["field_completeness"]["mixed_storage_observed"]["complete"] == 0


def make_report(facts):
    shelf_finding = {
        "risk_type": "reagent_management",
        "rule_id": "RR-REAGENT-LABEL-001",
        "status": "confirmed",
        "severity": "medium",
        "fastpath": "shelf_visible_region",
        "evidence_chain": [{"fact": "existing shelf evidence"}],
    }
    return {
        "sample_id": "synthetic-shadow-report",
        "config": {
            "risk_facts": [{"frame": "frame.jpg", "facts": facts}],
            "rule_findings": [{"frame": "frame.jpg", "findings": [shelf_finding]}],
        },
    }


def test_additive_scan_explicitly_reports_no_real_sidecar(tmp_path):
    report_dir = tmp_path / "dev"
    report_dir.mkdir()
    report = make_report({"source_image": "frame.jpg", "reagent_checks": []})
    original = copy.deepcopy(report)
    (report_dir / "sample_report.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf-8"
    )
    result = scan_reports(tmp_path, (("synthetic", "dev", 1),))
    assert result["status"] == "no_real_storage_sidecar"
    assert result["acceptance_status"] == "not_evaluated_no_real_sidecar"
    assert "无可用真实 sidecar" in result["statement"]
    assert result["scan"]["complete"] is True
    assert result["totals"]["shadow_candidates"] == 0
    assert result["samples"][0]["shelf"]["preserved"] is True
    assert result["samples"][0]["decision_diff"] == {"added": [], "removed": [], "changed": []}
    assert report == original


def test_additive_report_appends_candidate_and_preserves_shelf_evidence():
    obs = make_observation()
    facts = {
        "source_image": "frame.jpg",
        "image_sha256": IMAGE_SHA,
        "image_size": list(IMAGE_SIZE),
        "storage_observations": [obs],
    }
    report = make_report(facts)
    original = copy.deepcopy(report)
    result = evaluate_report(report)
    assert result["status"] == "additive_shadow_evaluated"
    assert result["storage_observation_count"] == 1
    assert result["storage_candidate_count"] == 1
    assert len(result["decision_diff"]["added"]) == 1
    chain_diff = result["evidence_chain_diff"]["added"][0]
    assert chain_diff["observation_id"] == obs["observation_id"]
    assert chain_diff["zone"] == obs["zone"]
    assert result["shelf"]["preserved"] is True
    assert result["shelf"]["existing_fastpath_count_retained"] == 1
    assert result["baseline"]["sha256"] == result["shelf"]["baseline_prefix_sha256"]
    assert report == original

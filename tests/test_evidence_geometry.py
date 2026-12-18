"""Tests for exact instance-id geometry enrichment (no text guessing)."""
from copy import deepcopy

import pytest

from evidence_geometry import SOURCE, enrich_findings_from_facts, valid_bbox
from models import RiskFinding


def item(instance_id="inst_a", bbox=(10, 20, 100, 120), **extra):
    row = {"instance_id": instance_id, "id": instance_id, "name": "试剂瓶", "bbox_xyxy": list(bbox)}
    row.update(extra)
    return row


def finding(instance_id="inst_a", risk="reagent_management", **extra):
    row = {"risk_type": risk, "status": "uncertain", "severity": "uncertain", "confidence": 0.4,
           "rule_id": "RR-REAGENT-LABEL-001", "instance_id": instance_id, "bbox": []}
    row.update(extra)
    return row


def test_exact_instance_match_fills_bbox_and_provenance_without_mutating_inputs():
    f, facts = finding(), {"items": [item()]}
    snapshot = deepcopy(f)
    result = enrich_findings_from_facts([f], facts)
    out = result["findings"][0]
    assert out["bbox"] == [10, 20, 100, 120]
    assert out["bbox_xyxy"] == [10, 20, 100, 120]
    assert out["geometry_source"] == SOURCE
    assert result["enriched_count"] == 1 and result["unresolved_count"] == 0
    assert result["provenance"][0]["instance_id"] == "inst_a"
    assert result["provenance"][0]["matched_item"]["name"] == "试剂瓶"
    assert f == snapshot  # input not mutated
    assert facts["items"][0]["bbox_xyxy"] == [10, 20, 100, 120]


def test_alternate_bbox_field_and_id_field_are_supported():
    f = finding(instance_id="inst_b", risk="spill_or_obstruction", rule_id="RR-SPILL-OBSTRUCTION-001")
    facts = {"items": [{"id": "inst_b", "name": "纸箱", "bbox": [1, 2, 30, 40]}]}
    out = enrich_findings_from_facts([f], facts)["findings"][0]
    assert out["bbox"] == [1, 2, 30, 40]
    assert out["geometry_source"] == SOURCE


def test_existing_bbox_is_kept_and_not_overwritten():
    f = finding(bbox=[5, 6, 7, 8], bbox_xyxy=[5, 6, 7, 8])
    result = enrich_findings_from_facts([f], {"items": [item(bbox=(100, 100, 200, 200))]})
    assert result["findings"][0]["bbox"] == [5, 6, 7, 8]
    assert result["enriched_count"] == 0
    assert result["provenance"] == []


@pytest.mark.parametrize("bad", [
    {"bbox_xyxy": [1, 2, 3]}, {"bbox_xyxy": [30, 40, 1, 2]}, {"bbox_xyxy": [1, 2, "x", 4]},
    {"bbox_xyxy": [1, 2, float("nan"), 4]}, {"bbox_xyxy": [True, 2, 30, 40]}, {},
])
def test_invalid_or_missing_item_geometry_is_not_used(bad):
    facts = {"items": [{"instance_id": "inst_a", "id": "inst_a", **bad}]}
    result = enrich_findings_from_facts([finding()], facts)
    assert "bbox" not in result["findings"][0] or result["findings"][0]["bbox"] == []
    assert result["enriched_count"] == 0
    assert result["unresolved_count"] == 1


def test_text_location_and_similar_name_are_never_used_as_geometry():
    facts = {"items": [item(instance_id="inst_other", name="试剂瓶", location="画面中心"),
                       {"instance_id": "inst_x", "name": "未确认试剂", "bbox_xyxy": [1, 2, 300, 400]}]}
    f = finding(instance_id="inst_missing", location="画面中心", risk="reagent_management")
    result = enrich_findings_from_facts([f], facts)
    assert result["enriched_count"] == 0 and result["unresolved_count"] == 1
    assert result["findings"][0].get("bbox") == []
    assert "geometry_source" not in result["findings"][0]


def test_empty_instance_id_never_matches_even_if_item_id_is_empty_ish():
    facts = {"items": [{"instance_id": "inst_a", "id": "inst_a", "bbox_xyxy": [0, 0, 10, 10]}]}
    result = enrich_findings_from_facts([finding(instance_id="")], facts)
    assert result["enriched_count"] == 0


def test_risk_finding_objects_are_accepted_and_returned_as_copies():
    r = RiskFinding(risk_type="reagent_management", status="uncertain", severity="uncertain",
                    confidence=0.4, rule_id="RR-REAGENT-LABEL-001", instance_id="inst_a")
    assert r.bbox == []
    result = enrich_findings_from_facts([r], {"items": [item()]})
    out = result["findings"][0]
    assert isinstance(out, dict) and out["bbox"] == [10, 20, 100, 120]
    assert r.bbox == []  # original untouched


def test_valid_bbox_rejects_bad_shapes():
    assert valid_bbox([0, 0, 1, 1]) is True
    assert valid_bbox([1.5, 2.5, 3.5, 4.5]) is True
    assert valid_bbox([2, 0, 2, 4]) is False
    assert valid_bbox([0, 0, 1]) is False
    assert valid_bbox(None) is False
    assert valid_bbox([0, 0, float("inf"), 1]) is False

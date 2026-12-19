"""Tests for A1-D shadow prototype: crop -> local OCR -> trusted ocr_label rule reentry."""
from copy import deepcopy

import pytest
from PIL import Image

from risk_rules import evaluate_risk
from crop_ocr_reentry import (
    OCR_SOURCE, PROVIDER, run_crop_ocr_reentry,
)


def item(item_id, kind, name, **kwargs):
    return {"id": item_id, "kind": kind, "name": name, "confidence": 0.95, "location": "台面", **kwargs}


def uncertain_fuel_facts():
    fuel = item("fuel", "reagent_container", "未确认试剂", hazard_class="", identity_source="vlm_unconfirmed",
                location="台面右侧", evidence="透明液体瓶")
    heat = item("heat", "heat_source", "酒精灯", active=True, location="台面左侧")
    facts = {
        "items": [heat, fuel],
        "relations": [{"left_id": "heat", "right_id": "fuel", "distance_cm": 30, "distance_verified": True,
                       "same_surface": True, "protective_barrier": False, "confidence": 0.95}],
    }
    finding = next(f for f in evaluate_risk(facts) if f["risk_type"] == "flammable_near_heat")
    assert finding["status"] == "uncertain"
    return facts, finding


def interpreter(text):
    return {"name": "乙醇", "hazard_class": "flammable"} if ("乙醇" in text or "ethanol" in text.lower()) else {}


def image():
    return Image.new("RGB", (100, 100), "white")


def status_of(finding):
    return finding.get("status") if isinstance(finding, dict) else finding.status


def text_of(finding):
    return str(finding) if isinstance(finding, dict) else str(finding.to_dict())


def test_shadow_default_reports_rule_upgrade_but_does_not_adopt():
    facts, base = uncertain_fuel_facts()
    before_facts = deepcopy(facts)
    out = run_crop_ocr_reentry(base, facts, [{"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]}],
                               image=image(), ocr_reader=lambda crop: [["box", "Ethanol 99.5%", 0.96]],
                               ocr_interpreter=interpreter)
    assert out["applied"] is False and out["rule_authoritative"] is True
    assert "rule_upgrade_disabled" in out["blocked_reasons"]
    assert out["rule_finding"]["status"] == "confirmed" and out["rule_finding"]["severity"] == "high"
    assert out["rule_finding"]["rule_id"] == "RR-FLAMMABLE-HEAT-001"
    # base finding unchanged; input facts unchanged; never direct-write finding
    assert status_of(out["finding"]) == "uncertain"
    assert facts == before_facts
    # OCR row is a trusted-label fact, append-only via reentry patch, carrying crop provenance
    row = out["ocr_facts"][0]
    assert row["source"] == OCR_SOURCE and row["item_id"] == "fuel"
    assert row["label_text"] == "Ethanol 99.5%" and row["confidence"] == 0.96
    assert row["name"] == "乙醇" and row["hazard_class"] == "flammable"
    assert row["ocr_crop_bbox_xyxy"] == [10.0, 10.0, 60.0, 60.0]
    assert out["requests"][0]["status"] == "accepted" and out["requests"][0]["interpreted_fields"] == ["hazard_class", "name"]
    # merged facts existed only in reentry call; no mutation to base facts
    assert "ocr" not in facts


def test_allow_rule_upgrade_true_confirms_via_existing_rule_only():
    facts, base = uncertain_fuel_facts()
    out = run_crop_ocr_reentry(base, facts, [{"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]}],
                               image=image(), ocr_reader=lambda crop: [{"text": "乙醇", "confidence": 0.95}],
                               ocr_interpreter=interpreter, allow_rule_upgrade=True)
    assert out["applied"] is True and out["allow_rule_upgrade"] is True
    f = out["finding"]
    assert f.status == "confirmed" and f.severity == "high" and f.rule_id == "RR-FLAMMABLE-HEAT-001"
    assert "乙醇" in f.evidence
    assert f.arbitration["second_opinion_rule_reentry"]["applied"] is True
    # tests only opt in explicitly; production default remains shadow


def test_without_interpreter_ocr_text_alone_does_not_confirm():
    # OCR text is linked as label_text, but rules have no general name->hazard lookup: must stay uncertain.
    facts, base = uncertain_fuel_facts()
    out = run_crop_ocr_reentry(base, facts, [{"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]}],
                               image=image(), ocr_reader=lambda crop: [["box", "Ethanol 99.5%", 0.96]],
                               allow_rule_upgrade=True)
    assert out["applied"] is False
    assert out["rule_finding"]["status"] == "uncertain"
    assert out["ocr_facts"][0].get("hazard_class") is None
    assert status_of(out["finding"]) == "uncertain"


@pytest.mark.parametrize("reader_result,expected_reason", [
    ([], "no_readable_ocr_text"),
    (None, "no_readable_ocr_text"),
    ([["box", "Ethanol", 0.5]], "no_readable_ocr_text"),  # low conf
    ([["box", "无法辨认", 0.99]], "no_readable_ocr_text"),  # placeholder not readable text
    ("not-a-list", "ocr_result_not_list"),
    ({"lines": "bad"}, "ocr_result_unrecognized"),
])
def test_bad_or_empty_ocr_never_creates_facts_or_claims_missing(reader_result, expected_reason):
    facts, base = uncertain_fuel_facts()
    out = run_crop_ocr_reentry(base, facts, [{"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]}],
                               image=image(), ocr_reader=lambda crop: reader_result, allow_rule_upgrade=True)
    assert out["applied"] is False and out["ocr_facts"] == []
    assert "no_ocr_facts" in out["blocked_reasons"]
    req = out["requests"][0]
    assert req["status"] == "rejected" and req["reason"] == expected_reason
    assert status_of(out["finding"]) == "uncertain"
    # Negative evidence: module must not fabricate missing/absent label_status from empty OCR.
    assert "missing" not in text_of(out["finding"]).lower()


def test_out_of_bounds_and_unknown_item_are_rejected_before_ocr_call():
    facts, base = uncertain_fuel_facts()
    calls = []
    out = run_crop_ocr_reentry(base, facts, [
        {"item_id": "fuel", "bbox_xyxy": [10, 10, 200, 60]},        # beyond width 100
        {"item_id": "fuel", "bbox_norm_xyxy": [-0.1, 0.1, 0.5, 0.5]},
        {"item_id": "unknown", "bbox_xyxy": [10, 10, 60, 60]},
        {"item_id": "fuel", "bbox_xyxy": [60, 60, 10, 10]},
    ], image=image(), ocr_reader=lambda crop: (calls.append(crop), [["box", "乙醇", 0.99]])[1], allow_rule_upgrade=True)
    assert out["applied"] is False and out["ocr_facts"] == []
    assert calls == []  # rejected requests never reach OCR
    reasons = [r["reason"] for r in out["requests"]]
    assert reasons == ["bbox_out_of_bounds", "bbox_out_of_bounds", "unknown_item_id", "bbox_empty_or_inverted"]


def test_ocr_exception_timeout_and_crop_size():
    facts, base = uncertain_fuel_facts()
    seen = []

    def timeout(crop):
        seen.append(crop.size)
        raise TimeoutError()

    out = run_crop_ocr_reentry(base, facts, [{"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]}],
                               image=image(), ocr_reader=timeout, allow_rule_upgrade=True)
    assert out["applied"] is False and out["ocr_facts"] == []
    assert out["requests"][0]["reason"] == "ocr_timeout"
    assert seen == [(50, 50)]  # original image crop, not a resized/clamped box

    def boom(crop):
        raise RuntimeError("ocr engine dead")

    out2 = run_crop_ocr_reentry(base, facts, [{"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]}],
                                image=image(), ocr_reader=boom, allow_rule_upgrade=True)
    assert out2["applied"] is False and out2["ocr_facts"] == []
    assert out2["requests"][0]["reason"].startswith("ocr_error:")


def test_max_crops_caps_requests_and_normalized_bbox_supported():
    facts, base = uncertain_fuel_facts()
    seen = []

    def reader(crop):
        seen.append(crop.size)
        return [["box", "乙醇", 0.95]]

    out = run_crop_ocr_reentry(base, facts, [
        {"item_id": "fuel", "bbox_norm_xyxy": [0.1, 0.1, 0.5, 0.5]},
        {"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]},
    ], image=image(), ocr_reader=reader, ocr_interpreter=interpreter, max_crops=1, allow_rule_upgrade=False)
    assert len(seen) == 1  # second request skipped without OCR
    assert out["requests"][1]["reason"] == "max_crops_exceeded"
    assert out["requests"][0]["bbox_pixel_xyxy"] == [10.0, 10.0, 50.0, 50.0]
    assert out["ocr_facts"][0]["label_text"] == "乙醇"


def test_image_unavailable_and_invalid_reader_fall_back():
    facts, base = uncertain_fuel_facts()
    out = run_crop_ocr_reentry(base, facts, [{"item_id": "fuel", "bbox_xyxy": [10, 10, 60, 60]}],
                               image="__does_not_exist__.png", ocr_reader=lambda crop: [], allow_rule_upgrade=True)
    assert out["applied"] is False and out["ocr_facts"] == []
    assert "image_unavailable" in out["blocked_reasons"]
    out2 = run_crop_ocr_reentry(base, facts, [], image=image(), ocr_reader="not-callable")
    assert out2["applied"] is False and "ocr_reader_not_callable" in out2["blocked_reasons"]

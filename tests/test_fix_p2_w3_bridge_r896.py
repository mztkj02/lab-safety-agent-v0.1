"""P2 清扫回归：audit-w3-bridge 的 W3-BR-02..16（逐项最小复现）。"""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from claim_disagreement import independence_note, pipeline_gate
from continuous_learning import CorrectionRecord, CorrectionStore, export_yolo_dataset
from crop_ocr_reentry import _normalize_ocr_result, _normalize_pixel_bbox
from focused_review import _hit
from models import AnalysisReport, RiskFinding
from second_opinion_facts_bridge import apply_rule_reentry
from selective_escalation import EscalationConfig, route_sample
from storage_sidecar import SidecarError, _bbox_number, load_sidecar
from tools import CaseMemory, ImageCropper


def _img(tmp_path: Path, name: str = "lab.jpg"):
    path = tmp_path / name
    Image.new("RGB", (100, 80), "white").save(path)
    return path


def _approved(image: Path, corrected: str = "bottle") -> CorrectionRecord:
    return CorrectionRecord(
        image_path=str(image), original_label="bottle", corrected_label=corrected,
        bbox=[10, 10, 40, 40], status="approved", reviewer="reviewer",
    )


# ---- W3-BR-02: export must not leave a non-empty half-written output ----------------
def test_export_midway_failure_leaves_output_retryable(tmp_path):
    image = _img(tmp_path)
    out = tmp_path / "yolo_corrections"
    bad = _approved(image, corrected="not_in_classes")
    with pytest.raises(ValueError, match="不在 classes"):
        export_yolo_dataset([bad], out, class_names=["bottle"])
    assert not out.exists() or not any(out.iterdir()), "失败后不得留下半成品目录"

    result = export_yolo_dataset([_approved(image)], out, class_names=["bottle"])
    assert result["annotations"] == 1
    assert result["images"] == 1
    assert (out / "data.yaml").exists()


# ---- W3-BR-03: legacy rows without correction_id must not share empty IDs -----------
def test_legacy_record_without_correction_id_gets_unique_id(tmp_path):
    base = {"image_path": "a.jpg", "original_label": "x", "corrected_label": "y",
            "bbox": [1, 1, 5, 5], "status": "pending"}
    first = CorrectionRecord.from_dict(dict(base))
    second = CorrectionRecord.from_dict(dict(base, image_path="b.jpg", original_label="p", corrected_label="q"))
    assert first.correction_id and second.correction_id
    assert first.correction_id != second.correction_id

    store = CorrectionStore(tmp_path / "corrections.json")
    store.save([first, second])
    with pytest.raises((ValueError, KeyError)):
        store.approve("", "reviewer")
    assert [r.status for r in store.load()] == ["pending", "pending"]


# ---- W3-BR-04: RGBA / palette PNG crops must still be saveable ----------------------
def test_image_cropper_saves_rgba_and_palette_png(tmp_path):
    cropper = ImageCropper(tmp_path / "crops")
    rgba = tmp_path / "rgba.png"
    Image.new("RGBA", (40, 30), (255, 0, 0, 128)).save(rgba)
    palette = tmp_path / "palette.png"
    Image.new("P", (40, 30)).save(palette)

    for src in (rgba, palette):
        out = cropper.crop(src, (0.1, 0.1, 0.9, 0.9), tag="region")
        assert out is not None and out.exists()
        with Image.open(out) as im:
            assert im.mode == "RGB"


# ---- W3-BR-05: CaseMemory.retrieve(limit<=0) must be empty --------------------------
def test_case_memory_limit_zero_and_negative_return_empty(tmp_path):
    memory = CaseMemory(tmp_path / "cases.json")
    for i in range(3):
        memory.add_case({"correct_risk_type": "x", "n": i})
    assert memory.retrieve("x", limit=0) == []
    assert memory.retrieve("x", limit=-1) == []
    assert [c["n"] for c in memory.retrieve("x", limit=2)] == [1, 2]


# ---- W3-BR-06: focused explicit hits require confidence + evidence ------------------
def _packaging(**over):
    row = {"is_packaging": True, "sterile_barrier_damaged": True,
           "confidence": 0.9, "evidence": "袋口破裂，内容物暴露"}
    row.update(over)
    return {"items": [row]}


def _bulging(**over):
    row = {"is_container": True, "bulging": True, "confidence": 0.9, "evidence": "瓶身明显鼓起变形"}
    row.update(over)
    return {"has_container_bulging": True, "items": [row]}


def _spill(**over):
    answer = {"has_spill_or_obstruction": True, "kind": "spill", "confidence": 0.9,
              "evidence": "通道地面有明显液体洒漏"}
    answer.update(over)
    return answer


def _reagent_explicit(**over):
    row = {"is_chemical_reagent": True, "label_status": "missing",
           "confidence": 0.9, "evidence": "试剂瓶正面未见标签"}
    row.update(over)
    return {"containers": [row]}


def test_focused_explicit_hits_require_min_confidence_and_row_evidence():
    assert _hit("packaging_damage", _packaging()) is True
    assert _hit("container_bulging", _bulging()) is True
    assert _hit("spill_or_obstruction", _spill()) is True
    assert _hit("reagent_management", _reagent_explicit()) is True

    for answer in (_packaging(confidence=0.69), _packaging(confidence=None),
                   _packaging(evidence=""), _packaging(confidence=True)):
        assert _hit("packaging_damage", answer) is False
    for answer in (_bulging(confidence=0.69), _bulging(confidence=None),
                   _bulging(evidence=""), {"has_container_bulging": True},
                   {"has_container_bulging": True, "items": []}):
        assert _hit("container_bulging", answer) is False
    for answer in (_spill(confidence=0.69), _spill(confidence=None), _spill(evidence="")):
        assert _hit("spill_or_obstruction", answer) is False
    for answer in (_reagent_explicit(confidence=0.01), _reagent_explicit(confidence=None),
                   _reagent_explicit(evidence=""), _reagent_explicit(confidence=True)):
        assert _hit("reagent_management", answer) is False


# ---- W3-BR-07: both bbox forms -> pixel raw must use pixel space --------------------
def test_normalize_pixel_bbox_with_both_fields_uses_pixel_space():
    req = {"item_id": "c1", "bbox_xyxy": [10, 10, 50, 50],
           "bbox_norm_xyxy": [0.1, 0.1, 0.5, 0.5]}
    assert _normalize_pixel_bbox(req, 100, 100) == ((10.0, 10.0, 50.0, 50.0), "")
    assert _normalize_pixel_bbox({"bbox_norm_xyxy": [0.1, 0.1, 0.5, 0.5]}, 100, 100)[0] == (10.0, 10.0, 50.0, 50.0)


# ---- W3-BR-08: placeholder filter must not reject legitimate text containing 'none' -
def test_ocr_placeholder_filter_is_not_substring_based():
    accepted, rejected, err = _normalize_ocr_result([["box", "Nonene", 0.95]], 0.7)
    assert err is None and [r["text"] for r in accepted] == ["Nonene"]
    assert rejected["placeholder"] == 0
    accepted, rejected, _ = _normalize_ocr_result([["box", "None", 0.95], ["box", "N/A", 0.95],
                                                     ["box", "无法辨认。", 0.95]], 0.7)
    assert accepted == [] and rejected["placeholder"] == 3


# ---- W3-BR-09/10/11: independence canonicalization, fail-closed, explicit enabled ---
def _meta(**over):
    row = {"provider": "ark", "host": "a.example.com", "family": "fam-a", "credential": "ref-a"}
    row.update(over)
    return row


def test_independence_note_compares_canonical_aliases():
    a = _meta()
    b = {"provider": "gemini", "base_url": "https://b.example.com/v1", "model_family": "fam-b",
         "credential_ref": "ref-a"}
    result = independence_note(a, b)
    assert result["independent"] is False
    assert "credential" in result["shared_factors"]

    b2 = {"provider": "gemini", "base_url": "https://a.example.com/v1", "model_family": "fam-b",
          "credential_ref": "ref-b"}
    result2 = independence_note(a, b2)
    assert result2["independent"] is False
    assert "host" in result2["shared_factors"]


def test_independence_note_fails_closed_on_missing_or_non_mapping_metadata():
    assert independence_note("x", "y")["independent"] is False
    assert independence_note({"provider": "ark"}, {"provider": "gemini"})["independent"] is False
    assert independence_note(_meta(), {"provider": "gemini", "host": "b.example.com",
                                        "family": "fam-b"})["independent"] is False


def test_independence_note_true_only_when_all_four_factors_present_and_distinct():
    result = independence_note(_meta(), _meta(provider="gemini", host="b.example.com",
                                              family="fam-b", credential="ref-b"))
    assert result["independent"] is True
    assert result["shared_factors"] == []


@pytest.mark.parametrize("value", ["false", "0", "off", "", 0, False, None])
def test_pipeline_gate_does_not_treat_false_strings_as_enabled(value):
    assert pipeline_gate({"enabled": value})["enabled"] is False
    assert pipeline_gate({"enabled": value})["action"] == "skip"


@pytest.mark.parametrize("value", [True, "true", "1", "on", "yes"])
def test_pipeline_gate_accepts_explicit_true_values(value):
    assert pipeline_gate({"enabled": value})["enabled"] is True


# ---- W3-BR-12: high_risk excludes rejected/simulated/analysis_failed ----------------
def test_summary_high_risk_excludes_non_real_conclusions():
    report = AnalysisReport(
        sample_id="s", input_path="p", scenario="", mode="", strategy_version="",
        findings=[
            RiskFinding(risk_type="x", severity="high", status="confirmed"),
            RiskFinding(risk_type="x", severity="high", status="rejected"),
            RiskFinding(risk_type="x", severity="high", status="simulated"),
            RiskFinding(risk_type="analysis_failed", severity="high", status="uncertain"),
        ],
        traces=[],
    )
    assert report.summary()["high_risk"] == 1
    assert report.to_dict()["summary"]["high_risk"] == 1


# ---- W3-BR-13: rule candidate's default 'unknown' must not erase a concrete location
def test_rule_reentry_keeps_base_location_when_candidate_says_unknown():
    from risk_rules import RULE_CARDS

    rid = next(iter(RULE_CARDS))
    risk_type = RULE_CARDS[rid]["risk_type"]
    base = RiskFinding(risk_type=risk_type, status="uncertain", severity="high", confidence=0.5,
                       evidence="base evidence", location="shelf left", source_image="x.jpg")
    row = {"risk_type": risk_type, "rule_id": rid, "status": "confirmed", "severity": "high",
           "confidence": 0.95, "evidence": "rule evidence", "evidence_chain": [{"fact": "rule"}],
           "location": "unknown", "recommendation": "rule rec", "needs_human_review": False,
           "matched_rule_ids": [rid]}
    out = apply_rule_reentry(base, {"source_image": "x.jpg"}, {"ocr": [{"id": "ocr1"}]},
                             evaluator=lambda facts: [row])
    assert out["applied"] is True
    assert out["finding"].location == "shelf left"

    row2 = dict(row, location="bench right")
    out2 = apply_rule_reentry(base, {"source_image": "x.jpg"}, {"ocr": [{"id": "ocr2"}]},
                              evaluator=lambda facts: [row2])
    assert out2["finding"].location == "bench right"


# ---- W3-BR-14/15: malformed sidecar input must raise SidecarError, not raw errors ----
def test_bbox_number_huge_int_is_sidecar_error():
    with pytest.raises(SidecarError):
        _bbox_number(10 ** 400)


def test_load_sidecar_invalid_utf8_is_sidecar_error(tmp_path):
    bad = tmp_path / "bad_sidecar.json"
    bad.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(SidecarError):
        load_sidecar(bad, "0" * 64, (10, 10))


# ---- W3-BR-16: needs_human_review must not trigger a paid Tier2 by itself ------------
def test_needs_human_review_alone_goes_tier3_without_tier2():
    cfg = EscalationConfig(enabled=True, trigger_policy="A")
    finding = {"risk_type": "ppe_missing", "status": "confirmed", "severity": "high",
               "confidence": 0.95, "needs_human_review": True}
    plan = route_sample({"sample_id": "s", "findings": [finding]}, cfg)
    assert plan.human_review is True
    assert plan.tiers == ["tier0", "tier3"]
    assert plan.escalation_calls == 0 and plan.est_calls == 0.0
    assert plan.findings[0].target_tier == "tier3"


def test_uncertain_plus_needs_human_review_still_gets_tier2_and_tier3():
    cfg = EscalationConfig(enabled=True, trigger_policy="A")
    finding = {"risk_type": "ppe_missing", "status": "uncertain", "severity": "uncertain",
               "confidence": 0.4, "needs_human_review": True}
    plan = route_sample({"sample_id": "s", "findings": [finding]}, cfg)
    assert plan.human_review is True and plan.tiers == ["tier0", "tier2", "tier3"]

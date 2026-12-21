"""P2 audit-w3-lab (W3-LAB-11..19) regression tests, r896."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from PIL import Image

import ppe_zoom
from chemical_phase import ChemicalPhaseDetector, merge_frame_states
from knowledge_base import KnowledgeBase
from ppe_exemption_policy import apply_ppe_exemption, apply_ppe_exemption_to_findings, load_policy
from prelabel_clean import clean


# ---------------------------------------------------------------------------
# W3-LAB-11: chemical phase states must keep same-phase instances and count frames.
# ---------------------------------------------------------------------------
def _state(phase, confidence, bbox):
    return {"phase": phase, "confidence": confidence, "bbox_xyxy": bbox}


def test_w3_lab_11_same_frame_same_phase_containers_stay_separate():
    merged = merge_frame_states([("f1.jpg", [
        _state("Homo", 0.8, [10, 10, 50, 50]),
        _state("Homo", 0.7, [100, 100, 150, 150]),
    ])])
    assert len(merged) == 2
    assert {tuple(row["bbox_xyxy"]) for row in merged} == {(10, 10, 50, 50), (100, 100, 150, 150)}
    assert all(row["frames_seen"] == 1 and row["source_images"] == ["f1.jpg"] for row in merged)


def test_w3_lab_11_same_phase_different_containers_across_frames_stay_separate():
    merged = merge_frame_states([
        ("f1.jpg", [_state("Homo", 0.8, [10, 10, 50, 50])]),
        ("f2.jpg", [_state("Homo", 0.9, [200, 200, 250, 250])]),
    ])
    assert len(merged) == 2
    assert {tuple(row["bbox_xyxy"]) for row in merged} == {(10, 10, 50, 50), (200, 200, 250, 250)}


def test_w3_lab_11_overlapping_same_container_merges_and_frames_seen_is_unique_frames():
    merged = merge_frame_states([
        ("f1.jpg", [_state("Homo", 0.8, [10, 10, 50, 50])]),
        ("f2.jpg", [_state("Homo", 0.9, [11, 11, 51, 51])]),
    ])
    assert len(merged) == 1
    assert merged[0]["confidence"] == 0.9
    assert merged[0]["frames_seen"] == 2
    assert len(merged[0]["source_images"]) == 2


# ---------------------------------------------------------------------------
# W3-LAB-12: ensure_built follows every tracked source, not only 3 of 6.
# ---------------------------------------------------------------------------
def test_w3_lab_12_ensure_built_rebuilds_after_untracked_rules_source_changes(tmp_path):
    rules_dir = tmp_path / "rules"
    rules_dir.mkdir(parents=True)
    rules_path = rules_dir / "lab_safety_rules.json"
    rules_path.write_text(json.dumps({"rules": [{"rule_id": "r1"}]}), encoding="utf-8")
    kb = KnowledgeBase(tmp_path)
    kb.ensure_built()
    assert kb.data["meta"]["counts"]["rules"] == 1
    assert kb.data["risk_rules"] == [{"rule_id": "r1"}]
    rules_path.write_text(json.dumps({"rules": [{"rule_id": "r1"}, {"rule_id": "r2"}]}), encoding="utf-8")
    kb.ensure_built()
    assert kb.data["meta"]["counts"]["rules"] == 2
    assert [row["rule_id"] for row in kb.data["risk_rules"]] == ["r1", "r2"]


# ---------------------------------------------------------------------------
# W3-LAB-13: ppe_zoom doc must state the real default (off).
# ---------------------------------------------------------------------------
def test_w3_lab_13_ppe_zoom_doc_matches_default_off():
    doc = ppe_zoom.__doc__ or ""
    assert "默认 true" not in doc
    assert "默认 false" in doc or "默认关闭" in doc
    assert ppe_zoom.enabled({}) is False


# ---------------------------------------------------------------------------
# W3-LAB-14: a failed chemical phase load/predict makes the detector unavailable.
# ---------------------------------------------------------------------------
def test_w3_lab_14_detector_failure_marks_unavailable_and_keeps_error(tmp_path, monkeypatch):
    weights = tmp_path / "chemical.pt"
    weights.write_bytes(b"fake")
    detector = ChemicalPhaseDetector(weights)

    def boom():
        raise RuntimeError("model-load-boom")

    monkeypatch.setattr(detector, "_load", boom)
    assert detector.detect(tmp_path / "image.jpg") == []
    assert "model-load-boom" in detector.error
    assert detector.available is False


# ---------------------------------------------------------------------------
# W3-LAB-15: the policy argument must actually drive PPE exemption.
# ---------------------------------------------------------------------------
def test_w3_lab_15_custom_policy_controls_high_only_and_waived_fields():
    p = copy.deepcopy(load_policy())
    p["high_only"] = False
    r = apply_ppe_exemption("yes", ["ppe_missing"], "low", policy=p)
    assert r["ppe_waived"] is False
    assert r["ppe_counted"] is True

    q = copy.deepcopy(load_policy())
    q["on_waived"]["reason"] = "custom_reason"
    q["on_waived"]["if_no_remaining_risk_types_set_status"] = "partial"
    r2 = apply_ppe_exemption("yes", ["ppe_missing"], "low", policy=q)
    assert r2["ppe_waived"] is True
    assert r2["reason"] == "custom_reason"
    assert r2["visual_status"] == "partial"

    r3 = apply_ppe_exemption_to_findings(
        [{"risk_type": "ppe_missing", "severity": "medium"}], "low", policy=p,
    )
    assert r3["exempted_count"] == 0
    assert len(r3["findings"]) == 1


# ---------------------------------------------------------------------------
# W3-LAB-18: scan_image must clean crops and use unique names.
# ---------------------------------------------------------------------------
def _make_image(path, size=(600, 400)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, "white").save(path)


def test_w3_lab_18_scan_image_removes_crop_after_llm_call(tmp_path, monkeypatch):
    image_path = tmp_path / "person.jpg"
    _make_image(image_path)
    monkeypatch.setattr(ppe_zoom, "_person_boxes", lambda image, weights: [(50, 40, 250, 360)])
    seen = []

    class FakeLLM:
        def analyze_images(self, prompt, paths, task=None):
            seen.extend(paths)
            assert all(Path(p).exists() for p in paths)
            return {"face_visible": True, "protected": False, "goggles_position": "absent", "reason": "x"}

    before = set(tmp_path.iterdir())
    result = ppe_zoom.scan_image(FakeLLM(), image_path, work_dir=tmp_path)
    assert result["status"] == "ok"
    assert seen
    assert all(not Path(p).exists() for p in seen)
    assert set(tmp_path.iterdir()) == before


def test_w3_lab_18_scans_with_same_stem_do_not_reuse_crop_name(tmp_path, monkeypatch):
    work_dir = tmp_path / "crops"
    work_dir.mkdir()
    img_a = tmp_path / "a" / "person.jpg"
    img_b = tmp_path / "b" / "person.jpg"
    _make_image(img_a)
    _make_image(img_b)
    monkeypatch.setattr(ppe_zoom, "_person_boxes", lambda image, weights: [(50, 40, 250, 360)])
    seen = []

    class FakeLLM:
        def analyze_images(self, prompt, paths, task=None):
            seen.extend(paths)
            return {"face_visible": True, "protected": False, "goggles_position": "absent", "reason": "x"}

    ppe_zoom.scan_image(FakeLLM(), img_a, work_dir=work_dir)
    ppe_zoom.scan_image(FakeLLM(), img_b, work_dir=work_dir)
    assert len(seen) == 2
    assert len(set(seen)) == 2
    assert not any(Path(p).exists() for p in seen)


# ---------------------------------------------------------------------------
# W3-LAB-19: lab coat is relaxed with person, as the module doc promises.
# ---------------------------------------------------------------------------
def test_w3_lab_19_large_lab_coat_is_kept_under_relaxed_area_cap():
    box = (0, 0, 600, 1000, 0.9, "lab coat")
    assert clean([box], 1000, 1000) == [box]


def test_w3_lab_19_lab_coat_bounds_and_other_classes_stay_bounded():
    assert clean([(0, 0, 950, 1000, 0.9, "lab coat")], 1000, 1000) == []
    assert clean([(0, 0, 600, 1000, 0.9, "test tube")], 1000, 1000) == []

"""Regression tests for W3-LAB-03..10 (r896 P1 fixes)."""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest
from PIL import Image

import ppe_zoom
from lab_items import LabItem, LabItemRecognizer, merge_frame_items
from labware_label_policy import classify_labware
from prelabel_clean import clean
from reagent_rules import _named_match, check_incompatibility, load_rules
from risk_coverage_policy import apply_coverage_to_findings, coverage_for
from risk_registry import ALL_RISK_TYPES, SENSOR_FUSION_RISK_TYPES

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "knowledge" / "lab_items_taxonomy.json"


class _FakeLLM:
    is_simulated = False

    def __init__(self, items=None):
        self.items = items or []

    def analyze_images(self, prompt, image_paths, task="perception"):
        assert task == "lab_inventory"
        return {"items": self.items}


def _image(tmp_path):
    path = tmp_path / "lab.jpg"
    Image.new("RGB", (100, 100), "white").save(path)
    return path


def _label_box(x1, y1, x2, y2):
    return [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]


def _install_fake_ocr(monkeypatch, rows):
    class _FakeRapidOCR:
        def __call__(self, _path):
            return rows, 0.01

    fake_module = types.ModuleType("rapidocr_onnxruntime")
    fake_module.RapidOCR = _FakeRapidOCR
    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime", fake_module)


def _reagent(name, *, source="ocr_label", instance_id="", label_text=None, confidence=0.9):
    return LabItem(
        name=name, category="试剂", confidence=confidence,
        bbox_norm_xyxy=[0.1, 0.1, 0.4, 0.4], source=source,
        label_text=name if label_text is None else label_text,
        instance_id=instance_id,
    )


# ---------------------------------------------------------------------------
# W3-LAB-03: conflicting reagent names must not be merged across frames.
# ---------------------------------------------------------------------------
def test_w3_lab_03_conflicting_reagent_names_across_frames_are_not_merged():
    merged = merge_frame_items([
        ("f1.jpg", [_reagent("乙醇", source="inventory")]),
        ("f2.jpg", [_reagent("丙酮", source="ocr_label")]),
    ])
    assert len(merged) == 2
    assert {row["name"] for row in merged} == {"乙醇", "丙酮"}
    assert not any(row["name"] == "乙醇" and row["source"] == "ocr_label" for row in merged)
    assert not any("；" in str(row.get("label_text") or "") for row in merged)


def test_w3_lab_03_conflicting_names_with_same_legacy_instance_id_are_not_merged():
    merged = merge_frame_items([
        ("f1.jpg", [_reagent("乙醇", source="inventory", instance_id="legacy-same-id")]),
        ("f2.jpg", [_reagent("丙酮", source="ocr_label", instance_id="legacy-same-id")]),
    ])
    assert len(merged) == 2
    assert {row["name"] for row in merged} == {"乙醇", "丙酮"}


def test_w3_lab_03_same_reagent_name_still_merges_across_frames():
    merged = merge_frame_items([
        ("f1.jpg", [_reagent("乙醇", source="ocr_label")]),
        ("f2.jpg", [_reagent("乙醇", source="ocr_label")]),
    ])
    assert len(merged) == 1
    assert merged[0]["name"] == "乙醇"
    assert merged[0]["source"] == "ocr_label"


# ---------------------------------------------------------------------------
# W3-LAB-04: the default area prefilter must not defeat person's 0.9 cap.
# ---------------------------------------------------------------------------
def test_w3_lab_04_large_person_is_kept_under_its_relaxed_area_cap():
    out = clean([(0, 0, 600, 1000, 0.9, "person")], 1000, 1000)
    assert out == [(0, 0, 600, 1000, 0.9, "person")]


def test_w3_lab_04_person_still_uses_its_own_bounds():
    assert clean([(0, 0, 950, 1000, 0.9, "person")], 1000, 1000) == []  # > 0.9
    assert clean([(0, 0, 5, 1000, 0.9, "person")], 1000, 1000) == []  # < 0.01
    assert clean([(0, 0, 600, 1000, 0.9, "beaker")], 1000, 1000) == []  # non-person <= 0.55


# ---------------------------------------------------------------------------
# W3-LAB-05: in_experiment must gate the glassware exemption.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("flag", [False, None, "false", 0])
def test_w3_lab_05_in_experiment_must_be_true_for_exemption(flag):
    r = classify_labware(
        "beaker", in_experiment=flag, label_state="missing", label_visibility="clearly_visible",
    )
    assert r["decision"] == "human_review"
    assert r["risk_type"] is None


def test_w3_lab_05_true_still_exempts_and_storage_rule_is_unchanged():
    assert classify_labware(
        "beaker", in_experiment=True, label_state="missing", label_visibility="clearly_visible",
    )["decision"] == "exempt_no_risk"
    assert classify_labware(
        "reagent_bottle", in_experiment=False, label_state="missing", label_visibility="clearly_visible",
    )["decision"] == "reagent_label_risk"


# ---------------------------------------------------------------------------
# W3-LAB-06: named-pair matching must not match a shorter or different name.
# ---------------------------------------------------------------------------
def _substance(name, hazard_class=""):
    return {"name": name, "aliases": [], "hazard_class": hazard_class, "storage": ""}


def test_w3_lab_06_water_is_not_hydrogen_peroxide_and_ethanolamine_is_not_ethanol():
    assert _named_match({"name": "水", "aliases": []}, ["双氧水"]) is False
    assert _named_match({"name": "乙醇胺", "aliases": []}, ["乙醇"]) is False
    assert _named_match({"name": "丙酮酸", "aliases": []}, ["丙酮"]) is False
    assert _named_match({"name": "无水硫酸铜", "aliases": []}, ["硫酸"]) is False
    assert _named_match({"name": "ethanolamine", "aliases": []}, ["ethanol"]) is False


def test_w3_lab_06_valid_qualified_names_still_match():
    assert _named_match({"name": "无水乙醇", "aliases": []}, ["乙醇"]) is True
    assert _named_match({"name": "稀盐酸", "aliases": []}, ["盐酸"]) is True
    assert _named_match({"name": "乙醇溶液", "aliases": []}, ["乙醇"]) is True
    assert _named_match({"name": "Ethanol 95%", "aliases": []}, ["ethanol"]) is True
    assert _named_match({"name": "双氧水", "aliases": []}, ["过氧化氢", "双氧水"]) is True


def test_w3_lab_06_named_warning_does_not_fire_for_water_plus_acetone():
    rules = load_rules()
    warnings = check_incompatibility([
        _substance("水", "inert"), _substance("丙酮", "flammable"),
    ], rules)
    named = [w for w in warnings if w.get("kind") == "named"]
    assert named == []
    warnings2 = check_incompatibility([
        _substance("乙醇胺", "base"), _substance("硝酸", "acid"),
    ], rules)
    assert [w for w in warnings2 if w.get("kind") == "named"] == []
    # The real named pairs still fire.
    warnings3 = check_incompatibility([
        _substance("无水乙醇", "flammable"), _substance("硝酸", "acid"),
    ], rules)
    assert any(w.get("kind") == "named" for w in warnings3)


# ---------------------------------------------------------------------------
# W3-LAB-07: inventory-only reagents participate in OCR reagent matching.
# ---------------------------------------------------------------------------
def _custom_inventory(tmp_path):
    path = tmp_path / "inventory.json"
    path.write_text(json.dumps({"items": [{
        "item_id": "inv_acn", "name": "乙腈", "aliases": ["acetonitrile"],
        "hazard_class": "flammable", "storage": "柜X",
    }]}, ensure_ascii=False), encoding="utf-8")
    return path


def test_w3_lab_07_inventory_only_reagent_can_be_recognized_from_ocr(tmp_path, monkeypatch):
    image = _image(tmp_path)
    _install_fake_ocr(monkeypatch, [(_label_box(5, 5, 60, 20), "乙腈 acetonitrile", 0.96)])
    rec = LabItemRecognizer(_FakeLLM([]), TAXONOMY, _custom_inventory(tmp_path), use_ocr=True)
    assert "乙腈" in rec._taxonomy_prompt()
    items, _ = rec.recognize(image)
    assert [item.name for item in items] == ["乙腈"]
    assert items[0].source == "ocr_label"
    assert items[0].inventory_id == "inv_acn"


def test_w3_lab_07_existing_inventory_item_does_not_duplicate_taxonomy(tmp_path):
    inv = tmp_path / "inv.json"
    inv.write_text(json.dumps({"items": [{"item_id": "i1", "name": "乙醇", "aliases": ["酒精"]}]},
                              ensure_ascii=False), encoding="utf-8")
    rec = LabItemRecognizer(_FakeLLM([]), TAXONOMY, inv, use_ocr=False)
    assert [r["name"] for r in rec.reagents].count("乙醇") == 1


def test_w3_lab_07_vlm_self_report_remains_unconfirmed_even_if_inventory_has_it(tmp_path):
    rec = LabItemRecognizer(
        _FakeLLM([{"name": "乙腈", "category": "试剂", "confidence": 0.95,
                   "evidence": "试剂瓶", "label_text": "乙腈", "bbox_xyxy": [5, 5, 50, 50]}]),
        TAXONOMY, _custom_inventory(tmp_path), use_ocr=False,
    )
    items, _ = rec.recognize(_image(tmp_path))
    assert len(items) == 1 and items[0].name == "未确认试剂"
    assert items[0].source == "vlm_unconfirmed"
    assert items[0].inventory_id == ""


# ---------------------------------------------------------------------------
# W3-LAB-08: registered sensor-fusion risk types are not "unmapped".
# ---------------------------------------------------------------------------
def test_w3_lab_08_all_registered_risk_types_are_known_to_coverage_policy():
    for risk_type in ALL_RISK_TYPES:
        cov = coverage_for(risk_type)
        assert cov.get("known_type") is True, risk_type
        assert cov.get("status") != "unmapped", risk_type
    for risk_type in SENSOR_FUSION_RISK_TYPES:
        cov = coverage_for(risk_type)
        assert cov.get("auto_positive_allowed") is False, risk_type


def test_w3_lab_08_sensor_finding_is_not_counted_as_coverage_gap():
    result = apply_coverage_to_findings([{
        "risk_type": "gas_exposure", "severity": "high", "status": "confirmed",
        "needs_human_review": True,
    }])
    finding = result["findings"][0]
    assert finding["coverage_status"] != "unmapped"
    assert finding["coverage_gap"] is False
    assert result["coverage_gap_count"] == 0
    assert finding["auto_decision_allowed"] is False
    assert finding["needs_human_review"] is True
    assert result["coverage_gap_findings"] == []


# ---------------------------------------------------------------------------
# W3-LAB-09: full-image goggles only veto when near a detected person's head.
# ---------------------------------------------------------------------------
def _install_fake_yolo(monkeypatch, boxes, names):
    class _Box:
        def __init__(self, cls, xyxy):
            self.cls = cls
            self.xyxy = [xyxy]

    class _Result:
        def __init__(self):
            self.names = names
            self.boxes = [_Box(cls, xyxy) for cls, xyxy in boxes]

    class _FakeYOLO:
        def __init__(self, key):
            self.key = key

        def __call__(self, image, **kwargs):
            return [_Result()]

    fake = types.ModuleType("ultralytics")
    fake.YOLO = _FakeYOLO
    monkeypatch.setitem(sys.modules, "ultralytics", fake)


def _goggles_call(tmp_path, monkeypatch, boxes):
    tmp_path.mkdir(parents=True, exist_ok=True)
    image = _image(tmp_path)
    weights = tmp_path / "weights.pt"
    weights.write_text("fake", encoding="utf-8")
    _install_fake_yolo(monkeypatch, boxes, {0: "person", 1: "goggles"})
    return ppe_zoom.has_goggles(image, weights=weights)


def test_w3_lab_09_table_goggles_do_not_count_as_worn(tmp_path, monkeypatch):
    # Person at left; spare goggles far away at the right/bottom.
    assert _goggles_call(tmp_path, monkeypatch, [
        (0, [10, 10, 40, 60]), (1, [75, 80, 90, 95]),
    ]) is False


def test_w3_lab_09_goggles_near_person_head_are_associated(tmp_path, monkeypatch):
    assert _goggles_call(tmp_path, monkeypatch, [
        (0, [10, 10, 40, 60]), (1, [15, 12, 35, 28]),
    ]) is True
    # A goggles box without any person can not be a worn-goggles veto either.
    assert _goggles_call(tmp_path / "noperson", monkeypatch, [
        (1, [5, 5, 20, 20]),
    ]) is False


# ---------------------------------------------------------------------------
# W3-LAB-10: low-confidence OCR text must not confirm a reagent.
# ---------------------------------------------------------------------------
def test_w3_lab_10_low_confidence_ocr_does_not_confirm(tmp_path, monkeypatch):
    image = _image(tmp_path)
    _install_fake_ocr(monkeypatch, [(_label_box(0, 0, 60, 20), "Ethanol 99.5%", 0.11)])
    rec = LabItemRecognizer(_FakeLLM([]), TAXONOMY, None, use_ocr=True)
    items, _ = rec.recognize(image)
    assert items == []


def test_w3_lab_10_high_confidence_ocr_still_confirms(tmp_path, monkeypatch):
    image = _image(tmp_path)
    _install_fake_ocr(monkeypatch, [(_label_box(0, 0, 60, 20), "Ethanol 99.5%", 0.96)])
    rec = LabItemRecognizer(_FakeLLM([]), TAXONOMY, None, use_ocr=True)
    items, _ = rec.recognize(image)
    assert [item.name for item in items] == ["乙醇"]

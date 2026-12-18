"""ChemEq25 -> lab_items -> risk_rules consumption audit regression tests.

Uses the real updated taxonomy and the real YOLO label->LabItem path via a tiny
fake detector, then checks which labels can actually feed risk predicates.
No model weights, GPU or network are used.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from lab_items import LabItemRecognizer
import risk_rules as rr

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "knowledge" / "lab_items_taxonomy.json"
CONFIG = ROOT / "models" / "lab_items_yolo.expert_router_chemeq25.json"
CHEMEQ_LABELS = tuple(
    json.loads(CONFIG.read_text(encoding="utf-8"))["branches"]["chemeq25"]["classes"]
)


class _OneLabelDetector:
    available = True

    def __init__(self, label: str):
        self.label = label

    def detect(self, image_path):
        return [{
            "label": self.label, "confidence": 0.8,
            "bbox_xyxy": [0, 0, 50, 50], "source": "expert:chemeq25",
        }]


@pytest.fixture(scope="module")
def mapped_rows(tmp_path_factory):
    """Run every ChemEq25 runtime label through _yolo_items + normalize_item_rows."""
    image_path = tmp_path_factory.mktemp("chemeq25_rows") / "blank.jpg"
    Image.new("RGB", (100, 100), "white").save(image_path)
    recognizer = LabItemRecognizer(
        None, TAXONOMY, None, use_ocr=False, yolo_detector=_OneLabelDetector("beaker"),
    )
    rows = {}
    for label in CHEMEQ_LABELS:
        recognizer.yolo_detector = _OneLabelDetector(label)
        items, _note = recognizer._yolo_items(image_path)
        assert len(items) == 1, label
        row = rr.normalize_item_rows([x.to_dict() for x in items])[0]
        rows[label] = row
    return rows


def test_mapped_chemeq25_rule_capability_matrix(mapped_rows):
    """Only alcohol_lamp is a heat candidate; only two reagent-bottle names are
    reagent candidates; no ChemEq25 class is a combustible without extra facts."""
    heat = sorted(label for label, row in mapped_rows.items() if rr._is_heat(row))
    reagents = sorted(label for label, row in mapped_rows.items() if rr._is_reagent(row))
    combustibles = sorted(label for label, row in mapped_rows.items() if rr._is_combustible(row))
    looks_reagent = sorted(label for label, row in mapped_rows.items() if rr._looks_like_reagent_container(row))

    assert heat == ["alcohol_lamp"]
    assert reagents == ["nessler_reagent_bottle", "reagent_bottle"]
    assert combustibles == []
    assert looks_reagent == ["nessler_reagent_bottle", "reagent_bottle"]


def test_alcohol_lamp_is_heat_candidate_but_active_is_unknown(mapped_rows):
    row = mapped_rows["alcohol_lamp"]
    assert row["name"] == "酒精灯"
    assert rr._is_heat(row) is True
    # YOLO class alone says nothing about whether the lamp is lit.
    assert rr._heat_active(row) is None
    assert rr.evaluate_risk({"items": [row], "scene_zone": "wet_lab"}) == []


def test_nessler_reagent_bottle_only_yields_uncertain_label_candidate(mapped_rows):
    row = mapped_rows["nessler_reagent_bottle"]
    assert row["name"] == "奈斯勒试剂瓶"
    assert rr._is_reagent(row) is True
    findings = rr.evaluate_risk({"items": [row], "scene_zone": "wet_lab"})
    assert len(findings) == 1
    finding = findings[0]
    assert finding["risk_type"] == "reagent_management"
    assert finding["rule_id"] == "RR-REAGENT-LABEL-001"
    assert finding["status"] == "uncertain"
    assert finding["severity"] == "uncertain"
    assert finding["confidence"] <= 0.49


def test_volumetric_flask_is_not_reagent_container_even_with_stray_label_check(mapped_rows):
    row = mapped_rows["volumetric_flask"]
    assert row["name"] == "容量瓶"
    assert rr._is_reagent(row) is False
    assert rr._looks_like_reagent_container(row) is False
    check = {
        "item_id": row["id"], "check_type": "label", "source": "label_precheck",
        "label_status": "missing", "label_check_complete": True,
        "label_region_visible": True, "ghs_visible": False,
        "label_text": "", "confidence": 0.95,
    }
    # Before the taxonomy v2 fix this produced a false confirmed reagent finding.
    assert rr.evaluate_risk({"items": [row], "reagent_checks": [check]}) == []


def test_wash_bottle_requires_material_fact_to_become_fuel(mapped_rows):
    row = mapped_rows["wash_bottle"]
    assert row["name"] == "洗瓶"
    assert rr._is_combustible(row) is False
    assert rr.evaluate_risk({"items": [row], "scene_zone": "wet_lab"}) == []

    # Only an explicit structured material/hazard fact may turn it into a fuel.
    fuel = dict(row)
    fuel.update({
        "id": "fuel", "material": "plastic", "hazard_class": "combustible",
        "identity_source": "structured_fact", "source": "structured_fact",
        "confidence": 0.95,
    })
    heat = dict(mapped_rows["alcohol_lamp"])
    heat.update({"id": "heat", "active": True, "confidence": 0.95})
    assert rr._is_combustible(fuel) is True

    facts = {
        "items": [heat, fuel],
        "relations": [{
            "left_id": "heat", "right_id": "fuel", "distance_cm": 20,
            "distance_verified": True, "same_surface": True,
            "protective_barrier": False, "confidence": 0.9,
        }],
    }
    findings = rr.evaluate_risk(facts)
    assert len(findings) == 1
    assert findings[0]["risk_type"] == "flammable_near_heat"
    assert findings[0]["status"] == "confirmed"


def test_round_bottom_flask_variants_are_glassware_not_risk_facts(mapped_rows):
    for label in ("round_bottom_flask", "round_bottom_flask_2_neck", "round_bottom_flask_3_neck"):
        row = mapped_rows[label]
        assert row["name"] == "圆底烧瓶"
        assert rr._is_heat(row) is False
        assert rr._is_reagent(row) is False
        assert rr._is_combustible(row) is False
        assert rr.evaluate_risk({"items": [row], "scene_zone": "wet_lab"}) == []

"""R2 src-rules P2 回归：package import、OCR 空值、policy gate 输入校验、CLI、PPE 去重/上下文。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import risk_rules as rr  # noqa: E402
from risk_policy_gate import evaluate_candidate  # noqa: E402
from risk_policy_profile import load_policy  # noqa: E402

POLICY = load_policy()


def test_r2_rules_02_package_import_evaluate_risk_works():
    code = "import src.risk_rules as rr; print(len(rr.evaluate_risk({})))"
    out = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT),
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "0"


def test_r2_rules_03_empty_ocr_does_not_wipe_readable_manual_label():
    items = [{"id": "i1", "name": "盐酸", "label_text": "盐酸", "label_status": "present",
              "source": "manual", "confidence": 0.9}]
    out = rr._link_ocr(items, [{"item_id": "i1", "label_text": "", "label_status": "missing"}])
    assert out[0]["label_text"] == "盐酸"
    assert out[0]["label_status"] == "conflict"
    assert out[0].get("label_check_conflict") is True


def test_r2_rules_04_null_placeholder_does_not_block_context():
    ctx = {"visible_liquid_or_leak": True, "blocks_aisle_or_exit": True}
    a = evaluate_candidate(POLICY, {"risk_type": "spill_or_obstruction",
                                     "visible_liquid_or_leak": None,
                                     "blocks_aisle_or_exit": None}, ctx)
    b = evaluate_candidate(POLICY, {"risk_type": "spill_or_obstruction"}, ctx)
    assert a["decision"] == b["decision"] == "risk_candidate"


@pytest.mark.parametrize("dist", [None, float("nan"), -1, "500"])
def test_r2_rules_05_invalid_distance_is_human_review(dist):
    cand = {"risk_type": "flammable_near_heat", "heat_active": True,
            "distinct_flammable": True, "same_bench": True, "no_barrier": True}
    if dist is not None:
        cand["distance_cm"] = dist
    r = evaluate_candidate(POLICY, cand)
    assert r["decision"] == "human_review"


def test_r2_rules_05_valid_distance_still_risk_candidate():
    cand = {"risk_type": "flammable_near_heat", "heat_active": True,
            "distinct_flammable": True, "same_bench": True, "no_barrier": True,
            "distance_cm": 10}
    assert evaluate_candidate(POLICY, cand)["decision"] == "risk_candidate"


def test_r2_rules_06_nan_residual_heat_age_is_not_suppressed():
    cand = {"risk_type": "flammable_near_heat", "heat_active": False, "residual_heat": True,
            "last_heat_off_age_s": float("nan"), "distinct_flammable": True,
            "same_bench": True, "no_barrier": True, "distance_cm": 10}
    assert evaluate_candidate(POLICY, cand)["decision"] == "human_review"


def test_r2_rules_07_present_ppe_string_is_not_split_into_chars():
    r = evaluate_candidate(POLICY, {"risk_type": "ppe_missing", "hands_on_at_bench": True,
                                     "present_ppe": "lab_coat,goggles,gloves"})
    assert r["decision"] == "suppressed"
    r2 = evaluate_candidate(POLICY, {"risk_type": "ppe_missing", "hands_on_at_bench": True,
                                      "present_ppe": 123})
    assert r2["decision"] == "human_review"


def test_r2_rules_08_show_policy_hash_without_candidate_json():
    import extended_hazard_policy as ehp
    assert ehp.main(["--show-policy-hash"]) == 0


def test_r2_rules_09_ppe_duplicate_prefers_complete_row():
    incomplete = {"person_id": "p1", "visible": False, "goggles": None,
                  "gloves": None, "coat": None, "confidence": 0.9}
    complete = {"person_id": "p1", "visible": True, "face_visible": True,
                "hands_visible": True, "body_visible": True, "goggles": False,
                "gloves": True, "coat": True, "chemical_handling": True,
                "confidence": 0.95, "source": "ppe_precheck", "check_type": "ppe"}
    facts = {"ppe_checks": [incomplete], "ppe_precheck": {"people": [complete]}}
    rows = rr._ppe_rows(facts)
    assert len(rows) == 1
    assert rows[0]["visible"] is True and rows[0]["goggles"] is False


def test_r2_rules_10_chemical_task_context_counts_as_active_chemical():
    person = {"person_id": "p1", "visible": True, "face_visible": True, "hands_visible": True,
              "body_visible": True, "goggles": True, "gloves": False, "coat": True,
              "confidence": 0.95, "source": "ppe_precheck", "check_type": "ppe",
              "location": "wet_lab", "evidence": "正在倾倒试剂"}
    out = rr.evaluate_risk({"ppe_checks": [person]})
    ppe = [f for f in out if f["risk_type"] == "ppe_missing"]
    assert ppe and ppe[0]["status"] == "confirmed" and ppe[0]["severity"] == "high"

"""Tests for A4 reagent guard prototype r778 (dev diagnostic only; not production wired)."""
import json, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from a4_reagent_guard import guard_reagent_slot, apply_guard_to_candidates, GUARD_NAME  # noqa: E402


def test_ordinary_glassware_true_drops_even_with_missing_label():
    r = guard_reagent_slot({"ordinary_glassware": True, "label_state": "missing", "label_visibility": "clearly_visible"})
    assert r["decision"] == "drop" and r["risk_type"] is None and r["reason"] == "ordinary_glassware_true"


@pytest.mark.parametrize("ls", ["missing", "illegible"])
def test_label_missing_or_illegible_clearly_visible_risk(ls):
    r = guard_reagent_slot({"ordinary_glassware": False, "label_state": ls, "label_visibility": "clearly_visible"})
    assert r["decision"] == "risk" and r["risk_type"] == "reagent_management"


@pytest.mark.parametrize("kw", [
    {"ordinary_glassware": None, "label_state": "missing", "label_visibility": "clearly_visible"},
    {"ordinary_glassware": False, "label_state": None, "label_visibility": "close"},
    {"ordinary_glassware": False, "label_state": "unknown", "label_visibility": "clearly_visible"},
    {"ordinary_glassware": False, "label_state": "readable", "label_visibility": "close"},
    {"ordinary_glassware": False, "label_state": "missing", "label_visibility": "distant"},
])
def test_insufficient_fields_human_review(kw):
    assert guard_reagent_slot(kw)["decision"] == "human_review"


def test_explicit_kwargs_and_none():
    assert guard_reagent_slot(None, ordinary_glassware="false", label_state="missing", label_visibility="clearly_visible")["decision"] == "risk"
    assert guard_reagent_slot(None)["decision"] == "human_review"
    with pytest.raises(TypeError):
        guard_reagent_slot("not-a-mapping")


def test_apply_guard_to_candidates_counts_and_no_mutation():
    cands = [{"id": "a", "reagent_slot": {"ordinary_glassware": True, "label_state": "missing", "label_visibility": "clearly_visible"}},
             {"id": "b", "reagent_slot": {"ordinary_glassware": False, "label_state": "illegible", "label_visibility": "clearly_visible"}},
             {"id": "c", "reagent_slot": {"ordinary_glassware": None, "label_state": None, "label_visibility": "close"}}]
    before = json.dumps(cands, sort_keys=True)
    out = apply_guard_to_candidates(cands)
    assert out["counts"] == {"drop": 1, "risk": 1, "human_review": 1}
    assert out["production_wired"] is False and out["guard"] == GUARD_NAME
    assert json.dumps(cands, sort_keys=True) == before
    with pytest.raises(TypeError):
        apply_guard_to_candidates("bad")


def test_replay_normal30_dev_report_tp3_fp0_human7_tn18():
    report = ROOT / "reports" / "fusion" / "a4_fp_guard_analysis_r773.json"
    if not report.exists():
        pytest.skip("normal30 guard report missing")
    data = json.loads(report.read_text(encoding="utf-8"))
    rows = data["rows"]; assert len(rows) == 22
    buckets = {"tp": 0, "fp": 0, "human_review": 0, "tn": 0}
    name_map = {"drop_ordinary_glassware": "drop", "auto_risk_reagent": "risk", "human_review": "human_review"}
    for r in rows:
        g = guard_reagent_slot(r["reagent_slot"])
        assert g["decision"] == name_map[r["guard_decision"]], r["sample_id"]
        ref = r["ref_r773"]
        if g["decision"] == "risk":
            buckets["tp" if ref == "risk" else "fp"] += 1
        elif g["decision"] == "human_review":
            buckets["human_review"] += 1
        else:
            buckets["tn"] += 1
    buckets["tn"] += 6  # 6 normal non-candidates (28 valid -22 candidates)
    assert buckets == {"tp": 3, "fp": 0, "human_review": 7, "tn": 18}
    assert data["guard_replay_normal30"]["tp"] == 3 and data["guard_replay_normal30"]["fp"] == 0


def test_second_dev_set_r750_reagent_slots_agree_14_of_14():
    """r750 structured fields: 14 reagent slots (pos_a4 3, pos_sh 3, norm_a4 4, norm_sh 4).
    Guard must map Kimi visual verdicts: risk->risk, human_review->human_review, no_risk->drop.
    Second dev set (some normal30 frame overlap); NOT independent validation."""
    p = ROOT / "reports" / "fusion" / "kimi_a4_structured_fields_r750.json"
    if not p.exists():
        pytest.skip("r750 structured fields missing")
    slots = [s for s in json.loads(p.read_text(encoding="utf-8"))["slots"] if s.get("risk_type") == "reagent_management"]
    assert len(slots) == 14
    want = {"risk": "risk", "human_review": "human_review", "no_risk": "drop"}
    for s in slots:
        g = guard_reagent_slot(s["structured_fields"])
        assert g["decision"] == want[s["visual_verdict_under_user_policy"]], s["sample_id"]
    from collections import Counter
    got = Counter(guard_reagent_slot(s["structured_fields"])["decision"] for s in slots)
    assert got == {"risk": 2, "human_review": 7, "drop": 5}

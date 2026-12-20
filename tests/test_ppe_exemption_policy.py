"""Tests for PPE exemption policy r773 (user: PPE missing waived unless user marks high-risk experiment)."""
import copy, json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ppe_exemption_policy import apply_ppe_exemption, apply_ppe_exemption_to_findings, normalize_experiment_risk, is_high_risk_user_marked, load_policy  # noqa: E402


def test_config_confirmed_default_unknown():
    p = load_policy()
    assert p["version"] == "r773" and p["high_only"] is True and p["default_level"] == "unknown"
    assert "高危" in p["user_decision"] and p["confirmed_by_user"] is True


def test_ppe_only_unknown_default_waived_to_no():
    r = apply_ppe_exemption("yes", ["ppe_missing"], None)
    assert r["visual_status"] == "no" and r["risk_types"] == []
    assert r["ppe_waived"] is True and r["ppe_counted"] is False
    assert r["reason"] == "ppe_exempt_unless_user_marks_high_risk"
    assert r["user_input_required"] is True


@pytest.mark.parametrize("level", ["low", "medium", "unknown", "", "HIGH?", "definitely", 5])
def test_ppe_only_non_high_or_invalid_waived(level):
    r = apply_ppe_exemption("yes", ["ppe_missing"], level)
    assert r["visual_status"] == "no" and r["risk_types"] == [] and r["ppe_waived"] is True


@pytest.mark.parametrize("status", ["yes", "partial"])
def test_ppe_only_high_kept(status):
    r = apply_ppe_exemption(status, ["ppe_missing"], "high")
    assert r["visual_status"] == status and r["risk_types"] == ["ppe_missing"]
    assert r["ppe_waived"] is False and r["ppe_counted"] is True
    assert r["reason"] == "ppe_missing_counts_high_risk_user_marked"
    assert r["authoritative_level"] == "high_user_entered"


def test_high_is_case_insensitive_only_user_value():
    assert apply_ppe_exemption("yes", ["ppe_missing"], " HIGH ")["ppe_counted"] is True
    assert is_high_risk_user_marked("high") and not is_high_risk_user_marked("medium")


def test_mixed_ppe_plus_reagent_unknown_keeps_other_status():
    r = apply_ppe_exemption("yes", ["ppe_missing", "reagent_management"], None)
    assert r["visual_status"] == "yes" and r["risk_types"] == ["reagent_management"]
    assert r["ppe_waived"] is True and r["ppe_counted"] is False


def test_mixed_partial_heat_waives_ppe_keeps_partial():
    r = apply_ppe_exemption("partial", ["ppe_missing", "flammable_near_heat"], "unknown")
    assert r["visual_status"] == "partial" and r["risk_types"] == ["flammable_near_heat"]


def test_mixed_high_keeps_both():
    r = apply_ppe_exemption("yes", ["ppe_missing", "reagent_management"], "high")
    assert r["visual_status"] == "yes" and set(r["risk_types"]) == {"ppe_missing", "reagent_management"} and r["ppe_counted"] is True


def test_non_ppe_unchanged_and_no_user_input_required():
    r = apply_ppe_exemption("yes", ["reagent_management"], "high")
    assert r["visual_status"] == "yes" and r["risk_types"] == ["reagent_management"]
    assert r["ppe_waived"] is False and r["ppe_counted"] is False and r["reason"] == "no_ppe_claim"
    assert r["user_input_required"] is False


def test_no_status_with_ppe_and_other_behaviour():
    r = apply_ppe_exemption("no", ["ppe_missing"], None)
    assert r["visual_status"] == "no" and r["risk_types"] == [] and r["ppe_waived"] is True


def test_inputs_not_mutated():
    types = ["ppe_missing", "reagent_management"]; before = copy.deepcopy(types)
    apply_ppe_exemption("yes", types, "low")
    assert types == before


def test_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        apply_ppe_exemption("maybe", ["ppe_missing"], "high")
    with pytest.raises(TypeError):
        apply_ppe_exemption("yes", "ppe_missing", "high")
    with pytest.raises(TypeError):
        apply_ppe_exemption("yes", [1], "high")


def test_no_auto_high_or_auto_confirm_fields():
    r = apply_ppe_exemption("yes", ["ppe_missing"], None)
    assert "confirmed" not in r or r.get("confirmed") in (False, None)
    for k in ("confirmed_findings", "auto_confirm", "auto_confirm_allowed"):
        assert r.get(k, 0) is False or r.get(k, 0) == 0


def _findings_sample():
    return [{"risk_type": "ppe_missing", "severity": "medium", "evidence": "no goggles"},
            {"risk_type": "reagent_management", "severity": "high", "evidence": "unlabeled"}]


def test_findings_default_waives_ppe_keeps_other():
    fs = _findings_sample(); before = copy.deepcopy(fs)
    out = apply_ppe_exemption_to_findings(fs, None)
    assert out["high_risk_experiment"] is False and out["exempted_count"] == 1
    assert [x["risk_type"] for x in out["findings"]] == ["reagent_management"]
    assert out["exempted_findings"][0]["risk_type"] == "ppe_missing" and out["exempted_findings"][0]["ppe_exempted"] is True
    assert out["findings"][0].get("ppe_exempted") is None
    assert fs == before  # input not mutated
    assert out["policy"] == "ppe_exemption_policy_r773"


def test_findings_high_keeps_all():
    fs = _findings_sample()
    out = apply_ppe_exemption_to_findings(fs, "high")
    assert out["high_risk_experiment"] is True and out["exempted_count"] == 0
    assert [x["risk_type"] for x in out["findings"]] == ["ppe_missing", "reagent_management"]
    assert out["user_input_required"] is False


def test_findings_low_medium_unknown_waive_ppe():
    for lvl in ("low", "medium", "unknown", None, "garbage"):
        out = apply_ppe_exemption_to_findings(_findings_sample(), lvl)
        assert out["exempted_count"] == 1 and out["high_risk_experiment"] is False


def test_findings_no_ppe_unchanged():
    fs = [{"risk_type": "spill_or_obstruction", "severity": "high"}]
    out = apply_ppe_exemption_to_findings(fs, "unknown")
    assert out["findings"] == fs and out["exempted_count"] == 0 and out["user_input_required"] is False


def test_findings_empty_and_invalid():
    out = apply_ppe_exemption_to_findings([], "high")
    assert out["findings"] == [] and out["exempted_count"] == 0
    with pytest.raises(TypeError):
        apply_ppe_exemption_to_findings("not-list", None)

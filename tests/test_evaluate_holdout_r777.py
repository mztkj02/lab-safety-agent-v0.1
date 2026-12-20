"""Tests for holdout r777 preregistered scoring harness."""
import csv, json, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import evaluate_holdout_r777 as ev  # noqa: E402

MAN = ROOT / "data" / "real_ehs_independent_holdout_r777" / "manifest.json"


def _gold():
    return ev.load_gold(MAN)


def _write_preds(tmp_path, mapping, name="preds.csv"):
    p = tmp_path / name
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sample_id", "predicted_risk_types", "auto_decision_allowed"]); w.writeheader()
        for sid, val in mapping.items():
            if isinstance(val, tuple):
                types, auto = val
            else:
                types, auto = val, "true"
            w.writerow({"sample_id": sid, "predicted_risk_types": types, "auto_decision_allowed": auto})
    return p


def test_perfect_predictions(tmp_path):
    g = _gold(); m = {sid: ";".join(x["gold_types"]) for sid, x in g.items()}
    p = _write_preds(tmp_path, m); preds = ev.load_predictions(p); r = ev.score(g, preds)
    o = r["overall"]
    assert o["positives_total"] == 25 and o["hits_conservative"] == 25 and o["misses_conservative"] == 0
    assert o["miss_rate_conservative"] == 0.0 and o["miss_rate_auto_only"] == 0.0
    assert o["auto_false_positive_samples"] == 0
    assert r["per_type"]["reagent_management"]["tp"] == 20 and r["per_type"]["reagent_management"]["support_total"] == 20
    assert r["per_type"]["flammable_near_heat"]["tp"] == 3
    assert r["per_type"]["spill_or_obstruction"]["tp"] == 1
    assert r["per_type"]["packaging_damage"]["tp"] == 2
    assert r["per_type"]["reagent_management"]["recall_broad"] == 1.0 and r["per_type"]["reagent_management"]["precision_broad"] == 1.0
    assert r["gap_type_guard_ok"] is True and r["gap_type_auto_violations"] == []
    assert set(r["support_warning"]["types_below_min_support"]) == {"flammable_near_heat", "spill_or_obstruction", "packaging_damage"}
    assert r["unknown_sample_ids"] == [] and r["missing_sample_ids"] == []


def test_all_abstain_conservative_miss_is_one(tmp_path):
    g = _gold(); m = {sid: ("ABSTAIN", "true") for sid in g}
    r = ev.score(g, ev.load_predictions(_write_preds(tmp_path, m))); o = r["overall"]
    assert o["hits_conservative"] == 0 and o["misses_conservative"] == 25 and o["abstain_positives"] == 25
    assert o["miss_rate_conservative"] == 1.0 and o["auto_positives"] == 0 and o["miss_rate_auto_only"] is None
    assert o["abstain_negatives"] == 28 and o["auto_false_positive_samples"] == 0
    assert r["per_type"]["reagent_management"]["tp"] == 0 and r["per_type"]["reagent_management"]["recall_broad"] == 0.0
    assert r["gap_type_guard_ok"] is True


def test_auto_abstain_flag_false_forces_abstain(tmp_path):
    g = _gold(); p = _write_preds(tmp_path, {sid: ("reagent_management", "false") for sid in g})
    r = ev.score(g, ev.load_predictions(p)); assert r["overall"]["auto_positives"] == 0 and r["overall"]["miss_rate_conservative"] == 1.0


def test_empty_auto_predictions_all_missed(tmp_path):
    g = _gold(); p = _write_preds(tmp_path, {sid: ("", "true") for sid in g})
    r = ev.score(g, ev.load_predictions(p)); o = r["overall"]
    assert o["misses_conservative"] == 25 and o["miss_rate_conservative"] == 1.0 and o["auto_positives"] == 25
    assert o["miss_rate_auto_only"] == 1.0
    assert o["auto_false_positive_samples"] == 0


def test_gap_type_auto_prediction_is_violation(tmp_path):
    g = _gold(); neg = next(sid for sid, x in g.items() if x["gold_status"] == "no")
    m = {sid: ";".join(x["gold_types"]) for sid, x in g.items()}; m[neg] = "food_or_drink"
    r = ev.score(g, ev.load_predictions(_write_preds(tmp_path, m)))
    assert r["gap_type_guard_ok"] is False and len(r["gap_type_auto_violations"]) == 1
    assert r["overall"]["auto_false_positive_samples"] == 1
    assert r["per_type"]["food_or_drink"]["fp"] == 1 and r["per_type"]["food_or_drink"]["evaluated"] is False


def test_missing_prediction_counts_as_abstain_and_unknown_reported(tmp_path):
    g = _gold(); pos = next(sid for sid, x in g.items() if x["gold_status"] == "yes")
    m = {sid: ";".join(x["gold_types"]) for sid, x in g.items() if sid != pos}; m["zzz_unknown"] = "reagent_management"
    r = ev.score(g, ev.load_predictions(_write_preds(tmp_path, m)))
    assert r["missing_sample_ids"] == [pos] and r["unknown_sample_ids"] == ["zzz_unknown"]
    assert r["overall"]["abstain_positives"] == 1 and r["overall"]["misses_conservative"] == 1
    assert r["overall"]["miss_rate_conservative"] == round(1 / 25, 4)


def test_duplicate_sample_id_rejected_and_bad_columns(tmp_path):
    g = _gold(); sid = next(iter(g))
    p = tmp_path / "dup.csv"; p.write_text("sample_id,predicted_risk_types\n%s,\n%s,\n" % (sid, sid), encoding="utf-8")
    with pytest.raises(ValueError): ev.load_predictions(p)
    p2 = tmp_path / "bad.csv"; p2.write_text("sample_id,foo\nx,y\n", encoding="utf-8")
    with pytest.raises(ValueError): ev.load_predictions(p2)


def test_cli_writes_report(tmp_path):
    g = _gold(); p = _write_preds(tmp_path, {sid: ";".join(x["gold_types"]) for sid, x in g.items()})
    out = tmp_path / "report.json"
    rc = ev.main(["--predictions", str(p), "--out", str(out)])
    assert rc == 0 and out.exists()
    rep = json.loads(out.read_text(encoding="utf-8")); assert rep["overall"]["misses_conservative"] == 0 and rep["n_gold"] == 53

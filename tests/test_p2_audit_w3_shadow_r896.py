"""R896 P2 audit W3-SH-07..18 — shadow risk P2 fixes.

Read-only/temporary fixtures only. Tests are grouped by original finding id.
W3-SH-18 is a claim/counterexample test: the hybrid union is not guaranteed to
beat the rule baseline on F1; see the corrected comments in risk_forecast.py.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import shadow_evidence_store as ses  # noqa: E402
from autonomous_risk_orchestrator import compute_record_hash  # noqa: E402
from shadow_evidence_store import (  # noqa: E402
    GENESIS,
    REVIEW_MIRROR_TYPE,
    ShadowEvidenceStore,
)
from src import autonomous_risk_shadow as ars  # noqa: E402
from src.risk_forecast import (  # noqa: E402
    FEATURE_NAMES,
    RISK_TYPES,
    RiskForecaster,
    _load_samples,
    evaluate_forecast,
    extract_features,
)


# ---------------------------------------------------------------------------
# shared fixtures
# ---------------------------------------------------------------------------
def _write_report(path: Path, sample_id: str, findings=None, facts=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({
            "sample_id": sample_id,
            "findings": findings or [],
            "analysis_errors": [],
            "config": {"risk_facts": [{"facts": facts or {}}]},
        }),
        encoding="utf-8",
    )


def _ppe_facts(**overrides):
    person = {
        "person_id": "p1", "goggles": False, "gloves": True, "coat": True,
        "source": "ppe_precheck", "check_type": "ppe", "confidence": 0.9,
        "visible": True, "face_visible": True, "hands_visible": True, "body_visible": True,
        "task_type": "chemical", "chemical_handling": True, "zone": "bench",
    }
    person.update(overrides)
    return {"ppe_checks": [person]}


def _train_fixture_reports(tmp_path: Path):
    reports = tmp_path / "reports"
    reports.mkdir()
    labels = tmp_path / "labels.csv"
    labels.write_text(
        "sample_id,risk_type\ns1,normal\ns2,ppe_missing\ns3,spill_or_obstruction\n",
        encoding="utf-8",
    )
    _write_report(reports / "s1_report.json", "s1")
    _write_report(
        reports / "s2_report.json", "s2",
        findings=[{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
        facts=_ppe_facts(),
    )
    _write_report(
        reports / "s3_report.json", "s3",
        findings=[{"risk_type": "spill_or_obstruction", "status": "confirmed", "confidence": 0.9}],
    )
    return reports, labels


# ---------------------------------------------------------------------------
# W3-SH-07: zero labelled samples must fail loudly, not emit NaN
# ---------------------------------------------------------------------------
def test_w3_sh07_evaluate_empty_reports_raises(tmp_path):
    reports = tmp_path / "empty"
    reports.mkdir()
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\nx1,normal\n", encoding="utf-8")

    with pytest.raises(ValueError):
        evaluate_forecast(reports, labels, RiskForecaster())


def test_w3_sh07_metrics_serialize_with_strict_json(tmp_path):
    reports = tmp_path / "reports"
    _write_report(reports / "s1_report.json", "s1")
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\ns1,normal\n", encoding="utf-8")

    metrics = evaluate_forecast(reports, labels, RiskForecaster())
    json.dumps(metrics, allow_nan=False)  # must not contain NaN/Infinity


# ---------------------------------------------------------------------------
# W3-SH-08: saved per-type thresholds are actually used by forecast()
# ---------------------------------------------------------------------------
def test_w3_sh08_forecast_uses_per_type_thresholds():
    forecaster = RiskForecaster()
    for model in forecaster.models.values():
        model.weights = [0.0] * len(FEATURE_NAMES)
        model.bias = 0.8  # sigmoid(0.8) ~= 0.69
    report = {"sample_id": "x", "findings": [], "config": {"risk_facts": [{"facts": {}}]}}

    forecaster.thresholds = {rt: 0.6 for rt in RISK_TYPES}
    low = forecaster.forecast(report)
    forecaster.thresholds = {rt: 0.9 for rt in RISK_TYPES}
    high = forecaster.forecast(report)

    assert set(low["predicted_risks"]) == set(RISK_TYPES)
    assert high["predicted_risks"] == []


# ---------------------------------------------------------------------------
# W3-SH-09: from_dict rejects bad feature/weight dimensionality at load time
# ---------------------------------------------------------------------------
def test_w3_sh09_from_dict_rejects_weight_feature_length_mismatch():
    data = {
        "feature_names": ["only_one"],
        "models": {rt: {"weights": [1.0, 2.0], "bias": 0.0} for rt in RISK_TYPES},
    }
    with pytest.raises(ValueError, match="weight"):
        RiskForecaster.from_dict(data)


def test_w3_sh09_from_dict_rejects_missing_risk_model():
    data = {
        "feature_names": list(FEATURE_NAMES),
        "models": {"ppe_missing": {"weights": [0.0] * len(FEATURE_NAMES), "bias": 0.0}},
    }
    with pytest.raises(ValueError, match="ppe_missing|missing"):
        RiskForecaster.from_dict(data)


# ---------------------------------------------------------------------------
# W3-SH-10: unlabeled reports are skipped + counted, not treated as normal
# ---------------------------------------------------------------------------
def test_w3_sh10_unlabeled_reports_are_skipped_and_counted(tmp_path):
    reports = tmp_path / "reports"
    _write_report(reports / "x1_report.json", "x1")
    _write_report(reports / "y1_report.json", "y1")  # deliberately no label row
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\nx1,normal\n", encoding="utf-8")

    metrics = evaluate_forecast(reports, labels, RiskForecaster())

    assert metrics["sample_count"] == 1
    assert [row["sample_id"] for row in metrics["per_sample"]] == ["x1"]
    assert metrics["label_coverage"]["unlabeled"] == 1
    assert metrics["label_coverage"]["missing_sample_ids"] == ["y1"]
    assert len(_load_samples(reports, labels)) == 1


def test_w3_sh10_all_unlabeled_raises_instead_of_all_negative(tmp_path):
    reports = tmp_path / "reports"
    _write_report(reports / "y1_report.json", "y1")
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\nx1,normal\n", encoding="utf-8")

    with pytest.raises(ValueError):
        evaluate_forecast(reports, labels, RiskForecaster())


# ---------------------------------------------------------------------------
# W3-SH-11: shadow evidence source names the gate's actual invariant
# ---------------------------------------------------------------------------
def test_w3_sh11_source_exposes_gate_confirmed_emitted_not_auto_allowed():
    gate_out = {
        "schema": "x", "frame_decision": "human_review_required",
        "invariants": {"confirmed_emitted": False},
    }
    cand = {
        "risk_type": "fire", "decision": "human_review_required",
        "any_high_confidence": False, "bound_object_ids": [],
    }
    out = ars._project_candidate(cand, gate_out, {})
    source = out["evidence"]["source"]
    assert source.get("gate_confirmed_emitted") is False
    assert "gate_auto_confirm_allowed" not in source


# ---------------------------------------------------------------------------
# W3-SH-12: inconsistent gate frame + auto candidates must fail closed
# ---------------------------------------------------------------------------
def test_w3_sh12_auto_candidates_require_reentry_gate_frame(monkeypatch):
    def fake_gate(guard, gateway, min_candidate_confidence=0.7):
        return {
            "frame_decision": "no_candidate", "frame_reasons": [],
            "candidates": [{
                "risk_type": "ppe_missing", "decision": "rule_reentry_required",
                "any_high_confidence": True, "bound_object_ids": [],
                "confidence_support": "high", "max_confidence": 0.9,
            }],
            "confirmed_findings": 0, "abstention_classes": [],
            "human_review_required": False, "guard_status": "ok",
            "guard_needs_human_review": False, "guard_violations": [],
            "invariants": {"confirmed_emitted": False}, "schema": "x",
        }

    monkeypatch.setattr(ars.abstention_confidence_gate,
                        "apply_confidence_and_abstention", fake_gate)
    out = ars.run_autonomous_risk_shadow(
        {"inventory": [], "class_checks": {}, "risk_candidates": []}, {},
    )
    assert out["frame_decision"] == "human_review_required"
    assert out["candidates"][0]["decision"] == "auto_candidate"  # shadow label, not a frame decision


# ---------------------------------------------------------------------------
# W3-SH-13: two store instances must serialize across threads/processes
# ---------------------------------------------------------------------------
def test_w3_sh13_two_store_instances_serialize_append_mirror(tmp_path, monkeypatch):
    root = tmp_path / "store"
    a = ShadowEvidenceStore(root, fsync=False)
    b = ShadowEvidenceStore(root, fsync=False)
    for store in (a, b):
        original = store.load_ledger

        def slow_load(*args, _original=original, **kwargs):
            result = _original(*args, **kwargs)
            time.sleep(0.2)
            return result

        monkeypatch.setattr(store, "load_ledger", slow_load)

    barrier = threading.Barrier(2)
    results: list[dict] = []

    def worker(store, i):
        barrier.wait(timeout=5)
        results.append(store.append_mirror_record({
            "record_type": "p2_test_mirror_r896", "worker": i,
        }))

    threads = [threading.Thread(target=worker, args=(s, i)) for i, s in enumerate((a, b))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert all(r.get("ok") is True for r in results), results
    ledger, _ = a.load_ledger(recover_tail=False)
    assert len(ledger) == 2
    assert a.verify_ledger(verify_bindings=False)["ok"] is True


# ---------------------------------------------------------------------------
# W3-SH-14: fallback append/verify hashes agree (orchestrator import absent)
# ---------------------------------------------------------------------------
def test_w3_sh14_fallback_hash_matches_append(tmp_path, monkeypatch):
    monkeypatch.setattr(ses, "_orch_verify_ledger", None)
    monkeypatch.setattr(ses, "_orch_compute_record_hash", None)
    store = ShadowEvidenceStore(tmp_path / "store", fsync=False)

    res = store.append_mirror_record({
        "record_type": "feedback_mirror_r841", "feedback_id": "f1", "case_id": "c1",
    })
    assert res["ok"] is True
    verify = store.verify_ledger(verify_bindings=False)
    assert verify["ok"] is True and verify["n_records"] == 1


# ---------------------------------------------------------------------------
# W3-SH-15: corrupt audit during binding verify must fail closed
# ---------------------------------------------------------------------------
def test_w3_sh15_audit_read_error_sets_verify_not_ok(tmp_path):
    store = ShadowEvidenceStore(tmp_path / "store", fsync=False)
    store.audit_path.write_text("not-json\n", encoding="utf-8")

    res = store.verify_review_bindings(entries=[])
    assert res["ok"] is False
    assert any(e.get("error") == "audit_read_failed" for e in res.get("errors", []))


# ---------------------------------------------------------------------------
# W3-SH-16: withdraw mirrors validate their own required fields
# ---------------------------------------------------------------------------
def test_w3_sh16_withdraw_mirror_missing_fields_is_reported(tmp_path):
    store = ShadowEvidenceStore(tmp_path / "store", fsync=False)
    entries = [{
        "index": 0,
        "record": {"record_type": REVIEW_MIRROR_TYPE, "action": "withdraw"},
    }]

    res = store.verify_review_bindings(entries=entries)
    codes = {e.get("error") for e in res.get("errors", [])}
    assert "withdraw_mirror_missing_field" in codes


# ---------------------------------------------------------------------------
# W3-SH-17: train() must not pick thresholds on the training labels
# ---------------------------------------------------------------------------
def test_w3_sh17_train_keeps_fixed_threshold_no_train_set_f1_tuning(tmp_path):
    reports, labels = _train_fixture_reports(tmp_path)
    from src.risk_forecast import _load_samples
    samples = _load_samples(reports, labels)
    forecaster = RiskForecaster.train(samples)

    assert set(forecaster.thresholds.values()) == {0.5}


# ---------------------------------------------------------------------------
# W3-SH-18: hybrid union is not guaranteed >= rule on F1 (counterexample)
# ---------------------------------------------------------------------------
def test_w3_sh18_hybrid_union_can_lower_macro_f1(tmp_path):
    reports = tmp_path / "reports"
    _write_report(
        reports / "s1_report.json", "s1",
        findings=[{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
        facts=_ppe_facts(),
    )
    _write_report(reports / "s2_report.json", "s2")
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\ns1,ppe_missing\ns2,normal\n", encoding="utf-8")

    forecaster = RiskForecaster()
    for model in forecaster.models.values():
        model.weights = [0.0] * len(FEATURE_NAMES)
        model.bias = 3.0  # high probability for every type, including the normal sample

    metrics = evaluate_forecast(reports, labels, forecaster)
    assert metrics["rule_macro_f1"] > metrics["hybrid_macro_f1"]

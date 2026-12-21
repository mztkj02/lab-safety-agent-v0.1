"""风险预测与校准/自进化 v2 模块测试（迭代新增）。"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

from src.calibration import (  # noqa: E402
    aurc,
    brier_score,
    compare_runs,
    evaluate_calibration,
    expected_calibration_error,
    maximum_calibration_error,
    mcnemar_test,
    paired_bootstrap,
    reliability_curve,
    risk_coverage_curve,
)
from src.evolution_v2 import (  # noqa: E402
    classify_case,
    mine_hard_cases,
    paired_gate,
)
from src.risk_forecast import (  # noqa: E402
    FEATURE_NAMES,
    RISK_TYPES,
    RiskForecaster,
    evaluate_forecast,
    extract_features,
)


# ---------------------------------------------------------------------------
# calibration
# ---------------------------------------------------------------------------
def test_calibration_metrics_perfect_and_worst():
    assert expected_calibration_error([1, 0, 1, 0], [0.99, 0.01, 0.99, 0.01]) < 0.02
    assert maximum_calibration_error([1, 0, 1, 0], [0.99, 0.01, 0.99, 0.01]) < 0.02
    assert brier_score([1, 0, 1, 0], [0.99, 0.01, 0.99, 0.01]) < 0.01
    # 完全反预测：ECE 应接近 1
    assert expected_calibration_error([1, 0, 1, 0], [0.01, 0.99, 0.01, 0.99]) > 0.9
    assert brier_score([1, 0], [0.0, 1.0]) == pytest.approx(1.0)


def test_reliability_and_risk_coverage_curves():
    y_true = [1, 0, 1, 0, 1, 0, 1, 0]
    y_prob = [0.9, 0.8, 0.7, 0.6, 0.4, 0.3, 0.2, 0.1]
    curve = reliability_curve(y_true, y_prob, n_bins=5)
    assert len(curve) == 5
    assert all("mean_confidence" in row and "accuracy" in row for row in curve)
    rc = risk_coverage_curve(y_true, y_prob, n_points=5)
    assert len(rc) >= 2
    assert all("coverage" in row and "accuracy" in row for row in rc)
    a = aurc(y_true, y_prob)
    assert 0.0 <= a <= 1.0
    # 完美排序时 AURC 应很低
    assert aurc([1, 1, 0, 0], [0.99, 0.98, 0.02, 0.01]) < 0.25


def test_mcnemar_and_paired_bootstrap():
    a = [True] * 10 + [False] * 10
    b = [True] * 10 + [True] * 10
    res = mcnemar_test(a, b)
    assert res["a_only_correct"] == 0
    assert res["b_only_correct"] == 10
    assert res["p_value"] < 0.01
    same = mcnemar_test(a, a)
    assert same["p_value"] == 1.0
    boot = paired_bootstrap([1, 0, 1, 0, 1, 0], [1, 1, 1, 1, 1, 0], n_boot=200, seed=7)
    assert "ci_low" in boot and "ci_high" in boot
    assert boot["mean_diff"] == pytest.approx(-2 / 6, abs=1e-3)


def test_evaluate_calibration_and_compare_runs(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    labels = tmp_path / "labels.csv"
    labels.write_text("sample_id,risk_type\ns1,normal\ns2,ppe_missing\n", encoding="utf-8")
    (reports / "s1_report.json").write_text(json.dumps({
        "sample_id": "s1", "findings": [], "analysis_errors": [],
    }), encoding="utf-8")
    (reports / "s2_report.json").write_text(json.dumps({
        "sample_id": "s2", "analysis_errors": [],
        "findings": [{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
    }), encoding="utf-8")
    ev = evaluate_calibration(reports, labels)
    assert ev["sample_count"] == 2
    assert 0.0 <= ev["ece"] <= 1.0
    assert "reliability" in ev and "risk_coverage" in ev
    a = tmp_path / "a"; a.mkdir()
    (a / "s1_report.json").write_text(json.dumps({"sample_id": "s1", "findings": [], "analysis_errors": []}), encoding="utf-8")
    (a / "s2_report.json").write_text(json.dumps({"sample_id": "s2", "findings": [], "analysis_errors": []}), encoding="utf-8")
    cmp = compare_runs(a, reports, labels)
    assert cmp["exact_match_accuracy_a"] == pytest.approx(0.5)
    assert cmp["exact_match_accuracy_b"] == pytest.approx(1.0)
    assert cmp["mcnemar"]["b_only_correct"] == 1


# ---------------------------------------------------------------------------
# risk_forecast
# ---------------------------------------------------------------------------
def _sample_report(findings=None, rule_confirmed=None, rule_uncertain=None, **extra):
    rule_confirmed = rule_confirmed or []
    rule_uncertain = rule_uncertain or []
    report = {
        "sample_id": "x",
        "findings": findings or [],
        "analysis_errors": [],
        "config": {"risk_facts": [{"facts": {}}], "rule_findings": [{"findings": []}]},
    }
    report.update(extra)
    return report


def _ppe_facts(**overrides):
    person = {
        "person_id": "p1", "goggles": False, "gloves": True, "coat": True,
        "source": "ppe_precheck", "check_type": "ppe", "confidence": 0.9,
        "visible": True, "face_visible": True, "hands_visible": True, "body_visible": True,
        "task_type": "chemical", "chemical_handling": True, "zone": "bench",
    }
    person.update(overrides)
    return {"ppe_checks": [person]}


def test_extract_features_shape_and_values():
    report = _sample_report(
        findings=[{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
        lab_items=[{"label": "goggles", "confidence": 0.8}],
    )
    report["config"]["risk_facts"] = [{"facts": _ppe_facts()}]
    x = extract_features(report)
    assert x.shape == (len(FEATURE_NAMES),)
    assert len(RISK_TYPES) == 5
    idx = {name: i for i, name in enumerate(FEATURE_NAMES)}
    assert x[idx["rule_ppe_missing_confirmed"]] == 1.0
    assert x[idx["yolo_ppe_missing_count"]] >= 1.0
    assert x[idx["rule_any_confirmed"]] == 1.0


def test_forecaster_train_predict_roundtrip(tmp_path):
    samples = []
    for i in range(8):
        report = _sample_report(
            findings=[{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}] if i % 2 == 0 else [],
        )
        report["config"]["risk_facts"] = [{"facts": _ppe_facts()}]
        samples.append((extract_features(report), {"ppe_missing"} if i % 2 == 0 else set()))
    forecaster = RiskForecaster.train(samples)
    out = forecaster.forecast(_sample_report(
        findings=[{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}]))
    assert "probabilities" in out and "predicted_risks" in out
    assert set(out["probabilities"]) == set(RISK_TYPES)
    assert 0.0 <= out["overall_score"] <= 1.0
    assert out["overall_level"] in {"low", "medium", "high"}
    path = tmp_path / "model.json"
    forecaster.save(path)
    loaded = RiskForecaster.load(path)
    assert loaded.forecast(_sample_report())["probabilities"] == pytest.approx(out["probabilities"])


def test_forecast_hybrid_keeps_rule_confirmed_and_respects_uncertain(tmp_path):
    # 规则 confirmed 的结论必须保留；规则 uncertain 的类型不被模型高概率覆盖
    report = _sample_report(
        findings=[{"risk_type": "reagent_management", "status": "uncertain", "confidence": 0.4}],
    )
    forecaster = RiskForecaster.train([(extract_features(report), set()) for _ in range(6)])
    # 人为让模型对所有类型给高概率
    for rt in RISK_TYPES:
        forecaster.models[rt].weights = [0.0] * len(FEATURE_NAMES)
        forecaster.models[rt].bias = 3.0
    out = forecaster.forecast(report)
    assert out["rule_confirmed"] == []
    assert "reagent_management" not in out["predicted_risks"]  # 规则明确 uncertain 时不并入
    report2 = _sample_report(
        findings=[{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
    )
    report2["config"]["risk_facts"] = [{"facts": _ppe_facts()}]
    out2 = forecaster.forecast(report2)
    assert "ppe_missing" in out2["rule_confirmed"]
    assert "ppe_missing" in out2["predicted_risks"]
    assert out2["overall_level"] == "high"


def test_evaluate_forecast_hybrid_fixture_observation_not_a_guarantee(tmp_path):
    # 仅是本固定 fixture 上的观察：规则 ∪ 模型的并集可能因新增 FP 降低 F1；
    # 不得把它当作「混合 F1 永远不低于规则」的保证（反例见 W3-SH-18）。
    reports = tmp_path / "reports"; reports.mkdir()
    labels = tmp_path / "labels.csv"
    labels.write_text(
        "sample_id,risk_type\ns1,normal\ns2,ppe_missing\ns3,spill_or_obstruction\n", encoding="utf-8")
    (reports / "s1_report.json").write_text(json.dumps({
        "sample_id": "s1", "findings": [], "analysis_errors": [],
        "config": {"risk_facts": [{"facts": {}}], "rule_findings": [{"findings": []}]},
    }), encoding="utf-8")
    (reports / "s2_report.json").write_text(json.dumps({
        "sample_id": "s2", "analysis_errors": [],
        "findings": [{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
        "config": {"risk_facts": [{"facts": _ppe_facts()}],
                   "rule_findings": [{"findings": []}]},
    }), encoding="utf-8")
    (reports / "s3_report.json").write_text(json.dumps({
        "sample_id": "s3", "analysis_errors": [],
        "findings": [{"risk_type": "spill_or_obstruction", "status": "confirmed", "confidence": 0.9}],
        "config": {"risk_facts": [{"facts": {}}], "rule_findings": [{"findings": []}]},
    }), encoding="utf-8")
    forecaster = RiskForecaster.train([(extract_features(json.loads((reports / f"s{i}_report.json").read_text(encoding="utf-8"))),
                                        {"ppe_missing"} if i == 2 else ({"spill_or_obstruction"} if i == 3 else set()))
                                       for i in (1, 2, 3)] * 3)
    metrics = evaluate_forecast(reports, labels, forecaster)
    assert metrics["hybrid_macro_f1"] >= metrics["rule_macro_f1"] - 1e-9
    assert "per_type" in metrics and "risk_coverage" in metrics


# ---------------------------------------------------------------------------
# evolution_v2
# ---------------------------------------------------------------------------
def test_classify_case_variants():
    assert classify_case({"ppe_missing"}, {"ppe_missing"})["correct"] is True
    assert classify_case(set(), set())["correct"] is True
    assert classify_case(set(), {"ppe_missing"})["kind"] == "false_positive"
    assert classify_case({"ppe_missing"}, set())["kind"] == "false_negative"
    assert classify_case({"ppe_missing"}, set(), {"ppe_missing"})["root_cause"] == "abstain"
    assert classify_case({"ppe_missing"}, {"reagent_management"})["kind"] == "mixed"
    assert classify_case({"ppe_missing"}, {"ppe_missing", "reagent_management"})["kind"] == "extra_type"
    assert classify_case({"ppe_missing"}, set(), failed=True)["kind"] == "analysis_error"


def test_mine_hard_cases_and_paired_gate(tmp_path):
    # 12 个样本：6 个 normal + 3 个 ppe + 3 个 spill；A 全部漏报，B 全部正确
    labels = tmp_path / "labels.csv"
    rows = ["sample_id,risk_type"]
    for i in range(6):
        rows.append(f"n{i},normal")
    for i in range(3):
        rows.append(f"p{i},ppe_missing")
    for i in range(3):
        rows.append(f"s{i},spill_or_obstruction")
    labels.write_text("\n".join(rows) + "\n", encoding="utf-8")
    a = tmp_path / "a"; a.mkdir()
    b = tmp_path / "b"; b.mkdir()
    for i in range(6):
        (a / f"n{i}_report.json").write_text(json.dumps({
            "sample_id": f"n{i}", "findings": [], "analysis_errors": [],
            "config": {"rule_findings": [{"findings": []}]}}), encoding="utf-8")
        (b / f"n{i}_report.json").write_text(json.dumps({
            "sample_id": f"n{i}", "findings": [], "analysis_errors": [],
            "config": {"rule_findings": [{"findings": []}]}}), encoding="utf-8")
    for i in range(3):
        (a / f"p{i}_report.json").write_text(json.dumps({
            "sample_id": f"p{i}", "findings": [], "analysis_errors": [],
            "config": {"rule_findings": [{"findings": []}]}}), encoding="utf-8")
        (b / f"p{i}_report.json").write_text(json.dumps({
            "sample_id": f"p{i}", "analysis_errors": [],
            "findings": [{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
            "config": {"rule_findings": [{"findings": []}]}}), encoding="utf-8")
        (a / f"s{i}_report.json").write_text(json.dumps({
            "sample_id": f"s{i}", "findings": [], "analysis_errors": [],
            "config": {"rule_findings": [{"findings": []}]}}), encoding="utf-8")
        (b / f"s{i}_report.json").write_text(json.dumps({
            "sample_id": f"s{i}", "analysis_errors": [],
            "findings": [{"risk_type": "spill_or_obstruction", "status": "confirmed", "confidence": 0.9}],
            "config": {"rule_findings": [{"findings": []}]}}), encoding="utf-8")
    hard = mine_hard_cases(a, labels)
    assert hard["sample_count"] == 12
    assert hard["hard_case_count"] == 6
    assert hard["by_root_cause"]["missed_risk"] == 6
    gate = paired_gate(a, b, labels, n_boot=200, seed=1)
    assert gate["delta_macro_f1"] > 0
    assert gate["mcnemar"]["b_only_correct"] == 6
    assert gate["mcnemar"]["p_value"] < 0.05
    assert gate["passed"] is True
    gate2 = paired_gate(a, a, labels, n_boot=50, seed=1)
    assert gate2["delta_macro_f1"] == 0.0
    assert gate2["passed"] is False

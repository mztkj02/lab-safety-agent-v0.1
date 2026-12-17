"""端到端风险评测口径回归测试。"""

import json
from pathlib import Path

import pytest

from evaluate import (
    bootstrap_macro_f1,
    evaluate_run,
    load_predictions,
    render_console,
    render_markdown,
)


def _write_report(tmp_path, sample_id, findings, errors=None):
    path = tmp_path / f"{sample_id}_report.json"
    path.write_text(json.dumps({
        "sample_id": sample_id,
        "findings": findings,
        "analysis_errors": errors or [],
    }, ensure_ascii=False), encoding="utf-8")


def test_unknown_types_go_to_invalid_bucket_not_new_classes(tmp_path):
    _write_report(tmp_path, "r1", [
        {"risk_type": "ppe_missing", "status": "confirmed"},
        {"risk_type": "ppe_missng", "status": "confirmed"},
        {"risk_type": "not_a_risk", "status": "uncertain"},
    ])
    _write_report(tmp_path, "n1", [
        {"risk_type": "food_or_drik", "status": "confirmed"},
    ])

    predictions = load_predictions(tmp_path)
    assert predictions["r1"]["positive"] == {"ppe_missing"}
    assert predictions["r1"]["invalid"] == {"ppe_missng", "not_a_risk"}

    metrics = evaluate_run(
        {"r1": {"ppe_missing"}, "n1": {"normal"}},
        predictions,
    )
    assert [row["risk_type"] for row in metrics["per_class"]] == ["ppe_missing"]
    assert metrics["invalid_prediction_count"] == 3
    assert metrics["invalid_prediction_samples"] == 2
    assert metrics["invalid_prediction_types"] == ["food_or_drik", "not_a_risk", "ppe_missng"]
    assert metrics["invalid_prediction_rate"] == 1.0
    # 无效类型不是合法风险类别，但仍是一次样本级误报。
    assert metrics["false_positive_samples"] == 2
    assert metrics["false_positive_rate_on_normal"] == 1.0
    assert metrics["totals"] == {"tp": 1, "fp": 0, "fn": 0}
    assert metrics["per_class"][0]["fp"] == 0
    assert metrics["micro"]["f1"] == 1.0


@pytest.mark.parametrize("status", ["typo", None])
def test_unknown_status_raises_instead_of_being_silently_dropped(tmp_path, status):
    _write_report(tmp_path, "r1", [
        {"risk_type": "ppe_missing", "status": status},
    ])

    with pytest.raises(ValueError, match="未知风险状态") as exc:
        load_predictions(tmp_path)
    message = str(exc.value)
    assert "r1_report.json" in message
    assert "sample_id='r1'" in message
    assert "risk_type='ppe_missing'" in message


def test_warning_status_is_not_counted_as_risk(tmp_path):
    _write_report(tmp_path, "n1", [
        {"risk_type": "ppe_missing", "status": "warning"},
    ])
    predictions = load_predictions(tmp_path)
    assert predictions["n1"]["warning"] == {"ppe_missing"}
    metrics = evaluate_run({"n1": {"normal"}}, predictions)
    assert metrics["totals"] == {"tp": 0, "fp": 0, "fn": 0}
    assert metrics["false_positive_samples"] == 0
    assert metrics["warning_samples"] == 1
    assert metrics["warning_rate"] == 1.0
    assert metrics["alert_samples"] == 1
    assert metrics["normal_alert_samples"] == 1
    assert metrics["normal_any_alert_rate"] == 1.0


def test_warning_plus_uncertain_is_not_double_counted_as_abstain(tmp_path):
    _write_report(tmp_path, "n1", [
        {"risk_type": "ppe_missing", "status": "warning"},
        {"risk_type": "reagent_management", "status": "uncertain"},
    ])
    metrics = evaluate_run({"n1": {"normal"}}, load_predictions(tmp_path))
    assert metrics["abstain_samples"] == 0
    assert metrics["warning_samples"] == 1
    assert metrics["normal_any_alert_rate"] == 1.0


def test_warning_and_alert_metrics_are_rendered(tmp_path):
    _write_report(tmp_path, "n1", [
        {"risk_type": "ppe_missing", "status": "warning"},
    ])
    metrics = evaluate_run({"n1": {"normal"}}, load_predictions(tmp_path))
    runs = [("demo", Path("reports/demo"), metrics)]

    console = render_console(runs)
    assert "warning=1 (100.0%)" in console
    assert "alert=1 (100.0%)" in console
    assert "normal_any_alert=1 (100.0%)" in console

    markdown = render_markdown(runs)
    assert "| Warning率 | Alert率 | Normal任意Alert率 |" in markdown
    assert "| 1.000 | 1.000 | 1.000 |" in markdown
    assert "warning/alert 率分母为成功分析样本" in markdown
    assert "白名单外类型计样本级误报" in markdown


def test_sensor_fusion_types_are_valid_without_creating_unlabeled_classes(tmp_path):
    _write_report(tmp_path, "n1", [
        {"risk_type": "gas_exposure", "status": "confirmed"},
        {"risk_type": "overheating", "status": "confirmed"},
        {"risk_type": "temperature_rising", "status": "uncertain"},
        {"risk_type": "sensor_high_alarm", "status": "uncertain"},
        {"risk_type": "visual_inferred_risk", "status": "uncertain"},
    ])

    predictions = load_predictions(tmp_path)
    assert predictions["n1"]["positive"] == {"gas_exposure", "overheating"}
    assert predictions["n1"]["abstain"] == {
        "temperature_rising", "sensor_high_alarm", "visual_inferred_risk",
    }
    assert predictions["n1"]["invalid"] == set()

    metrics = evaluate_run({"n1": {"normal"}}, predictions)
    assert metrics["per_class"] == []
    assert metrics["invalid_prediction_count"] == 0
    assert metrics["totals"] == {"tp": 0, "fp": 2, "fn": 0}
    assert metrics["false_positive_rate_on_normal"] == 1.0
    assert metrics["macro"]["f1"] == 0.0
    assert metrics["micro"]["f1"] == 0.0


def test_labeled_sensor_fusion_type_gets_per_class_metrics():
    metrics = evaluate_run(
        {"r1": {"gas_exposure"}, "r2": {"overheating"}},
        {
            "r1": {"positive": {"gas_exposure"}, "failed": False},
            "r2": {"positive": set(), "failed": False},
        },
    )

    assert [row["risk_type"] for row in metrics["per_class"]] == [
        "gas_exposure", "overheating",
    ]
    assert metrics["totals"] == {"tp": 1, "fp": 0, "fn": 1}
    assert metrics["macro"]["f1"] == 0.5


def test_unlabeled_valid_prediction_counts_as_micro_fp_only():
    labels = {"r1": {"ppe_missing"}}
    predictions = {
        "r1": {"positive": {"ppe_missing", "gas_exposure"}, "failed": False},
    }

    metrics = evaluate_run(labels, predictions)
    boot = bootstrap_macro_f1(labels, predictions, n_boot=40)

    assert [row["risk_type"] for row in metrics["per_class"]] == ["ppe_missing"]
    assert metrics["per_class"][0]["fp"] == 0
    assert metrics["macro"]["f1"] == 1.0
    assert metrics["totals"] == {"tp": 1, "fp": 1, "fn": 0}
    assert metrics["micro"]["f1"] == 0.6667
    assert boot["macro_f1"] == 1.0


def test_abstain_labels_are_excluded_from_risk_metrics():
    labels = {"r1": {"ppe_missing"}, "n1": {"normal"}, "a1": {"abstain"}}
    predictions = {
        "r1": {"positive": {"ppe_missing"}, "failed": False},
        "n1": {"positive": set(), "failed": False},
        "a1": {"positive": {"food_or_drink"}, "failed": False},
    }
    metrics = evaluate_run(labels, predictions)
    assert metrics["sample_count"] == 3
    assert metrics["evaluated_samples"] == 2
    assert metrics["abstain_label_samples"] == 1
    assert metrics["risk_samples"] == 1
    assert metrics["normal_samples"] == 1
    assert metrics["totals"] == {"tp": 1, "fp": 0, "fn": 0}
    assert metrics["abstain_label_ids"] == ["a1"]
    assert metrics["abstain_label_positive_samples"] == 1
    assert metrics["abstain_label_positive_count"] == 1


def test_conditional_miss_rate_uses_risk_instances_not_normal_samples():
    labels = {
        "r1": {"ppe_missing", "food_or_drink"},
        "r2": {"ppe_missing"},
        "n1": {"normal"},
    }
    predictions = {
        "r1": {"positive": {"ppe_missing"}, "failed": False},
        "r2": {"positive": set(), "failed": False},
        "n1": {"positive": set(), "failed": False},
    }

    metrics = evaluate_run(labels, predictions)

    assert metrics["totals"] == {"tp": 1, "fp": 0, "fn": 2}
    assert metrics["sample_miss_rate"] == 1.0  # 2 个风险样本均有漏报
    assert metrics["risk_conditional_recall"] == 0.3333  # TP / (TP + FN)
    assert metrics["risk_conditional_miss_rate"] == 0.6667  # FN / (TP + FN)
    assert metrics["false_positive_rate_on_normal"] == 0.0


def test_failed_samples_remain_in_denominators(tmp_path):
    _write_report(tmp_path, "ok_normal", [])
    _write_report(tmp_path, "bad_normal", [], ["API timeout"])
    _write_report(tmp_path, "ok_risk", [
        {"risk_type": "food_or_drink", "status": "confirmed"},
    ])
    _write_report(tmp_path, "bad_risk", [], ["API timeout"])

    metrics = evaluate_run(
        {
            "ok_normal": {"normal"},
            "bad_normal": {"normal"},
            "ok_risk": {"food_or_drink"},
            "bad_risk": {"food_or_drink"},
        },
        load_predictions(tmp_path),
    )

    assert metrics["sample_count"] == 4
    assert metrics["analyzed_samples"] == 2
    assert metrics["failed_samples"] == 2
    assert metrics["failed_normal_samples"] == 1
    assert metrics["failed_risk_samples"] == 1
    assert metrics["failure_rate"] == 0.5
    assert metrics["totals"] == {"tp": 1, "fp": 0, "fn": 1}
    assert metrics["sample_miss_rate"] == 0.5
    assert metrics["risk_conditional_miss_rate"] == 0.5
    assert metrics["normal_samples"] == 2
    assert metrics["analyzed_normal_samples"] == 1


def test_missing_reports_count_as_failures_not_successful_normal():
    labels = {
        "ok_normal": {"normal"},
        "missing_normal": {"normal"},
        "ok_risk": {"ppe_missing"},
        "missing_risk": {"ppe_missing"},
    }
    predictions = {
        "ok_normal": {"positive": set(), "failed": False},
        "ok_risk": {"positive": {"ppe_missing"}, "failed": False},
    }

    metrics = evaluate_run(labels, predictions)
    boot = bootstrap_macro_f1(labels, predictions, n_boot=80)

    assert metrics["sample_count"] == 4
    assert metrics["analyzed_samples"] == 2
    assert metrics["missing_samples"] == 2
    assert metrics["missing_sample_ids"] == ["missing_normal", "missing_risk"]
    assert metrics["missing_rate"] == 0.5
    assert metrics["failed_samples"] == 2
    assert metrics["failed_normal_samples"] == 1
    assert metrics["failed_risk_samples"] == 1
    assert metrics["failure_rate"] == 0.5
    assert metrics["totals"] == {"tp": 1, "fp": 0, "fn": 1}
    assert metrics["sample_miss_rate"] == 0.5
    assert metrics["risk_conditional_miss_rate"] == 0.5
    assert metrics["false_positive_rate_on_normal"] == 0.0
    assert boot["macro_f1"] == metrics["macro"]["f1"]


def test_bootstrap_uses_same_failure_and_whitelist_rules():
    labels = {"ok": {"ppe_missing"}, "bad": {"ppe_missing"}}
    predictions = {
        "ok": {"positive": {"ppe_missing", "typo"}, "failed": False},
        "bad": {"positive": set(), "failed": True},
    }

    metrics = evaluate_run(labels, predictions)
    boot = bootstrap_macro_f1(labels, predictions, n_boot=80)

    assert metrics["macro"]["f1"] == 0.6667
    assert boot["macro_f1"] == metrics["macro"]["f1"]
    assert boot["ci_low"] <= boot["macro_f1"] <= boot["ci_high"]


def test_metrics_are_explicitly_sample_level_without_track_id():
    metrics = evaluate_run(
        {"n1": {"normal"}},
        {"n1": {"positive": set(), "failed": False}},
    )

    assert metrics["evaluation_level"] == "sample"
    assert metrics["event_level_available"] is False
    assert metrics["event_level"] is None

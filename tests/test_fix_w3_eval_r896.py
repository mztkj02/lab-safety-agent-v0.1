# -*- coding: utf-8 -*-
"""W3-EV-01..10 的回归测试：先复现审计报告里的 P1 失败，再锁定修法。"""
from __future__ import annotations

import csv
import json
import sys
import types
from pathlib import Path

import pytest

import abstention_confidence_gate as gate
import calibration
import evaluate
import external_agreement as ea
import toolkit
from tools import CaseMemory, SafetyRuleRetriever, ToolLogger


# --------------------------------------------------------------------------- helpers


def _write_report(directory: Path, sample_id: str, findings=None, **extra) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    payload = {"sample_id": sample_id, "findings": findings or []}
    payload.update(extra)
    path = directory / f"{sample_id}_report.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _write_labels(path: Path, rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["sample_id", "risk_type"])
        writer.writerows(rows)


def _make_registry(project_root: Path, tmp_path: Path) -> toolkit.ToolRegistry:
    return toolkit.ToolRegistry(
        project_root,
        ToolLogger(tmp_path / "tool_calls.jsonl"),
        SafetyRuleRetriever(project_root / "rules" / "lab_safety_rules.json"),
        CaseMemory(tmp_path / "cases.json"),
        tmp_path / "tools",
    )


def _gate_guard(**overrides):
    data = {
        "status": "ok",
        "needs_human_review": False,
        "violations": {},
        "inventory": [],
        "class_checks": {
            "ppe_missing": {"state": "checked_not_found", "valid_object_ids": []},
            "food_or_drink": {"state": "checked_not_found", "valid_object_ids": []},
        },
        "risk_candidates": [],
    }
    data.update(overrides)
    return data


def _gate_candidate(risk_type: str, decision: str = gate.D_REENTRY):
    return {
        "risk_type": risk_type,
        "decision": decision,
        "reasons": [],
        "a4_status": "",
        "confirmed": False,
        "verification_required": True,
    }


def _gateway(candidates, decision: str = "candidates_processed", enabled: bool = True):
    return {
        "enabled": enabled,
        "decision": decision,
        "candidates": list(candidates),
        "summary": {"candidates_total": len(candidates)},
    }


# --------------------------------------------------------------------------- W3-EV-01


def test_w3_ev_01_load_run_reads_nested_report_dirs(tmp_path):
    """calibration 必须和 evaluate 一样读 reports/sessions/<id>/ 子目录。"""
    nested = tmp_path / "sessions" / "20261129_101010_demo"
    _write_report(
        nested,
        "20261129_101010_demo",
        [{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}],
    )
    labels = tmp_path / "labels.csv"
    _write_labels(labels, [("demo", "ppe_missing")])

    loaded = calibration._load_run(tmp_path)
    assert set(loaded) == {"demo"}
    metrics = calibration.evaluate_calibration(tmp_path, labels)
    assert metrics["sample_count"] == 1
    assert metrics["per_sample"][0]["sample_id"] == "demo"


# --------------------------------------------------------------------------- W3-EV-02


def test_w3_ev_02_calibration_uses_label_population_and_reports_exclusions(tmp_path):
    """以 labels 为总体：缺报告显式计数，标签外报告忽略；不能悄悄改变分母。"""
    reports = tmp_path / "reports"
    _write_report(reports, "a", [{"risk_type": "ppe_missing", "status": "confirmed", "confidence": 0.9}])
    _write_report(reports, "outsider", [])
    labels = tmp_path / "labels.csv"
    _write_labels(labels, [("a", "ppe_missing"), ("b", "normal")])

    metrics = calibration.evaluate_calibration(reports, labels)

    assert [row["sample_id"] for row in metrics["per_sample"]] == ["a"]
    assert metrics["sample_count"] == 1
    assert metrics["label_samples"] == 2
    assert metrics["missing_samples"] == 1
    assert metrics["missing_sample_ids"] == ["b"]
    assert metrics["ignored_report_samples"] == 1
    assert metrics["ignored_report_ids"] == ["outsider"]


# --------------------------------------------------------------------------- W3-EV-03


def test_w3_ev_03_failed_report_is_not_confidence_one_and_is_excluded(tmp_path):
    """analysis_errors 的报告不是 100% 置信正例；不能给失败样本打出 ECE/Brier=0。"""
    reports = tmp_path / "reports"
    failed = _write_report(
        reports, "risk1", [], analysis_errors=["analysis failed"],
    )
    labels = tmp_path / "labels.csv"
    _write_labels(labels, [("risk1", "ppe_missing")])

    report = json.loads(failed.read_text(encoding="utf-8"))
    assert calibration._sample_confidence(report) is None

    metrics = calibration.evaluate_calibration(reports, labels)
    assert metrics["sample_count"] == 0
    assert metrics["failed_samples"] == 1
    assert metrics["failed_sample_ids"] == ["risk1"]
    assert metrics["ece"] != metrics["ece"]  # nan，不能是 0.0 的“完美校准”
    assert metrics["brier"] != metrics["brier"]


# --------------------------------------------------------------------------- W3-EV-04


def test_w3_ev_04_toolkit_yolo_failure_is_not_ok_zero_detections(tmp_path, project_root, monkeypatch):
    """实验室 YOLO 加载/推理失败时，detect_objects 不得说“未发现物体”且 ok=True。"""
    weights = tmp_path / "lab_items_yolo.pt"
    weights.write_bytes(b"not-a-real-checkpoint")
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"fake-jpeg")

    class FailingDetector:
        def __init__(self, _weights):
            self.error = "simulated model-load failure"
            self.review_queue_error = ""

        def detect(self, _image):
            return []

    fake_lab_yolo = types.ModuleType("lab_yolo")
    fake_lab_yolo.LabYoloDetector = FailingDetector
    fake_lab_yolo.default_weights = lambda _root: weights
    monkeypatch.setitem(sys.modules, "lab_yolo", fake_lab_yolo)

    registry = _make_registry(project_root, tmp_path)
    monkeypatch.setattr(registry, "_vision_ready", lambda: False)

    result = registry._detect_objects({}, image)
    assert result.ok is False
    assert "失败" in result.observation or "失败" in result.summary
    assert "simulated model-load failure" in (result.observation + result.summary + json.dumps(result.raw, ensure_ascii=False))


# --------------------------------------------------------------------------- W3-EV-05


def test_w3_ev_05_gateway_no_candidate_with_candidates_must_not_return_clean():
    guard = _gate_guard()
    gateway = _gateway([_gate_candidate("ppe_missing", gate.D_HUMAN)], decision="no_candidate")

    out = gate.apply_confidence_and_abstention(guard, gateway)

    assert out["frame_decision"] != gate.F_NO_CANDIDATE
    assert out["human_review_required"] is True
    assert len(out["candidates"]) == 1
    assert out["candidates"][0]["risk_type"] == "ppe_missing"
    assert out["candidates"][0]["decision"] != gate.D_REENTRY


# --------------------------------------------------------------------------- W3-EV-06


def test_w3_ev_06_guard_needs_human_is_not_ignored_on_reentry_candidate():
    guard = _gate_guard(
        needs_human_review=True,
        inventory=[{"id": "o1", "confidence": 0.95}],
        class_checks={"ppe_missing": {"state": "candidate_objects", "valid_object_ids": ["o1"]}},
        risk_candidates=["ppe_missing"],
    )
    gateway = _gateway([_gate_candidate("ppe_missing", gate.D_REENTRY)])

    out = gate.apply_confidence_and_abstention(guard, gateway)

    assert out["guard_needs_human_review"] is True
    assert "guard_needs_human_review" in out["frame_reasons"]
    assert out["human_review_required"] is True
    assert out["frame_decision"] == gate.F_HUMAN


def test_w3_ev_06b_guard_violations_is_not_ignored_on_reentry_candidate():
    guard = _gate_guard(
        violations={"evidence_missing": 2},
        inventory=[{"id": "o1", "confidence": 0.95}],
        class_checks={"ppe_missing": {"state": "candidate_objects", "valid_object_ids": ["o1"]}},
        risk_candidates=["ppe_missing"],
    )
    gateway = _gateway([_gate_candidate("ppe_missing", gate.D_REENTRY)])

    out = gate.apply_confidence_and_abstention(guard, gateway)

    assert out["human_review_required"] is True
    assert out["frame_decision"] == gate.F_HUMAN
    assert "guard_violations:evidence_missing" in out["frame_reasons"]


# --------------------------------------------------------------------------- W3-EV-07


def test_w3_ev_07_gateway_candidate_must_match_guard_risk_candidates():
    guard = _gate_guard(
        inventory=[{"id": "o1", "confidence": 0.95}],
        class_checks={
            "ppe_missing": {"state": "candidate_objects", "valid_object_ids": ["o1"]},
            "food_or_drink": {"state": "checked_not_found", "valid_object_ids": []},
        },
        risk_candidates=["food_or_drink"],
    )
    gateway = _gateway([_gate_candidate("ppe_missing", gate.D_REENTRY)])

    out = gate.apply_confidence_and_abstention(guard, gateway)
    by_rt = {c["risk_type"]: c for c in out["candidates"]}

    assert "ppe_missing" in by_rt
    assert gate.REASON_GATEWAY_MISMATCH in by_rt["ppe_missing"]["reasons"]
    assert by_rt["ppe_missing"]["decision"] != gate.D_REENTRY
    assert out["human_review_required"] is True
    assert out["frame_decision"] == gate.F_HUMAN


# --------------------------------------------------------------------------- W3-EV-08


def test_w3_ev_08_external_interpretation_needs_delta_ci_not_point_delta():
    summary = {
        "zero_shot": {"kappa": 0.20, "non_normal": 0.50},
        "with_exp": {"kappa": 0.26, "non_normal": 0.50},
    }
    helper = getattr(ea, "build_interpretation", None)
    assert callable(helper), "external_agreement 应提供按配对差 CI 判定的纯函数"

    inconclusive = helper(summary, (float("nan"), float("nan")), 324)
    assert "确实编码" not in inconclusive
    assert "更趋一致" not in inconclusive
    assert "不足以" in inconclusive or "不能" in inconclusive or "无法" in inconclusive

    positive = helper(summary, (0.01, 0.11), 324)
    assert "更趋一致" in positive or "一致" in positive


def test_w3_ev_08b_external_report_does_not_equate_ci_overlap_with_noise():
    payload = {
        "meta": {
            "generated_at": "2026-12-21 00:00:00", "n_images": 324, "models": ["m1", "m2"],
            "n_calls": 1296, "interpretation": "（占位）", "limitations": [],
        },
        "zero_shot": {"kappa": 0.20, "kappa_lo": 0.05, "kappa_hi": 0.35,
                      "pairwise": 0.5, "unanimous": 0.4, "non_normal": 0.5},
        "with_exp": {"kappa": 0.26, "kappa_lo": 0.14, "kappa_hi": 0.38,
                     "pairwise": 0.6, "unanimous": 0.5, "non_normal": 0.5},
        "comparison": {"delta_kappa": 0.06, "delta_kappa_ci": [-0.01, 0.13]},
        "distributions": {
            "m1": {"zero_shot": {"normal": 324}, "with_exp": {"normal": 324}},
            "m2": {"zero_shot": {"normal": 324}, "with_exp": {"normal": 324}},
        },
    }
    markdown = ea.render_report(payload)
    ci_block = markdown.split("### κ 的 95%")[1].split("## 逐模型")[0]
    assert "噪声内" not in ci_block
    assert "配对" in ci_block
    assert "[-0.01, 0.13]" in ci_block or "-0.01" in ci_block


def test_w3_ev_08c_paired_delta_kappa_ci_is_paired_and_deterministic():
    ids = [f"i{i}" for i in range(12)]
    labels = ["normal", "ppe_missing", "normal", "spill_or_obstruction"]
    preds = {}
    for model in ("m1", "m2"):
        preds[model] = {}
        for mode in ea.MODES:
            preds[model][mode] = {
                key: ("ppe_missing" if mode == "with_exp" and model == "m1"
                      else labels[(i + (1 if model == "m1" and i % 3 == 0 else 0)) % 4])
                for i, key in enumerate(ids)
            }
    lo, hi = ea.paired_kappa_delta_ci(preds, ids, n_boot=80, seed=7)
    again = ea.paired_kappa_delta_ci(preds, ids, n_boot=80, seed=7)
    assert (lo, hi) == again
    assert lo == lo and hi == hi
    assert lo <= hi
    with pytest.raises(ValueError):
        ea.paired_kappa_delta_ci(preds, ids[:-1] + ["missing"], n_boot=5, seed=7)


# --------------------------------------------------------------------------- W3-EV-09


@pytest.mark.parametrize(
    "ratings",
    [
        [["normal", "normal"], ["normal"]],
        [["normal", "normal"], ["bogus", "bogus"]],
        [["normal", "normal"], ["normal", "ppe_missing", "spill_or_obstruction"]],
    ],
)
def test_w3_ev_09_fleiss_kappa_rejects_ragged_or_unknown_ratings(ratings):
    with pytest.raises(ValueError):
        ea.fleiss_kappa(ratings, list(ea.RISK_TYPES))


def test_w3_ev_09b_run_mode_does_not_store_invalid_risk_type(monkeypatch):
    monkeypatch.setattr(ea.ev, "make_llm", lambda _model: object())
    monkeypatch.setattr(
        ea.ev, "call_model",
        lambda *_a, **_k: {"ok": True, "answer": {"risk_type": "bogus"}, "error": ""},
    )
    record = {
        "id": "x", "image": "x.jpg", "messages": [
            {"role": "system", "content": "s"}, {"role": "user", "content": "u"},
        ],
    }
    out = ea.run_mode("fake-model", [record], "zero_shot", {})
    assert out["preds"] == {}
    assert "x" in out["errors"]
    assert "risk_type" in out["errors"]["x"]


# --------------------------------------------------------------------------- W3-EV-10


def test_w3_ev_10_rejected_non_whitelist_is_not_invalid_or_false_positive(tmp_path):
    _write_report(
        tmp_path, "s1", [{"risk_type": "flamable_near_heat", "status": "rejected"}],
    )
    predictions = evaluate.load_predictions(tmp_path)
    assert predictions["s1"]["rejected"] == {"flamable_near_heat"}
    assert predictions["s1"]["invalid"] == set()

    metrics = evaluate.evaluate_run({"s1": {"normal"}}, predictions)
    assert metrics["rejected_findings"] == 1
    assert metrics["invalid_prediction_samples"] == 0
    assert metrics["invalid_prediction_count"] == 0
    assert metrics["false_positive_samples"] == 0
    assert metrics["false_positive_rate_on_normal"] == 0.0

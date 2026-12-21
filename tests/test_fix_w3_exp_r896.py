# -*- coding: utf-8 -*-
"""W3-EXP-01..05 回归：泄漏防线 / 报告写死 / 漏报口径 / 消融全文 / 报告读取。

每条都对应 code_audit_r896_w3_exp 的 P0/P1 条目；修前应先失败。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import experience_ablation as ab  # noqa: E402
import experience_dataset as ds  # noqa: E402
import experience_eval as ev  # noqa: E402
import experiment_fewshot as fs  # noqa: E402
from src.evolution_v2 import _read_reports  # noqa: E402


# --------------------------------------------------------------- W3-EXP-01
def _mini_root(tmp_path: Path, cases):
    for sub in ("data", "memory", "rules", "configs", "dataset"):
        (tmp_path / sub).mkdir(parents=True, exist_ok=True)
    (tmp_path / "data/web_labels_dev.csv").write_text(
        "sample_id,risk_type,severity,evidence,location,file_path,notes\n"
        "dev_ok,normal,normal,台面干净没有风险,全画面,data/dev_ok.jpg,\n"
        "dev_risk,ppe_missing,medium,人员未戴护目镜,人物头部,data/dev_risk.jpg,\n",
        encoding="utf-8")
    (tmp_path / "data/web_labels_test.csv").write_text(
        "sample_id,risk_type,severity,evidence,location,file_path,notes\n"
        "test_leak,normal,normal,test 标注依据,全画面,data/test_leak.jpg,\n",
        encoding="utf-8")
    (tmp_path / "memory/cases.json").write_text(
        json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "memory/lab_inventory.json").write_text('{"items": []}', encoding="utf-8")
    (tmp_path / "rules/lab_safety_rules.json").write_text("[]", encoding="utf-8")
    (tmp_path / "configs/reagent_compatibility.json").write_text("{}", encoding="utf-8")


def _case(sample_id: str, original: str = "spill_or_obstruction",
          correct: str = "normal") -> dict:
    return {
        "case_id": f"case_{sample_id}", "report_sample_id": sample_id,
        "original_risk_type": original, "correct_risk_type": correct,
        "note": "probe", "reviewer": "probe", "created_at": "2026-12-21 22:50:00",
        "strategy_version": "v-probe",
    }


def test_w3_exp_01_record_correction_rejects_test_leak(tmp_path):
    _mini_root(tmp_path, [_case("test_leak")])
    with pytest.raises(RuntimeError):
        ds.record_correction(tmp_path)
    # 检查必须先于写盘：被拒时不能留下含 test id 的 experience.json
    assert not (tmp_path / "dataset/experience.json").exists()


def test_w3_exp_01_record_correction_dev_case_still_works(tmp_path):
    _mini_root(tmp_path, [_case("dev_ok", original="ppe_missing", correct="normal")])
    info = ds.record_correction(tmp_path)
    assert info["corrections"] == 1
    assert (tmp_path / "dataset/experience.json").exists()


# --------------------------------------------------------------- W3-EXP-02
def _fewshot_payload() -> dict:
    """10 条、1 个模型、4 种方式的合成 payload；所有数字都 != 主结果。"""
    golds = ["normal"] * 6 + ["ppe_missing"] * 2 + ["spill_or_obstruction"] * 2
    labels = ["normal", "ppe_missing", "spill_or_obstruction"]
    rows_by_mode = {}
    for mode in fs.MODES:
        preds = list(golds)
        if mode == "zero_shot":
            preds = ["normal"] * 10
        elif mode == "with_exp":
            preds[-1] = "normal"
        elif mode == "few_shot":
            preds[-1] = "normal"
            preds[-2] = "normal"
        rows = [{"id": f"r{i:02d}", "gold": g, "ok": True, "pred": p}
                for i, (g, p) in enumerate(zip(golds, preds))]
        rows_by_mode[mode] = rows

    def block(mode: str) -> dict:
        rows = rows_by_mode[mode]
        m = ev.score(rows, labels)
        m["accuracy_strict"] = m["accuracy"]
        m["n_failed"] = 0
        return {
            "metrics": m, "rows": rows, "errors": [], "usage_total": {},
            "usage_avg": {"prompt_tokens": 100, "image_tokens": 0,
                          "completion_tokens": 20, "reasoning_tokens": 0},
            "avg_seconds": 1.0,
        }

    model = "TestModel"
    modes = {mode: block(mode) for mode in fs.MODES}
    comp = {"accuracy": (0.1, -0.2, 0.3), "macro_f1": (0.0, -0.1, 0.1),
            "fpr": (0.0, 0.0, 0.0), "verdict": "— 无显著差异"}
    comparisons = {model: {m: dict(comp) for m in fs.MODES[1:]}}
    comparisons[model]["few_shot_vs_with_exp"] = dict(comp)
    comparisons[model]["hybrid_vs_with_exp"] = dict(comp)
    prompt_stats = {mode: {"block_chars": 10, "full_chars": 200,
                           "prompt_tokens": 100.0, "image_tokens": 0.0,
                           "completion_tokens": 20.0, "reasoning_tokens": 0.0}
                    for mode in fs.MODES}
    ablations = [
        {"tag": "a", "set": "S1", "ids": [], "count": 6, "chars": 100,
         "records": 10, "why": "first",
         "models": {model: {"zero_shot": {"accuracy": 0.611},
                            "few_shot": {"accuracy": 0.7, "fpr": 0.1,
                                         "miss_rate": 0.0},
                            "delta_acc": 0.089}}},
        {"tag": "b", "set": "S2", "ids": [], "count": 7, "chars": 120,
         "records": 10, "why": "second",
         "models": {model: {"zero_shot": {"accuracy": 0.722},
                            "few_shot": {"accuracy": 0.8, "fpr": 0.0,
                                         "miss_rate": 0.0},
                            "delta_acc": 0.078}}},
    ]
    return {
        "meta": {"generated_at": "2026-12-21", "total_records": 10,
                 "exp_prompt_chars": 100, "fewshot_chars": 50,
                 "fewshot_count": 1, "concurrency": 2, "temperature": 0.0,
                 "elapsed_seconds": 1.0, "labels": labels},
        "prompt_stats": prompt_stats,
        "results": [{"model": model, "modes": modes, "errors": []}],
        "comparisons": comparisons,
        "fewshot": {"set": "S1", "ids": ["x"], "why": "why", "block": "block",
                    "details": [{"id": "x", "risk_type": "normal",
                                 "confusable": False, "role": "边界"}]},
        "reproducibility": [
            {"model": model, "mode": "zero_shot", "baseline_acc": 0.6,
             "rerun_acc": 0.6, "agree": 9, "n": 10, "note": "1 张判读漂移"},
            {"model": model, "mode": "with_exp", "baseline_acc": 0.9,
             "rerun_acc": 0.9, "agree": 9, "n": 10, "note": "1 张判读漂移"},
        ],
        "ablations": ablations,
    }


def test_w3_exp_02_render_markdown_uses_payload_not_43_constants():
    payload = _fewshot_payload()
    md = fs.render_markdown(payload)
    assert "测试集 10 张里 normal 占 6 张" in md
    assert "43 张" not in md
    assert "0.930" not in md and "0.907" not in md
    # 消融段落必须用本次 payload 里的零样本 acc，而不是写死的 GLM 数字
    assert "0.611" in md and "0.722" in md
    assert "0.814 / 0.837 / 0.861" not in md
    # 结论段落必须由本次 payload 现算
    assert "TestModel" in md
    assert "本次 acc 最高的是 D 混合" in md


# --------------------------------------------------------------- W3-EXP-03
def test_w3_exp_03_miss_rate_counts_failed_risk_as_missed():
    rows = [
        {"id": "r1", "gold": "ppe_missing", "ok": False, "pred": ""},
        {"id": "r2", "gold": "normal", "ok": True, "pred": "normal"},
        {"id": "r3", "gold": "spill_or_obstruction", "ok": True, "pred": "normal"},
        {"id": "r4", "gold": "ppe_missing", "ok": True, "pred": "ppe_missing"},
    ]
    m = ev.score(rows, ["normal", "ppe_missing", "spill_or_obstruction"])
    # 2 条风险样本没被正确识别：1 条调用失败 + 1 条漏成 normal
    assert m["miss_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert set(m["missed_ids"]) == {"r1", "r3"}
    assert m["accuracy"] == pytest.approx(2 / 4, abs=1e-4)


# --------------------------------------------------------------- W3-EXP-04
def test_w3_exp_04_ablation_full_is_not_truncated_compact_block():
    exp = json.loads((ROOT / "dataset/experience.json").read_text(encoding="utf-8"))
    vs = ab.build_variants(exp)
    assert vs["full"] == exp["prompt_block_full"]
    lessons = exp["confusion_lessons"]
    for lesson in lessons:
        head = f"### {lesson['headline']}"
        assert head in vs["full"], lesson["lesson_id"]
        if lesson["kind"] == "misclassification":
            assert head not in vs["no_misclass"], lesson["lesson_id"]
        else:
            assert head in vs["no_misclass"], lesson["lesson_id"]


# --------------------------------------------------------------- W3-EXP-05
def test_w3_exp_05_read_reports_recursive_and_normalized(tmp_path):
    root = tmp_path / "reports"
    (root / "multi").mkdir(parents=True)
    (root / "sessions" / "s1").mkdir(parents=True)
    (root / "multi" / "n1_report.json").write_text(
        json.dumps({"sample_id": "sample_a", "findings": [], "analysis_errors": []}),
        encoding="utf-8")
    (root / "sessions" / "s1" / "20261221_140426_812753_n2_report.json").write_text(
        json.dumps({"sample_id": "sample_b", "findings": [], "analysis_errors": []}),
        encoding="utf-8")
    # 无 sample_id 字段：应退回文件名并剥掉 YYYYMMDD_HHMMSS_ 前缀 -> "c"
    (root / "multi" / "20261221_140426_c_report.json").write_text(
        json.dumps({"findings": [], "analysis_errors": []}), encoding="utf-8")

    reports = _read_reports(root)
    assert set(reports) == {"sample_a", "sample_b", "c"}

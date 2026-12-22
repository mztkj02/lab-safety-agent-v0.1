# -*- coding: utf-8 -*-
"""P2 清零：W3-EXP-06..12 的回归测试（修前应红）。"""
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

import experience_dataset as ds  # noqa: E402
import experience_eval as ev  # noqa: E402
import experiment_fewshot as fs  # noqa: E402
from src.evolution_v2 import _macro_f1, paired_gate  # noqa: E402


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
        "test_x,normal,normal,test 标注依据,全画面,data/test_x.jpg,\n",
        encoding="utf-8")
    (tmp_path / "memory/cases.json").write_text(
        json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "memory/lab_inventory.json").write_text('{"items": []}', encoding="utf-8")
    (tmp_path / "rules/lab_safety_rules.json").write_text("[]", encoding="utf-8")
    (tmp_path / "configs/reagent_compatibility.json").write_text("{}", encoding="utf-8")


def _case(sample_id="dev_ok"):
    return {"case_id": f"case_{sample_id}", "report_sample_id": sample_id,
            "original_risk_type": "ppe_missing", "correct_risk_type": "normal",
            "note": "p2", "reviewer": "p2", "created_at": "2026-12-22 01:40:00",
            "strategy_version": "v-p2"}


# --------------------------------------------------------------- W3-EXP-06
def test_w3_exp_06_record_correction_refreshes_manifest(tmp_path):
    _mini_root(tmp_path, [])
    ds.build(tmp_path, verbose=False)
    manifest_path = tmp_path / "dataset/manifest.json"
    before = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert before["files"]["corrections.jsonl"]["records"] == 0

    (tmp_path / "memory/cases.json").write_text(
        json.dumps([_case()], ensure_ascii=False), encoding="utf-8")
    ds.record_correction(tmp_path)

    after = json.loads(manifest_path.read_text(encoding="utf-8"))
    exp = json.loads((tmp_path / "dataset/experience.json").read_text(encoding="utf-8"))
    assert after["built_at"] == exp["meta"]["built_at"]
    assert after["files"]["experience.json"]["sha256"] == ds._sha256(
        tmp_path / "dataset/experience.json")
    assert after["files"]["corrections.jsonl"]["records"] == 1
    assert after["counts"]["correction_cases"] == 1
    assert after["files"]["sft_dev.jsonl"]["bytes"] == (
        tmp_path / "dataset/sft_dev.jsonl").stat().st_size


# --------------------------------------------------------------- W3-EXP-07
def test_w3_exp_07_stratified_limit_returns_exact_count():
    records = ev.load_eval_records()
    all_classes = {r["gold"]["risk_type"] for r in records}
    for n in (1, 2, 3, 4, 5, 6, 10, 15, 16, 20, 42):
        got = ev.stratified_limit(records, n)
        assert len(got) == n, f"limit={n} -> {len(got)}"
        assert len({r["gold"]["risk_type"] for r in got}) == min(n, len(all_classes))
    assert ev.stratified_limit(records, 0) == records
    assert ev.stratified_limit(records, len(records) + 5) == records


# --------------------------------------------------------------- W3-EXP-08
def _eval_payload():
    labels = ["normal", "ppe_missing"]
    golds = ["normal"] * 6 + ["ppe_missing"] * 4
    z_preds = ["normal"] * 10
    e_preds = list(golds)

    def block(preds):
        rows = [{"id": f"r{i}", "gold": g, "pred": p, "ok": True,
                 "gold_evidence": "", "pred_evidence": ""}
                for i, (g, p) in enumerate(zip(golds, preds))]
        return {"metrics": ev.score(rows, labels), "rows": rows,
                "errors": [], "avg_seconds": 1.0}

    return {
        "meta": {"generated_at": "2026-12-22", "eval_file": "x.jsonl",
                 "total_records": 10, "lessons": 1, "hard_negatives": 1,
                 "rules": 1, "prompt_chars": 10, "labels": labels},
        "results": [{"model": "TestModel", "modes": {
            "zero_shot": block(z_preds), "with_exp": block(e_preds)}}],
    }


def test_w3_exp_08_render_markdown_uses_actual_total_and_class_count():
    md = ev.render_markdown(_eval_payload())
    assert "分母恒为 43" not in md
    assert "分母恒为 10" in md
    assert "全部 6 类" not in md
    assert "43 张图里" not in md
    assert "10 张图里" in md
    assert "2 个" in md


# --------------------------------------------------------------- W3-EXP-09
def _write_report(path: Path, *, positive=(), failed=False, sample_id=""):
    findings = [{"risk_type": rt, "status": "confirmed"} for rt in positive]
    data = {"sample_id": sample_id, "findings": findings,
            "analysis_errors": ["fail"] if failed else []}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _labels(path: Path, rows):
    path.write_text("sample_id,risk_type\n" + "\n".join(f"{s},{r}" for s, r in rows) + "\n",
                    encoding="utf-8")


def test_w3_exp_09_macro_f1_covers_new_whitelist_classes_and_failed(tmp_path):
    from src.evaluate import evaluate_run, load_predictions

    labels_path = tmp_path / "labels.csv"
    _labels(labels_path, [("n1", "normal"), ("p1", "packaging_damage")])
    a = tmp_path / "a"
    b = tmp_path / "b"
    for d in (a, b):
        _write_report(d / "n1_report.json", positive=(), sample_id="n1")
        _write_report(d / "p1_report.json", positive=["packaging_damage"], sample_id="p1")
    labels = {"n1": {"normal"}, "p1": {"packaging_damage"}}
    gate = paired_gate(a, b, labels_path, n_boot=30, seed=1)
    assert gate["a_macro_f1"] == pytest.approx(1.0)

    # failed 报告带 confirmed finding：evaluate_run 会跳过它，宏 F1 不能再把它算成 TP
    lp2 = tmp_path / "labels2.csv"
    _labels(lp2, [("r1", "ppe_missing")])
    a2, b2 = tmp_path / "a2", tmp_path / "b2"
    _write_report(a2 / "r1_report.json", positive=["ppe_missing"], failed=True,
                  sample_id="r1")
    _write_report(b2 / "r1_report.json", positive=["ppe_missing"], sample_id="r1")
    g2 = paired_gate(a2, b2, lp2, n_boot=30, seed=1)
    l2 = {"r1": {"ppe_missing"}}
    assert g2["a_macro_f1"] == pytest.approx(
        evaluate_run(l2, load_predictions(a2))["macro"]["f1"])
    assert g2["a_macro_f1"] == 0.0 and g2["b_macro_f1"] == 1.0


def test_w3_exp_09_gate_accuracy_does_not_require_predicting_normal(tmp_path):
    """truth 里的 normal 是“无风险”标记，不是要模型预测的标签。"""
    lp = tmp_path / "labels3.csv"
    _labels(lp, [("n1", "normal")])
    a3, b3 = tmp_path / "a3", tmp_path / "b3"
    _write_report(a3 / "n1_report.json", positive=(), sample_id="n1")
    _write_report(b3 / "n1_report.json", positive=["ppe_missing"], sample_id="n1")
    g = paired_gate(a3, b3, lp, n_boot=5, seed=1)
    assert g["mcnemar"]["a_only_correct"] == 1
    assert g["mcnemar"]["b_only_correct"] == 0


# --------------------------------------------------------------- W3-EXP-10
def _fs_row(rid, gold, pred, ok=True):
    return {"id": rid, "gold": gold, "ok": ok, "pred": pred, "error": "",
            "seconds": 1.0, "confusable": False, "usage": {}}


def test_w3_exp_10_build_comparisons_keeps_failed_rows():
    labels = ["normal", "ppe_missing"]
    zrows = [
        _fs_row("r1", "ppe_missing", "normal"),
        _fs_row("r2", "normal", "normal"),
        _fs_row("r3", "ppe_missing", "", ok=False),
        _fs_row("r4", "normal", "normal"),
    ]
    erows = [
        _fs_row("r1", "ppe_missing", "ppe_missing"),
        _fs_row("r2", "normal", "normal"),
        _fs_row("r3", "ppe_missing", "ppe_missing"),
        _fs_row("r4", "normal", "normal"),
    ]
    results = [{"model": "m", "modes": {"zero_shot": {"rows": zrows},
                                        "with_exp": {"rows": erows}}}]
    comps = fs.build_comparisons(results, labels)
    assert comps["m"]["with_exp"]["accuracy"][0] == pytest.approx(1.0 - 0.5)
    # metric_value 自身也要与 score() 的失败口径一致（失败风险 = 漏报）
    by_id = {r["id"]: r for r in zrows}
    assert fs.metric_value(by_id, list(by_id), "miss_rate", labels) == pytest.approx(1.0)


# --------------------------------------------------------------- W3-EXP-11
def test_w3_exp_11_verdict_honours_mcnemar_and_safety_first():
    did = ev._verdict(d_acc=0.01, d_f1=0.01, d_fpr=0.0,
                      n_total=10, n_normal=5, n_risk=5,
                      ci_lo=-0.1, ci_hi=0.2, d_miss=0.0, mc_p=0.01)
    assert "噪声内" not in did
    safety = ev._verdict(d_acc=0.0, d_f1=0.0, d_fpr=0.0,
                         n_total=43, n_normal=25, n_risk=18,
                         ci_lo=-0.05, ci_hi=0.05, d_miss=0.12)
    assert "漏报" in safety
    # 旧口径回归：无 mc 且 CI 跨 0 时仍是噪声内
    old = ev._verdict(d_acc=0.5, d_f1=0.5, d_fpr=-0.5, ci_lo=-0.1, ci_hi=0.9)
    assert "噪声内" in old


# --------------------------------------------------------------- W3-EXP-12
def test_w3_exp_12_correction_records_image_available_and_path():
    cases = ds._load_cases(ROOT)
    assert cases and any(c.get("input_path") for c in cases)
    recs = ds.build_correction_records(cases)
    assert all("image_available" in r for r in recs)
    assert any(r["image_available"] for r in recs)
    # R12-EVAL-05：旧机器绝对路径失效 → 回退 data/synth/<sample_id>.jpg；落盘改仓库相对路径
    for case, rec in zip(cases, recs):
        if rec["image_available"]:
            assert rec["input_path"] and not Path(rec["input_path"]).is_absolute()
            assert (ROOT / rec["input_path"]).is_file()
        assert rec["input_path"] == "" or not Path(rec["input_path"]).is_absolute()

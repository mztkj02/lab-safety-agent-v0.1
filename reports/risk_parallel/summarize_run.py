"""Summarize one saved API run under both v1 and v2 labels."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from evaluate import evaluate_run, load_costs, load_labels, load_predictions, normalize_sample_id  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("run")
parser.add_argument("--prefix", default="summary")
parser.add_argument("--labels-v1", default=None)
parser.add_argument("--labels-v2", default=None)
args = parser.parse_args()
BASE = Path(__file__).resolve().parent
REPORTS = ROOT / args.run if not Path(args.run).is_absolute() else Path(args.run)
REPORT_ROOT = REPORTS / "multi" if (REPORTS / "multi").is_dir() else REPORTS
predictions = load_predictions(REPORTS)
costs = load_costs(REPORTS)

for version in ("v1", "v2"):
    default_labels = ROOT / "data" / f"web_labels_test{'_v2' if version == 'v2' else ''}.csv"
    labels_path = Path(getattr(args, f"labels_{version}") or default_labels)
    if not labels_path.is_absolute():
        labels_path = ROOT / labels_path
    labels = load_labels(labels_path)
    metrics = evaluate_run(labels, predictions, costs)
    samples = []
    for sample_id, true_set in labels.items():
        report_path = REPORT_ROOT / f"{normalize_sample_id(sample_id)}_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        pred = predictions.get(sample_id, {})
        positive = sorted(pred.get("positive", set()))
        abstain = sorted(pred.get("abstain", set()))
        rejected = sorted(pred.get("rejected", set()))
        expected = sorted(true_set)
        if expected == ["normal"]:
            outcome = "TN" if not positive else "FP"
        else:
            outcome = "TP" if set(expected) <= set(positive) else "FN"
            if set(positive) - set(expected):
                outcome += "_FP"
        traces = report.get("traces") or []
        perception = next((row for row in traces if row.get("agent") == "场景感知 Agent"), {})
        samples.append({
            "sample_id": sample_id,
            "expected": expected,
            "positive": positive,
            "abstain": abstain,
            "rejected": rejected,
            "outcome": outcome,
            "model_calls": report.get("model_calls"),
            "duration_ms": report.get("duration_ms"),
            "perception_summary": perception.get("output_summary", ""),
            "perception_conflicts": perception.get("conflicts", []),
            "analysis_errors": report.get("analysis_errors", []),
            "report_file": str(report_path.relative_to(ROOT)).replace("\\", "/") if report_path.exists() else "",
        })
    payload = {"version": version, "metrics": metrics, "samples": samples}
    json_path = BASE / f"{args.prefix}_{version}.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        f"# {args.prefix} — {version} 口径",
        "",
        f"- 样本数：{metrics['sample_count']}；失败/缺失：{metrics['failed_samples']}。",
        f"- 条件漏报率：{metrics['risk_conditional_miss_rate']:.4f}；条件召回率：{metrics['risk_conditional_recall']:.4f}。",
        f"- 样本漏报率：{metrics['sample_miss_rate']:.4f}；正常误报率：{metrics['false_positive_rate_on_normal']:.4f}。",
        f"- TP/FP/FN：{metrics['totals']['tp']}/{metrics['totals']['fp']}/{metrics['totals']['fn']}；"
        f"Macro F1：{metrics['macro']['f1']:.4f}；Micro F1：{metrics['micro']['f1']:.4f}。",
        "",
        "| 样本 | 金标准 | positive | abstain | rejected | 结果 | 模型调用 | 感知冲突/补漏 |",
        "| --- | --- | --- | --- | --- | --- | ---: | --- |",
    ]
    for row in samples:
        notes = "；".join(row["perception_conflicts"]) or "—"
        lines.append(
            f"| {row['sample_id']} | {','.join(row['expected'])} | {','.join(row['positive']) or '—'} "
            f"| {','.join(row['abstain']) or '—'} | {','.join(row['rejected']) or '—'} "
            f"| {row['outcome']} | {row['model_calls']} | {notes} |"
        )
    lines.extend(["", "## 逐类指标", "", "| 风险类型 | Precision | Recall | F1 | TP/FP/FN |", "| --- | ---: | ---: | ---: | --- |"])
    for row in metrics["per_class"]:
        lines.append(f"| {row['risk_type']} | {row['precision']:.4f} | {row['recall']:.4f} | {row['f1']:.4f} | {row['tp']}/{row['fp']}/{row['fn']} |")
    (BASE / f"{args.prefix}_{version}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(version, json.dumps({
        "conditional_miss_rate": metrics["risk_conditional_miss_rate"],
        "sample_miss_rate": metrics["sample_miss_rate"],
        "normal_fpr": metrics["false_positive_rate_on_normal"],
        "tp_fp_fn": [metrics["totals"][key] for key in ("tp", "fp", "fn")],
        "macro_f1": metrics["macro"]["f1"],
        "micro_f1": metrics["micro"]["f1"],
    }, ensure_ascii=False))

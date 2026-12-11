"""汇总 Top5 定向真实 API 结果，不调用模型。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from evaluate import evaluate_run, load_costs, load_labels, load_predictions, normalize_sample_id  # noqa: E402

BASE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--run", default="api_run")
parser.add_argument("--labels", default="targeted_labels.csv")
parser.add_argument("--prefix", default="targeted")
args = parser.parse_args()
REPORTS = BASE / args.run / "multi"
LABELS = BASE / args.labels

labels = load_labels(LABELS)
predictions = load_predictions(REPORTS)
metrics = evaluate_run(labels, predictions, load_costs(REPORTS))

samples = []
for sample_id, true_set in labels.items():
    report_path = REPORTS / f"{normalize_sample_id(sample_id)}_report.json"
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
        "report_file": str(report_path.relative_to(ROOT)).replace("\\", "/"),
    })

payload = {"metrics": metrics, "samples": samples}
(BASE / f"{args.prefix}_results.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8",
)

lines = [
    f"# Top5 失败原因修复：{args.prefix} 真实 API 验证",
    "",
    f"- 样本数：{metrics['sample_count']}；失败/缺失：{metrics['failed_samples']}。",
    f"- Micro F1：{metrics['micro']['f1']:.4f}；Macro F1：{metrics['macro']['f1']:.4f}。",
    f"- TP/FP/FN：{metrics['totals']['tp']}/{metrics['totals']['fp']}/{metrics['totals']['fn']}。",
    f"- 正常样本误报率：{metrics['false_positive_rate_on_normal']:.4f}；风险条件召回：{metrics['risk_conditional_recall']:.4f}。",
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
lines.extend([
    "",
    "## 逐类指标",
    "",
    "| 风险类型 | Precision | Recall | F1 | TP/FP/FN |",
    "| --- | ---: | ---: | ---: | --- |",
])
for row in metrics["per_class"]:
    lines.append(
        f"| {row['risk_type']} | {row['precision']:.4f} | {row['recall']:.4f} "
        f"| {row['f1']:.4f} | {row['tp']}/{row['fp']}/{row['fn']} |"
    )
(BASE / f"{args.prefix}_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(json.dumps({"metrics": metrics, "samples": len(samples)}, ensure_ascii=False, indent=2))

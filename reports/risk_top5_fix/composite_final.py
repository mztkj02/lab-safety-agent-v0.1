"""合并22样本主跑与最终门控复测，得到逐样本最终证据表。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evaluate import evaluate_run, load_labels  # noqa: E402

main = json.loads((BASE / "targeted_final_results.json").read_text(encoding="utf-8"))
guard = json.loads((BASE / "guardrail_final_results.json").read_text(encoding="utf-8"))
reagent = json.loads((BASE / "reagent_positive_final_results.json").read_text(encoding="utf-8"))
rows = {row["sample_id"]: row for row in main["samples"]}
for source in (guard, reagent):
    for row in source["samples"]:
        rows[row["sample_id"]] = row

labels = load_labels(BASE / "targeted_labels.csv")
predictions = {
    sample_id: {
        "positive": set(row["positive"]),
        "abstain": set(row["abstain"]),
        "rejected": set(row["rejected"]),
        "invalid": set(),
        "failed": False,
    }
    for sample_id, row in rows.items()
}
metrics = evaluate_run(labels, predictions)
payload = {"metrics": metrics, "samples": [rows[key] for key in labels]}
(BASE / "composite_final_results.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8",
)
lines = [
    "# Top5 最终定向证据（22样本主跑 + 最终门控复测）",
    "",
    "> 这不是单次43张全量评测；spill_05、confuse_14、reagent_05 采用最终代码下的单独真实API复测结果，其余采用22样本主跑结果。",
    "",
    f"- Micro F1：{metrics['micro']['f1']:.4f}；Macro F1：{metrics['macro']['f1']:.4f}。",
    f"- TP/FP/FN：{metrics['totals']['tp']}/{metrics['totals']['fp']}/{metrics['totals']['fn']}。",
    f"- 正常样本误报率：{metrics['false_positive_rate_on_normal']:.4f}；风险条件召回：{metrics['risk_conditional_recall']:.4f}。",
    "",
    "| 样本 | 金标准 | positive | abstain | rejected | 结果 |",
    "| --- | --- | --- | --- | --- | --- |",
]
for row in payload["samples"]:
    lines.append(
        f"| {row['sample_id']} | {','.join(row['expected'])} | {','.join(row['positive']) or '—'} "
        f"| {','.join(row['abstain']) or '—'} | {','.join(row['rejected']) or '—'} | {row['outcome']} |"
    )
(BASE / "composite_final_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(json.dumps(metrics, ensure_ascii=False, indent=2))

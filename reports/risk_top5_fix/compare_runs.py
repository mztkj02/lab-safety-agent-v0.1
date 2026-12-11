"""对比 Top5 定向 API 首次运行与最终复测。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--before", default="targeted_results.json")
parser.add_argument("--after", default="targeted_retry2_results.json")
parser.add_argument("--prefix", default="comparison")
args = parser.parse_args()

before = json.loads((BASE / args.before).read_text(encoding="utf-8"))
after = json.loads((BASE / args.after).read_text(encoding="utf-8"))
before_rows = {row["sample_id"]: row for row in before["samples"]}
rows = []
for row in after["samples"]:
    old = before_rows.get(row["sample_id"], {})
    item = {
        "sample_id": row["sample_id"],
        "expected": row["expected"],
        "before_outcome": old.get("outcome", "not_run"),
        "before_positive": old.get("positive", []),
        "after_outcome": row["outcome"],
        "after_positive": row["positive"],
        "after_abstain": row["abstain"],
        "after_rejected": row["rejected"],
    }
    rows.append(item)

payload = {"before_metrics": before["metrics"], "after_metrics": after["metrics"], "samples": rows}
(BASE / f"{args.prefix}.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8",
)
lines = [
    f"# Top5 定向 API {args.prefix}",
    "",
    "| 样本 | 金标准 | 首次结果 | 首次 positive | 最终结果 | 最终 positive | 最终 abstain/rejected |",
    "| --- | --- | --- | --- | --- | --- | --- |",
]
for row in rows:
    lines.append(
        f"| {row['sample_id']} | {','.join(row['expected'])} | {row['before_outcome']} "
        f"| {','.join(row['before_positive']) or '—'} | {row['after_outcome']} "
        f"| {','.join(row['after_positive']) or '—'} "
        f"| {','.join(row['after_abstain']) or '—'}/{','.join(row['after_rejected']) or '—'} |"
    )
(BASE / f"{args.prefix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"wrote {args.prefix}.json / {args.prefix}.md")

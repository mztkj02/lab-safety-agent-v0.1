"""把选定的决策策略应用到多次运行报告上，输出指标与预测明细。

用法：
  python scripts/apply_policy.py --policy configs/policy_g54.json \
      --runs D:/tmp/test-g54 D:/tmp/test-g54-2 \
      --zoom D:/tmp/ppe_zoom_test_g54/verdicts.json \
      --labels data/web_labels_test.csv --out reports/experiments/policy_test.md
"""

import argparse
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))
sys.path.insert(0, str(PROJECT / "src"))

from tune_policy import RISK_TYPES, evaluate, load_labels, load_reports, vote  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", required=True)
    parser.add_argument("--runs", nargs="+", required=True)
    parser.add_argument("--zoom", required=True)
    parser.add_argument("--labels", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    policy = json.loads((PROJECT / args.policy).read_text(encoding="utf-8"))["best"]
    k_map = policy.get("k_map") or {r: policy.get("k", 1) for r in RISK_TYPES}
    runs = [load_reports(Path(p)) for p in args.runs]
    labels = load_labels(PROJECT / args.labels)
    zoom = json.loads(Path(args.zoom).read_text(encoding="utf-8"))

    predictions, rows = {}, []
    for sample, truth in labels.items():
        chosen = "normal"
        for risk_type in RISK_TYPES:
            votes = vote(runs, sample, risk_type, policy.get("min_conf", 0), False)
            if votes >= k_map.get(risk_type, 1):
                chosen = risk_type
                break
        if chosen == "normal":
            verdict = zoom.get(sample) or zoom.get("web_" + sample) or {}
            if verdict.get("any_without_goggles"):
                chosen = "ppe_missing"
        predictions[sample] = chosen
        rows.append({"sample": sample, "truth": truth, "pred": chosen})

    metrics = evaluate(labels, predictions)
    lines = [f"# 策略在 {args.labels} 上的结果", "",
             f"策略：`{json.dumps(policy, ensure_ascii=False)}`", "",
             "| 指标 | 数值 |", "| --- | --- |",
             f"| Macro F1 | {metrics['macro_f1']} |",
             f"| 误报样本率 | {metrics['false_positive_rate']} |",
             f"| 漏报率 | {metrics['miss_rate']} |",
             f"| TP / FP / FN | {metrics['tp']} / {metrics['fp']} / {metrics['fn']} |", ""]
    wrong = [r for r in rows if r["pred"] != r["truth"]]
    lines.append(f"错判 {len(wrong)} 个：")
    for row in wrong:
        lines.append(f"- {row['sample']}：真值 {row['truth']} → 预测 {row['pred']}")
    out_path = PROJECT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

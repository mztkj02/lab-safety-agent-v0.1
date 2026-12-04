"""在 dev 集上网格搜索决策策略，目标是误报率<0.10 且漏报率<0.10。

输入：多次运行的报告目录（每个目录里每样本一个 *_report.json）、标注 CSV、
      可选的头部复核判定 JSON（ppe_zoom 结果）。
输出：策略表 + 选定策略在 dev 上的指标，并把策略写进 configs/policy.json。

用法：
  python scripts/tune_policy.py --runs D:/tmp/dev-r1 D:/tmp/dev-r2 D:/tmp/dev-r3 \
      --labels data/web_labels_dev.csv --zoom D:/tmp/ppe_zoom_dev/verdicts.json
"""

import argparse
import csv
import itertools
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

RISK_TYPES = ["flammable_near_heat", "food_or_drink", "ppe_missing",
              "reagent_management", "spill_or_obstruction"]
SPECULATIVE = re.compile(r"(推测|可能|疑似|或许|无法确定|不确定|should|might|possibly)")


def load_reports(run_dir: Path, rules: tuple = ()) -> dict[str, list[dict]]:
    """读报告；rules 非空时在投票前先做证据规则降级（与流水线一致）。"""
    out: dict[str, list[dict]] = {}
    for path in Path(run_dir).rglob("*_report.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        sample = data.get("sample_id") or path.stem
        findings = data.get("findings", [])
        if rules:
            from evidence_rules import apply_rules
            from models import RiskFinding

            objects = []
            for finding in findings:
                obj = RiskFinding(
                    risk_type=finding.get("risk_type", ""),
                    severity=finding.get("severity", "uncertain"),
                    confidence=float(finding.get("confidence") or 0),
                    evidence=finding.get("evidence", "") or "",
                    location=finding.get("location", "") or "",
                    status=finding.get("status", "confirmed"),
                    source_image=finding.get("source_image", "") or "",
                )
                objects.append(obj)
            objects, _ = apply_rules(objects, rules)
            findings = [{"risk_type": o.risk_type, "status": o.status,
                         "confidence": o.confidence, "evidence": o.evidence} for o in objects]
        out[sample.replace("web_", "")] = findings
    return out


def load_labels(path: Path) -> dict[str, str]:
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    return {row["sample_id"].replace("web_", ""): row["risk_type"] for row in rows}


def vote(runs: list[dict[str, list[dict]]], sample: str, risk_type: str,
         min_conf: float, drop_inferred: bool) -> int:
    hits = 0
    for run in runs:
        for finding in run.get(sample, []):
            if finding.get("risk_type") != risk_type:
                continue
            if finding.get("status") not in (None, "confirmed"):
                continue
            if float(finding.get("confidence") or 0) < min_conf:
                continue
            if drop_inferred and SPECULATIVE.search(str(finding.get("evidence", ""))):
                continue
            hits += 1
            break
    return hits


def evaluate(labels: dict[str, str], predictions: dict[str, str]) -> dict:
    tp = fp = fn = 0
    per_class = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for sample, truth in labels.items():
        pred = predictions.get(sample, "normal")
        if pred == truth and pred != "normal":
            tp += 1
            per_class[truth]["tp"] += 1
        else:
            if pred != "normal":
                fp += 1
                per_class[pred]["fp"] += 1
            if truth != "normal":
                fn += 1
                per_class[truth]["fn"] += 1
    total = len(labels)
    macro_f1 = 0.0
    counted = 0
    for cls in RISK_TYPES:
        stats = per_class[cls]
        tp_c, fp_c, fn_c = stats["tp"], stats["fp"], stats["fn"]
        if tp_c + fp_c + fn_c == 0:
            continue
        precision = tp_c / (tp_c + fp_c) if tp_c + fp_c else 0.0
        recall = tp_c / (tp_c + fn_c) if tp_c + fn_c else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        macro_f1 += f1
        counted += 1
    return {
        "macro_f1": round(macro_f1 / max(1, counted), 3),
        "false_positive_rate": round(fp / total, 3),
        "miss_rate": round(fn / total, 3),
        "tp": tp, "fp": fp, "fn": fn,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", nargs="+", required=True)
    parser.add_argument("--labels", required=True)
    parser.add_argument("--zoom", default=None)
    parser.add_argument("--k", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--k-ppe", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--conf", type=float, nargs="+", default=[0.0, 0.5, 0.6, 0.7])
    parser.add_argument("--out", default="configs/policy.json")
    parser.add_argument("--rules", default="", help="逗号分隔，如 R1,R2")
    args = parser.parse_args()

    rule_set = tuple(r.strip() for r in args.rules.split(",") if r.strip())
    runs = [load_reports(Path(r), rule_set) for r in args.runs]
    labels = load_labels(Path(args.labels))
    zoom = {}
    if args.zoom and Path(args.zoom).exists():
        zoom = json.loads(Path(args.zoom).read_text(encoding="utf-8"))

    rows = []
    for k, k_ppe, conf, drop, use_zoom, zoom_needs_vote in itertools.product(
            args.k, args.k_ppe, args.conf, [False, True], [False, True], [False, True]):
        predictions = {}
        for sample, truth in labels.items():
            chosen = "normal"
            for risk_type in RISK_TYPES:
                need = k_ppe if risk_type == "ppe_missing" else k
                votes = vote(runs, sample, risk_type, conf, drop)
                if votes >= need:
                    chosen = risk_type
                    break
            if chosen == "normal" and use_zoom:
                verdict = zoom.get(sample) or zoom.get("web_" + sample) or {}
                if verdict.get("any_without_goggles"):
                    votes = vote(runs, sample, "ppe_missing", conf, drop)
                    if (not zoom_needs_vote) or votes >= 1:
                        chosen = "ppe_missing"
            predictions[sample] = chosen

        metrics = evaluate(labels, predictions)
        rows.append({"k": k, "k_ppe": k_ppe, "min_conf": conf, "drop_inferred": drop,
                     "use_zoom": use_zoom, "zoom_needs_vote": zoom_needs_vote, **metrics})

    feasible = [r for r in rows if r["false_positive_rate"] < 0.10 and r["miss_rate"] < 0.10]
    print(f"共 {len(rows)} 组策略，满足 误报<10% 且 漏报<10% 的有 {len(feasible)} 组")
    pool = feasible or rows
    best = max(pool, key=lambda r: (r["macro_f1"], -r["false_positive_rate"]))
    print("选定：", json.dumps(best, ensure_ascii=False))
    if feasible:
        top = sorted(feasible, key=lambda r: -r["macro_f1"])[:5]
        for row in top:
            print("  ", json.dumps(row, ensure_ascii=False))

    out_path = PROJECT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"best": best, "all": rows}, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    print("写入", out_path)


if __name__ == "__main__":
    main()

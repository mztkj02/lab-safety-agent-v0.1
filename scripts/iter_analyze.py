"""分析一次实验运行的逐样本结果：FP/FN、误报类型、弃权、失败原因。

用法：
    python scripts/iter_analyze.py --run reports/iter_baseline_1218 --group multi
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
POS = {"confirmed", "simulated", "analyzed"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--group", default="multi")
    ap.add_argument("--labels", default="data/web_labels_test.csv")
    args = ap.parse_args()

    labels = {}
    for r in csv.DictReader((PROJECT / args.labels).open(encoding="utf-8-sig")):
        labels[r["sample_id"].replace("web_", "")] = r["risk_type"]

    run_dir = Path(args.run) / args.group
    reports = sorted(run_dir.glob("*_report.json"))
    print(f"reports={len(reports)}")
    fp, fn = [], []
    for p in reports:
        d = json.loads(p.read_text(encoding="utf-8"))
        sid = d["sample_id"]
        findings = d.get("findings", [])
        pos = [f["risk_type"] for f in findings if f.get("status") in POS]
        ab = [f["risk_type"] for f in findings if f.get("status") == "uncertain"]
        truth = labels.get(sid, "?")
        errs = d.get("analysis_errors") or []
        status = "ok"
        if errs:
            status = "FAIL"
        elif truth == "normal" and pos:
            status = "FP"
            fp.append(sid)
        elif truth != "normal" and truth not in pos:
            status = "FN"
            fn.append(sid)
        if status != "ok":
            print(f"{status:4s} {sid:38s} truth={truth:22s} pos={pos} ab={ab} errs={errs[:1]}")
    print("\nFP:", len(fp), fp)
    print("FN:", len(fn), fn)


if __name__ == "__main__":
    main()

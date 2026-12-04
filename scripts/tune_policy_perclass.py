"""按类设投票阈值，在 dev 上搜「误报<10% 且 漏报<10%」的策略。

比 tune_policy.py 更细：每个风险类可以要求 1/2/3 次运行都命中。
用法：python scripts/tune_policy_perclass.py --zoom <verdicts.json>
"""

import argparse
import itertools
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))
sys.path.insert(0, str(PROJECT / "src"))

from tune_policy import RISK_TYPES, evaluate, load_labels, load_reports, vote  # noqa: E402

GRID = {
    "flammable_near_heat": [2, 3],
    "food_or_drink": [1, 2],
    "ppe_missing": [1, 2],
    "reagent_management": [2, 3],
    "spill_or_obstruction": [1, 2],
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zoom", required=True)
    parser.add_argument("--runs", nargs="+", default=[r"D:\XHHinfo\tmp\dev-r1",
                                                     r"D:\XHHinfo\tmp\dev-r2",
                                                     r"D:\XHHinfo\tmp\dev-r3"])
    parser.add_argument("--labels", default="data/web_labels_dev.csv")
    parser.add_argument("--out", default="configs/policy_perclass.json")
    args = parser.parse_args()

    runs = [load_reports(Path(p)) for p in args.runs]
    labels = load_labels(PROJECT / args.labels)
    zoom = json.loads(Path(args.zoom).read_text(encoding="utf-8"))

    keys = list(GRID)
    rows = []
    for combo in itertools.product(*(GRID[k] for k in keys)):
        k_map = dict(zip(keys, combo))
        for conf in (0.0, 0.5, 0.6):
            for zoom_needs_vote in (False, True):
                predictions = {}
                for sample in labels:
                    chosen = "normal"
                    for risk_type in RISK_TYPES:
                        if vote(runs, sample, risk_type, conf, False) >= k_map[risk_type]:
                            chosen = risk_type
                            break
                    if chosen == "normal":
                        verdict = zoom.get(sample) or zoom.get("web_" + sample) or {}
                        if verdict.get("any_without_goggles"):
                            votes = vote(runs, sample, "ppe_missing", conf, False)
                            if (not zoom_needs_vote) or votes >= 1:
                                chosen = "ppe_missing"
                    predictions[sample] = chosen
                metrics = evaluate(labels, predictions)
                rows.append({"k_map": k_map, "min_conf": conf,
                             "zoom_needs_vote": zoom_needs_vote, **metrics})

    feasible = [r for r in rows if r["false_positive_rate"] < 0.10 and r["miss_rate"] < 0.10]
    print(f"{len(rows)} 组，达标 {len(feasible)} 组")
    pool = feasible or sorted(rows, key=lambda r: (r["fp"] + r["fn"], -r["macro_f1"]))[:10]
    for row in sorted(pool, key=lambda r: -r["macro_f1"])[:5]:
        print("  ", json.dumps(row, ensure_ascii=False))

    best = max(pool, key=lambda r: (r["macro_f1"], -r["fp"] - r["fn"]))
    (PROJECT / args.out).write_text(json.dumps({"best": best, "all": rows}, ensure_ascii=False,
                                               indent=2), encoding="utf-8")
    print("写入", args.out)


if __name__ == "__main__":
    main()

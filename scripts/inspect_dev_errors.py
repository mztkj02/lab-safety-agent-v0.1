"""查看选定策略在 dev 上的具体误报/漏报样本。

用法：python scripts/inspect_dev_errors.py --zoom D:/tmp/ppe_zoom_dev_v3/verdicts.json
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "scripts"))
sys.path.insert(0, str(PROJECT / "src"))

from tune_policy import RISK_TYPES, load_labels, load_reports, vote  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zoom", required=True)
    parser.add_argument("--policy", default="configs/policy.json")
    parser.add_argument("--runs", nargs="+",
                        default=[r"D:\XHHinfo\tmp\dev-r1", r"D:\XHHinfo\tmp\dev-r2",
                                 r"D:\XHHinfo\tmp\dev-r3"])
    parser.add_argument("--labels", default="data/web_labels_dev.csv")
    args = parser.parse_args()

    policy = json.loads((PROJECT / args.policy).read_text(encoding="utf-8"))["best"]
    runs = [load_reports(Path(p)) for p in args.runs]
    labels = load_labels(PROJECT / args.labels)
    zoom = json.loads(Path(args.zoom).read_text(encoding="utf-8"))

    fps, fns = [], []
    for sample, truth in labels.items():
        chosen = "normal"
        for risk_type in RISK_TYPES:
            need = policy.get("k_ppe", 1) if risk_type == "ppe_missing" else policy["k"]
            if vote(runs, sample, risk_type, policy["min_conf"], policy["drop_inferred"]) >= need:
                chosen = risk_type
                break
        if chosen == "normal" and policy.get("use_zoom"):
            verdict = zoom.get(sample) or zoom.get("web_" + sample) or {}
            if verdict.get("any_without_goggles"):
                votes = vote(runs, sample, "ppe_missing", policy["min_conf"], policy["drop_inferred"])
                if (not policy.get("zoom_needs_vote")) or votes >= 1:
                    chosen = "ppe_missing"
        if chosen != "normal" and chosen != truth:
            fps.append((sample, truth, chosen))
        elif truth != "normal" and chosen != truth:
            fns.append((sample, truth, chosen))

    print("误报", len(fps))
    for row in fps:
        print("  ", row)
    print("漏报", len(fns))
    for row in fns:
        print("  ", row)
    print("误报按预测类：", Counter(r[2] for r in fps))
    print("漏报按真值类：", Counter(r[1] for r in fns))


if __name__ == "__main__":
    main()

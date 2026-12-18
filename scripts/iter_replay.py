"""离线回放：用当前规则引擎重跑指定报告目录里的 facts，不调 API。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluate import evaluate_run, load_labels  # noqa: E402
from risk_rules import evaluate_risk  # noqa: E402


def replay(run_dir: Path, labels_path: Path):
    labels = load_labels(labels_path)
    preds = {}
    for p in sorted(run_dir.glob("*_report.json")):
        report = json.loads(p.read_text(encoding="utf-8"))
        sid = p.name.replace("_report.json", "")
        facts_list = (report.get("config") or {}).get("risk_facts") or []
        positive, abstain, rejected = set(), set(), set()
        failed = bool(report.get("analysis_errors"))
        for frame in facts_list:
            facts = frame.get("facts") if isinstance(frame, dict) else None
            if not isinstance(facts, dict):
                continue
            for f in evaluate_risk(facts):
                rt = f.get("risk_type")
                if f.get("status") == "confirmed":
                    positive.add(rt)
                elif f.get("status") == "uncertain":
                    abstain.add(rt)
                else:
                    rejected.add(rt)
        preds[sid] = {"positive": positive, "abstain": abstain, "rejected": rejected, "failed": failed}
    return evaluate_run(labels, preds), preds


def main():
    run_dir = Path(sys.argv[1])
    labels = Path(sys.argv[2])
    metrics, preds = replay(run_dir, labels)
    print(run_dir.name, "macro_f1", round(metrics["macro"]["f1"], 4),
          "fpr_normal", round(metrics["false_positive_rate_on_normal"], 4),
          "miss", round(metrics["miss_rate"], 4),
          "abstain", round(metrics["abstain_rate"], 4),
          "micro_f1", round(metrics["micro"]["f1"], 4))
    per_class = metrics["per_class"]
    rows = per_class.items() if isinstance(per_class, dict) else (
        (r.get("risk_type"), r) for r in per_class
    )
    for rt, row in rows:
        print("  ", rt, "P", round(row["precision"], 3), "R", round(row["recall"], 3),
              "F1", round(row["f1"], 3), "TP", row["tp"], "FP", row["fp"], "FN", row["fn"])
    print("-- per sample")
    truth_map = load_labels(labels)
    for sid, truth in truth_map.items():
        pred = preds.get(sid, {})
        pos = pred.get("positive", set())
        ab = pred.get("abstain", set())
        t = {x for x in truth if x != "normal"}
        if pos != t:
            print(f"  {sid}: truth={sorted(t)} pos={sorted(pos)} abstain={sorted(ab)}")


if __name__ == "__main__":
    main()

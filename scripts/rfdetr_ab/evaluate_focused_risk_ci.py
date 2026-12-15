from __future__ import annotations

import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABELS = ROOT / "data" / "web_labels_test_v4_candidate.csv"
REPORTS = ROOT / "reports" / "risk_parallel" / "focused_ds_integrated_all_v4" / "multi"
OUT = ROOT / "reports" / "risk_parallel" / "focused_ds_integrated_all_v4" / "metrics_with_ci.json"


def metrics(records, prune_reagent):
    tp = fn = fp = 0
    for expected, confirmed, focused in records:
        if prune_reagent:
            confirmed = confirmed - (focused & {"reagent_management"})
        if expected != "normal":
            tp += expected in confirmed
            fn += expected not in confirmed
        else:
            fp += bool(confirmed)
    risk = tp + fn
    normal = len(records) - risk
    return {"tp": tp, "fn": fn, "fp": fp, "conditional_miss_rate": fn / risk, "conditional_miss_rule_of_three_upper_95": 3 / risk, "normal_false_positive_rate": fp / normal}


def bootstrap(records, prune_reagent, n=2000):
    rng = random.Random(20261216)
    values = []
    for _ in range(n):
        sample = [records[rng.randrange(len(records))] for _ in records]
        values.append(metrics(sample, prune_reagent))
    result = {}
    for key in ("conditional_miss_rate", "normal_false_positive_rate"):
        ordered = sorted(row[key] for row in values)
        result[key] = {"p025": ordered[int(n * 0.025)], "p975": ordered[int(n * 0.975)]}
    return result


def main() -> int:
    rows = list(csv.DictReader(LABELS.open(encoding="utf-8-sig")))
    records = []
    for row in rows:
        data = json.loads((REPORTS / f"{row['sample_id'].removeprefix('web_')}_report.json").read_text(encoding="utf-8"))
        confirmed = {x.get("risk_type") for x in data.get("findings", []) if x.get("status") == "confirmed"}
        focused = {x.get("risk_type") for x in data.get("findings", []) if x.get("status") == "confirmed" and str(x.get("rule_id") or "").startswith("FOCUSED-DS-")}
        records.append((row["risk_type"], confirmed, focused))
    report = {
        "samples": len(records),
        "unpruned": {**metrics(records, False), "bootstrap_95ci": bootstrap(records, False)},
        "pruned_reagent_trigger_only": {**metrics(records, True), "bootstrap_95ci": bootstrap(records, True)},
        "note": "Candidate labels, small sample, same-source teacher facts; intervals are descriptive, not independent validation.",
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

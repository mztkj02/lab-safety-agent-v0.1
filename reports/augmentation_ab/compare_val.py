#!/usr/bin/env python3
"""Compare two completed val evaluation directories against the predeclared gate."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parents[2]
if str(PROJECT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT / "scripts"))

from evaluate_yolo_ensemble import stable_gain  # noqa: E402

WEAK_CLASSES = (
    "sand_core_funnel",
    "narrow_mouth_bottle",
    "spatula",
    "pear_shaped_separatory_funnel",
    "centrifuge_tube",
    "culture_dish",
    "dropper",
)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    baseline_stability = json.loads((args.baseline / "val_stability.json").read_text(encoding="utf-8"))
    candidate_stability = json.loads((args.candidate / "val_stability.json").read_text(encoding="utf-8"))
    stable, delta = stable_gain(candidate_stability, baseline_stability)
    baseline_per_class = {row["class"]: row for row in read_csv(args.baseline / "val_per_class.csv")}
    candidate_per_class = {row["class"]: row for row in read_csv(args.candidate / "val_per_class.csv")}
    weak_rows = []
    for name in WEAK_CLASSES:
        before = baseline_per_class[name]
        after = candidate_per_class[name]
        weak_rows.append({
            "class": name,
            "baseline_ap50": float(before["ap50"]),
            "candidate_ap50": float(after["ap50"]),
            "delta_ap50": float(after["ap50"]) - float(before["ap50"]),
            "baseline_ap5095": float(before["ap5095"]),
            "candidate_ap5095": float(after["ap5095"]),
            "delta_ap5095": float(after["ap5095"]) - float(before["ap5095"]),
            "delta_precision": float(after["precision"]) - float(before["precision"]),
            "delta_recall": float(after["recall"]) - float(before["recall"]),
        })
    macro_ap50_delta = sum(row["delta_ap50"] for row in weak_rows) / len(weak_rows)
    nonnegative_ap50 = sum(row["delta_ap50"] >= -1e-12 for row in weak_rows)
    map5095_delta = candidate_stability["full"]["map5095"] - baseline_stability["full"]["map5095"]
    gate = stable and map5095_delta >= 0 and macro_ap50_delta > 0 and nonnegative_ap50 >= 5

    baseline_confusion = {
        (row["target_class"], row["predicted_class"]): int(row["count"])
        for row in read_csv(args.baseline / "val_similar_class_confusion.csv")
    }
    candidate_confusion = {
        (row["target_class"], row["predicted_class"]): int(row["count"])
        for row in read_csv(args.candidate / "val_similar_class_confusion.csv")
    }
    confusion_rows = []
    for key in sorted(set(baseline_confusion) | set(candidate_confusion)):
        before = baseline_confusion.get(key, 0)
        after = candidate_confusion.get(key, 0)
        confusion_rows.append({
            "target_class": key[0],
            "predicted_class": key[1],
            "baseline_count": before,
            "candidate_count": after,
            "delta_count": after - before,
        })

    report = {
        "gate_passed": gate,
        "stable_gain_passed": stable,
        "delta": delta,
        "map5095_delta": map5095_delta,
        "weak_class_macro_ap50_delta": macro_ap50_delta,
        "weak_class_nonnegative_ap50_count": nonnegative_ap50,
        "weak_classes": weak_rows,
        "similar_class_confusion": confusion_rows,
        "test_status": "not_run",
        "rule": "stable_gain AND map50_95 nondecrease AND 7-class macro AP50 gain AND at least 5/7 weak-class AP50 nondecrease",
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# strict_v2 vs aug236 val A/B",
        "",
        f"- Gate passed: **{gate}**",
        f"- Overall ΔmAP@50: {delta['map50']:+.6f}",
        f"- Overall ΔmAP@50:95: {map5095_delta:+.6f}",
        f"- Overall ΔPrecision: {delta['precision']:+.6f}",
        f"- Overall ΔRecall: {delta['recall']:+.6f}",
        f"- 7-class macro ΔmAP@50: {macro_ap50_delta:+.6f}",
        f"- 7-class nondecreasing mAP@50: {nonnegative_ap50}/7",
        "",
        "| Class | ΔmAP@50 | ΔmAP@50:95 | ΔPrecision | ΔRecall |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for row in weak_rows:
        lines.append(f"| {row['class']} | {row['delta_ap50']:+.6f} | {row['delta_ap5095']:+.6f} | {row['delta_precision']:+.6f} | {row['delta_recall']:+.6f} |")
    lines.extend(["", "Test was not run by this comparison.", ""])
    (args.out / "comparison.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("gate_passed", "stable_gain_passed", "map5095_delta", "weak_class_macro_ap50_delta", "weak_class_nonnegative_ap50_count", "test_status")}, indent=2))
    return 0 if gate else 2


if __name__ == "__main__":
    raise SystemExit(main())

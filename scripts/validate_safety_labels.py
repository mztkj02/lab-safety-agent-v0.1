from __future__ import annotations

import csv
import json
import argparse
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "reports" / "safety_test" / "human_labels_template.csv"
OUT = ROOT / "reports" / "safety_test" / "human_labels_validation.json"
ALLOWED_TYPES = {"ppe_missing", "flammable_near_heat", "food_or_drink", "reagent_management", "spill_or_obstruction", "packaging_damage", "container_bulging", "other"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path, default=LABELS)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    rows = list(csv.DictReader(args.labels.open(encoding="utf-8-sig")))
    errors = []
    warnings = []
    risk_type_counts = Counter()
    files = set()
    counts = Counter({label: 0 for label in ("normal", "risk", "abstain")})
    for row in rows:
        index = row["index"]
        label = (row["human_label"] or "").strip()
        risk_type = (row["risk_type"] or "").strip()
        notes = (row["notes"] or "").strip()
        if not label:
            continue
        counts[label] += 1
        if label not in {"normal", "risk", "abstain"}:
            errors.append(f"{index}: invalid label {label}")
        if label == "risk" and risk_type not in ALLOWED_TYPES:
            errors.append(f"{index}: risk requires valid risk_type")
        if label == "risk" and risk_type:
            risk_type_counts[risk_type] += 1
        if label == "risk" and risk_type == "other":
            warnings.append(f"{index}: other is deprecated; prefer a named risk type")
        if label in {"normal", "abstain"} and risk_type:
            errors.append(f"{index}: {label} must not carry risk_type")
        if label in {"risk", "abstain"} and not notes:
            errors.append(f"{index}: {label} requires notes")
        if row["file"] in files:
            errors.append(f"{index}: duplicate file")
        files.add(row["file"])
    labeled = sum(counts.values())
    report = {"total": len(rows), "labeled": labeled, "complete": labeled == len(rows), "counts": dict(counts), "risk_type_counts": dict(risk_type_counts), "warnings": warnings, "errors": errors, "ok": not errors}
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUTS = [
    ROOT / "reports" / "safety_test" / "human_labels_template.csv",
    ROOT / "reports" / "safety_test" / "container_human_labels.csv",
]
DEFAULT_OUT = ROOT / "reports" / "safety_test" / "eval_labels.csv"
DEFAULT_SUMMARY = ROOT / "reports" / "safety_test" / "eval_labels_summary.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", type=Path, default=DEFAULT_INPUTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()
    rows = []
    errors = []
    seen = {}
    counts = Counter()
    for path in args.inputs:
        for row in csv.DictReader(path.open(encoding="utf-8-sig")):
            label = (row.get("human_label") or "").strip()
            if not label:
                if args.allow_incomplete:
                    continue
                errors.append(f"{path.name}:{row.get('index')}: unlabeled")
                continue
            file_path = row["file"]
            if file_path in seen:
                errors.append(f"{path.name}:{row.get('index')}: duplicate file {file_path}")
                continue
            seen[file_path] = row
            risk_type = (row.get("risk_type") or "").strip()
            if label == "risk" and not risk_type:
                errors.append(f"{path.name}:{row.get('index')}: risk without risk_type")
                continue
            if label in {"normal", "abstain"} and risk_type:
                errors.append(f"{path.name}:{row.get('index')}: {label} with risk_type")
                continue
            if label not in {"normal", "risk", "abstain"}:
                errors.append(f"{path.name}:{row.get('index')}: invalid label {label}")
                continue
            counts[label] += 1
            rows.append({
                "sample_id": Path(file_path).stem,
                "file_path": file_path,
                "scenario": "chemistry_lab",
                "risk_type": risk_type if label == "risk" else label,
            })
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["sample_id", "file_path", "scenario", "risk_type"])
        writer.writeheader()
        writer.writerows(rows)
    report = {"samples": len(rows), "counts": dict(counts), "errors": errors, "ok": not errors}
    args.summary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

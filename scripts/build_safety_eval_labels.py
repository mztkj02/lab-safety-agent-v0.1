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
    uncovered_rows = []
    errors = []
    seen = {}
    sample_ids = set()
    counts = Counter()
    input_rows = 0
    skipped = 0
    for path in args.inputs:
        for row in csv.DictReader(path.open(encoding="utf-8-sig")):
            input_rows += 1
            label = (row.get("human_label") or "").strip()
            if not label:
                if args.allow_incomplete:
                    skipped += 1
                    continue
                errors.append(f"{path.name}:{row.get('index')}: unlabeled")
                continue
            file_path = row["file"]
            if file_path in seen:
                errors.append(f"{path.name}:{row.get('index')}: duplicate file {file_path}")
                continue
            if not (ROOT / file_path).is_file():
                errors.append(f"{path.name}:{row.get('index')}: file does not exist")
                continue
            risk_type = (row.get("risk_type") or "").strip()
            if label == "risk" and not risk_type:
                errors.append(f"{path.name}:{row.get('index')}: risk without risk_type")
                continue
            if label == "risk" and risk_type not in {"ppe_missing", "flammable_near_heat", "food_or_drink", "reagent_management", "spill_or_obstruction", "packaging_damage", "container_bulging", "other"}:
                errors.append(f"{path.name}:{row.get('index')}: invalid risk_type {risk_type}")
                continue
            sample_id = Path(file_path).stem
            if sample_id in sample_ids:
                errors.append(f"{path.name}:{row.get('index')}: duplicate sample_id {sample_id}")
                continue
            seen[file_path] = row
            sample_ids.add(sample_id)
            if label == "risk" and risk_type == "other":
                uncovered_rows.append({"source": path.name, **row})
                counts["uncovered"] += 1
                continue
            if label in {"normal", "abstain"} and risk_type:
                errors.append(f"{path.name}:{row.get('index')}: {label} with risk_type")
                continue
            if label not in {"normal", "risk", "abstain"}:
                errors.append(f"{path.name}:{row.get('index')}: invalid label {label}")
                continue
            counts[label] += 1
            rows.append({
                "sample_id": sample_id,
                "file_path": file_path,
                "scenario": "chemistry_lab",
                "risk_type": risk_type if label == "risk" else label,
            })
    complete = skipped == 0 and not errors
    evaluation_ready = complete and not uncovered_rows and counts["normal"] > 0 and counts["risk"] > 0
    report = {"input_rows": input_rows, "samples": len(rows), "skipped": skipped, "uncovered": len(uncovered_rows), "complete": complete, "evaluation_ready": evaluation_ready, "counts": dict(counts), "errors": errors, "ok": not errors}
    if not errors:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        temp = args.out.with_suffix(args.out.suffix + ".tmp")
        with temp.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["sample_id", "file_path", "scenario", "risk_type"])
            writer.writeheader()
            writer.writerows(rows)
        temp.replace(args.out)
    uncovered_out = args.out.with_name(args.out.stem + "_uncovered.csv")
    if not errors:
        if uncovered_rows:
            temp = uncovered_out.with_suffix(uncovered_out.suffix + ".tmp")
            with temp.open("w", encoding="utf-8-sig", newline="") as handle:
                fieldnames = sorted({key for row in uncovered_rows for key in row})
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(uncovered_rows)
            temp.replace(uncovered_out)
        else:
            uncovered_out.unlink(missing_ok=True)
    args.summary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

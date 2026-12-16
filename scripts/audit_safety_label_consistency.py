from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "safety_test"
OUT = REPORTS / "label_table_consistency.json"


def main() -> int:
    source = list(csv.DictReader((REPORTS / "human_labels_template.csv").open(encoding="utf-8-sig")))
    container = list(csv.DictReader((REPORTS / "container_human_labels.csv").open(encoding="utf-8-sig")))
    exclusions = list(csv.DictReader((REPORTS / "exclusions.csv").open(encoding="utf-8-sig")))
    excluded_source = {r["index"] for r in exclusions if r["queue"] == "source"}
    excluded_container = {r["index"] for r in exclusions if r["queue"] == "container"}
    errors = []
    for row in source:
        if row["index"] in excluded_source and (row.get("human_label") or "").strip():
            errors.append(f"excluded source labeled: {row['index']}")
    for row in container:
        if row["index"] in excluded_container and (row.get("human_label") or "").strip():
            errors.append(f"excluded container labeled: {row['index']}")
    active_source = {r["file"] for r in source if r["index"] not in excluded_source}
    active_container = {r["file"] for r in container if r["index"] not in excluded_container}
    overlap = sorted(active_source & active_container)
    if overlap:
        errors.append(f"active cross-queue duplicates: {overlap}")
    labeled_source = [r for r in source if (r.get("human_label") or "").strip()]
    labeled_container = [r for r in container if (r.get("human_label") or "").strip()]
    pending_source = [r["index"] for r in source if r["index"] not in excluded_source and not (r.get("human_label") or "").strip()]
    pending_container = [r["index"] for r in container if r["index"] not in excluded_container and not (r.get("human_label") or "").strip()]
    report = {
        "structural_ok": not errors,
        "evaluation_ready": False,
        "source": {"total": len(source), "labeled": len(labeled_source), "pending": len(pending_source), "pending_ids": pending_source, "excluded_ids": sorted(excluded_source)},
        "container": {"total": len(container), "labeled": len(labeled_container), "pending": len(pending_container), "pending_ids": pending_container, "excluded_ids": sorted(excluded_container)},
        "pending_unlabeled_total": len(pending_source) + len(pending_container),
        "pending_adjudication": [
            {"id": "9", "current_label": "container_bulging/risk", "reason": "image is a bandage roll; label conflict"},
            {"id": "1/8", "current_label": "pending", "reason": "dHash=10 near-duplicate pair with conflicting Kimi labels"},
            {"id": "R16", "current_label": "pending", "reason": "Kimi spill vs DeepSeek no-spill conflict"},
            {"id": "R19", "current_label": "pending", "reason": "PPE agreed; food risk disputed"},
        ],
        "pending_total_including_adjudication": len(pending_source) + len(pending_container) + 1,
        "abstain_ids": [r["index"] for r in source if r.get("human_label") == "abstain"],
        "cross_queue_active_duplicates": overlap,
        "errors": errors,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import csv
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "safety_test"
SOURCE = REPORTS / "human_labels_template.csv"
CONTAINER = REPORTS / "container_human_labels.csv"

SOURCE_NORMALS = {"2", "7", "8", "10", "12", "37", "38", "39", "40", "41", "42", "43", "44", "46"}
CONTAINER_SUGGESTED = {
    "R01": "reagent_management", "R07": "reagent_management", "R24": "ppe_missing", "R25": "ppe_missing",
    "R02": "normal", "R03": "normal", "R04": "normal", "R05": "normal", "R06": "normal", "R08": "normal", "R09": "normal",
    "R10": "normal", "R11": "normal", "R12": "normal", "R13": "normal", "R14": "normal", "R15": "normal", "R17": "normal",
    "R20": "normal", "R21": "normal", "R22": "normal", "R23": "normal",
}
OPTIONS = {
    "1": {"A": "packaging_damage", "B": "normal", "C": "abstain"},
    "8": {"A": "normal", "B": "abstain"},
    "R16": {"A": "spill_or_obstruction", "B": "normal", "C": "abstain"},
    "9": {"A": "container_bulging", "B": "normal", "C": "abstain"},
}
EXCLUDED = {"6", "11", "R18", "R26"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    source_rows = list(csv.DictReader(SOURCE.open(encoding="utf-8-sig")))
    container_rows = list(csv.DictReader(CONTAINER.open(encoding="utf-8-sig")))
    source_by_id = {r["index"]: r for r in source_rows}
    container_by_id = {r["index"]: r for r in container_rows}
    changes = []
    assignments = {}
    changed_queues = set()

    def set_label(queue, index, label, notes="", force=False):
        if index in EXCLUDED:
            raise ValueError(f"cannot label excluded item {index}")
        row = source_by_id[index] if queue == "source" else container_by_id[index]
        key = (queue, index)
        if key in assignments and assignments[key] != label:
            raise ValueError(f"conflicting assignments for {index}")
        assignments[key] = label
        if row.get("human_label") and row.get("adjudication") != "excluded":
            if not force:
                return
            if row["human_label"] == ("risk" if label not in {"normal", "abstain"} else label) and row.get("risk_type", "") == (label if row["human_label"] == "risk" else ""):
                return
            row["notes"] = (row.get("notes") or "") + f" | previous={row.get('human_label')}:{row.get('risk_type')}"
        row["human_label"] = "risk" if label not in {"normal", "abstain"} else label
        row["risk_type"] = label if row["human_label"] == "risk" else ""
        row["annotator"] = "user_via_template"
        row["adjudication"] = "confirmed"
        if notes:
            row["notes"] = notes
        changes.append((queue, index, label))
        changed_queues.add(queue)

    if re.search(r"^\s*确认无争议项\s*$", args.text, re.MULTILINE):
        for index in SOURCE_NORMALS:
            set_label("source", index, "normal", "confirmed via reply template")
        for index, label in CONTAINER_SUGGESTED.items():
            set_label("container", index, label, "confirmed via reply template")

    for match in re.finditer(r"(#\d+|R\d+)\s*[=:：]\s*([ABC])", args.text, re.IGNORECASE):
        raw, option = match.group(1).upper(), match.group(2).upper()
        index = raw.lstrip("#")
        queue = "container" if index.startswith("R") else "source"
        if index not in OPTIONS:
            raise ValueError(f"no options for {raw}")
        set_label(queue, index, OPTIONS[index][option], "explicit adjudication", force=True)

    food = re.search(r"R19\s*(?:食物|food)\s*[=:：]\s*([ABC])", args.text, re.IGNORECASE)
    if food:
        option = food.group(1).upper()
        if option == "A":
            raise ValueError("R19 multi-label food+PPE requires manual multi-label handling")
        set_label("container", "R19", "ppe_missing", "food risk denied/abstained; PPE missing confirmed", force=True)

    if not args.apply or args.dry_run:
        print(changes)
        return 0
    for queue, path, rows in (("source", SOURCE, source_rows), ("container", CONTAINER, container_rows)):
        if queue not in changed_queues:
            continue
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        temp = path.with_suffix(path.suffix + ".tmp")
        with temp.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        temp.replace(path)
    print(f"applied {len(changes)} labels: {changes}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

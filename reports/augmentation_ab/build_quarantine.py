#!/usr/bin/env python3
"""Quarantine accepted augmentations whose source/class has a rejected label-mismatch variant."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
REVIEW = PROJECT / "data" / "augmentation_candidates" / "review.csv"
MANIFEST = PROJECT / "data" / "augmentation_candidates" / "manifest.json"
OUT = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    with REVIEW.open(encoding="utf-8-sig", newline="") as handle:
        review = list(csv.DictReader(handle))
    manifest_payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest = {row["candidate_id"]: row for row in manifest_payload["candidates"]}

    rejected_by_group: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in review:
        if row["review_decision"] == "reject" and "label_mismatch" in row["notes"]:
            item = manifest[row["candidate_id"]]
            rejected_by_group[(item["source_image_sha256"], row["class"])].append(row)

    quarantine: list[dict] = []
    clean_accept: list[dict] = []
    for row in review:
        item = manifest[row["candidate_id"]]
        group = (item["source_image_sha256"], row["class"])
        conflicts = rejected_by_group.get(group, [])
        if row["review_decision"] == "accept" and conflicts:
            quarantine.append({
                "candidate_id": row["candidate_id"],
                "class": row["class"],
                "primary_transform": row["primary_transform"],
                "source_image_sha256": item["source_image_sha256"],
                "source_image": row["source_image"],
                "source_label": item["source_label"],
                "original_review_decision": row["review_decision"],
                "reason": "source_class_label_mismatch_conflict",
                "conflicting_rejected_candidate_ids": ";".join(sorted(x["candidate_id"] for x in conflicts)),
                "conflicting_rejected_notes": ";".join(sorted({x["notes"] for x in conflicts})),
                "action": "exclude_from_ab_until_source_label_adjudicated",
            })
        elif row["review_decision"] == "accept":
            clean_accept.append({**row, "quarantine_status": "clear"})

    group_rows = []
    for (source_sha, class_name), conflicts in sorted(rejected_by_group.items()):
        accepted = [
            row for row in review
            if row["review_decision"] == "accept"
            and manifest[row["candidate_id"]]["source_image_sha256"] == source_sha
            and row["class"] == class_name
        ]
        if accepted:
            group_rows.append({
                "class": class_name,
                "source_image_sha256": source_sha,
                "source_image": accepted[0]["source_image"],
                "accepted_candidate_ids": ";".join(sorted(x["candidate_id"] for x in accepted)),
                "rejected_candidate_ids": ";".join(sorted(x["candidate_id"] for x in conflicts)),
                "accepted_count": len(accepted),
                "rejected_count": len(conflicts),
            })

    quarantine_fields = [
        "candidate_id", "class", "primary_transform", "source_image_sha256", "source_image",
        "source_label", "original_review_decision", "reason", "conflicting_rejected_candidate_ids",
        "conflicting_rejected_notes", "action",
    ]
    write_csv(OUT / "quarantine.csv", quarantine, quarantine_fields)
    write_csv(OUT / "accepted_after_quarantine.csv", clean_accept, list(review[0]) + ["quarantine_status"])
    write_csv(OUT / "source_class_conflicts.csv", group_rows, [
        "class", "source_image_sha256", "source_image", "accepted_candidate_ids",
        "rejected_candidate_ids", "accepted_count", "rejected_count",
    ])

    summary = {
        "review_rows": len(review),
        "original_accept": sum(row["review_decision"] == "accept" for row in review),
        "original_reject": sum(row["review_decision"] == "reject" for row in review),
        "quarantined_accept": len(quarantine),
        "accept_after_quarantine": len(clean_accept),
        "source_class_conflict_groups": len(group_rows),
        "quarantined_by_class": dict(sorted(__import__("collections").Counter(row["class"] for row in quarantine).items())),
        "review_sha256": sha256(REVIEW),
        "manifest_sha256": sha256(MANIFEST),
        "rule": "quarantine every accepted candidate whose (source_image_sha256, class) also has a rejected label_mismatch variant",
        "source_files_modified": False,
    }
    (OUT / "quarantine_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Augmentation accept quarantine",
        "",
        f"- Original accept: **{summary['original_accept']}**",
        f"- Quarantined accept: **{summary['quarantined_accept']}** across **{summary['source_class_conflict_groups']}** source/class groups",
        f"- Accept after quarantine: **{summary['accept_after_quarantine']}**",
        "- Rule: an accepted candidate is quarantined when the same source image SHA256 and class also has a rejected `label_mismatch` variant.",
        "- Source review.csv and manifest.json were not modified.",
        "",
        "See `quarantine.csv` for candidate-level exclusions and `source_class_conflicts.csv` for group evidence.",
        "",
    ]
    (OUT / "quarantine_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

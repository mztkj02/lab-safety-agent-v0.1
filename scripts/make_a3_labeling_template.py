#!/usr/bin/env python3
"""Generate blank A3 container/heat/label labeling templates from non-blind real EHS dev images."""
from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
IMG_DIR = ROOT / "data" / "real_ehs_curated"
OUT_SCENE = ROOT / "reports" / "fusion" / "a3_labeling_template.csv"
OUT_OBJECT = ROOT / "reports" / "fusion" / "a3_object_labeling_template.csv"

SCENE_FIELDS = [
    "contact_index", "image_id", "image_path", "width", "height",
    "container_count_gt", "heat_source_count_gt", "active_heat_visible",
    "label_region_visible_for_containers", "risk_types_gt", "notes",
    "annotator", "annotated_at", "annotation_status",
]
OBJECT_FIELDS = [
    "image_id", "object_id", "bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2", "bbox_space",
    "object_type", "is_container", "container_kind", "label_visibility", "label_status",
    "label_bbox_x1", "label_bbox_y1", "label_bbox_x2", "label_bbox_y2",
    "active_heat_visible", "evidence_notes", "annotator", "annotated_at", "verification_status",
]


def main():
    assert "blind_v1" not in str(IMG_DIR) and "blind" not in IMG_DIR.name
    exts = {".jpg", ".jpeg", ".png"}
    files = sorted(p for p in IMG_DIR.iterdir() if p.is_file() and p.suffix.lower() in exts)
    OUT_SCENE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_SCENE.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SCENE_FIELDS)
        w.writeheader()
        for idx, p in enumerate(files, start=1):
            with Image.open(p) as im:
                width, height = im.size
            try:
                rel = p.relative_to(ROOT).as_posix()
            except ValueError:
                rel = str(p)
            w.writerow({"contact_index": f"#{idx:02d}", "image_id": p.stem, "image_path": rel, "width": width, "height": height,
                        "annotation_status": "blank_template_not_labeled"})
    with OUT_OBJECT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OBJECT_FIELDS)
        w.writeheader()
    print("images", len(files), "scene rows", len(files), "object header only")
    print("wrote", OUT_SCENE.relative_to(ROOT), OUT_OBJECT.relative_to(ROOT))


if __name__ == "__main__":
    main()

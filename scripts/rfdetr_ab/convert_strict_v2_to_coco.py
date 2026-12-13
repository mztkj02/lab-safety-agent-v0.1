#!/usr/bin/env python
"""Convert unified_v4_clean_strict_v2 (YOLO txt) to the RF-DETR / Roboflow COCO layout.

Output layout (dataset_file="roboflow" in RF-DETR):

    <out>/train/_annotations.coco.json + images
    <out>/valid/_annotations.coco.json + images

The *test* split is deliberately NOT exported: nothing downstream can evaluate on it
by accident. Split membership is copied verbatim from strict_v2, so no re-shuffling and
no leakage across splits.

Images are hardlinked (same volume) to avoid duplicating ~2 GB; falls back to copy.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

import yaml

IMG_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


def load_names(data_yaml: Path) -> list[str]:
    meta = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    names = meta["names"]
    if isinstance(names, dict):  # {0: 'a', 1: 'b'}
        names = [names[i] for i in sorted(names)]
    return list(names)


def image_files(img_dir: Path) -> list[Path]:
    files = [p for p in img_dir.iterdir() if p.is_file() and p.suffix.lower() in IMG_EXTS]
    return sorted(files)


def link_or_copy(src: Path, dst: Path) -> str:
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
        return "hardlink"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def parse_label(txt: Path, width: int, height: int, n_classes: int) -> tuple[list, Counter]:
    """YOLO `cls cx cy w h` (normalized) -> COCO [x, y, w, h] absolute."""
    boxes = []
    skipped = Counter()
    if not txt.exists():
        return boxes, skipped
    for line in txt.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 5:
            if line.strip():
                skipped["malformed"] += 1
            continue
        cls = int(float(parts[0]))
        cx, cy, bw, bh = (float(v) for v in parts[1:5])
        if not (0 <= cls < n_classes):
            skipped["bad_class"] += 1
            continue
        x1 = (cx - bw / 2.0) * width
        y1 = (cy - bh / 2.0) * height
        w = bw * width
        h = bh * height
        # clamp to image
        x1 = max(0.0, min(x1, width - 1.0))
        y1 = max(0.0, min(y1, height - 1.0))
        w = max(0.0, min(w, width - x1))
        h = max(0.0, min(h, height - y1))
        if w <= 1e-3 or h <= 1e-3:
            skipped["degenerate"] += 1
            continue
        boxes.append((cls, x1, y1, w, h))
    return boxes, skipped


def convert_split(
    src_root: Path,
    out_root: Path,
    split_src: str,
    split_dst: str,
    names: list[str],
    start_img_id: int,
    start_ann_id: int,
) -> dict:
    from PIL import Image

    img_dir = src_root / "images" / split_src
    lbl_dir = src_root / "labels" / split_src
    dst_dir = out_root / split_dst
    dst_dir.mkdir(parents=True, exist_ok=True)

    files = image_files(img_dir)
    images, annotations = [], []
    img_id = start_img_id
    ann_id = start_ann_id
    used: set[str] = set()
    how = Counter()
    skipped_total = Counter()
    class_counts = Counter()
    bad_images = []

    for src in files:
        name = src.name
        if name in used:  # extremely unlikely, keep unique
            name = f"{src.stem}__dup{src.suffix}"
        used.add(name)
        try:
            with Image.open(src) as im:
                width, height = im.size
        except Exception as exc:  # unreadable header -> skip, report
            bad_images.append(f"{src.name}: {type(exc).__name__}")
            continue

        boxes, skipped = parse_label(lbl_dir / f"{src.stem}.txt", width, height, len(names))
        skipped_total.update(skipped)

        how[link_or_copy(src, dst_dir / name)] += 1

        images.append({"id": img_id, "file_name": name, "width": width, "height": height})
        for cls, x, y, w, h in boxes:
            class_counts[names[cls]] += 1
            annotations.append(
                {
                    "id": ann_id,
                    "image_id": img_id,
                    "category_id": cls + 1,
                    "bbox": [round(x, 3), round(y, 3), round(w, 3), round(h, 3)],
                    "area": round(w * h, 3),
                    "iscrowd": 0,
                }
            )
            ann_id += 1
        img_id += 1

    payload = {
        "info": {"description": f"strict_v2 {split_src} -> {split_dst}", "version": "1.0"},
        "licenses": [],
        "images": images,
        "annotations": annotations,
        "categories": [
            {"id": i + 1, "name": n, "supercategory": "lab"} for i, n in enumerate(names)
        ],
    }
    ann_path = dst_dir / "_annotations.coco.json"
    ann_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    return {
        "split": split_dst,
        "source": str(img_dir),
        "images": len(images),
        "annotations": len(annotations),
        "skipped_boxes": dict(skipped_total),
        "unreadable_images": bad_images[:20],
        "unreadable_count": len(bad_images),
        "link_mode": dict(how),
        "empty_images": sum(1 for im in images if not any(a["image_id"] == im["id"] for a in annotations)),
        "class_counts": dict(sorted(class_counts.items())),
        "_next_img_id": img_id,
        "_next_ann_id": ann_id,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--src",
        default=r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2",
        help="strict_v2 root (images/, labels/, data.yaml)",
    )
    ap.add_argument(
        "--out",
        default=r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco",
        help="output COCO root",
    )
    ap.add_argument("--report", default=None, help="optional JSON summary path")
    args = ap.parse_args()

    src_root = Path(args.src)
    out_root = Path(args.out)
    names = load_names(src_root / "data.yaml")
    out_root.mkdir(parents=True, exist_ok=True)

    summaries = []
    img_id, ann_id = 1, 1
    for split_src, split_dst in (("train", "train"), ("val", "valid")):
        s = convert_split(src_root, out_root, split_src, split_dst, names, img_id, ann_id)
        img_id, ann_id = s.pop("_next_img_id"), s.pop("_next_ann_id")
        summaries.append(s)
        print(
            f"[{split_dst}] images={s['images']} anns={s['annotations']} "
            f"empty={s['empty_images']} unreadable={s['unreadable_count']} "
            f"links={s['link_mode']} skipped={s['skipped_boxes']}"
        )

    summary = {
        "source_dataset": str(src_root),
        "output": str(out_root),
        "class_count": len(names),
        "class_names": names,
        "test_exported": False,
        "note": "test split intentionally excluded from the COCO export; RF-DETR never sees it",
        "splits": summaries,
    }
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"report -> {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

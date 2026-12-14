from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
OUT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v5_targeted_pseudo")
APPROVED = ROOT / "reports" / "targeted_data" / "review" / "approved.csv"
LABELS = ROOT / "data" / "targeted_candidates" / "prelabels_ensemble"
MANIFEST = ROOT / "reports" / "targeted_data" / "pseudo_dataset_manifest.json"


def link_or_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def main() -> None:
    if OUT.exists():
        raise SystemExit(f"target already exists: {OUT}")
    train_images = OUT / "images" / "train"
    train_labels = OUT / "labels" / "train"
    train_images.mkdir(parents=True)
    train_labels.mkdir(parents=True)
    for src in (STRICT / "images" / "train").glob("*"):
        if src.is_file() and src.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            link_or_copy(src, train_images / src.name)
    for src in (STRICT / "labels" / "train").glob("*.txt"):
        if src.is_file():
            link_or_copy(src, train_labels / src.name)
    selected = []
    skipped = []
    for row in csv.DictReader(APPROVED.open(encoding="utf-8-sig")):
        candidate_id = row["candidate_id"]
        label_path = LABELS / f"{candidate_id}.txt"
        if not label_path.is_file():
            skipped.append({"candidate_id": candidate_id, "reason": "missing_label"})
            continue
        lines = [line for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not lines:
            skipped.append({"candidate_id": candidate_id, "reason": "zero_detection_or_unsupported"})
            continue
        confs = [float(line.split()[5]) for line in lines if len(line.split()) >= 6]
        if not confs or max(confs) < 0.50:
            skipped.append({"candidate_id": candidate_id, "reason": "low_confidence"})
            continue
        image_path = ROOT / row["file"]
        if not image_path.is_file():
            skipped.append({"candidate_id": candidate_id, "reason": "missing_image"})
            continue
        dst_image = train_images / f"{candidate_id}{image_path.suffix.lower()}"
        dst_label = train_labels / f"{candidate_id}.txt"
        link_or_copy(image_path, dst_image)
        shutil.copy2(label_path, dst_label)
        selected.append({
            "candidate_id": candidate_id,
            "target_class": row["target_class"],
            "image": str(dst_image),
            "label": str(dst_label),
            "boxes": len(lines),
            "max_conf": max(confs),
            "difficulty": row["difficulty"],
            "sha256": hashlib.sha256(image_path.read_bytes()).hexdigest(),
        })
    cfg = yaml.safe_load((STRICT / "data.yaml").read_text(encoding="utf-8"))
    cfg["path"] = str(OUT)
    cfg["train"] = "images/train"
    cfg["val"] = str(STRICT / "images" / "val")
    cfg["test"] = str(STRICT / "images" / "test")
    (OUT / "data.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    MANIFEST.write_text(json.dumps({
        "source": str(APPROVED),
        "labels": str(LABELS),
        "selected_count": len(selected),
        "skipped_count": len(skipped),
        "selected": selected,
        "skipped": skipped,
        "val": cfg["val"],
        "test": cfg["test"],
        "test_evaluated": False,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"selected": len(selected), "skipped": len(skipped), "out": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

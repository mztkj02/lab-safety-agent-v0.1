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
OUT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v10_chemist_eye_300")
APPROVED = ROOT / "reports" / "targeted_data" / "review" / "approved.csv"
MANIFEST = ROOT / "data" / "targeted_candidates" / "manifest.json"
LABEL_DIRS = [
    ROOT / "data" / "targeted_candidates" / "prelabels_ds_review",
    ROOT / "data" / "targeted_candidates" / "prelabels_ds_review_v2",
    ROOT / "data" / "targeted_candidates" / "prelabels_chemist_eye",
]
EXCLUDE = {"cand_0099", "cand_0256", "cand_0258", "cand_0268", "cand_0276"}
CE_ROOT = Path(r"D:\XHHinfo\datasets\lab-yolo\external\chemist_eye\Datasets")
REPORT = ROOT / "reports" / "targeted_data" / "chemist_eye_300_dataset_manifest.json"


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
    image_by_id = {r["candidate_id"]: ROOT / r["file"] for r in csv.DictReader(APPROVED.open(encoding="utf-8-sig"))}
    image_by_id.update({x["id"]: ROOT / x["file"] for x in json.loads(MANIFEST.read_text(encoding="utf-8"))["images"]})
    ce_by_stem = {p.stem: p for p in CE_ROOT.rglob("*.jpg")}
    selected = []
    seen = set()
    for label_dir in LABEL_DIRS:
        for label_path in sorted(label_dir.glob("*.txt")):
            candidate_id = label_path.stem
            if candidate_id in seen or candidate_id in EXCLUDE:
                continue
            lines = [line for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            image_path = image_by_id.get(candidate_id) or ce_by_stem.get(candidate_id)
            if not lines or image_path is None or not image_path.is_file():
                continue
            dst_image = train_images / f"{candidate_id}{image_path.suffix.lower()}"
            dst_label = train_labels / f"{candidate_id}.txt"
            link_or_copy(image_path, dst_image)
            shutil.copy2(label_path, dst_label)
            selected.append({"candidate_id": candidate_id, "image": str(dst_image), "label": str(dst_label), "boxes": len(lines), "sha256": hashlib.sha256(image_path.read_bytes()).hexdigest()})
            seen.add(candidate_id)
    cfg = yaml.safe_load((STRICT / "data.yaml").read_text(encoding="utf-8"))
    cfg["path"] = str(OUT)
    cfg["train"] = "images/train"
    cfg["val"] = str(STRICT / "images" / "val")
    cfg["test"] = str(STRICT / "images" / "test")
    (OUT / "data.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    REPORT.write_text(json.dumps({"selected_count": len(selected), "selected": selected, "test_evaluated": False}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"selected": len(selected), "boxes": sum(x["boxes"] for x in selected), "out": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

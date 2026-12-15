from __future__ import annotations

import csv
import json
import os
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
OUT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v7_clean_targeted")
APPROVED = ROOT / "reports" / "targeted_data" / "review" / "approved.csv"
MANIFEST = ROOT / "data" / "targeted_candidates" / "manifest.json"
AUDIT = ROOT / "reports" / "targeted_data" / "candidate_duplicate_audit.json"
LABEL_DIRS = [
    ROOT / "data" / "targeted_candidates" / "prelabels_ds_review",
    ROOT / "data" / "targeted_candidates" / "prelabels_ds_review_v2",
]
EXCLUDE = {"cand_0099", "cand_0256", "cand_0258", "cand_0268", "cand_0276"}
REPORT = ROOT / "reports" / "targeted_data" / "v7_clean_dataset_manifest.json"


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
    for split in ("train", "val", "test"):
        (OUT / "images" / split).mkdir(parents=True)
        (OUT / "labels" / split).mkdir(parents=True)
    for split in ("train", "val", "test"):
        for src in (STRICT / "images" / split).glob("*"):
            if src.is_file() and src.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
                link_or_copy(src, OUT / "images" / split / src.name)
        for src in (STRICT / "labels" / split).glob("*.txt"):
            if src.is_file():
                link_or_copy(src, OUT / "labels" / split / src.name)
    image_by_id = {r["candidate_id"]: ROOT / r["file"] for r in csv.DictReader(APPROVED.open(encoding="utf-8-sig"))}
    image_by_id.update({x["id"]: ROOT / x["file"] for x in json.loads(MANIFEST.read_text(encoding="utf-8"))["images"]})
    duplicate_ids = {row["candidate_id"] for row in json.loads(AUDIT.read_text(encoding="utf-8"))["duplicates"]}
    v7_ids = {row["candidate_id"] for row in json.loads((ROOT / "reports" / "targeted_data" / "ds_review_v2_dataset_manifest.json").read_text(encoding="utf-8"))["selected"]}
    selected = []
    seen = set()
    for label_dir in LABEL_DIRS:
        for label_path in sorted(label_dir.glob("*.txt")):
            candidate_id = label_path.stem
            if candidate_id in seen or candidate_id not in v7_ids or candidate_id in duplicate_ids or candidate_id in EXCLUDE:
                continue
            lines = [line for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            image_path = image_by_id.get(candidate_id)
            if not lines or image_path is None or not image_path.is_file():
                continue
            dst_image = OUT / "images" / "train" / f"{candidate_id}{image_path.suffix.lower()}"
            dst_label = OUT / "labels" / "train" / f"{candidate_id}.txt"
            link_or_copy(image_path, dst_image)
            shutil.copy2(label_path, dst_label)
            selected.append({"candidate_id": candidate_id, "boxes": len(lines)})
            seen.add(candidate_id)
    cfg = yaml.safe_load((STRICT / "data.yaml").read_text(encoding="utf-8"))
    cfg["path"] = str(OUT)
    (OUT / "data.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    REPORT.write_text(json.dumps({"selected_count": len(selected), "excluded_duplicate_count": len(v7_ids & duplicate_ids), "selected": selected, "test_evaluated": False}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"selected": len(selected), "excluded_duplicates": len(v7_ids & duplicate_ids), "out": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

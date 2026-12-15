from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v7_clean_targeted")
OUT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v12_clean_lowap")
MANIFEST = ROOT / "data" / "targeted_candidates" / "manifest.json"
AUDIT = ROOT / "reports" / "targeted_data" / "candidate_duplicate_audit.json"
LABELS = ROOT / "data" / "targeted_candidates" / "prelabels_ds_review_v2"
TARGETS = {"fume_hood", "eyewash", "first_aid_kit", "heating_mantle", "hot_plate"}
REPORT = ROOT / "reports" / "targeted_data" / "v12_clean_lowap_manifest.json"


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
        for src in (BASE / "images" / split).glob("*"):
            if src.is_file():
                link_or_copy(src, OUT / "images" / split / src.name)
        for src in (BASE / "labels" / split).glob("*.txt"):
            if src.is_file():
                link_or_copy(src, OUT / "labels" / split / src.name)
    image_by_id = {x["id"]: ROOT / x["file"] for x in json.loads(MANIFEST.read_text(encoding="utf-8"))["images"]}
    duplicate_ids = {row["candidate_id"] for row in json.loads(AUDIT.read_text(encoding="utf-8"))["duplicates"]}
    existing = {p.stem for p in (BASE / "labels" / "train").glob("*.txt")}
    names = yaml.safe_load((BASE / "data.yaml").read_text(encoding="utf-8"))["names"]
    selected = []
    for label_path in sorted(LABELS.glob("*.txt")):
        candidate_id = label_path.stem
        if candidate_id in existing or candidate_id in duplicate_ids:
            continue
        image_path = image_by_id.get(candidate_id)
        if image_path is None or not image_path.is_file():
            continue
        rows = [line for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not rows or not any(names[int(line.split()[0])] in TARGETS for line in rows):
            continue
        dst_image = OUT / "images" / "train" / f"{candidate_id}{image_path.suffix.lower()}"
        dst_label = OUT / "labels" / "train" / f"{candidate_id}.txt"
        link_or_copy(image_path, dst_image)
        shutil.copy2(label_path, dst_label)
        selected.append({"candidate_id": candidate_id, "boxes": len(rows)})
    cfg = yaml.safe_load((BASE / "data.yaml").read_text(encoding="utf-8"))
    cfg["path"] = str(OUT)
    (OUT / "data.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    REPORT.write_text(json.dumps({"selected_count": len(selected), "selected": selected, "test_evaluated": False}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"selected": len(selected), "boxes": sum(x["boxes"] for x in selected), "out": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

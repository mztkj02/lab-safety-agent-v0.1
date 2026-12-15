from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
OUT = Path(r"D:\XHHinfo\datasets\lab-yolo\glassware_expert_v2")
CLASSES = [
    "beaker", "conical_flask", "round_bottom_flask", "round_bottom_flask_2_neck",
    "round_bottom_flask_3_neck", "volumetric_flask", "filter_flask", "measuring_cylinder",
    "test_tube", "burette", "pipette", "volumetric_pipette", "separatory_funnel",
    "pear_shaped_separatory_funnel", "powder_funnel", "sand_core_funnel", "funnel",
    "dropper", "culture_dish", "evaporating_dish", "crystallizing_dish",
    "colorimetric_tube", "crucible",
]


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
    cfg = yaml.safe_load((STRICT / "data.yaml").read_text(encoding="utf-8"))
    names = cfg["names"]
    keep = {names.index(name) for name in CLASSES}
    remap = {names.index(name): new for new, name in enumerate(CLASSES)}
    for split in ("train", "val", "test"):
        image_dir = OUT / "images" / split
        label_dir = OUT / "labels" / split
        image_dir.mkdir(parents=True)
        label_dir.mkdir(parents=True)
        count = 0
        for label_path in (STRICT / "labels" / split).glob("*.txt"):
            rows = []
            for line in label_path.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if parts and int(parts[0]) in keep:
                    parts[0] = str(remap[int(parts[0])])
                    rows.append(" ".join(parts))
            if not rows:
                continue
            image_path = STRICT / "images" / split / f"{label_path.stem}.jpg"
            if not image_path.exists():
                image_path = next((STRICT / "images" / split).glob(f"{label_path.stem}.*"))
            link_or_copy(image_path, image_dir / image_path.name)
            (label_dir / label_path.name).write_text("\n".join(rows) + "\n", encoding="utf-8")
            count += 1
        print(split, count)
    out_cfg = dict(cfg)
    out_cfg["path"] = str(OUT)
    out_cfg["names"] = {i: name for i, name in enumerate(CLASSES)}
    out_cfg["nc"] = len(CLASSES)
    (OUT / "data.yaml").write_text(yaml.safe_dump(out_cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (OUT / "classes.json").write_text(json.dumps(CLASSES, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

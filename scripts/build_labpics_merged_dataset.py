from __future__ import annotations

import os
import shutil
from pathlib import Path

import yaml

STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
LABPICS = Path(r"D:\XHHinfo\datasets\lab-yolo\labpics_medical_yolo")
OUT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v11_labpics_medical")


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
    for src in (STRICT / "images" / "train").glob("*"):
        if src.is_file() and src.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            link_or_copy(src, OUT / "images" / "train" / src.name)
    for src in (STRICT / "labels" / "train").glob("*.txt"):
        if src.is_file():
            link_or_copy(src, OUT / "labels" / "train" / src.name)
    for src in (LABPICS / "images" / "train").glob("*"):
        if src.is_file():
            link_or_copy(src, OUT / "images" / "train" / src.name)
    for src in (LABPICS / "labels" / "train").glob("*.txt"):
        if src.is_file():
            link_or_copy(src, OUT / "labels" / "train" / src.name)
    for split in ("val", "test"):
        for src in (STRICT / "images" / split).glob("*"):
            if src.is_file() and src.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
                link_or_copy(src, OUT / "images" / split / src.name)
        for src in (STRICT / "labels" / split).glob("*.txt"):
            if src.is_file():
                link_or_copy(src, OUT / "labels" / split / src.name)
    cfg = yaml.safe_load((STRICT / "data.yaml").read_text(encoding="utf-8"))
    cfg["path"] = str(OUT)
    (OUT / "data.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()

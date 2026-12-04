"""把 data/detect 切成 train/val（85/15），生成 ultralytics 可直接用的目录结构。"""

import random
import shutil
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1\data\detect")
IMAGES = ROOT / "images"
LABELS = ROOT / "labels"


def main() -> None:
    files = sorted(IMAGES.glob("*.jpg"))
    random.Random(20261204).shuffle(files)
    cut = int(len(files) * 0.85)
    splits = {"train": files[:cut], "val": files[cut:]}
    for split, items in splits.items():
        img_dir = ROOT / split / "images"
        lbl_dir = ROOT / split / "labels"
        img_dir.mkdir(parents=True, exist_ok=True)
        lbl_dir.mkdir(parents=True, exist_ok=True)
        for img in items:
            shutil.copy2(img, img_dir / img.name)
            label = LABELS / f"{img.stem}.txt"
            if label.exists():
                shutil.copy2(label, lbl_dir / label.name)
        print(split, len(items))

    (ROOT / "dataset_split.yaml").write_text(
        f"path: {ROOT.as_posix()}\ntrain: train/images\nval: val/images\nnames:\n"
        "  0: person\n  1: goggles\n  2: gloves\n  3: lab coat\n  4: reagent bottle\n"
        "  5: beaker\n  6: flask\n  7: bunsen burner\n  8: heating mantle\n  9: spill\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()

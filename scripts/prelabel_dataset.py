"""半自动预标注：用 YOLO-World（开放词表）给实验室图预打框，清洗后产出 YOLO 数据集。

产出：
  data/detect/images/*.jpg        统一格式的图片
  data/detect/labels/*.txt        YOLO 格式（class cx cy w h，归一化）
  data/detect/dataset.yaml        ultralytics 训练配置
  data/detect/prelabel_stats.json 每类框数、每图框数
  data/detect/qc_sheet_*.jpg      抽检拼图（带框）

用法：
  python scripts/prelabel_dataset.py --limit 12   # 小批看效果
  python scripts/prelabel_dataset.py             # 全量
"""

import argparse
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
from prelabel_clean import clean  # noqa: E402

OUT = PROJECT / "data" / "detect"
WEIGHTS = Path(r"D:\XHHinfo\relate-sandbox\weights\yolov8s-worldv2.pt")

CLASSES = ["person", "goggles", "gloves", "lab coat", "reagent bottle",
           "beaker", "flask", "bunsen burner", "heating mantle", "spill"]

PROMPTS = {
    "person": ["person"],
    "goggles": ["goggles", "safety goggles", "protective eyewear"],
    "gloves": ["glove", "latex gloves", "laboratory gloves"],
    "lab coat": ["lab coat", "white coat"],
    "reagent bottle": ["reagent bottle", "chemical bottle", "bottle"],
    "beaker": ["beaker"],
    "flask": ["flask", "erlenmeyer flask", "round bottom flask"],
    "bunsen burner": ["bunsen burner", "gas burner"],
    "heating mantle": ["heating mantle", "hot plate"],
    "spill": ["spill", "puddle", "liquid on the floor"],
}


def collect_images(limit: int | None) -> list[Path]:
    files: list[Path] = []
    for sub in ("external", "web_raw", "synth"):
        folder = PROJECT / "data" / sub
        if folder.exists():
            files += list(folder.rglob("*.jpg")) + list(folder.rglob("*.png"))
    files.sort()
    random.Random(20261204).shuffle(files)
    return files[:limit] if limit else files


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--conf", type=float, default=0.18)
    parser.add_argument("--weights", default=str(WEIGHTS))
    parser.add_argument("--qc", type=int, default=12)
    args = parser.parse_args()

    from ultralytics import YOLO

    (OUT / "images").mkdir(parents=True, exist_ok=True)
    (OUT / "labels").mkdir(parents=True, exist_ok=True)

    detector = YOLO(args.weights)
    detector.set_classes([p for prompts in PROMPTS.values() for p in prompts])

    person_detector = None
    coco_path = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
    if coco_path.exists():
        person_detector = YOLO(str(coco_path))
        print("人物框由 COCO 检测器补充")
    else:
        print("没找到 COCO 权重，人物框只用开放词表模型")

    images = collect_images(args.limit)
    print(f"待标注 {len(images)} 张")
    stats = {c: 0 for c in CLASSES}
    per_image = {}
    qc = []

    for index, path in enumerate(images, 1):
        image = Image.open(path).convert("RGB")
        width, height = image.size
        det = detector(image, conf=args.conf, verbose=False)[0]

        raw = []
        for box in det.boxes:
            label = det.names[int(box.cls)]
            canon = next((cls for cls, prompts in PROMPTS.items() if label in prompts), None)
            if canon is None:
                continue
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            raw.append((x1, y1, x2, y2, float(box.conf), canon))

        # 人物交给 COCO 检测器补：开放词表模型在合成图上会漏人，
        # 而人是头部复核的入口，漏了后面全白搭。
        if person_detector is not None:
            for box in person_detector(image, conf=0.25, verbose=False, classes=[0])[0].boxes:
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
                raw.append((x1, y1, x2, y2, float(box.conf) + 0.2, "person"))

        lines = []
        for x1, y1, x2, y2, _score, canon in clean(raw, width, height):
            w, h = (x2 - x1) / width, (y2 - y1) / height
            lines.append(f"{CLASSES.index(canon)} {(x1 + x2) / 2 / width:.6f} "
                         f"{(y1 + y2) / 2 / height:.6f} {w:.6f} {h:.6f}")
            stats[canon] += 1

        stem = f"{index:04d}_{path.stem}"
        image.save(OUT / "images" / f"{stem}.jpg", quality=95)
        (OUT / "labels" / f"{stem}.txt").write_text("\n".join(lines), encoding="utf-8")
        per_image[stem] = len(lines)

        if index <= args.qc:
            thumb = image.copy()
            thumb.thumbnail((480, 480))
            draw = ImageDraw.Draw(thumb)
            for line in lines:
                cls, cx, cy, w, h = line.split()
                cx, cy = float(cx) * thumb.width, float(cy) * thumb.height
                w, h = float(w) * thumb.width, float(h) * thumb.height
                draw.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                               outline="red", width=2)
                draw.text((max(0, cx - w / 2 + 2), max(0, cy - h / 2 + 2)),
                          CLASSES[int(cls)][:12], fill="yellow")
            qc.append(thumb)

    for sheet in range(0, len(qc), 12):
        grid = Image.new("RGB", (480 * 3, 480 * 4), "black")
        for i, thumb in enumerate(qc[sheet:sheet + 12]):
            grid.paste(thumb, (480 * (i % 3), 480 * (i // 3)))
        grid.save(OUT / f"qc_sheet_{sheet // 12 + 1}.jpg", quality=88)

    yaml_text = "\n".join([
        f"path: {OUT.as_posix()}",
        "train: images",
        "val: images",
        "names:",
        *[f"  {i}: {c}" for i, c in enumerate(CLASSES)],
    ])
    (OUT / "dataset.yaml").write_text(yaml_text + "\n", encoding="utf-8")
    (OUT / "prelabel_stats.json").write_text(
        json.dumps({"images": len(images), "classes": stats, "per_image": per_image},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    print("类别框数：", stats)
    print("每图平均框数：", round(sum(per_image.values()) / max(1, len(per_image)), 1))


if __name__ == "__main__":
    main()

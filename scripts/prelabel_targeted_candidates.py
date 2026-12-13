from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml
from PIL import Image, ImageDraw
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
APPROVED = ROOT / "reports" / "targeted_data" / "review" / "approved.csv"
DATA_YAML = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2\data.yaml")
MODEL = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt")
OUT = ROOT / "data" / "targeted_candidates" / "prelabels"
REVIEW = ROOT / "reports" / "targeted_data" / "prelabel_review"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    data = yaml.safe_load(DATA_YAML.read_text(encoding="utf-8"))
    names = data["names"]
    name_to_id = {name: idx for idx, name in enumerate(names)}
    model = YOLO(str(MODEL))
    rows = list(csv.DictReader(APPROVED.open(encoding="utf-8-sig")))
    summary = []
    for row in rows:
        candidate_id = row["candidate_id"]
        target_class = row["target_class"]
        image_path = ROOT / row["file"]
        if not image_path.is_file():
            summary.append({"candidate_id": candidate_id, "target_class": target_class, "error": "missing_image"})
            continue
        target_id = name_to_id.get(target_class)
        if target_id is None:
            (OUT / f"{candidate_id}.txt").write_text("", encoding="utf-8")
            summary.append({
                "candidate_id": candidate_id,
                "target_class": target_class,
                "detections": 0,
                "max_conf": 0.0,
                "difficulty": row["difficulty"],
                "annotation_style": row["annotation_style"],
                "unsupported_class": True,
            })
            continue
        result = model.predict(str(image_path), imgsz=640, conf=0.10, iou=0.50, device="cpu", verbose=False)[0]
        detections = []
        for box in result.boxes:
            cls_id = int(box.cls.item())
            if cls_id != target_id:
                continue
            detections.append({
                "class_id": cls_id,
                "conf": round(float(box.conf.item()), 4),
                "xyxy": [round(float(v), 2) for v in box.xyxy[0].tolist()],
            })
        image = Image.open(image_path).convert("RGB")
        width, height = image.size
        label_path = OUT / f"{candidate_id}.txt"
        with label_path.open("w", encoding="utf-8") as handle:
            for det in detections:
                x1, y1, x2, y2 = det["xyxy"]
                cx = (x1 + x2) / 2 / width
                cy = (y1 + y2) / 2 / height
                bw = (x2 - x1) / width
                bh = (y2 - y1) / height
                handle.write(f"{target_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f} {det['conf']:.4f}\n")
        draw = ImageDraw.Draw(image)
        for det in detections:
            draw.rectangle(det["xyxy"], outline=(255, 0, 0), width=3)
            draw.text((det["xyxy"][0], det["xyxy"][1]), f"{target_class} {det['conf']:.2f}", fill=(255, 0, 0))
        image.save(REVIEW / f"{candidate_id}.jpg", quality=90)
        summary.append({
            "candidate_id": candidate_id,
            "target_class": target_class,
            "detections": len(detections),
            "max_conf": max((d["conf"] for d in detections), default=0.0),
            "difficulty": row["difficulty"],
            "annotation_style": row["annotation_style"],
        })
    (REVIEW / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    zero = [s for s in summary if s.get("detections") == 0]
    print(json.dumps({"images": len(summary), "zero_detection": len(zero), "total_boxes": sum(s.get("detections", 0) for s in summary)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

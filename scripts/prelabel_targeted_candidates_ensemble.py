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
YOLO_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt")
RF_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_nano_640_e3_probe\checkpoint_best_total.pth")
OUT = ROOT / "data" / "targeted_candidates" / "prelabels_ensemble"
REVIEW = ROOT / "reports" / "targeted_data" / "prelabel_ensemble_review"


def nms(rows: list[dict], iou_thr: float = 0.5) -> list[dict]:
    kept: list[dict] = []
    for row in sorted(rows, key=lambda r: r["conf"], reverse=True):
        x1, y1, x2, y2 = row["xyxy"]
        duplicate = False
        for other in kept:
            ox1, oy1, ox2, oy2 = other["xyxy"]
            ix1, iy1 = max(x1, ox1), max(y1, oy1)
            ix2, iy2 = min(x2, ox2), min(y2, oy2)
            inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
            union = (x2 - x1) * (y2 - y1) + (ox2 - ox1) * (oy2 - oy1) - inter
            if union > 0 and inter / union >= iou_thr:
                duplicate = True
                break
        if not duplicate:
            kept.append(row)
    return kept


def main() -> None:
    from rfdetr import RFDETRNano

    OUT.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    data = yaml.safe_load(DATA_YAML.read_text(encoding="utf-8"))
    names = data["names"]
    name_to_id = {name: idx for idx, name in enumerate(names)}
    yolo = YOLO(str(YOLO_WEIGHTS))
    rf = RFDETRNano(num_classes=len(names), device="cuda", resolution=640, pretrain_weights=str(RF_WEIGHTS))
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
            summary.append({"candidate_id": candidate_id, "target_class": target_class, "detections": 0, "unsupported_class": True})
            continue
        detections: list[dict] = []
        result = yolo.predict(str(image_path), imgsz=640, conf=0.10, iou=0.50, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
            if int(cls_id) == target_id:
                detections.append({"source": "yolo", "conf": float(score), "xyxy": [float(v) for v in box.tolist()]})
        det = rf.predict([str(image_path)], threshold=0.10, include_source_image=False)[0]
        for box, score, cls_id in zip(det.xyxy, det.confidence, det.class_id):
            if int(cls_id) == target_id:
                x1, y1, x2, y2 = (float(v) for v in box)
                detections.append({"source": "rfdetr", "conf": float(score), "xyxy": [x1, y1, x2, y2]})
        detections = nms(detections, 0.5)
        image = Image.open(image_path).convert("RGB")
        width, height = image.size
        with (OUT / f"{candidate_id}.txt").open("w", encoding="utf-8") as handle:
            for det in detections:
                x1, y1, x2, y2 = det["xyxy"]
                handle.write(f"{target_id} {(x1+x2)/2/width:.6f} {(y1+y2)/2/height:.6f} {(x2-x1)/width:.6f} {(y2-y1)/height:.6f} {det['conf']:.4f} {det['source']}\n")
        draw = ImageDraw.Draw(image)
        for det in detections:
            draw.rectangle(det["xyxy"], outline=(255, 0, 0), width=3)
            draw.text((det["xyxy"][0], det["xyxy"][1]), f"{target_class} {det['conf']:.2f} {det['source']}", fill=(255, 0, 0))
        image.save(REVIEW / f"{candidate_id}.jpg", quality=90)
        summary.append({"candidate_id": candidate_id, "target_class": target_class, "detections": len(detections), "sources": sorted({d["source"] for d in detections})})
    (REVIEW / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"images": len(summary), "zero_detection": sum(s.get("detections") == 0 for s in summary), "total_boxes": sum(s.get("detections", 0) for s in summary)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

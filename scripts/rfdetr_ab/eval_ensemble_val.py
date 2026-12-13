from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import coco_eval  # noqa: E402

COCO = Path(r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco\valid")
GT_PATH = COCO / "_annotations.coco.json"
YOLO_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt")
RF_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_nano_640_e3_probe\checkpoint_best_total.pth")
OUT = ROOT / "reports" / "rfdetr_ab" / "ensemble_val.json"


def nms(preds: list[dict], iou_thr: float = 0.5) -> list[dict]:
    by_image: dict[int, list[dict]] = {}
    for pred in preds:
        by_image.setdefault(pred["image_id"], []).append(pred)
    kept: list[dict] = []
    for rows in by_image.values():
        rows = sorted(rows, key=lambda r: r["score"], reverse=True)
        selected: list[dict] = []
        for row in rows:
            x1, y1, w, h = row["bbox"]
            box = [x1, y1, x1 + w, y1 + h]
            duplicate = False
            for other in selected:
                if other["category_id"] != row["category_id"]:
                    continue
                ox1, oy1, ow, oh = other["bbox"]
                other_box = [ox1, oy1, ox1 + ow, oy1 + oh]
                ix1, iy1 = max(box[0], other_box[0]), max(box[1], other_box[1])
                ix2, iy2 = min(box[2], other_box[2]), min(box[3], other_box[3])
                inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
                union = (box[2] - box[0]) * (box[3] - box[1]) + (other_box[2] - other_box[0]) * (other_box[3] - other_box[1]) - inter
                if union > 0 and inter / union >= iou_thr:
                    duplicate = True
                    break
            if not duplicate:
                selected.append(row)
        kept.extend(selected)
    return kept


def main() -> None:
    from rfdetr import RFDETRNano

    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    images = gt["images"]
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    paths = [str(COCO / im["file_name"]) for im in images]
    yolo = YOLO(str(YOLO_WEIGHTS))
    rf = RFDETRNano(num_classes=len(names), device="cuda", resolution=640, pretrain_weights=str(RF_WEIGHTS))
    yolo_preds: list[dict] = []
    rf_preds: list[dict] = []
    t0 = time.perf_counter()
    for idx, (im, path) in enumerate(zip(images, paths)):
        result = yolo.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            yolo_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        det = rf.predict([path], threshold=0.001, include_source_image=False)[0]
        for box, score, cls_id in zip(det.xyxy, det.confidence, det.class_id):
            x1, y1, x2, y2 = (float(v) for v in box)
            rf_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        if (idx + 1) % 500 == 0:
            print(f"{idx + 1}/{len(images)} {time.perf_counter() - t0:.1f}s", flush=True)
    variants = {
        "yolo": yolo_preds,
        "rfdetr": rf_preds,
        "union_nms_050": nms(yolo_preds + rf_preds, 0.50),
        "union_nms_060": nms(yolo_preds + rf_preds, 0.60),
        "union_nms_070": nms(yolo_preds + rf_preds, 0.70),
    }
    report = {
        "protocol": "pycocotools bbox maxDets=[1,10,100], val only",
        "yolo_weights": str(YOLO_WEIGHTS),
        "rfdetr_weights": str(RF_WEIGHTS),
        "variants": {},
    }
    for name, preds in variants.items():
        metrics = coco_eval(str(GT_PATH), preds)
        report["variants"][name] = {k: v for k, v in metrics.items() if k != "per_class"}
        print(name, json.dumps(report["variants"][name]), flush=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

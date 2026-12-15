from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import coco_eval  # noqa: E402

COCO = Path(r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco\valid")
GT_PATH = COCO / "_annotations.coco.json"
WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt")
OUT = ROOT / "reports" / "rfdetr_ab" / "yolo_tta_coco_protocol.json"
PRED = ROOT / "reports" / "rfdetr_ab" / "val_yolo_tta_predictions.pkl"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    model = YOLO(str(WEIGHTS))
    preds = []
    for idx, im in enumerate(gt["images"]):
        result = model.predict(str(COCO / im["file_name"]), imgsz=640, conf=0.001, iou=0.7, max_det=300, augment=True, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        if (idx + 1) % 500 == 0:
            print(idx + 1, len(gt["images"]), flush=True)
    PRED.write_bytes(pickle.dumps(preds, protocol=pickle.HIGHEST_PROTOCOL))
    metrics = coco_eval(str(GT_PATH), preds)
    OUT.write_text(json.dumps({"overall": {k: v for k, v in metrics.items() if k != "per_class"}, "per_class": metrics["per_class"], "test_evaluated": False}, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "per_class"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

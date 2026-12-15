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
WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\bottle_expert_yolo26m_e10\weights\best.pt")
CLASSES = json.loads(Path(r"D:\XHHinfo\datasets\lab-yolo\bottle_expert_v1\classes.json").read_text(encoding="utf-8"))
OUT = ROOT / "reports" / "rfdetr_ab" / "bottle_expert_coco_protocol.json"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    model = YOLO(str(WEIGHTS))
    preds = []
    for idx, im in enumerate(gt["images"]):
        result = model.predict(str(COCO / im["file_name"]), imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            preds.append({"image_id": im["id"], "category_id": name_to_id[CLASSES[int(cls_id)]], "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        if (idx + 1) % 500 == 0:
            print(f"{idx + 1}/{len(gt['images'])}", flush=True)
    metrics = coco_eval(str(GT_PATH), preds)
    with (ROOT / "reports" / "rfdetr_ab" / "val_bottle_predictions.pkl").open("wb") as handle:
        pickle.dump(preds, handle, protocol=pickle.HIGHEST_PROTOCOL)
    OUT.write_text(json.dumps({"overall": metrics}, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "per_class"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

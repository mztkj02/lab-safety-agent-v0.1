from __future__ import annotations

import json
import sys
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import coco_eval  # noqa: E402
from convert_strict_v2_to_coco import convert_split, load_names  # noqa: E402

STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
COCO = Path(r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_test_once")
GT_PATH = COCO / "test" / "_annotations.coco.json"
CONFIG = ROOT / "models" / "lab_items_yolo.expert_router.json"
OUT = ROOT / "reports" / "rfdetr_ab" / "clean_router_test_once.json"


def main() -> int:
    if not GT_PATH.exists():
        names = load_names(STRICT / "data.yaml")
        convert_split(STRICT, COCO, "test", "test", names, 1, 1)
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    assigned = {name_to_id[name]: branch for branch, spec in config["branches"].items() for name in spec["classes"]}
    preds = []
    from rfdetr import RFDETRMedium, RFDETRNano, RFDETRSmall

    for branch, spec in config["branches"].items():
        classes = {name_to_id[name] for name in spec["classes"]}
        if not classes:
            continue
        if spec["kind"] == "rfdetr":
            cls = {"rf640": RFDETRNano, "rf704": RFDETRNano, "small": RFDETRSmall, "medium": RFDETRMedium}[branch]
            model = cls(num_classes=len(names), device="cuda", resolution=int(spec.get("resolution") or 640), pretrain_weights=spec["weights"])
            for idx, im in enumerate(gt["images"]):
                det = model.predict([str(COCO / "test" / im["file_name"])], threshold=0.001, include_source_image=False)[0]
                for box, score, cls_id in zip(det.xyxy, det.confidence, det.class_id):
                    cid = int(cls_id) + 1
                    if assigned.get(cid) != branch:
                        continue
                    x1, y1, x2, y2 = (float(v) for v in box)
                    preds.append({"image_id": im["id"], "category_id": cid, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
                if (idx + 1) % 300 == 0:
                    print(f"{branch} {idx + 1}/{len(gt['images'])}", flush=True)
        else:
            model = YOLO(spec["weights"])
            for idx, im in enumerate(gt["images"]):
                result = model.predict(str(COCO / "test" / im["file_name"]), imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
                for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
                    cid = int(cls_id) + 1
                    if assigned.get(cid) != branch:
                        continue
                    x1, y1, x2, y2 = (float(v) for v in box.tolist())
                    preds.append({"image_id": im["id"], "category_id": cid, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
                if (idx + 1) % 300 == 0:
                    print(f"{branch} {idx + 1}/{len(gt['images'])}", flush=True)
    metrics = coco_eval(str(GT_PATH), preds)
    report = {"protocol": "pycocotools bbox maxDets=[1,10,100], independent test once", "metrics": {k: v for k, v in metrics.items() if k != "per_class"}, "per_class": metrics["per_class"], "test_evaluated": True}
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["metrics"]), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

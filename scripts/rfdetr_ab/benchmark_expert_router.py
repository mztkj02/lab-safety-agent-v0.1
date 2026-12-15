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
OUT = ROOT / "reports" / "rfdetr_ab" / "expert_router_benchmark.json"
CONFIG = ROOT / "models" / "lab_items_yolo.expert_router.json"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    chosen = {name_to_id[name]: branch for branch, spec in config["branches"].items() for name in spec["classes"]}
    models = {}
    yolo_branches = set()
    from rfdetr import RFDETRNano, RFDETRSmall, RFDETRMedium

    for branch, spec in config["branches"].items():
        if not spec["classes"]:
            continue
        if spec["kind"] == "rfdetr":
            cls = {"rf640": RFDETRNano, "rf704": RFDETRNano, "small": RFDETRSmall, "medium": RFDETRMedium}[branch]
            models[branch] = cls(num_classes=len(names), device="cuda", resolution=int(spec.get("resolution") or 640), pretrain_weights=spec["weights"])
        else:
            models[branch] = YOLO(spec["weights"])
            yolo_branches.add(branch)
    images = gt["images"][:60]
    preds = []
    latencies = []
    for idx, im in enumerate(images):
        path = str(COCO / im["file_name"])
        torch.cuda.synchronize()
        started = time.perf_counter()
        for branch, model in models.items():
            if branch in yolo_branches:
                result = model.predict(path, imgsz=int(config["branches"][branch].get("resolution") or 640), conf=0.001, iou=0.7, max_det=300, augment=bool(config["branches"][branch].get("augment")), device="cuda", verbose=False)[0]
                for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
                    cid = int(cls_id) + 1
                    if chosen.get(cid) != branch:
                        continue
                    x1, y1, x2, y2 = (float(v) for v in box.tolist())
                    preds.append({"image_id": im["id"], "category_id": cid, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
            else:
                det = model.predict([path], threshold=0.001, include_source_image=False)[0]
                for box, score, cls_id in zip(det.xyxy, det.confidence, det.class_id):
                    cid = int(cls_id) + 1
                    if chosen.get(cid) != branch:
                        continue
                    x1, y1, x2, y2 = (float(v) for v in box)
                    preds.append({"image_id": im["id"], "category_id": cid, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        torch.cuda.synchronize()
        latencies.append((time.perf_counter() - started) * 1000)
        if (idx + 1) % 10 == 0:
            print(f"{idx + 1}/{len(images)} avg={sum(latencies)/len(latencies):.1f}ms", flush=True)
    metrics = coco_eval(str(GT_PATH), preds)
    report = {
        "images": len(images),
        "avg_ms": sum(latencies) / len(latencies),
        "p95_ms": sorted(latencies)[int(len(latencies) * 0.95) - 1],
        "fps": 1000 / (sum(latencies) / len(latencies)),
        "peak_vram_gb": torch.cuda.max_memory_allocated() / 1024**3,
        "metrics": {k: v for k, v in metrics.items() if k != "per_class"},
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

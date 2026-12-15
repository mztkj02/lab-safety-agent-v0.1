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


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    metric_files = {
        "yolo": "baseline_yolo_coco_protocol.json",
        "v7": "v7_coco_protocol.json",
        "v9": "v9_coco_protocol.json",
        "v8": "v8_coco_protocol.json",
        "yolol": "yolol_coco_protocol.json",
        "rf640": "eval_rfdetr_nano_640_e10_best.json",
        "rf704": "eval_rfdetr_nano_704_eval.json",
        "small": "eval_rfdetr_small_640_e5_best.json",
        "medium": "eval_rfdetr_medium_640_e5_best.json",
    }
    pcs = {name: json.loads((ROOT / "reports" / "rfdetr_ab" / filename).read_text(encoding="utf-8"))["overall"]["per_class"] for name, filename in metric_files.items()}
    chosen = {name_to_id[name]: max((pc.get(name, {}).get("AP50", 0.0), branch) for branch, pc in pcs.items())[1] for name in names}
    yolo_weights = {
        "yolo": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v4_strict_v2\weights\best.pt"),
        "v7": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v7_targeted_ds_review_v2_e10\weights\best.pt"),
        "v9": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v9_chemist_eye_e10\weights\best.pt"),
        "v8": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v8_targeted_ds_review_v3_e10\weights\best.pt"),
        "yolol": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26l_v4_strict_v2_e30\weights\best.pt"),
    }
    models = {name: YOLO(str(weights)) for name, weights in yolo_weights.items()}
    from rfdetr import RFDETRNano, RFDETRSmall, RFDETRMedium

    rf_specs = {
        "rf640": (RFDETRNano, 640, r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_nano_640_e3_probe\checkpoint_best_total.pth"),
        "rf704": (RFDETRNano, 704, r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_nano_640_e3_probe\checkpoint_best_total.pth"),
        "small": (RFDETRSmall, 640, r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_small_640_e5_probe\checkpoint_best_total.pth"),
        "medium": (RFDETRMedium, 640, r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_medium_640_e5_probe\checkpoint_best_total.pth"),
    }
    for name, (cls, resolution, weights) in rf_specs.items():
        models[name] = cls(num_classes=len(names), device="cuda", resolution=resolution, pretrain_weights=weights)
    images = gt["images"][:60]
    preds = []
    latencies = []
    for idx, im in enumerate(images):
        path = str(COCO / im["file_name"])
        torch.cuda.synchronize()
        started = time.perf_counter()
        for branch, model in models.items():
            if branch in yolo_weights:
                result = model.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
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

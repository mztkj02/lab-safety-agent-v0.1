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
V9_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v9_chemist_eye_e10\weights\best.pt")
OUT = ROOT / "reports" / "rfdetr_ab" / "router_with_v9.json"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    images = gt["images"]
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions.pkl").open("rb") as handle:
        branches = pickle.load(handle)
    model = YOLO(str(V9_WEIGHTS))
    v9_preds = []
    for idx, im in enumerate(images):
        path = str(COCO / im["file_name"])
        result = model.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            v9_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        if (idx + 1) % 500 == 0:
            print(f"{idx + 1}/{len(images)}", flush=True)
    branches["v9"] = v9_preds
    metric_files = {
        "yolo": "baseline_yolo_coco_protocol.json",
        "v7": "v7_coco_protocol.json",
        "v9": "v9_coco_protocol.json",
        "rf640": "eval_rfdetr_nano_640_e10_best.json",
        "rf704": "eval_rfdetr_nano_704_eval.json",
        "small": "eval_rfdetr_small_640_e5_best.json",
    }
    pcs = {name: json.loads((ROOT / "reports" / "rfdetr_ab" / filename).read_text(encoding="utf-8"))["overall"]["per_class"] for name, filename in metric_files.items()}
    report = {"protocol": "pycocotools bbox maxDets=[1,10,100], val only", "variants": {}}
    for metric, tag in (("AP50", "router_all_ap50"), ("AP50_95", "router_all_ap5095")):
        chosen = {}
        for name in names:
            cid = name_to_id[name]
            candidates = []
            for branch, pc in pcs.items():
                value = pc.get(name, {}).get(metric, 0.0)
                if isinstance(value, (int, float)) and value == value:
                    candidates.append((value, branch))
            chosen[cid] = max(candidates)[1] if candidates else "yolo"
        preds = []
        for branch, branch_preds in branches.items():
            preds.extend(p for p in branch_preds if chosen.get(p["category_id"]) == branch)
        metrics = coco_eval(str(GT_PATH), preds)
        report["variants"][tag] = {k: v for k, v in metrics.items() if k != "per_class"}
        print(tag, json.dumps(report["variants"][tag]), flush=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

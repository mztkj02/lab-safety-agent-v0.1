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
YOLO_BRANCHES = {
    "v9": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v9_chemist_eye_e10\weights\best.pt"),
    "v8": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v8_targeted_ds_review_v3_e10\weights\best.pt"),
    "yolol": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26l_v4_strict_v2_e30\weights\best.pt"),
}
RF_MEDIUM_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_medium_640_e5_probe\checkpoint_best_total.pth")
OUT = ROOT / "reports" / "rfdetr_ab" / "router_all_branches.json"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    images = gt["images"]
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions.pkl").open("rb") as handle:
        branches = pickle.load(handle)
    for branch, weights in YOLO_BRANCHES.items():
        model = YOLO(str(weights))
        preds = []
        for idx, im in enumerate(images):
            path = str(COCO / im["file_name"])
            result = model.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
            for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
                x1, y1, x2, y2 = (float(v) for v in box.tolist())
                preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
            if (idx + 1) % 500 == 0:
                print(f"{branch} {idx + 1}/{len(images)}", flush=True)
        branches[branch] = preds
    from rfdetr import RFDETRMedium

    medium = RFDETRMedium(num_classes=len(names), device="cuda", resolution=640, pretrain_weights=str(RF_MEDIUM_WEIGHTS))
    medium_preds = []
    for idx, im in enumerate(images):
        det = medium.predict([str(COCO / im["file_name"])], threshold=0.001, include_source_image=False)[0]
        for box, score, cls_id in zip(det.xyxy, det.confidence, det.class_id):
            x1, y1, x2, y2 = (float(v) for v in box)
            medium_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        if (idx + 1) % 500 == 0:
            print(f"medium {idx + 1}/{len(images)}", flush=True)
    branches["medium"] = medium_preds
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions_all.pkl").open("wb") as handle:
        pickle.dump(branches, handle, protocol=pickle.HIGHEST_PROTOCOL)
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

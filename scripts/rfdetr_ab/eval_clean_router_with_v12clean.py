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
WEIGHTS = {
    "v7clean": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v7_clean_targeted_e10\weights\best.pt"),
    "v12clean": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v12_clean_lowap_e10\weights\best.pt"),
    "v13clean": Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v13_clean_weak2_e10\weights\best.pt"),
}
OUT = ROOT / "reports" / "rfdetr_ab" / "clean_router_with_v12clean.json"


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions_all.pkl").open("rb") as handle:
        all_branches = pickle.load(handle)
    clean_names = {"yolo", "yolol", "rf640", "rf704", "small", "medium"}
    branches = {name: preds for name, preds in all_branches.items() if name in clean_names}
    for branch, weights in WEIGHTS.items():
        model = YOLO(str(weights))
        preds = []
        for idx, im in enumerate(gt["images"]):
            result = model.predict(str(COCO / im["file_name"]), imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
            for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
                x1, y1, x2, y2 = (float(v) for v in box.tolist())
                preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
            if (idx + 1) % 500 == 0:
                print(f"{branch} {idx + 1}/{len(gt['images'])}", flush=True)
        branches[branch] = preds
        with (ROOT / "reports" / "rfdetr_ab" / f"val_{branch}_predictions.pkl").open("wb") as handle:
            pickle.dump(preds, handle, protocol=pickle.HIGHEST_PROTOCOL)
    metric_files = {
        "yolo": "baseline_yolo_coco_protocol.json",
        "v7clean": "v7clean_coco_protocol.json",
        "v12clean": "v12clean_coco_protocol.json",
        "v13clean": "v13clean_coco_protocol.json",
        "yolol": "yolol_coco_protocol.json",
        "rf640": "eval_rfdetr_nano_640_e10_best.json",
        "rf704": "eval_rfdetr_nano_704_eval.json",
        "small": "eval_rfdetr_small_640_e5_best.json",
        "medium": "eval_rfdetr_medium_640_e5_best.json",
    }
    pcs = {name: json.loads((ROOT / "reports" / "rfdetr_ab" / filename).read_text(encoding="utf-8"))["overall"]["per_class"] for name, filename in metric_files.items()}
    report = {"protocol": "pycocotools bbox maxDets=[1,10,100], val only", "variants": {}}
    for metric, tag in (("AP50", "clean_router_ap50"), ("AP50_95", "clean_router_ap5095")):
        chosen = {name_to_id[name]: max((pc.get(name, {}).get(metric, 0.0), branch) for branch, pc in pcs.items())[1] for name in names}
        routed = [p for branch, branch_preds in branches.items() for p in branch_preds if chosen.get(p["category_id"]) == branch]
        metrics = coco_eval(str(GT_PATH), routed)
        report["variants"][tag] = {k: v for k, v in metrics.items() if k != "per_class"}
        print(tag, json.dumps(report["variants"][tag]), flush=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

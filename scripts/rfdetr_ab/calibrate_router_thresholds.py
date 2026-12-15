from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import _iou_matrix, best_f1_point, pr_at_threshold  # noqa: E402

COCO = Path(r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco\valid")
GT_PATH = COCO / "_annotations.coco.json"
OUT = ROOT / "reports" / "rfdetr_ab" / "router_threshold_calibration.json"


def class_curve(gt_by_img, preds, thresholds):
    rows = []
    for conf in thresholds:
        tp = fp = fn = 0
        for image_id, gts in gt_by_img.items():
            ps = sorted((p for p in preds if p["image_id"] == image_id and p["score"] >= conf), key=lambda p: -p["score"])
            used = [False] * len(gts)
            for p in ps:
                best_iou, best_j = 0.0, -1
                for j, box in enumerate(gts):
                    if used[j]:
                        continue
                    iou = float(_iou_matrix(np.array(p["bbox"], dtype=np.float32)[None], box[None])[0, 0])
                    if iou > best_iou:
                        best_iou, best_j = iou, j
                if best_iou >= 0.5 and best_j >= 0:
                    used[best_j] = True
                    tp += 1
                else:
                    fp += 1
            fn += used.count(False)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append({"conf": conf, "precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn})
    return rows


def main() -> int:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions_all.pkl").open("rb") as handle:
        branches = pickle.load(handle)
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
    report = {"protocol": "greedy IoU>=0.5 matching, val only", "variants": {}}
    for metric, tag in (("AP50", "router_all_ap50"), ("AP50_95", "router_all_ap5095")):
        chosen = {}
        for name in names:
            candidates = [(pc.get(name, {}).get(metric, 0.0), branch) for branch, pc in pcs.items()]
            chosen[name_to_id[name]] = max(candidates)[1]
        preds = []
        for branch, branch_preds in branches.items():
            preds.extend(p for p in branch_preds if chosen.get(p["category_id"]) == branch)
        report["variants"][tag] = {
            "at_0.25": pr_at_threshold(GT_PATH, preds, conf=0.25),
            "best_global": best_f1_point(GT_PATH, preds),
        }
        thresholds = np.arange(0.05, 0.96, 0.05)
        per_class = {}
        for name in names:
            cid = name_to_id[name]
            gts = {}
            for ann in gt["annotations"]:
                if ann["category_id"] == cid:
                    gts.setdefault(ann["image_id"], []).append(np.array(ann["bbox"], dtype=np.float32))
            class_preds = [p for p in preds if p["category_id"] == cid]
            support = sum(len(v) for v in gts.values())
            if support < 5 or not class_preds:
                per_class[name] = {"conf": 0.4, "support": support, "reason": "low_support_or_no_predictions"}
                continue
            curve = class_curve(gts, class_preds, thresholds)
            best = max(curve, key=lambda row: row["f1"])
            per_class[name] = {**best, "support": support}
        calibrated = [p for p in preds if p["score"] >= per_class[names[p["category_id"] - 1]]["conf"]]
        report["variants"][tag]["per_class_thresholds"] = per_class
        report["variants"][tag]["calibrated"] = pr_at_threshold(GT_PATH, calibrated, conf=0.0)
        print(tag, json.dumps(report["variants"][tag]), flush=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

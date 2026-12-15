from __future__ import annotations

import csv
import json
import pickle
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
YOLO_L_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26l_v4_strict_v2_e30\weights\best.pt")
YOLO_V6_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v6_targeted_ds_review_e10\weights\best.pt")
YOLO_V7_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v7_targeted_ds_review_v2_e10\weights\best.pt")
YOLO_V8_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v8_targeted_ds_review_v3_e10\weights\best.pt")
RF_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_nano_640_e3_probe\checkpoint_best_total.pth")
RF_SMALL_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_small_640_e5_probe\checkpoint_best_total.pth")
RF_MEDIUM_WEIGHTS = Path(r"D:\XHHinfo\datasets\lab-yolo\runs\rfdetr_ab\rfdetr_medium_640_e5_probe\checkpoint_best_total.pth")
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


def wbf(preds: list[dict], iou_thr: float = 0.5) -> list[dict]:
    by_image: dict[int, list[dict]] = {}
    for pred in preds:
        by_image.setdefault(pred["image_id"], []).append(pred)
    kept: list[dict] = []
    for rows in by_image.values():
        rows = sorted(rows, key=lambda r: r["score"], reverse=True)
        clusters: list[list[dict]] = []
        for row in rows:
            x1, y1, w, h = row["bbox"]
            box = [x1, y1, x1 + w, y1 + h]
            best_cluster = None
            best_iou = 0.0
            for cluster in clusters:
                if cluster[0]["category_id"] != row["category_id"]:
                    continue
                ox1, oy1, ow, oh = cluster[0]["bbox"]
                other_box = [ox1, oy1, ox1 + ow, oy1 + oh]
                ix1, iy1 = max(box[0], other_box[0]), max(box[1], other_box[1])
                ix2, iy2 = min(box[2], other_box[2]), min(box[3], other_box[3])
                inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
                union = (box[2] - box[0]) * (box[3] - box[1]) + (other_box[2] - other_box[0]) * (other_box[3] - other_box[1]) - inter
                iou = inter / union if union > 0 else 0.0
                if iou > best_iou:
                    best_iou, best_cluster = iou, cluster
            if best_cluster is not None and best_iou >= iou_thr:
                best_cluster.append(row)
            else:
                clusters.append([row])
        for cluster in clusters:
            weights = [max(float(r["score"]), 1e-6) for r in cluster]
            total = sum(weights)
            x1 = sum(r["bbox"][0] * w for r, w in zip(cluster, weights)) / total
            y1 = sum(r["bbox"][1] * w for r, w in zip(cluster, weights)) / total
            x2 = sum((r["bbox"][0] + r["bbox"][2]) * w for r, w in zip(cluster, weights)) / total
            y2 = sum((r["bbox"][1] + r["bbox"][3]) * w for r, w in zip(cluster, weights)) / total
            kept.append({
                "image_id": cluster[0]["image_id"],
                "category_id": cluster[0]["category_id"],
                "bbox": [x1, y1, max(x2 - x1, 0.0), max(y2 - y1, 0.0)],
                "score": max(float(r["score"]) for r in cluster),
            })
    return kept


def main() -> None:
    from rfdetr import RFDETRNano, RFDETRSmall, RFDETRMedium

    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    images = gt["images"]
    names = [c["name"] for c in gt["categories"]]
    name_to_id = {name: idx + 1 for idx, name in enumerate(names)}
    paths = [str(COCO / im["file_name"]) for im in images]
    yolo = YOLO(str(YOLO_WEIGHTS))
    yolo_l = YOLO(str(YOLO_L_WEIGHTS))
    yolo_v6 = YOLO(str(YOLO_V6_WEIGHTS))
    yolo_v7 = YOLO(str(YOLO_V7_WEIGHTS))
    yolo_v8 = YOLO(str(YOLO_V8_WEIGHTS))
    rf = RFDETRNano(num_classes=len(names), device="cuda", resolution=640, pretrain_weights=str(RF_WEIGHTS))
    rf704 = RFDETRNano(num_classes=len(names), device="cuda", resolution=704, pretrain_weights=str(RF_WEIGHTS))
    rf_small = RFDETRSmall(num_classes=len(names), device="cuda", resolution=640, pretrain_weights=str(RF_SMALL_WEIGHTS))
    rf_medium = RFDETRMedium(num_classes=len(names), device="cuda", resolution=640, pretrain_weights=str(RF_MEDIUM_WEIGHTS))
    yolo_preds: list[dict] = []
    yolo_l_preds: list[dict] = []
    yolo_v6_preds: list[dict] = []
    yolo_v7_preds: list[dict] = []
    yolo_v8_preds: list[dict] = []
    rf_preds: list[dict] = []
    rf704_preds: list[dict] = []
    rf_small_preds: list[dict] = []
    rf_medium_preds: list[dict] = []
    t0 = time.perf_counter()
    for idx, (im, path) in enumerate(zip(images, paths)):
        result = yolo.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            yolo_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        result_l = yolo_l.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result_l.boxes.xyxy, result_l.boxes.conf, result_l.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            yolo_l_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        result_v6 = yolo_v6.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result_v6.boxes.xyxy, result_v6.boxes.conf, result_v6.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            yolo_v6_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        result_v7 = yolo_v7.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result_v7.boxes.xyxy, result_v7.boxes.conf, result_v7.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            yolo_v7_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        result_v8 = yolo_v8.predict(path, imgsz=640, conf=0.001, iou=0.7, max_det=300, device="cuda", verbose=False)[0]
        for box, score, cls_id in zip(result_v8.boxes.xyxy, result_v8.boxes.conf, result_v8.boxes.cls):
            x1, y1, x2, y2 = (float(v) for v in box.tolist())
            yolo_v8_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        det = rf.predict([path], threshold=0.001, include_source_image=False)[0]
        for box, score, cls_id in zip(det.xyxy, det.confidence, det.class_id):
            x1, y1, x2, y2 = (float(v) for v in box)
            rf_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        det704 = rf704.predict([path], threshold=0.001, include_source_image=False)[0]
        for box, score, cls_id in zip(det704.xyxy, det704.confidence, det704.class_id):
            x1, y1, x2, y2 = (float(v) for v in box)
            rf704_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        det_small = rf_small.predict([path], threshold=0.001, include_source_image=False)[0]
        for box, score, cls_id in zip(det_small.xyxy, det_small.confidence, det_small.class_id):
            x1, y1, x2, y2 = (float(v) for v in box)
            rf_small_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        det_medium = rf_medium.predict([path], threshold=0.001, include_source_image=False)[0]
        for box, score, cls_id in zip(det_medium.xyxy, det_medium.confidence, det_medium.class_id):
            x1, y1, x2, y2 = (float(v) for v in box)
            rf_medium_preds.append({"image_id": im["id"], "category_id": int(cls_id) + 1, "bbox": [x1, y1, x2 - x1, y2 - y1], "score": float(score)})
        if (idx + 1) % 500 == 0:
            print(f"{idx + 1}/{len(images)} {time.perf_counter() - t0:.1f}s", flush=True)
    v7_pc = {r["class"]: float(r["ap50"]) for r in csv.DictReader((ROOT / "reports" / "v7_targeted_ds_review_v2_val" / "val_per_class.csv").open(encoding="utf-8-sig"))}
    v8_pc = {r["class"]: float(r["ap50"]) for r in csv.DictReader((ROOT / "reports" / "v8_targeted_ds_review_v3_val" / "val_per_class.csv").open(encoding="utf-8-sig"))}
    choose_v8 = {name_to_id[name] for name in names if v8_pc.get(name, 0.0) > v7_pc.get(name, 0.0)}
    yolo_v7v8_preds = [p for p in yolo_v8_preds if p["category_id"] in choose_v8] + [p for p in yolo_v7_preds if p["category_id"] not in choose_v8]
    branch_specs = {
        "yolo": (yolo_preds, "baseline_yolo_coco_protocol.json"),
        "v7": (yolo_v7_preds, "v7_coco_protocol.json"),
        "rf640": (rf_preds, "eval_rfdetr_nano_640_e10_best.json"),
        "rf704": (rf704_preds, "eval_rfdetr_nano_704_eval.json"),
        "small": (rf_small_preds, "eval_rfdetr_small_640_e5_best.json"),
    }
    branch_pc = {name: json.loads((ROOT / "reports" / "rfdetr_ab" / filename).read_text(encoding="utf-8"))["overall"]["per_class"] for name, (_, filename) in branch_specs.items()}
    with (ROOT / "reports" / "rfdetr_ab" / "val_branch_predictions.pkl").open("wb") as handle:
        pickle.dump({name: preds for name, (preds, _) in branch_specs.items()}, handle, protocol=pickle.HIGHEST_PROTOCOL)
    variants = {
        "yolo": yolo_preds,
        "rfdetr": rf_preds,
        "union_nms_050": nms(yolo_preds + rf_preds, 0.50),
        "union_nms_060": nms(yolo_preds + rf_preds, 0.60),
        "union_nms_070": nms(yolo_preds + rf_preds, 0.70),
        "wbf_040": wbf(yolo_preds + rf_preds, 0.40),
        "wbf_050": wbf(yolo_preds + rf_preds, 0.50),
        "wbf_060": wbf(yolo_preds + rf_preds, 0.60),
        "wbf_640_704_060": wbf(yolo_preds + rf_preds + rf704_preds, 0.60),
        "wbf_640_704_small_060": wbf(yolo_preds + rf_preds + rf704_preds + rf_small_preds, 0.60),
        "wbf_640_704_small_v6_060": wbf(yolo_preds + yolo_v6_preds + rf_preds + rf704_preds + rf_small_preds, 0.60),
        "wbf_640_704_small_v7_060": wbf(yolo_preds + yolo_v7_preds + rf_preds + rf704_preds + rf_small_preds, 0.60),
        "wbf_640_704_small_v7v8router_060": wbf(yolo_preds + yolo_v7v8_preds + rf_preds + rf704_preds + rf_small_preds, 0.60),
        "wbf_640_704_small_yolol_060": wbf(yolo_preds + yolo_l_preds + rf_preds + rf704_preds + rf_small_preds, 0.60),
        "wbf_640_704_small_medium_060": wbf(yolo_preds + rf_preds + rf704_preds + rf_small_preds + rf_medium_preds, 0.60),
        "union_nms_640_704_070": nms(yolo_preds + rf_preds + rf704_preds, 0.70),
    }
    yolo_pc = json.loads((ROOT / "reports" / "rfdetr_ab" / "baseline_yolo_coco_protocol.json").read_text(encoding="utf-8"))["overall"]["per_class"]
    rf_pc = json.loads((ROOT / "reports" / "rfdetr_ab" / "eval_rfdetr_nano_640_e10_best.json").read_text(encoding="utf-8"))["overall"]["per_class"]
    for metric, tag in (("AP50_95", "router_5095"), ("AP50", "router_50")):
        choose_rf = set()
        for name in names:
            y = yolo_pc.get(name, {}).get(metric, 0.0)
            r = rf_pc.get(name, {}).get(metric, 0.0)
            if isinstance(y, float) and isinstance(r, float) and r > y:
                choose_rf.add(name_to_id[name])
        variants[tag] = [
            pred for pred in rf_preds if pred["category_id"] in choose_rf
        ] + [
            pred for pred in yolo_preds if pred["category_id"] not in choose_rf
        ]
    for metric, tag in (("AP50", "router_all_ap50"), ("AP50_95", "router_all_ap5095")):
        chosen = {}
        for name in names:
            cid = name_to_id[name]
            candidates = []
            for branch, pc in branch_pc.items():
                value = pc.get(name, {}).get(metric, 0.0)
                if isinstance(value, (int, float)) and value == value:
                    candidates.append((value, branch))
            chosen[cid] = max(candidates)[1] if candidates else "yolo"
        routed = []
        for branch, (preds, _) in branch_specs.items():
            routed.extend(p for p in preds if chosen.get(p["category_id"]) == branch)
        variants[tag] = routed
    for metric, tag in (("AP50", "router_top2_ap50_wbf"), ("AP50_95", "router_top2_ap5095_wbf")):
        chosen = {}
        for name in names:
            cid = name_to_id[name]
            candidates = []
            for branch, pc in branch_pc.items():
                value = pc.get(name, {}).get(metric, 0.0)
                if isinstance(value, (int, float)) and value == value:
                    candidates.append((value, branch))
            chosen[cid] = {branch for _, branch in sorted(candidates, reverse=True)[:2]}
        routed = []
        for branch, (preds, _) in branch_specs.items():
            routed.extend(p for p in preds if p["category_id"] in chosen and branch in chosen[p["category_id"]])
        variants[tag] = wbf(routed, 0.60)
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

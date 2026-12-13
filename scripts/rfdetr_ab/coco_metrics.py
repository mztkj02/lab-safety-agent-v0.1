#!/usr/bin/env python
"""Shared COCO-protocol metrics for the RF-DETR vs YOLO A/B.

Every number in reports/rfdetr_ab is produced here, so RF-DETR and the YOLO baseline are
scored by the *same* evaluator (pycocotools), on the *same* GT json (val only), with the
same maxDets. That removes the "ultralytics mAP vs pycocotools mAP" ambiguity.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

import numpy as np


# ---------------------------------------------------------------- COCO evaluation
def _iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """a: (N,4) xywh, b: (M,4) xywh -> (N,M) IoU."""
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)), dtype=np.float32)
    ax1, ay1, aw, ah = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
    bx1, by1, bw, bh = b[:, 0], b[:, 1], b[:, 2], b[:, 3]
    ax2, ay2 = ax1 + aw, ay1 + ah
    bx2, by2 = bx1 + bw, by1 + bh
    ix1 = np.maximum(ax1[:, None], bx1[None, :])
    iy1 = np.maximum(ay1[:, None], by1[None, :])
    ix2 = np.minimum(ax2[:, None], bx2[None, :])
    iy2 = np.minimum(ay2[:, None], by2[None, :])
    iw = np.clip(ix2 - ix1, 0, None)
    ih = np.clip(iy2 - iy1, 0, None)
    inter = iw * ih
    union = (aw * ah)[:, None] + (bw * bh)[None, :] - inter
    return np.where(union > 0, inter / np.maximum(union, 1e-9), 0.0)


def coco_eval(
    gt_path: str | Path,
    preds: list[dict[str, Any]],
    *,
    class_agnostic: bool = False,
    per_class: bool = True,
) -> dict[str, Any]:
    """pycocotools COCOeval on bbox. preds = [{image_id, category_id, bbox:[x,y,w,h], score}]."""
    from pycocotools.coco import COCO
    from pycocotools.cocoeval import COCOeval

    coco_gt = COCO(str(gt_path))
    if not preds:
        return {"mAP50": 0.0, "mAP50_95": 0.0, "note": "no predictions", "per_class": {}}

    if class_agnostic:
        # single virtual category: measures localisation/objectness only
        cat = coco_gt.dataset["categories"][0]["id"]
        preds = [dict(p, category_id=cat) for p in preds]
        coco_gt = COCO()
        data = json.loads(Path(gt_path).read_text(encoding="utf-8"))
        for a in data["annotations"]:
            a["category_id"] = cat
        data["categories"] = [{"id": cat, "name": "object"}]
        coco_gt.dataset = data
        coco_gt.createIndex()

    coco_dt = coco_gt.loadRes(preds)
    ev = COCOeval(coco_gt, coco_dt, "bbox")
    ev.params.maxDets = [1, 10, 100]
    ev.evaluate()
    ev.accumulate()
    ev.summarize()

    s = ev.stats
    out: dict[str, Any] = {
        "mAP50_95": float(s[0]),
        "mAP50": float(s[1]),
        "mAP75": float(s[2]),
        "mAP_small": float(s[3]),
        "mAP_medium": float(s[4]),
        "mAP_large": float(s[5]),
        "AR_maxDets1": float(s[6]),
        "AR_maxDets10": float(s[7]),
        "AR_maxDets100": float(s[8]),
        "num_images": int(len(coco_gt.dataset["images"])),
        "num_gt_anns": int(len(coco_gt.dataset["annotations"])),
        "num_predictions": int(len(preds)),
        "class_agnostic": class_agnostic,
    }

    if per_class and not class_agnostic:
        cats = sorted(coco_gt.dataset["categories"], key=lambda c: c["id"])
        id2name = {c["id"]: c["name"] for c in cats}
        precision = ev.eval["precision"]  # [T, R, K, A, M]
        pc = {}
        for k, c in enumerate(cats):
            p = precision[:, :, k, 0, 2]  # IoU=0.5:0.95 area=all maxDets=100
            valid = p[p > -1]
            ap50_95 = float(np.mean(valid)) if valid.size else float("nan")
            p50 = precision[0, :, k, 0, 2]
            v50 = p50[p50 > -1]
            ap50 = float(np.mean(v50)) if v50.size else float("nan")
            n_gt = sum(1 for a in coco_gt.dataset["annotations"] if a["category_id"] == c["id"])
            pc[id2name[c["id"]]] = {"AP50": ap50, "AP50_95": ap50_95, "gt_instances": int(n_gt)}
        out["per_class"] = pc

    return out


# ---------------------------------------------------------------- P / R / F1
def pr_at_threshold(
    gt_path: str | Path,
    preds: list[dict[str, Any]],
    *,
    conf: float = 0.25,
    iou_thr: float = 0.5,
) -> dict[str, float]:
    """Greedy per-image matching -> precision / recall / F1 at one confidence threshold."""
    data = json.loads(Path(gt_path).read_text(encoding="utf-8"))
    gt_by_img: dict[int, list[tuple[int, np.ndarray]]] = defaultdict(list)
    for a in data["annotations"]:
        gt_by_img[a["image_id"]].append((a["category_id"], np.array(a["bbox"], dtype=np.float32)))
    pred_by_img: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for p in preds:
        if p["score"] >= conf:
            pred_by_img[p["image_id"]].append(p)

    tp = fp = fn = 0
    for img in data["images"]:
        gts = gt_by_img.get(img["id"], [])
        ps = sorted(pred_by_img.get(img["id"], []), key=lambda x: -x["score"])
        used = [False] * len(gts)
        for p in ps:
            best_iou, best_j = 0.0, -1
            for j, (cid, box) in enumerate(gts):
                if used[j] or cid != p["category_id"]:
                    continue
                iou = float(_iou_matrix(np.array(p["bbox"], dtype=np.float32)[None], box[None])[0, 0])
                if iou > best_iou:
                    best_iou, best_j = iou, j
            if best_iou >= iou_thr and best_j >= 0:
                used[best_j] = True
                tp += 1
            else:
                fp += 1
        fn += used.count(False)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"precision": prec, "recall": rec, "f1": f1, "tp": tp, "fp": fp, "fn": fn, "conf": conf}


def best_f1_point(gt_path: str | Path, preds: list[dict[str, Any]], thresholds: Iterable[float] | None = None) -> dict[str, float]:
    thresholds = thresholds or [round(x, 3) for x in np.arange(0.05, 0.96, 0.05)]
    best = None
    for c in thresholds:
        r = pr_at_threshold(gt_path, preds, conf=float(c))
        if best is None or r["f1"] > best["f1"]:
            best = r
    return best or {}

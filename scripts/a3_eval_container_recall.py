#!/usr/bin/env python3
"""Evaluate A3 container/heat baseline against human scene-level labels (when filled).

Read-only: joins reports/fusion/a3_labeling_template.csv (human-filled GT counts) with
reports/fusion/a3_container_recall_baseline.json detection lanes. Empty/blank GT returns
status="no_labels" (no fabricated metrics). Scene count-level comparison is coarse:
TP=min(pred,gt), FP=max(0,pred-gt), FN=max(0,gt-pred) per image, micro-summed; not bbox IoU.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping

ROOT = Path(__file__).resolve().parents[1]
DEF_LABELS = ROOT / "reports/fusion/a3_labeling_template.csv"
DEF_BASE = ROOT / "reports/fusion/a3_container_recall_baseline.json"
DEF_OUT = ROOT / "reports/fusion/a3_container_recall_eval.json"


def _clean(v: Any) -> str:
    return str(v or "").strip()


def _num(v: Any) -> float | None:
    s = _clean(v).lower()
    if s in ("", "unknown", "na", "n/a", "none", "null", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def is_labeled_row(row: Mapping[str, Any]) -> bool:
    status = _clean(row.get("annotation_status")).lower()
    if status and status != "blank_template_not_labeled":
        return True
    return any(_clean(row.get(k)) for k in ("container_count_gt", "heat_source_count_gt", "active_heat_visible", "risk_types_gt"))


def _pred_counts(images: List[Mapping[str, Any]], group: str, key: str = "groups") -> Dict[str, int]:
    out: Dict[str, int] = {}
    for im in images:
        name = Path(str(im.get("name") or "")).name
        groups = im.get(key) if isinstance(im.get(key), Mapping) else {}
        if isinstance(groups, Mapping):
            out[name] = int(groups.get(group, 0) or 0)
    return out


def _scores(gt_map: Dict[str, float | None], pred_map: Dict[str, int], images: List[str]) -> Dict[str, Any]:
    tp = fp = fn = 0
    rows = []
    skipped_not_in_baseline = []
    for name in images:
        gt = gt_map.get(name)
        if gt is None:
            continue
        if name not in pred_map:
            # Baseline has no prediction record for this image (not evaluated there):
            # never count missing baseline coverage as a model false negative.
            skipped_not_in_baseline.append(name)
            continue
        pred = int(pred_map.get(name, 0))
        t, f_pos, f_neg = int(min(pred, int(gt))), max(0, pred - int(gt)), max(0, int(gt) - pred)
        tp += t; fp += f_pos; fn += f_neg
        rows.append({"image": name, "gt": gt, "pred": pred, "tp": t, "fp": f_pos, "fn": f_neg})
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"images_evaluated": len(rows), "tp": tp, "fp": fp, "fn": fn,
            "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "per_image": rows,
            "images_not_in_baseline": skipped_not_in_baseline}


def evaluate(labels_path: Path, baseline_path: Path) -> Dict[str, Any]:
    with labels_path.open(encoding="utf-8-sig", newline="") as f:
        label_rows = list(csv.DictReader(f))
    labeled = [r for r in label_rows if is_labeled_row(r)]
    out: Dict[str, Any] = {"schema": "a3-container-recall-eval-v1", "labels": str(labels_path), "baseline": str(baseline_path),
                           "label_rows": len(label_rows), "labeled_rows": len(labeled), "scope": "scene count-level only; not bbox IoU; only human labels; not blind"}
    if not labeled:
        out.update(status="no_labels", reason="annotation templates are blank / no human labels; no metrics computed",
                   metrics=None, notes=["填充 a3_labeling_template.csv 的 container_count_gt / heat_source_count_gt / active_heat_visible 后再跑",
                                         "禁止用AI或模型输出自动充GT"])
        return out
    base = json.loads(baseline_path.read_text(encoding="utf-8"))
    lanes = base.get("lanes") if isinstance(base.get("lanes"), Mapping) else {}
    lab = lanes.get("lab_items_yolo") if isinstance(lanes.get("lab_items_yolo"), Mapping) else {}
    proxy = lanes.get("yolo11n_coco_proxy") if isinstance(lanes.get("yolo11n_coco_proxy"), Mapping) else {}
    lab_imgs = lab.get("images") if isinstance(lab.get("images"), list) else []
    proxy_imgs = proxy.get("images") if isinstance(proxy.get("images"), list) else []
    image_names = [Path(str(r.get("image_path") or r.get("image_id") or "")).name for r in labeled]
    gt_container = {Path(str(r.get("image_path") or r.get("image_id") or "")).name: _num(r.get("container_count_gt")) for r in labeled}
    gt_heat = {Path(str(r.get("image_path") or r.get("image_id") or "")).name: _num(r.get("heat_source_count_gt")) for r in labeled}
    metrics = {
        "lab_items_yolo_container": _scores(gt_container, _pred_counts(lab_imgs, "container"), image_names),
        "lab_items_yolo_heat": _scores(gt_heat, _pred_counts(lab_imgs, "heat"), image_names),
        "coco_proxy_container": _scores(gt_container, _pred_counts(proxy_imgs, "proxy_container"), image_names),
        "active_heat_visible": "not_evaluated: baseline has no active-heat prediction field; human labels only",
    }
    out.update(status="evaluated", metrics=metrics,
               notes=["scene count-level only; not bbox IoU/定位准确率；小样本/人工标注仍需双标仲裁",
                      "非盲 dev；blind_v1/v2 不用于本评估", "active heat未评测（基线没有该输出）"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default=str(DEF_LABELS))
    ap.add_argument("--baseline", default=str(DEF_BASE))
    ap.add_argument("--out", default=str(DEF_OUT))
    a = ap.parse_args()
    res = evaluate(Path(a.labels), Path(a.baseline))
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("status", "label_rows", "labeled_rows", "reason", "metrics") if k in res}, ensure_ascii=False)[:1200])
    print("wrote", Path(a.out))


if __name__ == "__main__":
    main()

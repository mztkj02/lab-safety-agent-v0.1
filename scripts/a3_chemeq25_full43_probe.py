#!/usr/bin/env python3
"""task-65: full 43-image A3 probe of existing models/chemeq25_yolo11n.pt + union Go line vs lab_items lane.

Zero-API, local CPU inference with DEFAULT conf=0.25 and imgsz=640 (no threshold tuning, no training).
Reads the same numeric-label subset as scripts/a3_labeled_lane_eval.py from reports/fusion/a3_labeling_filled.csv
(43 images: 37 with numeric container GT, 43 with numeric heat GT) and the existing per-image lab_items lane
predictions from reports/fusion/a3_labeled_lanes_43.json. Never reads/touches blind_v1/blind_v2, never changes
defaults/weights/src. Writes ONLY the three task-65 files:
  scripts/a3_chemeq25_full43_probe.py
  reports/fusion/a3_chemeq25_full43_probe.json
  reports/fusion/a3_chemeq25_full43_probe.md

Metrics are SCENE COUNT-LEVEL only: TP=min(pred,gt), FP=max(pred-gt,0), FN=max(gt-pred,0) per image, micro-summed.
Not bbox IoU / mAP / object-level acceptance. Non-blind dev; labels are single-annotator WeChat dev labels
(7 rows are approximate). Union of lab_items (class/conf/group only, NO bbox in its lane JSON) and chemeq25
(with bbox) cannot be deduplicated: report optimistic p_opt=min(gt, lab+chemeq) and conservative
p_cons=max(lab, chemeq) bounds, plus raw sum for diagnosis. No fake dedupe.
"""
from __future__ import annotations

import csv
import gc
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
FUS = ROOT / "reports" / "fusion"
LABELS = FUS / "a3_labeling_filled.csv"
LAB_LANES = FUS / "a3_labeled_lanes_43.json"
LAB_EVAL = FUS / "a3_labeled_scene_eval_45.json"
WEIGHTS = ROOT / "models" / "chemeq25_yolo11n.pt"
OUT_JSON = FUS / "a3_chemeq25_full43_probe.json"
OUT_MD = FUS / "a3_chemeq25_full43_probe.md"

CONF = 0.25
IMGSZ = 640
DEVICE = "cpu"
MIN_AVAIL_GB = float(os.environ.get("A3_MIN_AVAIL_GB", "0.8"))
LOAD_BUDGET_S = 120.0
INFER_BUDGET_S = 30.0

# ---------------------------------------------------------------------------
# Explicit mapping, fixed from the ACTUAL model.names (verified by loading the weight).
# Expected 25 names: 0..24 as listed below. Script refuses to fabricate a mapping if names differ.
# ---------------------------------------------------------------------------
EXPECTED_NAMES = {
    0: "beaker",
    1: "buchner_funnel",
    2: "burette_stand",
    3: "calorimeter",
    4: "conical_flask",
    5: "funnel",
    6: "glass_rod",
    7: "measuring_cylinder",
    8: "mechanical_balance",
    9: "nessler_reagent_bottle",
    10: "pipette",
    11: "mortar_pestle",
    12: "precision_balance",
    13: "reagent_bottle",
    14: "round_bottom_flask",
    15: "round_bottom_flask_2_neck",
    16: "round_bottom_flask_3_neck",
    17: "separatory_funnel",
    18: "alcohol_lamp",
    19: "test_tube_holder",
    20: "test_tube",
    21: "volumetric_flask",
    22: "volumetric_pipette",
    23: "wash_bottle",
    24: "weighing_bottle",
}

# Container group (17 classes): vessels / funnels / tubes / bottles / cylinders / pipettes, as pre-registered in task-65.
CONTAINER_CLASSES = [
    "beaker", "buchner_funnel", "conical_flask", "funnel", "measuring_cylinder",
    "nessler_reagent_bottle", "pipette", "reagent_bottle", "round_bottom_flask",
    "round_bottom_flask_2_neck", "round_bottom_flask_3_neck", "separatory_funnel",
    "test_tube", "volumetric_flask", "volumetric_pipette", "wash_bottle", "weighing_bottle",
]
# Heat group (1 class): the only heating apparatus in the 25-name model. There is no "Spirit_Lamp" literal;
# the actual class is "alcohol_lamp". "calorimeter" is a measuring instrument, NOT counted as a heat source.
HEAT_CLASSES = ["alcohol_lamp"]
EXCLUDED_CLASSES = {
    "burette_stand": "stand/holder (explicitly excluded)",
    "calorimeter": "measuring instrument, not a container and not a heat source (see sensitivity: calorimeter_as_heat)",
    "glass_rod": "tool/stirring rod, not a container",
    "mechanical_balance": "balance/instrument (explicitly excluded)",
    "mortar_pestle": "grinding tool, not a container",
    "precision_balance": "balance/instrument (explicitly excluded)",
    "test_tube_holder": "rack/holder, not a container (holder exclusion analogue of funnel rack)",
}
# Note: there is no laptop / computer class in this 25-class model.
ALL_CLASSES = CONTAINER_CLASSES + HEAT_CLASSES + list(EXCLUDED_CLASSES)
assert set(ALL_CLASSES) == set(EXPECTED_NAMES.values()), "mapping/name mismatch"
assert len(ALL_CLASSES) == len(set(ALL_CLASSES)) == 25

# Post-hoc sensitivity mappings (diagnostic only; never used for the Go decision).
CONTAINER_NO_PIPETTES = [c for c in CONTAINER_CLASSES if c not in ("pipette", "volumetric_pipette")]
CONTAINER_NO_FUNNELS_PIPETTES = [c for c in CONTAINER_NO_PIPETTES if c not in ("funnel", "buchner_funnel")]
HEAT_PLUS_CALORIMETER = HEAT_CLASSES + ["calorimeter"]

BUCKETS = [("0", 0, 0), ("1-3", 1, 3), ("4-10", 4, 10), (">10", 11, None)]
BUCKET_LABELS = {"0": "0", "1-3": "1–3", "4-10": "4–10", ">10": ">10"}


def avail_gb() -> float:
    return round(psutil.virtual_memory().available / 1e9, 2)


def rss_mb() -> float:
    return round(psutil.Process().memory_info().rss / 1e6, 1)


def numeric(v):
    s = str(v or "").strip().lower()
    if s in ("", "unknown", "na", "n/a", "none", "null"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def ratio(a, b):
    return round(a / b, 4) if b else None


def f1_of(p, r):
    if p is None or r is None or (p + r) == 0:
        return None
    return round(2 * p * r / (p + r), 4)


def group_of(cls_name: str) -> str:
    if cls_name in CONTAINER_CLASSES:
        return "container"
    if cls_name in HEAT_CLASSES:
        return "heat"
    return "other"


def bucket_of(gt: int) -> str:
    if gt <= 0:
        return "0"
    if gt <= 3:
        return "1-3"
    if gt <= 10:
        return "4-10"
    return ">10"


# ---------------------------------------------------------------------------
# Scene-count scoring (same arithmetic as a3_eval_container_recall.py)
# ---------------------------------------------------------------------------
def score(gt_map, pred_map, images):
    tp = fp = fn = 0
    rows = []
    for name in images:
        if name not in pred_map:
            continue
        gt = int(round(gt_map[name]))
        pred = int(pred_map[name])
        t = min(pred, gt)
        f_pos = max(0, pred - gt)
        f_neg = max(0, gt - pred)
        tp += t
        fp += f_pos
        fn += f_neg
        rows.append({"image": name, "gt": gt, "pred": pred, "tp": t, "fp": f_pos, "fn": f_neg})
    prec = ratio(tp, tp + fp)
    rec = ratio(tp, tp + fn)
    pos = [r for r in rows if r["gt"] > 0]
    zero = [r for r in rows if r["gt"] == 0]
    hit = [r for r in pos if r["pred"] >= 1]
    any_tp = [r for r in pos if r["tp"] >= 1]
    zfp = [r for r in zero if r["pred"] > 0]
    return {
        "images_evaluated": len(rows),
        "gt_total": sum(r["gt"] for r in rows),
        "pred_total": sum(r["pred"] for r in rows),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": prec, "recall": rec, "f1": f1_of(prec, rec),
        "positive_images": len(pos),
        "any_hit_images": len(hit),
        "any_hit_rate": ratio(len(hit), len(pos)),
        "any_tp_images": len(any_tp),
        "zero_gt_images": len(zero),
        "zero_gt_fp_images": len(zfp),
        "zero_gt_fp_count": sum(r["fp"] for r in zero),
        "zero_gt_fp_image_names": [r["image"] for r in zfp],
        "per_image": rows,
    }


def bucket_table(gt_map, pred_map, images):
    out = []
    for key, lo, hi in BUCKETS:
        sub = [n for n in images if (lo <= int(round(gt_map[n])) <= hi if hi is not None else int(round(gt_map[n])) >= lo)]
        sc = score(gt_map, pred_map, sub)
        out.append({
            "bucket": key, "bucket_label": BUCKET_LABELS[key],
            "images": sc["images_evaluated"], "gt_total": sc["gt_total"], "pred_total": sc["pred_total"],
            "tp": sc["tp"], "fp": sc["fp"], "fn": sc["fn"],
            "precision": sc["precision"], "recall": sc["recall"], "f1": sc["f1"],
            "positive_images": sc["positive_images"], "any_hit_images": sc["any_hit_images"],
            "any_hit_rate": sc["any_hit_rate"],
            "zero_gt_images": sc["zero_gt_images"],
            "zero_gt_fp_images": sc["zero_gt_fp_images"], "zero_gt_fp_count": sc["zero_gt_fp_count"],
        })
    return out


def subset_summary(gt_map, pred_map, images):
    sc = score(gt_map, pred_map, images)
    return {k: sc[k] for k in ("images_evaluated", "gt_total", "pred_total", "tp", "fp", "fn",
                               "precision", "recall", "f1", "positive_images", "any_hit_images",
                               "zero_gt_images", "zero_gt_fp_images", "zero_gt_fp_count")}


def make_union(gt_map, lab_map, chem_map, images):
    opt, cons, raw = {}, {}, {}
    for n in images:
        gt = int(round(gt_map[n]))
        lab = int(lab_map[n])
        chem = int(chem_map[n])
        raw[n] = lab + chem
        opt[n] = int(min(gt, lab + chem))   # optimistic: assumes disjoint boxes and all chemeq hits true; FP=0 by construction
        cons[n] = int(max(lab, chem))       # conservative: assumes maximum overlap (no new distinct detections unless chemeq > lab)
    return opt, cons, raw


def fmt_p(x):
    return "—" if x is None else f"{x:.4f}"


def fmt_pct(x):
    return "—" if x is None else f"{100 * x:.1f}%"


def fmt_hit(sc):
    return f"{sc['any_hit_images']}/{sc['positive_images']} ({fmt_pct(sc['any_hit_rate'])})"


def fmt_zero(sc):
    return f"{sc['zero_gt_fp_images']}/{sc['zero_gt_images']} 图，{sc['zero_gt_fp_count']} 框"


def lane_row(label, sc):
    return (
        f"| {label} | {sc['images_evaluated']} | {sc['gt_total']} | {sc['pred_total']} | {sc['tp']} | {sc['fp']} | {sc['fn']} | "
        f"{fmt_p(sc['precision'])} | {fmt_p(sc['recall'])} | {fmt_p(sc['f1'])} | {fmt_hit(sc)} | {fmt_zero(sc)} |"
    )


def main() -> int:
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    report = {
        "schema": "a3-chemeq25-full43-probe-v1",
        "task": "task-65 chemeq25 43-image container/heat probe + lab_items union Go line",
        "generated_at": generated_at,
        "author": "chemeq25-full43",
        "scope": "A3 numeric-label real-EHS dev subset (43 images: 37 container numeric, 43 heat numeric); zero API; "
                 "scene count-level coarse eval; non-blind dev; NOT bbox mAP / object-level acceptance",
        "protection": {
            "blind_v1_touched": False, "blind_v2_touched": False, "cloud_api_called": False,
            "src_or_weights_modified": False, "threshold_tuned": False, "trained": False,
            "defaults_changed": False, "read_only_inference": True,
            "writes": ["scripts/a3_chemeq25_full43_probe.py", "reports/fusion/a3_chemeq25_full43_probe.json",
                       "reports/fusion/a3_chemeq25_full43_probe.md"],
        },
        "config": {
            "weights": "models/chemeq25_yolo11n.pt", "conf": CONF, "imgsz": IMGSZ, "device": DEVICE,
            "ultralytics_call": "model.predict(path, imgsz=640, conf=0.25, device='cpu', verbose=False, save=False)",
            "other_ultralytics_defaults_not_overridden": {"iou": 0.7, "max_det": 300, "agnostic_nms": False},
            "no_threshold_tuning": True,
        },
        "blocks": [], "notes": [],
    }

    # ---------------- Load labels (same selection rule as a3_labeled_lane_eval.py) ----------------
    with LABELS.open(encoding="utf-8-sig", newline="") as f:
        label_rows = list(csv.DictReader(f))
    selected = []
    for r in label_rows:
        c = numeric(r.get("container_count_gt"))
        h = numeric(r.get("heat_source_count_gt"))
        if c is None and h is None:
            continue
        p = ROOT / r["image_path"]
        if not p.is_file():
            report["blocks"].append({"stage": "labels", "image": r.get("image_id"), "reason": "image_missing", "path": r["image_path"]})
            continue
        selected.append({
            "name": p.name, "image_id": r.get("image_id"), "relative_path": r["image_path"],
            "abs_path": str(p), "contact_index": r.get("contact_index"),
            "container_gt": None if c is None else int(round(c)),
            "heat_gt": None if h is None else int(round(h)),
            "annotation_status": r.get("annotation_status"),
            "approx": r.get("annotation_status") == "approx_user_wechat",
        })
    names = [it["name"] for it in selected]
    assert len(names) == len(set(names)), "duplicate image names in selection"
    report["selection"] = {
        "labels_csv": "reports/fusion/a3_labeling_filled.csv", "rule": "container_count_gt numeric OR heat_source_count_gt numeric, image exists (same as a3_labeled_lane_eval.py)",
        "label_rows_total": len(label_rows), "selected_images": len(selected),
        "container_numeric_images": sum(1 for it in selected if it["container_gt"] is not None),
        "container_gt_total": sum(it["container_gt"] for it in selected if it["container_gt"] is not None),
        "container_approx_images": sum(1 for it in selected if it["container_gt"] is not None and it["approx"]),
        "heat_numeric_images": sum(1 for it in selected if it["heat_gt"] is not None),
        "heat_gt_total": sum(it["heat_gt"] for it in selected if it["heat_gt"] is not None),
        "heat_approx_images": sum(1 for it in selected if it["heat_gt"] is not None and it["approx"]),
        "excluded_rows": [{"contact_index": r.get("contact_index"), "image_id": r.get("image_id"),
                           "container_raw": r.get("container_count_gt"), "heat_raw": r.get("heat_source_count_gt"),
                           "annotation_status": r.get("annotation_status")}
                          for r in label_rows if r.get("contact_index") not in {it["contact_index"] for it in selected}],
        "images": [{"name": it["name"], "contact_index": it["contact_index"], "container_gt": it["container_gt"],
                    "heat_gt": it["heat_gt"], "approx": it["approx"], "annotation_status": it["annotation_status"]}
                   for it in selected],
    }
    print("selected", len(selected), "container_gt", report["selection"]["container_gt_total"],
          "heat_gt", report["selection"]["heat_gt_total"], flush=True)
    if len(selected) != 43 or report["selection"]["container_gt_total"] != 241 or report["selection"]["heat_gt_total"] != 10:
        report["blocks"].append({"stage": "selection", "reason": "unexpected_denominators",
                                 "n": len(selected), "container_gt": report["selection"]["container_gt_total"],
                                 "heat_gt": report["selection"]["heat_gt_total"]})

    # ---------------- Load existing lab_items lane predictions (43 images) ----------------
    lab_lanes = json.loads(LAB_LANES.read_text(encoding="utf-8"))
    lab_imgs = (lab_lanes.get("lanes") or {}).get("lab_items_yolo", {}).get("images") or []
    lab_by_name = {Path(str(im.get("name"))).name: im for im in lab_imgs}
    missing_lab = [n for n in names if n not in lab_by_name]
    if missing_lab:
        report["blocks"].append({"stage": "lab_join", "reason": "lab_lane_missing_images", "images": missing_lab})
    lab_consistent = True
    lab_container_pred, lab_heat_pred = {}, {}
    lab_other_pred = {}
    for n in names:
        im = lab_by_name.get(n)
        if im is None:
            lab_container_pred[n] = 0
            lab_heat_pred[n] = 0
            lab_other_pred[n] = 0
            continue
        groups = im.get("groups") or {}
        dets = im.get("dets") or []
        from_dets = {"container": 0, "heat": 0, "other": 0}
        for d in dets:
            g = d.get("group")
            if g in from_dets:
                from_dets[g] += 1
        by_groups = {g: int(groups.get(g, 0) or 0) for g in from_dets}
        if by_groups != from_dets:
            lab_consistent = False
            report["blocks"].append({"stage": "lab_join", "reason": "lab_groups_vs_dets_mismatch", "image": n,
                                     "groups": by_groups, "dets": from_dets})
        lab_container_pred[n] = by_groups["container"]
        lab_heat_pred[n] = by_groups["heat"]
        lab_other_pred[n] = by_groups["other"]
    report["lab_items_source"] = {
        "file": "reports/fusion/a3_labeled_lanes_43.json", "lane": "lab_items_yolo",
        "lane_weights_note": lab_lanes.get("lanes", {}).get("lab_items_yolo", {}).get("weights"),
        "lane_task_label": lab_lanes.get("task"),
        "images_in_lane": len(lab_imgs), "joined": len(names) - len(missing_lab),
        "groups_vs_dets_consistent": lab_consistent,
        "has_bbox_coordinates": False,
        "note": "lab lane dets only carry {cls, conf, group}; no bbox -> cannot deduplicate against chemeq25 boxes.",
        "lab_container_pred_by_image": lab_container_pred,
        "lab_heat_pred_by_image": lab_heat_pred,
        "lab_other_pred_by_image": lab_other_pred,
    }

    # ---------------- Load model, verify names, run inference ----------------
    try:
        import torch
        import ultralytics
        from ultralytics import YOLO
    except Exception as exc:  # pragma: no cover
        report["blocks"].append({"stage": "import", "error": repr(exc)})
        OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("IMPORT_ERROR", repr(exc))
        return 2
    report["env"] = {"python": sys.version.split()[0], "torch": torch.__version__, "ultralytics": ultralytics.__version__}
    report["model"] = {
        "weights": "models/chemeq25_yolo11n.pt",
        "size_bytes": WEIGHTS.stat().st_size,
        "sha256": hashlib.sha256(WEIGHTS.read_bytes()).hexdigest(),
        "avail_gb_start": avail_gb(),
    }
    if avail_gb() < MIN_AVAIL_GB:
        report["blocks"].append({"stage": "preload", "reason": "low_memory", "avail_gb": avail_gb(), "min": MIN_AVAIL_GB})
        OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("LOW_MEMORY_PRELOAD")
        return 3

    t0 = time.perf_counter()
    try:
        model = YOLO(str(WEIGHTS))
    except Exception as exc:
        report["blocks"].append({"stage": "load", "error": repr(exc)})
        OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("LOAD_ERROR", repr(exc))
        return 4
    load_s = round(time.perf_counter() - t0, 2)
    names_actual = {int(k): str(v) for k, v in (model.names or {}).items()}
    names_match = names_actual == EXPECTED_NAMES
    report["model"].update({
        "load_s": load_s, "load_rss_mb": rss_mb(), "task": getattr(model, "task", None),
        "nc": len(names_actual), "names": {str(k): v for k, v in sorted(names_actual.items())},
        "names_match_expected": names_match,
    })
    if not names_match:
        report["blocks"].append({"stage": "names", "reason": "model_names_differ_from_mapping_expected",
                                 "actual": {str(k): v for k, v in sorted(names_actual.items())}})
        OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("NAMES_MISMATCH", names_actual)
        return 5
    if load_s > LOAD_BUDGET_S:
        report["blocks"].append({"stage": "load", "load_s": load_s, "reason": "load_over_budget"})

    report["mapping"] = {
        "source": "model.names loaded from models/chemeq25_yolo11n.pt (actual, verified at run time)",
        "container_classes": CONTAINER_CLASSES,
        "heat_classes": HEAT_CLASSES,
        "excluded_classes": EXCLUDED_CLASSES,
        "notes": [
            "No literal 'Spirit_Lamp' class exists in this model; the only heating class is 'alcohol_lamp' (id 18).",
            "Container group includes pipette & volumetric_pipette and funnels (funnel/buchner_funnel) per task-65 pre-registration; "
            "post-hoc sensitivity excluding them is reported separately and is not used for Go/No-Go.",
            "Excluded: balances (mechanical_balance, precision_balance), stands/holders (burette_stand, test_tube_holder), "
            "measuring instrument calorimeter, tool class glass_rod, mortar_pestle. The model has no laptop class.",
        ],
    }

    # Inference (default conf/imgsz/CPU)
    t_all = time.perf_counter()
    per_image_dets = {}
    infer_rows = []
    for it in selected:
        n = it["name"]
        if avail_gb() < MIN_AVAIL_GB:
            report["blocks"].append({"stage": "image", "image": n, "reason": "low_memory_stop", "avail_gb": avail_gb()})
            break
        t1 = time.perf_counter()
        try:
            results = model.predict(it["abs_path"], imgsz=IMGSZ, conf=CONF, device=DEVICE, verbose=False, save=False)
            r = results[0]
            names_r = {int(k): str(v) for k, v in (r.names or names_actual).items()}
            boxes = getattr(r, "boxes", None)
            dets = []
            if boxes is not None:
                xyxy = boxes.xyxy
                for i in range(len(boxes)):
                    cid = int(boxes.cls[i].item())
                    cname = names_r.get(cid, str(cid))
                    conf = float(boxes.conf[i].item())
                    box = [round(float(v), 2) for v in xyxy[i].tolist()]
                    dets.append({
                        "cls_id": cid, "cls": cname, "conf": round(conf, 4),
                        "bbox_xyxy": box, "group": group_of(cname),
                        "is_container": cname in CONTAINER_CLASSES, "is_heat": cname in HEAT_CLASSES,
                    })
            dt = time.perf_counter() - t1
            if dt > INFER_BUDGET_S:
                report["blocks"].append({"stage": "image", "image": n, "reason": "over_per_image_budget", "time_s": round(dt, 2)})
            per_image_dets[n] = dets
            n_c = sum(1 for d in dets if d["is_container"])
            n_h = sum(1 for d in dets if d["is_heat"])
            infer_rows.append({
                "name": n, "contact_index": it["contact_index"],
                "container_gt": it["container_gt"], "heat_gt": it["heat_gt"], "approx": it["approx"],
                "n_all": len(dets), "n_container": n_c, "n_heat": n_h, "n_other": len(dets) - n_c - n_h,
                "time_s": round(dt, 2), "orig_shape": [int(x) for x in getattr(r, "orig_shape", [])],
                "dets": dets,
            })
        except Exception as exc:
            report["blocks"].append({"stage": "image", "image": n, "reason": "inference_error", "error": repr(exc)})
            infer_rows.append({"name": n, "contact_index": it["contact_index"], "error": repr(exc)})
    report["model"].update({
        "inference_total_s": round(time.perf_counter() - t_all, 2),
        "images_inferred": len(per_image_dets), "images_requested": len(selected),
        "avail_gb_end": avail_gb(), "rss_mb_end": rss_mb(),
    })
    try:
        del model
    except Exception:
        pass
    gc.collect()
    report["per_image_inference"] = infer_rows
    print("inferred", len(per_image_dets), "of", len(selected), "total_s", report["model"]["inference_total_s"], flush=True)

    images_c = [it["name"] for it in selected if it["container_gt"] is not None]
    images_h = [it["name"] for it in selected if it["heat_gt"] is not None]
    gt_c = {it["name"]: it["container_gt"] for it in selected if it["container_gt"] is not None}
    gt_h = {it["name"]: it["heat_gt"] for it in selected if it["heat_gt"] is not None}

    missing_chem = [n for n in names if n not in per_image_dets]
    if missing_chem:
        report["blocks"].append({"stage": "eval", "reason": "chemeq_missing_on_images", "images": missing_chem})
    chem_c = {n: sum(1 for d in per_image_dets.get(n, []) if d["is_container"]) for n in names}
    chem_h = {n: sum(1 for d in per_image_dets.get(n, []) if d["is_heat"]) for n in names}

    # ---------------- Union bounds & metrics ----------------
    opt_c, cons_c, raw_c = make_union(gt_c, lab_container_pred, chem_c, images_c)
    opt_h, cons_h, raw_h = make_union(gt_h, lab_heat_pred, chem_h, images_h)

    metrics = {
        "chemeq25_container": score(gt_c, chem_c, images_c),
        "lab_items_container_recomputed": score(gt_c, lab_container_pred, images_c),
        "union_container_optimistic": score(gt_c, opt_c, images_c),
        "union_container_conservative": score(gt_c, cons_c, images_c),
        "union_container_raw_sum_diagnostic": score(gt_c, raw_c, images_c),
        "chemeq25_heat": score(gt_h, chem_h, images_h),
        "lab_items_heat_recomputed": score(gt_h, lab_heat_pred, images_h),
        "union_heat_optimistic": score(gt_h, opt_h, images_h),
        "union_heat_conservative": score(gt_h, cons_h, images_h),
        "union_heat_raw_sum_diagnostic": score(gt_h, raw_h, images_h),
    }
    report["metrics"] = metrics

    # Cross-check recomputed lab lane against saved eval artifact
    baseline_check = {"file": "reports/fusion/a3_labeled_scene_eval_45.json", "available": False, "matches": None}
    if LAB_EVAL.is_file():
        base_eval = json.loads(LAB_EVAL.read_text(encoding="utf-8"))
        bm = base_eval.get("metrics") or {}
        baseline_check["available"] = True
        cmp_pairs = [("lab_items_yolo_container", "lab_items_container_recomputed"),
                     ("lab_items_yolo_heat", "lab_items_heat_recomputed")]
        baseline_check["details"] = []
        all_ok = True
        for saved_key, my_key in cmp_pairs:
            saved = bm.get(saved_key) or {}
            mine = metrics[my_key]
            fields = ("images_evaluated", "tp", "fp", "fn", "precision", "recall", "f1")
            cmp = {}
            for f in fields:
                sv, mv = saved.get(f), mine.get(f)
                # Saved eval script nominally wrote 0.0 for undefined precision/f1 when no predictions were made.
                # Recomputed report uses null for undefined (None when TP+FP=0). Treat those as the same undefined value.
                undefined_norm = f in ("precision", "f1") and mv is None and sv in (0.0, None)
                cmp[f] = {"saved": sv, "recomputed": mv, "equal": (sv == mv) or undefined_norm,
                          **({"note": "both undefined (saved writes 0.0 nominally; recomputed uses null)"} if undefined_norm else {})}
            ok = all(v["equal"] for v in cmp.values())
            all_ok = all_ok and ok
            baseline_check["details"].append({"saved_lane": saved_key, "recomputed_lane": my_key, "equal": ok, "compare": cmp})
        baseline_check["matches"] = all_ok
        if not all_ok:
            report["blocks"].append({"stage": "baseline_check", "reason": "recomputed_lab_metrics_differ_from_saved_eval"})
    report["lab_baseline_crosscheck"] = baseline_check

    # Bucket tables by container GT (0 / 1-3 / 4-10 / >10)
    report["buckets_container"] = {
        "bucket_definition": "by container_count_gt: 0; 1-3; 4-10; >10 (same as a3_full45_error_analysis.md)",
        "chemeq25_container": bucket_table(gt_c, chem_c, images_c),
        "lab_items_container_recomputed": bucket_table(gt_c, lab_container_pred, images_c),
        "union_container_conservative": bucket_table(gt_c, cons_c, images_c),
        "union_container_optimistic": bucket_table(gt_c, opt_c, images_c),
    }

    # ---------------- Union per-image detail (no fake dedupe) ----------------
    approx_names = {it["name"] for it in selected if it["approx"]}
    union_rows = []
    for it in selected:
        n = it["name"]
        row = {"name": n, "contact_index": it["contact_index"], "approx": it["approx"]}
        if it["container_gt"] is not None:
            gt = it["container_gt"]
            lab = lab_container_pred[n]
            chem = chem_c[n]
            lab_tp = min(gt, lab)
            row.update({
                "container_gt": gt, "lab_container_pred": lab, "chemeq_container_pred": chem,
                "raw_sum": raw_c[n], "optimistic_pred": opt_c[n], "conservative_pred": cons_c[n],
                "lab_tp": lab_tp, "optimistic_tp": min(gt, opt_c[n]), "conservative_tp": min(gt, cons_c[n]),
                "optimistic_fp": max(0, opt_c[n] - gt), "conservative_fp": max(0, cons_c[n] - gt),
                "optimistic_fn": max(0, gt - opt_c[n]), "conservative_fn": max(0, gt - cons_c[n]),
                "chemeq_new_anyhit": bool(gt > 0 and lab == 0 and chem > 0),
                "optimistic_tp_gain_vs_lab": bool(min(gt, opt_c[n]) > lab_tp),
                "conservative_tp_gain_vs_lab": bool(min(gt, cons_c[n]) > lab_tp),
            })
        if it["heat_gt"] is not None:
            row.update({
                "heat_gt": it["heat_gt"], "lab_heat_pred": lab_heat_pred[n], "chemeq_heat_pred": chem_h[n],
                "union_heat_optimistic_pred": opt_h[n], "union_heat_conservative_pred": cons_h[n],
            })
        row["chemeq_container_dets"] = [f"{d['cls']}:{d['conf']}" for d in per_image_dets.get(n, []) if d["is_container"]]
        row["chemeq_heat_dets"] = [f"{d['cls']}:{d['conf']}" for d in per_image_dets.get(n, []) if d["is_heat"]]
        row["chemeq_other_dets"] = [f"{d['cls']}:{d['conf']}" for d in per_image_dets.get(n, []) if d["group"] == "other"]
        union_rows.append(row)
    report["union_per_image"] = union_rows

    # ---------------- Raw class histogram (all 25 classes, all 43 images) ----------------
    class_hist = []
    for cid in range(len(EXPECTED_NAMES)):
        cname = EXPECTED_NAMES[cid]
        hits = [(it["name"], d["conf"]) for it in selected for d in per_image_dets.get(it["name"], []) if d["cls_id"] == cid]
        confs = [c for _, c in hits]
        class_hist.append({
            "cls_id": cid, "cls": cname,
            "group": "container" if cname in CONTAINER_CLASSES else ("heat" if cname in HEAT_CLASSES else "other"),
            "included": cname in CONTAINER_CLASSES or cname in HEAT_CLASSES,
            "n_dets": len(hits), "n_images": len({n for n, _ in hits}),
            "mean_conf": round(sum(confs) / len(confs), 4) if confs else None,
            "max_conf": round(max(confs), 4) if confs else None,
        })
    report["raw_class_histogram"] = class_hist

    # ---------------- Error analysis aggregates ----------------
    pos_c = [n for n in images_c if gt_c[n] > 0]
    new_anyhit = [n for n in pos_c if lab_container_pred[n] == 0 and chem_c[n] > 0]
    new_tp_opt = [n for n in pos_c if min(gt_c[n], opt_c[n]) > min(gt_c[n], lab_container_pred[n])]
    new_tp_cons = [n for n in pos_c if min(gt_c[n], cons_c[n]) > min(gt_c[n], lab_container_pred[n])]
    zero_c = [n for n in images_c if gt_c[n] == 0]
    new_zero_fp = [n for n in zero_c if lab_container_pred[n] == 0 and chem_c[n] > 0]
    chem_zero_fp = [n for n in zero_c if chem_c[n] > 0]
    union_cons_zero_fp = [n for n in zero_c if cons_c[n] > 0]
    gtpos_chempred = [n for n in pos_c if chem_c[n] > 0]
    gtpos_labpred = [n for n in pos_c if lab_container_pred[n] > 0]
    misses_chem = sorted([{"image": n, "contact_index": next(it["contact_index"] for it in selected if it["name"] == n),
                           "gt": gt_c[n], "chemeq_pred": chem_c[n], "chemeq_fn": max(0, gt_c[n] - chem_c[n])}
                          for n in images_c if gt_c[n] - chem_c[n] > 0], key=lambda x: -x["chemeq_fn"])
    missed_gtpos_by_chem = [n for n in pos_c if chem_c[n] == 0]
    heat_pos = [n for n in images_h if gt_h[n] > 0]
    heat_hits = [n for n in heat_pos if chem_h[n] > 0]
    heat_zero = [n for n in images_h if gt_h[n] == 0]
    heat_zero_fp = [n for n in heat_zero if chem_h[n] > 0]

    report["error_analysis"] = {
        "chemeq_raw_dets_total": sum(r.get("n_all", 0) for r in infer_rows),
        "chemeq_images_with_any_det": sum(1 for r in infer_rows if r.get("n_all", 0) > 0),
        "chemeq_container_dets_total": sum(chem_c.values()),
        "chemeq_container_images_with_det": [n for n in names if chem_c[n] > 0],
        "chemeq_heat_dets_total": sum(chem_h.values()),
        "chemeq_other_dets_total": sum(r.get("n_other", 0) for r in infer_rows),
        "chemeq_other_classes_fired": sorted({d["cls"] for r in infer_rows for d in r.get("dets", []) if d["group"] == "other"}),
        "chemeq_zero_gt_fp_images": chem_zero_fp,
        "chemeq_zero_gt_fp_count": sum(max(0, chem_c[n] - gt_c[n]) for n in zero_c),
        "new_zero_gt_fp_images_vs_lab": new_zero_fp,
        "union_conservative_zero_gt_fp_images": union_cons_zero_fp,
        "gtpos_images_with_any_chemeq_container_pred": gtpos_chempred,
        "gtpos_images_with_any_lab_container_pred": gtpos_labpred,
        "gtpos_images_chemeq_missed_all": missed_gtpos_by_chem,
        "new_positive_images_anyhit_lab0_chem_gt0": new_anyhit,
        "new_positive_images_tp_gain_optimistic": new_tp_opt,
        "new_positive_images_tp_gain_conservative": new_tp_cons,
        "top_chemeq_fn_images": misses_chem[:12],
        "heat_positive_images": heat_pos,
        "heat_images_hit_by_chemeq": heat_hits,
        "heat_zero_gt_images_with_chemeq_heat_pred": heat_zero_fp,
    }

    # ---------------- Post-hoc sensitivity (diagnostic only, NOT used for Go) ----------------
    sens = {"mapping_variants": {}, "exact_only_excluding_approx": {}}
    for label, cset in [("primary_pre_registered", CONTAINER_CLASSES),
                        ("exclude_pipettes", CONTAINER_NO_PIPETTES),
                        ("exclude_funnels_and_pipettes", CONTAINER_NO_FUNNELS_PIPETTES)]:
        pred = {n: sum(1 for d in per_image_dets.get(n, []) if d["cls"] in cset) for n in names}
        o, c, _raw = make_union(gt_c, lab_container_pred, pred, images_c)
        sens["mapping_variants"][label] = {
            "container_classes": cset,
            "chemeq_container": subset_summary(gt_c, pred, images_c),
            "union_container_optimistic": subset_summary(gt_c, o, images_c),
            "union_container_conservative": subset_summary(gt_c, c, images_c),
        }
    for label, hset in [("primary_alcohol_lamp_only", HEAT_CLASSES),
                        ("alcohol_lamp_plus_calorimeter", HEAT_PLUS_CALORIMETER)]:
        pred = {n: sum(1 for d in per_image_dets.get(n, []) if d["cls"] in hset) for n in names}
        sens["mapping_variants"][label] = {"heat_classes": hset, "chemeq_heat": subset_summary(gt_h, pred, images_h)}
    # Extreme upper-bound diagnostic: count ALL chemeq boxes (even balances/stands/holders) as containers.
    # Not a legitimate mapping; only shows that category-mapping leniency cannot lift the Go line.
    all_pred = {n: len(per_image_dets.get(n, [])) for n in names}
    o_all, c_all, _raw_all = make_union(gt_c, lab_container_pred, all_pred, images_c)
    sens["mapping_variants"]["extreme_all_25_classes_as_container_diagnostic"] = {
        "container_classes": ALL_CLASSES,
        "note": "NOT a legitimate mapping (includes balances/stands/holders/tools); extreme bound only",
        "chemeq_container": subset_summary(gt_c, all_pred, images_c),
        "union_container_optimistic": subset_summary(gt_c, o_all, images_c),
        "union_container_conservative": subset_summary(gt_c, c_all, images_c),
    }

    exact_c = [n for n in images_c if n not in approx_names]
    approx_c = [n for n in images_c if n in approx_names]
    for label, pred in [("chemeq25_container", chem_c),
                        ("lab_items_container_recomputed", lab_container_pred),
                        ("union_container_optimistic", opt_c),
                        ("union_container_conservative", cons_c)]:
        sens["exact_only_excluding_approx"][label] = subset_summary(gt_c, pred, exact_c)
    sens["exact_only_excluding_approx"].update({
        "n_images_exact": len(exact_c), "gt_total_exact": sum(gt_c[n] for n in exact_c),
        "n_images_approx": len(approx_c), "gt_total_approx": sum(gt_c[n] for n in approx_c),
        "approx_image_names": approx_c,
    })
    report["sensitivity_posthoc"] = sens

    # ---------------- Pre-registered Go line ----------------
    cons_sc = metrics["union_container_conservative"]
    opt_sc = metrics["union_container_optimistic"]
    chem_sc = metrics["chemeq25_container"]

    def ge(x, t):
        return x is not None and x >= t

    checks = {
        "union_container_recall_conservative_ge_0.15": ge(cons_sc["recall"], 0.15),
        "union_container_recall_optimistic_ge_0.15": ge(opt_sc["recall"], 0.15),
        "new_positive_images_anyhit_ge_3": len(new_anyhit) >= 3,
        "new_positive_images_tp_gain_conservative_ge_3": len(new_tp_cons) >= 3,
        "new_positive_images_tp_gain_optimistic_ge_3": len(new_tp_opt) >= 3,
        "chemeq_zero_gt_fp_images_le_1": chem_sc["zero_gt_fp_images"] <= 1,
        "chemeq_zero_gt_fp_count_le_1": chem_sc["zero_gt_fp_count"] <= 1,
        "new_zero_gt_fp_images_le_1": len(new_zero_fp) <= 1,
        "union_conservative_zero_gt_fp_images_le_1": cons_sc["zero_gt_fp_images"] <= 1,
        "union_conservative_zero_gt_fp_count_le_1": cons_sc["zero_gt_fp_count"] <= 1,
    }
    primary_checks = ["union_container_recall_conservative_ge_0.15", "new_positive_images_anyhit_ge_3",
                      "chemeq_zero_gt_fp_images_le_1", "chemeq_zero_gt_fp_count_le_1"]
    union_total_fp_checks = ["union_container_recall_conservative_ge_0.15", "new_positive_images_anyhit_ge_3",
                             "union_conservative_zero_gt_fp_images_le_1", "union_conservative_zero_gt_fp_count_le_1"]

    def decide(chk, keys):
        if all(chk[k] for k in keys):
            return "GO"
        # Bound-sensitive: conservative recall misses but optimistic upper bound + everything else passes
        alt_keys = ["union_container_recall_optimistic_ge_0.15" if k == "union_container_recall_conservative_ge_0.15" else k
                    for k in keys]
        if all(chk[k] for k in alt_keys) and chk["union_container_recall_optimistic_ge_0.15"]:
            return "NO-GO (bound-sensitive: only optimistic upper bound clears R; conservative bound does not; no dedupe, cannot confirm)"
        return "NO-GO"

    decision = decide(checks, primary_checks)
    decision_union_total = decide(checks, union_total_fp_checks)
    decision_abstain = "NO-GO" if decision.startswith("NO-GO") else "GO"
    route = ("按预注册关闭 chemeq25 作为 A3 容器/热源直推 lane 并转真实 EHS 域微调/对象级标注；不作为默认、不进入验收。"
             if decision_abstain == "NO-GO" else
             "达到预注册 Go 线，可进入下一阶段小规模独立验证（仍非验收；需去重/对象级标注确认）。")
    report["go_line"] = {
        "pre_registered": True,
        "rule_text": "联合容器 R≥15% 且新增≥3 张正例图，零GT FP≤1；否则关闭/转域微调。",
        "operationalization": {
            "union_recall": "micro R = TP/(TP+FN) with TP=min(pred,gt) on 37 container-numeric images (GT=241). Primary decision uses CONSERVATIVE union p_cons=max(lab_pred, chemeq_pred); optimistic p_opt=min(gt, lab_pred+chemeq_pred) is also reported. If only optimistic clears 15% while conservative does not, decision is NO-GO (bound-sensitive, unconfirmed).",
            "new_positive_images": "GT container-positive images where lab_items had 0 container predictions and chemeq25 has ≥1 container prediction (image-level any-hit newly added by chemeq). Also reported: images where pessimistic/optimistic union TP exceeds lab TP (count gains).",
            "zero_gt_fp": "Primary admission check applies to the new chemeq25 lane on the 11 zero-container-GT images: (a) number of zero-GT images with any chemeq25 container prediction ≤1 AND (b) total chemeq25 FP boxes on zero-GT images ≤1. Also reported separately: new zero-GT FP images vs lab, and union-conservative zero-GT FP images/boxes (which already include lab's 2 baseline zero-GT FPs #20/#38). Alternative decision if zero-GT FP≤1 is required of the union total is reported as decision_if_union_total_zero_gt_fp_required.",
        },
        "checks": checks,
        "primary_checks": primary_checks,
        "primary_checks_pass": all(checks[k] for k in primary_checks),
        "union_total_zero_gt_fp_checks": union_total_fp_checks,
        "union_total_zero_gt_fp_checks_pass": all(checks[k] for k in union_total_fp_checks),
        "decision": decision,
        "decision_if_union_total_zero_gt_fp_required": decision_union_total,
        "route": route,
    }

    # ---------------- Notes / limits ----------------
    report["limits"] = [
        "仅场景计数粗评：逐图 TP=min(pred,gt)、FP=max(pred-gt,0)、FN=max(gt-pred,0)，再 micro 求和。没有对象级 GT 框，未算 bbox IoU/mAP/AP，不评估定位或重复框质量；计数可“算术相等”而不是同一对象。不是验收。",
        "非盲 A3 dev 子集：用户微信单标数值（single_user_wechat / approx_user_wechat），7 行容器为≈近似估计（#17,#23,#26,#33,#34,#35,#39）；无双标/仲裁；blind_v1/blind_v2 未读未碰。不是泛化估计、不是盲测验收。",
        "联合严禁假去重：lab_items lane JSON 只有 {cls,conf,group}、没有 bbox 坐标；chemeq25 有 bbox 但没有对象级 GT 或跨 lane 框匹配。乐观 p_opt=min(gt, lab+chemeq) 假设零重叠且 chemeq 命中全为真（FP=0 是构造结果）；保守 p_cons=max(lab, chemeq) 假设最大重叠。真实 distinct 数未知，仅在这两个启发式界之间；原始和只作诊断。",
        "热源：仅 8 张正例图上的 10 个 GT（35 张零热源图），单一加热类 alcohol_lamp；active_heat_visible 未评测；无温度/是否在加热状态推断；零GT零误报对特异性证据很弱。",
        "选集：容器 unknown 行 #02/#04/#05/#06/#07/#12/#13 不进容器指标（其中 6 行仍进热源评估）；#04/#15 无数值标签整行排除。容器 GT=241 覆盖 37 图；热源 GT=10 覆盖 43 图。",
        "标签只是 dev 标；chemeq25 为 25 类合成域 ChemEq25 检测器；上表类别映射精确且运行时校验，但未审计其训练数据语义/合成到真实域差距。post-hoc 敏感性仅诊断，不用于 Go 判据、非调参。",
        "零 API、只读本地推理；未调阈值、未训练、未改默认、未碰 blind、未 git commit/push。",
    ]

    # ---------------- Write JSON ----------------
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---------------- Write MD ----------------
    md = []
    md.append("# A3 43 图 chemeq25 本地复评 + lab_items 联合 Go/No-Go（task-65，零 API 只读）")
    md.append("")
    md.append(f"- 生成时间（UTC）：{generated_at}；作者：chemeq25-full43；任务：task-65。")
    md.append("- 范围：`reports/fusion/a3_labeling_filled.csv` 中容器/热源至少一项为数值的 **43 张** real_ehs_curated 图（与 `scripts/a3_labeled_lane_eval.py` 同选集）；容器数值 **37 图**（GT=**241**，其中 7 图≈近似估计）、热源数值 **43 图**（GT=**10**）。")
    md.append(f"- 权重：`models/chemeq25_yolo11n.pt`（{report['model']['size_bytes']/1e6:.2f} MB, sha256 `{report['model']['sha256'][:16]}…`，{report['model']['nc']} 类，names 与映射运行时校验一致）。配置：`conf=0.25`、`imgsz=640`、`device=cpu`，Ultralytics {report['env']['ultralytics']} / torch {report['env']['torch']}，其余默认（iou=0.7, max_det=300）；**未调阈值、未训练、零 API、未触碰 blind_v1/v2、不改默认**。")
    md.append("- 产物：`reports/fusion/a3_chemeq25_full43_probe.json`（完整逐图 dets/bbox/conf/类/指标/口径）、`scripts/a3_chemeq25_full43_probe.py`、本文件。")
    md.append("")
    md.append("## 0. 结论摘要（先看）")
    md.append("")
    md.append(f"- **Go/No-Go（预注册判据）：{decision}**（若零GT FP按联合总计解释：{decision_union_total}；若按“相对 lab 新增零GT误报”解释则新增 0 张通过，但 R 两种界均 <15% 仍不达标 → 同为 NO-GO）。{route}")
    md.append(f"- **chemeq25 单 lane 容器**：37 图 TP={chem_sc['tp']} / FP={chem_sc['fp']} / FN={chem_sc['fn']} → P={fmt_p(chem_sc['precision'])}、R={fmt_pct(chem_sc['recall'])}、F1={fmt_p(chem_sc['f1'])}；any-hit {fmt_hit(chem_sc)}；零容器 GT {fmt_zero(chem_sc)}。")
    md.append(f"- **联合容器（乐观上界 {fmt_pct(opt_sc['recall'])} / 保守下界 {fmt_pct(cons_sc['recall'])}）**：乐观 TP={opt_sc['tp']}/FP={opt_sc['fp']}/FN={opt_sc['fn']}；保守 TP={cons_sc['tp']}/FP={cons_sc['fp']}/FN={cons_sc['fn']}；原始未去重和 TP={metrics['union_container_raw_sum_diagnostic']['tp']}/FP={metrics['union_container_raw_sum_diagnostic']['fp']}/FN={metrics['union_container_raw_sum_diagnostic']['fn']}（仅诊断）。")
    md.append(f"- **chemeq25 新增正例图**：lab 无预测而 chemeq 有容器预测的 GT 正例图 = **{len(new_anyhit)}** 张（{', '.join(new_anyhit) if new_anyhit else '无'}）；乐观/保守 TP 增益图 = {len(new_tp_opt)} / {len(new_tp_cons)} 张。")
    hs = metrics["chemeq25_heat"]
    md.append(f"- **chemeq25 热源**：TP={hs['tp']} / FP={hs['fp']} / FN={hs['fn']} → P={fmt_p(metrics['chemeq25_heat']['precision'])}、R={fmt_pct(hs['recall'])}、F1={fmt_p(hs['f1'])}；any-hit {fmt_hit(hs)}；命中图 {', '.join(heat_hits) if heat_hits else '无'}；零热源 GT {fmt_zero(hs)}。")
    md.append("- **口径与限制**：场景计数粗评（TP=min(pred,gt)），非 bbox IoU/mAP；非盲 dev；lab lane 无 bbox、无法去重，只报乐观/保守两个界，不做假去重。**不是验收**。")
    md.append("")
    md.append("## 1. 类别映射（model.names 实测 25 类）")
    md.append("")
    md.append("模型实际 names 与任务预注册名称有差异：**没有字面 `Spirit_Lamp`，唯一的加热类是 `alcohol_lamp`（id 18）**；也没有 `Nessler_Reagent_Bottle`→实际 `nessler_reagent_bottle`、`Round_Bottom_Flask_*`→`round_bottom_flask` / `_2_neck` / `_3_neck`、`Volumetric_Pipet?`→实际 `volumetric_pipette`。映射按实际 names 固定如下（运行时若不符会拒绝并中止）：")
    md.append("")
    md.append("| cls_id | 实测类名 | 分组 | 是否计入 | 说明 |")
    md.append("|---:|---|---|---|---|")
    for cid in range(len(EXPECTED_NAMES)):
        cn = EXPECTED_NAMES[cid]
        if cn in CONTAINER_CLASSES:
            grp, inc, why = "容器", "是", "瓶子/烧杯/烧瓶/量筒/试管/漏斗/洗瓶/称量瓶/移液管；按 task-65 预注册含 funnel 与 pipette"
        elif cn in HEAT_CLASSES:
            grp, inc, why = "热源", "是", "模型中唯一加热器材（酒精灯）"
        else:
            grp, inc, why = "其他", "否", EXCLUDED_CLASSES[cn]
        md.append(f"| {cid} | `{cn}` | {grp} | {inc} | {why} |")
    md.append("")
    md.append(f"- 容器组 {len(CONTAINER_CLASSES)} 类：{', '.join('`'+c+'`' for c in CONTAINER_CLASSES)}。")
    md.append(f"- 热源组 {len(HEAT_CLASSES)} 类：`alcohol_lamp`。排除组 {len(EXCLUDED_CLASSES)} 类：{', '.join('`'+c+'`' for c in EXCLUDED_CLASSES)}。")
    md.append("- 模型没有 laptop/电脑类；`calorimeter` 是量热/测量仪器，不计容器也不计热源（另见敏感性）。")
    md.append("")
    md.append("## 2. 总体场景计数（容器 37 图 GT=241；热源 43 图 GT=10）")
    md.append("")
    md.append("| lane / 口径 | 图数 | GT和 | 预测和 | TP | FP | FN | P | R | F1 | any-hit（正例图） | 零GT图（含预测） |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    md.append(lane_row("chemeq25 容器（单 lane）", chem_sc))
    md.append(lane_row("lab_items 容器（重算，对照）", metrics["lab_items_container_recomputed"]))
    md.append(lane_row("联合容器·乐观 `min(gt, lab+chemeq)`", opt_sc))
    md.append(lane_row("联合容器·保守 `max(lab, chemeq)`", cons_sc))
    md.append(lane_row("联合容器·原始和 `lab+chemeq`（未去重，仅诊断）", metrics["union_container_raw_sum_diagnostic"]))
    md.append(lane_row("chemeq25 热源（单 lane）", hs))
    md.append(lane_row("lab_items 热源（重算，对照）", metrics["lab_items_heat_recomputed"]))
    md.append(lane_row("联合热源·乐观", metrics["union_heat_optimistic"]))
    md.append(lane_row("联合热源·保守", metrics["union_heat_conservative"]))
    md.append("")
    if baseline_check.get("available"):
        md.append(f"- 对照校验：重算 lab_items 容器/热源指标与既有 `reports/fusion/a3_labeled_scene_eval_45.json` **{'完全一致' if baseline_check.get('matches') else '不一致'}**（容器 TP12/FP2/FN229、热源 TP0/FP0/FN10；热源无预测时旧 artifact 把 P/F1 名义写 0.0，本报告记 `null`（undefined），计数/recall 逐项一致）。")
    md.append("- P/R/F1 均 micro；当 TP+FP=0 或 TP+FN=0 时记 `—`（不写 0.0 冒充）。热源 lab lane 无 heat 框（0 预测），故联合热源 = chemeq25 热源。")
    md.append("- **零GT FP 两种读法**：按“含预测的零GT图数”与“零GT上的 FP 框数”同时给出。容器零GT 图 11 张（容器 GT>0 正例图 26 张）；热源零GT 图 35 张（正例 8 张）。")
    md.append("")
    md.append("### 2.1 union 口径（不假去重）")
    md.append("")
    md.append("- lab_items 现有 lane 的 dets 只有 `{cls, conf, group}`、**没有 bbox 坐标**；chemeq25 有 bbox，但既无对象级 GT 框也无跨 lane 框匹配，因此**不能真正去重**。")
    md.append("- 乐观上界 `p_opt = min(gt, lab_pred + chemeq_pred)`：假设两 lane 框完全不重叠且 chemeq 命中全为真，故 FP=0 是构造结果、不是精度证据；仅给出 R 的上界。")
    md.append("- 保守下界 `p_cons = max(lab_pred, chemeq_pred)`：假设两 lane 检测最大重叠（chemeq 只有超过 lab 计数才贡献新 distinct 数）；仍按 `TP=min(pred,gt)` 计分，是较可信的并集下界。")
    md.append("- 原始和 `lab+chemeq` 未去重，仅作诊断；真实 distinct 数未知，介于两个界之间。")
    md.append("")
    md.append("## 3. 分桶（按容器 GT：0 / 1–3 / 4–10 / >10）")
    md.append("")
    md.append("| lane | 桶 | 图数 | GT和 | pred和 | TP/FP/FN | P | R | F1 | any-hit | 零GT FP |")
    md.append("|---|---|---:|---:|---:|---|---:|---:|---:|---|---|")
    for lane_key, lane_label in [("chemeq25_container", "chemeq25 容器"), ("lab_items_container_recomputed", "lab_items 容器"),
                                 ("union_container_optimistic", "联合·乐观"), ("union_container_conservative", "联合·保守")]:
        for b in report["buckets_container"][lane_key]:
            hitstr = "—（无正例图）" if not b["positive_images"] else f"{b['any_hit_images']}/{b['positive_images']} ({fmt_pct(b['any_hit_rate'])})"
            zstr = "—（无零GT图）" if not b["zero_gt_images"] else f"{b['zero_gt_fp_images']}/{b['zero_gt_images']} 图，{b['zero_gt_fp_count']} 框"
            md.append(f"| {lane_label} | {b['bucket_label']} | {b['images']} | {b['gt_total']} | {b['pred_total']} | {b['tp']}/{b['fp']}/{b['fn']} | {fmt_p(b['precision'])} | {fmt_p(b['recall'])} | {fmt_p(b['f1'])} | {hitstr} | {zstr} |")
    md.append("")
    md.append("## 4. 逐图结果与 chemeq25 原始检测")
    md.append("")
    md.append("逐图完整检测（`cls_id/cls/conf/bbox_xyxy/group/is_container/is_heat`、43 图全部原始框，含被排除类）见 JSON `per_image_inference`；下表为逐图计数与 union 两界（容器列仅 37 张有容器数值标签；热源列 43 张）。")
    md.append("")
    md.append("| # | 图 | ≈ | 容器GT | lab pred | chemeq pred | 原始和 | 乐观 pred/TP | 保守 pred/TP | 容器 dets（类:conf） | 其他/排除 dets | 热GT | chemeq 热 pred |")
    md.append("|---|---|---|---:|---:|---:|---:|---|---|---|---|---:|---:|")
    for row in union_rows:
        ci = row.get("contact_index") or ""
        ap = "≈" if row.get("approx") else ""
        if "container_gt" in row:
            cont = f"{row['container_gt']} | {row['lab_container_pred']} | {row['chemeq_container_pred']} | {row['raw_sum']} | {row['optimistic_pred']}/{row['optimistic_tp']} | {row['conservative_pred']}/{row['conservative_tp']}"
        else:
            cont = "— | — | — | — | — | —"
        cdet = "、".join(row.get("chemeq_container_dets") or []) or "—"
        odet = "、".join((row.get("chemeq_other_dets") or []) + (row.get("chemeq_heat_dets") or [])) or "—"
        heat = f"{row['heat_gt']} | {row['chemeq_heat_pred']}" if "heat_gt" in row else "— | —"
        md.append(f"| {ci} | {row['name']} | {ap} | {cont} | {cdet} | {odet} | {heat} |")
    md.append("")
    md.append("### 4.1 全部 25 类的原始检测分布（43 图，conf≥0.25）")
    md.append("")
    md.append("| cls_id | 类名 | 组 | 计入 | 框数 | 图数 | 平均 conf | 最大 conf |")
    md.append("|---:|---|---|---|---:|---:|---:|---:|")
    for h in class_hist:
        md.append(f"| {h['cls_id']} | `{h['cls']}` | {h['group']} | {'是' if h['included'] else '否'} | {h['n_dets']} | {h['n_images']} | {fmt_p(h['mean_conf'])} | {fmt_p(h['max_conf'])} |")
    md.append("")
    md.append("## 5. 误差分析（错误分析驱动 Go 线）")
    md.append("")
    ea = report["error_analysis"]
    md.append(f"- chemeq25 在 43 图共出 **{ea['chemeq_raw_dets_total']}** 框（{ea['chemeq_images_with_any_det']}/43 图非零），其中容器组 **{ea['chemeq_container_dets_total']}** 框、热源组 **{ea['chemeq_heat_dets_total']}** 框、排除组 **{ea['chemeq_other_dets_total']}** 框。排除组实际起火的类：{', '.join('`'+x+'`' for x in ea['chemeq_other_classes_fired']) if ea['chemeq_other_classes_fired'] else '无'}。")
    c_hist = {h["cls"]: h for h in class_hist}
    fired_excl = "、".join(f"`{c}`×{c_hist[c]['n_dets']}" for c in ea["chemeq_other_classes_fired"])
    md.append(f"- 排除组明细：{fired_excl or '无'}——均为支架/天平/试管架/玻棒，不含容器，按预注册不计入容器。容器组 9 框分布在 43 图中 8 张（#01/#03/#06/#16/#20/#33/#38/#41）；其中 #06 的 1 框位于容器 GT=unknown 的图，不计入 37 图容器指标；37 图容器评估内预测合计 8 框（=TP 6 + FP 2）。极端上界敏感性把 25 类全部算容器，单 lane 也仅 TP17/FP6、R 7.0%，联合保守 R 11.2% / 乐观 12.0% 仍 <15% 且零GT误报增至 6/11 图 6 框——类别映射是否含天平/支架救不了 Go 线。")
    md.append("- 容器框 conf 区间 **0.2591–0.6481**（9 框全部 <0.65）；最高的 0.6481（`reagent_bottle`，#20）恰落在零容器 GT 图上成为 FP，#38 的 `test_tube` 0.3887 也是零GT FP。3 张新增正例图的命中框 conf **全部 <0.5**（#01 test_tube 0.3424；#16 nessler_reagent_bottle 0.434/0.2962；#41 conical_flask 0.2591），紧贴默认 conf=0.25；按任务不调阈值，仅记为脆弱性（这些“新增”不是高置信稳定检出）。")
    md.append(f"- 容器预测只出现在 {len(ea['chemeq_container_images_with_det'])} 张图：{', '.join(ea['chemeq_container_images_with_det']) if ea['chemeq_container_images_with_det'] else '无'}；其中 GT>0 且 chemeq≥1 的正例图 {len(ea['gtpos_images_with_any_chemeq_container_pred'])} 张（{', '.join(ea['gtpos_images_with_any_chemeq_container_pred']) or '无'}）。lab lane 命中过的容器正例图为 {len(ea['gtpos_images_with_any_lab_container_pred'])} 张（{', '.join(ea['gtpos_images_with_any_lab_container_pred']) or '无'}）。")
    md.append(f"- 26 张容器正例图中，chemeq 完全零预测 **{len(ea['gtpos_images_chemeq_missed_all'])}** 张。最大 chemeq FN 图：" + "；".join(f"{x['contact_index']} {x['image']}（GT={x['gt']}, pred={x['chemeq_pred']}, FN={x['chemeq_fn']}）" for x in ea["top_chemeq_fn_images"][:8]) + "。")
    md.append(f"- **新增正例图**（lab 零容器预测、chemeq 有容器预测、GT>0）：{len(new_anyhit)} 张" + (f"：{', '.join(new_anyhit)}。" if new_anyhit else "。") + f" TP 增益（乐观）{len(new_tp_opt)} 张、TP 增益（保守）{len(new_tp_cons)} 张。")
    md.append(f"- **零容器 GT 误报**：chemeq 单 lane 在零GT图 {fmt_zero(chem_sc)}（#20 `reagent_bottle` 0.6481、#38 `test_tube` 0.3887）；这两张恰好也是 lab_items 基线原有的 2 个零GT FP 图，因此相对 lab **新增**零GT误报图 {len(new_zero_fp)} 张（{', '.join(new_zero_fp) or '无'}）；联合保守在零GT图 {fmt_zero(cons_sc)}，即仍为 #20/#38 各 1 个。若“零GT FP≤1”按 chemeq 自身或联合总计解释均不通过；仅按“相对 lab 新增零GT误报”解释才通过——两种读法结论相同（R 均不达标，仍 NO-GO）。")
    md.append(f"- **热源**：8 张正例图（{', '.join(heat_pos)}）中 chemeq 命中 {len(heat_hits)} 张（{', '.join(heat_hits) or '无'}）；35 张零热源图误报 {fmt_zero(hs)}（{', '.join(heat_zero_fp) or '无'}）。10 个 GT 中仅 {hs['tp']} 个被命中。")
    md.append("- **归因判断**：chemeq25 是 ChemEq25 合成域 25 类器材检测器，在真实 EHS 巡检图上共 27 框/21 图，容器组仅 9 框/8 图，26 张容器正例图有 21 张零容器预测 → 问题主要是域不匹配导致的大面积漏检（密集瓶罐、遮挡、视角/分辨率），不是把容器类映射漏了（25 类已逐类核对；预注册排除类不并入容器，即便极端并入全部 25 类的算术上界 R 也仅 7.0%/联合保守 11.2%/乐观 12.0%，且零GT误报更差）。少量框置信度偏低（容器框 0.259–0.648）且最高置信框落在零GT图上，不能支撑召回/精度主张。")
    md.append("")
    md.append("## 6. 敏感性（post-hoc 诊断，不用于 Go 判据、非调参）")
    md.append("")
    md.append("| 变体 | 单 lane TP/FP/FN | R | F1 | 零GT FP | 联合保守 R | 联合乐观 R |")
    md.append("|---|---|---:|---:|---|---:|---:|")
    for label, v in sens["mapping_variants"].items():
        if "chemeq_container" in v:
            a = v["chemeq_container"]; u = v["union_container_conservative"]; o = v["union_container_optimistic"]
            md.append(f"| 容器·{label} | {a['tp']}/{a['fp']}/{a['fn']} | {fmt_pct(a['recall'])} | {fmt_p(a['f1'])} | {a['zero_gt_fp_images']}/{a['zero_gt_images']} 图，{a['zero_gt_fp_count']} 框 | {fmt_pct(u['recall'])} | {fmt_pct(o['recall'])} |")
        else:
            a = v["chemeq_heat"]
            md.append(f"| 热源·{label} | {a['tp']}/{a['fp']}/{a['fn']} | {fmt_pct(a['recall'])} | {fmt_p(a['f1'])} | {a['zero_gt_fp_images']}/{a['zero_gt_images']} 图，{a['zero_gt_fp_count']} 框 | — | — |")
    md.append("")
    ex = sens["exact_only_excluding_approx"]
    md.append(f"- **仅精确行**（去掉 7 张≈近似图：{', '.join(approx_names)}；剩 {ex['n_images_exact']} 图，GT={ex['gt_total_exact']}）复算：" + "；".join(
        f"{k} TP={v['tp']}/FP={v['fp']}/FN={v['fn']} R={fmt_pct(v['recall'])} P={fmt_p(v['precision'])}" for k, v in ex.items() if isinstance(v, dict)) + "。")
    md.append("- 容器变体仅改极端边界（去掉 pipette 类 / 去掉 funnel 类）以验证“映射含不含移液管/漏斗”不会翻转结论；`extreme_all_25_classes_as_container_diagnostic` 是**不合法的极端上界**（把天平/支架/holder/玻棒全部当容器），只用于证明类别映射宽容度救不了 Go 线：即便这样仍 <15% R 且零GT误报更多。热源 `alcohol_lamp_plus_calorimeter` 仅看 calorimeter 是否带来额外热源命中（仍 0）。")
    md.append("")
    md.append("## 7. 预注册 Go 线判定")
    md.append("")
    md.append("**判据原文**：联合容器 R≥15% 且新增≥3 张正例图，零GT FP≤1；否则关闭/转域微调。")
    md.append("")
    md.append(f"- 判定采用保守并集作联合主口径（无法去重，乐观上界不足以确认）；新增正例图按“lab 零预测 & chemeq>0 & GT>0”的 any-hit 新增计；零GT FP 主检查针对 chemeq25 新 lane（图数≤1 且 FP框数≤1），联合总计口径另报。")
    md.append("")
    md.append("| 检查项 | 阈值 | 实测 | 是否通过 |")
    md.append("|---|---|---|---|")
    md.append(f"| 联合容器 R（保守 `max`） | ≥15% | {fmt_pct(cons_sc['recall'])}（TP {cons_sc['tp']}/241） | {'✅' if checks['union_container_recall_conservative_ge_0.15'] else '❌'} |")
    md.append(f"| 联合容器 R（乐观上界 `min(gt,sum)`，仅上界） | ≥15% | {fmt_pct(opt_sc['recall'])}（TP {opt_sc['tp']}/241） | {'✅' if checks['union_container_recall_optimistic_ge_0.15'] else '❌'} |")
    md.append(f"| chemeq25 新增正例图（lab0 & chem>0 & GT>0） | ≥3 | {len(new_anyhit)}（{', '.join(new_anyhit) or '无'}） | {'✅' if checks['new_positive_images_anyhit_ge_3'] else '❌'} |")
    md.append(f"| 新增 TP 增益图（保守） | 参考 ≥3 | {len(new_tp_cons)} | {'✅' if checks['new_positive_images_tp_gain_conservative_ge_3'] else '❌'} |")
    md.append(f"| 新增 TP 增益图（乐观） | 参考 ≥3 | {len(new_tp_opt)} | {'✅' if checks['new_positive_images_tp_gain_optimistic_ge_3'] else '❌'} |")
    md.append(f"| chemeq25 零GT FP 图数 | ≤1 | {chem_sc['zero_gt_fp_images']}/11 | {'✅' if checks['chemeq_zero_gt_fp_images_le_1'] else '❌'} |")
    md.append(f"| chemeq25 零GT FP 框数 | ≤1 | {chem_sc['zero_gt_fp_count']} | {'✅' if checks['chemeq_zero_gt_fp_count_le_1'] else '❌'} |")
    md.append(f"| 新增零GT误报图（lab0 & chem>0, GT=0） | 参考 ≤1 | {len(new_zero_fp)}（{', '.join(new_zero_fp) or '无'}） | {'✅' if checks['new_zero_gt_fp_images_le_1'] else '❌'} |")
    md.append(f"| 联合保守零GT FP 图数（含 lab 基线） | ≤1（备选口径） | {cons_sc['zero_gt_fp_images']}/11 | {'✅' if checks['union_conservative_zero_gt_fp_images_le_1'] else '❌'} |")
    md.append(f"| 联合保守零GT FP 框数（含 lab 基线） | ≤1（备选口径） | {cons_sc['zero_gt_fp_count']} | {'✅' if checks['union_conservative_zero_gt_fp_count_le_1'] else '❌'} |")
    md.append("")
    md.append(f"- **主判据结论：{decision}**；若把零GT FP≤1 解释为联合总计（含 lab 基线 #20/#38 的 FP）：**{decision_union_total}**。")
    md.append(f"- **处置建议**：{route}")
    md.append("- 注：Go 线是错误分析驱动的继续/停止门槛，不是验收标准；即使达标也只是允许进入下一阶段小规模独立验证。")
    md.append("")
    md.append("## 8. 限制与边界（务必与数字一起引用）")
    md.append("")
    for x in report["limits"]:
        md.append(f"- {x}")
    md.append("## 9. 运行阻塞/异常记录")
    md.append("")
    if report["blocks"]:
        for b in report["blocks"]:
            md.append(f"- `{json.dumps(b, ensure_ascii=False)}`")
    else:
        md.append("- 无（43/43 图推理成功；names 与预注册映射一致；lab lane 43/43 join 一致；与既有 lab eval 复算一致）。")
    md.append("")
    md.append("## 10. 复现")
    md.append("")
    md.append("```powershell")
    md.append("cd D:\\XHHinfo\\projects\\lab-safety-agent-v0.1")
    md.append(".venv\\Scripts\\python.exe -X utf8 scripts\\a3_chemeq25_full43_probe.py")
    md.append("```")
    md.append("")
    md.append("零网络/零 API；只读权重与数据；仅写上述 3 个文件；不 git commit/push。")
    md.append("")
    OUT_MD.write_text("\n".join(md), encoding="utf-8")

    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    print("block count", len(report["blocks"]))
    print("container chemeq", {k: chem_sc[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "any_hit_images", "positive_images", "zero_gt_fp_images", "zero_gt_fp_count")})
    print("container lab", {k: metrics["lab_items_container_recomputed"][k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "zero_gt_fp_images", "zero_gt_fp_count")})
    print("container union opt", {k: opt_sc[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "any_hit_images")})
    print("container union cons", {k: cons_sc[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "any_hit_images", "zero_gt_fp_images", "zero_gt_fp_count")})
    print("new_anyhit", len(new_anyhit), new_anyhit, "tp_gain opt/cons", len(new_tp_opt), len(new_tp_cons))
    print("heat chemeq", {k: hs[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "any_hit_images", "positive_images", "zero_gt_fp_images", "zero_gt_fp_count")})
    print("decision", decision, "| union-total-fp decision", decision_union_total)
    print("raw dets total", sum(r.get("n_all", 0) for r in infer_rows), "container", sum(chem_c.values()), "heat", sum(chem_h.values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

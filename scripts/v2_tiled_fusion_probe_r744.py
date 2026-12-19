#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V2 x tiled COCO-s box-pool fusion probe under GT245 (zero model inference).

Post-hoc dev probe only. Uses existing per-image boxes (V2 bbox proposals +
COCO-s tiled probe full/tiles2x2/tiles3x3) and the current A3 container GT
from reports/fusion/a3_labeling_filled.csv (37 numeric rows, sum=245).

Metrics are scene-count coarse proxies:
    TP = sum(min(gt, pred)), FP = sum(max(0, pred-gt)), FN = sum(max(0, gt-pred)).
There is NO bbox ground truth, no object matching, no IoU-based AP/mAP.
This script never runs a model, never modifies inputs/defaults/blind, and
does not commit anything.
"""

from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
CSV_GT = FUSION / "a3_labeling_filled.csv"
V2_JSON = FUSION / "a3_bbox_proposals_v2.json"
TILED_JSON = FUSION / "a3_coco_s_tiled_probe.json"
OUT_JSON = FUSION / "v2_tiled_fusion_probe_r744.json"
OUT_MD = FUSION / "v2_tiled_fusion_probe_r744.md"

GT_TOTAL_EXPECTED = 245
GT_ROWS_EXPECTED = 37
GT_POS_EXPECTED = 26
GT_ZERO_EXPECTED = 11

IOU_THRESHOLDS = (0.4, 0.5, 0.6)
CONF_CUTOFFS = (None, 0.2, 0.25, 0.3)

MODE_RANK = {"raw": 0, "symmetric": 1, "priority": 2, "supplement": 3}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iou(a, b) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1 = ax1 if ax1 > bx1 else bx1
    iy1 = ay1 if ay1 > by1 else by1
    ix2 = ax2 if ax2 < bx2 else bx2
    iy2 = ay2 if ay2 < by2 else by2
    iw = ix2 - ix1
    ih = iy2 - iy1
    inter = iw * ih if iw > 0 and ih > 0 else 0.0
    if inter <= 0.0:
        return 0.0
    ua = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / ua if ua > 0 else 0.0


def greedy_nms(boxes, th: float):
    """Confidence-desc greedy NMS; suppress when IoU > th (keep IoU <= th)."""
    order = sorted(range(len(boxes)), key=lambda i: (-boxes[i]["conf"], i))
    kept = []
    for i in order:
        b = boxes[i]
        ok = True
        for k in kept:
            if iou(b["xyxy"], k["xyxy"]) > th:
                ok = False
                break
        if ok:
            kept.append(b)
    return kept


def load_inputs():
    with open(CSV_GT, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    gt = {}
    for r in rows:
        raw = (r.get("container_count_gt") or "").strip()
        if raw.isdigit():
            gt[r["contact_index"]] = int(raw)
    with open(V2_JSON, "r", encoding="utf-8") as f:
        v2 = json.load(f)
    with open(TILED_JSON, "r", encoding="utf-8") as f:
        tiled = json.load(f)
    return rows, gt, v2, tiled


def build_per_image(rows, gt, v2, tiled):
    vmap = {x["contact_index"]: x for x in v2["per_image"]}
    tcfg = tiled["summary"]["configs"]
    per_image = {}
    for r in rows:
        ci = r["contact_index"]
        if ci not in gt:
            continue
        img = vmap[ci]["image"]
        src = {}
        v2boxes = []
        for i, p in enumerate(vmap[ci]["proposals"]):
            v2boxes.append(
                {
                    "xyxy": tuple(float(v) for v in p["xyxy"]),
                    "conf": float(p["conf"]),
                    "cls": p.get("cls"),
                    "source": "V2",
                    "sub_source": "+".join(p.get("sources", [])),
                    "idx": i,
                }
            )
        src["V2"] = v2boxes
        for cfg in ("full", "tiles2x2", "tiles3x3"):
            raw = tcfg[cfg]["per_image_boxes"].get(img)
            if raw is None:
                raise ValueError("tile image missing: %s %s" % (ci, img))
            bs = []
            for i, b in enumerate(raw):
                bs.append(
                    {
                        "xyxy": tuple(float(v) for v in b["xyxy"]),
                        "conf": float(b["conf"]),
                        "cls": b.get("cls"),
                        "source": cfg,
                        "sub_source": cfg,
                        "idx": i,
                    }
                )
            src[cfg] = bs
        per_image[ci] = {
            "image": img,
            "contact_index": ci,
            "gt": gt[ci],
            "boxes": src,
        }
    return per_image


def apply_cut(boxes, cut):
    if cut is None:
        return boxes
    return [b for b in boxes if b["conf"] >= cut]


def bucket_of(gt_val: int) -> str:
    if gt_val == 0:
        return "0"
    if gt_val <= 3:
        return "1-3"
    if gt_val <= 10:
        return "4-10"
    return ">10"


def compute_metrics(pred_list, gt_list):
    tp = sum(min(g, p) for g, p in zip(gt_list, pred_list))
    fp = sum(max(0, p - g) for g, p in zip(gt_list, pred_list))
    fn = sum(max(0, g - p) for g, p in zip(gt_list, pred_list))
    pred_total = sum(pred_list)
    gt_total = sum(gt_list)
    precision = tp / pred_total if pred_total else 0.0
    recall = tp / gt_total if gt_total else 0.0
    f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0
    anyhit = sum(1 for g, p in zip(gt_list, pred_list) if g > 0 and p > 0)
    zimg = sum(1 for g, p in zip(gt_list, pred_list) if g == 0 and p > 0)
    zbox = sum(p for g, p in zip(gt_list, pred_list) if g == 0)
    buckets = []
    for label in ("0", "1-3", "4-10", ">10"):
        idx = [i for i, g in enumerate(gt_list) if bucket_of(g) == label]
        bgt = sum(gt_list[i] for i in idx)
        bpred = sum(pred_list[i] for i in idx)
        btp = sum(min(gt_list[i], pred_list[i]) for i in idx)
        bfp = sum(max(0, pred_list[i] - gt_list[i]) for i in idx)
        bfn = sum(max(0, gt_list[i] - pred_list[i]) for i in idx)
        buckets.append(
            {
                "bucket": label,
                "images": len(idx),
                "gt": bgt,
                "pred": bpred,
                "tp": btp,
                "fp": bfp,
                "fn": bfn,
                "recall": (btp / bgt) if bgt else None,
                "precision": (btp / bpred) if bpred else None,
            }
        )
    b410 = next(b for b in buckets if b["bucket"] == "4-10")
    go3_recall = recall >= 0.60
    go3_bucket = b410["recall"] is not None and b410["recall"] >= 0.50
    go3_zero = zbox <= 1
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "pred": pred_total,
        "gt": gt_total,
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
        "anyhit": anyhit,
        "positive_images": sum(1 for g in gt_list if g > 0),
        "zero_gt_fp_images": zimg,
        "zero_gt_images": sum(1 for g in gt_list if g == 0),
        "zero_gt_fp_boxes": zbox,
        "buckets": buckets,
        "go3": {
            "R_ge_60": bool(go3_recall),
            "bucket_4_10_R_ge_50": bool(go3_bucket),
            "zero_gt_boxes_le_1": bool(go3_zero),
            "pass": bool(go3_recall and go3_bucket and go3_zero),
        },
    }


def boxes_for_config(per_image, ci, cfg):
    src = per_image[ci]["boxes"]
    mode = cfg["mode"]
    th = cfg["iou"]
    cut = cfg["cutoff"]
    scope = cfg["cutoff_scope"]
    if mode == "raw":
        return list(src["V2"])
    if mode == "symmetric":
        pool = []
        for s in cfg["sources"]:
            pool.extend(apply_cut(src[s], cut))
        return greedy_nms(pool, th)
    if mode == "priority":
        order = cfg["sources"]
        accepted = []
        for pos, s in enumerate(order):
            bs = src[s]
            if cut is not None and (scope == "all" or s != "V2"):
                bs = apply_cut(bs, cut)
            if pos == 0 and s == "V2":
                # All V2 boxes are retained unconditionally (no intra-V2 NMS).
                accepted.extend(bs)
                continue
            for b in sorted(bs, key=lambda b: (-b["conf"], b["idx"])):
                ok = True
                for k in accepted:
                    if iou(b["xyxy"], k["xyxy"]) > th:
                        ok = False
                        break
                if ok:
                    accepted.append(b)
        return accepted
    if mode == "supplement":
        tile_pool = []
        for s in cfg["sources"]:
            tile_pool.extend(apply_cut(src[s], cut))
        tile_kept = greedy_nms(tile_pool, th)
        v2boxes = list(src["V2"])
        if cut is not None and scope == "all":
            v2boxes = apply_cut(v2boxes, cut)
        kept = list(v2boxes)
        for b in tile_kept:
            ok = True
            for k in v2boxes:
                if iou(b["xyxy"], k["xyxy"]) > th:
                    ok = False
                    break
            if ok:
                kept.append(b)
        return kept
    raise ValueError(mode)


def make_configs():
    configs = []
    sym_pools = [
        ("V2",),
        ("full",),
        ("tiles2x2",),
        ("tiles3x3",),
        ("full", "tiles2x2"),
        ("full", "tiles3x3"),
        ("tiles2x2", "tiles3x3"),
        ("full", "tiles2x2", "tiles3x3"),
        ("V2", "full"),
        ("V2", "tiles2x2"),
        ("V2", "tiles3x3"),
        ("V2", "full", "tiles2x2"),
        ("V2", "full", "tiles3x3"),
        ("V2", "full", "tiles2x2", "tiles3x3"),
    ]
    for pool in sym_pools:
        for th in IOU_THRESHOLDS:
            for cut in CONF_CUTOFFS:
                configs.append(
                    {
                        "id": "sym::%s::iou=%s::cut=%s"
                        % ("+".join(pool), th, "none" if cut is None else cut),
                        "mode": "symmetric",
                        "sources": pool,
                        "iou": th,
                        "cutoff": cut,
                        "cutoff_scope": "all",
                    }
                )
    prio_orders = [
        ("V2", "full", "tiles2x2"),
        ("V2", "tiles2x2", "full"),
        ("V2", "full", "tiles3x3"),
        ("V2", "tiles3x3", "full"),
        ("V2", "tiles3x3"),
        ("V2", "full", "tiles2x2", "tiles3x3"),
        ("V2", "full", "tiles3x3", "tiles2x2"),
        ("V2", "tiles3x3", "tiles2x2", "full"),
        ("V2", "full"),
        ("V2", "tiles2x2"),
        ("V2", "tiles3x3", "tiles2x2"),
        ("V2", "tiles2x2", "tiles3x3"),
        ("full", "tiles2x2", "V2"),
        ("full", "tiles3x3", "V2"),
        ("full", "tiles2x2", "tiles3x3", "V2"),
        ("tiles2x2", "tiles3x3", "V2"),
        ("full", "V2", "tiles2x2"),
        ("full", "V2", "tiles2x2", "tiles3x3"),
    ]
    for order in prio_orders:
        for th in IOU_THRESHOLDS:
            for cut in CONF_CUTOFFS:
                for scope in ("all", "tile_only"):
                    configs.append(
                        {
                            "id": "prio::%s::iou=%s::cut=%s::scope=%s"
                            % (
                                ">".join(order),
                                th,
                                "none" if cut is None else cut,
                                scope,
                            ),
                            "mode": "priority",
                            "sources": order,
                            "iou": th,
                            "cutoff": cut,
                            "cutoff_scope": scope,
                        }
                    )
    supp_pools = [
        ("full",),
        ("tiles2x2",),
        ("tiles3x3",),
        ("full", "tiles2x2"),
        ("full", "tiles3x3"),
        ("tiles2x2", "tiles3x3"),
        ("full", "tiles2x2", "tiles3x3"),
    ]
    for pool in supp_pools:
        for th in IOU_THRESHOLDS:
            for cut in CONF_CUTOFFS:
                for scope in ("all", "tile_only"):
                    configs.append(
                        {
                            "id": "supp::V2+%s::iou=%s::cut=%s::scope=%s"
                            % (
                                "+".join(pool),
                                th,
                                "none" if cut is None else cut,
                                scope,
                            ),
                            "mode": "supplement",
                            "sources": pool,
                            "iou": th,
                            "cutoff": cut,
                            "cutoff_scope": scope,
                        }
                    )
    configs.append(
        {
            "id": "raw::V2",
            "mode": "raw",
            "sources": ("V2",),
            "iou": None,
            "cutoff": None,
            "cutoff_scope": "none",
        }
    )
    return configs


def evaluate_config(cfg, per_image, eval_order, gt_list):
    pred_counts = []
    for ci in eval_order:
        kept = boxes_for_config(per_image, ci, cfg)
        pred_counts.append(len(kept))
    m = compute_metrics(pred_counts, gt_list)
    out = {
        "id": cfg["id"],
        "mode": cfg["mode"],
        "sources": list(cfg["sources"]),
        "iou": cfg["iou"],
        "cutoff": cfg["cutoff"],
        "cutoff_scope": cfg["cutoff_scope"],
        "pred_total": m["pred"],
        "tp": m["tp"],
        "fp": m["fp"],
        "fn": m["fn"],
        "precision": m["precision"],
        "recall": m["recall"],
        "f1": m["f1"],
        "anyhit": m["anyhit"],
        "zero_gt_fp_images": m["zero_gt_fp_images"],
        "zero_gt_fp_boxes": m["zero_gt_fp_boxes"],
        "buckets": m["buckets"],
        "go3": m["go3"],
        "pred_counts": pred_counts,
    }
    return out


def format_pct(x):
    if x is None:
        return "—"
    return "%.2f%%" % (100.0 * x)


def format_pp(a, b):
    if a is None or b is None:
        return "—"
    return "%+.2fpp" % (100.0 * (a - b))


def bucket_rec(b, label):
    for x in b["buckets"]:
        if x["bucket"] == label:
            return x["recall"]
    return None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    rows, gt, v2, tiled = load_inputs()
    assert len(gt) == GT_ROWS_EXPECTED, len(gt)
    assert sum(gt.values()) == GT_TOTAL_EXPECTED, sum(gt.values())
    num_pos = sum(1 for g in gt.values() if g > 0)
    num_zero = sum(1 for g in gt.values() if g == 0)
    assert num_pos == GT_POS_EXPECTED and num_zero == GT_ZERO_EXPECTED

    per_image = build_per_image(rows, gt, v2, tiled)
    eval_order = list(per_image.keys())
    gt_list = [gt[ci] for ci in eval_order]
    assert len(eval_order) == 37

    configs = make_configs()
    combos = []
    seen_ids = set()
    for cfg in configs:
        assert cfg["id"] not in seen_ids, cfg["id"]
        seen_ids.add(cfg["id"])
        combos.append(evaluate_config(cfg, per_image, eval_order, gt_list))
    by_id = {c["id"]: c for c in combos}

    # ---- validation against r743 GT245 baseline table and probe union counts ----
    expected_gt245 = {
        "raw::V2": (158, 12, 87, 170),
        "sym::full::iou=0.5::cut=none": (118, 1, 127, 119),
        "sym::tiles2x2::iou=0.5::cut=none": (149, 26, 96, 175),
        "sym::tiles3x3::iou=0.5::cut=none": (161, 33, 84, 194),
        "sym::full+tiles2x2::iou=0.5::cut=none": (163, 30, 82, 193),
        "sym::full+tiles3x3::iou=0.5::cut=none": (188, 38, 57, 226),
        "sym::tiles2x2+tiles3x3::iou=0.5::cut=none": (191, 85, 54, 276),
    }
    validation_rows = []
    for cid, exp in expected_gt245.items():
        c = by_id[cid]
        got = (c["tp"], c["fp"], c["fn"], c["pred_total"])
        validation_rows.append(
            {
                "id": cid,
                "expected_r743_gt245_tp_fp_fn_pred": list(exp),
                "got": list(got),
                "match": got == exp,
            }
        )
    # Old-GT241 probe union pred totals (raw boxes are unchanged by GT).
    probe_union_pred = tiled["summary"]["configs"]["unions"]
    probe_checks = []
    for cid, key in (
        ("sym::full+tiles2x2::iou=0.5::cut=none", "full+tiles2x2"),
        ("sym::full+tiles3x3::iou=0.5::cut=none", "full+tiles3x3"),
        ("sym::tiles2x2+tiles3x3::iou=0.5::cut=none", "tiles2x2+tiles3x3"),
    ):
        exp_pred = probe_union_pred[key]["metrics"]["pred"]
        got_pred = by_id[cid]["pred_total"]
        probe_checks.append(
            {
                "union": key,
                "probe_reported_pred": exp_pred,
                "recomputed_pred": got_pred,
                "match": exp_pred == got_pred,
            }
        )
    validation_ok = all(x["match"] for x in validation_rows) and all(
        x["match"] for x in probe_checks
    )

    # ---- baseline registry (GT245) ----
    baseline_ids = {
        "v2_raw": "raw::V2",
        "tiled_full": "sym::full::iou=0.5::cut=none",
        "tiled_tiles2x2": "sym::tiles2x2::iou=0.5::cut=none",
        "tiled_tiles3x3": "sym::tiles3x3::iou=0.5::cut=none",
        "tiled_full+2x2": "sym::full+tiles2x2::iou=0.5::cut=none",
        "tiled_full+3x3": "sym::full+tiles3x3::iou=0.5::cut=none",
        "tiled_2x2+3x3": "sym::tiles2x2+tiles3x3::iou=0.5::cut=none",
        "tiled_full+2x2+3x3": "sym::full+tiles2x2+tiles3x3::iou=0.5::cut=none",
    }
    baselines = {}
    for name, cid in baseline_ids.items():
        c = by_id[cid]
        baselines[name] = {
            "id": cid,
            "tp": c["tp"],
            "fp": c["fp"],
            "fn": c["fn"],
            "pred": c["pred_total"],
            "precision": c["precision"],
            "recall": c["recall"],
            "f1": c["f1"],
            "anyhit": c["anyhit"],
            "zero_gt_fp_images": c["zero_gt_fp_images"],
            "zero_gt_fp_boxes": c["zero_gt_fp_boxes"],
            "buckets": c["buckets"],
            "go3": c["go3"],
        }

    # ---- equivalence-class representatives (same per-image pred vector) ----
    groups = {}
    for c in combos:
        sig = tuple(c["pred_counts"])
        groups.setdefault(sig, []).append(c)
    reps = []
    for sig, members in groups.items():
        rep = min(
            members,
            key=lambda c: (
                0 if c["cutoff"] is None else 1,
                len(c["sources"]),
                MODE_RANK.get(c["mode"], 9),
                c["id"],
            ),
        )
        r = dict(rep)
        r["equivalent_count"] = len(members)
        r["equivalent_ids"] = [m["id"] for m in members if m["id"] != rep["id"]][:12]
        reps.append(r)

    def sort_f1(c):
        return (
            -c["f1"],
            -c["recall"],
            c["zero_gt_fp_boxes"],
            -c["precision"],
            c["id"],
        )

    def sort_recall(c):
        return (
            -c["recall"],
            -c["f1"],
            c["zero_gt_fp_boxes"],
            -c["precision"],
            c["id"],
        )

    def sort_precision(c):
        return (
            -c["precision"],
            -c["f1"],
            c["zero_gt_fp_boxes"],
            c["id"],
        )

    top10_f1 = sorted(reps, key=sort_f1)[:10]
    top10_recall = sorted(reps, key=sort_recall)[:10]
    top10_precision = sorted(reps, key=sort_precision)[:10]
    zg0 = [c for c in reps if c["zero_gt_fp_boxes"] == 0]
    zg1 = [c for c in reps if c["zero_gt_fp_boxes"] <= 1]
    top10_zg0_f1 = sorted(zg0, key=sort_f1)[:10]
    top10_zg1_f1 = sorted(zg1, key=sort_f1)[:10]

    # Pareto frontier (recall, precision) among unique reps with zeroGT boxes <=1.
    pareto = []
    for c in sorted(reps, key=sort_f1):
        if c["zero_gt_fp_boxes"] > 1:
            continue
        dominated = False
        for d in zg1:
            if d is c:
                continue
            if (
                d["recall"] >= c["recall"]
                and d["precision"] >= c["precision"]
                and (
                    d["recall"] > c["recall"]
                    or d["precision"] > c["precision"]
                )
            ):
                dominated = True
                break
        if not dominated:
            pareto.append(c)
    pareto.sort(key=lambda c: (-c["recall"], -c["precision"]))

    target_r70_p90_zg0 = [
        c
        for c in reps
        if c["recall"] >= 0.70 and c["precision"] >= 0.90 and c["zero_gt_fp_boxes"] == 0
    ]
    target_r70_zg0 = [c for c in zg0 if c["recall"] >= 0.70]
    target_p90_zg0 = [c for c in zg0 if c["precision"] >= 0.90]
    go3_pass = sorted([c for c in reps if c["go3"]["pass"]], key=sort_f1)
    go3_fail = [c for c in reps if not c["go3"]["pass"]]

    # Frontier summaries under precision/zeroGT constraints.
    def best_by(cands, key):
        return sorted(cands, key=key)[:1]

    constrained = {
        "zeroGT0_P>=0.90_maxR": best_by(
            [c for c in zg0 if c["precision"] >= 0.90], sort_recall
        ),
        "zeroGT0_P>=0.85_maxR": best_by(
            [c for c in zg0 if c["precision"] >= 0.85], sort_recall
        ),
        "zeroGT<=1_P>=0.90_maxR": best_by(
            [c for c in zg1 if c["precision"] >= 0.90], sort_recall
        ),
        "zeroGT<=1_R>=0.70_maxP": best_by(
            [c for c in zg1 if c["recall"] >= 0.70], sort_precision
        ),
        "zeroGT0_R>=0.70_maxP": best_by(
            [c for c in zg0 if c["recall"] >= 0.70], sort_precision
        ),
        "zeroGT0_maxF1": best_by(zg0, sort_f1),
        "zeroGT<=1_maxF1": best_by(zg1, sort_f1),
        "all_maxF1": best_by(reps, sort_f1),
        "all_maxRecall": best_by(reps, sort_recall),
    }
    constrained = {k: (v[0] if v else None) for k, v in constrained.items()}

    # Requested pool families: at cut=none, across all three thresholds.
    requested_ids = [
        "sym::V2+full+tiles2x2::iou=%s::cut=none",
        "sym::V2+full+tiles2x2+tiles3x3::iou=%s::cut=none",
        "sym::V2+full::iou=%s::cut=none",
        "sym::V2+tiles3x3::iou=%s::cut=none",
        "sym::V2+tiles2x2::iou=%s::cut=none",
    ]
    requested = []
    for tmpl in requested_ids:
        for th in IOU_THRESHOLDS:
            requested.append(by_id[tmpl % th])
    # cut=.3 variants for the two main pools
    for tmpl in (
        "sym::V2+full+tiles2x2::iou=%s::cut=0.3",
        "sym::V2+full+tiles2x2+tiles3x3::iou=%s::cut=0.3",
    ):
        for th in IOU_THRESHOLDS:
            requested.append(by_id[tmpl % th])

    # Best variant per family / mode (for narrative).
    family_best = {}
    for label, filt in (
        ("symmetric", lambda c: c["mode"] == "symmetric"),
        ("priority_V2_first", lambda c: c["mode"] == "priority" and c["sources"][0] == "V2"),
        ("priority_nonV2_first", lambda c: c["mode"] == "priority" and c["sources"][0] != "V2"),
        ("supplement", lambda c: c["mode"] == "supplement"),
    ):
        cand = [c for c in reps if filt(c)]
        family_best[label] = {
            "best_F1": sorted(cand, key=sort_f1)[0] if cand else None,
            "best_recall": sorted(cand, key=sort_recall)[0] if cand else None,
            "best_precision": sorted(cand, key=sort_precision)[0] if cand else None,
            "n_unique_reps": len(cand),
        }

    # Delta tables vs selected baselines.
    def brief_delta(c, b):
        return {
            "delta_tp": c["tp"] - b["tp"],
            "delta_fp": c["fp"] - b["fp"],
            "delta_fn": c["fn"] - b["fn"],
            "delta_pred": c["pred_total"] - b["pred"],
            "delta_P_pp": round(100.0 * (c["precision"] - b["precision"]), 2),
            "delta_R_pp": round(100.0 * (c["recall"] - b["recall"]), 2),
            "delta_F1": round(c["f1"] - b["f1"], 4),
            "delta_anyhit": c["anyhit"] - b["anyhit"],
            "delta_zero_gt_fp_images": c["zero_gt_fp_images"] - b["zero_gt_fp_images"],
            "delta_zero_gt_fp_boxes": c["zero_gt_fp_boxes"] - b["zero_gt_fp_boxes"],
        }

    compare_baseline_names = ("v2_raw", "tiled_full+2x2", "tiled_full+3x3")
    deltas = {}
    for c in top10_f1 + [x for x in pareto if x["id"] not in {t["id"] for t in top10_f1}]:
        deltas[c["id"]] = {
            "vs_" + bn: brief_delta(c, baselines[bn])
            for bn in compare_baseline_names
        }

    generated_at = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()
    gt_config_summary = {
        "source": "reports/fusion/a3_labeling_filled.csv",
        "sha256": sha256_file(CSV_GT),
        "annotation_updated_at_local": "2026-12-19 18:24 (file mtime; CSV annotated_at per row differs)",
        "numeric_rows": len(gt),
        "total_container_gt": sum(gt.values()),
        "positive_images": num_pos,
        "zero_gt_images": num_zero,
        "gt_values": {ci: gt[ci] for ci in eval_order},
        "notes": "Current A3 container GT=245; #25 GT 2->7; #36 resolved missing6 -> GT7 (confirmed1+missing6); GT240 otherwise superseded per r743.",
    }
    inputs_meta = {
        "a3_labeling_filled.csv": {
            "path": str(CSV_GT),
            "sha256": sha256_file(CSV_GT),
            "bytes": CSV_GT.stat().st_size,
        },
        "a3_bbox_proposals_v2.json": {
            "path": str(V2_JSON),
            "sha256": sha256_file(V2_JSON),
            "bytes": V2_JSON.stat().st_size,
            "schema": v2.get("schema"),
            "generated_at": v2.get("generated_at"),
            "nms_iou": v2.get("nms_iou"),
        },
        "a3_coco_s_tiled_probe.json": {
            "path": str(TILED_JSON),
            "sha256": sha256_file(TILED_JSON),
            "bytes": TILED_JSON.stat().st_size,
            "note": tiled["summary"].get("note"),
            "tiling_config": tiled["summary"].get("tiling_config"),
        },
    }

    # Compact combo records in JSON (all 769 rows) plus selected detail.
    out_combos = []
    for c in combos:
        d = {
            "id": c["id"],
            "mode": c["mode"],
            "sources": c["sources"],
            "iou": c["iou"],
            "cutoff": c["cutoff"],
            "cutoff_scope": c["cutoff_scope"],
            "pred_total": c["pred_total"],
            "tp": c["tp"],
            "fp": c["fp"],
            "fn": c["fn"],
            "precision": c["precision"],
            "recall": c["recall"],
            "f1": c["f1"],
            "anyhit": c["anyhit"],
            "zero_gt_fp_images": c["zero_gt_fp_images"],
            "zero_gt_fp_boxes": c["zero_gt_fp_boxes"],
            "buckets": c["buckets"],
            "go3": c["go3"],
            "pred_counts": c["pred_counts"],
        }
        out_combos.append(d)

    report = {
        "schema": "v2-tiled-fusion-probe-r744",
        "generated_at": generated_at,
        "task": "task-78",
        "title": "V2 x tiled COCO-s box-pool fusion probe under GT245 (zero inference)",
        "scope": "post-hoc dev box-fusion probe; existing per-image boxes only; no model inference; no bbox GT/IoU mAP; scene-count coarse proxy; NOT acceptance; NOT a default change; no commit/push",
        "files": {
            "script": str(Path(__file__).resolve()),
            "json": str(OUT_JSON),
            "md": str(OUT_MD),
        },
        "inputs": inputs_meta,
        "gt": gt_config_summary,
        "evaluation_order": eval_order,
        "methodology": {
            "per_image_pred_count_only": True,
            "tp": "sum(min(gt,pred))",
            "fp": "sum(max(0,pred-gt))",
            "fn": "sum(max(0,gt-pred))",
            "precision": "TP/(TP+FP)",
            "recall": "TP/245",
            "f1": "2TP/(2TP+FP+FN)",
            "anyhit": "GT>0 images with pred>0 / 26 positive images",
            "zero_gt_fp": "GT=0 images with pred>0 / sum of their predicted boxes (denominator 11 images)",
            "buckets": "by GT: 0; 1-3; 4-10; >10",
            "go3_container_subitems": "R>=60% AND bucket 4-10 recall>=50% AND zero-GT predicted boxes<=1",
            "iou": "xyxy box IoU; cross-class; greedy in conf descending order; suppress when IoU > threshold",
            "symmetric": "merge source boxes (conf cutoff applied to all), greedy NMS over pooled boxes",
            "priority": "source order fixed; first source kept unconditionally when V2-first; later sources sorted by conf and accepted only if IoU<=threshold to all already accepted boxes (so later tile boxes dedupe among themselves too)",
            "supplement": "tile-only pool pre-deduped by symmetric greedy NMS; V2 boxes all kept; add tile-union box iff IoU<=threshold to every V2 box",
            "conf_cutoff": "drop box if conf < cutoff before fusion/NMS; scope=all applies to V2 too; scope=tile_only keeps all V2 and applies cutoff only to tile sources",
            "note_cutoffs": "All source boxes already have conf>=0.25 (V2 min 0.2524, full min 0.25695, tiles2x2 min 0.25064, tiles3x3 min 0.25581); therefore cut 0.2 and 0.25 are no-ops and cut 0.3 removes 22 V2 / 10 full / 18 tiles2x2 / 29 tiles3x3 boxes.",
            "signature_dedup": "combos with identical per-image pred-count vectors are one equivalence class; top tables use one canonical representative per class",
            "not_bbox_iou": "TP/FP/FN are scene-count proxies; a duplicate box on a positive image is not separately penalised once pred<=gt; boxes on zero-GT images count as FP; no bbox GT exists so no mAP/precision@IoU is claimed",
            "post_hoc": "dev-only, hyperparameters inspected on the same 37 images; not blind/held-out; not acceptance",
        },
        "validation": {
            "all_match": validation_ok,
            "r743_gt245_expected_vs_got": validation_rows,
            "probe_union_pred_checks": probe_checks,
            "note": "Raw box counts and sym@0.5 reproduce r743 GT245 baseline table (V2 158/12/87; full+2x2 163/30/82; full+3x3 188/38/57) and the tiled probe's old union pred totals 193/226/276.",
        },
        "baselines_gt245": baselines,
        "search_space": {
            "configs_evaluated": len(combos),
            "unique_prediction_signatures": len(reps),
            "iou_thresholds": list(IOU_THRESHOLDS),
            "conf_cutoffs": [x for x in CONF_CUTOFFS],
            "symmetric_pools": 14,
            "priority_orders": 18,
            "supplement_tile_pools": 7,
            "raw_baseline": 1,
            "go3_pass_signatures": len(go3_pass),
            "go3_fail_signatures": len(go3_fail),
        },
        "targets": {
            "R>=70_and_P>=90_and_zeroGT0": {
                "found": len(target_r70_p90_zg0) > 0,
                "count_signatures": len(target_r70_p90_zg0),
                "combos": target_r70_p90_zg0[:12],
            },
            "zeroGT0_with_R>=70_count_signatures": len(target_r70_zg0),
            "zeroGT0_with_P>=90_count_signatures": len(target_p90_zg0),
        },
        "constrained_bests": constrained,
        "top10_unique_by_f1": [{k: v for k, v in c.items() if k != "equivalent_ids"} for c in top10_f1],
        "top10_unique_by_recall": [{k: v for k, v in c.items() if k != "equivalent_ids"} for c in top10_recall],
        "top10_unique_by_precision": [{k: v for k, v in c.items() if k != "equivalent_ids"} for c in top10_precision],
        "top10_zeroGT0_by_f1": [{k: v for k, v in c.items() if k != "equivalent_ids"} for c in top10_zg0_f1],
        "top10_zeroGT_le1_by_f1": [{k: v for k, v in c.items() if k != "equivalent_ids"} for c in top10_zg1_f1],
        "pareto_frontier_zeroGT_le1": [
            {
                "id": c["id"],
                "mode": c["mode"],
                "sources": c["sources"],
                "iou": c["iou"],
                "cutoff": c["cutoff"],
                "cutoff_scope": c["cutoff_scope"],
                "tp": c["tp"],
                "fp": c["fp"],
                "fn": c["fn"],
                "pred": c["pred_total"],
                "precision": c["precision"],
                "recall": c["recall"],
                "f1": c["f1"],
                "anyhit": c["anyhit"],
                "zero_gt_fp_images": c["zero_gt_fp_images"],
                "zero_gt_fp_boxes": c["zero_gt_fp_boxes"],
                "go3": c["go3"],
                "equivalent_count": c["equivalent_count"],
            }
            for c in pareto
        ],
        "go3_pass_signatures": [
            {
                "id": c["id"],
                "tp": c["tp"],
                "fp": c["fp"],
                "fn": c["fn"],
                "precision": c["precision"],
                "recall": c["recall"],
                "f1": c["f1"],
                "anyhit": c["anyhit"],
                "zero_gt_fp_images": c["zero_gt_fp_images"],
                "zero_gt_fp_boxes": c["zero_gt_fp_boxes"],
                "buckets": c["buckets"],
                "go3": c["go3"],
                "equivalent_count": c["equivalent_count"],
            }
            for c in go3_pass
        ],
        "family_best": {
            k: {
                kk: (
                    vv
                    if not isinstance(vv, dict)
                    else {
                        x: vv[x]
                        for x in (
                            "id",
                            "tp",
                            "fp",
                            "fn",
                            "pred_total",
                            "precision",
                            "recall",
                            "f1",
                            "anyhit",
                            "zero_gt_fp_boxes",
                            "go3",
                            "equivalent_count",
                        )
                        if x in vv
                    }
                )
                for kk, vv in v.items()
            }
            for k, v in family_best.items()
        },
        "requested_family_results": [
            {
                "id": c["id"],
                "tp": c["tp"],
                "fp": c["fp"],
                "fn": c["fn"],
                "pred": c["pred_total"],
                "precision": c["precision"],
                "recall": c["recall"],
                "f1": c["f1"],
                "anyhit": c["anyhit"],
                "zero_gt_fp_images": c["zero_gt_fp_images"],
                "zero_gt_fp_boxes": c["zero_gt_fp_boxes"],
                "buckets": c["buckets"],
                "go3": c["go3"],
            }
            for c in requested
        ],
        "deltas_vs_baselines": deltas,
        "combos": out_combos,
    }

    OUT_JSON.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ---------------- Markdown report ----------------
    def row(c, label=None):
        return "| `%s` | %d/%d/%d | %s | %s | %s | %d/26 | %d/%d | %s | %s | %s | %s |" % (
            c["id"],
            c["tp"],
            c["fp"],
            c["fn"],
            format_pct(c["precision"]),
            format_pct(c["recall"]),
            ("%.4f" % c["f1"]),
            c["anyhit"],
            c["zero_gt_fp_images"],
            c["zero_gt_fp_boxes"],
            format_pct(bucket_rec(c, "1-3")),
            format_pct(bucket_rec(c, "4-10")),
            format_pct(bucket_rec(c, ">10")),
            "Y" if c["go3"]["pass"] else "N",
        )

    def top_table(title, items, extra=True):
        lines = [
            "### " + title,
            "",
            "| 排名 | 配置 id | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶1-3 | 桶4-10 | 桶>10 | Go3 | 等价数 |",
            "|---:|---|---:|---:|---:|---:|---|---:|---:|---:|---:|:---:|---:|",
        ]
        for i, c in enumerate(items, 1):
            lines.append(
                "| %d %s"
                % (i, row(c)[1:].replace(" | Y |", " | Y |").replace(" | N |", " | N |"))
            )
        # append 等价数 column per row: easier rebuild
        lines = [
            "### " + title,
            "",
            "| 排名 | 配置 id | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶1-3 | 桶4-10 | 桶>10 | Go3 | 等价数 |",
            "|---:|---|---:|---:|---:|---:|---|---:|---:|---:|---:|:---:|---:|",
        ]
        for i, c in enumerate(items, 1):
            lines.append(
                "| %d | `%s` | %d/%d/%d | %s | %s | %.4f | %d/26 | %d/%d | %s | %s | %s | %s | %d |"
                % (
                    i,
                    c["id"],
                    c["tp"],
                    c["fp"],
                    c["fn"],
                    format_pct(c["precision"]),
                    format_pct(c["recall"]),
                    c["f1"],
                    c["anyhit"],
                    c["zero_gt_fp_images"],
                    c["zero_gt_fp_boxes"],
                    format_pct(bucket_rec(c, "1-3")),
                    format_pct(bucket_rec(c, "4-10")),
                    format_pct(bucket_rec(c, ">10")),
                    "Y" if c["go3"]["pass"] else "N",
                    c.get("equivalent_count", 1),
                )
            )
        return lines

    md = []
    md.append("# V2 × 切块 COCO-s 框池融合探针（GT245；零推理；task-78）")
    md.append("")
    md.append("- 生成时间（UTC）：`%s`" % generated_at)
    md.append("- 作用域：**post-hoc dev 探针 / 场景计数粗评 / 无 bbox GT / 无 IoU mAP / 非验收 / 不改默认 / 无模型推理 / 无 commit push**。")
    md.append("- 目标：用现有逐图框，在 GT245 下找比当前 V2 / 切块 union 更高 P/R/F1、零 GT FP≤1（优先 0）的融合组合；回答能否 R≥70 且 P≥90 且零GT0。")
    md.append("")
    md.append("## 0. 结论速览")
    md.append("")
    best_all = constrained["all_maxF1"]
    best_zg0 = constrained["zeroGT0_maxF1"]
    best_zg1 = constrained["zeroGT<=1_maxF1"]
    md.append("- 全搜索空间共评估 **%d** 个配置，按逐图 pred 向量去重后 **%d** 个等价类；其中容器三项子门槛（Go3）通过 **%d** 个等价类。" % (len(combos), len(reps), len(go3_pass)))
    md.append("- 全体最高 F1（允许零GT≤1）：`%s`，TP/FP/FN=%d/%d/%d，P=%s R=%s F1=%.4f，零GT %d图/%d框，anyhit %d/26。" % (best_all["id"], best_all["tp"], best_all["fp"], best_all["fn"], format_pct(best_all["precision"]), format_pct(best_all["recall"]), best_all["f1"], best_all["zero_gt_fp_images"], best_all["zero_gt_fp_boxes"], best_all["anyhit"]))
    md.append("- 零GT=0 中最高 F1：`%s`，TP/FP/FN=%d/%d/%d，P=%s R=%s F1=%.4f，anyhit %d/26。" % (best_zg0["id"], best_zg0["tp"], best_zg0["fp"], best_zg0["fn"], format_pct(best_zg0["precision"]), format_pct(best_zg0["recall"]), best_zg0["f1"], best_zg0["anyhit"]))
    _d0v = brief_delta(best_zg0, baselines["v2_raw"])
    _d0t = brief_delta(best_zg0, baselines["tiled_full+3x3"])
    _d0f = brief_delta(best_zg0, baselines["tiled_full+2x2"])
    md.append("  - 相对 V2 raw：TP %+d / FP %+d / FN %+d，P %+.2fpp，R %+.2fpp，F1 %+.4f，anyhit %+d，零GT框 %+d（仍 0/0）。相对 tiled full+3x3：P %+.2fpp，R %+.2fpp，F1 %+.4f，zeroGT 1/1→0/0，anyhit %+d。相对 tiled full+2x2：P %+.2fpp，R %+.2fpp，F1 %+.4f。" % (_d0v["delta_tp"], _d0v["delta_fp"], _d0v["delta_fn"], _d0v["delta_P_pp"], _d0v["delta_R_pp"], _d0v["delta_F1"], _d0v["delta_anyhit"], _d0v["delta_zero_gt_fp_boxes"], _d0t["delta_P_pp"], _d0t["delta_R_pp"], _d0t["delta_F1"], _d0t["delta_anyhit"], _d0f["delta_P_pp"], _d0f["delta_R_pp"], _d0f["delta_F1"]))
    _dav = brief_delta(best_all, baselines["v2_raw"])
    _dat = brief_delta(best_all, baselines["tiled_full+3x3"])
    md.append("  - 最高 F1 相对 V2 raw：P %+.2fpp，R %+.2fpp，F1 %+.4f，零GT框 %+d（0/0→1/1）；相对 tiled full+3x3：P %+.2fpp，R %+.2fpp，F1 %+.4f，零GT仍 1/1，anyhit %+d。" % (_dav["delta_P_pp"], _dav["delta_R_pp"], _dav["delta_F1"], _dav["delta_zero_gt_fp_boxes"], _dat["delta_P_pp"], _dat["delta_R_pp"], _dat["delta_F1"], _dat["delta_anyhit"]))
    md.append("- **唯一命中 1 个零GT框的图**：`prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all` 在零GT图 `#38` 上 1 框（24/26 anyhit，漏 `#40/#43`）；零GT0 最佳漏 `#10/#40/#43`（anyhit 23，与 V2 相同）。")
    md.append("- **R≥70 且 P≥90 且零GT=0：%s**（等价类计数 %d）。零GT=0 且 R≥70：%d 个；零GT=0 且 P≥90：%d 个。" % ("找到" if target_r70_p90_zg0 else "未找到", len(target_r70_p90_zg0), len(target_r70_zg0), len(target_p90_zg0)))
    md.append("- 最接近 P≥90 的零GT0/R≥70 替代：`supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=all` 187/23/58，P=89.05% R=76.33% F1=0.8220，anyhit21，Go3 通过；以及 `sym::full+tiles3x3::iou=0.4::cut=0.3` 170/17/75，P=90.91% R=69.39% F1=0.7870，zeroGT0 但 R<70 且 4-10 桶 46.27%<50（Go3 不通过）。")
    md.append("- 含义：**V2 全部保留 + 只补 tiles3x3 高置信（≥0.3）新框**是零GT0 折中最好的方向；full/2x2 的低置信补框主要增 FP，tiles2x2 对 R 贡献不及 tiles3x3。")
    md.append("- 与 V2 raw（GT245：158/12/87，P=92.94% R=64.49% F1=.7614 零GT0/0 anyhit23）对比，见 §4；与 r743 GT245 重算基线一致，非 Lead 消息里的 GT240 旧值。")
    md.append("")
    md.append("## 1. 输入、GT 与复现")
    md.append("")
    md.append("- 脚本：`scripts/v2_tiled_fusion_probe_r744.py`；输出：`reports/fusion/v2_tiled_fusion_probe_r744.json` / `.md`。")
    md.append("- 复现：在项目根目录执行 `python scripts/v2_tiled_fusion_probe_r744.py`（纯 Python 标准库、零模型推理、确定性排序）。")
    md.append("- GT：`reports/fusion/a3_labeling_filled.csv`（sha256 `%s`），当前 **A3 容器 GT=245**，37 个数值行（26 正图 / 11 零GT图）；#25 GT=7、#36 GT=7（confirmed1+missing6，已解决漏6）；其余同 GT240 终局。8 个 GT=null 行（#02/#04/#05/#06/#07/#12/#13/#15）不参与评估。" % gt_config_summary["sha256"][:16])
    md.append("- 框：`a3_bbox_proposals_v2.json`（sha256 `%s`；37 个数值GT图共 %d 个 V2 框，45 图含 GT-null 总 218 框）与 `a3_coco_s_tiled_probe.json`（sha256 `%s`；37 图，full=%d / tiles2x2=%d / tiles3x3=%d 框，conf≥0.25，跨类 NMS0.5 已做）。" % (
        inputs_meta["a3_bbox_proposals_v2.json"]["sha256"][:16],
        sum(len(per_image[ci]["boxes"]["V2"]) for ci in eval_order),
        inputs_meta["a3_coco_s_tiled_probe.json"]["sha256"][:16],
        sum(len(per_image[ci]["boxes"]["full"]) for ci in eval_order),
        sum(len(per_image[ci]["boxes"]["tiles2x2"]) for ci in eval_order),
        sum(len(per_image[ci]["boxes"]["tiles3x3"]) for ci in eval_order),
    ))
    md.append("- 校验：`%s`（逐项见 JSON `validation`）。" % ("全部通过" if validation_ok else "存在不一致"))
    for v in validation_rows:
        md.append("  - `%s`: 期望 %s / 实得 %s → %s" % (v["id"], v["expected_r743_gt245_tp_fp_fn_pred"], v["got"], "✓" if v["match"] else "✗"))
    md.append("- 注意：Lead 任务消息所列 `V2 R63.75/P90.00/F1.7463`、`full+2x2 R67.08/P83.42/F1.7436`、`full+3x3 R77.50/P82.30/F1.7983` 是 r741 的 **GT240 旧值**；GT245 终局重算（r743）为 V2 158/12/87、full+2x2 163/30/82、full+3x3 188/38/57。本报告一律以 CSV GT245 实算为准。")
    md.append("")
    md.append("## 2. 指标与融合定义（重要口径）")
    md.append("")
    md.append("- 每图只有 **预测框数 pred** 与 **GT 容器数 gt**：`TP=Σmin(gt,pred)`、`FP=Σmax(0,pred-gt)`、`FN=Σmax(0,gt-pred)`；`P=TP/(TP+FP)`、`R=TP/245`、`F1=2TP/(2TP+FP+FN)`。")
    md.append("- **这是场景计数粗评，不是目标检测评估**：没有 bbox GT，不计算 IoU 匹配/mAP；正图 pred≤gt 时重复框不被单独惩罚；零GT图任何预测框都计 FP。")
    md.append("- anyhit=GT>0 且 pred>0 的正图数（分母 26）；零GT FP=GT=0 且 pred>0 的图数 / 这些图上的 pred 框总数（分母 11 图）。")
    md.append("- 桶按 GT 分：0；1–3；4–10；>10。容器三子门槛 Go3：`R≥60%` 且 `4–10 桶 R≥50%` 且 `零GT框≤1`。")
    md.append("- 跨源贪心 NMS：合并后按 conf 降序（同分按原索引稳定顺序），与已保留框 IoU **>阈值** 则抑制（保留 IoU≤阈值）；跨类、不区分类别。")
    md.append("- Symmetric：所有源框合并后统一贪心 NMS（conf cutoff 对所有源生效）。")
    md.append("- Priority：按给定来源顺序，V2 第一时 **全部 V2 框无条件保留**（不做 V2 内部 NMS）；其后每个 tile 源按 conf 降序，逐个仅当与所有已保留框（V2 + 已接受 tile 框）IoU≤阈值才加入。")
    md.append("- Supplement：先对 tile-only 池做 symmetric NMS 去重；全部 V2 框保留；仅当 tile 并集框与 **每个** V2 框 IoU≤阈值时才补入。")
    md.append("- Conf cutoff：融合前丢弃 `conf<cutoff` 的框；scope=all 连 V2 一起过滤；scope=tile_only 只过滤 tile 源、V2 全保留。所有原始框 conf≥0.25（V2 min≈0.2524、full≈0.2570、2x2≈0.2506、3x3≈0.2558），故 **cut .2/.25 为无效重复**；cut .3 才删框（V2 −22、full −10、2x2 −18、3x3 −29）。")
    md.append("- 顶表以「逐图 pred 向量」去重等价类，每类取一个代表（优先无 cutoff、源更少、symmetric），`等价数` 为该类配置总数；全部 769 条配置明细保留在 JSON `combos`。")
    md.append("")
    md.append("## 3. GT245 对照基线（本脚本实算）")
    md.append("")
    md.append("| 基线 | 配置 id | TP/FP/FN | P | R | F1 | anyhit | 零GT图/框 | 桶1-3 | 桶4-10 | 桶>10 | Go3 |")
    md.append("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|:---:|")
    for name in ("v2_raw", "tiled_full", "tiled_tiles2x2", "tiled_tiles3x3", "tiled_full+2x2", "tiled_full+3x3", "tiled_2x2+3x3", "tiled_full+2x2+3x3"):
        c = baselines[name]
        md.append("| %s | `%s` | %d/%d/%d | %s | %s | %.4f | %d/26 | %d/%d | %s | %s | %s | %s |" % (
            name, c["id"], c["tp"], c["fp"], c["fn"], format_pct(c["precision"]), format_pct(c["recall"]), c["f1"], c["anyhit"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], format_pct(bucket_rec(c, "1-3")), format_pct(bucket_rec(c, "4-10")), format_pct(bucket_rec(c, ">10")), "Y" if c["go3"]["pass"] else "N"))
    md.append("")
    md.append("> `tiled_full+2x2+3x3`（三配置并集）此前 r743 未单列；本脚本给出 GT245 实算值。`tiled_full` 与 `COCO-s@640` 同框集。")
    md.append("")
    md.append("## 4. 关键对比与 Δ")
    md.append("")
    md.append("| 候选 | TP/FP/FN | P | R | F1 | anyhit | 零GT图/框 | ΔP vs V2 | ΔR vs V2 | ΔF1 vs V2 | Δ零GT框 vs V2 |")
    md.append("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
    show_ids = []
    for c in top10_f1[:5] + [best_zg0]:
        if c["id"] not in show_ids and c["id"] not in baseline_ids.values():
            show_ids.append(c["id"])
            d = brief_delta(c, baselines["v2_raw"])
            md.append("| `%s` | %d/%d/%d | %s | %s | %.4f | %d/26 | %d/%d | %+.2fpp | %+.2fpp | %+.4f | %+d |" % (
                c["id"], c["tp"], c["fp"], c["fn"], format_pct(c["precision"]), format_pct(c["recall"]), c["f1"], c["anyhit"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], d["delta_P_pp"], d["delta_R_pp"], d["delta_F1"], d["delta_zero_gt_fp_boxes"]))
    md.append("")
    md.append("### 约束下最优（等价类代表）")
    md.append("")
    md.append("| 约束 | 最优配置 id | TP/FP/FN | P | R | F1 | anyhit | 零GT图/框 |")
    md.append("|---|---|---:|---:|---:|---:|---|---:|")
    for k, c in constrained.items():
        if c is None:
            md.append("| %s | （无） | — | — | — | — | — | — |" % k)
        else:
            md.append("| %s | `%s` | %d/%d/%d | %s | %s | %.4f | %d/26 | %d/%d |" % (k, c["id"], c["tp"], c["fp"], c["fn"], format_pct(c["precision"]), format_pct(c["recall"]), c["f1"], c["anyhit"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"]))
    md.append("")
    md.append("## 5. Top10（按 F1；等价类代表；完整指标）")
    md.append("")
    md.extend(top_table("5.1 全体 Top10 — F1 最高", top10_f1))
    md.append("")
    md.extend(top_table("5.2 零GT=0 中 Top10 — F1 最高", top10_zg0_f1))
    md.append("")
    md.extend(top_table("5.3 零GT≤1 中 Top10 — 召回最高", sorted(zg1, key=sort_recall)[:10]))
    md.append("")
    md.append("### 5.4 Pareto 前沿（零GT≤1；R 升序，非支配的 R/P 折中）")
    md.append("")
    md.append("| 配置 id | TP/FP/FN | P | R | F1 | anyhit | 零GT图/框 | Go3 | 桶1-3 | 桶4-10 | 桶>10 | 等价数 |")
    md.append("|---|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---:|")
    for c in pareto:
        md.append("| `%s` | %d/%d/%d | %s | %s | %.4f | %d/26 | %d/%d | %s | %s | %s | %s | %d |" % (
            c["id"], c["tp"], c["fp"], c["fn"], format_pct(c["precision"]), format_pct(c["recall"]), c["f1"], c["anyhit"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], "Y" if c["go3"]["pass"] else "N", format_pct(bucket_rec(c, "1-3")), format_pct(bucket_rec(c, "4-10")), format_pct(bucket_rec(c, ">10")), c["equivalent_count"]))
    md.append("")
    md.append("## 6. 指定池/来源优先级扫描")
    md.append("")
    md.append("### 6.1 指定池按 IoU 阈值（cut=none；含 cut .3 主池）")
    md.append("")
    md.append("| 配置 id | TP/FP/FN | P | R | F1 | anyhit | 零GT图/框 | 桶1-3 | 桶4-10 | 桶>10 | Go3 |")
    md.append("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|:---:|")
    for c in requested:
        md.append("| `%s` | %d/%d/%d | %s | %s | %.4f | %d/26 | %d/%d | %s | %s | %s | %s |" % (
            c["id"], c["tp"], c["fp"], c["fn"], format_pct(c["precision"]), format_pct(c["recall"]), c["f1"], c["anyhit"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], format_pct(bucket_rec(c, "1-3")), format_pct(bucket_rec(c, "4-10")), format_pct(bucket_rec(c, ">10")), "Y" if c["go3"]["pass"] else "N"))
    md.append("")
    md.append("### 6.2 各模式族最佳（等价类代表）")
    md.append("")
    md.append("| 族 | 最佳 F1 配置 | TP/FP/FN | P | R | F1 | 零GT图/框 | 最佳召回配置 | R | 最佳精度配置 | P |")
    md.append("|---|---|---:|---:|---:|---:|---|---:|---|---:|")
    for label, v in family_best.items():
        bf, br, bp = v["best_F1"], v["best_recall"], v["best_precision"]
        if not bf:
            continue
        md.append("| %s | `%s` | %d/%d/%d | %s | %s | %.4f | %d/%d | `%s` | %s | `%s` | %s |" % (
            label, bf["id"], bf["tp"], bf["fp"], bf["fn"], format_pct(bf["precision"]), format_pct(bf["recall"]), bf["f1"], bf["zero_gt_fp_images"], bf["zero_gt_fp_boxes"], br["id"], format_pct(br["recall"]), bp["id"], format_pct(bp["precision"])))
    md.append("")
    md.append("### 6.3 Go3 通过等价类（按 F1；前 20 条，全部 %d 条见 JSON `go3_pass_signatures`）" % len(go3_pass))
    md.append("")
    md.append("| 配置 id | TP/FP/FN | P | R | F1 | anyhit | 零GT图/框 | 桶1-3 | 桶4-10 | 桶>10 | 等价数 |")
    md.append("|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
    for c in go3_pass[:20]:
        md.append("| `%s` | %d/%d/%d | %s | %s | %.4f | %d/26 | %d/%d | %s | %s | %s | %d |" % (
            c["id"], c["tp"], c["fp"], c["fn"], format_pct(c["precision"]), format_pct(c["recall"]), c["f1"], c["anyhit"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], format_pct(bucket_rec(c, "1-3")), format_pct(bucket_rec(c, "4-10")), format_pct(bucket_rec(c, ">10")), c["equivalent_count"]))
    if len(go3_pass) > 20:
        md.append("")
        md.append("> 其余 %d 个 Go3 通过等价类按 F1 降序保存在 JSON `go3_pass_signatures`；`combos` 中每条配置均有 `go3.pass` 与三项布尔值。" % (len(go3_pass) - 20))
    md.append("")
    md.append("## 7. 解释、限制与 Handoff")
    md.append("")
    md.append("- **DoD 回答**：在零推理、逐图框数粗评下，融合搜索能否同时 R≥70 / P≥90 / 零GT0？见 §0：%s" % ("找到了（配置见 §0/§5）。" if target_r70_p90_zg0 else "**没有配置同时达到**。零GT0 最好折中是 `supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only`（194/27/51，P=87.78% / R=79.18% / F1=0.8326 / zeroGT 0/0 / anyhit 23，Go3 通过）：R +14.69pp、F1 +.0712、P −5.16pp vs V2；要 P≥90 只能退到 R=69.39%（`sym::full+tiles3x3::iou=0.4::cut=0.3`，且 4–10 桶 46.27%<50 不过 Go3）。"))
    md.append("- **不可声称**：以上数字不是检测 mAP、不是对象级精度、不是验收；同一 37 图上调参属于 post-hoc dev 过拟合风险；TP=min(gt,pred) 对重复框/位置偏移不敏感。")
    md.append("- **默认/盲测**：未改默认 runtime、未碰 blind/独立 test、未训练、未跑模型、未 commit/push。")
    md.append("- **建议下一步（若需要）**：零GT0 优先候选 `supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only`（V2 全保留 + 仅补 tiles3x3 且 conf≥0.3、IoU≤0.4 新框）与 `supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=all`（更偏 P，89.05%/76.33%）；若可接受 1 个零GT框则 `prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all`（最高 F1 .8357）。这些只是 post-hoc dev 候选，必须在独立 holdout 重评后才能讨论切换；不要用本探针直接改默认。")
    md.append("")
    md.append("## 8. 文件")
    md.append("")
    md.append("- `scripts/v2_tiled_fusion_probe_r744.py`（可复现脚本）")
    md.append("- `reports/fusion/v2_tiled_fusion_probe_r744.json`（全 769 配置、逐图 pred_counts、校验、等价类、Pareto、Go3、Δ）")
    md.append("- `reports/fusion/v2_tiled_fusion_probe_r744.md`（本报告）")
    md.append("")
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")

    print("OK combos=%d unique=%d go3_pass=%d validation=%s" % (len(combos), len(reps), len(go3_pass), validation_ok))
    print("BEST_ALL_F1 %s tp=%d fp=%d fn=%d P=%.6f R=%.6f F1=%.6f zbox=%d" % (best_all["id"], best_all["tp"], best_all["fp"], best_all["fn"], best_all["precision"], best_all["recall"], best_all["f1"], best_all["zero_gt_fp_boxes"]))
    print("BEST_ZG0_F1 %s tp=%d fp=%d fn=%d P=%.6f R=%.6f F1=%.6f zbox=%d" % (best_zg0["id"], best_zg0["tp"], best_zg0["fp"], best_zg0["fn"], best_zg0["precision"], best_zg0["recall"], best_zg0["f1"], best_zg0["zero_gt_fp_boxes"]))
    print("BEST_ZG1_F1 %s tp=%d fp=%d fn=%d P=%.6f R=%.6f F1=%.6f zbox=%d" % (best_zg1["id"], best_zg1["tp"], best_zg1["fp"], best_zg1["fn"], best_zg1["precision"], best_zg1["recall"], best_zg1["f1"], best_zg1["zero_gt_fp_boxes"]))
    print("TARGET_R70_P90_ZG0 count=%d" % len(target_r70_p90_zg0))
    print("PARETO:")
    for c in pareto:
        print("  %s tp=%d fp=%d fn=%d P=%.4f R=%.4f F1=%.4f z=%d/%d go3=%s eq=%d" % (c["id"], c["tp"], c["fp"], c["fn"], c["precision"], c["recall"], c["f1"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], c["go3"]["pass"], c["equivalent_count"]))
    print("TOP10_F1:")
    for c in top10_f1:
        print("  %s tp=%d fp=%d fn=%d P=%.4f R=%.4f F1=%.4f z=%d/%d go3=%s eq=%d" % (c["id"], c["tp"], c["fp"], c["fn"], c["precision"], c["recall"], c["f1"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], c["go3"]["pass"], c["equivalent_count"]))
    print("TOP10_ZG0_F1:")
    for c in top10_zg0_f1:
        print("  %s tp=%d fp=%d fn=%d P=%.4f R=%.4f F1=%.4f z=%d/%d go3=%s eq=%d" % (c["id"], c["tp"], c["fp"], c["fn"], c["precision"], c["recall"], c["f1"], c["zero_gt_fp_images"], c["zero_gt_fp_boxes"], c["go3"]["pass"], c["equivalent_count"]))


if __name__ == "__main__":
    main()

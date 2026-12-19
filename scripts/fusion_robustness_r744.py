#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Robustness audit for the frozen V2+tiles3x3 fused proposal pool (task-85).

Reads the same existing-only inputs as scripts/v2_tiled_fusion_probe_r744.py
(no API, no model inference, no input/default/blind edits) and audits the
post-hoc selected candidate:

    supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only

against V2-only and tiled baselines (full, full+2x2, full+3x3, ...), including:
  * per-image TP/FP/zero-GT contributions and deltas;
  * leave-one-image-out (LOO) ranges of P/R/F1;
  * paired-by-image bootstrap CIs (B=2000, seed=0, 37 images resampled);
  * confidence-cut sensitivity at 0.2/0.25/0.3/0.35 (+none reference);
  * a local 30-config supp::V2+tiles3x3 neighborhood grid;
  * multiplicity / post-hoc-selection diagnostics, including an exploratory
    winner's-curse bootstrap over the original 121 unique pred signatures.

Everything here is a candidate-pool robustness audit on the same 37 dev images
under GT245. TP=min(gt,pred) is a scene-count coarse proxy with NO bbox GT,
NO IoU matching and NO mAP; this is NOT acceptance, NOT a Go decision, NOT a
default/runtime change, and NOT blind/test evidence. No commit/push.

Outputs:
  reports/fusion/fusion_robustness_r744.json
  reports/fusion/fusion_robustness_r744.md
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import random
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
FUSION = ROOT / "reports" / "fusion"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import v2_tiled_fusion_probe_r744 as probe  # noqa: E402

OUT_JSON = FUSION / "fusion_robustness_r744.json"
OUT_MD = FUSION / "fusion_robustness_r744.md"
PROBE_JSON = FUSION / "v2_tiled_fusion_probe_r744.json"
FUSED_JSON = FUSION / "a3_bbox_proposals_fused_r744.json"

PRIMARY_ID = "supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only"
TOP_F1_ID = "prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all"

V2_ID = "raw::V2"
FULL_ID = "sym::full::iou=0.5::cut=none"
T2_ID = "sym::tiles2x2::iou=0.5::cut=none"
T3_ID = "sym::tiles3x3::iou=0.5::cut=none"
FULL2_ID = "sym::full+tiles2x2::iou=0.5::cut=none"
FULL3_ID = "sym::full+tiles3x3::iou=0.5::cut=none"

BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 0


# ---------------------------------------------------------------------------
# Metric helpers (raw, matching probe definitions exactly)
# ---------------------------------------------------------------------------
def m_raw(preds, gt):
    tp = sum(min(g, p) for g, p in zip(gt, preds))
    fp = sum(max(0, p - g) for g, p in zip(gt, preds))
    fn = sum(max(0, g - p) for g, p in zip(gt, preds))
    pred_total = sum(preds)
    gt_total = sum(gt)
    precision = tp / pred_total if pred_total else 0.0
    recall = tp / gt_total if gt_total else 0.0
    f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0
    anyhit = sum(1 for g, p in zip(gt, preds) if g > 0 and p > 0)
    zimg = sum(1 for g, p in zip(gt, preds) if g == 0 and p > 0)
    zbox = sum(p for g, p in zip(gt, preds) if g == 0)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "pred_total": pred_total,
        "gt_total": gt_total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "anyhit": anyhit,
        "zero_gt_fp_images": zimg,
        "zero_gt_fp_boxes": zbox,
    }


def r6(x):
    return round(float(x), 6)


def pct(x, digits=2):
    return ("%." + str(digits) + "f%%") % (100.0 * x)


def percentile(sorted_vals, p):
    """Linear-interpolated percentile (same convention as numpy default)."""
    n = len(sorted_vals)
    if n == 0:
        return float("nan")
    if n == 1:
        return float(sorted_vals[0])
    k = (n - 1) * p
    lo = int(math.floor(k))
    hi = int(math.ceil(k))
    if lo == hi:
        return float(sorted_vals[lo])
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo))


def dist_summary(vals):
    s = sorted(vals)
    n = len(s)
    mean = sum(s) / n
    var = sum((x - mean) ** 2 for x in s) / n if n else 0.0
    return {
        "n": n,
        "mean": r6(mean),
        "sd": r6(math.sqrt(var)),
        "median": r6(percentile(s, 0.5)),
        "ci95_low": r6(percentile(s, 0.025)),
        "ci95_high": r6(percentile(s, 0.975)),
        "min": r6(s[0]),
        "max": r6(s[-1]),
    }


# ---------------------------------------------------------------------------
# Config construction
# ---------------------------------------------------------------------------
def cut_str(c):
    return "none" if c is None else str(c)


def make_cfg_id(mode, sources, iou, cutoff, scope):
    if mode == "raw":
        return "raw::V2"
    cs = cut_str(cutoff)
    if mode == "symmetric":
        return "sym::%s::iou=%s::cut=%s" % ("+".join(sources), iou, cs)
    if mode == "priority":
        return "prio::%s::iou=%s::cut=%s::scope=%s" % (
            ">".join(sources),
            iou,
            cs,
            scope,
        )
    if mode == "supplement":
        return "supp::V2+%s::iou=%s::cut=%s::scope=%s" % (
            "+".join(sources),
            iou,
            cs,
            scope,
        )
    raise ValueError(mode)


BASE_CFG_BY_ID = {}


def make_cfg(spec):
    mode, sources, iou, cutoff, scope = spec
    cid = make_cfg_id(mode, sources, iou, cutoff, scope)
    if cid in BASE_CFG_BY_ID:
        return BASE_CFG_BY_ID[cid]
    return {
        "id": cid,
        "mode": mode,
        "sources": tuple(sources),
        "iou": iou,
        "cutoff": cutoff,
        "cutoff_scope": scope,
    }


def cfg_info(cfg):
    return {
        "id": cfg["id"],
        "mode": cfg["mode"],
        "sources": list(cfg["sources"]),
        "iou": cfg["iou"],
        "cutoff": cfg["cutoff"],
        "cutoff_scope": cfg["cutoff_scope"],
    }


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------
def bootstrap_arrays(preds, gt, idx_samples):
    P, R, F1 = [], [], []
    for idxs in idx_samples:
        tp = 0
        fp = 0
        fn = 0
        pred_total = 0
        gt_total = 0
        for i in idxs:
            g = gt[i]
            p = preds[i]
            pred_total += p
            gt_total += g
            if p < g:
                tp += p
                fn += g - p
            else:
                tp += g
                fp += p - g
        P.append(tp / pred_total if pred_total else 0.0)
        R.append(tp / gt_total if gt_total else 0.0)
        F1.append((2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0)
    return {"P": P, "R": R, "F1": F1}


def delta_stats(a_vals, b_vals):
    diffs = [a - b for a, b in zip(a_vals, b_vals)]
    d = dist_summary(diffs)
    d["prob_gt_0"] = r6(sum(1 for x in diffs if x > 0) / len(diffs))
    d["prob_ge_0"] = r6(sum(1 for x in diffs if x >= 0) / len(diffs))
    return d


# ---------------------------------------------------------------------------
# LOO
# ---------------------------------------------------------------------------
def loo_analysis(preds, gt, eval_order):
    full = m_raw(preds, gt)
    n = len(gt)
    rows = []
    for i in range(n):
        tp = full["tp"] - min(gt[i], preds[i])
        fp = full["fp"] - max(0, preds[i] - gt[i])
        fn = full["fn"] - max(0, gt[i] - preds[i])
        pred_total = full["pred_total"] - preds[i]
        gt_total = full["gt_total"] - gt[i]
        precision = tp / pred_total if pred_total else 0.0
        recall = tp / gt_total if gt_total else 0.0
        f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0
        rows.append(
            {
                "omitted_contact_index": eval_order[i],
                "gt_removed": int(gt[i]),
                "pred_removed": int(preds[i]),
                "tp_removed": int(min(gt[i], preds[i])),
                "fp_removed": int(max(0, preds[i] - gt[i])),
                "fn_removed": int(max(0, gt[i] - preds[i])),
                "precision": r6(precision),
                "recall": r6(recall),
                "f1": r6(f1),
                "delta_precision_vs_full": r6(precision - full["precision"]),
                "delta_recall_vs_full": r6(recall - full["recall"]),
                "delta_f1_vs_full": r6(f1 - full["f1"]),
            }
        )
    out = {
        "full": {
            "precision": r6(full["precision"]),
            "recall": r6(full["recall"]),
            "f1": r6(full["f1"]),
        },
        "rows": rows,
    }
    for metric in ("precision", "recall", "f1"):
        vals = [row[metric] for row in rows]
        vmin, vmax = min(vals), max(vals)
        imin = vals.index(vmin)
        imax = vals.index(vmax)
        out[metric] = {
            "min": r6(vmin),
            "min_omit": eval_order[imin],
            "max": r6(vmax),
            "max_omit": eval_order[imax],
            "range": r6(vmax - vmin),
            "delta_from_full_min": r6(vmin - full[metric]),
            "delta_from_full_max": r6(vmax - full[metric]),
        }
    return out


# ---------------------------------------------------------------------------
# Selection-bias diagnostics over the original probe search
# ---------------------------------------------------------------------------
def selection_bootstrap(pj, idx_samples, target_preds, gt, target_f1):
    combos = pj["combos"]
    sigs = {}
    for c in combos:
        key = tuple(int(x) for x in c["pred_counts"])
        if key not in sigs:
            sigs[key] = {
                "pred_counts": list(key),
                "representative_id": c["id"],
                "equivalent_configs": 0,
                "stored_zero_gt_fp_boxes": int(c["zero_gt_fp_boxes"]),
                "stored_f1": float(c["f1"]),
            }
        sigs[key]["equivalent_configs"] += 1
    sig_list = list(sigs.values())
    n = len(gt)
    for s in sig_list:
        p = s["pred_counts"]
        s["_contrib"] = [
            (
                min(g, pv),
                max(0, pv - g),
                max(0, g - pv),
                pv if g == 0 else 0,
            )
            for g, pv in zip(gt, p)
        ]
        mm = m_raw(p, gt)
        s["_orig_f1"] = mm["f1"]
        s["_orig_zero_boxes"] = mm["zero_gt_fp_boxes"]
    zero_full = [s for s in sig_list if s["_orig_zero_boxes"] == 0]
    best_full = max(zero_full, key=lambda s: (s["_orig_f1"], s["representative_id"]))
    target_key = tuple(int(x) for x in target_preds)
    target_sig = sigs.get(target_key)

    B = len(idx_samples)
    win_counts = {}
    best_boot_f1s = []
    winner_orig_f1s = []
    optimism = []
    target_selected = 0
    oob_P, oob_R, oob_F1 = [], [], []
    oob_zero_gt0 = 0
    oob_eval_reps = 0
    oob_sizes = []
    frac_winners_below_target = 0

    for idxs in idx_samples:
        counts = [0] * n
        for i in idxs:
            counts[i] += 1
        nz = [(i, c) for i, c in enumerate(counts) if c]
        winner = None
        winner_f1 = -1.0
        for s in sig_list:
            contrib = s["_contrib"]
            tp = 0
            fp = 0
            fn = 0
            zb = 0
            for i, c in nz:
                t, f_p, f_n, z = contrib[i]
                tp += c * t
                fp += c * f_p
                fn += c * f_n
                zb += c * z
            if zb > 0:
                continue
            denom = 2 * tp + fp + fn
            f1 = (2 * tp / denom) if denom else 0.0
            if f1 > winner_f1 + 1e-15:
                winner_f1 = f1
                winner = s
        if winner is None:
            continue
        wid = winner["representative_id"]
        win_counts[wid] = win_counts.get(wid, 0) + 1
        best_boot_f1s.append(winner_f1)
        w_orig = winner["_orig_f1"]
        winner_orig_f1s.append(w_orig)
        optimism.append(winner_f1 - w_orig)
        if target_sig is not None and winner["pred_counts"] == target_sig["pred_counts"]:
            target_selected += 1
        if w_orig < target_f1 - 1e-9:
            frac_winners_below_target += 1

        # Out-of-bag complement of this bootstrap sample (exploratory only).
        oob = [i for i in range(n) if counts[i] == 0]
        if oob:
            oob_sizes.append(len(oob))
            p = winner["pred_counts"]
            tp = fp = fn = ptot = gtot = zbox = 0
            for i in oob:
                g = gt[i]
                pv = p[i]
                ptot += pv
                gtot += g
                if pv < g:
                    tp += pv
                    fn += g - pv
                else:
                    tp += g
                    fp += pv - g
                if g == 0:
                    zbox += pv
            if gtot > 0 and ptot > 0:
                oob_eval_reps += 1
                oob_P.append(tp / ptot)
                oob_R.append(tp / gtot)
                oob_F1.append((2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0)
                if zbox == 0:
                    oob_zero_gt0 += 1

    top_winners = sorted(win_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    winner_rows = []
    for wid, cnt in top_winners:
        s = next(x for x in sig_list if x["representative_id"] == wid)
        winner_rows.append(
            {
                "id": wid,
                "selected_count": cnt,
                "selection_rate": r6(cnt / B),
                "original_f1": r6(s["_orig_f1"]),
                "equivalent_configs": s["equivalent_configs"],
            }
        )
    return {
        "method": (
            "Exploratory winner's-curse diagnostic. For each of the same 2000 "
            "by-image bootstrap resamples, select the max-F1 zero-GT-box "
            "configuration among the 121 unique pred-count signatures from the "
            "original probe (mimics the zeroGT0_maxF1 selection rule). Report "
            "selection frequency of the frozen target, bootstrap best F1 vs the "
            "selected configuration's original-sample F1 (optimism), and its "
            "performance on the out-of-bag complement. This is NOT a formal "
            "confidence interval and does not remove all selection bias."
        ),
        "source_configs": len(combos),
        "unique_pred_signatures": len(sig_list),
        "zero_gt0_unique_signatures_at_full_sample": len(zero_full),
        "full_sample_best_zero_gt0_signature": {
            "representative_id": best_full["representative_id"],
            "original_f1": r6(best_full["_orig_f1"]),
            "matches_frozen_target": bool(tuple(best_full["pred_counts"]) == target_key),
        },
        "target_selected_count": target_selected,
        "target_selection_rate": r6(target_selected / B),
        "target_is_best_full_sample": bool(
            target_sig is not None
            and tuple(best_full["pred_counts"]) == tuple(target_sig["pred_counts"])
        ),
        "bootstrap_best_zero_gt0_f1": dist_summary(best_boot_f1s),
        "selected_winner_original_f1": dist_summary(winner_orig_f1s),
        "optimism_boot_minus_original": dist_summary(optimism),
        "selection_frequency_top": winner_rows[:10],
        "n_distinct_winners": len(win_counts),
        "frac_selected_winners_with_original_f1_below_target": r6(
            frac_winners_below_target / B
        ),
        "out_of_bag": {
            "replicates_evaluated": oob_eval_reps,
            "mean_oob_images": r6(sum(oob_sizes) / len(oob_sizes)) if oob_sizes else None,
            "precision": dist_summary(oob_P),
            "recall": dist_summary(oob_R),
            "f1": dist_summary(oob_F1),
            "frac_oob_zero_gt0": r6(oob_zero_gt0 / oob_eval_reps) if oob_eval_reps else None,
        },
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_all():
    global BASE_CFG_BY_ID
    rows, gt, v2, tiled = probe.load_inputs()
    per_image = probe.build_per_image(rows, gt, v2, tiled)
    eval_order = [r["contact_index"] for r in rows if r["contact_index"] in gt]
    gt_list = [int(per_image[ci]["gt"]) for ci in eval_order]
    images = [per_image[ci]["image"] for ci in eval_order]
    assert len(eval_order) == 37 and sum(gt_list) == 245

    BASE_CFG_BY_ID = {c["id"]: c for c in probe.make_configs()}

    cache = {}

    def evaluate_cfg(cfg):
        cid = cfg["id"]
        if cid in cache:
            return cache[cid]
        preds = [
            len(probe.boxes_for_config(per_image, ci, cfg)) for ci in eval_order
        ]
        m = probe.compute_metrics(preds, gt_list)
        raw = m_raw(preds, gt_list)
        rec = {
            "config": cfg_info(cfg),
            "metrics": {
                "tp": int(m["tp"]),
                "fp": int(m["fp"]),
                "fn": int(m["fn"]),
                "pred_total": int(m["pred"]),
                "gt_total": int(m["gt"]),
                "precision": m["precision"],
                "recall": m["recall"],
                "f1": m["f1"],
                "anyhit": int(m["anyhit"]),
                "zero_gt_fp_images": int(m["zero_gt_fp_images"]),
                "zero_gt_fp_boxes": int(m["zero_gt_fp_boxes"]),
                "buckets": m["buckets"],
                "go3_container_subitems": m["go3"],
            },
            "raw": raw,
            "pred_counts": preds,
        }
        cache[cid] = rec
        return rec

    # ---- core comparison configs -------------------------------------
    core = [
        ("v2_only", ("raw", ("V2",), None, None, "none"), "V2-only raw baseline"),
        (
            "tiled_full",
            ("symmetric", ("full",), 0.5, None, "all"),
            "tiled full only (sym, iou=.5, no cut)",
        ),
        (
            "tiled_tiles2x2",
            ("symmetric", ("tiles2x2",), 0.5, None, "all"),
            "tiled tiles2x2 only (sym, iou=.5, no cut)",
        ),
        (
            "tiled_tiles3x3",
            ("symmetric", ("tiles3x3",), 0.5, None, "all"),
            "tiled tiles3x3 only (sym, iou=.5, no cut)",
        ),
        (
            "tiled_full2x2",
            ("symmetric", ("full", "tiles2x2"), 0.5, None, "all"),
            "tiled full+2x2 (sym, iou=.5, no cut)",
        ),
        (
            "tiled_full3x3",
            ("symmetric", ("full", "tiles3x3"), 0.5, None, "all"),
            "tiled full+3x3 (sym, iou=.5, no cut)",
        ),
        (
            "primary_zeroGT0_bestF1",
            ("supplement", ("tiles3x3",), 0.4, 0.3, "tile_only"),
            "PRIMARY frozen pool: supp V2+tiles3x3, iou=.4, cut=.3, scope=tile_only",
        ),
        (
            "alt_highestF1",
            ("priority", ("full", "tiles3x3", "V2"), 0.4, None, "all"),
            "ALT highest F1 in probe: prio full>tiles3x3>V2, iou=.4, cut=none, scope=all",
        ),
        (
            "alt_zeroGT0_scopeAll",
            ("supplement", ("tiles3x3",), 0.4, 0.3, "all"),
            "ALT zeroGT0 higher-P: supp V2+tiles3x3, iou=.4, cut=.3, scope=all",
        ),
        (
            "alt_prio_V2first_cut03",
            ("priority", ("V2", "tiles3x3"), 0.4, 0.3, "tile_only"),
            "ALT runner-up: prio V2>tiles3x3, iou=.4, cut=.3, scope=tile_only",
        ),
    ]
    core_cfgs = {}
    core_results = {}
    for key, spec, label in core:
        cfg = make_cfg(spec)
        core_cfgs[key] = cfg
        rec = evaluate_cfg(cfg)
        core_results[key] = {
            "label": label,
            "config": rec["config"],
            "metrics": rec["metrics"],
            "pred_counts": rec["pred_counts"],
        }

    # Ensure primary reproduces the frozen builder and probe.
    target_cfg = core_cfgs["primary_zeroGT0_bestF1"]
    assert target_cfg["id"] == PRIMARY_ID
    target_rec = cache[PRIMARY_ID]
    target_preds = target_rec["pred_counts"]
    target_metrics = target_rec["metrics"]
    target_f1 = target_rec["raw"]["f1"]
    fused_check = {"available": FUSED_JSON.exists()}
    if FUSED_JSON.exists():
        with open(FUSED_JSON, "r", encoding="utf-8") as f:
            fj = json.load(f)
        fused_preds = [int(x["n_boxes"]) for x in fj["per_image"]]
        fused_check.update(
            {
                "n_images_match": len(fused_preds) == len(target_preds),
                "pred_counts_match": fused_preds == target_preds,
                "metrics_match": bool(
                    fj["summary"]["tp"] == target_metrics["tp"]
                    and fj["summary"]["fp"] == target_metrics["fp"]
                    and fj["summary"]["fn"] == target_metrics["fn"]
                    and fj["summary"]["zero_gt_fp_boxes"] == target_metrics["zero_gt_fp_boxes"]
                    and fj["validation"]["all_match"]
                ),
            }
        )
    assert fused_check["available"] and fused_check["pred_counts_match"] and fused_check["metrics_match"]

    # ---- per-image contributions of primary vs baselines -------------
    base_preds = {
        "v2_only": cache[V2_ID]["pred_counts"],
        "tiled_full2x2": cache[FULL2_ID]["pred_counts"],
        "tiled_full3x3": cache[FULL3_ID]["pred_counts"],
        "tiled_full": cache[FULL_ID]["pred_counts"],
        "tiled_tiles3x3": cache[T3_ID]["pred_counts"],
        "alt_highestF1": cache[TOP_F1_ID]["pred_counts"],
    }

    def delta_row(g, p_t, p_b):
        return {
            "baseline_pred": int(p_b),
            "delta_tp": int(min(g, p_t) - min(g, p_b)),
            "delta_fp": int(max(0, p_t - g) - max(0, p_b - g)),
        }

    target_per_image = []
    for i, ci in enumerate(eval_order):
        g = gt_list[i]
        pt = target_preds[i]
        row = {
            "contact_index": ci,
            "image": images[i],
            "gtC": g,
            "pred_target": int(pt),
            "tp": int(min(g, pt)),
            "fp": int(max(0, pt - g)),
            "fn": int(max(0, g - pt)),
            "zero_gt_fp_boxes": int(pt if g == 0 else 0),
            "is_zero_gt": bool(g == 0),
            "delta_vs": {},
        }
        for bkey, bp in base_preds.items():
            row["delta_vs"][bkey] = delta_row(g, pt, bp[i])
        target_per_image.append(row)

    target_fp_rows = [
        {
            "contact_index": r["contact_index"],
            "gtC": r["gtC"],
            "pred_target": r["pred_target"],
            "fp": r["fp"],
        }
        for r in target_per_image
        if r["fp"] > 0
    ]
    target_fp_rows.sort(key=lambda r: (-r["fp"], r["contact_index"]))

    # ---- bootstrap by image ------------------------------------------
    rng = random.Random(BOOTSTRAP_SEED)
    n_img = len(eval_order)
    idx_samples = [[rng.randrange(n_img) for _ in range(n_img)] for _ in range(BOOTSTRAP_B)]

    boot_arrays = {}
    bootstrap_results = {}
    for key, spec, label in core:
        rec = cache[core_cfgs[key]["id"]]
        arr = bootstrap_arrays(rec["pred_counts"], gt_list, idx_samples)
        boot_arrays[key] = arr
        bootstrap_results[key] = {
            "label": label,
            "config_id": core_cfgs[key]["id"],
            "precision": dist_summary(arr["P"]),
            "recall": dist_summary(arr["R"]),
            "f1": dist_summary(arr["F1"]),
        }

    pair_specs = [
        ("primary_minus_v2_only", "primary_zeroGT0_bestF1", "v2_only"),
        ("primary_minus_tiled_full3x3", "primary_zeroGT0_bestF1", "tiled_full3x3"),
        ("primary_minus_tiled_full2x2", "primary_zeroGT0_bestF1", "tiled_full2x2"),
        ("primary_minus_alt_highestF1", "primary_zeroGT0_bestF1", "alt_highestF1"),
        ("alt_highestF1_minus_v2_only", "alt_highestF1", "v2_only"),
        ("alt_zeroGT0_scopeAll_minus_primary", "alt_zeroGT0_scopeAll", "primary_zeroGT0_bestF1"),
    ]
    paired_deltas = {}
    for pname, akey, bkey in pair_specs:
        a = boot_arrays[akey]
        b = boot_arrays[bkey]
        paired_deltas[pname] = {
            "a": core_cfgs[akey]["id"],
            "b": core_cfgs[bkey]["id"],
            "precision": delta_stats(a["P"], b["P"]),
            "recall": delta_stats(a["R"], b["R"]),
            "f1": delta_stats(a["F1"], b["F1"]),
        }

    # ---- LOO for core configs ----------------------------------------
    loo_results = {}
    for key, spec, label in core:
        rec = cache[core_cfgs[key]["id"]]
        loo = loo_analysis(rec["pred_counts"], gt_list, eval_order)
        loo["label"] = label
        loo["config_id"] = core_cfgs[key]["id"]
        loo_results[key] = loo

    # ---- cutoff sensitivity families ---------------------------------
    cut_values = (None, 0.2, 0.25, 0.3, 0.35)
    cut_families_specs = [
        (
            "primary_family_tile_only",
            ("supplement", ("tiles3x3",), 0.4, "tile_only"),
            "主方案族：supp V2+tiles3x3, iou=.4, scope=tile_only",
        ),
        (
            "supp_same_family_scope_all",
            ("supplement", ("tiles3x3",), 0.4, "all"),
            "同族 scope=all：supp V2+tiles3x3, iou=.4, scope=all",
        ),
        (
            "topF1_family_prio_scope_all",
            ("priority", ("full", "tiles3x3", "V2"), 0.4, "all"),
            "最高F1族：prio full>tiles3x3>V2, iou=.4, scope=all",
        ),
        (
            "sym_full+tiles3x3_family",
            ("symmetric", ("full", "tiles3x3"), 0.4, "all"),
            "sym full+tiles3x3, iou=.4 (scope=all)",
        ),
    ]
    cut_stability = []
    for fam_key, base_spec, label in cut_families_specs:
        mode, sources, iou, scope = base_spec
        fam_rows = []
        none_pred = None
        for cut in cut_values:
            cfg = make_cfg((mode, sources, iou, cut, scope))
            rec = evaluate_cfg(cfg)
            m = rec["metrics"]
            if none_pred is None:
                none_pred = m["pred_total"]
            fam_rows.append(
                {
                    "cutoff": cut,
                    "config_id": cfg["id"],
                    "tp": m["tp"],
                    "fp": m["fp"],
                    "fn": m["fn"],
                    "pred_total": m["pred_total"],
                    "precision": m["precision"],
                    "recall": m["recall"],
                    "f1": m["f1"],
                    "anyhit": m["anyhit"],
                    "zero_gt_fp_images": m["zero_gt_fp_images"],
                    "zero_gt_fp_boxes": m["zero_gt_fp_boxes"],
                    "go3_container_pass": m["go3_container_subitems"]["pass"],
                    "delta_pred_vs_none": int(m["pred_total"] - none_pred),
                }
            )
        cut_stability.append({"family": fam_key, "label": label, "rows": fam_rows})

    # ---- local 30-combo grid for supp::V2+tiles3x3 -------------------
    grid_rows = []
    for scope in ("tile_only", "all"):
        for iou in (0.4, 0.5, 0.6):
            for cut in cut_values:
                cfg = make_cfg(("supplement", ("tiles3x3",), iou, cut, scope))
                rec = evaluate_cfg(cfg)
                m = rec["metrics"]
                grid_rows.append(
                    {
                        "config_id": cfg["id"],
                        "mode": "supplement",
                        "sources": ["V2", "tiles3x3"],
                        "iou": iou,
                        "cutoff": cut,
                        "cutoff_scope": scope,
                        "tp": m["tp"],
                        "fp": m["fp"],
                        "fn": m["fn"],
                        "pred_total": m["pred_total"],
                        "precision": m["precision"],
                        "recall": m["recall"],
                        "f1": m["f1"],
                        "anyhit": m["anyhit"],
                        "zero_gt_fp_images": m["zero_gt_fp_images"],
                        "zero_gt_fp_boxes": m["zero_gt_fp_boxes"],
                        "go3_container_pass": m["go3_container_subitems"]["pass"],
                    }
                )
    grid_unique = {}
    for r in grid_rows:
        sig = (r["tp"], r["fp"], r["fn"], r["zero_gt_fp_boxes"])
        grid_unique[sig] = grid_unique.get(sig, 0) + 1
    zg0_grid = [r for r in grid_rows if r["zero_gt_fp_boxes"] == 0]
    zg0_grid_sigs = {}
    for r in zg0_grid:
        sig = (r["tp"], r["fp"], r["fn"], r["zero_gt_fp_boxes"])
        zg0_grid_sigs[sig] = zg0_grid_sigs.get(sig, 0) + 1
    grid_summary = {
        "n_configs": len(grid_rows),
        "unique_metric_vectors": len(grid_unique),
        "zero_gt0_configs": len(zg0_grid),
        "zero_gt0_unique_metric_vectors": len(zg0_grid_sigs),
        "zero_gt0_configs_f1_ge_target": sum(
            1 for r in zg0_grid if r["f1"] >= target_metrics["f1"] - 1e-9
        ),
        "max_f1_overall": max(r["f1"] for r in grid_rows),
        "max_f1_zero_gt0": max(r["f1"] for r in zg0_grid) if zg0_grid else None,
        "target_is_best_zero_gt0_in_grid": bool(
            zg0_grid and max(r["f1"] for r in zg0_grid) <= target_metrics["f1"] + 1e-9
        ),
        "min_f1": min(r["f1"] for r in grid_rows),
        "f1_range": r6(max(r["f1"] for r in grid_rows) - min(r["f1"] for r in grid_rows)),
    }

    # ---- multiplicity context from the original probe ---------------
    multiplicity = {"available": PROBE_JSON.exists()}
    selection = {"available": False}
    if PROBE_JSON.exists():
        with open(PROBE_JSON, "r", encoding="utf-8") as f:
            pj = json.load(f)
        combos = pj["combos"]
        sig_groups = {}
        for c in combos:
            sig_groups.setdefault(tuple(c["pred_counts"]), []).append(c)
        zg0_cfgs = [c for c in combos if c["zero_gt_fp_boxes"] == 0]
        zg0_sigs = [
            cs for sig, cs in sig_groups.items() if cs[0]["zero_gt_fp_boxes"] == 0
        ]
        target_combo = next((c for c in combos if c["id"] == PRIMARY_ID), None)
        target_sig_key = tuple(target_preds)
        zg0_unique_f1 = sorted([cs[0]["f1"] for cs in zg0_sigs], reverse=True)
        all_sigs_sorted = sorted(
            [(cs[0]["f1"], cs[0]["id"], sig) for sig, cs in sig_groups.items()],
            key=lambda x: (-x[0], x[1]),
        )
        rank_all = 1 + sum(1 for f, _, _ in all_sigs_sorted if f > target_metrics["f1"] + 1e-9)
        rank_zero = 1 + sum(1 for f in zg0_unique_f1 if f > target_metrics["f1"] + 1e-9)
        multiplicity.update(
            {
                "original_probe": {
                    "configs_evaluated": len(combos),
                    "unique_prediction_signatures": len(sig_groups),
                    "go3_pass_signatures": len(pj.get("go3_pass_signatures", [])),
                    "zero_gt0_configs": len(zg0_cfgs),
                    "zero_gt0_unique_prediction_signatures": len(zg0_sigs),
                    "zero_gt_le1_configs": sum(
                        1 for c in combos if c["zero_gt_fp_boxes"] <= 1
                    ),
                    "zero_gt0_configs_f1_ge_target": sum(
                        1 for c in zg0_cfgs if c["f1"] >= target_metrics["f1"] - 1e-9
                    ),
                    "zero_gt0_configs_f1_within_0.005_of_target": sum(
                        1 for c in zg0_cfgs if c["f1"] >= target_metrics["f1"] - 0.005 - 1e-9
                    ),
                    "zero_gt0_configs_f1_within_0.01_of_target": sum(
                        1 for c in zg0_cfgs if c["f1"] >= target_metrics["f1"] - 0.01 - 1e-9
                    ),
                    "zero_gt0_configs_f1_within_0.02_of_target": sum(
                        1 for c in zg0_cfgs if c["f1"] >= target_metrics["f1"] - 0.02 - 1e-9
                    ),
                    "zero_gt0_configs_f1_within_0.05_of_target": sum(
                        1 for c in zg0_cfgs if c["f1"] >= target_metrics["f1"] - 0.05 - 1e-9
                    ),
                    "zero_gt0_unique_signatures_f1_within_0.01_of_target": sum(
                        1 for f in zg0_unique_f1 if f >= target_metrics["f1"] - 0.01 - 1e-9
                    ),
                    "target_equivalent_configs": len(sig_groups.get(target_sig_key, [])),
                    "target_rank_among_unique_signatures_by_f1": rank_all,
                    "target_rank_among_zero_gt0_unique_signatures_by_f1": rank_zero,
                    "target_stored_metrics": {
                        "tp": target_combo["tp"],
                        "fp": target_combo["fp"],
                        "fn": target_combo["fn"],
                        "precision": target_combo["precision"],
                        "recall": target_combo["recall"],
                        "f1": target_combo["f1"],
                        "zero_gt_fp_images": target_combo["zero_gt_fp_images"],
                        "zero_gt_fp_boxes": target_combo["zero_gt_fp_boxes"],
                    }
                    if target_combo
                    else None,
                    "search_space_declared": pj.get("search_space", {}),
                },
                "audit_configs": {
                    "core_configs": len(core),
                    "cut_family_rows": sum(len(f["rows"]) for f in cut_stability),
                    "local_30_grid_configs": len(grid_rows),
                    "unique_config_ids_evaluated_in_audit": len(cache),
                },
                "multiple_comparison_note": (
                    "Frozen target was chosen post hoc as the best zeroGT0 F1 "
                    "configuration out of 769 evaluated configurations (121 unique "
                    "prediction vectors) on the same 37 GT245 dev images. ~30 "
                    "supp::V2+tiles3x3 neighborhood combinations were additionally "
                    "inspected for stability (including a new cut=.35). Nominal 95%% "
                    "CIs and LOO ranges do NOT account for this selection/search; "
                    "the target's apparent F1 is optimistically biased. A Bonferroni "
                    "illustration for 121 effective signatures would require "
                    "alpha=%.6f (about %.3f%% two-sided nominal coverage) per interval. "
                    "This audit cannot substitute for evaluation on an untouched "
                    "independent/holdout set."
                    % (0.05 / len(sig_groups), 100.0 * (1.0 - 0.05 / len(sig_groups)))
                ),
            }
        )
        selection = selection_bootstrap(pj, idx_samples, target_preds, gt_list, target_f1)
        selection["available"] = True

    # ---- assemble JSON ------------------------------------------------
    result = {
        "schema": "fusion_robustness_r744.v1",
        "generated_at_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "task": "task-85",
        "title": "Robustness audit of frozen V2+tiles3x3 proposal pool under GT245",
        "scope": (
            "Post-hoc dev robustness audit on the same 37 GT245 numeric images. "
            "Scene-count coarse proxy only: TP=sum(min(gt,pred)), FP/FN from per-image "
            "pred-vs-gt counts; NO bbox GT, NO object matching, NO IoU AP/mAP. "
            "Candidate-pool evidence for the next round / independent validation ONLY; "
            "NOT acceptance, NOT a Go decision, NOT a default/runtime change, NOT "
            "blind/test evidence. No API/model inference; no commit/push."
        ),
        "status": "next_round_candidate_pool_only_not_acceptance",
        "primary_config_id": PRIMARY_ID,
        "alt_highest_f1_config_id": TOP_F1_ID,
        "inputs": {
            "a3_labeling_filled.csv": sha256_file(probe.CSV_GT),
            "a3_bbox_proposals_v2.json": sha256_file(probe.V2_JSON),
            "a3_coco_s_tiled_probe.json": sha256_file(probe.TILED_JSON),
            "v2_tiled_fusion_probe_r744.py": sha256_file(
                SCRIPTS / "v2_tiled_fusion_probe_r744.py"
            ),
            "v2_tiled_fusion_probe_r744.json": sha256_file(PROBE_JSON)
            if PROBE_JSON.exists()
            else None,
            "a3_bbox_proposals_fused_r744.json": sha256_file(FUSED_JSON)
            if FUSED_JSON.exists()
            else None,
            "build_fused_bbox_proposals_r744.py": sha256_file(
                SCRIPTS / "build_fused_bbox_proposals_r744.py"
            ),
        },
        "script": {
            "path": "scripts/fusion_robustness_r744.py",
            "sha256": sha256_file(Path(__file__).resolve()),
        },
        "methodology": {
            "evaluation_order": eval_order,
            "n_images": len(eval_order),
            "gt_total": sum(gt_list),
            "positive_images": sum(1 for g in gt_list if g > 0),
            "zero_gt_images": sum(1 for g in gt_list if g == 0),
            "metrics": "scene-count coarse proxy: TP=sum(min(gt,pred)); FP=sum(max(0,pred-gt)); FN=sum(max(0,gt-pred)); P=TP/pred; R=TP/gt; F1=2TP/(2TP+FP+FN); NOT bbox IoU / mAP",
            "primary_semantics": "supplement: keep all V2 boxes; tile-only pool (tiles3x3 conf>=cut) deduped by conf-desc greedy cross-class NMS at iou; add tile box iff IoU<=iou to EVERY V2 box; cut applies to tile source only when scope=tile_only",
            "bootstrap": {
                "method": "nonparametric by-image paired bootstrap: sample 37 image indices with replacement; aggregate TP/FP/FN on resampled multiset; percentile 95% CI (2.5/97.5, linear interpolation)",
                "resamples": BOOTSTRAP_B,
                "seed": BOOTSTRAP_SEED,
                "rng": "Python random.Random(seed).randrange(37)",
                "paired_deltas": "same resampled image indices for both configs; CI of difference; prob_gt_0 is fraction of resamples with positive delta",
                "caveat": "by-image bootstrap over 37 dev images only; images are not an i.i.d. sample of a deployment population; CI reflects dev-image sampling variability, not selection over configs or label uncertainty",
            },
            "loo": "remove one of the 37 images, recompute aggregate P/R/F1 on the remaining 36; report min/max/range and omitted image",
            "cut_scope_note": "all source confidences >=0.25 (V2 min≈0.2524, tiles3x3 min≈0.2558), so none/.2/.25 are expected to be identical; .3 is the primary cutoff; .35 was newly computed in this audit (not in original probe grid)",
        },
        "validation": {
            "frozen_pool_crosscheck": fused_check,
            "primary_metrics": target_metrics,
            "probe_combo_match": bool(
                fused_check.get("available")
                and fused_check.get("pred_counts_match")
                and fused_check.get("metrics_match")
            ),
        },
        "core_results": core_results,
        "target_per_image": target_per_image,
        "target_fp_contributors_sorted": target_fp_rows,
        "loo": {
            "note": "LOO removes one image at a time; min/max across 37 omissions. Range shows sensitivity to single images, not confidence interval.",
            "results": loo_results,
        },
        "bootstrap": {
            "B": BOOTSTRAP_B,
            "seed": BOOTSTRAP_SEED,
            "ci": "95% percentile (2.5%, 97.5%)",
            "results": bootstrap_results,
            "paired_deltas": paired_deltas,
        },
        "cut_stability": {
            "cutoffs_evaluated": [c if c is not None else "none" for c in cut_values],
            "families": cut_stability,
        },
        "local_grid_30": {
            "definition": "supp::V2+tiles3x3, iou∈{.4,.5,.6}, cut∈{none,.2,.25,.3,.35}, scope∈{tile_only,all} = 30 configured combos (some duplicate pred vectors expected)",
            "summary": grid_summary,
            "rows": grid_rows,
        },
        "multiplicity_and_selection": {
            "multiplicity": multiplicity,
            "selection_diagnostic": selection,
        },
        "limitations": [
            "GT245 chosen/updated on this same dev set; annotations are not an independent blind/holdout; no preregistered selection rule for this fusion config.",
            "Post-hoc selection: target is best zeroGT0 by F1 among 769 configs / 121 unique pred vectors; ~30 local supp::V2+tiles3x3 combos also inspected including new cut=.35. Nominal CIs/LOO do not correct for multiple comparisons.",
            "Scene-count coarse proxy TP=min(gt,pred) has no bbox IoU matching, no class matching, no localization, no AP/mAP; duplicated/misplaced boxes are not penalized when pred<=gt.",
            "zeroGT0 means no predicted box on the 11 zero-GT images only; zeroGT=1 (top F1 alt) differs by one box on #38.",
            "Cut=.2/.25 are no-ops because all source boxes are >=.25; cut=.35 is a new post-hoc sensitivity point, not part of the original search.",
            "Bootstrap by image uses only 37 images (26 positive / 11 zero-GT); CI is wide/discrete and ignores config-selection and annotation uncertainty; OOB and winner's-curse diagnostics are exploratory.",
            "Go3 here is only container subitems (R>=60%, 4-10 bucket R>=50%, zeroGT boxes<=1); it is not a Go decision or acceptance.",
        ],
        "next_round_status": "candidate pool only; freeze as a baseline candidate for independent/holdout evaluation next round; do not change default/runtime; do not cite as Go/acceptance.",
    }
    return result, target_f1


def render_md(res):
    core = res["core_results"]
    prim = core["primary_zeroGT0_bestF1"]
    pm = prim["metrics"]
    v2m = core["v2_only"]["metrics"]
    f3m = core["tiled_full3x3"]["metrics"]
    f2m = core["tiled_full2x2"]["metrics"]
    altm = core["alt_highestF1"]["metrics"]
    scope_all_m = core["alt_zeroGT0_scopeAll"]["metrics"]
    boot = res["bootstrap"]["results"]
    deltas = res["bootstrap"]["paired_deltas"]
    loo = res["loo"]["results"]
    primary_loo = loo["primary_zeroGT0_bestF1"]
    cut_fams = res["cut_stability"]["families"]
    grid = res["local_grid_30"]
    gsum = grid["summary"]
    mult = res["multiplicity_and_selection"]["multiplicity"]
    orig = mult["original_probe"]
    sel = res["multiplicity_and_selection"]["selection_diagnostic"]

    def fp(x, d=2):
        return ("%." + str(d) + "f%%") % (100.0 * x)

    def fpp(x):
        return "%+.2fpp" % (100.0 * x)

    def fci(s, mode="pct", d=2):
        if mode == "pct":
            return "[%s, %s]" % (fp(s["ci95_low"], d), fp(s["ci95_high"], d))
        return "[%.4f, %.4f]" % (s["ci95_low"], s["ci95_high"])

    def fd(s, mode="pct"):
        if mode == "pct":
            return "%s %s (P>0=%.4f)" % (
                fpp(s["mean"]),
                "[%s, %s]" % (fpp(s["ci95_low"]), fpp(s["ci95_high"])),
                s["prob_gt_0"],
            )
        return "%+.4f [%+.4f, %+.4f] (P>0=%.4f)" % (
            s["mean"],
            s["ci95_low"],
            s["ci95_high"],
            s["prob_gt_0"],
        )

    md = []
    md.append("# 融合 proposal 池稳健性审计（GT245；task-85；零 API）")
    md.append("")
    md.append("- 生成时间（UTC）：`%s`" % res["generated_at_utc"])
    md.append("- 作用域：**post-hoc dev 稳健性审计 / 场景计数粗评 / 无 bbox GT / 无 IoU mAP / 非独立 holdout / 非验收 / 不改默认 / 零 API / 零模型推理 / 无 commit push**。")
    md.append("- 状态：**仅下一轮候选池（待独立验证）；不是 Go 决定、不是验收、不是默认 runtime 变更**。")
    md.append("- 评估对象：`%s`（37 数值 GT 图；GT245；26 正图 + 11 零 GT 图）。" % res["primary_config_id"])
    md.append("")
    md.append("## 0. 结论速览")
    md.append("")
    md.append("- **固化校验通过**：`a3_bbox_proposals_fused_r744.json` 与原始探针 `%s` 逐图 pred 向量、指标、evaluation_order 完全一致；37 图 / 221 框（V2 170 + tiles3x3 新增 51），TP/FP/FN=194/27/51，P=%s / R=%s / F1=%.4f，zeroGT=%d图/%d框，anyhit=%d。相对 V2-only：ΔTP +36、ΔFP +15、ΔFN −36、ΔF1 +0.0712；相对 tiled full+3x3：ΔTP +6、ΔFP −11、ΔFN −6。"
            % (
                res["primary_config_id"],
                fp(pm["precision"]),
                fp(pm["recall"]),
                pm["f1"],
                pm["zero_gt_fp_images"],
                pm["zero_gt_fp_boxes"],
                pm["anyhit"],
            )
        )
    md.append("- **Bootstrap by image（B=2000, seed=0；95%% percentile CI）**：主方案 P %s %s，R %s %s，F1 %.4f %s。CI 较宽（37 图、零 GT 图 11 张），单靠这批 dev 图不能把 F1 定得很准。"
              % (fp(pm["precision"]), fci(boot["primary_zeroGT0_bestF1"]["precision"]),
                 fp(pm["recall"]), fci(boot["primary_zeroGT0_bestF1"]["recall"]),
                 pm["f1"], fci(boot["primary_zeroGT0_bestF1"]["f1"], "f1")))
    dv2 = deltas["primary_minus_v2_only"]
    df3 = deltas["primary_minus_tiled_full3x3"]
    df2 = deltas["primary_minus_tiled_full2x2"]
    da = deltas["primary_minus_alt_highestF1"]
    md.append("- **相对 V2-only**：ΔP %s；ΔR %s；ΔF1 %s。召回提升在 95%% CI 下为正（P>0=%.4f），F1 提升的点估计 +0.0648 但 CI 跨 0（P>0=%.4f），不能说已稳健优于 V2。"
              % (fd(dv2["precision"]), fd(dv2["recall"]), fd(dv2["f1"], "raw"), dv2["recall"]["prob_gt_0"], dv2["f1"]["prob_gt_0"]))
    md.append("- **相对 tiled full+3x3**：ΔP %s；ΔR %s；ΔF1 %s。三者 CI 均跨 0，不能宣称主方案显著优于 full+3x3。"
              % (fd(df3["precision"]), fd(df3["recall"]), fd(df3["f1"], "raw")))
    md.append("- **相对 tiled full+2x2**：ΔR %s；ΔF1 %s（ΔP CI 跨 0）。相对 full+2x2 的召回/F1 提升更明确，但仍是同一 dev 集上的重采样 CI。"
              % (fd(df2["recall"]), fd(df2["f1"], "raw")))
    md.append("- **最高 F1 备选** `prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all`：F1 %.4f %s，与主方案 F1 差 %s（几乎不可区分）；它更高 R（%s vs %s）、更低 P（%s vs %s），但零 GT 为 %d图/%d框（#38 上 1 框）而非 0/0。"
              % (altm["f1"], fci(boot["alt_highestF1"]["f1"], "f1"), fd(da["f1"], "raw"),
                 fp(altm["recall"]), fp(pm["recall"]), fp(altm["precision"]), fp(pm["precision"]),
                 altm["zero_gt_fp_images"], altm["zero_gt_fp_boxes"]))
    md.append("- **LOO（去一图）**：主方案 R %.2f%%–%.2f%%（极差 %.2fpp，最低去 %s）；P %.2f%%–%.2f%%（极差 %.2fpp，最低去 %s）；F1 %.4f–%.4f（极差 %.4f，最低去 %s）。单图影响可达数个百分点（R 极差 6.62pp、F1 极差 0.0377，最脆弱是去 #23 / #35 等大图），不能当置信区间。"
              % (100 * primary_loo["recall"]["min"], 100 * primary_loo["recall"]["max"], 100 * primary_loo["recall"]["range"], primary_loo["recall"]["min_omit"],
                 100 * primary_loo["precision"]["min"], 100 * primary_loo["precision"]["max"], 100 * primary_loo["precision"]["range"], primary_loo["precision"]["min_omit"],
                 primary_loo["f1"]["min"], primary_loo["f1"]["max"], primary_loo["f1"]["range"], primary_loo["f1"]["min_omit"]))
    pr_cut_rows = {r["cutoff"]: r for r in cut_fams[0]["rows"]}
    r_none = pr_cut_rows[None]
    r_03 = pr_cut_rows[0.3]
    r_035 = pr_cut_rows[0.35]
    md.append("- **Cut 敏感性（主方案族）**：none/.2/.25 三者完全等价（%d/%d/%d，F1 %.4f，zeroGT=%d/%d）；cut=.3 为 %d/%d/%d，F1 %.4f，zeroGT 0/0；**cut=.35（本次新增点）**为 %d/%d/%d，P %s / R %s / F1 %.4f，zeroGT 仍 0/0。即 .35 更保守但 F1 降 2.55pp、R 降 4.90pp；零 GT0 在 .3–.35 保持，但在 none/.2/.25 有 1 个零 GT 框。"
              % (r_none["tp"], r_none["fp"], r_none["fn"], r_none["f1"], r_none["zero_gt_fp_images"], r_none["zero_gt_fp_boxes"],
                 r_03["tp"], r_03["fp"], r_03["fn"], r_03["f1"],
                 r_035["tp"], r_035["fp"], r_035["fn"], fp(r_035["precision"]), fp(r_035["recall"]), r_035["f1"]))
    md.append("- **搜索/选择偏差警示**：主方案是从 **769 配置 / 121 个等价 pred 向量** 中事后挑出的“zeroGT0 下 F1 最高”，且在 37 张同 dev 图上评估；又在局部 30 组合邻域（含新 cut=.35）里检查稳定性（F1 范围 %.4f–%.4f）。Bootstrap 重采样中按同一规则主方案仅被选中 **%d/%d=%.1f%%**，共 %d 个不同胜者；探索性 winner's-curse 诊断的平均乐观偏差 %+.4f F1。**因此所有 CI/LOO 都未计入选择偏差；只能作为下一轮候选池，不能称 Go/验收。**"
              % (gsum["min_f1"], gsum["max_f1_overall"], sel["target_selected_count"], 2000, 100 * sel["target_selection_rate"], sel["n_distinct_winners"], sel["optimism_boot_minus_original"]["mean"]))
    md.append("")
    md.append("## 1. 输入、复现与口径")
    md.append("")
    md.append("- 脚本：`scripts/build_fused_bbox_proposals_r744.py`（固化框池）+ `scripts/fusion_robustness_r744.py`（本审计）。")
    md.append("- 复现：项目根目录 `python -X utf8 scripts/build_fused_bbox_proposals_r744.py`，再 `python -X utf8 scripts/fusion_robustness_r744.py`；纯 Python 标准库、确定性排序，零 API/零模型推理。")
    md.append("- 输入（sha256 见 JSON `inputs`）：`a3_labeling_filled.csv`（GT245；37 数值行）、`a3_bbox_proposals_v2.json`、`a3_coco_s_tiled_probe.json`、`v2_tiled_fusion_probe_r744.py/.json`、`a3_bbox_proposals_fused_r744.json`。")
    md.append("- **场景计数粗评**：每图只有 pred 数与 GT 容器数；`TP=Σmin(gt,pred)`、`FP=Σmax(0,pred−gt)`、`FN=Σmax(0,gt−pred)`；`P=TP/Σpred`、`R=TP/245`、`F1=2TP/(2TP+FP+FN)`。**没有 bbox GT、没有 IoU 匹配、没有类别匹配、没有 AP/mAP**；正图 pred≤gt 时重复/错位框不被单独惩罚。")
    md.append("- **主方案语义**（按原始探针脚本，不是猜测）：`supp` 先保留全部 V2 框（`scope=tile_only` 下 V2 不参与 cutoff）；`tiles3x3` 源中 `conf≥0.3` 的框组成 tile-only 池，按 conf 降序、跨类贪心 NMS（IoU **> 0.4** 才抑制）去重；对每个存活 tile 框，仅当它与**每一个 V2 框**的 IoU 都 ≤0.4 时才加入。输出 221 框，每框单一来源；`source_box_id` 为 V2 原 `box_id` 或 tiles3x3 原 per-image 列表 1-based 序号。")
    md.append("- **Bootstrap**：按图有放回抽 37 个索引，重复 2000 次（`random.Random(0)`），每次在重采样多重集上重算 TP/FP/FN 与 P/R/F1；报告 2.5/97.5 百分位（线性插值）。配对差用同一组重采样索引。")
    md.append("- **LOO**：依次去掉 37 图中的 1 张，在剩余 36 张上重算聚合 P/R/F1，报告 min/max/极差与去掉的图。")
    md.append("- **Cut**：原始源框 conf 最小值均 ≥0.25（V2≈0.2524、tiles3x3≈0.2558），故 none/.2/.25 等价；`.3` 原探针有点；`.35` 为本次审计新增（原探针网格只到 .3）。")
    md.append("- 校验：`validation.frozen_pool_crosscheck` 全 true，`probe_combo_match=true`；主方案指标与探针一致。")
    md.append("")
    md.append("## 2. 核心对照（含 V2-only、full+2x2、full+3x3、最高 F1 备选）")
    md.append("")
    md.append("| key | 配置 id | TP/FP/FN | P | R | F1 | 零GT 图/框 | ΔP vs V2 | ΔR vs V2 | ΔF1 vs V2 |")
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for key, rec in core.items():
        m = rec["metrics"]
        dp = 100 * (m["precision"] - v2m["precision"])
        dr = 100 * (m["recall"] - v2m["recall"])
        df1 = m["f1"] - v2m["f1"]
        label = "**%s**" % key if key == "primary_zeroGT0_bestF1" else key
        cid = rec["config"]["id"]
        if key == "primary_zeroGT0_bestF1":
            cid = "**`%s`**" % cid
        else:
            cid = "`%s`" % cid
        md.append("| %s | %s | %d/%d/%d | %s | %s | %.4f | %d/%d | %+.2fpp | %+.2fpp | %+.4f |"
                  % (label, cid, m["tp"], m["fp"], m["fn"], fp(m["precision"]), fp(m["recall"]), m["f1"],
                     m["zero_gt_fp_images"], m["zero_gt_fp_boxes"], dp, dr, df1))
    md.append("")
    md.append("- 主方案相对 V2-only：TP +36 / FP +15 / FN −36；相对 tiled full+3x3：TP +6 / FP −11 / FN −6，并把 full+3x3 在 #38 的 1 框压到 0；相对 tiled full+2x2：TP +31 / FP −3 / FN −31。")
    md.append("- `alt_zeroGT0_scopeAll`（同族 scope=all, cut=.3）：%d/%d/%d，P %s / R %s / F1 %.4f，zeroGT0/0；它更偏 P，是零GT0 的次优折中。`alt_prio_V2first_cut03`：%d/%d/%d，F1 %.4f（与主方案同 R，FP 多 1）。"
              % (scope_all_m["tp"], scope_all_m["fp"], scope_all_m["fn"], fp(scope_all_m["precision"]), fp(scope_all_m["recall"]), scope_all_m["f1"],
                 core["alt_prio_V2first_cut03"]["metrics"]["tp"], core["alt_prio_V2first_cut03"]["metrics"]["fp"], core["alt_prio_V2first_cut03"]["metrics"]["fn"], core["alt_prio_V2first_cut03"]["metrics"]["f1"]))
    md.append("")
    md.append("## 3. 逐图 TP / FP / zeroGT 贡献（主方案；Δ = 主方案 − 基线）")
    md.append("")
    md.append("| # | gtC | 目标 pred | 目标 TP/FP/FN | 目标零GT框 | V2 pred (ΔTP/ΔFP) | full+2x2 pred (ΔTP/ΔFP) | full+3x3 pred (ΔTP/ΔFP) | 最高F1 pred (ΔTP/ΔFP) |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["target_per_image"]:
        dv = r["delta_vs"]["v2_only"]
        d2 = r["delta_vs"]["tiled_full2x2"]
        d3 = r["delta_vs"]["tiled_full3x3"]
        dalt = r["delta_vs"]["alt_highestF1"]
        md.append("| %s | %d | %d | %d/%d/%d | %d | %d (%+d/%+d) | %d (%+d/%+d) | %d (%+d/%+d) | %d (%+d/%+d) |"
                  % (r["contact_index"], r["gtC"], r["pred_target"], r["tp"], r["fp"], r["fn"], r["zero_gt_fp_boxes"],
                     dv["baseline_pred"], dv["delta_tp"], dv["delta_fp"],
                     d2["baseline_pred"], d2["delta_tp"], d2["delta_fp"],
                     d3["baseline_pred"], d3["delta_tp"], d3["delta_fp"],
                     dalt["baseline_pred"], dalt["delta_tp"], dalt["delta_fp"]))
    md.append("")
    fp_rows = res["target_fp_contributors_sorted"]
    md.append("- **主方案 27 个 FP 分布在 %d 张正图**：%s；11 张零 GT 图全部 0 框。"
              % (len(fp_rows), "、".join("%s FP%d（gt%d→pred%d）" % (r["contact_index"], r["fp"], r["gtC"], r["pred_target"]) for r in fp_rows)))
    gains = sorted(
        [
            (r["delta_vs"]["v2_only"]["delta_tp"], r["delta_vs"]["v2_only"]["delta_fp"], r["contact_index"])
            for r in res["target_per_image"]
            if r["delta_vs"]["v2_only"]["delta_tp"] != 0 or r["delta_vs"]["v2_only"]["delta_fp"] != 0
        ],
        reverse=True,
    )
    md.append("- **相对 V2 的全部逐图变化（ΔTP/ΔFP）**：%s；合计 ΔTP +36、ΔFP +15。增量主要是 #35（+22 TP，0 FP）与 #23（+7 TP，+2 FP）；#22 +4 TP；#16 增 1 TP 但 +5 FP。"
              % ("；".join("%s %+d/%+d" % (ci, dt, df) for dt, df, ci in gains)))
    md.append("- zeroGT 图（%s）主方案全为 0 框；相对 V2 无新增零 GT 框。最高 F1 备选在 #38 有 1 框（zeroGT=1/1），主方案把它压回 0。"
              % "、".join(r["contact_index"] for r in res["target_per_image"] if r["is_zero_gt"]))
    md.append("")
    md.append("## 4. 留一图（LOO）敏感性")
    md.append("")
    md.append("| key | R: full → LOO [min,max] | P: full → LOO [min,max] | F1: full → LOO [min,max] | F1 最低去图 |")
    md.append("|---|---|---|---|---|")
    for key, l in loo.items():
        md.append("| %s | %s → [%s, %s] | %s → [%s, %s] | %.4f → [%.4f, %.4f] | %s |"
                  % (key, fp(l["full"]["recall"]), fp(l["recall"]["min"]), fp(l["recall"]["max"]),
                     fp(l["full"]["precision"]), fp(l["precision"]["min"]), fp(l["precision"]["max"]),
                     l["full"]["f1"], l["f1"]["min"], l["f1"]["max"], l["f1"]["min_omit"]))
    md.append("")
    md.append("- 主方案：R 极差 %.2fpp（去 #23 最低，去 #35 最高）；P 极差 %.2fpp（去 #35 最低，去 #26 最高）；F1 极差 %.4f（去 #23 最低 %.4f，去 #36 最高 %.4f）。"
              % (100 * primary_loo["recall"]["range"], 100 * primary_loo["precision"]["range"],
                 primary_loo["f1"]["range"], primary_loo["f1"]["min"], primary_loo["f1"]["max"]))
    md.append("- #23（gt37, 主 pred39）与 #35（gt55, 主 pred38）这两个大图对 R/F1 影响最大；#35 也是相对 full+3x3 / 最高 F1 备选少召回的主要来源（主方案 38 vs full+3x3 45 vs 最高 F1 46）。LOO 说明单张图即可使 F1 波动 ±约 0.01–0.03，不是统计置信区间。")
    md.append("")
    md.append("## 5. Bootstrap by image（B=2000，seed=0，95% percentile CI）")
    md.append("")
    md.append("| key | P（full） | P 95% CI | R（full） | R 95% CI | F1（full） | F1 95% CI |")
    md.append("|---|---:|---|---:|---|---:|---|")
    for key, br in boot.items():
        m = core[key]["metrics"]
        md.append("| %s | %s | %s | %s | %s | %.4f | %s |"
                  % (key, fp(m["precision"]), fci(br["precision"]), fp(m["recall"]), fci(br["recall"]), m["f1"], fci(br["f1"], "f1")))
    md.append("")
    md.append("- 主方案 F1 的 95%% CI 为 [%.4f, %.4f]（均值 %.4f）；R CI [%s, %s]，P CI [%s, %s]。区间宽反映 37 图 + 26 正图的小样本；零 GT 约束只约束 11 张图。"
              % (boot["primary_zeroGT0_bestF1"]["f1"]["ci95_low"], boot["primary_zeroGT0_bestF1"]["f1"]["ci95_high"], boot["primary_zeroGT0_bestF1"]["f1"]["mean"],
                 fp(boot["primary_zeroGT0_bestF1"]["recall"]["ci95_low"]), fp(boot["primary_zeroGT0_bestF1"]["recall"]["ci95_high"]),
                 fp(boot["primary_zeroGT0_bestF1"]["precision"]["ci95_low"]), fp(boot["primary_zeroGT0_bestF1"]["precision"]["ci95_high"])))
    md.append("- 主方案与最高 F1 备选 F1 CI 几乎重合；两者取舍是 P/R 权衡（ΔF1 %s）。"
              % fd(da["f1"], "raw"))
    md.append("")
    md.append("### 5.1 配对 bootstrap 差（A − B；同一组按图重采样索引）")
    md.append("")
    md.append("| 对比 | ΔP（mean [95%CI], P>0） | ΔR（mean [95%CI], P>0） | ΔF1（mean [95%CI], P>0） |")
    md.append("|---|---|---|---|")
    pair_labels = {
        "primary_minus_v2_only": "主方案 − V2-only",
        "primary_minus_tiled_full3x3": "主方案 − tiled full+3x3",
        "primary_minus_tiled_full2x2": "主方案 − tiled full+2x2",
        "primary_minus_alt_highestF1": "主方案 − 最高F1备选",
        "alt_highestF1_minus_v2_only": "最高F1备选 − V2-only",
        "alt_zeroGT0_scopeAll_minus_primary": "scope=all 零GT0备选 − 主方案",
    }
    for pname, d in deltas.items():
        md.append("| %s | %s | %s | %s |"
                  % (pair_labels.get(pname, pname), fd(d["precision"]), fd(d["recall"]), fd(d["f1"], "raw")))
    md.append("")
    md.append("- 读法：主方案 R 相对 V2 的 95%% CI 为正（P>0=%.4f）；但主方案 F1 相对 V2 的 CI 跨 0（P>0=%.4f）。相对 full+3x3 三项差 CI 全部跨 0。相对 full+2x2 的 R/F1 CI 为正（P>0=%.4f / %.4f）。与最高 F1 备选相比：主方案 P 更高、R 更低，F1 不可区分（P>0=%.4f）。"
              % (dv2["recall"]["prob_gt_0"], dv2["f1"]["prob_gt_0"], df2["recall"]["prob_gt_0"], df2["f1"]["prob_gt_0"], da["f1"]["prob_gt_0"]))
    md.append("- 以上均为**名义**配对 bootstrap 区间：未校正“从 769 配置/121 向量中挑最好”的选择偏差，也未覆盖 GT 标注噪声。")
    md.append("")
    md.append("## 6. Cut 阈值稳定性（.2/.25/.3/.35 + none 参照）与局部 30 组合")
    md.append("")
    md.append("| 族 | cut | TP/FP/FN | P | R | F1 | 零GT 图/框 | Δpred vs none |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for fam in cut_fams:
        for r in fam["rows"]:
            cut = "none" if r["cutoff"] is None else str(r["cutoff"])
            fam_disp = fam["family"] + (" (主方案)" if fam["family"] == "primary_family_tile_only" else "")
            cut_disp = ("**%s**" % cut) if (fam["family"] == "primary_family_tile_only" and r["cutoff"] == 0.3) else cut
            md.append("| %s | %s | %d/%d/%d | %s | %s | %.4f | %d/%d | %+d |"
                      % (fam_disp, cut_disp, r["tp"], r["fp"], r["fn"],
                         fp(r["precision"]), fp(r["recall"]), r["f1"], r["zero_gt_fp_images"], r["zero_gt_fp_boxes"], r["delta_pred_vs_none"]))
    md.append("")
    md.append("- none/.2/.25 完全等价（无源框 conf<0.25）；cut=.3 相对 none 删去 27 框（TP 206→194 少 12、FP 42→27 少 15；含零GT #38 的 1 框）；cut=.35 再删 15 框（TP 194→182 少 12、FP 27→24 少 3），F1 从 .8326 降至 .8071，zeroGT 仍 0/0。")
    md.append("- 最高 F1 族（prio scope=all）：none/.2/.25 F1 %.4f（zeroGT1/1）→ cut=.3 F1 %.4f（零GT0/0）→ cut=.35 F1 %.4f（零GT0/0）；同族 scope=all：none F1 %.4f（1/1）→ .3 %.4f（0/0）→ .35 %.4f（0/0）。sym full+tiles3x3：none %.4f（1/1）→ .3 %.4f（0/0）→ .35 %.4f（0/0）。"
              % (
                  cut_fams[2]["rows"][0]["f1"], cut_fams[2]["rows"][3]["f1"], cut_fams[2]["rows"][4]["f1"],
                  cut_fams[1]["rows"][0]["f1"], cut_fams[1]["rows"][3]["f1"], cut_fams[1]["rows"][4]["f1"],
                  cut_fams[3]["rows"][0]["f1"], cut_fams[3]["rows"][3]["f1"], cut_fams[3]["rows"][4]["f1"],
              ))
    md.append("- 结论：**零GT0 的代价对 cut 敏感**：主方案族在 none/.2/.25 时 F1 更高 .8357 但零 GT 非 0；cut=.3 是 zeroGT0 最优折中；cut=.35 更保守但 F1 掉到 .8071（略高于 full+3x3 的 .7983，低于主方案 cut=.3 的 .8326）。**cut 选择本身是 post-hoc 调参**；.35 为本轮新增点，不能当作独立验证。")
    md.append("- 另外 `.3` 的“零GT0”很脆弱：它把 #38 的 1 个零 GT 框删掉（原始探针报告唯一命中零 GT 框的图是 #38），同时删掉其它 26 框（12 TP + 14 FP）；而高 GT 图 #35 在 cut=.3 下 recall 只有 38/55=69.1%%，严格 cut=.35 进一步伤召回。"
              % ())
    md.append("")
    md.append("### 6.1 supp::V2+tiles3x3 局部 30 组合网格（iou ∈{.4,.5,.6} × cut ∈{none,.2,.25,.3,.35} × scope ∈{tile_only,all}）")
    md.append("")
    md.append("每个单元格：`F1 (FP, zeroGT框)`。")
    md.append("")
    md.append("| scope | iou | none | .2 | .25 | .3 | .35 |")
    md.append("|---|---:|---|---|---|---|---|")
    lookup = {(r["cutoff_scope"], r["iou"], r["cutoff"]): r for r in grid["rows"]}
    for scope in ("tile_only", "all"):
        for iou in (0.4, 0.5, 0.6):
            cells = []
            for cut in (None, 0.2, 0.25, 0.3, 0.35):
                r = lookup[(scope, iou, cut)]
                cells.append("%.4f (FP%d,zg%d)" % (r["f1"], r["fp"], r["zero_gt_fp_boxes"]))
            md.append("| %s | %.1f | %s |" % (scope, iou, " | ".join(cells)))
    md.append("")
    mn = min(grid["rows"], key=lambda r: r["f1"])
    mx = max(grid["rows"], key=lambda r: r["f1"])
    md.append("- 30 配置（15 个不同指标向量）：F1 范围 %.4f–%.4f（极差 %.4f）；zeroGT0 组合 %d 个，其中 F1 ≥ 主方案者 %d 个；zeroGT0 最大 F1 = %.4f（主方案）。整体最高 F1 %.4f 来自未过滤的 `%s`（zeroGT1/1，不可作为 zeroGT0 候选）。最低 F1 %.4f 来自 `%s`。"
              % (gsum["min_f1"], gsum["max_f1_overall"], gsum["f1_range"], gsum["zero_gt0_configs"], gsum["zero_gt0_configs_f1_ge_target"], gsum["max_f1_zero_gt0"], gsum["max_f1_overall"], mx["config_id"], mn["f1"], mn["config_id"]))
    md.append("- 网格内 `supp::V2+tiles3x3` 的 iou×cut 邻域也说明：同一 zeroGT0 约束下 cut=.3/.35 是仅有的零GT0 设置；`all` 相对 `tile_only` 还会删 V2 中 conf<cut 的框（V2 最低 conf≈0.2524，cut=.3 时 22 个 V2 框被删，故两者不同；.35 时更多）。")
    md.append("")
    md.append("## 7. 多重比较 / post-hoc 选择 / winner's-curse 诊断")
    md.append("")
    md.append("- **原始搜索空间**：`configs_evaluated=%d`，按逐图 pred 向量去重 `unique_prediction_signatures=%d`；其中 zeroGT0 配置 **%d** 个（唯一向量 **%d** 个），Go3 通过签名 %d 个。主方案的等价配置数 `%d`（即该 pred 向量唯一），在全部唯一签名中 F1 排第 **%d**，在 zeroGT0 唯一签名中排第 **%d**（即 zeroGT0_maxF1）。"
              % (orig["configs_evaluated"], orig["unique_prediction_signatures"], orig["zero_gt0_configs"], orig["zero_gt0_unique_prediction_signatures"], orig["go3_pass_signatures"], orig["target_equivalent_configs"], orig["target_rank_among_unique_signatures_by_f1"], orig["target_rank_among_zero_gt0_unique_signatures_by_f1"]))
    md.append("- **靠近最优的配置很多**：zeroGT0 配置中 F1 距主方案 ≤.005 有 **%d** 个、≤.01 有 **%d** 个、≤.02 有 **%d** 个、≤.05 有 **%d** 个；唯一签名中 ≤.01 有 **%d** 个。也就是说，主方案与若干近邻在样本内只差千分位 F1，单看“最高 F1”并不能稳定区分它们。"
              % (orig["zero_gt0_configs_f1_within_0.005_of_target"], orig["zero_gt0_configs_f1_within_0.01_of_target"], orig["zero_gt0_configs_f1_within_0.02_of_target"], orig["zero_gt0_configs_f1_within_0.05_of_target"], orig["zero_gt0_unique_signatures_f1_within_0.01_of_target"]))
    md.append("- **本次审计检查了 %d 个唯一配置 id**（10 核心对照 + 4×5 cut 族行 + 30 局部网格；重叠去重后）；另有原探针 769 配置/121 向量、~30 局部邻域组合的搜索背景。名义 95%% CI/LOO 都**没有**做多重比较校正；对 121 个有效签名做 Bonferroni 图示，需要约 α/121=%.6f（双侧约 %.3f%% 名义覆盖）才控制族错误率。这只是数量级警示，不是正式校正推断。"
              % (mult["audit_configs"]["unique_config_ids_evaluated_in_audit"], 0.05 / orig["unique_prediction_signatures"], 100 * (1 - 0.05 / orig["unique_prediction_signatures"])))
    md.append("- **探索性 winner's-curse bootstrap（同一 2000 次按图重采样）**：每次在 121 个唯一 pred 向量中按原规则选“zeroGT0 下 F1 最大”的配置：")
    md.append("  - 主方案被选中 **%d/%d = %.1f%%**；共出现 %d 个不同胜者。选择频率前列：%s。"
              % (sel["target_selected_count"], 2000, 100 * sel["target_selection_rate"], sel["n_distinct_winners"],
                 "；".join("%s %.1f%%" % (w["id"], 100 * w["selection_rate"]) for w in sel["selection_frequency_top"][:5])))
    md.append("  - Bootstrap 最大 zeroGT0 F1 均值 **%.4f**，而被选中胜者在原始 37 图上的 F1 均值 **%.4f**（中位 %.4f）；乐观偏差（boot 最优 − 原样本）均值 **%+.4f**，95%% 区间 [%+.4f, %+.4f]，中位 %+.4f。"
              % (sel["bootstrap_best_zero_gt0_f1"]["mean"], sel["selected_winner_original_f1"]["mean"], sel["selected_winner_original_f1"]["median"],
                 sel["optimism_boot_minus_original"]["mean"], sel["optimism_boot_minus_original"]["ci95_low"], sel["optimism_boot_minus_original"]["ci95_high"], sel["optimism_boot_minus_original"]["median"]))
    md.append("  - 有 **%.1f%%** 的重采样中，选出的胜者其原始全样本 F1 低于主方案（说明“谁最好”在重采样下不稳定）。"
              % (100 * sel["frac_selected_winners_with_original_f1_below_target"]))
    md.append("  - Out-of-bag（每次重采样未抽到的约 %.1f 张图；仅探索）：均 P **%s** / R **%s** / F1 **%.4f**（F1 95%% 区间 [%.4f, %.4f]）；OOB 零GT0 比例 **%.1f%%**。OOB 均值比原样本 F1 低约 %.3f，且 zeroGT0 在 OOB 上不总保持——该诊断说明“zeroGT0 + 最高 F1”选择在小样本下有明显乐观偏差/不稳定，不是正式泛化估计。"
              % (sel["out_of_bag"]["mean_oob_images"], fp(sel["out_of_bag"]["precision"]["mean"]), fp(sel["out_of_bag"]["recall"]["mean"]), sel["out_of_bag"]["f1"]["mean"],
                 sel["out_of_bag"]["f1"]["ci95_low"], sel["out_of_bag"]["f1"]["ci95_high"], 100 * sel["out_of_bag"]["frac_oob_zero_gt0"],
                 pm["f1"] - sel["out_of_bag"]["f1"]["mean"]))
    md.append("  - 以上 winner's-curse/OOB 仅为探索性诊断，不是预注册分析，也不是置信区间或验收证据。")
    md.append("- **关键告警**：1）GT245 是同一 dev 集上的标注（含本轮更新 #25/#36 的 GT=7 等），不是独立 blind/holdout；2）目标由 GT 指导后验选出，选择偏差未计入任何区间；3）~30 局部组合 + 769 原搜索 → 多重比较；4）TP=min(gt,pred) 只是场景计数粗评，无 bbox IoU/类匹配/AP/mAP；5）场景计数下零 GT0 只保证 11 张零 GT 图无框，不代表零误报率或对象级精度。")
    md.append("")
    md.append("## 8. 限制与下一轮状态（必读）")
    md.append("")
    for item in res["limitations"]:
        md.append("- %s" % item)
    md.append("- **状态**：本报告与 `a3_bbox_proposals_fused_r744.json` **仅作为下一轮候选池 / 待独立验证**；不改变默认 runtime，不宣称 Go/验收，不作为盲测或独立测试证据。建议下一轮在未参与选参的 holdout/独立图集上，与 V2-only、tiled full+3x3、full+2x2、最高 F1 备选与 scope=all 零GT0 备选平行重评；同时保留 bbox GT 做对象级 IoU/AP 评估后再讨论是否采用。")
    md.append("")
    md.append("## 9. 文件")
    md.append("")
    md.append("- `scripts/build_fused_bbox_proposals_r744.py`（固化脚本；输出 37 图逐框 proposal 池）")
    md.append("- `scripts/fusion_robustness_r744.py`（本审计脚本；输出 JSON+MD）")
    md.append("- `reports/fusion/a3_bbox_proposals_fused_r744.json`（37 图 221 框；box_id/cls/conf/xyxy/sources/source_box_id；validation）")
    md.append("- `reports/fusion/fusion_robustness_r744.json`（all metrics/CI/LOO/cut/grid/selection diagnostics）")
    md.append("- `reports/fusion/fusion_robustness_r744.md`（本报告）")
    md.append("")
    return "\n".join(md)


if __name__ == "__main__":
    res, target_f1 = build_all()
    OUT_JSON.write_text(
        json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    OUT_MD.write_text(render_md(res) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON)
    print("wrote", OUT_MD)
    print("primary f1", target_f1)

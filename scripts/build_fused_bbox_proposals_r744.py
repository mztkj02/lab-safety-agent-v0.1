#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Freeze the best zero-GT-FP fused proposal pool (task-85, zero API).

Recreates exactly one configuration from the post-hoc probe
``scripts/v2_tiled_fusion_probe_r744.py``:

    supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only

Semantics (from the probe script/report, not guessed):
  * all V2 boxes are kept unconditionally;
  * tiles3x3 boxes with conf >= 0.3 are merged into a tile-only pool and
    deduplicated by conf-desc greedy NMS at cross-class IoU 0.4
    (suppress iff IoU > 0.4);
  * a surviving tile box is added iff its IoU with EVERY V2 box is <= 0.4.

Scope = tile_only means the 0.3 confidence cutoff applies to the tile source
only; V2 is not filtered.  The fused boxes are proposals only: one box has one
source (no boxes are rewritten or merged).

Output: reports/fusion/a3_bbox_proposals_fused_r744.json

This is a post-hoc dev candidate pool for the next round / independent
holdout only. It is not acceptance, not a default change, not a detector
evaluation (no bbox GT, no IoU-matched AP/mAP; TP=min(gt,pred) scene-count
proxy only). No model inference, no commit/push.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
FUSION = ROOT / "reports" / "fusion"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import v2_tiled_fusion_probe_r744 as probe  # noqa: E402

OUT_JSON = FUSION / "a3_bbox_proposals_fused_r744.json"
PROBE_JSON = FUSION / "v2_tiled_fusion_probe_r744.json"

CONFIG_ID = "supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only"
CONFIG = {
    "id": CONFIG_ID,
    "mode": "supplement",
    # NOTE: in the probe's supplement semantics, cfg["sources"] is the TILE
    # pool only; V2 is always handled separately and kept unconditionally.
    "sources": ("tiles3x3",),
    "iou": 0.4,
    "cutoff": 0.3,
    "cutoff_scope": "tile_only",
}

EXPECTED = {
    "n_images": 37,
    "gt_total": 245,
    "pred_total": 221,
    "tp": 194,
    "fp": 27,
    "fn": 51,
    "precision": 0.877828,
    "recall": 0.791837,
    "f1": 0.832618,
    "zero_gt_fp_images": 0,
    "zero_gt_fp_boxes": 0,
    "anyhit": 23,
    "v2_boxes_kept": 170,
    "tiles3x3_boxes_added": 51,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build():
    rows, gt, v2, tiled = probe.load_inputs()
    per_image = probe.build_per_image(rows, gt, v2, tiled)
    eval_order = [r["contact_index"] for r in rows if r["contact_index"] in gt]
    vmap = {x["contact_index"]: x for x in v2["per_image"]}

    out_images = []
    pred_counts = []
    gt_list = []
    source_counts = {"V2": 0, "tiles3x3": 0}

    for ci in eval_order:
        kept = probe.boxes_for_config(per_image, ci, CONFIG)
        boxes = []
        for j, b in enumerate(kept, 1):
            src = b["source"]
            assert src in ("V2", "tiles3x3"), src
            if src == "V2":
                # original V2 box_id (1-based, sequential per image)
                source_box_id = int(vmap[ci]["proposals"][b["idx"]]["box_id"])
            else:
                # tiles3x3 input has no box_id; record 1-based index in its
                # original per-image box list for exact traceability.
                source_box_id = int(b["idx"]) + 1
            boxes.append(
                {
                    "box_id": j,
                    "cls": b.get("cls"),
                    "conf": float(b["conf"]),
                    "xyxy": [float(v) for v in b["xyxy"]],
                    "sources": [src],
                    "source_box_id": source_box_id,
                }
            )
            source_counts[src] += 1

        g = int(per_image[ci]["gt"])
        p = len(boxes)
        pred_counts.append(p)
        gt_list.append(g)
        out_images.append(
            {
                "contact_index": ci,
                "image": per_image[ci]["image"],
                "gtC": g,
                "n_boxes": p,
                "tp": min(g, p),
                "fp": max(0, p - g),
                "fn": max(0, g - p),
                "zero_gt_fp_boxes": p if g == 0 else 0,
                "boxes": boxes,
            }
        )

    metrics = probe.compute_metrics(pred_counts, gt_list)
    actual = {
        "n_images": len(out_images),
        "gt_total": metrics["gt"],
        "pred_total": metrics["pred"],
        "tp": metrics["tp"],
        "fp": metrics["fp"],
        "fn": metrics["fn"],
        "precision": metrics["precision"],
        "recall": metrics["recall"],
        "f1": metrics["f1"],
        "zero_gt_fp_images": metrics["zero_gt_fp_images"],
        "zero_gt_fp_boxes": metrics["zero_gt_fp_boxes"],
        "anyhit": metrics["anyhit"],
        "v2_boxes_kept": source_counts["V2"],
        "tiles3x3_boxes_added": source_counts["tiles3x3"],
    }

    # Cross-check against the frozen probe result (same pred vector).
    probe_check = {"available": PROBE_JSON.exists()}
    if PROBE_JSON.exists():
        with open(PROBE_JSON, "r", encoding="utf-8") as f:
            pj = json.load(f)
        combo = next((c for c in pj.get("combos", []) if c.get("id") == CONFIG_ID), None)
        probe_check.update(
            {
                "combo_id": CONFIG_ID,
                "combo_found": combo is not None,
                "pred_counts_match": bool(combo is not None and combo.get("pred_counts") == pred_counts),
                "metrics_match": bool(
                    combo is not None
                    and int(combo.get("tp", -1)) == int(metrics["tp"])
                    and int(combo.get("fp", -1)) == int(metrics["fp"])
                    and int(combo.get("fn", -1)) == int(metrics["fn"])
                    and int(combo.get("pred_total", -1)) == int(metrics["pred"])
                    and int(combo.get("zero_gt_fp_images", -1)) == metrics["zero_gt_fp_images"]
                    and int(combo.get("zero_gt_fp_boxes", -1)) == metrics["zero_gt_fp_boxes"]
                ),
                "evaluation_order_match": bool(
                    pj.get("evaluation_order") == eval_order
                ),
                "probe_sha256": sha256_file(PROBE_JSON),
            }
        )
    probe_ok = bool(
        probe_check.get("combo_found")
        and probe_check.get("pred_counts_match")
        and probe_check.get("metrics_match")
        and probe_check.get("evaluation_order_match")
    )

    checks = []
    for k in EXPECTED:
        e, a = EXPECTED[k], actual[k]
        ok = abs(a - e) < 1e-9 if isinstance(e, float) else a == e
        checks.append({"name": k, "expected": e, "actual": a, "ok": bool(ok)})
    all_match = all(c["ok"] for c in checks) and probe_ok

    inputs = {
        "a3_labeling_filled.csv": sha256_file(probe.CSV_GT),
        "a3_bbox_proposals_v2.json": sha256_file(probe.V2_JSON),
        "a3_coco_s_tiled_probe.json": sha256_file(probe.TILED_JSON),
        "v2_tiled_fusion_probe_r744.py": sha256_file(SCRIPTS / "v2_tiled_fusion_probe_r744.py"),
        "v2_tiled_fusion_probe_r744.json": sha256_file(PROBE_JSON) if PROBE_JSON.exists() else None,
    }

    result = {
        "schema": "a3_bbox_proposals_fused_r744.v1",
        "generated_at_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "title": "Fused V2 + tiles3x3 proposal pool under GT245 (best zero-GT-FP probe config)",
        "scope": (
            "post-hoc dev candidate proposal pool ONLY for the next round / independent "
            "validation; NOT acceptance, NOT a default change, NOT blind/test evidence; "
            "existing per-image boxes only, no model inference; no bbox GT, no IoU-matched "
            "object-level precision/AP/mAP; scene-count coarse proxy TP=min(gt,pred) only."
        ),
        "status": "next_round_candidate_pool_only_not_acceptance",
        "config": {
            "id": CONFIG_ID,
            "mode": "supplement",
            "tile_pool_sources": list(CONFIG["sources"]),
            "fused_sources": ["V2", "tiles3x3"],
            "iou": CONFIG["iou"],
            "cutoff": CONFIG["cutoff"],
            "cutoff_scope": CONFIG["cutoff_scope"],
            "semantics": (
                "all V2 boxes kept unconditionally (scope=tile_only does not filter V2); "
                "tiles3x3 boxes with conf>=0.3 pooled and deduped by conf-desc greedy NMS "
                "(cross-class, suppress iff IoU>0.4); tile box added iff IoU<=0.4 to every V2 box"
            ),
        },
        "source_box_id_note": (
            "V2: original box_id in a3_bbox_proposals_v2.json. "
            "tiled3x3: 1-based index in the original per-image tiles3x3 box list "
            "(a3_coco_s_tiled_probe.json summary.configs.tiles3x3.per_image_boxes[image])."
        ),
        "inputs": inputs,
        "script": {
            "path": "scripts/build_fused_bbox_proposals_r744.py",
            "sha256": sha256_file(Path(__file__).resolve()),
        },
        "summary": {
            "n_images": len(out_images),
            "gt_total": metrics["gt"],
            "pred_total": metrics["pred"],
            "total_boxes": metrics["pred"],
            "tp": metrics["tp"],
            "fp": metrics["fp"],
            "fn": metrics["fn"],
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1": metrics["f1"],
            "anyhit": metrics["anyhit"],
            "positive_images": metrics["positive_images"],
            "zero_gt_images": metrics["zero_gt_images"],
            "zero_gt_fp_images": metrics["zero_gt_fp_images"],
            "zero_gt_fp_boxes": metrics["zero_gt_fp_boxes"],
            "source_counts": source_counts,
            "buckets": metrics["buckets"],
            "go3_container_subitems": metrics["go3"],
            "go3_note": "container subitems only; not a Go/acceptance decision.",
        },
        "validation": {
            "all_match": bool(all_match),
            "checks": checks,
            "probe_crosscheck": probe_check,
        },
        "per_image": out_images,
    }
    return result, pred_counts


def main():
    result, pred_counts = build()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    s = result["summary"]
    v = result["validation"]
    print("wrote", OUT_JSON)
    print(
        "n=%d gt=%d boxes=%d TP=%d FP=%d FN=%d P=%.6f R=%.6f F1=%.6f zeroGT=%d/%d anyhit=%d sources=%s"
        % (
            s["n_images"],
            s["gt_total"],
            s["total_boxes"],
            s["tp"],
            s["fp"],
            s["fn"],
            s["precision"],
            s["recall"],
            s["f1"],
            s["zero_gt_fp_images"],
            s["zero_gt_fp_boxes"],
            s["anyhit"],
            s["source_counts"],
        )
    )
    print("validation.all_match =", v["all_match"], "probe_crosscheck =", v["probe_crosscheck"])
    print("pred_counts =", pred_counts)
    if not v["all_match"]:
        raise SystemExit("validation failed")


if __name__ == "__main__":
    main()

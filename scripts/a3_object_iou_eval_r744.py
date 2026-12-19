#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A3 object-level IoU proxy evaluation (r744 / task-81).

Zero-inference, zero-API post-hoc dev diagnostic on saved boxes only:

  GT boxes   = 36 human-confirmed boxes in reports/fusion/a3_object_gt_v1.json
               (12 reviewed images; 11 of them carry >=1 confirmed box; #37 carries 0)
  Pred boxes = saved per-image detector boxes from:
               * a3_coco_s_imgsz_probe.json  (COCO-s @640/960/1280)
               * a3_coco_s_tiled_probe.json  (tiled full / tiles2x2 / tiles3x3; unions reconstructed
                                              from saved per_image_boxes with greedy cross-class NMS IoU 0.5,
                                              exactly as documented by the probe)
               * a3_bbox_proposals_v2.json   (V2 proposals; CIRCULAR: GT boxes are accepted V2 proposals)
               * a3_coco_s_multiscale_union_probe.json (combos reconstructed from saved imgsz boxes)
               * two exploratory V2-union-tiled sets (explicitly non-independent)
  Matching   = per image, greedy one-to-one, class-agnostic, predictions sorted by conf descending,
               a prediction is TP iff its best IoU against an *unmatched* confirmed GT box is >= 0.5.
               Unmatched predictions are FP (cross-class duplicates of an already matched GT count FP);
               unmatched confirmed GT boxes are FN.
  Missing    = 15 human-reported "missing" objects have NO box and are NOT in the IoU GT. Primary
               metrics use the 36 confirmed boxes only. Supplementary count-inclusive sensitivity
               treats the 15 as unlocalized FN (denominator 36+15=51).
  AP50       = single-class AP at IoU 0.5, COCO-style 101-point interpolation (also all-point reported).
               Not COCO mAP over 80 classes; "mAP50" == AP50 here.

This is a TINY, NON-INDEPENDENT, POST-HOC DEV diagnostic. It is NOT acceptance evidence and
must never be used to claim an independent mAP >= 90 or a Go decision. V2's high score is
self-consistency by construction (GT boxes ARE V2 proposals accepted by the human reviewer).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FUSION = ROOT / "reports" / "fusion"
SCRIPTS = ROOT / "scripts"

OUT_JSON = FUSION / "a3_object_iou_eval_r744.json"
OUT_MD = FUSION / "a3_object_iou_eval_r744.md"

SCHEMA = "a3-object-iou-eval-r744"
ROUND = "r744"
VERSION = "a3-object-iou-eval-v1"
IOU_THR = 0.5
NMS_IOU = 0.5  # probe-side saved-box merge threshold (suppress IoU > 0.5)
AP_POINTS = 101
NEAR_IOU = 0.25

INPUT_FILES = [
    "a3_object_gt_v1.json",
    "a3_coco_s_imgsz_probe.json",
    "a3_bbox_proposals_v2.json",
    "a3_coco_s_tiled_probe.json",
    "a3_coco_s_multiscale_union_probe.json",
]

OUTPUT_FILES_REL = [
    "scripts/a3_object_iou_eval_r744.py",
    "reports/fusion/a3_object_iou_eval_r744.json",
    "reports/fusion/a3_object_iou_eval_r744.md",
]


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------
def load_json(name: str) -> Any:
    return json.loads((FUSION / name).read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def box_iou(a: list[float], b: list[float]) -> float:
    x1 = max(float(a[0]), float(b[0]))
    y1 = max(float(a[1]), float(b[1]))
    x2 = min(float(a[2]), float(b[2]))
    y2 = min(float(a[3]), float(b[3]))
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, float(a[2]) - float(a[0])) * max(0.0, float(a[3]) - float(a[1]))
    area_b = max(0.0, float(b[2]) - float(b[0])) * max(0.0, float(b[3]) - float(b[1]))
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def greedy_nms(boxes: list[dict[str, Any]], thr: float = NMS_IOU) -> list[dict[str, Any]]:
    """Greedy cross-class NMS on saved boxes: conf descending, suppress IoU > thr.

    Stable insertion order breaks confidence ties. Replicates the saved-box merge
    documented by the tiled / multiscale union probes (reconstruction check below).
    """
    kept: list[dict[str, Any]] = []
    for b in sorted(list(boxes), key=lambda x: -float(x["conf"])):
        if all(box_iou(b["xyxy"], k["xyxy"]) <= thr for k in kept):
            kept.append(b)
    return kept


def r4(x: float) -> float:
    return round(float(x), 4)


def r6(x: float) -> float:
    return round(float(x), 6)


# ---------------------------------------------------------------------------
# Input loading + integrity assertions
# ---------------------------------------------------------------------------
def load_inputs() -> dict[str, Any]:
    gt = load_json("a3_object_gt_v1.json")
    imgsz = load_json("a3_coco_s_imgsz_probe.json")
    v2 = load_json("a3_bbox_proposals_v2.json")
    tiled = load_json("a3_coco_s_tiled_probe.json")
    ms = load_json("a3_coco_s_multiscale_union_probe.json")

    gt_imgs = gt["images"]
    names = [im["image"] for im in gt_imgs]
    assert len(names) == 12 and len(set(names)) == 12, "expected 12 unique reviewed images"
    assert len(gt.get("pending", [])) == 0, "GT v1 must have no pending items"

    confirmed = {im["image"]: im["confirmed_boxes"] for im in gt_imgs}
    rejected = {im["image"]: im["rejected_boxes"] for im in gt_imgs}
    missing = {im["image"]: int(im.get("missing_reported") or 0) for im in gt_imgs}
    n_conf = sum(len(v) for v in confirmed.values())
    n_rej = sum(len(v) for v in rejected.values())
    n_missing = sum(missing.values())
    assert n_conf == 36, n_conf
    assert n_rej == 4, n_rej
    assert n_missing == 15, n_missing
    assert sum(len(im.get("unclear_boxes", [])) for im in gt_imgs) == 0
    assert sum(len(im.get("unspecified_boxes", [])) for im in gt_imgs) == 0
    assert gt["summary"]["confirmed_boxes"] == 36
    assert gt["summary"]["rejected_boxes"] == 4
    assert gt["summary"]["missing_reported_total"] == 15

    # V2 rows: all 12 reviewed images present; proposals count == n_after_nms.
    v2_row = {row["image"]: row for row in v2["per_image"]}
    for n in names:
        assert n in v2_row, f"V2 row missing for {n}"
        row = v2_row[n]
        assert len(row["proposals"]) == int(row["n_after_nms"])
        prop_by_id = {int(p["box_id"]): p for p in row["proposals"]}
        # Every confirmed / rejected GT box must be one of the V2 proposals (same box_id, same xyxy rounded).
        max_dxy = 0.0
        for b in confirmed[n] + rejected[n]:
            pid = int(b["box_id"])
            assert pid in prop_by_id, f"{n}: GT box_id {pid} not in V2 proposals"
            p = prop_by_id[pid]
            dxy = max(abs(float(b["xyxy"][k]) - float(p["xyxy"][k])) for k in range(4))
            max_dxy = max(max_dxy, dxy)
            assert dxy <= 0.051, f"{n} box {pid}: GT xyxy differs from V2 by {dxy}"
            assert b.get("cls") == p.get("cls"), f"{n} box {pid}: class differs GT vs V2"
        # total resolved proposals = confirmed + rejected + unclear + unspecified
        extra = len(row["proposals"]) - len(confirmed[n]) - len(rejected[n])
        assert extra == 0, f"{n}: {extra} V2 proposals neither confirmed nor rejected"
        row["_gt_max_coord_rounding_diff"] = max_dxy

    # imgsz probe boxes
    imgsz_boxes: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for sz in ("640", "960", "1280"):
        res = imgsz["results"][sz]
        pb = res["per_image_boxes"]
        for n in names:
            assert n in pb, f"imgsz {sz} boxes missing {n}"
        imgsz_boxes[sz] = {n: list(pb[n]) for n in names}

    # tiled probe boxes: singles have per_image_boxes; unions only have stored aggregate metrics.
    tcfg = tiled["summary"]["configs"]
    tiled_boxes: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for key in ("full", "tiles2x2", "tiles3x3"):
        pb = tcfg[key]["per_image_boxes"]
        for n in names:
            assert n in pb, f"tiled {key} boxes missing {n}"
        tiled_boxes[key] = {n: list(pb[n]) for n in names}
    all37 = list(tcfg["full"]["per_image_boxes"].keys())
    assert len(all37) == 37, len(all37)

    v2_boxes = {n: list(v2_row[n]["proposals"]) for n in names}
    return {
        "gt": gt,
        "imgsz_probe": imgsz,
        "v2": v2,
        "tiled": tiled,
        "ms": ms,
        "gt_imgs": gt_imgs,
        "names": names,
        "confirmed": confirmed,
        "rejected": rejected,
        "missing": missing,
        "v2_row": v2_row,
        "v2_boxes": v2_boxes,
        "imgsz_boxes": imgsz_boxes,
        "tiled_boxes": tiled_boxes,
        "tcfg": tcfg,
        "all37": all37,
    }


# ---------------------------------------------------------------------------
# Method construction (saved boxes only; zero inference)
# ---------------------------------------------------------------------------
METHOD_META: list[dict[str, Any]] = [
    {
        "id": "coco_s_640", "label": "COCO-s @640", "family": "coco_s_imgsz_probe",
        "role": "non-V2 detector proxy", "short": "640", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_imgsz_probe.json", "field": "results['640'].per_image_boxes",
    },
    {
        "id": "coco_s_960", "label": "COCO-s @960", "family": "coco_s_imgsz_probe",
        "role": "non-V2 detector proxy", "short": "960", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_imgsz_probe.json", "field": "results['960'].per_image_boxes",
    },
    {
        "id": "coco_s_1280", "label": "COCO-s @1280", "family": "coco_s_imgsz_probe",
        "role": "non-V2 detector proxy", "short": "1280", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_imgsz_probe.json", "field": "results['1280'].per_image_boxes",
    },
    {
        "id": "tiled_full", "label": "tiled full (single whole-image tile)", "family": "coco_s_tiled_probe",
        "role": "non-V2 tiled detector proxy", "short": "tfull", "circular": False, "distinct_core": False,
        "source_file": "a3_coco_s_tiled_probe.json", "field": "summary.configs['full'].per_image_boxes",
        "duplicate_of": "coco_s_640",
    },
    {
        "id": "tiled_tiles2x2", "label": "tiled tiles2x2", "family": "coco_s_tiled_probe",
        "role": "non-V2 tiled detector proxy", "short": "t2x2", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_tiled_probe.json", "field": "summary.configs['tiles2x2'].per_image_boxes",
    },
    {
        "id": "tiled_tiles3x3", "label": "tiled tiles3x3", "family": "coco_s_tiled_probe",
        "role": "non-V2 tiled detector proxy", "short": "t3x3", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_tiled_probe.json", "field": "summary.configs['tiles3x3'].per_image_boxes",
    },
    {
        "id": "tiled_union_full_2x2", "label": "tiled union full+2x2 (reconstructed)", "family": "coco_s_tiled_probe",
        "role": "non-V2 tiled union (reconstructed diagnostic)", "short": "tU(2x2)", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_tiled_probe.json",
        "field": "summary.configs['full'|'tiles2x2'].per_image_boxes -> concat -> greedy cross-class NMS IoU0.5",
    },
    {
        "id": "tiled_union_full_3x3", "label": "tiled union full+3x3 (reconstructed)", "family": "coco_s_tiled_probe",
        "role": "non-V2 tiled union (reconstructed diagnostic)", "short": "tU(3x3)", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_tiled_probe.json",
        "field": "summary.configs['full'|'tiles3x3'].per_image_boxes -> concat -> greedy cross-class NMS IoU0.5",
    },
    {
        "id": "tiled_union_2x2_3x3", "label": "tiled union 2x2+3x3 (reconstructed)", "family": "coco_s_tiled_probe",
        "role": "non-V2 tiled union (reconstructed diagnostic)", "short": "tU(2+3)", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_tiled_probe.json",
        "field": "summary.configs['tiles2x2'|'tiles3x3'].per_image_boxes -> concat -> greedy cross-class NMS IoU0.5",
    },
    {
        "id": "ms_union_640_960", "label": "ms union 640+960 (reconstructed)", "family": "coco_s_multiscale_union",
        "role": "non-V2 multiscale union (reconstructed diagnostic)", "short": "m640+960", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_multiscale_union_probe.json",
        "field": "a3_coco_s_imgsz_probe per_image_boxes 640+960 -> concat -> greedy cross-class NMS IoU0.5",
    },
    {
        "id": "ms_union_640_1280", "label": "ms union 640+1280 (reconstructed)", "family": "coco_s_multiscale_union",
        "role": "non-V2 multiscale union (reconstructed diagnostic)", "short": "m640+1280", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_multiscale_union_probe.json",
        "field": "a3_coco_s_imgsz_probe per_image_boxes 640+1280 -> concat -> greedy cross-class NMS IoU0.5",
    },
    {
        "id": "ms_union_960_1280", "label": "ms union 960+1280 (reconstructed)", "family": "coco_s_multiscale_union",
        "role": "non-V2 multiscale union (reconstructed diagnostic)", "short": "m960+1280", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_multiscale_union_probe.json",
        "field": "a3_coco_s_imgsz_probe per_image_boxes 960+1280 -> concat -> greedy cross-class NMS IoU0.5",
    },
    {
        "id": "ms_union_640_960_1280", "label": "ms union 640+960+1280 (reconstructed)", "family": "coco_s_multiscale_union",
        "role": "non-V2 multiscale union (reconstructed diagnostic)", "short": "m640+960+1280", "circular": False, "distinct_core": True,
        "source_file": "a3_coco_s_multiscale_union_probe.json",
        "field": "a3_coco_s_imgsz_probe per_image_boxes 640+960+1280 -> concat -> greedy cross-class NMS IoU0.5",
    },
    {
        "id": "v2_proposals", "label": "V2 bbox proposals (CIRCULAR)", "family": "a3_bbox_proposals_v2",
        "role": "CIRCULAR self-consistency: GT boxes are accepted V2 proposals", "short": "V2", "circular": True, "distinct_core": False,
        "source_file": "a3_bbox_proposals_v2.json", "field": "per_image[].proposals",
        "note": "GT boxes = 36 human-accepted V2 proposals; 4 human-rejected V2 proposals are the only FPs. Not independent.",
    },
    {
        "id": "v2_union_tiles2x2", "label": "V2 ∪ tiled tiles2x2 (exploratory, includes V2 -> circular)", "family": "exploratory_v2_union",
        "role": "exploratory union incl. V2 (circular; diagnostic only)", "short": "V2∪t2x2", "circular": True, "distinct_core": False,
        "source_file": "a3_bbox_proposals_v2.json + a3_coco_s_tiled_probe.json",
        "field": "V2 proposals + tiles2x2 boxes -> concat -> greedy cross-class NMS IoU0.5",
        "note": "Exploratory only. Because all GT boxes are already V2 proposals, adding tiled boxes can only add FPs / duplicates here.",
    },
    {
        "id": "v2_union_tiled_full_2x2", "label": "V2 ∪ (tiled full+2x2 union) (exploratory, includes V2 -> circular)", "family": "exploratory_v2_union",
        "role": "exploratory union incl. V2 (circular; diagnostic only)", "short": "V2∪tU(2x2)", "circular": True, "distinct_core": False,
        "source_file": "a3_bbox_proposals_v2.json + a3_coco_s_tiled_probe.json",
        "field": "V2 proposals + (full+tiles2x2 union) boxes -> concat -> greedy cross-class NMS IoU0.5",
        "note": "Exploratory only. Because all GT boxes are already V2 proposals, adding tiled boxes can only add FPs / duplicates here.",
    },
]


def build_methods(data: dict[str, Any]) -> tuple[dict[str, dict[str, list[dict[str, Any]]]], dict[str, Any]]:
    names = data["names"]
    imgsz_boxes = data["imgsz_boxes"]
    tiled_boxes = data["tiled_boxes"]
    v2_boxes = data["v2_boxes"]
    tcfg = data["tcfg"]
    ms = data["ms"]

    methods: dict[str, dict[str, list[dict[str, Any]]]] = {}
    methods["coco_s_640"] = {n: list(imgsz_boxes["640"][n]) for n in names}
    methods["coco_s_960"] = {n: list(imgsz_boxes["960"][n]) for n in names}
    methods["coco_s_1280"] = {n: list(imgsz_boxes["1280"][n]) for n in names}
    methods["tiled_full"] = {n: list(tiled_boxes["full"][n]) for n in names}
    methods["tiled_tiles2x2"] = {n: list(tiled_boxes["tiles2x2"][n]) for n in names}
    methods["tiled_tiles3x3"] = {n: list(tiled_boxes["tiles3x3"][n]) for n in names}

    checks: dict[str, Any] = {"tiled_full_vs_coco_s_640": {}, "union_reconstruction": []}

    # --- is tiled full identical to COCO-s @640? (duplicate check)
    all37 = data["all37"]
    full37 = tcfg["full"]["per_image_boxes"]
    c640_37 = data["imgsz_probe"]["results"]["640"]["per_image_boxes"]
    ident = set(full37) == set(c640_37)
    max_iou_same_order = 0.0
    max_conf_diff = 0.0
    count_mismatch = []
    for n in c640_37:
        a, b = full37[n], c640_37[n]
        if len(a) != len(b):
            count_mismatch.append(n)
            ident = False
            continue
        for x, y in zip(a, b):
            max_iou_same_order = max(max_iou_same_order, box_iou(x["xyxy"], y["xyxy"]))
            max_conf_diff = max(max_conf_diff, abs(float(x["conf"]) - float(y["conf"])))
            if x.get("cls") != y.get("cls"):
                ident = False
    exact_identical = bool(ident and not count_mismatch and max_iou_same_order >= 0.99999 and max_conf_diff <= 1e-7)
    functionally_duplicate = bool(ident and not count_mismatch and max_iou_same_order >= 0.999 and max_conf_diff <= 1e-3)
    stored_metrics_equal = tcfg["full"]["metrics"] == data["imgsz_probe"]["results"]["640"]["metrics"]
    checks["tiled_full_vs_coco_s_640"] = {
        "all37_same_keys": set(full37) == set(c640_37),
        "count_mismatch_images": count_mismatch,
        "max_iou_same_order": r6(max_iou_same_order),
        "max_conf_abs_diff": float(f"{max_conf_diff:.3g}"),
        "exact_identical": exact_identical,
        "functionally_duplicate": functionally_duplicate,
        "stored_metrics_equal": bool(stored_metrics_equal),
        "note": "tiled full = single whole-image tile rerun (same model/imgsz 640/conf 0.25/cross-class NMS 0.5). Not bit-identical "
                "(max IoU 0.999579, max conf diff 4.99e-05) but same counts/order and identical stored aggregate metrics and identical "
                "IoU-eval rows -> treated as a duplicate row of COCO-s @640 and excluded from distinct-core counts."
                if functionally_duplicate else "tiled full = single whole-image tile; duplicate check did not pass.",
    }

    # --- tiled unions reconstructed from saved per_image_boxes; validate totals vs stored aggregate metrics
    tiled_unions = [
        ("tiled_union_full_2x2", "full+tiles2x2", "full", "tiles2x2"),
        ("tiled_union_full_3x3", "full+tiles3x3", "full", "tiles3x3"),
        ("tiled_union_2x2_3x3", "tiles2x2+tiles3x3", "tiles2x2", "tiles3x3"),
    ]
    A37 = {k: tcfg[k]["per_image_boxes"] for k in ("full", "tiles2x2", "tiles3x3")}
    for mid, ukey, a, b in tiled_unions:
        # all-37 validation
        keys37 = list(A37[a].keys())
        assert set(A37[a]) == set(A37[b]) == set(all37)
        raw37 = 0
        kept37 = 0
        for n in keys37:
            raw = list(A37[a][n]) + list(A37[b][n])
            kept = greedy_nms(raw)
            raw37 += len(raw)
            kept37 += len(kept)
        stored_pred = int(tcfg["unions"][ukey]["metrics"]["pred"])
        if kept37 != stored_pred:
            raise SystemExit(f"union reconstruction mismatch {ukey}: kept37={kept37} stored={stored_pred}")
        checks["union_reconstruction"].append({
            "method_id": mid, "union_key": ukey, "components": [a, b], "n_all37_images": len(keys37),
            "raw_boxes_all37": raw37, "reconstructed_boxes_all37": kept37,
            "stored_probe_pred_all37": stored_pred, "exact_match": kept37 == stored_pred,
            "nms": "greedy cross-class, conf desc, suppress IoU>0.5, stable insertion order",
        })
        methods[mid] = {n: greedy_nms(list(tiled_boxes[a][n]) + list(tiled_boxes[b][n])) for n in names}

    # --- multiscale unions reconstructed from saved imgsz per_image_boxes; validate totals vs stored metrics
    combos = ["640+960", "640+1280", "960+1280", "640+960+1280"]
    for combo in combos:
        scales = combo.split("+")
        mid = "ms_union_" + combo.replace("+", "_")
        raw37 = 0
        kept37 = 0
        for n in all37:
            raw: list[dict[str, Any]] = []
            for s in scales:
                raw += list(data["imgsz_probe"]["results"][s]["per_image_boxes"][n])
            kept = greedy_nms(raw)
            raw37 += len(raw)
            kept37 += len(kept)
        stored_pred = int(ms["results"][combo]["pred"])
        if kept37 != stored_pred:
            raise SystemExit(f"ms union reconstruction mismatch {combo}: kept37={kept37} stored={stored_pred}")
        checks["union_reconstruction"].append({
            "method_id": mid, "union_key": combo, "components": scales, "n_all37_images": len(all37),
            "raw_boxes_all37": raw37, "reconstructed_boxes_all37": kept37,
            "stored_probe_pred_all37": stored_pred, "exact_match": kept37 == stored_pred,
            "nms": "greedy cross-class, conf desc, suppress IoU>0.5, stable insertion order",
        })
        methods[mid] = {n: greedy_nms(sum((list(imgsz_boxes[s][n]) for s in scales), [])) for n in names}

    # --- V2 proposals + exploratory V2-union-tiled
    methods["v2_proposals"] = {n: list(v2_boxes[n]) for n in names}
    union_full_2x2 = methods["tiled_union_full_2x2"]
    methods["v2_union_tiles2x2"] = {n: greedy_nms(list(v2_boxes[n]) + list(tiled_boxes["tiles2x2"][n])) for n in names}
    methods["v2_union_tiled_full_2x2"] = {n: greedy_nms(list(v2_boxes[n]) + list(union_full_2x2[n])) for n in names}

    assert list(methods.keys()) == [m["id"] for m in METHOD_META]
    return methods, checks


# ---------------------------------------------------------------------------
# Matcher and metric functions
# ---------------------------------------------------------------------------
def iou_ge(a: list[float], b: list[float], thr: float = IOU_THR) -> bool:
    return box_iou(a, b) >= thr - 1e-12


def evaluate_image(preds: list[dict[str, Any]], gts: list[dict[str, Any]], rejected: list[dict[str, Any]]) -> dict[str, Any]:
    """Greedy one-to-one class-agnostic matching on one image.

    Predictions are visited by conf descending (stable index tie-break). Each prediction is
    matched to the unmatched GT box with the highest IoU; TP iff that IoU >= 0.5, else FP.
    """
    order = sorted(range(len(preds)), key=lambda i: (-float(preds[i].get("conf", 0.0)), i))
    matched_gt: dict[int, tuple[int, float]] = {}  # gt index -> (pred index, iou)
    tp_records: list[dict[str, Any]] = []
    fp_records: list[dict[str, Any]] = []

    for pi in order:
        p = preds[pi]
        pxy = p["xyxy"]
        best_gi, best_iou = -1, -1.0
        for gi, g in enumerate(gts):
            if gi in matched_gt:
                continue
            v = box_iou(pxy, g["xyxy"])
            if v > best_iou:
                best_gi, best_iou = gi, v
        if best_gi >= 0 and best_iou >= IOU_THR - 1e-12:
            matched_gt[best_gi] = (pi, best_iou)
            g = gts[best_gi]
            tp_records.append({
                "gt_box_id": g["box_id"], "gt_cls": g.get("cls"), "gt_v2_conf": r4(g.get("conf", 0.0)),
                "pred_index": pi, "pred_box_id": p.get("box_id"), "pred_cls": p.get("cls"),
                "pred_conf": r4(p.get("conf", 0.0)), "iou": r6(best_iou),
            })
        else:
            # FP: diagnose what it overlaps (confirmed GT already matched? human-rejected box? near GT?)
            bgi, biou = -1, 0.0
            for gi, g in enumerate(gts):
                v = box_iou(pxy, g["xyxy"])
                if v > biou:
                    bgi, biou = gi, v
            bri, briou = -1, 0.0
            for ri, rb in enumerate(rejected):
                v = box_iou(pxy, rb["xyxy"])
                if v > briou:
                    bri, briou = ri, v
            if biou >= IOU_THR - 1e-12:
                # Must be a duplicate of a GT already matched by a higher/equal-confidence prediction.
                assert bgi in matched_gt, "greedy invariant violated: unmatched GT with IoU>=0.5 but pred marked FP"
                kind = "duplicate_of_matched_gt"
            elif briou >= IOU_THR - 1e-12:
                kind = "matches_rejected_box"
            elif biou >= NEAR_IOU - 1e-12:
                kind = "near_confirmed_gt"
            else:
                kind = "other"
            fp_records.append({
                "pred_index": pi, "pred_box_id": p.get("box_id"), "pred_cls": p.get("cls"),
                "pred_conf": r4(p.get("conf", 0.0)), "pred_xyxy": [float(x) for x in pxy],
                "best_gt_box_id": gts[bgi]["box_id"] if bgi >= 0 else None,
                "best_gt_iou": r6(biou),
                "best_gt_already_matched": bool(bgi in matched_gt) if bgi >= 0 else False,
                "best_rejected_box_id": rejected[bri]["box_id"] if bri >= 0 else None,
                "best_rejected_iou": r6(briou),
                "kind": kind,
            })

    # FN: confirmed GT boxes not matched by any prediction (best IoU over all predictions is diagnostic only).
    fn_records: list[dict[str, Any]] = []
    for gi, g in enumerate(gts):
        if gi in matched_gt:
            continue
        bpi, biou = -1, -1.0
        for pi, p in enumerate(preds):
            v = box_iou(p["xyxy"], g["xyxy"])
            if v > biou:
                bpi, biou = pi, v
        bp = preds[bpi] if bpi >= 0 else None
        fn_records.append({
            "gt_box_id": g["box_id"], "gt_cls": g.get("cls"), "gt_v2_conf": r4(g.get("conf", 0.0)),
            "gt_user_object_type": g.get("user_object_type"),
            "gt_xyxy": [float(x) for x in g["xyxy"]],
            "best_pred_index": bpi if bpi >= 0 else None,
            "best_pred_cls": bp.get("cls") if bp else None,
            "best_pred_conf": r4(bp.get("conf", 0.0)) if bp else None,
            "best_iou_any_pred": r6(max(0.0, biou)),
            "any_pred_iou_ge_0.5": bool(biou >= IOU_THR - 1e-12),
        })

    return {
        "order": order,
        "matched_gt": matched_gt,
        "tp_records": tp_records,
        "fp_records": fp_records,
        "fn_records": fn_records,
    }


def pr_curves(records_sorted: list[dict[str, Any]], n_gt: int) -> dict[str, Any]:
    """COCO-style PR curve + 101-point and all-point interpolated AP, one class, one IoU threshold."""
    tp = 0
    fp = 0
    curve: list[dict[str, Any]] = []
    for rank, rec in enumerate(records_sorted, start=1):
        if rec["is_tp"]:
            tp += 1
        else:
            fp += 1
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / n_gt if n_gt > 0 else 0.0
        curve.append({
            "rank": rank, "conf": rec["conf"], "is_tp": bool(rec["is_tp"]),
            "image": rec["image"], "contact_index": rec["contact_index"],
            "gt_box_id": rec.get("gt_box_id"), "cum_tp": tp, "cum_fp": fp,
            "precision": r6(precision), "recall": r6(recall),
        })
    recs = [c["recall"] for c in curve]
    precs = [c["precision"] for c in curve]

    # 101-point interpolation: for each recall threshold r in {0.00,...,1.00},
    # p_interp(r) = max precision among operating points with recall >= r (0 if none).
    ap101_pts = []
    for i in range(AP_POINTS):
        rthr = i / (AP_POINTS - 1)
        cand = [p for r, p in zip(recs, precs) if r >= rthr - 1e-12]
        ap101_pts.append(max(cand) if cand else 0.0)
    ap101 = sum(ap101_pts) / AP_POINTS

    # COCO all-point interpolation (continuous envelope), for robustness/transparency.
    mrec = [0.0] + recs + [1.0]
    mpre = [0.0] + precs + [0.0]
    for i in range(len(mpre) - 2, -1, -1):
        if mpre[i + 1] > mpre[i]:
            mpre[i] = mpre[i + 1]
    ap_all = 0.0
    for i in range(len(mrec) - 1):
        if mrec[i + 1] != mrec[i]:
            ap_all += (mrec[i + 1] - mrec[i]) * mpre[i + 1]
    return {
        "ap50_101": round(ap101, 6),
        "ap50_all_point": round(ap_all, 6),
        "ap101_curve": [r6(x) for x in ap101_pts],
        "pr_curve": curve,
    }


def safe_div(a: float, b: float) -> float:
    return a / b if b > 0 else 0.0


def evaluate_method(preds_by_img: dict[str, list[dict[str, Any]]], data: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    names = data["names"]
    gt_imgs = data["gt_imgs"]
    confirmed = data["confirmed"]
    rejected = data["rejected"]
    missing = data["missing"]
    contact = {im["image"]: im["contact_index"] for im in gt_imgs}

    per_image: dict[str, Any] = {}
    matched_pairs: list[dict[str, Any]] = []
    fn_details: list[dict[str, Any]] = []
    fp_details: list[dict[str, Any]] = []
    global_records: list[dict[str, Any]] = []
    seq = 0

    for n in names:
        gts = confirmed[n]
        preds = preds_by_img[n]
        res = evaluate_image(preds, gts, rejected[n])
        tp = len(res["tp_records"])
        fp = len(res["fp_records"])
        fn = len(res["fn_records"])
        assert tp + fn == len(gts), f"{meta['id']} {n}: tp+fn != GT count"
        assert tp + fp == len(preds), f"{meta['id']} {n}: tp+fp != pred count"
        per_image[n] = {
            "contact_index": contact[n],
            "gt": len(gts),
            "missing_unlocalized": missing[n],
            "pred": len(preds),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": r4(safe_div(tp, tp + fp)),
            "recall": r4(safe_div(tp, len(gts))),
            "f1": r4(safe_div(2 * tp, 2 * tp + fp + fn)),
            "matched_gt_box_ids": [t["gt_box_id"] for t in res["tp_records"]],
            "missed_gt_box_ids": [f["gt_box_id"] for f in res["fn_records"]],
            "fp_kinds": dict(Counter(f["kind"] for f in res["fp_records"])),
        }
        for t in res["tp_records"]:
            matched_pairs.append({
                "image": n, "contact_index": contact[n], **t,
                "gt_xyxy": [float(x) for x in gts[[g["box_id"] for g in gts].index(t["gt_box_id"])]["xyxy"]],
            })
            global_records.append({
                "conf": t["pred_conf"], "is_tp": True, "seq": seq,
                "image": n, "contact_index": contact[n], "gt_box_id": t["gt_box_id"],
                "pred_index": t["pred_index"], "iou": t["iou"],
            })
            seq += 1
        for f in res["fp_records"]:
            fp_details.append({"image": n, "contact_index": contact[n], **f})
            global_records.append({
                "conf": f["pred_conf"], "is_tp": False, "seq": seq,
                "image": n, "contact_index": contact[n], "gt_box_id": None,
                "pred_index": f["pred_index"], "iou": f["best_gt_iou"],
            })
            seq += 1
        for f in res["fn_records"]:
            fn_details.append({"image": n, "contact_index": contact[n], **f})

    # Global AP ranking: confidence descending; ties broken by (image order, per-image conf order) = seq.
    global_sorted = sorted(global_records, key=lambda r: (-float(r["conf"]), r["seq"]))
    ap36 = pr_curves(global_sorted, 36)
    ap51 = pr_curves(global_sorted, 36 + 15)  # hypothetical: 15 unlocalized missing counted as FN with no hits

    total_pred = sum(len(preds_by_img[n]) for n in names)
    total_gt = 36
    total_missing = 15
    tp = sum(per_image[n]["tp"] for n in names)
    fp = sum(per_image[n]["fp"] for n in names)
    fn = total_gt - tp
    assert tp + fp == total_pred
    precision = safe_div(tp, tp + fp)
    recall = safe_div(tp, total_gt)
    f1 = safe_div(2 * tp, 2 * tp + fp + fn)
    recall_incl = safe_div(tp, total_gt + total_missing)  # treat 15 missing as unlocalized FN
    f1_incl = safe_div(2 * tp, 2 * tp + fp + fn + total_missing)
    fp_kinds = Counter(f["kind"] for f in fp_details)

    images_with_gt = [n for n in names if len(confirmed[n]) > 0]
    images_with_any_tp = [n for n in names if per_image[n]["tp"] > 0]
    macro_recall = sum(safe_div(per_image[n]["tp"], per_image[n]["gt"]) for n in images_with_gt) / len(images_with_gt)

    out: dict[str, Any] = {
        "id": meta["id"],
        "label": meta["label"],
        "short": meta["short"],
        "family": meta["family"],
        "role": meta["role"],
        "circular": bool(meta["circular"]),
        "distinct_core": bool(meta["distinct_core"]),
        "duplicate_of": meta.get("duplicate_of"),
        "source_file": meta["source_file"],
        "field": meta["field"],
        "note": meta.get("note", ""),
        "gt_boxes": total_gt,
        "gt_missing_unlocalized": total_missing,
        "pred": total_pred,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": r4(precision),
        "recall": r4(recall),
        "f1": r4(f1),
        "ap50_101": r6(ap36["ap50_101"]),
        "ap50_all_point": r6(ap36["ap50_all_point"]),
        "recall_incl_missing_51": r4(recall_incl),
        "f1_incl_missing_51": r4(f1_incl),
        "ap50_101_incl_missing_51": r6(ap51["ap50_101"]),
        "ap50_all_point_incl_missing_51": r6(ap51["ap50_all_point"]),
        "fn_incl_missing_51": fn + total_missing,
        "fp_breakdown": {
            "duplicate_of_matched_gt": int(fp_kinds.get("duplicate_of_matched_gt", 0)),
            "matches_rejected_box": int(fp_kinds.get("matches_rejected_box", 0)),
            "near_confirmed_gt": int(fp_kinds.get("near_confirmed_gt", 0)),
            "other": int(fp_kinds.get("other", 0)),
            "total": int(sum(fp_kinds.values())),
        },
        "fp_per_tp": r4(safe_div(fp, tp)) if tp > 0 else None,
        "pred_per_matched_gt": r4(safe_div(total_pred, tp)) if tp > 0 else None,
        "images_with_gt": len(images_with_gt),
        "images_with_any_tp": len(images_with_any_tp),
        "macro_recall_images_with_gt": r4(macro_recall),
        "per_image": per_image,
        "matched_pairs": matched_pairs,
        "fn_details": fn_details,
        "fp_details": fp_details,
        "pr_curve": ap36["pr_curve"],
        "ap101_curve": ap36["ap101_curve"],
        "ap101_curve_incl_missing_51": ap51["ap101_curve"],
    }
    return out


# ---------------------------------------------------------------------------
# Diagnostics
# ---------------------------------------------------------------------------
def build_detectability(methods_out: dict[str, dict[str, Any]], data: dict[str, Any]) -> dict[str, Any]:
    gt_imgs = data["gt_imgs"]
    confirmed = data["confirmed"]
    # map method -> {(image, gt_box_id): pair}
    mmap: dict[str, dict[tuple[str, int], dict[str, Any]]] = {}
    for mid, m in methods_out.items():
        mmap[mid] = {(p["image"], int(p["gt_box_id"])): p for p in m["matched_pairs"]}
    distinct_ids = [mid for mid, m in methods_out.items() if m["distinct_core"]]
    non_circular_ids = [mid for mid, m in methods_out.items() if not m["circular"]]
    rows = []
    for im in gt_imgs:
        n = im["image"]
        for g in confirmed[n]:
            gid = int(g["box_id"])
            hits = {}
            for mid, m in methods_out.items():
                p = mmap[mid].get((n, gid))
                hits[mid] = None if p is None else {"pred_index": p["pred_index"], "pred_cls": p["pred_cls"],
                                                     "pred_conf": p["pred_conf"], "iou": p["iou"]}
            distinct_hit = [mid for mid in distinct_ids if hits[mid] is not None]
            row = {
                "contact_index": im["contact_index"], "image": n, "gt_box_id": gid,
                "gt_cls": g.get("cls"), "gt_v2_conf": r4(g.get("conf", 0.0)),
                "gt_user_object_type": g.get("user_object_type"),
                "gt_sources": g.get("sources", []), "gt_xyxy": [float(x) for x in g["xyxy"]],
                "n_distinct_core_matched": len(distinct_hit),
                "distinct_core_total": len(distinct_ids),
                "distinct_core_matched": distinct_hit,
                "distinct_core_missed": [mid for mid in distinct_ids if hits[mid] is None],
                "v2_matched": hits.get("v2_proposals") is not None,
                "method_hits": hits,
            }
            rows.append(row)
    hist = Counter(r["n_distinct_core_matched"] for r in rows)
    return {
        "rows": rows,
        "distinct_core_ids": distinct_ids,
        "non_circular_ids": non_circular_ids,
        "histogram_n_distinct_core_matched": {str(k): hist.get(k, 0) for k in range(len(distinct_ids) + 1)},
        "n_gt": len(rows),
        "n_v2_matched": sum(1 for r in rows if r["v2_matched"]),
        "n_zero_distinct_core": sum(1 for r in rows if r["n_distinct_core_matched"] == 0),
    }


def build_diagnostics(methods_out: dict[str, dict[str, Any]], data: dict[str, Any], checks: dict[str, Any], det: dict[str, Any]) -> dict[str, Any]:
    """Data-driven diagnostic summary (no acceptance claims)."""
    noncirc = [m for m in methods_out.values() if not m["circular"]]
    v2 = methods_out["v2_proposals"]
    diff_core = [m for m in methods_out.values() if m["distinct_core"]]
    best_f1 = max(noncirc, key=lambda m: (m["f1"], m["ap50_101"]))
    best_ap = max(noncirc, key=lambda m: (m["ap50_101"], m["f1"]))
    best_tp = max(noncirc, key=lambda m: (m["tp"], -m["fp"]))
    best_recall = max(noncirc, key=lambda m: (m["recall"], -m["fp"]))
    lowest_fp_duplicates = sorted(noncirc, key=lambda m: (m["fp_breakdown"]["duplicate_of_matched_gt"], m["fp"]))[0]
    hard_rows = sorted(det["rows"], key=lambda r: (r["n_distinct_core_matched"], r["contact_index"], r["gt_box_id"]))
    zero = [r for r in hard_rows if r["n_distinct_core_matched"] == 0]
    le2 = [r for r in hard_rows if r["n_distinct_core_matched"] <= 2]

    v2_fp_ok = sorted(f["pred_box_id"] for f in v2["fp_details"])
    gt_rejected = sorted(int(b["box_id"]) for im in data["gt_imgs"] for b in data["rejected"][im["image"]])

    return {
        "best_non_circular_by_f1": {"id": best_f1["id"], "f1": best_f1["f1"], "tp": best_f1["tp"], "fp": best_f1["fp"], "ap50_101": best_f1["ap50_101"]},
        "best_non_circular_by_ap50": {"id": best_ap["id"], "ap50_101": best_ap["ap50_101"], "tp": best_ap["tp"], "fp": best_ap["fp"], "f1": best_ap["f1"]},
        "max_tp_non_circular": {"id": best_tp["id"], "tp": best_tp["tp"], "fp": best_tp["fp"], "f1": best_tp["f1"], "ap50_101": best_tp["ap50_101"]},
        "max_recall_non_circular": {"id": best_recall["id"], "recall": best_recall["recall"], "tp": best_recall["tp"], "fp": best_recall["fp"]},
        "v2_self_consistency": {
            "tp": v2["tp"], "fp": v2["fp"], "fn": v2["fn"], "pred": v2["pred"],
            "precision": v2["precision"], "recall": v2["recall"], "f1": v2["f1"], "ap50_101": v2["ap50_101"],
            "v2_fp_pred_box_ids": v2_fp_ok, "gt_rejected_box_ids_all": gt_rejected,
            "v2_fp_equals_human_rejected_set": v2_fp_ok == gt_rejected,
            "v2_tp_equals_all_36_confirmed": v2["tp"] == 36 and v2["fn"] == 0,
            "interpretation": "By construction (GT = accepted V2 proposals). Self-consistency only; not independent accuracy.",
        },
        "missing_unlocalized": {
            "total": 15, "by_image": {data["gt_imgs"][i]["contact_index"]: int(im["missing_reported"]) for i, im in enumerate(data["gt_imgs"]) if int(im["missing_reported"]) > 0},
            "by_image_name": {im["image"]: int(im["missing_reported"]) for im in data["gt_imgs"] if int(im["missing_reported"]) > 0},
            "best_possible_recall_if_all_36_confirmed_matched_and_15_missing_FN": r4(36 / 51),
            "note": "Missing 15 have no coordinates; excluded from primary IoU GT. R@51 = TP/51 is a hypothetical count-inclusive sensitivity (assumes each missing is a real positive with no localization).",
        },
        "hard_gt_boxes_zero_core_hits": [
            {"contact_index": r["contact_index"], "gt_box_id": r["gt_box_id"], "gt_cls": r["gt_cls"], "gt_v2_conf": r["gt_v2_conf"], "user_object_type": r["gt_user_object_type"]}
            for r in zero
        ],
        "hard_gt_boxes_le2_core_hits": [
            {"contact_index": r["contact_index"], "gt_box_id": r["gt_box_id"], "gt_cls": r["gt_cls"], "gt_v2_conf": r["gt_v2_conf"],
             "n_distinct_core_matched": r["n_distinct_core_matched"], "distinct_core_matched": r["distinct_core_matched"]}
            for r in le2
        ],
        "duplicate_fp_lowest_noncirc": {"id": lowest_fp_duplicates["id"], "duplicate_of_matched_gt": lowest_fp_duplicates["fp_breakdown"]["duplicate_of_matched_gt"]},
        "fp_kind_totals_noncirc": {
            "duplicate_of_matched_gt": sum(m["fp_breakdown"]["duplicate_of_matched_gt"] for m in noncirc),
            "matches_rejected_box": sum(m["fp_breakdown"]["matches_rejected_box"] for m in noncirc),
            "near_confirmed_gt": sum(m["fp_breakdown"]["near_confirmed_gt"] for m in noncirc),
            "other": sum(m["fp_breakdown"]["other"] for m in noncirc),
        },
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    data = load_inputs()
    names = data["names"]
    gt_imgs = data["gt_imgs"]
    confirmed = data["confirmed"]
    rejected = data["rejected"]
    missing = data["missing"]

    methods_by_img, checks = build_methods(data)
    methods_out: dict[str, dict[str, Any]] = {}
    for meta in METHOD_META:
        methods_out[meta["id"]] = evaluate_method(methods_by_img[meta["id"]], data, meta)
    methods_list = [methods_out[m["id"]] for m in METHOD_META]

    # Extra invariants for V2 circularity / reject-box mapping.
    v2 = methods_out["v2_proposals"]
    v2_fp_ids = sorted(int(f["pred_box_id"]) for f in v2["fp_details"])
    gt_rej_ids = sorted(int(b["box_id"]) for im in gt_imgs for b in rejected[im["image"]])
    v2_matched_ids = sorted(int(p["gt_box_id"]) for p in v2["matched_pairs"])
    all_conf_ids = sorted(int(b["box_id"]) for im in gt_imgs for b in confirmed[im["image"]])
    # (image, box_id) equality is what matters; box ids repeat across images.
    v2_matched_key = sorted((p["contact_index"], int(p["gt_box_id"])) for p in v2["matched_pairs"])
    all_conf_key = sorted((im["contact_index"], int(b["box_id"])) for im in gt_imgs for b in confirmed[im["image"]])
    v2_fp_key = sorted((f["contact_index"], int(f["pred_box_id"])) for f in v2["fp_details"])
    all_rej_key = sorted((im["contact_index"], int(b["box_id"])) for im in gt_imgs for b in rejected[im["image"]])
    assert v2_matched_key == all_conf_key, "V2 must match all 36 confirmed GT boxes by construction"
    assert v2_fp_key == all_rej_key, "V2 FPs must be exactly the 4 human-rejected boxes"

    det = build_detectability(methods_out, data)
    checks["v2_gt_rounding"] = {
        "max_abs_xyxy_diff_gt_vs_v2": max(float(row.get("_gt_max_coord_rounding_diff", 0.0)) for row in data["v2_row"].values()),
        "tolerance": 0.051,
        "note": "GT confirmed/rejected box xyxy are V2 proposal xyxy rounded to 1 decimal; box_id and cls identical; matched by box_id assertion.",
    }
    diag = build_diagnostics(methods_out, data, checks, det)

    gt_images_summary = []
    for im in gt_imgs:
        n = im["image"]
        gt_images_summary.append({
            "contact_index": im["contact_index"], "image": n,
            "gt_confirmed": len(confirmed[n]), "gt_rejected": len(rejected[n]),
            "missing_unlocalized": missing[n],
            "confirmed_box_ids": [int(b["box_id"]) for b in confirmed[n]],
            "rejected_box_ids": [int(b["box_id"]) for b in rejected[n]],
            "missing_reported_raw": im.get("missing_reported_raw"),
            "gt_summary": f"GT {im.get('new_gt')} (confirmed {len(confirmed[n])} + missing {missing[n]}); old GT {im.get('old_gt')}",
        })

    inputs_meta = []
    for fn in INPUT_FILES:
        p = FUSION / fn
        inputs_meta.append({"file": f"reports/fusion/{fn}", "bytes": p.stat().st_size, "sha256": file_sha256(p)})

    out: dict[str, Any] = {
        "schema": SCHEMA,
        "round": ROUND,
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "title": "A3 对象级 IoU 评估 v1（r744/task-81）：12 张人工复核图 / 36 个确认框 vs 各逐图预测（零推理；非独立；非验收）",
        "task": "task-81",
        "author": "object-iou-r744",
        "protection": {
            "cloud_api_called": False,
            "model_inference_called": False,
            "training_or_finetune_called": False,
            "existing_inputs_modified": False,
            "csv_modified": False,
            "blind_v1_v2_touched": False,
            "default_changed": False,
            "git_commit_or_push": False,
            "only_outputs": OUTPUT_FILES_REL,
        },
        "scope": {
            "purpose": "首份对象级 IoU 评估（post-hoc dev 诊断；非独立；非验收）",
            "gt_boxes": "a3_object_gt_v1.json images[].confirmed_boxes = 36 human-confirmed boxes on 11 of the 12 reviewed images",
            "predictions": "saved detector boxes only, zero inference: COCO-s imgsz probe, COCO-s tiled probe, V2 proposals, reconstructed unions, 2 exploratory V2-union-tiled sets",
            "unit": "one confirmed GT box vs one predicted box; class-agnostic container-candidate single class",
            "excluded_from_iou_gt": "15 human-reported missing objects have no coordinates (NOT in IoU GT); 4 human-rejected proposals are NOT GT",
            "class_handling": "all predicted boxes treated as container candidates regardless of cls (COCO bottle/cup/wine glass; V2/YW storage-bottle etc.); GT cls not used for matching; cross-class duplicate boxes count FP via one-to-one greedy match",
            "independence": "NON-INDEPENDENT: GT boxes are V2 proposals accepted by the human reviewer; V2 evaluation is circular self-consistency by construction. Other detectors' boxes are also drawn from the same 12 human-selected dev images, post-hoc.",
            "not": ["acceptance", "Go decision", "independent test", "blind evaluation", "population estimate", "proof of mAP>=90"],
        },
        "definitions": {
            "iou": "intersection/union of xyxy pixel boxes; degenerate union -> 0",
            "greedy_match": "per image: sort predictions by conf descending (stable original index tie-break); visit each prediction, find unmatched confirmed GT box with maximum IoU; TP if max IoU >= 0.5 (inclusive), else FP. One prediction matches at most one GT; one GT matched at most once.",
            "tp": "prediction matched to an unmatched confirmed GT box with IoU >= 0.5",
            "fp": "prediction not matched (includes cross-class duplicates of an already matched GT box; also boxes that match a human-rejected box or background)",
            "fn": "confirmed GT box (of the 36) not matched by any prediction",
            "missing_unlocalized": "15 human-reported missing objects with NO box coordinates. NOT in the 36 GT boxes and NOT in primary FP/FN. Reported separately; hypothetical count-inclusive R@51 = TP/51 assumes all 15 are unlocalized FN.",
            "precision": "TP/(TP+FP) over the 12 reviewed images; per-image zero denominator -> 0",
            "recall": "TP/36 over the 36 confirmed boxes only (primary); recall_incl_missing_51 = TP/51 (hypothetical sensitivity)",
            "f1": "2TP/(2TP+FP+FN) harmonic mean of P and R",
            "ap50_101": "single-class AP at IoU 0.5: all predictions of the method across the 12 images ranked by conf descending (ties broken by image order then per-image conf order); cumulative TP/FP with per-image greedy IoU>=0.5 matching; precision envelope; mean over 101 recall thresholds r=0.00..1.00 of max precision at recall>=r. No class dimension (all boxes one container-candidate class), no maxDets cap. 'mAP50' here == this AP50, not COCO 80-class mAP.",
            "ap50_all_point": "COCO all-point interpolated AP with same ranking/matching (sensitivity; continuous envelope).",
            "ap50_incl_missing_51": "same PR ranking with recall denominator 36+15=51 (hypothetical unlocalized-FN sensitivity; missing boxes can never be TP).",
            "fp_kinds": "duplicate_of_matched_gt = FP has IoU>=0.5 with a confirmed GT already matched by a higher/equal-confidence prediction; matches_rejected_box = FP has IoU>=0.5 with a human-rejected V2 box; near_confirmed_gt = 0.25<=max IoU to confirmed GT <0.5; other = max IoU to confirmed GT <0.25. Priority: duplicate > rejected > near > other.",
            "tiled_union_reconstruction": "tiled probe stores only aggregate metrics for unions. Union per-image boxes rebuilt from its two component configs' saved per_image_boxes: concat -> greedy cross-class NMS conf desc, suppress IoU>0.5 (documented probe method); validated: reconstructed 37-image kept totals equal stored metrics.pred for all 3 tiled unions and all 4 multiscale unions.",
            "v2_circularity": "GT boxes are V2 proposals accepted by human reviewer (same box_id, xyxy rounded to 1 decimal). 4 V2 proposals rejected by human are the only V2 FPs. V2's high scores are self-consistent by construction, NOT independent detector accuracy.",
        },
        "inputs": inputs_meta,
        "summary": {
            "images_reviewed": 12,
            "images_with_confirmed_gt": sum(1 for n in names if len(confirmed[n]) > 0),
            "image_with_zero_confirmed_gt": [im["contact_index"] for im in gt_imgs if len(confirmed[im["image"]]) == 0],
            "gt_boxes": 36,
            "gt_boxes_by_image": {im["contact_index"]: len(confirmed[im["image"]]) for im in gt_imgs},
            "gt_rejected_boxes": 4,
            "gt_rejected_by_image": {im["contact_index"]: len(rejected[im["image"]]) for im in gt_imgs if rejected[im["image"]]},
            "missing_unlocalized": 15,
            "missing_by_image": {im["contact_index"]: missing[im["image"]] for im in gt_imgs if missing[im["image"]]},
            "count_level_gt_total_confirmed_plus_missing": 51,
            "max_possible_count_inclusive_recall_36_of_51": r4(36 / 51),
            "n_methods": len(methods_list),
            "n_non_circular_methods": sum(1 for m in methods_list if not m["circular"]),
            "n_distinct_core_methods": sum(1 for m in methods_list if m["distinct_core"]),
            "duplicate_row": "tiled_full duplicates coco_s_640 (identical boxes) -> duplicate_of=coco_s_640, excluded from distinct-core counts",
            "tiny_non_independent": True,
        },
        "gt_images": gt_images_summary,
        "methods": methods_list,
        "gt_box_detectability": det,
        "diagnostics": diag,
        "caveats": [
            "TINY / NON-INDEPENDENT / POST-HOC DEV: only 12 human-reviewed dev images (11 with any confirmed box; 36 GT boxes); selected non-randomly for manual review; not representative; no independent test set; no blind; n=36 boxes.",
            "CIRCULAR: GT boxes are V2 proposals accepted by the human reviewer (same coordinates rounded to 1 decimal). V2 evaluation is self-consistent by construction (~36/36 TP, 4 rejected FPs); it measures plumbing, not detector accuracy. Other model methods also target boxes on these same human-selected images; relative differences are diagnostic only.",
            "MISSING 15 UNLOCALIZED: human reported 15 extra container instances without boxes (#41 1, #37 4, #36 6, #22 4). They are NOT in the 36 GT boxes; primary R/F1/AP ignore them (box-level IoU is undefined). Counting them as FN would lower best-possible recall to 36/51=70.59% and actual recall much lower; see R@51 sensitivity columns. Primary numbers must not be read as full object recall.",
            "LOCALIZATION IS NOT HUMAN-DRAWN: GT box coordinates are the accepted V2 proposal boxes, not independently redrawn/verified boundaries. IoU>=0.5 measures agreement with these candidate boxes, not precise boundary accuracy. A visually correct detection with poor overlap vs the V2 box is FN; IoU alone cannot judge semantic container validity (e.g. V2 rejected boxes are semantic rejects, not localization errors).",
            "CLASS-AGNOSTIC: all predicted classes treated as container candidates; no class-aware AP; cross-class duplicates count as FP after greedy one-to-one match. AP50 is single-class AP, not 80-class COCO mAP. No maxDets cap; no confidence calibration analysis; thresholds are those saved by probes (conf 0.25).",
            "AP50 on n=36 GT boxes is unstable (each box ~2.78% recall); 101-point AP reported with all-point sensitivity; tiny-sample numbers are diagnostic, not population estimates.",
            "Reconstructed unions: tiled-union and multiscale-union per-image boxes are rebuilt from saved component boxes (probe stored only aggregate metrics for unions); reconstruction matches stored 37-image pred totals exactly. tiled full duplicates COCO-s@640. V2-union-tiled exploratory rows contain V2 and are circular by construction.",
            "This report is NOT acceptance evidence, NOT a Go gate, and must not be used to claim independent mAP>=90 or any release/acceptance decision. Prior count-based metrics (old gt245 etc.) are a different evaluation and not comparable; no defaults/training/blind data changed; zero API, zero inference.",
        ],
        "limitations": [
            "12 selected non-random images; 11 with GT boxes; n=36 confirmed boxes; 15 missing unlocalized; 4 rejected not GT.",
            "GT = V2 accepted proposals => V2 circular and not independent; box coords are V2 coordinates, not redrawn.",
            "No independent test; post-hoc dev; tiny n; no blind; not acceptance/Go.",
        ],
        "reproduce": {
            "command": "python scripts/a3_object_iou_eval_r744.py",
            "outputs": ["reports/fusion/a3_object_iou_eval_r744.json", "reports/fusion/a3_object_iou_eval_r744.md"],
            "zero_inference": True,
            "zero_api": True,
            "runtime": "stdlib only (python3); reads 5 saved JSON inputs; no network, no model",
        },
    }

    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = build_markdown(out)
    OUT_MD.write_text(md + "\n", encoding="utf-8")

    # Console digest
    print(f"WROTE {OUT_JSON.relative_to(ROOT)} ({OUT_JSON.stat().st_size} bytes)")
    print(f"WROTE {OUT_MD.relative_to(ROOT)} ({OUT_MD.stat().st_size} bytes)")
    print(f"{'method':26s} {'pred':>4s} {'tp':>3s} {'fp':>4s} {'fn':>3s} {'P':>7s} {'R':>7s} {'F1':>7s} {'AP50':>7s} {'R@51':>7s}")
    for m in methods_list:
        tag = "*" if m["circular"] else ("=" if m["duplicate_of"] else " ")
        print(f"{tag}{m['id']:25s} {m['pred']:4d} {m['tp']:3d} {m['fp']:4d} {m['fn']:3d} {m['precision']:7.4f} {m['recall']:7.4f} {m['f1']:7.4f} {m['ap50_101']:7.4f} {m['recall_incl_missing_51']:7.4f}")
    print("FP kinds:")
    for m in methods_list:
        fb = m["fp_breakdown"]
        print(f"  {m['id']:26s} fp={fb['total']:3d} dup={fb['duplicate_of_matched_gt']:3d} rej={fb['matches_rejected_box']:3d} near={fb['near_confirmed_gt']:3d} other={fb['other']:3d}")
    print("union reconstruction exact matches:", [c["exact_match"] for c in checks["union_reconstruction"]])
    print("tiled_full functionally_duplicate of coco_s_640:", checks["tiled_full_vs_coco_s_640"]["functionally_duplicate"], "| stored metrics equal:", checks["tiled_full_vs_coco_s_640"]["stored_metrics_equal"])


def build_markdown(out: dict[str, Any]) -> str:
    L: list[str] = []

    def A(s: str = "") -> None:
        L.append(s)

    def table(headers: list[Any], rows: list[list[Any]]) -> None:
        A("| " + " | ".join(str(h) for h in headers) + " |")
        A("| " + " | ".join(["---"] * len(headers)) + " |")
        for r in rows:
            A("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in r) + " |")
        A("")

    def pc(x: float) -> str:
        return f"{float(x) * 100:.1f}%"

    def fl(x: float) -> str:
        return f"{float(x):.3f}"

    methods = out["methods"]
    M = {m["id"]: m for m in methods}
    gi = out["gt_images"]
    det = out["gt_box_detectability"]
    diag = out["diagnostics"]
    checks = diag["checks"]
    summary = out["summary"]
    v2 = M["v2_proposals"]
    noncirc = [m for m in methods if not m["circular"]]
    distinct = [m for m in methods if m["distinct_core"]]
    by_ci = {im["contact_index"]: im["image"] for im in gi}

    def pi(mid: str, ci: str) -> dict[str, Any]:
        return M[mid]["per_image"][by_ci[ci]]

    def tset(mid: str) -> set[tuple[str, int]]:
        return {(p["contact_index"], int(p["gt_box_id"])) for p in M[mid]["matched_pairs"]}

    def role_tag(m: dict[str, Any]) -> str:
        mid = m["id"]
        if mid == "v2_proposals":
            return "**V2 循环自证**"
        if mid.startswith("v2_union"):
            return "探索∪V2（循环）"
        if mid == "tiled_full":
            return "非V2 切块重复行(≈640)"
        if mid.startswith("ms_union"):
            return "非V2 多尺度并集(重建)"
        if mid.startswith("tiled_union"):
            return "非V2 切块并集(重建)"
        if mid.startswith("tiled_"):
            return "非V2 切块单配置"
        return "非V2 单尺度"

    short_core = {
        "coco_s_640": "640", "coco_s_960": "960", "coco_s_1280": "1280",
        "tiled_tiles2x2": "t2", "tiled_tiles3x3": "t3",
        "tiled_union_full_2x2": "tU2", "tiled_union_full_3x3": "tU3", "tiled_union_2x2_3x3": "tU23",
        "ms_union_640_960": "m64+96", "ms_union_640_1280": "m64+128", "ms_union_960_1280": "m96+128",
        "ms_union_640_960_1280": "mAll",
    }

    m640, m960, m1280 = M["coco_s_640"], M["coco_s_960"], M["coco_s_1280"]
    tfull = M["tiled_full"]
    t2, t3 = M["tiled_tiles2x2"], M["tiled_tiles3x3"]
    tu22, tu33, tu23 = M["tiled_union_full_2x2"], M["tiled_union_full_3x3"], M["tiled_union_2x2_3x3"]
    ms640960, msall = M["ms_union_640_960"], M["ms_union_640_960_1280"]
    vu2 = M["v2_union_tiles2x2"]
    rows_det = det["rows"]
    zero_rows = [r for r in rows_det if r["n_distinct_core_matched"] == 0]
    hit3_rows = [r for r in rows_det if r["n_distinct_core_matched"] == 3]
    all12_rows = [r for r in rows_det if r["n_distinct_core_matched"] == 12]
    best_incl = max(noncirc, key=lambda m: m["recall_incl_missing_51"])
    n37 = by_ci["#37"]
    n36 = by_ci["#36"]

    # ------------------------------------------------------------------ title
    A("# A3 对象级 IoU 评估 v1（r744 / task-81）")
    A("")
    A("**12 张人工复核图 · 36 个人工确认框 · 零推理 · 非独立 · 非验收**")
    A("")
    A("> **结论先行（全部为 post-hoc dev 小样本诊断；不得据此宣称独立 mAP≥90、Go 或验收）**")
    A(">")
    A(f"> - **主 GT = 36 个确认框**（11 张有确认框的图；#37 确认 0 框、missing 4）。15 个 missing 无坐标，**不进** 36 框 IoU GT，只在 `R@51` 敏感性列单列。")
    A(f"> - 非 V2：单尺度 **COCO-s @640** 最强（TP {m640['tp']}/36、P {pc(m640['precision'])}、R {pc(m640['recall'])}、F1 {fl(m640['f1'])}、AP50 {fl(m640['ap50_101'])}）；**多尺度并集 640+960** 把 F1 提到 {fl(ms640960['f1'])}（TP {ms640960['tp']}/{ms640960['pred']}，{ms640960['fp']} FP 全为人工拒绝框）；**切块并集 full+2x2** 把 TP 提到 {tu22['tp']}/36（R {pc(tu22['recall'])}，最高非 V2 召回）但带来 {tu22['fp']} FP（P {pc(tu22['precision'])}、F1 {fl(tu22['f1'])}、AP50 {fl(tu22['ap50_101'])}）。")
    A(f"> - **V2 proposals**：TP {v2['tp']}/36、FP {v2['fp']}（恰为 4 个人工拒绝框）、P {pc(v2['precision'])}、R {pc(v2['recall'])}、F1 {fl(v2['f1'])}、AP50 {fl(v2['ap50_101'])} —— **循环自证**（GT 即人工接受的 V2 提案；不是独立检测器证据）。")
    A(f"> - 逐对象：36 个确认框里 **{len(all12_rows)} 个被全部 12 个去重非 V2 核心方法命中**、**{len(zero_rows)} 个被 0 个核心方法命中**（其中 `storage bottle` 6 个）；另有 {len(hit3_rows)} 个仅被切块系方法命中。missing 15 若按计数当 FN：V2 的 R 上限 36/51={pc(36/51)}，非 V2 最高仅 {pc(best_incl['recall_incl_missing_51'])}（{best_incl['id']}，{best_incl['tp']}/51）。")
    A("")

    # ------------------------------------------------------------- section 1
    A("## 1. 结论与边界")
    A("")
    A("- 本报告只回答：**既有保存框与人工确认框的框级 IoU≥0.5 对得上多少、多出多少框、漏在哪些对象**。零 API、零推理、零训练、无网络；仅读 5 个既有 JSON；仅写 3 个新文件；未改默认/数据/blind；无 commit/push。")
    A("- **不是**：独立测试、验收/Go 依据、总体 mAP 估计、全对象召回（不含 15 missing）、定位边界精度（GT 坐标是 V2 提案坐标，非人工重画）。")
    A("- **非独立①（循环）**：V2 proposals 的 36 个 TP 是 GT 定义的直接结果（GT 就取自 V2 提案）；4 个 FP 就是人工拒绝的 4 个提案。高 AP/F1 是自洽性检查，不是检测器精度。")
    A("- **非独立②（选择偏差）**：12 张图是人工复核选出的 dev 子集（不是随机抽样）；#37 确认 0 框。结论只对这 12 张图的 36 个确认框成立，不能外推 43/45 张或 blind。")
    A("- **同源参考框**：GT 框坐标 = V2 提案框坐标（1 位小数）；其他检测器即使视觉上正确，只要与 V2 框 IoU<0.5 就记 FN/FP。tiled 2x2 的低 TP 很大程度是这种阈值效应（见 §6）。")
    A("- 数值全体为 **tiny（n=36）、post-hoc、非独立 dev 诊断**；不能用于宣称独立 mAP≥90、Go、验收或自动确认。")
    A("")

    # ------------------------------------------------------------- section 2
    A("## 2. 数据与 GT（`a3_object_gt_v1.json`）")
    A("")
    A(f"- 12 张复核图：**{summary['gt_boxes']} confirmed + {summary['gt_rejected_boxes']} rejected + {summary['missing_unlocalized']} missing_unlocalized**（0 unclear）= 51 count-level GT；**{summary['images_with_confirmed_gt']} 张有 ≥1 confirmed 框；#37 确认 0 框（4 missing）**。`pending` 为空。")
    cls_counts = Counter(r["gt_cls"] for r in rows_det)
    src_counts = Counter(s for r in rows_det for s in r["gt_sources"])
    A(f"- 确认框 class 分布：`bottle` {cls_counts.get('bottle', 0)}、`storage bottle` {cls_counts.get('storage bottle', 0)}、`cup` {cls_counts.get('cup', 0)}。")
    A(f"- 确认框 V2 来源（可多源）：" + "、".join(f"`{k}` {v}" for k, v in src_counts.most_common()) + "。")
    A("")
    rows_t = []
    for im in gi:
        rows_t.append([
            im["contact_index"], f"`{im['image']}`", im["gt_confirmed"],
            ", ".join(str(x) for x in im["confirmed_box_ids"]) or "—",
            ", ".join(str(x) for x in im["rejected_box_ids"]) or "—",
            im["missing_unlocalized"],
        ])
    rows_t.append(["**合计**", "12 张", f"**{summary['gt_boxes']}**", "—", f"**{summary['gt_rejected_boxes']}**", f"**{summary['missing_unlocalized']}**"])
    table(["#", "image", "确认框数", "确认 box ids", "拒绝 box ids", "missing（无坐标）"], rows_t)
    A("- 12 张图：`#14, #19, #28, #42, #18, #34, #41, #45, #25, #37, #36, #22`（contact_index 顺序）；`#37` 与 `#36` 的 missing 分别 4 与 6，`#22` 4，`#41` 1。")
    rej_desc = "、".join(f"{f['contact_index']} box{f['pred_box_id']}（{f['pred_cls']}，conf {f['pred_conf']:.4f}）" for f in v2["fp_details"])
    A(f"- **4 个 rejected**：{rej_desc}；人工判为非容器/不计，**不是 GT**；它们在 V2 行恰好构成 4 个 FP。")
    A("- **rejected 4 框不是 GT**；**missing 15 个对象没有坐标**，无法参与 IoU，只单列（主 GT 框 = 36 confirmed）。")
    A("")

    # ------------------------------------------------------------- section 3
    A("## 3. 匹配与指标定义（本报告口径）")
    A("")
    A("- **GT 框**：`confirmed_boxes` 的 36 个框（xyxy 像素坐标）。**rejected 4 个不是 GT**；**missing 15 个无坐标、不进 IoU GT**。")
    A("- **预测框**：保存的 `per_image_boxes` / `proposals` 全部框（探针 conf≥0.25；V2 为跨源跨类 NMS 后 proposals）。所有类别统一当“容器候选”单类 → **类无关匹配**；跨类重复框按 FP 计（不做类内优先匹配）。")
    A("- **逐图贪心一对一匹配**：预测按 conf 降序（同分按原列表顺序），每个预测在“尚未匹配的确认 GT”里找 IoU 最大者；IoU **≥ 0.5（含）→ TP**，否则 FP；匹配后 GT 占用。一个预测最多配一个 GT、一个 GT 最多被一个预测配；未匹配 pred = FP，未匹配确认 GT = FN。")
    A("- **P/R/F1**：P = TP/(TP+FP)，R = TP/36，F1 = 2TP/(2TP+FP+FN)。逐图分母为 0 时记 0。")
    A("- **AP50**：单类、IoU 0.5。12 图全部预测按 conf 全局降序（并列：图序→图内 conf 序），累计全局 TP/FP，按每图各自贪心匹配判定 TP；**COCO 101 点插值 AP**（r = 0, 0.01, …, 1 共 101 点上取 `max precision at recall≥r` 的均值）；另报 COCO all-point 连续包络 AP（JSON）作敏感性。**不是 80 类 COCO mAP，无 maxDets 上限；本报告“mAP50”= 这个单类 AP50。**")
    A("- **missing 15（敏感性，非主指标）**：主 R/F1/AP 分母只用 36 确认框。补充 `R@51 = TP/51`、`F1@51 = 2TP/(2TP+FP+FN+15)` 与含 missing 的 AP50（把 15 个无坐标 missing 全当作“永远检不到的 FN”的假设性压力值）。")
    A("- **FP 细分**（优先级从高到低，互斥）：")
    A("  - `duplicate_of_matched_gt`：与某个**已被更高/同分预测匹配**的确认 GT 的 IoU≥0.5（跨类/同类重复框 → FP）；")
    A("  - `matches_rejected_box`：与某个人工**拒绝**的 V2 框 IoU≥0.5（语义上被人工判为非容器，如袋子；仍算 FP）；")
    A("  - `near_confirmed_gt`：与任意确认 GT 的最大 IoU 在 [0.25, 0.5)（近邻/偏移/未达阈值）；")
    A("  - `other`：与确认 GT 最大 IoU<0.25（其它/背景/别的物体）。")
    A("- **并集重建**：tiled probe 只存并集的聚合 metrics，没有 union 的 `per_image_boxes`。3 个 tiled union 与 4 个 multiscale union 由对应组件的已保存逐图框拼接后做贪心跨类 NMS（conf 降序；IoU **> 0.5** 抑制；同分保插入序；与探针文档同法）重建；**7/7 重建的 37 图保留框总数 = 探针存档 `metrics.pred`**（见 §10.1 校验表）。")
    A("- **重复行**：`tiled_full` 与 `coco_s_640` 是同模型同配置的整图重跑：37 图逐图框数/顺序一致、同序最大 IoU 0.999579、最大 conf 差 4.99e-05；存档聚合 metrics 完全相同、IoU 评估行完全相同 → **按重复行标出**，不计入 12 个 distinct-core 去重核心方法（两者 TP 集合也完全相同）。`ms` 单尺度 640/960/1280 与 imgsz 三行重复，不单列。")
    A("- **V2 循环性**：36 个 confirmed 框与 V2 proposals 的 box_id/xyxy（1 位小数）/cls 一一对应；4 个 rejected 框同理；V2 的 36 TP + 4 FP 是构造结果。")
    A("")

    # ------------------------------------------------------------- section 4
    A("## 4. 主结果表（GT = 36 个确认框；IoU≥0.5；conf 降序贪心）")
    A("")
    rows_t = []
    for m in methods:
        rows_t.append([
            f"`{m['id']}`<br>{m['label']}", role_tag(m), m["pred"], m["tp"], m["fp"], m["fn"],
            pc(m["precision"]), pc(m["recall"]), fl(m["f1"]), fl(m["ap50_101"]), pc(m["recall_incl_missing_51"]),
        ])
    table(["方法", "角色", "#pred", "TP", "FP", "FN", "P", "R (FN=36−TP)", "F1", "AP50 (101点)", "R@51†"], rows_t)
    A("† `R@51 = TP/51`：把 15 个无坐标 missing 全当 FN 的假设性计数召回（敏感性，不是主指标）。AP50 = 101 点插值单类 AP@0.5。")
    A("")
    A(f"- **非 V2 中 F1 最高**：`{diag['best_non_circular_by_f1']['id']}`（TP {diag['best_non_circular_by_f1']['tp']}、FP {diag['best_non_circular_by_f1']['fp']}、F1 {fl(diag['best_non_circular_by_f1']['f1'])}、AP50 {fl(diag['best_non_circular_by_f1']['ap50_101'])}）。")
    A(f"- **非 V2 中 AP50 最高**：`{diag['best_non_circular_by_ap50']['id']}`（AP50 {fl(diag['best_non_circular_by_ap50']['ap50_101'])}、TP {diag['best_non_circular_by_ap50']['tp']}、FP {diag['best_non_circular_by_ap50']['fp']}、F1 {fl(diag['best_non_circular_by_ap50']['f1'])}）。")
    A(f"- **非 V2 中 TP 最高**：`{diag['max_tp_non_circular']['id']}`（TP {diag['max_tp_non_circular']['tp']}/36、R {pc(diag['max_tp_non_circular']['tp']/36)}、FP {diag['max_tp_non_circular']['fp']}、P {pc(diag['max_tp_non_circular']['tp']/(diag['max_tp_non_circular']['tp']+diag['max_tp_non_circular']['fp']))}、F1 {fl(diag['max_tp_non_circular']['f1'])}、AP50 {fl(diag['max_tp_non_circular']['ap50_101'])}）。")
    A(f"- **单尺度**：@640 → @960 → @1280 的 TP 为 {m640['tp']} → {m960['tp']} → {m1280['tp']}；F1 为 {fl(m640['f1'])} → {fl(m960['f1'])} → {fl(m1280['f1'])}；AP50 为 {fl(m640['ap50_101'])} → {fl(m960['ap50_101'])} → {fl(m1280['ap50_101'])}。@640 最强。")
    A(f"- **V2（循环）**：TP {v2['tp']}/36、FP {v2['fp']}（= 4 个人工拒绝框）、P {pc(v2['precision'])}、R {pc(v2['recall'])}、F1 {fl(v2['f1'])}、AP50 {fl(v2['ap50_101'])}；R@51 {pc(v2['recall_incl_missing_51'])}。**不可作为独立精度引用。**")
    A("")

    # ------------------------------------------------------------- section 5
    A("## 5. 过检结构：FP 是什么？（重复框 / 人工拒绝框 / 近邻 / 其他）")
    A("")
    A("FP 细分按 §3 优先级互斥归类；`额外框/TP = FP/TP`（每个被命中的对象旁多出多少框）。")
    A("")
    rows_t = []
    for m in methods:
        fb = m["fp_breakdown"]
        rows_t.append([
            f"`{m['id']}`", m["pred"], m["tp"], fb["total"],
            fb["duplicate_of_matched_gt"], fb["matches_rejected_box"], fb["near_confirmed_gt"], fb["other"],
            f"{m['fp']/m['tp']:.2f}" if m["tp"] else "—",
        ])
    table(["方法", "#pred", "TP", "FP 总数", "重复框 (IoU≥.5 已匹配 GT)", "命中人工拒绝框", "近邻 GT [.25,.5)", "其他 (<.25)", "额外框/TP"], rows_t)
    A(f"- **COCO-s @640**：{m640['pred']} 框 = {m640['tp']} TP + {m640['fp']} FP；两个 FP 都**命中人工拒绝框**（#14 box3 袋子、#41 box3；IoU 1.0）。@960：{m960['pred']} 框 = {m960['tp']} TP + {m960['fp']} FP，唯一 FP 也是人工拒绝框 #14 box3（IoU .974）。@1280：{m1280['pred']} 框 = {m1280['tp']} TP + {m1280['fp']} FP（1 个 other：#25，conf .2955，max IoU .075）。→ 在这 12 张图上，COCO-s 单尺度几乎没有“背景乱框”；FP 主要来自人工已判非容器的框或个别低分 box。")
    A(f"- **切块单配置**：tiles2x2 {t2['pred']} 框 = {t2['tp']} TP + {t2['fp']} FP（0 重复、0 拒绝、{t2['fp_breakdown']['near_confirmed_gt']} 近邻、{t2['fp_breakdown']['other']} 其他）；tiles3x3 {t3['pred']} 框 = {t3['tp']} TP + {t3['fp']} FP（0 重复、0 拒绝、{t3['fp_breakdown']['near_confirmed_gt']} 近邻、{t3['fp_breakdown']['other']} 其他）。TP 反低于整图 full（{tfull['tp']} TP / {tfull['pred']} 框）：切块回映框与 V2 确认框常落在 IoU .25–.5（近邻 FP），例如 #22 的 4 个高置信切块框 IoU .34–.498；**不是重复≥.5，而是“差一点到阈值”**。")
    A(f"- **切块并集**：full+2x2 = {tu22['pred']} 框（{tu22['tp']} TP + {tu22['fp']} FP：{tu22['fp_breakdown']['duplicate_of_matched_gt']} 重复 / {tu22['fp_breakdown']['matches_rejected_box']} 拒绝 / {tu22['fp_breakdown']['near_confirmed_gt']} 近邻 / {tu22['fp_breakdown']['other']} 其他）；full+3x3 = {tu33['pred']} 框（{tu33['tp']} TP + {tu33['fp']} FP：{tu33['fp_breakdown']['duplicate_of_matched_gt']} / {tu33['fp_breakdown']['matches_rejected_box']} / {tu33['fp_breakdown']['near_confirmed_gt']} / {tu33['fp_breakdown']['other']}）；2x2+3x3 = {tu23['pred']} 框（{tu23['tp']} TP + {tu23['fp']} FP：{tu23['fp_breakdown']['duplicate_of_matched_gt']} / {tu23['fp_breakdown']['matches_rejected_box']} / {tu23['fp_breakdown']['near_confirmed_gt']} / {tu23['fp_breakdown']['other']}）。→ 2x2+3x3 额外框最多（46 框、26 FP）；full+2x2 召回最高但每 TP 0.67 个额外框。")
    noncirc_dup = sum(m["fp_breakdown"]["duplicate_of_matched_gt"] for m in noncirc)
    noncirc_rej = sum(m["fp_breakdown"]["matches_rejected_box"] for m in noncirc)
    noncirc_near = sum(m["fp_breakdown"]["near_confirmed_gt"] for m in noncirc)
    noncirc_other = sum(m["fp_breakdown"]["other"] for m in noncirc)
    A(f"- **“重复框”全貌**：非 V2 所有 13 行合计 FP 里，`duplicate_of_matched_gt` 只有 **{noncirc_dup} 个**（都在 `tiled_union_2x2_3x3`：#42 1 个、#22 1 个），`near_confirmed_gt` {noncirc_near} 个、`other` {noncirc_other} 个、`matches_rejected_box` {noncirc_rej} 个。保存框在生成时已做跨类 NMS0.5，绝大多数 ≥0.5 重叠的重复框已被压掉；因此本 GT 口径下过检主要体现为**近邻（0.25–0.5）**与**其他**框，而非 IoU≥0.5 的重复框。")
    A(f"- **多尺度并集**：640+960 = {ms640960['pred']} 框（{ms640960['tp']} TP + {ms640960['fp']} FP：{ms640960['fp_breakdown']['matches_rejected_box']} 拒绝 / {ms640960['fp_breakdown']['other']} 其他）；640+960+1280 = {msall['pred']} 框（{msall['tp']} TP + {msall['fp']} FP：{msall['fp_breakdown']['matches_rejected_box']} 拒绝 / {msall['fp_breakdown']['other']} 其他）；640+1280 与 960+1280 见 JSON。FP 仍只有 2–3 个。")
    v2fp = "、".join(f"{f['contact_index']} box{f['pred_box_id']}（conf {f['pred_conf']:.4f}）" for f in v2["fp_details"])
    A(f"- **V2（循环）**：{v2['pred']} 框 = {v2['tp']} TP + {v2['fp']} FP；4 个 FP 恰为 4 个人工拒绝框：{v2fp}；各 FP 与对应拒绝框 IoU=1.0。")
    A(f"- **V2∪tiled（探索）**：`v2_union_tiles2x2` = {vu2['pred']} 框 = {vu2['tp']} TP + {vu2['fp']} FP（{vu2['fp_breakdown']['matches_rejected_box']} 拒绝 / {vu2['fp_breakdown']['near_confirmed_gt']} 近邻 / {vu2['fp_breakdown']['other']} 其他）；`v2_union_tiled_full_2x2` 同数。因为 GT⊂V2，TP 不可能 >36；tiled 只额外加 {vu2['fp'] - v2['fp']} 个 FP（P {pc(v2['precision'])}→{pc(vu2['precision'])}、F1 {fl(v2['f1'])}→{fl(vu2['f1'])}、AP50 {fl(v2['ap50_101'])}→{fl(vu2['ap50_101'])}）。仅作诊断。")
    A("")

    # ------------------------------------------------------------- section 6
    A("## 6. 逐图结果（关键方法；单元格 = TP/GT (pred)）")
    A("")
    key_ids = [
        ("coco_s_640", "640"), ("coco_s_960", "960"), ("coco_s_1280", "1280"),
        ("tiled_tiles2x2", "t2x2"), ("tiled_tiles3x3", "t3x3"),
        ("ms_union_640_960_1280", "ms all"), ("tiled_union_full_2x2", "tU(full+2x2)"),
        ("tiled_union_full_3x3", "tU(full+3x3)"), ("v2_proposals", "V2"),
    ]
    rows_t = []
    for im in gi:
        ci = im["contact_index"]
        r = [ci, ", ".join(str(x) for x in im["confirmed_box_ids"]) or "—", im["missing_unlocalized"]]
        for mid, _ in key_ids:
            p = pi(mid, ci)
            r.append(f"{p['tp']}/{p['gt']} ({p['pred']})")
        rows_t.append(r)
    table(["#", "GT 确认 ids", "missing"] + [sh for _, sh in key_ids], rows_t)
    A("其它 7 行（`tiled_full`、`tiled_union_2x2_3x3`、4 个 `ms_union` 组合中除 ms all 的 3 行、2 个 V2∪ 探索行）逐图 `per_image` 与完整 `TP/FP/FN` 在 JSON。")
    A("")

    def ci_line(ci: str) -> str:
        parts = []
        for mid, sh in [
            ("coco_s_640", "640"), ("coco_s_960", "960"), ("coco_s_1280", "1280"),
            ("tiled_tiles2x2", "t2x2"), ("tiled_tiles3x3", "t3x3"),
            ("tiled_union_full_2x2", "tU(full+2x2)"), ("tiled_union_full_3x3", "tU(full+3x3)"),
            ("ms_union_640_960_1280", "ms all"), ("v2_proposals", "V2"),
        ]:
            p = pi(mid, ci)
            parts.append(f"{sh} {p['tp']}/{p['gt']}")
        return "；".join(parts)

    A("**逐图要点（动态取数）：**")
    A("")
    notes = {
        "#14": "b4（V2 conf .3446）只被 2x2 系（t2x2、tU(full+2x2)、tU(2x2+3x3)）拿到；b1/b2 稳定",
        "#19": "唯一确认框 b2（conf .2789）只有 2x2 系命中（t2x2、tU(full+2x2)、tU(2x2+3x3)；640/960/1280、3x3 全漏）",
        "#28": "640/960 均 2/2；1280 掉到 0/2（高分辨率不是单调更好）",
        "#42": "4 个确认框里 b2（cup .5145）、b4（bottle .2571）对全部 12 个去重核心方法 0 命中；b3（storage bottle .4428）只被 3x3 系命中；tU(full+3x3) 2/4 是该图最高非 V2",
        "#18": "b1/b2 被全部 12 个去重核心方法命中（V2 conf .787/.675），但 tiled 系框数最多（t2x2 5 框、tU(full+2x2) 5、tU(full+3x3) 4、tU(2x2+3x3) 7 框）",
        "#34": "b2（storage bottle .3533）全 0 命中；b1 全中、b3 只被 8 个方法命中",
        "#41": "3 确认 + 1 missing；b2（cup .4336）、b4（bottle .2959）全 0 命中，仅 b1 被多数方法命中；640/960 也只 1/3",
        "#45": "b5（cup .5331）全 0 命中；b1/b4 在 1280 丢失；tiled2x2 只 2/5",
        "#25": "7 个 storage bottle；b4–b7 全 0 命中（conf .5575/.3441/.3185/.308）；b3 只被 640 漏（其余 11 个核心方法命中）",
        "#37": "GT=0（missing 4）：没有确认框，任何预测只计 FP",
        "#36": "唯一确认框 b1（storage bottle .3203）仅 V2 命中；全部 13 个非 V2 行 TP 合计 0；missing 6",
        "#22": "b5（bottle .3368）只被 2x2 系（t2x2、tU(full+2x2)、tU(2x2+3x3)）命中；b1–b4 多数命中；tU(full+2x2) 5/5 全中该图，t2x2 只 2/5（4 个近邻 FP，IoU .34–.498）。该图另有 4 个 missing 无坐标 → 计数级最多 5/9；IoU 确认框召回本身 640 4/5、tU(full+2x2) 5/5",
    }
    for im in gi:
        ci = im["contact_index"]
        A(f"- **{ci}**（确认 {im['gt_confirmed']}，missing {im['missing_unlocalized']}）：{ci_line(ci)}。{notes.get(ci, '')}。")
    A("")
    p37_list = "、".join(f"`{mid}` {M[mid]['per_image'][n37]['pred']} 框" for mid in M if M[mid]["per_image"][n37]["pred"] > 0)
    A(f"- **#37 细节**：GT=0 无法算 R；有预测的只有：{p37_list}（其余 0 框）。其中 V2 的 1 框是人工拒绝框；tiled3x3 / tU(full+3x3) / tU(2x2+3x3) 各 1 个 other FP。→ 该图只给这些行增加 FP、不提供 TP。")
    tp_nonv2_36 = sum(M[mid]["per_image"][n36]["tp"] for mid in M if not M[mid]["circular"])
    A(f"- **#36 细节**：只有 1 个确认框（`storage bottle`，V2 conf .3203），13 个非 V2 行 TP 合计 {tp_nonv2_36}（V2=1 是 GT 构造）；6 个 missing 没有任何坐标。")
    A("")
    # ------------------------------------------------------------- section 7
    A("## 7. 对象级可检出性：哪些确认框被哪些模型框对上？")
    A("")
    A("- **去重核心 12 方法** = `coco_s_640/960/1280`、`tiled_tiles2x2/3x3`、3 个 tiled union、4 个 ms union 组合（`tiled_full` 是 640 的重复行、V2 及 V2∪ 探索行是循环/含 V2，均**不计入**该 12 方法命中数）。")
    hist = det["histogram_n_distinct_core_matched"]
    hist_s = "、".join(f"{k} 个命中→{hist[k]} 框" for k in sorted(hist, key=int) if hist[k] > 0)
    mean_hits = sum(r["n_distinct_core_matched"] for r in rows_det) / len(rows_det)
    A(f"- **命中数分布（去重核心 12 方法）**：{hist_s}；平均 {mean_hits:.2f}/12。→ {len(all12_rows)} 个全中（12/12）、{len(zero_rows)} 个全漏（0/12）；无 1–2 命中（分布呈两极）。")
    A("")
    cls_rows = []
    for cls in ("bottle", "storage bottle", "cup"):
        rs = [r for r in rows_det if r["gt_cls"] == cls]
        z = [r for r in rs if r["n_distinct_core_matched"] == 0]
        zdesc = "、".join(f"{r['contact_index']} b{r['gt_box_id']}" for r in z) if z else "—"
        cls_rows.append([
            f"`{cls}`", len(rs), len(z), f"{sum(r['n_distinct_core_matched'] for r in rs) / len(rs):.2f}", zdesc,
        ])
    table(["确认类", "确认框数", "0 命中框数", "平均命中/12", "0 命中框（# box）"], cls_rows)
    A(f"- **类别差异明显**：`storage bottle`（YW 系类，COCO 代理只做 bottle/cup/wine glass）11 框里 6 框对 12 个核心方法全 0 命中、平均命中仅 4.09；`bottle` 16 框 2 个 0 命中（平均 7.88）；`cup` 9 框 3 个 0 命中（平均 6.56）。V2 提案来源中 `yw_l` 8、`m:lab_terms` 5、`l:broad_bottle` 2、`m:broad_bottle` 1（共 16 框），零命中 11 框的来源：`yw_l` 4、`m:lab_terms` 3、`coco_l` 2、`coco_m` 1、`l:broad_bottle` 1。")
    A(f"- **零命中不是单纯低 conf**：11 个 0 命中框的 V2 conf 范围 {min(r['gt_v2_conf'] for r in zero_rows):.4f}–{max(r['gt_v2_conf'] for r in zero_rows):.4f}，其中 #25 b4 .5575、#45 b5 .5331、#42 b2 .5145 均在 .5 以上；同时也有 .2571（#42 b4）、.2959（#41 b4）、.308（#25 b7）等低分框。")
    A(f"- **全中的 {len(all12_rows)} 框**：V2 conf 范围 {min(r['gt_v2_conf'] for r in all12_rows):.4f}–{max(r['gt_v2_conf'] for r in all12_rows):.4f}（分布较宽）。**V2 对全部 36 框命中是构造性的**（不是检测能力信号）。")
    A("")
    A("### 7.1 11 个“去重核心 12 方法全 0 命中”的确认框")
    A("")
    rows_t = [[r["contact_index"], r["gt_box_id"], f"`{r['gt_cls']}`", f"{r['gt_v2_conf']:.4f}", "、".join(r["gt_sources"])] for r in zero_rows]
    table(["#", "box_id", "确认类", "V2 conf", "V2 来源"], rows_t)
    A("")
    A("### 7.2 4 个“只被切块系方法命中（3/12）”的确认框")
    A("")
    rows_t = [[r["contact_index"], r["gt_box_id"], f"`{r['gt_cls']}`", f"{r['gt_v2_conf']:.4f}", "、".join(short_core[m] for m in r["distinct_core_matched"])] for r in hit3_rows]
    table(["#", "box_id", "确认类", "V2 conf", "命中的去重核心方法"], rows_t)
    A("- 这 4 框的 V2 conf 均较低（.2789–.4428）：#14 b4、#19 b2、#22 b5 仅 2x2 系（t2x2、tU2、tU23），#42 b3 仅 3x3 系（t3x3、tU3、tU23）。它们在整图 640/960/1280 与 ms union 中全部漏检。")
    A("")

    # ------------------------------------------------------------- section 8
    A("## 8. 诊断性洞察（V2 vs tiled/full 仅相对诊断，非验收）")
    A("")
    add22 = sorted(tset("tiled_union_full_2x2") - tset("coco_s_640"))
    add33 = sorted(tset("tiled_union_full_3x3") - tset("coco_s_640"))
    add23 = sorted(tset("tiled_union_2x2_3x3") - tset("coco_s_640"))
    lost23 = sorted(tset("coco_s_640") - tset("tiled_union_2x2_3x3"))
    add_ms = sorted(tset("ms_union_640_960") - tset("coco_s_640"))
    lost_ms = sorted(tset("coco_s_640") - tset("ms_union_640_960"))

    def fmt_set(items: list[tuple[str, int]]) -> str:
        return "、".join(f"{c} b{b}" for c, b in items) if items else "无"

    lost_ms_txt = "无丢失 TP" if not lost_ms else f"丢失 {fmt_set(lost_ms)}"

    A(f"1. **单尺度 COCO-s：@640 最好；@960 少 1 TP；@1280 明显退步。** @640 {m640['tp']}/36（F1 {fl(m640['f1'])}、AP {fl(m640['ap50_101'])}、FP {m640['fp']}）> @960 {m960['tp']}/36（F1 {fl(m960['f1'])}、AP {fl(m960['ap50_101'])}、FP {m960['fp']}）> @1280 {m1280['tp']}/36（F1 {fl(m1280['f1'])}、AP {fl(m1280['ap50_101'])}、FP {m1280['fp']}）。@960 唯一 FP 是人工拒绝框，但 TP 反少 1；@1280 仅 1 FP 却漏掉 #28 全部 2 框、#42 全部 4 框、#41 全部 3 框等。")
    A(f"2. **多尺度并集：640+960 是非 V2 F1 最佳（{fl(ms640960['f1'])}），但相对 640 只多 1 TP（新增 {fmt_set(add_ms)}；{lost_ms_txt}），FP 仍 {ms640960['fp']}（均人工拒绝框）；AP50 {fl(ms640960['ap50_101'])}。** 640+960+1280 的 AP50 最高（{fl(msall['ap50_101'])}），但 FP {msall['fp']}（+1 other），F1 {fl(msall['f1'])} 略低。并集不可加：多个尺度的框经 NMS0.5 合并到同一 GT；相对 640 只新增 #25 b3（640 漏、960/1280 有）。")
    A(f"3. **切块单配置按本 GT（=V2 框坐标）IoU≥0.5 口径反而更差，但切块确有独有命中。** t2x2：TP {t2['tp']}/{t2['pred']}（F1 {fl(t2['f1'])}、AP {fl(t2['ap50_101'])}）；t3x3：TP {t3['tp']}/{t3['pred']}（F1 {fl(t3['f1'])}、AP {fl(t3['ap50_101'])}）；都低于整图 full（TP {tfull['tp']} / {tfull['pred']} 框）。原因：切块回映框相对 V2 框常只到 IoU .25–.5（近邻 FP：t2x2 {t2['fp_breakdown']['near_confirmed_gt']}、t3x3 {t3['fp_breakdown']['near_confirmed_gt']}；#22 4 个高置信框 IoU .34–.498 同时使对应 GT 未匹配），**不能据此断言“切块检测更差”**，只能断言“相对 V2 框坐标的 IoU≥.5 口径下更差”；需独立重画 GT 才能判断真实定位质量。切块独有找回的 4 个低 conf 框（§7.2）说明其补充价值。")
    A(f"4. **切块并集：full+2x2 召回最高（TP {tu22['tp']}/36={pc(tu22['recall'])}），full+3x3 更保守（TP {tu33['tp']}、FP {tu33['fp']}、F1 {fl(tu33['f1'])}、AP {fl(tu33['ap50_101'])}），2x2+3x3 过检最多（{tu23['pred']} 框、TP {tu23['tp']}、FP {tu23['fp']}、F1 {fl(tu23['f1'])}）。** 相对整图 full（TP 20 / 22 框）：full+2x2 新增 [{fmt_set(add22)}]、无丢失 TP，FP 2→{tu22['fp']}；full+3x3 新增 [{fmt_set(add33)}]、无丢失 TP，FP 2→{tu33['fp']}；2x2+3x3 新增 [{fmt_set(add23)}]、丢失 [{fmt_set(lost23)}]，FP 2→{tu23['fp']}。full+2x2 是“召回优先”的非 V2 诊断候选（F1 .632、AP .493 低于 ms 640+960 的 .712/.575），仅诊断。")
    A(f"5. **V2 循环自证**：TP {v2['tp']}/36、FP {v2['fp']}（全部人工拒绝）、P {pc(v2['precision'])}、R {pc(v2['recall'])}、F1 {fl(v2['f1'])}、AP50 {fl(v2['ap50_101'])}；只是 GT 来自 V2 的构造性上限，不是独立精度。")
    A(f"6. **V2∪切块（探索）**：{vu2['pred']} 框 = {vu2['tp']} TP + {vu2['fp']} FP（4 拒绝 + 7 近邻 + 7 其他），P {pc(vu2['precision'])}、F1 {fl(vu2['f1'])}、AP50 {fl(vu2['ap50_101'])}；因为 GT⊂V2，TP 不可能增加，tiled 只多 {vu2['fp'] - v2['fp']} 个 FP。这恰好暴露 GT 偏差，不能反过来说 tiled 没用。")
    A(f"7. **missing 15（无坐标）**：按图像 #41 1、#37 4、#36 6、#22 4。主 R 只对 36 确认框；若把 15 当 FN（R@51）：V2 {pc(v2['recall_incl_missing_51'])}（上限），非 V2 最高 `{best_incl['id']}` {pc(best_incl['recall_incl_missing_51'])}（{best_incl['tp']}/51），COCO-s@640 {pc(m640['recall_incl_missing_51'])}、ms 640+960 {pc(ms640960['recall_incl_missing_51'])}。真实“全对象召回”只会更低（missing 连框都没有）；**不要把主 R 当全对象召回**。")
    A(f"8. **逐图/逐对象难例**：36 确认框中 {len(zero_rows)} 个对 12 去重核心方法全 0 命中（storage bottle 6/11 全 0；`bottle` 2/16、`cup` 3/9）；#36 仅 V2 命中；#37 无确认 GT。零命中并非都低分（最高 .5575），高分辨/切块也不能稳定覆盖（#28 1280 0/2、#42 960 0/4、#41 1280 0/3）。完整 36 框明细见附录 A。")
    A("")

    # ------------------------------------------------------------- section 9
    A("## 9. 局限与禁止性声明")
    A("")
    A("- **不是验收、不是 Go、不是独立测试、不是 blind、不是总体估计。** 禁止引用本报告宣称独立 mAP≥90、达标或自动确认。")
    A("- **非独立/循环**：GT 框是人工接受的 V2 提案（同 box_id、xyxy 舍入 1 位小数）；V2 的结果是构造性自洽（36 TP、4 个人工拒绝 FP）。V2∪tiled 探索行同样含 V2、循环。")
    A("- **12 张选定图 / 36 框 / tiny**：非随机抽样；#37 确认 0 框（4 missing）、#36 仅 1 确认框（6 missing）；每个框≈2.78% 的 R；AP50 数值不稳定。")
    A("- **15 个 missing 无坐标**：不计入 IoU GT；主 R（TP/36）不是全对象召回。若把 15 当 FN，R 上限 36/51=70.59%，实际 R@51 更低（见 §4）。")
    A("- **GT 坐标不是人工重画**：坐标是 V2 提案框；其他模型框与 V2 框 IoU<0.5 即 FN/FP，不能据此判断视觉上是否检到（tiled 系尤甚：切块框常落在 .25–.5 近邻区）。")
    A("- **单类、类无关、固定阈值**：所有预测类都视作容器候选；跨类重复框计 FP；未做按类 AP、未做 conf 阈值 sweep、未做匹配变体（不同 IoU 阈值/排序规则）敏感性；AP50 是单类，不是 COCO 80 类 mAP；无 maxDets 上限。")
    A("- **并集是重建**：tiled union / multiscale union 无保存的 `per_image_boxes`；按探针文档同法 NMS0.5 重建，37 图保留总数与存档 `metrics.pred` 7/7 完全一致，但逐图 union 框未在原探针文件里独立保存。`tiled_full`≈`coco_s_640` 非逐位相同（最大 IoU .999579、conf 差 4.99e-05），聚合指标与 IoU 评估行相同，按重复行处理。")
    A("- **V2∪tiled 探索行**：包含 V2 → GT 必然全中；只展示“在 GT⊂V2 的偏置下加 tiled 只加 FP”，不能评价 tiled 的真实增益/无用。")
    A("- **旧计数指标不可比**：旧 gt245/GT241 等是场景计数粗评、无 bbox GT；本报告是新的框级 IoU 评估（仅 12 图），不得混用或替代。")
    A("- **零 API / 零推理 / 零训练 / 未改数据、默认、blind；仅写 3 个新文件；无 commit/push。**")
    A("")

    # ------------------------------------------------------------- section 10
    A("## 10. 复现、输入与校验")
    A("")
    A("```bash")
    A("python -X utf8 scripts/a3_object_iou_eval_r744.py")
    A("```")
    A("")
    A("stdlib only；读取下表 5 个既有 JSON；写 `reports/fusion/a3_object_iou_eval_r744.json` 与 `reports/fusion/a3_object_iou_eval_r744.md`；零网络、零模型、零推理。")
    A("")
    rows_t = [[f"`{inp['file']}`", inp["bytes"], f"`{inp['sha256']}`"] for inp in out["inputs"]]
    table(["输入文件", "bytes", "sha256"], rows_t)
    A("### 10.1 并集重建校验（37 图总量 vs 探针存档）")
    A("")
    rows_t = []
    for c in checks["union_reconstruction"]:
        rows_t.append([
            f"`{c['union_key']}`", " + ".join(f"`{x}`" for x in c["components"]),
            c["raw_boxes_all37"], c["reconstructed_boxes_all37"], c["stored_probe_pred_all37"], "是" if c["exact_match"] else "**否**",
        ])
    table(["并集 key", "组件", "37 图原始框", "重建保留", "探针存档 pred", "一致"], rows_t)
    tf = checks["tiled_full_vs_coco_s_640"]
    vr = checks["v2_gt_rounding"]
    A(f"- `tiled_full` vs `coco_s_640`：37 图逐图框数一致（不一致图数 {len(tf['count_mismatch_images'])}）；同序最大 IoU {tf['max_iou_same_order']}、最大 conf 绝对差 {tf['max_conf_abs_diff']}；`exact_identical={tf['exact_identical']}`、`functionally_duplicate={tf['functionally_duplicate']}`、`stored_metrics_equal={tf['stored_metrics_equal']}` → 两行 TP/FP/F1/AP50 完全相同，按重复行处理。")
    A(f"- GT xyxy vs V2 proposal xyxy（按 `box_id` 配对，36 confirmed + 4 rejected）：最大绝对坐标差 **{vr['max_abs_xyxy_diff_gt_vs_v2']}**（GT 存 1 位小数；容差 {vr['tolerance']}）；box_id、cls 全部一致。")
    A("- 脚本内断言（运行即校验）：12 图 / 36 confirmed / 4 rejected / 15 missing / 0 unclear；每图 `tp+fn==gt_count`、`tp+fp==pred_count`；V2 matched 集合 == 全部 36 个 (contact_index, box_id)；V2 FP 集合 == 4 个 rejected (contact_index, box_id)；7 个 union 重建 37 图总量 == 探针存档 `metrics.pred`；GT/V2 坐标差 ≤0.051。")
    A("")

    # ------------------------------------------------------------- appendix
    A("## 附录 A：36 个确认框逐框可检出性（去重核心 12 方法；V2 全部命中是构造性的，未计入）")
    A("")
    A("命中明细：命中数 ≤6 时列“中: …”，>6 时列“漏: …”；`t2`=tiled_tiles2x2、`t3`=tiled_tiles3x3、`tU2`=tiled_union_full_2x2、`tU3`=tiled_union_full_3x3、`tU23`=tiled_union_2x2_3x3、`m64+96`=ms_union_640_960、`m64+128`=ms_union_640_1280、`m96+128`=ms_union_960_1280、`mAll`=ms_union_640_960_1280。")
    A("")
    rows_t = []
    for r in rows_det:
        n = r["n_distinct_core_matched"]
        if n == 12:
            det_s = "全中"
        elif n == 0:
            det_s = "全漏"
        elif n <= 6:
            det_s = "中: " + ", ".join(short_core[m] for m in r["distinct_core_matched"])
        else:
            det_s = "漏: " + ", ".join(short_core[m] for m in r["distinct_core_missed"])
        rows_t.append([
            r["contact_index"], r["gt_box_id"], f"`{r['gt_cls']}`", f"{r['gt_v2_conf']:.4f}",
            "、".join(r["gt_sources"]), f"{n}/12", det_s,
        ])
    table(["#", "box", "确认类", "V2 conf", "V2 来源", "命中/12", "命中明细"], rows_t)
    A("")
    A(f"> 生成：{out['generated_at']}；schema `{out['schema']}` v{out['version']}；完整逐方法逐图 `per_image`、`matched_pairs`、`fn_details`、`fp_details`、`pr_curve` 与 36 框 `gt_box_detectability` 在 JSON。")
    return "\n".join(L)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A3 reconciled container scene-count evaluation under r741 human bbox clarification.

Old container GT = 241 over 37 numeric rows; new GT = 240 after the user's final
bbox/voice confirmations:
  #14 4->3, #18 3->2, #19 2->1, #28 3->2, #41 3->4, #42 5->4, #45 2->5
  (#34 stays 3; #41's missing object is counted in GT=4 as a missing box-less object).

This script is deliberately offline and read-only for inputs:
  * NO model inference, NO API calls, NO edits to existing JSON/CSV/MD/blind/default.
  * It reads existing per-image predictions/boxes from reports/fusion/*.json.
  * For probes that only stored aggregate old metrics for unions/ensembles
    (COCO-s tiled unions, COCO-s multiscale unions, lightweight ensembles), the
    per-image pred counts are re-derived from the SAVED per-image boxes with the
    same greedy cross-class NMS@0.5 merge. The old (GT241) aggregates are then
    reproduced exactly against the stored old metrics before recomputing GT240.
  * Scene-count metric only: TP=min(gt,pred), FP=max(0,pred-gt), FN=max(0,gt-pred)
    per image. This is a count-level ceiling, NOT bbox matching/mAP and NOT acceptance.

It writes only:
  reports/fusion/a3_reconciled_eval_r741.json
  reports/fusion/a3_reconciled_eval_r741.md
Run:  .venv\\Scripts\\python.exe scripts\\a3_reconciled_eval_r741.py
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
OUT_JSON = FUSION / "a3_reconciled_eval_r741.json"
OUT_MD = FUSION / "a3_reconciled_eval_r741.md"

SCHEMA = "a3-reconciled-eval-r741-v1"
ROUND = "r741"
OLD_GT_SUM = 241
NEW_GT_SUM = 240
NUMERIC_ROWS = 37
POSITIVE_IMAGES = 26
ZERO_GT_IMAGES = 11
NMS_IOU = 0.5

# (label, low, high) -- high is inclusive; >10 starts at 11 (same as V2's "11-+" label).
BUCKETS = (("0", 0, 0), ("1-3", 1, 3), ("4-10", 4, 10), (">10", 11, 10**9))
TRACKED_BUCKETS = ("1-3", "4-10", ">10")

# Final user bbox/voice clarifications (hard-coded expected map; independently
# asserted against a3_bbox_human_confirmations.json and a3_labeling_filled.csv).
GT_UPDATES = {
    "#14": 3,
    "#18": 2,
    "#19": 1,
    "#28": 2,
    "#41": 4,
    "#42": 4,
    "#45": 5,
}
GT_CONFIRMED_UNCHANGED = {"#34": 3}
GT_UPDATE_NOTES = {
    "#14": "1,2,4 保温杯算容器；3 是袋子不算 -> GT 4→3",
    "#18": "两框均为容器 -> GT 3→2（旧 GT 3 中未另计漏项）",
    "#19": "只算 1 个塑料罐 -> GT 2→1；框号不参与计数指标（确认记录 plastic_jar_box_id=2），无影响",
    "#28": "两个罐子均确认 -> GT 3→2",
    "#41": "1,2,4 确认容器（3 是窗户不算）+ 漏计 1 个 -> GT 3→4（missing1 计入 GT；无预测框对应项）",
    "#42": "4 个提案框均确认正确 -> GT 5→4",
    "#45": "5 个框全部确认正确 -> GT 2→5",
}

INPUT_FILES = (
    "a3_labeled_lanes_43.json",
    "a3_coco_s_imgsz_probe.json",
    "a3_bbox_proposals_v2.json",
    "a3_coco_s_tiled_probe.json",
    "a3_coco_s_multiscale_union_probe.json",
    "a3_lightweight_ensemble_probe.json",
    "a3_bbox_human_confirmations.json",
    "a3_labeled_scene_eval_45.json",
    "a3_labeling_filled.csv",
)

OLD_GT_DOCS_SUPERSEDED = [
    "reports/fusion/a3_labeled_scene_eval_45.md/.json",
    "reports/fusion/a3_coco_s_imgsz_probe.md/.json",
    "reports/fusion/a3_bbox_proposals_v2.md/.json",
    "reports/fusion/a3_coco_s_tiled_probe.md/.json",
    "reports/fusion/a3_coco_s_multiscale_union_probe.md/.json",
    "reports/fusion/a3_lightweight_ensemble_probe.md/.json",
]


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r4(x: float | None) -> float | None:
    return None if x is None else round(float(x), 4)


def rate_triplet(tp: int, pred: int, fn: int) -> tuple[float | None, float | None, float | None]:
    """Raw (unrounded) precision, recall, F1 as used by the old probes."""
    gt = tp + fn
    fp = pred - tp
    p = (tp / pred) if pred else None
    r = (tp / gt) if gt else None
    f1 = (2 * tp / (2 * tp + fp + fn)) if tp else None
    return p, r, f1


def raw_rates(m: dict[str, Any]) -> tuple[float | None, float | None, float | None]:
    return rate_triplet(m["tp"], m["pred"], m["fn"])


def bucket_of(gt: int) -> str:
    if gt == 0:
        return "0"
    if gt <= 3:
        return "1-3"
    if gt <= 10:
        return "4-10"
    return ">10"


def box_iou(a: list[float], b: list[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def greedy_nms(boxes: Iterable[dict[str, Any]], thr: float = NMS_IOU) -> list[dict[str, Any]]:
    """Greedy cross-class NMS: conf descending, suppress IoU > thr.

    Replicates the saved-box merge documented by the old probes. It operates
    only on already-saved boxes (no inference). Stable insertion order breaks ties.
    """
    kept: list[dict[str, Any]] = []
    for b in sorted(list(boxes), key=lambda x: -float(x["conf"])):
        if all(box_iou(b["xyxy"], k["xyxy"]) <= thr for k in kept):
            kept.append(b)
    return kept


# ---------------------------------------------------------------------------
# GT reconciliation
# ---------------------------------------------------------------------------
def build_gt() -> dict[str, Any]:
    lanes = load_json(FUSION / "a3_labeled_lanes_43.json")
    img = load_json(FUSION / "a3_coco_s_imgsz_probe.json")
    v2 = load_json(FUSION / "a3_bbox_proposals_v2.json")
    tiled = load_json(FUSION / "a3_coco_s_tiled_probe.json")
    ms = load_json(FUSION / "a3_coco_s_multiscale_union_probe.json")
    light = load_json(FUSION / "a3_lightweight_ensemble_probe.json")
    conf = load_json(FUSION / "a3_bbox_human_confirmations.json")
    scene = load_json(FUSION / "a3_labeled_scene_eval_45.json")

    selected = lanes["images_selected"]
    assert len(selected) == 43, f"expected 43 selected images, got {len(selected)}"
    by_ci = {s["contact_index"]: s for s in selected}
    assert len(by_ci) == len(selected), "duplicate contact_index in images_selected"
    numeric_rows = [s for s in selected if s.get("container_gt") is not None]
    assert len(numeric_rows) == NUMERIC_ROWS, f"numeric rows {len(numeric_rows)} != {NUMERIC_ROWS}"

    names: list[str] = []
    old_gt: dict[str, int] = {}
    for s in numeric_rows:
        v = s["container_gt"]
        assert float(v).is_integer(), f"non-integer container GT in lanes: {s['contact_index']}={v}"
        if s["name"] in old_gt:
            raise AssertionError("duplicate image name in numeric rows")
        names.append(s["name"])
        old_gt[s["name"]] = int(v)

    assert len(old_gt) == NUMERIC_ROWS
    assert sum(old_gt.values()) == OLD_GT_SUM, f"old GT sum {sum(old_gt.values())} != {OLD_GT_SUM}"
    old_pos = sum(1 for v in old_gt.values() if v > 0)
    old_zero = sum(1 for v in old_gt.values() if v == 0)
    assert old_pos == POSITIVE_IMAGES and old_zero == ZERO_GT_IMAGES, (old_pos, old_zero)

    # ---- apply the seven clarified counts; cross-check confirmation records ----
    records = conf["records"]
    new_gt = dict(old_gt)
    for ci, new_value in GT_UPDATES.items():
        assert ci in by_ci, f"update contact_index {ci} not in images_selected"
        name = by_ci[ci]["name"]
        old_value = old_gt[name]
        rec = records[ci]
        assert int(rec["gt_container_previous"]) == old_value, (
            f"{ci}: confirmation previous {rec['gt_container_previous']} != lane old GT {old_value}"
        )
        assert int(rec["gt_container_updated"]) == new_value, (
            f"{ci}: confirmation updated {rec['gt_container_updated']} != expected {new_value}"
        )
        new_gt[name] = int(new_value)
    for ci, expected in GT_CONFIRMED_UNCHANGED.items():
        name = by_ci[ci]["name"]
        assert old_gt[name] == expected, f"{ci}: old GT {old_gt[name]} != confirmed unchanged {expected}"
        assert int(records[ci]["gt_container_updated"]) == expected
        assert new_gt[name] == expected

    numeric_cis = {s["contact_index"] for s in numeric_rows}
    actually_changed = {
        ci for ci in numeric_cis
        if old_gt[by_ci[ci]["name"]] != new_gt[by_ci[ci]["name"]]
    }
    assert actually_changed == set(GT_UPDATES), (actually_changed, set(GT_UPDATES))
    assert sum(new_gt.values()) == NEW_GT_SUM, f"new GT sum {sum(new_gt.values())} != {NEW_GT_SUM}"
    assert len(new_gt) == NUMERIC_ROWS
    new_pos = sum(1 for v in new_gt.values() if v > 0)
    new_zero = sum(1 for v in new_gt.values() if v == 0)
    assert new_pos == POSITIVE_IMAGES and new_zero == ZERO_GT_IMAGES, (new_pos, new_zero)
    assert {n for n in old_gt if old_gt[n] > 0} == {n for n in new_gt if new_gt[n] > 0}, (
        "positive-image set changed -- anyhit/zeroGT deltas would not be zero"
    )
    assert all(v >= 1 for n, v in new_gt.items() if old_gt[n] > 0)

    # ---- independent CSV cross-check (updated a3_labeling_filled.csv) ----
    csv_path = FUSION / "a3_labeling_filled.csv"
    csv_num: dict[str, int] = {}
    csv_status: dict[str, str] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            csv_status[row["contact_index"]] = row.get("annotation_status", "")
            raw = (row.get("container_count_gt") or "").strip()
            try:
                csv_num[row["contact_index"]] = int(float(raw))
            except ValueError:
                continue
    assert len(csv_num) == NUMERIC_ROWS, f"CSV numeric rows {len(csv_num)} != {NUMERIC_ROWS}"
    assert sum(csv_num.values()) == NEW_GT_SUM, f"CSV numeric container sum {sum(csv_num.values())} != 240"
    for ci, name in ((s["contact_index"], s["name"]) for s in numeric_rows):
        assert csv_num.get(ci) == new_gt[name], (
            f"CSV/lane-reconciled mismatch at {ci}: csv={csv_num.get(ci)} new={new_gt[name]}"
        )
    approx_rows = sorted(
        (ci for ci in csv_num if csv_status.get(ci) != "user_wechat_confirmed" and "approx" in csv_status.get(ci, "")),
        key=lambda c: int(c[1:]),
    )
    # Prefer explicit approx_* statuses; also expose all non-single-confirmed statuses for audit.
    non_exact_status: dict[str, str] = {
        ci: csv_status.get(ci, "") for ci in csv_num
        if csv_status.get(ci, "") not in ("user_wechat_confirmed", "single_user_wechat", "bbox_reconciled_user_wechat")
    }

    # ---- per-image GT rows ----
    gt_rows: list[dict[str, Any]] = []
    for s in numeric_rows:
        ci = s["contact_index"]
        name = s["name"]
        o = old_gt[name]
        n = new_gt[name]
        rec = records.get(ci)
        note = GT_UPDATE_NOTES.get(ci)
        if ci in GT_CONFIRMED_UNCHANGED:
            note = "确认 1,2,3 都是容器，与旧 GT=3 一致；GT 不变"
        gt_rows.append({
            "contact_index": ci,
            "image": name,
            "old_gt": o,
            "new_gt": n,
            "delta": n - o,
            "changed": o != n,
            "bucket_old": bucket_of(o),
            "bucket_new": bucket_of(n),
            "note": note or "",
            "confirmation_status": rec.get("status") if rec else None,
            "csv_annotation_status": csv_status.get(ci),
        })

    # ---- changed rows detail ----
    updates: list[dict[str, Any]] = []
    for ci in sorted(GT_UPDATES, key=lambda c: int(c[1:])):
        name = by_ci[ci]["name"]
        o = old_gt[name]
        n = new_gt[name]
        rec = records.get(ci, {})
        item: dict[str, Any] = {
            "contact_index": ci,
            "image": name,
            "old_gt": o,
            "new_gt": n,
            "delta": n - o,
            "bucket_old": bucket_of(o),
            "bucket_new": bucket_of(n),
            "note": GT_UPDATE_NOTES[ci],
            "confirmation_status": rec.get("status"),
            "confirmed_ids": rec.get("confirmed_ids"),
            "rejected_ids": rec.get("rejected_ids"),
            "missing_reported": rec.get("missing_reported"),
            "raw_reply_segment": rec.get("raw_reply_segment"),
        }
        if "plastic_jar_box_id" in rec:
            item["plastic_jar_box_id"] = rec.get("plastic_jar_box_id")
        updates.append(item)

    ci34 = "#34"
    name34 = by_ci[ci34]["name"]
    confirmed_unchanged = {
        "contact_index": ci34,
        "image": name34,
        "old_gt": old_gt[name34],
        "new_gt": new_gt[name34],
        "note": "用户确认 1,2,3 都是容器，与旧 GT=3 一致；CSV annotation_status 仍为 approx_user_wechat（值不变）",
        "confirmation_status": records.get(ci34, {}).get("status"),
        "csv_annotation_status": csv_status.get(ci34),
    }

    def bucket_summary(gt: dict[str, int]) -> list[dict[str, Any]]:
        out = []
        for key, lo, hi in BUCKETS:
            ns = [n for n in names if lo <= gt[n] <= hi]
            out.append({"bucket": key, "images": len(ns), "gt": int(sum(gt[n] for n in ns))})
        return out

    return {
        "lanes": lanes,
        "img_probe": img,
        "v2": v2,
        "tiled": tiled,
        "ms_probe": ms,
        "light": light,
        "confirmations": conf,
        "scene_eval": scene,
        "names": names,
        "by_ci": by_ci,
        "old_gt": old_gt,
        "new_gt": new_gt,
        "numeric_rows": numeric_rows,
        "gt_rows": gt_rows,
        "updates": updates,
        "confirmed_unchanged": confirmed_unchanged,
        "changed_cis": sorted(GT_UPDATES, key=lambda c: int(c[1:])),
        "bucket_summary_old": bucket_summary(old_gt),
        "bucket_summary_new": bucket_summary(new_gt),
        "csv_num": csv_num,
        "approx_rows": approx_rows,
        "non_exact_status": non_exact_status,
    }


# ---------------------------------------------------------------------------
# metric core
# ---------------------------------------------------------------------------
def compute_metrics(pred: dict[str, int], gt: dict[str, int]) -> dict[str, Any]:
    names = list(gt)
    if set(pred) != set(names):
        raise AssertionError(f"pred keys mismatch: missing={set(names)-set(pred)} extra={set(pred)-set(names)}")
    for n in names:
        if not isinstance(pred[n], int) or isinstance(pred[n], bool) or pred[n] < 0:
            raise AssertionError(f"bad pred count {n}: {pred[n]!r}")
    g = int(sum(gt.values()))
    p_total = int(sum(pred.values()))
    tp = int(sum(min(gt[n], pred[n]) for n in names))
    fp = int(sum(max(0, pred[n] - gt[n]) for n in names))
    fn = int(sum(max(0, gt[n] - pred[n]) for n in names))
    assert tp + fp == p_total, (tp, fp, p_total)
    assert tp + fn == g, (tp, fn, g)
    prec, rec, f1 = rate_triplet(tp, p_total, fn)

    buckets: list[dict[str, Any]] = []
    for key, lo, hi in BUCKETS:
        ns = [n for n in names if lo <= gt[n] <= hi]
        bg = int(sum(gt[n] for n in ns))
        bp = int(sum(pred[n] for n in ns))
        bt = int(sum(min(gt[n], pred[n]) for n in ns))
        bfp = int(sum(max(0, pred[n] - gt[n]) for n in ns))
        bfn = int(sum(max(0, gt[n] - pred[n]) for n in ns))
        assert bt + bfp == bp and bt + bfn == bg, (key, bt, bfp, bp, bfn, bg)
        buckets.append({
            "bucket": key,
            "images": len(ns),
            "gt": bg,
            "pred": bp,
            "tp": bt,
            "fp": bfp,
            "fn": bfn,
            "recall": round(bt / bg, 4) if bg else None,
        })
    anyhit = sum(1 for n in names if gt[n] > 0 and pred[n] > 0)
    positive_images = sum(1 for n in names if gt[n] > 0)
    zfp_img = sum(1 for n in names if gt[n] == 0 and pred[n] > 0)
    zfp_box = int(sum(pred[n] for n in names if gt[n] == 0))
    return {
        "images": len(names),
        "gt": g,
        "pred": p_total,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": r4(prec),
        "recall": r4(rec),
        "f1": r4(f1),
        "anyhit": anyhit,
        "anyhit_pos_images": anyhit,
        "positive_images": positive_images,
        "zfp_img": zfp_img,
        "zfp_box": zfp_box,
        "zero_gt_fp_images": zfp_img,
        "zero_gt_fp_count": zfp_box,
        "bucket_recall": {b["bucket"]: b["recall"] for b in buckets},
        "buckets": buckets,
    }


def metric_delta(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    op, or_, of = raw_rates(old)
    np_, nr, nf = raw_rates(new)
    out: dict[str, Any] = {
        "tp": new["tp"] - old["tp"],
        "fp": new["fp"] - old["fp"],
        "fn": new["fn"] - old["fn"],
        "anyhit": new["anyhit"] - old["anyhit"],
        "zfp_img": new["zfp_img"] - old["zfp_img"],
        "zfp_box": new["zfp_box"] - old["zfp_box"],
        "bucket_recall_pp": {},
        "bucket_gt": {},
    }
    for key, a, b in (("precision", op, np_), ("recall", or_, nr), ("f1", of, nf)):
        out[key] = None if (a is None or b is None) else round(b - a, 4)
        out[key + "_pp"] = None if (a is None or b is None) else round((b - a) * 100, 2)
    for bkey in TRACKED_BUCKETS:
        ob = next(b for b in old["buckets"] if b["bucket"] == bkey)
        nb = next(b for b in new["buckets"] if b["bucket"] == bkey)
        a = (ob["tp"] / ob["gt"]) if ob["gt"] else None
        b = (nb["tp"] / nb["gt"]) if nb["gt"] else None
        old["bucket_recall"][bkey], new["bucket_recall"][bkey]  # touch for clarity
        out["bucket_recall_pp"][bkey] = None if (a is None or b is None) else round((b - a) * 100, 2)
        out["bucket_gt"][bkey] = nb["gt"] - ob["gt"]
    return out


def container_checks(m: dict[str, Any]) -> dict[str, bool]:
    b410 = m["bucket_recall"]["4-10"]
    c1 = bool(m["recall"] is not None and m["recall"] >= 0.60)
    c2 = bool(b410 is not None and b410 >= 0.50)
    c3 = bool(m["zero_gt_fp_count"] <= 1)
    return {
        "container_R>=0.60": c1,
        "bucket_4_10_recall>=0.50": c2,
        "zero_gt_FP_boxes<=1": c3,
        "all_container_checks_passed": bool(c1 and c2 and c3),
    }


# ---------------------------------------------------------------------------
# stored old-metric validation (GT241)
# ---------------------------------------------------------------------------
def check_compact(old_m: dict[str, Any], stored: dict[str, Any]) -> list[str]:
    mism: list[str] = []
    for k in ("tp", "fp", "fn", "pred", "precision", "recall", "f1"):
        if k in stored and stored[k] != old_m[k]:
            mism.append(f"{k}: stored={stored[k]!r} recomputed={old_m[k]!r}")
    if "anyhit" in stored and stored["anyhit"] != old_m["anyhit_pos_images"]:
        mism.append(f"anyhit: stored={stored['anyhit']} recomputed={old_m['anyhit_pos_images']}")
    for k in ("zfp_img", "zfp_box"):
        if k in stored and stored[k] != old_m[k]:
            mism.append(f"{k}: stored={stored[k]} recomputed={old_m[k]}")
    if "buckets" in stored:
        sb = stored["buckets"]
        if not (isinstance(sb, list) and len(sb) == 4 and sb[0] is None):
            mism.append(f"buckets shape unexpected: {sb!r}")
        else:
            for i, key in enumerate(TRACKED_BUCKETS, start=1):
                if sb[i] != old_m["bucket_recall"][key]:
                    mism.append(f"bucket {key}: stored={sb[i]} recomputed={old_m['bucket_recall'][key]}")
    return mism


def check_v2(old_m: dict[str, Any], container: dict[str, Any], buckets: list[dict[str, Any]]) -> list[str]:
    mism: list[str] = []
    for k in ("images", "gt", "pred", "tp", "fp", "fn", "precision", "recall", "f1"):
        if container.get(k) != old_m[k]:
            mism.append(f"{k}: stored={container.get(k)!r} recomputed={old_m[k]!r}")
    for k_stored, k_ours in (
        ("anyhit_pos_images", "anyhit_pos_images"),
        ("positive_images", "positive_images"),
        ("zero_gt_fp_images", "zero_gt_fp_images"),
        ("zero_gt_fp_count", "zero_gt_fp_count"),
    ):
        if container.get(k_stored) != old_m[k_ours]:
            mism.append(f"{k_stored}: stored={container.get(k_stored)} recomputed={old_m[k_ours]}")
    if len(buckets) != len(old_m["buckets"]):
        mism.append(f"bucket count stored={len(buckets)} recomputed={len(old_m['buckets'])}")
    else:
        for sb, rb in zip(buckets, old_m["buckets"]):
            for k in ("images", "gt", "pred", "tp", "recall"):
                if sb.get(k) != rb.get(k):
                    mism.append(f"bucket {rb['bucket']} {k}: stored={sb.get(k)} recomputed={rb.get(k)}")
    return mism


def check_lane(old_m: dict[str, Any], stored: dict[str, Any], gt_old: dict[str, int]) -> list[str]:
    mism: list[str] = []
    if stored.get("images_evaluated") != old_m["images"]:
        mism.append(f"images: stored={stored.get('images_evaluated')} recomputed={old_m['images']}")
    for k in ("tp", "fp", "fn", "precision", "recall", "f1"):
        if stored.get(k) != old_m[k]:
            mism.append(f"{k}: stored={stored.get(k)!r} recomputed={old_m[k]!r}")
    per = {row["image"]: row for row in stored.get("per_image", [])}
    if len(per) != old_m["images"]:
        mism.append(f"stored per_image count={len(per)} recomputed={old_m['images']}")
    return mism


def check_lane_per_image(old_pred: dict[str, int], stored: dict[str, Any], gt_old: dict[str, int]) -> list[str]:
    mism: list[str] = []
    per = {row["image"]: row for row in stored.get("per_image", [])}
    if set(per) != set(old_pred):
        mism.append(f"per_image image set mismatch ({len(per)} vs {len(old_pred)})")
        return mism
    for n, row in per.items():
        p = old_pred[n]
        g = gt_old[n]
        exp = {
            "gt": g,
            "pred": p,
            "tp": min(g, p),
            "fp": max(0, p - g),
            "fn": max(0, g - p),
        }
        for k, v in exp.items():
            if row.get(k) != v:
                mism.append(f"per_image[{n}].{k}: stored={row.get(k)!r} recomputed={v!r}")
    return mism


# ---------------------------------------------------------------------------
# build all methods
# ---------------------------------------------------------------------------
def build_methods(data: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, dict[str, int]]]:
    names: list[str] = data["names"]
    old_gt: dict[str, int] = data["old_gt"]
    new_gt: dict[str, int] = data["new_gt"]
    by_ci: dict[str, dict[str, Any]] = data["by_ci"]
    changed_cis: list[str] = data["changed_cis"]
    lanes, img, v2, tiled, ms_probe, light, scene = (
        data["lanes"], data["img_probe"], data["v2"], data["tiled"], data["ms_probe"], data["light"], data["scene_eval"]
    )

    methods: list[dict[str, Any]] = []
    pred_counts: dict[str, dict[str, int]] = {}

    def add(
        method_id: str,
        family: str,
        family_label: str,
        name: str,
        pred: dict[str, int],
        source_file: str,
        pred_basis: str,
        old_stored: dict[str, Any] | None = None,
        stored_kind: str = "compact",
        stored_reference: str = "",
        stored_buckets: list[dict[str, Any]] | None = None,
        duplicate_of: str | None = None,
        note: str = "",
        reconstruction: dict[str, Any] | None = None,
        per_image_check: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        assert set(pred) == set(names), f"{method_id}: pred names mismatch"
        old_m = compute_metrics(pred, old_gt)
        new_m = compute_metrics(pred, new_gt)
        assert old_m["gt"] == OLD_GT_SUM and new_m["gt"] == NEW_GT_SUM
        delta = metric_delta(old_m, new_m)
        mism: list[str] = []
        if old_stored is not None:
            if stored_kind == "compact":
                mism = check_compact(old_m, old_stored)
            elif stored_kind == "v2":
                assert stored_buckets is not None
                mism = check_v2(old_m, old_stored, stored_buckets)
            elif stored_kind == "lanes":
                mism = check_lane(old_m, old_stored, old_gt)
            else:
                raise AssertionError(f"unknown stored_kind {stored_kind}")
        if per_image_check is not None:
            mism += per_image_check
        if mism:
            raise AssertionError(f"{method_id}: old stored metrics mismatch: {mism[:8]}")
        effects = changed_image_effects(pred, old_gt, new_gt, by_ci, changed_cis)
        rec: dict[str, Any] = {
            "id": method_id,
            "family": family,
            "family_label": family_label,
            "name": name,
            "source_file": source_file,
            "pred_basis": pred_basis,
            "note": note,
            "duplicate_of": duplicate_of,
            "old": old_m,
            "new": new_m,
            "delta": delta,
            "changed_image_effects": effects,
            "container_checks_old": container_checks(old_m),
            "container_checks_new": container_checks(new_m),
            "old_stored_reference": stored_reference if old_stored is not None else None,
            "old_stored_match": (not mism) if old_stored is not None else None,
            "old_stored_mismatches": mism,
            "reconstruction": reconstruction,
        }
        methods.append(rec)
        pred_counts[method_id] = {n: int(pred[n]) for n in names}
        return rec

    # ---------------- (a) labeled lanes: lab_items_yolo + yolo11n COCO proxy ----------------
    lab_by_name = {im["name"]: im for im in lanes["lanes"]["lab_items_yolo"]["images"]}
    co_by_name = {im["name"]: im for im in lanes["lanes"]["yolo11n_coco_proxy"]["images"]}
    assert set(lab_by_name) >= set(names) and set(co_by_name) >= set(names)
    lab_pred = {n: int(lab_by_name[n]["groups"].get("container", 0)) for n in names}
    # groups container == number of dets tagged group=container (consistency)
    for n in names:
        dets = lab_by_name[n].get("dets", [])
        assert sum(1 for d in dets if d.get("group") == "container") == lab_pred[n]
    nano_pred = {n: int(co_by_name[n]["groups"].get("proxy_container", 0)) for n in names}
    for n in names:
        dets = co_by_name[n].get("dets", [])
        assert sum(1 for d in dets if d.get("group") == "proxy_container") == nano_pred[n]

    scene_m = scene["metrics"]
    scene_lab = scene_m["lab_items_yolo_container"]
    scene_co = scene_m["coco_proxy_container"]
    lab_pi_mism = check_lane_per_image(lab_pred, scene_lab, old_gt)
    co_pi_mism = check_lane_per_image(nano_pred, scene_co, old_gt)
    if lab_pi_mism or co_pi_mism:
        raise AssertionError(f"lane per-image mismatch: lab={lab_pi_mism[:3]} coco={co_pi_mism[:3]}")

    add(
        "lanes.lab_items_yolo_container", "labeled_lanes", "标注 lane（43图）", "lab_items_yolo（container 组）",
        lab_pred, "a3_labeled_lanes_43.json", "groups.container（容器组计数）",
        old_stored=scene_lab, stored_kind="lanes",
        stored_reference="a3_labeled_scene_eval_45.json#metrics.lab_items_yolo_container (old GT241; old per_image preds also matched)",
        per_image_check=lab_pi_mism,
        note="自训90+类实验室物品模型；默认conf，post-hoc dev对照。",
    )
    add(
        "lanes.yolo11n_coco_proxy_container", "labeled_lanes", "标注 lane（43图）", "yolo11n COCO proxy（bottle/cup/wine glass）",
        nano_pred, "a3_labeled_lanes_43.json", "groups.proxy_container（COCO nano proxy 容器计数）",
        old_stored=scene_co, stored_kind="lanes",
        stored_reference="a3_labeled_scene_eval_45.json#metrics.coco_proxy_container (old GT241; old per_image preds also matched)",
        per_image_check=co_pi_mism,
        note="COCO nano proxy（非 lab_items 自训模型）；旧GT241下TP86/FP1；新GT240下TP87/FP0。",
    )

    # ---------------- (b) COCO-s imgsz 640/960/1280 ----------------
    img_results = img["results"]
    for tag in ("640", "960", "1280"):
        res = img_results[tag]
        boxes = res["per_image_boxes"]
        assert set(boxes) == set(old_gt)
        pred = {n: len(boxes[n]) for n in names}
        assert all(pred[n] == int(res["per_image_pred"][n]) for n in names), f"imgsz {tag}: boxes/pred mismatch"
        add(
            f"coco_s.imgsz.{tag}", "coco_s_imgsz", "COCO-s imgsz 敏感性", f"COCO-s @{tag}（单模型单尺度）",
            pred, "a3_coco_s_imgsz_probe.json", "len(per_image_boxes)==per_image_pred；跨类NMS0.5；conf0.25 640/960/1280",
            old_stored=res["metrics"], stored_kind="compact",
            stored_reference=f"a3_coco_s_imgsz_probe.json#results.{tag}.metrics (old GT241)",
            note="COCO proxy bottle/cup/wine glass；无新推理。",
        )
    coco_s_640 = {n: len(img_results["640"]["per_image_boxes"][n]) for n in names}
    coco_s_960 = {n: len(img_results["960"]["per_image_boxes"][n]) for n in names}
    coco_s_1280 = {n: len(img_results["1280"]["per_image_boxes"][n]) for n in names}

    # ---------------- (c) V2 bbox proposals: n_after_nms on 37 numeric GT rows ----------------
    v2_pred: dict[str, int] = {}
    for row in v2["per_image"]:
        if row.get("gtC") is None:
            continue
        assert int(row["gtC"]) == old_gt[row["image"]], (
            f"V2 gtC mismatch {row['contact_index']}: {row['gtC']} vs old {old_gt[row['image']]}"
        )
        assert len(row["proposals"]) == int(row["n_after_nms"]), f"V2 proposals/n_after_nms mismatch {row['contact_index']}"
        v2_pred[row["image"]] = int(row["n_after_nms"])
    assert len(v2_pred) == NUMERIC_ROWS and set(v2_pred) == set(old_gt)
    add(
        "v2.bbox_proposals", "bbox_proposals_v2", "V2 框池", "V2 bbox proposals（n_after_nms）",
        v2_pred, "a3_bbox_proposals_v2.json", "per_image[].n_after_nms；跨源跨类NMS0.5；37个数值GT行（8个GT-null行排除）",
        old_stored=v2["metrics"]["container"], stored_kind="v2", stored_buckets=v2["metrics"]["buckets"],
        stored_reference="a3_bbox_proposals_v2.json#metrics.container + metrics.buckets (old GT241)",
        note="COCO n/s/m/l + YW-l/m 的V2框池；旧GT241旧数TP151/FP19；anyhit=23/26。",
    )

    # ---------------- (d) COCO-s tiled: full / tiles2x2 / tiles3x3 + unions ----------------
    tiled_cfg = tiled["summary"]["configs"]
    tiled_single_pred: dict[str, dict[str, int]] = {}
    for key, label in (("full", "tiled full"), ("tiles2x2", "tiled tiles2x2"), ("tiles3x3", "tiled tiles3x3")):
        cfg = tiled_cfg[key]
        boxes = cfg["per_image_boxes"]
        assert set(boxes) == set(old_gt)
        pred = {n: len(boxes[n]) for n in names}
        tiled_single_pred[key] = pred
        dup = "coco_s.imgsz.640" if key == "full" else None
        add(
            f"tiled.{key}", "coco_s_tiled", "COCO-s 重叠切块", label,
            pred, "a3_coco_s_tiled_probe.json", "len(per_image_boxes)；切块overlap10%回映 + 跨类NMS0.5（conf0.25/imgsz640）",
            old_stored=cfg["metrics"], stored_kind="compact",
            stored_reference=f"a3_coco_s_tiled_probe.json#summary.configs.{key}.metrics (old GT241)",
            duplicate_of=dup,
            note="tiled full 与 COCO-s@640 逐图预测相同（重复项，用于原探针校验，不另计独立方法）。" if dup else "",
        )
    # union per-image counts: merge saved per_image_boxes from both configs with greedy NMS0.5
    for a, b in (("full", "tiles2x2"), ("full", "tiles3x3"), ("tiles2x2", "tiles3x3")):
        ukey = f"{a}+{b}"
        A = tiled_cfg[a]["per_image_boxes"]
        B = tiled_cfg[b]["per_image_boxes"]
        pred: dict[str, int] = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw = list(A[n]) + list(B[n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        stored = tiled_cfg["unions"][ukey]["metrics"]
        add(
            f"tiled.union.{ukey}", "coco_s_tiled", "COCO-s 重叠切块", f"tiled union {a}+{b}",
            pred, "a3_coco_s_tiled_probe.json", "从两 config 的 per_image_boxes 拼接后重新贪心跨类NMS0.5（原探针同法；无推理）",
            old_stored=stored, stored_kind="compact",
            stored_reference=f"a3_coco_s_tiled_probe.json#summary.configs.unions.{ukey}.metrics (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "greedy cross-class NMS IoU0.5, conf desc, suppress IoU>0.5",
                "components": [a, b],
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
            },
            note="原探针只存 union 旧聚合；逐图pred由保存的两config逐图框NMS重建。",
        )

    # ---------------- (e1) COCO-s multiscale union probe (7 entries) ----------------
    ms_results = ms_probe["results"]
    assert set(ms_results) == {"640", "960", "1280", "640+960", "640+1280", "960+1280", "640+960+1280"}
    single_box_maps = {
        "640": img_results["640"]["per_image_boxes"],
        "960": img_results["960"]["per_image_boxes"],
        "1280": img_results["1280"]["per_image_boxes"],
    }
    dup_ms = {"640": "coco_s.imgsz.640", "960": "coco_s.imgsz.960", "1280": "coco_s.imgsz.1280"}
    for tag in ("640", "960", "1280"):
        pred = {n: len(single_box_maps[tag][n]) for n in names}
        add(
            f"ms.{tag}", "coco_s_multiscale_union", "COCO-s 多尺度并集", f"ms {tag}（单尺度）",
            pred, "a3_coco_s_multiscale_union_probe.json", "复用 a3_coco_s_imgsz_probe per_image_boxes（原union探针的640/960/1280条目）",
            old_stored=ms_results[tag], stored_kind="compact",
            stored_reference=f"a3_coco_s_multiscale_union_probe.json#results.{tag} (old GT241)",
            duplicate_of=dup_ms[tag],
            note="与对应 COCO-s imgsz 单尺度重复（用于原union探针校验）。",
        )
    for combo in ("640+960", "640+1280", "960+1280", "640+960+1280"):
        scales = combo.split("+")
        pred: dict[str, int] = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw: list[dict[str, Any]] = []
            for s in scales:
                raw += list(single_box_maps[s][n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        add(
            f"ms.{combo}", "coco_s_multiscale_union", "COCO-s 多尺度并集", f"ms union {combo}",
            pred, "a3_coco_s_multiscale_union_probe.json", "从 imgsz 逐图框按尺度拼接后重新贪心跨类NMS0.5（原探针同法；无推理）",
            old_stored=ms_results[combo], stored_kind="compact",
            stored_reference=f"a3_coco_s_multiscale_union_probe.json#results.{combo} (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "greedy cross-class NMS IoU0.5, conf desc, suppress IoU>0.5",
                "components": scales,
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
            },
            note="原探针只存 union 旧聚合；逐图pred由保存的 imgsz 逐图框NMS重建。",
        )

    # ---------------- (e2) lightweight ensemble probe (7 entries) ----------------
    light_summary = light["summary"]
    light_per_image_boxes = light["per_image_boxes"]
    assert set(light_per_image_boxes) == {"yw_s_lab_terms", "yw_s_broad_bottle"}
    yw_raw: dict[str, dict[str, list[dict[str, Any]]]] = {}
    yw_final: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for key in ("yw_s_lab_terms", "yw_s_broad_bottle"):
        assert set(light_per_image_boxes[key]) == set(old_gt)
        yw_raw[key] = {n: [dict(b) for b in light_per_image_boxes[key][n]] for n in names}
        yw_final[key] = {n: greedy_nms(yw_raw[key][n], NMS_IOU) for n in names}
    lab_raw_total = sum(len(v) for v in yw_raw["yw_s_lab_terms"].values())
    lab_kept_total = sum(len(v) for v in yw_final["yw_s_lab_terms"].values())
    broad_raw_total = sum(len(v) for v in yw_raw["yw_s_broad_bottle"].values())
    broad_kept_total = sum(len(v) for v in yw_final["yw_s_broad_bottle"].values())
    assert lab_raw_total == 83 and lab_kept_total == 68, (lab_raw_total, lab_kept_total)
    assert broad_raw_total == 62 and broad_kept_total == 62, (broad_raw_total, broad_kept_total)

    for key, prompt, stored_key, raw_total, kept_total in (
        ("yw_s_lab_terms", "lab_terms", "lab_terms", lab_raw_total, lab_kept_total),
        ("yw_s_broad_bottle", "broad_bottle", "broad_bottle", broad_raw_total, broad_kept_total),
    ):
        pred = {n: len(yw_final[key][n]) for n in names}
        add(
            f"light.{key}", "lightweight_ensemble", "轻量 ensemble（COCO-s + YW-s）", f"YW-s @640 {prompt}（单模型）",
            pred, "a3_lightweight_ensemble_probe.json", "保存的 per-image YW-s 原始框先做 per-source 贪心NMS0.5，再计预测框数",
            old_stored=light_summary["single_yw_s"][stored_key], stored_kind="compact",
            stored_reference=f"a3_lightweight_ensemble_probe.json#summary.single_yw_s.{stored_key} (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "per-source greedy cross-class NMS IoU0.5, conf desc",
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
            },
            note=f"保存的原始框 {raw_total} -> per-source NMS {kept_total} 框；old summary pred={light_summary['single_yw_s'][stored_key]['pred']} 被精确复现。",
        )
    # coco_n boxes: V2 raw_boxes source=="coco" are the COCO nano (yolo11n) boxes; verify counts == lane proxy counts
    v2_rows_all = {row["image"]: row for row in v2["per_image"]}
    coco_n_boxes: dict[str, list[dict[str, Any]]] = {}
    for n in names:
        row = v2_rows_all[n]
        bxs = [
            {"xyxy": b["xyxy"], "conf": b["conf"], "cls": b["cls"]}
            for b in row["raw_boxes"] if b.get("source") == "coco"
        ]
        coco_n_boxes[n] = bxs
        assert len(bxs) == nano_pred[n], f"coco_n raw boxes {len(bxs)} != lane nano pred {nano_pred[n]} for {n}"
    assert sum(len(v) for v in coco_n_boxes.values()) == sum(nano_pred.values()) == 87
    coco_nNMS_total = sum(len(greedy_nms(coco_n_boxes[n], NMS_IOU)) for n in names)
    # COCO-n alone has no stored old aggregate in the lightweight summary; no standalone method is added for it.

    coco_s_boxes = {n: [dict(b) for b in img_results["640"]["per_image_boxes"][n]] for n in names}
    yw_lab_boxes = yw_final["yw_s_lab_terms"]
    yw_broad_boxes = yw_final["yw_s_broad_bottle"]

    source_boxes: dict[str, dict[str, list[dict[str, Any]]]] = {
        "coco_n": coco_n_boxes,
        "coco_s": coco_s_boxes,
        "yw_s_lab_terms": yw_lab_boxes,
        "yw_s_broad_bottle": yw_broad_boxes,
    }

    def ensemble_pred(srcs: list[str]) -> tuple[dict[str, int], int, int]:
        pred: dict[str, int] = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw: list[dict[str, Any]] = []
            for s in srcs:
                raw += list(source_boxes[s][n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        return pred, raw_total, kept_total

    # coco_s single (duplicate of COCO-s@640; matches light summary coco_s)
    add(
        "light.coco_s", "lightweight_ensemble", "轻量 ensemble（COCO-s + YW-s）", "ensemble coco_s（=COCO-s@640）",
        coco_s_640, "a3_lightweight_ensemble_probe.json", "同 COCO-s@640 per_image_boxes",
        old_stored=light_summary["ensembles"]["coco_s"], stored_kind="compact",
        stored_reference="a3_lightweight_ensemble_probe.json#summary.ensembles.coco_s (old GT241)",
        duplicate_of="coco_s.imgsz.640",
        note="lightweight summary 的 coco_s 与 COCO-s@640 相同。",
    )

    ensemble_specs = [
        ("coco_s+yw_s_lab", "ensemble coco_s+yw_s_lab", ["coco_s", "yw_s_lab_terms"]),
        ("coco_s+yw_s_both", "ensemble coco_s+yw_s_both", ["coco_s", "yw_s_lab_terms", "yw_s_broad_bottle"]),
        ("coco_n+s", "ensemble coco_n+s", ["coco_n", "coco_s"]),
        ("coco_n+s+yw_s_lab", "ensemble coco_n+s+yw_s_lab", ["coco_n", "coco_s", "yw_s_lab_terms"]),
    ]
    for key, label, srcs in ensemble_specs:
        pred, raw_total, kept_total = ensemble_pred(srcs)
        add(
            f"light.{key}", "lightweight_ensemble", "轻量 ensemble（COCO-s + YW-s）", label,
            pred, "a3_lightweight_ensemble_probe.json", "保存逐图框按源拼接后贪心跨源/跨类NMS0.5（原探针同法；无推理）",
            old_stored=light_summary["ensembles"][key], stored_kind="compact",
            stored_reference=f"a3_lightweight_ensemble_probe.json#summary.ensembles.{key} (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "greedy cross-source/cross-class NMS IoU0.5, conf desc, suppress IoU>0.5",
                "components": srcs,
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
                "coco_n_source": "a3_bbox_proposals_v2.json per_image[].raw_boxes where source=='coco' (87 boxes on 37 images; per-image counts == nano lane proxy_container)",
                "yw_s_source": "a3_lightweight_ensemble_probe.json per_image_boxes, after per-source NMS0.5",
            },
            note="原 light summary 只存ensemble旧聚合；逐图pred由保存的源框NMS重建，旧聚合(TP/FP/FN/P/R/F1/anyhit/零GT/buckets)全部精确复现。",
        )

    return methods, pred_counts


def changed_image_effects(
    pred: dict[str, int],
    old_gt: dict[str, int],
    new_gt: dict[str, int],
    by_ci: dict[str, dict[str, Any]],
    changed_cis: list[str],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for ci in changed_cis:
        n = by_ci[ci]["name"]
        g0 = old_gt[n]
        g1 = new_gt[n]
        p = int(pred[n])
        o = {"tp": min(g0, p), "fp": max(0, p - g0), "fn": max(0, g0 - p)}
        nw = {"tp": min(g1, p), "fp": max(0, p - g1), "fn": max(0, g1 - p)}
        out.append({
            "contact_index": ci,
            "image": n,
            "pred": p,
            "gt_old": g0,
            "gt_new": g1,
            "old": o,
            "new": nw,
            "delta": {k: nw[k] - o[k] for k in ("tp", "fp", "fn")},
        })
    return out


# ---------------------------------------------------------------------------
# rankings / headlines
# ---------------------------------------------------------------------------
def build_rankings(methods: list[dict[str, Any]]) -> dict[str, Any]:
    unique = [m for m in methods if not m["duplicate_of"]]

    def entry(m: dict[str, Any]) -> dict[str, Any]:
        n = m["new"]
        return {
            "id": m["id"],
            "name": m["name"],
            "family": m["family"],
            "tp": n["tp"], "fp": n["fp"], "fn": n["fn"], "pred": n["pred"],
            "precision": n["precision"],
            "recall": n["recall"],
            "f1": n["f1"],
            "anyhit": n["anyhit"],
            "positive_images": n["positive_images"],
            "zero_gt_fp_images": n["zero_gt_fp_images"],
            "zero_gt_fp_count": n["zero_gt_fp_count"],
            "bucket_4_10_recall": n["bucket_recall"]["4-10"],
            "container_checks_new": m["container_checks_new"],
        }

    def sorted_by(idx: int) -> list[dict[str, Any]]:
        ordered = sorted(unique, key=lambda m: (-(_raw_f1_key(m, idx)), m["id"]))
        return [entry(m) for m in ordered]

    return {
        "unique_method_ids": [m["id"] for m in unique],
        "duplicate_method_ids": {m["id"]: m["duplicate_of"] for m in methods if m["duplicate_of"]},
        "by_f1": sorted_by(2),
        "by_recall": sorted_by(1),
        "by_precision": sorted_by(0),
    }


def _raw_f1_key(m: dict[str, Any], idx: int) -> float:
    p, r, f = raw_rates(m["new"])
    val = (p, r, f)[idx]
    return float(val) if val is not None else -1.0


def build_container_gates(methods: list[dict[str, Any]], rankings: dict[str, Any]) -> dict[str, Any]:
    unique_ids = set(rankings["unique_method_ids"])
    unique = [m for m in methods if m["id"] in unique_ids]
    passing_old = [m["id"] for m in unique if m["container_checks_old"]["all_container_checks_passed"]]
    passing_new = [m["id"] for m in unique if m["container_checks_new"]["all_container_checks_passed"]]
    all_checks = {}
    for m in methods:
        all_checks[m["id"]] = {
            "old": m["container_checks_old"],
            "new": m["container_checks_new"],
            "unchanged": m["container_checks_old"] == m["container_checks_new"],
        }
    return {
        "definition": "post-hoc container-only checks inherited from old probes: recall>=0.60 AND bucket_4_10 recall>=0.50 AND zero-GT FP boxes<=1. Heat hit / sampled-box validity / bbox GT are NOT assessed here and these checks are NOT acceptance.",
        "passing_old_GT241": passing_old,
        "passing_new_GT240": passing_new,
        "membership_unchanged": set(passing_old) == set(passing_new),
        "by_method": all_checks,
    }


# ---------------------------------------------------------------------------
# Markdown helpers
# ---------------------------------------------------------------------------
def f4(x: float | None) -> str:
    return "—" if x is None else f"{x:.4f}"


def fpct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.2f}%"


def fpp(x: float | None) -> str:
    return "—" if x is None else f"{x:+.2f}"


def f_arrow(old: float | None, new: float | None, kind: str = "f4") -> str:
    fmt = {"f4": f4, "pct": fpct}[kind]
    return f"{fmt(old)} → {fmt(new)}"


def bucket_arrow(old: float | None, new: float | None, dpp: float | None) -> str:
    if old is None or new is None:
        return "—"
    return f"{old:.4f} → {new:.4f} ({fpp(dpp)}pp)"


def delta_cell(e: dict[str, Any]) -> str:
    parts = []
    for k, lab in (("tp", "TP"), ("fp", "FP"), ("fn", "FN")):
        v = e["delta"][k]
        if v:
            parts.append(f"{lab}{v:+d}")
    return "/".join(parts) if parts else "—"


# ---------------------------------------------------------------------------
# main report builder
# ---------------------------------------------------------------------------
def build_report() -> tuple[dict[str, Any], str]:
    data = build_gt()
    old_gt, new_gt = data["old_gt"], data["new_gt"]
    names = data["names"]
    changed_cis = data["changed_cis"]
    by_ci = data["by_ci"]
    methods, pred_counts = build_methods(data)
    by_id = {m["id"]: m for m in methods}
    assert len(methods) == 26, len(methods)
    assert len(by_id) == 26

    # duplicate consistency: duplicate methods must have identical per-image pred counts as canonical
    for m in methods:
        if m["duplicate_of"]:
            canonical = m["duplicate_of"]
            assert canonical in pred_counts, (m["id"], canonical)
            assert pred_counts[m["id"]] == pred_counts[canonical], (
                f"duplicate {m['id']} pred counts differ from {canonical}"
            )

    # fundamental post-conditions
    for m in methods:
        o, n, d = m["old"], m["new"], m["delta"]
        assert o["gt"] == 241 and n["gt"] == 240
        assert o["images"] == n["images"] == 37
        assert o["pred"] == n["pred"]
        assert o["anyhit"] == n["anyhit"] and d["anyhit"] == 0
        assert o["zfp_img"] == n["zfp_img"] and o["zfp_box"] == n["zfp_box"]
        assert d["zfp_img"] == 0 and d["zfp_box"] == 0
        assert m["old_stored_match"] is True, m["id"]
        assert sum(b["gt"] for b in n["buckets"]) == 240
        assert sum(b["images"] for b in n["buckets"]) == 37
        assert n["buckets"][0]["gt"] == 0 and n["buckets"][0]["tp"] == 0

    rankings = build_rankings(methods)
    gates = build_container_gates(methods, rankings)

    # ---- headlines ----
    f1_rank = rankings["by_f1"]
    rec_rank = rankings["by_recall"]
    prec_rank = rankings["by_precision"]
    unique = [m for m in methods if not m["duplicate_of"]]
    # rankings entries already carry id/name/tp/fp/fn/precision/recall/f1/zero_gt_fp_count
    zero_new = [e for e in f1_rank if e["zero_gt_fp_count"] == 0]  # f1_rank is F1-desc
    zero_rec = sorted(
        [e for e in rec_rank if e["zero_gt_fp_count"] == 0],
        key=lambda e: (-(e["recall"] if e["recall"] is not None else -1.0), e["id"]),
    )
    f1_down = []
    for m in methods:
        op, or_, of = raw_rates(m["old"])
        np_, nr, nf = raw_rates(m["new"])
        if of is not None and nf is not None and nf < of:
            f1_down.append(m["id"])
    rec_down = []
    for m in methods:
        op, or_, of = raw_rates(m["old"])
        np_, nr, nf = raw_rates(m["new"])
        if or_ is not None and nr is not None and nr < or_:
            rec_down.append(m["id"])

    headlines = {
        "best_f1": f1_rank[0],
        "best_recall": rec_rank[0],
        "best_precision": prec_rank[0],
        "best_f1_among_zero_gt_fp_zero": {
            "id": zero_new[0]["id"], "f1": zero_new[0]["f1"], "recall": zero_new[0]["recall"],
            "precision": zero_new[0]["precision"], "tp": zero_new[0]["tp"], "fp": zero_new[0]["fp"], "fn": zero_new[0]["fn"],
        },
        "best_recall_among_zero_gt_fp_zero": {
            "id": zero_rec[0]["id"], "recall": zero_rec[0]["recall"], "f1": zero_rec[0]["f1"],
            "precision": zero_rec[0]["precision"],
        },
        "f1_decreased_methods": f1_down,
        "recall_decreased_methods": rec_down,
        "anyhit_unchanged_all": True,
        "zero_gt_fp_unchanged_all": True,
        "positive_images": 26,
        "zero_gt_images": 11,
        "old_gt_sum": 241,
        "new_gt_sum": 240,
        "gt_delta": -1,
    }

    inputs = []
    for fname in INPUT_FILES:
        p = FUSION / fname
        inputs.append({"file": f"reports/fusion/{fname}", "bytes": p.stat().st_size, "sha256": sha256_file(p)})

    gt_recon = {
        "old_gt_sum": OLD_GT_SUM,
        "new_gt_sum": NEW_GT_SUM,
        "delta_sum": NEW_GT_SUM - OLD_GT_SUM,
        "numeric_rows": NUMERIC_ROWS,
        "positive_images": POSITIVE_IMAGES,
        "zero_gt_images": ZERO_GT_IMAGES,
        "changed_rows": data["updates"],
        "confirmed_unchanged": data["confirmed_unchanged"],
        "bucket_summary_old": data["bucket_summary_old"],
        "bucket_summary_new": data["bucket_summary_new"],
        "approx_rows_note": {
            "csv_annotation_status_approx": data["approx_rows"],
            "other_non_standard_statuses": data["non_exact_status"],
            "note": "7 approx_user_wechat rows still included in both old/new sums as before (#17,#23,#26,#33,#34,#35,#39). #34 confirmed=3 unchanged; CSV status still approx_user_wechat. All other 30 numeric rows are user/single/bbox-reconciled confirmed.",
        },
        "provenance": {
            "old_gt_source": "reports/fusion/a3_labeled_lanes_43.json#images_selected[].container_gt (old labels; sum 241)",
            "new_gt_source": "expected map from final WeChat bbox/voice clarifications; cross-checked against a3_bbox_human_confirmations.json#records[*].gt_container_updated AND updated a3_labeling_filled.csv (numeric sum 240; 37 rows; all 37 values equal new_gt)",
            "confirmations_updated_at": data["confirmations"].get("updated_at"),
            "csv_check": {
                "numeric_rows": len(data["csv_num"]),
                "sum": sum(data["csv_num"].values()),
                "matches_new_gt_all_rows": True,
            },
            "notes": {
                "#19": "GT=1 final (plastic jar). Box ID (1 or 2) never enters these count-only metrics; confirmation record plastic_jar_box_id=2. No effect either way.",
                "#41": "GT=4 = confirmed containers 1,2,4 + 1 reported missed container; 3 windows is not a container. missing1 enters GT only (no predicted box needed).",
                "#18": "Resolved: two boxes both containers -> GT2 (was3).",
                "#45": "Resolved: five boxes all containers -> GT5 (was2).",
                "#34": "Confirmed 1,2,3 all containers; GT stays 3 (old/new same).",
            },
        },
    }

    evaluation = {
        "scope": "37 A3 numeric-GT real-EHS dev images (same 37 as old; 26 positive/11 zero); scene count-level only",
        "metric_definition": {
            "per_image": "tp=min(gt,pred); fp=max(0,pred-gt); fn=max(0,gt-pred); pred=sum(pred); gt=sum(gt)=240",
            "precision": "micro TP / total predicted boxes (count-level)",
            "recall": "micro TP / total GT=240",
            "f1": "2*TP/(2*TP+FP+FN)",
            "anyhit": "images with gt>0 AND pred>0 (out of 26 positive images)",
            "zero_gt_fp": "images with gt==0 and pred>0 (out of 11 zero-GT images) / sum(max(0,pred-gt)) over gt==0 images = boxes",
            "buckets": "by GT count: 0 | 1-3 | 4-10 | >10 (>=11); recall = sum(min(gt,pred))/sum(gt) in bucket; bucket 0 has gt=0 so recall n/a and pred=FP boxes",
            "important": "count-level ceiling (TP=min per image), NOT bbox matching/IoU/mAP; no object/bbox GT for real-EHS; post-hoc dev; not blind; not acceptance",
        },
        "old_gt": 241,
        "new_gt": 240,
        "positive_images": 26,
        "zero_gt_images": 11,
        "n_method_records": 26,
        "n_unique_methods": 21,
        "duplicate_rule": "tiled.full, ms.640/960/1280, light.coco_s repeat COCO-s imgsz 640/960/1280 same per-image predictions; kept for original-probe verification only, not counted as independent methods",
        "reconstruction": {
            "no_model_inference_no_api": True,
            "union_and_ensemble_per_image_counts": "recomputed from SAVED per-image boxes only, with greedy cross-class/cross-source NMS IoU0.5 (conf desc; suppress IoU>0.5); old GT241 aggregate metrics reproduced exactly for every such record before applying GT240.",
            "yw_s_lab_terms": "saved per-image boxes 83 raw -> per-source NMS0.5 -> 68 final (matches old summary pred=68)",
            "yw_s_broad_bottle": "saved per-image boxes 62 raw -> per-source NMS0.5 -> 62 final",
            "coco_n_boxes_for_light_ensembles": "a3_bbox_proposals_v2.json per_image[].raw_boxes where source=='coco' (87 boxes on 37 images; per-image counts equal yolo11n lane proxy_container counts)",
            "coco_s_boxes_for_light_ensembles": "a3_coco_s_imgsz_probe.json results.640.per_image_boxes (119 boxes; equals COCO-s@640)",
        },
    }

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "round": ROUND,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": "A3 reconciled container scene-count evaluation under r741 human bbox clarification (GT 241 -> 240)",
        "protection": {
            "cloud_api_called": False,
            "model_inference_called": False,
            "existing_inputs_modified": False,
            "blind_v1_v2_touched": False,
            "default_changed": False,
            "git_commit_or_push": False,
            "only_outputs": [
                "scripts/a3_reconciled_eval_r741.py",
                "reports/fusion/a3_reconciled_eval_r741.json",
                "reports/fusion/a3_reconciled_eval_r741.md",
            ],
        },
        "inputs": inputs,
        "headlines": headlines,
        "gt_reconciliation": gt_recon,
        "gt_rows": data["gt_rows"],
        "evaluation": evaluation,
        "rankings": rankings,
        "container_gates": gates,
        "methods": methods,
        "per_image_pred_counts": pred_counts,
        "supersedes": {
            "statement": "旧 GT241 口径的全部 A3 容器场景计数旧数字作废；所有仍引用 GT241 的旧表/旧摘要/旧状态均被本表 GT240 重算结果取代。旧报告文件保留仅为历史/诊断记录，不再作为当前口径。",
            "old_gt_docs": OLD_GT_DOCS_SUPERSEDED,
            "scope_note": "本表覆盖任务指定的线上容器方法族（标注 lane×2 + COCO-s imgsz×3 + V2框池×1 + tiled×6 + 多尺度并集×7 + 轻量ensemble×7 = 26条/21独立方法）。未在本次列表内的旧方法若仍引用GT241，其旧值同样不得作为当前口径引用。",
        },
        "limitations": [
            "post-hoc dev；非盲测；non-blind；未接触blind_v1/v2。",
            "场景计数粗评：每图 TP=min(gt,pred) 是计数级上限，不是 bbox 匹配/IoU/mAP；real-EHS 无 object/bbox GT。",
            "新GT仍含旧口径的7个近似行（CSV annotation_status=approx_user_wechat: #17,#23,#26,#33,#34,#35,#39）；#34确认3不变但CSV状态仍approx。",
            "#19 GT=1；框号(1/2)不进入任何计数指标，无影响（确认记录 plastic_jar_box_id=2）。#41 GT4含漏计1；missing1只抬高GT，不需要预测框即可计入FN减少。",
            "union/ensemble 的逐图pred由保存框离线NMS重建（原探针同法；旧GT241聚合逐项精确复现）；非新推理，但也非独立测量的新预测。",
            "#41 missing1 无预测框可对应，因此所有方法的 TP 都不可能因该漏项直接增加；它只使GT+1。",
            "任何旧GT241数字（P/R/F1/TP/FP/FN/桶/anyhit/零GT）不得与GT240新表混用。",
        ],
        "reproduce": {
            "command": ".venv\\Scripts\\python.exe scripts\\a3_reconciled_eval_r741.py",
            "outputs": ["reports/fusion/a3_reconciled_eval_r741.json", "reports/fusion/a3_reconciled_eval_r741.md"],
            "runtime": "pure local JSON/CSV processing; no torch, no model, no network",
        },
    }

    md = render_markdown(report, data)
    return report, md


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------
FEATURED = [
    ("tiled.union.full+tiles3x3", "最高 F1；容器三项门槛通过；零GT 1图/1框"),
    ("tiled.union.tiles2x2+tiles3x3", "最高 R；容器三项门槛通过；零GT 1图/1框"),
    ("ms.640+960+1280", "零GT FP=0 中最高 F1；但 4-10桶 <50%"),
    ("v2.bbox_proposals", "V2 框池；容器三项门槛通过；anyhit 23/26"),
    ("tiled.union.full+tiles2x2", "容器三项门槛通过；零GT 0/0"),
    ("ms.960+1280", "多尺度两尺度并集；R 61.67%"),
    ("coco_s.imgsz.960", "单模型单尺度最佳 F1"),
    ("coco_s.imgsz.640", "流式操作点；P 99.16%；零GT 0/0"),
    ("light.coco_n+s+yw_s_lab", "轻量 ensemble 最佳 F1/R；zeroGT 1图/1框"),
    ("lanes.yolo11n_coco_proxy_container", "COCO nano proxy；新 GT 下 P=100%"),
    ("lanes.lab_items_yolo_container", "lab_items 对照；低召回 R 5.00%；零GT 2图/2框"),
]


def render_markdown(report: dict[str, Any], data: dict[str, Any]) -> str:
    md: list[str] = []
    A = md.append
    head = report["headlines"]
    gr = report["gt_reconciliation"]
    by_id = {m["id"]: m for m in report["methods"]}
    names = data["names"]
    changed_cis = data["changed_cis"]
    old_gt, new_gt = data["old_gt"], data["new_gt"]

    A("# A3 容器场景计数重算（r741；人工 bbox 复核后 GT 241→240）")
    A("")
    A(f"- 生成时间（UTC）：{report['generated_at']}；round：`{report['round']}`；schema：`{report['schema']}`。")
    A("- **零 API、零模型推理、无新预测**：只读取既有逐图框/预测（`reports/fusion/a3_*.json` + 已更新 GT CSV），重算所有指定线上容器方法族。")
    A("- **范围**：37 张 A3 数值 GT 图（同旧口径）：**26 正图 / 11 零 GT 图**；容器 GT 旧 241 → 新 **240**（Δ=-1）。")
    A("- **口径**：场景计数粗评、post-hoc dev、非盲、无 bbox/object GT、非 mAP、非验收；TP=min(gt,pred) 是计数级上限，不代表框对得上。")
    A("")
    A("## 0. 必读结论（TL;DR）")
    A("")
    A("- **新容器 GT=240，旧 GT=241 → 全部旧 GT241 容器数字作废，以本表 GT240 为准**（旧报告只留作历史；见 §8 取代声明）。")
    A("- GT 变更 7 图：`#14 4→3, #18 3→2, #19 2→1, #28 3→2, #41 3→4, #42 5→4, #45 2→5`；`#34=3` 不变；**#41 确认 1,2,4 + 漏计 1 计入 GT4**；**#19 GT=1，框号不影响计数指标**；#18/#41/#45 均已最终确认。")
    A("- 37 数值行、26 正图、11 零 GT 图均不变；所以 **anyhit 与零 GT FP 对所有方法旧=新（Δ=0）**：anyhit 只取决于正图集合，零 GT FP 只取决于零 GT 图集合。")
    bf_new = by_id[head["best_f1"]["id"]]["new"]
    bf_b = bf_new["bucket_recall"]
    A(f"- **最高 F1**：`{head['best_f1']['name']}` — TP/FP/FN **{head['best_f1']['tp']}/{head['best_f1']['fp']}/{head['best_f1']['fn']}**，P **{head['best_f1']['precision']:.4f}**，R **{fpct(head['best_f1']['recall'])}**，F1 **{head['best_f1']['f1']:.4f}**；anyhit {head['best_f1']['anyhit']}/26；零GT {head['best_f1']['zero_gt_fp_images']}图/{head['best_f1']['zero_gt_fp_count']}框；桶 1-3/4-10/>10 = {bf_b['1-3']:.4f} / {bf_b['4-10']:.4f} / {bf_b['>10']:.4f}。")
    A(f"- **最高 R**：`{head['best_recall']['name']}` — R **{fpct(head['best_recall']['recall'])}**，P {head['best_recall']['precision']:.4f}，F1 {head['best_recall']['f1']:.4f}；TP/FP/FN {head['best_recall']['tp']}/{head['best_recall']['fp']}/{head['best_recall']['fn']}。")
    A(f"- **最高 P（独立方法）**：`{head['best_precision']['name']}` — P **{fpct(head['best_precision']['precision'])}**，R {fpct(head['best_precision']['recall'])}，F1 {head['best_precision']['f1']:.4f}；零GT 0/0。")
    zf = head["best_f1_among_zero_gt_fp_zero"]
    zr = head["best_recall_among_zero_gt_fp_zero"]
    A(f"- **零 GT FP=0 中最高 F1**：`{zf['id']}` — P {zf['precision']:.4f} / R {fpct(zf['recall'])} / F1 **{zf['f1']:.4f}**，TP/FP/FN {zf['tp']}/{zf['fp']}/{zf['fn']}；零GT 0/0，但 4–10 桶仅 {by_id[zf['id']]['new']['bucket_recall']['4-10']:.4f}（<0.50）。")
    A(f"- **零 GT FP=0 中最高 R**：`{zr['id']}` — R {fpct(zr['recall'])} / P {zr['precision']:.4f} / F1 {zr['f1']:.4f}（容器三项门槛通过）。")
    A(f"- **唯一 F1 下降的方法**：`{'`, `'.join(head['f1_decreased_methods']) if head['f1_decreased_methods'] else '无'}`（tiles3x3：旧 161/33/80 → 新 160/34/80；主因 #18 GT3→2 时 pred4 从 TP3+FP1 变 TP2+FP2 → TP−1/FP+1）。其余方法 F1 持平或上升。")
    A(f"- 容器-only 门槛（沿用旧探针：R≥60% 且 4–10桶≥50% 且 零GT框≤1）新 GT 通过者：`{'`, `'.join(report['container_gates']['passing_new_GT240'])}`；**旧/新通过集合相同**，但 heat/validity 未评估→非验收（见 §7）。")
    A("")
    A("### 0.1 关键方法速查（新 GT240；全量 26 条见 §3）")
    A("")
    A("| 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 / 4-10 / >10 | 备注 |")
    A("|---|---:|---:|---:|---:|---|---|---|---|")
    for mid, note in FEATURED:
        m = by_id[mid]
        n = m["new"]
        b = n["bucket_recall"]
        dag = "†" if m["duplicate_of"] else ""
        A(f"| {m['name']}{dag} | {n['tp']}/{n['fp']}/{n['fn']} | {n['precision']:.4f} | {fpct(n['recall'])} | {n['f1']:.4f} | {n['anyhit']}/26 | {n['zfp_img']}/{n['zfp_box']} | {b['1-3']:.4f} / {b['4-10']:.4f} / {b['>10']:.4f} | {note} |")
    A("")
    A("> † 重复项：与对应 COCO-s imgsz 单尺度逐图预测完全相同，仅用于校验原探针，不另计独立方法。")
    A("")

    # ---- §1 GT ----
    A("## 1. GT 变更与校验")
    A("")
    A("| contact | 图像 | 旧 GT | 新 GT | Δ | 桶 旧→新 | 用户确认依据 | 确认状态 |")
    A("|---|---|---:|---:|---:|---|---|---|")
    for u in gr["changed_rows"]:
        A(f"| {u['contact_index']} | `{u['image']}` | {u['old_gt']} | {u['new_gt']} | {u['delta']:+d} | {u['bucket_old']}→{u['bucket_new']} | {u['note']} | {u['confirmation_status']} |")
    cu = gr["confirmed_unchanged"]
    A(f"| {cu['contact_index']} | `{cu['image']}` | {cu['old_gt']} | {cu['new_gt']} | 0 | {bucket_of(cu['old_gt'])}→{bucket_of(cu['new_gt'])} | {cu['note']} | {cu['confirmation_status']} |")
    A("")
    A(f"- **校验**：37 数值行；old ΣGT=**{gr['old_gt_sum']}**，new ΣGT=**{gr['new_gt_sum']}**（Δ={gr['delta_sum']:+d}），正图 26 / 零图 11 不变；实际改变的 contact 集合 = 指定 7 图；`a3_bbox_human_confirmations.json` 的 previous/updated 值与 `a3_labeling_filled.csv` 的 37 个数值全部一致（CSV 数值合计 {gr['provenance']['csv_check']['sum']}）。")
    A(f"- **#19**：新 GT=1（塑料罐）；确认记录 `plastic_jar_box_id`={gr['changed_rows'][2].get('plastic_jar_box_id', '—')}，但框号不参与任何计数指标→对全部指标无影响。")
    A("- **#41**：GT=4 = 确认容器 1,2,4 + 漏计 1（3 号是窗户不算）；missing1 只计入 GT（使 FN 减少），不产生预测框，也不会直接增加任何方法 TP。")
    A("- **#18 / #41 / #45**：均已最终确认并落入新 GT；`#34=3` 确认不变（CSV annotation_status 仍为 `approx_user_wechat`，值不变）。")
    A(f"- **近似行 caveat**：CSV 仍标 `approx_user_wechat` 的 7 行为 `{'`, `'.join(gr['approx_rows_note']['csv_annotation_status_approx'])}`（旧口径已含≈行；本次只改用户明确确认的数值，未重新估计其余近似行）。")
    A("")
    A("### 1.1 桶的 GT/图数（旧→新）")
    A("")
    A("| 桶 | 旧 GT241：图 / GT | 新 GT240：图 / GT | 变化 |")
    A("|---|---:|---:|---|")
    bo = {b["bucket"]: b for b in gr["bucket_summary_old"]}
    bn = {b["bucket"]: b for b in gr["bucket_summary_new"]}
    for key in ("0", "1-3", "4-10", ">10"):
        o, n = bo[key], bn[key]
        A(f"| {key} | {o['images']} / {o['gt']} | {n['images']} / {n['gt']} | 图 {n['images']-o['images']:+d}，GT {n['gt']-o['gt']:+d} |")
    A(f"| **合计** | **37 / 241** | **37 / 240** | **图 0，GT −1** |")
    A("")
    A("- 桶定义：按 GT 计数 `0`、`1-3`、`4-10`、`>10`（≥11）；桶 0 的 GT=0，无 recall；其 pred 框数即零 GT FP 框数。")
    A("- 桶成员迁移：#14 4→3（4-10→1-3）、#41 3→4（1-3→4-10）、#45 2→5（1-3→4-10）；#42 5→4 留 4-10；#18/#19/#28 留 1-3。")
    A("")

    # ---- §2 methods ----
    A("## 2. 口径与逐图重建方法（零模型推理）")
    A("")
    A("- **每图计数指标**：`tp=min(gt,pred)`、`fp=max(0,pred-gt)`、`fn=max(0,gt-pred)`；`pred=Σpred`；`P=TP/pred`、`R=TP/240`、`F1=2TP/(2TP+FP+FN)`。")
    A("- **anyhit**：GT>0 且 pred>0 的正图数（分母 26）；**零GT FP**：GT=0 且 pred>0 的图数 / 这些零 GT 图上的 pred 框总数（分母 11 图）。")
    A("- **(a) 标注 lane**：`a3_labeled_lanes_43.json` 的 `groups.container`（lab_items_yolo）/ `groups.proxy_container`（yolo11n COCO nano proxy）；与 `a3_labeled_scene_eval_45.json` 的旧逐图 pred 完全一致。")
    A("- **(b) COCO-s imgsz**：`a3_coco_s_imgsz_probe.json` results `640/960/1280` 的 `per_image_boxes` 框数（= `per_image_pred`）；单模型单尺度；conf0.25、跨类NMS0.5。")
    A("- **(c) V2 框池**：`a3_bbox_proposals_v2.json` `per_image[].n_after_nms`（37 个数值 GT 行；8 个 GT-null 行排除；V2 old gtC 与旧 GT 逐图核对相同）。")
    A("- **(d) COCO-s tiled**：`full/tiles2x2/tiles3x3` 直接用各 config 的 `per_image_boxes` 框数；3 个 union 原文件只存旧聚合，逐图 pred 由两个 config 的 `per_image_boxes` 拼接后**重新贪心跨类 NMS IoU0.5**（conf 降序；IoU>0.5 抑制）得到（原探针文档同法：`从各config per_image_boxes重新NMS0.5合并`）。")
    A("- **(e1) 多尺度并集**：`640/960/1280` 单尺度复用 imgsz 逐图框（与 ms 探针旧单尺度聚合一致）；`640+960 / 640+1280 / 960+1280 / 640+960+1280` 由保存的 imgsz 逐图框按尺度拼接后同法 NMS0.5 得到逐图 pred。")
    A("- **(e2) 轻量 ensemble**：单 YW-s 用 `a3_lightweight_ensemble_probe.json` 保存的逐图原始框先做 per-source NMS0.5（lab_terms 83→68 框；broad_bottle 62→62 框）；coco_s=COCO-s@640 的 119 框；coco_n=V2 `per_image[].raw_boxes` 中 `source=='coco'` 的 87 框（逐图数与 nano lane 的 `groups.proxy_container` 相同）；ensemble 逐图 pred = 源框拼接后跨源/跨类贪心 NMS0.5。")
    A("- **关键校验**：所有 26 条方法的**旧 GT241 聚合指标**均与旧文件存储值逐项精确一致（TP/FP/FN/pred/P/R/F1、anyhit、零GT图/框、桶 recall；lanes 另逐图匹配旧 per_image）。union/ensemble 的逐图重建也逐一复现旧聚合（含桶），故不是新推理，只是既有框的确定性重算。")
    A("")

    # ---- §3 new results ----
    A("## 3. 新 GT240 全量结果（主表，按方法族排列；†=重复项）")
    A("")
    A("| 族 | 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 | 桶 4-10 | 桶 >10 |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for m in report["methods"]:
        n = m["new"]
        b = n["bucket_recall"]
        dag = "†" if m["duplicate_of"] else ""
        A(f"| {m['family_label']} | {m['name']}{dag} | {n['tp']}/{n['fp']}/{n['fn']} | {n['precision']:.4f} | {fpct(n['recall'])} | {n['f1']:.4f} | {n['anyhit']}/26 | {n['zfp_img']}/{n['zfp_box']} | {b['1-3']:.4f} | {b['4-10']:.4f} | {b['>10']:.4f} |")
    A("")
    A("> † `tiled.full`、`ms.640`、`ms.960`、`ms.1280`、`light.coco_s` 与对应 `coco_s.imgsz.*` 的逐图预测完全相同（重复项，不另计独立方法）。独立方法 21 个。")
    A("> 零 GT 桶（0 桶，11 图 / GT=0）的 pred 框数=上表零GT框列；旧=新，Δ=0。")
    A("")

    # ---- §4 old -> new ----
    A("## 4. 旧 GT241 → 新 GT240 对照与 Δ")
    A("")
    A("| 族 | 方法 | TP/FP/FN 旧→新 | P 旧→新 (Δpp) | R 旧→新 (Δpp) | F1 旧→新 (Δpp) | anyhit 旧→新 | 零GT 图/框 旧→新 |")
    A("|---|---|---|---|---|---|---|---|")
    for m in report["methods"]:
        o, n, d = m["old"], m["new"], m["delta"]
        dag = "†" if m["duplicate_of"] else ""
        A(
            f"| {m['family_label']} | {m['name']}{dag} | {o['tp']}/{o['fp']}/{o['fn']} → {n['tp']}/{n['fp']}/{n['fn']} | "
            f"{o['precision']:.4f} → {n['precision']:.4f} ({fpp(d['precision_pp'])}pp) | "
            f"{fpct(o['recall'])} → {fpct(n['recall'])} ({fpp(d['recall_pp'])}pp) | "
            f"{o['f1']:.4f} → {n['f1']:.4f} ({fpp(d['f1_pp'])}pp) | "
            f"{o['anyhit']} → {n['anyhit']} | {o['zfp_img']}/{o['zfp_box']} → {n['zfp_img']}/{n['zfp_box']} |"
        )
    A("")
    A("- Δ 由旧 GT241 / 新 GT240 分别重算后相减；P/R/F1 的 pp 为百分点（new−old）。全部方法 Δanyhit=0、Δ零GT图/框=0。")
    A("- 注：R 的分母由 241 变 240，因此即使 TP 不变，R 也可能小幅变化（如 tiles2x2）；F1 也随 FP/FN 变动。")
    A("")

    # ---- §5 buckets ----
    A("## 5. 桶重算明细（0 / 1-3 / 4-10 / >10；旧→新）")
    A("")
    A("| 方法 | 0 桶（11图/GT0）旧→新：零GT图/框 | 1-3 桶 recall 旧→新 (Δpp) | 4-10 桶 recall 旧→新 (Δpp) | >10 桶 recall 旧→新 (Δpp) |")
    A("|---|---|---|---|---|")
    for m in report["methods"]:
        o, n, d = m["old"], m["new"], m["delta"]
        dag = "†" if m["duplicate_of"] else ""
        cells = []
        for key in TRACKED_BUCKETS:
            cells.append(bucket_arrow(o["bucket_recall"][key], n["bucket_recall"][key], d["bucket_recall_pp"][key]))
        A(f"| {m['name']}{dag} | {o['zfp_img']}/{o['zfp_box']} → {n['zfp_img']}/{n['zfp_box']}（不变） | {cells[0]} | {cells[1]} | {cells[2]} |")
    A("")
    A("- 0 桶：11 张零 GT 图，GT=0，桶 recall 无定义（n/a）；桶 pred 框数=零GT框数（与旧 GT 相同）。表中零GT图/框旧→新均为不改变。")
    A("- 每方法的桶内 `images / gt / pred / tp / fp / fn / recall` 完整值（旧、新）见 JSON `methods[].old.buckets` / `methods[].new.buckets`。")
    A("")

    # ---- §6 contribution matrix ----
    A("## 6. 按变更图的 TP/FP/FN 贡献（旧→新，仅列发生变化的项）")
    A("")
    hdr = " | ".join(f"{ci}（{old_gt[data['by_ci'][ci]['name']]}→{new_gt[data['by_ci'][ci]['name']]}）" for ci in changed_cis)
    A(f"| 方法 | pred@七图 [{','.join(changed_cis)}] | {hdr} |")
    A("|---|---|" + "---|" * len(changed_cis))
    for m in report["methods"]:
        dag = "†" if m["duplicate_of"] else ""
        preds = ",".join(str(m["changed_image_effects"][i]["pred"]) for i in range(len(changed_cis)))
        cells = []
        for ci in changed_cis:
            e = next(x for x in m["changed_image_effects"] if x["contact_index"] == ci)
            cells.append(delta_cell(e))
        A(f"| {m['name']}{dag} | {preds} | " + " | ".join(cells) + " |")
    A("")
    A("- 例：`coco_s.imgsz.640` 在 #45 旧 GT2、pred4 → 旧 TP2/FP2；新 GT5、pred4 → 新 TP4/FP0（TP+2/FP−2/FN+1），故总 TP 116→118、FP 3→1、FN 125→122。")
    A("- `tiled.tiles3x3` 是唯一 F1 下降：旧 161/33/80 → 新 160/34/80；#18 pred4 从旧 GT3「TP3+FP1」变新 GT2「TP2+FP2」→ TP−1/FP+1。")
    A("- `tiles2x2` 的 TP 不变但 FN 93→92（#19 GT2→1 时 pred1：旧 TP1/FN1，新 TP1/FN0），R/F1 略升。")
    A("- 各方法完整 37 图预测框数见 JSON `per_image_pred_counts`；每方法七图贡献见 `methods[].changed_image_effects`。")
    A("")

    # ---- §7 gates ----
    A("## 7. 容器-only 门槛复核（沿用旧探针阈值；post-hoc，不是验收）")
    A("")
    A("- 阈值（旧探针容器检查）：`container R>=0.60` 且 `bucket 4-10 recall>=0.50` 且 `zero-GT FP boxes<=1`。")
    A(f"- **旧 GT241 通过**：`{'`, `'.join(report['container_gates']['passing_old_GT241'])}`。")
    A(f"- **新 GT240 通过**：`{'`, `'.join(report['container_gates']['passing_new_GT240'])}`。")
    A(f"- 通过集合旧→新是否不变：**{report['container_gates']['membership_unchanged']}**。")
    A("")
    A("| 通过方法（新 GT240） | R | 4-10 桶 | 零GT 框 | R≥60% | 4-10≥50% | 零GT≤1 |")
    A("|---|---:|---:|---:|---|---|---|")
    for mid in report["container_gates"]["passing_new_GT240"]:
        m = by_id[mid]
        n = m["new"]
        c = m["container_checks_new"]
        A(f"| {m['name']} | {fpct(n['recall'])} | {n['bucket_recall']['4-10']:.4f} | {n['zfp_box']} | {'✅' if c['container_R>=0.60'] else '❌'} | {'✅' if c['bucket_4_10_recall>=0.50'] else '❌'} | {'✅' if c['zero_gt_FP_boxes<=1'] else '❌'} |")
    A("")
    A("- **重要限制**：旧探针的 `heat_hits>=5/10` 与 `sampled_box_validity>=0.80` 在 real-EHS 无 object/bbox GT 下**未评估（fail-closed not assessed）**；上表仅容器三项。无 bbox GT、post-hoc dev、非盲 → **不是验收，不得宣称可上线/全链可用**。")
    A("- 高 F1 方法中 `ms.640+960+1280`、`ms.960+1280` 因 4–10 桶 <0.50 未通过；`V2 bbox proposals`、`tiled union full+tiles2x2`、`tiled union full+tiles3x3`、`tiled union tiles2x2+tiles3x3` 容器三项通过。所有旧/新通过集合相同，GT240 只改善数值，不改变容器门槛结论。")
    A("")

    # ---- §8 validation, supersedes, limits ----
    A("## 8. 验证、取代声明与复现")
    A("")
    A("### 8.1 已执行的校验")
    A("")
    A(f"- GT：旧 Σ=241，新 Σ=240；37 数值行；正图 26、零图 11；改变集合=指定7图；`a3_bbox_human_confirmations.json` 与 `a3_labeling_filled.csv` 交叉核对全部通过（CSV 37 数值行之和=240）。")
    A("- 旧 GT241 聚合复现：**26/26** 条方法旧指标与旧文件存储值精确一致（lanes 的旧 per-image pred/TP/FP/FN 也逐图一致）。")
    A("- 重建一致性：tiled unions（3）、ms unions（4）、light 单 YW-s（2）与 ensembles（4）的逐图 pred 均由保存框 NMS0.5 重建；其旧 GT241 聚合（含 anyhit、零 GT、桶）全部精确复现。")
    A("- 重复项一致性：`tiled.full`=`ms.640`=`light.coco_s`=`coco_s.imgsz.640`；`ms.960`/`ms.1280` 与对应 imgsz 单尺度逐图 pred 一致。")
    A("- 新 GT240 不变量（脚本断言，26/26）：`tp+fp=pred`、`tp+fn=240`；桶 GT 合计 240、桶图数合计 37、0 桶 GT=0；Δanyhit=0、Δ零GT图/框=0。")
    A("- 无模型推理/无 API/无权重/无 blind/default 修改；仅写指定 3 个新文件。")
    A("")
    A("### 8.2 旧数字作废声明（重要）")
    A("")
    A("> **凡引用旧 GT241 的 A3 容器场景计数数字（TP/FP/FN/P/R/F1/anyhit/零GT/桶）一律作废，全部以本表 GT240 重算为准。**旧报告（包括但不限于下列文件）只在历史/诊断意义上保留，不得再作为当前口径引用；任何把旧 GT241 数字与新 GT240 数字混用的表格都无效。")
    A("")
    for doc in OLD_GT_DOCS_SUPERSEDED:
        A(f"- 旧 GT241 文档：`{doc}`")
    A("- 其他仍引用 GT241 的旧表/摘要/夜间状态等同理作废；本表覆盖指定的 26 条线上容器方法记录（21 独立方法）。未在本次重算列表内的旧方法，其 GT241 数字也不得继续引用为当前值。")
    A("")
    A("### 8.3 局限（不得越界解读）")
    A("")
    for lim in report["limitations"]:
        A(f"- {lim}")
    A("")
    A("### 8.4 输入与复现")
    A("")
    A(f"- 复现命令：`{report['reproduce']['command']}`（纯本地 JSON/CSV 处理；无 torch/模型/网络）。")
    A("- 输入文件（SHA256/字节数在 JSON `inputs`）：")
    for inp in report["inputs"]:
        A(f"  - `{inp['file']}` — {inp['bytes']} bytes, sha256 `{inp['sha256'][:16]}…`")
    A("- 输出：`scripts/a3_reconciled_eval_r741.py`（本脚本，可重跑）、`reports/fusion/a3_reconciled_eval_r741.json`（完整机器可读结果：26 方法 old/new/delta/桶/逐图预测/贡献/门槛）、`reports/fusion/a3_reconciled_eval_r741.md`（本报告）。")
    A("")
    return "\n".join(md) + "\n"


def main() -> None:
    report, md = build_report()
    # write only the two report outputs; the script itself is the third allowed file.
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(md, encoding="utf-8")

    # compact stdout verification
    gr = report["gt_reconciliation"]
    print("WROTE", OUT_JSON.relative_to(ROOT), OUT_JSON.stat().st_size, "bytes")
    print("WROTE", OUT_MD.relative_to(ROOT), OUT_MD.stat().st_size, "bytes")
    print("GT old/new:", gr["old_gt_sum"], "->", gr["new_gt_sum"], "| numeric rows:", gr["numeric_rows"],
          "| positive:", gr["positive_images"], "| zero:", gr["zero_gt_images"])
    print("changed:", [(u["contact_index"], u["old_gt"], u["new_gt"]) for u in gr["changed_rows"]])
    print("methods:", len(report["methods"]), "unique:", len(report["rankings"]["unique_method_ids"]),
          "| old stored matched:", sum(1 for m in report["methods"] if m["old_stored_match"]), "/", len(report["methods"]))
    print("old/new bucket:", [(b["bucket"], b["images"], b["gt"]) for b in gr["bucket_summary_old"]], "->",
          [(b["bucket"], b["images"], b["gt"]) for b in gr["bucket_summary_new"]])
    h = report["headlines"]
    print("best_f1:", h["best_f1"]["id"], h["best_f1"]["precision"], h["best_f1"]["recall"], h["best_f1"]["f1"])
    print("best_recall:", h["best_recall"]["id"], h["best_recall"]["precision"], h["best_recall"]["recall"], h["best_recall"]["f1"])
    print("best_precision:", h["best_precision"]["id"], h["best_precision"]["precision"], h["best_precision"]["recall"], h["best_precision"]["f1"])
    print("f1_decreased:", h["f1_decreased_methods"])
    print("container_gates passing new:", report["container_gates"]["passing_new_GT240"],
          "| unchanged:", report["container_gates"]["membership_unchanged"])
    print("checks: sum240=", sum(m["new"]["gt"] for m in report["methods"]) // len(report["methods"]),
          "| all bucket sums 240=", all(sum(b["gt"] for b in m["new"]["buckets"]) == 240 for m in report["methods"]))


if __name__ == "__main__":
    main()

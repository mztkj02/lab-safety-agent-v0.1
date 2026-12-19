#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A3 container scene-count evaluation under GT243 (r748).

GT lineage on the 37 numeric-GT real-EHS dev images:
  * GT241: pre-bbox-confirmation old labels (historical only).
  * GT240: r741 after first8 bbox/voice clarifications (historical only).
  * GT245: r743 after sheet04 (#25 2->7 +5; #36 user 漏6 -> confirmed1+missing6=7).
  * GT243 (CURRENT): GT245 with #36 updated by user-delegated Kimi K3.1 Pro review
           (confidence 0.96: 5 large plastic jugs visible -> GT7->5, missing6->4).
           #25 stays 7; all other 35 numeric rows unchanged. 243 = 245 - 2.

This script is an offline adaptation of scripts/a3_reconciled_eval_gt245_r743.py:
  * NO model inference, NO API calls, NO edits to existing JSON/CSV/MD/blind/default.
  * Reads saved per-image boxes/pred counts only; reuses the same greedy cross-class
    NMS IoU0.5 reconstruction for tiled unions / multi-scale unions.
  * Every required method's GT245 previous metrics are cross-checked exactly against
    a3_reconciled_eval_gt245_r743.json; GT241/GT240 history comes from that report's
    gt_rows (and are independently recomputed here).  The extra fused pool is
    cross-checked against a3_bbox_proposals_fused_r744.json summary under GT245.
  * Scene-count metric only: TP=min(gt,pred), FP=max(0,pred-gt), FN=max(0,gt-pred)
    per image. Count-level ceiling, NOT bbox matching/IoU/mAP, NOT acceptance.

Writes only:
  reports/fusion/a3_reconciled_eval_gt243_r748.json
  reports/fusion/a3_reconciled_eval_gt243_r748.md
Run:  python scripts/a3_reconciled_eval_gt243_r748.py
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
OUT_JSON = FUSION / "a3_reconciled_eval_gt243_r748.json"
OUT_MD = FUSION / "a3_reconciled_eval_gt243_r748.md"
OLD_GT245_JSON = FUSION / "a3_reconciled_eval_gt245_r743.json"

SCHEMA = "a3-reconciled-eval-gt243-r748-v1"
ROUND = "r748"
GT241_SUM = 241
GT240_SUM = 240
GT245_SUM = 245
GT243_SUM = 243
NUMERIC_ROWS = 37
POSITIVE_IMAGES = 26
ZERO_GT_IMAGES = 11
NMS_IOU = 0.5

BUCKETS = (("0", 0, 0), ("1-3", 1, 3), ("4-10", 4, 10), (">10", 11, 10**9))
TRACKED_BUCKETS = ("1-3", "4-10", ">10")

INPUT_FILES = [
    ("a3_labeling_filled.csv", "current GT243 source: 37 numeric rows sum 243 (#36=5, #25=7)"),
    ("a3_bbox_human_confirmations.json", "GT243 provenance: #36 Kimi .96 7->5/missing4; #25=7; sheet04/#36 history"),
    ("a3_labeled_lanes_43.json", "COCO nano proxy / lab_items_yolo container per-image counts"),
    ("a3_coco_s_imgsz_probe.json", "COCO-s saved per-image boxes @640/960/1280"),
    ("a3_bbox_proposals_v2.json", "V2 proposals per-image counts (n_after_nms)"),
    ("a3_coco_s_tiled_probe.json", "saved full / tiles2x2 / tiles3x3 per-image boxes for unions"),
    ("a3_bbox_proposals_fused_r744.json", "extra fused V2+tiles3x3 candidate pool per-image boxes (not required core)"),
    ("a3_reconciled_eval_gt245_r743.json", "previous GT245 metrics + GT241/GT240/GT245 maps; cross-check & history only"),
]

REQUIRED_KEY_IDS = [
    "lanes.yolo11n_coco_proxy_container",
    "lanes.lab_items_yolo_container",
    "coco_s.imgsz.640",
    "coco_s.imgsz.960",
    "coco_s.imgsz.1280",
    "v2.bbox_proposals",
    "tiled.union.full+tiles2x2",
    "tiled.union.full+tiles3x3",
    "tiled.union.tiles2x2+tiles3x3",
    "ms.640+960+1280",
]
FUSED_ID = "probe.fused_r744_v2+tiles3x3"

GT_UPDATE_NOTES_HIST = {
    "#14": "first8: 1,2,4 保温杯算容器；3 袋子不算 -> GT 4→3",
    "#18": "first8: 两框均为容器 -> GT 3→2",
    "#19": "first8: 只算 1 个塑料罐（2号） -> GT 2→1",
    "#28": "first8: 两个罐子均确认 -> GT 3→2",
    "#41": "first8: 1,2,4 确认容器 + 漏计1 -> GT 3→4",
    "#42": "first8: 4 个提案框均确认 -> GT 5→4",
    "#45": "first8: 5 个框全部确认 -> GT 2→5",
}
GT_NOTES = {
    "#25": "sheet04(human): 1-7 全确认、漏0 -> GT 2→7（+5）",
    "#36": "GT245: 用户漏6 -> confirmed1+missing6=GT7；GT243: Kimi .96 复核见5只大塑料壶 -> GT 7→5、missing 6→4；CSV=5",
    "#34": "first8: 1,2,3 均为容器，GT 3 不变（CSV status 仍 approx_user_wechat）",
}


# ---------------------------------------------------------------------------
# helpers (same conventions as r743)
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
    """Greedy cross-class NMS: conf descending, suppress IoU > thr (saved boxes only)."""
    kept: list[dict[str, Any]] = []
    for b in sorted(list(boxes), key=lambda x: -float(x["conf"])):
        if all(box_iou(b["xyxy"], k["xyxy"]) <= thr for k in kept):
            kept.append(b)
    return kept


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
    """new - old; pp = percentage-point difference of raw (unrounded) rates."""
    op, or_, of = raw_rates(old)
    np_, nr, nf = raw_rates(new)
    out: dict[str, Any] = {
        "tp": new["tp"] - old["tp"],
        "fp": new["fp"] - old["fp"],
        "fn": new["fn"] - old["fn"],
        "pred": new["pred"] - old["pred"],
        "anyhit": new["anyhit"] - old["anyhit"],
        "zfp_img": new["zfp_img"] - old["zfp_img"],
        "zfp_box": new["zfp_box"] - old["zfp_box"],
        "bucket_recall_pp": {},
        "bucket_recall_points": {},
        "bucket_gt": {},
    }
    for key, a, b in (("precision", op, np_), ("recall", or_, nr), ("f1", of, nf)):
        out[key] = None if (a is None or b is None) else round(b - a, 4)
        out[key + "_pp"] = None if (a is None or b is None) else round((b - a) * 100, 2)
        out[key + "_points"] = None if (a is None or b is None) else round(b - a, 4)
    for bkey in TRACKED_BUCKETS:
        ob = next(b for b in old["buckets"] if b["bucket"] == bkey)
        nb = next(b for b in new["buckets"] if b["bucket"] == bkey)
        a = (ob["tp"] / ob["gt"]) if ob["gt"] else None
        b = (nb["tp"] / nb["gt"]) if nb["gt"] else None
        out["bucket_recall_pp"][bkey] = None if (a is None or b is None) else round((b - a) * 100, 2)
        out["bucket_recall_points"][bkey] = None if (a is None or b is None) else round(b - a, 4)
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


def bucket_summary(gt: dict[str, int], names: list[str]) -> list[dict[str, Any]]:
    out = []
    for key, lo, hi in BUCKETS:
        ns = [n for n in names if lo <= gt[n] <= hi]
        out.append({"bucket": key, "images": len(ns), "gt": int(sum(gt[n] for n in ns))})
    return out


# ---------------------------------------------------------------------------
# predictions / methods
# ---------------------------------------------------------------------------
def build_predictions(names: list[str], gt241: dict[str, int]) -> tuple[list[dict[str, Any]], dict[str, dict[str, int]]]:
    lanes = load_json(FUSION / "a3_labeled_lanes_43.json")
    img = load_json(FUSION / "a3_coco_s_imgsz_probe.json")
    v2 = load_json(FUSION / "a3_bbox_proposals_v2.json")
    tiled = load_json(FUSION / "a3_coco_s_tiled_probe.json")
    fused = load_json(FUSION / "a3_bbox_proposals_fused_r744.json")

    specs: list[dict[str, Any]] = []
    preds: dict[str, dict[str, int]] = {}

    def add(method_id: str, family: str, family_label: str, name: str, pred: dict[str, int],
            source_file: str, pred_basis: str, note: str = "", duplicate_of: str | None = None,
            required_key: bool = False, extra: bool = False) -> None:
        assert set(pred) == set(names), f"{method_id}: pred name set mismatch"
        preds[method_id] = {n: int(pred[n]) for n in names}
        specs.append({
            "id": method_id, "family": family, "family_label": family_label, "name": name,
            "source_file": source_file, "pred_basis": pred_basis, "note": note,
            "duplicate_of": duplicate_of, "required_key": required_key, "extra_fused_pool": extra,
        })

    # (a) labeled lanes: COCO nano proxy + lab_items_yolo
    lab_by_name = {im["name"]: im for im in lanes["lanes"]["lab_items_yolo"]["images"]}
    co_by_name = {im["name"]: im for im in lanes["lanes"]["yolo11n_coco_proxy"]["images"]}
    assert set(lab_by_name) >= set(names) and set(co_by_name) >= set(names)
    lab_pred = {n: int(lab_by_name[n]["groups"].get("container", 0)) for n in names}
    nano_pred = {n: int(co_by_name[n]["groups"].get("proxy_container", 0)) for n in names}
    for n in names:
        assert sum(1 for d in lab_by_name[n].get("dets", []) if d.get("group") == "container") == lab_pred[n]
        assert sum(1 for d in co_by_name[n].get("dets", []) if d.get("group") == "proxy_container") == nano_pred[n]
    add("lanes.lab_items_yolo_container", "labeled_lanes", "标注 lane（43图）", "lab_items_yolo（container 组）",
        lab_pred, "a3_labeled_lanes_43.json", "groups.container（容器组计数）",
        required_key=True, note="自训90+类实验室物品模型；默认conf；post-hoc dev。")
    add("lanes.yolo11n_coco_proxy_container", "labeled_lanes", "标注 lane（43图）", "yolo11n COCO proxy（bottle/cup/wine glass）",
        nano_pred, "a3_labeled_lanes_43.json", "groups.proxy_container（COCO nano proxy 容器计数）",
        required_key=True, note="COCO nano proxy（非 lab_items 自训模型）；GT241旧 TP86/FP1；GT240/245 TP87/FP0。")

    # (b) COCO-s imgsz 640/960/1280
    img_results = img["results"]
    box_maps: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for tag in ("640", "960", "1280"):
        res = img_results[tag]
        bm = res["per_image_boxes"]
        assert set(bm) == set(names), f"imgsz {tag}: image set mismatch"
        box_maps[tag] = bm
        pred = {n: len(bm[n]) for n in names}
        assert all(pred[n] == int(res["per_image_pred"][n]) for n in names), f"imgsz {tag}: boxes/pred mismatch"
        add(f"coco_s.imgsz.{tag}", "coco_s_imgsz", "COCO-s imgsz 敏感性", f"COCO-s @{tag}（单模型单尺度）",
            pred, "a3_coco_s_imgsz_probe.json", "len(per_image_boxes)==per_image_pred；跨类NMS0.5；conf0.25",
            required_key=True, note="COCO proxy bottle/cup/wine glass；无新推理。")

    # (c) V2 bbox proposals
    v2_pred: dict[str, int] = {}
    for row in v2["per_image"]:
        if row.get("gtC") is None:
            continue
        assert int(row["gtC"]) == gt241[row["image"]], f"V2 gtC mismatch {row['contact_index']}"
        assert len(row["proposals"]) == int(row["n_after_nms"]), f"V2 proposals mismatch {row['contact_index']}"
        v2_pred[row["image"]] = int(row["n_after_nms"])
    assert len(v2_pred) == NUMERIC_ROWS and set(v2_pred) == set(names)
    add("v2.bbox_proposals", "bbox_proposals_v2", "V2 框池", "V2 bbox proposals（n_after_nms）",
        v2_pred, "a3_bbox_proposals_v2.json", "per_image[].n_after_nms；跨源跨类NMS0.5；37个数值GT行",
        required_key=True, note="COCO n/s/m/l + YW-l/m 的V2框池；GT241旧 TP151/FP19；GT240 153/17；GT245 158/12。")

    # (d) COCO-s tiled single + unions
    tiled_cfg = tiled["summary"]["configs"]
    for key, label in (("full", "tiled full"), ("tiles2x2", "tiled tiles2x2"), ("tiles3x3", "tiled tiles3x3")):
        cfg = tiled_cfg[key]
        bm = cfg["per_image_boxes"]
        assert set(bm) == set(names), f"tiled {key}: image set mismatch"
        pred = {n: len(bm[n]) for n in names}
        dup = "coco_s.imgsz.640" if key == "full" else None
        add(f"tiled.{key}", "coco_s_tiled", "COCO-s 重叠切块", label, pred,
            "a3_coco_s_tiled_probe.json", "len(per_image_boxes)；切块overlap10%回映 + 跨类NMS0.5",
            duplicate_of=dup,
            note="tiled full 与 COCO-s@640 逐图预测相同（重复项，不另计独立方法）。" if dup else "")
    for a, b in (("full", "tiles2x2"), ("full", "tiles3x3"), ("tiles2x2", "tiles3x3")):
        ukey = f"{a}+{b}"
        A = tiled_cfg[a]["per_image_boxes"]
        B = tiled_cfg[b]["per_image_boxes"]
        pred = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw = list(A[n]) + list(B[n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        add(f"tiled.union.{ukey}", "coco_s_tiled", "COCO-s 重叠切块", f"tiled union {a}+{b}", pred,
            "a3_coco_s_tiled_probe.json", "两 config per_image_boxes 拼接后贪心跨类NMS0.5（原探针同法；无推理）",
            required_key=True,
            note=f"从保存逐图框重建：raw {raw_total} -> kept {kept_total}；旧GT241聚合精确复现校验见 r743。")

    # (e) COCO-s multiscale unions (640/960/1280 combinations)
    for combo in ("640+960", "640+1280", "960+1280", "640+960+1280"):
        scales = combo.split("+")
        pred = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw = []
            for s in scales:
                raw += list(box_maps[s][n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        add(f"ms.{combo}", "coco_s_multiscale_union", "COCO-s 多尺度并集", f"ms union {combo}", pred,
            "a3_coco_s_imgsz_probe.json + a3_coco_s_multiscale_union_probe.json", "从 imgsz 逐图框按尺度拼接后贪心跨类NMS0.5（原探针同法；无推理）",
            required_key=(combo == "640+960+1280"),
            note=f"raw {raw_total} -> kept {kept_total}；单尺度重复项未列入本表。")

    # (f) extra fused pool (V2 + tiles3x3) -- post-hoc candidate pool only
    fused_by_img = {x["image"]: x for x in fused["per_image"]}
    assert len(fused_by_img) == NUMERIC_ROWS and set(fused_by_img) == set(names), "fused pool image set mismatch"
    fused_pred = {n: len(fused_by_img[n]["boxes"]) for n in names}
    add(FUSED_ID, "fused_candidate_pool_extra", "额外 fused 候选池（非必需项）", "fused V2+tiles3x3",
        fused_pred, "a3_bbox_proposals_fused_r744.json", "len(per_image[].boxes)；V2 + tiles3x3 去重合并保存池",
        extra=True, note="post-hoc dev 候选池，非默认/非验收/非盲测；单独标 extra，不计入 required core 排名。")

    return specs, preds


def build_gt() -> dict[str, Any]:
    old = load_json(OLD_GT245_JSON)
    old_rows = old["gt_rows"]
    assert len(old_rows) == NUMERIC_ROWS
    names = [r["image"] for r in old_rows]
    by_ci = {r["contact_index"]: r["image"] for r in old_rows}
    assert len(by_ci) == NUMERIC_ROWS

    gt241 = {r["image"]: int(r["gt241_historical"]) for r in old_rows}
    gt240 = {r["image"]: int(r["gt240_baseline"]) for r in old_rows}
    gt245 = {r["image"]: int(r["gt245_current"]) for r in old_rows}

    # ---- current GT243: CSV is authoritative; cross-check against confirmations ----
    csv_rows: dict[str, dict[str, str]] = {}
    with (FUSION / "a3_labeling_filled.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            csv_rows[row["contact_index"].strip()] = row
    assert len(csv_rows) == 45, f"CSV rows {len(csv_rows)} != 45"
    numeric_cis: list[str] = []
    csv_num: dict[str, int] = {}
    for ci, row in csv_rows.items():
        raw = (row.get("container_count_gt") or "").strip()
        try:
            v = int(float(raw))
        except ValueError:
            continue
        numeric_cis.append(ci)
        csv_num[ci] = v
    assert len(numeric_cis) == NUMERIC_ROWS and set(numeric_cis) == set(by_ci), "numeric CSV rows mismatch 37 numeric images"
    gt243: dict[str, int] = {}
    for ci in by_ci:
        gt243[by_ci[ci]] = csv_num[ci]
    assert sum(gt243.values()) == GT243_SUM, f"GT243 sum {sum(gt243.values())} != {GT243_SUM}"
    assert sum(gt241.values()) == GT241_SUM and sum(gt240.values()) == GT240_SUM and sum(gt245.values()) == GT245_SUM

    conf = load_json(FUSION / "a3_bbox_human_confirmations.json")
    rec36 = conf["records"]["#36"]
    assert int(rec36["gt_container_updated"]) == 5 and int(rec36["missing_reported"]) == 4
    assert csv_num["#36"] == 5 and gt243[by_ci["#36"]] == 5
    assert csv_num["#25"] == 7 and gt243[by_ci["#25"]] == 7
    assert int(conf["records"]["#25"]["gt_container_updated"]) == 7

    changed_245_243 = [ci for ci in by_ci if gt245[by_ci[ci]] != gt243[by_ci[ci]]]
    assert changed_245_243 == ["#36"], changed_245_243
    assert [ci for ci in by_ci if gt245[by_ci[ci]] != gt243[by_ci[ci]]][0] == "#36"
    assert all(gt243[by_ci[ci]] == gt245[by_ci[ci]] for ci in by_ci if ci != "#36")
    assert gt245[by_ci["#36"]] == 7 and gt243[by_ci["#36"]] == 5
    changed_240_245 = [ci for ci in by_ci if gt240[by_ci[ci]] != gt245[by_ci[ci]]]
    assert changed_240_245 == ["#25"], changed_240_245
    changed_241_240 = sorted([ci for ci in by_ci if gt241[by_ci[ci]] != gt240[by_ci[ci]]], key=lambda c: int(c[1:]))
    assert changed_241_240 == ["#14", "#18", "#19", "#28", "#41", "#42", "#45"], changed_241_240
    assert gt241[by_ci["#34"]] == gt240[by_ci["#34"]] == 3

    pos241 = sum(1 for v in gt241.values() if v > 0)
    pos240 = sum(1 for v in gt240.values() if v > 0)
    pos245 = sum(1 for v in gt245.values() if v > 0)
    pos243 = sum(1 for v in gt243.values() if v > 0)
    zero243 = sum(1 for v in gt243.values() if v == 0)
    assert all(p == POSITIVE_IMAGES for p in (pos241, pos240, pos245, pos243))
    assert zero243 == ZERO_GT_IMAGES
    assert {n for n in gt245 if gt245[n] > 0} == {n for n in gt243 if gt243[n] > 0}
    # CSV vs GT243 per-image
    for ci, name in ((r["contact_index"], r["image"]) for r in old_rows):
        assert csv_num[ci] == gt243[name], (ci, csv_num[ci], gt243[name])
    # old report's embedded CSV snapshot equals current CSV except #36 (old snapshot 7, current 5)
    old_csv = {r["contact_index"]: r["csv_container_count_gt"] for r in old_rows}
    csv_changed = [ci for ci in by_ci if old_csv[ci] != csv_num[ci]]
    assert csv_changed == ["#36"] and old_csv["#36"] == 7 and csv_num["#36"] == 5

    specs, preds = build_predictions(names, gt241)

    # ---- metrics for every method under all four GT versions ----
    methods: list[dict[str, Any]] = []
    old_by_id = {m["id"]: m for m in old["methods"]}
    name36 = by_ci["#36"]

    for spec in specs:
        mid = spec["id"]
        pred = preds[mid]
        m241 = compute_metrics(pred, gt241)
        m240 = compute_metrics(pred, gt240)
        m245 = compute_metrics(pred, gt245)
        m243 = compute_metrics(pred, gt243)
        assert m241["gt"] == GT241_SUM and m240["gt"] == GT240_SUM and m245["gt"] == GT245_SUM and m243["gt"] == GT243_SUM
        assert m241["images"] == m245["images"] == m243["images"] == NUMERIC_ROWS

        # older report crosschecks: GT245 previous / GT241 historical / GT240 baseline
        oldcheck: dict[str, Any] = {"available": mid in old_by_id, "match": None, "mismatches": []}
        if mid in old_by_id:
            om = old_by_id[mid]
            pairs = [("gt245_previous", m245, "new"), ("gt240_baseline", m240, "old"), ("gt241_historical", m241, "gt241_historical")]
            mism = []
            for label, mine, okey in pairs:
                theirs = om[okey]
                for k in ("tp", "fp", "fn", "pred", "anyhit", "zfp_img", "zfp_box"):
                    if int(mine[k]) != int(theirs[k]):
                        mism.append(f"{label}.{k}: mine={mine[k]} old={theirs[k]}")
                for k in ("precision", "recall", "f1"):
                    if mine[k] is None or theirs[k] is None:
                        if mine[k] != theirs[k]:
                            mism.append(f"{label}.{k}: mine={mine[k]} old={theirs[k]}")
                    elif abs(float(mine[k]) - float(theirs[k])) > 1e-9:
                        mism.append(f"{label}.{k}: mine={mine[k]} old={theirs[k]}")
                if "bucket_recall" in theirs:
                    for bk in TRACKED_BUCKETS:
                        a, b = mine["bucket_recall"].get(bk), theirs["bucket_recall"].get(bk)
                        if a != b:
                            mism.append(f"{label}.bucket_recall[{bk}]: mine={a} old={b}")
                if "buckets" in theirs:
                    for b_mine, b_old in zip(mine["buckets"], theirs["buckets"]):
                        for k in ("images", "gt", "pred", "tp", "fp", "fn", "recall"):
                            if b_mine[k] != b_old[k]:
                                mism.append(f"{label}.buckets[{b_mine['bucket']}].{k}: mine={b_mine[k]} old={b_old[k]}")
            oldcheck["match"] = not mism
            oldcheck["mismatches"] = mism
            if mism:
                raise AssertionError(f"{mid}: GT245 crosscheck mismatch: {mism[:6]}")

        # #36 changed-image effect (the only GT change)
        p36 = int(pred[name36])
        old_tp = min(gt245[name36], p36)
        old_fp = max(0, p36 - gt245[name36])
        old_fn = max(0, gt245[name36] - p36)
        new_tp = min(gt243[name36], p36)
        new_fp = max(0, p36 - gt243[name36])
        new_fn = max(0, gt243[name36] - p36)

        checks243 = container_checks(m243)
        checks245 = container_checks(m245)

        methods.append({
            **spec,
            "pred_total": m243["pred"],
            "gt243_current_tp_fp_fn": [m243["tp"], m243["fp"], m243["fn"]],
            "metrics": {
                "gt241_historical": m241,
                "gt240_baseline": m240,
                "gt245_previous": m245,
                "gt243_current": m243,
            },
            "delta": {
                "gt245_to_gt243": metric_delta(m245, m243),
                "gt240_to_gt243": metric_delta(m240, m243),
                "gt241_to_gt243": metric_delta(m241, m243),
            },
            "changed_image_effects": [{
                "contact_index": "#36",
                "image": name36,
                "pred": p36,
                "old_gt_gt245": gt245[name36],
                "new_gt_gt243": gt243[name36],
                "gt_delta": gt243[name36] - gt245[name36],
                "old_tp_fp_fn": [old_tp, old_fp, old_fn],
                "new_tp_fp_fn": [new_tp, new_fp, new_fn],
                "delta_tp_fp_fn": [new_tp - old_tp, new_fp - old_fp, new_fn - old_fn],
                "explanation": "pred<=5 at #36 for this method: TP unchanged, FP unchanged, FN shrinks by 2 (or by 2 if pred<5; here pred %d)" % p36,
            }],
            "container_checks": {
                "gt245_previous": checks245,
                "gt243_current": checks243,
                "all_container_checks_passed_gt245": checks245["all_container_checks_passed"],
                "all_container_checks_passed_gt243": checks243["all_container_checks_passed"],
                "membership_unchanged": checks243["all_container_checks_passed"] == checks245["all_container_checks_passed"],
            },
            "old_report_crosscheck": oldcheck,
        })

    # ---- fused extra crosscheck under GT245 against its own summary ----
    fused_spec = next(m for m in methods if m["id"] == FUSED_ID)
    fused_summary = load_json(FUSION / "a3_bbox_proposals_fused_r744.json")["summary"]
    fm245 = fused_spec["metrics"]["gt245_previous"]
    fused_mism = []
    for k_mine, k_sum in (("tp", "tp"), ("fp", "fp"), ("fn", "fn"), ("pred", "pred_total"), ("anyhit", "anyhit"),
                          ("zfp_img", "zero_gt_fp_images"), ("zfp_box", "zero_gt_fp_boxes")):
        if int(fm245[k_mine]) != int(fused_summary[k_sum]):
            fused_mism.append(f"{k_mine}: mine={fm245[k_mine]} summary={fused_summary[k_sum]}")
    for k in ("precision", "recall", "f1"):
        sv = fused_summary.get(k)
        if sv is not None and abs(float(fm245[k]) - float(sv)) > 5e-4:
            fused_mism.append(f"{k}: mine={fm245[k]} summary={sv}")
    if fused_mism:
        raise AssertionError(f"fused GT245 crosscheck mismatch: {fused_mism}")
    fused_crosscheck = {
        "source": "a3_bbox_proposals_fused_r744.json#summary (built under GT245: gt_total 245, tp 194, fp 27, fn 51, pred 221)",
        "gt245_match": True,
        "mismatches": [],
        "note": "fused extras GT245 matches saved summary; GT243 recomputed from saved per-image box counts.",
    }

    # ---- headlines ----
    def best(cands: list[dict[str, Any]], key: str) -> dict[str, Any] | None:
        vals = [m for m in cands if m["metrics"]["gt243_current"].get(key) is not None]
        if not vals:
            return None
        return max(vals, key=lambda m: (m["metrics"]["gt243_current"][key], m["id"]))

    core_unique = [m for m in methods if not m["extra_fused_pool"] and m["duplicate_of"] is None]
    required = [m for m in methods if m["required_key"] and m["duplicate_of"] is None and not m["extra_fused_pool"]]
    extra = [m for m in methods if m["extra_fused_pool"]]
    zero_fp_core = [m for m in core_unique if m["metrics"]["gt243_current"]["zero_gt_fp_count"] == 0]
    all_unique = core_unique + extra

    def brief(m: dict[str, Any]) -> dict[str, Any]:
        x = m["metrics"]["gt243_current"]
        d = m["delta"]["gt245_to_gt243"]
        return {
            "id": m["id"], "name": m["name"], "family": m["family"],
            "tp": x["tp"], "fp": x["fp"], "fn": x["fn"], "pred": x["pred"],
            "precision": x["precision"], "recall": x["recall"], "f1": x["f1"],
            "anyhit": x["anyhit"], "zero_gt_fp_images": x["zfp_img"], "zero_gt_fp_count": x["zfp_box"],
            "bucket_4_10_recall": x["bucket_recall"]["4-10"],
            "delta_tp_fp_fn_vs_gt245": [d["tp"], d["fp"], d["fn"]],
            "delta_f1_pp_vs_gt245": d["f1_pp"],
            "delta_recall_pp_vs_gt245": d["recall_pp"],
            "delta_f1_pp_vs_gt240": m["delta"]["gt240_to_gt243"]["f1_pp"],
            "delta_f1_pp_vs_gt241": m["delta"]["gt241_to_gt243"]["f1_pp"],
            "container_checks_gt243": m["container_checks"]["gt243_current"],
            "extra_fused_pool": m["extra_fused_pool"],
        }

    bf1 = best(core_unique, "f1")
    brec = best(core_unique, "recall")
    bprec = best(core_unique, "precision")
    bf1_req = best(required, "f1")
    brec_req = best(required, "recall")
    bf1_zfp = best(zero_fp_core, "f1")
    brec_zfp = best(zero_fp_core, "recall")
    bf1_all = best(all_unique, "f1")
    brec_all = best(all_unique, "recall")
    headlines = {
        "gt243_current_sum": GT243_SUM,
        "gt245_previous_sum": GT245_SUM,
        "gt_delta_gt245_to_gt243": -2,
        "only_changed_image": "#36",
        "best_f1_required_key_core": brief(bf1_req) if bf1_req else None,
        "best_f1_unique_core": brief(bf1) if bf1 else None,
        "best_recall_required_key_core": brief(brec_req) if brec_req else None,
        "best_recall_unique_core": brief(brec) if brec else None,
        "best_precision_unique_core": brief(bprec) if bprec else None,
        "best_f1_among_zero_gt_fp_zero_core": brief(bf1_zfp) if bf1_zfp else None,
        "best_recall_among_zero_gt_fp_zero_core": brief(brec_zfp) if brec_zfp else None,
        "best_f1_overall_including_fused_extra": brief(bf1_all) if bf1_all else None,
        "best_recall_overall_including_fused_extra": brief(brec_all) if brec_all else None,
        "delta_summary": {
            "all_methods_changed_tp_fp_fn": sorted({tuple(m["delta"]["gt245_to_gt243"][k] for k in ("tp", "fp", "fn")) for m in methods}),
            "all_methods_tp_delta": sorted({m["delta"]["gt245_to_gt243"]["tp"] for m in methods}),
            "all_methods_fp_delta": sorted({m["delta"]["gt245_to_gt243"]["fp"] for m in methods}),
            "all_methods_fn_delta": sorted({m["delta"]["gt245_to_gt243"]["fn"] for m in methods}),
            "f1_increased_methods": [m["id"] for m in methods if m["delta"]["gt245_to_gt243"]["f1"] is not None and m["delta"]["gt245_to_gt243"]["f1"] > 0],
            "f1_decreased_methods": [m["id"] for m in methods if m["delta"]["gt245_to_gt243"]["f1"] is not None and m["delta"]["gt245_to_gt243"]["f1"] < 0],
            "f1_unchanged_methods": [m["id"] for m in methods if m["delta"]["gt245_to_gt243"]["f1"] == 0],
            "anyhit_unchanged_all": all(m["delta"]["gt245_to_gt243"]["anyhit"] == 0 for m in methods),
            "zero_gt_fp_unchanged_all": all(m["delta"]["gt245_to_gt243"]["zfp_img"] == 0 and m["delta"]["gt245_to_gt243"]["zfp_box"] == 0 for m in methods),
            "why": "#36 pred <= 1 for every method; gt 7->5. TP/FP unchanged for all; FN decreases by 2 for every method (pred at #36 <= 5); F1/recall rise purely from the GT denominator change, not model change.",
        },
        "container_gates": {
            "definition": "R>=0.60 AND bucket_4_10_recall>=0.50 AND zero_gt_FP_boxes<=1 (container-only; heat/validity NOT assessed; not acceptance)",
            "passing_gt245_previous": [m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt245"]],
            "passing_gt243_current": [m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt243"]],
            "membership_unchanged_gt245_to_gt243": sorted([m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt245"]]) == sorted([m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt243"]]),
            "note": "fused_pool extra (if passing) is post-hoc candidate pool, not required core/acceptance.",
        },
    }

    # ---- GT reconciliation & history ----
    def migration(a: dict[str, int], b: dict[str, int]) -> dict[str, Any]:
        moved = []
        for ci in sorted(by_ci, key=lambda c: int(c[1:])):
            n = by_ci[ci]
            if bucket_of(a[n]) != bucket_of(b[n]):
                moved.append({"contact_index": ci, "image": n, "old_gt": a[n], "new_gt": b[n], "old_bucket": bucket_of(a[n]), "new_bucket": bucket_of(b[n])})
        ba = {x["bucket"]: x for x in bucket_summary(a, names)}
        bb = {x["bucket"]: x for x in bucket_summary(b, names)}
        return {
            "images_moving_bucket": moved,
            "bucket_images_old": {k: v["images"] for k, v in ba.items()},
            "bucket_images_new": {k: v["images"] for k, v in bb.items()},
            "bucket_gt_old": {k: v["gt"] for k, v in ba.items()},
            "bucket_gt_new": {k: v["gt"] for k, v in bb.items()},
            "bucket_gt_delta": {k: bb[k]["gt"] - ba[k]["gt"] for k in ba},
        }

    changed_rows_245_243 = []
    for ci in changed_245_243:
        n = by_ci[ci]
        rec = conf["records"][ci]
        changed_rows_245_243.append({
            "contact_index": ci, "image": n,
            "old_gt_gt245": gt245[n], "new_gt_gt243": gt243[n], "delta": gt243[n] - gt245[n],
            "old_bucket": bucket_of(gt245[n]), "new_bucket": bucket_of(gt243[n]),
            "confirmation_status": rec.get("status"),
            "reviewer": rec.get("reviewer"),
            "ai_review_confidence": (rec.get("ai_review") or {}).get("confidence"),
            "confirmed_ids": rec.get("confirmed_ids"),
            "missing_reported": rec.get("missing_reported"),
            "implied_container_count": rec.get("implied_container_count"),
            "note": "Kimi K3.1 Pro (confidence 0.96) saw 5 large plastic jugs -> GT 7->5, missing 6->4; user-delegated AI review, not human gold; CSV 5.",
            "csv_value_now": csv_num[ci],
        })

    changed_rows_240_245_hist = []
    for ci in changed_240_245:
        n = by_ci[ci]
        rec = conf["records"][ci]
        changed_rows_240_245_hist.append({
            "contact_index": ci, "image": n,
            "old_gt_gt240": gt240[n], "new_gt_gt245": gt245[n], "delta": gt245[n] - gt240[n],
            "old_bucket": bucket_of(gt240[n]), "new_bucket": bucket_of(gt245[n]),
            "note": "human sheet04: #25 1-7 all containers, missing0 -> GT 2->7 (+5); historical step only",
            "confirmation_status": rec.get("status"), "confirmed_ids": rec.get("confirmed_ids"), "missing_reported": rec.get("missing_reported"),
        })

    changed_rows_241_240_hist = []
    for ci in changed_241_240:
        n = by_ci[ci]
        changed_rows_241_240_hist.append({
            "contact_index": ci, "image": n,
            "old_gt_gt241": gt241[n], "new_gt_gt240": gt240[n], "delta": gt240[n] - gt241[n],
            "old_bucket": bucket_of(gt241[n]), "new_bucket": bucket_of(gt240[n]),
            "note": GT_UPDATE_NOTES_HIST[ci],
        })

    gt_rows: list[dict[str, Any]] = []
    for r in old_rows:
        ci = r["contact_index"]
        n = r["image"]
        rec = conf["records"].get(ci, {})
        gt_rows.append({
            "contact_index": ci,
            "image": n,
            "gt241_historical": gt241[n],
            "gt240_baseline": gt240[n],
            "gt245_previous": gt245[n],
            "gt243_current": gt243[n],
            "old_gt_gt245": gt245[n],
            "new_gt_gt243": gt243[n],
            "delta_gt245_to_gt243": gt243[n] - gt245[n],
            "delta_gt240_to_gt243": gt243[n] - gt240[n],
            "delta_gt241_to_gt243": gt243[n] - gt241[n],
            "changed_gt245_to_gt243": gt245[n] != gt243[n],
            "bucket_gt241": bucket_of(gt241[n]),
            "bucket_gt240": bucket_of(gt240[n]),
            "bucket_gt245": bucket_of(gt245[n]),
            "bucket_gt243": bucket_of(gt243[n]),
            "csv_container_count_gt": csv_num[ci],
            "csv_annotation_status": csv_rows[ci].get("annotation_status"),
            "confirmation_status": rec.get("status"),
            "note": GT_UPDATE_NOTES_HIST.get(ci, GT_NOTES.get(ci, "")),
        })

    gt_reconciliation = {
        "gt241_historical_sum": GT241_SUM,
        "gt240_baseline_sum": GT240_SUM,
        "gt245_previous_sum": GT245_SUM,
        "gt243_current_sum": GT243_SUM,
        "delta_gt241_to_gt243": GT243_SUM - GT241_SUM,
        "delta_gt240_to_gt243": GT243_SUM - GT240_SUM,
        "delta_gt245_to_gt243": GT243_SUM - GT245_SUM,
        "numeric_rows": NUMERIC_ROWS,
        "positive_images": POSITIVE_IMAGES,
        "zero_gt_images": ZERO_GT_IMAGES,
        "csv_numeric_sum": int(sum(csv_num.values())),
        "csv_numeric_rows": len(csv_num),
        "all_37_rows_csv_equal_gt243": all(csv_num[r["contact_index"]] == gt243[r["image"]] for r in old_rows),
        "changed_rows_gt245_to_gt243": changed_rows_245_243,
        "changed_rows_gt240_to_gt245_historical": changed_rows_240_245_hist,
        "changed_rows_gt241_to_gt240_historical": changed_rows_241_240_hist,
        "bucket_summary_gt241_historical": bucket_summary(gt241, names),
        "bucket_summary_gt240_baseline": bucket_summary(gt240, names),
        "bucket_summary_gt245_previous": bucket_summary(gt245, names),
        "bucket_summary_gt243_current": bucket_summary(gt243, names),
        "bucket_migration_gt245_to_gt243": migration(gt245, gt243),
        "bucket_migration_gt240_to_gt243": migration(gt240, gt243),
        "bucket_migration_gt241_to_gt243": migration(gt241, gt243),
        "gt243_provenance": "a3_labeling_filled.csv numeric rows (37 sum 243; #36=5, #25=7) + a3_bbox_human_confirmations.json #36 (Kimi .96 GT7->5, missing6->4) / #25=7. GT245 previous from a3_reconciled_eval_gt245_r743.json.",
        "history_note": "GT241 -> GT240: first8 7 rows; GT240 -> GT245: #25 2->7 (+5), #36 human 漏6=GT7; GT245 -> GT243: #36 Kimi .96 7->5 (-2). Old GT245/GT241/GT240 numbers are historical only; current is GT243.",
    }

    # ---- container gates per method ----
    container_gates = {
        "definition": "container-only gates: recall>=0.60 AND bucket_4_10_recall>=0.50 AND zero_gt_FP_boxes<=1; heat/validity NOT assessed -> not acceptance",
        "passing_gt245_previous": [m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt245"]],
        "passing_gt243_current": [m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt243"]],
        "membership_unchanged_gt245_to_gt243": sorted([m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt245"]]) == sorted([m["id"] for m in methods if m["container_checks"]["all_container_checks_passed_gt243"]]),
        "by_method": {m["id"]: {"gt245_previous": m["container_checks"]["gt245_previous"], "gt243_current": m["container_checks"]["gt243_current"]} for m in methods},
        "core_only_passing_gt243_current": [m["id"] for m in methods if m["required_key"] and m["duplicate_of"] is None and not m["extra_fused_pool"] and m["container_checks"]["all_container_checks_passed_gt243"]],
        "extra_fused_pool_passing_gt243_current": [m["id"] for m in methods if m["extra_fused_pool"] and m["container_checks"]["all_container_checks_passed_gt243"]],
    }

    # ---- consistency checks ----
    consistency_checks = [
        f"GT243 sum = {sum(gt243.values())} = 243; 37 numeric rows; 26 positive / 11 zero-GT; CSV numeric sum = {sum(csv_num.values())}.",
        "GT245 -> GT243 differs only at #36: 7 -> 5 (delta -2); other 36 numeric images identical.",
        "GT243 = GT240 + 3 = 241 + 2; GT240 = GT241 - 1; GT245 = GT240 + 5; GT243 = GT245 - 2.",
        "GT241 -> GT240 changed rows: #14,#18,#19,#28,#41,#42,#45 (7 rows; #34 stays 3); GT240 -> GT245 changed rows: #25 only; GT245 -> GT243 changed rows: #36 only.",
        "Positive-image set and zero-GT image set identical across GT241/GT240/GT245/GT243 -> anyhit and zero-GT FP unchanged for every method.",
        "CSV current values equal GT243 for all 37 numeric rows; old GT245 report embedded CSV snapshot differs only at #36 (old 7 -> current 5).",
        "#36 pred counts: coco_s 640/960/1280 = 0; V2 = 1; tiled full/2x2/3x3 = 0; tiled unions = 0; ms 640+960+1280 = 0; COCO nano = 0; lab_items = 0; fused extra = 1.",
        "For every method: GT245 -> GT243 TP delta 0, FP delta 0, FN delta -2; recall and F1 increase only because GT denominator drops 2 at #36; no new TP/FP.",
        "#36 GT 7->5 stays in 4-10 bucket: no image moves bucket; 4-10 bucket GT 67->65; 1-3 (19) and >10 (159) unchanged; zero 0 unchanged.",
        "Required-key method GT245 previous metrics match a3_reconciled_eval_gt245_r743.json methods[].new exactly (TP/FP/FN/pred/rates/anyhit/zeroGT/buckets); GT241/GT240 historical metrics also match.",
        "Fused extra pool under GT245 matches a3_bbox_proposals_fused_r744.json summary (TP194/FP27/FN51/pred221; P0.8778/R0.7918/F1.8326); under GT243 it is TP194/FP27/FN49/pred221.",
        "Bucket sums: GT243 0=0, 1-3=19, 4-10=65, >10=159 -> total 243.",
        "No new inference/API: only saved per-image boxes/pred counts loaded; union counts rebuilt with greedy cross-class NMS IoU0.5 from saved boxes.",
    ]

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "round": ROUND,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": "A3 container scene-count evaluation under GT243 (r748): GT245 -> GT243 only #36 7->5; all methods FN -2, F1/recall slightly up; not acceptance",
        "protection": {
            "cloud_api_called": False,
            "model_inference_called": False,
            "existing_inputs_modified": False,
            "blind_v1_v2_touched": False,
            "default_changed": False,
            "git_commit_or_push": False,
            "only_outputs": [str(OUT_JSON.relative_to(ROOT)).replace("\\", "/"), str(OUT_MD.relative_to(ROOT)).replace("\\", "/")],
        },
        "inputs": [{"file": f"reports/fusion/{name}", "sha256": sha256_file(FUSION / name), "use": use} for name, use in INPUT_FILES],
        "scope": {
            "images": 37,
            "numeric_gt_images": 37,
            "positive_images": 26,
            "zero_gt_images": 11,
            "gt_current": "GT243",
            "metric": "scene-count coarse evaluation only: TP=min(gt,pred), FP=max(0,pred-gt), FN=max(0,gt-pred) per image; micro P/R/F1; anyhit; zero-GT FP; GT buckets",
            "post_hoc_dev": True,
            "bbox_gt": False,
            "mAP_or_iou": False,
            "acceptance": False,
            "blind_or_test": False,
            "note": "Post-hoc dev scene-count reevaluation from existing saved boxes only; NOT acceptance; no bbox IoU/mAP; old GT245/241 numbers historical only.",
        },
        "headlines": headlines,
        "gt_reconciliation": gt_reconciliation,
        "gt_rows": gt_rows,
        "methods": methods,
        "container_gates": container_gates,
        "fused_pool_extra": {
            "id": FUSED_ID,
            "status": "extra post-hoc candidate pool only; not required core; not default/acceptance/blind",
            "crosscheck_gt245": fused_crosscheck,
            "metrics_gt245_previous": fused_spec["metrics"]["gt245_previous"],
            "metrics_gt243_current": fused_spec["metrics"]["gt243_current"],
            "delta_gt245_to_gt243": fused_spec["delta"]["gt245_to_gt243"],
            "note": "V2+tiles3x3 fused saved pool; GT245 matches its saved summary; under GT243 only #36 FN 51->49, TP/FP unchanged (pred 1).",
        },
        "methods_crosscheck": {
            "old_gt245_report": "reports/fusion/a3_reconciled_eval_gt245_r743.json",
            "all_available_old_methods_matched": all(m["old_report_crosscheck"]["match"] for m in methods if m["old_report_crosscheck"]["available"]),
            "checked_method_ids": [m["id"] for m in methods if m["old_report_crosscheck"]["available"]],
            "not_in_old_report": [m["id"] for m in methods if not m["old_report_crosscheck"]["available"]],
            "fused_extra_gt245_matched_own_summary": True,
        },
        "definitions": {
            "gt243_current": "37 numeric-GT real-EHS dev images; GT243 = GT245 with #36 7->5 (missing 4). #25=7; others unchanged.",
            "tp_fp_fn": "per image: tp=min(gt,pred); fp=max(0,pred-gt); fn=max(0,gt-pred). Micro totals over 37 images. Count-level ceiling, not box matching.",
            "precision": "micro TP / total predicted boxes",
            "recall": "micro TP / total GT (243)",
            "f1": "2*TP/(2*TP+FP+FN)",
            "anyhit": "images with gt>0 AND pred>0 (out of 26 positive images)",
            "zero_gt_fp": "images with gt==0 and pred>0 (out of 11 zero-GT images) / sum pred over gt==0 images = boxes",
            "buckets": "by current GT count: 0 | 1-3 | 4-10 | >10 (>=11); recall = sum(min(gt,pred)) / sum(gt) in bucket",
            "required_key_methods": REQUIRED_KEY_IDS,
            "duplicate_methods": "tiled.full repeats COCO-s@640 per-image predictions; kept for probe cross-check only, not an independent method.",
            "extra_fused_pool": "probe.fused_r744_v2+tiles3x3 is an extra post-hoc candidate-pool lane (not part of required core); reported separately; not default/acceptance.",
            "delta_convention": "delta = new - old (GT243 minus baseline); *_pp / *_points = percentage-point difference of raw unrounded rates; f1 also reported in points (0.01=1pp).",
        },
        "historical_notes": {
            "gt241": "pre-bbox-confirmation old labels sum 241; superseded.",
            "gt240": "r741 first8 clarifications sum 240; superseded.",
            "gt245": "r743 sheet04 #25 2->7 (+5), #36 user 漏6 GT7; sum 245; superseded by GT243 (#36 Kimi .96 7->5).",
            "gt243": "current r748: 243. Old GT245/241/240 numbers must not be mixed into current tables.",
            "old_reports_superseded": [
                "reports/fusion/a3_reconciled_eval_gt245_r743.md/.json",
                "reports/fusion/a3_reconciled_eval_r741.md/.json",
                "reports/fusion/a3_labeled_scene_eval_45.md/.json",
                "reports/fusion/a3_coco_s_imgsz_probe.md/.json",
                "reports/fusion/a3_bbox_proposals_v2.md/.json",
                "reports/fusion/a3_coco_s_tiled_probe.md/.json",
                "reports/fusion/a3_coco_s_multiscale_union_probe.md/.json",
                "reports/fusion/a3_lightweight_ensemble_probe.md/.json",
            ],
        },
        "limitations": [
            "Post-hoc dev scene-count coarse evaluation only: TP=min(gt,pred) is a count-level ceiling; no bbox GT, no IoU/mAP object-level validation, NOT acceptance, NOT blind/test evidence.",
            "GT243 #36 5/missing4 was updated by user-delegated Kimi K3.1 Pro vision review (confidence 0.96), not human gold; it is the current A3 container count per team decision.",
            "Only #36 changed (7->5); all other 36 numeric images unchanged; positive/zero-GT sets unchanged.",
            "Every method's pred at #36 is 0 or 1 (V2=1, fused=1, all others 0), so GT 7->5 leaves TP/FP unchanged and only shrinks FN by 2; F1/recall gains are denominator effects, not model improvements.",
            "No image changes GT bucket (#36 stays in 4-10); 4-10 bucket GT 67->65, its recall rises slightly; 1-3 and >10 buckets unchanged.",
            "Fused V2+tiles3x3 pool is an extra post-hoc candidate pool (best F1 overall 0.8362) — not required core, not default, not acceptance; kept labeled extra.",
            "Old GT245/GT241/GT240 figures and r741/r743/scene-eval reports are historical only and superseded for current reporting.",
            "Duplicate method tiled.full (=COCO-s@640) and single-scale duplicates not counted as independent methods in rankings.",
            "No heat/validity gates evaluated; container-only checks are not acceptance.",
            "No new predictions; ms/tiled unions reconstructed from saved boxes via greedy NMS IoU0.5; failures/uncertainty are inherited from saved boxes.",
            "A3 scene-count GT243 covers 37 numeric-GT images; object GT v2 (17 images, GT85) is separate and does not alter GT243.",
        ],
        "reproduce": {
            "command": "python scripts/a3_reconciled_eval_gt243_r748.py",
            "outputs": ["reports/fusion/a3_reconciled_eval_gt243_r748.json", "reports/fusion/a3_reconciled_eval_gt243_r748.md"],
            "runtime": "local Python stdlib only; zero API; seconds",
            "upstream": "adapts scripts/a3_reconciled_eval_gt245_r743.py (same NMS/metric definitions); reads old report for GT241/240/245 history & crosscheck.",
        },
        "consistency_checks": consistency_checks,
    }
    return report


# ---------------------------------------------------------------------------
# markdown
# ---------------------------------------------------------------------------
def f4(x: float | None) -> str:
    return "—" if x is None else f"{x:.4f}"


def fpct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.2f}%"


def signed(x: Any, digits: int = 2) -> str:
    if x is None:
        return "—"
    if digits == 0:
        return f"{int(x):+d}"
    return f"{x:+.{digits}f}"


def render_markdown(report: dict[str, Any]) -> str:
    H = report["headlines"]
    G = report["gt_reconciliation"]
    methods = report["methods"]
    L: list[str] = []
    a = L.append
    a("# A3 容器场景计数重算（r748；当前 GT243 = GT245 仅 #36 7→5；post-hoc dev 粗评，非验收）")
    a("")
    a(f"- 生成时间（UTC）：{report['generated_at']}；round：`{report['round']}`；schema：`{report['schema']}`。")
    a("- **零 API、零模型推理、无新预测**：只读既有逐图框/预测与 GT 记录，按 GT243 重算；仅写本报告两个输出文件，未改旧数据/default/blind。")
    a("- **范围**：37 张 A3 数值 GT 图（26 正图 / 11 零 GT 图）；容器 GT = **GT243**。")
    a("- **口径（必须同读）**：场景计数粗评、post-hoc dev、非盲、**无 bbox GT / 无 IoU / 无 mAP / 非验收**；TP=min(gt,pred) 是计数级上限，不代表框对得上。**旧 GT245/GT241/GT240 数字对当前口径已作废（仅历史追溯）。**")
    a("")
    a("## 0. 必读结论（TL;DR，GT243）")
    a("")
    a("- **当前容器 GT = 243** = GT245 − 2（唯一变化 **#36 7→5**；missing 6→4；Kimi K3.1 Pro 置信 .96 见 5 只大塑料壶）。#25=7、其余 35 张数值图不变；CSV 37 行合计 243。")
    a("- **GT245 → GT243 的机理**：所有方法在 #36 的预测数都是 0 或 1（V2=1、fused=1、其余=0）→ **所有方法 TP Δ0 / FP Δ0 / FN −2**；P 不变，Recall/F1 仅因 GT 分母减小而小幅上升（不是模型变好）。anyhit 与零 GT FP 全部不变；#36 仍在 4–10 桶（桶 GT 67→65，无图换桶）。")
    a("- **必列关键方法（GT243；Δ vs GT245）**")
    a("")
    a("| 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 / 4-10 / >10 | ΔTP/ΔFP/ΔFN | ΔR(pp) | ΔF1(pp) |")
    a("|---|---:|---:|---:|---:|---|---|---|---:|---:|---:|")
    for mid in ["coco_s.imgsz.640", "coco_s.imgsz.960", "coco_s.imgsz.1280", "v2.bbox_proposals", "tiled.full", "tiled.tiles2x2", "tiled.tiles3x3", "tiled.union.full+tiles2x2", "tiled.union.full+tiles3x3", "tiled.union.tiles2x2+tiles3x3", "ms.640+960+1280", "lanes.yolo11n_coco_proxy_container", "lanes.lab_items_yolo_container", FUSED_ID]:
        m = next(x for x in methods if x["id"] == mid)
        x = m["metrics"]["gt243_current"]
        d = m["delta"]["gt245_to_gt243"]
        b = x["bucket_recall"]
        lab = m["name"] + ("（extra 候选池，非核心）" if m["extra_fused_pool"] else ("† 重复项" if m["duplicate_of"] else ""))
        a(f"| {lab} | {x['tp']}/{x['fp']}/{x['fn']} | {x['precision']:.4f} | {fpct(x['recall'])} | {x['f1']:.4f} | {x['anyhit']}/26 | {x['zfp_img']}/{x['zfp_box']} | {f4(b['1-3'])} / {f4(b['4-10'])} / {f4(b['>10'])} | {signed(d['tp'],0)}/{signed(d['fp'],0)}/{signed(d['fn'],0)} | {signed(d['recall_pp'])} | {signed(d['f1_pp'])} |")
    a("")
    a("- **最高 F1（required-key 核心）**：`tiled union full+tiles3x3` — TP/FP/FN **188/38/55**，P **0.8319**，R **77.37%**，F1 **0.8017**（GT245 时 0.7983；+0.34pp）。")
    a("- **最高 F1（全部唯一方法，含 fused extra）**：`fused V2+tiles3x3` — TP/FP/FN **194/27/49**，P **0.8778**，R **79.84%**，F1 **0.8362**；**extra 候选池，非核心/非验收/非默认**。")
    a("- **最高 Recall（核心）**：`tiled union tiles2x2+tiles3x3` — R **78.60%**，P 0.6920，F1 0.7360；TP/FP/FN 191/85/52。")
    a("- **最高 P（核心独立）**：`yolo11n COCO proxy（bottle/cup/wine glass）`（COCO nano）— P **100.00%**，R 35.80%，F1 0.5273；零GT 0/0。")
    a("- **零 GT FP=0 中最高的核心 F1**：`ms.640+960+1280` — P 0.9689 / R 64.20% / F1 **0.7723**，TP/FP/FN 156/5/87；零GT 0/0。零GT FP=0 中最高 R：`tiled.union.full+tiles2x2` — R **67.08%** / F1 0.7477。")
    a("- **V2 / full+2x2 / COCO-s@640 速览**：V2 158/12/85，P 0.9294，R 65.02%，F1 0.7651（ΔF1 +0.37pp）；full+2x2 163/30/80，P 0.8446，R 67.08%，F1 0.7477（+0.34pp）；COCO-s@640 118/1/125，P 0.9916，R 48.56%，F1 0.6519（+0.36pp）。")
    a("- **容器-only 门槛通过集合 GT245→GT243 不变**：`v2.bbox_proposals`, `tiled.union.full+tiles2x2`, `tiled.union.full+tiles3x3`, `tiled.union.tiles2x2+tiles3x3`（核心）；fused extra 也通过。**heat/validity 未评估 → 非验收。**")
    a("")
    a("## 1. GT243 对账与校验（GT241 → GT240 → GT245 → **GT243**）")
    a("")
    a("| 版本 | 合计 | Δ 到 GT243 | 说明 |")
    a("|---|---:|---:|---|")
    a(f"| GT241（历史） | {G['gt241_historical_sum']} | {G['delta_gt241_to_gt243']:+d} | bbox 确认前旧标签 |")
    a(f"| GT240（历史） | {G['gt240_baseline_sum']} | {G['delta_gt240_to_gt243']:+d} | r741 first8 澄清（7 行改动） |")
    a(f"| GT245（上一版，作废） | {G['gt245_previous_sum']} | {G['delta_gt245_to_gt243']:+d} | r743：#25 2→7 +5；#36 人工漏6=GT7 |")
    a(f"| **GT243（当前）** | **{G['gt243_current_sum']}** | 0 | #36 Kimi .96 7→5；#25=7；其余不变 |")
    a("")
    a("### 1.1 GT245 → GT243 唯一改动行")
    a("")
    a("| contact | 图像 | GT245 | GT243 | Δ | 桶 旧→新 | 依据 | 状态 / 置信 | missing | CSV |")
    a("|---|---|---:|---:|---:|---|---|---|---:|---:|")
    for r in G["changed_rows_gt245_to_gt243"]:
        a(f"| {r['contact_index']} | `{r['image']}` | {r['old_gt_gt245']} | {r['new_gt_gt243']} | {r['delta']:+d} | {r['old_bucket']}→{r['new_bucket']} | Kimi .96 见 5 只大塑料壶；GT 7→5、missing 6→4 | {r['confirmation_status']} / {r['ai_review_confidence']} | {r['missing_reported']} | {r['csv_value_now']} |")
    a("")
    a("- 其余 36 张数值图 GT243 = GT245；#25=7（1-7 全确认、missing0）。CSV 当前 #36=5、#25=7；37 数值行合计 **243** = 26 正图 + 11 零 GT 图；桶合计 0=0 / 1-3=19 / 4-10=65 / >10=159。")
    a("- 与 GT245 对比：4–10 桶 GT 67→65，桶内图数仍 11；其余桶 GT/图数不变。**没有图改变桶归属**。")
    a("- 历史（不代表当前）：GT240→GT245 仅 #25 2→7（+5，1-3→4-10）；GT241→GT240 为 #14,#18,#19,#28,#41,#42,#45 七行（first8）。详见 JSON `gt_reconciliation` / `gt_rows`。")
    a("")
    a("## 2. 口径定义")
    a("")
    a("- **场景计数指标**：逐图 `tp=min(gt,pred)`、`fp=max(0,pred-gt)`、`fn=max(0,gt-pred)`；micro 汇总 37 图。`P=Σtp/Σpred`，`R=Σtp/Σgt(=243)`，`F1=2TP/(2TP+FP+FN)`。")
    a("- **anyhit**：gt>0 且 pred>0 的正图数（共 26 正图）；**零 GT FP**：gt=0 且 pred>0 的图数（共 11 零 GT 图）/ 这些图上的预测框总数。")
    a("- **桶**：按当前 GT 数 `0 | 1-3 | 4-10 | >10`；桶 recall = 桶内 Σtp / Σgt。")
    a("- **Δ 约定**：`new − old`（GT243 − 基线）；`*_pp` = 原始未四舍五入比率的百分点差；F1 点差（0.01 = 1pp）。")
    a("- **TP=min 是计数级上限**，不对应框匹配；**无 bbox GT、无 IoU/mAP、非验收、非盲测**；所有数字仅 post-hoc dev 场景计数粗评。")
    a("- `tiled.full` 与 `COCO-s@640` 逐图预测相同（重复项，仅校验用，不另计独立方法）；`fused V2+tiles3x3` 是 **extra 候选池**，不计入 required-key 核心排名。")
    a("")
    a("## 3. 全量方法表（GT243 与 Δ vs GT245 / GT240 / GT241）")
    a("")
    a("| 方法 id | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 4-10 R | ΔF1 vs GT245(pp) | ΔF1 vs GT240(pp) | ΔF1 vs GT241(pp) | ΔTP/FP/FN vs GT245 | 备注 |")
    a("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|")
    for m in methods:
        x = m["metrics"]["gt243_current"]
        d245 = m["delta"]["gt245_to_gt243"]
        d240 = m["delta"]["gt240_to_gt243"]
        d241 = m["delta"]["gt241_to_gt243"]
        note = ""
        if m["extra_fused_pool"]:
            note = "extra 候选池，非核心"
        elif m["duplicate_of"]:
            note = f"重复项（={m['duplicate_of']}）"
        elif m["required_key"]:
            note = "required key"
        else:
            note = "aux"
        a(f"| `{m['id']}` | {x['tp']}/{x['fp']}/{x['fn']} | {x['precision']:.4f} | {fpct(x['recall'])} | {x['f1']:.4f} | {x['anyhit']}/26 | {x['zfp_img']}/{x['zfp_box']} | {f4(x['bucket_recall']['4-10'])} | {signed(d245['f1_pp'])} | {signed(d240['f1_pp'])} | {signed(d241['f1_pp'])} | {signed(d245['tp'],0)}/{signed(d245['fp'],0)}/{signed(d245['fn'],0)} | {note} |")
    a("")
    a("- 所有 17 条方法记录（含重复/extra）在 GT245→GT243 都是 **TP Δ0 / FP Δ0 / FN −2**，F1 全部上升、无下降/持平。")
    a("- 与 GT240/GT241 的 F1 差是跨两轮 GT 改动的净差（含 #25 +5 与 #36 两次变化），仅作历史追溯，不与 GT245 混用。")
    a("")
    a("## 4. #36 的逐方法效应与桶 / 门槛")
    a("")
    a("| 方法 id | #36 pred | 旧GT7 时 TP/FP/FN | 新GT5 时 TP/FP/FN | ΔTP/FP/FN |")
    a("|---|---:|---|---|---|")
    for m in methods:
        e = m["changed_image_effects"][0]
        if m["id"] in ("coco_s.imgsz.640", "v2.bbox_proposals", "tiled.union.full+tiles3x3", "tiled.union.full+tiles2x2", "tiled.union.tiles2x2+tiles3x3", "ms.640+960+1280", "lanes.yolo11n_coco_proxy_container", "lanes.lab_items_yolo_container", FUSED_ID):
            a(f"| `{m['id']}` | {e['pred']} | {e['old_tp_fp_fn'][0]}/{e['old_tp_fp_fn'][1]}/{e['old_tp_fp_fn'][2]} | {e['new_tp_fp_fn'][0]}/{e['new_tp_fp_fn'][1]}/{e['new_tp_fp_fn'][2]} | {signed(e['delta_tp_fp_fn'][0],0)}/{signed(e['delta_tp_fp_fn'][1],0)}/{signed(e['delta_tp_fp_fn'][2],0)} |")
    a("")
    a("- 全部方法在 #36 的 pred ∈ {0,1}：V2=1、fused=1，其余=0。GT 7→5 不改变 TP/FP（pred 均 ≤5），只让每个方法的 FN 减少 2；这是 GT 分母效应，不是检测改善。")
    a("- 因 #36 仍为正图且仍在 4–10 桶：anyhit、零 GT FP、1–3 桶、>10 桶都不变；仅 4–10 桶 GT 67→65，桶 recall 略升。")
    a("- **容器-only 门槛**（R≥60% 且 4–10 桶 R≥50% 且 零GT FP 框≤1，heat/validity 未评估）：")
    a(f"  - GT245 通过：`{'`, `'.join(report['container_gates']['passing_gt245_previous'])}`")
    a(f"  - GT243 通过：`{'`, `'.join(report['container_gates']['passing_gt243_current'])}`")
    a(f"  - 通过集合是否不变：**{report['container_gates']['membership_unchanged_gt245_to_gt243']}**（核心 required-key：`{'`, `'.join(report['container_gates']['core_only_passing_gt243_current'])}`；fused extra 也通过，但非核心/非验收）。")
    a("")
    a("## 5. 额外 fused 候选池（仅参考，非核心/非验收）")
    a("")
    fx = report["fused_pool_extra"]
    a(f"- `{FUSED_ID}`：GT243 **TP/FP/FN 194/27/49**，P 0.8778，R 79.84%，F1 **0.8362**；anyhit 23/26，零GT 0/0；桶 4–10 recall 见 JSON。GT245 时 194/27/51（F1 0.8326），ΔFN −2、ΔF1 +0.36pp。")
    a("- 该池来自 r744 `V2 + tiles3x3` 保存框，GT245 自有 summary 精确匹配（TP194/FP27/FN51/pred221）；**post-hoc 候选池，非默认/非验收/非盲测**，不计入 required-key 核心排名。")
    a("")
    a("## 6. 历史说明（不得当当前值）")
    a("")
    a("- **GT241**：bbox 确认前旧值 241，作废。**GT240**：r741 first8 澄清后 240，作废。**GT245**：r743（#25 2→7 +5；#36 人工漏6=7）245，现被 GT243 取代（#36 Kimi .96 7→5）。")
    a("- 旧报告（`a3_reconciled_eval_gt245_r743.*`, `a3_reconciled_eval_r741.*`, `a3_labeled_scene_eval_45.*` 及各探针旧聚合）中的 GT245/GT241/GT240 数字对当前口径仅历史/诊断；不得与 GT243 混用。")
    a("")
    a("## 7. 复现校验 / 局限")
    a("")
    for c in report["consistency_checks"]:
        a(f"- {c}")
    a("")
    for lim in report["limitations"]:
        a(f"- {lim}")
    a("")
    a("## 8. 输入与复现")
    a("")
    a("| 文件 | sha256（前 16） | 用途 |")
    a("|---|---|---|")
    for x in report["inputs"]:
        a(f"| `{x['file']}` | `{x['sha256'][:16]}` | {x['use']} |")
    a("")
    a(f"- 复现：`{report['reproduce']['command']}`（本机 Python 标准库；零 API；秒级）；上游适配 `scripts/a3_reconciled_eval_gt245_r743.py`。")
    a(f"- 输出：`reports/fusion/a3_reconciled_eval_gt243_r748.json`、`reports/fusion/a3_reconciled_eval_gt243_r748.md`；保护标志：{json.dumps(report['protection'], ensure_ascii=False)}")
    a("")
    return "\n".join(L)


def main() -> None:
    report = build_gt()
    md = render_markdown(report)
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(md, encoding="utf-8")
    print(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)")
    print(f"wrote {OUT_MD} ({OUT_MD.stat().st_size} bytes)")
    print("GT243 sum:", report["gt_reconciliation"]["gt243_current_sum"], "| GT245:", report["gt_reconciliation"]["gt245_previous_sum"])
    print("crosscheck all old methods matched:", report["methods_crosscheck"]["all_available_old_methods_matched"])
    for m in report["methods"]:
        x = m["metrics"]["gt243_current"]
        d = m["delta"]["gt245_to_gt243"]
        print(f"{m['id']:40s} TP/FP/FN {x['tp']}/{x['fp']}/{x['fn']} P{x['precision']} R{x['recall']} F1{x['f1']} any{x['anyhit']} z{x['zfp_img']}/{x['zfp_box']} | dTP/FP/FN {d['tp']:+d}/{d['fp']:+d}/{d['fn']:+d} dF1 {d['f1_pp']:+.2f}pp | pass={m['container_checks']['all_container_checks_passed_gt243']}")
    print("gates GT243:", report["container_gates"]["passing_gt243_current"])
    print("gates unchanged:", report["container_gates"]["membership_unchanged_gt245_to_gt243"])


if __name__ == "__main__":
    main()

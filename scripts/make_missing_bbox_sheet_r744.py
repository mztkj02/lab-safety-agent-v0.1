#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Missing-container localizer sheet (task-89, redo r745; zero API).

For the four images whose human confirmations still report missing containers:
    TL #41 missing 1, TR #37 missing 4, BL #36 missing 6, BR #22 missing 4
collect *unmatched* boxes from the existing high-recall pools:
    reports/fusion/a3_bbox_proposals_v2.json           V2 proposals (post-NMS)
    reports/fusion/a3_coco_s_tiled_probe.json          per_image_boxes of
                                                        full / tiles2x2 / tiles3x3
    reports/fusion/a3_bbox_proposals_fused_r744.json   V2 + tiles3x3 fused pool

Rules (fixed by the Lead brief):
  * treat all classes as container candidates (only excluded by geometry);
  * exclude a candidate if IoU >= 0.5 to ANY confirmed or rejected V2 box;
  * merge the remaining boxes with confidence-desc greedy NMS at IoU 0.5
    (suppress when IoU >= 0.5 to an already kept, higher-confidence box);
  * confidence desc, keep at most 12 per image (overflow is reported).

Reads (read-only):
  reports/fusion/a3_bbox_human_confirmations.json
  reports/fusion/a3_bbox_proposals_v2.json
  reports/fusion/a3_coco_s_tiled_probe.json
  reports/fusion/a3_bbox_proposals_fused_r744.json
  data/real_ehs_curated/*.jpeg

Writes (only these three outputs; script itself is the fourth allowed file):
  reports/fusion/a3_missing_bbox_sheet_01.png     1640x1360 2x2 sheet
  reports/fusion/a3_missing_bbox_sheet_01.md      per-box table + user instructions
  reports/fusion/missing_box_localizer_r744.json  machine-readable mapping

The green numbered boxes are CANDIDATES ONLY, not ground truth.  No GT file,
confirmation file, default, blind set or existing sheet is modified.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
IMG_DIR = ROOT / "data" / "real_ehs_curated"

CONFIRM_JSON = FUSION / "a3_bbox_human_confirmations.json"
V2_JSON = FUSION / "a3_bbox_proposals_v2.json"
TILED_JSON = FUSION / "a3_coco_s_tiled_probe.json"
FUSED_JSON = FUSION / "a3_bbox_proposals_fused_r744.json"
OUT_PNG = FUSION / "a3_missing_bbox_sheet_01.png"
OUT_MD = FUSION / "a3_missing_bbox_sheet_01.md"
OUT_JSON = FUSION / "missing_box_localizer_r744.json"
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

# 2x2 reading order: top-left, top-right, bottom-left, bottom-right.
CHOSEN = [("#41", "TL"), ("#37", "TR"), ("#36", "BL"), ("#22", "BR")]
EXCLUDE_IOU = 0.5
NMS_IOU = 0.5
MAX_CANDIDATES = 12
CONTAINED_FLAG = 0.80  # candidate-area fraction inside a confirmed box

POOL_PRIORITY = {"V2": 0, "full": 1, "tiles2x2": 2, "tiles3x3": 3, "fused": 4}
TILED_CONFIGS = ("full", "tiles2x2", "tiles3x3")

# Style mirrors sheets 03/04/05/06.
CANVAS_W, CANVAS_H = 1640, 1360
CELL_W, CELL_H = 820, 680
BG = (17, 17, 17)
NAVY = (17, 34, 51)
GRAY = (136, 136, 136)
WHITE = (255, 255, 255)
GREEN = (0, 255, 157)
YELLOW = (255, 206, 84)      # confirmed outlines (no numbers)
REJ_GRAY = (170, 170, 170)   # rejected outlines (no numbers)
AMBER = (255, 214, 102)      # warning / instruction text
MAX_IMG_W, MAX_IMG_H = 804, 610
HEADER_H = 52
BODY_TOP = 54
BODY_H = 626
LABEL_W, LABEL_H = 26, 33


# --------------------------------------------------------------------------- #
# geometry
# --------------------------------------------------------------------------- #
def rect_area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def inter_area(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    return max(0.0, x2 - x1) * max(0.0, y2 - y1)


def iou(a, b):
    inter = inter_area(a, b)
    union = rect_area(a) + rect_area(b) - inter
    return inter / union if union > 0 else 0.0


def containment(cand, box):
    """Fraction of the candidate's area that lies inside `box`."""
    ca = rect_area(cand)
    return inter_area(cand, box) / ca if ca > 0 else 0.0


def rects_overlap(a, b):
    """Inclusive overlap test for [x1, y1, x2, y2] integer rectangles."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def place_label(box_rect, placed, cell_x, cell_y):
    """Collision-aware 26x33 label anchor (same logic as sheets 05/06)."""
    x1, y1, x2, y2 = box_rect
    default_lx = min(x1, x2 - LABEL_W + 1)
    default_ly = min(y1, y2 - LABEL_H + 1)
    raw = [
        (default_lx, default_ly),                 # default: top-left inside
        (x2 - LABEL_W + 1, y1),                   # top-right
        (x1, y2 - LABEL_H + 1),                   # bottom-left
        (x2 - LABEL_W + 1, y2 - LABEL_H + 1),     # bottom-right
        (x1 - LABEL_W - 1, y1),                   # just left
        (x2 + 1, y1),                             # just right
        (x1 - LABEL_W - 1, y2 - LABEL_H + 1),     # left-lower
        (x2 + 1, y2 - LABEL_H + 1),               # right-lower
        (default_lx, y1 - LABEL_H - 1),           # just above
        (default_lx, y2 + 1),                     # just below
        (x2 - LABEL_W + 1, y1 - LABEL_H - 1),
        (x2 - LABEL_W + 1, y2 + 1),
    ]
    lo_x, hi_x = cell_x + 2, cell_x + 817 - LABEL_W
    lo_y, hi_y = cell_y + HEADER_H + 2, cell_y + 678 - LABEL_H
    seen = set()
    fallback = None
    for lx, ly in raw:
        if (lx, ly) in seen:
            continue
        seen.add((lx, ly))
        rect = [lx, ly, lx + LABEL_W - 1, ly + LABEL_H - 1]
        if fallback is None and (lx, ly) == (default_lx, default_ly):
            fallback = rect
        if lx < lo_x or lx > hi_x or ly < lo_y or ly > hi_y:
            continue
        if any(rects_overlap(rect, p) for p in placed):
            continue
        return lx, ly, rect
    if fallback is None:
        fallback = [default_lx, default_ly, default_lx + LABEL_W - 1, default_ly + LABEL_H - 1]
    return default_lx, default_ly, fallback


# --------------------------------------------------------------------------- #
# candidate computation
# --------------------------------------------------------------------------- #
def pool_name_rank(pool):
    return POOL_PRIORITY[pool]


def build_image_entry(ci, slot, rec, pi, cfg, fused_row, conf_doc, tiled_doc, fused_doc):
    image_name = rec["image"]
    assert pi["image"] == image_name, (ci, pi["image"], image_name)
    assert fused_row["image"] == image_name, (ci, fused_row["image"], image_name)

    confirmed_ids = [int(v) for v in rec["confirmed_ids"]]
    rejected_ids = [int(v) for v in rec["rejected_ids"]]
    missing = rec["missing_reported"]
    assert isinstance(missing, int), (ci, missing)
    props = {int(p["box_id"]): p for p in pi["proposals"]}
    assert [int(p["box_id"]) for p in pi["proposals"]] == list(range(1, len(pi["proposals"]) + 1))
    assert set(confirmed_ids).isdisjoint(rejected_ids)
    assert set(confirmed_ids) | set(rejected_ids) <= set(props), ci
    assert set(confirmed_ids) == set(int(v) for v in rec.get("confirmed_ids", [])), ci
    gt = int(rec.get("gt_container_updated", rec.get("implied_container_count")))
    assert len(confirmed_ids) + len(rejected_ids) + missing == gt or len(confirmed_ids) + missing == gt, (
        ci, len(confirmed_ids), len(rejected_ids), missing, gt)

    def v2_entry(box_id, kind):
        p = props[box_id]
        return {
            "v2_box_id": box_id,
            "kind": kind,
            "cls": p["cls"],
            "conf": float(p["conf"]),
            "xyxy": [float(v) for v in p["xyxy"]],
            "v2_sources": list(p["sources"]),
        }

    confirmed = [v2_entry(i, "confirmed") for i in confirmed_ids]
    rejected = [v2_entry(i, "rejected") for i in rejected_ids]
    excluded_boxes = [(e["kind"], e["v2_box_id"], e["xyxy"]) for e in confirmed + rejected]

    # ---- high-recall pool (all classes; no class filter) -------------------
    pool = []
    for p in pi["proposals"]:
        pool.append({
            "ref": "V2#%d" % int(p["box_id"]),
            "pool": "V2",
            "cls": p["cls"],
            "conf": float(p["conf"]),
            "xyxy": [float(v) for v in p["xyxy"]],
            "raw_sources": list(p["sources"]),
            "_index": int(p["box_id"]),
        })
    for cfg_name in TILED_CONFIGS:
        boxes = cfg[cfg_name]["per_image_boxes"].get(image_name, [])
        for i, p in enumerate(boxes, 1):
            pool.append({
                "ref": "%s#%d" % (cfg_name, i),
                "pool": cfg_name,
                "cls": p["cls"],
                "conf": float(p["conf"]),
                "xyxy": [float(v) for v in p["xyxy"]],
                "raw_sources": ["coco_s(tiled:%s)" % cfg_name],
                "_index": i,
            })
    for p in fused_row["boxes"]:
        pool.append({
            "ref": "fused#%d" % int(p["box_id"]),
            "pool": "fused",
            "cls": p["cls"],
            "conf": float(p["conf"]),
            "xyxy": [float(v) for v in p["xyxy"]],
            "raw_sources": ["fused:" + s for s in p["sources"]],
            "fused_source_box_id": p.get("source_box_id"),
            "_index": int(p["box_id"]),
        })

    pool_counts = {k: 0 for k in ("V2", "full", "tiles2x2", "tiles3x3", "fused")}
    for b in pool:
        pool_counts[b["pool"]] += 1

    # ---- exclusion: IoU >= 0.5 to any confirmed or rejected V2 box --------
    remaining = []
    excluded = []
    for b in pool:
        best_iou, best_tag = 0.0, None
        for kind, oid, ob in excluded_boxes:
            v = iou(b["xyxy"], ob)
            if v > best_iou:
                best_iou, best_tag = v, (kind, oid)
        if best_iou >= EXCLUDE_IOU:
            excluded.append({
                "ref": b["ref"],
                "pool": b["pool"],
                "cls": b["cls"],
                "conf": round(b["conf"], 6),
                "xyxy": [round(v, 2) for v in b["xyxy"]],
                "max_iou_to_excluded": round(best_iou, 6),
                "matched": "%s V2#%d" % (best_tag[0], best_tag[1]),
            })
        else:
            b["max_iou_to_excluded"] = best_iou
            b["nearest_excluded"] = "%s V2#%d" % (best_tag[0], best_tag[1]) if best_tag else None
            remaining.append(b)
    assert len(excluded) + len(remaining) == len(pool)
    assert all(x["max_iou_to_excluded"] < EXCLUDE_IOU for x in remaining)

    # ---- confidence-desc greedy NMS IoU 0.5 --------------------------------
    remaining.sort(key=lambda b: (-b["conf"], pool_name_rank(b["pool"]), b["_index"], b["ref"]))
    clusters = []
    for b in remaining:
        best = None
        for c in clusters:
            v = iou(b["xyxy"], c["rep"]["xyxy"])
            if v >= NMS_IOU and (best is None or v > best[0]):
                best = (v, c)
        member = {
            "ref": b["ref"],
            "pool": b["pool"],
            "cls": b["cls"],
            "conf": round(b["conf"], 6),
            "xyxy": [round(v, 2) for v in b["xyxy"]],
            "raw_sources": list(b["raw_sources"]),
        }
        if best is not None:
            member["nms_iou_to_kept"] = round(best[0], 6)
            best[1]["members"].append(member)
        else:
            clusters.append({"rep": b, "members": [member]})

    n_after_nms = len(clusters)
    displayed_clusters = clusters[:MAX_CANDIDATES]
    dropped_clusters = clusters[MAX_CANDIDATES:]
    assert all(iou(clusters[a]["rep"]["xyxy"], clusters[b]["rep"]["xyxy"]) < NMS_IOU
               for a in range(len(clusters)) for b in range(a + 1, len(clusters)))
    confs = [c["rep"]["conf"] for c in clusters]
    assert all(confs[i] >= confs[i + 1] for i in range(len(confs) - 1))

    # ---- candidate meta ------------------------------------------------------
    candidates = []
    for idx, c in enumerate(displayed_clusters, 1):
        rep = c["rep"]
        xy = rep["xyxy"]
        conf_entries = []
        for e in confirmed:
            v = iou(xy, e["xyxy"])
            cont = containment(xy, e["xyxy"])
            conf_entries.append((v, cont, e["v2_box_id"]))
        best_iou = max(conf_entries, key=lambda t: (t[0], t[1])) if conf_entries else None
        max_cont = max(conf_entries, key=lambda t: (t[1], t[0])) if conf_entries else None
        cand_area = rect_area(xy)
        w, h = xy[2] - xy[0], xy[3] - xy[1]
        overlap = None
        likely_dup = False
        if best_iou is not None and (best_iou[0] > 0 or max_cont[1] > 0):
            overlap = {
                "best_iou": {
                    "v2_box_id": best_iou[2],
                    "iou": round(best_iou[0], 6),
                    "containment_of_candidate": round(best_iou[1], 6),
                },
                "max_containment": {
                    "v2_box_id": max_cont[2],
                    "iou": round(max_cont[0], 6),
                    "containment_of_candidate": round(max_cont[1], 6),
                },
            }
            likely_dup = max_cont[1] >= CONTAINED_FLAG
        sources = [m["ref"] for m in c["members"]]
        pool_sources = []
        for m in c["members"]:
            if m["pool"] not in pool_sources:
                pool_sources.append(m["pool"])
        candidates.append({
            "candidate_id": idx,
            "cls": rep["cls"],
            "conf": round(rep["conf"], 6),
            "xyxy": [round(v, 1) for v in xy],
            "raw_xyxy": [float(v) for v in xy],
            "sources": sources,
            "pool_sources": pool_sources,
            "representative_ref": rep["ref"],
            "members": c["members"],
            "max_iou_to_excluded": round(rep["max_iou_to_excluded"], 6),
            "overlap_with_confirmed": overlap,
            "likely_duplicate_of_confirmed": bool(likely_dup),
            "independent_of_confirmed": not bool(likely_dup),
            "area_px2": round(cand_area, 2),
            "width_px": round(w, 1),
            "height_px": round(h, 1),
            "all_classes_treated_as_container_candidates": True,
        })

    entry = {
        "slot": slot,
        "contact_index": ci,
        "image": image_name,
        "image_path": "data/real_ehs_curated/" + image_name,
        "gt_container": gt,
        "gt_container_previous": rec.get("gt_container_previous"),
        "confirmed_ids": confirmed_ids,
        "rejected_ids": rejected_ids,
        "missing_reported": missing,
        "confirmed_count": len(confirmed),
        "rejected_count": len(rejected),
        "candidate_count": len(candidates),
        "n_after_nms_total_before_cap": n_after_nms,
        "cap": MAX_CANDIDATES,
        "cap_applied": n_after_nms > MAX_CANDIDATES,
        "dropped_after_cap": [
            {"cls": c["rep"]["cls"], "conf": round(c["rep"]["conf"], 6),
             "xyxy": [round(v, 1) for v in c["rep"]["xyxy"]], "ref": c["rep"]["ref"]}
            for c in dropped_clusters
        ],
        "pool_counts": pool_counts,
        "pool_total": len(pool),
        "excluded_by_iou_count": len(excluded),
        "surviving_before_nms": len(remaining),
        "nms_folded_members": sum(len(c["members"]) - 1 for c in clusters),
        "excluded_by_iou": excluded,
        "confirmed": confirmed,
        "rejected": rejected,
        "candidates": candidates,
        "independent_candidate_count": sum(1 for c in candidates if c["independent_of_confirmed"]),
        "likely_duplicate_candidate_count": sum(1 for c in candidates if c["likely_duplicate_of_confirmed"]),
    }
    return entry


def build_all():
    with open(CONFIRM_JSON, encoding="utf-8") as f:
        conf_doc = json.load(f)
    with open(V2_JSON, encoding="utf-8") as f:
        v2_doc = json.load(f)
    with open(TILED_JSON, encoding="utf-8") as f:
        tiled_doc = json.load(f)
    with open(FUSED_JSON, encoding="utf-8") as f:
        fused_doc = json.load(f)
    records = conf_doc["records"]
    v2_by = {x["contact_index"]: x for x in v2_doc["per_image"]}
    fused_by = {x["contact_index"]: x for x in fused_doc["per_image"]}
    cfg = tiled_doc["summary"]["configs"]
    assert all(k in cfg for k in TILED_CONFIGS)
    assert "unions" in cfg
    per_image = []
    for ci, slot in CHOSEN:
        assert ci in records and ci in v2_by and ci in fused_by, ci
        per_image.append(build_image_entry(
            ci, slot, records[ci], v2_by[ci], cfg, fused_by[ci],
            conf_doc, tiled_doc, fused_doc,
        ))
    totals = {
        "images": len(per_image),
        "gt_container": sum(x["gt_container"] for x in per_image),
        "confirmed_count": sum(x["confirmed_count"] for x in per_image),
        "rejected_count": sum(x["rejected_count"] for x in per_image),
        "missing_reported": sum(x["missing_reported"] for x in per_image),
        "candidate_count": sum(x["candidate_count"] for x in per_image),
        "independent_candidate_count": sum(x["independent_candidate_count"] for x in per_image),
        "likely_duplicate_candidate_count": sum(x["likely_duplicate_candidate_count"] for x in per_image),
        "pool_total": sum(x["pool_total"] for x in per_image),
        "excluded_by_iou_count": sum(x["excluded_by_iou_count"] for x in per_image),
        "surviving_before_nms": sum(x["surviving_before_nms"] for x in per_image),
        "nms_folded_members": sum(x["nms_folded_members"] for x in per_image),
        "max_candidate_count_per_image": MAX_CANDIDATES,
        "cap_applied_any": any(x["cap_applied"] for x in per_image),
    }
    assert totals["confirmed_count"] + totals["missing_reported"] == totals["gt_container"]
    assert totals["candidate_count"] == totals["independent_candidate_count"] + totals["likely_duplicate_candidate_count"]
    return {
        "schema": "a3-missing-box-localizer-r744.v1",
        "task": "task-89",
        "title": "a3_missing_bbox_sheet_01 — 15 missing containers localization candidates (4 images)",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M +08:00"),
        "scope": "Post-hoc missing-container localization candidates ONLY. Green numbered boxes are model candidates from the existing high-recall pools, NOT ground truth, NOT human-confirmed, NOT a claim that they are the missing containers. User decides. No GT/default/blind change; zero API; no model inference.",
        "not_ground_truth": True,
        "inputs": {
            "a3_bbox_human_confirmations.json": "confirmed/rejected ids + missing_reported (exclusion only)",
            "a3_bbox_proposals_v2.json": "V2 proposals (post-NMS) as pool V2",
            "a3_coco_s_tiled_probe.json": "summary.configs.{full,tiles2x2,tiles3x3}.per_image_boxes",
            "a3_bbox_proposals_fused_r744.json": "per_image[].boxes (V2 + tiles3x3 fused pool)",
            "data/real_ehs_curated/*.jpeg": "original images for display only",
        },
        "algorithm": {
            "step_1_pool": "V2 proposals + tiled full + tiles2x2 + tiles3x3 + fused; all classes kept as container candidates",
            "step_2_exclusion": "drop candidate if IoU >= 0.5 to ANY confirmed or rejected V2 box",
            "step_3_merge": "confidence-desc greedy class-agnostic NMS at IoU 0.5; tie order V2 > full > tiles2x2 > tiles3x3 > fused",
            "step_4_rank_cap": "confidence desc; keep at most 12 per image; overflow reported, none here",
            "exclude_iou": EXCLUDE_IOU,
            "nms_iou": NMS_IOU,
            "max_candidates_per_image": MAX_CANDIDATES,
            "duplicate_warning_rule": "candidate-area containment inside one confirmed V2 box >= %.2f => likely_duplicate_of_confirmed=true (informational only; NOT used to drop boxes)" % CONTAINED_FLAG,
            "unions_note": "a3_coco_s_tiled_probe.json summary.configs.unions stores metrics only (no per_image_boxes); every component box is already enumerated via full/tiles2x2/tiles3x3, so the union contributes no additional geometry.",
            "v2_raw_boxes_note": "V2 raw_boxes (pre-NMS source detections) were inspected: every one is a source duplicate of the same V2 geometry near confirmed/rejected boxes and yields no additional candidate; the V2 pool used here is the proposals list.",
            "other_probes_note": "Out-of-pool existing probes were spot-checked for the zero-candidate images: a3_coco_large_proxy_probe, a3_coco_s_imgsz_probe, a3_openvocab_world_large_probe, a3_openvocab_heat_prompts_probe, a3_lightweight_ensemble_probe and a3_chemeq25_full43_probe give 0 container boxes for #36; for #37 only a3_chemeq25 has 2 test_tube_holder boxes (group=other, not containers) and a3_conf_sweep/a3_extra_weights have class+conf only without xyxy. Not admitted to this sheet's pool; documented for transparency.",
        },
        "totals": totals,
        "coverage_conclusion": {
            "honest_summary": "现有高召回池仍定位不到 missing15 的绝大多数：15 个缺报中只有 2 个独立新候选（#41绿1、#37绿1，均低分且未经确认），#37 其余3个无框，#36 6个无框（0候选），#22 的9个绿框全部是已确认瓶的局部/重复框、无独立新框；至少 13/15 个缺报没有独立候选，即使2个候选都对也最多覆盖2/15。漏报对象基本不在现有 proposal 池，需用户描述方位/物名或重新画框/下一轮采集。",
            "missing_total": totals["missing_reported"],
            "independent_unconfirmed_candidates": totals["independent_candidate_count"],
            "missing_with_independent_candidate": 2,
            "missing_without_independent_candidate_lower_bound": totals["missing_reported"] - 2,
            "candidates_are_not_gt": True,
        },
        "per_image": per_image,
        "outputs": {
            "png": "reports/fusion/a3_missing_bbox_sheet_01.png",
            "md": "reports/fusion/a3_missing_bbox_sheet_01.md",
            "json": "reports/fusion/missing_box_localizer_r744.json",
            "script": "scripts/make_missing_bbox_sheet_r744.py",
        },
    }


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #
def screen_rect(xy, ix, iy, s, nw, nh):
    x1 = ix + int(xy[0] * s)
    y1 = iy + int(xy[1] * s)
    x2 = ix + int(xy[2] * s)
    y2 = iy + int(xy[3] * s)
    x1 = max(ix, min(ix + nw - 1, x1))
    x2 = max(ix, min(ix + nw - 1, x2))
    y1 = max(iy, min(iy + nh - 1, y1))
    y2 = max(iy, min(iy + nh - 1, y2))
    assert x2 > x1 and y2 > y1, (xy, (x1, y1, x2, y2))
    return x1, y1, x2, y2


def draw_right_aligned(draw, cell_x, y, font, segments, min_x):
    """Draw coloured text segments right-aligned inside the cell header."""
    gap = draw.textlength("  ", font=font)
    widths = [draw.textlength(t, font=font) for t, _ in segments]
    total = sum(widths) + gap * (len(segments) - 1)
    x = cell_x + 817 - total
    assert x >= min_x, "header legend does not fit: starts %.1f < %.1f" % (x, min_x)
    for (text, colour), w in zip(segments, widths):
        draw.text((x, y), text, font=font, fill=colour)
        x += w + gap
    return total


def render_sheet(doc):
    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), BG)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, CANVAS_W - 1, CANVAS_H - 1], outline=GRAY, width=2)
    draw.rectangle([818, 0, 821, CANVAS_H - 1], fill=GRAY)
    draw.rectangle([0, 678, CANVAS_W - 1, 680], fill=GRAY)

    title_font = ImageFont.truetype(FONT_PATH, 22)
    label_font = ImageFont.truetype(FONT_PATH, 22)
    legend_font = ImageFont.truetype(FONT_PATH, 16)
    caption_font = ImageFont.truetype(FONT_PATH, 18)

    legend_segments = [
        ("绿框=候选(非GT)", GREEN),
        ("黄细=已确认", YELLOW),
        ("灰细=已拒绝", REJ_GRAY),
    ]
    render_meta = []
    for idx, entry in enumerate(doc["per_image"]):
        ci = entry["contact_index"]
        slot = entry["slot"]
        assert slot == ["TL", "TR", "BL", "BR"][idx]
        col, row = idx % 2, idx // 2
        cell_x, cell_y = col * CELL_W, row * CELL_H
        draw.rectangle([cell_x + 1, cell_y + 1, cell_x + 818, cell_y + HEADER_H], fill=NAVY)

        title = "%s 已确认%d/缺%d 候选%d" % (
            ci, entry["confirmed_count"], entry["missing_reported"], entry["candidate_count"])
        tw = draw.textlength(title, font=title_font)
        assert cell_x + 10 + tw <= cell_x + 817, (ci, "title overflow", tw)
        draw.text((cell_x + 10, cell_y + 12), title, font=title_font, fill=WHITE)

        min_x = cell_x + 10 + tw + 14
        if entry["candidate_count"] == 0:
            segs = [("无新候选 → 请描述%d个漏报容器的方位/物名" % entry["missing_reported"], AMBER)]
        else:
            segs = legend_segments
        legend_w = draw_right_aligned(draw, cell_x, cell_y + 18, legend_font, segs, min_x)

        img_path = ROOT / entry["image_path"]
        assert img_path.exists(), img_path
        src = Image.open(img_path).convert("RGB")
        sw, sh = src.size
        s = min(MAX_IMG_W / sw, MAX_IMG_H / sh)
        nw, nh = int(sw * s), int(sh * s)
        assert 1 <= nw <= MAX_IMG_W and 1 <= nh <= MAX_IMG_H
        resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
        ix = cell_x + (CELL_W - nw) // 2
        iy = cell_y + BODY_TOP + (BODY_H - nh) // 2
        assert ix >= cell_x + 1 and ix + nw <= cell_x + 819
        assert iy >= cell_y + BODY_TOP and iy + nh <= cell_y + 679
        canvas.paste(resized, (ix, iy))

        # lightly outline confirmed (yellow) / rejected (gray) boxes, no numbers
        for e in entry["confirmed"]:
            x1, y1, x2, y2 = screen_rect(e["xyxy"], ix, iy, s, nw, nh)
            draw.rectangle([x1, y1, x2, y2], outline=YELLOW, width=2)
        for e in entry["rejected"]:
            x1, y1, x2, y2 = screen_rect(e["xyxy"], ix, iy, s, nw, nh)
            draw.rectangle([x1, y1, x2, y2], outline=REJ_GRAY, width=2)

        # green candidate boxes + labels (labels on top)
        geom = []
        for c in entry["candidates"]:
            x1, y1, x2, y2 = screen_rect(c["xyxy"], ix, iy, s, nw, nh)
            draw.rectangle([x1, y1, x2, y2], outline=GREEN, width=5)
            geom.append((c["candidate_id"], x1, y1, x2, y2))

        placed_labels = []
        label_meta = []
        for cid, x1, y1, x2, y2 in geom:
            lx, ly, label_rect = place_label((x1, y1, x2, y2), placed_labels, cell_x, cell_y)
            draw.rectangle([lx, ly, lx + 25, ly + 32], fill=GREEN, outline=BG, width=1)
            draw.text((lx + 6, ly), str(cid), font=label_font, fill=BG)
            placed_labels.append(label_rect)
            default = (min(x1, x2 - LABEL_W + 1), min(y1, y2 - LABEL_H + 1))
            label_meta.append({
                "candidate_id": cid,
                "anchor": [lx, ly],
                "moved_from_default": (lx, ly) != default,
            })
        for a in range(len(placed_labels)):
            for b in range(a + 1, len(placed_labels)):
                assert not rects_overlap(placed_labels[a], placed_labels[b]), (
                    ci, "label collision", a + 1, b + 1)

        # optional caption in the bottom margin, only when there is room
        caption = None
        bottom_free = (cell_y + 678) - (iy + nh - 1)
        if entry["likely_duplicate_candidate_count"] == entry["candidate_count"] and entry["candidate_count"] > 0:
            caption = ("注：%d个绿框均与已确认瓶高度重叠（疑似重复局部框）；若都不对，请描述“缺%d”容器的方位/物名"
                       % (entry["candidate_count"], entry["missing_reported"]))
        if caption is not None:
            assert bottom_free >= 40, (ci, "caption no room", bottom_free)
            cw = draw.textlength(caption, font=caption_font)
            assert cell_x + 10 + cw <= cell_x + 817, (ci, "caption overflow", cw)
            draw.text((cell_x + 10, iy + nh + 10), caption, font=caption_font, fill=AMBER)

        meta = {
            "slot": slot,
            "contact_index": ci,
            "title": title,
            "title_px": round(tw, 1),
            "legend": [t for t, _ in segs],
            "legend_px": round(legend_w, 1),
            "image_rect": [ix, iy, nw, nh],
            "scale": round(s, 6),
            "source_wh": [sw, sh],
            "caption": caption,
            "labels_moved": [m for m in label_meta if m["moved_from_default"]],
            "boxes": [],
        }
        for (cid, x1, y1, x2, y2), c in zip(geom, entry["candidates"]):
            meta["boxes"].append({
                "candidate_id": cid,
                "screen_rect": [x1, y1, x2, y2],
                "label_anchor": next(m["anchor"] for m in label_meta if m["candidate_id"] == cid),
            })
        render_meta.append(meta)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT_PNG, format="PNG")

    # ---- verification: reopen, size/RGB, green pixels, outline visibility ----
    with Image.open(OUT_PNG) as im:
        im.verify()
    chk = Image.open(OUT_PNG).convert("RGB")
    assert chk.size == (CANVAS_W, CANVAS_H), chk.size
    assert OUT_PNG.stat().st_size > 100_000
    px = chk.load()
    total_green = 0
    for y in range(CANVAS_H):
        for x in range(CANVAS_W):
            if px[x, y] == GREEN:
                total_green += 1
    assert total_green > 3000, total_green

    ver = {"png": str(OUT_PNG.relative_to(ROOT)).replace("\\", "/"),
           "size": [CANVAS_W, CANVAS_H], "bytes": OUT_PNG.stat().st_size,
           "mode": "RGB", "reopened_ok": True, "green_px_total": total_green,
           "per_image": []}
    for entry, meta in zip(doc["per_image"], render_meta):
        ci = entry["contact_index"]
        # header text must be painted on the navy ground (white pixels in the title band)
        sy0 = (0 if meta["slot"] in ("TL", "TR") else 680) + 12
        sy1 = sy0 + 30
        sx0 = (0 if meta["slot"] in ("TL", "BL") else 820) + 10
        white_px = sum(1 for y in range(sy0, sy1) for x in range(sx0, min(sx0 + 800, CANVAS_W))
                       if px[x, y] == WHITE)
        assert white_px > 100, (ci, "header white px too few", white_px)
        cell_green = 0
        cx0 = 0 if meta["slot"] in ("TL", "BL") else 820
        cy0 = 0 if meta["slot"] in ("TL", "TR") else 680
        for y in range(cy0, cy0 + 680):
            for x in range(cx0, cx0 + 820):
                if px[x, y] == GREEN:
                    cell_green += 1
        min_edge_hits = None
        for bm in meta["boxes"]:
            x1, y1, x2, y2 = bm["screen_rect"]
            hits = 0
            for x in range(x1, x2 + 1):
                for yy in (y1 + 1, y1 + 2, y2 - 1, y2 - 2):
                    if 0 <= yy < CANVAS_H and 0 <= x < CANVAS_W and px[x, yy] == GREEN:
                        hits += 1
            for y in range(y1, y2 + 1):
                for xx in (x1 + 1, x1 + 2, x2 - 1, x2 - 2):
                    if 0 <= xx < CANVAS_W and 0 <= y < CANVAS_H and px[xx, y] == GREEN:
                        hits += 1
            assert hits >= 30, (ci, bm["candidate_id"], "outline not visible", hits)
            min_edge_hits = hits if min_edge_hits is None else min(min_edge_hits, hits)
        # every candidate has a green label block: check its anchor 26x33 has >= 200 green px
        for bm in meta["boxes"]:
            lx, ly = bm["label_anchor"]
            lab_green = sum(1 for y in range(ly, ly + 33) for x in range(lx, lx + 26)
                            if 0 <= y < CANVAS_H and 0 <= x < CANVAS_W and px[x, y] == GREEN)
            assert lab_green >= 200, (ci, bm["candidate_id"], "label block missing", lab_green)
        if entry["candidate_count"] == 0:
            assert cell_green == 0, (ci, "expected no green boxes", cell_green)
        else:
            assert cell_green > 400, (ci, "too few green px", cell_green)
        assert entry["candidate_count"] == len(meta["boxes"])
        ver["per_image"].append({
            "slot": meta["slot"],
            "contact_index": ci,
            "title": meta["title"],
            "title_px": meta["title_px"],
            "legend_px": meta["legend_px"],
            "labels_moved": meta["labels_moved"],
            "green_px": cell_green,
            "min_box_outline_edge_hits": min_edge_hits,
            "header_white_px": white_px,
            "candidate_count": entry["candidate_count"],
            "image_rect": meta["image_rect"],
            "scale": meta["scale"],
            "caption": meta["caption"],
        })
    return render_meta, ver


# --------------------------------------------------------------------------- #
# markdown
# --------------------------------------------------------------------------- #
def fmt_xy(xy):
    return "[" + ", ".join("%.1f" % v for v in xy) + "]"


def src_text(c):
    return " + ".join(c["sources"])


def overlap_md(c):
    ov = c["overlap_with_confirmed"]
    if not ov:
        return "与已确认/已拒绝框最大 IoU = %.3f（无重叠）→ 独立新框（未落入已确认框）" % c["max_iou_to_excluded"]
    mc = ov["max_containment"]
    bi = ov["best_iou"]
    if c["likely_duplicate_of_confirmed"]:
        return ("⚠ 与已确认 V2#%d 高度重叠：IoU=%.3f，候选框面积的 %.1f%% 落在该已确认框内"
                "（最大 IoU 对象：V2#%d，IoU=%.3f）→ 疑似同一对象的局部/重复重检，不是独立新物体"
                % (mc["v2_box_id"], mc["iou"], mc["containment_of_candidate"] * 100.0,
                   bi["v2_box_id"], bi["iou"]))
    return ("与已确认框最大 IoU=%.3f，最大包含率=%.1f%%（V2#%d）→ 未高度落入已确认框"
            % (bi["iou"], mc["containment_of_candidate"] * 100.0, mc["v2_box_id"]))


def build_md(doc, render_meta, ver):
    t = doc["totals"]
    L = []
    A = L.append
    A("# a3_missing_bbox_sheet_01 — 15 个漏报容器：高召回未匹配候选定位表")
    A("")
    A("> 生成：%s · task-89（r744 redo / r745） · 零 API、无模型推理、未改 GT/默认/blind。" % doc["generated_at"])
    A("> 图：`reports/fusion/a3_missing_bbox_sheet_01.png`（1640×1360，2×2）；数据：`reports/fusion/missing_box_localizer_r744.json`；复现脚本：`scripts/make_missing_bbox_sheet_r744.py`。")
    A("")
    A("**⚠ 先看这一条：绿框是模型候选，不是 GT，也不是已确认。** 它们只表示“高召回预测池里没有被已确认/已拒绝框匹配掉的框”。")
    A("是否属于漏报容器、对应哪个漏报，**只能由你确认**；本表不替你选，也不会把任何绿框写进 GT。")
    A("")
    A("## 1. 一眼看全（TL #41 / TR #37 / BL #36 / BR #22）")
    A("")
    A("| 位置 | 图 | GT | 已确认 K | 已拒绝 R | 缺 N | 候选 M | 池内原始框 | IoU≥0.5 排除 | 余下→NMS |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for e in doc["per_image"]:
        A("| %s | `%s` | %d | %d | %d | %d | **%d** | %d | %d | %d→%d |" % (
            e["slot"], e["contact_index"], e["gt_container"], e["confirmed_count"], e["rejected_count"],
            e["missing_reported"], e["candidate_count"], e["pool_total"], e["excluded_by_iou_count"],
            e["surviving_before_nms"], e["n_after_nms_total_before_cap"]))
    A("")
    A("- **合计**：已确认 %d + 缺 %d = GT %d；4 图候选共 **%d** 个（≤12/图，未触发截断）。其中独立新框 **%d** 个（#41 绿1、#37 绿1），"
      "疑似已确认框的局部重复 **%d** 个（全部在 #22）。" % (
          t["confirmed_count"], t["missing_reported"], t["gt_container"], t["candidate_count"],
          t["independent_candidate_count"], t["likely_duplicate_candidate_count"]))
    A("- **#41**：候选 1 个（tiles3x3 左下，`wine glass` 0.257），未见与已确认/已拒绝框重叠。")
    A("- **#37**：已确认 0 个、缺 4 个；只剩候选 1 个（tiles3x3 左上小瓶 0.271）。另外 3 个漏报容器在池内没有框 → 需要你描述方位/物名。")
    A("- **#36**：已确认 1 个、缺 6 个；**候选 0 个**。V2/full/2x2/3x3/fused 全被已确认框排除或池本身为空，没有绿框可指 → 请直接描述 6 个漏报容器。")
    A("- **#22**：已确认 5 个、缺 4 个；**候选 9 个，全部（9/9）高度落在已确认瓶内（包含率 ≥84%），疑似同一瓶的局部/重复重检，没有一个是独立新物体框**。")
    A("  这 9 个大概率不是漏的 4 个；请优先直接描述漏 4 个容器的位置+物名（若你认出某个绿框其实是被遮挡的另一瓶，也可指出编号）。")
    A("")
    A("### 覆盖结论（诚实）")
    A("")
    A("**现有高召回池仍定位不到 missing 15 的绝大多数。** 15 个缺报里只有 **2** 个独立新候选（#41 绿1、#37 绿1，均低分 0.257 / 0.271 且未经确认）；")
    A("#37 其余 3 个无框；#36 的 6 个 **0 候选**；#22 的 4 个无独立新框（9 个绿框全部是已确认瓶的局部/重复框）。")
    A("→ **至少 13/15 个缺报没有独立候选**；即使这 2 个候选都命中，也最多覆盖 2/15。漏报对象基本不在现有 proposal 池里，"
      "需要用户描述方位/物名，或重新画框 / 下一轮采集；不要把“候选少/无候选”误读成“没有漏报”。")
    A("")
    A("## 2. 图怎么读、你怎么回复")
    A("")
    A("- **绿框 + 绿底数字 1..M** = 候选缺失容器框（每图单独从 1 编号；按 conf 降序）。**只是候选，不是 GT。**")
    A("- **黄色细线、无编号** = 之前已确认的 V2 框；**灰色细线、无编号** = 之前已拒绝的 V2 框。细线只作位置参照。")
    A("- 请逐图回复：哪些绿色编号对应漏报的 N 个容器。例：`#41：绿1是漏的`、`#37：绿1是，另外3个没框到，在……`、`#22：都不对，漏的在……`。")
    A("- 如果漏的容器**没有被绿框框到**，请直接说方位 + 物名（例如“上层左边第二个白色蓝盖瓶”“中间红盖玻璃瓶后面的白瓶”）；也可以说“绿框都不是/只有绿X对”。")
    A("- 我们不会把任何候选当成 GT；只有你确认过的编号才会进入下一轮记录。")
    A("")
    A("## 3. 逐图候选明细（cls / conf / xyxy / sources）")
    A("")
    A("说明：`xyxy` 是原图坐标 `[x1, y1, x2, y2]`（像素）；`sources` 是候选来源引用：`V2#i` = V2 proposals 的 box_id，`full#i`/`tiles2x2#i`/`tiles3x3#i` = 对应配置 `per_image_boxes` 的 1-based 序号，`fused#i` = 融合池 box_id。"
      "一个候选多个 sources 表示同几何被多源命中、已合并为一个绿框。`cls` 仅为模型类别，按约定**所有类别都当作容器候选**（不按类别过滤）。")
    A("")
    for idx, e in enumerate(doc["per_image"]):
        meta = render_meta[idx]
        A("### %s `%s` — %s" % (e["slot"], e["contact_index"], e["image"]))
        A("")
        A("- 状态：**已确认 %d / 已拒绝 %d / 缺 %d / 候选 %d**（GT=%d = 已确认 %d + 缺 %d）。" % (
            e["confirmed_count"], e["rejected_count"], e["missing_reported"], e["candidate_count"],
            e["gt_container"], e["confirmed_count"], e["missing_reported"]))
        cparts = ["V2#%d %s conf=%.4f xyxy=%s" % (x["v2_box_id"], x["cls"], x["conf"], fmt_xy(x["xyxy"]))
                  for x in e["confirmed"]]
        A("- 已确认（黄细线，无编号）：" + ("；".join(cparts) if cparts else "无"))
        rparts = ["V2#%d %s conf=%.4f xyxy=%s" % (x["v2_box_id"], x["cls"], x["conf"], fmt_xy(x["xyxy"]))
                  for x in e["rejected"]]
        A("- 已拒绝（灰细线，无编号）：" + ("；".join(rparts) if rparts else "无"))
        pc = e["pool_counts"]
        A("- 候选池计数：V2 %d + full %d + tiles2x2 %d + tiles3x3 %d + fused %d = **%d**；"
          "IoU≥0.5 排除 **%d**；余 **%d**；greedy NMS0.5 合并后 **%d**；展示 **%d**。" % (
              pc["V2"], pc["full"], pc["tiles2x2"], pc["tiles3x3"], pc["fused"], e["pool_total"],
              e["excluded_by_iou_count"], e["surviving_before_nms"], e["n_after_nms_total_before_cap"],
              e["candidate_count"]))
        A("")
        if not e["candidates"]:
            A("**本图没有绿色候选框（候选 0）。** 候选池里的框全部与已确认/已拒绝框 IoU≥0.5 被排除，或池本身为空；"
              "不是被 NMS 删掉，也不是漏画。")
            A("")
            A("- **请回复**：直接描述漏的 **%d** 个容器的位置 + 物名（第几层/从左到右/颜色/形状等）。本图无法用绿框编号指认。" % e["missing_reported"])
            if e["contact_index"] == "#36":
                A("- 旁证：其他已有探针（COCO large proxy、imgsz sweep、openvocab world/heat、lightweight ensemble、chemeq25）在 #36 上也没有容器框；"
                  "所以本图不是阈值卡掉，而是现有高召回池确实没检出这 6 个。")
            A("")
        else:
            for c in e["candidates"]:
                A("- **绿%d** `cls=%s` · `conf=%.4f` · `xyxy=%s` · `sources=%s`" % (
                    c["candidate_id"], c["cls"], c["conf"], fmt_xy(c["xyxy"]), src_text(c)))
                A("  - " + overlap_md(c))
                if len(c["members"]) > 1:
                    others = ["%s(conf=%.4f)" % (m["ref"], m["conf"]) for m in c["members"][1:]]
                    A("  - 合并成员（同几何/被 NMS 归并）：" + "、".join(others))
            A("")
            A("- **请回复**：哪些绿编号对应漏的 **%d** 个容器？" % e["missing_reported"])
            if e["contact_index"] == "#41":
                A("  例：`#41：绿1是漏的`；若绿1不对，请描述漏的容器方位+物名。")
            elif e["contact_index"] == "#37":
                A("  本图只有绿1这 1 个候选，但缺 4 个：请说明绿1是否为其中之一；其余没框到的 3 个请直接描述方位+物名。")
            elif e["contact_index"] == "#22":
                A("  9 个绿框全部与已确认瓶高度重叠（见上），预计不是漏的 4 个容器。若你都对不上：请直接描述漏的 4 个容器位置+物名；"
                  "若你认为某个绿框确实对应漏报，请只指出该编号并说明（它可能被已确认框包含）。")
            A("")
    A("## 4. 候选池、算法与边界")
    A("")
    A("1. **池（全部为文件里已有的框，零新推理）**：`a3_bbox_proposals_v2.json` 的 proposals（V2）；`a3_coco_s_tiled_probe.json` 的 `summary.configs.full/tiles2x2/tiles3x3.per_image_boxes`；`a3_bbox_proposals_fused_r744.json` 的 `per_image[].boxes`。")
    A("2. **全类别**：不按 `cls` 过滤（`wine glass`、`bottle`、`storage bottle` 等都进入候选池）；`cls` 仅展示。")
    A("3. **排除**：与任一已确认或已拒绝 V2 框 IoU ≥ 0.5 的候选直接排除（共 %d 个）。" % t["excluded_by_iou_count"])
    A("4. **合并**：余下按 conf 降序做 class-agnostic greedy NMS，IoU ≥ 0.5 时低分框并入高分框（tie-break：V2 > full > tiles2x2 > tiles3x3 > fused）；"
      "同时被多个来源命中的同一几何合并为一个候选，`sources` 列出全部成员引用。")
    A("5. **排序/截断**：按 conf 降序编号 1..M；每图最多 12 个，超出只注明丢弃；本表各图最多 9 个，**未触发截断**。")
    A("6. **union 配置**：`a3_coco_s_tiled_probe.json` 的 `summary.configs.unions` 只存指标、没有 `per_image_boxes`；其并集几何已由 full/tiles2x2/tiles3x3 分量全量枚举，不新增框。")
    A("7. **V2 raw_boxes（NMS 前）**：已检查；全部是同一批 V2 几何的多源重复，只落在已确认/已拒绝框附近，不产生额外候选；故 V2 池使用 proposals 列表。")
    A("8. **其他探针旁证（不纳入本表池）**：#36 在所有既有探针均无容器框；#37 仅 `a3_chemeq25_full43_probe` 有 2 个 `test_tube_holder`（group=other、非容器；大框覆盖桌面）且 `a3_conf_sweep`/`a3_extra_weights` 只有 cls+conf 无 xyxy。按 Lead 指定池不纳入。")
    A("9. **#22 重复警告**：IoU≥0.5 排除后仍有 9 个 tiles 框与已确认瓶 IoU 0.215–0.498，但候选面积 84%–100% 落在某个已确认瓶框内，"
      "属于同一瓶的局部/裁切重检，故标注 `likely_duplicate_of_confirmed=true`。**警告只作提示，不用于删框**（按规则仍展示，供你判断）。")
    A("")
    A("**边界**：候选不是 GT、未经人工确认、不用于 mAP/验收；高召回池不等于完备，未检出/未框到的容器需要你口述补充；本表不改 GT/计数/默认/blind，也不替用户选。")
    A("")
    A("## 5. 验证（脚本运行时自动断言）")
    A("")
    A("- PNG %d×%d RGB，重开校验通过，%d bytes；绿色像素总计 %d。" % (ver["size"][0], ver["size"][1], ver["bytes"], ver["green_px_total"]))
    A("- 每图标题/图例不溢出；标签无碰撞；候选框两两 IoU<0.5 且 conf 单调不增；计数守恒（池内框 = 排除 + 余下；候选 = 独立 + 疑似重复）。")
    for v in ver["per_image"]:
        A("- %s `%s`：`%s`（标题 %.1fpx，图例 %.1fpx）；候选 %d；绿色像素 %d；标签移动 %d 个；单框轮廓最少绿色边像素 %s。" % (
            v["slot"], v["contact_index"], v["title"], v["title_px"], v["legend_px"], v["candidate_count"],
            v["green_px"], len(v["labels_moved"]), str(v["min_box_outline_edge_hits"])))
    A("")
    A("---")
    A("")
    A("**最简回复模板（可直接复制改）**：")
    A("`#41：绿__是漏的；#37：绿__是/都不是，其余漏的在__；#36：绿框没有，漏的6个在__；#22：绿框都不对，漏的4个在__。`")
    A("")
    return "\n".join(L) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    doc = build_all()
    render_meta, ver = render_sheet(doc)
    doc["verification"] = ver
    doc["render_meta"] = render_meta
    OUT_JSON.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(build_md(doc, render_meta, ver), encoding="utf-8")

    # final consistency checks on written artefacts
    j2 = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    assert j2["totals"]["candidate_count"] == sum(x["candidate_count"] for x in j2["per_image"])
    assert all(len(x["candidates"]) == x["candidate_count"] for x in j2["per_image"])
    assert len(j2["per_image"]) == 4
    assert [x["slot"] for x in j2["per_image"]] == ["TL", "TR", "BL", "BR"]
    assert [x["contact_index"] for x in j2["per_image"]] == ["#41", "#37", "#36", "#22"]
    md = OUT_MD.read_text(encoding="utf-8")
    for e in j2["per_image"]:
        for c in e["candidates"]:
            assert ("绿%d" % c["candidate_id"]) in md
            assert fmt_xy(c["xyxy"]) in md
            assert src_text(c) in md
    print(json.dumps({
        "out_png": str(OUT_PNG),
        "out_md": str(OUT_MD),
        "out_json": str(OUT_JSON),
        "bytes": {"png": OUT_PNG.stat().st_size, "md": OUT_MD.stat().st_size, "json": OUT_JSON.stat().st_size},
        "per_image": [{"slot": e["slot"], "contact_index": e["contact_index"],
                       "confirmed": e["confirmed_count"], "missing": e["missing_reported"],
                       "candidates": e["candidate_count"],
                       "independent": e["independent_candidate_count"],
                       "likely_duplicate": e["likely_duplicate_candidate_count"],
                       "pool_total": e["pool_total"], "excluded": e["excluded_by_iou_count"],
                       "after_excl": e["surviving_before_nms"]} for e in j2["per_image"]],
        "totals": j2["totals"],
        "verification": {"green_px_total": ver["green_px_total"], "size": ver["size"]},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

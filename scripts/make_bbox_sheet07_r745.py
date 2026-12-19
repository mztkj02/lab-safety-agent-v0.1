#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Render reports/fusion/a3_bbox_mini_sheet_07.png (V2f, 4 images, V2+tiles3x3 fused pool).

Task-93 / sheet07-r745.  Zero API, read-only inputs, only writes the PNG.
Candidate pool: reports/fusion/a3_bbox_proposals_fused_r744.json
  config id: supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only
  (all V2 boxes kept unconditionally; tiles3x3 boxes with conf>=0.3 added iff
  IoU<=0.4 to every V2 box; tile-only additions deduped by conf-desc greedy NMS
  cross-class IoU>0.4 among tiles3x3).
The green numbered boxes are CANDIDATE proposal boxes, NOT object-level GT.

Selection (from the 37 numeric-GT images in the fused pool):
  exclude confirmed12  #14,#19,#28,#42,#18,#34,#41,#45,#25,#37,#36,#22
  exclude sheet05 pend  #32,#40,#01,#39
  exclude sheet06 pend  #17,#05,#06,#12  (#05/#06/#12 are unknown-GT and not in pool)
  -> 20 remaining numeric images; 13 of them have 0 fused boxes (useless for
     box-level confirmation), the 7 positive-box ones are
     #26=11, #03=17, #16=17, #24=17, #33=20, #35=38, #23=39.
  Only #26 has <=12 boxes; the smallest 4 positive-box images are therefore
  #26(11), #03(17), #16(17), #24(17) -> total 62 fused boxes.  No conf cutoff
  was applied (V2 boxes below 0.3 stay; e.g. #26 box11=0.2747, #16 box11=0.277).
  Reading order TL->TR->BL->BR = #26 -> #16 -> #24 -> #03 (ascending GT then id).

Reads:
  reports/fusion/a3_bbox_proposals_fused_r744.json
  reports/fusion/a3_bbox_proposals_v2.json    -- V2-only baseline counts/approx
  reports/fusion/a3_labeling_filled.csv       -- current GT (only GT source) + sha256
  reports/fusion/a3_bbox_human_confirmations.json -- exclusion assertion only
  data/real_ehs_curated/*.jpeg                -- original images (read-only)

Writes (only):
  reports/fusion/a3_bbox_mini_sheet_07.png

Style mirrors sheet03/04/05/06: bg #111111, 2px #888888 frame, navy #112233
header, msyh.ttc 22px white title, green #00FF9D 5px boxes, 26x33 green number
plates with dark digits.  Label anchors are collision-aware (sheet05/06 logic
plus additional inside/edge/grid fallbacks for the denser 17-box cells); box
geometry and fused box_id numbering are untouched.  Header:
  V2f #NN image 你标容器数=GT 候选框=n   (+ "  ≈近似" where CSV status is approx)
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
FUSED_JSON = FUSION / "a3_bbox_proposals_fused_r744.json"
V2_JSON = FUSION / "a3_bbox_proposals_v2.json"
LABELS_CSV = FUSION / "a3_labeling_filled.csv"
CONFIRM_JSON = FUSION / "a3_bbox_human_confirmations.json"
OUT = FUSION / "a3_bbox_mini_sheet_07.png"
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

# TL -> TR -> BL -> BR; ascending GT then contact index.
CHOSEN = ["#26", "#16", "#24", "#03"]
EXCLUDED_12 = {
    "#14", "#19", "#28", "#42",
    "#18", "#34", "#41", "#45",
    "#25", "#37", "#36", "#22",
}
PENDING_05 = {"#32", "#40", "#01", "#39"}
PENDING_06 = {"#17", "#05", "#06", "#12"}
APPROX_EXPECTED = {"#26"}
EXPECTED_FUSED_CONFIG = "supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only"
TILE_CUTOFF = 0.3
TILE_IOU = 0.4
MAX_PREFERRED = 12
TOTAL_BOXES = 62
V2_ONLY_TOTAL = 52
TILE_ONLY_TOTAL = 10
NEAR_DUP_IOU = 0.30
CONTAINED = 0.95

CANVAS_W, CANVAS_H = 1640, 1360
CELL_W, CELL_H = 820, 680
BG = (17, 17, 17)
NAVY = (17, 34, 51)
GRAY = (136, 136, 136)
WHITE = (255, 255, 255)
GREEN = (0, 255, 157)
MAX_IMG_W, MAX_IMG_H = 804, 610
HEADER_H = 52
BODY_TOP = 54
BODY_H = 626
LABEL_H = 33
LABEL_W_SINGLE, LABEL_W_DOUBLE = 26, 38  # 1-digit / 2-digit plates (22px msyh)


def label_width(box_id):
    """Plate width: sheet03-06 style 26x33 for 1..9, widened to 38x33 for
    10..17 so both dark digits sit inside the green plate."""
    return LABEL_W_SINGLE if int(box_id) < 10 else LABEL_W_DOUBLE


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def containment(a, b):
    """Fraction of a's area lying inside b."""
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    return inter / area_a if area_a > 0 else 0.0


def rects_overlap(a, b):
    """Inclusive overlap test for [x1, y1, x2, y2] integer rectangles."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _linspace(a, b, step):
    a, b = int(round(a)), int(round(b))
    if b < a:
        a, b = b, a
    vals = list(range(a, b + 1, step))
    if vals[-1] != b:
        vals.append(b)
    return vals


def candidate_anchors(box_rect, lw):
    """Ordered label anchors for one box: inside first (sheet03/04 default),
    then other inside spots, adjacent outside slots, edge slides. Collision
    checking and cell clamping happen in place_label()."""
    x1, y1, x2, y2 = box_rect
    lh = LABEL_H
    raw = []

    def add(lx, ly):
        raw.append((int(round(lx)), int(round(ly))))

    # 1) default: top-left inside the box, clamped inside the box span if tiny
    add(min(x1, x2 - lw + 1), min(y1, y2 - lh + 1))
    # 2) other inside corners + centre + 5x5 inside grid (never outside span)
    x_lo, x_hi = min(x1, x2 - lw + 1), max(x1, x2 - lw + 1)
    y_lo, y_hi = min(y1, y2 - lh + 1), max(y1, y2 - lh + 1)
    add(x2 - lw + 1, y1)                 # top-right
    add(x1, y2 - lh + 1)                 # bottom-left
    add(x2 - lw + 1, y2 - lh + 1)        # bottom-right
    for fy in (0.5, 0.25, 0.75, 1.0, 0.0):
        for fx in (0.5, 0.25, 0.75, 1.0, 0.0):
            add(x_lo + round((x_hi - x_lo) * fx), y_lo + round((y_hi - y_lo) * fy))
    # 3) adjacent outside: corners/sides (gap 2)
    add(x1 - lw - 2, y1)
    add(x2 + 2, y1)
    add(x1 - lw - 2, y2 - lh + 1)
    add(x2 + 2, y2 - lh + 1)
    add(x1, y1 - lh - 2)
    add(x1, y2 + 2)
    add(x2 - lw + 1, y1 - lh - 2)
    add(x2 - lw + 1, y2 + 2)
    # 4) slide along each edge so dense rows can still get a nearby plate
    for lx in _linspace(x1, x2 - lw + 1, 12):
        add(lx, y1 - lh - 2)
        add(lx, y2 + 2)
    for ly in _linspace(y1, y2 - lh + 1, 12):
        add(x1 - lw - 2, ly)
        add(x2 + 2, ly)
    return raw


def place_label(box_rect, placed, cell_x, cell_y, lw):
    """Pick a 26x33 label anchor for one box (collision-aware, same spirit as
    sheet05/06 with extra fallbacks). Prefer inside the box; if all preferred
    anchors collide, scan a cell grid ordered by distance to the box centre.
    Returns (lx, ly, rect, fallback_used)."""
    lo_x, hi_x = cell_x + 2, cell_x + 817 - lw
    lo_y, hi_y = cell_y + HEADER_H + 2, cell_y + 678 - LABEL_H
    seen = set()
    for lx, ly in candidate_anchors(box_rect, lw):
        if (lx, ly) in seen:
            continue
        seen.add((lx, ly))
        if lx < lo_x or lx > hi_x or ly < lo_y or ly > hi_y:
            continue
        rect = [lx, ly, lx + lw - 1, ly + LABEL_H - 1]
        if any(rects_overlap(rect, p) for p in placed):
            continue
        return lx, ly, rect, False
    # Fallback: nearest free grid slot to the box centre within the body area.
    cx, cy = (box_rect[0] + box_rect[2]) / 2.0, (box_rect[1] + box_rect[3]) / 2.0
    grid = []
    for ly in range(lo_y, hi_y + 1, LABEL_H + 2):
        for lx in range(lo_x, hi_x + 1, LABEL_W_SINGLE + 2):
            d = (lx + lw / 2.0 - cx) ** 2 + (ly + LABEL_H / 2.0 - cy) ** 2
            grid.append((d, lx, ly))
    grid.sort()
    for _, lx, ly in grid:
        rect = [lx, ly, lx + lw - 1, ly + LABEL_H - 1]
        if not any(rects_overlap(rect, p) for p in placed):
            return lx, ly, rect, True
    raise AssertionError(f"no free label slot for box {box_rect}")


def load_inputs():
    with open(LABELS_CSV, "rb") as f:
        csv_bytes = f.read()
    csv_sha = hashlib.sha256(csv_bytes).hexdigest()
    with open(LABELS_CSV, encoding="utf-8-sig", newline="") as f:
        rows = {r["contact_index"].strip(): r for r in csv.DictReader(f)}
    with open(FUSED_JSON, encoding="utf-8") as f:
        fused = json.load(f)
    with open(V2_JSON, encoding="utf-8") as f:
        v2 = json.load(f)
    with open(CONFIRM_JSON, encoding="utf-8") as f:
        conf = json.load(f)
    fused_by = {x["contact_index"]: x for x in fused["per_image"]}
    v2_by = {x["contact_index"]: x for x in v2["per_image"]}
    return csv_bytes, csv_sha, rows, fused, v2, conf, fused_by, v2_by


def is_approx_csv(row):
    return "approx" in (row.get("annotation_status") or "").lower()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    assert len(CHOSEN) == 4 and len(set(CHOSEN)) == 4
    assert not (set(CHOSEN) & EXCLUDED_12)
    assert not (set(CHOSEN) & PENDING_05)
    assert not (set(CHOSEN) & PENDING_06)
    assert EXCLUDED_12.isdisjoint(PENDING_05)
    assert EXCLUDED_12.isdisjoint(PENDING_06)
    assert PENDING_05.isdisjoint(PENDING_06)

    csv_bytes, csv_sha, rows, fused, v2, conf, fused_by, v2_by = load_inputs()

    # ---- fused pool integrity / provenance ----
    assert fused["schema"] == "a3_bbox_proposals_fused_r744.v1"
    assert fused["status"] == "next_round_candidate_pool_only_not_acceptance"
    assert fused["config"]["id"] == EXPECTED_FUSED_CONFIG, fused["config"]["id"]
    assert float(fused["config"]["iou"]) == TILE_IOU
    assert float(fused["config"]["cutoff"]) == TILE_CUTOFF
    assert fused["config"]["fused_sources"] == ["V2", "tiles3x3"]
    assert fused["config"]["tile_pool_sources"] == ["tiles3x3"]
    # current CSV is still the exact GT input the pool was built against
    assert fused["inputs"]["a3_labeling_filled.csv"] == csv_sha, (
        "a3_labeling_filled.csv changed since fused pool build: "
        f"{csv_sha} != {fused['inputs']['a3_labeling_filled.csv']}")
    v2_sha = hashlib.sha256(V2_JSON.read_bytes()).hexdigest()
    assert fused["inputs"]["a3_bbox_proposals_v2.json"] == v2_sha, "V2 proposal JSON changed"
    assert fused["summary"]["n_images"] == 37
    assert fused["summary"]["gt_total"] == 245
    assert fused["summary"]["pred_total"] == 221
    assert fused["summary"]["source_counts"] == {"V2": 170, "tiles3x3": 51}
    assert len(fused["per_image"]) == 37 and len(fused_by) == 37

    # ---- exclusion assertions (confirmations records == confirmed 12) ----
    rec_keys = set((conf.get("records") or {}).keys())
    assert rec_keys == EXCLUDED_12, f"confirmation records changed: {sorted(rec_keys ^ EXCLUDED_12)}"
    assert not (set(CHOSEN) & rec_keys)
    assert not (PENDING_05 & rec_keys) and not (PENDING_06 & rec_keys)

    # ---- selection math recomputed from the pool + current CSV ----
    pool_ids = [x["contact_index"] for x in fused["per_image"]]
    assert len(pool_ids) == len(set(pool_ids)) == 37
    # every pool row is still numeric-GT in current CSV and gtC agrees
    for ci in pool_ids:
        row = rows[ci]
        gt_raw = (row.get("container_count_gt") or "").strip()
        assert gt_raw.isdigit(), (ci, gt_raw)
        assert int(fused_by[ci]["gtC"]) == int(gt_raw), (ci, fused_by[ci]["gtC"], gt_raw)
        assert fused_by[ci]["image"] == row["image_id"].strip() + ".jpeg", (ci, fused_by[ci]["image"])
        assert fused_by[ci]["n_boxes"] == len(fused_by[ci]["boxes"]), ci
    assert sum(int(fused_by[ci]["gtC"]) for ci in pool_ids) == 245
    assert sum(len(fused_by[ci]["boxes"]) for ci in pool_ids) == 221

    remaining = [ci for ci in pool_ids if ci not in EXCLUDED_12
                 and ci not in PENDING_05 and ci not in PENDING_06]
    assert len(remaining) == 20, remaining
    def fn(ci):
        return len(fused_by[ci]["boxes"])
    positive = sorted([(fn(ci), ci) for ci in remaining if fn(ci) > 0])
    zero_box = sorted([ci for ci in remaining if fn(ci) == 0])
    assert [c for _, c in positive] == ["#26", "#03", "#16", "#24", "#33", "#35", "#23"], positive
    assert len(zero_box) == 13, zero_box
    assert positive[0][0] == 11
    assert all(n > MAX_PREFERRED for n, c in positive[1:]), positive
    smallest4 = [c for _, c in positive[:4]]
    assert set(smallest4) == set(CHOSEN), (smallest4, CHOSEN)
    assert sum(n for n, _ in positive[:4]) == TOTAL_BOXES == 62
    assert all(fn(ci) > 0 for ci in CHOSEN)

    # ---- V2-only baseline for the chosen 4 (from the V2 JSON itself) ----
    v2_counts = {}
    for ci in CHOSEN:
        e = v2_by[ci]
        n_v2 = len(e.get("proposals") or [])
        assert n_v2 == int(e["n_after_nms"]), (ci, n_v2, e["n_after_nms"])
        v2_counts[ci] = n_v2
    assert sum(v2_counts.values()) == V2_ONLY_TOTAL == 52
    assert V2_ONLY_TOTAL + TILE_ONLY_TOTAL == TOTAL_BOXES

    # ---- pool-wide invariant: V2 kept unconditionally, tile-only >= 0.3 ----
    for ci in pool_ids:
        for b in fused_by[ci]["boxes"]:
            assert b["sources"] in (["V2"], ["tiles3x3"]), (ci, b)
            if b["sources"] == ["tiles3x3"]:
                assert float(b["conf"]) >= TILE_CUTOFF - 1e-9, (ci, b)

    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), BG)
    draw = ImageDraw.Draw(canvas)

    # frame + grid separators (sheet03/04/05/06 geometry), headers painted after
    draw.rectangle([0, 0, CANVAS_W - 1, CANVAS_H - 1], outline=GRAY, width=2)
    draw.rectangle([818, 0, 821, CANVAS_H - 1], fill=GRAY)
    draw.rectangle([0, 678, CANVAS_W - 1, 680], fill=GRAY)

    title_font = ImageFont.truetype(FONT_PATH, 22)
    label_font = ImageFont.truetype(FONT_PATH, 22)

    summary = []
    for idx, ci in enumerate(CHOSEN):
        row = rows[ci]
        pi = fused_by[ci]
        image_name = pi["image"]
        assert image_name == row["image_id"].strip() + ".jpeg", (ci, image_name, row["image_id"])
        image_rel = row["image_path"].strip()
        gt_raw = (row["container_count_gt"] or "").strip()
        assert gt_raw.isdigit(), (ci, gt_raw)
        gt = int(gt_raw)
        assert int(pi["gtC"]) == gt, (ci, gt, pi["gtC"])
        gt_label = str(gt)

        approx = is_approx_csv(row)
        assert approx == (ci in APPROX_EXPECTED), (ci, approx)
        v2_approx = bool(v2_by[ci].get("approx"))
        assert v2_approx == approx, (ci, v2_approx, approx)
        assert approx or "approx" not in (row.get("annotation_status") or "").lower()

        boxes = pi["boxes"]
        n = len(boxes)
        assert n == int(pi["n_boxes"]) == fn(ci), (ci, n, pi["n_boxes"])
        assert [int(b["box_id"]) for b in boxes] == list(range(1, n + 1)), f"{ci}: fused box ids not 1..n"
        assert sum(1 for b in boxes if b["sources"] == ["V2"]) == v2_counts[ci], (ci, v2_counts[ci])
        # numbering = V2 boxes first (original V2 ids 1..n_v2), then tile-only additions
        n_v2 = v2_counts[ci]
        for i, b in enumerate(boxes):
            if i < n_v2:
                assert b["sources"] == ["V2"] and int(b["source_box_id"]) == i + 1, (ci, i + 1, b)
            else:
                assert b["sources"] == ["tiles3x3"], (ci, i + 1, b)
        for grp in (boxes[:n_v2], boxes[n_v2:]):
            confs = [float(b["conf"]) for b in grp]
            assert confs == sorted(confs, reverse=True), f"{ci}: conf not descending within source group"
        sw0, sh0 = int(row["width"]), int(row["height"])
        for b in boxes:
            bx = [float(v) for v in b["xyxy"]]
            assert len(bx) == 4 and 0.0 <= bx[0] < bx[2] <= sw0 and 0.0 <= bx[1] < bx[3] <= sh0, (ci, b)
            assert b["cls"] and b["sources"], (ci, b)
            assert isinstance(b["conf"], float) and 0.0 <= b["conf"] <= 1.0, (ci, b)

        # tile-only addition geometry: added iff IoU<=0.4 to every V2 box
        v2_boxes = boxes[:n_v2]
        for b in boxes[n_v2:]:
            ious = [iou(b["xyxy"], v["xyxy"]) for v in v2_boxes]
            assert max(ious) <= TILE_IOU + 1e-6, (ci, b["box_id"], max(ious))
            # a tile-only addition may be a sub-box of a V2 box or an independent
            # box (e.g. #24 box17 has zero overlap with every V2 box)
            conts = [(containment(b["xyxy"], v["xyxy"]), int(v["box_id"])) for v in v2_boxes]

        # near-duplicate pairs (>=0.30) across the fused list, geometry recomputed
        overlaps = []
        for a in range(n):
            for bb in range(a + 1, n):
                v = iou(boxes[a]["xyxy"], boxes[bb]["xyxy"])
                if v >= NEAR_DUP_IOU:
                    overlaps.append({
                        "a": a + 1, "b": bb + 1, "iou": round(v, 4),
                        "contain_a_in_b": round(containment(boxes[a]["xyxy"], boxes[bb]["xyxy"]), 3),
                        "contain_b_in_a": round(containment(boxes[bb]["xyxy"], boxes[a]["xyxy"]), 3),
                    })

        img_path = ROOT / image_rel
        assert img_path.exists(), img_path
        src = Image.open(img_path).convert("RGB")
        sw, sh = src.size
        assert (sw, sh) == (sw0, sh0), (ci, (sw, sh), sw0, sh0)

        col, rr = idx % 2, idx // 2
        cell_x, cell_y = col * CELL_W, rr * CELL_H
        # header navy block, 1px inset from cell edges (overwrites gray separators there)
        draw.rectangle([cell_x + 1, cell_y + 1, cell_x + 818, cell_y + HEADER_H], fill=NAVY)

        display = os.path.splitext(image_name)[0]
        title = f"V2f {ci} {display}  你标容器数={gt_label}  候选框={n}"
        if approx:
            title += "  ≈近似"
        tw = draw.textlength(title, font=title_font)
        assert cell_x + 10 + tw <= cell_x + 817, f"{ci}: header overflow {tw:.1f}px"
        draw.text((cell_x + 10, cell_y + 12), title, font=title_font, fill=WHITE)

        # fit image into 804x610 with one uniform scale; int() truncate like sheet03/04
        s = min(MAX_IMG_W / sw, MAX_IMG_H / sh)
        nw, nh = int(sw * s), int(sh * s)
        assert 1 <= nw <= MAX_IMG_W and 1 <= nh <= MAX_IMG_H
        resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
        ix = cell_x + (CELL_W - nw) // 2
        iy = cell_y + BODY_TOP + (BODY_H - nh) // 2
        assert ix >= cell_x + 1 and ix + nw <= cell_x + 819
        assert iy >= cell_y + BODY_TOP and iy + nh <= cell_y + 679
        canvas.paste(resized, (ix, iy))

        # all box outlines first (green 5px), fused box_id order 1..n
        geom = []
        for b in boxes:
            bx1, by1, bx2, by2 = b["xyxy"]
            x1 = ix + int(bx1 * s)
            y1 = iy + int(by1 * s)
            x2 = ix + int(bx2 * s)
            y2 = iy + int(by2 * s)
            x1 = max(ix, min(ix + nw - 1, x1))
            x2 = max(ix, min(ix + nw - 1, x2))
            y1 = max(iy, min(iy + nh - 1, y1))
            y2 = max(iy, min(iy + nh - 1, y2))
            assert x2 > x1 and y2 > y1, f"{ci} box {b['box_id']}: degenerate box"
            draw.rectangle([x1, y1, x2, y2], outline=GREEN, width=5)
            geom.append((int(b["box_id"]), x1, y1, x2, y2))

        # labels on top; collision-aware anchors, numbering untouched
        placed_labels = []
        label_meta = []
        for box_id, x1, y1, x2, y2 in geom:
            lw = label_width(box_id)
            lx, ly, label_rect, fb = place_label((x1, y1, x2, y2), placed_labels, cell_x, cell_y, lw)
            draw.rectangle([lx, ly, lx + lw - 1, ly + LABEL_H - 1], fill=GREEN, outline=BG, width=1)
            digit = str(box_id)
            dtw = draw.textlength(digit, font=label_font)
            draw.text((lx + (lw - dtw) / 2.0, ly), digit, font=label_font, fill=BG)
            placed_labels.append(label_rect)
            default = (min(x1, x2 - lw + 1), min(y1, y2 - LABEL_H + 1))
            label_meta.append({
                "box_id": box_id, "width": lw, "anchor": [lx, ly], "default_anchor": [default[0], default[1]],
                "moved_from_default": (lx, ly) != default,
                "outside_box": not (x1 <= lx and lx + lw - 1 <= x2 and y1 <= ly and ly + LABEL_H - 1 <= y2),
                "grid_fallback": fb,
            })
        for a in range(len(placed_labels)):
            for bb in range(a + 1, len(placed_labels)):
                assert not rects_overlap(placed_labels[a], placed_labels[bb]), (
                    f"{ci}: label collision {a + 1}/{bb + 1}")

        boxes_meta = []
        for (box_id, x1, y1, x2, y2), b in zip(geom, boxes):
            bx = [float(v) for v in b["xyxy"]]
            touches = []
            if bx[0] <= 0.05:
                touches.append("left")
            if bx[1] <= 0.05:
                touches.append("top")
            if abs(bx[2] - sw) <= 0.05:
                touches.append("right")
            if abs(bx[3] - sh) <= 0.05:
                touches.append("bottom")
            tile_only = b["sources"] == ["tiles3x3"]
            v2_ious = [(iou(bx, v["xyxy"]), int(v["box_id"])) for v in v2_boxes] if v2_boxes else []
            v2_conts = [(containment(bx, v["xyxy"]), int(v["box_id"])) for v in v2_boxes] if v2_boxes else []
            boxes_meta.append({
                "box_id": box_id,
                "fused_box_id": int(b["box_id"]),
                "cls": b["cls"],
                "conf": float(b["conf"]),
                "sources": list(b["sources"]),
                "source_box_id": int(b["source_box_id"]),
                "added_by_tile_only": tile_only,
                "xyxy": bx,
                "screen_rect": [x1, y1, x2, y2],
                "touches_image_edge": touches,
                "box_w_px": round(bx[2] - bx[0], 1),
                "box_h_px": round(bx[3] - bx[1], 1),
                "max_iou_to_v2": round(max(v2_ious)[0], 4) if tile_only and v2_ious else None,
                "nearest_v2_box": int(max(v2_ious)[1]) if tile_only and v2_ious else None,
                "max_containment_in_v2": round(max(v2_conts)[0], 4) if tile_only and v2_conts else None,
                "contained_in_v2_box": int(max(v2_conts)[1]) if tile_only and v2_conts and max(v2_conts)[0] >= CONTAINED else None,
            })

        # coarse scene-count proxy of the fused JSON for this image (TP=min(gt,pred))
        tp = int(pi["tp"]); fp = int(pi["fp"]); fnn = int(pi["fn"])
        assert (tp, fp, fnn) == (min(gt, n), max(n - gt, 0), max(gt - n, 0)), (ci, tp, fp, fnn)
        v2n = v2_counts[ci]
        v2_tp, v2_fp, v2_fn = min(gt, v2n), max(v2n - gt, 0), max(gt - v2n, 0)

        summary.append({
            "slot": ["TL", "TR", "BL", "BR"][idx],
            "contact_index": ci,
            "image": image_name,
            "status": row.get("annotation_status"),
            "csv_gt": gt,
            "gt_label": gt_label,
            "approx": approx,
            "width": sw,
            "height": sh,
            "n_boxes": n,
            "n_v2_only": v2n,
            "n_tile_only_added": n - v2n,
            "tile_only_added_box_ids": [int(b["box_id"]) for b in boxes[n_v2:]],
            "title": title,
            "title_px": round(tw, 1),
            "title_right_px_in_cell": round(10 + tw, 1),
            "image_rect": [ix, iy, nw, nh],
            "scale": round(s, 6),
            "near_duplicate_pairs_iou_ge_0.30": overlaps,
            "fused_coarse_tp_fp_fn": [tp, fp, fnn],
            "v2_only_coarse_tp_fp_fn": [v2_tp, v2_fp, v2_fn],
            "labels_moved": [m for m in label_meta if m["moved_from_default"]],
            "labels_outside_box": [m["box_id"] for m in label_meta if m["outside_box"]],
            "labels_grid_fallback": [m["box_id"] for m in label_meta if m["grid_fallback"]],
            "label_meta": label_meta,
            "boxes": boxes_meta,
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT, format="PNG")

    # ---- verification: reopen PNG, exact size RGB, green outlines/labels present ----
    chk = Image.open(OUT)
    chk.verify()
    chk2 = Image.open(OUT).convert("RGB")
    assert chk2.size == (CANVAS_W, CANVAS_H)
    assert OUT.stat().st_size > 100_000
    px = chk2.load()
    green_total = sum(1 for y in range(CANVAS_H) for x in range(CANVAS_W) if px[x, y] == GREEN)
    assert green_total > 5000, f"too few green pixels: {green_total}"
    for item in summary:
        for bm in item["boxes"]:
            x1, y1, x2, y2 = bm["screen_rect"]
            # every box outline must still show green on its perimeter (labels may cover part)
            hits = 0
            for x in range(x1, x2 + 1):
                for yy in (y1 + 1, y1 + 2, y2 - 1, y2 - 2):
                    if 0 <= yy < CANVAS_H and px[x, yy] == GREEN:
                        hits += 1
            for y in range(y1, y2 + 1):
                for xx in (x1 + 1, x1 + 2, x2 - 1, x2 - 2):
                    if 0 <= xx < CANVAS_W and px[xx, y] == GREEN:
                        hits += 1
            assert hits >= 30, f"{item['contact_index']} box {bm['box_id']}: outline not visible ({hits} green edge px)"
        # header text painted on navy ground in every cell
        cx = 0 if item["slot"] in ("TL", "BL") else CELL_W
        cy = 0 if item["slot"] in ("TL", "TR") else CELL_H
        white_px = sum(1 for y in range(cy + 12, cy + 46) for x in range(cx + 10, cx + 810) if px[x, y] == WHITE)
        assert white_px > 100, f"{item['contact_index']}: header text seems missing ({white_px} white px)"
        # label plates: each should be mostly green in its 26x33 rect (digit dark pixels allowed)
        for lm in item["label_meta"]:
            lx, ly = lm["anchor"]
            lw = lm["width"]
            assert 0 <= lx and lx + lw - 1 < CANVAS_W and 0 <= ly and ly + LABEL_H - 1 < CANVAS_H
            g = sum(1 for yy in range(ly, ly + LABEL_H) for xx in range(lx, lx + lw) if px[xx, yy] == GREEN)
            assert g >= 150, f"{item['contact_index']} label {lm['box_id']}: plate not painted ({g} green px)"

    # aggregate coarse scene-count proxy for the chosen 4 (not box-level precision/AP)
    agg = {}
    for name, key in (("fused", "fused_coarse_tp_fp_fn"), ("v2_only", "v2_only_coarse_tp_fp_fn")):
        tp = sum(x[key][0] for x in summary)
        fp = sum(x[key][1] for x in summary)
        fn = sum(x[key][2] for x in summary)
        pred = tp + fp
        p = tp / pred if pred else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        agg[name] = {"pred": pred, "tp": tp, "fp": fp, "fn": fn,
                     "precision": round(p, 6), "recall": round(r, 6), "f1": round(f1, 6)}
    assert agg["v2_only"]["pred"] == V2_ONLY_TOTAL
    assert agg["fused"]["pred"] == TOTAL_BOXES
    assert agg["fused"]["tp"] - agg["v2_only"]["tp"] == 2
    assert agg["fused"]["fp"] - agg["v2_only"]["fp"] == 8
    assert agg["fused"]["fn"] - agg["v2_only"]["fn"] == -2

    print(json.dumps({
        "out": str(OUT),
        "size": list(chk2.size),
        "bytes": OUT.stat().st_size,
        "chosen": CHOSEN,
        "excluded_12": sorted(EXCLUDED_12),
        "pending_05": sorted(PENDING_05),
        "pending_06": sorted(PENDING_06),
        "remaining": remaining,
        "positive_remaining": positive,
        "zero_box_remaining": zero_box,
        "total_boxes": TOTAL_BOXES,
        "v2_only_total": V2_ONLY_TOTAL,
        "tile_only_added_total": TILE_ONLY_TOTAL,
        "coarse_aggregate": agg,
        "green_px": green_total,
        "per_image": summary,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

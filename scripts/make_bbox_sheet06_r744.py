#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Render reports/fusion/a3_bbox_mini_sheet_06.png (V2e, 4 images, V2-only, zero API).

Task-79 / Lead-approved default 13-box plan: #17(approx, 6 boxes), #05(3),
#06(2), #12(2).  V2-only: the boxes drawn are exactly the `proposals` list
(n_after_nms) of a3_bbox_proposals_v2.json; there is NO tiled/full union and no
re-thresholding, re-ordering or merging.

Reads (read-only):
  reports/fusion/a3_bbox_proposals_v2.json        -- V2 proposals (already NMS0.5)
  reports/fusion/a3_labeling_filled.csv           -- current container_count_gt (only GT source)
  reports/fusion/a3_bbox_human_confirmations.json -- exclusion assertions only
  data/real_ehs_curated/*.jpeg                    -- original images (read-only)

Writes (only):
  reports/fusion/a3_bbox_mini_sheet_06.png        -- 1640x1360 2x2 contact sheet
  (stdout: JSON summary with boxes; used to draft the .md)

Zero API / training / blind / default changes. Does not touch CSV/JSON/existing
sheets or confirmations. Style mirrors sheet03/04/05:
  bg #111111; 2px #888888 frame; navy #112233 header (1..818 x 1..52 per cell);
  image fitted into 804x610, pasted at cell_x+(820-w)//2, cell_y+54+(626-h)//2;
  header font msyh.ttc 22 px white at (cell_x+10, cell_y+12);
  green #00FF9D boxes width 5; label = 26x33 green block with 1px #111111 outline,
  dark msyh 22 digit at (label_x+6, label_y), clamped inside the box when tiny.
Label anchors reuse sheet05's collision-aware placement (top-left inside the box
first, then other corners / adjacent free slots) because #17 boxes 1 and 6 share
nearly the same top-left corner (IoU 0.491, both survive V2 NMS0.5).  Only the
label anchor may move; box geometry and numbering are untouched.
Box coords use one uniform scale s=min(804/src_w, 610/src_h), int() truncation.

Selection facts (checked at run time):
  * 12 confirmed images (records in confirmations JSON): #14,#19,#28,#42,#18,
    #34,#41,#45,#25,#37,#36,#22 -- excluded.
  * sheet05 sent / pending user reply: #32,#40,#01,#39 -- excluded (not reused).
  * remaining numeric-GT + non-approx + 1..10 V2 boxes: none.
  * remaining numeric images with 1..10 V2 boxes: only #17 (GT 10 approx, 6).
  * unknown-GT non-approx images with 1..10 V2 boxes: #05(3), #06(2), #07(7),
    #12(2).  The minimum total for 4 images with >=1 box is 13, uniquely
    #17(6)+#05(3)+#06(2)+#12(2); <=12 would require a 0-proposal image.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
V2_JSON = FUSION / "a3_bbox_proposals_v2.json"
LABELS_CSV = FUSION / "a3_labeling_filled.csv"
CONFIRM_JSON = FUSION / "a3_bbox_human_confirmations.json"
OUT = FUSION / "a3_bbox_mini_sheet_06.png"
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

# Reading order TL -> TR -> BL -> BR.
CHOSEN = ["#17", "#05", "#06", "#12"]
# sheet01 (4) + sheet02 (4) + sheet04 (4); exact keys of confirmations records.
EXCLUDED_12 = {
    "#14", "#19", "#28", "#42",
    "#18", "#34", "#41", "#45",
    "#25", "#37", "#36", "#22",
}
# sheet05 images already sent to the user and still awaiting a reply.
PENDING_05 = {"#32", "#40", "#01", "#39"}

# Only #17 is approx in this sheet.
APPROX_EXPECTED = {"#17"}
NMS_IOU = 0.5
MAX_BOXES_PER_IMAGE = 10
TOTAL_BOXES = 13            # minimum possible for 4 useful images; Lead approved
NEAR_DUP_IOU = 0.30         # report pairs at/above this in stdout summary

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
LABEL_W, LABEL_H = 26, 33


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def rects_overlap(a, b):
    """Inclusive overlap test for [x1, y1, x2, y2] integer rectangles."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def place_label(box_rect, placed, cell_x, cell_y):
    """Pick a 26x33 label anchor for one box (same logic as sheet05).

    Default is the sheet03/04 anchor: top-left inside the box, clamped inside
    the box span when tiny. If that collides with an already placed label,
    try other corners / adjacent outside slots (still inside this cell, below
    the header). If everything collides, fall back to the default anchor.
    """
    x1, y1, x2, y2 = box_rect
    default_lx = min(x1, x2 - LABEL_W + 1)
    default_ly = min(y1, y2 - LABEL_H + 1)
    raw = [
        (default_lx, default_ly),                 # sheet03/04 default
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


def load_rows():
    with open(LABELS_CSV, encoding="utf-8-sig", newline="") as f:
        rows = {r["contact_index"].strip(): r for r in csv.DictReader(f)}
    with open(V2_JSON, encoding="utf-8") as f:
        v2 = json.load(f)
    v2_by = {x["contact_index"]: x for x in v2["per_image"]}
    return rows, v2, v2_by


def is_approx(row, pi):
    csv_approx = "approx" in (row.get("annotation_status") or "").lower()
    json_approx = bool(pi.get("approx"))
    return csv_approx or json_approx, csv_approx, json_approx


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    assert len(CHOSEN) == 4 and len(set(CHOSEN)) == 4
    assert not (set(CHOSEN) & EXCLUDED_12), "chosen image is in the 12 excluded images"
    assert not (set(CHOSEN) & PENDING_05), "chosen image is in pending sheet05"
    assert EXCLUDED_12.isdisjoint(PENDING_05), "excluded/pending sets overlap"

    rows, v2, v2_by = load_rows()
    assert float(v2["nms_iou"]) == NMS_IOU
    assert set(CHOSEN) <= set(rows) and set(CHOSEN) <= set(v2_by), "chosen id missing from CSV/V2"

    with open(CONFIRM_JSON, encoding="utf-8") as f:
        conf = json.load(f)
    rec_keys = set((conf.get("records") or {}).keys())
    assert rec_keys == EXCLUDED_12, f"confirmation records changed: {sorted(rec_keys ^ EXCLUDED_12)}"
    assert PENDING_05.isdisjoint(rec_keys), "a pending sheet05 image unexpectedly has a confirmation record"
    assert not (set(CHOSEN) & rec_keys), "chosen image already has a confirmation record"

    # ---- selection facts, recomputed from inputs (nothing hard-coded beyond the approved set) ----
    remaining = [ci for ci in rows if ci not in EXCLUDED_12 and ci not in PENDING_05]
    numeric = [ci for ci in remaining if (rows[ci].get("container_count_gt") or "").strip().isdigit()]
    nonapprox = [ci for ci in remaining if not is_approx(rows[ci], v2_by[ci])[0]]
    numeric_nonapprox = [ci for ci in numeric if ci in nonapprox]
    def nn(ci):
        return int(v2_by[ci]["n_after_nms"])
    numeric_nonapprox_1_10 = [ci for ci in numeric_nonapprox if 1 <= nn(ci) <= MAX_BOXES_PER_IMAGE]
    numeric_1_10 = [ci for ci in numeric if 1 <= nn(ci) <= MAX_BOXES_PER_IMAGE]
    nonapprox_1_10 = [ci for ci in nonapprox if 1 <= nn(ci) <= MAX_BOXES_PER_IMAGE]
    assert numeric_nonapprox_1_10 == [], f"unexpected numeric non-approx 1..10 candidates: {numeric_nonapprox_1_10}"
    assert numeric_1_10 == ["#17"], f"unexpected numeric 1..10 candidates: {numeric_1_10}"
    assert sorted(nonapprox_1_10, key=lambda c: (nn(c), c)) == ["#06", "#12", "#05", "#07"], nonapprox_1_10
    # minimum total over any 4 remaining images with >=1 V2 box (including approx/unknown)
    positive = sorted([(nn(ci), ci) for ci in remaining if nn(ci) >= 1])
    assert [c for _, c in positive[:4]] == ["#06", "#12", "#05", "#17"], positive[:6]
    min_total_4 = sum(n for n, _ in positive[:4])
    assert min_total_4 == TOTAL_BOXES == 13
    assert all(1 <= nn(ci) <= MAX_BOXES_PER_IMAGE for ci in CHOSEN)
    assert sum(nn(ci) for ci in CHOSEN) == TOTAL_BOXES

    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), BG)
    draw = ImageDraw.Draw(canvas)

    # frame + grid separators (sheet03/04 geometry), headers painted afterwards
    draw.rectangle([0, 0, CANVAS_W - 1, CANVAS_H - 1], outline=GRAY, width=2)
    draw.rectangle([818, 0, 821, CANVAS_H - 1], fill=GRAY)
    draw.rectangle([0, 678, CANVAS_W - 1, 680], fill=GRAY)

    title_font = ImageFont.truetype(FONT_PATH, 22)
    label_font = ImageFont.truetype(FONT_PATH, 22)

    summary = []
    for idx, ci in enumerate(CHOSEN):
        row = rows[ci]
        pi = v2_by[ci]
        image_name = pi["image"]
        assert image_name == row["image_id"].strip() + ".jpeg", (ci, image_name, row["image_id"])
        image_rel = row["image_path"].strip()

        gt_raw = (row.get("container_count_gt") or "").strip()
        if gt_raw.isdigit():
            gt = int(gt_raw)
            assert pi.get("gtC") is not None and int(pi["gtC"]) == gt, (ci, gt_raw, pi.get("gtC"))
            gt_label = str(gt)
        else:
            assert gt_raw == "unknown", f"{ci}: unexpected CSV container_count_gt {gt_raw!r}"
            assert pi.get("gtC") is None, (ci, pi.get("gtC"))
            gt_label = "unknown"

        approx, csv_approx, json_approx = is_approx(row, pi)
        assert csv_approx == json_approx, f"{ci}: approx flag CSV/JSON mismatch"
        assert approx == (ci in APPROX_EXPECTED), f"{ci}: approx flag unexpected (got {approx})"
        if approx:
            assert "approx" in (row.get("annotation_status") or "").lower()
            assert (row.get("annotation_status") or "").strip()
        else:
            assert not csv_approx and not json_approx

        proposals = pi.get("proposals") or []
        n = len(proposals)
        assert 1 <= n <= MAX_BOXES_PER_IMAGE, f"{ci}: {n} V2 boxes is outside 1..{MAX_BOXES_PER_IMAGE}"
        assert n == int(pi["n_after_nms"]), f"{ci}: n_after_nms mismatch ({n} vs {pi['n_after_nms']})"
        assert [int(p["box_id"]) for p in proposals] == list(range(1, n + 1)), f"{ci}: box ids not 1..n"
        confs = [float(p["conf"]) for p in proposals]
        assert confs == sorted(confs, reverse=True), f"{ci}: V2 proposals not conf-descending"
        sw0, sh0 = int(pi["width"]), int(pi["height"])
        for p in proposals:
            bx = [float(v) for v in p["xyxy"]]
            assert len(bx) == 4 and 0.0 <= bx[0] < bx[2] <= sw0 and 0.0 <= bx[1] < bx[3] <= sh0, (ci, p)
            assert p["cls"] and p["sources"], (ci, p)
        # V2 NMS0.5 invariant on the rounded coordinates actually shipped in the JSON
        overlaps = []
        for a in range(n):
            for b in range(a + 1, n):
                v = iou(proposals[a]["xyxy"], proposals[b]["xyxy"])
                assert v < NMS_IOU, f"{ci}: V2 boxes {a + 1}/{b + 1} IoU {v:.4f} >= {NMS_IOU}"
                if v >= NEAR_DUP_IOU:
                    overlaps.append({"a": a + 1, "b": b + 1, "iou": round(v, 4)})

        img_path = ROOT / image_rel
        assert img_path.exists(), img_path
        src = Image.open(img_path).convert("RGB")
        sw, sh = src.size
        assert (sw, sh) == (int(row["width"]), int(row["height"])), (ci, (sw, sh), row["width"], row["height"])
        assert (sw, sh) == (sw0, sh0), (ci, (sw, sh), sw0, sh0)

        col, rr = idx % 2, idx // 2
        cell_x, cell_y = col * CELL_W, rr * CELL_H
        # header navy block, 1px inset from cell edges (overwrites gray separators there)
        draw.rectangle([cell_x + 1, cell_y + 1, cell_x + 818, cell_y + HEADER_H], fill=NAVY)

        # sheet06 header: "V2e #xx image 你标容器数=GT 候选框=n" (+ "  ≈近似" for #17)
        display = os.path.splitext(image_name)[0]
        title = f"V2e {ci} {display}  你标容器数={gt_label}  候选框={n}"
        if approx:
            title += "  ≈近似"
        tw = draw.textlength(title, font=title_font)
        assert cell_x + 10 + tw <= cell_x + 817, f"{ci}: header overflow {tw:.1f}px"
        draw.text((cell_x + 10, cell_y + 12), title, font=title_font, fill=WHITE)

        # fit image into 804x610 with one uniform scale; truncate like sheet03/04
        s = min(MAX_IMG_W / sw, MAX_IMG_H / sh)
        nw, nh = int(sw * s), int(sh * s)
        assert 1 <= nw <= MAX_IMG_W and 1 <= nh <= MAX_IMG_H
        resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
        ix = cell_x + (CELL_W - nw) // 2
        iy = cell_y + BODY_TOP + (BODY_H - nh) // 2
        assert ix >= cell_x + 1 and ix + nw <= cell_x + 819
        assert iy >= cell_y + BODY_TOP and iy + nh <= cell_y + 679
        canvas.paste(resized, (ix, iy))

        # all box outlines first
        geom = []
        for p in proposals:
            bx1, by1, bx2, by2 = p["xyxy"]
            x1 = ix + int(bx1 * s)
            y1 = iy + int(by1 * s)
            x2 = ix + int(bx2 * s)
            y2 = iy + int(by2 * s)
            x1 = max(ix, min(ix + nw - 1, x1))
            x2 = max(ix, min(ix + nw - 1, x2))
            y1 = max(iy, min(iy + nh - 1, y1))
            y2 = max(iy, min(iy + nh - 1, y2))
            assert x2 > x1 and y2 > y1, f"{ci} box {p['box_id']}: degenerate box"
            draw.rectangle([x1, y1, x2, y2], outline=GREEN, width=5)
            geom.append((int(p["box_id"]), x1, y1, x2, y2))

        # labels on top; default = sheet03/04 top-left anchor; colliding labels move
        placed_labels = []
        label_meta = []
        for box_id, x1, y1, x2, y2 in geom:
            lx, ly, label_rect = place_label((x1, y1, x2, y2), placed_labels, cell_x, cell_y)
            draw.rectangle([lx, ly, lx + 25, ly + 32], fill=GREEN, outline=BG, width=1)
            draw.text((lx + 6, ly), str(box_id), font=label_font, fill=BG)
            placed_labels.append(label_rect)
            default = (min(x1, x2 - LABEL_W + 1), min(y1, y2 - LABEL_H + 1))
            label_meta.append({"box_id": box_id, "anchor": [lx, ly],
                               "moved_from_default": (lx, ly) != default})
        # labels must not overlap each other (readable numbering, md map)
        for a in range(len(placed_labels)):
            for b in range(a + 1, len(placed_labels)):
                assert not rects_overlap(placed_labels[a], placed_labels[b]), (
                    f"{ci}: label collision {a + 1}/{b + 1}")

        boxes_meta = []
        for (box_id, x1, y1, x2, y2), p in zip(geom, proposals):
            bx = [float(v) for v in p["xyxy"]]
            touches = []
            if bx[0] <= 0.05:
                touches.append("left")
            if bx[1] <= 0.05:
                touches.append("top")
            if abs(bx[2] - sw) <= 0.05:
                touches.append("right")
            if abs(bx[3] - sh) <= 0.05:
                touches.append("bottom")
            boxes_meta.append({
                "box_id": box_id,
                "cls": p["cls"],
                "conf": float(p["conf"]),
                "sources": list(p["sources"]),
                "xyxy": bx,
                "screen_rect": [x1, y1, x2, y2],
                "touches_image_edge": touches,
                "box_w_px": round(bx[2] - bx[0], 1),
                "box_h_px": round(bx[3] - bx[1], 1),
            })

        summary.append({
            "slot": ["TL", "TR", "BL", "BR"][idx],
            "contact_index": ci,
            "image": image_name,
            "status": row.get("annotation_status"),
            "csv_gt_raw": gt_raw,
            "gt_label": gt_label,
            "json_gtC": pi.get("gtC"),
            "approx": approx,
            "width": sw,
            "height": sh,
            "n_after_nms": n,
            "title": title,
            "title_px": round(tw, 1),
            "title_right_px_in_cell": round(10 + tw, 1),
            "image_rect": [ix, iy, nw, nh],
            "scale": round(s, 6),
            "near_duplicate_pairs": overlaps,
            "labels_moved": [m for m in label_meta if m["moved_from_default"]],
            "boxes": boxes_meta,
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT, format="PNG")

    # ---- verification: reopen PNG, exact size, RGB, green outlines/labels present ----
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
    # header text must be painted on the navy ground
    white_px = sum(1 for y in range(12, 46) for x in range(10, 810) if px[x, y] == WHITE)
    assert white_px > 100, f"header text seems missing ({white_px} white px in TL header)"

    print(json.dumps({
        "out": str(OUT),
        "size": list(chk2.size),
        "bytes": OUT.stat().st_size,
        "chosen": CHOSEN,
        "excluded_12": sorted(EXCLUDED_12),
        "pending_05": sorted(PENDING_05),
        "total_boxes": sum(x["n_after_nms"] for x in summary),
        "min_total_4_positive": min_total_4,
        "numeric_nonapprox_1_10": numeric_nonapprox_1_10,
        "numeric_1_10": numeric_1_10,
        "nonapprox_1_10": nonapprox_1_10,
        "green_px": green_total,
        "per_image": summary,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

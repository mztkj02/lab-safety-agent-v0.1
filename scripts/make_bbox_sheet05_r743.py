#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Render reports/fusion/a3_bbox_mini_sheet_05.png (V2d, 4 images, zero API).

Higher-recall union candidate pool for sheet05:
    V2 proposals (a3_bbox_proposals_v2.json, already NMS0.5 within V2)
  + tiled COCO-s full boxes   (a3_coco_s_tiled_probe.json configs['full'])
  + tiled COCO-s 2x2 boxes    (a3_coco_s_tiled_probe.json configs['tiles2x2'])
merged per image with one class-agnostic greedy NMS at IoU 0.5
(confidence descending, tie-break V2 -> full -> tiles2x2), so the union
never contains two surviving boxes from any source with IoU >= 0.5.

Reads (read-only):
  reports/fusion/a3_bbox_proposals_v2.json
  reports/fusion/a3_coco_s_tiled_probe.json
  reports/fusion/a3_labeling_filled.csv         (the only GT source for headers)
  reports/fusion/a3_bbox_human_confirmations.json -- exclusion assertion only
  data/real_ehs_curated/*.jpeg                 -- original images

Writes (only):
  reports/fusion/a3_bbox_mini_sheet_05.png     -- 1640x1360 2x2 contact sheet
  (stdout: JSON summary with merged boxes; used to draft the .md by hand)

Zero API / training / blind / default changes. Does not touch CSV/JSON/existing
sheets or confirmations. Style mirrors a3_bbox_mini_sheet_04.png / sheet03:
  bg #111111; 2px #888888 frame; navy #112233 header (1..818 x 1..52 per cell);
  image fitted into 804x610, pasted at cell_x+(820-w)//2, cell_y+54+(626-h)//2;
  header font msyh.ttc 22 px white at (cell_x+10, cell_y+12);
  green #00FF9D boxes width 5; label = 26x33 green block with 1px #111111 outline,
  dark msyh 22 digit at (label_x+6, label_y), clamped inside the box when tiny.
  NEW for sheet05 (#16 has 22 boxes, several sharing a top-left corner): labels
  are placed in box-id order and a label that would overlap an already placed
  label rectangle tries, in order, the other inside corners, just outside
  left/right, just above/below, then any inside-cell slot; the 26x33 green
  block style is unchanged. This only changes label anchor, never the box or
  the number.
Box coords use one uniform scale s=min(804/src_w, 610/src_h), int() truncation.

Provenance / dedupe rules (also documented in the .md):
  * Every original candidate keeps a ref: V2#<box_id>, full#<i>, 2x2#<i>
    (1-based list positions in full / tiles2x2 per_image_boxes).
  * A suppressed box (IoU >= 0.5 with a kept, higher-confidence box) is folded
    into the kept box with the largest IoU; its source tag and ref are retained
    in the merged box's `sources` / `members` / `v2_box_ids` etc.
  * `sources` is the union over the cluster: V2:<raw V2 source> first, then
    tiled:full and/or tiled:tiles2x2. So a V2-only box, a tiled-only box and a
    dual-source (same object seen by both) box are all visible.
  * Box ids on the sheet (1..n) are reassigned after merging, confidence desc;
    they are NOT the original V2 box ids. `members` carries the mapping back.
  * `tile_clipped` is a read-only warning heuristic: at least one tiles2x2
    member of the merged box has an edge within CLIP_TOL px of an internal
    2x2 tile boundary (tiles2x2 has 10% overlap, so internal boundaries are at
    round(tile_w), W-round(tile_w), round(tile_h), H-round(tile_h)). Such
    boxes are often half objects cut by the tile edge; NMS0.5 does not remove
    the opposite half because its IoU with the full box is < 0.5.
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
TILED_JSON = FUSION / "a3_coco_s_tiled_probe.json"
LABELS_CSV = FUSION / "a3_labeling_filled.csv"
CONFIRM_JSON = FUSION / "a3_bbox_human_confirmations.json"
OUT = FUSION / "a3_bbox_mini_sheet_05.png"
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

# Reading order TL -> TR -> BL -> BR, ascending current CSV container_count_gt:
#   #32 gt2 (1 box) -> #40 gt4 (2 boxes, tiled-only) -> #01 gt8 (2 boxes)
#   -> #16 gt12 (22 boxes, non-approx, union 11 -> 22)
# All four non-approx; not among the 12 excluded sheet01/02/04 images.
CHOSEN = ["#32", "#40", "#01", "#39"]  # strict<=10 boxes; #39 approx (7 boxes)

# sheet01 (4) + sheet02 (4) + sheet04 (4, of which #36 is still pending).
EXCLUDED_12 = {
    "#14", "#19", "#28", "#42",
    "#18", "#34", "#41", "#45",
    "#25", "#37", "#36", "#22",
}

NMS_IOU = 0.5
TILE_GRID = 2
TILE_OVERLAP = 0.1          # from a3_coco_s_tiled_probe.json tiling_config.tile_overlap
CLIP_TOL = 2.0              # px in original image coords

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
    """Axis-aligned IoU, coordinates xyxy."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def tile_internal_bounds(w, h, grid=TILE_GRID, overlap=TILE_OVERLAP):
    """Internal 2x2 tile boundaries, replicating evaluate_tiled_yolo.tile_boxes.

    den = grid - overlap*(grid-1); tile = dim/den; stride = tile*(1-overlap).
    For grid=2: tile at [0, round(tile)] and [dim-round(tile), dim]].
    """
    den = grid - overlap * (grid - 1)
    tile_w, tile_h = w / den, h / den
    xb = sorted({int(round(tile_w)), w - int(round(tile_w))})
    yb = sorted({int(round(tile_h)), h - int(round(tile_h))})
    return xb, yb


def hits_tile_boundary(xyxy, xb, yb, tol=CLIP_TOL):
    """True if any box edge lies within tol px of an internal 2x2 tile boundary."""
    for v in (xyxy[0], xyxy[2]):
        if any(abs(v - b) <= tol for b in xb):
            return True
    for v in (xyxy[1], xyxy[3]):
        if any(abs(v - b) <= tol for b in yb):
            return True
    return False


def load_inputs():
    with open(LABELS_CSV, encoding="utf-8-sig", newline="") as f:
        rows = {r["contact_index"].strip(): r for r in csv.DictReader(f)}
    with open(V2_JSON, encoding="utf-8") as f:
        v2 = json.load(f)
    with open(TILED_JSON, encoding="utf-8") as f:
        tiled = json.load(f)
    v2_by = {x["contact_index"]: x for x in v2["per_image"]}
    return rows, v2, v2_by, tiled


def is_approx(row, pi):
    csv_approx = "approx" in (row.get("annotation_status") or "").lower()
    json_approx = bool(pi.get("approx"))
    return csv_approx or json_approx, csv_approx, json_approx


def build_merged(ci, row, pi, cfg, image, w, h):
    """Union V2 + full + tiles2x2 candidates, then greedy class-agnostic NMS0.5."""
    full_all = cfg["full"]["per_image_boxes"]
    t2_all = cfg["tiles2x2"]["per_image_boxes"]
    assert image in full_all and image in t2_all, f"{ci}: image missing from tiled probe"
    full_boxes = full_all[image]
    t2_boxes = t2_all[image]

    items = []
    for p in pi["proposals"]:
        x1, y1, x2, y2 = (float(v) for v in p["xyxy"])
        assert 0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h, f"{ci}: bad V2 box {p['box_id']}"
        items.append({
            "xyxy": [x1, y1, x2, y2], "conf": float(p["conf"]), "cls": p["cls"],
            "origin": "V2", "ref": f"V2#{int(p['box_id'])}",
            "tags": ["V2:" + s for s in p["sources"]], "prio": 0,
        })
    for i, b in enumerate(full_boxes, 1):
        x1, y1, x2, y2 = (float(v) for v in b["xyxy"])
        assert 0 <= x1 < x2 <= w + 0.01 and 0 <= y1 < y2 <= h + 0.01, f"{ci}: bad full box {i}"
        items.append({
            "xyxy": [x1, y1, x2, y2], "conf": float(b["conf"]), "cls": b["cls"],
            "origin": "tiled:full", "ref": f"full#{i}",
            "tags": ["tiled:full"], "prio": 1,
        })
    for i, b in enumerate(t2_boxes, 1):
        x1, y1, x2, y2 = (float(v) for v in b["xyxy"])
        assert 0 <= x1 < x2 <= w + 0.01 and 0 <= y1 < y2 <= h + 0.01, f"{ci}: bad tiles2x2 box {i}"
        items.append({
            "xyxy": [x1, y1, x2, y2], "conf": float(b["conf"]), "cls": b["cls"],
            "origin": "tiled:tiles2x2", "ref": f"2x2#{i}",
            "tags": ["tiled:tiles2x2"], "prio": 2,
        })

    # Greedy NMS, confidence desc, ties V2 < full < tiles2x2.
    items.sort(key=lambda it: (-it["conf"], it["prio"], it["ref"]))
    kept = []
    for it in items:
        overlaps = [(iou(it["xyxy"], k["xyxy"]), j) for j, k in enumerate(kept)]
        hit = [(v, j) for v, j in overlaps if v >= NMS_IOU - 1e-12]
        if hit:
            _, j = max(hit)          # fold into the most overlapping kept box
            kept[j]["members"].append(it)
        else:
            k = dict(it)
            k["members"] = [it]
            kept.append(k)

    xb, yb = tile_internal_bounds(w, h)
    merged = []
    for idx, k in enumerate(kept, 1):
        members = k["members"]           # rep first, then suppressed (conf desc)
        v2tags = []
        for m in members:
            if m["origin"] == "V2":
                for t in m["tags"]:
                    if t not in v2tags:
                        v2tags.append(t)
        has_full = any(m["origin"] == "tiled:full" for m in members)
        has_t2 = any(m["origin"] == "tiled:tiles2x2" for m in members)
        sources = list(v2tags)
        if has_full:
            sources.append("tiled:full")
        if has_t2:
            sources.append("tiled:tiles2x2")
        clip_refs = [
            m["ref"] for m in members
            if m["origin"] == "tiled:tiles2x2" and hits_tile_boundary(m["xyxy"], xb, yb)
        ]
        merged.append({
            "box_id": idx,
            "xyxy": [round(v, 2) for v in k["xyxy"]],
            "conf": round(k["conf"], 4),
            "cls": k["cls"],
            "sources": sources,
            "rep_ref": k["ref"],
            "members": [m["ref"] for m in members],
            "n_members": len(members),
            "has_v2": bool(v2tags),
            "has_tiled": has_full or has_t2,
            "v2_box_ids": [int(m["ref"].split("#")[1]) for m in members if m["origin"] == "V2"],
            "tile_clipped": bool(clip_refs),
            "clip_refs": clip_refs,
        })
    return merged, len(items)


def rects_overlap(a, b):
    """Inclusive overlap test for [x1, y1, x2, y2] integer rectangles."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def place_label(box_rect, placed, cell_x, cell_y):
    """Pick a 26x33 label anchor for one box.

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


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    assert len(CHOSEN) == 4 and len(set(CHOSEN)) == 4
    assert not (set(CHOSEN) & EXCLUDED_12), "chosen image is in the 12 excluded images"

    rows, v2, v2_by, tiled = load_inputs()
    cfg = tiled["summary"]["configs"]
    tc = tiled["summary"]["tiling_config"]
    assert tc["tile_overlap"] == TILE_OVERLAP
    assert float(tc["nms_iou"]) == 0.5
    assert float(v2["nms_iou"]) == NMS_IOU

    # confirmations are only used as an exclusion assertion; records include the
    # pending #36 entry, so this proves "not already confirmed / not in sheet04".
    with open(CONFIRM_JSON, encoding="utf-8") as f:
        conf = json.load(f)
    rec_keys = set((conf.get("records") or {}).keys())
    assert EXCLUDED_12 <= rec_keys, f"excluded ids missing from confirmations: {EXCLUDED_12 - rec_keys}"
    assert not (set(CHOSEN) & rec_keys), "chosen image already has a confirmation record"
    assert set(CHOSEN) <= set(rows) and set(CHOSEN) <= set(v2_by), "chosen id missing from CSV/V2"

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
        image_name = row["image_id"].strip() + ".jpeg"
        image_rel = row["image_path"].strip()
        gt_raw = (row.get("container_count_gt") or "").strip()
        assert gt_raw.isdigit(), f"{ci}: current CSV container_count_gt is not numeric: {gt_raw!r}"
        gt = int(gt_raw)
        approx, csv_approx, json_approx = is_approx(row, pi)
        assert csv_approx == json_approx, f"{ci}: approx flag CSV/JSON mismatch"
        assert (not approx) or ci == "#39", f"{ci}: chosen image is approx; only #39 allowed for strict<=10 sheet"
        assert pi["image"] == image_name, (ci, pi["image"], image_name)

        img_path = ROOT / image_rel
        assert img_path.exists(), img_path
        src = Image.open(img_path).convert("RGB")
        sw, sh = src.size
        assert (sw, sh) == (int(row["width"]), int(row["height"])), (ci, (sw, sh), row["width"], row["height"])
        assert (sw, sh) == (int(pi["width"]), int(pi["height"])), (ci, (sw, sh), pi["width"], pi["height"])

        n_v2 = len(pi["proposals"])
        assert n_v2 == int(pi["n_after_nms"]), f"{ci}: V2 n_after_nms mismatch"
        assert [int(p["box_id"]) for p in pi["proposals"]] == list(range(1, n_v2 + 1)), f"{ci}: V2 box ids not 1..n"
        n_full = len(cfg["full"]["per_image_boxes"][image_name])
        n_t2 = len(cfg["tiles2x2"]["per_image_boxes"][image_name])

        merged, n_pool = build_merged(ci, row, pi, cfg, image_name, sw, sh)
        n = len(merged)
        assert n > 0, f"{ci}: zero merged proposals"
        assert n == n_v2 + n_full + n_t2 - sum(m["n_members"] - 1 for m in merged), f"{ci}: member accounting broken"
        assert [m["box_id"] for m in merged] == list(range(1, n + 1))
        # every original candidate is in exactly one merged cluster
        all_members = [r for m in merged for r in m["members"]]
        all_expected = ([f"V2#{i}" for i in range(1, n_v2 + 1)]
                        + [f"full#{i}" for i in range(1, n_full + 1)]
                        + [f"2x2#{i}" for i in range(1, n_t2 + 1)])
        assert sorted(all_members) == sorted(all_expected) and len(all_members) == len(set(all_members)), f"{ci}: lost/duplicated member"
        # no two kept boxes may have IoU >= 0.5 (post-NMS invariant)
        for a in range(n):
            for b in range(a + 1, n):
                assert iou(merged[a]["xyxy"], merged[b]["xyxy"]) < NMS_IOU - 1e-9, f"{ci}: NMS invariant broken {a+1},{b+1}"
        # reported confidence is the representative's (non-increasing after merge because items were conf-sorted)
        for a in range(n - 1):
            assert merged[a]["conf"] >= merged[a + 1]["conf"], f"{ci}: merged conf order broken"

        col, rr = idx % 2, idx // 2
        cell_x, cell_y = col * CELL_W, rr * CELL_H
        draw.rectangle([cell_x + 1, cell_y + 1, cell_x + 818, cell_y + HEADER_H], fill=NAVY)

        # sheet05 header: "V2d #xx image 你标容器数=gt 候选框=n"
        display = os.path.splitext(image_name)[0]
        title = f"V2d {ci} {display}  你标容器数={gt}  候选框={n}"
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
        for m in merged:
            bx1, by1, bx2, by2 = m["xyxy"]
            x1 = ix + int(bx1 * s)
            y1 = iy + int(by1 * s)
            x2 = ix + int(bx2 * s)
            y2 = iy + int(by2 * s)
            x1 = max(ix, min(ix + nw - 1, x1))
            x2 = max(ix, min(ix + nw - 1, x2))
            y1 = max(iy, min(iy + nh - 1, y1))
            y2 = max(iy, min(iy + nh - 1, y2))
            assert x2 > x1 and y2 > y1, f"{ci} box {m['box_id']}: degenerate box"
            draw.rectangle([x1, y1, x2, y2], outline=GREEN, width=5)
            geom.append((m["box_id"], x1, y1, x2, y2))

        # labels on top; default = sheet03/04 top-left anchor; a colliding label
        # moves to another corner/adjacent free slot so #16's dense boxes stay readable.
        placed_labels = []
        for box_id, x1, y1, x2, y2 in geom:
            lx, ly, label_rect = place_label((x1, y1, x2, y2), placed_labels, cell_x, cell_y)
            draw.rectangle([lx, ly, lx + 25, ly + 32], fill=GREEN, outline=BG, width=1)
            draw.text((lx + 6, ly), str(box_id), font=label_font, fill=BG)
            placed_labels.append(label_rect)
        # labels must not overlap each other (readable numbering, md map)
        for a in range(len(placed_labels)):
            for b in range(a + 1, len(placed_labels)):
                assert not rects_overlap(placed_labels[a], placed_labels[b]), (
                    f"{ci}: label collision {a + 1}/{b + 1}")

        cat = {
            "v2_only": sum(1 for m in merged if m["has_v2"] and not m["has_tiled"]),
            "dual_source": sum(1 for m in merged if m["has_v2"] and m["has_tiled"]),
            "tiled_only": sum(1 for m in merged if m["has_tiled"] and not m["has_v2"]),
            "tile_clipped": sum(1 for m in merged if m["tile_clipped"]),
        }
        assert cat["v2_only"] + cat["dual_source"] == sum(1 for m in merged if m["has_v2"])
        assert cat["v2_only"] + cat["dual_source"] + cat["tiled_only"] == n
        summary.append({
            "slot": ["TL", "TR", "BL", "BR"][idx],
            "contact_index": ci,
            "image": image_name,
            "status": row.get("annotation_status"),
            "csv_gtC": gt,
            "json_gtC": pi.get("gtC"),
            "approx": approx,
            "width": sw,
            "height": sh,
            "n_v2": n_v2,
            "n_full": n_full,
            "n_tiles2x2": n_t2,
            "n_pool": n_pool,
            "n_merged": n,
            "union_added_vs_v2": n - n_v2,
            "categories": cat,
            "title": title,
            "title_px": round(tw, 1),
            "image_rect": [ix, iy, nw, nh],
            "boxes": merged,
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT, format="PNG")

    # verify: reopen, RGB, exact size, non-empty
    chk = Image.open(OUT)
    chk.verify()
    chk2 = Image.open(OUT).convert("RGB")
    assert chk2.size == (CANVAS_W, CANVAS_H)
    assert OUT.stat().st_size > 100_000
    print(json.dumps({
        "out": str(OUT), "size": chk2.size, "bytes": OUT.stat().st_size,
        "nms_iou": NMS_IOU, "reading_order": ["TL", "TR", "BL", "BR"],
        "chosen": CHOSEN, "excluded_12": sorted(EXCLUDED_12),
        "total_merged": sum(x["n_merged"] for x in summary),
        "per_image": summary,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

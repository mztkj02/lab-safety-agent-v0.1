#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Render reports/fusion/a3_bbox_mini_sheet_04.png (V2c, 4 images, zero API).

Reads (read-only):
  reports/fusion/a3_bbox_proposals_v2.json   -- V2 proposal pool (COCO n/s/m/l + YW l/m, NMS0.5)
  reports/fusion/a3_labeling_filled.csv      -- current container_count_gt (the only GT source for this sheet)
  reports/fusion/a3_bbox_human_confirmations.json -- only to assert chosen images are not already confirmed
  data/real_ehs_curated/*.jpeg               -- original images (read-only)

Writes (only):
  reports/fusion/a3_bbox_mini_sheet_04.png   -- 1640x1360 2x2 contact sheet, same style as sheet03

Zero API / training / blind / default changes. Does not touch CSV/JSON/existing sheets.
Style mirrors a3_bbox_mini_sheet_03.png:
  bg #111111; 2px #888888 frame; navy #112233 header (1..818 x 1..52 per cell);
  image fitted into 804x610, pasted at cell_x+(820-w)//2, cell_y+54+(626-h)//2;
  header font msyh.ttc 22 px white at (cell_x+10, cell_y+12);
  green #00FF9D boxes width 5; label = 26x33 green block with 1px #111111 outline,
  dark msyh 22 digit at (label_x+6, label_y), clamped inside the box when box is tiny.
Box coords use one uniform scale s=min(804/src_w, 610/src_h), int() truncation, like sheet03.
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
OUT = FUSION / "a3_bbox_mini_sheet_04.png"
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

# Reading order TL -> TR -> BL -> BR. All numeric, non-approx, props>0, not in the 8 confirmed.
CHOSEN = ["#25", "#37", "#36", "#22"]
CONFIRMED_8 = {"#14", "#19", "#28", "#42", "#18", "#34", "#41", "#45"}

CANVAS_W, CANVAS_H = 1640, 1360
CELL_W, CELL_H = 820, 680
BG = (17, 17, 17)
NAVY = (17, 34, 51)
GRAY = (136, 136, 136)
WHITE = (255, 255, 255)
GREEN = (0, 255, 157)
MAX_IMG_W, MAX_IMG_H = 804, 610
HEADER_H = 52
BODY_TOP = 54          # images start at local y=54 (top margin inside 626px body)
BODY_H = 626


def load_rows():
    with open(LABELS_CSV, encoding="utf-8-sig", newline="") as f:
        rows = {r["contact_index"].strip(): r for r in csv.DictReader(f)}
    with open(V2_JSON, encoding="utf-8") as f:
        v2 = json.load(f)
    v2_by = {x["contact_index"]: x for x in v2["per_image"]}
    return rows, v2_by, v2


def is_approx(row, pi):
    csv_approx = "approx" in (row.get("annotation_status") or "").lower()
    json_approx = bool(pi.get("approx"))
    return csv_approx or json_approx, csv_approx, json_approx


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    assert len(CHOSEN) == 4 and len(set(CHOSEN)) == 4
    assert not (set(CHOSEN) & CONFIRMED_8)
    assert not (set(CHOSEN) & set(CONFIRMED_8))

    rows, v2_by, v2 = load_rows()
    confirmed = set()
    if CONFIRM_JSON.exists():
        conf = json.load(open(CONFIRM_JSON, encoding="utf-8"))
        confirmed = {k for k in (conf.get("records") or {}).keys()}
    assert not (set(CHOSEN) & confirmed), "chosen image already confirmed"
    assert set(CHOSEN) <= set(rows) and set(CHOSEN) <= set(v2_by), "chosen id missing from CSV/V2"
    assert v2["sources"] == ["coco(n/s/m/l)", "yw_l lab_terms", "yw_l broad_bottle", "yw_m lab_terms", "yw_m broad_bottle"]

    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), BG)
    draw = ImageDraw.Draw(canvas)

    # frame + grid separators (sheet03 geometry), headers painted afterwards
    draw.rectangle([0, 0, CANVAS_W - 1, CANVAS_H - 1], outline=GRAY, width=2)
    draw.rectangle([818, 0, 821, CANVAS_H - 1], fill=GRAY)
    draw.rectangle([0, 678, CANVAS_W - 1, 680], fill=GRAY)

    title_font = ImageFont.truetype(FONT_PATH, 22)
    label_font = ImageFont.truetype(FONT_PATH, 22)

    summary = []
    for idx, ci in enumerate(CHOSEN):
        row = rows[ci]
        pi = v2_by[ci]
        image_name = row["image_id"].strip()
        image_rel = row["image_path"].strip()
        gt_raw = (row.get("container_count_gt") or "").strip()
        assert gt_raw.isdigit(), f"{ci}: current CSV container_count_gt is not numeric: {gt_raw!r}"
        gt = int(gt_raw)
        proposals = pi.get("proposals") or []
        n = len(proposals)
        assert n > 0, f"{ci}: zero proposals"
        assert n == int(pi["n_after_nms"]), f"{ci}: n_after_nms mismatch"
        assert [int(p["box_id"]) for p in proposals] == list(range(1, n + 1)), f"{ci}: box ids not 1..n"
        approx, csv_approx, json_approx = is_approx(row, pi)
        assert csv_approx == json_approx, f"{ci}: approx flag CSV/JSON mismatch"

        img_path = ROOT / image_rel
        assert img_path.exists(), img_path
        src = Image.open(img_path).convert("RGB")
        sw, sh = src.size
        assert (sw, sh) == (int(pi["width"]), int(pi["height"])), (ci, (sw, sh), pi["width"], pi["height"])

        col, rr = idx % 2, idx // 2
        cell_x, cell_y = col * CELL_W, rr * CELL_H
        # header navy block, 1px inset from cell edges (overwrites gray separators there)
        draw.rectangle([cell_x + 1, cell_y + 1, cell_x + 818, cell_y + HEADER_H], fill=NAVY)

        # sheet04 header: "V2c #xx image 你标容器数=gt 候选框=n"; full stem (no .jpeg) fits for all 4.
        display = os.path.splitext(image_name)[0]
        title = f"V2c {ci} {display}  你标容器数={gt}  候选框={n}"
        if approx:
            title += "  ≈近似"
        tw = draw.textlength(title, font=title_font)
        assert cell_x + 10 + tw <= cell_x + 817, f"{ci}: header overflow {tw:.1f}px"
        draw.text((cell_x + 10, cell_y + 12), title, font=title_font, fill=WHITE)

        # fit image into 804x610 with one uniform scale; truncate like sheet03
        s = min(MAX_IMG_W / sw, MAX_IMG_H / sh)
        nw, nh = int(sw * s), int(sh * s)
        assert 1 <= nw <= MAX_IMG_W and 1 <= nh <= MAX_IMG_H
        resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
        ix = cell_x + (CELL_W - nw) // 2
        iy = cell_y + BODY_TOP + (BODY_H - nh) // 2
        # do not let image overwrite header/separators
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
            # clip to image extent
            x1 = max(ix, min(ix + nw - 1, x1))
            x2 = max(ix, min(ix + nw - 1, x2))
            y1 = max(iy, min(iy + nh - 1, y1))
            y2 = max(iy, min(iy + nh - 1, y2))
            assert x2 > x1 and y2 > y1, f"{ci} box {p['box_id']}: degenerate box"
            draw.rectangle([x1, y1, x2, y2], outline=GREEN, width=5)
            geom.append((int(p["box_id"]), x1, y1, x2, y2))

        # labels on top; clamp label block inside the box span when the box is tiny (as in sheet03)
        for box_id, x1, y1, x2, y2 in geom:
            lx = min(x1, x2 - 25)
            ly = min(y1, y2 - 32)
            # label outer 26x33 at (lx,ly): interior green 24x31 due to 1px dark outline
            draw.rectangle([lx, ly, lx + 25, ly + 32], fill=GREEN, outline=BG, width=1)
            draw.text((lx + 6, ly), str(box_id), font=label_font, fill=BG)

        summary.append({
            "slot": ["TL", "TR", "BL", "BR"][idx],
            "contact_index": ci,
            "image": image_name,
            "csv_gtC": gt,
            "json_gtC": pi.get("gtC"),
            "n_after_nms": int(pi["n_after_nms"]),
            "props": n,
            "approx": approx,
            "title": title,
            "title_px": round(tw, 1),
            "image_rect": [ix, iy, nw, nh],
            "boxes_px": [{"box_id": b, "rect": [a, c, d, e], "cls": p["cls"], "conf": p["conf"], "sources": p["sources"]}
                         for (b, a, c, d, e), p in zip(geom, proposals)],
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT, format="PNG")

    # verify: reopen, RGB, exact size, non-empty
    chk = Image.open(OUT)
    chk.verify()
    chk2 = Image.open(OUT).convert("RGB")
    assert chk2.size == (CANVAS_W, CANVAS_H)
    assert OUT.stat().st_size > 100_000
    print(json.dumps({"out": str(OUT), "size": chk2.size, "bytes": OUT.stat().st_size, "per_image": summary},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

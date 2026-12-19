#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""10 low/unclear missing-box human-confirmation contact sheet (task-138, r761; zero API).

Fixed A1..A10 IDs (from user_decisions_r761.md decision 5 / task-138):
  A1  #41 AI-M1   A2  #37 AI-M3   A3  #37 AI-M4   A4  #40 AI-M1   A5  #40 AI-M2
  A6  #01 AI-M4   A7  #01 AI-M6   A8  #39 AI-M5   A9  #17 AI-M1   A10 #17 AI-M5

Reads (read-only):
  reports/fusion/a3_object_gt_v3_ai_boxes.json      original AI boxes (per_image[].missing_boxes_ai)
  reports/fusion/kimi_missing_bbox_lowconf_review_r755.json   Kimi AI second-pass review (reference only)
  data/real_ehs_curated/<image>                     originals for crops

Writes (only these four files):
  reports/fusion/missing_lowconf_review_sheet_r761.png   one contact sheet, 2 cols x 5 rows
  reports/fusion/missing_lowconf_review_sheet_r761.md    manifest + reply template + separate AI second-pass section
  reports/fusion/missing_lowconf_review_sheet_r761.json  machine-readable manifest
  scripts/make_missing_lowconf_review_sheet_r761.py      this script

Rules honored:
  * PNG shows ONLY the original image crop, the original AI box in bright green, A-id,
    contact index and original box id (+ original low/med confidence & unclear certainty).
    NO AI second-pass keep/remove/adjust/uncertain advice is drawn into the PNG.
  * AI second-pass advice lives only in a clearly separated `ai_second_pass_reference`
    section of the JSON/MD, marked not-human-GT and not-in-PNG.
  * Zero API, zero model inference. No GT / v3 / CSV / default / blind / gold file is modified.
  * Crops are padded; the whole original box lies inside the crop; boxes respect image borders.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
IMG_DIR = ROOT / "data" / "real_ehs_curated"

V3_JSON = FUSION / "a3_object_gt_v3_ai_boxes.json"
REVIEW_JSON = FUSION / "kimi_missing_bbox_lowconf_review_r755.json"
OUT_PNG = FUSION / "missing_lowconf_review_sheet_r761.png"
OUT_MD = FUSION / "missing_lowconf_review_sheet_r761.md"
OUT_JSON = FUSION / "missing_lowconf_review_sheet_r761.json"

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

# Fixed mapping, in reading order (2 cols x 5 rows): row-major, left-to-right.
A_ORDER = [
    ("A1", "#41", "AI-M1"),
    ("A2", "#37", "AI-M3"),
    ("A3", "#37", "AI-M4"),
    ("A4", "#40", "AI-M1"),
    ("A5", "#40", "AI-M2"),
    ("A6", "#01", "AI-M4"),
    ("A7", "#01", "AI-M6"),
    ("A8", "#39", "AI-M5"),
    ("A9", "#17", "AI-M1"),
    ("A10", "#17", "AI-M5"),
]

# ---- layout ---------------------------------------------------------------
CANVAS_W = 2000
MARGIN_X = 24
COL_GAP = 24
CELL_W = (CANVAS_W - 2 * MARGIN_X - COL_GAP) // 2  # 964
ROW_GAP = 18
HEADER_H = 68
REGION_W = 940          # visible crop region inside a cell
REGION_H = 560
CELL_BOTTOM_PAD = 20
CELL_H = HEADER_H + REGION_H + CELL_BOTTOM_PAD  # 648
TOP_H = 212
FOOTER_H = 156
ROWS, COLS = 5, 2
CANVAS_H = TOP_H + ROWS * CELL_H + (ROWS - 1) * ROW_GAP + FOOTER_H

# ---- style ------------------------------------------------------------------
BG = (13, 17, 21)
CELL_BG = (25, 31, 38)
CELL_BORDER = (52, 63, 74)
REGION_BG = (7, 9, 11)
GREEN = (0, 255, 102)       # bright neon green = to-be-confirmed original AI box
WHITE = (245, 248, 250)
TEXT = (232, 238, 244)
MUTED = (154, 166, 178)
DIM = (118, 130, 142)
AMBER = (255, 206, 84)
BLACK = (0, 0, 0)

# ---- crop rules --------------------------------------------------------------
MIN_PAD = 48                # original px, minimum context around a box
PAD_FRACTION = 0.45         # of the longer box side
MIN_CROP_SIDE = 200         # original px, target minimum context crop side (clipped to image)
MIN_SCREEN_MARGIN = 6       # px on the final sheet, unless the crop is pinned to an image border

CERTAINTY_ZH = {"unclear": "不确定", "yes": "是", "no": "否"}
CONF_ZH = {"low": "低", "med": "中", "medium": "中", "high": "高"}
DECISION_ZH = {"keep": "建议保留", "remove": "建议删除", "adjust": "建议调整", "uncertain": "不确定/待定"}

# Text drawn on the PNG is collected here and checked to contain no AI advice.
DRAWN_TEXTS: list[str] = []


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def text_wh(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    l, t, r, b = draw.textbbox((0, 0), text, font=font)
    return int(math.ceil(r - l)), int(math.ceil(b - t))


def draw_text(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str,
              font: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> float:
    DRAWN_TEXTS.append(text)
    draw.text(xy, text, font=font, fill=fill)
    return draw.textlength(text, font=font)


def draw_center_text(draw: ImageDraw.ImageDraw, rect: tuple[int, int, int, int], text: str,
                     font: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> None:
    DRAWN_TEXTS.append(text)
    l, t, r, b = draw.textbbox((0, 0), text, font=font)
    x = rect[0] + (rect[2] - rect[0] - (r - l)) / 2 - l
    y = rect[1] + (rect[3] - rect[1] - (b - t)) / 2 - t
    draw.text((x, y), text, font=font, fill=fill)


def draw_right_text(draw: ImageDraw.ImageDraw, right_x: float, y: float, text: str,
                    font: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> float:
    DRAWN_TEXTS.append(text)
    w = draw.textlength(text, font=font)
    draw.text((right_x - w, y), text, font=font, fill=fill)
    return w


# --------------------------------------------------------------------------- #
# data
# --------------------------------------------------------------------------- #
def load_inputs():
    v3 = json.loads(V3_JSON.read_text(encoding="utf-8"))
    rev = json.loads(REVIEW_JSON.read_text(encoding="utf-8"))
    per_image = {p["contact_index"]: p for p in v3["per_image"]}
    reviews = {(r["contact_index"], r["box_id"]): r for r in rev["reviews"]}
    assert rev["reviewed_box_count"] == 10 and len(rev["reviews"]) == 10, len(rev["reviews"])

    # All 10 needs-human-review boxes across v3 per_image must be exactly the fixed mapping.
    flagged = []
    for ci in ("#41", "#37", "#40", "#01", "#39", "#17"):
        for m in per_image[ci]["missing_boxes_ai"]:
            if m.get("needs_human_or_independent_review") is True:
                flagged.append((ci, m["box_id"]))
    assert flagged == [(ci, bid) for _, ci, bid in A_ORDER], (flagged, A_ORDER)
    assert len(v3["needs_human_review_boxes"]) == 10

    items = []
    for a_id, ci, bid in A_ORDER:
        assert (ci, bid) in reviews, (a_id, ci, bid)
        rec = reviews[(ci, bid)]
        pinfo = per_image[ci]
        m = next(x for x in pinfo["missing_boxes_ai"] if x["box_id"] == bid)
        assert rec["image"] == pinfo["image"], (a_id, rec["image"], pinfo["image"])
        bbox = [float(v) for v in m["xyxy"]]
        assert bbox == [float(v) for v in rec["original_bbox_xyxy"]], (a_id, bbox, rec["original_bbox_xyxy"])
        assert m["confidence"] == rec["original_confidence"], a_id
        assert m["container_certainty"] == rec["original_certainty"], a_id
        assert m["needs_human_or_independent_review"] is True, a_id
        img_path = ROOT / "data" / "real_ehs_curated" / pinfo["image"]
        assert img_path.exists(), img_path
        with Image.open(img_path) as im:
            ow, oh = im.size
        assert (ow, oh) == (pinfo["width"], pinfo["height"]), (a_id, (ow, oh), pinfo)
        items.append({
            "a_id": a_id,
            "contact_index": ci,
            "box_id": bid,
            "image": pinfo["image"],
            "image_path": "data/real_ehs_curated/" + pinfo["image"],
            "original_bbox_xyxy": bbox,
            "original_confidence": m["confidence"],
            "original_certainty": m["container_certainty"],
            "original_dimensions": {"width": ow, "height": oh},
            "v3_description": m["description"],
            "v3_type": m["type"],
            "origin": m["origin"],
            "source_route": m["source_route"],
            "is_ai_estimate_not_human_gt": True,
        })
    return v3, rev, items


# --------------------------------------------------------------------------- #
# geometry
# --------------------------------------------------------------------------- #
def compute_crop(bbox, img_w, img_h):
    """Padded crop that fully contains the box, centred on it, clipped to the image.

    Target crop side = max(box side + 2*pad, MIN_CROP_SIDE), with pad = max(MIN_PAD,
    ceil(PAD_FRACTION * longer box side)). If the target side fits in the image the
    interval is centred on the box centre and shifted inside the image; otherwise the
    full image side is used. Returns integer pixel crop [x1, y1, x2, y2] (x2/y2 exclusive,
    PIL crop convention) plus diagnostics.
    """
    x1, y1, x2, y2 = [float(v) for v in bbox]
    # Original bbox values are integral in this dataset; keep exact float bounds for checks.
    assert x1 == int(x1) and y1 == int(y1) and x2 == int(x2) and y2 == int(y2), bbox
    bx1, by1, bx2, by2 = int(x1), int(y1), int(x2), int(y2)
    bw, bh = bx2 - bx1, by2 - by1
    assert bw > 0 and bh > 0
    pad = max(MIN_PAD, int(math.ceil(PAD_FRACTION * max(bw, bh))))

    def axis_interval(b1, b2, image_side):
        target = max((b2 - b1) + 2 * pad, MIN_CROP_SIDE)
        length = min(target, image_side)
        centre = (b1 + b2) / 2.0
        start = int(round(centre - length / 2.0))
        start = max(0, min(image_side - length, start))
        return start, start + length

    cx1, cx2 = axis_interval(bx1, bx2, img_w)
    cy1, cy2 = axis_interval(by1, by2, img_h)
    # Whole original box must lie inside the crop.
    assert cx1 <= bx1 and bx2 <= cx2 and cy1 <= by1 and by2 <= cy2, (bbox, (cx1, cy1, cx2, cy2))
    assert 0 <= cx1 < cx2 <= img_w and 0 <= cy1 < cy2 <= img_h
    margins = {"left": bx1 - cx1, "top": by1 - cy1, "right": cx2 - bx2, "bottom": cy2 - by2}
    pinned = {
        "left": cx1 == 0,
        "top": cy1 == 0,
        "right": cx2 == img_w,
        "bottom": cy2 == img_h,
    }
    return {
        "crop_xyxy": [cx1, cy1, cx2, cy2],
        "crop_wh": [cx2 - cx1, cy2 - cy1],
        "box_px_wh": [bw, bh],
        "pad_target_px": pad,
        "margins_px_original": margins,
        "crop_pinned_to_image_edge": pinned,
        "clipped_to_image_edge": [k for k, v in pinned.items() if v],
    }


def layout_item(item, row, col):
    """Compute crop and final screen coordinates for one cell."""
    img_w = item["original_dimensions"]["width"]
    img_h = item["original_dimensions"]["height"]
    geo = compute_crop(item["original_bbox_xyxy"], img_w, img_h)
    cx1, cy1, cx2, cy2 = geo["crop_xyxy"]
    cw, ch = geo["crop_wh"]
    cell_x = MARGIN_X + col * (CELL_W + COL_GAP)
    cell_y = TOP_H + row * (CELL_H + ROW_GAP)
    region_x = cell_x + (CELL_W - REGION_W) // 2
    region_y = cell_y + HEADER_H
    scale = min(REGION_W / cw, REGION_H / ch)
    dw = int(round(cw * scale))
    dh = int(round(ch * scale))
    assert 1 <= dw <= REGION_W and 1 <= dh <= REGION_H, (dw, dh)
    ix = region_x + (REGION_W - dw) // 2
    iy = region_y + (REGION_H - dh) // 2

    def to_screen(x, y):
        return ix + (x - cx1) * scale, iy + (y - cy1) * scale

    bx1, by1, bx2, by2 = item["original_bbox_xyxy"]
    sx1f, sy1f = to_screen(bx1, by1)
    sx2f, sy2f = to_screen(bx2, by2)
    sx1, sy1, sx2, sy2 = int(round(sx1f)), int(round(sy1f)), int(round(sx2f)), int(round(sy2f))
    assert ix <= sx1 < sx2 <= ix + dw - 1, (item["a_id"], (sx1, sx2), (ix, ix + dw))
    assert iy <= sy1 < sy2 <= iy + dh - 1, (item["a_id"], (sy1, sy2), (iy, iy + dh))
    # Margins on screen: >= MIN_SCREEN_MARGIN unless that side is pinned to an image border.
    screen_margins = {
        "left": sx1 - ix, "top": sy1 - iy,
        "right": (ix + dw - 1) - sx2, "bottom": (iy + dh - 1) - sy2,
    }
    for side, m in screen_margins.items():
        if geo["crop_pinned_to_image_edge"][side]:
            continue
        assert m >= MIN_SCREEN_MARGIN, (item["a_id"], side, m, screen_margins, geo)

    item.update(geo)
    item.update({
        "cell_rect": [cell_x, cell_y, cell_x + CELL_W, cell_y + CELL_H],
        "region_rect": [region_x, region_y, region_x + REGION_W, region_y + REGION_H],
        "display_rect": [ix, iy, dw, dh],
        "display_scale": round(scale, 6),
        "box_display_xyxy": [sx1, sy1, sx2, sy2],
        "box_display_wh": [sx2 - sx1, sy2 - sy1],
        "margins_px_final": screen_margins,
    })
    return item


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #
def render_sheet(items, generated_at):
    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), BG)
    draw = ImageDraw.Draw(canvas)

    f_title = _font(FONT_BOLD, 50)
    f_pill = _font(FONT_BOLD, 31)
    f_line2 = _font(FONT_REG, 31)
    f_legend = _font(FONT_REG, 26)
    f_legend_r = _font(FONT_REG, 24)
    f_a = _font(FONT_BOLD, 34)
    f_cell_title = _font(FONT_BOLD, 28)
    f_cell_meta = _font(FONT_REG, 22)
    f_foot1 = _font(FONT_BOLD, 30)
    f_foot2 = _font(FONT_REG, 24)
    f_foot3 = _font(FONT_REG, 21)

    # ---------------------------- top header ---------------------------------
    x = 40
    y = 26
    title = "请确认：这些框是不是独立容器？"
    tw = draw_text(draw, (x, y), title, f_title, WHITE)
    # amber warning pill on the right of the title
    pill_text = "只是候选框确认，不是风险验收"
    pw, ph = text_wh(draw, pill_text, f_pill)
    pill = (int(x + tw + 44), 28, int(x + tw + 44 + pw + 44), 28 + ph + 24)
    assert pill[2] <= CANVAS_W - 40, ("pill overflow", pill)
    draw.rounded_rectangle(pill, radius=14, fill=(58, 43, 8), outline=AMBER, width=3)
    draw_center_text(draw, pill, pill_text, f_pill, AMBER)

    line2 = "回复：保留 / 删除 / 调整（A1留…）；调整请写新坐标 x1,y1,x2,y2（原图像素）"
    l2w = draw_text(draw, (40, 98), line2, f_line2, TEXT)
    assert 40 + l2w <= CANVAS_W - 40, ("line2 overflow", l2w)

    # legend line
    ly = 154
    draw.rounded_rectangle([40, ly + 1, 98, ly + 29], radius=4, fill=GREEN)
    draw.rectangle([44, ly + 5, 94, ly + 25], fill=(20, 30, 25))
    draw.rectangle([46, ly + 7, 92, ly + 23], fill=GREEN)
    legend = "亮绿框 = 待确认的原始AI候选框（仅作定位，不代表已确认）"
    lw = draw_text(draw, (112, ly + 1), legend, f_legend, TEXT)
    legend_right = "A1–A10 = 回复编号 · 每格为原图局部放大"
    rw = draw_right_text(draw, CANVAS_W - 40, ly + 3, legend_right, f_legend_r, MUTED)
    assert 112 + lw + 30 <= CANVAS_W - 40 - rw, ("legend line overflow", lw, rw)
    # subtle divider
    draw.line([(40, 197), (CANVAS_W - 40, 197)], fill=(45, 55, 66), width=2)

    # ---------------------------- cells ---------------------------------------
    layout_meta = []
    for idx, item in enumerate(items):
        row, col = idx // COLS, idx % COLS
        assert row == idx // 2 and col == idx % 2
        item = layout_item(item, row, col)
        cell_x, cell_y, cell_x2, cell_y2 = item["cell_rect"]
        # cell card
        draw.rounded_rectangle([cell_x, cell_y, cell_x2 - 1, cell_y2 - 1], radius=16,
                               fill=CELL_BG, outline=CELL_BORDER, width=2)

        # ---- cell header: A badge + contact index + original box id + original meta
        badge = (cell_x + 16, cell_y + 12, cell_x + 16 + 84, cell_y + 12 + 44)
        draw.rounded_rectangle(badge, radius=10, fill=GREEN)
        draw_center_text(draw, badge, item["a_id"], f_a, BLACK)
        head = "%s · 原框 %s" % (item["contact_index"], item["box_id"])
        hx = badge[2] + 18
        hw = draw_text(draw, (hx, cell_y + 16), head, f_cell_title, WHITE)
        meta = "原置信 %s · 确定性 %s" % (
            CONF_ZH.get(item["original_confidence"], item["original_confidence"]),
            CERTAINTY_ZH.get(item["original_certainty"], item["original_certainty"]),
        )
        mw = draw.textlength(meta, font=f_cell_meta)
        DRAWN_TEXTS.append(meta)
        mx = cell_x2 - 18 - mw
        assert hx + hw + 16 <= mx, (item["a_id"], "cell header overflow", hx + hw, mx)
        draw.text((mx, cell_y + 20), meta, font=f_cell_meta, fill=MUTED)

        # ---- image region
        rx, ry, rx2, ry2 = item["region_rect"]
        draw.rectangle([rx, ry, rx2 - 1, ry2 - 1], fill=REGION_BG)
        img_path = ROOT / item["image_path"]
        src = Image.open(img_path).convert("RGB")
        cx1, cy1, cx2, cy2 = item["crop_xyxy"]
        crop = src.crop((cx1, cy1, cx2, cy2))
        assert crop.size == tuple(item["crop_wh"]), (crop.size, item["crop_wh"])
        ix, iy, dw, dh = item["display_rect"]
        resized = crop.resize((dw, dh), Image.Resampling.LANCZOS)
        canvas.paste(resized, (ix, iy))

        # ---- original box: dark halo + bright neon green outline (drawn last, on top)
        sx1, sy1, sx2, sy2 = item["box_display_xyxy"]
        # halo: 3px outside the boundary, 7px inside (width=10 on a 3px-expanded rect)
        draw.rectangle([sx1 - 3, sy1 - 3, sx2 + 3, sy2 + 3], outline=BLACK, width=10)
        # bright outline: ~1px outside, 3px inside (width=4 on a 1px-expanded rect)
        draw.rectangle([sx1 - 1, sy1 - 1, sx2 + 1, sy2 + 1], outline=GREEN, width=4)
        layout_meta.append({"a_id": item["a_id"], "box_display_xyxy": item["box_display_xyxy"],
                            "display_rect": item["display_rect"], "badge_rect": list(badge)})

    # ---------------------------- footer --------------------------------------
    fy = TOP_H + ROWS * CELL_H + (ROWS - 1) * ROW_GAP + 8
    draw.line([(40, fy), (CANVAS_W - 40, fy)], fill=(45, 55, 66), width=2)
    foot1 = "回复格式：A1__；A2__；…；A10__（填 留 / 删 / 调）· 调整请写新坐标 x1,y1,x2,y2（原图像素）"
    fw = draw_text(draw, (40, fy + 14), foot1, f_foot1, AMBER)
    assert 40 + fw <= CANVAS_W - 40, ("footer line 1 overflow", fw)
    foot2 = "可补充一句说明，例如“A3 是独立容器 / 不是独立容器”。回复仅用于候选框人工确认；不直接改 GT，也不是风险验收。"
    fw2 = draw_text(draw, (40, fy + 62), foot2, f_foot2, TEXT)
    assert 40 + fw2 <= CANVAS_W - 40, ("footer line 2 overflow", fw2)
    foot3 = "生成 %s · 零 API · 原图 data/real_ehs_curated/ · 完整坐标/尺寸见 missing_lowconf_review_sheet_r761.md / .json（本图仅含原图定位与原始置信信息）" % generated_at
    fw3 = draw_text(draw, (40, fy + 104), foot3, f_foot3, DIM)
    assert 40 + fw3 <= CANVAS_W - 40, ("footer line 3 overflow", fw3)
    assert fy + 104 + 24 <= CANVAS_H, ("footer exceeds canvas", fy, CANVAS_H)

    # Safety: no AI second-pass verdict words anywhere in drawn PNG text.
    forbidden = ("建议", "保留意见", "remove", "keep", "adjust", "uncertain", "二轮", "Kimi", "review_decision")
    for t in DRAWN_TEXTS:
        for bad in forbidden:
            assert bad not in t, ("AI advice leaked into PNG text", bad, t)
    # The phrase "保留/删除/调整" is the user's reply vocabulary, not AI advice. Make sure
    # no specific A-id appears next to a filled-in verdict in the drawn text.
    for t in DRAWN_TEXTS:
        for a_id, _, _ in A_ORDER:
            for verdict in ("留", "删", "调"):
                assert not any(seg.startswith(a_id + verdict) for seg in t.replace("；", " ").replace("：", " ").split()), (
                    "pre-filled verdict in PNG", a_id, verdict, t)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT_PNG, format="PNG", optimize=True)
    return layout_meta


# --------------------------------------------------------------------------- #
# post-render verification
# --------------------------------------------------------------------------- #
def verify_png(items, layout_meta):
    with Image.open(OUT_PNG) as im:
        im.verify()
    chk = Image.open(OUT_PNG).convert("RGB")
    assert chk.size == (CANVAS_W, CANVAS_H), chk.size
    size_bytes = OUT_PNG.stat().st_size
    assert size_bytes < 100 * 1024 * 1024, size_bytes
    px = chk.load()
    per_cell = []
    for item, lm in zip(items, layout_meta):
        assert item["a_id"] == lm["a_id"]
        sx1, sy1, sx2, sy2 = lm["box_display_xyxy"]
        # Count exact GREEN pixels on the box's four edges (2px band inside each edge).
        hits = 0
        for x in range(sx1, sx2 + 1):
            for yy in range(sy1, min(sy2, sy1 + 4) + 1):
                if 0 <= x < CANVAS_W and 0 <= yy < CANVAS_H and px[x, yy] == GREEN:
                    hits += 1
            for yy in range(max(sy1, sy2 - 3), sy2 + 1):
                if 0 <= x < CANVAS_W and 0 <= yy < CANVAS_H and px[x, yy] == GREEN:
                    hits += 1
        for y in range(sy1, sy2 + 1):
            for xx in range(sx1, min(sx2, sx1 + 4) + 1):
                if 0 <= xx < CANVAS_W and 0 <= y < CANVAS_H and px[xx, y] == GREEN:
                    hits += 1
            for xx in range(max(sx1, sx2 - 3), sx2 + 1):
                if 0 <= xx < CANVAS_W and 0 <= y < CANVAS_H and px[xx, y] == GREEN:
                    hits += 1
        # top edge at the image border is still painted inside the box bounds; require a
        # visible outline on all four sides.
        min_edge = min(sx2 - sx1, sy2 - sy1) + 1
        assert hits >= max(40, 2 * min_edge), (item["a_id"], "outline green hits too low", hits)
        # Badge block must be green (A-id is visible in the cell header).
        bx1, by1, bx2, by2 = lm["badge_rect"]
        badge_green = sum(1 for y in range(by1, by2 + 1) for x in range(bx1, bx2 + 1)
                          if 0 <= x < CANVAS_W and 0 <= y < CANVAS_H and px[x, y] == GREEN)
        assert badge_green >= 800, (item["a_id"], "badge green px", badge_green)
        # Crop region should contain real photo pixels (not blank), and no photo pixels may
        # cover the header/footer background: check display rect is inside region rect.
        ix, iy, dw, dh = lm["display_rect"]
        rx, ry, rx2, ry2 = item["region_rect"]
        assert rx <= ix and ix + dw <= rx2 and ry <= iy and iy + dh <= ry2, (item["a_id"], "display outside region")
        per_cell.append({
            "a_id": item["a_id"],
            "box_outline_green_px_in_2px_band": hits,
            "badge_green_px": badge_green,
        })
    ver = {
        "reopened_ok": True,
        "png_size": [CANVAS_W, CANVAS_H],
        "png_bytes": size_bytes,
        "png_mode": "RGB",
        "under_100MB": size_bytes < 100 * 1024 * 1024,
        "width_le_2000": CANVAS_W <= 2000,
        "per_cell": per_cell,
    }
    return ver


# --------------------------------------------------------------------------- #
# markdown
# --------------------------------------------------------------------------- #
def fmt_xy(xy):
    return "[" + ", ".join(str(int(v)) if float(v).is_integer() else ("%.1f" % v) for v in xy) + "]"


def build_md(items, rev, ver, generated_at):
    L = []
    A = L.append
    A("# missing_lowconf_review_sheet_r761 — 10 个 low/unclear missing 候选框人工确认清单")
    A("")
    A("> 生成：%s · task-138 · r761 用户决策⑤ · 零 API、无模型推理、未改 GT/v3/CSV/default/blind/gold。" % generated_at)
    A("> 图：`reports/fusion/missing_lowconf_review_sheet_r761.png`（%d×%d，2 列 × 5 行，%.2f MB）；"
      "机器清单：`reports/fusion/missing_lowconf_review_sheet_r761.json`；复现脚本：`scripts/make_missing_lowconf_review_sheet_r761.py`。"
      % (ver["png_size"][0], ver["png_size"][1], ver["png_bytes"] / 1024 / 1024))
    A("")
    A("**用途**：用户愿意人工确认这 10 个 low/unclear missing 候选框（`a3_object_gt_v3_ai_boxes.json` 中 "
      "`needs_human_or_independent_review=true` 的全部 10 框）。")
    A("**边界**：这 10 框是 Kimi 的 AI 估计缺失框，**不是人工 GT、不是已确认容器**；本表只准备确认材料，"
      "**不替用户回复**，也不直接改 v3/GT。确认结果应由 Lead 按用户回复另起新版本记录。")
    A("**PNG 只含原始信息**：原图局部放大 + 亮绿原框 + A1–A10 / contact_index / 原框 box_id + 原置信/确定性；"
      "**不包含任何 AI 二轮建议**。AI 二轮建议只放在本文件后面的独立小节与 JSON 的 `ai_second_pass_reference`，"
      "请先独立看 PNG 再读，避免锚定。")
    A("")
    A("## 1. 给用户的回复模板（直接复制改）")
    A("")
    A("```text")
    A("A1__；A2__；A3__；A4__；A5__；A6__；A7__；A8__；A9__；A10__")
    A("```")
    A("")
    A("- 每处空格填：**留**（保留为候选/独立容器）/ **删**（不是独立容器/重复/误检）/ **调**（框需要调整）。")
    A("- 选「调」请写新框坐标，格式 `A4调→[x1,y1,x2,y2]`（**原图像素**，左上右下）；不调整坐标只写「留/删」即可。")
    A("- 可在后面补一句说明（例：`A3 是独立容器 / 不是独立容器`）。")
    A("- 可选自检：与风险验收无关——这里只确认“这些框是不是独立容器”，**不是风险验收**。")
    A("- 参考示例（只为展示格式，取值随意、不是任何建议）：`A1留；A2调→[124,80,148,116]；A3删；其余同格式续写`。")
    A("")
    A("## 2. A1–A10 → 原图 / 原框 / 裁剪坐标（回答时按 A 编号）")
    A("")
    A("| A | contact_index | 原框 box_id | 原置信 | 容器确定性 | 原图（宽×高） | 原框 bbox xyxy（原图像素） | 裁剪 crop xyxy（原图像素，x2/y2 为右下外边界） | 裁剪尺寸 | 最终图上框坐标 |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for it in items:
        dims = it["original_dimensions"]
        A("| **%s** | %s | %s | %s | %s | `%s`（%d×%d） | `%s` | `%s` | %d×%d | `%s` |" % (
            it["a_id"], it["contact_index"], it["box_id"], it["original_confidence"], it["original_certainty"],
            it["image"], dims["width"], dims["height"], fmt_xy(it["original_bbox_xyxy"]),
            fmt_xy(it["crop_xyxy"]), it["crop_wh"][0], it["crop_wh"][1], fmt_xy(it["box_display_xyxy"])))
    A("")
    A("- 坐标约定：`xyxy` = `[x1, y1, x2, y2]`，原图像素；裁剪 `crop_xyxy` 为 `[x1, y1, x2, y2)` 的 Pillow 裁剪框（x2/y2 是右下外边界），"
      "所以原框在裁剪内的边距 = `left=x1_box-cx1, top=y1_box-cy1, right=cx2-x2_box, bottom=cy2-y2_box`。")
    A("- 每格显示：原图按裁剪框取出后等比放大/缩小并居中放进 940×560 区域；亮绿框为**原始 AI 框**（外 3px 深色描边 + 亮绿 4px 线，便于在照片上辨认），"
      "框始终画在框的原始边界上，不做任何扩缩。A 编号在每格左上角绿色徽章；同一行右侧是 `#contact_index · 原框 box_id` 与原始 `置信/确定性`。")
    A("- 图例（PNG 顶部同样写明）：**请确认：这些框是不是独立容器？回复保留/删除/调整（A1留…）；只是候选框确认，不是风险验收。**")
    A("")
    A("### 2.1 每框裁剪与边距（程序断言：框完整落在裁剪内；边距 ≥6 最终像素，除非原图边界不可扩）")
    A("")
    A("| A | 裁剪在原图内 pin 到边界 | 原图边距 left/top/right/bottom (px) | 最终图上边距 left/top/right/bottom (px) | 最终图缩放 | 最终图上框 bbox | 原框 png 绿线像素（2px 带内） |")
    A("|---|---|---|---|---|---|---|")
    for it, v in zip(items, ver["per_cell"]):
        mg = it["margins_px_original"]
        fm = it["margins_px_final"]
        pin = ", ".join(it["clipped_to_image_edge"]) if it["clipped_to_image_edge"] else "—"
        A("| %s | %s | %d/%d/%d/%d | %d/%d/%d/%d | %.3f× | `%s` | %d |" % (
            it["a_id"], pin, mg["left"], mg["top"], mg["right"], mg["bottom"],
            fm["left"], fm["top"], fm["right"], fm["bottom"], it["display_scale"],
            fmt_xy(it["box_display_xyxy"]), v["box_outline_green_px_in_2px_band"]))
    A("")
    A("说明：`A1` 的原图只有 195px 宽，左框边距仅 5 原图像素（约 14 最终像素）；`A10` 的框上沿在原图 y=0，裁剪只能贴原图上边界，框上沿仍完整画出并保留向下 155px 上下文。")
    A("")
    A("## 3. 原图与原始框来源")
    A("")
    A("- 原始框与置信/确定性：`reports/fusion/a3_object_gt_v3_ai_boxes.json` → `per_image[].missing_boxes_ai[]`，"
      "`needs_human_or_independent_review=true`（`quality_tier=ai_needs_human_review`，`origin=ai_estimated_not_human_gt`）。")
    A("- 固定编号与图片对应：用户决策 r761 第⑤条 + task-138 固定 A1–A10；本脚本运行时断言 v3 中恰好这 10 个 needs-review 框及顺序、"
      "原框 xyxy 与 `kimi_missing_bbox_lowconf_review_r755.json` 的 `original_bbox_xyxy` 完全一致、原图宽高与 v3 `per_image.width/height` 一致。")
    A("- 原图：`data/real_ehs_curated/<image>`（只读，裁剪后放大，不改原图）。")
    A("")
    A("## 4. AI 二轮建议参考（**仅 Lead 参考；未画入 PNG；不是人工 GT、不是验收**）")
    A("")
    A("> ⚠ 本节是 `kimi_missing_bbox_lowconf_review_r755.json` 的 Kimi K3.1 Pro **同模型二轮视觉复核建议**，"
      "仅供 Lead 在用户回复后对照/汇总；**请勿把本节内容当作用户回答或人工 GT，也勿在用户独立确认前向其展示**。"
      "`reviewed_confidence` 对 remove 而言是“建议删除的置信”，不是正例置信；keep/uncertain 也只算弱候选。")
    A("")
    A("| A | 原框 | AI 二轮建议 | 复核置信 | 复核容器确定性 | 复核建议框（原图像素） | 主要理由（节选） |")
    A("|---|---|---|---|---|---|---|")
    by_key = {(r["contact_index"], r["box_id"]): r for r in rev["reviews"]}
    for it in items:
        r = by_key[(it["contact_index"], it["box_id"])]
        dec = r["review_decision"]
        dec_txt = "%s (`%s`)" % (DECISION_ZH.get(dec, dec), dec)
        adj = fmt_xy(r["reviewed_bbox_xyxy"]) if r.get("reviewed_bbox_xyxy") else "—"
        A("| %s | %s %s | %s | %s | %s | %s | %s |" % (
            it["a_id"], it["contact_index"], it["box_id"], dec_txt,
            r["reviewed_confidence"], r["reviewed_container_certainty"], adj,
            r["reason"].replace("|", "\\|")))
    A("")
    A("### 4.1 二轮建议逐框全文（evidence + reason，来自 r755，原样引用）")
    A("")
    for it in items:
        r = by_key[(it["contact_index"], it["box_id"])]
        A("#### %s — %s %s（%s；复核置信 %s / 容器确定性 %s）" % (
            it["a_id"], it["contact_index"], it["box_id"], DECISION_ZH.get(r["review_decision"], r["review_decision"]),
            r["reviewed_confidence"], r["reviewed_container_certainty"]))
        A("")
        A("- 复核建议框：`%s`" % (fmt_xy(r["reviewed_bbox_xyxy"]) if r.get("reviewed_bbox_xyxy") else "null（不调整）"))
        A("- Evidence：%s" % r["evidence"])
        A("- Reason：%s" % r["reason"])
        A("")
    A("二轮统计（r755）：keep 1（A3）、adjust 1（A9）、remove 6（A1/A2/A4/A5/A7/A10）、uncertain 2（A6/A8）；"
      "仅 A9 获 `reviewed_container_certainty=yes`。这些是模型建议，**未自动应用到任何文件**。")
    A("")
    A("## 5. PNG 验证（脚本运行时自动断言 + read_image 人工目检）")
    A("")
    A("- 最终 PNG 重开校验通过：%d×%d RGB，%d bytes（%.2f MB，<100MB；宽≤2000）。" % (
        ver["png_size"][0], ver["png_size"][1], ver["png_bytes"], ver["png_bytes"] / 1024 / 1024))
    A("- 10/10 框：原框整体落在各自裁剪内；裁剪在原图内；最终图框完整落在图像显示区内；非贴边侧最终边距 ≥6px；"
      "每框亮绿轮廓在 2px 带内命中像素均 ≥40（最差见上表），A 徽章绿色像素均 ≥800；所有标题/图例/页脚文本宽度不溢出；禁止词检查无 AI 建议词进入 PNG。")
    A("- 最终 PNG 已用 `read_image` 目检：标题/图例/每格 A 编号、contact_index、原框 id 可读；10 个亮绿框与候选位置对齐；无目标被裁掉。")
    A("")
    A("## 6. 边界与未做事项")
    A("")
    A("- 只准备确认表：不替用户作答、不预测用户答案；AI 二轮建议是参考，不是用户决定。")
    A("- 未修改任何 GT / v3 / CSV / default / blind / gold / 旧报告；只写本任务 4 个允许文件（脚本、PNG、MD、JSON）。")
    A("- 本表不是风险验收，也不是容器识别 mAP/召回验收；人工确认后由 Lead 另起版本记录。")
    A("")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    generated_at = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M +08:00")
    v3, rev, items = load_inputs()

    # render
    layout_meta = render_sheet(items, generated_at)
    ver = verify_png(items, layout_meta)

    # ---- manifest JSON: primary mapping and AI second-pass advice kept separate ----
    reviews = {(r["contact_index"], r["box_id"]): r for r in rev["reviews"]}
    manifest_items = []
    for it in items:
        manifest_items.append({
            "a_id": it["a_id"],
            "contact_index": it["contact_index"],
            "box_id": it["box_id"],
            "image": it["image"],
            "image_path": it["image_path"],
            "original_dimensions": it["original_dimensions"],
            "original_bbox_xyxy": [int(v) for v in it["original_bbox_xyxy"]],
            "original_confidence": it["original_confidence"],
            "original_certainty": it["original_certainty"],
            "crop_xyxy": it["crop_xyxy"],
            "crop_wh": it["crop_wh"],
            "crop_margins_px_original": it["margins_px_original"],
            "crop_pinned_to_image_edge": it["clipped_to_image_edge"],
            "display_scale": it["display_scale"],
            "display_rect_xywh": it["display_rect"],
            "box_display_xyxy": it["box_display_xyxy"],
            "box_margins_px_final": it["margins_px_final"],
            "origin": it["origin"],
            "is_ai_estimate_not_human_gt": True,
        })
    ai_ref = {
        "separate_from_png": True,
        "not_drawn_in_png": True,
        "not_human_gt": True,
        "not_acceptance": True,
        "source_file": "reports/fusion/kimi_missing_bbox_lowconf_review_r755.json",
        "reviewer": rev["reviewer"],
        "review_round": rev["review_round"],
        "review_date": rev["review_date"],
        "warning": ("Kimi K3.1 Pro same-model second-pass visual review recommendations, for Lead reference only. "
                    "Not user answers, not human gold, not acceptance; reviewed_confidence for remove is confidence "
                    "in removal, not positive-container confidence. Do not auto-apply to GT/v3."),
        "decision_counts": rev["summary"]["review_decision_counts"],
        "by_A": {},
    }
    for it in items:
        r = reviews[(it["contact_index"], it["box_id"])]
        ai_ref["by_A"][it["a_id"]] = {
            "contact_index": it["contact_index"],
            "box_id": it["box_id"],
            "review_decision": r["review_decision"],
            "review_decision_zh": DECISION_ZH.get(r["review_decision"], r["review_decision"]),
            "reviewed_bbox_xyxy": r["reviewed_bbox_xyxy"],
            "reviewed_confidence": r["reviewed_confidence"],
            "reviewed_container_certainty": r["reviewed_container_certainty"],
            "evidence": r["evidence"],
            "reason": r["reason"],
        }

    doc = {
        "schema": "missing-lowconf-review-sheet-r761.v1",
        "task": "task-138",
        "title": "10 low/unclear missing-box human confirmation sheet (A1–A10) — r761",
        "generated_at": generated_at,
        "purpose": ("User is willing to manually confirm the 10 low/unclear AI-estimated missing boxes "
                    "(user_decisions_r761 decision 5). This sheet prepares ONE contact-sheet PNG + manifest; "
                    "it does not answer on the user's behalf and does not modify GT/v3."),
        "status": "awaiting_user_reply_not_answered",
        "human_confirmation_pending": True,
        "purpose_zh": {
            "ask": "请确认：这些框是不是独立容器？",
            "reply_options": ["保留", "删除", "调整"],
            "reply_template": "A1__；A2__；A3__；A4__；A5__；A6__；A7__；A8__；A9__；A10__（填 留/删/调；调请写新坐标 x1,y1,x2,y2，原图像素）",
            "scope_note": "只是候选框确认，不是风险验收；回复仅用于候选框人工确认，不直接改 GT。",
        },
        "png_contains_ai_second_pass_reference": False,
        "png_legend_texts": {
            "title": "请确认：这些框是不是独立容器？",
            "warning": "只是候选框确认，不是风险验收",
            "reply_line": "回复：保留 / 删除 / 调整（A1留…）；调整请写新坐标 x1,y1,x2,y2（原图像素）",
            "legend": "亮绿框 = 待确认的原始AI候选框（仅作定位，不代表已确认）",
            "footer_reply_format": "回复格式：A1__；A2__；…；A10__（填 留 / 删 / 调）· 调整请写新坐标 x1,y1,x2,y2（原图像素）",
        },
        "drawing_rules": {
            "layout": "2 columns x 5 rows, row-major A1..A10",
            "highlight": "original AI box boundary in bright neon green (#00FF66) with dark halo; not expanded or shrunk",
            "labels": "A1..A10 green badge in each cell header + contact_index + original box id AI-M# + original confidence/certainty",
            "no_ai_advice_in_png": True,
            "crop": "padded crop centred on box; pad=max(48px, ceil(0.45*longer box side)); min crop side 200px where image permits; clipped to original image",
        },
        "inputs": {
            "v3_boxes": "reports/fusion/a3_object_gt_v3_ai_boxes.json",
            "second_pass_review": "reports/fusion/kimi_missing_bbox_lowconf_review_r755.json",
            "originals": "data/real_ehs_curated/<image>",
        },
        "outputs": {
            "png": "reports/fusion/missing_lowconf_review_sheet_r761.png",
            "md": "reports/fusion/missing_lowconf_review_sheet_r761.md",
            "json": "reports/fusion/missing_lowconf_review_sheet_r761.json",
            "script": "scripts/make_missing_lowconf_review_sheet_r761.py",
        },
        "totals": {
            "boxes": len(manifest_items),
            "reviewed_boxes": rev["reviewed_box_count"],
            "images": len({it["image"] for it in items}),
        },
        "boxes": manifest_items,
        "ai_second_pass_reference": ai_ref,
        "verification": ver,
        "verification_notes": {
            "script_assertions": [
                "v3 flagged needs-review boxes == fixed A1..A10 mapping, count 10",
                "r755 reviews image/bbox/confidence/certainty equal v3 per_image missing_boxes_ai",
                "original image dimensions equal v3 per_image width/height",
                "every box wholly inside its crop; crop inside original image",
                "final box wholly inside displayed crop area; non-pinned final margins >= 6px",
                "bright green outline pixel hit test per box; green badge pixel test per cell",
                "all drawn header/legend/footer text fits; forbidden AI-advice words absent from drawn text",
            ],
            "read_image_check": "done by agent after script run (see MD section 5); final PNG visually inspected",
        },
        "boundaries": [
            "This sheet is candidate-box confirmation only, NOT risk acceptance.",
            "All 10 boxes are AI-estimated missing boxes, NOT human GT.",
            "The script only prepares the sheet; it does not answer for the user.",
            "AI second-pass advice is separate from the PNG and from the primary mapping; not applied to GT/v3.",
            "No GT/v3/CSV/default/blind/gold files modified; no git commit/push.",
        ],
    }
    OUT_JSON.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(build_md(items, rev, ver, generated_at), encoding="utf-8")

    # ---- final consistency checks on written artefacts ----
    j2 = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    assert j2["totals"]["boxes"] == 10 and len(j2["boxes"]) == 10
    assert [b["a_id"] for b in j2["boxes"]] == [a for a, _, _ in A_ORDER]
    assert [b["contact_index"] for b in j2["boxes"]] == ["#41", "#37", "#37", "#40", "#40", "#01", "#01", "#39", "#17", "#17"]
    assert [b["box_id"] for b in j2["boxes"]] == ["AI-M1", "AI-M3", "AI-M4", "AI-M1", "AI-M2", "AI-M4", "AI-M6", "AI-M5", "AI-M1", "AI-M5"]
    assert j2["png_contains_ai_second_pass_reference"] is False
    assert j2["ai_second_pass_reference"]["not_drawn_in_png"] is True
    for b in j2["boxes"]:
        cx1, cy1, cx2, cy2 = b["crop_xyxy"]
        bx1, by1, bx2, by2 = b["original_bbox_xyxy"]
        W, H = b["original_dimensions"]["width"], b["original_dimensions"]["height"]
        assert 0 <= cx1 <= bx1 < bx2 <= cx2 <= W and 0 <= cy1 <= by1 < by2 <= cy2 <= H, b["a_id"]
        for k in ("original_bbox_xyxy", "crop_xyxy", "original_dimensions", "display_rect_xywh",
                  "box_display_xyxy", "display_scale", "original_confidence", "original_certainty"):
            assert k in b, (b["a_id"], k)
    md = OUT_MD.read_text(encoding="utf-8")
    for b in j2["boxes"]:
        assert ("| **%s** |" % b["a_id"]) in md
        assert b["contact_index"] in md and b["box_id"] in md and b["image"] in md
    assert "A1__；A2__；A3__；A4__；A5__；A6__；A7__；A8__；A9__；A10__" in md
    assert "ai_second_pass_reference" in j2 and "AI 二轮建议参考" in md
    assert ("A1留" in md)  # reply format example present
    assert "不是风险验收" in md and "不是风险验收" in j2["png_legend_texts"]["warning"]

    print(json.dumps({
        "generated_at": generated_at,
        "outputs": {k: str(v) for k, v in (("png", OUT_PNG), ("md", OUT_MD), ("json", OUT_JSON))},
        "bytes": {"png": OUT_PNG.stat().st_size, "md": OUT_MD.stat().st_size, "json": OUT_JSON.stat().st_size},
        "png_size": ver["png_size"],
        "mapping": [{"A": b["a_id"], "contact_index": b["contact_index"], "box_id": b["box_id"],
                     "bbox": b["original_bbox_xyxy"], "crop_xyxy": b["crop_xyxy"],
                     "orig_wh": [b["original_dimensions"]["width"], b["original_dimensions"]["height"]],
                     "orig_conf": b["original_confidence"], "orig_certainty": b["original_certainty"],
                     "disp_scale": b["display_scale"]}
                    for b in j2["boxes"]],
        "verification": ver,
        "ai_second_pass_reference": {k: {"decision": v["review_decision"], "confidence": v["reviewed_confidence"]}
                                     for k, v in j2["ai_second_pass_reference"]["by_A"].items()},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

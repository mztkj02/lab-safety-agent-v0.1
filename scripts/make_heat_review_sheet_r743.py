#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""r743 heat / active human-bbox review worksheet (zero API).

Purpose
-------
Prepare ONE review sheet for the 8 heat-positive A3 dev images:
  #06, #08, #10, #33, #34, #35, #39, #43
so the user can point at the real heat source(s) (bounding box, a candidate
number, or a rough position) and confirm `active`.

What is GT / what is a model candidate
--------------------------------------
* Original GT (`heat_source_count_gt`, `active_heat_visible`) comes ONLY from
  reports/fusion/a3_labeling_filled.csv.  GT heat total = 10; active=true only
  for #08 and #43.  This script never edits GT.
* Every green numbered box is a YOLOWorld yolov8l-worldv2 ("YW-l") heat-prompt
  model candidate, NOT ground truth.  Green boxes / numbers are labelled
  "候选(非GT)" in the sheet; candidates may be wrong or missing.
* Candidates shown: existing xyxy-bearing YW-l full-frame detections
  (a3_heat_lowconf_diagnostic.json, conf >= 0.03) plus YW-l tiled probe boxes
  (a3_yw_l_heat_tiled_probe.json per_image_boxes full/tiles2x2/tiles3x3,
  conf >= 0.03).  Boxes from different views of the same object
  (class-agnostic IoU >= 0.5) are merged and numbered once
  (representative = highest-conf hit).
* a3_openvocab_heat_lowconf_sweep.json has class/conf hits but NO xyxy; it is
  used only as a cross-check (per-image hit lists at every threshold equal the
  diagnostic full-frame detections), never as a box source.
* a3_heat_tiled_existing_models_probe.json (lab_items / chemeq25 tiles2x2)
  has no boxes for these 8 images; recorded as a negative cross-check.

Outputs (only these three files are written)
--------------------------------------------
reports/fusion/heat_review_sheet_r743.png
reports/fusion/heat_review_sheet_r743.md
reports/fusion/heat_review_sheet_r743.json

Reads only: the CSV, the four JSONs above, data/real_ehs_curated/<image>.jpeg.
No API, no training, no threshold/default/blind changes, no git actions.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
CSV_PATH = FUSION / "a3_labeling_filled.csv"
DIAG_PATH = FUSION / "a3_heat_lowconf_diagnostic.json"
TILED_PATH = FUSION / "a3_yw_l_heat_tiled_probe.json"
EXIST_PATH = FUSION / "a3_heat_tiled_existing_models_probe.json"
SWEEP_PATH = FUSION / "a3_openvocab_heat_lowconf_sweep.json"
OUT_PNG = FUSION / "heat_review_sheet_r743.png"
OUT_MD = FUSION / "heat_review_sheet_r743.md"
OUT_JSON = FUSION / "heat_review_sheet_r743.json"
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"

ORDER = ["#06", "#08", "#10", "#33", "#34", "#35", "#39", "#43"]
CONF_MIN = 0.03                      # sheet display cutoff, NOT an acceptance threshold
CIRC = "①②③④⑤⑥⑦⑧⑨"

# geometry: top legend band + 2 columns x 4 rows (= two 2x2 half-sheets stacked)
CANVAS_W = 1640
BAND_H = 58
CELL_W, CELL_H = 820, 680
COLS, ROWS = 2, 4
CANVAS_H = BAND_H + ROWS * CELL_H    # 2778
HEADER_H = 88
IMG_TOP = 94                         # local y (from cell_y) where the image starts
IMG_MAX_W, IMG_MAX_H = 804, 552
BARCODE_LABEL_W, BARCODE_LABEL_H = 26, 33

BG = (17, 17, 17)
BAND_BG = (10, 22, 32)
NAVY = (17, 34, 51)
GRAY = (136, 136, 136)
WHITE = (255, 255, 255)
GREEN = (0, 255, 157)
AMBER = (255, 209, 102)
LIGHT = (210, 230, 238)
DIM = (165, 186, 196)

SRC_META = {
    "yw_l_full": {
        "file": "reports/fusion/a3_heat_lowconf_diagnostic.json",
        "field": "rows[].yw[]",
        "label": "全图",
        "desc": "YW-l 全图 (diagnostic conf0.01; full-frame detections)",
    },
    "yw_l_tiledprobe_full": {
        "file": "reports/fusion/a3_yw_l_heat_tiled_probe.json",
        "field": "per_image_boxes.full",
        "label": "全图",
        "desc": "YW-l 全图 (tiled probe; conf>=0.25)",
    },
    "yw_l_tiles2x2": {
        "file": "reports/fusion/a3_yw_l_heat_tiled_probe.json",
        "field": "per_image_boxes.tiles2x2",
        "label": "2×2瓦片",
        "desc": "YW-l 2×2 tiles, 10% overlap (tiled probe; conf>=0.25)",
    },
    "yw_l_tiles3x3": {
        "file": "reports/fusion/a3_yw_l_heat_tiled_probe.json",
        "field": "per_image_boxes.tiles3x3",
        "label": "3×3瓦片",
        "desc": "YW-l 3×3 tiles, 10% overlap (tiled probe; conf>=0.25)",
    },
}
TILED_CONFIGS = [("full", "yw_l_tiledprobe_full"), ("tiles2x2", "yw_l_tiles2x2"), ("tiles3x3", "yw_l_tiles3x3")]
EXISTING_CONFIGS = ["lab_items_tiles2x2", "chemeq25_tiles2x2"]
SWEEP_THRESHOLDS_CHECK = ["0.02", "0.03", "0.04", "0.05", "0.06", "0.08", "0.1", "0.15", "0.2", "0.25"]


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fnum(c: float) -> str:
    """Compact confidence string, e.g. 0.3555, 0.539, 0.031."""
    return f"{float(c):.4f}".rstrip("0").rstrip(".")


def conf3(c: float) -> str:
    """Compact 3-decimal confidence without leading zero, e.g. '.539'."""
    return f"{float(c):.3f}"[1:]


def iou(a, b) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def xyxy_text(xyxy) -> str:
    return f"{xyxy[0]:g},{xyxy[1]:g}–{xyxy[2]:g},{xyxy[3]:g}"


def unique_in_order(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out


def put_text(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, font, fill, right_limit: int, what: str):
    w = draw.textlength(text, font=font)
    assert x + w <= right_limit, f"{what}: text overflows ({x}+{w:.1f} > {right_limit}): {text!r}"
    draw.text((x, y), text, font=font, fill=fill)
    return float(w)


# --------------------------------------------------------------------------
# data loading + assertions
# --------------------------------------------------------------------------
def load_inputs():
    # --- CSV: the ONLY GT source for this sheet ---------------------------
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        all_rows = list(csv.DictReader(f))
    assert len(all_rows) == 45, f"expected 45 CSV rows, got {len(all_rows)}"
    by_idx = {r["contact_index"].strip(): r for r in all_rows}
    assert len(by_idx) == 45
    assert all(ci in by_idx for ci in ORDER)
    positives = [r["contact_index"].strip() for r in all_rows if (r.get("heat_source_count_gt") or "").strip() not in ("", "0")]
    assert positives == ORDER, f"CSV heat-positive rows/order changed: {positives}"

    rows = {}
    gt_total = 0
    for ci in ORDER:
        r = by_idx[ci]
        gt_raw = (r.get("heat_source_count_gt") or "").strip()
        assert gt_raw.isdigit(), f"{ci}: heat_source_count_gt not numeric: {gt_raw!r}"
        active = (r.get("active_heat_visible") or "").strip().lower()
        assert active in ("true", "false"), f"{ci}: active_heat_visible unexpected: {active!r}"
        w, h = int(r["width"]), int(r["height"])
        img_path = ROOT / r["image_path"].strip()
        assert img_path.exists(), f"{ci}: missing image {img_path}"
        assert r["image_id"].strip() == img_path.stem, f"{ci}: image_id/stem mismatch"
        rows[ci] = {
            "row": r, "gt": int(gt_raw), "active": active, "active_cn": "是" if active == "true" else "否",
            "w": w, "h": h, "img_path": img_path, "image_id": r["image_id"].strip(),
            "image_rel": r["image_path"].strip(),
            "annotation_status": (r.get("annotation_status") or "").strip(),
            "notes": (r.get("notes") or "").strip(),
        }
        gt_total += int(gt_raw)
    assert gt_total == 10, gt_total
    active_rows = [ci for ci in ORDER if rows[ci]["active"] == "true"]
    assert active_rows == ["#08", "#43"], active_rows

    # --- diagnostic: YW-l full-frame detections with xyxy (conf0.01) -----
    diag = load_json(DIAG_PATH)
    drows = {r["idx"]: r for r in diag["rows"]}
    assert set(drows) == set(ORDER), f"diagnostic rows unexpected: {sorted(drows)}"
    for ci in ORDER:
        dr, cr = drows[ci], rows[ci]
        assert dr["image"] == cr["image_id"], f"{ci}: diagnostic image mismatch"
        assert int(dr["gt"]) == cr["gt"], f"{ci}: diagnostic gt mismatch"
        assert str(dr["active"]).lower() == cr["active"], f"{ci}: diagnostic active mismatch"
        for cls, conf, box in dr["yw"]:
            assert len(box) == 4 and all(isinstance(v, (int, float)) for v in box), f"{ci}: bad yw box {box}"
            assert 0 <= box[0] < box[2] <= cr["w"] + 1e-6 and 0 <= box[1] < box[3] <= cr["h"] + 1e-6, f"{ci}: yw box outside image {box}"
            assert 0 < float(conf) <= 1.0

    # --- tiled probe: YW-l per_image_boxes with xyxy (conf>=0.25) ---------
    tiled = load_json(TILED_PATH)
    for cfg, _ in TILED_CONFIGS:
        assert cfg in tiled["per_image_boxes"], f"tiled probe config missing: {cfg}"
        for ci in ORDER:
            assert ci in tiled["per_image_boxes"][cfg], f"tiled probe {cfg} missing {ci}"
            for b in tiled["per_image_boxes"][cfg][ci]:
                box = b["xyxy"]
                cr = rows[ci]
                assert 0 <= box[0] < box[2] <= cr["w"] + 1e-6 and 0 <= box[1] < box[3] <= cr["h"] + 1e-6, f"{ci}/{cfg}: tiled box outside image {box}"
    tiled_hits_ge = {}
    for cfg, sid in TILED_CONFIGS:
        n = 0
        for ci in ORDER:
            for b in tiled["per_image_boxes"][cfg][ci]:
                if float(b["conf"]) >= CONF_MIN:
                    n += 1
        tiled_hits_ge[cfg] = n

    # --- existing heat-specific models tiled probe: expected empty --------
    existing = load_json(EXIST_PATH)
    for cfg in EXISTING_CONFIGS:
        assert cfg in existing["per_image_boxes"], f"existing-model config missing: {cfg}"
        for ci in ORDER:
            assert ci in existing["per_image_boxes"][cfg], f"existing probe {cfg} missing {ci}"
            assert existing["per_image_boxes"][cfg][ci] == [], f"{ci}/{cfg}: expected no boxes, got {existing['per_image_boxes'][cfg][ci]}"

    # --- open-vocab sweep: threshold hits only (NO xyxy); cross-check only -
    sweep = load_json(SWEEP_PATH)
    sweep_hits = {}
    for t in SWEEP_THRESHOLDS_CHECK:
        assert t in sweep["thresholds"], f"sweep threshold missing: {t}"
        tr = sweep["thresholds"][t]
        assert tr["rows"], f"sweep {t}: empty rows"
        srows = {x["idx"]: x for x in tr["rows"]}
        for ci in ORDER:
            assert ci in srows, f"sweep {t}: missing {ci}"
        sweep_hits[t] = {}
        for ci in ORDER:
            hits = [[h[0], float(h[1])] for h in srows[ci]["hits"]]
            sweep_hits[t][ci] = hits
            # diagnostic yw[] must equal the sweep hit multiset at every threshold
            diag_hits = [(c, round(float(k), 4)) for c, k, _ in drows[ci]["yw"] if float(k) >= float(t) - 1e-9]
            sw = [(h[0], round(h[1], 4)) for h in hits]
            assert sorted(diag_hits) == sorted(sw), f"diagnostic/sweep mismatch at {t} {ci}: {sorted(diag_hits)} vs {sorted(sw)}"

    return rows, drows, tiled, existing, sweep, sweep_hits, close_existing_rows(existing)


def close_existing_rows(existing):
    """Per-image boxes (all empty) from the existing-model tiled probe."""
    return {ci: {cfg: existing["per_image_boxes"][cfg][ci] for cfg in EXISTING_CONFIGS} for ci in ORDER}


# --------------------------------------------------------------------------
# candidate pool: YW-l full-frame diagnostic hits + YW-l tiled-probe hits
# (conf >= CONF_MIN), merged by class-agnostic IoU >= 0.5, numbered by conf.
# --------------------------------------------------------------------------
def assemble_candidates(ci, rows, drows, tiled):
    raw = []
    for cls, conf, box in drows[ci]["yw"]:
        raw.append({
            "source": "yw_l_full", "source_label": SRC_META["yw_l_full"]["label"],
            "file": SRC_META["yw_l_full"]["file"], "field": SRC_META["yw_l_full"]["field"],
            "cls": str(cls), "conf": float(conf), "xyxy": [float(v) for v in box],
        })
    for cfg, sid in TILED_CONFIGS:
        for b in tiled["per_image_boxes"][cfg][ci]:
            raw.append({
                "source": sid, "source_label": SRC_META[sid]["label"],
                "file": SRC_META[sid]["file"], "field": SRC_META[sid]["field"],
                "cls": str(b["cls"]), "conf": float(b["conf"]), "xyxy": [float(v) for v in b["xyxy"]],
            })
    # deterministic order: conf desc, then source, class, box
    raw.sort(key=lambda h: (-h["conf"], h["source"], h["cls"], tuple(h["xyxy"])))
    below = [dict(h) for h in raw if h["conf"] < CONF_MIN - 1e-12]
    below.sort(key=lambda h: (-h["conf"], h["source"], h["cls"]))
    eligible = [h for h in raw if h["conf"] >= CONF_MIN - 1e-12]

    groups = []  # each: {"rep": hit, "hits": [hit, ...]}
    for h in eligible:  # already conf-desc, so first hit of a group is its representative
        best, best_iou = None, 0.0
        for g in groups:
            v = iou(h["xyxy"], g["rep"]["xyxy"])
            if v >= 0.5 and v > best_iou:
                best, best_iou = g, v
        if best is None:
            groups.append({"rep": h, "hits": [h]})
        else:
            best["hits"].append(h)

    cands = []
    for g in groups:
        hits = sorted(g["hits"], key=lambda h: (-h["conf"], h["source"], h["cls"]))
        rep = hits[0]
        labels = unique_in_order([SRC_META[h["source"]]["label"] for h in hits])
        cands.append({
            "no": None,  # numbered after sorting
            "cls": rep["cls"],
            "conf": rep["conf"],
            "xyxy": rep["xyxy"],
            "source": rep["source"],
            "source_label": rep["source_label"],
            "source_labels": labels,
            "sources": unique_in_order([h["source"] for h in hits]),
            "n_hits_merged": len(hits),
            "all_hits": [
                {k: h[k] for k in ("source", "source_label", "file", "field", "cls", "conf", "xyxy")}
                for h in hits
            ],
            "sheet_px_rect": None,
        })
    cands.sort(key=lambda c: (-c["conf"], c["cls"], c["source"]))
    for i, c in enumerate(cands, 1):
        c["no"] = i
    return cands, below


# --------------------------------------------------------------------------
# text builders
# --------------------------------------------------------------------------
def cand_line(cands):
    parts = []
    for c in cands:
        tag = "+".join(c["source_labels"])
        parts.append(f"{CIRC[c['no'] - 1]} {c['cls']} {conf3(c['conf'])}[{tag}]")
    return "   ".join(parts)


def reply_template(ci, gt, active_cn, cands):
    if gt == 1:
        if cands:
            choice = "候选" + "/".join(CIRC[i] for i in range(len(cands)))
            hint = f"（{choice}或方位+物名）"
        else:
            hint = "（方位+物名）"
        return f"{ci}：热源1=____{hint}；active={active_cn}；总数=1"
    parts = "；".join(f"热源{i}=____" for i in range(1, gt + 1))
    if cands:
        choice = "候选" + "".join(CIRC[i] for i in range(len(cands)))
        hint = f"（{choice}或方位+物名）"
    else:
        hint = "（方位+物名）"
    return f"{ci}：{parts}{hint}；active={active_cn}；总数={gt}"


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    assert OUT_PNG.resolve() == (FUSION / "heat_review_sheet_r743.png").resolve()
    assert not any("blind" in p.name.lower() for p in [CSV_PATH, DIAG_PATH, TILED_PATH, EXIST_PATH, SWEEP_PATH, OUT_PNG, OUT_MD, OUT_JSON])

    rows, drows, tiled, existing, sweep, sweep_hits, existing_rows = load_inputs()
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")

    # fonts
    F_TITLE = ImageFont.truetype(FONT_PATH, 22)
    F_LEGEND = ImageFont.truetype(FONT_PATH, 18)
    F_LIST = ImageFont.truetype(FONT_PATH, 19)
    F_BAND1 = ImageFont.truetype(FONT_PATH, 21)
    F_BAND2 = ImageFont.truetype(FONT_PATH, 19)
    F_DHEAD = ImageFont.truetype(FONT_PATH, 18)
    F_DROW = ImageFont.truetype(FONT_PATH, 17)
    F_DHINT = ImageFont.truetype(FONT_PATH, 17)
    F_BOTTOM = ImageFont.truetype(FONT_PATH, 16)
    F_LABEL = ImageFont.truetype(FONT_PATH, 22)

    canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), BG)
    draw = ImageDraw.Draw(canvas)

    # ---- top legend band -------------------------------------------------
    draw.rectangle([0, 0, CANVAS_W - 1, BAND_H - 1], fill=BAND_BG)
    band_line1 = ("热源 / active（是否正在加热）人工框标注表（r743 · 8张均为原GT热源正例；原GT热源合计=10，active 仅 #08、#43=true）")
    band_line2 = ("绿框+数字 = YW-l 模型候选(非GT，可能错/漏，不是答案)；请按图号回复：热源位置（候选号，或方位如“左上/中下”+物名，可多框）+ active + 总数")
    put_text(draw, 16, 4, band_line1, F_BAND1, WHITE, CANVAS_W - 16, "band line1")
    put_text(draw, 16, 30, band_line2, F_BAND2, AMBER, CANVAS_W - 16, "band line2")
    draw.rectangle([0, BAND_H - 2, CANVAS_W - 1, BAND_H - 1], fill=GRAY)

    # ---- frame + separators (cells stay 820x680) -------------------------
    draw.rectangle([0, BAND_H, CANVAS_W - 1, CANVAS_H - 1], outline=GRAY, width=2)
    draw.rectangle([818, BAND_H, 821, CANVAS_H - 1], fill=GRAY)
    for r in range(1, ROWS):
        y = BAND_H + r * CELL_H
        if r == 2:  # thicker divider: two 2x2 half-sheets stacked
            draw.rectangle([0, y - 4, CANVAS_W - 1, y + 2], fill=GRAY)
        else:
            draw.rectangle([0, y - 2, CANVAS_W - 1, y + 1], fill=GRAY)

    records = []
    for i, ci in enumerate(ORDER):
        cr = rows[ci]
        row_i, col_i = i // COLS, i % COLS
        cx, cy = col_i * CELL_W, BAND_H + row_i * CELL_H
        slot = f"R{row_i + 1}C{col_i + 1}"
        half = "上半张（第1-2行）" if row_i < 2 else "下半张（第3-4行）"
        half_slot = ["TL", "TR", "BL", "BR"][(row_i % 2) * 2 + col_i]

        cands, below = assemble_candidates(ci, rows, drows, tiled)
        assert len(cands) <= 9, f"{ci}: too many candidates for one-digit labels"
        below_max = max([h["conf"] for h in below], default=None)

        # ---------------- header ------------------------------------------
        l1 = f"{ci}  {cr['image_id']}   原GT热源={cr['gt']}   active={cr['active']}"
        if cands:
            l2 = "绿框+编号 = YW-l 模型候选(非GT，可能错/漏，非答案)"
            l3 = cand_line(cands)
        else:
            l2 = f"本格无绿框：YW-l 无 ≥0.03 模型候选(非GT)（全图最高 {below_max:.3f}，低分框未画）"
            l3 = "请直接指出真实热源：方位（如左上/中下）+物名，可多框；能画框更好"

        draw.rectangle([cx + 1, cy + 1, cx + 818, cy + HEADER_H], fill=NAVY)
        put_text(draw, cx + 10, cy + 6, l1, F_TITLE, WHITE, cx + 818, f"{ci} header line1")
        put_text(draw, cx + 10, cy + 34, l2, F_LEGEND, AMBER, cx + 818, f"{ci} header line2")
        put_text(draw, cx + 10, cy + 60, l3, F_LIST, WHITE if cands else LIGHT, cx + 818, f"{ci} header line3")

        # ---------------- image -------------------------------------------
        src = Image.open(cr["img_path"]).convert("RGB")
        sw, sh = src.size
        assert (sw, sh) == (cr["w"], cr["h"]), f"{ci}: size mismatch {(sw, sh)} vs {(cr['w'], cr['h'])}"
        s = min(IMG_MAX_W / sw, IMG_MAX_H / sh)
        nw, nh = int(sw * s), int(sh * s)
        assert 1 <= nw <= IMG_MAX_W and 1 <= nh <= IMG_MAX_H
        resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
        ix = cx + (CELL_W - nw) // 2
        iy = cy + IMG_TOP
        assert ix >= cx + 1 and ix + nw <= cx + 819
        assert iy >= cy + IMG_TOP and iy + nh <= cy + 674
        # dark backdrop behind the image so untouched cell area is uniform
        canvas.paste(resized, (ix, iy))

        # ---------------- candidate boxes (green = model candidate, non-GT) -
        geom = []
        for c in cands:
            bx1, by1, bx2, by2 = c["xyxy"]
            x1 = ix + int(bx1 * s)
            y1 = iy + int(by1 * s)
            x2 = ix + int(bx2 * s)
            y2 = iy + int(by2 * s)
            x1 = max(ix, min(ix + nw - 1, x1))
            x2 = max(ix, min(ix + nw - 1, x2))
            y1 = max(iy, min(iy + nh - 1, y1))
            y2 = max(iy, min(iy + nh - 1, y2))
            assert x2 > x1 and y2 > y1, f"{ci} cand {c['no']}: degenerate pixel box"
            draw.rectangle([x1, y1, x2, y2], outline=GREEN, width=5)
            geom.append((c["no"], x1, y1, x2, y2))
        for no, x1, y1, x2, y2 in geom:
            bw, bh = x2 - x1 + 1, y2 - y1 + 1
            tiny = bw < 34 or bh < 40
            lx = ly = None
            if tiny:
                # tiny boxes: put the number block just OUTSIDE the box (left,
                # then right, then above, then below) so the box itself stays visible
                cy0 = min(max(y1, iy), iy + nh - BARCODE_LABEL_H)
                cx0 = min(max(x1, ix), ix + nw - BARCODE_LABEL_W)
                options = [
                    (x1 - BARCODE_LABEL_W - 2, cy0),                 # left
                    (x2 + 3, cy0),                                   # right
                    (cx0, y1 - BARCODE_LABEL_H - 2),                 # above
                    (cx0, y2 + 3),                                   # below
                ]
                for ox, oy in options:
                    if (ox >= ix and ox + BARCODE_LABEL_W - 1 <= ix + nw - 1
                            and oy >= iy and oy + BARCODE_LABEL_H - 1 <= iy + nh - 1):
                        lx, ly = ox, oy
                        break
            if lx is None:
                lx = min(x1, max(ix, x2 - (BARCODE_LABEL_W - 1)))
                ly = min(y1, max(iy, y2 - (BARCODE_LABEL_H - 1)))
            assert lx >= ix and ly >= iy and lx + BARCODE_LABEL_W - 1 <= ix + nw - 1 and ly + BARCODE_LABEL_H - 1 <= iy + nh - 1
            draw.rectangle([lx, ly, lx + BARCODE_LABEL_W - 1, ly + BARCODE_LABEL_H - 1], fill=GREEN, outline=BG, width=1)
            draw.text((lx + 6, ly), str(no), font=F_LABEL, fill=BG)
        # record pixel rects on candidates
        for c, (no, x1, y1, x2, y2) in zip(cands, geom):
            assert c["no"] == no
            c["sheet_px_rect"] = [x1, y1, x2, y2]

        # ---------------- under-image text (wide images) / bottom line (tall)
        tpl = reply_template(ci, cr["gt"], cr["active_cn"], cands)
        bottom_text = f"回复模板：{tpl}"
        block_bottom = iy + nh
        if nh <= 470:  # wide images (has significant whitespace below the image)
            y0 = iy + nh + 8
            assert y0 >= cy + IMG_TOP + 320
            # heading
            if cands:
                head = "候选明细（YW-l 模型候选，非GT；编号=绿框号）"
            else:
                head = f"本格无 ≥0.03 模型候选(非GT)；YW-l 全图最高 {below_max:.3f}，低分框未画"
            put_text(draw, cx + 10, y0, head, F_DHEAD, AMBER, cx + 818, f"{ci} detail heading")
            yy = y0 + 24
            if cands:
                for c in cands:
                    tag = "+".join(c["source_labels"])
                    rowtxt = f"{CIRC[c['no'] - 1]} {c['cls']}   conf {fnum(c['conf'])}   xyxy {xyxy_text(c['xyxy'])}   来源 {tag}"
                    if c["n_hits_merged"] > 1:
                        rowtxt += f"（合并{c['n_hits_merged']}条）"
                    put_text(draw, cx + 10, yy, rowtxt, F_DROW, WHITE, cx + 818, f"{ci} detail row {c['no']}")
                    yy += 22
                yy += 2
                hint = "若候选不对/漏了：请直接说方位+物名，可多框；能画框更好。"
            else:
                hint = "请直接说热源位置：方位+物名，可多框；能画框更好。"
            put_text(draw, cx + 10, yy, hint, F_DHINT, LIGHT, cx + 818, f"{ci} detail hint")
            yy += 24
            put_text(draw, cx + 10, yy, bottom_text, F_BOTTOM, DIM, cx + 818, f"{ci} bottom template")
            yy += 22
            block_bottom = yy
            assert block_bottom <= cy + 678, f"{ci}: detail block overflows cell ({block_bottom} > {cy + 678})"
        else:
            # tall images: image nearly fills the cell body; one template line at the bottom
            by = cy + 654
            assert iy + nh <= by - 2, f"{ci}: bottom template would overlap image"
            put_text(draw, cx + 10, by, bottom_text, F_BOTTOM, DIM, cx + 818, f"{ci} bottom template")
            block_bottom = by + 20
            assert block_bottom <= cy + 678, f"{ci}: bottom template overflows cell"

        # ---------------- record ------------------------------------------
        template_md = tpl
        records.append({
            "order": i + 1,
            "slot": slot,
            "half": half,
            "half_slot": half_slot,
            "contact_index": ci,
            "image_id": cr["image_id"],
            "image_path": cr["image_rel"],
            "orig_size": [sw, sh],
            "orig_gt_heat_count": cr["gt"],
            "orig_active_heat_visible": cr["active"],
            "annotation_status": cr["annotation_status"],
            "csv_notes": cr["notes"],
            "cell_rect": [cx, cy, CELL_W, CELL_H],
            "header_rect": [cx + 1, cy + 1, cx + 818, cy + HEADER_H],
            "image_rect": [ix, iy, nw, nh],
            "scale": round(s, 6),
            "header_lines": [l1, l2, l3],
            "candidate_count": len(cands),
            "candidates": cands,
            "below_threshold_hits": below,
            "below_threshold_max_conf": below_max,
            "sweep_hits": {"0.03": sweep_hits["0.03"][ci], "0.05": sweep_hits["0.05"][ci]},
            "existing_models_tiled_probe": existing_rows[ci],
            "reply_template": template_md,
            "bottom_line": bottom_text,
            "detail_block_bottom": block_bottom,
        })

    # ---- save PNG and reopen-verify --------------------------------------
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT_PNG, format="PNG", optimize=True)
    chk = Image.open(OUT_PNG)
    chk.verify()
    chk2 = Image.open(OUT_PNG).convert("RGB")
    assert chk2.size == (CANVAS_W, CANVAS_H), chk2.size
    png_bytes = OUT_PNG.stat().st_size
    assert png_bytes > 500_000, png_bytes

    # ---- assemble JSON ---------------------------------------------------
    sweep_check = {
        "thresholds_checked": SWEEP_THRESHOLDS_CHECK,
        "all_match": True,
        "note": ("a3_openvocab_heat_lowconf_sweep.json rows carry class/conf only (no xyxy). For every threshold "
                 "0.02..0.25 the per-image hit multiset equals a3_heat_lowconf_diagnostic.json rows[].yw[] filtered "
                 "at that threshold; therefore diagnostic yw[] is used as the full-frame xyxy source and the sweep "
                 "is used only as a cross-check (not as a box source)."),
    }
    tiled_at_least = []
    for ci in ORDER:
        hits = []
        for cfg, sid in TILED_CONFIGS:
            for b in tiled["per_image_boxes"][cfg][ci]:
                if float(b["conf"]) >= CONF_MIN - 1e-12:
                    hits.append({"source": sid, "cfg": cfg, "cls": b["cls"], "conf": float(b["conf"]), "xyxy": b["xyxy"]})
        tiled_at_least.append({"contact_index": ci, "n_at_or_above_0.03": len(hits), "hits": hits})

    data = {
        "schema": "heat-active-review-sheet-r743-v1",
        "generated_at": generated_at,
        "generated_by": "scripts/make_heat_review_sheet_r743.py",
        "status": "draft_for_lead_review_not_sent_to_user",
        "scope": {
            "note": ("all 8 A3 images whose original heat_source_count_gt > 0, in CSV order; original GT values are "
                     "copied from a3_labeling_filled.csv and are NOT changed by this worksheet"),
            "n_images": 8,
            "order": ORDER,
            "orig_gt_heat_total": 10,
            "orig_active_true": ["#08", "#43"],
            "orig_active_false": ["#06", "#10", "#33", "#34", "#35", "#39"],
            "gt_source_csv": "reports/fusion/a3_labeling_filled.csv",
            "csv_columns_read": ["contact_index", "image_id", "image_path", "width", "height",
                                 "heat_source_count_gt", "active_heat_visible", "annotation_status", "notes"],
            "not_changed": ["a3_labeling_filled.csv", "any existing JSON/PNG", "defaults", "blind", "thresholds"],
        },
        "candidate_policy": {
            "model": "YOLOWorld yolov8l-worldv2 (YW-l), heat prompts",
            "prompt_classes_from_tiled_probe": tiled.get("prompts"),
            "not_gt": "every green numbered box is a model candidate, NOT ground truth; candidates may be wrong or missing",
            "display_conf_min": CONF_MIN,
            "conf_min_note": "0.03 is only the sheet display cutoff (includes every >=0.05 hit); NOT an acceptance/tuning threshold",
            "xyxy_sources": [SRC_META[k] for k in ("yw_l_full", "yw_l_tiledprobe_full", "yw_l_tiles2x2", "yw_l_tiles3x3")],
            "dedupe": "class-agnostic IoU >= 0.5 boxes from different views are merged into one numbered candidate; representative = highest-confidence hit; numbering = descending representative conf",
            "below_threshold": "hits with conf < 0.03 are listed in JSON/md as below_threshold_hits and are NOT drawn",
            "sweep_not_used_for_boxes": "a3_openvocab_heat_lowconf_sweep.json has class/conf hits but no xyxy; cross-check only",
            "existing_models_probe": "a3_heat_tiled_existing_models_probe.json lab_items_tiles2x2 & chemeq25_tiles2x2: 0 boxes on all 8 images; not drawn",
        },
        "sheet": {
            "png": "reports/fusion/heat_review_sheet_r743.png",
            "width": CANVAS_W,
            "height": CANVAS_H,
            "png_bytes": png_bytes,
            "layout": ("single PNG: 58px top legend band + 2 columns x 4 rows of 820x680 cells "
                       "(= two 2x2 half-sheets stacked; row1 #06/#08, row2 #10/#33 | row3 #34/#35, row4 #39/#43)"),
            "reading_order": ORDER,
            "cell_size": [CELL_W, CELL_H],
            "header_height": HEADER_H,
            "image_max": [IMG_MAX_W, IMG_MAX_H],
            "colors": {
                "green": "#00FF9D = model candidate box + number (non-GT, 候选(非GT))",
                "amber": "#FFD166 = warning/legend text",
                "navy": "#112233 = cell header",
            },
            "legend_band_lines": [band_line1, band_line2],
            "clean_original_note": "no extra clean-original files written (scope allows only the script + these 3 outputs); every cell embeds the enlarged original image with only the green candidate boxes/labels overlaid; originals stay read-only at image_path (JSON images[].image_path)",
            "no_candidate_cells": [r["contact_index"] for r in records if r["candidate_count"] == 0],
            "cells_with_candidates": [r["contact_index"] for r in records if r["candidate_count"] > 0],
        },
        "crosschecks": {
            "csv_vs_diagnostic": {"image_match": True, "gt_match": True, "active_match": True},
            "diagnostic_vs_sweep_full_frame": sweep_check,
            "tiled_probe_at_or_above_display_threshold": {
                "file": "reports/fusion/a3_yw_l_heat_tiled_probe.json",
                "configs_checked": [cfg for cfg, _ in TILED_CONFIGS],
                "conf_min": CONF_MIN,
                "per_image": tiled_at_least,
                "note": "only #06 (full 0.356 + tiles2x2 0.539, same object, merged) and #43 (tiles2x2 0.39) have tiled-probe hits >= 0.03; tiles3x3 has none for the 8",
            },
            "existing_models_tiled_probe": {
                "file": "reports/fusion/a3_heat_tiled_existing_models_probe.json",
                "configs_checked": EXISTING_CONFIGS,
                "boxes_for_these_8": 0,
                "per_image_all_empty": True,
                "per_image": existing_rows,
            },
            "tiled_probe_reported_metrics_from_source_file": tiled.get("configs"),
            "bounds": {"all_candidate_xyxy_inside_original": True, "all_drawn_pixel_boxes_non_degenerate": True},
            "layout_assertions": {"all_text_width_assertions_passed": True, "all_cell_bounds_assertions_passed": True,
                                 "all_candidate_px_boxes_inside_image_rect": True},
            "sheet_reopen_check": {"format": "PNG", "size": [CANVAS_W, CANVAS_H], "bytes": png_bytes},
            "note": "this script asserts the above while building; see stdout summary",
        },
        "user_reply_guide": {
            "format": "#图号：热源1=____；热源2=____…；active=是/否；总数=N",
            "prefilled": "active 与 总数 是原GT（用户此前所报，来自 CSV）；若仍正确不用改，若需改请直接改",
            "what_to_fill": "每张图请指出真实热源位置：候选编号（如 候选①）或方位+物名（如 左中，电炉）；可多框；能直接在图上画框更好",
            "position_words": ["左上", "上中", "右上", "左中", "中央", "右中", "左下", "中下", "右下"],
            "rules": [
                "候选框是模型候选(非GT)，可能错、也可能漏；不要因为绿框存在就默认它是真热源",
                "若候选都不对/少了：直接说'候选①②不对；热源1=…；漏N个在…'即可",
                "#43 原GT热源=3，请分别给出热源1/2/3；其余7张原GT热源=1",
                "#08、#43 原GT active=true（正在加热），其余6张=false；如看错请直接改 active",
                "看不清/不确定的项写'不确定'即可，不猜",
            ],
            "examples": {
                "confirm_candidate": "#06：热源1=候选①；active=否；总数=1",
                "describe_position": "#08：热源1=左中，白色方形电炉；active=是；总数=1",
                "candidate_wrong_or_missing": "#35：候选①②③都不对；热源1=左上，电热套；漏0；active=否；总数=1",
            },
            "template_lines": [r["reply_template"] for r in records],
            "template_note": "copy this block, replace ____; numbers filled in are original GT (edit if needed)",
            "examples_note": "examples are format illustrations only, NOT new GT; the describe_position example's object wording is illustrative, not a verified label",
        },
        "images": records,
        "handoff": {
            "script": "scripts/make_heat_review_sheet_r743.py",
            "deliverables": ["reports/fusion/heat_review_sheet_r743.png", "reports/fusion/heat_review_sheet_r743.md", "reports/fusion/heat_review_sheet_r743.json"],
            "wrote_only_these_files": True,
            "not_sent_to_user": True,
            "next": "Lead review -> send PNG + short reply guide/template to user -> user fills candidate numbers / positions / active / counts -> convert replies into heat bbox GT / active audit (later, not in this task).",
        },
    }

    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

    md = build_md(data, records, rows, drows, tiled, sweep_hits, existing_rows)
    with open(OUT_MD, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)

    # ---- stdout summary ---------------------------------------------------
    summary = {
        "out_png": str(OUT_PNG), "size": [CANVAS_W, CANVAS_H], "png_bytes": png_bytes,
        "out_md": str(OUT_MD), "out_json": str(OUT_JSON),
        "gt_heat_total": 10, "active_true": ["#08", "#43"],
        "per_image": [
            {"idx": r["contact_index"], "slot": r["slot"], "gt": r["orig_gt_heat_count"],
             "active": r["orig_active_heat_visible"], "n_candidates": r["candidate_count"],
             "candidates": [f"{CIRC[c['no'] - 1]}{c['cls']} {fnum(c['conf'])} {xyxy_text(c['xyxy'])}" for c in r["candidates"]],
             "below_threshold_max": r["below_threshold_max_conf"]}
            for r in records
        ],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


# --------------------------------------------------------------------------
# markdown builder
# --------------------------------------------------------------------------
def build_md(data, records, rows, drows, tiled, sweep_hits, existing_rows):
    L = []
    A = L.append
    A("# 热源 / active 人工框标注工作表 r743（8张A3热源正例图；零API）")
    A("")
    A(f"- 生成时间：{data['generated_at']}；生成脚本：`scripts/make_heat_review_sheet_r743.py`（只读输入，零API，未训练，未改默认/阈值/blind）。")
    A("- 状态：**待 Lead 审核，尚未发用户**；不是 acceptance，不是盲测金标。")
    A("- 交付：`reports/fusion/heat_review_sheet_r743.png`（单张 1640×2778）、`reports/fusion/heat_review_sheet_r743.md`、`reports/fusion/heat_review_sheet_r743.json`。")
    A("")
    A("> **一句话**：8 张原GT热源正例（原GT热源合计=10；active=true 仅 #08、#43）逐图放大，叠加 YW-l 模型候选框（绿框+编号，**候选(非GT)，不是答案**）；请用户按图号回复真实热源位置（候选号，或方位+物名，可多框）+ active + 总数。")
    A("")
    A("## 1. 8张图与原GT（唯一GT来源：`reports/fusion/a3_labeling_filled.csv`）")
    A("")
    A("| 工作表位置 | # | 图像 image_id | 原图尺寸 | 原GT热源 | active | 候选(非GT)数 | sweep@0.03全图命中 | sweep@0.05全图命中 |")
    A("|---|---|---|---|---:|---|---:|---:|---:|")
    for r in records:
        sw_hits = sweep_hits["0.03"][r["contact_index"]]
        sw_hits5 = sweep_hits["0.05"][r["contact_index"]]
        A(f"| {r['half']}·{r['half_slot']}（{r['slot']}） | {r['contact_index']} | `{r['image_id']}` | {r['orig_size'][0]}×{r['orig_size'][1]} | {r['orig_gt_heat_count']} | {r['orig_active_heat_visible']} | {r['candidate_count']} | {len(sw_hits)} | {len(sw_hits5)} |")
    A("")
    A("- 合计：原GT热源 **10**（1+1+1+1+1+1+1+3）；active=true **仅 #08、#43**（其余6张 false）。8张正是 CSV 中 `heat_source_count_gt>0` 的全部行，顺序同 CSV。")
    A("- 以上原GT值原样来自 CSV（`heat_source_count_gt`、`active_heat_visible`），本次不改 CSV、不推断新 GT。")
    A("")
    A("## 2. 工作表怎么读（PNG）")
    A("")
    A("- 单张 PNG **1640×2778**：顶部 58px 说明条 + **2列×4行**、每格 **820×680**（可看作两张2×2上下拼：上半 #06/#08/#10/#33；下半 #34/#35/#39/#43）。读取顺序 R1C1 起，行优先。")
    A("  - 行1：`#06`(左) `#08`(右)；行2：`#10`(左) `#33`(右)；行3：`#34`(左) `#35`(右)；行4：`#39`(左) `#43`(右)。")
    A("- 每格深蓝表头三行：① `#图号  image_id  原GT热源=N  active=true/false`；② 候选图例（或“本格无绿框”提示）；③ 候选清单（编号+类别+置信度+来源标签）。")
    A("- 每格图片：原图按统一比例放大（高图约1.6×，宽图满宽804px），**绿框+数字 = YW-l 模型候选(非GT)**；编号在同一格表头/图下明细一致。**绿框不是GT、不是答案**，可能错、也可能漏。")
    A("- 宽图（#33/#34/#35）在图片下方留白处给大字号候选明细：`编号 类别 conf xyxy 来源` + 回复模板；高图（其余5张）候选清单在表头第③行，格底一行回复模板。")
    A("- 无 ≥0.03 候选的格子（**#08、#34**）不画绿框：表头写“本格无绿框：YW-l 无 ≥0.03 模型候选(非GT)（全图最高 0.011/0.025，低分框未画）”，并请用户直接说方位+物名。")
    A("- 未另写“干净原图”文件（写文件 scope 只允许脚本+这3份产物）；每格本身就是原图放大（仅叠绿候选框/编号），原图只读路径见 JSON `images[].image_path`。")
    A("- 候选显示阈值：`conf ≥ 0.03`（包含所有 ≥0.05 的命中；0.05 阈值只会更少：sweep@0.05 见上表）。**0.03 只是展示门槛，不是验收/调参阈值**。")
    A("")
    A("## 3. 请用户怎么回（可直接复制模板）")
    A("")
    A("**格式**：`#图号：热源1=____；热源2=____…；active=是/否；总数=N`")
    A("")
    A("- 位置可写：**候选编号**（如 `候选①`，多框写 `候选①/②`），或 **方位+物名**（方位用 左上/上中/右上/左中/中央/右中/左下/中下/右下，可多框），能直接在图上画框后回传更好。")
    A("- 绿色候选框是模型候选(非GT)，**可能错、可能漏**；若都不对/少了，直接写：`候选①②不对；热源1=…；漏N个在…`。若候选都对且没漏，可不写“漏”；写 `漏0` 也可以。")
    A("- 下面每行的 `active` 与 `总数` 是**原GT（用户此前所报）**，如仍正确无需改，如要改直接改；主要请补上 `____` 里的真实热源位置。")
    A("")
    A("```text")
    for r in records:
        A(r["reply_template"])
    A("```")
    A("")
    A("- 已确认候选正确时，最简回复示例：`#06：热源1=候选①；active=否；总数=1`。")
    A("- 原GT热源数超过1的只有 **#43（3个）**，请分别给出热源1/2/3；其余7张原GT热源=1。")
    A("- active 原GT=true 仅 **#08、#43**；其余 false。若看图后要改 active/总数，直接改数字即可。")
    A("- 看不清/不确定写“不确定”，不要猜。")
    A("")
    A("## 4. 逐图候选框明细（全部为模型候选，非GT）")
    A("")
    A("说明：除 `#08/#34` 外，每张至少1个候选。表内 `xyxy` 为**原图像素坐标**（x1,y1–x2,y2，左上–右下）；`sheet_px_rect` 见 JSON。来源：`yw_l_full`=a3_heat_lowconf_diagnostic.json 的 YW-l 全图（conf0.01诊断）；`yw_l_tiles2x2` 等=a3_yw_l_heat_tiled_probe.json 瓦片探针（conf≥0.25）。")
    A("")
    for r in records:
        ci = r["contact_index"]
        A(f"### {ci} — `{r['image_id']}`（{r['slot']}，{r['half_slot']}；{r['orig_size'][0]}×{r['orig_size'][1]}）")
        A("")
        A(f"- 原GT热源：**{r['orig_gt_heat_count']}**；active：**{r['orig_active_heat_visible']}**（{'正在加热' if r['orig_active_heat_visible'] == 'true' else '未在加热'}）；annotation_status：`{r['annotation_status']}`")
        notes = r["csv_notes"].replace("\n", " ")
        A(f"- CSV notes（原样）：{notes if notes else '（空）'}")
        if r["candidates"]:
            A(f"- 候选(非GT)：**{len(r['candidates'])} 个**（YW-l，conf≥0.03；绿框编号一致）")
            A("")
            A("| 编号 | cls | conf | xyxy（原图） | 来源 | 合并的原始命中 |")
            A("|---|---|---:|---|---|---|")
            for c in r["candidates"]:
                hits_txt = "；".join(
                    f"`{h['source']}` {fnum(h['conf'])} [{xyxy_text(h['xyxy'])}]" for h in c["all_hits"]
                )
                tag = "+".join(c["source_labels"])
                A(f"| {CIRC[c['no'] - 1]} | {c['cls']} | {fnum(c['conf'])} | {xyxy_text(c['xyxy'])} | {tag}（`{c['source']}`） | {hits_txt} |")
            A("")
            if any(c["n_hits_merged"] > 1 for c in r["candidates"]):
                A("- 合并说明：同物体不同视角的命中按 class-agnostic IoU≥0.5 合并为同一个编号；代表框取置信度最高的一条。")
        else:
            A(f"- 候选(非GT)：**无 ≥0.03 候选**（本格不画绿框）；YW-l 全图最高仅 **{r['below_threshold_max_conf']:.4f}**（低于显示阈值，未画）。")
        if r["below_threshold_hits"]:
            A(f"- 低于 0.03（未画、非候选，仅记录）：" + "；".join(
                f"`{h['source']}` {h['cls']} {fnum(h['conf'])} [{xyxy_text(h['xyxy'])}]" for h in r["below_threshold_hits"]
            ))
        A(f"- sweep 全图命中（class/conf，无xyxy）：@0.03 = {len(sweep_hits['0.03'][ci])} 个" + (f"（{'; '.join(h[0] + ' ' + fnum(h[1]) for h in sweep_hits['0.03'][ci])}）" if sweep_hits['0.03'][ci] else "") + f"；@0.05 = {len(sweep_hits['0.05'][ci])} 个" + (f"（{'; '.join(h[0] + ' ' + fnum(h[1]) for h in sweep_hits['0.05'][ci])}）" if sweep_hits['0.05'][ci] else "") + "。")
        ex = r["existing_models_tiled_probe"]
        A(f"- 既有 heat 专项模型瓦片探针（lab_items/chemeq25, tiles2x2）：`lab_items` {len(ex['lab_items_tiles2x2'])} 框、`chemeq25` {len(ex['chemeq25_tiles2x2'])} 框（全空，未画）。")
        A(f"- 建议回复：`{r['reply_template']}`")
        A("")

    A("## 5. 候选来源、交叉核验与边界")
    A("")
    A("1. **原GT来源**：`reports/fusion/a3_labeling_filled.csv`；8行 `image_id`/`width`/`height`/`heat_source_count_gt`/`active_heat_visible` 与 diagnostic JSON 逐项一致（脚本断言：image/gt/active）。")
    A("2. **YW-l 全图 xyxy**：`reports/fusion/a3_heat_lowconf_diagnostic.json` 的 `rows[].yw[]`：8张 heat 正例每个 `[cls, conf, xyxy]`，为 conf0.01 全图诊断；本表取 conf≥0.03 者。")
    A("3. **sweep 只是交叉核验**：`reports/fusion/a3_openvocab_heat_lowconf_sweep.json` 的 threshold rows 只有 class/conf，**没有 xyxy**（因此不能用它画框）。脚本逐阈值 0.02/0.03/0.04/0.05/0.06/0.08/0.1/0.15/0.2/0.25 核对：sweep 的每图 hit 多重集 == diagnostic `yw[]` 中 conf≥该阈值者，全部一致；故 full-frame 候选完整性与 xyxy 取自 diagnostic，sweep 仅佐证命中数。")
    A("4. **YW-l 瓦片探针**：`reports/fusion/a3_yw_l_heat_tiled_probe.json` 的 `per_image_boxes`（full / tiles2x2 / tiles3x3，conf≥0.25，10% overlap，NMS0.5，imgsz640 CPU）。对这8张、conf≥0.03 的命中只有：")
    for t in data["crosschecks"]["tiled_probe_at_or_above_display_threshold"]["per_image"]:
        if t["hits"]:
            A(f"   - {t['contact_index']}：" + "；".join(f"`{h['cfg']}` {h['cls']} {fnum(h['conf'])} [{xyxy_text(h['xyxy'])}]" for h in t["hits"]))
    A("   - 其它6张与 tiles3x3 均为空。`#06` 的 full .356 / tiles2x2 .539 与 diagnostic .3555 是同一物体（IoU≥0.5），合并为候选①（取 .539 为代表）；`#43` 的 tiles2x2 .390 是 full 命中(.0907)之外的新增候选，按分排序后编号为①（full .0907 为②）。")
    A("5. **既有 heat 专项模型**：`reports/fusion/a3_heat_tiled_existing_models_probe.json` 的 `lab_items_tiles2x2` 与 `chemeq25_tiles2x2` 对这8张全部为 `[]`（0框）——作为“现有模型给不出候选”的反证记录；未画。")
    A("6. **模型背景（来自原JSON metrics，非本表验收）**：YW-l 瓦片探针 conf0.25 在43张 heat numeric 图上 full tp1/fn9（anyhit 1/8）、tiles2x2 tp2/fn8（anyhit 2/8）、tiles3x3 tp0/FP1/fn10（anyhit 0/8）——零样本候选很弱，**候选大概率错/漏**，这正是需要人工框的原因。候选框仅作“指位置”的辅助，不能当GT、不能拿来做召回分母。")
    A("7. **diagnostic 中其它低分字段**：`lab` 全空；`chemeq` 仅 #39 有 2 条（0.0219/0.0104，均<0.03）。不属于本次 YW-l 候选池，未画；JSON 的 `below_threshold_hits` 只收 YW-l(diag yw + tiled probe) 命中。")
    A("8. **阈值/默认/blind**：未训练；未调阈值/默认；0.03 仅本表显示阈值；未读/未改 blind 数据；未改任何已有 CSV/JSON/PNG；只写 `scripts/make_heat_review_sheet_r743.py` 与三份 `reports/fusion/heat_review_sheet_r743.*`。")
    A("")
    A("## 6. 本表的限制（请 Lead/用户不要误读）")
    A("")
    A("- 表头 `原GT热源` 是**原GT场景计数**（用户此前所报），不是框标注；本表要用户补的是“热源在哪（框/方位）+ active 确认”，**不会自动改原GT计数**。用户若回复总数不同，应作为新的人工更正后续单独入账（本任务不动 CSV）。")
    A("- 候选框全为 **YW-l 模型候选(非GT)**；绿框可能盖住/偏离真实热源，也可能漏掉真实热源。")
    A("- `#08`、`#34` 没有 ≥0.03 候选（best 0.0112 / 0.0254，未画），用户必须直接描述位置或画框。")
    A("- 候选类别名（如 `hot plate`、`alcohol lamp`、`heating mantle`）是 YW-l 开放词表输出，不一定符合图中真实器物件名/中文习惯；仅作候选描述。")
    A("- 单张 PNG 为 2列×4行（两张2×2上下拼）；如果 Lead 更希望拆成两张独立 PNG 或每张严格 2×2×2 文件，需要 Lead 明确后另改（本次受写文件 scope 限制只出 `heat_review_sheet_r743.png` 一张）。")
    A("")
    A("## 7. 交接 / 下一步")
    A("")
    A("- Lead 审核本表（PNG 可读性、候选标注非GT是否醒目、模板是否好回）。")
    A("- 审核通过后：发 PNG + 第3节回复模板/说明给用户；用户回复后（例如 `#06：热源1=候选①；active=否；总数=1`），再据此生成/补热源 bbox GT 与 active 复核记录（另行任务，不在本表写 CSV）。")
    A("- 相关文件：`heat_review_sheet_r743.png`、`heat_review_sheet_r743.json`（逐图 image_rect/candidates/all_hits/sheet_px_rect、模板 lines、crosschecks）。")
    A("")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()

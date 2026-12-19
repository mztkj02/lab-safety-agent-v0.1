"""Batch B human confirmation sheets for the 22 remaining AI-estimated missing boxes (r765).

Reads object GT v4 remaining_ai_missing_boxes; codes B1..B22 in v4 per_image order.
PNG has only box + code + contact/box id; NO AI confidence/advice drawn.
"""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
V4 = F / "a3_object_gt_v4.json"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
OUT_PNG1 = F / "missing_remaining22_review_sheet_B1_B11_r765.png"
OUT_PNG2 = F / "missing_remaining22_review_sheet_B12_B22_r765.png"
OUT_MD = F / "missing_remaining22_review_sheet_r765.md"
OUT_JSON = F / "missing_remaining22_review_sheet_r765.json"
W = 1800; MX = 26; GAP = 22; COLW = (W - 2 * MX - GAP) // 2
CELL_H = 610; IMG_H = 522; TOP = 190; FOOT = 150
BG = (13, 17, 21); CBG = (25, 31, 38); CB = (52, 63, 74); RBG = (7, 9, 11)
GREEN = (0, 255, 102); WHITE = (245, 248, 250); MUTED = (165, 176, 188); AMBER = (255, 206, 84)


def build_items():
    d = json.loads(V4.read_text(encoding="utf-8"))
    items = []
    for im in d["per_image"]:
        for b in im["remaining_ai_missing_boxes"]:
            items.append({"code": f"B{len(items)+1}", "contact_index": im["contact_index"], "image": im["image"], "image_path": im["image_path"],
                          "box_id": b["box_id"], "ai_id": b.get("ai_id"), "xyxy": [float(x) for x in b["xyxy"]], "confidence": b.get("confidence"),
                          "container_certainty": b.get("container_certainty"), "description": b.get("description")})
    assert len(items) == 22, len(items)
    return items


def crop_for(bbox, w, h):
    x1, y1, x2, y2 = bbox
    bw, bh = x2 - x1, y2 - y1
    pad = max(48.0, 0.55 * max(bw, bh))
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    side_w = max(bw + 2 * pad, 240.0); side_h = max(bh + 2 * pad, 180.0)
    # target aspect 850x500
    aspect = 850 / 500
    if side_w / side_h < aspect: side_w = side_h * aspect
    else: side_h = side_w / aspect
    # expand if image smaller? keep crop within image; if crop larger than image use full image
    cw = min(side_w, float(w)); ch = min(side_h, float(h))
    # maintain aspect as much as possible while staying in image; anchor center
    cx = min(max(cx, cw / 2), w - cw / 2); cy = min(max(cy, ch / 2), h - ch / 2)
    cx1 = int(round(cx - cw / 2)); cy1 = int(round(cy - ch / 2)); cx2 = int(round(cx + cw / 2)); cy2 = int(round(cy + ch / 2))
    cx1 = max(0, cx1); cy1 = max(0, cy1); cx2 = min(w, int(round(cx2))); cy2 = min(h, int(round(cy2)))
    assert cx1 <= x1 and cy1 <= y1 and cx2 >= x2 and cy2 >= y2, (bbox, (cx1, cy1, cx2, cy2))
    return (cx1, cy1, cx2, cy2)


def draw_round(draw, box, fill, outline=None, r=14, width=2):
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def render(items, part_png, sheet_no):
    nrows = 6; H = TOP + nrows * CELL_H + (nrows - 1) * 14 + FOOT
    img = Image.new("RGB", (W, H), BG); dr = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT_BOLD, 38); f_sub = ImageFont.truetype(FONT_REG, 24); f_small = ImageFont.truetype(FONT_REG, 20)
    f_code = ImageFont.truetype(FONT_BOLD, 30); f_meta = ImageFont.truetype(FONT_BOLD, 24); f_note = ImageFont.truetype(FONT_REG, 21)
    dr.text((MX, 22), f"Batch B（{sheet_no}/2）：这些框是不是独立容器？", font=f_title, fill=WHITE)
    dr.text((MX, 76), "请按编号回：留 / 删 / 调（B1留；B2删…）；调整写原图坐标 [x1,y1,x2,y2]；不确定写“不确定”。", font=f_sub, fill=MUTED)
    # legend with neon box
    dr.rectangle((MX, 120, MX + 42, 138), fill=GREEN); dr.text((MX + 54, 114), "绿框 = 待确认候选（AI估计，不是人画框）", font=f_small, fill=GREEN)
    dr.text((MX + 640, 114), "只是确认“是否独立容器”，不是风险验收；不用解释理由。", font=f_small, fill=AMBER)
    dr.text((MX, 150), "对象GT v4剩余22个未复核AI缺框（7图：B1–B11 第一张；B12–B22 第二张）。", font=f_small, fill=MUTED)
    for idx, it in enumerate(items):
        row, col = divmod(idx, 2)
        x0 = MX + col * (COLW + GAP); y0 = TOP + row * (CELL_H + 14)
        draw_round(dr, (x0, y0, x0 + COLW, y0 + CELL_H), CBG, CB, r=16, width=2)
        # header band
        badge = (x0 + 14, y0 + 10, x0 + 96, y0 + 56)
        draw_round(dr, badge, GREEN, r=10)
        dr.text((badge[0] + 14, badge[1] + 5), it["code"], font=f_code, fill=(0, 20, 8))
        dr.text((x0 + 110, y0 + 17), f"{it['contact_index']} · 原框 {it['box_id']}", font=f_meta, fill=WHITE)
        # image region
        rx0, ry0 = x0 + 12, y0 + 66; rw, rh = COLW - 24, IMG_H
        dr.rectangle((rx0, ry0, rx0 + rw, ry0 + rh), fill=RBG)
        src = ROOT / it["image_path"]
        with Image.open(src) as im:
            im = im.convert("RGB"); iw, ih = im.size
            c = crop_for(it["xyxy"], iw, ih)
            crop = im.crop(c)
            cw, ch = crop.size; scale = min(rw / cw, rh / ch); nw, nh = max(1, int(cw * scale)), max(1, int(ch * scale))
            crop = crop.resize((nw, nh), Image.LANCZOS)
            ox = rx0 + (rw - nw) // 2; oy = ry0 + (rh - nh) // 2
            img.paste(crop, (ox, oy))
        # bbox scaled
        sx = nw / cw; sy = nh / ch
        bx1 = ox + (it["xyxy"][0] - c[0]) * sx; by1 = oy + (it["xyxy"][1] - c[1]) * sy
        bx2 = ox + (it["xyxy"][2] - c[0]) * sx; by2 = oy + (it["xyxy"][3] - c[1]) * sy
        # black halo + green
        dr.rectangle((bx1 - 3, by1 - 3, bx2 + 3, by2 + 3), outline=(0, 0, 0), width=6)
        dr.rectangle((bx1, by1, bx2, by2), outline=GREEN, width=4)
        # small code tag at top-left of image region
        tag = f"{it['code']} · {it['box_id']}"
        tb = dr.textbbox((0, 0), tag, font=f_small); tw = tb[2] - tb[0] + 16
        draw_round(dr, (rx0 + 8, ry0 + 8, rx0 + 8 + tw, ry0 + 40), (0, 0, 0), GREEN, r=6, width=2)
        dr.text((rx0 + 16, ry0 + 11), tag, font=f_small, fill=GREEN)
        # bottom note inside cell (no conf/advice)
        dr.text((x0 + 14, y0 + 66 + IMG_H + 8), f"图 {it['image']} ｜ 原框 {it['box_id']}（AI估计框；只确认是否独立容器）", font=f_small, fill=MUTED)
    # footer
    fy = H - FOOT + 14
    dr.line((MX, fy - 8, W - MX, fy - 8), fill=CB, width=2)
    dr.text((MX, fy + 4), "回复格式：B1留；B2删；B3调 [x1,y1,x2,y2]；…（不确定写“不确定”）", font=f_sub, fill=AMBER)
    dr.text((MX, fy + 46), "注意：A3/A6已确认是独立容器；本批B1–B22是剩余未复核AI缺框；A3/A6不在此表。", font=f_note, fill=MUTED)
    dr.text((MX, fy + 80), "这些B框大多是高/中置信AI估计（Kimi），只确认“是否独立容器”；不是风险验收。", font=f_note, fill=MUTED)
    img.save(part_png, format="PNG", optimize=True)
    return H, [(c, c2) for c, c2 in [(it["code"], it["box_id"]) for it in items]]


def main():
    items = build_items()
    s1 = items[:11]; s2 = items[11:]
    h1, _ = render(s1, OUT_PNG1, 1); h2, _ = render(s2, OUT_PNG2, 2)
    # manifest with crops and original dims
    manifest = {"schema": "missing-remaining22-review-sheet-r765-v1", "generated_at": "2026-12-20T04:30:00+08:00", "source": "reports/fusion/a3_object_gt_v4.json remaining_ai_missing_boxes", "n": 22,
                "sheets": [{"file": OUT_PNG1.name, "codes": [x["code"] for x in s1], "height": h1}, {"file": OUT_PNG2.name, "codes": [x["code"] for x in s2], "height": h2}], "items": []}
    for it in items:
        with Image.open(ROOT / it["image_path"]) as im: iw, ih = im.size
        c = crop_for(it["xyxy"], iw, ih); d = dict(it); d.update({"orig_width": iw, "orig_height": ih, "crop_xyxy": list(c)}); manifest["items"].append(d)
    OUT_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# Batch B 人工确认图（r765；剩余22个AI缺框）", "", "- **只确认是否独立容器**；不是风险验收；A3/A6已在r764确认，不在此表。", "- 产物：`missing_remaining22_review_sheet_B1_B11_r765.png`（B1–B11）、`missing_remaining22_review_sheet_B12_B22_r765.png`（B12–B22）；每格=原图padded crop放大+绿原框+编号；PNG**不含AI置信/建议**。", "- 回复：`B1留；B2删；B3调 [x1,y1,x2,y2]；…`（不确定写“不确定”）。", "", "| 编号 | 图 | 原框 | 原bbox xyxy | 原conf/certainty（仅清单，PNG不显示） | 说明 |", "|---|---|---|---|---|---|"]
    for it in items:
        md.append(f"| {it['code']} | {it['contact_index']} | {it['box_id']} | {it['xyxy']} | {it['confidence']}/{it['container_certainty']} | {(it['description'] or '')[:50]} |")
    md += ["", "## 来源/边界", "- 来自对象GT v4 `remaining_ai_missing_boxes`：共22个，分布在#37(2)、#22(4)、#36(4)、#32(1)、#01(4)、#39(4)、#17(3)。", "- 全是Kimi AI估计框（非人画框）；用户确认的是“是否独立容器”，bbox坐标不因确认而变成人工手画。", "- 未改GT/v4/CSV/blind/gold；只备表，不替用户回。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"n": len(items), "sheets": [{"file": OUT_PNG1.name, "h": h1}, {"file": OUT_PNG2.name, "h": h2}], "codes": [it["code"] + ":" + it["contact_index"] + "/" + it["box_id"] for it in items]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

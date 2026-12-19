"""Heat-source / active human confirmation sheet (8 images, 10 Kimi AI heat boxes T1-T10), r765.
Shows only original image + Kimi AI candidate boxes with T codes; no old GT/active/confidence/advice to avoid bias.
"""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
SRC = F / "kimi_heat_bboxes_r746.json"
OUT_PNG = F / "heat_review_sheet_T1_T10_r765.png"; OUT_MD = F / "heat_review_sheet_T1_T10_r765.md"; OUT_JSON = F / "heat_review_sheet_T1_T10_r765.json"
FR = r"C:\Windows\Fonts\msyh.ttc"; FB = r"C:\Windows\Fonts\msyhbd.ttc"
W = 1800; MX = 26; GAP = 22; COLW = (W - 2 * MX - GAP) // 2; CELL_H = 620; IMG_H = 520; TOP = 196; FOOT = 150
BG = (13, 17, 21); CBG = (25, 31, 38); CB = (52, 63, 74); RBG = (6, 8, 10); GREEN = (0, 255, 102); WHITE = (245, 248, 250); MUTED = (165, 176, 188); AMBER = (255, 206, 84)


def main():
    d = json.loads(SRC.read_text(encoding="utf-8"))
    items = []
    for im in d["per_image"]:
        for hs in im["heat_sources"]:
            items.append({"code": f"T{len(items)+1}", "contact_index": im["contact_index"], "image": im["image"], "width": im["width"], "height": im["height"],
                          "xyxy": [float(x) for x in hs["bbox_xyxy"]], "type": hs.get("type"), "description": hs.get("description")})
    assert len(items) == 10 and len(d["per_image"]) == 8
    rows = 4; H = TOP + rows * CELL_H + (rows - 1) * 14 + FOOT
    img = Image.new("RGB", (W, H), BG); dr = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FB, 38); f_sub = ImageFont.truetype(FR, 24); f_code = ImageFont.truetype(FB, 28); f_meta = ImageFont.truetype(FB, 24); f_small = ImageFont.truetype(FR, 20); f_note = ImageFont.truetype(FR, 21)
    dr.text((MX, 22), "热源 / active 人工确认（8图，T1–T10；可选任务）", font=f_title, fill=WHITE)
    dr.text((MX, 76), "绿框=Kimi AI估计的热源候选（不是人画框、不是答案，可能错/漏）；请逐框回：留/删/调；并给每图 active=yes/no（或写“不确定”）。", font=f_sub, fill=MUTED)
    dr.rectangle((MX, 120, MX + 42, 138), fill=GREEN); dr.text((MX + 54, 114), "T# 绿框 = 待确认热源候选", font=f_small, fill=GREEN)
    dr.text((MX + 470, 114), "active=明火/通电加热/发热指示/刚熄≤15s；静置锅不算active。", font=f_small, fill=AMBER)
    dr.text((MX, 150), "本表不显示旧GT/置信/active标签；只请你按图判断。回复例：T1留；T2删；#08 active yes；其余active no；#06总数1。", font=f_small, fill=MUTED)
    by_img = {}
    for it in items: by_img.setdefault(it["contact_index"], []).append(it)
    for idx, imeta in enumerate(d["per_image"]):
        ci = imeta["contact_index"]; row, col = divmod(idx, 2); x0 = MX + col * (COLW + GAP); y0 = TOP + row * (CELL_H + 14)
        dr.rounded_rectangle((x0, y0, x0 + COLW, y0 + CELL_H), radius=16, fill=CBG, outline=CB, width=2)
        its = by_img.get(ci, [])
        codes = ",".join(x["code"] for x in its)
        dr.rounded_rectangle((x0 + 14, y0 + 10, x0 + 100, y0 + 56), radius=10, fill=GREEN)
        dr.text((x0 + 24, y0 + 13), ci, font=f_code, fill=(0, 20, 8))
        dr.text((x0 + 112, y0 + 17), f"候选 {len(its)} 个：{codes}", font=f_meta, fill=WHITE)
        rx0, ry0, rw, rh = x0 + 12, y0 + 66, COLW - 24, IMG_H
        dr.rectangle((rx0, ry0, rx0 + rw, ry0 + rh), fill=RBG)
        with Image.open(ROOT / imeta["image"]) as pic:
            pic = pic.convert("RGB"); iw, ih = pic.size
            sc = min(rw / iw, rh / ih); nw, nh = max(1, int(iw * sc)), max(1, int(ih * sc))
            pic2 = pic.resize((nw, nh), Image.LANCZOS); ox = rx0 + (rw - nw) // 2; oy = ry0 + (rh - nh) // 2
            img.paste(pic2, (ox, oy))
        for it in its:
            x1, y1, x2, y2 = it["xyxy"]; bx1 = ox + x1 * nw / iw; by1 = oy + y1 * nh / ih; bx2 = ox + x2 * nw / iw; by2 = oy + y2 * nh / ih
            dr.rectangle((bx1 - 3, by1 - 3, bx2 + 3, by2 + 3), outline=(0, 0, 0), width=6)
            dr.rectangle((bx1, by1, bx2, by2), outline=GREEN, width=4)
            tb = dr.textbbox((0, 0), it["code"], font=f_code); tw = tb[2] - tb[0] + 16
            tx = min(max(rx0 + 6, bx1), rx0 + rw - tw - 6); ty = max(ry0 + 6, by1 - 40)
            dr.rounded_rectangle((tx, ty, tx + tw, ty + 38), radius=7, fill=(0, 0, 0), outline=GREEN, width=2)
            dr.text((tx + 8, ty + 3), it["code"], font=f_code, fill=GREEN)
        dr.text((x0 + 14, y0 + 66 + IMG_H + 10), f"# {ci} ｜ 请回：{codes or '—'} 留/删/调；本图 active= yes / no / 不确定；总数=___", font=f_small, fill=AMBER)
    fy = H - FOOT + 14
    dr.line((MX, fy - 8, W - MX, fy - 8), fill=CB, width=2)
    dr.text((MX, fy + 4), "回复例：T1留；T2删；T3调[原图x1,y1,x2,y2]；#08 active yes；#43 active yes；其余 no/不确定。", font=f_sub, fill=AMBER)
    dr.text((MX, fy + 46), "只确认“热源框/active”；不是风险验收；不公开；若觉得不可判就写“跳过/不确定”。", font=f_note, fill=MUTED)
    dr.text((MX, fy + 80), "T编号按图序：#06 T1；#08 T2；#10 T3；#33 T4；#34 T5；#35 T6；#39 T7；#43 T8–T10。", font=f_note, fill=MUTED)
    img.save(OUT_PNG, format="PNG", optimize=True)
    manifest = {"schema": "heat-review-sheet-T1-T10-r765-v1", "generated_at": "2026-12-20T04:50:00+08:00", "source": "reports/fusion/kimi_heat_bboxes_r746.json (AI weak labels; not human GT)", "png": OUT_PNG.name, "png_size": list(img.size), "n_boxes": 10, "n_images": 8, "mapping": {"per_image": [{"contact_index": im["contact_index"], "image": im["image"], "codes": [x["code"] for x in by_img.get(im["contact_index"], [])]} for im in d["per_image"]]}, "items": items, "limits": ["Kimi AI estimated boxes only; not human GT; user confirmation needed to become human-confirmed heat boxes.", "PNG intentionally omits old GT/active/confidence; asks user to judge from image.", "Heat specialist training still tiny (8 images/10 heat objects); not acceptance."]}
    OUT_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 热源/active人工确认表 T1–T10（r765；可选任务）", "", "- 图：`heat_review_sheet_T1_T10_r765.png`（1800×%d；8图/10个Kimi AI热源候选T1–T10）；Kimi弱标签非人画框、非答案；PNG不含旧GT/active/置信。" % img.size[1], "- 回复：`T1留；T2删；T3调[x1,y1,x2,y2]；#08 active yes；#43 active yes；其余active no/不确定`。", "", "| 编号 | 图 | 原bbox | Kimi描述 |", "|---|---|---|---|"]
    for it in items:
        md.append(f"| {it['code']} | {it['contact_index']} | {it['xyxy']} | {it['type']} — {(it['description'] or '')[:60]} |")
    md += ["", "- 热源原GT=10（8图；active原GT仅#08/#43）；本表由你确认后才更新热源框/active；不改旧CSV，非验收。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"png": OUT_PNG.name, "size": img.size, "bytes": OUT_PNG.stat().st_size, "mapping": manifest["mapping"]["per_image"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

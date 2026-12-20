"""r783 priority 10 human review sheet: food2 + spill5 + packaging3 from r783 combined candidates."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports" / "fusion"
OUT = F / "r783_human_review_10.png"; OUTJ = F / "r783_human_review_10.json"; OUTM = F / "r783_human_review_10.md"
FR = r"C:\Windows\Fonts\msyh.ttc"; FB = r"C:\Windows\Fonts\msyhbd.ttc"
items_src = {}
for fp in (ROOT / "data/real_ehs_expansion_r783/datasets/manifest.json", ROOT / "data/real_ehs_expansion_r783/epa_extra/manifest.json"):
    d = json.loads(fp.read_text(encoding="utf-8")); d = d.get("items") if isinstance(d, dict) else d
    for x in d: items_src[x["id"]] = x
ST = {
 "F1": ("epa_chemicals_above_utensils", "food_or_drink?", "化学品瓶在架子上，下方是杯子/马克杯/餐盘/餐具（学校实验室柜）。没有真的在吃喝；餐具暴露在化学品储存区。"),
 "F2": ("epa_mercury_jars_above_sink", "food_or_drink?", "实验室水槽边放着杯子/餐盘/餐具，上方柜子曾放汞罐/化学品。没有真的吃喝；餐具暴露。"),
 "S1": ("labshield_164_head", "spill_or_obstruction?", "台面上可见一片液渍（LabShield标注三氯硅烷泄漏）；有液滩但没堵通道/出口。"),
 "S2": ("epaextra_004", "spill_or_obstruction?", "美术教室桌下地面可见豌豆大汞珠；真实事故照；没堵通道/出口。"),
 "S3": ("epaextra_007", "spill_or_obstruction?", "美术教室木地板上散落小汞珠；可见泄漏珠；没堵通道/出口。"),
 "S4": ("epaextra_011", "spill_or_obstruction?", "焊接车间金属台面上可见汞珠（近景，旁边有工具）；没堵通道/出口。"),
 "S5": ("epa_big_piney_mercury_spill", "spill_or_obstruction?", "学校实验室储物架上有汞珠/汞滴和小滩（旁边有Baking Soda盒/瓶）；可见泄漏但没堵通道/出口。"),
 "P1": ("labshield_082_head", "packaging_damage?", "台面金属托盘旁一个玻璃烧杯边缘缺口/破损（LabShield标注chipped beaker）；没看到内容暴露/泄漏。"),
 "P2": ("epaextra_002", "packaging/spill?", "学校实验室储物间：caption称“碎裂的汞瓶和泄漏点”；画面为货架/地面杂物，碎瓶/液滩不清晰。"),
 "P3": ("labshield_055_head", "packaging_damage?", "通风橱内杂乱开放试剂+破损玻璃器皿；画面无清晰液滩；注释称泄漏但不可视。"),
}
W = 1800; MX = 26; GAP = 22; COLW = (W - 2 * MX - GAP) // 2; CELL_H = 560; TOP = 196; FOOT = 170; BG = (13, 17, 21); CBG = (25, 31, 38); CB = (52, 63, 74); WHITE = (245, 248, 250); MUTED = (165, 176, 188); AMBER = (255, 206, 84); GREEN = (0, 255, 102)


def wrap(dr, text, font, maxw):
    out = []; cur = ""
    for ch in text:
        if ch == "\n": out.append(cur); cur = ""; continue
        if dr.textlength(cur + ch, font=font) <= maxw: cur += ch
        else: out.append(cur); cur = ch
    if cur: out.append(cur)
    return out


rows = 5; H = TOP + rows * CELL_H + (rows - 1) * 14 + FOOT
im = Image.new("RGB", (W, H), BG); dr = ImageDraw.Draw(im)
ft = ImageFont.truetype(FB, 37); fs = ImageFont.truetype(FR, 22); fh = ImageFont.truetype(FB, 25); fb = ImageFont.truetype(FB, 21); fn = ImageFont.truetype(FR, 18)
dr.text((MX, 14), "r783 新数据优先10条 · 人工裁决（F1–F2 / S1–S5 / P1–P3）", font=ft, fill=WHITE)
dr.text((MX, 64), "来源：EPA真实学校实验室汞泄漏事故照（Big Piney/Lead SD）+ LabShield摆拍实验台（Apache-2.0）。全部是我首筛partial，未共识/未gold。", font=fs, fill=MUTED)
dr.text((MX, 98), "5A spill_or_obstruction = 可见液体滩/正在泄漏 + 明确阻挡通道/出口（陈旧干渍只人审）；6A packaging_damage = 包装破裂 + 内容暴露；", font=fs, fill=MUTED)
dr.text((MX, 130), "4B food_or_drink = 已开封/食用/暴露的食品饮料；食品在试剂柜归reagent_management。PPE已豁免。", font=fs, fill=MUTED)
dr.text((MX, 166), "回一行即可：F1 no；F2 no；S1 partial 仅spill；…（yes / partial / no + 类型；如“不算spill/不算food”就写no）。不裁也行。", font=fn, fill=GREEN)
keys = list(ST)
for i, k in enumerate(keys):
    sid, q, facts = ST[k]; m = items_src[sid]; rr, cc = divmod(i, 2); x0 = MX + cc * (COLW + GAP); y0 = TOP + rr * (CELL_H + 14)
    dr.rounded_rectangle((x0, y0, x0 + COLW, y0 + CELL_H), radius=16, fill=CBG, outline=CB, width=2)
    dr.rounded_rectangle((x0 + 12, y0 + 10, x0 + 82, y0 + 54), radius=9, fill=AMBER); dr.text((x0 + 22, y0 + 14), k, font=fh, fill=(30, 20, 0))
    dr.text((x0 + 94, y0 + 18), f"{sid} · {str(m.get('title',''))[:52]}", font=fb, fill=WHITE)
    ix0, iy0, iw, ih = x0 + 14, y0 + 68, 380, 320; dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), fill=(6, 8, 10))
    try:
        pic = Image.open(ROOT / m["local_path"]).convert("RGB"); sc = min(iw / pic.width, ih / pic.height); nw, nh = max(1, int(pic.width * sc)), max(1, int(pic.height * sc)); pic = pic.resize((nw, nh), Image.LANCZOS); im.paste(pic, (ix0 + (iw - nw) // 2, iy0 + (ih - nh) // 2))
    except Exception as e: dr.text((ix0 + 8, iy0 + 40), f"ERR {e}", font=fn, fill=(255, 120, 120))
    dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), outline=CB, width=2)
    dr.text((ix0, iy0 + ih + 6), f"{sid} ｜ {str(m.get('license',''))[:44]}", font=fn, fill=MUTED)
    tx = ix0 + iw + 18; maxw = x0 + COLW - tx - 12; ty = y0 + 70
    dr.text((tx, ty), q, font=fb, fill=AMBER); ty += 30
    for ln in wrap(dr, facts, fn, maxw)[:9]: dr.text((tx, ty), ln, font=fn, fill=WHITE); ty += 26
    dr.rounded_rectangle((ix0, y0 + CELL_H - 74, x0 + COLW - 14, y0 + CELL_H - 14), radius=10, fill=(38, 32, 18), outline=AMBER, width=2)
    dr.text((ix0 + 12, y0 + CELL_H - 64), f"{k} 你的裁定：____（yes / partial / no + 类型）", font=fb, fill=AMBER)
fy = H - FOOT + 12; dr.line((MX, fy - 6, W - MX, fy - 6), fill=CB, width=2)
dr.text((MX, fy), "回复模板：F1 no；F2 no；S1 partial 仅spill；S2 partial 仅spill；S3 partial 仅spill；S4 partial 仅spill；S5 partial 仅spill；P1 partial 仅packaging；P2 partial 仅packaging；P3 partial 仅packaging", font=fb, fill=AMBER)
dr.text((MX, fy + 42), "重点：F1/F2餐具杯盘算不算food_or_drink？S系列汞珠/液渍没有堵出口，算不算spill？P系列破碎玻璃器皿算不算packaging_damage？", font=fn, fill=MUTED)
dr.text((MX, fy + 76), "只裁标签；非验收。裁后更新r783共识（是否加入holdout另按规则）。", font=fn, fill=GREEN)
im.save(OUT, format="PNG", optimize=True)
out = {"schema": "r783-human-review-10-v1", "n": 10, "items": [{"code": k, "sample_id": ST[k][0], "question": ST[k][1], "facts": ST[k][2], "image": items_src[ST[k][0]]["local_path"], "user_verdict": None} for k in keys], "reply_template": "F1 no; F2 no; S1 partial 仅spill; S2 partial 仅spill; S3 partial 仅spill; S4 partial 仅spill; S5 partial 仅spill; P1 partial 仅packaging; P2 partial 仅packaging; P3 partial 仅packaging"}
OUTJ.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
md = ["# r783 新数据优先10条人工裁决（F1–F2/S1–S5/P1–P3）", "", "- 图：`r783_human_review_10.png`；全部Lead首筛partial；EPA真实事故照+LabShield摆拍；未共识/未gold。", "", "| 编码 | sample | 问题 |", "|---|---|---|"]
for k in keys: md.append(f"| {k} | {ST[k][0]} | {ST[k][2]} |")
md += ["", "- 回复：F1 no；F2 no；S1 partial 仅spill；…（yes/partial/no+类型）。不裁也行。"]
OUTM.write_text("\n".join(md) + "\n", encoding="utf-8")
print(json.dumps({"png": OUT.name, "size": im.size, "bytes": OUT.stat().st_size}, ensure_ascii=False))

"""r780 heat8 human review sheet: 8 unresolved r775 heat candidates (E1-E8)."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
EXP = ROOT / "data" / "real_ehs_expansion_r775" / "heat"
OUT_PNG = F / "heat8_human_review_r780.png"; OUT_MD = F / "heat8_human_review_r780.md"; OUT_JSON = F / "heat8_human_review_r780.json"
FR = r"C:\Windows\Fonts\msyh.ttc"; FB = r"C:\Windows\Fonts\msyhbd.ttc"
W = 1800; MX = 26; GAP = 22; COLW = (W - 2 * MX - GAP) // 2; CELL_H = 600; TOP = 190; FOOT = 170
BG = (13, 17, 21); CBG = (25, 31, 38); CB = (52, 63, 74); WHITE = (245, 248, 250); MUTED = (165, 176, 188); AMBER = (255, 206, 84); GREEN = (0, 255, 102)
man = {x["id"]: x for x in json.loads((EXP / "manifest.json").read_text(encoding="utf-8"))["items"]}
ITEMS = [
 {"code": "E1", "sid": "extheat_004", "head": "蓝焰明火 + 近旁无标签塑料试剂/洗瓶、琥珀液", "votes": "Lead: partial heat｜DS×2: partial heat｜Kimi: yes reagent_management", "note": "明火确凿；Lead/DS认为没有“独立明确易燃物”→partial heat；Kimi认为无标签塑料试剂/洗瓶→reagent_management。"},
 {"code": "E2", "sid": "extheat_007", "head": "蒸馏装置（电热套+控制盒连线），无沸腾/指示", "votes": "Lead: partial heat｜DS×2: no｜Kimi: partial 无类型", "note": "静止图能否确认active heat/是否算partial；画面无沸腾、无冷凝、无读数。"},
 {"code": "E3", "sid": "extheat_013", "head": "油浴/热板亮屏+绿灯、冷凝液；粉红气球", "votes": "Lead: partial heat｜DS×2: partial heat｜Kimi: yes 无core7类型", "note": "热板亮灯+冷凝液→Kimi认为active；但附近只有不明棕色小杯/气球，无明确独立易燃物；是否算heat风险？"},
 {"code": "E4", "sid": "extheat_015", "head": "甲苯蒸馏（标题）：加热套+冷凝，瓶上无可读标签", "votes": "Lead: yes heat｜DS×2: partial heat｜Kimi: partial reagent_management", "note": "争点：甲苯是受热工艺液体本身，是否算“独立易燃物”？加热是否从静图确认？无标签瓶算不算试剂管理？"},
 {"code": "E5", "sid": "extheat_016", "head": "硝酸蒸馏（标题）：温度计/冷凝液滴；无独立易燃物", "votes": "Lead: partial heat｜DS×2: no｜Kimi: yes 无core7类型", "note": "active heat可能有（冷凝/温度计）；但硝酸是氧化剂/腐蚀酸非易燃→不应计flammable_near_heat。"},
 {"code": "E6", "sid": "extheat_017", "head": "分馏装置（电热套+橙色内容物），无沸腾/冷凝指示", "votes": "Lead: partial heat｜DS×2: no｜Kimi: partial 无类型", "note": "橙色内容物/辉光不足以确认active；无明确易燃物。"},
 {"code": "E7", "sid": "extheat_029", "head": "水浴两烧瓶：左瓶密集气泡、右瓶冷凝液滴；无标签试剂", "votes": "Lead: partial heat｜DS×2: no｜Kimi: yes 无core7类型", "note": "active heat明确（沸腾+冷凝）；但液体都在装置内、无独立明确易燃物→是否计heat？"},
 {"code": "E8", "sid": "extheat_034", "head": "9罐彩色明火直接放在木纹板（焰色演示）", "votes": "Lead: partial heat｜DS×2: no/out_of_scope｜Kimi: yes flammable_near_heat", "note": "Kimi认为木纹板是独立可燃物、明火距≈0→3B yes；DS认为燃料即火焰自身、无独立易燃物、演示场景→no。争点：木纹板算不算独立易燃物？"},
]


def wrap(dr, text, font, maxw):
    out = []; cur = ""
    for ch in text:
        if ch == "\n": out.append(cur); cur = ""; continue
        if dr.textlength(cur + ch, font=font) <= maxw: cur += ch
        else: out.append(cur); cur = ch
    if cur: out.append(cur)
    return out


def main():
    rows = 4; H = TOP + rows * CELL_H + (rows - 1) * 14 + FOOT
    im = Image.new("RGB", (W, H), BG); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FB, 38); fs = ImageFont.truetype(FR, 22); fh = ImageFont.truetype(FB, 25); fb = ImageFont.truetype(FB, 21); fn = ImageFont.truetype(FR, 18)
    dr.text((MX, 14), "heat8 未决候选 · 人工裁决（E1–E8）", font=ft, fill=WHITE)
    dr.text((MX, 66), "r775热源采集50张里首筛出的8条阳性候选（1 yes+7 partial）；四票：Lead + 2个DS会话 + Kimi Code，无共识→全部人审。", font=fs, fill=MUTED)
    dr.text((MX, 100), "3B口径：active heat（明火/通电加热/刚熄≤15s）+ 独立明确易燃物 + 同台面≤50cm；PPE按r773豁免。", font=fs, fill=MUTED)
    dr.text((MX, 138), "请逐条裁：yes / partial / no + 类型（flammable_near_heat / reagent_management / 无）。例：E1 partial 仅heat；E4 yes heat；E8 no。", font=fn, fill=GREEN)
    dr.text((MX, 164), "不裁也行（保持pending）；只用于内部标注，非验收。", font=fn, fill=AMBER)
    for i, it in enumerate(ITEMS):
        r, c = divmod(i, 2); x0 = MX + c * (COLW + GAP); y0 = TOP + r * (CELL_H + 14)
        dr.rounded_rectangle((x0, y0, x0 + COLW, y0 + CELL_H), radius=16, fill=CBG, outline=CB, width=2)
        dr.rounded_rectangle((x0 + 12, y0 + 10, x0 + 88, y0 + 54), radius=9, fill=AMBER); dr.text((x0 + 24, y0 + 14), it["code"], font=fh, fill=(30, 20, 0))
        dr.text((x0 + 100, y0 + 18), f"{it['sid']} · {man[it['sid']]['title'][:46]}", font=fb, fill=WHITE)
        ix0, iy0, iw, ih = x0 + 14, y0 + 68, 390, 340
        dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), fill=(6, 8, 10))
        p = ROOT / man[it["sid"]]["local_path"]
        try:
            pic = Image.open(p).convert("RGB"); sc = min(iw / pic.width, ih / pic.height); nw, nh = max(1, int(pic.width * sc)), max(1, int(pic.height * sc)); pic = pic.resize((nw, nh), Image.LANCZOS); im.paste(pic, (ix0 + (iw - nw) // 2, iy0 + (ih - nh) // 2))
        except Exception as e:
            dr.text((ix0 + 10, iy0 + 40), f"ERR {e}", font=fn, fill=(255, 120, 120))
        dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), outline=CB, width=2)
        dr.text((ix0, iy0 + ih + 6), f"{it['sid']} ｜ {man[it['sid']]['license']} ｜ {man[it['sid']]['width']}×{man[it['sid']]['height']}", font=fn, fill=MUTED)
        tx = ix0 + iw + 18; maxw = x0 + COLW - tx - 12; ty = y0 + 70
        for ln in wrap(dr, it["head"], fb, maxw)[:4]: dr.text((tx, ty), ln, font=fb, fill=WHITE); ty += 28
        ty += 6
        for ln in wrap(dr, it["votes"], fn, maxw)[:4]: dr.text((tx, ty), ln, font=fn, fill=AMBER); ty += 26
        ty += 6
        for ln in wrap(dr, it["note"], fn, maxw)[:7]: dr.text((tx, ty), ln, font=fn, fill=(210, 218, 226)); ty += 26
        dr.rounded_rectangle((ix0, y0 + CELL_H - 74, x0 + COLW - 14, y0 + CELL_H - 14), radius=10, fill=(38, 32, 18), outline=AMBER, width=2)
        dr.text((ix0 + 12, y0 + CELL_H - 64), f"{it['code']} 你的裁定：____（yes / partial / no + 类型）", font=fb, fill=AMBER)
    fy = H - FOOT + 12
    dr.line((MX, fy - 6, W - MX, fy - 6), fill=CB, width=2)
    dr.text((MX, fy), "回复模板：E1 partial 仅heat；E2 no；E3 partial 仅heat；E4 partial 仅heat；E5 no；E6 no；E7 partial 仅heat；E8 no（按你判断改）", font=fb, fill=AMBER)
    dr.text((MX, fy + 44), "或者回“heat8全部不纳入”/“按DS三票把E3/E4记partial heat”等都可以。只裁标签，非验收。", font=fn, fill=MUTED)
    dr.text((MX, fy + 80), "gold现在=0（这8条都pending）；你裁后更新扩展账本/决定是否加入holdout。", font=fn, fill=GREEN)
    im.save(OUT_PNG, format="PNG", optimize=True)
    out = {"schema": "r780-heat8-human-review-v1", "generated_at": "2026-12-20T18:10:00+08:00", "n": 8, "items": []}
    for it in ITEMS:
        r = man[it["sid"]]; out["items"].append({"code": it["code"], "sample_id": it["sid"], "image": r["local_path"], "license": r["license"], "title": r["title"], "head": it["head"], "votes": it["votes"], "note": it["note"], "user_verdict": None})
    out["reply_template"] = "E1 partial 仅heat; E2 no; E3 partial 仅heat; E4 partial 仅heat; E5 no; E6 no; E7 partial 仅heat; E8 no"
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# heat8 未决候选 人工裁决（E1–E8）", "", "- 图：`heat8_human_review_r780.png`；r775热源50张首筛8阳性（1 yes+7 partial）；四票无共识→待你裁；gold=0。", "", "| 编码 | sample | 画面/争点 | 四票 | 你的裁定 |", "|---|---|---|---|---|"]
    for it in ITEMS: md.append(f"| {it['code']} | {it['sid']} | {it['head']} | {it['votes']} | 待填 |")
    md += ["", "- 3B=active+独立明确易燃物同台≤50cm；PPE已豁免；只裁标签非验收。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"png": OUT_PNG.name, "size": im.size, "bytes": OUT_PNG.stat().st_size}, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""r776 human review sheet R1-R6: 6 Kimi-scout candidates (spill/packaging) where Lead vs Kimi second opinion differ."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
EXP = ROOT / "data" / "real_ehs_expansion_r776" / "missing_kimi"
OUT_PNG = F / "r776_human_review_6.png"; OUT_MD = F / "r776_human_review_6.md"; OUT_JSON = F / "r776_human_review_6.json"
FR = r"C:\Windows\Fonts\msyh.ttc"; FB = r"C:\Windows\Fonts\msyhbd.ttc"
W = 1800; MX = 26; GAP = 22; COLW = (W - 2 * MX - GAP) // 2; CELL_H = 570; TOP = 192; FOOT = 170
BG = (13, 17, 21); CBG = (25, 31, 38); CB = (52, 63, 74); WHITE = (245, 248, 250); MUTED = (165, 176, 188); AMBER = (255, 206, 84); GREEN = (0, 255, 102)
man = {x["id"]: x for x in json.loads((EXP / "manifest.json").read_text(encoding="utf-8"))["items"]}
ITEMS = [
 {"q": "R1", "sid": "extkimi_001", "votes": "Lead: partial + spill_or_obstruction｜Kimi Code: partial + []（都认为5A“明确堵通道/出口”不成立）", "facts": "实际NIH实验室汞泄漏：工作台面上大量反光汞珠/小汞池+棕绿色残留；画面看不到通道/出口，无法证明阻挡。", "q2": "你裁：是否算spill_or_obstruction？还是partial/不算（仅人审）？"},
 {"q": "R2", "sid": "extkimi_003", "votes": "Lead: partial + spill_or_obstruction｜Kimi Code: partial + []", "facts": "CDC/ATSDR学校科学教室汞清理演练：地毯上可见小亮汞珠（近景）；无通道/出口上下文。", "q2": "你裁：地毯汞珠是否算spill_or_obstruction？还是仅人审？"},
 {"q": "R3", "sid": "extkimi_004", "votes": "Lead: partial + spill_or_obstruction｜Kimi Code: partial + []", "facts": "演练：处置人员蹲在实验台旁过道，用吸附纸处理地面一小块浅色区域；是清理活动，是否“可见液滩+明确阻挡出口”两要件都不明确。", "q2": "你裁：清理中的区域算不算spill_or_obstruction？"},
 {"q": "R4", "sid": "extkimi_005", "votes": "Lead: partial + spill_or_obstruction｜Kimi Code: partial + []", "facts": "演练：戴手套的手在地面用白纸收集少量深色汞残留/污迹；分辨率低，可能是残留而非液滩；无通道/出口阻挡。", "q2": "你裁：手套收汞残留算不算spill_or_obstruction？"},
 {"q": "R5", "sid": "extkimi_009", "votes": "Lead: partial + packaging_damage（低置信，温度计非试剂包装）｜Kimi Code: yes + packaging_damage（0.99，断裂+汞暴露）", "facts": "EPA：破碎汞温度计——玻璃管明显断成两段，中间露出多颗金属汞珠。6A要求“包装破裂+内容暴露”；温度计算不算“包装”？", "q2": "你裁：R5 = yes / partial / no？类型 packaging_damage 还是不算？"},
 {"q": "R6", "sid": "extkimi_010", "votes": "Lead: partial + packaging_damage｜Kimi Code: partial + []（汞暴露明确，但断口不清）", "facts": "EPA：两支温度计旁有银白色汞沉积；下方温度计中段有可疑暗断口，但413×253分辨率下断裂/分离不明显。", "q2": "你裁：R6 = partial + packaging_damage，还是 partial 无类型 / no？"},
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
    rows = 3; H = TOP + rows * CELL_H + (rows - 1) * 14 + FOOT
    im = Image.new("RGB", (W, H), BG); dr = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FB, 38); fs = ImageFont.truetype(FR, 23); fh = ImageFont.truetype(FB, 25); fb = ImageFont.truetype(FB, 22); fn = ImageFont.truetype(FR, 19)
    dr.text((MX, 16), "r776 首次spill / packaging实验室候选 · 人工裁决（R1–R6）", font=ft, fill=WHITE)
    dr.text((MX, 68), "按r746：5A spill_or_obstruction = 可见液体滩/正在泄漏 + 明确阻挡通道/出口（陈旧残留只人审）；", font=fs, fill=MUTED)
    dr.text((MX, 100), "6A packaging_damage = 包装破裂 + 内容暴露（压皱/仅标签坏不算）。这批是汞泄漏/清理演练/破碎温度计，多为partial灰区。", font=fs, fill=MUTED)
    dr.text((MX, 138), "请逐条裁：yes / partial / no + 类型（spill_or_obstruction / packaging_damage / 无）。例：R1 partial 仅spill；R5 yes packaging；R2 no。", font=fn, fill=GREEN)
    dr.text((MX, 164), "仅内部标注；非验收。7张CDC为摆拍演练、EPA许可provisional。", font=fn, fill=AMBER)
    for i, it in enumerate(ITEMS):
        r, c = divmod(i, 2); x0 = MX + c * (COLW + GAP); y0 = TOP + r * (CELL_H + 14)
        dr.rounded_rectangle((x0, y0, x0 + COLW, y0 + CELL_H), radius=16, fill=CBG, outline=CB, width=2)
        dr.rounded_rectangle((x0 + 12, y0 + 10, x0 + 88, y0 + 54), radius=9, fill=AMBER); dr.text((x0 + 24, y0 + 14), it["q"], font=fh, fill=(30, 20, 0))
        dr.text((x0 + 100, y0 + 18), f"{it['sid']} · {man[it['sid']]['title'][:44]}", font=fb, fill=WHITE)
        ix0, iy0, iw, ih = x0 + 14, y0 + 68, 400, 330
        dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), fill=(6, 8, 10))
        p = ROOT / man[it["sid"]]["local_path"]
        try:
            pic = Image.open(p).convert("RGB"); sc = min(iw / pic.width, ih / pic.height); nw, nh = max(1, int(pic.width * sc)), max(1, int(pic.height * sc)); pic = pic.resize((nw, nh), Image.LANCZOS); im.paste(pic, (ix0 + (iw - nw) // 2, iy0 + (ih - nh) // 2))
        except Exception as e:
            dr.text((ix0 + 10, iy0 + 40), f"ERR {e}", font=fn, fill=(255, 120, 120))
        dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), outline=CB, width=2)
        dr.text((ix0, iy0 + ih + 6), f"{it['sid']} ｜ {man[it['sid']]['license']} ｜ {man[it['sid']]['width']}×{man[it['sid']]['height']}", font=fn, fill=MUTED)
        tx = ix0 + iw + 18; maxw = x0 + COLW - tx - 12; ty = y0 + 70
        for ln in wrap(dr, it["facts"], fn, maxw)[:8]: dr.text((tx, ty), ln, font=fn, fill=WHITE); ty += 27
        ty += 8
        for ln in wrap(dr, it["votes"], fn, maxw)[:6]: dr.text((tx, ty), ln, font=fn, fill=AMBER); ty += 27
        dr.rounded_rectangle((ix0, y0 + CELL_H - 80, x0 + COLW - 14, y0 + CELL_H - 14), radius=10, fill=(38, 32, 18), outline=AMBER, width=2)
        dr.text((ix0 + 12, y0 + CELL_H - 71), f"{it['q']} 你的裁定：____（yes / partial / no + 类型）", font=fb, fill=AMBER)
        dr.text((ix0 + 12, y0 + CELL_H - 42), it["q2"][:60], font=fn, fill=(235, 220, 170))
    fy = H - FOOT + 12
    dr.line((MX, fy - 6, W - MX, fy - 6), fill=CB, width=2)
    dr.text((MX, fy), "回复模板：R1 partial 仅spill；R2 no；R3 no；R4 no；R5 yes packaging；R6 partial 仅packaging（按你判断改）", font=fb, fill=AMBER)
    dr.text((MX, fy + 42), "要点：5A要求“可见泄漏 + 明确堵通道/出口”两件都成立；这批汞泄漏多在台面/地毯/过道局部，无明确堵出口 → 是否算spill由你定。", font=fn, fill=MUTED)
    dr.text((MX, fy + 76), "6A要求“包装破裂+内容暴露”；破碎温度计能否算“包装”请你定。只裁标签，非验收、不对外。", font=fn, fill=MUTED)
    dr.text((MX, fy + 110), "gold现在=0；你裁完这6条即可作为扩展金标（内部共识/人工裁决），更新扩展账本与holdout候选。", font=fn, fill=GREEN)
    im.save(OUT_PNG, format="PNG", optimize=True)
    out = {"schema": "r776-human-review-6-v1", "generated_at": "2026-12-20T15:25:00+08:00", "n": 6, "items": []}
    for it in ITEMS:
        r = man[it["sid"]]; out["items"].append({"code": it["q"], "sample_id": it["sid"], "image": r["local_path"], "license": r["license"], "facts": it["facts"], "votes": it["votes"], "user_verdict": None})
    out["reply_template"] = "R1 partial 仅spill; R2 no; R3 no; R4 no; R5 yes packaging; R6 partial 仅packaging"
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# r776 首次spill/packaging候选 人工裁决（R1–R6）", "", "- 图：`r776_human_review_6.png`；6条均为Lead vs Kimi Code第二票分歧（0/6严格一致）；gold目前=0。", "", "| 编码 | sample | Lead | Kimi Code | 你的裁定 |", "|---|---|---|---|---|"]
    for it in ITEMS:
        md.append(f"| {it['q']} | {it['sid']} | {it['votes'].split('｜')[0]} | {it['votes'].split('｜')[1] if '｜' in it['votes'] else ''} | 待填 |")
    md += ["", "- 5A=可见液体滩/正在泄漏+明确阻挡通道/出口；6A=包装破裂+内容暴露；PPE已豁免。", "- 你回复后：更新r776共识/扩展总账/holdout候选；非验收。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"png": OUT_PNG.name, "size": im.size, "bytes": OUT_PNG.stat().st_size}, ensure_ascii=False))


if __name__ == "__main__":
    main()

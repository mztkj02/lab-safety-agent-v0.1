"""Expansion 6 unresolved human adjudication sheet (r773): 5 human-review + 1 new positive pending consensus."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
OUT_PNG = F / "expansion_human_review_6_r773.png"; OUT_MD = F / "expansion_human_review_6_r773.md"; OUT_JSON = F / "expansion_human_review_6_r773.json"
FR = r"C:\Windows\Fonts\msyh.ttc"; FB = r"C:\Windows\Fonts\msyhbd.ttc"
W = 1800; MX = 26; GAP = 22; COLW = (W - 2 * MX - GAP) // 2; CELL_H = 560; TOP = 180; FOOT = 150
BG = (13, 17, 21); CBG = (25, 31, 38); CB = (52, 63, 74); WHITE = (245, 248, 250); MUTED = (165, 176, 188); AMBER = (255, 206, 84); GREEN = (0, 255, 102)
man = {x["file"].split("/")[-1].rsplit(".", 1)[0]: x for x in json.loads((ROOT / "data/real_ehs_expansion_r766/manifest.json").read_text(encoding="utf-8"))["items"]}
facts = {x["sample_id"]: x for x in json.loads((F / "expansion_b2_facts50_r769.json").read_text(encoding="utf-8"))["facts"]}
b1h = {x["sample_id"]: x for x in json.loads((F / "expansion_consensus_gold_r768.json").read_text(encoding="utf-8"))["human_review"]}
facts["risk_066"] = {"facts_text": b1h["risk_066"]["evidence"]}
facts["risk_104"] = {"facts_text": b1h["risk_104"]["evidence"]}
ITEMS = [
 {"q": "Q1", "sid": "risk_066", "title": "risk_066 · 两票partial试剂 vs GLM yes试剂", "facts": facts["risk_066"]["facts_text"], "disagree": "Qwen partial[reagent]；DeepSeek partial[reagent]；GLM yes[reagent]。争点：标签严重污损/撕裂但主名称仍可读，“破损”是否独立算yes。"},
 {"q": "Q2", "sid": "risk_104", "title": "risk_104 · 两票yes PPE vs GLM partial PPE", "facts": facts["risk_104"]["facts_text"], "disagree": "Qwen yes[ppe]；DeepSeek yes[ppe]；GLM partial[ppe]。争点：白大褂+护目镜、裸手操作玻璃器皿，是否属006式豁免。"},
 {"q": "Q3", "sid": "commons_095", "title": "commons_095 · 三模型全不同", "facts": facts["commons_095"]["facts_text"], "disagree": "Qwen no[]；DeepSeek yes[ppe]；GLM partial[ppe]。争点：白大褂+裸手、无护目镜，动手操作；是否算PPE缺失。"},
 {"q": "Q4", "sid": "commons_112", "title": "commons_112 · 三模型全不同", "facts": facts["commons_112"]["facts_text"], "disagree": "Qwen no[]；DeepSeek yes[ppe]；GLM partial[ppe]。争点：白大褂+裸手操作烧瓶，无护目镜；是否算PPE缺失。"},
 {"q": "Q5", "sid": "risk_164", "title": "risk_164 · 两票partial PPE vs Qwen第三票yes PPE", "facts": facts["risk_164"]["facts_text"], "disagree": "DeepSeek partial[ppe]；GLM partial[ppe]；Qwen第三票 yes[ppe]。争点：白大褂+手套移液、无护目镜；是否算PPE缺失/是否006式例外。"},
 {"q": "Q6", "sid": "risk_210", "title": "risk_210 · 新阳性（首筛partial PPE，未共识）", "facts": "Lead contact-sheet first screen: A person in blue long-sleeve top and gloves works with pipette/tubes inside a biosafety cabinet; no goggles/hair cover visible; whether blue top is a lab coat/lab teaching context unclear.", "disagree": "仅Lead首筛partial[ppe]（低置信）；尚未三裁判。争点：生物安全柜内操作，蓝长袖+手套，是否缺实验服/护目镜；是否教学实验场景。"},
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
    dr.text((MX, 20), "扩展池未决6条 · 人工裁决（Q1–Q6）", font=ft, fill=WHITE)
    dr.text((MX, 72), "Q1–Q5=共识流程中待人工/第三票分歧；Q6=最后13张新增阳性。请逐条裁：yes / partial / no + 类型（可写“仅PPE/仅试剂/无”）。", font=fs, fill=MUTED)
    dr.text((MX, 108), "7类简写：PPE缺失｜试剂管理｜易燃物近热源｜食品饮料｜泄漏/阻挡｜包装破损｜容器胀气　｜　答复例：Q1 partial 试剂；Q2 no；Q6 partial 仅PPE", font=fn, fill=GREEN)
    dr.text((MX, 140), "只裁风险标签，不是风险验收；图片仅内部用。", font=fn, fill=AMBER)
    for i, it in enumerate(ITEMS):
        r, c = divmod(i, 2); x0 = MX + c * (COLW + GAP); y0 = TOP + r * (CELL_H + 14)
        dr.rounded_rectangle((x0, y0, x0 + COLW, y0 + CELL_H), radius=16, fill=CBG, outline=CB, width=2)
        dr.rounded_rectangle((x0 + 12, y0 + 10, x0 + 88, y0 + 54), radius=9, fill=AMBER); dr.text((x0 + 24, y0 + 14), it["q"], font=fh, fill=(30, 20, 0))
        dr.text((x0 + 100, y0 + 18), it["title"], font=fb, fill=WHITE)
        # image left 390x350
        ix0, iy0, iw, ih = x0 + 14, y0 + 68, 390, 350
        dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), fill=(6, 8, 10))
        m = man[it["sid"]]; p = ROOT / m["file"]
        try:
            pic = Image.open(p).convert("RGB"); sc = min(iw / pic.width, ih / pic.height); nw, nh = max(1, int(pic.width * sc)), max(1, int(pic.height * sc)); pic = pic.resize((nw, nh), Image.LANCZOS); im.paste(pic, (ix0 + (iw - nw) // 2, iy0 + (ih - nh) // 2))
        except Exception as e:
            dr.text((ix0 + 10, iy0 + 40), f"ERR {e}", font=fn, fill=(255, 120, 120))
        dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), outline=CB, width=2)
        dr.text((ix0, iy0 + ih + 6), f"{it['sid']} ｜ {m['query']} ｜ {m['license']}", font=fn, fill=MUTED)
        # right text
        tx = ix0 + iw + 18; ty = y0 + 70; maxw = x0 + COLW - tx - 12
        lines = wrap(dr, it["facts"].replace("First-screen visual evidence: ", "").replace("Kimi visual evidence: ", ""), fn, maxw); ty = y0 + 70
        for ln in lines[:9]: dr.text((tx, ty), ln, font=fn, fill=WHITE); ty += 27
        ty += 8
        dlines = wrap(dr, it["disagree"], fn, maxw)
        for ln in dlines[:7]: dr.text((tx, ty), ln, font=fn, fill=AMBER); ty += 27
        dr.rounded_rectangle((ix0, y0 + CELL_H - 74, x0 + COLW - 14, y0 + CELL_H - 14), radius=10, fill=(38, 32, 18), outline=AMBER, width=2)
        dr.text((ix0 + 12, y0 + CELL_H - 65), f"{it['q']} 你的裁定：____（yes / partial / no + 类型）", font=fb, fill=AMBER)
    fy = H - FOOT + 16
    dr.line((MX, fy - 8, W - MX, fy - 8), fill=CB, width=2)
    dr.text((MX, fy), "回复模板：Q1 partial 试剂；Q2 yes PPE；Q3 no；Q4 partial 仅PPE；Q5 yes 仅PPE；Q6 partial 仅PPE（按你判断改）", font=fb, fill=AMBER)
    dr.text((MX, fy + 44), "说明：Q1=标签破损但可读；Q2=白大褂+护目镜裸手；Q3/Q4=白大褂裸手无护目镜；Q5=白大褂+手套移液无护目镜；Q6=生物安全柜内蓝长袖+手套。", font=fn, fill=MUTED)
    dr.text((MX, fy + 78), "只用于内部标注；裁后更新扩展共识/holdout；非验收、不对外。", font=fn, fill=MUTED)
    im.save(OUT_PNG, format="PNG", optimize=True)
    out = {"schema": "expansion-human-review-6-r773-v1", "generated_at": "2026-12-20T08:30:00+08:00", "n": 6, "items": []}
    for it in ITEMS:
        out["items"].append({"code": it["q"], "sample_id": it["sid"], "image": man[it["sid"]]["file"], "license": man[it["sid"]]["license"], "facts": it["facts"], "disagreement": it["disagree"], "user_verdict": None})
    out["reply_template"] = "Q1: partial 试剂; Q2: yes 仅PPE; Q3: no; Q4: partial 仅PPE; Q5: yes 仅PPE; Q6: partial 仅PPE"
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 扩展池未决6条人工裁决（Q1–Q6；r773）", "", "- 图：`expansion_human_review_6_r773.png`；Q1–Q5为共识流程未决，Q6为最后13张新增阳性（未共识）。", "", "| 编码 | sample | 未决原因/分歧 | 用户裁定 |", "|---|---|---|---|"]
    for it in ITEMS: md.append(f"| {it['q']} | {it['sid']} | {it['disagree'][:140]} | 待填 |")
    md += ["", "- 用户裁定后：Q1–Q5补齐扩展共识（gold/human定稿）；Q6按其裁定作为扩展gold/人审；更新holdout53；旧报告保留。", "- 非验收；不对外。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"png": OUT_PNG.name, "size": im.size, "bytes": OUT_PNG.stat().st_size, "items": [it["q"] + "=" + it["sid"] for it in ITEMS]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Human adjudication sheet for the two blind_v2 all-three-different samples (H1=bv2_0091, H2=bv2_0142), r765."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
IMG_DIR = ROOT / "data" / "real_ehs_blind_v2_candidates" / "images"
OUT_PNG = F / "blind_v2_human_review_2_r765.png"; OUT_MD = F / "blind_v2_human_review_2_r765.md"; OUT_JSON = F / "blind_v2_human_review_2_r765.json"
FR = r"C:\Windows\Fonts\msyh.ttc"; FB = r"C:\Windows\Fonts\msyhbd.ttc"
W = 1500; BG = (13, 17, 21); CBG = (25, 31, 38); CB = (52, 63, 74); WHITE = (245, 248, 250); MUTED = (165, 176, 188); AMBER = (255, 206, 84); GREEN = (0, 255, 102); RED = (255, 130, 130); BLUE = (140, 200, 255)

TYPES_ZH = {"ppe_missing": "PPE缺失", "reagent_management": "试剂管理", "flammable_near_heat": "易燃物近热源", "food_or_drink": "食品饮料", "spill_or_obstruction": "泄漏/阻挡", "packaging_damage": "包装破损", "container_bulging": "容器胀气"}
ITEMS = [
    {"code": "H1", "sid": "bv2_0091", "img": "bv2_0091.jpeg", "img_orig": "334×171（小图，已放大）"},
    {"code": "H2", "sid": "bv2_0142", "img": "bv2_0142.png", "img_orig": ""},
]


def wrap(dr, text, font, maxw):
    lines = []; cur = ""
    for ch in text:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        if dr.textlength(cur + ch, font=font) <= maxw:
            cur += ch
        else:
            lines.append(cur); cur = ch
    if cur: lines.append(cur)
    return lines


def draw_lines(dr, x, y, lines, font, fill, lh=34):
    for ln in lines:
        dr.text((x, y), ln, font=font, fill=fill); y += lh
    return y


def main():
    facts = {x["sample_id"]: x for x in json.loads((F / "kimi_facts_blindv2_104_r761.json").read_text(encoding="utf-8"))["facts"]}
    gold = json.loads((F / "blind_v2_model_consensus_gold_r761.json").read_text(encoding="utf-8"))
    hr = {x["sample_id"]: x for x in gold["human_review"]}
    judges = {}
    for k, fn in {"qwen": "qwen38", "deepseek": "deepseek_v41", "glm": "glm54"}.items():
        judges[k] = {x["sample_id"]: x for x in json.loads((F / f"blind_v2_judge_{fn}_r761.json").read_text(encoding="utf-8"))["per_image"]}
    f_title = ImageFont.truetype(FB, 40); f_sub = ImageFont.truetype(FR, 24); f_code = ImageFont.truetype(FB, 36); f_h = ImageFont.truetype(FB, 27)
    f_txt = ImageFont.truetype(FR, 24); f_small = ImageFont.truetype(FR, 21); f_bold = ImageFont.truetype(FB, 23)

    # precompute heights: each card 700 px
    card_h = 700; top = 190; foot = 180; H = top + 2 * card_h + 20 + foot
    im = Image.new("RGB", (W, H), BG); dr = ImageDraw.Draw(im)
    dr.text((30, 22), "盲评全不一致 · 人工裁决（H1 / H2）", font=f_title, fill=WHITE)
    dr.text((30, 80), "三模型结论互不一致 → 按你r761流程走人工复核；请直接看图裁：yes / partial / no + 风险类型（类型不确定可只给status）。", font=f_sub, fill=MUTED)
    dr.text((30, 118), "这两条是104条中仅有的2条全不一致；若你裁yes/partial/no后即可补全gold_label（145→147/147）；不是风险验收，不对外。", font=f_small, fill=AMBER)
    dr.text((30, 150), "7类简写：PPE缺失｜试剂管理｜易燃物近热源｜食品饮料｜泄漏/阻挡｜包装破损｜容器胀气", font=f_small, fill=GREEN)
    for i, it in enumerate(ITEMS):
        sid = it["sid"]; y0 = top + i * card_h
        dr.rounded_rectangle((26, y0, W - 26, y0 + card_h - 16), radius=18, fill=CBG, outline=CB, width=2)
        dr.rounded_rectangle((44, y0 + 16, 128, y0 + 70), radius=10, fill=AMBER)
        dr.text((58, y0 + 20), it["code"], font=f_code, fill=(30, 20, 0))
        dr.text((144, y0 + 22), f"sample_id = {sid}", font=f_h, fill=WHITE)
        dr.text((W - 360, y0 + 26), f"原图 {it['img_orig']}", font=f_small, fill=MUTED) if it["img_orig"] else None
        # image box left
        ix0, iy0, iw, ih = 46, y0 + 86, 700, 560
        dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), fill=(6, 8, 10))
        with Image.open(IMG_DIR / it["img"]) as pic:
            pic = pic.convert("RGB"); ow, oh = pic.size
            sc = min(iw / ow, ih / oh); nw, nh = int(ow * sc), int(oh * sc)
            pic2 = pic.resize((nw, nh), Image.LANCZOS); im.paste(pic2, (ix0 + (iw - nw) // 2, iy0 + (ih - nh) // 2))
            dr.rectangle((ix0, iy0, ix0 + iw, iy0 + ih), outline=CB, width=2)
        # right column text
        tx = 780; ty = y0 + 86
        ff = facts[sid]["facts_text"]
        dr.text((tx, ty), "Kimi 列出的事实（仅视觉事实）", font=f_h, fill=GREEN); ty += 38
        lines = wrap(dr, ff, f_txt, W - tx - 36); ty = draw_lines(dr, tx, ty, lines, f_txt, WHITE, lh=33) + 12
        dr.text((tx, ty), "三模型独立判定（结论不一致）", font=f_h, fill=GREEN); ty += 40
        for k, label in (("qwen", "Qwen3.8-Flash"), ("deepseek", "DeepSeek-V4.1"), ("glm", "GLM-5.4")):
            j = judges[k][sid]; st = j["visual_status"]; ts = j.get("risk_types") or []
            zh = "；".join(TYPES_ZH.get(t, t) for t in ts) if ts else "—"
            col = GREEN if st == "yes" else (AMBER if st == "partial" else MUTED)
            dr.text((tx, ty), f"• {label}：", font=f_bold, fill=WHITE)
            dr.text((tx + 230, ty), f"{st}   [{zh}]", font=f_bold, fill=col); ty += 36
        ty += 10
        dr.rounded_rectangle((tx, ty, W - 44, ty + 108), radius=12, fill=(38, 32, 18), outline=AMBER, width=2)
        dr.text((tx + 16, ty + 10), "请你裁（H%d）：visual_status = yes / partial / no" % (i + 1), font=f_bold, fill=AMBER)
        dr.text((tx + 16, ty + 46), "类型（7类简写，可写“仅heat/仅试剂/无”）；可加一句理由。", font=f_small, fill=WHITE)
        dr.text((tx + 16, ty + 76), f"例：{it['code']} no；或 {it['code']} partial 仅热源；或 {it['code']} yes 试剂管理", font=f_small, fill=MUTED)
        dr.text((50, y0 + card_h - 54), f"{it['code']} = {sid}（prov-only；无人标签）｜如图片看不清写“看不清/跳过”即可。", font=f_small, fill=MUTED)
    fy = H - foot + 22
    dr.line((30, fy - 10, W - 30, fy - 10), fill=CB, width=2)
    dr.text((30, fy), "回复模板：H1：____（yes/partial/no + 类型）；H2：____（yes/partial/no + 类型）", font=f_h, fill=AMBER)
    dr.text((30, fy + 46), "口径：PPE三件套；试剂近看清晰缺/破/不可辨；热源需active(明火/通电/发热/刚熄≤15s)+独立明确易燃物同台≤50cm无隔挡；", font=f_small, fill=MUTED)
    dr.text((30, fy + 78), "食品需已开封/食用/暴露；泄漏需液体滩/泄漏且明确阻挡通道（纯阻挡不算核心7类）；包装需破裂暴露；胀气需明显鼓胀。", font=f_small, fill=MUTED)
    dr.text((30, fy + 110), "不确定→partial；本表仅人工裁决用，不替代独立验收；两张图均为blind_v2候选（非公开再发布）。", font=f_small, fill=MUTED)
    im.save(OUT_PNG, format="PNG", optimize=True)

    out = {"schema": "blind-v2-human-review-2-r765-v1", "generated_at": "2026-12-20T04:35:00+08:00", "purpose": "human adjudication for the two all-three-different blind_v2 samples per user r761 workflow", "mapping": {"H1": "bv2_0091", "H2": "bv2_0142"}, "items": []}
    for it in ITEMS:
        sid = it["sid"]
        out["items"].append({"code": it["code"], "sample_id": sid, "image": str((IMG_DIR / it["img"]).relative_to(ROOT)), "facts_text": facts[sid]["facts_text"], "heat_observation_by_kimi": facts[sid].get("heat_observation_by_kimi"), "judge_conclusions": {k: {"visual_status": judges[k][sid]["visual_status"], "risk_types": judges[k][sid].get("risk_types") or [], "reason": judges[k][sid].get("reason") or judges[k][sid].get("reasons") or ""} for k in ("qwen", "deepseek", "glm")}, "outcome": "human_review_all_three_different", "gold_label": False, "user_verdict": None})
    out["reply_template"] = "H1: yes/partial/no + types; H2: yes/partial/no + types"
    out["note"] = "no human labels exist for these provisional-only samples; no gold until user adjudication; do not expose publicly (source authorization pending)"
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# blind_v2 2条全不一致人工裁决（H1/H2；r765）", "", "- H1=`bv2_0091`；H2=`bv2_0142`；按r761流程三模型不一致→人工复核。", "- 图：`blind_v2_human_review_2_r765.png`（大图+Kimi事实+三模型分歧+回复模板）。", "- H1：Qwen no/[]；DeepSeek yes/[reagent]；GLM partial/[reagent]。", "- H2：Qwen partial/[heat,reagent]；DeepSeek partial/[heat]；GLM yes/[reagent]。", "", "## facts", ""]
    for it in out["items"]:
        md += [f"### {it['code']} {it['sample_id']}", f"- facts：{it['facts_text']}", "- 三模型 reason："]
        for k, j in it["judge_conclusions"].items():
            md.append(f"  - {k}: {j['visual_status']} {j['risk_types']} — {j['reason']}")
    md += ["", "## 回复", "`H1：…；H2：…`（yes/partial/no + 类型）", "", "- 人工裁决前 gold_label=False；裁后另起新版本记录，不覆盖r761快照。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"png": OUT_PNG.name, "size": im.size, "bytes": OUT_PNG.stat().st_size, "mapping": out["mapping"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

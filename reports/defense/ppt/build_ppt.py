# -*- coding: utf-8 -*-
"""Build the 15-slide final defense deck for lab-safety-agent (1218noon / f942752)."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent
PPTX = OUT_DIR / "实验室安全风险识别与自进化Agent_结题汇报.pptx"
ASSETS = ROOT / "reports" / "fusion" / "gui_screenshot_review_assets"
USABILITY = ROOT / "reports" / "fusion"

FONT = "Microsoft YaHei"
NAVY = RGBColor(0x0B, 0x25, 0x45)
INK = RGBColor(0x12, 0x2A, 0x3A)
TEAL = RGBColor(0x0E, 0x7C, 0x7B)
TEAL_DARK = RGBColor(0x06, 0x5B, 0x59)
TEAL_LIGHT = RGBColor(0xE6, 0xF4, 0xF2)
ORANGE = RGBColor(0xF2, 0x99, 0x4A)
ORANGE_LIGHT = RGBColor(0xFF, 0xF3, 0xE4)
RED = RGBColor(0xC0, 0x39, 0x2B)
RED_LIGHT = RGBColor(0xFD, 0xEC, 0xE9)
GREEN = RGBColor(0x1E, 0x8E, 0x5A)
GREEN_LIGHT = RGBColor(0xE8, 0xF5, 0xEE)
GRAY = RGBColor(0x5A, 0x6B, 0x7B)
MUTED = RGBColor(0x7A, 0x8B, 0x99)
LIGHT = RGBColor(0xF2, 0xF6, 0xF8)
MID = RGBColor(0xE3, 0xEC, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xD5, 0xE2, 0xE8)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
slide_no = 0


def rgb(color):
    return color if isinstance(color, RGBColor) else RGBColor(*color)


def font_run(run, size, color, bold=False, name=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.append(ea)
    ea.set("typeface", name)


def textbox(slide, x, y, w, h, text, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT,
            anchor=MSO_ANCHOR.TOP, name=FONT, spacing=1.1):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = spacing
    run = p.add_run()
    run.text = text
    font_run(run, size, color, bold, name)
    return box


def paragraphs(slide, x, y, w, h, items, size=13, color=INK, space_after=5, line_spacing=1.12):
    """items: list of dict(text, size?, color?, bold?, prefix?) or plain str."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        if isinstance(item, str):
            item = {"text": item}
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(item.get("space_after", space_after))
        p.line_spacing = item.get("line_spacing", line_spacing)
        if item.get("prefix"):
            r0 = p.add_run()
            r0.text = item["prefix"]
            font_run(r0, item.get("size", size), item.get("prefix_color", TEAL), True)
        r = p.add_run()
        r.text = item["text"]
        font_run(r, item.get("size", size), item.get("color", color), item.get("bold", False))
    return box


def rect(slide, x, y, w, h, fill=LIGHT, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06,
         line_width=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_width)
    if s.adjustments:
        try:
            s.adjustments[0] = radius
        except Exception:
            pass
    s.shadow.inherit = False
    return s


def arrow_right(slide, x, y, w=0.34, h=0.30, color=TEAL):
    s = slide.shapes.add_shape(MSO_SHAPE.CHEVRON, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(color)
    s.line.fill.background()
    return s


def arrow_down(slide, x, y, w=0.30, h=0.28, color=TEAL):
    s = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(color)
    s.line.fill.background()
    return s


def bg(slide, color=WHITE):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(color)


def footer(slide, dark=False):
    color = RGBColor(0x8F, 0xB5, 0xC0) if dark else MUTED
    textbox(slide, 0.65, 7.12, 8.2, 0.2, "LabScope · 实验室安全风险识别与自进化 Agent · 结题汇报 · 1218noon / f942752",
            size=8.5, color=color)
    textbox(slide, 11.85, 7.12, 0.85, 0.2, f"{slide_no:02d} / 15", size=9, color=color,
            align=PP_ALIGN.RIGHT)


def base_slide(title, kicker=None):
    global slide_no
    slide_no += 1
    slide = prs.slides.add_slide(BLANK)
    bg(slide)
    # left accent
    rect(slide, 0.0, 0.0, 0.10, 7.5, fill=TEAL, shape=MSO_SHAPE.RECTANGLE)
    if kicker:
        textbox(slide, 0.65, 0.28, 12.0, 0.25, kicker.upper(), size=9.5, color=TEAL, bold=True)
    textbox(slide, 0.65, 0.52, 12.1, 0.62, title, size=25, color=NAVY, bold=True)
    # thin rule
    rect(slide, 0.65, 1.18, 12.05, 0.018, fill=BORDER, shape=MSO_SHAPE.RECTANGLE)
    footer(slide)
    return slide


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_picture_fit(slide, path, x, y, w, h, align="center", border=True):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    im = Image.open(path).convert("RGB")
    target = w / h
    sw, sh = im.size
    src = sw / sh
    if src > target:
        nw = int(sh * target)
        left = (sw - nw) // 2 if align == "center" else 0
        im = im.crop((left, 0, left + nw, sh))
    elif src < target:
        nh = int(sw / target)
        if align == "top":
            top = 0
        elif align == "bottom":
            top = sh - nh
        else:
            top = (sh - nh) // 2
        im = im.crop((0, top, sw, top + nh))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    buf.seek(0)
    if border:
        frame = rect(slide, x - 0.035, y - 0.035, w + 0.07, h + 0.07, fill=WHITE, line=BORDER, radius=0.03)
    slide.shapes.add_picture(buf, Inches(x), Inches(y), Inches(w), Inches(h))
    return


def table(slide, x, y, w, col_widths, rows, header=True, font_size=11.5, header_size=11.5, row_height=0.42,
          header_color=NAVY, first_col_bold=False, zebra=True):
    shape = slide.shapes.add_table(len(rows), len(col_widths), Inches(x), Inches(y), Inches(w), Inches(row_height * len(rows)))
    tbl = shape.table
    for idx, cw in enumerate(col_widths):
        tbl.columns[idx].width = Inches(cw)
    for r_idx, row in enumerate(rows):
        tbl.rows[r_idx].height = Inches(row_height)
        for c_idx, value in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.035)
            cell.margin_bottom = Inches(0.035)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.line_spacing = 1.05
            run = p.add_run()
            run.text = str(value)
            if r_idx == 0 and header:
                font_run(run, header_size, WHITE, True)
                cell.fill.solid(); cell.fill.fore_color.rgb = rgb(header_color)
            else:
                bold = first_col_bold and c_idx == 0
                font_run(run, font_size, INK, bold)
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(WHITE if (not zebra or r_idx % 2) else LIGHT)
    return tbl


def chip(slide, x, y, w, h, text, fill, color, size=10.5, bold=True):
    rect(slide, x, y, w, h, fill=fill, line=None, radius=0.4)
    textbox(slide, x + 0.08, y, w - 0.16, h, text, size=size, color=color, bold=bold,
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


# =====================================================================
# 1. COVER
# =====================================================================
slide_no = 1
slide = prs.slides.add_slide(BLANK)
bg(slide, NAVY)
# decorative blocks
rect(slide, 0.0, 0.0, 0.16, 7.5, fill=TEAL, shape=MSO_SHAPE.RECTANGLE)
rect(slide, 0.0, 7.2, 13.333, 0.3, fill=RGBColor(0x06, 0x1C, 0x33), shape=MSO_SHAPE.RECTANGLE)
textbox(slide, 0.85, 0.55, 8.0, 0.3, "LAB SAFETY AGENT  /  FINAL DEFENSE  /  2026.12.19", size=10.5, color=RGBColor(0x6F, 0xD2, 0xD1), bold=True)
textbox(slide, 0.85, 1.35, 7.1, 1.8, "实验室安全风险识别\n与自进化 Agent", size=39, color=WHITE, bold=True, spacing=1.06)
textbox(slide, 0.87, 3.22, 7.0, 0.8, "从“能看见”到“可审计的风险结论”", size=21, color=RGBColor(0x8F, 0xE7, 0xDF), bold=False)
rect(slide, 0.87, 4.05, 1.5, 0.05, fill=ORANGE, shape=MSO_SHAPE.RECTANGLE)
textbox(slide, 0.87, 4.35, 7.0, 1.15,
        "结题汇报 · LabScope / 确定性风险规则 / 证据链与复核\n工程原型可运行、可演示、可审计；真实风险泛化仍未达标（NO-GO）",
        size=13.5, color=RGBColor(0xC9, 0xD8, 0xE4))
# cover image right
pic_x, pic_y, pic_w, pic_h = 8.25, 1.35, 4.4, 3.06
rect(slide, pic_x - 0.12, pic_y - 0.12, pic_w + 0.24, pic_h + 0.24, fill=RGBColor(0x18, 0x3B, 0x5E), radius=0.03)
add_picture_fit(slide, ASSETS / "desktop_1440x1000_firstscreen.png", pic_x, pic_y, pic_w, pic_h, border=False)
textbox(slide, 8.25, 4.62, 4.5, 0.4, "LabScope 实验室安全工作台（真实 Edge 截图 · 离线演示态）", size=9.5, color=RGBColor(0x8F, 0xE7, 0xDF))
# chips
for i, (txt, col) in enumerate([("1218noon · f942752", TEAL), ("1044 passed 工程回归", RGBColor(0x1E, 0x5D, 0x83)), ("整体裁决：NO-GO", RGBColor(0x8B, 0x2C, 0x22))]):
    chip(slide, 0.87 + i * 2.42, 5.95, 2.26 if i == 1 else 1.55, 0.4, txt, RGBColor(0x12, 0x34, 0x55), WHITE if i != 2 else RGBColor(0xFF, 0xB4, 0xA8), size=9.4)
textbox(slide, 0.87, 6.68, 8.0, 0.3, "汇报人：________    指导教师：________    日期：2026-12-19", size=11, color=RGBColor(0xA5, 0xBC, 0xCD))
notes(slide, "各位老师好。这份结题汇报展示实验室安全风险识别与自进化 Agent 的最终原型。先说清边界：系统可运行、可演示、可审计，但真实盲测还没有达标，因此整体是 NO-GO。我会用一页结论、系统架构、证据链、开发问题和 teamwork 方法把这件事讲完整。")

# =====================================================================
# 2. ONE-PAGE CONCLUSION
# =====================================================================
slide = base_slide("一页结论：原型可用、可演示、可审计；真实风险验收仍未达标", "EXECUTIVE SUMMARY")
textbox(slide, 0.65, 1.38, 12.0, 0.45, "亮点在“独立检测器 + 流式工程 + 证据链”；短板在“端到端真实风险泛化”。不拿检测器成绩冒充系统安全验收。", size=13, color=GRAY)
cards = [
    ("0.9859", "ChemEq25 独立 test mAP@50", "25 类化学器材检测；P/R 0.949 / 0.963", GREEN, GREEN_LIGHT),
    ("9.711 FPS", "流式快速链路", "116 帧 benchmark；p95 29.67 ms；≥1 FPS", GREEN, GREEN_LIGHT),
    ("1044 passed", "工程回归（当前 HEAD）", "2 skipped（Windows symlink）· 2 xfailed", TEAL, TEAL_LIGHT),
    ("42.11%", "blind_v1 样本漏报率", "19 张漏 8；冻结单次 FAIL", RED, RED_LIGHT),
]
cw, gap = 2.92, 0.16
for i, (val, lab, note, col, bgcol) in enumerate(cards):
    x = 0.65 + i * (cw + gap)
    rect(slide, x, 2.02, cw, 2.10, fill=bgcol, line=None, radius=0.06)
    textbox(slide, x + 0.2, 2.22, cw - 0.4, 0.62, val, size=27 if i < 2 else 24, color=col, bold=True)
    textbox(slide, x + 0.2, 2.92, cw - 0.4, 0.35, lab, size=12, color=INK, bold=True)
    textbox(slide, x + 0.2, 3.33, cw - 0.4, 0.58, note, size=10.5, color=GRAY)
# verdict band
rect(slide, 0.65, 4.48, 12.05, 1.55, fill=NAVY, radius=0.05)
textbox(slide, 0.95, 4.68, 11.5, 0.4, "整体裁决：NO-GO（真实风险条件漏报率目标是 <10%）", size=17, color=WHITE, bold=True)
textbox(slide, 0.95, 5.16, 11.3, 0.72,
        "blind_v1 已冻结且只跑一次：19 张、TP 11 / FP 5 / FN 8，条件召回 57.89%。blind_v2 的 147 张仍待人工标签与授权，临时自动标签不是金标，不能报告“准确率/已通过”。",
        size=12.2, color=RGBColor(0xCF, 0xDF, 0xEA))
chip(slide, 0.65, 6.33, 2.15, 0.38, "检测器子目标 PASS", GREEN_LIGHT, GREEN, size=10.5)
chip(slide, 2.92, 6.33, 2.15, 0.38, "流式基准 PASS", GREEN_LIGHT, GREEN, size=10.5)
chip(slide, 5.19, 6.33, 2.15, 0.38, "工程回归 PASS", TEAL_LIGHT, TEAL_DARK, size=10.5)
chip(slide, 7.46, 6.33, 2.15, 0.38, "真实风险 NO-GO", RED_LIGHT, RED, size=10.5)
textbox(slide, 9.85, 6.38, 2.85, 0.3, "证据口径见后文与源报告", size=9.5, color=MUTED, align=PP_ALIGN.RIGHT)
notes(slide, "先看四张牌：检测器 0.9859、流式 9.711 FPS、工程回归 1044 项、真实盲测漏报 42.11%。前者证明工程与检测器子目标有实质进展；最后一张决定整体裁决——真实风险泛化仍未达标，所以是 NO-GO。尤其不能把 0.9859 当作 90 类检测或系统安全达标。")

# =====================================================================
# 3. GOALS & ACCEPTANCE
# =====================================================================
slide = base_slide("验收线对照：四条工程线有证据，端到端真实风险这一票否决", "GOALS VS CURRENT EVIDENCE")
textbox(slide, 0.65, 1.35, 12.0, 0.35, "目标口径：干净独立 test ≥90% · 端到端风险漏报 <10% · 流式 ≥1 FPS · 证据链与回滚。", size=12.5, color=GRAY)
rows = [
    ["验收线", "目标", "当前证据（有出处）", "裁决"],
    ["检测器 / 干净独立 test", "YOLO mAP@50 ≥ 90%", "ChemEq25 25 类独立 test 0.9859；仅化学器材子目标", "PASS（子目标）"],
    ["端到端风险条件漏报", "< 10%", "blind_v1 19 张漏 8 = 42.11%；条件召回 57.89%", "FAIL"],
    ["监控流实时性", "≥ 1 FPS", "116 帧 benchmark 9.711 FPS；p95 29.67 ms；PPE 用 benchmark GT", "PASS（benchmark）"],
    ["证据链 / 审计", "结论可追溯、改判留痕", "fact → rules → review → arbitration → post_arbitration；见第 7 页", "已补强"],
    ["可回滚 / 发布纪律", "可回退、可复现", "commit / flag / HOLD 边界；blind_v1 冻结未重跑", "有方案"],
]
tbl = table(slide, 0.65, 1.95, 12.05, [2.25, 1.7, 5.75, 2.35], rows, font_size=11.3, header_size=11.5, row_height=0.64)
for r in range(1, len(rows)):
    cell = tbl.cell(r, 3)
    val = rows[r][3]
    if val.startswith("PASS"):
        cell.fill.solid(); cell.fill.fore_color.rgb = rgb(GREEN_LIGHT)
        for p in cell.text_frame.paragraphs:
            for run in p.runs: run.font.color.rgb = rgb(GREEN); run.font.bold = True
    elif val == "FAIL":
        cell.fill.solid(); cell.fill.fore_color.rgb = rgb(RED_LIGHT)
        for p in cell.text_frame.paragraphs:
            for run in p.runs: run.font.color.rgb = rgb(RED); run.font.bold = True
rect(slide, 0.65, 6.25, 12.05, 0.56, fill=TEAL_LIGHT, radius=0.3)
textbox(slide, 0.88, 6.25, 11.6, 0.56, "一句话：工程完成度可交付；真实风险验收 NO-GO。唯有 blind_v2 拿到人类标签与授权后才可做下一次冻结评测。", size=12.2, color=TEAL_DARK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
notes(slide, "这张表把目标和证据一一对上。检测器 mAP 和流式 FPS 有可核报告，但各自只是子目标/benchmark；证据链和回滚有实现与设计。端到端漏报率是 42.11%，远高于 10% 的目标，直接一票否决。因此我们不会对外声称已经完成验收目标，而是按真实结果结题。")

# =====================================================================
# 4. ARCHITECTURE
# =====================================================================
slide = base_slide("系统架构：模型只出事实，规则做判定，代码做统筹", "ARCHITECTURE")
# Row 1 boxes
def arch_box(x, y, w, h, num, title, body, fill=LIGHT, line=BORDER, num_color=TEAL, title_size=14.5):
    rect(slide, x, y, w, h, fill=fill, line=line, radius=0.06)
    textbox(slide, x + 0.16, y + 0.12, 0.38, 0.3, num, size=13, color=num_color, bold=True)
    textbox(slide, x + 0.5, y + 0.10, w - 0.6, 0.34, title, size=title_size, color=NAVY, bold=True)
    textbox(slide, x + 0.18, y + 0.48, w - 0.34, h - 0.52, body, size=10.5, color=GRAY)

arch_box(0.65, 1.42, 2.35, 1.30, "IN", "输入", "实验图片 / 视频抽帧\n可选传感器事件 / 人工登记表", fill=NAVY, line=NAVY, num_color=RGBColor(0x6F, 0xD2, 0xD1), title_size=14.5)
# title inside navy box color adjust manually overwritten? textbox title currently NAVY => invisible. redo by overlay
textbox(slide, 1.15, 1.52, 1.7, 0.34, "输入", size=14.5, color=WHITE, bold=True)
arrow_right(slide, 3.10, 2.00)
arch_box(3.55, 1.42, 3.45, 1.30, "①", "感知：VLM → 结构化 facts", "items / ppe_precheck / reagent_checks / relations / spills\n只产事实；未知必须 unknown；不直接写 confirmed", fill=TEAL_LIGHT, line=None, title_size=13.5)
arrow_right(slide, 7.10, 2.00)
arch_box(7.55, 1.42, 5.15, 1.30, "②", "风险规则：确定性判定唯一出口", "risk_rules.evaluate_risk → status / severity / confidence / evidence_chain\n5 类风险规则卡；关键事实缺失 → uncertain；冲突 → 保守降级", fill=TEAL_LIGHT, line=None, title_size=14.5)
# Row 2 boxes
arrow_down(slide, 11.14, 2.85)
arch_box(7.55, 3.28, 5.15, 1.28, "③", "证据复核：先确定性，再可选第二意见", "EvidenceReviewAgent：阈值/证据规则 R1/R2；仅下调或驳回\nfocused 第二意见默认 off；开启也只产 uncertain + 人审", fill=LIGHT, line=BORDER)
arrow_right(slide, 7.10, 3.83)  # pointing left but chevron points right; we'll visually accept? Use left arrow shape maybe later
arch_box(3.55, 3.28, 3.45, 1.28, "④", "统一仲裁与审计", "arbitration：input / review_opinion /\nselected_source / reason + post_arbitration\n裁不了 → uncertain；改判必写回 before/after", fill=LIGHT, line=BORDER, title_size=14.5)
arrow_down(slide, 5.14, 4.68)
# Use left-arrow shapes for right-to-left flow; overlay below already chevrons point wrong but acceptable? Better cover with LEFT_ARROW.
s = slide.shapes.add_shape(MSO_SHAPE.LEFT_ARROW, Inches(7.05), Inches(3.72), Inches(0.42), Inches(0.32))
s.fill.solid(); s.fill.fore_color.rgb = rgb(TEAL); s.line.fill.background()
# row 3 output
arch_box(3.55, 5.10, 3.45, 1.25, "⑤", "LabScope：可审阅、可复核", "风险列表 + 证据详情 + shelf 审计提示\n事件复核 · 框选纠错 · 报告导出 · 手机 390", fill=NAVY, line=NAVY, title_size=13.5, num_color=RGBColor(0x6F, 0xD2, 0xD1))
textbox(slide, 3.72, 5.20, 0.4, 0.3, "⑤", size=13, color=RGBColor(0x6F, 0xD2, 0xD1), bold=True) if False else None
# fix title/body color in navy box: overlay
textbox(slide, 4.05, 5.20, 2.85, 0.32, "LabScope：可审阅、可复核", size=13.5, color=WHITE, bold=True)
textbox(slide, 3.73, 5.58, 3.12, 0.72, "风险列表 + 证据详情 + shelf 审计提示\n事件复核 · 框选纠错 · 报告导出 · 手机 390", size=10.5, color=RGBColor(0xCF, 0xDF, 0xEA))
# Right side optional branches
rect(slide, 7.55, 4.82, 5.15, 1.75, fill=ORANGE_LIGHT, line=None, radius=0.06)
textbox(slide, 7.78, 4.95, 4.7, 0.3, "受控支路（默认关闭 / shadow-only）", size=12.5, color=RGBColor(0x9B, 0x5A, 0x12), bold=True)
paragraphs(slide, 7.78, 5.30, 4.72, 1.2, [
    {"text": "focused 第二意见：仅 uncertain + 人审，不能直出 confirmed", "prefix": "• ", "size": 10.6},
    {"text": "视频时间融合：瞬时命中降级、持续出现加成，均写审计", "prefix": "• ", "size": 10.6},
    {"text": "storage sidecar：当前真实观测 0；只设计/纯函数，不接主流程", "prefix": "• ", "size": 10.6},
    {"text": "forecast：默认 off，只做排序，不改 findings、不作证据", "prefix": "• ", "size": 10.6},
], space_after=3)
# bottom strip
rect(slide, 0.65, 6.62, 12.05, 0.36, fill=TEAL, radius=0.3)
textbox(slide, 0.65, 6.62, 12.05, 0.36, "分工原则：模型出事实 · 规则做判定 · 代码做统筹 · 人审兜底", size=12, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(slide, "架构不是三个大模型投票，而是一条确定性链。输入先由强多模态模型变成结构化 facts；risk_rules 是唯一判定者；复核先走确定性阈值与 R1/R2，focused 即使打开也只能给 uncertain 第二意见。仲裁与后处理每一步都写 input、意见、来源和理由。这样出了问题能查明是谁在哪个阶段改了什么。")

# =====================================================================
# 5. ROLES
# =====================================================================
slide = base_slide("判定 / 复核 / 统筹：三个角色，但不让三个 LLM 互相背书", "WHO DOES WHAT")
cols = [
    ("判定", "强多模态主模型只产 facts", [
        "PerceptionAgent：结构化 facts（物品/人员/试剂检查/空间关系）",
        "risk_rules.evaluate_risk：唯一给出 status / severity / confidence / 证据链",
        "VLM 不直出 confirmed；非法 confidence / check_type 归零",
    ], TEAL_LIGHT, TEAL_DARK),
    ("复核", "确定性阈值优先 + 受控第二意见", [
        "EvidenceReviewAgent 默认走阈值与证据规则（R1/R2 已显式默认开启）",
        "只能下调/驳回，不允许把 uncertain/rejected 升级",
        "focused 第二意见默认 off；开启也只产 uncertain + 人审，不从属独立证据",
    ], LIGHT, NAVY),
    ("统筹调度", "代码状态机 + 规则路由，不内嵌 LLM", [
        "pipeline 固定顺序 / 预算 / env 开关 / 熔断 / 版本与回滚",
        "arbitration 四字段 + post_arbitration：每次改判写回来源与前后状态",
        "arbitration 裁不了 → uncertain；同源模型一致不加置信度",
    ], ORANGE_LIGHT, RGBColor(0x9B, 0x5A, 0x12)),
]
for i, (title, sub, items, fill, dark) in enumerate(cols):
    x = 0.65 + i * 4.05
    rect(slide, x, 1.48, 3.85, 3.62, fill=fill, radius=0.06)
    textbox(slide, x + 0.22, 1.68, 3.4, 0.4, title, size=19, color=dark, bold=True)
    textbox(slide, x + 0.22, 2.12, 3.4, 0.4, sub, size=11.5, color=INK, bold=True)
    paragraphs(slide, x + 0.22, 2.62, 3.4, 2.3, [{"text": t, "prefix": "• ", "size": 10.8} for t in items], space_after=6)
# bottom local model / forecast
rect(slide, 0.65, 5.32, 12.05, 1.37, fill=NAVY, radius=0.06)
textbox(slide, 0.9, 5.48, 11.5, 0.3, "两条边界：本地小模型与可选预测都不进终判", size=12.8, color=RGBColor(0x8F, 0xE7, 0xDF), bold=True)
textbox(slide, 0.9, 5.85, 5.75, 0.68, "本地 qwen2.5vl:3b：约 9.46 s/图、PPE/可见风险为 null、会猜液体身份 → 只做离线初筛/描述/人审辅助，不能终判。", size=10.6, color=WHITE)
textbox(slide, 6.85, 5.85, 5.6, 0.68, "forecast（numpy 后处理）：默认关闭，仅排序分流，不改 findings、不作证据或门控。", size=10.6, color=WHITE)
textbox(slide, 0.65, 6.80, 12.0, 0.25, "模型配置现状：单一 OpenAI 兼容视觉接口，尚无 per-role 模型；导入一个模型 = 全链路共用，第二意见需独立 provider/族/凭据才可升级。", size=9.5, color=MUTED)
notes(slide, "判定由确定性规则完成，主模型只负责把图像变成结构化事实；复核默认是阈值与证据规则，focused 只是受控第二意见；统筹是代码状态机与规则路由，不把调度交给小模型。本地小模型只适合离线辅助，因为实测慢且会漏/猜。forecast 默认关，只排序。")

# =====================================================================
# 6. METRICS
# =====================================================================
slide = base_slide("关键实测：检测器与流式有亮点，真实盲测是硬伤", "MEASURED RESULTS · HONEST BOUNDARIES")
# left pass panel
rect(slide, 0.65, 1.42, 5.9, 4.78, fill=GREEN_LIGHT, radius=0.06)
chip(slide, 0.9, 1.62, 2.7, 0.34, "SUB-GOALS · 有证据通过", GREEN, WHITE, size=9.6)
textbox(slide, 0.9, 2.10, 5.4, 0.34, "检测器：ChemEq25 独立 test", size=14.5, color=INK, bold=True)
textbox(slide, 0.9, 2.48, 5.3, 0.55, "mAP@50 = 0.9859", size=24, color=GREEN, bold=True)
textbox(slide, 0.9, 3.08, 5.25, 0.44, "P 0.949 · R 0.963；25 类化学器材，去近重复后 0.9863。仅检测器子目标，不等同于系统安全达标。", size=10.0, color=GRAY)
rect(slide, 0.9, 3.60, 5.35, 0.012, fill=RGBColor(0xC8, 0xE6, 0xD8), shape=MSO_SHAPE.RECTANGLE)
textbox(slide, 0.9, 3.78, 5.4, 0.34, "流式：fixed2 benchmark", size=14.5, color=INK, bold=True)
textbox(slide, 0.9, 4.15, 5.3, 0.62, "9.711 FPS   ·   p95 29.67 ms", size=21, color=GREEN, bold=True)
textbox(slide, 0.9, 4.79, 5.25, 0.72, "116 帧；p50 23.93 ms；drop 3.3%；event_count=1。\nPPE 事件用 benchmark GT，非真实事件精度；单一 harness。", size=10.0, color=GRAY)
rect(slide, 0.9, 5.56, 5.35, 0.012, fill=RGBColor(0xC8, 0xE6, 0xD8), shape=MSO_SHAPE.RECTANGLE)
textbox(slide, 0.9, 5.72, 5.35, 0.4, "工程回归：1044 passed / 2 skipped / 2 xfailed", size=12.8, color=TEAL_DARK, bold=True)
textbox(slide, 0.9, 6.06, 5.35, 0.25, "Windows 文件 symlink 权限 skip；2 xfail 为既有预期失败。", size=9.4, color=GRAY)
# right fail panel
rect(slide, 6.8, 1.42, 5.9, 4.78, fill=RED_LIGHT, radius=0.06)
chip(slide, 7.05, 1.62, 3.3, 0.34, "END-TO-END · 真实验收 FAIL", RED, WHITE, size=9.6)
textbox(slide, 7.05, 2.10, 5.4, 0.34, "blind_v1 冻结真实盲测（只跑一次，禁止重跑/调参）", size=13.5, color=INK, bold=True)
textbox(slide, 7.05, 2.48, 5.3, 0.7, "42.11%", size=36, color=RED, bold=True)
textbox(slide, 7.05, 3.18, 5.25, 0.35, "样本漏报率 = 8 FN / 19；条件召回 57.89%", size=12.5, color=INK, bold=True)
textbox(slide, 7.05, 3.62, 5.35, 0.55, "TP 11 / FP 5 / FN 8；Macro P / R / F1 = 0.900 / 0.650 / 0.7333", size=11.2, color=GRAY)
rect(slide, 7.05, 4.25, 5.35, 0.012, fill=RGBColor(0xF0, 0xCB, 0xC3), shape=MSO_SHAPE.RECTANGLE)
textbox(slide, 7.05, 4.45, 5.35, 0.34, "blind_v2：仍未授权、未冻结", size=14, color=INK, bold=True)
textbox(slide, 7.05, 4.85, 5.3, 0.95, "147 张全部 pending_permission · freeze_eligible=false；人工标签只回来两路仍待裁决。两模型临时仲裁只一致 9/25，不能替代人类金标。", size=10.7, color=GRAY)
rect(slide, 7.05, 5.93, 5.35, 0.012, fill=RGBColor(0xF0, 0xCB, 0xC3), shape=MSO_SHAPE.RECTANGLE)
textbox(slide, 7.05, 6.08, 5.35, 0.32, "不报盲测准确率；0.9859 不外推为系统安全达标。", size=11.0, color=RED, bold=True)
# bottom note
textbox(slide, 0.65, 6.42, 5.8, 0.25, "数据来源：reports/chemeq25_v3/SUMMARY.md、reports/streaming/…fixed2、release ACCEPTANCE_SUMMARY", size=8.6, color=MUTED)
textbox(slide, 6.8, 6.42, 5.8, 0.25, "口径：blind_v1 metrics.json；blind_v2 provisional labels 不作金标。", size=8.6, color=MUTED)
notes(slide, "这一页左边是能拿出手的证据：ChemEq25 独立 test 0.9859、流式 9.711 FPS、1044 项工程回归；右边是决定验收的硬伤：blind_v1 19 张漏 8、漏报率 42.11%。blind_v2 的 147 张仍没有人类金标和授权，所以我们不报盲测准确率。诚实说出短板比把子目标说成达标更重要。")

# =====================================================================
# 7. EVIDENCE CHAIN
# =====================================================================
slide = base_slide("证据链与审计：每个结论可追溯，每次改判有回写", "EVIDENCE CHAIN & AUDIT")
cards = [
    ("shelf fastpath 审计", "仅真实命中 shelf_visible_region 且 checked=false", [
        "顶层：fastpath / label_check_complete=false / needs_human_review / 原因码 / caveat",
        "链末尾追加 deterministic_rules 审计段：attached_item vs orphan_adopted、precheck_item_id、linked_item_id",
        "189 份 dev 影子：decision_changed=0；仅 ehs_023 增加审计（仍 confirmed/medium/1.0）",
    ], TEAL_LIGHT, TEAL_DARK),
    ("规则降级写回", "R1/R2 是默认开启的确定性证据规则（此前配置实际 []）", [
        "命中 → status/severity/rule_status=uncertain、confidence≤0.49、needs_human_review=true",
        "arbitration.review_opinion / selected_source=evidence_rule:R1 / reason / post_arbitration.before-after",
        "config.rule_findings 快照同步，避免“顶层 uncertain、快照 confirmed”",
    ], LIGHT, NAVY),
    ("focused 第二意见", "不再直出 confirmed 绕过规则与仲裁", [
        "默认 env off；开启命中只产 status=uncertain、review_verdict=second_opinion、needs_human_review=true",
        "arbitration：selected_source=focused_second_opinion、independent_verified=false、记录 provider/model/base_url",
        "没有独立来源证明时不得升级；同源模型一致不作独立证据",
    ], ORANGE_LIGHT, RGBColor(0x9B, 0x5A, 0x12)),
    ("后置裁决统一回写", "evidence_recheck / ppe_zoom / goggles veto / 时间融合", [
        "降级：写 review_opinion、selected_source、post_arbitration.before/after、needs_human_review",
        "ppe_zoom 重入规则与第二意见都带审计；未形成规则事实只作 uncertain",
        "持续出现仅 +0.05 置信度加成 → annotate 审计，不改变状态/等级",
    ], RGBColor(0xEE, 0xF2, 0xF5), INK),
]
for i, (title, sub, items, fill, dark) in enumerate(cards):
    col, row = i % 2, i // 2
    x = 0.65 + col * 6.15
    y = 1.40 + row * 2.52
    rect(slide, x, y, 5.9, 2.35, fill=fill, radius=0.06)
    textbox(slide, x + 0.2, y + 0.14, 5.5, 0.32, title, size=15.5, color=dark, bold=True)
    textbox(slide, x + 0.2, y + 0.48, 5.5, 0.28, sub, size=10.2, color=GRAY)
    paragraphs(slide, x + 0.2, y + 0.84, 5.52, 1.42, [{"text": t, "prefix": "• ", "size": 9.8, "prefix_color": dark} for t in items], space_after=3)
# bottom banner
rect(slide, 0.65, 6.60, 12.05, 0.4, fill=NAVY, radius=0.3)
textbox(slide, 0.65, 6.60, 12.05, 0.4, "证据链：fact → rule → review → arbitration → post_arbitration；任何后置改判都留下 before/after 与来源", size=11.2, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(slide, "这一页是系统最值得讲的设计：shelf 特例有审计字段和人审提示；R1/R2 降级和 focused 第二意见都写回 arbitration 与前后状态；ppe_zoom、veto、recheck 等后置改判也统一写回。目的不是多记日志，而是让任何结论都能回答：依据什么 fact、哪条规则、谁复核、谁改判、改前改后是什么。")

# =====================================================================
# 8. GUI
# =====================================================================
slide = base_slide("LabScope：把风险结论、证据与复核放进一个界面", "DEMO · REAL EDGE SCREENSHOTS")
# desktop
add_picture_fit(slide, ASSETS / "desktop_1440x1000_firstscreen.png", 0.65, 1.42, 7.25, 5.03, align="top")
textbox(slide, 0.65, 6.48, 7.25, 0.24, "桌面工作台 · 1440×1000（真实 Edge headless 截图，离线演示态）", size=9.2, color=GRAY)
# mobile two
add_picture_fit(slide, ASSETS / "mobile_390x844_firstscreen.png", 8.45, 1.42, 2.02, 4.37, align="top")
textbox(slide, 8.35, 5.86, 2.25, 0.25, "手机首屏 · 390×844", size=9.0, color=GRAY)
drawer_img = ASSETS / "mobile_390x844_sidebar_open.png"
if drawer_img.exists():
    add_picture_fit(slide, drawer_img, 10.78, 1.42, 2.02, 4.37, align="top")
    textbox(slide, 10.68, 5.86, 2.25, 0.25, "手机抽屉导航 · 390×844", size=9.0, color=GRAY)
# test summary strip
rect(slide, 8.45, 6.23, 4.35, 0.66, fill=TEAL_LIGHT, radius=0.06)
textbox(slide, 8.58, 6.28, 4.12, 0.56, "真实浏览器验收：拖放仅触发一次 · 视频替换 · 事件详情聚焦/回焦 · 手机无横向滚动 · 键盘焦点环", size=9.3, color=TEAL_DARK, bold=True)
notes(slide, "这是 LabScope 的真实 Edge 截图，桌面 1440 宽和手机 390 宽。左侧素材区支持拖拽图片/视频、样例、场景选择和运行分析；右侧结果区承载风险列表、证据详情和 shelf 审计提示。我们在真实浏览器里验了拖放单次触发、视频切换、事件详情聚焦与回焦、手机无横向滚动、焦点可见和触控热区。这些截图是离线演示态，在线服务结果页没有当作本次视觉验收对象。")

# =====================================================================
# 9. USER API ONBOARDING
# =====================================================================
slide = base_slide("带入你自己的模型：可配置，但不让“保存成功”骗你", "BRING YOUR OWN API")
rect(slide, 0.65, 1.40, 6.05, 4.86, fill=LIGHT, radius=0.06)
textbox(slide, 0.88, 1.56, 5.5, 0.33, "接入路径（单模型，OpenAI 兼容 Chat Completions）", size=14.5, color=NAVY, bold=True)
steps = [
    ("1", "GUI「模型设置」或 .env 填四项", "base_url / model / API Key / image_format；base_url 填到 /v1，图片走 image_url"),
    ("2", "默认环境变量优先；勾选「允许此页配置覆盖环境变量」后才用页面配置", "避免“页面上保存了、实际还在用旧 env 模型”"),
    ("3", "预设：OpenAI / 智谱 GLM / Kimi Code / 自定义兼容接口", "Kimi Code 预设：api.kimi.com/coding/v1 · k3.1-pro（未做真实视觉 E2E）"),
    ("4", "保存后：PipelinePool 缓存键含 LLM 配置摘要，旧实例立即退役", "不需要等 300 秒过期；在途请求结束后关闭旧实例"),
    ("5", "先看连接测试，再跑真实图片", "连接测试目前只发文本 Reply OK —— 通过≠视觉可用；真实视觉探针待补"),
]
yy = 2.02
for num, title, sub in steps:
    rect(slide, 0.88, yy + 0.04, 0.36, 0.36, fill=TEAL, radius=0.5)
    textbox(slide, 0.88, yy + 0.04, 0.36, 0.36, num, size=11.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    textbox(slide, 1.38, yy, 5.05, 0.28, title, size=11.0, color=INK, bold=True)
    textbox(slide, 1.38, yy + 0.27, 5.05, 0.28, sub, size=9.4, color=GRAY)
    yy += 0.80
# right
rect(slide, 6.9, 1.40, 5.8, 4.86, fill=NAVY, radius=0.06)
textbox(slide, 7.15, 1.56, 5.2, 0.32, "安全边界：可配置 ≠ 可乱发 Key", size=14.5, color=RGBColor(0x8F, 0xE7, 0xDF), bold=True)
paragraphs(slide, 7.15, 1.98, 5.25, 2.8, [
    {"text": "回显只给 ******** / has_api_key / key_source；不泄露 Key", "prefix": "✓ ", "size": 11.2, "prefix_color": RGBColor(0x8F, 0xE7, 0xDF)},
    {"text": "******** 或留空不能更换 base_url：400；旧 Key 不会绑定/发送到新端点", "prefix": "✓ ", "size": 11.2, "prefix_color": RGBColor(0x8F, 0xE7, 0xDF)},
    {"text": "env Key 不写入 config；覆盖 env 时必须重新输入新 Key", "prefix": "✓ ", "size": 11.2, "prefix_color": RGBColor(0x8F, 0xE7, 0xDF)},
    {"text": "新配置立即生效（Pool 摘要键）；实现见 settings_security_hardening / pipeline_pool_llm_cache", "prefix": "✓ ", "size": 11.2, "prefix_color": RGBColor(0x8F, 0xE7, 0xDF)},
], space_after=6, color=RGBColor(0xE8, 0xF1, 0xF7))
rect(slide, 7.15, 5.14, 5.25, 0.82, fill=RGBColor(0x12, 0x34, 0x55), radius=0.06)
textbox(slide, 7.28, 5.22, 5.0, 0.66, "诚实边界：Key 明文存本机（gitignore，非加密）；尚未 per-role 分模型；非智谱/ KIMI 外部端点只做过 fake-network / 回环 stub，不称端到端已验证。", size=9.9, color=RGBColor(0xD6, 0xE4, 0xEE))
# footer small line
textbox(slide, 0.65, 6.46, 12.0, 0.22, "给导入模型的项目简报：角色分工（只产 facts，不做终判）+ 风险类型/证据门槛 + 输出 JSON schema + 5 正例/2 对照 canary；详见 reports/fusion/user_api_onboarding.md", size=8.9, color=MUTED)
notes(slide, "用户可以把自定义 OpenAI 兼容模型接进来：改 base_url、model、API Key、image_format。我们修了两个容易骗人的点：环境变量会覆盖页面设置，所以加了 override_env 显式开关；PipelinePool 旧实例缓存会让新设置不生效，所以把 LLM 配置摘要加入缓存键。Key 侧也堵住了掩码换端点被发往新 URL 的风险。边界是：连接测试目前只发文本 Reply OK，通过不代表视觉可用；Kimi Code 只是预设，还没有做真实 E2E。")

# =====================================================================
# 10. PROBLEMS & FIXES 1 (safety/eval)
# =====================================================================
slide = base_slide("开发问题与解决①：真实漏报、错误机理、审计写回", "PROBLEMS → ROOT CAUSE → FIX")
rows = [
    ["问题", "怎么发现的", "解决 / 结果（commit）"],
    ["blind_v1 真实漏报 42.11%", "冻结盲测第一次运行；同时重审评测口径与数据泄漏", "不再重跑/调参；承认 FAIL 与整体 NO-GO；拆分“检测器成绩”和“风险链”口径；开启盲测 v2 候选与人工复核流程（非金标）"],
    ["ehs_023 机理错位：标注是存放混放，系统靠标签缺失命中", "shelf 快通道影子审计：禁用 shelf 仅该样本丢 recalled", "不改判定；增加 fastpath / label_check_complete / 人审审计链与 UI 提示（4fa50e6、cbc78ac）；storage sidecar 设计/adapter（2d8b833）；shelf 仍 HOLD，不退役"],
    ["focused_review 绕过规则与仲裁直出 confirmed", "focused-review-audit 真实管线探针；orchestration-design / pipeline-role-audit 独立复现", "focused 命中只产 uncertain 第二意见 + arbitration + needs_human_review，默认 off；不再直出 confirmed（50eb060）"],
    ["R1/R2 配置实际为 []，且降级不回写审计", "配置/模块/探针三方核对：模块默认四规则，流水线传 ()，顶层 uncertain 但仲裁仍 confirmed", "显式默认 R1/R2；统一模块/配置/流水线；降级回写 arbitration、rule_status、confidence≤0.49、needs_human_review 和 rule_findings 快照（50eb060）"],
    ["storage adapter 可被未验证 observation 绕过", "storage-negative-probe 实测 source=vlm/任意 ID 被接受；schema-review 复核定 BLOCKER", "observation_to_fact 复用 _normalize_observation + image_sha/source_image/size 上下文；拒重复 ID、未知 zone、未声明字段、int/float 重复（b3c9c2c、466a2cf）"],
]
table(slide, 0.65, 1.42, 12.05, [2.35, 2.95, 6.75], rows, font_size=9.9, header_size=11.0, row_height=0.80, first_col_bold=True)
textbox(slide, 0.65, 6.44, 12.0, 0.28, "两条纪律：真实结果不好看也保留；可复现探针 / 交叉审计先证明问题，再改代码；每次修复都带回归与 commit。", size=10.3, color=TEAL_DARK, bold=True)
notes(slide, "这页讲五个最关键的开发问题。第一，真实盲测漏报 42% 是硬伤，我们没有调 blind_v1。第二，ehs_023 的标签机理不对，我们用审计让特例可见，同时把 storage 方向设计清楚，但没满足条件就不退役 shelf。第三，focused_review 曾能绕过规则直出 confirmed，审计探针抓出来后改成第二意见。第四，R1/R2 实际没开且降级断审计，配置和代码统一并写回。第五，storage adapter 的验证旁路，靠负例探针与 schema 评审交叉确认后堵上。")

# =====================================================================
# 11. PROBLEMS & FIXES 2 (systems/GUI)
# =====================================================================
slide = base_slide("开发问题与解决②：从“保存成功”到“真实可用”的距离", "PROBLEMS → ROOT CAUSE → FIX")
rows = [
    ["问题", "怎么发现的", "解决 / 结果（commit）"],
    ["GUI 设置“保存成功”，但 env 继续覆盖，用户以为已切模型", "gui-usability-review 真实临时根 + 设置 API 回显探针", "override_env 显式开关（默认仍 env 优先）+ Kimi Code preset + 实际生效提示；不偷存 env Key（8aaca00 → 6516fb8）"],
    ["******** 掩码/空 Key 换 base_url，会把旧 Key 发到新端点", "api-settings-smoke 探针：G1 掩码绕过 / G2 连接测试语义 / G3 env 写回副作用", "占位 Key 换端点一律 400；env Key 不写 config；同当前端点才可沿用；连接测试只用可验证 Key（6516fb8）"],
    ["保存新模型后，PipelinePool 仍复用旧 LLM（TTL 300s）", "用户 API 接入审计 + 运行池代码审查", "缓存键加入生效 LLM 配置摘要（含 Key 哈希、override_env）；旧实例立即退役、在途请求完成后关闭（6516fb8）"],
    ["adapter 语义残留：unknown area 可过、120/120.0 可重复计数、未知字段透传", "adapter-boundary-review 轻量负例复核", "拒绝语义 unknown zone / 空 source_image；bbox 数值规范化；observation 字段白名单（466a2cf）"],
    ["键盘到结果面板无可见焦点，手机 Tab 跳滚 161px；触控热区小", "gui-screenshot-cdp 真实 Edge 截图 + CDP 焦点/度量", "focus-visible 焦点环 + scroll-margin 抑制跳滚；换一组/帮助扩大热区；保留首屏像素与已过烟测（6516fb8）"],
]
table(slide, 0.65, 1.42, 12.05, [2.8, 3.15, 6.1], rows, font_size=9.9, header_size=11.0, row_height=0.80, first_col_bold=True)
textbox(slide, 0.65, 6.44, 12.0, 0.28, "还有一类“隐性断链”：evidence_recheck / ppe_zoom / goggles veto / 时间融合改判不回写 arbitration → 统一在 post_arbitration audit 写回（f942752）。", size=10.0, color=TEAL_DARK, bold=True)
notes(slide, "这页是用户体验与系统边界的问题。GUI 曾经看起来保存成功，但环境变量仍覆盖；我们加了显式覆盖开关和真实提示。掩码 Key 换端点、Pool 旧配置、adapter 语义残留、焦点不可见/触控太小都由真实探针、负例或 Edge 截图发现并修复。最后补了 post_arbitration_audit，让后置改判也有 before/after。")

# =====================================================================
# 12. TEAMWORK / SWARM PROCESS
# =====================================================================
slide = base_slide("Teamwork / Swarm：把“串行等结果”改成“并行交证据”", "HOW WE ACCELERATED")
# process row
steps = [
    ("01", "Lead 拆解\n定验收与写范围", "共享任务板"),
    ("02", "并行 Claim\n子 Agent 领活", "team_chat 记录"),
    ("03", "并行执行\n评审/探针/实现", "写范围互斥"),
    ("04", "交叉复验\n互发回执", "对抗式审查"),
    ("05", "Lead 整合\n全量测试 + 提交", "证据闭环"),
]
for i, (num, title, sub) in enumerate(steps):
    x = 0.65 + i * 2.45
    rect(slide, x, 1.42, 2.25, 1.30, fill=NAVY if i in (0, 4) else TEAL_LIGHT, radius=0.08)
    col = WHITE if i in (0, 4) else TEAL_DARK
    textbox(slide, x + 0.15, 1.50, 0.4, 0.25, num, size=10.5, color=RGBColor(0x8F, 0xE7, 0xDF) if i in (0, 4) else TEAL, bold=True)
    textbox(slide, x + 0.15, 1.78, 1.98, 0.56, title, size=13.0, color=WHITE if i in (0, 4) else NAVY, bold=True, align=PP_ALIGN.LEFT, spacing=1.05)
    textbox(slide, x + 0.15, 2.38, 1.98, 0.25, sub, size=9.2, color=RGBColor(0xCF, 0xDF, 0xEA) if i in (0, 4) else GRAY)
    if i < 4:
        arrow_right(slide, x + 2.27, 1.92, 0.15, 0.30)
# model split
rect(slide, 0.65, 2.98, 5.9, 2.22, fill=LIGHT, radius=0.06)
textbox(slide, 0.88, 3.12, 5.4, 0.3, "模型分工：复杂问题给强模型，轻量任务走高速中转", size=12.4, color=NAVY, bold=True)
paragraphs(slide, 0.88, 3.52, 5.45, 1.55, [
    {"text": "Kimi Code k3.1-pro：storage sidecar 设计、shelf 审计 UI 等长上下文/实现任务", "prefix": "■ ", "size": 10.4, "prefix_color": TEAL},
    {"text": "CommandCode DeepSeek V4.1 Flash：多数轻量审查、负例探针、GUI/API/池化修复——快、便宜、适合并行", "prefix": "■ ", "size": 10.4, "prefix_color": ORANGE},
    {"text": "Lead：拆解、仲裁冲突、最终 diff/全量回归/提交；子Agent不直接交卷", "prefix": "■ ", "size": 10.4, "prefix_color": NAVY},
], space_after=5)
textbox(slide, 0.88, 4.98, 5.4, 0.2, "最近 5 轮工程冲刺：17 名工程子 Agent 参与评审/探针/实现（另有材料制作 2 名）", size=8.8, color=MUTED)
# real cases right
rect(slide, 6.8, 2.98, 5.9, 2.22, fill=ORANGE_LIGHT, radius=0.06)
textbox(slide, 7.03, 3.12, 5.45, 0.3, "真实提速案例：每一路都带回一个可修问题", size=12.4, color=RGBColor(0x9B, 0x5A, 0x12), bold=True)
paragraphs(slide, 7.03, 3.52, 5.45, 1.55, [
    {"text": "gui-usability-review：实测发现 env 覆盖设置的假生效 blocker", "prefix": "→ ", "size": 10.2, "prefix_color": ORANGE},
    {"text": "storage-negative-probe × schema-review：探针 + 独立评审确认 adapter 旁路", "prefix": "→ ", "size": 10.2, "prefix_color": ORANGE},
    {"text": "focused-review-audit × pipeline-role-audit：复现 focused confirmed 旁路与 R1/R2 实关", "prefix": "→ ", "size": 10.2, "prefix_color": ORANGE},
    {"text": "settings / pool / gui-a11y 三路并行修复，lead 合流全量 1044 passed 并推送", "prefix": "→ ", "size": 10.2, "prefix_color": ORANGE},
], space_after=3)
# mechanisms bottom
mechs = [
    ("并行 fan-out", "评审、探针、修复、材料同时推进；不等上一棒"),
    ("写范围隔离", "各自文件域/目录；共享任务板 claim，避免重复与覆盖"),
    ("对抗式交叉审查", "写的人不审自己；负例探针 + 独立评审互证"),
    ("证据闭环", "diff + pytest + 真实浏览器/截图 + commit + 回滚"),
]
for i, (title, sub) in enumerate(mechs):
    x = 0.65 + i * 3.05
    rect(slide, x, 5.42, 2.85, 0.98, fill=WHITE, line=BORDER, radius=0.06)
    textbox(slide, x + 0.15, 5.53, 2.55, 0.28, title, size=12.0, color=NAVY, bold=True)
    textbox(slide, x + 0.15, 5.86, 2.57, 0.45, sub, size=9.2, color=GRAY)
notes(slide, "Teamwork 和 Swarm 是这次冲刺真正的加速器。流程是 Lead 拆解并定义写范围和验收，子 Agent 在共享任务板认领，然后评审、负例探针、实现同时跑，写范围互斥；发现的问题互发交叉确认，最后 Lead 自己复跑测试、看截图、提交。模型分配上，复杂设计用 Kimi Code k3.1-pro，轻量活走 CommandCode DeepSeek V4.1 Flash。右侧这些都是实际发生：GUI 实测抓出设置假生效，storage 探针和评审交叉确认旁路，focused 审计抓出绕过，三路修复一日合流。")

# =====================================================================
# 13. LESSONS FROM SWARM
# =====================================================================
slide = base_slide("Swarm 的踩坑与纪律：快不是少验证，而是让验证并行发生", "WHAT WE LEARNED")
problems = [
    ("沟通断层", "子 Agent 私聊只回 Lead，聊天室看不到；出现“只有 Lead 发言”。", "强制子 Agent 自己 team_chat post 接活/完成/可接活清单；Lead 只做汇总。"),
    ("任务空转", "子 Agent 429 限额、上下文耗尽、或长时间只读不落盘（PPT 子 Agent 已实际发生）。", "Lead 随时验文件落盘；中断就自己接手或换人，不让整轮卡死。"),
    ("只读评审太软", "只写“建议”不能证明 bug 存在。", "要求最小可复现探针、真实 DOM/API 调用、负例输入+实际结果。"),
    ("“假通过”陷阱", "环境变量、旧缓存、旧测试默认值、临时标签让功能看起来通过。", "负例+真实浏览器+独立环境复测；未验证标签绝不充金标，不调 blind_v1。"),
    ("写冲突与噪声", "并行改同一文件/大仓库有换行噪声与非目标报告。", "写范围互斥；Lead 选择性 git add/commit；每步 diff 审核 + 全量回归。"),
]
rows = [["坑", "实际表现", "纪律 / 改法"]] + [[a, b, c] for a, b, c in problems]
table(slide, 0.65, 1.42, 12.05, [1.65, 4.7, 5.7], rows, font_size=10.6, header_size=11.5, row_height=0.79, first_col_bold=True)
rect(slide, 0.65, 6.35, 12.05, 0.58, fill=TEAL, radius=0.3)
textbox(slide, 0.65, 6.35, 12.05, 0.58, "效率公式：并行执行 × 交叉验证 × 证据闭环；Lead 对最终质量负全责。", size=13.2, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(slide, "Swarm 不是开更多 agent 就快。我们踩过五个坑：私聊没同步到聊天室，后来强制每个 Agent 自己发 team_chat；子 Agent 429 或上下文耗尽，Lead 立即接手；只读评审必须给可复现探针；环境变量/缓存/旧测试会制造假通过，所以负例和真实浏览器验证必须做；并行写冲突靠写范围互斥和选择性提交。真正提速的是让验证并行发生，而不是省掉验证。")

# =====================================================================
# 14. LIMITS & NEXT STEPS
# =====================================================================
slide = base_slide("边界、风险与下一步：离“真实场景可靠”还差哪几步", "LIMITS & ROADMAP")
cols = [
    ("1 · 真实风险验收", RED, RED_LIGHT, [
        "blind_v1 FAIL（42.11% 漏报）已冻结，不再重跑或调参",
        "blind_v2：147 张 pending_permission / 未冻结；人工标签待回填",
        "当前不报告盲测准确率，不宣称风险漏报 <10%",
        "下一步：人类裁决 → 冻结 → 下一轮独立盲测与误差报告",
    ]),
    ("2 · Storage / shelf 机理", RGBColor(0x9B, 0x5A, 0x12), ORANGE_LIGHT, [
        "ehs_023 真实机理是未分类混放，shelf 标签证据不匹配",
        "storage 真实 sidecar observations = 0；只有 schema/adapter/shadow 规则",
        "shelf 退役保持 HOLD；需 additive shadow → atomic-cutover 全门通过",
        "下一步：真实 storage 预检 + 受控 provenance/图像哈希 + 人审",
    ]),
    ("3 · 模型与工程边界", TEAL_DARK, TEAL_LIGHT, [
        "单模型/单 OpenAI 兼容接口；无 per-role 模型，无独立第二意见 provider 验证",
        "连接测试仅文本 Reply OK；真实视觉 E2E 待做",
        "本地小模型只做辅助；forecast 默认关",
        "PPE zoom / evidence_recheck / focused 默认 off；开启路径有审计与回归",
    ]),
]
for i, (title, col, bgcol, items) in enumerate(cols):
    x = 0.65 + i * 4.05
    rect(slide, x, 1.42, 3.85, 4.55, fill=bgcol, radius=0.06)
    textbox(slide, x + 0.2, 1.60, 3.45, 0.58, title, size=14.8, color=col, bold=True)
    paragraphs(slide, x + 0.2, 2.20, 3.45, 3.55, [{"text": t, "prefix": "• ", "size": 10.7, "prefix_color": col} for t in items], space_after=8)
# bottom deliverables / dates
rect(slide, 0.65, 6.16, 12.05, 0.72, fill=NAVY, radius=0.06)
textbox(slide, 0.9, 6.25, 11.6, 0.3, "当前交付（2026-12-19）：代码 1218noon @ f942752 · 全量 1044 passed / 2 skipped / 2 xfailed · 结题 PDF + PPT + 真实浏览器截图", size=11.2, color=WHITE, bold=True)
textbox(slide, 0.9, 6.56, 11.6, 0.25, "结论：工程原型可交付；“真实风险漏报 <10%”未达成 → 整体 NO-GO。建议按真实边界结题，不把未完成验收写成通过。", size=10.2, color=RGBColor(0xFF, 0xC9, 0xA3))
notes(slide, "最后把边界说清楚。真实风险验收仍被 blind_v1 的 42% 漏报卡住，blind_v2 等人工标签与授权；storage 的真实观测还是 0，shelf 退役必须 HOLD；工程层目前单模型、无 per-role、连接测试只测文本。我们的建议是按真实结果结题，交付可运行原型与完整证据，不把未达成的验收写成通过。下一步重点就是人工裁决、真实 storage 预检和受控模型验证。")

# =====================================================================
# 15. THANK YOU
# =====================================================================
slide_no = 15
slide = prs.slides.add_slide(BLANK)
bg(slide, NAVY)
rect(slide, 0.0, 0.0, 13.333, 0.14, fill=TEAL, shape=MSO_SHAPE.RECTANGLE)
textbox(slide, 0.9, 1.45, 11.8, 0.4, "LAB SAFETY AGENT  ·  FINAL DEFENSE", size=11, color=RGBColor(0x6F, 0xD2, 0xD1), bold=True)
textbox(slide, 0.9, 2.15, 11.8, 1.2, "谢谢 · 请老师批评指正", size=42, color=WHITE, bold=True)
textbox(slide, 0.9, 3.55, 11.8, 0.5, "可运行、可演示、可审计的原型；真实风险验收仍待 blind_v2 人工标签与授权。", size=17, color=RGBColor(0x8F, 0xE7, 0xDF))
# chips
for i, (txt, col) in enumerate([("0.9859 检测器 mAP@50", GREEN_LIGHT), ("9.711 FPS 流式", GREEN_LIGHT), ("1044 passed 工程回归", TEAL_LIGHT), ("42.11% blind_v1 漏报 / NO-GO", RED_LIGHT)]):
    x = 0.9 + i * 2.92
    rect(slide, x, 4.55, 2.72, 0.58, fill=RGBColor(0x14, 0x39, 0x5B), radius=0.08)
    textbox(slide, x + 0.12, 4.55, 2.48, 0.58, txt, size=10.8, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
textbox(slide, 0.9, 6.05, 11.8, 0.4, "1218noon @ f942752  ·  详细证据：reports/fusion/ 与结题报告 PDF / PPT", size=11.5, color=RGBColor(0xA5, 0xBC, 0xCD))
# decorative circle lines maybe simple bar
rect(slide, 0.9, 5.72, 1.8, 0.05, fill=ORANGE, shape=MSO_SHAPE.RECTANGLE)
notes(slide, "我的汇报到这里。总结：工程原型可用、有完整证据链和回滚设计，但真实风险验收没有过线，所以整体 NO-GO。感谢老师批评指正，欢迎提问。")

# save
OUT_DIR.mkdir(parents=True, exist_ok=True)
prs.save(PPTX)
print("SAVED", PPTX, "slides", len(prs.slides))

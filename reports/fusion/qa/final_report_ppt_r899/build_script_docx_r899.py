# -*- coding: utf-8 -*-
"""r899 结题报告 · 逐页演讲稿 Word。"""
import os
from pptx import Presentation
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.abspath(__file__))
PPTX = os.path.join(BASE, 'LabScope_结题报告_r899.pptx')
OUT = os.path.join(BASE, 'LabScope_结题报告_演讲稿_r899.docx')

TITLES = [
    '封面', '目录：今天，我们讲六件事', 'PART 01 · 项目全貌',
    '实验室安全，不能只靠「巡一遍」', 'LabScope：安全分析，三步就能用的小工具',
    '三步上手 —— 不用懂模型，也不用写代码', 'PART 02 · 功能全景',
    '一个入口，三种输入：图片、视频、监控流', '模型，你来选：多档案 · 用途路由 · 一键测试',
    '越用越准：复核 → 纠错 → 经验 → 版本', 'SPECIAL A · 特别篇：人性化设计',
    '告警与通知：不吵、不漏、不越界', '这些小别扭，我们一个一个修掉了', '我们还多做了这四件事',
    'PART 03 · 真机演示', '演示 ① 从空白客户端开始，配好一个真实模型',
    '演示 ② 上传一张图，看到会「说话」的结果', '演示 ③ 每一步都能对上账：模型、用量、成本',
    'PART 04 · 架构与关键设计', '一张图看全：从浏览器到一份可追溯的报告',
    '选谁、花多少、谁兜底 —— 全部写成规则', '结论可以错，证据不能编',
    'PART 05 · 我们付出的努力', '数字里的工作量',
    '开发用了哪些模型？—— 22 组 provider × model', 'Token 都花在哪了？—— 19.17 B 的分布',
    '质量是怎么练出来的：发现 → 复现 → 修 → 回归', 'SPECIAL B · 特别篇：走过的弯路',
    '最贵的一课：拿训练集当测试集', '踩过的坑：每一条都很小，每一条都很要命',
    'Swarm / Teamwork：我们和一群 AI 一起刷 Bug', 'PART 06 · 成果 · 局限 · 展望',
    '我们做到了什么，还差什么', '让每一间实验室，都有一双「不眨眼」的眼睛',
]

# 6 个部分：1+5 → 组员 A；2+3 → 组员 B；4+6 → 组员 C
SPEAKER = {}
for i in range(1, 35):
    if i <= 6 or 19 <= i <= 22 or i >= 32:
        SPEAKER[i] = '组员 A'
    elif 7 <= i <= 18:
        SPEAKER[i] = '组员 B'
    else:
        SPEAKER[i] = '组员 C'

prs = Presentation(PPTX)
notes = [s.notes_slide.notes_text_frame.text for s in prs.slides]
TOTAL_CHARS = sum(len(x) for x in notes)
TARGET_MIN = 19.0
secs = [max(15, round(len(n) / TOTAL_CHARS * TARGET_MIN * 60 / 5) * 5) for n in notes]


def mmss(sec):
    return '%d:%02d' % (sec // 60, sec % 60)


doc = Document()
sec = doc.sections[0]
sec.top_margin = Cm(2.0)
sec.bottom_margin = Cm(2.0)
sec.left_margin = Cm(2.4)
sec.right_margin = Cm(2.0)

st = doc.styles['Normal']
st.font.name = 'Microsoft YaHei'
st.font.size = Pt(12.5)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
st.paragraph_format.line_spacing = 1.35
st.paragraph_format.space_after = Pt(4)

TEAL = RGBColor(0x0F, 0x6B, 0x62)
INK = RGBColor(0x0B, 0x3B, 0x3C)
GREY = RGBColor(0x56, 0x75, 0x73)


def para(t='', size=12.5, bold=False, color=INK, align=None, after=4, before=0):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    r = p.add_run(t)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    return p


def rule():
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '8')
    bottom.set(qn('w:color'), '18A999')
    bottom.set(qn('w:space'), '4')
    pbdr.append(bottom)
    pPr.append(pbdr)
    p.paragraph_format.space_after = Pt(8)


# ---------------- 封面
para('LabScope · 工科导论结题报告', 14, True, TEAL, after=2)
para('演 讲 稿', 40, True, INK, after=6)
para('实验室安全智能识别系统', 22, True, INK, after=2)
para('让每一间实验室，都有一双「不眨眼」的眼睛', 15, False, GREY, after=18)
para('组员：____________　____________　____________', 14, False, INK, after=2)
para('指导教师：祝澜耘　｜　2026 年 12 月', 14, False, INK, after=2)
para('34 页 · 6 个部分 + 2 个特别篇 · 3 位组员 · 约 19 分钟', 13, True, TEAL, after=14)

doc.add_page_break()

# ---------------- 使用说明 & 时间表
para('怎么用这份演讲稿', 20, True, TEAL, after=6)
for t in [
    '每一页都标了讲者、预计时长和对应页码；照着顺序讲即可。姓名处的 ______ 请先填上。',
    '全稿约 5,250 字，按正常语速约 19–20 分钟；如果现场超时，优先压缩第 20–22 页的架构细节，务必保住第 16–18 页的真机演示。',
    '第 16–18 页的截图来自真实 API 跑出来的结果（空白客户端 + 真人鼠标键盘），PPT 已内嵌，无需联网。',
    '上台前：打开 PPT 的演讲者视图可以看到每页备注；把投影设成 16:9；字号已经按教室后排可读来设计（标题 32–35pt，正文 17–23pt；比第一版整体小一档）。',
]:
    p = doc.add_paragraph(t, style='List Bullet')
    p.paragraph_format.space_after = Pt(4)
    for r in p.runs:
        r.font.size = Pt(12)
        r.font.name = 'Microsoft YaHei'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

para('时间分配（3 人，每人 2 个部分）', 17, True, TEAL, after=4, before=12)
rows = [
    ('组员', '负责部分', '页码', '字数', '预计'),
    ('组员 A', '01 项目全貌 + 04 架构与关键设计 + 06 成果·局限·展望', 'P01–P06、P19–P22、P32–P34', str(sum(len(notes[i]) for i in list(range(0, 6)) + list(range(18, 22)) + list(range(31, 34)))), mmss(sum(secs[i] for i in list(range(0, 6)) + list(range(18, 22)) + list(range(31, 34))))),
    ('组员 B', '02 功能全景 + 特别篇A 人性化设计 + 03 真机演示', 'P07–P18', str(sum(len(notes[i]) for i in range(6, 18))), mmss(sum(secs[6:18]))),
    ('组员 C', '05 我们付出的努力 + 特别篇B 走过的弯路', 'P23–P31', str(sum(len(notes[i]) for i in range(22, 31))), mmss(sum(secs[22:31]))),
]
tb = doc.add_table(rows=len(rows), cols=5)
tb.style = 'Table Grid'
tb.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, row in enumerate(rows):
    for j, val in enumerate(row):
        cell = tb.cell(i, j)
        cell.text = ''
        p = cell.paragraphs[0]
        r = p.add_run(val)
        r.font.size = Pt(10.5 if i else 11)
        r.font.bold = (i == 0)
        r.font.name = 'Microsoft YaHei'
        r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

doc.add_page_break()

# ---------------- 逐页讲稿
para('逐页演讲稿', 22, True, TEAL, after=2)
rule()
for i, n in enumerate(notes):
    idx = i + 1
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run('P%02d　%s' % (idx, TITLES[i]))
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = TEAL
    r.font.name = 'Microsoft YaHei'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

    p2 = doc.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run('%s　｜　约 %s' % (SPEAKER[idx], mmss(secs[i])))
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = GREY
    r2.font.name = 'Microsoft YaHei'
    r2._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

    p3 = doc.add_paragraph()
    p3.paragraph_format.space_after = Pt(2)
    p3.paragraph_format.line_spacing = 1.5
    r3 = p3.add_run(n)
    r3.font.size = Pt(12.5)
    r3.font.color.rgb = INK
    r3.font.name = 'Microsoft YaHei'
    r3._element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')

doc.save(OUT)
print('saved', OUT)
print('total chars', TOTAL_CHARS, 'total secs', sum(secs))
print('A', sum(secs[i] for i in list(range(0, 6)) + list(range(18, 21))))
print('B', sum(secs[6:14]))
print('C', sum(secs[i] for i in list(range(14, 18)) + list(range(21, 24))))

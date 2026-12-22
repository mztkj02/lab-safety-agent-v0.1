# -*- coding: utf-8 -*-
"""r899 结题报告 PPT 生成脚本（LabScope / 工科导论）。

设计语言取软件 UI：深青绿 + 亮青，浅薄荷底，安全/风险用琥珀与砖红；
16:9，24 页，6 个部分（3 的倍数，3 人各 2 部分）；标题 40pt，正文 20-26pt。
运行：.venv\Scripts\python.exe build_deck_r899.py
"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from lxml import etree

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(BASE, '..', '..', '..', '..'))
S1 = os.path.join(REPO, 'reports', 'fusion', 'qa', 'gui_human_e2e_r897_shots')
S2 = os.path.join(REPO, 'reports', 'fusion', 'qa', 'ppt_shots_r899')

OUT = os.path.join(BASE, 'LabScope_结题报告_r899.pptx')

W, H = 13.333, 7.5
DARK = '0A3433'
INK = '0B3B3C'
TEAL = '0F6B62'
ACCENT = '18A999'
ACCENT2 = '4DD3BE'
MINT = 'E3F4EF'
PALE = 'F6FAF8'
GREY = '567573'
AMBER = 'B47B0E'
AMBERBG = 'FFF3D6'
RED = 'BF4438'
WHITE = 'FFFFFF'
LINE = 'CBE0DA'
SOFT = 'DDF0EB'


def C(h):
    return RGBColor.from_string(h)


def set_font(run, name='Microsoft YaHei'):
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    for tag in ('a:ea', 'a:cs'):
        e = rPr.find(qn(tag))
        if e is None:
            e = etree.SubElement(rPr, qn(tag))
        e.set('typeface', name)


def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = C(color)


def text(slide, x, y, w, h, s, size=24, color=INK, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=1.08,
         after=0, font='Microsoft YaHei', italic=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    lines = s.split('\n')
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = space
        p.space_after = Pt(after)
        r = p.add_run()
        r.text = ln
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.color.rgb = C(color)
        set_font(r, font)
    return tb


def rrect(slide, x, y, w, h, fill=WHITE, line=None, radius=0.08, lw=1.2):
    sp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y),
                                Inches(w), Inches(h))
    try:
        sp.adjustments[0] = radius
    except Exception:
        pass
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid()
        sp.fill.fore_color.rgb = C(fill)
    if line:
        sp.line.color.rgb = C(line)
        sp.line.width = Pt(lw)
    else:
        sp.line.fill.background()
    sp.shadow.inherit = False
    return sp


def bar(slide, x, y, w, h, fill):
    sp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sp.fill.solid()
    sp.fill.fore_color.rgb = C(fill)
    sp.line.fill.background()
    sp.shadow.inherit = False
    return sp


def hline(slide, x1, y1, x2, y2, color=LINE, lw=1.0):
    from pptx.enum.shapes import MSO_CONNECTOR
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                   Inches(x2), Inches(y2))
    c.line.color.rgb = C(color)
    c.line.width = Pt(lw)
    return c


def oval(slide, x, y, d, fill=None, line=ACCENT, lw=2.0):
    sp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid()
        sp.fill.fore_color.rgb = C(fill)
    sp.line.color.rgb = C(line)
    sp.line.width = Pt(lw)
    sp.shadow.inherit = False
    return sp


def pic(slide, path, x, y, w, h=None):
    if h is None:
        h = w * 900.0 / 1440.0
    p = slide.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))
    p.line.color.rgb = C(LINE)
    p.line.width = Pt(1.0)
    return p


prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]


def new_slide(color=PALE):
    s = prs.slides.add_slide(BLANK)
    bg(s, color)
    return s


def header(s, idx, tag):
    text(s, 0.7, 0.30, 8.0, 0.30, tag, 14, GREY, True)
    text(s, 10.9, 0.30, 1.73, 0.30, '%02d / 24' % idx, 12, GREY, align=PP_ALIGN.RIGHT)
    hline(s, 0.7, 6.98, 12.63, 6.98, LINE, 1.0)
    text(s, 0.7, 7.08, 6.5, 0.25, 'LabScope · 工科导论结题报告', 11, GREY)
    text(s, 11.4, 7.08, 1.23, 0.25, '2026.12', 11, GREY, align=PP_ALIGN.RIGHT)


def title(s, t, sub=None, size=40):
    text(s, 0.7, 0.70, 12.0, 0.80, t, size, INK, True, space=1.0)
    bar(s, 0.7, 1.62, 0.95, 0.09, ACCENT)
    if sub:
        text(s, 0.7, 1.80, 12.0, 0.4, sub, 20, GREY)


def divider(no, name, subline):
    s = new_slide(DARK)
    text(s, 0.7, 0.55, 4.0, 0.35, 'PART ' + no, 16, ACCENT2, True)
    text(s, 0.62, 1.15, 5.0, 2.6, no, 150, '16524F', True, font='Segoe UI')
    text(s, 5.6, 3.15, 7.0, 0.9, name, 50, WHITE, True)
    bar(s, 5.6, 4.15, 1.2, 0.10, ACCENT2)
    text(s, 5.6, 4.5, 6.9, 0.8, subline, 24, 'A9D8CE')
    # 背景同心圆（镜头 / 眼睛）
    for dd, col in ((5.8, '12494A'), (4.5, '15575A'), (3.2, '186466')):
        oval(s, 9.3, 1.0, dd, None, col, 2.0)
    return s


# ============================================================== P01 封面
s = new_slide(DARK)
for dd, col in ((7.4, '11484A'), (5.9, '145355'), (4.4, '17605F'), (2.9, '1B6C68')):
    oval(s, 7.6, -0.9, dd, None, col, 2.2)
oval(s, 10.35, 1.85, 2.1, '1F8F84', '2FC4B0', 2.0)
oval(s, 10.95, 2.45, 0.9, '4DD3BE', '4DD3BE', 1.0)
text(s, 0.7, 0.75, 8.0, 0.4, '工科导论 · 结题报告', 22, ACCENT2, True)
text(s, 0.68, 1.55, 8.5, 1.2, 'LabScope', 92, WHITE, True, font='Segoe UI')
text(s, 0.7, 2.9, 9.0, 0.8, '实验室安全智能识别系统', 46, WHITE, True)
text(s, 0.7, 3.95, 8.8, 0.6, '让每一间实验室，都有一双「不眨眼」的眼睛', 26, 'A9D8CE')
bar(s, 0.7, 5.05, 6.5, 0.06, '1E5E5B')
text(s, 0.7, 5.5, 9.5, 0.5, '组员：____________　____________　____________', 22, 'CFE9E2')
text(s, 0.7, 6.15, 9.5, 0.5, '指导教师：祝澜耘　｜　2026 年 12 月', 22, 'CFE9E2')

# ============================================================== P02 目录
s = new_slide(PALE)
header(s, 2, '目录 · CONTENTS')
text(s, 0.7, 0.70, 12.0, 0.8, '今天，我们讲六件事', 40, INK, True)
bar(s, 0.7, 1.62, 0.95, 0.09, ACCENT)
items = [
    ('01', '项目全貌', '我们想解决什么问题'),
    ('02', '功能全景', '它能做什么，怎么用'),
    ('03', '真机演示', '从空白客户端到一份报告'),
    ('04', '架构与关键设计', '它为什么能跑起来'),
    ('05', '我们付出的努力', '质量是怎么练出来的'),
    ('06', '成果 · 局限 · 展望', '还差什么，往哪里走'),
]
xy = [(0.7, 2.05), (6.85, 2.05), (0.7, 3.55), (6.85, 3.55), (0.7, 5.05), (6.85, 5.05)]
for (num, tt, dd), (x, y) in zip(items, xy):
    text(s, x, y + 0.02, 0.85, 0.8, num, 38, ACCENT, True, font='Segoe UI')
    text(s, x + 0.9, y, 5.0, 0.5, tt, 27, INK, True)
    text(s, x + 0.9, y + 0.5, 5.0, 0.4, dd, 19, GREY)
text(s, 0.7, 6.25, 12.0, 0.3,
     '3 位组员 · 6 个部分 · 约 18 分钟　（每人 2 个部分）', 18, TEAL, True)
text(s, 0.7, 6.6, 12.0, 0.3,
     '组员 A：01 + 05　｜　组员 B：02 + 03　｜　组员 C：04 + 06', 15, GREY)

# ============================================================== P03 divider 01
divider('01', '项目全貌', '从一句「安全第一」，到一个能用的系统')

# ============================================================== P04 痛点
s = new_slide(PALE)
header(s, 4, '01 · 项目全貌')
title(s, '实验室安全，不能只靠「巡一遍」')
cards = [
    ('01', '看不过来', '一间实验室几十个工位、上百件试剂，\n靠人眼巡查，总有盲区。'),
    ('02', '说不清楚', '只报一句「有问题」不够：\n是什么问题、在哪里、凭什么？'),
    ('03', '留不下痕', '巡查记录散落各处，\n复核、追溯、复盘都很难。'),
]
xs = [0.7, 4.76, 8.82]
for (num, tt, dd), x in zip(cards, xs):
    rrect(s, x, 2.0, 3.81, 2.95, WHITE, LINE)
    text(s, x + 0.30, 2.20, 0.8, 0.5, num, 28, ACCENT, True, font='Segoe UI')
    text(s, x + 0.30, 2.82, 3.2, 0.55, tt, 30, INK, True)
    text(s, x + 0.30, 3.50, 3.2, 1.3, dd, 20, GREY, space=1.22)
rrect(s, 0.7, 5.35, 11.93, 0.95, MINT, None)
text(s, 1.05, 5.52, 11.2, 0.6, '我们想问：能不能「拍一张照，就问一句 —— 这里安全吗？」',
     25, INK, True)

# ============================================================== P05 答案
s = new_slide(PALE)
header(s, 5, '01 · 项目全貌')
title(s, 'LabScope：安全分析，三步就能用的小工具')
text(s, 0.7, 2.0, 6.35, 4.4,
     '· 上传一张实验室照片，\n   或者一段视频、一路监控流\n'
     '· 半分钟内，拿到一份\n   看得懂的风险报告\n'
     '· 每条发现都有：\n   位置 · 证据 · 建议 · 不确定性\n'
     '· 没把握的，不硬判 ——\n   交给你复核', 25, INK, space=1.28)
stats = [('3', '类输入', '图片 · 视频 · 监控流'),
         ('11', '条发现', '本次真机演示（真实模型）'),
         ('100%', '可追溯', '每条发现都有出处')]
for i, (n, lab, dd) in enumerate(stats):
    yy = 2.0 + i * 1.58
    rrect(s, 7.5, yy, 5.13, 1.36, WHITE, LINE)
    text(s, 7.78, yy + 0.18, 1.7, 0.8, n, 46, ACCENT, True, font='Segoe UI')
    text(s, 9.55, yy + 0.18, 2.9, 0.5, lab, 24, INK, True)
    text(s, 9.55, yy + 0.72, 3.0, 0.4, dd, 17, GREY)

# ============================================================== P06 三步上手
s = new_slide(PALE)
header(s, 6, '01 · 项目全貌')
title(s, '三步上手 —— 不用懂模型，也不用写代码')
steps = [
    ('1', '接入模型', '模型设置 → 选服务商\n→ 填上自己的 API Key\n→ 点「测试连接」→ 保存'),
    ('2', '选素材', '拖入图片 / 视频，\n或者接入一路监控流。\n小样本可以一键试用。'),
    ('3', '开始分析', '点「运行分析」\n→ 看结果 → 人工复核\n→ 导出报告'),
]
for (num, tt, dd), x in zip(steps, xs):
    rrect(s, x, 2.0, 3.81, 3.35, WHITE, LINE)
    text(s, x + 0.28, 2.05, 1.0, 1.0, num, 64, ACCENT, True, font='Segoe UI')
    text(s, x + 1.15, 2.32, 2.5, 0.6, tt, 30, INK, True)
    text(s, x + 0.30, 3.30, 3.2, 1.8, dd, 21, GREY, space=1.3)
text(s, 0.7, 5.65, 12.0, 0.5,
     '整条流程，我们用空白客户端真实走过：39/39 断言通过，页面 / 控制台 0 报错。',
     23, TEAL, True)

# ============================================================== P07 divider 02
divider('02', '功能全景', '一个入口，三种输入，一整条闭环')

# ============================================================== P08 核心分析
s = new_slide(PALE)
header(s, 8, '02 · 功能全景')
title(s, '一个入口，三种输入：图片、视频、监控流')
cards = [
    ('图片', '一张照片，逐条给出：\n风险类型 · 等级 · 位置\n证据 · 建议 · 不确定性', '单张 · 逐条'),
    ('视频', '自动抽帧，逐帧分析。\n8 并发、24 帧 → 1.042 FPS\n（真视频实测）', '批量 · 逐帧'),
    ('监控流', '接入一路摄像头，\n实时预警。24 并发、90 帧\nin-stream 1.000 FPS', '实时 · 预警'),
]
for (tt, dd, tag), x in zip(cards, xs):
    rrect(s, x, 2.0, 3.81, 3.05, WHITE, LINE)
    text(s, x + 0.30, 2.20, 3.2, 0.3, tag, 15, ACCENT, True)
    text(s, x + 0.30, 2.62, 3.2, 0.55, tt, 32, INK, True)
    text(s, x + 0.30, 3.34, 3.2, 1.5, dd, 20, GREY, space=1.28)
rrect(s, 0.7, 5.32, 11.93, 0.95, AMBERBG, None)
text(s, 1.05, 5.50, 11.3, 0.6,
     '底线：证据不足 · 规则冲突 · 分析失败 → 一律转人工复核，绝不硬判。比如「不确定」不是失败，它是在告诉你：这一条，需要你自己看一眼。',
     24, AMBER, True)

# ============================================================== P09 多模型
s = new_slide(PALE)
header(s, 9, '02 · 功能全景')
title(s, '模型，你来选：多档案 · 用途路由 · 一键测试', size=38)
mini = [
    ('多档案', '识别 / 风险 / 统筹，\n一个模型一份用途，按用途路由'),
    ('预设一键填', 'CommandCode →\nDeepSeek V4.1 Flash 自动带出'),
    ('测试连接', '「保存并测试」1.9 秒\n告诉你：连不连得上'),
    ('Key 安全', '加密存本机 · 界面只显示 ***\n不进日志 · 不上传'),
]
mx = [0.7, 3.72]
my = [1.98, 4.22]
for i, (tt, dd) in enumerate(mini):
    x = mx[i % 2]
    y = my[i // 2]
    rrect(s, x, y, 2.88, 2.05, WHITE, LINE)
    text(s, x + 0.24, y + 0.18, 2.5, 0.4, tt, 24, INK, True)
    text(s, x + 0.24, y + 0.78, 2.5, 1.1, dd, 17, GREY, space=1.2)
pic(s, os.path.join(S1, '06_profile_save_test_result_1440.png'), 6.95, 1.98, 5.68)
text(s, 6.95, 5.70, 5.68, 0.4, '保存并测试 → 连接成功 · 1937 ms · deepseek/deepseek-v4.1-flash',
     16, TEAL, True)

# ============================================================== P10 闭环
s = new_slide(PALE)
header(s, 10, '02 · 功能全景')
title(s, '越用越准：复核 → 纠错 → 经验 → 版本')
flow = ['事件复核', '框选纠错', '纠错反馈', '策略版本']
fx = [0.7, 3.7, 6.7, 9.7]
for i, (t, x) in enumerate(zip(flow, fx)):
    rrect(s, x, 1.95, 2.55, 0.85, MINT if i < 3 else TEAL, None)
    text(s, x, 2.11, 2.55, 0.5, t, 22, INK if i < 3 else WHITE, True, align=PP_ALIGN.CENTER)
    if i < 3:
        text(s, x + 2.57, 2.05, 0.4, 0.6, '›', 36, ACCENT, True, align=PP_ALIGN.CENTER)
text(s, 0.7, 3.05, 6.4, 3.3,
     '· 每次人工复核都留痕，原始报告保留\n'
     '· 纠错沉淀成「经验数据集」，换模型也能读\n'
     '· 策略版本可回滚，哪一版出的结论查得到\n'
     '· 模型评测：56 张基准，自选张数 / 并发，\n   测前先声明费用 → 准确率、延迟、\n   建议并发、预警滞后，一次看全', 20, INK, space=1.28)
pic(s, os.path.join(S2, 'events.png'), 7.25, 3.12, 2.62)
pic(s, os.path.join(S2, 'benchmark.png'), 10.0, 3.12, 2.62)
text(s, 7.25, 4.85, 2.62, 0.3, '事件复核', 15, GREY, True)
text(s, 10.0, 4.85, 2.62, 0.3, '模型评测', 15, GREY, True)

# ============================================================== P11 divider 03
divider('03', '真机演示', '不是截图造梦 —— 空白客户端，真人鼠标键盘，真模型')

# ============================================================== P12 demo 1
s = new_slide(PALE)
header(s, 12, '03 · 真机演示')
title(s, '演示 ① 从空白客户端开始，配好一个真实模型')
text(s, 0.7, 2.0, 5.35, 3.9,
     '· 全新 Edge 配置：\n   cookies 0，localStorage 空\n'
     '· 选预设 CommandCode →\n   deepseek/deepseek-v4.1-flash\n'
     '· 填自己的 Key → 点「保存并测试」\n   → 连接成功 · 1937 ms\n'
     '· 39/39 断言通过 · 页面 / 控制台 0 报错', 22, INK, space=1.3)
pic(s, os.path.join(S1, '06_profile_save_test_result_1440.png'), 6.3, 1.96, 6.33)
text(s, 6.3, 5.98, 6.33, 0.35, '保存并测试：连接成功 · 1937 ms', 16, TEAL, True)

# ============================================================== P13 demo 2
s = new_slide(PALE)
header(s, 13, '03 · 真机演示')
title(s, '演示 ② 上传一张图，看到会「说话」的结果')
text(s, 0.7, 2.0, 5.35, 3.9,
     '· 鼠标点上传 → 选 risk_104.jpg\n'
     '· 点「运行分析」→ 真实模型调用\n'
     '· 3 次模型调用 · 23,314 tokens\n'
     '· 101 秒 → 结果出现在页面上\n'
     '· 11 条发现，其中 2 条高风险\n'
     '· 每条都有位置、证据、建议', 22, INK, space=1.3)
pic(s, os.path.join(S1, '10_result_rendered_1440.png'), 6.3, 1.96, 6.33)
text(s, 6.3, 5.98, 6.33, 0.35, '真实模型返回：11 条发现（2 条 high）', 16, TEAL, True)

# ============================================================== P14 demo 3
s = new_slide(PALE)
header(s, 14, '03 · 真机演示')
title(s, '演示 ③ 每一步都能对上账：模型、用量、成本')
text(s, 0.7, 2.0, 5.35, 3.9,
     '· routing.model_used =\n   deepseek/deepseek-v4.1-flash\n'
     '· prompt 10,024 + completion 13,290\n   = 23,314 tokens\n'
     '· 预估成本 $0.0126368\n'
     '· 3 条 usage 记录 + 3 条 cost 记录\n   全部指向同一个模型\n'
     '· 花了多少钱、用了多久，一查就知道', 22, INK, space=1.3)
pic(s, os.path.join(S1, '11_trace_model_used_1440.png'), 6.3, 1.96, 6.33)
text(s, 6.3, 5.98, 6.33, 0.35, '分析过程 → 模型、调用次数、token、成本全在案', 16, TEAL, True)

# ============================================================== P15 divider 04
divider('04', '架构与关键设计', '它为什么能跑？因为我们把「不确定」关进了边界')

# ============================================================== P16 架构
s = new_slide(PALE)
header(s, 16, '04 · 架构与关键设计')
title(s, '一张图看全：从浏览器到一份可追溯的报告')
layers = [
    ('浏览器 UI', '场景分析 · 模型设置 · 事件复核 · 模型评测 · 分析记录', DARK, WHITE),
    ('Flask API', '/api/analyze · /api/profiles · /api/events · /api/benchmark …', WHITE, INK),
    ('分析主链', '感知（VLM / YOLO / OCR） → 规则判定 → 证据 → 三态结论', WHITE, INK),
    ('多模型调度', '候选排序 → 失败重试 → 预算护栏 → 用量记账', WHITE, INK),
    ('落地', '报告 · 事件库 · 策略版本 · 纠错经验', MINT, INK),
]
yy = 1.95
for i, (tt, dd, fc, tc) in enumerate(layers):
    rrect(s, 0.7, yy, 11.93, 0.74, fc, None if fc != WHITE else LINE)
    text(s, 0.95, yy + 0.13, 2.4, 0.5, tt, 24, tc, True)
    text(s, 3.45, yy + 0.16, 9.0, 0.5, dd, 20, tc if tc == WHITE else GREY)
    if i < len(layers) - 1:
        text(s, 0.85, yy + 0.73, 0.5, 0.4, '▼', 13, ACCENT, True)
    yy += 0.90

# ============================================================== P17 调度与预算
s = new_slide(PALE)
header(s, 17, '04 · 架构与关键设计')
title(s, '选谁、花多少、谁兜底 —— 全部写成规则')
cards = [
    ('候选排序', '当前模型设置 → 风险档案 → 注册表；\n同一个 base_url + model 只留一个。'),
    ('失败重试', '这一路失败，按顺序试下一路；\n重试次数有上限，不会无限烧钱。'),
    ('预算先行', '每次调用先占额度；成功 / 失败都有\n精确回执，不会重复扣。'),
    ('花超就停', '预估超上限 → 拒跑；\n先 pilot 小测，再确认全量。'),
]
for i, (tt, dd) in enumerate(cards):
    x = 0.7 + (i % 2) * 6.1
    y = 1.98 + (i // 2) * 2.2
    rrect(s, x, y, 5.84, 1.98, WHITE, LINE)
    text(s, x + 0.28, y + 0.15, 5.2, 0.5, tt, 26, INK, True)
    text(s, x + 0.28, y + 0.78, 5.2, 1.0, dd, 20, GREY, space=1.25)
text(s, 0.7, 6.45, 12.0, 0.4,
     '用量口径统一：prompt / completion / total-only 都算得清、记得准。', 20, TEAL, True)

# ============================================================== P18 证据与安全
s = new_slide(PALE)
header(s, 18, '04 · 架构与关键设计')
title(s, '结论可以错，证据不能编')
chips = ['位置', '时间', '证据', '建议', '不确定性']
cx = 0.7
for ch in chips:
    ww = 1.05 if len(ch) <= 2 else 1.35
    rrect(s, cx, 2.0, ww, 0.55, MINT, None)
    text(s, cx, 2.08, ww, 0.4, ch, 18, TEAL, True, align=PP_ALIGN.CENTER)
    cx += ww + 0.18
text(s, 0.7, 2.8, 5.9, 3.4,
     '· 证据不足 / 互相打架 → uncertain，\n   转人工复核。\n'
     '· 人工可以覆盖；改判留痕，\n   原始报告保留。\n'
     '· 每一条结论都可回溯、可回滚。', 21, INK, space=1.3)
rrect(s, 6.95, 1.98, 5.68, 4.5, WHITE, LINE)
text(s, 7.25, 2.15, 5.1, 0.5, '安全与隐私防线', 26, INK, True)
text(s, 7.25, 2.8, 5.1, 3.4,
     '· API Key 加密存本机、界面脱敏，\n   不进日志\n'
     '· 接口只允许 https 或本机回环\n'
     '· 上传的图发去哪里，界面写明白\n'
     '· 本地模型可选：图片不出本机\n'
     '· 所有改动有版本、可回滚', 20, INK, space=1.25)

# ============================================================== P19 divider 05
divider('05', '我们付出的努力', '不是一天写完的作业，是一轮又一轮改出来的')

# ============================================================== P20 数字
s = new_slide(PALE)
header(s, 20, '05 · 我们付出的努力')
title(s, '数字里的工作量')
stats = [
    ('4,397', '项测试通过', '全量回归 · 2 skipped'),
    ('18', '轮独立复审', 'R1 → R18'),
    ('19.1B', 'tokens 开发用量', '76,242 条 assistant 消息'),
    ('980', '个子智能体', '992 个相关会话'),
    ('28', '路并行审计', '首轮扫约 7.38 万行代码'),
    ('2', '轮零新发现', 'R17、R18 连续收口'),
]
for i, (n, lab, dd) in enumerate(stats):
    x = 0.7 + (i % 3) * 4.05
    y = 1.95 + (i // 3) * 2.15
    rrect(s, x, y, 3.78, 1.98, WHITE, LINE)
    text(s, x + 0.25, y + 0.15, 3.2, 0.85, n, 48, ACCENT, True, font='Segoe UI')
    text(s, x + 0.25, y + 1.02, 3.2, 0.4, lab, 23, INK, True)
    text(s, x + 0.25, y + 1.5, 3.2, 0.35, dd, 15, GREY)
text(s, 0.7, 6.5, 12.0, 0.35,
     '这不是一天写完的作业 —— 是两个月、一轮又一轮改出来的。最忙的时候，我们一天之内复跑了好几次全量测试，就为了确认一次修改没有碰坏别的东西。', 21, TEAL, True)

# ============================================================== P21 质量闭环
s = new_slide(PALE)
header(s, 21, '05 · 我们付出的努力')
title(s, '质量是怎么练出来的：发现 → 复现 → 修 → 回归', size=36)
vals = [22, 10, 2, 6, 4, 4, 0, 0]
labels = ['R11', 'R12', 'R13', 'R14', 'R15', 'R16', 'R17', 'R18']
base_y = 5.55
maxh = 2.25
for i, (v, lb) in enumerate(zip(vals, labels)):
    x = 0.85 + i * 0.78
    hh = max(0.04, v / 22.0 * maxh)
    bar(s, x, base_y - hh, 0.52, hh, ACCENT if v > 0 else 'B9D9D3')
    text(s, x - 0.08, base_y - hh - 0.42, 0.7, 0.4, str(v), 18,
         INK if v > 0 else ACCENT, True, align=PP_ALIGN.CENTER)
    text(s, x - 0.08, base_y + 0.08, 0.7, 0.3, lb, 14, GREY, align=PP_ALIGN.CENTER)
text(s, 0.85, 1.82, 6.6, 0.3, '每轮「新编号发现」条数', 14, GREY)
text(s, 7.5, 2.05, 5.15, 3.3,
     '· 每一轮同一套流程：\n   复审 → 复现 → 修 → 全量回归\n'
     '· 每条问题都带探针，修完再复核\n'
     '· 22 → 10 → 2 → 6 → 4 → 4 → 0 → 0\n'
     '· 全量：4,397 passed / 2 skipped', 20, INK, space=1.32)
text(s, 0.7, 6.05, 12.0, 0.4,
     '最后两轮，新编号发现为 0 —— 我们才敢说：可以收了。', 21, TEAL, True)

# ============================================================== P22 divider 06
divider('06', '成果 · 局限 · 展望', '把能做的做到最好，也把还差什么讲清楚')

# ============================================================== P23 成果与局限
s = new_slide(PALE)
header(s, 23, '06 · 成果 · 局限 · 展望')
title(s, '我们做到了什么，还差什么')
text(s, 0.7, 1.95, 5.9, 0.4, '我们做到的', 24, TEAL, True)
text(s, 0.7, 2.45, 5.9, 3.4,
     '✓ 真机全流程：39/39 断言、12 张截图、0 报错\n'
     '✓ 多模型档案 + 用途路由 + 预算护栏\n'
     '✓ 人工复核 · 纠错反馈 · 策略版本 · 模型评测\n'
     '✓ 4,397 项测试全绿\n'
     '✓ 连续两轮复审零新增', 20, INK, space=1.35)
bar(s, 6.9, 1.95, 0.05, 4.2, LINE)
text(s, 7.25, 1.95, 5.4, 0.4, '还差的（我们照实说）', 24, AMBER, True)
text(s, 7.25, 2.45, 5.35, 3.4,
     '· 独立、干净的人工 gold 测试集尚未建立\n'
     '· bbox AP50 0.3984（in-sample），\n   离 90% 的目标还有差距\n'
     '· 监控流长测 / 真实 RTSP 尚未展开\n'
     '· 更多真实场景的验证，要做', 20, INK, space=1.35)
rrect(s, 0.7, 5.6, 11.93, 0.85, MINT, None)
text(s, 1.05, 5.76, 11.3, 0.5,
     '我们不说它「完美」——但它真的能跑、能查、能改。如果还有时间，我们最想做的，是把它带进真实的实验室，让老师和同学真正用起来。', 24, INK, True)

# ============================================================== P24 结语
s = new_slide(DARK)
for dd, col in ((6.4, '11484A'), (5.0, '145355'), (3.6, '17605F')):
    oval(s, 8.8, 0.9, dd, None, col, 2.2)
text(s, 0.7, 0.8, 10.0, 0.4, 'LabScope · 工科导论结题报告', 20, ACCENT2, True)
text(s, 0.7, 2.0, 11.5, 1.2, '让每一间实验室，', 50, WHITE, True)
text(s, 0.7, 3.0, 11.5, 1.2, '都有一双「不眨眼」的眼睛。', 50, WHITE, True)
bar(s, 0.7, 4.35, 2.0, 0.08, ACCENT2)
text(s, 0.7, 4.75, 11.0, 0.5, '谢谢！欢迎老师和同学们提问', 32, 'CFE9E2', True)
text(s, 0.7, 5.9, 11.0, 0.4,
     '组员：____________　____________　____________　｜　指导教师：祝澜耘', 20, '9FCBC2')
text(s, 0.7, 6.35, 11.0, 0.4, '2026 年 12 月', 18, '7FA9A2')

# ============================================================== speaker notes
NOTES = [
    '各位老师、同学，大家好。我们组今天汇报的工科导论结题项目叫 LabScope —— 实验室安全智能识别系统。我是 ______，和我一起完成汇报的还有 ______ 和 ______。我们的指导老师是祝澜耘老师。这个项目我们前后做了两个月 —— 从十月底的第一条指令，一直到昨天深夜。',
    '今天的汇报一共六个部分：项目全貌、功能全景、真机演示、架构与关键设计、我们付出的努力，以及成果、局限和下一步。时间大约十八分钟。中间有不清楚的地方，欢迎随时举手打断。',
    '先看第一部分：我们想解决什么问题，又做出了一个什么东西。这部分会讲清楚：我们为什么做、做成了什么样子，以及它和一般的「AI 识别」有什么不一样。',
    '实验室安全检查现在怎么做？通常是安全员一间一间巡，看一圈，记一下。这件事有三个痛点。第一，看不过来：一间实验室几十个工位、上百件试剂，人眼总有盲区。第二，说不清楚：只报一句「有问题」不够，还要说清是什么问题、在哪里、凭什么。第三，留不下痕：巡查记录散落各处，想复核、想复盘都很难。我们想问的是：能不能拍一张照片，然后问一句 —— 这里安全吗？这个问题，就是我们整个项目的起点。我们不是为了做一个「看起来很酷」的 demo，而是想给安全检查这件小事，找一个省力、又靠得住的办法。',
    '这就是 LabScope。上传一张实验室照片，半分钟左右，就能拿到一份看得懂的风险报告。每条发现都带着位置、证据、建议和不确定性。没有把握的判断它不会硬说，而是交给你复核。它支持三种输入：图片、视频和监控流。它不是一个只会说「有风险」的黑盒 —— 每一条结论，你都能往下点到它的证据。',
    '用起来只有三步。第一步接模型：进模型设置，选服务商，填上自己的 Key，点测试连接，保存。第二步选素材：拖入图片或视频，或者接一路监控流。第三步开始分析：点「运行分析」，看结果，做人工复核。不用懂模型，也不用写代码。等一会儿演示环节，我们会真的从空白客户端走一遍这三步。',
    '第二部分，看看它具体能做什么。这一部分我们不讲参数，只讲：一个用户打开它，能做什么。',
    '一个入口，三种输入。传图片，它逐条给出风险类型、等级、位置、证据、建议和不确定性。传视频，它自动抽帧、逐帧分析 —— 我们实测 8 并发、24 帧是 1.042 FPS。接监控流，它实时预警 —— 24 并发、90 帧 in-stream 跑到 1.000 FPS。还有一条底线：证据不足、规则冲突、分析失败，一律转人工复核，绝不硬判。',
    '模型这块我们做得很细。用户可以自己添加多个模型档案，分别勾选「识别」「风险」「统筹」的用途，系统按用途路由。选一个预设，CommandCode、DeepSeek V4.1 Flash 的地址和模型名就自动填好。点「保存并测试」，1.9 秒就告诉你连接成不成功。Key 加密存在本机，界面上只显示三个星号，也不会进日志。除了 CommandCode，常见的 OpenAI、Anthropic、本机 Ollama 接口都支持。',
    '光会分析还不够，我们希望它越用越准。这里是一条闭环：事件复核、框选纠错、纠错反馈、策略版本 —— 每一次人工复核都留痕，原报告保留；纠错会沉淀成一份经验数据集，换模型也能读；策略版本可以回滚，哪一版出的结论都查得到。另外还有模型评测：56 张基准图，张数、并发用户自己选，测前先声明费用，跑完给准确率、延迟、建议并发和预警滞后。说白了，我们不是让人去适应系统，而是让系统跟着人，越来越懂这间实验室。',
    '下面进入最直观的部分 —— 真机演示。接下来这三页，都是刚才真实跑出来的截图，没有 PS，也没有替换文字。',
    '这段演示不是摆拍。我们用了一个全新的、空白的浏览器配置：cookies 是 0，localStorage 是空的。然后用真实的鼠标和键盘，一步一步从头来：先选预设、填 Key，再点「保存并测试」—— 页面返回连接成功，耗时 1937 毫秒。整条链路 39 个断言全部通过，页面和控制台 0 报错。我们特意强调：没有预置密钥、没有 mock，也没有用脚本替我们点按钮 —— 每一步都是真的鼠标和键盘。',
    '接着上传一张真实的实验室照片，点运行。3 次模型调用、23,314 个 token、101 秒之后，屏幕上出现 11 条发现，其中 2 条是高风险。比如图里能看出：有人没戴手套，个人防护没穿齐 —— 这些不是写死的答案，是模型看着图说出来的。',
    '我们不只是给答案，也告诉你过程：用了哪个模型、花了多少 token、花了多少钱、用了多久。模型用的是 deepseek/deepseek-v4.1-flash，三条用量记录和三条计费记录都指向它。这里的 est. 是估算，真正的账单以服务商为准；但怎么估的、用了多少，系统都摊开给你看。',
    '第四部分，讲它为什么能跑起来，以及我们在设计上留了哪些「护栏」。如果只能记住一句话，那就是：我们把不确定的模型输出，关进了确定性的安全边界。',
    '从上到下：最上面是浏览器界面，场景分析、模型设置、复核、评测、记录都在这里。下面是 Flask 的接口层。再下面是分析主链：感知 —— VLM、YOLO、OCR，接着规则判定、证据，最后给出三态结论。这些不是拍脑袋的：规则、证据、置信度，都是可配置、可查看的。再下面负责多模型调度：候选排序、重试、预算护栏、用量记账。最后落地成报告、事件库、策略版本和纠错经验。中间任何一层出问题，都有对应的降级和人工接手 —— 这是它能稳的原因。',
    '调度不是「随便叫个模型」。候选有顺序：当前模型设置、风险档案、注册表，同一个地址加模型只留一个。这一路失败，就按顺序试下一路。预算也有闸门：每次调用先占额度，成功还是失败都有精确回执，不会重复扣。预估超过上限就直接拒跑，先用 pilot 小测一步，再向用户确认要不要跑全量。用量口径也统一了，prompt、completion、total-only 都算得清。说花多少，就是多少。如果所有候选都失败，系统会明说「分析失败」，不会偷偷塞给你一个 mock 结果。',
    '我们有一条原则：结论可以错，证据不能编。每条发现都带五件套：位置、时间、证据、建议、不确定性。证据不足、互相打架，就标成不确定，转人工复核；人工可以覆盖，改判留痕，原始报告保留。安全上，Key 加密保存、界面脱敏、不进日志；接口只允许 https 或者本机回环；图片发到哪里，界面写得很清楚。我们希望在「能识别」和「敢用」之间，至少把该说的都说清楚。这是我们对「可信 AI」的理解：不是嘴上说可信，而是每一步都留得下来、查得回去。',
    '第五部分，讲讲我们到底花了多少功夫。这部分可能有点「枯燥」，但它是我们最花时间的地方。',
    '这些数字：4,397 项测试通过；18 轮独立复审；19.1B 的 token 开发用量；980 个子智能体会话；28 路并行审计，一口气扫了约 7.38 万行；最后两轮复审，新编号发现是 0。这背后有近二十轮的返工和无数次全量回归。这不是一天写完的作业，是两个月、一轮又一轮改出来的。',
    '质量是怎么来的？每一轮都是同一套流程：独立复审 → 每条都要可复现 → 修 → 全量回归 → 再复审。这是每轮的新发现条数：R11 是 22 条，R12 是 10 条，随后 2 条、6 条、4 条、4 条，到 R17、R18 连续两轮是 0。全量测试 4,397 项通过、2 项跳过。修完一定跑全量 —— 这个环节一次都没跳过。表里的每个数字，都能在报告里找到对应的测试和探针。',
    '最后一部分：成果、局限和下一步。我们做成了什么、还差什么、接下来往哪里走。',
    '我们做成了这些：真机全流程 39/39 通过；多模型档案、用途路由、预算护栏；人工复核、纠错反馈、策略版本和模型评测；4,397 项测试全绿，最后连续两轮复审零新增。也说实话，还差什么：还没有一份独立、干净的人工 gold 测试集；bbox 的 AP50 是 0.3984（in-sample），离 90% 的目标还有差距；监控流的长测和真实 RTSP 还没展开。我们不说它完美，但它真的能跑、能查、能改。',
    '最后用一句话收尾：我们希望，让每一间实验室，都有一双不眨眼的眼睛。我们是 ______ 组，指导老师祝澜耘老师。谢谢大家，欢迎提问。',
]

for i, sl in enumerate(prs.slides):
    sl.notes_slide.notes_text_frame.text = NOTES[i]

prs.save(OUT)
print('saved', OUT, 'slides', len(prs.slides))
print('notes chars', sum(len(n) for n in NOTES))

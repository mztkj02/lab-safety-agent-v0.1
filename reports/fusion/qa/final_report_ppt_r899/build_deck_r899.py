# -*- coding: utf-8 -*-
"""r899 结题报告 PPT 生成脚本（LabScope / 工科导论）。

设计语言取软件 UI：深青绿 + 亮青，浅薄荷底，安全/风险用琥珀与砖红；
16:9，36 页，6 个部分（3 的倍数，3 人各 2 部分）；标题 40pt，正文 20-26pt。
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

OUT = os.path.join(BASE, 'LabScope_结题报告_r906.pptx')

W, H = 13.333, 7.5
TOTAL_SLIDES = 36
FONT_SCALE = 0.88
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
    if size >= 14:  # r900：整体字号略降一档（老师反馈「稍微小一点」）
        size = max(10, int(round(size * FONT_SCALE)))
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
    _n = len(prs.slides)
    text(s, 0.7, 0.30, 8.0, 0.30, tag, 14, GREY, True)
    text(s, 10.7, 0.30, 1.93, 0.30, '%02d / %d' % (_n, TOTAL_SLIDES), 12, GREY, align=PP_ALIGN.RIGHT)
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
text(s, 0.7, 5.78, 12.0, 0.3,
     '＋ 特别篇 A · 人性化设计（P11–P14）　｜　特别篇 B · 走过的弯路（P28–P31）', 14, ACCENT, True)
text(s, 0.7, 6.22, 12.0, 0.3,
     '3 位组员 · 6 个部分 · 2 个特别篇 · 约 19 分钟', 18, TEAL, True)
text(s, 0.7, 6.58, 12.0, 0.3,
     '组员 A：01 + 04 + 06　｜　组员 B：02 + 特A + 03　｜　组员 C：05 + 特B', 15, GREY)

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
     '底线：证据不足 · 规则冲突 · 分析失败 → 一律转人工复核，绝不硬判。',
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

# ============================================================== SPECIAL A · 人性化设计
s = new_slide(DARK)
text(s, 0.7, 0.55, 6.0, 0.35, 'SPECIAL A · 特别篇', 16, ACCENT2, True)
text(s, 0.62, 1.15, 5.0, 2.6, 'UX', 150, '16524F', True, font='Segoe UI')
text(s, 5.6, 3.15, 7.0, 0.9, '人性化设计', 50, WHITE, True)
bar(s, 5.6, 4.15, 1.2, 0.10, ACCENT2)
text(s, 5.6, 4.5, 6.9, 0.8, '功能决定它能不能用；这些细节，决定你愿不愿意用。', 24, 'A9D8CE')
for dd, col in ((5.8, '12494A'), (4.5, '15575A'), (3.2, '186466')):
    oval(s, 9.3, 1.0, dd, None, col, 2.0)

# ---- A1 告警与通知
s = new_slide(PALE)
header(s, 12, 'SPECIAL A · 人性化设计')
title(s, '告警与通知：不吵、不漏、不越界', size=36)
alerts = [
    ('不吵', '· 连续帧去抖：连续 2 帧\n   命中才算数（可调 1–10）\n· 同帧 / 缓存 / 合并帧\n   不算「连续」\n· 高危可即时触发'),
    ('不越界', '· 通知默认关闭，\n   用户 opt-in 才发\n· 只发白名单摘要：\n   不带图片、证据、凭据\n· 不跟随重定向 · 3 秒超时'),
    ('不添乱', '· 通知失败不影响分析\n   —— 只记一条错误，\n   结果照常返回\n· 通知结果回写 alerts\n· 告警有 alert_id，可追溯'),
]
for (tt, dd), x in zip(alerts, xs):
    rrect(s, x, 1.98, 3.81, 3.35, WHITE, LINE)
    text(s, x + 0.30, 2.15, 3.2, 0.55, tt, 30, INK, True)
    bar(s, x + 0.30, 2.78, 0.6, 0.07, ACCENT)
    text(s, x + 0.30, 2.98, 3.2, 2.1, dd, 19, GREY, space=1.28)
rrect(s, 0.7, 5.55, 11.93, 0.82, MINT, None)
text(s, 1.05, 5.70, 11.3, 0.5,
     '告警不是越多越好 —— 该响的时候响，不该响的时候安静。', 23, INK, True)

# ---- A2 小别扭
s = new_slide(PALE)
header(s, 13, 'SPECIAL A · 人性化设计')
title(s, '这些小别扭，我们一个一个修掉了', size=36)
pairs = [
    ('首屏 5 层提醒，上传区被挤出屏幕', '折叠成「三步开始」；上传区首屏可见'),
    ('选到非法文件，旧图还被拿去跑', '先清旧状态，再告诉你为什么拒'),
    ('打开历史记录，页面跳回顶部', '滚到结果，并聚焦标题'),
    ('mock 里「0 次 / 失败 / 3 次」打架', '统一说法：模拟调用 ≠ 真实调用'),
    ('高危默认不勾，豁免被静默删掉', '高危默认勾选；豁免在摘要 / 报告 / 明细回显'),
    ('「保留天数」下轮生效 —— 其实没调度', '如实写：只是脚本参数，要手动跑'),
]
yy = 2.02
for a, b in pairs:
    text(s, 0.7, yy, 5.45, 0.4, '✗ ' + a, 17, GREY)
    text(s, 6.28, yy - 0.02, 0.45, 0.4, '→', 20, ACCENT, True)
    text(s, 6.82, yy, 5.8, 0.4, '✓ ' + b, 17, INK, True)
    hline(s, 0.7, yy + 0.47, 12.63, yy + 0.47, LINE, 0.8)
    yy += 0.66
text(s, 0.7, 6.1, 12.0, 0.3,
     'UX 复审：61 张截图 → 14 条「反人性」问题；P1 6/6 已修，P2 部分。', 15, TEAL, True)

# ---- A3 多做的四件事
s = new_slide(PALE)
header(s, 14, 'SPECIAL A · 人性化设计')
title(s, '我们还多做了这四件事', size=36)
extras = [
    ('01 · 本地也能跑', '接本机 Ollama', '图片不出本机；没 Key 也能先用 mock 走一遍流程，看看效果再决定。'),
    ('02 · 全过程透明', '模型 · 耗时 · token · 花费', '每次分析都摊开；测前先给费用预估，pilot 小测后再确认全量。'),
    ('03 · 可追溯 + 可回滚', '证据五件套', '位置 · 时间 · 证据 · 建议 · 不确定性；改判留痕，策略版本可回滚。'),
    ('05 · 文档与测试', '4,490 项测试 · 18 轮复审', '几十份设计 / 审计报告留在仓库里 —— 每一步都有据可查。'),
]
for i, (tag, tt, dd) in enumerate(extras):
    x = 0.7 + (i % 2) * 5.95
    y = 1.98 + (i // 2) * 2.1
    rrect(s, x, y, 5.72, 1.95, WHITE, LINE)
    text(s, x + 0.28, y + 0.14, 5.1, 0.3, tag, 14, ACCENT, True)
    text(s, x + 0.28, y + 0.50, 5.1, 0.5, tt, 25, INK, True)
    text(s, x + 0.28, y + 1.08, 5.1, 0.8, dd, 19, GREY, space=1.2)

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
text(s, 0.7, 6.42, 12.0, 0.32,
     '内置权重：lab_items_yolo.pt（90 类）· heinsight_chemical.pt · ppe_zoom_yolo26m.pt（COCO yolo26m）—— 随仓库走，换机可跑',
     15, GREY)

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
    ('4,490', '项测试通过', '2 skipped · r906 定向 98 通过'),
    ('18', '轮独立复审', 'R1 → R18'),
    ('19.89B', 'tokens 总消耗', '79,010 条 assistant 消息'),
    ('995', '个子智能体', '1,007 个相关会话 · 新增 13'),
    ('28', '路并行审计', '首轮扫约 7.38 万行代码'),
    ('r906', '多账号与审计上线', '三层角色 · 多端 · 实时日志'),
]
for i, (n, lab, dd) in enumerate(stats):
    x = 0.7 + (i % 3) * 4.05
    y = 1.95 + (i // 3) * 2.15
    rrect(s, x, y, 3.78, 1.98, WHITE, LINE)
    text(s, x + 0.25, y + 0.15, 3.2, 0.85, n, 48, ACCENT, True, font='Segoe UI')
    text(s, x + 0.25, y + 1.02, 3.2, 0.4, lab, 23, INK, True)
    text(s, x + 0.25, y + 1.5, 3.2, 0.35, dd, 15, GREY)
text(s, 0.7, 6.5, 12.0, 0.35,
     '这不是一天写完的作业 —— 是两个月、一轮又一轮改出来的。', 21, TEAL, True)

# ============================================================== P21 开发用了哪些模型（表）
MODEL_ROWS = [
    (1, 'commandcode', 'deepseek/deepseek-v4.1-flash', 34995, 7828792546),
    (2, 'stepfun', 'step-5', 13088, 5056047137),
    (3, 'deepseek-account', 'deepseek-flash', 18292, 4182032084),
    (4, 'tongji', 'DeepSeek-V4.1-Flash', 5315, 1321210336),
    (5, 'commandcode', 'deepseek/deepseek-v4.1-flash-fast', 2246, 808065729),
    (6, 'kimicode', 'k3.1-pro', 3335, 526830816),
    (7, 'commandcode', 'Qwen/Qwen3.8-Flash', 537, 58742067),
    (8, 'deepseek-account', 'deepseek-v4-pro', 179, 35181047),
    (9, 'zhipu', 'glm-5.4', 298, 18537097),
    (10, 'tongji', 'GLM-5.3', 141, 12379900),
    (11, 'tongji', 'Kimi-K3.1-Pro', 215, 11788570),
    (12, 'minimax', 'MiniMax-M4', 190, 11032906),
    (13, 'kimicode', 'k3.1-pro-highspeed', 13, 6422231),
    (14, 'commandcode', 'minimax/minimax-m3.1-flash', 65, 5879031),
    (15, 'tongji', 'GLM-5.3-Flash', 32, 2728972),
    (16, 'zhipu', 'glm-4.5-flash', 27, 1235540),
    (17, 'commandcode', 'Qwen/Qwen3.7-Flash', 16, 1206821),
    (18, 'tongji', 'MiMo-V2.6-Pro', 13, 570698),
    (19, 'gemini', 'gemini-3.5-flash-lite', 7, 352327),
    (20, 'zhipu', 'glm-5.3-flash', 3, 132065),
    (21, 'tongji', 'MiMo-V2.6-Flash', 2, 94272),
    (22, 'tongji', 'MiniMax-M3.1-Flash', 1, 33330),
]


def fmt_tok(v):
    if v >= 1e9:
        return '%.2fB' % (v / 1e9)
    if v >= 1e6:
        return '%.1fM' % (v / 1e6)
    return '%.1fK' % (v / 1e3)


s = new_slide(PALE)
header(s, 21, '05 · 我们付出的努力')
title(s, '开发用了哪些模型？—— 22 组 provider × model', size=36)
text(s, 0.7, 1.76, 12.0, 0.3,
     '12-24 04:15 快照 · 按 totalTokens 降序 · 条数 = 有 usage 的 assistant 消息（去重后）', 14, GREY)


def model_table(x0, rows):
    hx = [x0, x0 + 0.26, x0 + 0.26 + 1.50, x0 + 0.26 + 1.50 + 2.80, x0 + 0.26 + 1.50 + 2.80 + 0.62]
    text(s, hx[0], 2.06, 0.26, 0.3, '#', 12, GREY, True, font='Segoe UI')
    text(s, hx[1], 2.06, 1.50, 0.3, 'provider', 12, GREY, True)
    text(s, hx[2], 2.06, 2.80, 0.3, 'model', 12, GREY, True)
    text(s, hx[3], 2.06, 0.62, 0.3, '条数', 12, GREY, True, align=PP_ALIGN.RIGHT)
    text(s, hx[4], 2.06, 0.70, 0.3, 'tokens', 12, GREY, True, align=PP_ALIGN.RIGHT)
    hline(s, x0, 2.40, x0 + 5.88, 2.40, ACCENT, 1.5)
    yy = 2.49
    for rank, prov, model, msgs, toks in rows:
        text(s, hx[0], yy, 0.26, 0.3, str(rank), 12, GREY, True, font='Segoe UI')
        text(s, hx[1], yy, 1.50, 0.3, prov, 12, INK)
        text(s, hx[2], yy, 2.80, 0.3, model, 12, INK)
        text(s, hx[3], yy, 0.62, 0.3, '{:,}'.format(msgs), 12, INK, align=PP_ALIGN.RIGHT)
        text(s, hx[4], yy, 0.70, 0.3, fmt_tok(toks), 12, ACCENT, True,
             align=PP_ALIGN.RIGHT, font='Segoe UI')
        yy += 0.332


model_table(0.7, MODEL_ROWS[:11])
model_table(6.75, MODEL_ROWS[11:])
text(s, 0.7, 6.38, 12.0, 0.3,
     '8 家 provider · 22 组 model · 合计 19,889,295,522 tokens / 79,010 条消息 · 另有 12 条无 usage 消息未计',
     14, GREY)
text(s, 0.7, 6.66, 12.0, 0.3,
     '去重：按 message id 去掉 160 条历史 isSeeded 副本；未列出的 0 用量记录不计。', 12, GREY)

# ============================================================== P22 Token 柱状图
s = new_slide(PALE)
header(s, 22, '05 · 我们付出的努力')
title(s, 'Token 都花在哪了？—— 19.89 B 的分布', size=36)
text(s, 0.7, 1.76, 12.0, 0.3,
     '12-24 04:15 快照 · 按 totalTokens · 前 10 名 + 其他 12 组合并', 14, GREY)
BARS = [
    ('deepseek-v4.1-flash', 7828792546),
    ('step-5', 5056047137),
    ('deepseek-flash', 4182032084),
    ('DeepSeek-V4.1-Flash', 1321210336),
    ('deepseek-v4.1-flash-fast', 808065729),
    ('k3.1-pro', 526830816),
    ('Qwen3.8-Flash', 58742067),
    ('deepseek-v4-pro', 35181047),
    ('glm-5.4', 18537097),
    ('GLM-5.3', 12379900),
    ('其他 12 组', 41476763),
]
MAXB = BARS[0][1]
yy = 2.10
for i, (nm, v) in enumerate(BARS):
    wv = max(0.05, v / MAXB * 3.65)
    text(s, 0.7, yy - 0.03, 2.55, 0.3, nm, 14,
         INK if i < 10 else GREY, i == 0)
    rrect(s, 3.42, yy + 0.04, wv, 0.24,
          ACCENT if i < 3 else ('7FC9BC' if i < 10 else 'C4E2DB'), None, radius=0.5)
    text(s, 7.12, yy - 0.03, 0.9, 0.3, fmt_tok(v), 13, INK, True,
         align=PP_ALIGN.RIGHT, font='Segoe UI')
    yy += 0.375
text(s, 0.7, 6.25, 7.4, 0.3, '前 3 名 = 85.8%　｜　前 5 名 = 96.5%', 15, TEAL, True)

rrect(s, 8.55, 1.98, 4.08, 4.62, WHITE, LINE)
text(s, 8.8, 2.08, 3.6, 0.3, 'TOKEN 总消耗', 13, GREY, True)
text(s, 8.8, 2.34, 3.8, 0.75, '19.89 B', 40, ACCENT, True, font='Segoe UI')
text(s, 8.8, 3.16, 3.7, 1.3,
     'input 422,464,675 · 2.12%\ncacheRead 19,406,272,705 · 97.57%\noutput 60,558,142 · 0.30%',
     14, INK, space=1.35)
hline(s, 8.8, 4.62, 12.4, 4.62, LINE)
text(s, 8.8, 4.74, 3.7, 1.5,
     '主会话 9.56 B ｜ 子智能体 10.32 B\n79,010 条 assistant 消息\n1,007 个会话（主 12 + 子 995）',
     14, INK, space=1.32)
text(s, 8.8, 5.98, 3.7, 0.3, 'cacheRead 占 97.57%：大头是缓存命中', 12, GREY)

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
     '· 全量：4,490 passed / 2 skipped', 20, INK, space=1.32)
text(s, 0.7, 6.05, 12.0, 0.4,
     '最后两轮，新编号发现为 0 —— 我们才敢说：可以收了。', 21, TEAL, True)

# ============================================================== SPECIAL B · 走过的弯路
s = new_slide(DARK)
text(s, 0.7, 0.55, 6.0, 0.35, 'SPECIAL B · 特别篇', 16, ACCENT2, True)
text(s, 0.55, 1.4, 5.2, 2.2, 'OOPS', 130, '16524F', True, font='Segoe UI')
text(s, 5.6, 3.15, 7.0, 0.9, '走过的弯路', 50, WHITE, True)
bar(s, 5.6, 4.15, 1.2, 0.10, ACCENT2)
text(s, 5.6, 4.5, 6.9, 0.8, '数据会骗人，坑会重复 —— 我们把它们都写下来了。', 24, 'A9D8CE')
for dd, col in ((5.8, '12494A'), (4.5, '15575A'), (3.2, '186466')):
    oval(s, 9.3, 1.0, dd, None, col, 2.0)

# ---- B1 数据泄漏
s = new_slide(PALE)
header(s, 28, 'SPECIAL B · 走过的弯路')
title(s, '最贵的一课：拿训练集当测试集', size=36)
leaks = [
    ('0.8451 → 0.3980', 'pilot15 → 56 张', '在 15 张里搜了 74,637 次参数；换到 56 张只剩 0.3980'),
    ('+4~7pp → +1.2pp', '「经验包」的增益', '59% 收益来自 3 张图；对照后只剩噪声 —— 撤回「受益」措辞'),
    ('.4674 → .3984', '旧 GT → GT v2', '尺子变了，分数不能比；旧尺退役，按新尺重算。'),
    ('6.45% → CI 20.7%', '「漏报达标」的错觉', 'n=31；Wilson 95% CI 上限 20.7% —— 点估计过线 ≠ 达标'),
]
for i, (num, tt, dd) in enumerate(leaks):
    x = 0.7 + (i % 2) * 6.0
    y = 1.96 + (i // 2) * 2.05
    rrect(s, x, y, 5.75, 1.88, WHITE, LINE)
    text(s, x + 0.28, y + 0.12, 5.2, 0.6, num, 32, ACCENT, True, font='Segoe UI')
    text(s, x + 0.28, y + 0.74, 5.2, 0.35, tt, 20, INK, True)
    text(s, x + 0.28, y + 1.14, 5.2, 0.7, dd, 17, GREY, space=1.18)
rrect(s, 0.7, 6.02, 11.93, 0.78, AMBERBG, None)
text(s, 1.0, 6.14, 11.5, 0.5,
     '现在的规矩：只报 in-sample 上界 + n + 置信区间；没有独立人工 gold，就不说「达标」。',
     19, AMBER, True)

# ---- B2 坑
s = new_slide(PALE)
header(s, 29, 'SPECIAL B · 走过的弯路')
title(s, '踩过的坑：每一条都很小，每一条都很要命', size=36)
pits = [
    ('「无明火」被判成有热源', '否定窗口 + 规则单测'),
    ('「无水硫酸铜」匹配成「硫酸」', '中文整名 + 限定词 + 负例'),
    ('VLM 自报「乙醇」就被确认', 'VLM 自报不算 OCR 标签'),
    ('高危默认不勾 → 静默豁免 PPE', '默认勾选 + 三处回显'),
    ('同一帧重复两次 = 连续两帧', '同帧 / 缓存 / 合并帧不涨 streak'),
    ('crop 复检把已确认 PPE 清空', '补证据是 merge，不是 rebuild'),
]
yy = 2.02
for a, b in pits:
    text(s, 0.7, yy, 5.45, 0.4, '✗ ' + a, 17, GREY)
    text(s, 6.28, yy - 0.02, 0.45, 0.4, '→', 20, ACCENT, True)
    text(s, 6.82, yy, 5.8, 0.4, '✓ ' + b, 17, INK, True)
    hline(s, 0.7, yy + 0.47, 12.63, yy + 0.47, LINE, 0.8)
    yy += 0.66
text(s, 0.7, 6.1, 12.0, 0.3,
     '这些坑，都写进了复盘；每一条都用测试钉住，修完再跑全量。', 15, TEAL, True)

# ---- B3 Swarm
s = new_slide(PALE)
header(s, 30, 'SPECIAL B · 走过的弯路')
title(s, 'Swarm / Teamwork：我们和一群 AI 一起刷 Bug', size=36)
sw = [('28 路', '并行审计 · 约 73,800 行'),
      ('430 条', 'P0 5 / P1 91 / P2 334'),
      ('91 / 91', 'P1 关闭 · UX P1 6/6')]
for i, (n, lab) in enumerate(sw):
    y = 1.96 + i * 1.17
    rrect(s, 0.7, y, 4.55, 1.02, WHITE, LINE)
    text(s, 0.92, y + 0.10, 2.0, 0.7, n, 34, ACCENT, True, font='Segoe UI')
    text(s, 2.72, y + 0.22, 2.5, 0.6, lab, 16, INK, True)
text(s, 5.55, 1.96, 7.1, 3.5,
     '· 灵感：用户一句「像 xQc 那样 swarm it！」\n'
     '· 群聊先 read → 自报「接活」→「完成」+ 可接活清单\n'
     '· 独占写范围：一个文件只许一个 agent 改\n'
     '· lead 复验 + 跑全量；子 agent 不 commit\n'
     '· 之后 R11→R18 又 8 轮：22 → 10 → 2 → 6 → 4 → 4 → 0 → 0', 19, INK, space=1.32)
rrect(s, 0.7, 5.62, 11.93, 0.82, MINT, None)
text(s, 1.0, 5.74, 11.5, 0.5,
     'Swarm 不是免费午餐：12 条缺完成 · 4 组重复 · 92% 广播噪音 → 都要人去重和验收。',
     18, INK, True)

# ============================================================== P22 divider 06
divider('06', '成果 · 局限 · 展望', '把能做的做到最好，也把还差什么讲清楚')

# ============================================================== P23 成果与局限
s = new_slide(PALE)
header(s, 23, '06 · 成果 · 局限 · 展望')
title(s, '我们做到了什么，还差什么')
text(s, 0.7, 1.95, 5.9, 0.4, '我们做到的', 24, TEAL, True)
text(s, 0.7, 2.45, 5.9, 3.4,
     '✓ 真机全流程：39/39 断言 · 12 张截图 · 0 报错\n'
     '✓ 多模型档案 · 预算护栏 · 复核纠错 · 模型评测\n'
     '✓ r906：三层账号权限 · 多端会话 · 操作审计 · 3 通道\n'
     '✓ 4,490 项测试通过（2 skipped；r906 定向 98 全过）\n'
     '✓ 18 轮复审（R17–R18 零新增）+ r906 安全复审闭环', 18, INK, space=1.28)
bar(s, 6.9, 1.95, 0.05, 4.2, LINE)
text(s, 7.25, 1.95, 5.4, 0.4, '还差的（我们照实说）', 24, AMBER, True)
text(s, 7.25, 2.45, 5.35, 3.4,
     '· 独立、干净的人工 gold 测试集尚未建立\n'
     '· bbox AP50 0.3984（in-sample），\n   离 90% 的目标还有差距\n'
     '· 监控流长测 / 真实 RTSP 尚未展开\n'
     '· 更多真实场景的验证，要做', 20, INK, space=1.35)
rrect(s, 0.7, 5.6, 11.93, 0.85, MINT, None)
text(s, 1.05, 5.76, 11.3, 0.5,
     '我们不说它「完美」——但它真的能跑、能查、能改。', 24, INK, True)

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


# ============================================================== APPENDIX C · r906 最新增补（P35）
s = new_slide(PALE)
header(s, 35, 'APPENDIX C · r906 最新增补')
title(s, '最新上线：从单机分析到多人共用', size=36)
text(s, 0.7, 1.78, 12.0, 0.3,
     '2026-12-24 · r906：账号密码 + 三层权限 + 全链路操作审计 + 公网接入加固', 16, TEAL, True)

r906_cards = [
    ('01 · 账号', '不再共用一把密钥',
     '普通启动默认账号门禁；空库时登录页给出「创建首个 OP（群主）」向导，并自动登录。\n密码 PBKDF2 600k；CSRF / cookie / 密码不进日志。'),
    ('02 · 三层权限', 'OP ＞ 管理员 ＞ 成员',
     'OP 管全局配置与管理员；管理员只管普通成员；成员业务可用。\n全局配置写仅 OP（10 类路径后端强制 403）。'),
    ('03 · 多端会话', '谁做，谁负责',
     '同账号可多端；改密撤销其他端；当前端续期。\nOP/管理员可强制下线；每笔写操作记真实登录人，日志 5 秒刷新。'),
    ('04 · 公网通道', '远程访问只在本机开关',
     '默认 Tunnelmole；另选 localhost.run / Cloudflare。仅本机 OP 可开关。\n隧道子进程不注册管理 API；转发 IP 头按通道设信。'),
]
for i, (tag, tt, dd) in enumerate(r906_cards):
    x = 0.7 + (i % 2) * 5.95
    y = 2.12 + (i // 2) * 2.05
    rrect(s, x, y, 5.72, 1.86, WHITE, LINE)
    text(s, x + 0.25, y + 0.12, 5.2, 0.3, tag, 13, ACCENT, True)
    text(s, x + 0.25, y + 0.45, 5.2, 0.42, tt, 23, INK, True)
    text(s, x + 0.25, y + 0.95, 5.2, 0.8, dd, 14, INK, space=1.28)
text(s, 0.7, 6.55, 12.0, 0.3,
     'r906 定向 98 项测试 passed　｜　全新下载状态 53 项检查 passed　｜　docs/AI_HANDOFF_r906.md', 14, GREY)

# ============================================================== APPENDIX C · r906 最新增补（P36）
s = new_slide(PALE)
header(s, 36, 'APPENDIX C · r906 最新增补')
title(s, '上线前把 P1 抓出来：先当攻击者，再当开发者', size=36)
text(s, 0.7, 1.78, 12.0, 0.3,
     'Kimi 多轮复核 + 独立只读安全复审：问题 → 修复 → 真实环境复验 → 才能上线', 16, TEAL, True)

r906_p1 = [
    ('P1 · 代理 IP 可伪造',
     '旧 _client_ip 信客户端可透传的头：换 X-Real-IP / XFF 就能绕限流、造审计 IP。'),
    ('P1 · 匿名请求能灌审计',
     '匿名 POST 被 401 拒后仍写审计行：不登录也能无限涨库、冲掉真实记录。'),
    ('P1 · 新通道沿用旧信任',
     'Cloudflare / localhost.run 的行为不同，不能套用 Tunnelmole 的信任规则；否则换条隧道又被伪造。'),
]
yy = 2.15
for i, (head, body) in enumerate(r906_p1):
    rrect(s, 0.7, yy, 7.1, 1.18, MINT if i == 0 else WHITE, LINE)
    text(s, 0.98, yy + 0.12, 6.6, 0.32, head, 18, RED if i < 2 else TEAL, True)
    text(s, 0.98, yy + 0.45, 6.6, 0.6, body, 14, INK, space=1.2)
    yy += 1.28

rrect(s, 8.03, 2.15, 4.6, 3.74, WHITE, LINE)
text(s, 8.3, 2.28, 4.0, 0.35, '修复后（已真机 / 测试复验）', 17, TEAL, True)
text(s, 8.3, 2.72, 4.0, 3.0,
     '• _client_ip 按通道设信：\n'
     '  tunnelmole → X-Real-IP / 末位 XFF\n'
     '  cloudflare → CF-Connecting-IP\n'
     '  localhost.run / 未知 → 全不信\n'
     '• 自动审计只记 g.user 已登录的写\n'
     '  匿名 401：行数不变\n'
     '• 子进程带隧道标记，不注册管理 API', 14, INK, space=1.28)
rrect(s, 0.7, 6.05, 11.93, 0.62, MINT, None)
text(s, 1.0, 6.16, 11.3, 0.4,
     'Kimi 最终：可上线（P0/P1 已清）｜余 P2 已记录：改密续期非原子、display_name 可重名', 15, INK, True)

# ============================================================== speaker notes
NOTES = [
    '各位老师、同学，大家好。我们组今天汇报的工科导论结题项目叫 LabScope —— 实验室安全智能识别系统。我是 ______，和我一起完成汇报的还有 ______ 和 ______。我们的指导老师是祝澜耘老师。这个项目我们前后做了两个月 —— 从十月底的第一条指令，一直到昨天深夜。',
    '今天的汇报一共六个部分：项目全貌、功能全景、真机演示、架构与关键设计、我们付出的努力，以及成果、局限和下一步。时间大约二十分钟。中间有不清楚的地方，欢迎随时举手打断。',
    '先看第一部分：我们想解决什么问题，又做出了一个什么东西。这部分会讲清楚：我们为什么做、做成了什么样子，以及它和一般的「AI 识别」有什么不一样。',
    '实验室安全检查现在怎么做？通常是安全员一间一间巡，看一圈，记一下。这件事有三个痛点。第一，看不过来：一间实验室几十个工位、上百件试剂，人眼总有盲区。第二，说不清楚：只报一句「有问题」不够，还要说清是什么问题、在哪里、凭什么。第三，留不下痕：巡查记录散落各处，想复核、想复盘都很难。我们想问的是：能不能拍一张照片，然后问一句 —— 这里安全吗？这个问题，就是我们整个项目的起点。我们不是为了做一个「看起来很酷」的 demo，而是想给安全检查这件小事，找一个省力、又靠得住的办法。',
    '这就是 LabScope。上传一张实验室照片，半分钟左右，就能拿到一份看得懂的风险报告。每条发现都带着位置、证据、建议和不确定性。没有把握的判断它不会硬说，而是交给你复核。它支持三种输入：图片、视频和监控流。它不是一个只会说「有风险」的黑盒 —— 每一条结论，你都能往下点到它的证据。',
    '用起来只有三步。第一步接模型：进模型设置，选服务商，填上自己的 Key，点测试连接，保存。第二步选素材：拖入图片或视频，或者接一路监控流。第三步开始分析：点「运行分析」，看结果，做人工复核。不用懂模型，也不用写代码。等一会儿演示环节，我们会真的从空白客户端走一遍这三步。',
    '第二部分，看看它具体能做什么。这一部分我们不讲参数，只讲：一个用户打开它，能做什么。',
    '一个入口，三种输入。传图片，它逐条给出风险类型、等级、位置、证据、建议和不确定性。传视频，它自动抽帧、逐帧分析 —— 我们实测 8 并发、24 帧是 1.042 FPS。接监控流，它实时预警 —— 24 并发、90 帧 in-stream 跑到 1.000 FPS。还有一条底线：证据不足、规则冲突、分析失败，一律转人工复核，绝不硬判。比如「不确定」不是失败，它是在告诉你：这一条，需要你自己看一眼。',
    '模型这块我们做得很细。用户可以自己添加多个模型档案，分别勾选「识别」「风险」「统筹」的用途，系统按用途路由。选一个预设，CommandCode、DeepSeek V4.1 Flash 的地址和模型名就自动填好。点「保存并测试」，1.9 秒就告诉你连接成不成功。Key 加密存在本机，界面上只显示三个星号，也不会进日志。除了 CommandCode，常见的 OpenAI、Anthropic、本机 Ollama 接口都支持。',
    '光会分析还不够，我们希望它越用越准。这里是一条闭环：事件复核、框选纠错、纠错反馈、策略版本 —— 每一次人工复核都留痕，原报告保留；纠错会沉淀成一份经验数据集，换模型也能读；策略版本可以回滚，哪一版出的结论都查得到。另外还有模型评测：56 张基准图，张数、并发用户自己选，测前先声明费用，跑完给准确率、延迟、建议并发和预警滞后。说白了，我们不是让人去适应系统，而是让系统跟着人，越来越懂这间实验室。',
    '下面进入最直观的部分 —— 真机演示。接下来这三页，都是刚才真实跑出来的截图，没有 PS，也没有替换文字。',
    '这段演示不是摆拍。我们用了一个全新的、空白的浏览器配置：cookies 是 0，localStorage 是空的。然后用真实的鼠标和键盘，一步一步从头来：先选预设、填 Key，再点「保存并测试」—— 页面返回连接成功，耗时 1937 毫秒。整条链路 39 个断言全部通过，页面和控制台 0 报错。我们特意强调：没有预置密钥、没有 mock，也没有用脚本替我们点按钮 —— 每一步都是真的鼠标和键盘。',
    '接着上传一张真实的实验室照片，点运行。3 次模型调用、23,314 个 token、101 秒之后，屏幕上出现 11 条发现，其中 2 条是高风险。比如图里能看出：有人没戴手套，个人防护没穿齐 —— 这些不是写死的答案，是模型看着图说出来的。',
    '我们不只是给答案，也告诉你过程：用了哪个模型、花了多少 token、花了多少钱、用了多久。模型用的是 deepseek/deepseek-v4.1-flash，三条用量记录和三条计费记录都指向它。这里的 est. 是估算，真正的账单以服务商为准；但怎么估的、用了多少，系统都摊开给你看。',
    '第四部分，讲它为什么能跑起来，以及我们在设计上留了哪些「护栏」。如果只能记住一句话，那就是：我们把不确定的模型输出，关进了确定性的安全边界。',
    '从上到下：最上面是浏览器界面，场景分析、模型设置、复核、评测、记录都在这里。下面是 Flask 的接口层。再下面是分析主链：感知 —— VLM、YOLO、OCR，接着规则判定、证据，最后给出三态结论。这些不是拍脑袋的：规则、证据、置信度，都是可配置、可查看的。再下面负责多模型调度：候选排序、重试、预算护栏、用量记账。最后落地成报告、事件库、策略版本和纠错经验。中间任何一层出问题，都有对应的降级和人工接手 —— 这是它能稳的原因。顺便说一句，本地权重现在都跟着仓库走：lab_items_yolo、heinsight_chemical，加上这次补进来的 COCO yolo26m。',
    '调度不是「随便叫个模型」。候选有顺序：当前模型设置、风险档案、注册表，同一个地址加模型只留一个。这一路失败，就按顺序试下一路。预算也有闸门：每次调用先占额度，成功还是失败都有精确回执，不会重复扣。预估超过上限就直接拒跑，先用 pilot 小测一步，再向用户确认要不要跑全量。用量口径也统一了，prompt、completion、total-only 都算得清。说花多少，就是多少。如果所有候选都失败，系统会明说「分析失败」，不会偷偷塞给你一个 mock 结果。',
    '我们有一条原则：结论可以错，证据不能编。每条发现都带五件套：位置、时间、证据、建议、不确定性。证据不足、互相打架，就标成不确定，转人工复核；人工可以覆盖，改判留痕，原始报告保留。安全上，Key 加密保存、界面脱敏、不进日志；接口只允许 https 或者本机回环；图片发到哪里，界面写得很清楚。我们希望在「能识别」和「敢用」之间，至少把该说的都说清楚。这是我们对「可信 AI」的理解：不是嘴上说可信，而是每一步都留得下来、查得回去。',
    '第五部分，讲讲我们到底花了多少功夫。这部分可能有点「枯燥」，但它是我们最花时间的地方。',
    '这些数字：4,490 项测试通过；18 轮独立复审；19.89B 的 token 总消耗；995 个子智能体会话（新增 13）；28 路并行审计，一口气扫了约 7.38 万行；最后两轮复审，新编号发现是 0。这背后有近二十轮的返工和无数次全量回归。这不是一天写完的作业，是两个月、一轮又一轮改出来的。最忙的时候，我们一天之内复跑了好几次全量测试，就为了确认一次修改没有碰坏别的东西。',
    '质量是怎么来的？每一轮都是同一套流程：独立复审 → 每条都要可复现 → 修 → 全量回归 → 再复审。这是每轮的新发现条数：R11 是 22 条，R12 是 10 条，随后 2 条、6 条、4 条、4 条，到 R17、R18 连续两轮是 0。全量测试 4,490 项通过、2 项跳过；另有 6 个旧基线失败和 1 个负载偶发（单独重跑通过），我们没有把它说成全绿。修完一定跑全量 —— 这个环节一次都没跳过。表里的每个数字，都能在报告里找到对应的测试和探针。',
    '最后一部分：成果、局限和下一步。我们做成了什么、还差什么、接下来往哪里走。',
    '我们做成了这些：真机全流程 39/39 通过；多模型档案、用途路由、预算护栏；人工复核、纠错反馈、策略版本和模型评测；最新的 r906 又补上了三层账号权限、多端会话和实时操作审计；全量 4,490 项测试通过、2 项跳过。也说实话，还差什么：还没有一份独立、干净的人工 gold 测试集；bbox 的 AP50 是 0.3984（in-sample），离 90% 的目标还有差距；监控流的长测和真实 RTSP 还没展开。我们不说它完美，但它真的能跑、能查、能改。如果还有时间，我们最想做的，是把它带进真实的实验室，让老师和同学真正用起来。',
    '最后用一句话收尾：我们希望，让每一间实验室，都有一双不眨眼的眼睛。我们是 ______ 组，指导老师祝澜耘老师。谢谢大家，欢迎提问。',
]


_NOTE_SA = [
    '讲完功能，接下来是一段特别篇 —— 人性化设计。前面讲的是它能做什么；这一篇，讲的是我们为了让它「好用人」，多做的那些小事。',
    '先说「告警和通知」。我们不希望它变成一个吵人的报警器：同一个现象要连续 2 帧确认才算数，同帧、缓存帧、合并帧都不算「连续」—— 这叫去抖，阈值还可以自己调。通知默认是关的，只有用户自己打开开关、真的触发了告警，才发一条；发出去的只有必要的摘要，不带图片、证据和任何凭据。通知失败也不影响分析结果：3 秒超时、不跟随跳转，结果照样给你，通知结果还会写回 alerts 里，随时能查。',
    '还有很多小地方：选到了不支持的文件，先清掉旧的选择，不会拿上一张图偷偷跑；高危默认勾选，想豁免必须自己取消，而且摘要、报告、明细三处都写着「你豁免了什么」；打开历史记录会直接滚到结果，不会点了没反应；没有 Key 的时候，页面会明说这是模拟结果；「保留多久」这种做不到的事，我们写清楚了它只是个要手动跑的脚本参数。我们拿 61 张截图逐条查出 14 个「反人性」的地方，6 个 P1 全修了。',
    '我们还特意多做了这四件事。第一，本地也能跑：接上本机 Ollama，图片根本不出这台电脑；没 Key 也能先用 mock 走一遍流程。第二，全过程透明：模型、耗时、token、花费全摊开，测前先给费用预估，pilot 小测后再确认全量。第三，证据五件套，加改判留痕、策略版本可回滚。第五，几十份设计、审计报告和 4,490 项测试都留在仓库里 —— 不是做完就交差。',
]
_NOTE_DATA = [
    '刚才那些数字，是 12 月 24 日 04:15 的最新快照。先看开发里用过哪些模型：这是按 token 用量排的 22 组 provider × model。最多的是 CommandCode 的 deepseek-v4.1-flash —— 78.3 亿 token；第二是 stepfun 的 step-5，50.6 亿；第三是 deepseek-account 的 deepseek-flash，41.8 亿。这一轮新增主要来自 CommandCode 的 deepseek-v4.1-flash-fast，8.1 亿，排到第五；后面还有通义、Kimi、GLM、MiniMax，一共 8 家 provider、22 组。',
    '这张图是 token 的分布：最新快照里，前三名加起来占 85.8%，前五名占 96.5%。总共 198.89 亿 token 里，cacheRead 占 97.57% —— 绝大部分是缓存命中，真正新读的输入和输出都很小。按来源分，主会话 95.64 亿，子智能体 103.25 亿，差不多一半一半。',
]
_NOTE_SB = [
    '再说说我们踩过的坑。这一段，可能比成绩更值钱。',
    '最大的一个坑，是数据泄漏。我们曾经在 15 张图上挑权重、挑阈值，把 AP50 做到 0.845；同样的方法搬到 56 张图上，只剩 0.398 —— 因为那 15 张，就是「训练集」。还有一次，所谓「经验包涨了 4 到 7 个点」，其实是 59% 的收益来自 3 张图，换一组对照就没了。更狠的是：GT 一换，旧的 0.467 变成 0.398 —— 尺子变了，分就不能比。所以我们后来只敢报 in-sample 上界，带 n、带置信区间；没有独立、干净的人工 gold，就绝不说「达标」。',
    '还有一堆听起来很小、实际很要命的坑。比如「无水硫酸铜」被规则匹配成了「硫酸」，「无明火」被当成了「有热源」—— 中文子串和否定的坑；比如视觉模型自己说「这是乙醇」，就被当成确认结果 —— 后来规定 VLM 自报不算 OCR 标签；再比如高危被静默豁免、PPE 缺失被悄悄删掉 —— 后来改成默认勾选、豁免要在三处回显。还有一个很好笑的：同一帧重复两次，就被当成「连续两帧」触发了告警。这些坑我们一条条写进报告，又一条条用测试钉住。',
    '最后讲一个我觉得最特别的：这个项目是我们和一群 AI 一起「刷」出来的。一开始只有一两个助手，后来我们像 xQc 那样 swarm：一晚上 28 个子智能体并行，把 7 万多行代码逐行看了一遍，报出 430 个问题 —— 5 个 P0、91 个 P1。我们还摸索出一套自己的规矩：先在群聊里接活，谁改哪个文件说清楚，不许两个人同时写同一个文件；做完了要交报告、交测试、交「还能接什么活」的清单，最后 lead 来复验、跑全量。当然也翻过车：12 个没交清单、4 组重复发现、群聊里 92% 都是播报噪音。所以这不只是「叫一堆 AI 来干活」，更是一套被我们跑通、也被我们踩过的协作制度。',
]
NOTES = (NOTES[:10] + _NOTE_SA + NOTES[10:20] + _NOTE_DATA + NOTES[20:21]
         + _NOTE_SB + NOTES[21:])
_NOTE_R906 = [
    '最后补两页昨天刚上线的 r906 最新进展。它让这个课程原型真正具备多人共用的基础：普通启动默认有账号门禁，空账号库时登录页会显示创建第一个 OP 群主的向导，建立后自动登录；OP 在账号管理里创建管理员和普通成员，管理员只能管普通成员。同一账号可以多端在线，改密码会把其他端下线，当前端自动续期，不放心还能强制下线。所有写操作绑定真实登录人，侧栏的操作日志每五秒刷新，谁在什么时候改了什么都能查。全局配置只有 OP 能写，远程访问只能在本机开关，公网通道有三种预设，默认 Tunnelmole。',
    '这些能力上线前，我们又请 Kimi 和一个只读的安全审查助手做了复核。结果抓出了 P1：伪造代理 IP 头能绕限流、造审计 IP；匿名 POST 哪怕被 401 拒绝，也仍然往审计表里写，可以被灌满；新增的隧道通道还不能简单沿用旧的 IP 头信任规则。现在已按通道分别设信，只对已登录用户的写操作记自动审计，修完还用真实隧道复验伪造无效。Kimi 最终结论是可以上线，剩余的是 P2 边界。测试上，r906 定向 98 项全过，全新下载状态从创建 OP 到权限、改密、强制下线 53 项检查全过；全量 4,490 passed、2 skipped，留着 6 个旧基线失败和 1 个负载偶发，单独重跑通过，我们没有说全绿。',
]
NOTES = NOTES + _NOTE_R906

assert len(NOTES) == len(prs.slides), (len(NOTES), len(prs.slides))

for i, sl in enumerate(prs.slides):
    sl.notes_slide.notes_text_frame.text = NOTES[i]

# 致谢页固定放最后：把原第 34 页（结语/致谢）移到末尾，随后统一重编号页脚。
import re
_sld_ids = list(prs.slides._sldIdLst)
assert len(_sld_ids) == TOTAL_SLIDES
_thanks_id = _sld_ids[33]  # 原本的第 34 页「谢谢！欢迎老师和同学们提问」
prs.slides._sldIdLst.remove(_thanks_id)
prs.slides._sldIdLst.append(_thanks_id)
for _page_no, _slide in enumerate(prs.slides, 1):
    for _shape in _slide.shapes:
        if not getattr(_shape, 'has_text_frame', False):
            continue
        _txt = _shape.text_frame.text.strip()
        if re.fullmatch(r'\d{2} / 36', _txt):
            _run = _shape.text_frame.paragraphs[0].runs[0]
            _run.text = '%02d / 36' % _page_no

prs.save(OUT)
print('saved', OUT, 'slides', len(prs.slides))
print('notes chars', sum(len(n) for n in NOTES))

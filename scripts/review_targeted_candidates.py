# -*- coding: utf-8 -*-
"""Human-in-the-loop review of data/targeted_candidates (191 images).

Produces review CSVs under reports/targeted_data/review/:
  - all_decisions.csv   (every candidate, one row)
  - approved.csv        (ready to annotate, with YOLO box-style / difficulty advice)
  - rejected.csv        (with reason)
  - needs_review.csv    (requires a human call)
  - summary.json / summary.md (counts, per-class gaps, session-split warnings)

The decision table below was filled by visual review of all 16 contact sheets
plus full-resolution checks of ambiguous candidates (2026-12-14).
It does NOT write to the training set; the training copy step is still manual.

Usage:
    python scripts/review_targeted_candidates.py [--root PATH]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

# decision: approved | rejected | needs_review
# style:    full_box | occluded_box | "" (non-approved)
# diff:     easy | medium | hard | "" (non-approved)
# (decision, reason, style, diff, notes)
D = {
    # ---------------- centrifuge_tube (20) ----------------
    "cand_0001": ("approved", "单支50ml锥形离心管，主体清晰", "full_box", "easy", ""),
    "cand_0002": ("approved", "单支带盖离心管，清晰", "full_box", "easy", ""),
    "cand_0003": ("approved", "单支15ml管，清晰", "full_box", "easy", ""),
    "cand_0004": ("rejected", "画面为离心机整机，无可见离心管", "", "", ""),
    "cand_0005": ("needs_review", "红色创意打光，管仅见管盖俯视，可辨识度低", "", "", "是否保留由人工判定；若保留按可见盖/管画框"),
    "cand_0006": ("approved", "手套持ep管甩混，管体被部分遮挡", "occluded_box", "hard", "按可见管体部分画框"),
    "cand_0007": ("rejected", "废液桶/试剂罐特写，离心管不清晰", "", "", ""),
    "cand_0008": ("rejected", "古董手摇离心机，无可见管", "", "", ""),
    "cand_0009": ("rejected", "微离心机整机，无可见管", "", "", ""),
    "cand_0010": ("rejected", "台式离心机整机，无可见管", "", "", ""),
    "cand_0011": ("approved", "粉色管架上的ep管仅见顶部，多被遮挡", "occluded_box", "hard", "逐支可见管画小框；遮挡超过一半的按可见部分"),
    "cand_0012": ("rejected", "离心机开盖转子，无可见管", "", "", ""),
    "cand_0013": ("approved", "管架上约20支小管+枪头盒，多实例", "full_box", "hard", "逐管标注；与0014同场次，train/val必须同split"),
    "cand_0014": ("approved", "同0013系列另一角度，多实例", "full_box", "hard", "与0013同场次：建议二选一或同split"),
    "cand_0015": ("approved", "手套持开盖ep管，背景虚化", "occluded_box", "medium", "按可见管体画框"),
    "cand_0016": ("rejected", "迷你离心机整机", "", "", ""),
    "cand_0017": ("rejected", "迷你离心机整机", "", "", ""),
    "cand_0018": ("rejected", "人物操作离心机，管不可见", "", "", ""),
    "cand_0019": ("approved", "黑色背景单管(RNase A)，标注干净", "full_box", "easy", ""),
    "cand_0020": ("approved", "黄底多规格ep管系列，管较小", "full_box", "medium", "逐管标注；管体小"),
    # ---------------- culture_dish (20) ----------------
    "cand_0021": ("approved", "3只空培养皿", "full_box", "easy", ""),
    "cand_0022": ("approved", "戴手套手持菌落平板，皿体完整", "full_box", "easy", ""),
    "cand_0023": ("approved", "红色培养基+接种环", "full_box", "easy", ""),
    "cand_0024": ("approved", "深色背景霉菌平板", "full_box", "easy", ""),
    "cand_0025": ("approved", "叠放培养皿，相互遮挡", "occluded_box", "medium", "按可见轮廓画框"),
    "cand_0026": ("approved", "木桌平板划线培养", "full_box", "easy", ""),
    "cand_0027": ("needs_review", "偏振光双折射彩色皿，外观极不典型", "", "", "易引入噪声；作困难样本或负样本由人工定"),
    "cand_0028": ("approved", "钢面平板划线", "full_box", "easy", ""),
    "cand_0029": ("needs_review", "户外土壤取样，皿小且场景离域", "", "", "皿可见但极小；保留与否人工定"),
    "cand_0030": ("rejected", "卡通示意图，非照片", "", "", ""),
    "cand_0031": ("rejected", "卡通示意图，非照片", "", "", ""),
    "cand_0032": ("approved", "血平板，字迹清晰", "full_box", "easy", ""),
    "cand_0033": ("approved", "深色皿被手套遮挡，仅部分可见", "occluded_box", "hard", ""),
    "cand_0034": ("approved", "低光照脏皿", "full_box", "hard", ""),
    "cand_0035": ("approved", "培养箱内叠皿", "full_box", "medium", ""),
    "cand_0036": ("approved", "玻璃皿嵌套", "full_box", "easy", ""),
    "cand_0037": ("approved", "空透明皿", "full_box", "easy", ""),
    "cand_0038": ("approved", "Dienes反应图案平板", "full_box", "easy", ""),
    "cand_0039": ("rejected", "户外砾石装置，无培养皿", "", "", ""),
    "cand_0040": ("approved", "大量YPD平板+酒精灯，多实例", "full_box", "medium", "逐皿标注"),
    # ---------------- flame (19) ----------------
    "cand_0041": ("approved", "本生灯火焰被气凝胶/花部分遮挡", "occluded_box", "hard", "按可见火焰画框"),
    "cand_0042": ("rejected", "与0041近重复(dHash hamming=0，collector已标)", "", "", ""),
    "cand_0043": ("approved", "暗背景绿色乙硼烷火焰，低光", "full_box", "hard", ""),
    "cand_0044": ("rejected", "加热设备，无可见火焰", "", "", ""),
    "cand_0045": ("rejected", "未点燃的本生灯产品照", "", "", ""),
    "cand_0046": ("rejected", "未点燃的古董灯", "", "", ""),
    "cand_0047": ("approved", "蓝色火焰特写(Meker/Humboldt)", "full_box", "medium", ""),
    "cand_0048": ("approved", "一图4种火焰，多实例", "full_box", "medium", "逐火焰标注"),
    "cand_0049": ("approved", "台面小蓝色火焰", "full_box", "medium", "与0050/0051同场次，需同split"),
    "cand_0050": ("approved", "台面小蓝色火焰", "full_box", "medium", "同场次(0049-0051)"),
    "cand_0051": ("approved", "燃烧匙+小蓝色火焰(全分辨率复核确认)", "full_box", "medium", "同场次"),
    "cand_0052": ("approved", "暗背景蓝色锥形火焰", "full_box", "hard", ""),
    "cand_0053": ("approved", "火焰+飞溅火花，形态特殊", "full_box", "hard", "只标火焰，不标火花"),
    "cand_0054": ("approved", "燃烧塑料橙色火焰", "full_box", "medium", ""),
    "cand_0055": ("approved", "两簇蓝色Meker火焰，多实例", "full_box", "medium", ""),
    "cand_0056": ("rejected", "未点燃产品照", "", "", ""),
    "cand_0057": ("rejected", "未点燃", "", "", ""),
    "cand_0058": ("approved", "大橙色火焰(糖燃烧试验)", "full_box", "medium", ""),
    "cand_0059": ("rejected", "19世纪版画插图", "", "", ""),
    # ---------------- gloves (20) ----------------
    "cand_0060": ("needs_review", "大远景，手套实例仅约20px，分辨率不足", "", "", "分辨率不足；若保留按可见手套画小框并标hard"),
    "cand_0061": ("approved", "紫色丁腈手套清晰", "full_box", "medium", "含可识别人脸(非person类场景，记录在案)"),
    "cand_0062": ("approved", "手套持药匙清晰", "full_box", "medium", "与0061同场次"),
    "cand_0063": ("approved", "舱内EMU手套，航天离域场景", "full_box", "medium", "作困难样本"),
    "cand_0064": ("approved", "蓝色低温手套产品照", "full_box", "easy", ""),
    "cand_0065": ("approved", "蓝色手套持地球仪", "full_box", "easy", ""),
    "cand_0066": ("rejected", "机舱内工程师，双手裸露无手套(全分辨率复核)", "", "", ""),
    "cand_0067": ("approved", "仅一只蓝色手套可见", "occluded_box", "hard", ""),
    "cand_0068": ("approved", "戴丁腈手套动作", "full_box", "easy", ""),
    "cand_0069": ("approved", "手套持试管", "full_box", "easy", ""),
    "cand_0070": ("needs_review", "为手套包装盒，仅一只散放手套", "", "", "按'佩戴/可见手套'口径人工判定"),
    "cand_0071": ("rejected", "飞机起飞照，无手套", "", "", ""),
    "cand_0072": ("rejected", "飞机照，无手套", "", "", ""),
    "cand_0073": ("approved", "手套操作平板/显微镜", "full_box", "easy", ""),
    "cand_0074": ("approved", "手套操作枪头盒", "full_box", "easy", ""),
    "cand_0075": ("approved", "硫酸腐蚀损伤的丁腈手套，形态特殊", "full_box", "medium", "单只受损手套"),
    "cand_0076": ("approved", "FDA手套完整性测试", "full_box", "easy", ""),
    "cand_0077": ("approved", "手套持注射器", "full_box", "easy", ""),
    "cand_0078": ("rejected", "只有手套包装盒", "", "", ""),
    "cand_0079": ("approved", "生物安全柜内手套部分可见", "occluded_box", "hard", ""),
    # ---------------- goggles (20) ----------------
    "cand_0080": ("rejected", "NARA宣传海报，插画", "", "", ""),
    "cand_0081": ("needs_review", "1930年摩托车风镜，非实验室域", "", "", "实物清晰；可作困难负样本或拒收，人工定"),
    "cand_0082": ("rejected", "石版画海报", "", "", ""),
    "cand_0083": ("approved", "两人均佩戴透明护目镜(全分辨率复核)", "full_box", "medium", "含可识别人脸(记录)；逐人画框"),
    "cand_0084": ("approved", "透明护目镜产品照", "full_box", "easy", ""),
    "cand_0085": ("rejected", "海报插画", "", "", ""),
    "cand_0086": ("rejected", "海报插画", "", "", ""),
    "cand_0087": ("approved", "蓝框护目镜(眼镜式，无头带)", "full_box", "medium", "goggles与safety glasses口径由人工统一"),
    "cand_0088": ("approved", "橙色激光护目镜", "full_box", "easy", ""),
    "cand_0089": ("approved", "佩戴深色激光护目镜，侧面暗光", "occluded_box", "hard", ""),
    "cand_0090": ("approved", "激光实验室，佩戴护目镜小且暗(全分辨率复核)", "occluded_box", "hard", ""),
    "cand_0091": ("rejected", "海报插画", "", "", ""),
    "cand_0092": ("rejected", "海报插画", "", "", ""),
    "cand_0093": ("rejected", "海报插画", "", "", ""),
    "cand_0094": ("approved", "一人在远端佩戴护目镜，实例较小", "occluded_box", "medium", ""),
    "cand_0095": ("approved", "两只黄色护目镜", "full_box", "easy", "两只都标"),
    "cand_0096": ("approved", "台面透明护目镜", "full_box", "easy", ""),
    "cand_0097": ("rejected", "安全标识牌，非实物", "", "", ""),
    "cand_0098": ("approved", "佩戴透明护目镜", "occluded_box", "medium", "含可识别人脸(记录)"),
    "cand_0099": ("needs_review", "多人远距离，佩戴与否难判", "", "", "人工放大确认后定"),
    # ---------------- lab_coat (20) ----------------
    "cand_0100": ("approved", "制药工人穿大褂操作胶囊", "full_box", "easy", ""),
    "cand_0101": ("approved", "黑白历史照，多人穿白大褂", "full_box", "medium", "逐人画框"),
    "cand_0102": ("approved", "挂墙白大褂3件", "full_box", "easy", "逐件画框"),
    "cand_0103": ("approved", "白大褂+刷手服悬挂", "full_box", "easy", "只标lab_coat"),
    "cand_0104": ("approved", "污染白大褂", "full_box", "easy", ""),
    "cand_0105": ("approved", "4件大褂展示架", "full_box", "easy", "逐件画框"),
    "cand_0106": ("approved", "折叠白大褂", "full_box", "easy", ""),
    "cand_0107": ("needs_review", "1916年护士服，与实验室白大褂边界模糊", "", "", "人工定口径"),
    "cand_0108": ("approved", "PPE白大褂挂架", "full_box", "easy", ""),
    "cand_0109": ("rejected", "穿着规范信息图线稿", "", "", ""),
    "cand_0110": ("approved", "白大褂局部特写(胸口徽章)", "occluded_box", "medium", "按画面内可见部分画框"),
    "cand_0111": ("approved", "扎染彩色大褂，颜色离域", "full_box", "medium", "作困难样本"),
    "cand_0112": ("approved", "黑白历史照，穿白大褂", "full_box", "medium", ""),
    "cand_0113": ("rejected", "典礼场景，无可见白大褂(全分辨率复核)", "", "", ""),
    "cand_0114": ("approved", "手持白大褂，未穿着", "occluded_box", "medium", "按可见大褂画框"),
    "cand_0115": ("rejected", "典礼合影，无白大褂", "", "", ""),
    "cand_0116": ("rejected", "典礼合影，无白大褂", "", "", ""),
    "cand_0117": ("rejected", "讲台场景，无白大褂", "", "", ""),
    "cand_0118": ("rejected", "讲台场景，无白大褂", "", "", ""),
    "cand_0119": ("rejected", "桌前场景，无白大褂(全分辨率复核)", "", "", ""),
    # ---------------- narrow_mouth_bottle (13) ----------------
    "cand_0120": ("rejected", "宋代黑釉瓷瓶，非实验室试剂瓶", "", "", ""),
    "cand_0121": ("approved", "DURAN 250ml试剂瓶", "full_box", "easy", ""),
    "cand_0122": ("approved", "深色液体窄口瓶", "full_box", "easy", ""),
    "cand_0123": ("approved", "DURAN 500ml红盖", "full_box", "easy", ""),
    "cand_0124": ("approved", "DURAN 500ml同系列", "full_box", "easy", "与0123同场次系列照，train/val需同split"),
    "cand_0125": ("approved", "DURAN 500ml深色背景(collector近重保留张)", "full_box", "easy", ""),
    "cand_0126": ("approved", "棕色窄口瓶", "full_box", "easy", ""),
    "cand_0127": ("approved", "试剂柜远景，多瓶小实例", "full_box", "hard", "逐瓶标注或按人工约定只标清晰瓶"),
    "cand_0128": ("approved", "蓝盖CaCl2试剂瓶+烧杯", "full_box", "medium", "只标窄口瓶，不标烧杯"),
    "cand_0129": ("approved", "ПЭГ-400标签瓶特写", "full_box", "easy", ""),
    "cand_0130": ("approved", "通用试剂瓶", "full_box", "easy", ""),
    "cand_0131": ("approved", "Rhodamine B老标签瓶", "full_box", "easy", ""),
    "cand_0132": ("approved", "氯化亚铊棕瓶红盖", "full_box", "easy", "manifest该行author字段编码异常，不影响图片使用"),
    # ---------------- pear_shaped_separatory_funnel (20) ----------------
    "cand_0133": ("approved", "带活塞分液漏斗，放液状态", "full_box", "easy", ""),
    "cand_0134": ("approved", "铁架台上的分液漏斗", "full_box", "easy", ""),
    "cand_0135": ("approved", "暗色两相分液漏斗", "full_box", "medium", ""),
    "cand_0136": ("approved", "分液漏斗+过滤支座", "full_box", "easy", "只标漏斗"),
    "cand_0137": ("rejected", "萃取原理示意图", "", "", ""),
    "cand_0138": ("approved", "近距特写，局部出画", "occluded_box", "medium", "按画面内可见部分画框"),
    "cand_0139": ("rejected", "示意图", "", "", ""),
    "cand_0140": ("approved", "分液漏斗+容量瓶同框", "full_box", "medium", "只标分液漏斗；容量瓶勿标"),
    "cand_0141": ("rejected", "希伯来语示意图", "", "", ""),
    "cand_0142": ("approved", "522x640低分辨率产品图", "full_box", "hard", ""),
    "cand_0143": ("approved", "棕色背景分液漏斗", "full_box", "easy", ""),
    "cand_0144": ("approved", "放液入烧杯", "full_box", "easy", ""),
    "cand_0145": ("approved", "黄色液体分液漏斗", "full_box", "easy", ""),
    "cand_0146": ("rejected", "工艺流程示意图", "", "", ""),
    "cand_0147": ("approved", "横放分液漏斗", "full_box", "easy", ""),
    "cand_0148": ("approved", "两只横放，多实例", "full_box", "medium", "两只都标"),
    "cand_0149": ("approved", "手持分液漏斗，部分出画", "occluded_box", "medium", ""),
    "cand_0150": ("approved", "绿色液体，深色背景", "full_box", "easy", ""),
    "cand_0151": ("rejected", "意大利语示意图", "", "", ""),
    "cand_0152": ("approved", "红色夹持分液漏斗", "full_box", "easy", ""),
    # ---------------- person (18) ----------------
    "cand_0153": ("approved", "连体防护服，面部大部遮挡", "full_box", "easy", "隐私口径：遮挡/侧背者可收"),
    "cand_0154": ("approved", "白大褂+口罩，正面但遮挡", "full_box", "easy", "0154-0159同场次，train/val需同split"),
    "cand_0155": ("approved", "白大褂+口罩", "full_box", "easy", "同场次"),
    "cand_0156": ("approved", "白大褂+口罩", "full_box", "easy", "同场次"),
    "cand_0157": ("approved", "白大褂+口罩", "full_box", "easy", "同场次"),
    "cand_0158": ("approved", "白大褂+口罩", "full_box", "easy", "同场次"),
    "cand_0159": ("approved", "背身，无面部", "full_box", "easy", "同场次"),
    "cand_0160": ("approved", "侧身工作照", "full_box", "easy", ""),
    "cand_0161": ("rejected", "正面清晰可识别人脸，按隐私口径拒绝", "", "", ""),
    "cand_0162": ("approved", "1956年黑白照，侧脸小幅", "full_box", "medium", "低分辨率历史照，面部不可辨认"),
    "cand_0163": ("approved", "口罩+帽", "full_box", "easy", "0163-0167同场次，train/val需同split"),
    "cand_0164": ("approved", "口罩", "full_box", "easy", "同场次"),
    "cand_0165": ("approved", "多人，均戴口罩", "full_box", "medium", "同场次；逐人画框"),
    "cand_0166": ("approved", "口罩+显微镜", "full_box", "easy", "同场次"),
    "cand_0167": ("approved", "口罩+显微镜", "full_box", "easy", "同场次"),
    "cand_0168": ("needs_review", "侧脸可辨认(PD-USAF公务照)", "", "", "隐私口径人工定；定收则full_box"),
    "cand_0169": ("needs_review", "历史彩色照，侧脸可辨认(LOC)", "", "", "隐私口径人工定"),
    "cand_0170": ("rejected", "油画(Thomas van Apshoven)，非照片", "", "", ""),
    # ---------------- sand_core_funnel (1) ----------------
    "cand_0171": ("approved", "唯一候选：装砂漏斗+砂流+铁架台，匹配砂芯漏斗口径", "full_box", "easy", "按可见漏斗整体画框；该类仅此1张，缺口9"),
    # ---------------- smoke (5) ----------------
    "cand_0172": ("approved", "紫色化学烟雾(collector系列去重保留张)", "full_box", "medium", "烟雾无固定边界，按可见烟团外沿画框"),
    "cand_0173": ("rejected", "核反应堆蒸汽羽流，非烟雾", "", "", ""),
    "cand_0174": ("approved", "干冰浓白雾，实验室语境", "full_box", "medium", "按可见雾团画框"),
    "cand_0175": ("needs_review", "户外海上扩散实验烟羽，真实烟雾但离域", "", "", "可作困难样本或拒收，人工定"),
    "cand_0176": ("rejected", "铜版画插图", "", "", ""),
    # ---------------- spatula (15) ----------------
    "cand_0177": ("approved", "双头药匙", "full_box", "easy", ""),
    "cand_0178": ("approved", "药匙+黄色粉末", "full_box", "easy", ""),
    "cand_0179": ("approved", "细长不锈钢药匙", "full_box", "easy", ""),
    "cand_0180": ("approved", "Kofler台旁小药匙，实例小", "occluded_box", "hard", "只标药匙"),
    "cand_0181": ("approved", "白色塑料药匙", "full_box", "easy", ""),
    "cand_0182": ("rejected", "台面杂景，无清晰药匙(全分辨率复核)", "", "", ""),
    "cand_0183": ("approved", "标准实验室药匙", "full_box", "easy", ""),
    "cand_0184": ("approved", "药匙+镊子+称量船", "full_box", "easy", "只标spatula类，勿标镊子"),
    "cand_0185": ("approved", "药匙+勺药匙两把", "full_box", "easy", "两把都标"),
    "cand_0186": ("approved", "不锈钢刮铲(带Wikimedia水印)", "full_box", "easy", ""),
    "cand_0187": ("approved", "布上两把药匙", "full_box", "easy", "两把都标"),
    "cand_0188": ("approved", "单把药匙浅底", "full_box", "easy", ""),
    "cand_0189": ("approved", "两把交叉药匙", "full_box", "easy", "两把都标"),
    "cand_0190": ("approved", "手套持药匙取样(月球样品存档照)", "occluded_box", "hard", "按可见药匙画框"),
    "cand_0191": ("needs_review", "古董药房研钵场景，药匙小而暗", "", "", "人工放大确认后定"),
}

# 上一轮同场次/同系列照片组：train/val 必须同 split，防止近似重复泄漏
SESSION_GROUPS = [
    ["cand_0013", "cand_0014"],
    ["cand_0049", "cand_0050", "cand_0051"],
    ["cand_0061", "cand_0062"],
    ["cand_0123", "cand_0124", "cand_0125", "cand_0126"],
    ["cand_0154", "cand_0155", "cand_0156", "cand_0157", "cand_0158", "cand_0159"],
    ["cand_0163", "cand_0164", "cand_0165", "cand_0166", "cand_0167"],
    ["cand_0181", "cand_0184"],
]

CLASS_TARGETS = {
    "centrifuge_tube": 10, "culture_dish": 10, "flame": 10, "gloves": 10,
    "goggles": 10, "lab_coat": 10, "narrow_mouth_bottle": 10,
    "pear_shaped_separatory_funnel": 10, "person": 10, "sand_core_funnel": 10,
    "smoke": 10, "spatula": 10,
}

# 标注速度假设（单框/图）：easy 40s, medium 60s, hard/occluded 90s；多实例图按实例数折算
SECONDS = {"easy": 40, "medium": 60, "hard": 90}
MULTI_INSTANCE_EXTRA = {  # 批注：额外实例数 * 20s
    "cand_0013": 19, "cand_0014": 19, "cand_0020": 4, "cand_0021": 2,
    "cand_0025": 2, "cand_0040": 10, "cand_0048": 3, "cand_0055": 1,
    "cand_0083": 1, "cand_0095": 1, "cand_0101": 2, "cand_0102": 2,
    "cand_0105": 3, "cand_0127": 8, "cand_0128": 2, "cand_0140": 0,
    "cand_0148": 1, "cand_0165": 3, "cand_0184": 1, "cand_0185": 1,
    "cand_0187": 1, "cand_0189": 1,
}
DOUBLE_ANNOTATION_RATE = 0.20
ADJUDICATION_MINUTES = 20


def load_manifest(path: Path) -> dict:
    rows = {}
    bad = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            j = json.loads(line)
        except json.JSONDecodeError:
            bad.append(i)
            continue
        rows[j["id"]] = j
    return rows, bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args()
    root = Path(args.root)
    man_path = root / "data" / "targeted_candidates" / "manifest.jsonl"
    out_dir = root / "reports" / "targeted_data" / "review"
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest, bad_lines = load_manifest(man_path)
    missing = sorted(set(D) - set(manifest))
    uncovered = sorted(set(manifest) - set(D))
    if missing or uncovered:
        print(f"ERROR: decisions/manifest mismatch. missing={missing} uncovered={uncovered}", file=sys.stderr)
        return 2

    rows = []
    for cid, meta in sorted(manifest.items()):
        dec, reason, style, diff, notes = D[cid]
        cls = "+".join(meta.get("target_classes", []))
        rows.append({
            "candidate_id": cid,
            "target_class": cls,
            "file": meta.get("file", ""),
            "decision": dec,
            "reason": reason,
            "annotation_style": style,
            "difficulty": diff,
            "annotation_notes": notes,
            "license": meta.get("license", ""),
            "source_page_url": meta.get("source_page_url", ""),
        })

    def write_csv(name: str, subset):
        p = out_dir / name
        with p.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(subset)

    write_csv("all_decisions.csv", rows)
    write_csv("approved.csv", [r for r in rows if r["decision"] == "approved"])
    write_csv("rejected.csv", [r for r in rows if r["decision"] == "rejected"])
    write_csv("needs_review.csv", [r for r in rows if r["decision"] == "needs_review"])

    # ---- stats ----
    by_dec = Counter(r["decision"] for r in rows)
    per_class = defaultdict(lambda: Counter())
    for r in rows:
        per_class[r["target_class"]][r["decision"]] += 1

    approved = [r for r in rows if r["decision"] == "approved"]
    seconds = sum(SECONDS[r["difficulty"]] for r in approved)
    seconds += sum(v * 20 for k, v in MULTI_INSTANCE_EXTRA.items() if k in {r["candidate_id"] for r in approved})
    first_pass_min = seconds / 60
    double_min = first_pass_min * DOUBLE_ANNOTATION_RATE
    total_min = first_pass_min + double_min + ADJUDICATION_MINUTES

    gaps = {}
    for cls, target in CLASS_TARGETS.items():
        got = per_class[cls]["approved"]
        gaps[cls] = {"approved": got, "target": target, "gap": max(0, target - got),
                     "needs_review": per_class[cls]["needs_review"]}

    session_warnings = []
    for grp in SESSION_GROUPS:
        usable = [c for c in grp if c in D and D[c][0] in ("approved", "needs_review")]
        if len(usable) >= 2:
            session_warnings.append(usable)

    summary = {
        "review_date": "2026-12-14",
        "reviewer": "targeted-data-review (agent, contact sheets + full-res spot checks)",
        "total": len(rows),
        "counts": dict(by_dec),
        "per_class": {c: dict(v) for c, v in sorted(per_class.items())},
        "class_gaps_vs_target10": gaps,
        "annotation_time_estimate_minutes": {
            "first_pass": round(first_pass_min),
            "double_annotation_20pct": round(double_min),
            "adjudication": ADJUDICATION_MINUTES,
            "total": round(total_min),
            "assumptions": "easy 40s / medium 60s / hard 90s per box; +20s per extra instance; 20% double-annotation",
        },
        "session_split_warnings": session_warnings,
        "manifest_json_lines_failed_to_parse": bad_lines,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Targeted candidates review — 结果摘要",
        "",
        f"- 审查对象：data/targeted_candidates 全部 {len(rows)} 张（16 张 contact sheet 逐一目检 + 15 张全分辨率复核）",
        f"- approved **{by_dec['approved']}** / rejected **{by_dec['rejected']}** / needs_review **{by_dec['needs_review']}**",
        "",
        "## 每类可立即标注数与缺口（目标 10/类）",
        "",
        "| 类别 | approved | needs_review | 缺口 |",
        "|---|---:|---:|---:|",
    ]
    for cls in sorted(gaps, key=lambda c: -gaps[c]["gap"]):
        g = gaps[cls]
        lines.append(f"| {cls} | {g['approved']} | {g['needs_review']} | {g['gap']} |")
    lines += [
        "",
        "## 重点缺口",
        "",
        "- **sand_core_funnel：仅 1/10（缺口 9）**——唯一候选 cand_0171 可用（装砂漏斗+砂流），下一轮检索建议：Büchner funnel sand、sand funnel experiment、foundry sand core。",
        "- **smoke：2/10（缺口 8）**——0172 紫烟、0174 干冰雾可用；0173 蒸汽羽流与 0176 版画已拒。检索建议：chemical smoke experiment、fuming flask、ammonium chloride smoke ring。",
        "",
        "## 预计人工标注时间",
        "",
        f"- 首轮标注（130 图，按难度加权+多实例折算）：约 **{round(first_pass_min)} 分钟**",
        f"- 双人背靠背 20%（26 图）：约 **{round(double_min)} 分钟**；仲裁约 **{ADJUDICATION_MINUTES} 分钟**",
        f"- 合计约 **{round(total_min)} 分钟（≈{total_min/60:.1f} 小时）**；needs_review 12 张若仲裁后收编，另加 ~15 分钟。",
        "",
        "## 同场次/同系列 split 警告（防泄漏）",
        "",
    ]
    for grp in session_warnings:
        lines.append(f"- {'、'.join(grp)}")
    lines += [
        "",
        "## 风险",
        "",
        "- 6 张海报/插画在 goggles 类内集中出现，均已拒；若后续检索继续命中 NARA/Wellcome 海报，建议 collector 加 blacklist。",
        "- person 类 11/14 来自两个同场次系列，场景多样性低，实际有效样本约 3-4 组。",
        "- manifest.jsonl 有 1 行（cand_0132）author 字段编码异常导致严格 JSON 解析失败，图片本身可用。",
        "- 0061/0062/0083/0098 含可识别人脸但类别非 person，已记录；发布数据集时按 license 署名即可。",
        "",
        "## 下一步标注顺序建议",
        "",
        "1. 先标 **smoke（2 张）+ sand_core_funnel（1 张）**，把缺口类的存量立刻入库；同时发起补采。",
        "2. 标 approved 中的 hard/occluded（约 25 张）——这些决定模型在真实场景的召回。",
        "3. 标 easy 产品照批次（可快速过）。",
        "4. needs_review 12 张集中人工仲裁（多为隐私口径与非典型样本）。",
        "5. 全部完成后按上面同场次组切 train/val，再拷贝进新版本训练集（本脚本不写训练集）。",
    ]
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({k: summary[k] for k in ("total", "counts")}, ensure_ascii=False))
    print(f"outputs -> {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

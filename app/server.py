"""本地 Web 服务：把命令行能力包装成界面可调用的接口。

启动：
    python src/main.py serve --port 8000
然后浏览器打开 http://127.0.0.1:8000
"""

import json
import math
import os
import re
import sys
import ipaddress
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from urllib.parse import urlparse
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict

from flask import Flask, jsonify, request, send_file, send_from_directory

PROJECT_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT_DEFAULT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from continuous_learning import CorrectionStore  # noqa: E402
from evaluate import evaluate_run, load_costs, load_labels, load_predictions  # noqa: E402
from events import EventStore, STATUSES, report_id_for_path  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402
from lab_memory import HAZARD_CLASSES, LabInventory  # noqa: E402
from llm import (  # noqa: E402
    describe_backend,
    load_llm_settings,
    public_llm_settings,
    validate_llm_settings,
)
from reagent_rules import check_incompatibility, load_rules as load_compat_rules  # noqa: E402
from pipeline import IMAGE_SUFFIXES, VIDEO_SUFFIXES, SafetyAnalysisPipeline  # noqa: E402
from ppe_exemption_policy import apply_ppe_exemption_to_findings  # noqa: E402
from models import EFFECTIVE_STATUSES  # noqa: E402
from risk_coverage_policy import apply_coverage_to_findings  # noqa: E402
from runtime import PoolCapacityError, PoolClosedError, PipelinePool, PoolTimeoutError  # noqa: E402
from self_evolution import (  # noqa: E402
    analyze_cases,
    list_versions,
    promote_strategy,
    propose_strategy_version,
    record_feedback,
)
import model_gateway  # noqa: E402
import bbox_fusion  # noqa: E402
import prompt_templates  # noqa: E402

ALLOWED_SUFFIXES = IMAGE_SUFFIXES | VIDEO_SUFFIXES

#: 评测标注文件的候选名，按优先级排列。数据集重命名后保留旧名兼容。
LABEL_FILE_CANDIDATES = ("web_labels_test.csv", "labels_test.csv", "demo_labels_test.csv")

#: GUI「AI 透明」的只读证据快照。数字必须保留原评测口径，不能把探索性结果写成验收。
AI_OVERVIEW_STATIC: Dict[str, Any] = {
    "snapshot_at": "2026-12-21T00:42:00+08:00",
    "acceptance": {
        "status": "NO-GO",
        "label": "NO-GO · 未独立验收",
        "summary": "当前结果用于教学、探索和辅助复核，不能宣称准确率达标或验收通过；未识别到风险不代表现场安全。",
    },
    "sections": [
        {
            "id": "data", "title": "数据量与标注边界", "badge": "训练 / 探索数据",
            "source": "reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md",
            "items": [
                {"label": "干净新域 bbox 训练集", "value": "335 图 / 3100 框", "note": "container 2993 + heat_source 107；训练数据，不是独立测试集。"},
                {"label": "用户确认 bbox pilot15", "value": "15 图 / 94 框", "note": "71 容器 + 23 热源；Kimi 预标后经用户确认，但已用于选择融合权重。"},
                {"label": "扩大 56 张确认集", "value": "56 图 / 439 容器框", "note": "独立诊断用途；GT 为 Kimi AI 框，尚未经用户确认，不是人工金标。"},
            ],
        },
        {
            "id": "vlm-bbox", "title": "VLM 视觉标框", "badge": "探索性 · 非验收",
            "source": "reports/fusion/POST_RELEASE_1218NOON.md#L964-L972",
            "items": [
                {"label": "三路融合 · pilot15", "value": "2 类 mAP50 82.44%", "note": "容器 AP50 69.23%，热源 AP50 95.65%；仅 15 图且在同 pilot 选权重，结果偏乐观。"},
                {"label": "VLM v3 · 56 张独立确认", "value": "容器 AP50 0.3366", "note": "pilot15 的 82.44% 未站住；密集货架、小目标、失焦和遮挡仍会大量漏框。"},
            ],
        },
        {
            "id": "yolo", "title": "内置 YOLO 检测", "badge": "容易出错 · 未达标",
            "source": "reports/fusion/resident_optimizer/yolo_rescue/ensemble_result_r808.md",
            "items": [
                {"label": "自训 YOLO11n · pilot15", "value": "容器 AP50 ≈ 0.22", "note": "StageB 实测 0.2199；训练域 mAP50 0.773 但新域明显失效，存在过拟合与域差。"},
                {"label": "现成 COCO YOLO · pilot15", "value": "容器 AP50 0.5210", "note": "单模型最好结果；类别代理不等于实验室风险理解。"},
                {"label": "多现成 YOLO 融合 · pilot15", "value": "容器 AP50 0.5665", "note": "仍远低于目标，仅作辅路或融合候选；只靠 YOLO 容易漏检、误报并受跨场景域差影响。"},
            ],
        },
        {
            "id": "vlm-risk", "title": "VLM 风险分析与整链回放", "badge": "探索性 · 仍需人审",
            "source": "reports/fusion/e2e_replay_dsv2_r799.md",
            "items": [
                {"label": "保守漏报", "value": "12 / 31 = 38.7%", "note": "DeepSeek v2 在 71 张 holdout 的风险盲评口径，远高于 <10% 目标。"},
                {"label": "阴性自动误报", "value": "18 / 40 = 45%", "note": "自动误报仍高，不能把模型输出直接当作已确认事件。"},
                {"label": "端到端路由", "value": "auto / human / none = 12 / 29 / 30", "note": "候选路由不等于风险确认；auto 候选 12 条中 9 条为 gold 阳性。"},
                {"label": "静默漏报", "value": "9 个 gold 阳性", "note": "no_candidate 中仍有 9 个阳性；没有候选不等于没有风险。"},
            ],
        },
        {
            "id": "throughput", "title": "吞吐与延迟（r809 带图 API 探针）", "badge": "离线探针 · 非验收",
            "source": "reports/fusion/resident_optimizer/throughput/throughput_r809.md",
            "items": [
                {"label": "Kimi k3.1-pro · 8 路带图请求", "value": "0.232 请求/s · 平均延迟 17.78s", "note": "32 次 HTTP 均成功，但仅 28/32 返回完整 JSON；8 路可用 JSON 吞吐 0.203/s。全帧 1 FPS 按线性外推约需 40 路（留 20% 余量约 50 路），是外推不是实测；只建议低比例复核或离线精标。"},
                {"label": "DeepSeek V4.1 Flash 短风险提示 · 8 路", "value": "2.440 FPS · 平均延迟 2.334s", "note": "1 FPS paced 24 帧抽测：24/24 JSON 成功，含尾完成 0.943 FPS；queue wait p95 0.005s，端到端 p95 3.385s。8 路无积压，但结果仍是秒级延迟。"},
                {"label": "完整监控链路 ≥1 FPS", "value": "尚未验收", "note": "以上是带图 API 请求吞吐，不含视频到达、检测器、规则、证据账本与 UI。r809 建议每 camera 1 FPS → 本地门控 → 512/768 JPEG → DeepSeek 8 路异步池，接入真实视频后必须重测。"},
                {"label": "既有 0.33 ms/帧", "value": "不是 FPS", "note": "仅为编排估算（r799 measured_fps=null），不含 VLM / IO，不能用来宣称监控吞吐达标。"},
            ],
        },
        {
            "id": "evidence", "title": "证据链、回滚与当前策略", "badge": "原型探针通过",
            "source": "reports/fusion/e2e_replay_dsv2_r799.md#L89-L103",
            "items": [
                {"label": "回放证据链", "value": "71 / 71 条 · verify ok", "note": "哈希链连续、重复回放一致；这是 replay_candidate_only 原型，不是默认生产整链验收。"},
                {"label": "回滚与篡改拒绝", "value": "回滚探针通过", "note": "rollback 后重放 hash 一致；篡改后拒绝回滚。默认整链仍需独立验收。"},
            ],
        },
    ],
    "known_issues": [
        "只靠内置 YOLO 会有明显漏检、误报与域差；外接 VLM 也仍会漏报和误报，必须人工复核。",
        "pilot15 的 82.44% 是探索性结果，56 张确认仅 0.3366，不能宣称稳定达标。",
        "风险主链的人审队列、证据账本与 GUI 的完整桥接仍有断点；原型通过不等于生产整链通过。",
        "r809 漏报归因（草案，未重跑）：12 个保守漏报中 10 个为试剂类，7 例把“有标签但小字不可辨”判 no；阴性误报多来自在用器皿、未知液体等过报。",
        "r809 只测了带图 API 吞吐；接真实视频/检测器/账本的全链 ≥1 FPS、全新独立人工 GT 与多帧时序告警仍待验证。",
    ],
    "next_steps": [
        "在「模型设置」接入带视觉识图能力的大模型（如 Kimi K3.1 Pro、CommandCode DeepSeek V4.1 Flash），测试连接后用带图样例验证，并保留人工复核。",
        "按 r809 方案接真实视频/检测器/账本做全链路长测：1 FPS 采样 → 本地门控 → 512/768 JPEG → DeepSeek 8 路异步池，加有界队列、短缓存与定期全帧审计；Kimi 仅做低比例复核。",
        "补充用户确认的独立标注与预注册评测（不在测试集上调参），并对 r809 的试剂小字漏报、器皿/未知液体误报做逐字段校验后重跑。",
        "补齐人审、证据链、回滚与多帧告警闭环，达到独立验收后再更新 NO-GO。",
    ],
    "key_reports": [
        {"title": "当前优化交接与硬边界", "path": "reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md"},
        {"title": "端到端风险回放与证据链", "path": "reports/fusion/e2e_replay_dsv2_r799.md"},
        {"title": "VLM bbox 与 56 张独立确认", "path": "reports/fusion/POST_RELEASE_1218NOON.md"},
        {"title": "现成 YOLO 融合结果", "path": "reports/fusion/resident_optimizer/yolo_rescue/ensemble_result_r808.md"},
        {"title": "整链断点审计", "path": "reports/fusion/resident_optimizer/flow_integration/flow_audit_r806.md"},
        {"title": "带图 VLM 吞吐与容量方案（r809）", "path": "reports/fusion/resident_optimizer/throughput/throughput_r809.md"},
        {"title": "风险漏报/误报归因（r809 草案）", "path": "reports/fusion/resident_optimizer/risk_recall/risk_miss_analysis_r809.md"},
    ],
}

#: GUI「识别准确率（参考）」只读表。全部为内部实测、仅供参考、非验收；
#: 测试集与标注口径不同（pilot15 in-sample / 56 张 AI 预标 GT / r785 回溯 / r831 单时段吞吐），
#: 不能横向当成验收准确率。r838 刷新：Kimi 已获授权纳入多路融合（2026-12-21）。
MODEL_ACCURACY_STATIC: Dict[str, Any] = {
    "snapshot_at": "2026-12-21T08:42:00+08:00",
    "refresh": "r838",
    "title": "识别准确率（参考）",
    "disclaimer": (
        "仅供参考、非验收；测试集/口径不同（pilot15 为 in-sample 探索性结果；"
        "56 张独立确认为 AI 预标 GT、未经用户确认；r785 为回溯诊断；r831 吞吐为单 key 单时段实测），"
        "不能横向比较，也不等于验收准确率；用户自加模型未实测。"
    ),
    "exploratory": True,
    "independent_acceptance": False,
    "badge": "仅供参考 · 非验收",
    "kimi_authorized": True,
    "kimi_policy": {
        "authorized": True,
        "authorized_at": "2026-12-21",
        "source": "Kimi Code（kimi_vlm）",
        "summary": (
            "用户 2026-12-21 授权 Kimi Code 识图并可纳入多路融合；"
            "configs/fusion_sources.json 默认已启用 kimi_vlm（权重 1.0，conf≥0.45）。"
        ),
        "boundary": "已授权进入融合不等于验收通过；含 Kimi 的结果仍为探索性、仅供参考、非验收。",
        "historical_only": False,
    },
    "columns": ["模型/方法", "测试集", "指标", "数字", "备注"],
    "groups": [
        {
            "id": "bbox",
            "title": "容器标框 · pilot15（15 图 / 94 框）",
            "note": "同一 pilot 上选权重/方案，in-sample 探索性、结果偏乐观；不是独立测试集，非验收。",
        },
        {
            "id": "confirmed56",
            "title": "56 张独立确认（AI 预标 GT，未经用户确认）",
            "note": "GT 为 Kimi AI 框、不是人工金标；含 Kimi 搜索为同一批 56 图 in-sample 搜参，仅用于诊断，不是验收。",
        },
        {
            "id": "risk",
            "title": "VLM 风险盲评 · r785 holdout（回溯，非独立验收）",
            "note": "r785 已参与 v3/v3.1/v3.2/并集/zoom 设计，属回溯诊断；保守漏报口径，不等于总体漏报率。",
        },
        {
            "id": "throughput",
            "title": "吞吐 · VLM v3.1 真实协议 paced 60 帧 @1FPS（r831；非准确率）",
            "note": "单 key 单时段实测；测的是 API 请求吞吐 + 真实编排，不是准确率/召回验收，不是 SLA。",
        },
    ],
    "rows": [
        {
            "id": "vlm-deepseek-pilot15", "group": "bbox",
            "method": "DeepSeek V4.1 Flash（VLM 标框）",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50 / 热源 AP50 / 2 类 mAP50",
            "value": "69.2% / 95.7% / 82.4%",
            "note": "仅供参考；探索性：同一 pilot 上选权重，结果偏乐观；非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "vlm-kimi-pilot15", "group": "bbox",
            "method": "Kimi K3.1 Pro（VLM 标框 · Kimi Code）",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50",
            "value": "64.97%",
            "note": "Kimi Code 已授权纳入多路融合（2026-12-21；kimi_vlm 单源）；仅供参考；单源探索性、非验收。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "yolo11n-pilot15", "group": "bbox",
            "method": "自训 YOLO11n",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50",
            "value": "21.99%",
            "note": "仅供参考；训练域 mAP50 0.773、新域明显失效；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "coco-yolo-ens-pilot15", "group": "bbox",
            "method": "COCO YOLO 5 模型集成",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50",
            "value": "56.65%",
            "note": "仅供参考；多现成 YOLO 的 WBF 集成；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "yolo-world-pilot15", "group": "bbox",
            "method": "YOLO-World v2 large",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50",
            "value": "53.4%",
            "note": "仅供参考；开放词表零样本；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "gdino-tiny-pilot15", "group": "bbox",
            "method": "GroundingDINO-tiny（开放词表）",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50",
            "value": "53.34%",
            "note": "仅供参考；短提示词零样本；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "deepseek-yolo-fusion-pilot15", "group": "bbox",
            "method": "DeepSeek + YOLO 融合（无 Kimi 旧对照）",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50",
            "value": "72.29% / 72.47%",
            "note": "仅供参考；72.29% 为 vlm_ens+yolo_ens，72.47% 为 vlm_v3+yolo_ens（union-NMS）。融合权重/方案在同一 pilot 上选择，偏乐观；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "deepseek-kimi-wbf-pilot15", "group": "bbox",
            "method": "含 Kimi 多路 WBF（当前 config 默认）",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50（TP / 71）",
            "value": "84.51%（TP 63 / 71）",
            "note": "仅供参考；Kimi 已授权纳入；deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0，WBF max / iou .46 / 框数归一；in-sample 选权重，探索性、非验收；旧 81.55% 口径已被取代。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "no-kimi-anchor-pilot15", "group": "bbox",
            "method": "无 Kimi 旧锚点（对照）",
            "test_set": "pilot15（15 图 / 94 框）",
            "metric": "容器 AP50：config 旧默认 / 搜索上界",
            "value": "79.18% / 79.51%",
            "note": "仅供参考；无 Kimi 旧 config 默认 79.18%（TP 61/71）、搜索上界 79.51%；仅作对照，不再作默认。含 Kimi .8451 较旧默认 +5.33pp；LOO 去 Kimi −12.27pp（AP50 .7224）；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "vlm-v3-confirmed56", "group": "confirmed56",
            "method": "VLM v3（DeepSeek）",
            "test_set": "56 张独立确认（AI GT 未经用户确认）",
            "metric": "容器 AP50",
            "value": "33.66%",
            "note": "仅供参考；AI GT 非人工金标，pilot15 结论未站住；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "vlm-v3-yolo-confirmed56", "group": "confirmed56",
            "method": "VLM v3 + YOLO 融合",
            "test_set": "56 张独立确认（AI GT 未经用户确认）",
            "metric": "容器 AP50",
            "value": "36.73%",
            "note": "仅供参考；AI GT 非人工金标；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "kimi-only-confirmed56", "group": "confirmed56",
            "method": "Kimi Code 单源（Kimi K3.1 Pro）",
            "test_set": "56 张独立确认（AI 预标 GT 未经用户确认）",
            "metric": "容器 AP50（TP / 439）",
            "value": "31.57%（TP 218 / 439）",
            "note": "仅供参考；Kimi 已授权纳入融合；Kimi Code 单源 56 张 AI GT（864 框）；AI GT 非人工金标、未经用户确认；探索性、非验收。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "nokimi-best-confirmed56", "group": "confirmed56",
            "method": "无 Kimi 同预算重搜最佳（r837）",
            "test_set": "56 张独立确认（AI GT 未经用户确认）",
            "metric": "容器 AP50（TP / 439）",
            "value": "42.90%（TP 266 / 439）",
            "note": "仅供参考；r837 同预算无 Kimi 重搜 in-sample 最佳（v3 0.3 + yolo 1.6 + gdino 3.0 + owl 1.0，iou .51 max / 框数归一；3156 框）；r817 旧最佳 41.69%（TP 262 / 3531 框）仍作对照；56 张为 AI GT 未经用户确认；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "kimi-fusion-confirmed56", "group": "confirmed56",
            "method": "含 Kimi 多路融合（r837 最新搜索）",
            "test_set": "56 张独立确认（AI 预标 GT 未经用户确认）",
            "metric": "容器 AP50（TP / 439）",
            "value": "46.74%（TP 255 / 439）",
            "note": "仅供参考；Kimi 已授权；v3 0.45 + yoloWBF 0.4 + owl 0.1 + kimi 1.0，WBF avg / iou .38 / 框数归一，in-sample 搜参（1424 框）；较 r817 无 Kimi 旧最佳 .4169 +5.05pp，较同预算无 Kimi 重搜 .4290 +3.84pp（bootstrap 均差 +4.17pp，95% CI +0.97~+8.26pp，p=0.997）；AI GT 非人工金标、未经用户确认；探索性、非验收。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "subset52-confirmed56", "group": "confirmed56",
            "method": "剔 4 张 GT 审计问题图后（52 图，事后）",
            "test_set": "52 张（原 56 图剔 4 张；AI GT）",
            "metric": "容器 AP50：v3 / 融合",
            "value": "47.94% / 60.76%",
            "note": "仅供参考；事后剔除 commons_293、commons_245、commons_095、risk_164（52 图 / 284 框）；v3 47.94%（TP157） / 无 Kimi 旧最佳 60.76%（TP229）；非预注册、仅诊断，探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "vlm-v2-risk-r785", "group": "risk",
            "method": "VLM v2 风险盲评（r785）",
            "test_set": "r785 holdout（71 张 / 31 阳性）",
            "metric": "保守漏报率（越低越好）",
            "value": "38.7%（12 / 31）",
            "note": "仅供参考；非独立验收；保守口径，不等于总体漏报率。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "vlm-v3-risk-r785", "group": "risk",
            "method": "VLM v3 风险盲评（r785，回溯）",
            "test_set": "r785 holdout（71 张 / 31 阳性）",
            "metric": "保守漏报率（越低越好）",
            "value": "16.1%（5 / 31）",
            "note": "仅供参考；非验收（回溯诊断，r785 已参与调优）；与 v2 口径不完全可比。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "vlm-v31-risk-r785", "group": "risk",
            "method": "VLM v3.1 单套风险盲评",
            "test_set": "r785 holdout（71 张 / 31 阳性）",
            "metric": "端到端保守漏报率（越低越好）",
            "value": "12.9%（4 / 31）",
            "note": "仅供参考；r785 回溯；阴性自动 FP 9/40；候选触达 27/31=87.1%、静默漏 3/31=9.7%、auto 9/9；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "union-v31-v32-risk-r785", "group": "risk",
            "method": "VLM v3.1 ∪ v3.2 并集",
            "test_set": "r785 holdout（71 张 / 31 阳性）",
            "metric": "端到端保守漏报率（越低越好）",
            "value": "9.68%（3 / 31）",
            "note": "仅供参考；r785 回溯；v3.1∪v3.2；阴性自动 FP 13/40；E2E auto10 / 人审32 / 无候选29，静默漏 2/31、候选触达 28/31=90.3%、auto 10/10；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "union-zoom-anytile-risk-r785", "group": "risk",
            "method": "union + 3×3 切片二次复核（any-tile，r833）",
            "test_set": "r785 holdout（71 张 / 31 阳性）",
            "metric": "端到端保守漏报率（越低越好）",
            "value": "6.45%（2 / 31）",
            "note": "仅供参考；r785 回溯；union + 3×3 切片 any-tile；阴性自动 FP 15/40；E2E auto10 / 人审34 / 无候选27，静默漏 2/31、候选触达 29/31=93.5%、auto 10/10；zoom 639 次 DS 调用；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "union-zoom-gated-risk-r785", "group": "risk",
            "method": "union + zoom 门控（r834；r839 复测稳定）",
            "test_set": "r785 holdout（71 张 / 31 阳性）",
            "metric": "端到端保守漏报率（越低越好）",
            "value": "6.45%（2 / 31）",
            "note": "仅供参考；r785 回溯；仅 union 有候选时并回 zoom；阴性自动 FP 13/40；r839 复测仍 2/31；r840 status 回填后 E2E auto10 / 人审32 / 无候选29、触达 29/31、auto 10/10；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "v31-throughput-w8", "group": "throughput",
            "method": "VLM v3.1 真实协议 · 8 workers",
            "test_set": "paced 60 帧 @1FPS（r831）",
            "metric": "严格完整帧 / 中段 FPS",
            "value": "60/60 · 1.02 FPS",
            "note": "单 key 单时段实测；中段窗 45/44s=1.023 FPS，尾帧排空 5.37s，延迟 mean 6.00s / p95 10.00s；吞吐参考、非准确率、非 SLA、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "v31-throughput-w16", "group": "throughput",
            "method": "VLM v3.1 真实协议 · 16 workers",
            "test_set": "paced 60 帧 @1FPS（r831）",
            "metric": "严格完整帧 / 中段 FPS",
            "value": "59/60 · 1.05 FPS",
            "note": "单 key 单时段实测；1 次 finish_reason=length 截断 → 严格失败并 fail-closed 转人审；中段 46/44s=1.046 FPS，尾帧排空 8.58s；吞吐参考、非准确率、非 SLA、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
    ],
    "key_reports": [
        {"title": "Kimi 纳入融合 · pilot15 搜索（r836）", "path": "reports/fusion/resident_optimizer/fusion/fusion_kimi_r836.md"},
        {"title": "56 张含 Kimi 最新搜索 · best recipe（r837）", "path": "reports/fusion/resident_optimizer/fusion/results_kimi56_r837/best_recipe_r837.json"},
        {"title": "56 张含 Kimi 汇总、同预算无 Kimi 对照与 52 图子集（r837）", "path": "reports/fusion/resident_optimizer/fusion/results_kimi56_r837/summary_final_r837.json"},
        {"title": "56 张无 Kimi 旧最佳（r817）", "path": "reports/fusion/resident_optimizer/fusion/results_r817/summary_r817.json"},
        {"title": "3×3 切片二次复核 any-tile（r833）", "path": "reports/fusion/resident_optimizer/risk_recall/zoom_r833/report_r833.md"},
        {"title": "zoom 门控（r834）", "path": "reports/fusion/resident_optimizer/risk_recall/zoom_r834/report_r834.md"},
        {"title": "zoom 复测稳定性（r839）", "path": "reports/fusion/resident_optimizer/risk_recall/zoom_r839/report_stability_r839.md"},
        {"title": "zoom status 回填 / E2E 契约（r840）", "path": "reports/fusion/resident_optimizer/fp_gate/REPORT_r840.md"},
        {"title": "v3.1 真实请求吞吐与编排（r831）", "path": "reports/fusion/resident_optimizer/throughput/throughput_v31_e2e_r831.md"},
        {"title": "v3.1 端到端回放（r823）", "path": "reports/fusion/resident_optimizer/flow_integration/e2e_v31_r823.md"},
        {"title": "union 端到端回放（r824）", "path": "reports/fusion/resident_optimizer/flow_integration/e2e_union_r824.md"},
        {"title": "union+zoom 端到端回放（r834）", "path": "reports/fusion/resident_optimizer/flow_integration/e2e_union_zoom_r834.json"},
        {"title": "VLM 标框 pilot15 融合结果（r813）", "path": "reports/fusion/resident_optimizer/fusion/results_r813_test/summary_pilot15_r813.json"},
        {"title": "Kimi 标框 pilot15（r813）", "path": "reports/fusion/resident_optimizer/bbox_detect/kimi_bbox_pilot15_r813.md"},
        {"title": "现成 YOLO 融合结果（r808）", "path": "reports/fusion/resident_optimizer/yolo_rescue/ensemble_result_r808.md"},
        {"title": "VLM 风险 v2→v3 回溯对比（r814）", "path": "reports/fusion/resident_optimizer/risk_recall/v31_analysis_r814.md"},
        {"title": "开放词表零样本检测（r813）", "path": "reports/fusion/resident_optimizer/openvocab/results/openvocab_rows.json"},
        {"title": "VLM bbox 与 56 张独立确认", "path": "reports/fusion/POST_RELEASE_1218NOON.md"},
    ],
}

#: 「本地多路融合 / 我的模型」的静态兜底：configs/fusion_sources.json 不存在或损坏时使用。
#: r838 起与当前 config 默认对齐：Kimi 已获授权纳入融合（kimi_vlm 权重 1.0，conf>=.45）。
#: 权重为建议默认值，实际以融合运行时读取的 configs/fusion_sources.json 为准。
FUSION_SOURCES_FALLBACK: Dict[str, Any] = {
    "schema": "fusion-sources-fallback-r838",
    "description": (
        "configs/fusion_sources.json 不可读时的静态兜底；与 r836 起的 config 默认对齐："
        "Kimi 已获授权纳入多路融合（deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0，"
        "WBF max / iou .46 / 框数归一）；权重为建议默认值，以 config 为准。"
    ),
    "defaults": {
        "method": "wbf", "iou_thr": 0.46, "conf_thr": 0.0,
        "conf_type": "max", "count_norm": True, "max_det": 300, "user_model_weight": 0.3,
    },
    "sources": [
        {
            "name": "deepseek_vlm", "label": "DeepSeek VLM", "family": "vlm_deepseek", "kind": "api",
            "weight": 1.5, "enabled": True, "local": False, "tested": True,
            "tested_on_pilot15_ap50": 0.6923, "pilot15_exploratory": True, "status": "ready",
            "notes": "DeepSeek V4.1 Flash 视觉标框；pilot15 容器 AP50 69.2%（探索性、非验收）；含 Kimi 默认融合的主源（weight 1.5）。",
        },
        {
            "name": "coco_yolo_ens", "label": "COCO YOLO 集成", "family": "yolo_coco_ens", "kind": "local_weights",
            "weight": 0.4, "enabled": False, "local": True, "tested": True,
            "tested_on_pilot15_ap50": 0.5665, "pilot15_exploratory": True, "status": "ready",
            "notes": "COCO YOLO 5 模型 WBF 集成；pilot15 容器 AP50 56.65%（探索性、非验收）；含 Kimi 新默认未启用，可停用。",
        },
        {
            "name": "grounding_dino", "label": "GroundingDINO", "family": "grounding_dino", "kind": "local_weights",
            "weight": 0.5, "enabled": False, "local": True, "tested": True,
            "tested_on_pilot15_ap50": 0.5334, "pilot15_exploratory": True, "status": "ready",
            "notes": "GroundingDINO-tiny 短提示词开放词表；pilot15 容器 AP50 53.34%（探索性、非验收）；含 Kimi 新默认未启用。",
        },
        {
            "name": "owlv2", "label": "OWLv2", "family": "owlv2", "kind": "local_weights",
            "weight": 1.0, "enabled": True, "local": True, "tested": True,
            "tested_on_pilot15_ap50": 0.4761, "pilot15_exploratory": True, "status": "ready",
            "notes": "OWLv2 开放词表；pilot15 容器 AP50 47.61%（探索性、非验收）；含 Kimi 新默认启用（weight 1.0，conf>=.18）。",
        },
        {
            "name": "yolo_world", "label": "YOLO-World v2 large", "family": "yolo_world", "kind": "local_weights",
            "weight": 0.15, "enabled": False, "local": True, "tested": True,
            "tested_on_pilot15_ap50": 0.534, "pilot15_exploratory": True, "status": "ready",
            "notes": "YOLO-World v2 large 开放词表；pilot15 容器 AP50 53.4%（探索性、非验收）；含 Kimi 新默认未启用。",
        },
        {
            "name": "ctg2_yolo11s", "label": "CTG2.0 微调", "family": "yolo_ctg2", "kind": "local_weights",
            "weight": 0.30, "enabled": False, "local": True, "tested": True,
            "tested_on_pilot15_ap50": 0.1531, "pilot15_exploratory": True, "status": "excluded",
            "notes": "自训 CTG2.0 YOLO11s：pilot15 容器 AP50 15.31%，已排除、默认不参与融合（探索性、非验收）。",
        },
        {
            "name": "vlm_v3", "label": "DeepSeek VLM v3 单路", "family": "vlm_deepseek", "kind": "api",
            "weight": 0.6, "enabled": True, "local": False, "tested": True,
            "tested_on_pilot15_ap50": 0.648, "pilot15_exploratory": True, "status": "ready",
            "notes": "DeepSeek VLM v3 终版单路容器框；pilot15 容器 AP50 64.8%（探索性、非验收）；含 Kimi 新默认启用（conf>=.45）。",
        },
        {
            "name": "kimi_vlm", "label": "Kimi Code 识图（Kimi K3.1 Pro）", "family": "kimi", "kind": "api",
            "weight": 1.0, "enabled": True, "local": False, "tested": True,
            "tested_on_pilot15_ap50": 0.6497, "pilot15_exploratory": True, "status": "ready",
            "notes": "Kimi Code；用户 2026-12-21 授权纳入多路融合。pilot15 容器 AP50 64.97%（探索性、非验收）；含 Kimi 默认融合 weight 1.0、conf>=.45。",
        },
    ],
    "user_models": [],
}

FUSION_SOURCE_LABELS = {
    "deepseek_vlm": "DeepSeek VLM",
    "coco_yolo_ens": "COCO YOLO 集成",
    "yolo_world": "YOLO-World v2 large",
    "grounding_dino": "GroundingDINO",
    "owlv2": "OWLv2",
    "ctg2_yolo11s": "CTG2.0 微调",
    "vlm_v3": "DeepSeek VLM v3 单路",
    "kimi_vlm": "Kimi Code 识图（Kimi K3.1 Pro）",
}
FUSION_FAMILY_LABELS = {
    "vlm": "VLM 视觉标框",
    "vlm_deepseek": "VLM 视觉标框",
    "yolo_coco": "YOLO 集成",
    "yolo_coco_ens": "YOLO 集成",
    "openvocab": "开放词表",
    "grounding_dino": "开放词表",
    "owlv2": "开放词表",
    "yolo_world": "开放词表",
    "special": "专用微调",
    "yolo_ctg2": "专用微调",
    "kimi": "Kimi 视觉标框（Kimi Code）",
    "user": "我的模型",
}
FUSION_STATUS_LABELS = {
    "available": "可用",
    "missing_weights": "权重缺失",
    "cache_missing": "缓存缺失·需先跑预测",
    "untested": "未实测",
    "training": "在训",
    "excluded": "已排除",
}

#: r864: clean clients ship without models/*.pt.  These are the two local
#: detectors the startup self-check (scripts/check_env.py) also reports; when
#: absent the pipeline silently skips them, so /api/status must say so.
LOCAL_WEIGHT_FILES = (
    ("lab_yolo", "models/lab_items_yolo.pt", "本地 YOLO"),
    ("chemical_phase", "models/heinsight_chemical.pt", "化学相检测"),
)
FUSION_METHOD_NOTE = (
    "多路融合采用 WBF（加权框融合）/ union-NMS：各路检测框按权重投票合并，再做 NMS 去重；权重可调。"
    "当前 config 默认：deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0（Kimi Code 已于 2026-12-21 获授权纳入；"
    "WBF max / iou .46 / 框数归一）；无 Kimi 旧锚点 .7918/.7951 仅作对照。"
    "权重与启用状态可在本页在线调整（写入 configs/fusion_sources.json，写前备份并记审计），也可手工编辑 "
    "sources[].weight / enabled（我的模型在 user_models[]）。已排除（excluded）来源不可在线启用或调权；"
    "用户自加模型默认权重 0.3、未实测，可启用/停用，仅登记注册状态，不保证推理已跑通。"
)

#: 配置里的 notes 可能夹带本机绝对路径（如 D:/XHHinfo/...），展示前统一打码。
_LOCAL_PATH_RE = re.compile(
    r"(?<![\w:/])[A-Za-z]:[\\/][^\s，,；;。)\u4e00-\u9fff\"'<>]+"
)


def _sanitize_note(text: str) -> str:
    """把 notes 里的本机 Windows 绝对路径替换为占位词（不隐藏相对仓库路径）。"""
    return _LOCAL_PATH_RE.sub("（本机路径）", text or "")


def _fusion_weights_health(item: Dict[str, Any], project_root: Path) -> tuple:
    """返回 (是否至少有一个权重/预测文件存在, 路径数)；没有声明路径时返回 (None, 0)。"""
    paths = item.get("weights_paths")
    if isinstance(paths, str):
        paths = [paths]
    if not isinstance(paths, list):
        return None, 0
    checks = []
    for raw in paths:
        if not isinstance(raw, str) or not raw.strip():
            continue
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = project_root / candidate
        try:
            checks.append(candidate.exists())
        except OSError:
            checks.append(False)
    if not checks:
        return None, 0
    return any(checks), len(checks)


def _fusion_preds_health(item: Dict[str, Any], project_root: Path) -> tuple:
    """Return ``(exists, count)`` for a declared cached-prediction path.

    ``(None, 0)`` means the source does not declare ``preds_path`` at all.
    Relative paths are resolved against the project root (never the CWD).
    """
    raw = item.get("preds_path")
    if not isinstance(raw, str) or not raw.strip():
        return None, 0
    candidate = Path(raw.strip()).expanduser()
    if not candidate.is_absolute():
        candidate = project_root / candidate
    try:
        return candidate.exists(), 1
    except OSError:
        return False, 1


def _local_weights_info(project_root: Path) -> Dict[str, Any]:
    """r864: report local detector weights missing from the package.

    Never raises; checks only the two files the local detection phases load.
    The GUI shows one warning banner from ``warnings`` so users do not think
    local YOLO / chemical-phase detection is running when it was skipped.
    """
    items = []
    missing: list = []
    present: list = []
    for key, rel, label in LOCAL_WEIGHT_FILES:
        try:
            ok = (project_root / rel).is_file()
        except OSError:
            ok = False
        items.append({"key": key, "path": rel, "label": label, "present": ok})
        (present if ok else missing).append(rel)
    warnings: list = []
    if missing:
        yolo_ok = any(item["key"] == "lab_yolo" and item["present"] for item in items)
        chem_ok = any(item["key"] == "chemical_phase" and item["present"] for item in items)
        if not yolo_ok:
            head = "本地权重缺失，已跳过本地 YOLO（仅 VLM）"
            if not chem_ok:
                head += "；化学相检测同样跳过"
        else:
            head = "本地权重缺失，已跳过本地化学相检测（仅 VLM）"
        warnings.append(head + "；缺失：" + "、".join(missing))
    by_key = {item["key"]: item["present"] for item in items}
    return {
        "missing": missing,
        "present": present,
        "items": items,
        "warnings": warnings,
        "local_yolo_available": bool(by_key.get("lab_yolo")),
        "local_chemical_available": bool(by_key.get("chemical_phase")),
    }


def _pending_review_count(findings: Any) -> int:
    """r864: 「待复核」的统一口径 = 会进入复核队列的线索条数。

    Mirrors ``EventStore.list_events(review_queue=True)``: no reviewer yet and
    status not in ``rejected`` / ``resolved``.  The old result card used
    ``summary.needs_human_review`` (an explicit per-finding flag: 1) while the
    duty overview used the review queue (2 because both ``uncertain`` findings
    are queued); the two numbers described different things side by side.
    ``needs_human_review`` keeps its flag meaning; ``summary.pending_review``
    is the queue count shared by the duty overview and the result card.
    """
    if not isinstance(findings, (list, tuple)):
        return 0
    n = 0
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        if str(finding.get("reviewer") or "").strip():
            continue
        status = str(finding.get("status") or "pending").strip().lower()
        if status in {"rejected", "resolved"}:
            continue
        n += 1
    return n


def _fusion_status(item: Dict[str, Any], project_root: Path) -> str:
    """把配置里的状态/权重/测试标记归一到 可用 / 权重缺失 / 未实测 / 在训 四类。"""
    raw = str(item.get("status") or "").strip().lower()
    aliases = {
        "available": "available", "ok": "available", "ready": "available",
        "missing_weights": "missing_weights", "weights_missing": "missing_weights",
        "missing": "missing_weights", "untested": "untested", "unknown": "untested",
        "training": "training", "in_training": "training", "excluded": "excluded",
        "cache_missing": "cache_missing",
    }
    if raw == "excluded" or item.get("excluded") is True:
        return "excluded"
    kind = str(item.get("kind") or "").strip().lower()
    notes = _sanitize_note(str(item.get("notes") or item.get("note") or ""))
    if "在训" in notes or "训练中" in notes or "in training" in notes.lower():
        return "training"
    # r864: configured/prediction-backed sources are only "available" when the
    # files they need are present.  In a clean client these caches are absent,
    # so an API source with a missing preds_path must not look usable.
    if kind == "api":
        preds_ok, _ = _fusion_preds_health(item, project_root)
        if preds_ok is False:
            return "cache_missing"
    if kind == "local_weights" and raw in {"ready", "available", "ok"}:
        weights_ok, _ = _fusion_weights_health(item, project_root)
        preds_ok, _ = _fusion_preds_health(item, project_root)
        declared = (weights_ok is not None) or (preds_ok is not None)
        if declared and not weights_ok and not preds_ok:
            return "missing_weights"
    if raw in aliases:
        return aliases[raw]
    # r855：config 里显式 excluded=true 的条目，即使没有 status 也按已排除处理，
    # 与 bbox_fusion.active_sources() 的 `excluded` 过滤保持一致。
    if item.get("excluded") is True:
        return "excluded"
    name = str(item.get("name") or "").lower()
    if "在训" in notes or "训练中" in notes or "in training" in notes.lower():
        return "training"
    if raw == "pending":
        # fusion-runtime 的 config 用 ready / pending 两态；pending 再按权重与测试标记细分。
        weights_ok, _ = _fusion_weights_health(item, project_root)
        if weights_ok is False:
            return "missing_weights"
        return "untested"
    if name.startswith("ctg2") and item.get("tested") is not True and not item.get("weights_paths"):
        return "training"
    weights_ok, _ = _fusion_weights_health(item, project_root)
    if weights_ok is False:
        return "missing_weights"
    if item.get("source_type") == "user" or item.get("kind") == "user":
        return "available" if item.get("tested") is True else "untested"
    if item.get("tested") is True:
        return "available"
    if weights_ok is None and item.get("local") is True and not item.get("enabled", True):
        return "missing_weights"
    return "untested"


def _fusion_source_view(
    item: Dict[str, Any],
    project_root: Path,
    user_weight: float = 0.3,
    *,
    config_loaded: bool = True,
) -> Dict[str, Any]:
    """规范化一路来源（内置或用户自加），只输出可安全展示的字段（不暴露本机绝对路径）。

    r855 G5：config 可读时，内置来源也可在线开关/调权（写前备份 + 审计）；已排除
    （excluded）来源始终不可在线启用/调权。config 缺失/损坏的静态兜底仍只读。
    """
    name = str(item.get("name") or item.get("id") or "").strip()
    # r838：bbox_fusion.add_user_model 写出的 config 条目可能只有 user_added=true（旧版没有
    # source_type）；同样按「我的模型」展示，避免误标 builtin / can_toggle=false。
    is_user = (
        item.get("source_type") == "user"
        or item.get("kind") == "user"
        or item.get("user_added") is True
    )
    source_type = "user" if is_user else "builtin"
    weights_ok, weights_total = _fusion_weights_health(item, project_root)
    preds_ok, _preds_total = _fusion_preds_health(item, project_root)
    status = _fusion_status(item, project_root)
    preds_declared = preds_ok is not None
    cache_missing = bool(preds_declared and preds_ok is False)
    # r864: separate "configured" from "actually usable by the fusion runtime".
    kind_norm = str(item.get("kind") or "local_weights").strip().lower()
    runtime_available = False
    if status == "available":
        if kind_norm == "api":
            env = item.get("api_key_env") or item.get("requires_env")
            env_ok = not (isinstance(env, str) and env.strip()) or bool(os.environ.get(env.strip()))
            runtime_available = env_ok and not cache_missing
        elif kind_norm == "local_endpoint":
            runtime_available = True
        elif weights_ok is None and preds_ok is None:
            # legacy/static entries without declared paths: trust their status
            runtime_available = True
        else:
            runtime_available = bool(weights_ok) or bool(preds_ok)
    tested = bool(item.get("tested"))
    try:
        ap50 = float(item.get("tested_on_pilot15_ap50")) if item.get("tested_on_pilot15_ap50") is not None else None
    except (TypeError, ValueError):
        ap50 = None
    raw_weight = item.get("weight")
    default_weight = user_weight if is_user else 0.0
    try:
        weight = float(raw_weight) if raw_weight is not None else default_weight
    except (TypeError, ValueError):
        weight = default_weight
    enabled = item.get("enabled", True) is not False
    family = str(item.get("family") or ("user" if is_user else ""))
    label = str(item.get("label") or item.get("display_name") or "")
    if not label:
        label = FUSION_SOURCE_LABELS.get(name) or (f"我的视觉模型 · {item.get('model')}" if item.get("model") else name.replace("_", " "))
    kind = str(item.get("kind") or ("user" if is_user else "local"))
    notes = _sanitize_note(str(item.get("notes") or item.get("note") or ""))
    can_edit = (is_user or config_loaded) and status != "excluded"
    return {
        "name": name,
        "label": label,
        "family": family,
        "family_label": FUSION_FAMILY_LABELS.get(family, family or "其他"),
        "kind": kind,
        "source_type": source_type,
        "origin": str(item.get("origin") or ("user_config" if is_user else "builtin")),
        "weight": round(weight, 4),
        "default_weight": round(default_weight, 4) if is_user else None,
        "enabled": enabled,
        "local": bool(item.get("local", True)),
        "tested": tested,
        "tested_on_pilot15_ap50": ap50,
        "pilot15_exploratory": bool(item.get("pilot15_exploratory", True)),
        "status": status,
        "status_label": FUSION_STATUS_LABELS[status],
        "notes": notes,
        "weights_available": weights_ok,
        "weights_count": weights_total,
        "preds_declared": preds_declared,
        "preds_available": preds_ok,
        "cache_missing": cache_missing,
        "runtime_available": runtime_available,
        "can_toggle": can_edit,
        "can_edit_weight": can_edit,
        "editable": bool(config_loaded),
        "configured_current": bool(item.get("configured_current")),
        "model": str(item.get("model") or ""),
        "provider": str(item.get("provider") or ""),
        "maps_to_builtin": str(item.get("maps_to_builtin") or ""),
    }


def _builtin_for_settings_model(model: str, provider: str) -> str:
    """当前设置的模型若与某路内置来源同源，返回该内置来源名（仅作提醒，不阻止登记）。"""
    low_model = (model or "").lower()
    low_provider = (provider or "").lower()
    if "kimi" in low_model or low_provider == "kimicode":
        return "kimi_vlm"
    if "deepseek" in low_model or low_provider == "commandcode":
        return "deepseek_vlm"
    return ""


def _load_registry_user_models(project_root: Path, user_weight: float = 0.3) -> tuple:
    """从 configs/model_registry.json 读取用户自加模型（只读、可缺省）。

    返回 (user_models, error)。只有 user_added / source=user / origin=user_* 的条目才算
    「我的模型」；内置模型仍在 fusion sources 的 builtin 区展示。
    字段做了容错：registry 缺失/损坏/结构不符都只返回空列表，不影响静态兜底。
    """
    path = project_root / "configs" / "model_registry.json"
    if not path.is_file():
        return [], None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        models = raw.get("models") if isinstance(raw, dict) else raw
        if isinstance(models, dict):
            models = list(models.values())
        if not isinstance(models, list):
            raise ValueError("models 必须是数组或对象")
    except (OSError, ValueError, TypeError) as err:
        return [], f"读取 configs/model_registry.json 失败：{err}"
    out: list = []
    for entry in models:
        if not isinstance(entry, dict):
            continue
        origin = str(entry.get("origin") or "").strip().lower()
        is_user = (
            entry.get("user_added") is True
            or str(entry.get("source") or "").strip().lower() == "user"
            or origin.startswith("user_")
        )
        if not is_user:
            continue
        ref = entry.get("tested_accuracy_ref")
        ref = ref if isinstance(ref, dict) else {}
        tested = bool(ref.get("tested"))
        ap = None
        for key in ("pilot15_container_ap50", "pilot15_ap50", "ap50", "container_ap50"):
            if ref.get(key) is not None:
                try:
                    ap = float(ref[key])
                    break
                except (TypeError, ValueError):
                    continue
        eid = str(entry.get("id") or entry.get("model") or "").strip()
        label = str(entry.get("display_name") or "").strip() or f"我的视觉模型 · {eid or '未命名'}"
        notes = _sanitize_note(str(entry.get("notes") or entry.get("note") or "").strip())
        if not notes:
            notes = (
                f"来自模型注册表（configs/model_registry.json）；{'已实测' if tested else '未实测'}；"
                f"权重 {user_weight:g}；可启用/停用；仅登记注册状态，不保证推理已跑通。"
            )
        raw_weight = entry.get("weight_for_fusion")
        try:
            weight = float(raw_weight) if raw_weight is not None else user_weight
        except (TypeError, ValueError):
            weight = user_weight
        kind = str(entry.get("kind") or "local_weights")
        out.append({
            # r838 G6：registry 源名与运行时（bbox_fusion.load_sources / WBF 归因）一致，直接用 <id>；
            # 否则按页面提示用同名去 configs/fusion_sources.json:user_models 覆盖时，GUI 会出现两行。
            "name": eid or f"user_registry:{len(out)}",
            "label": label,
            "family": "user", "kind": "user", "source_type": "user",
            "origin": "model_registry",
            "weight": weight,
            "enabled": entry.get("enabled", True) is not False,
            "local": kind != "api",
            "tested": tested,
            "tested_on_pilot15_ap50": ap,
            "pilot15_exploratory": True,
            "status": "available" if tested else "untested",
            "model": str(entry.get("model") or ""),
            "provider": str(entry.get("provider") or entry.get("baseURL") or ""),
            "notes": notes,
            "weights_paths": entry.get("weights_paths") if isinstance(entry.get("weights_paths"), list) else [],
            "configured_current": False,
        })
    return out, None


def safe_sample_id(value: Any) -> str:
    """只允许单个文件名校，阻断路径穿越和绝对路径。"""
    text = str(value or "").strip()
    if not re.fullmatch(r"[\w.-]+", text, flags=re.UNICODE) or text in {".", ".."}:
        raise ValueError("非法样本 ID")
    return text


def validate_llm_base_url(value: str) -> str:
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or not host:
        raise ValueError("接口地址必须是完整的 http(s) URL")
    if os.getenv("SAFETY_ALLOW_PRIVATE_LLM") == "1":
        return value
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise ValueError("默认禁止 localhost/链路本地接口；如确需本地模型请设置 SAFETY_ALLOW_PRIVATE_LLM=1")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved):
        raise ValueError("默认禁止私网/链路本地接口；如确需本地模型请设置 SAFETY_ALLOW_PRIVATE_LLM=1")
    return value


def resolve_labels_path(project_root: Path) -> Path | None:
    """在 data/ 下按优先级查找测试集标注文件，找不到返回 None。"""
    for name in LABEL_FILE_CANDIDATES:
        candidate = project_root / "data" / name
        if candidate.exists():
            return candidate
    return None


def _resolve_report_image_source(report: Dict[str, Any], project_root: Path) -> Path | None:
    """报告原图只能来自上传目录，解析后的路径也不能越界。"""
    try:
        source = Path(str(report.get("input_path") or "")).expanduser()
        if not source.is_absolute():
            source = project_root / source
        source = source.resolve()
        uploads_root = (project_root / "reports" / "uploads").resolve()
        if (
            not source.is_relative_to(uploads_root)
            or source.suffix.lower() not in IMAGE_SUFFIXES
            or not source.is_file()
        ):
            return None
    except (OSError, RuntimeError, ValueError):
        return None
    return source


def _resolve_report_frame_source(report_path: Path, frame: Any) -> Path | None:
    """视频帧必须是报告会话 frames 目录解析后的直接子文件。"""
    frame = safe_sample_id(frame)
    try:
        report_dir = report_path.parent.resolve()
        frames_dir = (report_dir / "frames").resolve()
        source = (frames_dir / frame).resolve()
        if (
            frames_dir.parent != report_dir
            or source.parent != frames_dir
            or source.suffix.lower() not in IMAGE_SUFFIXES
            or not source.is_file()
        ):
            return None
    except (OSError, RuntimeError, ValueError):
        return None
    return source


# ---------------------------------------------------------------------------
# 模型网关（r825）：健康探测 / 本地端点发现 / 路由预览的只读接线
# ---------------------------------------------------------------------------

#: 网关快照缓存 TTL（秒）。30–60s：既避免每次开弹窗都发探测，也能让状态较快刷新。
GATEWAY_STATUS_CACHE_TTL = 45.0
#: 单个模型健康检查超时（秒，只 GET /models）；本地端点发现单端口超时（秒）。
GATEWAY_HEALTH_TIMEOUT = 1.5
GATEWAY_DISCOVERY_TIMEOUT = 1.0

_GATEWAY_HEALTH_STATES = ("ok", "needs_key", "unreachable", "missing_weights", "timeout", "error")
_GATEWAY_TERMINAL_LABELS = {
    "rules": "规则兜底 rules",
    "human_review": "人工复核 human_review",
    "local_bbox_fusion": "本地 bbox 多路融合 local_bbox_fusion",
}


def _gateway_env_for_entries(entries: Any, environ: Any = None) -> Dict[str, str]:
    """进程环境变量 + Windows 用户环境变量（HKCU\\Environment）兜底。

    只在进程里取不到注册表 entry 引用的 ``apiKeyEnv`` 时，才按需补读当前用户的
    环境变量（setx 写入后，早于 setx 启动的进程环境里通常还没有）。key 值只在
    内存里传给 ``model_gateway.check_health``，绝不进入响应/日志。
    """
    source = os.environ if environ is None else environ
    env = {str(k): str(v) for k, v in source.items() if isinstance(v, str)}
    if os.name != "nt":
        return env
    wanted = set()
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("apiKeyEnv") or "").strip()
        if name and name not in env:
            wanted.add(name)
    if not wanted:
        return env
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            index = 0
            while wanted:
                try:
                    name, value, _kind = winreg.EnumValue(key, index)
                except OSError:
                    break
                index += 1
                if name in wanted and isinstance(value, str) and value.strip():
                    env[name] = os.path.expandvars(value)
                    wanted.discard(name)
    except (ImportError, OSError):
        pass
    return env


def _scrub_gateway_secrets(value: Any, secrets: Any) -> Any:
    """防御性回显清洗：任何字符串字段里意外出现 key 值都替换为 ***。"""
    secrets = [str(s) for s in (secrets or []) if isinstance(s, str) and len(s) >= 3]
    if not secrets:
        return value
    if isinstance(value, dict):
        return {k: _scrub_gateway_secrets(v, secrets) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_gateway_secrets(v, secrets) for v in value]
    if isinstance(value, str):
        out = value
        for secret in secrets:
            if secret in out:
                out = out.replace(secret, "***")
        return out
    return value


def _gateway_health_view(raw: Any, elapsed_ms: float, at: str) -> Dict[str, Any]:
    """把 check_health 返回归一成白名单字段（不回传 key 值 / 本机绝对路径）。"""
    src = raw if isinstance(raw, dict) else {}
    status = str(src.get("status") or "error").strip().lower()
    detail = str(src.get("detail") or "")
    error_kind = str(src.get("error_kind") or "")
    if status == "unreachable" and (
        "TimeoutError" in detail or "timed out" in detail.lower() or "超时" in detail
    ):
        status = "timeout"
        error_kind = "timeout"
    if status not in ("ok", "needs_key", "unreachable", "missing_weights", "timeout", "error"):
        status = "error"
    if status == "timeout":
        error_kind = "timeout"
    elif status == "error":
        error_kind = "error"
    try:
        latency = float(src.get("latency_ms", elapsed_ms))
    except (TypeError, ValueError):
        latency = float(elapsed_ms)
    view: Dict[str, Any] = {
        "status": status,
        "latency_ms": round(max(0.0, latency), 2),
        "at": str(src.get("at") or at),
    }
    if error_kind in ("timeout", "error"):
        view["error_kind"] = error_kind
    if src.get("http_status") is not None:
        view["http_status"] = src.get("http_status")
    if detail:
        view["detail"] = detail[:240]
    if "key_env" in src:
        view["key_env"] = src.get("key_env") or None
    if "key_configured" in src:
        view["key_configured"] = bool(src.get("key_configured"))
    if isinstance(src.get("endpoint_models"), list):
        view["endpoint_models"] = [str(item) for item in src.get("endpoint_models")[:20]]
    if isinstance(src.get("missing_paths"), list):
        # 只给数量，不回传本机权重路径。
        view["missing_count"] = len(src.get("missing_paths") or [])
    return view


def create_app(project_root: Path | None = None) -> Flask:
    project_root = Path(project_root or PROJECT_ROOT_DEFAULT).resolve()
    app = Flask(__name__, static_folder=None)
    app.config["PROJECT_ROOT"] = str(project_root)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024  # 64 MB

    ui_dir = project_root / "ui"
    sessions_dir = project_root / "reports" / "sessions"
    uploads_dir = project_root / "reports" / "uploads"
    sessions_dir.mkdir(parents=True, exist_ok=True)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    event_store = EventStore(project_root / "reports" / "events.sqlite3")
    event_store.sync_reports(sessions_dir)
    review_loop = HumanReviewLoop(event_store, project_root=project_root)
    app.config["EVENT_DB"] = str(event_store.path)
    app.config["REVIEW_LOOP"] = review_loop
    app.config["PIPELINE_POOL"] = PipelinePool(
        max_size=int(os.getenv("SAFETY_PIPELINE_MAX_SIZE", "4")),
        global_limit=int(os.getenv("SAFETY_PIPELINE_GLOBAL_LIMIT", "2")),
        project_limit=int(os.getenv("SAFETY_PIPELINE_PROJECT_LIMIT", "1")),
        acquire_timeout=float(os.getenv("SAFETY_PIPELINE_ACQUIRE_TIMEOUT", "5")),
        factory=lambda *args, **kwargs: SafetyAnalysisPipeline(*args, **kwargs),
    )

    current_strategy = project_root / "configs" / "strategy_current.json"
    llm_config_path = project_root / "configs" / "llm_config.json"
    prompt_templates_file = project_root / "configs" / "prompt_templates.json"

    allowed_hosts = {
        h.strip().lower()
        for h in os.getenv("SAFETY_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
        if h.strip()
    }

    @app.before_request
    def guard_local_host():
        host = (request.host or "").split(":")[0].lower()
        origin = request.headers.get("Origin")
        origin_host = urlparse(origin).hostname if origin else ""
        if host not in allowed_hosts or (origin_host and origin_host.lower() not in allowed_hosts):
            return jsonify({"ok": False, "error": "Host/Origin 不在允许列表"}), 403

    # ------------------------------------------------------------ 基础页面

    @app.get("/")
    def index():
        return send_from_directory(ui_dir, "index.html")

    @app.get("/<path:filename>")
    def static_files(filename: str):
        return send_from_directory(ui_dir, filename)

    # ------------------------------------------------------------ 风险推演

    @app.post("/api/twin")
    def api_twin():
        """对某次分析结果做示意性风险推演（2D 运动学沙盘）。

        只用于把识别结论讲清楚：不是物理仿真，不能作为预测正确的证据，
        边界写在 twin.json 的 schematic / physics 字段里。
        """
        data = request.get_json(silent=True) or {}
        try:
            sample_id = safe_sample_id(data.get("sample_id"))
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        report_path = _find_report_json(sessions_dir, sample_id, data.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到该样本的报告"}), 404

        report_key = safe_sample_id(data.get("report_id") or sample_id)
        out_dir = project_root / "reports" / "twin" / report_key
        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            import twin

            scene = twin.load_scene_from_report(report_path)
            results = twin.simulate_all(scene)
            cf = twin.counterfactual(scene)
            base = results.get("不干预") or next(iter(results.values()), None)
            if base is None:
                return jsonify({"ok": False, "error": "推演没有生成任何情景"}), 500
            frames = twin.build_frames(scene, base)
            outcome = [twin.build_frames(scene, res)[-1] for res in results.values() if res]
            if not frames or not outcome:
                return jsonify({"ok": False, "error": "推演帧为空"}), 500
            twin.render_animation(frames, out_dir / "twin.gif", fps=10, outcome_frames=outcome)
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"推演失败：{err}"}), 500

        return jsonify({
            "ok": True,
            "sample_id": sample_id,
            "rows": cf.get("rows"),
            "summary": cf.get("summary"),
            "schematic": True,
            "gif": f"/twin/{report_key}/twin.gif",
            "contact_sheet": f"/twin/{report_key}/contact_sheet.png",
            "meta": "2D 示意性推演：非 Blender、非物理仿真、不参与风险判定",
        })

    @app.get("/twin/<sample_id>/<path:filename>")
    def twin_files(sample_id: str, filename: str):
        try:
            sample_id = safe_sample_id(sample_id)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return send_from_directory(project_root / "reports" / "twin" / sample_id, filename)

    # ------------------------------------------------------------ 状态

    @app.get("/api/status")
    def api_status():
        backend = describe_backend(project_root)
        local_weights = _local_weights_info(project_root)
        return jsonify({
            "backend": backend,
            "versions": list_versions(project_root),
            "cases": analyze_cases(project_root),
            "strategy": json.loads(current_strategy.read_text(encoding="utf-8")).get("version"),
            # r864: the clean client skips local YOLO / chemical detection when
            # their weights are absent -- tell the caller instead of silently
            # pretending local models are working.
            "warnings": local_weights["warnings"],
            "local_weights_missing": local_weights["missing"],
            "local_weights": local_weights["items"],
            "local_yolo_available": local_weights["local_yolo_available"],
            "local_chemical_available": local_weights["local_chemical_available"],
        })

    # ------------------------------------------------------------ 模型设置

    MASKED_LLM_API_KEY = "********"

    def _llm_settings():
        return load_llm_settings(project_root)

    def _saved_llm_settings() -> Dict[str, str]:
        """只读 configs/llm_config.json（不叠加环境变量），用于确认旧 Key 的归属。"""
        if not llm_config_path.exists():
            return {}
        try:
            raw = json.loads(llm_config_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return {}
            return validate_llm_settings(raw)
        except (OSError, ValueError, TypeError):
            return {}

    def _placeholder_api_key(data: Dict[str, Any]) -> bool:
        """留空与回显掩码都表示“未重新输入 Key”，不是可提交的新凭据。"""
        return str(data.get("api_key") or "").strip() in ("", MASKED_LLM_API_KEY)

    def _same_base_url(left: str, right: str) -> bool:
        return str(left or "").rstrip("/") == str(right or "").rstrip("/")

    @app.get("/api/settings")
    def api_settings_get():
        settings = _llm_settings()
        return jsonify({"ok": True, "settings": public_llm_settings(settings)})

    @app.post("/api/settings")
    def api_settings_save():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "设置必须是 JSON 对象"}), 400
        try:
            current = _llm_settings()
            saved = _saved_llm_settings()
            saved_key = saved.get("api_key", "")
            placeholder = _placeholder_api_key(data)
            # 掩码/留空只保留 config 里同一 base_url 下的旧 Key：绝不以 env Key 兜底，
            # 也不允许把旧 Key 迁移到新的 base_url。显式新 Key 才允许更换端点。
            settings = validate_llm_settings(data, saved_key if placeholder else "")
            validate_llm_base_url(settings["base_url"])
            if placeholder:
                same_as_current = _same_base_url(settings["base_url"], current["base_url"])
                same_as_saved = bool(saved) and _same_base_url(settings["base_url"], saved["base_url"])
                if not same_as_current:
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                if saved_key and not same_as_saved:
                    # env 生效的 base_url 与旧 Key 保存时的 base_url 不同：
                    # 若沿用旧 Key 落盘，就会把旧 Key 绑定到它从未被授权的端点。
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                if not same_as_saved:
                    # 没有旧 Key 可保留（如仅 env 配置后的首次保存），绝不把 env Key 写入 config。
                    settings["api_key"] = ""
            if settings.get("override_env") and os.getenv("SAFETY_LLM_API_KEY") and placeholder:
                raise ValueError("启用页面覆盖环境变量时必须重新输入 API Key，避免把环境变量中的 Key 复制到配置文件")
            llm_config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = llm_config_path.with_suffix(llm_config_path.suffix + ".tmp")
            tmp_path.write_text(
                json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            if hasattr(os, "chmod"):
                os.chmod(tmp_path, 0o600)
            tmp_path.replace(llm_config_path)
        except (ValueError, OSError) as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        # G3（r855）：把刚保存的视觉模型持久化进 configs/fusion_sources.json:user_models，
        # 让 bbox_fusion.load_sources 真正读到（权重默认 .3、untested、同源内置不重复计权）。
        # 持久化失败不影响设置本身的保存，但把错误显式带回给 GUI。
        try:
            with fusion_lock:
                fusion_user_model = _sync_settings_user_model(
                    settings, actor=str(settings.get("provider") or "模型设置") + " / 模型设置保存"
                )
        except Exception as err:  # noqa: BLE001
            fusion_user_model = {"action": "error", "error": f"{type(err).__name__}: {err}"}
        # 环境变量仍优先；界面明确提示当前实际生效的来源。
        return jsonify({
            "ok": True,
            "settings": public_llm_settings(_llm_settings()),
            "fusion_user_model": fusion_user_model,
        })

    @app.post("/api/settings/test")
    def api_settings_test():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "设置必须是 JSON 对象"}), 400
        settings: Dict[str, Any] = {}
        try:
            current = _llm_settings()
            saved = _saved_llm_settings()
            placeholder = _placeholder_api_key(data)
            if placeholder:
                # 先只校验提交的 base/model 等；留空/掩码不是新 Key，不参与端点变更。
                probe = validate_llm_settings({**data, "api_key": ""})
                validate_llm_base_url(probe["base_url"])
                if not _same_base_url(probe["base_url"], current["base_url"]):
                    if not (current.get("api_key") or saved.get("api_key")):
                        raise ValueError("请先填写 API Key")
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                env_key_active = bool(os.getenv("SAFETY_LLM_API_KEY")) and not bool(current.get("override_env"))
                if (not env_key_active and saved.get("api_key")
                        and current.get("api_key") == saved.get("api_key")
                        and not _same_base_url(current["base_url"], saved["base_url"])):
                    # 只有 env base_url 覆盖、没有 env Key 时，生效配置会把旧保存 Key 带到
                    # 另一个端点；连接测试同样不能借留空/掩码把它发过去。
                    raise ValueError("更换接口地址时必须重新输入 API Key")
                # 同当前生效 base_url：留空/掩码沿用当前生效 Key（无 env/已勾选覆盖时即已保存 Key）。
                settings = validate_llm_settings(data, current["api_key"])
            else:
                settings = validate_llm_settings(data, "")
            validate_llm_base_url(settings["base_url"])
            if not settings["api_key"]:
                raise ValueError("请先填写 API Key")
            payload = json.dumps({
                "model": settings["model"],
                "messages": [{"role": "user", "content": "Reply OK"}],
                "max_tokens": 1,
                "temperature": 0,
            }).encode("utf-8")
            req = urllib.request.Request(
                settings["base_url"].rstrip("/") + "/chat/completions", data=payload,
                headers={"Authorization": f"Bearer {settings['api_key']}",
                         "Content-Type": "application/json"}, method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            if not result.get("choices"):
                raise ValueError("接口已连通，但返回结构中没有 choices")
        except urllib.error.HTTPError as err:
            return jsonify({"ok": False, "error": f"连接失败（HTTP {err.code}），请检查地址、模型和 Key"}), 400
        except (ValueError, OSError, urllib.error.URLError) as err:
            message = str(err)
            if settings.get("api_key"):
                message = message.replace(settings["api_key"], "********")
            return jsonify({"ok": False, "error": f"连接失败：{message}"}), 400
        return jsonify({"ok": True, "message": f"连接成功：{settings['model']}"})

    # ------------------------------------------------------------ 提示词模板（r868：内置预设 + 我的模板）

    @app.get("/api/prompt_templates")
    def api_prompt_templates_list():
        """列出内置 + 用户模板；默认摘要（不含全文），?full=1 返回 text 全文。"""
        full = str(request.args.get("full", "0")).strip().lower() in ("1", "true", "yes", "full")
        try:
            templates = prompt_templates.list_templates(path=prompt_templates_file, full=full)
        except prompt_templates.PromptTemplateError as err:
            return _json_no_store({"ok": False, "error": str(err)}, 400)
        builtin_count = sum(1 for t in templates if t["builtin"])
        return _json_no_store({
            "ok": True,
            "templates": templates,
            "count": len(templates),
            "builtin_count": builtin_count,
            "user_count": len(templates) - builtin_count,
            "full": full,
            "max_text_len": prompt_templates.MAX_TEXT_LEN,
            "max_name_len": prompt_templates.MAX_NAME_LEN,
            "max_user_templates": prompt_templates.MAX_USER_TEMPLATES,
            "tasks": [{"id": key, "label": label} for key, label in prompt_templates.TASK_LABELS.items()],
            # 如实声明边界：模板库只做参考/自定义保存，不自动接管分析流水线提示词。
            "pipeline_wired": False,
            "note": "模板库仅用于参考与自定义保存；分析流水线实际使用的提示词仍由 configs/strategy_current.json 等配置决定，不会因这里的模板而自动切换。",
        })

    @app.post("/api/prompt_templates")
    def api_prompt_templates_save():
        """保存用户自定义模板：name,task,text,provider?,model?,notes?,id?（id 用于更新已有 user_*）。"""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_no_store({"ok": False, "error": "请求体必须是 JSON 对象"}, 400)
        template_id = data.get("id")
        if template_id in (None, ""):
            template_id = None
        try:
            saved = prompt_templates.save_user_template(
                data.get("name"),
                data.get("task"),
                data.get("text"),
                provider=data.get("provider", ""),
                model=data.get("model", ""),
                notes=data.get("notes", ""),
                template_id=template_id,
                path=prompt_templates_file,
            )
        except prompt_templates.TemplateNotFoundError as err:
            return _json_no_store({"ok": False, "error": str(err)}, 404)
        except prompt_templates.PromptTemplateError as err:
            return _json_no_store({"ok": False, "error": str(err)}, 400)
        created = bool(saved.pop("created", False))
        return _json_no_store({
            "ok": True,
            "id": saved["id"],
            "created": created,
            "updated": not created,
            "template": saved,
        })

    @app.delete("/api/prompt_templates/<template_id>")
    def api_prompt_templates_delete(template_id: str):
        """删除用户模板；内置只读（400），不存在 404，非法 id 400。"""
        try:
            removed = prompt_templates.delete_user_template(template_id, path=prompt_templates_file)
        except prompt_templates.TemplateNotFoundError as err:
            return _json_no_store({"ok": False, "error": str(err)}, 404)
        except prompt_templates.PromptTemplateError as err:
            return _json_no_store({"ok": False, "error": str(err)}, 400)
        return _json_no_store({"ok": True, "deleted": template_id, "template": removed})

    @app.post("/api/prompt_templates/<template_id>/copy")
    def api_prompt_templates_copy(template_id: str):
        """复制内置模板 → 我的模板（user_* 副本），默认名「原名（副本）」，不覆盖已有副本。"""
        data = request.get_json(silent=True)
        if data is None:
            data = {}
        if not isinstance(data, dict):
            return _json_no_store({"ok": False, "error": "请求体必须是 JSON 对象"}, 400)
        name = data.get("name")
        if name is not None and not isinstance(name, str):
            return _json_no_store({"ok": False, "error": "name 必须是字符串"}, 400)
        try:
            copied = prompt_templates.copy_builtin_to_user(
                template_id, name=name, path=prompt_templates_file,
            )
        except prompt_templates.TemplateNotFoundError as err:
            return _json_no_store({"ok": False, "error": str(err)}, 404)
        except prompt_templates.PromptTemplateError as err:
            return _json_no_store({"ok": False, "error": str(err)}, 400)
        created = bool(copied.pop("created", False))
        copied_from = copied.pop("copied_from", template_id)
        return _json_no_store({
            "ok": True,
            "id": copied["id"],
            "copied_from": copied_from,
            "created": created,
            "template": copied,
        })

    # ------------------------------------------------------------ AI 透明 / 视觉模型引导

    def _vision_model_overview() -> Dict[str, Any]:
        """当前视觉模型配置状态：只读配置/env，绝不回显 Key。"""
        public = public_llm_settings(_llm_settings())
        model = str(public.get("model") or "").strip()
        has_key = bool(public.get("has_api_key"))
        configured = has_key and bool(model)
        return {
            "configured": configured,
            "label": f"已检测到：{model} ✓" if configured else "未检测到视觉模型",
            "model": model,
            "configured_model": model if configured else "",
            "provider": public.get("provider") or "",
            "base_url": public.get("base_url") or "",
            "has_api_key": has_key,
            "key_source": public.get("key_source") or "config",
            "override_env": bool(public.get("override_env")),
            "detection": (
                "已填写 API Key 且模型名非空即视为已配置（不显示 Key）。是否真支持图片输入，请点“测试连接”并用带图样例确认。"
                if configured else
                "未填写 API Key。仅靠内置 YOLO 容易漏检、误报并受跨场景域差影响，请按接入指引配置带视觉识图能力的大模型。"
            ),
            "recommendations": [
                {
                    "name": "Kimi K3.1 Pro",
                    "provider": "kimicode",
                    "base_url": "https://api.kimi.com/coding/v1",
                    "model": "k3.1-pro",
                    "image_format": "data_uri",
                    "note": "「模型设置」已内置该预设；全帧带图请求较慢，建议低比例复核或离线精标。",
                },
                {
                    "name": "CommandCode DeepSeek V4.1 Flash",
                    "provider": "commandcode",
                    "base_url": "https://api.commandcode.ai/provider/v1",
                    "model": "deepseek/deepseek-v4.1-flash",
                    "image_format": "data_uri",
                    "note": "CommandCode 的 DeepSeek 模型；短风险提示更快，适合作为在线主路候选。",
                },
            ],
        }

    @app.get("/api/ai_overview")
    def api_ai_overview():
        """只读「AI 透明 / 能力与边界」快照；数字口径为探索性，不代表验收通过。"""
        payload = dict(AI_OVERVIEW_STATIC)
        local_weights = _local_weights_info(project_root)
        payload.update({
            "ok": True,
            "exploratory": True,
            "independent_acceptance": False,
            "vision_model": _vision_model_overview(),
            "warnings": local_weights["warnings"],
            "local_weights_missing": local_weights["missing"],
            "local_weights": local_weights["items"],
            "local_yolo_available": local_weights["local_yolo_available"],
            "local_chemical_available": local_weights["local_chemical_available"],
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        })
        resp = jsonify(payload)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------ 识别准确率 / 本地多路融合来源

    fusion_config_path = project_root / "configs" / "fusion_sources.json"
    model_registry_path = project_root / "configs" / "model_registry.json"
    fusion_backup_path = fusion_config_path.with_suffix(fusion_config_path.suffix + ".bak")
    model_registry_backup_path = model_registry_path.with_suffix(model_registry_path.suffix + ".bak")
    fusion_backups_dir = project_root / "configs" / "backups"
    fusion_audit_path = project_root / "configs" / "fusion_sources_audit.jsonl"
    fusion_last_edit_path = fusion_backups_dir / "last_edit.json"
    fusion_lock = threading.RLock()

    def _fus_rel(path: Path) -> str:
        try:
            return path.relative_to(project_root).as_posix()
        except ValueError:
            return str(path)

    def _fusion_audit(
        action: str,
        source: str,
        before: Any,
        after: Any,
        *,
        actor: str = "local-gui",
        **extra: Any,
    ) -> str | None:
        """追加一行 JSONL 审计（不记录 API Key；写失败不阻断本地配置保存，返回错误文本）。"""
        entry: Dict[str, Any] = {
            "at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "action": action,
            "source": source,
            "before": before,
            "after": after,
            "actor": (actor or "local-gui")[:80],
        }
        entry.update(extra)
        try:
            fusion_audit_path.parent.mkdir(parents=True, exist_ok=True)
            with fusion_audit_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            return None
        except OSError as err:
            return f"{type(err).__name__}: {err}"

    def _fusion_backup_file(path: Path, backup_path: Path, prefix: str) -> tuple:
        """写前备份：固定 .bak（最近一次写前快照）+ configs/backups/ 时间戳副本。"""
        if not path.is_file():
            return "", ""
        previous = path.read_bytes()
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_bak = backup_path.with_name(backup_path.name + ".tmp")
        tmp_bak.write_bytes(previous)
        os.replace(tmp_bak, backup_path)
        fusion_backups_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")
        copy_path = fusion_backups_dir / f"{prefix}_{stamp}.json"
        copy_path.write_bytes(previous)
        copies = sorted(fusion_backups_dir.glob(f"{prefix}_*.json"))
        for old in copies[:-20]:
            try:
                old.unlink()
            except OSError:
                pass
        return _fus_rel(backup_path), _fus_rel(copy_path)

    def _fusion_write_config(raw: Dict[str, Any]) -> Dict[str, str]:
        """写前备份 + 原子写 configs/fusion_sources.json；调用方持 fusion_lock。"""
        backup, backup_copy = _fusion_backup_file(
            fusion_config_path, fusion_backup_path, "fusion_sources"
        )
        now = datetime.now().astimezone()
        out = dict(raw)
        out.setdefault("schema_version", 1)
        out["updated_at"] = now.isoformat(timespec="seconds")
        if not isinstance(out.get("sources"), list):
            out["sources"] = []
        if not isinstance(out.get("user_models"), list):
            out["user_models"] = []
        fusion_config_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = fusion_config_path.with_name(fusion_config_path.name + ".tmp")
        tmp.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, fusion_config_path)
        return {"backup": backup, "backup_copy": backup_copy}

    def _fusion_load_for_write(*, auto_init: bool = False) -> tuple:
        """读取待写 config。缺失/损坏时默认拒绝（409 语义）；G3 可用静态兜底初始化。"""
        if not fusion_config_path.is_file():
            if not auto_init:
                return None, (
                    "configs/fusion_sources.json 不存在（当前为静态兜底），无法在线编辑；"
                    "请先恢复/初始化 config 后再试。"
                )
            raw = json.loads(json.dumps(FUSION_SOURCES_FALLBACK, ensure_ascii=False))
            raw["schema_version"] = 1
            raw.pop("schema", None)
            return raw, None
        try:
            raw = json.loads(fusion_config_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                raw = {"sources": raw}
            if not isinstance(raw, dict):
                raise ValueError("顶层必须是对象或数组")
        except (OSError, ValueError, TypeError) as err:
            return None, f"configs/fusion_sources.json 无法读取，未做任何修改：{err}"
        if not isinstance(raw.get("sources"), list):
            raw["sources"] = []
        if not isinstance(raw.get("user_models"), list):
            raw["user_models"] = []
        return raw, None

    def _fusion_read_registry() -> tuple:
        if not model_registry_path.is_file():
            return None, None
        try:
            reg = json.loads(model_registry_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as err:
            return None, f"读取 configs/model_registry.json 失败：{err}"
        return reg, None

    def _registry_models_list(reg: Any) -> list | None:
        if isinstance(reg, list):
            return reg
        if isinstance(reg, dict) and isinstance(reg.get("models"), list):
            return reg["models"]
        return None

    def _fusion_find_target(raw: Dict[str, Any], name: str) -> Dict[str, Any] | None:
        """按 API 展示名定位来源：config sources → config user_models → registry 用户条目。"""
        norm = name[len("user_registry:"):] if name.lower().startswith("user_registry:") else name
        for i, item in enumerate(raw.get("sources", [])):
            if isinstance(item, dict) and str(item.get("name") or "") == name:
                return {"where": "config_sources", "index": i, "entry": item}
        for i, item in enumerate(raw.get("user_models", [])):
            if isinstance(item, dict) and str(item.get("name") or item.get("id") or "") in (name, norm):
                return {"where": "config_user_models", "index": i, "entry": item}
        reg, _err = _fusion_read_registry()
        models = _registry_models_list(reg)
        if models is not None:
            for i, item in enumerate(models):
                if not isinstance(item, dict):
                    continue
                if str(item.get("id") or "") != norm:
                    continue
                is_user = (
                    item.get("user_added") is True
                    or str(item.get("source") or "").strip().lower() == "user"
                    or str(item.get("origin") or "").strip().lower().startswith("user_")
                )
                if not is_user:
                    continue
                return {
                    "where": "model_registry", "index": i, "entry": item,
                    "registry": reg, "models": models,
                }
        return None

    def _fusion_last_edit() -> Dict[str, Any] | None:
        """最近一次在线改动 + 可回滚历史栈（用于 UI 显示与多步回滚）。

        history 每项都是某次改动前的写前备份；回滚从栈顶依次弹栈，因此连续点
        「回滚上次改动」会逐步撤销更早的改动。指针存在但历史已清空时返回 None，
        不再回退到 .bak（否则“回滚”会变成重做）。
        """
        if fusion_last_edit_path.is_file():
            try:
                meta = json.loads(fusion_last_edit_path.read_text(encoding="utf-8"))
                if isinstance(meta, dict):
                    history = meta.get("history")
                    if not isinstance(history, list):
                        bp = meta.get("backup")
                        history = [bp] if isinstance(bp, str) and bp else []
                    valid = [
                        h for h in history
                        if isinstance(h, str) and h and (project_root / h).is_file()
                    ]
                    if valid:
                        meta["history"] = valid
                        meta["backup"] = valid[-1]
                        return meta
                    return None
            except (OSError, ValueError, TypeError):
                pass
        if fusion_backup_path.is_file():
            return {
                "target": "fusion_sources",
                "backup": "configs/fusion_sources.json.bak",
                "history": ["configs/fusion_sources.json.bak"],
                "at": "",
                "action": "",
                "source": "",
            }
        return None

    def _fusion_record_last_edit(
        meta: Dict[str, Any], *, history: list | None = None
    ) -> None:
        """记录最近改动；默认把 meta['backup_copy'] 压入回滚历史栈。"""
        prev = None
        if fusion_last_edit_path.is_file():
            try:
                prev = json.loads(fusion_last_edit_path.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                prev = None
        if history is None:
            hist: list = []
            if isinstance(prev, dict) and prev.get("target") == meta.get("target"):
                old = prev.get("history")
                if isinstance(old, list):
                    hist = [h for h in old if isinstance(h, str) and h and (project_root / h).is_file()]
                elif isinstance(prev.get("backup"), str) and prev.get("backup") and (project_root / prev["backup"]).is_file():
                    hist = [prev["backup"]]
            copy = meta.get("backup_copy")
            if isinstance(copy, str) and copy and (project_root / copy).is_file():
                hist.append(copy)
            hist = hist[-30:]
        else:
            hist = [h for h in history if isinstance(h, str) and h and (project_root / h).is_file()]
        out = dict(meta)
        out.pop("backup_copy", None)
        out["history"] = hist
        out["backup"] = hist[-1] if hist else ""
        try:
            fusion_backups_dir.mkdir(parents=True, exist_ok=True)
            tmp = fusion_last_edit_path.with_name(fusion_last_edit_path.name + ".tmp")
            tmp.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, fusion_last_edit_path)
        except OSError:
            pass

    def _settings_model_name(provider: str, model: str) -> str:
        return f"user_model:{provider}:{model}".lower()

    def _settings_model_registrable(settings: Dict[str, Any]) -> bool:
        """与 GET 的 settings_added 对齐：有 Key，或模型不是默认 gpt-4o-mini。"""
        model = str(settings.get("model") or "").strip()
        if not model:
            return False
        return bool(settings.get("api_key")) or model != "gpt-4o-mini"

    def _sync_settings_user_model(
        settings: Dict[str, Any],
        *,
        enabled: bool | None = None,
        weight: float | None = None,
        actor: str = "模型设置保存",
    ) -> Dict[str, Any]:
        """G3（r855）：把「模型设置」保存的视觉模型持久化为 user_models[] 条目。

        - 写到 configs/fusion_sources.json:user_models（bbox_fusion.add_user_model），
          权重默认 .3、tested=false、status=untested，bbox_fusion.load_sources 可直接读到；
        - 同 name / 同 model / registry 已有用户条目时不再新增（原地更新 settings 来源条目）；
        - 与内置来源同源（kimi/deepseek 等）时默认 enabled=false，避免与内置源重复计权。
        """
        provider = str(settings.get("provider") or "custom").strip() or "custom"
        model = str(settings.get("model") or "").strip()
        if not model:
            return {"action": "skipped", "reason": "empty-model"}
        if not _settings_model_registrable(settings):
            return {"action": "skipped", "reason": "default-model-without-key"}
        name = _settings_model_name(provider, model)
        low_model = model.lower()
        raw, err = _fusion_load_for_write(auto_init=True)
        if raw is None:
            return {"action": "error", "error": err}
        # 缺 config 时先用静态兜底落盘（保留 8 路内置来源），再交给 add_user_model 追加。
        if not fusion_config_path.is_file():
            try:
                _fusion_write_config(raw)
            except OSError as err:
                return {"action": "error", "error": f"{type(err).__name__}: {err}"}
        try:
            user_weight = float((raw.get("defaults") or {}).get("user_model_weight", 0.3))
        except (TypeError, ValueError):
            user_weight = 0.3

        match = None
        for e in raw.get("user_models", []):
            if not isinstance(e, dict):
                continue
            en = str(e.get("name") or e.get("id") or "")
            em = str(e.get("model") or "").strip().lower()
            el = str(e.get("label") or e.get("display_name") or "").lower()
            if en.lower() == name or (em and em == low_model) or low_model in en.lower() or low_model in el:
                match = e
                break
        if match is not None and str(match.get("origin") or "") != "settings":
            return {"action": "kept", "name": str(match.get("name") or ""), "reason": "existing_user_entry"}
        registry_user_raw, _registry_error = _load_registry_user_models(project_root, user_weight)
        for item in registry_user_raw:
            iname = str(item.get("name") or "").strip().lower()
            imodel = str(item.get("model") or "").strip().lower()
            if (imodel and imodel == low_model) or (iname and (iname == name or low_model in iname)):
                return {"action": "kept", "name": str(item.get("name") or ""), "reason": "existing_registry_entry"}

        builtin_hint = _builtin_for_settings_model(model, provider)
        existing_weight = None
        existing_enabled = None
        existing_label = None
        existing_notes = None
        if match is not None:
            try:
                existing_weight = float(match.get("weight")) if match.get("weight") is not None else None
            except (TypeError, ValueError):
                existing_weight = None
            existing_enabled = match.get("enabled", True) is not False
            existing_label = str(match.get("label") or "").strip() or None
            existing_notes = str(match.get("notes") or "").strip() or None
        eff_weight = float(weight) if weight is not None else (
            existing_weight if existing_weight is not None else user_weight
        )
        if enabled is not None:
            eff_enabled = bool(enabled)
        elif existing_enabled is not None:
            eff_enabled = existing_enabled
        else:
            eff_enabled = not bool(builtin_hint)
        base_url = str(settings.get("base_url") or "").strip()
        note = existing_notes or (
            f"来自「模型设置」保存的视觉模型（provider：{provider}；接口：{base_url or '未填'}）；"
            f"权重 {eff_weight:g}、未实测；已持久化到 configs/fusion_sources.json:user_models，"
            "bbox_fusion.load_sources 可读并会进入融合运行时；仅登记与加权，不保证推理已跑通。"
        )
        if builtin_hint and "同源" not in note:
            builtin_label = FUSION_SOURCE_LABELS.get(builtin_hint, builtin_hint)
            note += (
                f" 与内置来源 {builtin_hint}（{builtin_label}）同源，"
                + ("默认停用，避免重复计权（内置源已承载）；如要改用设置模型，请先停用该内置来源再启用本行。"
                   if not eff_enabled else
                   "当前已启用：请确认内置同源来源已停用，避免重复计权。")
            )
        try:
            snapshot = _fusion_backup_file(
                fusion_config_path, fusion_backup_path, "fusion_sources"
            )
            entry = bbox_fusion.add_user_model(
                name,
                weight=eff_weight,
                enabled=eff_enabled,
                tested=False,
                label=existing_label or f"我的视觉模型 · {model}",
                family="user",
                kind="api",
                notes=note,
                config_path=fusion_config_path,
                origin="settings",
                model=model,
                provider=provider,
                maps_to_builtin=builtin_hint,
                base_url=base_url,
            )
        except (OSError, ValueError, TypeError) as err:
            return {"action": "error", "error": f"{type(err).__name__}: {err}"}

        # 换模型后：旧「模型设置」来源条目自动停用，避免旧模型继续在 runtime 计权。
        stale: list = []
        raw2, _err2 = _fusion_load_for_write(auto_init=False)
        if raw2 is not None:
            for e in raw2.get("user_models", []):
                if not isinstance(e, dict):
                    continue
                if (
                    str(e.get("origin") or "") == "settings"
                    and str(e.get("name") or "") != name
                    and e.get("enabled", True) is not False
                ):
                    e["enabled"] = False
                    e["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
                    stale.append(str(e.get("name") or ""))
            if stale:
                try:
                    _fusion_write_config(raw2)
                except OSError:
                    pass
        action = "updated" if match is not None else "added"
        audit_err = _fusion_audit(
            "settings_user_model_" + action,
            name,
            {"exists": match is not None, "enabled": existing_enabled, "weight": existing_weight},
            {
                "enabled": eff_enabled, "weight": eff_weight, "model": model,
                "provider": provider, "builtin_mapped": builtin_hint, "stale_disabled": stale,
            },
            actor=actor,
            where="config_user_models",
            backup=snapshot[0],
        )
        _fusion_record_last_edit({
            "target": "fusion_sources",
            "source": name,
            "action": "settings_user_model_" + action,
            "actor": (actor or "local-gui")[:80],
            "backup": snapshot[0] or "configs/fusion_sources.json.bak",
            "backup_copy": snapshot[1],
            "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        })
        return {
            "action": action, "name": entry.get("name", name), "enabled": eff_enabled,
            "weight": eff_weight, "builtin_mapped": builtin_hint,
            "stale_disabled": stale, "backup": snapshot[0], "audit_error": audit_err,
        }

    def _fusion_sources_payload() -> Dict[str, Any]:
        """只读多路来源：优先读 configs/fusion_sources.json，缺失/损坏时回退静态数据；
        再把「模型设置」里的 provider/模型登记为「我的模型」（未实测，默认权重 0.3）。"""
        config_error = None
        loaded: Dict[str, Any] | None = None
        if fusion_config_path.is_file():
            try:
                raw = json.loads(fusion_config_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    raw = {"sources": raw}
                if not isinstance(raw, dict):
                    raise ValueError("顶层必须是对象或数组")
                loaded = raw
            except (OSError, ValueError, TypeError) as err:
                config_error = f"读取 configs/fusion_sources.json 失败，已回退静态数据：{err}"
        base = loaded if loaded is not None else FUSION_SOURCES_FALLBACK
        defaults: Dict[str, Any] = dict(FUSION_SOURCES_FALLBACK["defaults"])
        if isinstance(base.get("defaults"), dict):
            defaults.update({
                k: v for k, v in base["defaults"].items()
                if isinstance(v, (str, int, float, bool)) or v is None
            })
        try:
            user_weight = float(defaults.get("user_model_weight", 0.3))
        except (TypeError, ValueError):
            user_weight = 0.3

        raw_sources = base.get("sources")
        raw_sources = [x for x in raw_sources if isinstance(x, dict)] if isinstance(raw_sources, list) else []
        raw_user = base.get("user_models")
        raw_user = [x for x in raw_user if isinstance(x, dict)] if isinstance(raw_user, list) else []

        builtin_raw = [x for x in raw_sources if x.get("source_type") != "user" and x.get("kind") != "user"]
        config_user_raw = list(raw_user)
        seen_user_names = {str(x.get("name") or "") for x in config_user_raw}
        for x in raw_sources:
            if x.get("source_type") == "user" or x.get("kind") == "user":
                nm = str(x.get("name") or "")
                if nm not in seen_user_names:
                    config_user_raw.append(x)
                    seen_user_names.add(nm)

        # 再并入 configs/model_registry.json 里的用户自加模型（若模型网关已生成）。
        registry_error = None
        registry_user_raw, registry_error = _load_registry_user_models(project_root, user_weight)

        def _norm_user_name(value: Any) -> str:
            """r838 G6：registry 旧展示名 user_registry:<id> 与运行时 <id> 视为同一个源。"""
            text = str(value or "").strip().lower()
            prefix = "user_registry:"
            return text[len(prefix):] if text.startswith(prefix) else text

        existing_names = {_norm_user_name(x.get("name")) for x in config_user_raw}
        existing_models = {
            str(x.get("model") or "").strip().lower()
            for x in config_user_raw if x.get("model")
        }
        for item in registry_user_raw:
            nm = _norm_user_name(item.get("name"))
            mm = str(item.get("model") or "").strip().lower()
            if nm in existing_names or (mm and mm in existing_models):
                continue
            config_user_raw.append(item)
            existing_names.add(nm)
            if mm:
                existing_models.add(mm)

        # 设置里的 provider/模型 → 我的模型（未实测、默认权重 0.3），自动进入多路来源。
        public = public_llm_settings(_llm_settings())
        settings_model = str(public.get("model") or "").strip()
        settings_provider = str(public.get("provider") or "").strip() or "custom"
        settings_has_key = bool(public.get("has_api_key"))
        saved_model = ""
        if llm_config_path.is_file():
            try:
                saved_model = str(_saved_llm_settings().get("model") or "").strip()
            except (OSError, ValueError, TypeError):
                saved_model = ""
        settings_added = bool(settings_model) and (
            settings_has_key or (bool(saved_model) and saved_model != "gpt-4o-mini")
        )
        if settings_added:
            target_name = f"user_model:{settings_provider}:{settings_model}".lower()
            low_model = settings_model.lower()
            matched = None
            for entry in config_user_raw:
                if (
                    str(entry.get("model") or "").strip().lower() == low_model
                    or str(entry.get("name") or "").strip().lower() == target_name
                    or low_model in str(entry.get("name") or "").lower()
                    or low_model in str(entry.get("label") or "").lower()
                    or low_model in str(entry.get("display_name") or "").lower()
                ):
                    matched = entry
                    break
            if matched is not None:
                matched["configured_current"] = True
                matched.setdefault("provider", settings_provider)
                matched.setdefault("model", settings_model)
            else:
                builtin_hint = _builtin_for_settings_model(settings_model, settings_provider)
                note = (
                    f"来自「模型设置」的当前视觉模型（provider：{settings_provider}）；未实测；默认权重 {user_weight:g}；"
                    "可启用/停用（configs/fusion_sources.json → user_models）；保存设置后会持久化并进入 bbox_fusion.load_sources 融合运行时。"
                    "仅登记注册状态，不保证推理已跑通。"
                )
                if not settings_has_key:
                    note += " 尚未填写 API Key。"
                if builtin_hint:
                    builtin_hint_label = FUSION_SOURCE_LABELS.get(builtin_hint, builtin_hint)
                    note += (
                        f" 与内置来源 {builtin_hint}（{builtin_hint_label}）同源，默认停用，"
                        "避免重复计权（内置源已承载）；如需改用设置模型，请先停用内置同源来源。"
                    )
                config_user_raw.append({
                    "name": f"user_model:{settings_provider}:{settings_model}",
                    "label": f"我的视觉模型 · {settings_model}",
                    "family": "user", "kind": "user",
                    "weight": user_weight, "enabled": not bool(builtin_hint), "local": True, "tested": False,
                    "tested_on_pilot15_ap50": None, "pilot15_exploratory": True,
                    "source_type": "user", "origin": "settings",
                    "model": settings_model, "provider": settings_provider,
                    "configured_current": True,
                    "maps_to_builtin": builtin_hint,
                    "notes": note,
                })

        config_loaded = loaded is not None
        builtin_views = [
            _fusion_source_view(item, project_root, user_weight, config_loaded=config_loaded)
            for item in builtin_raw
        ]
        user_views = [
            _fusion_source_view(item, project_root, user_weight, config_loaded=config_loaded)
            for item in config_user_raw
        ]
        # 同源内置来源也标出“当前设置”：设置模型与内置同源时默认不另起一路，而是由内置源承载。
        if settings_added:
            builtin_hint = _builtin_for_settings_model(settings_model, settings_provider)
            if builtin_hint:
                for view in builtin_views:
                    if view["name"] == builtin_hint:
                        view["configured_current"] = True
                        break
        sources = builtin_views + user_views

        params = []
        if defaults.get("iou_thr") is not None:
            params.append({"label": "IoU 阈值", "value": str(defaults["iou_thr"])})
        if defaults.get("conf_thr") is not None:
            params.append({"label": "置信度阈值", "value": str(defaults["conf_thr"])})
        if defaults.get("count_norm") is not None:
            params.append({"label": "框数归一", "value": "开" if defaults["count_norm"] else "关"})
        if defaults.get("conf_type") is not None:
            params.append({"label": "置信度聚合", "value": str(defaults["conf_type"])})
        if defaults.get("max_det") is not None:
            params.append({"label": "最大框数", "value": str(defaults["max_det"])})

        # fusion-runtime 的 exploratory_pilot15：只读展示同一 pilot 的探索性融合结果，
        # 必须带“in-sample / 非独立验收”边界，不能当成验收准确率。
        exploratory_raw = base.get("exploratory_pilot15")
        exploratory_view = None
        if isinstance(exploratory_raw, dict):
            def _safe_float(value):
                try:
                    return float(value) if value is not None else None
                except (TypeError, ValueError):
                    return None

            def _safe_int(value):
                try:
                    return int(value) if value is not None else None
                except (TypeError, ValueError):
                    return None

            base_pair = exploratory_raw.get("base_pair_best")
            cfg_default = exploratory_raw.get("config_default")
            cfg_default = cfg_default if isinstance(cfg_default, dict) else {}
            search_best = exploratory_raw.get("search_best_recipe")
            search_best = search_best if isinstance(search_best, dict) else {}
            no_kimi = exploratory_raw.get("no_kimi_anchors")
            no_kimi = no_kimi if isinstance(no_kimi, dict) else {}
            loo = exploratory_raw.get("loo")
            if not isinstance(loo, dict) or not loo:
                loo = search_best.get("loo")
            loo = loo if isinstance(loo, dict) else {}
            kimi_loo = loo.get("kimi")
            kimi_loo = kimi_loo if isinstance(kimi_loo, dict) else {}
            recipe_sources = cfg_default.get("sources")
            if not isinstance(recipe_sources, list):
                recipe_sources = search_best.get("sources")
            recipe_sources = [str(x) for x in recipe_sources] if isinstance(recipe_sources, list) else []
            kimi_loo_delta = kimi_loo.get("delta_ap50")
            if kimi_loo_delta is None:
                kimi_loo_delta = exploratory_raw.get("kimi_loo_delta_ap50")
            if kimi_loo_delta is None:
                kimi_loo_delta = search_best.get("kimi_loo_delta_ap50")
            gain_vs_no_kimi = exploratory_raw.get("gain_vs_no_kimi_config_default")
            if gain_vs_no_kimi is None:
                gain_vs_no_kimi = search_best.get("gain_vs_no_kimi_config_default")
            includes_kimi = "kimi_vlm" in recipe_sources or kimi_loo_delta is not None
            exploratory_view = {
                "config_default_ap50": _safe_float(exploratory_raw.get("config_default_ap50")),
                "search_best_ap50": _safe_float(exploratory_raw.get("search_best_ap50")),
                "base_pair_best_ap50": _safe_float(base_pair.get("ap50")) if isinstance(base_pair, dict) else None,
                "config_default_tp": _safe_int(cfg_default.get("tp")),
                "config_default_gt": _safe_int(cfg_default.get("gt")),
                "config_default_preds": _safe_int(cfg_default.get("preds")),
                "search_best_tp": _safe_int(search_best.get("tp")),
                "search_best_preds": _safe_int(search_best.get("preds")),
                "recipe_sources": recipe_sources,
                "includes_kimi": includes_kimi,
                "kimi_authorized": includes_kimi,
                "no_kimi_config_default_ap50": _safe_float(no_kimi.get("config_default_ap50")),
                "no_kimi_search_best_ap50": _safe_float(no_kimi.get("search_best_ap50")),
                "kimi_loo_ap50": _safe_float(kimi_loo.get("ap50_without")),
                "kimi_loo_delta_ap50": _safe_float(kimi_loo_delta),
                "gain_vs_no_kimi_config_default": _safe_float(gain_vs_no_kimi),
                "protocol": _sanitize_note(str(exploratory_raw.get("protocol") or "")),
                "note": _sanitize_note(str(exploratory_raw.get("note") or "")),
                "update_r838": (
                    "r837 已补齐 56 张 Kimi 票并完成 56 含 Kimi 融合搜索（AP50 .4674，TP 255/439，"
                    "in-sample 探索性、AI GT 未经用户确认）；config 的 note/description 中"
                    "“未做 56 含 Kimi 融合”为 r836 时点描述，最新 56 数字以 /api/model_accuracy 为准。"
                ),
            }

        last_edit = _fusion_last_edit()
        last_edit_view = None
        if last_edit is not None:
            last_edit_view = {
                "target": str(last_edit.get("target") or "fusion_sources"),
                "action": str(last_edit.get("action") or ""),
                "source": str(last_edit.get("source") or ""),
                "at": str(last_edit.get("at") or ""),
                "backup": str(last_edit.get("backup") or ""),
            }
        editable_reason = ""
        if not config_loaded:
            editable_reason = (
                "configs/fusion_sources.json 不可读（当前为静态兜底），仅可浏览；"
                "恢复 config 后才能在线开关/调权。"
            )
        # r864: a clean client has no cached predictions.  Keep the configured
        # source list intact but say clearly which enabled sources cannot run
        # until predictions are generated (or weights/preds are copied in).
        cache_missing_names = [item["name"] for item in sources if item.get("cache_missing")]
        cache_missing_enabled = [
            item["name"] for item in sources
            if item.get("cache_missing") and item.get("enabled")
        ]
        runtime_available_count = sum(1 for item in sources if item.get("runtime_available"))
        fusion_warnings: list = []
        if cache_missing_enabled:
            fusion_warnings.append(
                "缓存缺失·需先跑预测：" + "、".join(cache_missing_enabled)
                + "（已启用但 preds_path 文件不存在，当前不能作为融合来源使用）"
            )
        missing_local_names = [
            item["name"] for item in sources
            if item.get("status") == "missing_weights" and item.get("enabled")
        ]
        if missing_local_names:
            fusion_warnings.append(
                "本地权重缺失，已跳过：" + "、".join(missing_local_names)
            )
        return {
            "ok": True,
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "exploratory": True,
            "independent_acceptance": False,
            "disclaimer": (
                "融合来源与权重为工程默认/探索性配置，未独立验收；Kimi Code 已获授权纳入融合（当前 config 默认启用 kimi_vlm）；"
                "「我的模型」默认未实测（权重 0.3）；保存视觉模型后会持久化到 user_models 并进入融合运行时，"
                "但不代表已实测或验收通过，也不保证推理已跑通。"
            ),
            "config_source": "configs/fusion_sources.json" if loaded is not None else "static-fallback",
            "config_present": fusion_config_path.is_file(),
            "config_error": config_error,
            "registry_source": "configs/model_registry.json" if model_registry_path.is_file() else "absent",
            "registry_present": model_registry_path.is_file(),
            "registry_error": registry_error,
            "schema": str(base.get("schema") or base.get("schema_version") or ""),
            "description": str(base.get("description") or FUSION_SOURCES_FALLBACK["description"]),
            "updated_at": str(base.get("updated_at") or ""),
            "defaults": defaults,
            "method": str(defaults.get("method") or "wbf"),
            "method_label": "WBF（加权框融合）/ union-NMS",
            "method_note": FUSION_METHOD_NOTE,
            "params": params,
            "user_model_weight": user_weight,
            "exploratory_pilot15": exploratory_view,
            "kimi_in_default_fusion": bool(exploratory_view and exploratory_view.get("includes_kimi")),
            "builtin_sources": builtin_views,
            "user_models": user_views,
            "sources": sources,
            "counts": {
                "total": len(sources),
                "builtin": len(builtin_views),
                "user": len(user_views),
                "enabled": sum(1 for item in sources if item["enabled"]),
            },
            "cache_missing_sources": cache_missing_names,
            "runtime_available_count": runtime_available_count,
            "warnings": fusion_warnings,
            "weights_editable": bool(config_loaded),
            "editable_reason": editable_reason,
            "backup_available": last_edit is not None,
            "last_edit": last_edit_view,
            "audit_log": "configs/fusion_sources_audit.jsonl",
        }

    @app.get("/api/model_accuracy")
    def api_model_accuracy():
        """只读「识别准确率（参考）」表；全部为内部实测，仅供参考、非验收。"""
        payload = dict(MODEL_ACCURACY_STATIC)
        payload.update({
            "ok": True,
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        })
        resp = jsonify(payload)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/fusion_sources")
    def api_fusion_sources():
        """「本地多路融合 / 我的模型」来源；读 configs/fusion_sources.json（可缺省回退）。"""
        resp = jsonify(_fusion_sources_payload())
        resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------ G5：在线开关 / 权重 / 回滚（r855）
    # 只改本地 configs/fusion_sources.json（或 registry 用户条目的 enabled/weight_for_fusion），
    # 写前备份（.bak + 时间戳副本）→ 原子写 → 审计 JSONL；已排除（excluded）来源拒绝在线修改。

    def _fusion_parse_enabled(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        if isinstance(value, str) and value.strip().lower() in ("true", "1", "on", "yes", "false", "0", "off", "no"):
            return value.strip().lower() in ("true", "1", "on", "yes")
        raise ValueError("enabled 必须是布尔值 true/false")

    def _fusion_parse_weight(value: Any) -> float:
        if isinstance(value, bool) or value is None:
            raise ValueError("weight 必须是 0–10 的数字")
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            raise ValueError("weight 必须是 0–10 的数字") from None
        if not math.isfinite(parsed) or parsed < 0 or parsed > 10:
            raise ValueError("weight 必须是 0–10 之间的有限数字")
        return round(parsed, 4)

    def _fusion_public_view(payload: Dict[str, Any], name: str) -> Dict[str, Any] | None:
        norm = name[len("user_registry:"):] if name.lower().startswith("user_registry:") else name
        for item in payload.get("sources", []):
            if item.get("name") in (name, norm):
                return item
        return None

    def _fusion_apply_edit(data: Dict[str, Any]) -> tuple:
        """应用一次在线开关/权重修改；返回 (payload, http_status)。"""
        name = str(data.get("name") or data.get("source") or data.get("id") or "").strip()
        if not name or len(name) > 200:
            return {"ok": False, "error": "缺少或非法 name（来源名最长 200 字符）"}, 400
        has_enabled = "enabled" in data and data.get("enabled") is not None
        has_weight = (
            "weight" in data and data.get("weight") is not None
            and str(data.get("weight")).strip() != ""
        )
        if not has_enabled and not has_weight:
            return {"ok": False, "error": "至少提供 enabled 或 weight"}, 400
        try:
            new_enabled = _fusion_parse_enabled(data.get("enabled")) if has_enabled else None
            new_weight = _fusion_parse_weight(data.get("weight")) if has_weight else None
        except ValueError as err:
            return {"ok": False, "error": str(err)}, 400
        actor = str(data.get("reviewer") or data.get("actor") or "local-gui").strip() or "local-gui"
        actor = actor[:80]
        now_iso = datetime.now().astimezone().isoformat(timespec="seconds")

        def _result(target: Dict[str, Any], before: Dict[str, Any], after: Dict[str, Any],
                    changed: list, backup: Dict[str, str] | None, audit_err: str | None,
                    applied: bool = True) -> tuple:
            payload = _fusion_sources_payload()
            view = _fusion_public_view(payload, name)
            if view is None and target.get("entry") is not None:
                view = _fusion_public_view(payload, str(target["entry"].get("name") or target["entry"].get("id") or ""))
            out: Dict[str, Any] = {
                "ok": True,
                "changed": changed,
                "name": name,
                "source": view,
                "before": before,
                "after": after,
                "backup": (backup or {}).get("backup", ""),
                "backup_copy": (backup or {}).get("backup_copy", ""),
                "audit_log": "configs/fusion_sources_audit.jsonl",
                "audit_error": audit_err,
                "fusion": payload,
                "weights_editable": payload.get("weights_editable"),
                "warning": (
                    "当前没有任何已启用来源，融合不会再输出检测框；可随时继续启用或回滚上次改动。"
                    if payload.get("counts", {}).get("enabled") == 0 else ""
                ),
            }
            if not applied:
                out["note"] = "值与当前一致，未写入、未产生新备份。"
            return out, 200

        with fusion_lock:
            raw, err = _fusion_load_for_write(auto_init=False)
            if raw is None:
                return {"ok": False, "error": err}, 409
            target = _fusion_find_target(raw, name)
            pre_applied = False
            pre_backup: Dict[str, str] = {}
            pre_audit: str | None = None
            if target is None:
                # 仅由 /api/settings 合成的“当前设置”行（如 env 生效但 config 还没写过）：
                # 先按 G3 持久化，再把本次 enabled/weight 一并应用。
                try:
                    effective = _llm_settings()
                except Exception:  # noqa: BLE001
                    effective = {}
                sp = str(effective.get("provider") or "custom").strip() or "custom"
                sm = str(effective.get("model") or "").strip()
                if sm and name.lower() == _settings_model_name(sp, sm):
                    sync = _sync_settings_user_model(
                        effective, enabled=new_enabled, weight=new_weight, actor=actor
                    )
                    if sync.get("action") == "error":
                        return {"ok": False, "error": sync.get("error") or "持久化设置模型失败"}, 500
                    pre_applied = sync.get("action") in ("added", "updated")
                    pre_backup = {"backup": str(sync.get("backup") or "")}
                    pre_audit = sync.get("audit_error")
                    raw, err = _fusion_load_for_write(auto_init=False)
                    target = _fusion_find_target(raw, name) if raw is not None else None
                    if target is not None:
                        name = str(target["entry"].get("name") or target["entry"].get("id") or name)
            if target is None or raw is None:
                return {"ok": False, "error": f"找不到融合来源：{name}"}, 404

            where = target["where"]
            entry = target["entry"]
            if where in ("config_sources", "config_user_models"):
                before = {
                    "enabled": entry.get("enabled", True) is not False,
                    "weight": entry.get("weight"),
                    "where": where,
                }
                if _fusion_status(entry, project_root) == "excluded" or entry.get("excluded") is True:
                    return {
                        "ok": False,
                        "error": (
                            f"{name} 已排除（excluded），不能在线启用或调权；"
                            "如确需修改请手工编辑 config 并说明原因。"
                        ),
                    }, 400
                changed: list = []
                if new_enabled is not None and (entry.get("enabled", True) is not False) != new_enabled:
                    entry["enabled"] = new_enabled
                    changed.append("enabled")
                old_weight = entry.get("weight")
                try:
                    old_weight_f = float(old_weight) if old_weight is not None else None
                except (TypeError, ValueError):
                    old_weight_f = None
                if new_weight is not None and (old_weight_f is None or abs(old_weight_f - new_weight) > 1e-9):
                    entry["weight"] = new_weight
                    changed.append("weight")
                if not changed and not pre_applied:
                    after = {
                        "enabled": entry.get("enabled", True) is not False,
                        "weight": entry.get("weight"),
                        "where": where,
                    }
                    return _result(target, before, after, [], None, None, applied=False)
                after = {
                    "enabled": entry.get("enabled", True) is not False,
                    "weight": entry.get("weight"),
                    "where": where,
                }
                if pre_applied:
                    return _result(target, before, after, changed, pre_backup, pre_audit)
                entry["updated_at"] = now_iso
                try:
                    backup = _fusion_write_config(raw)
                except OSError as err:
                    return {"ok": False, "error": f"写入 configs/fusion_sources.json 失败：{err}"}, 500
                audit_err = _fusion_audit(
                    "fusion_source_" + "_".join(changed), name, before, after,
                    actor=actor, where=where, backup=backup["backup"],
                )
                _fusion_record_last_edit({
                    "target": "fusion_sources", "source": name,
                    "action": "fusion_source_" + "_".join(changed), "actor": actor,
                    "backup": backup["backup"] or "configs/fusion_sources.json.bak",
                    "backup_copy": backup.get("backup_copy", ""),
                    "at": now_iso,
                })
                return _result(target, before, after, changed, backup, audit_err)

            # registry 用户自加模型：API 展示的是 enabled / weight_for_fusion；写回 registry。
            before = {
                "enabled": entry.get("enabled", True) is not False,
                "weight": entry.get("weight_for_fusion", entry.get("weight")),
                "where": where,
            }
            changed = []
            if new_enabled is not None and (entry.get("enabled", True) is not False) != new_enabled:
                entry["enabled"] = new_enabled
                changed.append("enabled")
            old_weight = entry.get("weight_for_fusion", entry.get("weight"))
            try:
                old_weight_f = float(old_weight) if old_weight is not None else 0.3
            except (TypeError, ValueError):
                old_weight_f = 0.3
            if new_weight is not None and abs(old_weight_f - new_weight) > 1e-9:
                entry["weight_for_fusion"] = new_weight
                changed.append("weight")
            after = {
                "enabled": entry.get("enabled", True) is not False,
                "weight": entry.get("weight_for_fusion", entry.get("weight")),
                "where": where,
            }
            if not changed:
                return _result(target, before, after, [], None, None, applied=False)
            try:
                backup = _fusion_backup_file(
                    model_registry_path, model_registry_backup_path, "model_registry"
                )
                reg = target["registry"]
                if isinstance(reg, dict):
                    reg["updated_at"] = now_iso
                tmp = model_registry_path.with_name(model_registry_path.name + ".tmp")
                tmp.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                os.replace(tmp, model_registry_path)
            except OSError as err:
                return {"ok": False, "error": f"写入 configs/model_registry.json 失败：{err}"}, 500
            backup_dict = {"backup": backup[0], "backup_copy": backup[1]}
            audit_err = _fusion_audit(
                "fusion_source_" + "_".join(changed), name, before, after,
                actor=actor, where=where, backup=backup[0],
            )
            _fusion_record_last_edit({
                "target": "model_registry", "source": name,
                "action": "fusion_source_" + "_".join(changed), "actor": actor,
                "backup": backup[0] or "configs/model_registry.json.bak",
                "backup_copy": backup[1],
                "at": now_iso,
            })
            return _result(target, before, after, changed, backup_dict, audit_err)

    def _json_no_store(payload: Any, status: int = 200):
        resp = jsonify(payload)
        resp.status_code = status
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/api/fusion_sources", methods=["PATCH"])
    @app.post("/api/fusion_sources/update")
    def api_fusion_sources_update():
        """在线修改来源 enabled / weight（PATCH / POST update；body: {name, enabled?, weight?}）。"""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_no_store({"ok": False, "error": "请求体必须是 JSON 对象"}, 400)
        payload, status = _fusion_apply_edit(data)
        return _json_no_store(payload, status)

    @app.post("/api/fusion_sources/toggle")
    def api_fusion_sources_toggle():
        """在线启用/停用；body: {name, enabled}。未给 enabled 时按当前状态取反。"""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_no_store({"ok": False, "error": "请求体必须是 JSON 对象"}, 400)
        if "enabled" in data and data.get("enabled") is not None:
            payload, status = _fusion_apply_edit(data)
            return _json_no_store(payload, status)
        name = str(data.get("name") or data.get("source") or data.get("id") or "").strip()
        with fusion_lock:
            raw, err = _fusion_load_for_write(auto_init=False)
            if raw is None:
                return _json_no_store({"ok": False, "error": err}, 409)
            target = _fusion_find_target(raw, name)
            if target is None:
                return _json_no_store({"ok": False, "error": f"找不到融合来源：{name}"}, 404)
            current = target["entry"].get("enabled", True) is not False
            payload, status = _fusion_apply_edit({**data, "enabled": not current})
        return _json_no_store(payload, status)

    @app.post("/api/fusion_sources/weight")
    def api_fusion_sources_weight():
        """在线调权；body: {name, weight}（0–10）。"""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_no_store({"ok": False, "error": "请求体必须是 JSON 对象"}, 400)
        if "weight" not in data or data.get("weight") is None or str(data.get("weight")).strip() == "":
            return _json_no_store({"ok": False, "error": "缺少 weight"}, 400)
        payload, status = _fusion_apply_edit(data)
        return _json_no_store(payload, status)

    @app.post("/api/fusion_sources/rollback")
    def api_fusion_sources_rollback():
        """回滚上一次在线改动（恢复写前备份；再次调用可撤销本次回滚）。"""
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}
        actor = str(data.get("reviewer") or data.get("actor") or "local-gui").strip() or "local-gui"
        actor = actor[:80]
        with fusion_lock:
            meta = _fusion_last_edit()
            history = [h for h in (meta or {}).get("history", []) if isinstance(h, str) and h]
            if not meta or not history:
                return _json_no_store({"ok": False, "error": "没有可回滚的备份（尚未在线改动过融合来源）"}, 404)
            target_name = str(meta.get("target") or "fusion_sources")
            if target_name == "model_registry":
                path, backup_path, prefix = model_registry_path, model_registry_backup_path, "model_registry"
            else:
                target_name = "fusion_sources"
                path, backup_path, prefix = fusion_config_path, fusion_backup_path, "fusion_sources"
            restore_rel = history[-1]
            try:
                bp = (project_root / restore_rel).resolve()
                bp.relative_to((project_root / "configs").resolve())
            except (ValueError, OSError):
                return _json_no_store({"ok": False, "error": "备份路径不在 configs 目录内，拒绝回滚"}, 400)
            if not bp.is_file():
                return _json_no_store({"ok": False, "error": f"写前备份不存在：{restore_rel}"}, 404)
            try:
                old_bytes = bp.read_bytes()
                json.loads(old_bytes.decode("utf-8"))
            except (OSError, ValueError, TypeError) as err:
                return _json_no_store({"ok": False, "error": f"写前备份不可用，未做修改：{err}"}, 409)
            try:
                current_backup, current_copy = _fusion_backup_file(path, backup_path, prefix)
                tmp = path.with_name(path.name + ".tmp")
                tmp.write_bytes(old_bytes)
                os.replace(tmp, path)
            except OSError as err:
                return _json_no_store({"ok": False, "error": f"回滚写入失败：{err}"}, 500)
            audit_err = _fusion_audit(
                "rollback", str(meta.get("source") or ""),
                {"target": target_name, "restored_backup": restore_rel},
                {"restored_from": _fus_rel(bp), "pre_rollback_backup": current_backup or _fus_rel(backup_path)},
                actor=actor, where=target_name,
            )
            remaining = history[:-1]
            _fusion_record_last_edit({
                "target": target_name, "source": str(meta.get("source") or ""),
                "action": "rollback", "actor": actor,
                "at": datetime.now().astimezone().isoformat(timespec="seconds"),
            }, history=remaining)
            payload_out = _fusion_sources_payload()
            return _json_no_store({
                "ok": True,
                "rolled_back": True,
                "target": target_name,
                "restored_from": _fus_rel(bp),
                "backup": current_backup,
                "backup_copy": current_copy,
                "remaining_rollbacks": len(remaining),
                "backup_available": bool(remaining),
                "audit_error": audit_err,
                "fusion": payload_out,
                "note": (
                    f"已恢复写前备份；还可继续回滚 {len(remaining)} 次更早的改动。"
                    if remaining else "已恢复写前备份；没有更早的在线改动了。"
                ),
            })

    # ------------------------------------------------------------ 模型网关 / 本地模型发现（r825）

    gateway_cache: Dict[str, Any] = {"health": None, "discovery": None}

    def _gateway_registry_signature():
        try:
            stat = model_registry_path.stat()
        except OSError:
            return None
        return [int(stat.st_mtime_ns), int(stat.st_size)]

    def _gateway_check_one(raw_entry: Dict[str, Any], env: Dict[str, str], timeout: float) -> Dict[str, Any]:
        """单个条目的健康检查：只走 check_health（GET /models / 权重存在性），异常归一为 timeout/error。"""
        started = time.perf_counter()
        at = datetime.now().astimezone().isoformat(timespec="seconds")
        try:
            raw = model_gateway.check_health(dict(raw_entry), timeout=timeout, env=env)
            return _gateway_health_view(raw, (time.perf_counter() - started) * 1000.0, at)
        except TimeoutError:
            return _gateway_health_view(
                {"status": "timeout", "detail": "健康检查超时（只读探测，未调用模型）", "at": at},
                (time.perf_counter() - started) * 1000.0, at,
            )
        except Exception as err:  # 单个模型探测异常不得拖垮整个网关快照
            return _gateway_health_view(
                {"status": "error", "detail": f"健康检查失败（{type(err).__name__}）", "at": at},
                (time.perf_counter() - started) * 1000.0, at,
            )

    def _gateway_health_bundle(force: bool, ttl: float) -> Dict[str, Any]:
        """读取注册表并对每个条目做健康检查；结果按 (TTL, 注册表 mtime/size) 缓存。"""
        signature = _gateway_registry_signature()
        cached = gateway_cache.get("health")
        if (
            not force
            and ttl > 0
            and cached is not None
            and cached.get("signature") == signature
            and (time.monotonic() - float(cached.get("at") or 0.0)) < ttl
        ):
            hit = dict(cached)
            hit["hit"] = True
            return hit

        now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
        registry_present = model_registry_path.is_file()
        registry_error = None
        registry_updated_at = None
        entries_raw: list = []
        if registry_present:
            try:
                loaded = model_gateway.load_registry(model_registry_path)
                if isinstance(loaded, dict):
                    registry_updated_at = loaded.get("updated_at")
                    raw_models = loaded.get("models")
                else:
                    raw_models = loaded
                if isinstance(raw_models, list):
                    entries_raw = [dict(item) for item in raw_models if isinstance(item, dict)]
            except (OSError, ValueError, TypeError) as err:
                registry_error = f"读取 configs/model_registry.json 失败：{err}"

        env = _gateway_env_for_entries(entries_raw)
        secrets: list = []
        for entry in entries_raw:
            env_name = str(entry.get("apiKeyEnv") or "").strip()
            value = env.get(env_name) if env_name else None
            if isinstance(value, str) and len(value) >= 3 and value not in secrets:
                secrets.append(value)

        health_timeout = float(app.config.get("GATEWAY_HEALTH_TIMEOUT", GATEWAY_HEALTH_TIMEOUT))
        results: list = []
        if entries_raw:
            with ThreadPoolExecutor(max_workers=min(8, len(entries_raw))) as pool:
                futures = {
                    pool.submit(_gateway_check_one, entry, env, health_timeout): index
                    for index, entry in enumerate(entries_raw)
                }
                results = [None] * len(entries_raw)
                for future in as_completed(futures):
                    index = futures[future]
                    try:
                        results[index] = future.result()
                    except Exception as err:  # 防御：线程池异常也不能冒泡
                        results[index] = _gateway_health_view(
                            {"status": "error", "detail": f"健康检查失败（{type(err).__name__}）"},
                            0.0, now_iso,
                        )

        bundle = {
            "at": time.monotonic(),
            "at_iso": now_iso,
            "signature": signature,
            "hit": False,
            "registry_present": registry_present,
            "registry_error": registry_error,
            "registry_updated_at": registry_updated_at,
            "entries_raw": entries_raw,
            "health": results,
            "secrets": secrets,
        }
        gateway_cache["health"] = bundle
        return bundle

    def _gateway_discovery_bundle(force: bool, ttl: float) -> Dict[str, Any]:
        """本机常见端点（Ollama/LM Studio/vLLM/llama.cpp）的模型发现；单独按 TTL 缓存。"""
        cached = gateway_cache.get("discovery")
        if (
            not force
            and ttl > 0
            and cached is not None
            and (time.monotonic() - float(cached.get("at") or 0.0)) < ttl
        ):
            hit = dict(cached)
            hit["hit"] = True
            return hit

        now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
        started = time.perf_counter()
        status = "ok"
        error = None
        raw_models: list = []
        try:
            raw_models = model_gateway.discover_local_endpoints(
                timeout=float(app.config.get("GATEWAY_DISCOVERY_TIMEOUT", GATEWAY_DISCOVERY_TIMEOUT))
            )
        except TimeoutError:
            status = "timeout"
            error = "本地端点发现超时（只读探测，未调用模型）"
        except Exception as err:
            status = "error"
            error = f"本地端点发现失败（{type(err).__name__}）"

        models: list = []
        seen: set = set()
        for item in raw_models or []:
            if not isinstance(item, dict):
                continue
            model_id = str(item.get("id") or "")
            if not model_id or model_id in seen:
                continue
            seen.add(model_id)
            base_url = str(item.get("baseURL") or "")
            if not (base_url.startswith("http://127.0.0.1:") or base_url.startswith("http://localhost:")):
                base_url = ""
            port = item.get("port")
            try:
                port = int(port) if port is not None else None
            except (TypeError, ValueError):
                port = None
            models.append({
                "id": model_id,
                "name": str(item.get("name") or item.get("model") or model_id),
                "model": str(item.get("model") or item.get("name") or model_id),
                "display_name": str(item.get("display_name") or model_id),
                "provider": str(item.get("provider") or "local"),
                "port": port,
                "kind": str(item.get("kind") or "local_endpoint"),
                "capabilities": [str(cap) for cap in (item.get("capabilities") or [])],
                "vision": bool(item.get("vision", False)),
                "baseURL": base_url,
                "source": "discovered",
            })

        bundle = {
            "at": time.monotonic(),
            "at_iso": now_iso,
            "hit": False,
            "status": status,
            "error": error,
            "models": models,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 2),
        }
        gateway_cache["discovery"] = bundle
        return bundle

    def _gateway_status_payload(force: bool = False) -> Dict[str, Any]:
        """只读模型网关快照：注册表健康 / 本机发现 / 路由预览 / 融合摘要。"""
        now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
        ttl = float(app.config.get("GATEWAY_STATUS_CACHE_TTL", GATEWAY_STATUS_CACHE_TTL))
        health_bundle = _gateway_health_bundle(force, ttl)
        discovery_bundle = _gateway_discovery_bundle(force, ttl)
        entries_raw = health_bundle.get("entries_raw") or []
        health_results = health_bundle.get("health") or []
        secrets = health_bundle.get("secrets") or []
        registry_present = bool(health_bundle.get("registry_present"))
        registry_error = health_bundle.get("registry_error")

        entries_view: list = []
        for raw, health in zip(entries_raw, health_results):
            try:
                weight = float(raw.get("weight_for_fusion", 0.3))
            except (TypeError, ValueError):
                weight = 0.0
            entries_view.append({
                "id": str(raw.get("id") or ""),
                "display_name": str(raw.get("display_name") or raw.get("id") or ""),
                "kind": str(raw.get("kind") or ""),
                "capabilities": [str(cap) for cap in (raw.get("capabilities") or [])],
                "enabled": bool(raw.get("enabled", False)),
                "family": raw.get("family"),
                "cost_tier": raw.get("cost_tier"),
                "user_added": bool(raw.get("user_added", False)),
                "weight_for_fusion": round(weight, 4),
                "fusion_source": bool(raw.get("fusion_source", False)),
                "health": health if isinstance(health, dict) else _gateway_health_view({}, 0.0, now_iso),
            })

        # route 只读 entry["last_health"]，不重新探测；timeout/error 归并为 unreachable 以排除出候选。
        route_models: list = []
        for raw, health in zip(entries_raw, health_results):
            item = dict(raw)
            routing_health = dict(health) if isinstance(health, dict) else {"status": "unreachable"}
            if routing_health.get("status") in ("timeout", "error"):
                routing_health["status"] = "unreachable"
            item["last_health"] = routing_health
            route_models.append(item)
        route_registry = {"schema_version": 1, "models": route_models}
        found_notes: Dict[str, str] = {}

        def _route_view(task: str, policy: str) -> Dict[str, Any]:
            try:
                result = model_gateway.route(task, policy=policy, registry=route_registry)
            except Exception as err:
                return {
                    "task": task, "policy": policy, "primary": None, "candidates": [],
                    "fallback_chain": [], "excluded": [], "local_fusion_sources": [],
                    "error": f"路由预览失败（{type(err).__name__}）",
                }
            notes = result.get("terminal_notes")
            if isinstance(notes, dict):
                found_notes.update({str(k): str(v) for k, v in notes.items()})
            return {
                "task": str(result.get("task") or task),
                "policy": str(result.get("policy") or policy),
                "primary": result.get("primary"),
                "candidates": [
                    {
                        "rank": cand.get("rank"),
                        "id": cand.get("id"),
                        "display_name": cand.get("display_name"),
                        "kind": cand.get("kind"),
                        "health_status": cand.get("health_status"),
                        "tested": bool(cand.get("tested")),
                        "weight_for_fusion": cand.get("weight_for_fusion"),
                        "reason": cand.get("reason"),
                    }
                    for cand in (result.get("candidates") or []) if isinstance(cand, dict)
                ],
                "fallback_chain": [str(x) for x in (result.get("fallback_chain") or [])],
                "excluded": [
                    {
                        "id": item.get("id"),
                        "health_status": item.get("health_status"),
                        "reasons": [str(r) for r in (item.get("reasons") or [])],
                    }
                    for item in (result.get("excluded") or []) if isinstance(item, dict)
                ],
                "local_fusion_sources": [
                    {
                        "id": src.get("id"),
                        "display_name": src.get("display_name"),
                        "kind": src.get("kind"),
                        "weight_for_fusion": src.get("weight_for_fusion"),
                        "health_status": src.get("health_status"),
                    }
                    for src in (result.get("local_fusion_sources") or []) if isinstance(src, dict)
                ],
            }

        route_auto = {"bbox": _route_view("bbox", "auto"), "risk": _route_view("risk", "auto")}
        route_local = {
            "bbox": _route_view("bbox", "local_only"),
            "risk": _route_view("risk", "local_only"),
        }
        route_preview = {
            "tasks": ["bbox", "risk"],
            "policies": ["auto", "local_only"],
            "auto": route_auto,
            "local_only": route_local,
            "terminal_notes": dict(found_notes),
            "notes": [
                "route_preview 只读注册表 last_health，不重新探测、不调用任何模型。",
                "fallback_chain 是完整调用顺序（含主候选与终端兜底）；primary 为第一个候选。",
                "健康为 needs_key / unreachable / missing_weights / timeout / error 的条目不会进入候选。",
            ],
        }

        # 融合摘要：复用 /api/fusion_sources 的只读逻辑，仅保留 enabled 源与权重。
        try:
            fus = _fusion_sources_payload()
            all_sources = [item for item in (fus.get("sources") or []) if isinstance(item, dict)]
            enabled_sources = [item for item in all_sources if item.get("enabled")]
            try:
                enabled_weight_sum = round(sum(float(item.get("weight") or 0) for item in enabled_sources), 4)
            except (TypeError, ValueError):
                enabled_weight_sum = 0.0
            fusion = {
                "config_source": fus.get("config_source"),
                "config_error": fus.get("config_error"),
                "counts": fus.get("counts") or {},
                "method": fus.get("method"),
                "enabled_sources": [
                    {
                        "name": item.get("name"), "label": item.get("label"),
                        "weight": item.get("weight"), "source_type": item.get("source_type"),
                        "kind": item.get("kind"), "status": item.get("status"),
                    }
                    for item in enabled_sources
                ],
                "sources": [
                    {
                        "name": item.get("name"), "label": item.get("label"),
                        "weight": item.get("weight"), "enabled": bool(item.get("enabled")),
                        "source_type": item.get("source_type"), "status": item.get("status"),
                    }
                    for item in all_sources
                ],
                "enabled_weight_sum": enabled_weight_sum,
            }
        except Exception as err:
            fusion = {
                "config_source": None, "config_error": None, "counts": {}, "method": None,
                "enabled_sources": [], "sources": [], "enabled_weight_sum": 0.0,
                "error": f"读取融合来源摘要失败（{type(err).__name__}）",
            }

        health_counts = {state: 0 for state in _GATEWAY_HEALTH_STATES}
        for entry in entries_view:
            state = str((entry.get("health") or {}).get("status") or "error")
            health_counts[state] = health_counts.get(state, 0) + 1
        summary = {
            "total": len(entries_view),
            "enabled": sum(1 for entry in entries_view if entry.get("enabled")),
            "ok": health_counts.get("ok", 0),
            "needs_key": health_counts.get("needs_key", 0),
            "unreachable": health_counts.get("unreachable", 0),
            "missing_weights": health_counts.get("missing_weights", 0),
            "timeout": health_counts.get("timeout", 0),
            "error": health_counts.get("error", 0),
            "discovered_local": len(discovery_bundle.get("models") or []),
            "fusion_enabled": len(fusion.get("enabled_sources") or []),
            "fusion_total": len(fusion.get("sources") or []),
        }

        warnings: list = []
        # r864: sync the package-level local weight check (models/lab_items_yolo.pt,
        # models/heinsight_chemical.pt) into the gateway snapshot.  Keep it in
        # its own additive field (``local_warnings``) so existing ``warnings`` /
        # ``status`` semantics and the registry health summary stay unchanged.
        local_weights = _local_weights_info(project_root)
        if not registry_present:
            warnings.append("configs/model_registry.json 不存在：网关没有可展示的注册表条目。")
        if registry_error:
            warnings.append(registry_error)
        bad_ids = [
            entry["id"] for entry in entries_view
            if (entry.get("health") or {}).get("status") in ("timeout", "error")
        ]
        if bad_ids:
            warnings.append(f"健康检查超时/失败 {len(bad_ids)} 个：{', '.join(bad_ids)}")
        if discovery_bundle.get("status") != "ok":
            warnings.append(str(discovery_bundle.get("error") or "本地端点发现失败"))
        if fusion.get("error"):
            warnings.append(str(fusion["error"]))
        if registry_error:
            overall = "error"
        elif warnings:
            overall = "degraded"
        else:
            overall = "ok"

        probes = []
        for item in getattr(model_gateway, "LOCAL_ENDPOINT_PROBES", ()) or ():
            try:
                probes.append({"provider": str(item[0]), "port": int(item[1])})
            except (TypeError, ValueError, IndexError):
                continue

        payload = {
            "ok": True,
            "status": overall,
            "generated_at": now_iso,
            "registry": {
                "path": "configs/model_registry.json",
                "present": registry_present,
                "error": registry_error,
                "updated_at": health_bundle.get("registry_updated_at"),
                "count": len(entries_view),
            },
            "entries": entries_view,
            "discovered_local": discovery_bundle.get("models") or [],
            "discovery": {
                "status": discovery_bundle.get("status"),
                "error": discovery_bundle.get("error"),
                "probes": probes,
                "at": discovery_bundle.get("at_iso"),
                "latency_ms": discovery_bundle.get("latency_ms"),
                "cache_hit": bool(discovery_bundle.get("hit")),
            },
            "route_preview": route_preview,
            "fusion": fusion,
            "summary": summary,
            "warnings": warnings,
            "local_weights_missing": local_weights["missing"],
            "local_weights": local_weights["items"],
            "local_yolo_available": local_weights["local_yolo_available"],
            "local_chemical_available": local_weights["local_chemical_available"],
            "local_warnings": local_weights["warnings"],
            "cache": {
                "ttl_s": round(ttl, 2),
                "hit": bool(health_bundle.get("hit") and discovery_bundle.get("hit")),
                "health_hit": bool(health_bundle.get("hit")),
                "discovery_hit": bool(discovery_bundle.get("hit")),
                "forced": bool(force),
                "health_checked_at": health_bundle.get("at_iso"),
                "discovery_checked_at": discovery_bundle.get("at_iso"),
            },
            "notes": [
                "健康检查只 GET /models（或检查本地权重路径是否存在），不调用聊天/推理、不消耗 API 额度。",
                "API Key 只从环境变量读取（进程环境缺失时兜底读 Windows 用户环境变量 HKCU\\Environment），本接口不回传 key 值。",
                "discovered_local 来自本机 127.0.0.1 常见端点：Ollama 11434 / LM Studio 1234 / vLLM 8000 / llama.cpp 8080；未运行则为空。",
                "结果默认缓存 45s；刷新按钮带 refresh=1 强制重新探测。失败/超时按条目降级，不影响页面其它区块。",
                "route_preview 为候选顺序预览，不是实际调用；真实调用仍以运行时策略为准。",
            ],
        }
        return _scrub_gateway_secrets(payload, secrets)

    def _gateway_error_payload(error_text: str) -> Dict[str, Any]:
        """网关快照生成整体异常时的兜底结构（页面仍可渲染错误提示，不 500）。"""
        return {
            "ok": False,
            "status": "error",
            "error": error_text,
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "registry": {"path": "configs/model_registry.json", "present": False, "error": error_text,
                         "updated_at": None, "count": 0},
            "entries": [],
            "discovered_local": [],
            "discovery": {"status": "error", "error": error_text, "probes": [], "at": None,
                          "latency_ms": None, "cache_hit": False},
            "route_preview": {
                "tasks": ["bbox", "risk"], "policies": ["auto", "local_only"],
                "auto": {"bbox": {"task": "bbox", "policy": "auto", "primary": None, "candidates": [],
                                  "fallback_chain": [], "excluded": [], "local_fusion_sources": []},
                         "risk": {"task": "risk", "policy": "auto", "primary": None, "candidates": [],
                                  "fallback_chain": [], "excluded": [], "local_fusion_sources": []}},
                "local_only": {"bbox": {"task": "bbox", "policy": "local_only", "primary": None, "candidates": [],
                                        "fallback_chain": [], "excluded": [], "local_fusion_sources": []},
                               "risk": {"task": "risk", "policy": "local_only", "primary": None, "candidates": [],
                                        "fallback_chain": [], "excluded": [], "local_fusion_sources": []}},
                "terminal_notes": {}, "notes": [],
            },
            "fusion": {"config_source": None, "config_error": None, "counts": {}, "method": None,
                       "enabled_sources": [], "sources": [], "enabled_weight_sum": 0.0},
            "summary": {"total": 0, "enabled": 0, "ok": 0, "needs_key": 0, "unreachable": 0,
                        "missing_weights": 0, "timeout": 0, "error": 0, "discovered_local": 0,
                        "fusion_enabled": 0, "fusion_total": 0},
            "warnings": [error_text],
            "local_weights_missing": [],
            "local_weights": [],
            "local_yolo_available": False,
            "local_chemical_available": False,
            "local_warnings": [],
            "cache": {"ttl_s": 0.0, "hit": False, "health_hit": False, "discovery_hit": False,
                      "forced": False, "health_checked_at": None, "discovery_checked_at": None},
            "notes": [],
        }

    @app.get("/api/gateway_status")
    def api_gateway_status():
        """只读模型网关快照：注册表健康（仅 GET /models）/ 本机端点发现 / 路由预览 / 融合摘要。"""
        force = str(request.args.get("refresh") or "").strip().lower() in {"1", "true", "yes", "on"}
        try:
            payload = _gateway_status_payload(force=force)
        except Exception as err:  # 防御：任何意外都不能让页面 500/挂起
            payload = _gateway_error_payload(f"模型网关快照生成失败（{type(err).__name__}）")
        resp = jsonify(payload)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------ 分析

    @app.post("/api/analyze")
    def api_analyze():
        upload = request.files.get("file")
        if not upload or not upload.filename:
            return jsonify({"ok": False, "error": "请先选择一张图片或一段视频"}), 400

        suffix = Path(upload.filename).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            return jsonify({
                "ok": False,
                "error": f"不支持的文件类型 {suffix}，请上传图片或视频",
            }), 400

        scenario = request.form.get("scenario", "chemistry_lab")
        force_mock = request.form.get("mock", "false").lower() == "true"
        # r773: GUI toggle "此时为高危实验". False/absent => PPE missing waived (not counted);
        # only explicit user toggle true => require full PPE and keep ppe_missing findings.
        high_risk_experiment = request.form.get("high_risk_experiment", "false").strip().lower() in ("true", "1", "yes", "on")
        experiment_risk_level = "high" if high_risk_experiment else "unknown"
        observed_at = request.form.get("observed_at", "").strip() or None
        if observed_at and (len(observed_at) > 100 or any(ord(ch) < 32 for ch in observed_at)):
            return jsonify({"ok": False, "error": "observed_at 格式不合法"}), 400
        raw_sensor_events = request.form.get("sensor_events", "").strip()
        sensor_events = None
        if raw_sensor_events:
            try:
                sensor_events = json.loads(raw_sensor_events)
            except json.JSONDecodeError:
                return jsonify({"ok": False, "error": "sensor_events 必须是有效 JSON"}), 400
            if isinstance(sensor_events, dict):
                sensor_events = sensor_events.get("sensor_events", sensor_events.get("events"))
            if sensor_events is None:
                sensor_events = []
            if not isinstance(sensor_events, list) or any(not isinstance(row, dict) for row in sensor_events):
                return jsonify({"ok": False, "error": "sensor_events 必须是 JSON 对象数组"}), 400
            if len(sensor_events) > 1000:
                return jsonify({"ok": False, "error": "sensor_events 单次最多 1000 条"}), 400

        ablation: Dict[str, bool] = {}
        for key, flag in (("use_rules", "no_rules"), ("use_memory", "no_memory"),
                          ("use_review_agent", "no_review"),
                          ("use_agent_tools", "no_agent_tools")):
            if request.form.get(flag, "false").lower() == "true":
                ablation[key] = False

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        safe_name = Path(upload.filename).name
        # 时间戳放目录名，文件名保持原样：pipeline 用文件名 stem 作 sample_id，
        # 加了前缀就会和标注 CSV 对不上（评测全漏报的根因）。
        upload_dir = uploads_dir / stamp
        upload_dir.mkdir(parents=True, exist_ok=True)
        saved = upload_dir / safe_name
        upload.save(saved)

        # 目录名带时间戳（避免同图多次上传互相覆盖），但 report 里的 sample_id
        # 必须是原始文件名 stem —— 否则和标注 CSV 对不上，/api/compare 会把
        # 每个样本都算成"没有预测"，界面上显示 100% 漏报。
        sample_id = Path(safe_name).stem
        out_dir = sessions_dir / f"{stamp}_{sample_id}"

        try:
            report = app.config["PIPELINE_POOL"].analyze(
                saved,
                project_root=project_root,
                strategy_path=current_strategy,
                scenario=scenario,
                output_dir=out_dir,
                force_mock=force_mock,
                ablation=ablation or None,
                sensor_events=sensor_events,
                timestamp=observed_at,
            )
        except (PoolTimeoutError, PoolCapacityError, PoolClosedError) as err:
            return jsonify({"ok": False, "error": str(err)}), 503
        except ValueError as err:
            return jsonify({"ok": False, "error": f"分析参数无效：{err}"}), 400
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"分析失败：{err}"}), 500

        payload = report.to_dict()
        # r773 PPE exemption (user-controlled high-risk experiment toggle).
        # Apply BEFORE persisting report + importing into event store so everything is consistent.
        ppe_result = apply_ppe_exemption_to_findings(payload.get("findings") or [], experiment_risk_level)
        payload["findings"] = ppe_result["findings"]
        payload["high_risk_experiment"] = high_risk_experiment
        payload["experiment_risk_level"] = experiment_risk_level
        payload["ppe_exemption_policy"] = ppe_result["policy"]
        payload["ppe_exempted_findings"] = ppe_result["exempted_findings"]
        payload["ppe_exemption_applied"] = True
        if ppe_result["exempted_count"] and isinstance(payload.get("summary"), dict):
            # Recompute summary counts from the post-exemption findings (keep dict schema).
            _fs = payload["findings"]
            _bs: Dict[str, int] = {}
            _bv: Dict[str, int] = {}
            for _f in _fs:
                _st = _f.get("status"); _sv = _f.get("severity")
                if isinstance(_st, str):
                    _bs[_st] = _bs.get(_st, 0) + 1
                if isinstance(_sv, str):
                    _bv[_sv] = _bv.get(_sv, 0) + 1
            payload["summary"].update({
                "total": len(_fs),
                "effective": sum(1 for _f in _fs if _f.get("status") in EFFECTIVE_STATUSES),
                "by_status": _bs,
                "by_severity": _bv,
                "high_risk": sum(1 for _f in _fs if _f.get("severity") == "high"),
                "needs_human_review": sum(1 for _f in _fs if _f.get("needs_human_review")),
                "ppe_exempted_count": ppe_result["exempted_count"],
                "high_risk_experiment": high_risk_experiment,
            })
        # r778 coverage-gap policy: food_or_drink / container_bulging (zero real labeled
        # evidence) and unmapped risk types must NOT be auto-positively asserted; route them
        # to human review/abstain. Findings are annotated (not deleted).
        cov_result = apply_coverage_to_findings(payload.get("findings") or [])
        payload["findings"] = cov_result["findings"]
        payload["risk_coverage_policy"] = cov_result["policy"]
        payload["coverage_gap_findings"] = cov_result["coverage_gap_findings"]
        payload["coverage_gap_count"] = cov_result["coverage_gap_count"]
        payload["coverage_gap_flagged"] = bool(cov_result["coverage_gap_count"])
        payload["auto_decision_allowed_count"] = cov_result["auto_decision_allowed_count"]
        if cov_result["coverage_gap_count"] and isinstance(payload.get("summary"), dict):
            payload["summary"]["needs_human_review"] = sum(1 for _f in payload["findings"] if isinstance(_f, dict) and _f.get("needs_human_review"))
            payload["summary"]["coverage_gap_count"] = cov_result["coverage_gap_count"]
            payload["summary"]["auto_decision_allowed_count"] = cov_result["auto_decision_allowed_count"]
        # r864: unify the 「待复核」 number.  The result card used to read
        # summary.needs_human_review (explicit flag: 1) while the duty overview
        # read the review queue (2: both uncertain findings).  Persist the queue
        # count in the report so both cards and /api/events agree.  The old
        # needs_human_review flag keeps its original per-finding meaning.
        _pending = _pending_review_count(payload.get("findings"))
        payload["pending_review"] = _pending
        if not isinstance(payload.get("summary"), dict):
            payload["summary"] = {}
        payload["summary"]["pending_review"] = _pending
        payload["report_id"] = out_dir.name
        report_path = out_dir / f"{sample_id}_report.json"
        tmp_report = report_path.with_suffix(".json.tmp")
        tmp_report.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        tmp_report.replace(report_path)
        md_path = report_path.with_suffix(".md")
        if md_path.exists():
            md_lines = md_path.read_text(encoding="utf-8").splitlines()
            if md_lines and not any(line.startswith("- 报告 ID：") for line in md_lines[:5]):
                md_lines.insert(1, f"- 报告 ID：{payload['report_id']}")
                md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
        try:
            event_store.import_report(payload, report_id=payload["report_id"])
        except Exception as err:  # noqa: BLE001 - 事件库故障不应隐藏已生成的分析报告
            payload["event_error"] = f"事件入库失败：{err}"
        payload["ok"] = True
        payload["report_dir"] = str(out_dir)
        payload["event_count"] = len(payload.get("findings") or [])
        return jsonify(payload)

    # ------------------------------------------------------------ 事件与人工复核

    @app.get("/api/events")
    def api_events():
        status = request.args.get("status", "")
        if status and status not in STATUSES:
            return jsonify({"ok": False, "error": "非法事件状态"}), 400
        try:
            limit = int(request.args.get("limit", "200"))
        except ValueError:
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        events = event_store.list_events(
            status=status,
            sample_id=request.args.get("sample_id", ""),
            severity=request.args.get("severity", ""),
            query=request.args.get("q", ""),
            review_queue=request.args.get("review_queue", "false").lower() == "true",
            limit=limit,
        )
        queue_count = len(event_store.list_events(review_queue=True, limit=1000))
        return jsonify({"ok": True, "events": events, "count": len(events), "queue_count": queue_count})

    @app.get("/api/events/review-queue")
    def api_event_review_queue():
        try:
            limit = int(request.args.get("limit", "200"))
        except ValueError:
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        events = review_loop.list_pending(limit=limit)
        return jsonify({"ok": True, "events": events, "count": len(events)})

    @app.get("/api/events/<event_id>")
    def api_event_detail(event_id: str):
        event = event_store.get_event(event_id)
        if event is None:
            return jsonify({"ok": False, "error": "找不到事件"}), 404
        event["review_actions"] = review_loop.history(event_id)
        return jsonify({"ok": True, "event": event})

    @app.get("/api/review-loop/feedback")
    def api_review_loop_feedback():
        try:
            limit = int(request.args.get("limit", "1000"))
        except ValueError:
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        return jsonify({"ok": True, **review_loop.feedback(limit=limit)})

    @app.post("/api/events/<event_id>/review")
    @app.post("/api/events/<event_id>/<action>")
    def api_event_review(event_id: str, action: str = ""):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        action = action or str(data.get("action") or "confirm")
        try:
            reviewer = data.get("reviewer") or data.get("approved_by") or ""
            note = data.get("review_note") or data.get("note") or ""
            if action == "resolve":
                result = review_loop.resolve(
                    event_id, reviewer, note, data.get("resolution") or "",
                )
            else:
                result = review_loop.submit(
                    event_id, action, reviewer, note,
                    risk_type=data.get("correct_risk_type") or data.get("risk_type"),
                    risk_types=data.get("correct_risk_types") or data.get("risk_types"),
                )
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        if not result or result["event"] is None:
            return jsonify({"ok": False, "error": "找不到事件"}), 404
        return jsonify({"ok": True, **result})

    @app.post("/api/events/<event_id>/review/undo")
    def api_event_review_undo(event_id: str):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        try:
            result = review_loop.undo(
                event_id, data.get("reviewer") or data.get("approved_by") or "",
                data.get("review_note") or data.get("note") or "", data.get("review_id") or "",
            )
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        if not result or result["event"] is None:
            return jsonify({"ok": False, "error": "找不到事件"}), 404
        return jsonify({"ok": True, **result})

    # ------------------------------------------------------------ YOLO 框选纠错

    def _correction_store() -> CorrectionStore:
        return CorrectionStore(project_root / "memory" / "yolo_corrections.json")

    @app.get("/api/yolo/corrections")
    def api_yolo_corrections():
        status = request.args.get("status", "")
        if status and status not in {"pending", "approved", "rejected"}:
            return jsonify({"ok": False, "error": "非法纠错状态"}), 400
        try:
            records = _correction_store().records(status or None)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 500
        return jsonify({"ok": True, "corrections": [row.to_dict() for row in records]})

    @app.post("/api/yolo/corrections")
    def api_yolo_correction_create():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        try:
            sample_id = safe_sample_id(data.get("sample_id"))
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        report_path = _find_report_json(sessions_dir, sample_id, data.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到该样本的报告"}), 404
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return jsonify({"ok": False, "error": "报告损坏"}), 500

        frame = str(data.get("frame") or "").strip()
        if frame:
            try:
                source = _resolve_report_frame_source(report_path, frame)
            except ValueError as err:
                return jsonify({"ok": False, "error": str(err)}), 400
            if source is None:
                return jsonify({"ok": False, "error": "非法视频帧"}), 400
        else:
            source = _resolve_report_image_source(report, project_root)
            if source is None:
                return jsonify({"ok": False, "error": "当前报告没有可框选的图片；视频请先选择抽帧"}), 400
        if source.suffix.lower() not in IMAGE_SUFFIXES or not source.is_file():
            return jsonify({"ok": False, "error": "当前报告没有可框选的图片；视频请先选择抽帧"}), 400

        bbox = data.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            return jsonify({"ok": False, "error": "bbox 必须是四个数字"}), 400
        try:
            from PIL import Image

            with Image.open(source) as image:
                width, height = image.size
            x1, y1, x2, y2 = (float(v) for v in bbox)
        except (ImportError, OSError, TypeError, ValueError):
            return jsonify({"ok": False, "error": "bbox 必须是四个有效数字，且图片可读取"}), 400
        if not all(math.isfinite(v) for v in (x1, y1, x2, y2)):
            return jsonify({"ok": False, "error": "bbox 必须是有限数字"}), 400
        if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
            return jsonify({"ok": False, "error": f"bbox 超出图片范围（{width}×{height}）"}), 400

        original = str(data.get("original_label") or data.get("original_risk_type") or "").strip()
        corrected = str(data.get("corrected_label") or data.get("correct_risk_type") or "").strip()
        reviewer = str(data.get("reviewer") or "").strip()
        if not original or not corrected:
            return jsonify({"ok": False, "error": "请填写原标签和正确标签"}), 400
        if len(reviewer) > 50:
            return jsonify({"ok": False, "error": "提交人不能超过 50 个字符"}), 400
        aliases = data.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [item.strip() for item in aliases.replace("，", ",").split(",") if item.strip()]
        if not isinstance(aliases, list):
            return jsonify({"ok": False, "error": "aliases 必须是字符串或列表"}), 400
        try:
            record = _correction_store().record(
                source,
                original,
                corrected,
                [x1, y1, x2, y2],
                reviewer=reviewer,
                aliases=aliases,
            )
        except (ValueError, OSError) as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "correction": record.to_dict()})

    @app.post("/api/yolo/corrections/<correction_id>/<action>")
    def api_yolo_correction_review(correction_id: str, action: str):
        if action not in {"approve", "reject"}:
            return jsonify({"ok": False, "error": "纠错操作必须是 approve / reject"}), 400
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        reviewer = str(data.get("reviewer") or "").strip()
        if not reviewer:
            return jsonify({"ok": False, "error": "人工确认必须填写复核人"}), 400
        try:
            store = _correction_store()
            record = store.approve(correction_id, reviewer) if action == "approve" else store.reject(
                correction_id, reviewer
            )
        except KeyError as err:
            return jsonify({"ok": False, "error": str(err)}), 404
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "correction": record.to_dict()})

    @app.get("/api/report/<sample_id>/frames")
    def api_report_frames(sample_id: str):
        report_path = _find_report_json(sessions_dir, sample_id, request.args.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        frames_dir = report_path.parent / "frames"
        frames = []
        if frames_dir.is_dir():
            for path in frames_dir.iterdir():
                try:
                    source = _resolve_report_frame_source(report_path, path.name)
                except ValueError:
                    continue
                if source is not None:
                    frames.append(path.name)
        frames.sort()
        return jsonify({"ok": True, "frames": frames})

    @app.get("/api/report/<sample_id>/media")
    def api_report_media(sample_id: str):
        report_path = _find_report_json(sessions_dir, sample_id, request.args.get("report_id"))
        if report_path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return jsonify({"ok": False, "error": "报告损坏"}), 500
        frame = request.args.get("frame", "")
        if frame:
            try:
                source = _resolve_report_frame_source(report_path, frame)
            except ValueError as err:
                return jsonify({"ok": False, "error": str(err)}), 400
            if source is None:
                return jsonify({"ok": False, "error": "找不到合法视频帧"}), 404
            return send_file(source)
        source = _resolve_report_image_source(report, project_root)
        if source is None:
            return jsonify({"ok": False, "error": "该报告没有图片源文件；视频请选择抽帧"}), 404
        return send_file(source)

    # ------------------------------------------------------------ 反馈与进化

    @app.post("/api/feedback")
    def api_feedback():
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        sample_id = data.get("sample_id")
        if not sample_id:
            return jsonify({"ok": False, "error": "缺少 sample_id"}), 400

        report_json = _find_report_json(sessions_dir, sample_id, data.get("report_id"))
        if report_json is None:
            return jsonify({"ok": False, "error": f"找不到样本 {sample_id} 的报告"}), 404

        original = data.get("original_risk_type")
        if not original:
            return jsonify({"ok": False, "error": "请选择要纠正的风险类型"}), 400

        note = (data.get("note") or "").strip()
        if not note:
            return jsonify({"ok": False, "error": "请填写纠错说明，它将作为自进化的依据"}), 400
        if len(note) > 500 or any(ord(ch) < 32 for ch in note):
            return jsonify({"ok": False, "error": "纠错说明过长或包含非法控制字符"}), 400

        review_id = str(data.get("review_id") or "").strip()
        # r841: manual feedback is idempotent when the caller passes review_id.
        if review_id:
            from self_evolution import review_feedback_summary  # noqa: PLC0415
            _summary = review_feedback_summary(project_root, review_id)
            _active_cases = [c for c in _summary["cases"] if not c["withdrawn"]]
            _active_drafts = [d for d in _summary["drafts"] if not d["withdrawn"]]
            if _active_cases and _active_drafts:
                _draft_path = Path(_active_drafts[-1]["path"])
                _strategy = json.loads(_draft_path.read_text(encoding="utf-8"))
                _latest = (_strategy.get("change_log") or [{}])[-1]
                return jsonify({
                    "ok": True, "idempotent": True,
                    "memory_path": str(project_root / "memory" / "cases.json"),
                    "draft": str(_draft_path), "version": _strategy.get("version"),
                    "changes": _latest.get("changes", []),
                    "evidence": _latest.get("evidence", {}),
                    "cases": analyze_cases(project_root), "dataset": {}, "dataset_error": "",
                    "case_id": _active_cases[-1]["case_id"], "review_id": review_id,
                    # r866 P1: 反馈卡按后端真实闸门状态渲染（无 dev_metrics 的草案 can_promote=False）。
                    "version_meta": _version_meta(str(_strategy.get("version") or ""), _current_version()),
                })

        feedback_id = "fb_" + uuid.uuid4().hex[:16]
        case_id = f"case_{feedback_id}"
        try:
            memory_path = record_feedback(
                project_root,
                report_json,
                original,
                data.get("correct_risk_type"),
                data.get("correct_severity"),
                note,
                reviewer=data.get("reviewer", ""),
                feedback_id=feedback_id,
                case_id=case_id,
                review_id=review_id,
                origin="manual_feedback_r841",
            )
            version_path = propose_strategy_version(
                project_root, current_strategy, note,
                feedback_id=feedback_id, review_id=review_id, case_ids=[case_id],
                origin="manual_feedback_r841", feedback_kind="manual",
            )
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"生成策略草案失败：{err}"}), 500

        # 纠错同时进数据集：策略版本只对当前提示词有效，换 Agent 就失效；
        # 数据集是模型无关的，新模型拿到 experience_prompt.md 即可继承这次纠错。
        # 失败不能让整个纠错请求失败——案例已经落盘了，数据集可以之后补同步。
        dataset_info: Dict[str, Any] = {}
        dataset_error = ""
        try:
            import experience_dataset as _ds  # noqa: PLC0415

            dataset_info = _ds.record_correction(project_root)
        except Exception as err:  # noqa: BLE001
            dataset_error = str(err)

        strategy = json.loads(version_path.read_text(encoding="utf-8"))
        latest = (strategy.get("change_log") or [{}])[-1]
        draft_version = str(strategy.get("version") or "")
        # r841 G2: manual feedback is also mirrored into the review hash ledger.
        try:
            ledger_mirror = review_loop.mirror_feedback(
                feedback_id=feedback_id, case_id=case_id, sample_id=str(sample_id),
                report_id=str(data.get("report_id") or ""), original_risk_type=str(original),
                correct_risk_type=data.get("correct_risk_type"),
                correct_severity=data.get("correct_severity"), note=note,
                reviewer=str(data.get("reviewer") or ""),
                draft_version=str(strategy.get("version") or ""),
                draft_path=str(version_path), review_id=review_id,
            )
        except Exception as err:  # noqa: BLE001
            ledger_mirror = {"ok": False, "error": f"{type(err).__name__}: {err}"}
        return jsonify({
            "ok": True,
            "memory_path": str(memory_path),
            "draft": str(version_path),
            "version": strategy.get("version"),
            "changes": latest.get("changes", []),
            "evidence": latest.get("evidence", {}),
            "cases": analyze_cases(project_root),
            "dataset": dataset_info,
            "dataset_error": dataset_error,
            "feedback_id": feedback_id, "case_id": case_id, "review_id": review_id,
            "ledger": ledger_mirror,
            # r866 P1: 草案刚生成时还没有 dev_metrics → can_promote=False, can_withdraw=True。
            # GUI 据此不渲染「确认并晋升」按钮，改显示闸门提示 + 「撤回草案」。
            "version_meta": _version_meta(draft_version, _current_version()),
        })

    @app.post("/api/promote")
    def api_promote():
        data = request.get_json(silent=True) or {}
        version = data.get("version")
        if not version:
            return jsonify({"ok": False, "error": "缺少 version"}), 400
        if not re.fullmatch(r"v\d+\.\d+", str(version)):
            return jsonify({"ok": False, "error": "非法策略版本号"}), 400
        # 课程要求「经组员确认后更新系统」：确认人要写进 change_log。
        # 没填确认人 = 没确认，直接拒绝，避免界面之外的调用悄悄晋升。
        reviewer = (data.get("reviewer") or "").strip()
        if not reviewer or len(reviewer) > 50:
            return jsonify({
                "ok": False,
                "error": "晋升必须填写确认人姓名（reviewer / approved_by）",
            }), 400
        # r790 修复：GUI「反馈纠错→确认并晋升」必须真过开发集统计闸门。
        # 旧逻辑只在 accepted is False 时拦；纠错草案没有 dev_metrics 字段，
        # 会被当成“没拒绝=可晋升”，直接绕过闸门。缺 accepted=true 一律不许晋升；
        # 历史版本（包括带 -rules-fast 后缀的当前版）走 /api/rollback。
        meta = _version_meta(version, _current_version())
        if not meta.get("exists"):
            return jsonify({"ok": False, "error": f"找不到策略版本: {version}"}), 404
        if meta.get("gate_accepted") is not True:
            return jsonify({
                "ok": False,
                "error": (
                    f"{version} 未通过开发集统计闸门（accepted≠true），不能晋升。"
                    "请先在同一开发集跑闸门；只是回到历史版本请用回滚。"
                ),
            }), 400
        try:
            target = promote_strategy(
                project_root, version, approved_by=reviewer,
                force=False,
            )
        except FileNotFoundError as err:
            return jsonify({"ok": False, "error": str(err)}), 404
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "current": str(target), "version": version})

    @app.post("/api/rollback")
    def api_rollback():
        """历史版本回滚（配置 + 规则库快照一起回退）；与晋升闸门分开。"""
        data = request.get_json(silent=True) or {}
        version = str(data.get("version") or "").strip()
        if not version:
            return jsonify({"ok": False, "error": "缺少 version"}), 400
        if not re.fullmatch(r"v\d+\.\d+(?:-[A-Za-z0-9._-]+)?", version):
            return jsonify({"ok": False, "error": "非法策略版本号"}), 400
        reviewer = (data.get("reviewer") or "").strip()
        if not reviewer or len(reviewer) > 50:
            return jsonify({"ok": False, "error": "回滚必须填写确认人姓名"}), 400
        meta = _version_meta(version, _current_version())
        if not meta.get("exists"):
            return jsonify({"ok": False, "error": f"找不到策略版本: {version}"}), 404
        # EA-04（r855）：当前生效版本无需回滚；先判 current，避免被通用
        # “未生效草案/未过闸门/被拒版本”文案误伤（它并不需要回滚）。
        if meta.get("current"):
            return jsonify({
                "ok": False,
                "error": f"{version} 已是当前生效版本，无需回滚。",
                "current": True,
            }), 400
        # r841: feedback-generated, not-yet-active drafts are no longer a 400 here:
        # /api/rollback withdraws the draft (and its case) instead of promoting it.
        if not meta.get("can_rollback") and not meta.get("can_withdraw") and not meta.get("withdrawn"):
            return jsonify({
                "ok": False,
                "error": (
                    f"{version} 是未生效草案/未过闸门/被拒版本，不能当回滚目标；"
                    "只能回滚到曾经生效的历史版本。"
                ),
            }), 400
        try:
            from self_evolution import rollback_strategy  # noqa: PLC0415
            target = rollback_strategy(project_root, version, approved_by=reviewer)
        except FileNotFoundError as err:
            return jsonify({"ok": False, "error": str(err)}), 404
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        after_meta = _version_meta(version, _current_version())
        withdraw_evidence: Dict[str, Any] = {}
        if after_meta.get("withdrawn") and not meta.get("withdrawn"):
            try:
                withdraw_evidence = review_loop.record_draft_withdrawal(version, reviewer)
            except Exception as err:  # noqa: BLE001
                withdraw_evidence = {"ok": False, "error": f"{type(err).__name__}: {err}"}
        return jsonify({
            "ok": True, "current": str(target), "version": version, "rollback": True,
            "withdrawn": bool(after_meta.get("withdrawn")),
            "status": after_meta.get("status"), "can_rollback": bool(meta.get("can_rollback")),
            "withdraw_evidence": withdraw_evidence,
        })

    # ------------------------------------------------------------ 试剂登记表
    def _inventory():
        return LabInventory(project_root / "memory" / "lab_inventory.json")

    def _inventory_payload() -> Dict[str, Any]:
        inv = _inventory()
        items = inv.items()
        warnings = check_incompatibility(items, load_compat_rules())
        return {
            "ok": True,
            "items": items,
            "count": len(items),
            "warnings": warnings,
            "hazard_classes": list(HAZARD_CLASSES),
        }

    @app.get("/api/inventory")
    def api_inventory():
        """人工登记的试剂/物品 + 当前所有相容性提醒。"""
        return jsonify(_inventory_payload())

    @app.post("/api/inventory")
    def api_inventory_add():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name") or "").strip()
        if not name:
            return jsonify({"ok": False, "error": "试剂名称不能为空"}), 400
        aliases = data.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [a for a in aliases.replace("，", ",").split(",") if a.strip()]
        try:
            item = _inventory().upsert(
                name,
                aliases=aliases,
                hazard_class=str(data.get("hazard_class") or "inert"),
                state=str(data.get("state") or "liquid"),
                container=str(data.get("container") or ""),
                storage=str(data.get("storage") or ""),
                hazard=str(data.get("hazard") or ""),
                annotated_by=str(data.get("by") or ""),
                notes=str(data.get("notes") or ""),
            )
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        payload = _inventory_payload()
        payload["item"] = item
        return jsonify(payload)

    @app.delete("/api/inventory/<path:name>")
    def api_inventory_remove(name: str):
        if not _inventory().remove(name):
            return jsonify({"ok": False, "error": f"登记表里没有「{name}」"}), 404
        return jsonify(_inventory_payload())

    def _current_version() -> str:
        try:
            return str(json.loads(current_strategy.read_text(encoding="utf-8")).get("version") or "")
        except (OSError, json.JSONDecodeError):
            return ""

    def _version_meta(version: str, current: str) -> Dict[str, Any]:
        """版本的真实状态：闸门/审批人/能否晋升/能否回滚（给 GUI 与 DIY 用）。"""
        path = project_root / "versions" / f"strategy_{version}.json"
        meta: Dict[str, Any] = {
            "version": version, "exists": path.exists(), "current": version == current,
            "status": "unknown", "gate_accepted": None, "approved_by": "",
            "changes": [], "can_promote": False, "can_rollback": False,
        }
        if not path.exists():
            return meta
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return meta
        entries = [e for e in (data.get("change_log") or []) if isinstance(e, dict) and e.get("to") == version]
        entry = entries[-1] if entries else {}
        gate = entry.get("dev_metrics") or {}
        accepted = gate.get("accepted") if isinstance(gate, dict) else None
        status = str(entry.get("status") or "draft")
        meta.update({
            "status": status,
            "gate_accepted": accepted,
            "approved_by": str(entry.get("approved_by") or ""),
            "changes": list(entry.get("changes") or []),
            "origin": str(entry.get("origin") or ""),
            "review_id": str(entry.get("review_id") or ""),
            "event_id": str(entry.get("event_id") or ""),
            "feedback_id": str(entry.get("feedback_id") or ""),
            "withdrawn": status == "withdrawn",
        })
        # 晋升：必须 accepted=true 且不是被闸门拒的草案；回滚：只允许曾生效历史版本。
        meta["can_promote"] = bool(
            version != current and accepted is True
            and status not in ("rejected_by_dev_gate", "withdrawn")
        )
        # r791 修复（GUI验证 r799）：v0.13 active 但 gate=None/“待人工验收”，
        # 不能当回滚目标。只允许：明确过闸门 accepted=True 的历史生效版，
        # 或声明的生产基线 v0.9-rules-fast。
        meta["can_rollback"] = bool(
            version != current and (
                (accepted is True and status in ("active", "superseded", "retired"))
                or version == "v0.9-rules-fast"
            )
        )
        # r841: feedback-generated drafts (review auto bridge / manual feedback) can
        # be withdrawn through /api/rollback; ordinary draft versions still 400.
        meta["can_withdraw"] = bool(
            version != current
            and str(entry.get("origin") or "") in ("review_auto_feedback_r841", "manual_feedback_r841")
            and status in ("pending_human_confirmation", "rejected_by_dev_gate", "pending", "draft")
        )
        return meta

    @app.get("/api/versions")
    def api_versions():
        current = _current_version()
        versions = list_versions(project_root)
        return jsonify({
            "ok": True, "current": current, "versions": versions,
            "details": [_version_meta(v, current) for v in versions],
        })

    # ------------------------------------------------------------ 报告与评测

    @app.get("/api/report/<sample_id>")
    def api_report(sample_id: str):
        fmt = request.args.get("format", "json")
        path = _find_report_json(sessions_dir, sample_id, request.args.get("report_id"))
        if path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        if fmt == "md":
            md = path.with_suffix(".md")
            if not md.exists():
                return jsonify({"ok": False, "error": "Markdown 报告不存在"}), 404
            data = json.loads(path.read_text(encoding="utf-8"))
            report_id = data.get("report_id") or report_id_for_path(path, sessions_dir, data)
            return send_file(md, mimetype="text/markdown; charset=utf-8", as_attachment=True,
                             download_name=f"{report_download_base_name(report_id, sample_id)}_report.md")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["ok"] = True
        data["report_id"] = data.get("report_id") or report_id_for_path(path, sessions_dir, data)
        return jsonify(data)

    @app.get("/api/latest")
    def api_latest():
        """返回最近一次分析结果，便于刷新页面后继续看（也方便演示时恢复现场）。"""
        newest, newest_mtime = None, -1.0
        for path in sessions_dir.rglob("*_report.json"):
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if mtime > newest_mtime:
                newest, newest_mtime = path, mtime
        if newest is None:
            return jsonify({"ok": False, "error": "还没有任何分析结果"}), 404
        data = json.loads(newest.read_text(encoding="utf-8"))
        data["ok"] = True
        data["report_id"] = data.get("report_id") or report_id_for_path(newest, sessions_dir, data)
        return jsonify(data)

    @app.get("/api/compare")
    def api_compare():
        """把 reports/sessions 下所有结果汇总成一次评测，用于消融对比。"""
        labels_path = resolve_labels_path(project_root)
        if labels_path is None:
            return jsonify({
                "ok": False,
                "error": "找不到测试集标注文件，已尝试 data/"
                         + "、data/".join(LABEL_FILE_CANDIDATES),
            }), 400
        try:
            labels = load_labels(labels_path)
            predictions = load_predictions(sessions_dir)
            metrics = evaluate_run(labels, predictions, load_costs(sessions_dir))
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        return jsonify({"ok": True, "metrics": metrics})

    # ------------------------------------------------------------ 错误兜底

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"ok": False, "error": "接口不存在"}), 404

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"ok": False, "error": "文件过大，请上传 64 MB 以内的文件"}), 413

    @app.errorhandler(500)
    def server_error(err):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "服务器处理失败，请查看服务端日志"}), 500
        return err

    return app


def report_download_base_name(report_id: str, sample_id: str) -> str:
    """r866 P3：report_id 通常已含 sample_id，附件名不再重复拼 sample_id。"""
    rid = str(report_id or "").strip()
    sid = str(sample_id or "").strip()
    if not rid:
        return sid or "report"
    if not sid or rid == sid or rid.endswith("_" + sid) or rid.endswith(sid):
        return rid
    return f"{rid}_{sid}"


def _find_report_json(sessions_dir: Path, sample_id: str, report_id: str = ""):
    """按 sample_id 找报告；传 report_id 时精确寻址，否则选最新一份。"""
    sample_id = str(sample_id or "").strip()
    if not re.fullmatch(r"[\w.-]+", sample_id, flags=re.UNICODE) or sample_id in {".", ".."}:
        return None
    report_id = str(report_id or "").strip()
    if report_id and (not re.fullmatch(r"[\w.-]+", report_id, flags=re.UNICODE)
                      or report_id in {".", ".."}):
        return None

    if report_id:
        direct = sessions_dir / report_id
        candidates = []
        if direct.is_dir():
            candidates.append(direct / f"{sample_id}_report.json")
            candidates.extend(sorted(direct.glob("*_report.json")))
        for path in candidates:
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if data.get("sample_id") == sample_id and (
                not data.get("report_id") or data.get("report_id") == report_id
            ):
                return path
        # 旧报告没有 report_id 字段，使用稳定散列 ID 精确回查。
        for path in sessions_dir.rglob("*_report.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if data.get("sample_id") != sample_id:
                continue
            if report_id_for_path(path, sessions_dir, data) == report_id:
                return path
        return None

    candidates = [
        sessions_dir / sample_id / f"{sample_id}_report.json",
        sessions_dir / f"{sample_id}_report.json",
    ]
    candidates.extend(
        path for path in sessions_dir.glob(f"*_{sample_id}/*_report.json")
        if path.parent.name.endswith("_" + sample_id)
    )
    matches = [path for path in candidates if path.is_file()]
    return max(matches, key=lambda path: path.stat().st_mtime) if matches else None

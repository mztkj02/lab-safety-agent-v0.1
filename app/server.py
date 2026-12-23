"""本地 Web 服务：把命令行能力包装成界面可调用的接口。

启动：
    python src/main.py serve --port 8000
然后浏览器打开 http://127.0.0.1:8000
"""

import copy
import hashlib
import json
import logging
import math
import os
import re
import shutil
import socket
import sys
import ipaddress
from url_safety import is_local_http_host
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from urllib.parse import urlparse
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, g, jsonify, request, send_file, send_from_directory

PROJECT_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT_DEFAULT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from continuous_learning import CorrectionStore  # noqa: E402
from evaluate import evaluate_run, load_costs, load_labels, load_predictions  # noqa: E402
from events import EventStore, STATUSES, _finding_identity, report_id_for_path  # noqa: E402
from human_review_loop import HumanReviewLoop, _finding as _review_finding  # noqa: E402
from lab_memory import HAZARD_CLASSES, InventoryDataError, LabInventory  # noqa: E402
from llm import (  # noqa: E402
    anthropic_headers,
    anthropic_messages_url,
    build_anthropic_payload,
    describe_backend,
    is_anthropic_endpoint,
    load_llm_settings,
    public_llm_settings,
    validate_llm_settings,
)
from reagent_rules import check_incompatibility, load_rules as load_compat_rules  # noqa: E402
from pipeline import IMAGE_SUFFIXES, VIDEO_SUFFIXES, SafetyAnalysisPipeline  # noqa: E402
from ppe_exemption_policy import apply_ppe_exemption_to_findings  # noqa: E402
from models import EFFECTIVE_STATUSES  # noqa: E402
from risk_coverage_policy import apply_coverage_to_findings  # noqa: E402
import remote_access_r904  # noqa: E402  r904 单专属密钥远程访问（默认关闭）
import remote_access_control_r905  # noqa: E402  r905 本机界面自主开关
import accounts_r906  # noqa: E402  r906 多账号 / 登录会话（默认关闭）
import audit_r906  # noqa: E402  r906 写操作统一审计（默认关闭，随 accounts 安装）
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
import mainpath_wiring_r884 as mainpath_wiring  # noqa: E402
import cost_tracker_r885  # noqa: E402
from alert_escalation_runtime import EscalationRuntime  # noqa: E402
from analysis_observers_r896 import observe_after_analyze  # noqa: E402
from incidents import IncidentService  # noqa: E402
from risk_ledger import RiskLedger  # noqa: E402

ALLOWED_SUFFIXES = IMAGE_SUFFIXES | VIDEO_SUFFIXES

logger = logging.getLogger("labsafety.server")


def _actor(legacy: Any = "") -> Any:
    """当前写操作的操作人。

    accounts_r906 开启：只认登录会话（display_name → username，截断到 50 字符），
    忽略客户端传来的 reviewer/actor/by 等字段；拿不到会话用户就 fail-closed。
    accounts_r906 关闭：原样返回调用方按旧逻辑（请求体 / 默认值）算出的值，
    保证默认本地模式的行为完全不变。
    """
    if accounts_r906.is_enabled():
        user = accounts_r906.get_authenticated_user()
        if not isinstance(user, dict) or not user:
            raise ValueError("需要登录后操作")
        name = str(user.get("display_name") or "").strip() or str(user.get("username") or "").strip()
        if not name:
            raise ValueError("登录会话缺少可用的操作人名称")
        return name[:50]
    return legacy

#: r877：错误码 → 人话（原因 + 怎么办）。
#: 主表来自 configs/ux_copy_r875.json 的 errors 段（唯一文案源）；下面补 5 条界面/服务端本地码。
#: 接口返回里 error 字段保持原样（兼容旧测试/旧客户端），另加 error_code / error_hint 给界面直接用。
_EXTRA_ERROR_HINTS: Dict[str, Dict[str, str]] = {
    "missing_key": {
        "label": "还没填密钥",
        "reason": "这个接口需要 Key，但当前没有可用的 Key。",
        "action": "去「模型设置」把 Key 贴进 API Key 框，再点「测试连接」。",
    },
    "key_change_guard": {
        "label": "换了接口地址",
        "reason": "换了接口地址却沿用了旧 Key，程序拒绝把旧 Key 发到新地址。",
        "action": "在新地址那一栏重新贴一次 Key，再点「测试连接」。",
    },
    "bad_request": {
        "label": "请求内容不对",
        "reason": "参数或文件不合规，服务端没有受理这次请求。",
        "action": "换一张 jpg/png 图片重试；持续失败就重启本地服务再看提示。",
    },
    "busy": {
        "label": "分析队列忙",
        "reason": "同时排队的分析太多，这次没能排上。",
        "action": "等当前分析跑完再点一次；批量时不要并发提交。",
    },
    "internal": {
        "label": "系统内部出错",
        "reason": "分析流程里出现了未预期的异常，这次没有产出结果。",
        "action": "先重试一次；反复失败请把这一条截图发给维护者（详细堆栈只在日志里）。",
    },
    "budget_exhausted": {
        "label": "单次花费预算已停",
        "reason": "本次估算花费已达「单次花费上限」，或模型单价未知无法确认预算；已停止继续调用模型。",
        "action": "到「偏好设置」提高单次花费上限（或减少评测张数/换已知单价的模型）后再试；未知单价请先配置 model_prices_r885.json。",
    },
}

_FALLBACK_ERROR_HINTS: Dict[str, Dict[str, str]] = {
    "401": {"label": "密钥不被接受", "reason": "接口不认这个密钥：可能是没填、填错、或者被删了。",
            "action": "去「模型设置」重新贴一次密钥，点「测试连接」确认。"},
    "403": {"label": "没有权限", "reason": "密钥是对的，但这个账号没有权限用这个模型；也可能是当前网络被拦了。",
            "action": "先换一个模型名再试；还不行就换服务商，或者换个网络。"},
    "402": {"label": "额度不足", "reason": "这个账号的余额或额度用完了。",
            "action": "充值，或者换一个服务商 / 换便宜的模型。"},
    "404": {"label": "地址或模型名写错了", "reason": "接口地址或模型名写错了，最常见的是地址多了或少了 /v1。",
            "action": "照服务商文档核对「接口地址」和「模型名」两个框。"},
    "429": {"label": "请求太快被限流", "reason": "请求太快，被限流了。",
            "action": "等 1–2 分钟再试；批量跑就把并发调小。"},
    "timeout": {"label": "超时", "reason": "对方太久没回。大图、网络慢、模型排队都会这样。",
                "action": "先重试一次；还不行就换更快的模型，或把图片压小一点。"},
    "network": {"label": "断网", "reason": "本机连不上外网。",
                "action": "查网络或代理；用本地模型的话，看本地服务起没起。"},
    "json_parse": {"label": "返回格式不对", "reason": "模型回了话，但不是要求的格式，有时候会夹一句解释文字。",
                   "action": "重试一次；连续失败就换模型——便宜的小模型更容易这样。"},
}


def _ux_error_hints() -> Dict[str, Dict[str, str]]:
    """读取 ux_copy 的 errors 段；读不到就用内置兜底（测试/干净包也能工作）。"""
    hints: Dict[str, Dict[str, str]] = dict(_FALLBACK_ERROR_HINTS)
    path = PROJECT_ROOT_DEFAULT / "configs" / "ux_copy_r875.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        errors = raw.get("errors") if isinstance(raw, dict) else None
        if isinstance(errors, dict):
            for key, entry in errors.items():
                if isinstance(entry, dict):
                    hints[str(key)] = {
                        "label": str(entry.get("label") or ""),
                        "reason": str(entry.get("reason") or ""),
                        "action": str(entry.get("action") or ""),
                    }
    except (OSError, ValueError, TypeError):
        pass
    hints.update(_EXTRA_ERROR_HINTS)
    return hints


_UX_ERROR_HINTS = _ux_error_hints()


def llm_error_code(status: Any = None, message: str = "") -> str:
    """把 HTTP 状态码 / 异常文本归类成 ux_copy 的错误码。"""
    try:
        code = int(status) if status is not None else 0
    except (TypeError, ValueError):
        code = 0
    if code in (401, 403, 402, 404, 429):
        return str(code)
    if code in (529, 503, 500):
        return "429" if code == 529 else "internal"
    text = str(message or "")
    if "请先填写 API Key" in text:
        return "missing_key"
    if "重新输入 API Key" in text:
        return "key_change_guard"
    if "API Key" in text:
        return "missing_key"
    if "超时" in text or "timed out" in text.lower() or "timeout" in text.lower():
        return "timeout"
    if "timeout" in type(message).__name__.lower() or isinstance(message, TimeoutError):
        return "timeout"
    if "JSON" in text or "json" in text.lower():
        return "json_parse"
    if "Expecting value" in text or "Expecting " in text:
        return "json_parse"
    if "Name or service not known" in text or "getaddrinfo" in text or "Connection refused" in text:
        return "network"
    if "额度" in text or "余额" in text or "quota" in text.lower():
        return "402"
    return "internal"


def error_payload(code: str, message: str, detail: str = "", status: str = "") -> Dict[str, Any]:
    """统一错误响应：error 保持旧文案（兼容），error_code/error_hint 供界面渲染人话。"""
    hint = dict(_UX_ERROR_HINTS.get(code, _UX_ERROR_HINTS.get("internal", {})))
    hint["code"] = code
    if status:
        hint["status"] = status
    hint["detail"] = str(detail or message or "")
    return {"ok": False, "error": message, "error_code": code, "error_hint": hint}

#: 评测标注文件的候选名，按优先级排列。数据集重命名后保留旧名兼容。
LABEL_FILE_CANDIDATES = ("web_labels_test.csv", "labels_test.csv", "demo_labels_test.csv")

#: GUI「AI 透明」的只读证据快照。数字必须保留原评测口径，不能把探索性结果写成验收。
AI_OVERVIEW_STATIC: Dict[str, Any] = {
    "snapshot_at": "2026-12-21T18:50:00+08:00",
    "acceptance": {
        "status": "NO-GO",
        "label": "NO-GO · 未独立验收",
        "summary": "当前结果用于教学、探索和辅助复核，不能宣称准确率达标或验收通过；未识别到风险不代表现场安全。主链完整度 ≈60% 与完成度自评 ≈62% 是两个不同指标，都不是通过率。",
    },
    "sections": [
        {
            "id": "data", "title": "数据量与标注边界", "badge": "训练 / 探索数据",
            "source": "reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md",
            "items": [
                {"label": "干净新域 bbox 训练集", "value": "335 图 / 3100 框", "note": "container 2993 + heat_source 107；训练数据，不是独立测试集。"},
                {"label": "用户确认 bbox pilot15", "value": "15 图 / 94 框", "note": "71 容器 + 23 热源；Kimi 预标后经用户确认，但已用于选择融合权重。"},
                {"label": "扩大 56 张确认集", "value": "56 图 · 旧 GT 439 框 → GT v2 852 框", "note": "旧 GT 439（AI 预标）已被 GT v2（AI 重标 852 框）取代，两套不可比；均为 AI 标注、非 gold、非验收。"},
            ],
        },
        {
            "id": "vlm-bbox", "title": "VLM 视觉标框", "badge": "探索性 · 非验收",
            "source": "reports/fusion/bbox_methods_r871/gt_repair/gt_v2_r871.md",
            "items": [
                {"label": "含 Kimi 融合 · pilot15（当前 config 默认）", "value": "容器 AP50 .8451（TP 63 / 71）", "note": "deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0；同一 pilot 上 in-sample 选权重，结果偏乐观、非验收。"},
                {"label": "56 张 · GT v2 852 框（r871 重评）", "value": "容器 AP50 .3984（TP 446 / 852）", "note": "旧 GT 439 的 .4674 已作废；+3px 旧 .4852 → GT v2 .3032（不应启用）；GT v2 为 AI 重标、非 gold、非验收。"},
                {"label": "统一 prompt 单模型 · 56 张（r865 / r872）", "value": "Kimi .4044 · Qwen3.8-Omni .3049 · nemotron .2391 · DS-vision .2202 · DS latest .1628（归一化 .2360）· qwen2.5vl:3b .0117", "note": "旧 GT 439 尺、AI 预标 GT；只测 bbox，口径不同不可互比；探索性、非验收。"},
                {"label": "当前 .env 生效模型 · GLM-4V-Flash", "value": "bbox AP50 0.0000（TP 0 / 439，44 框）", "note": "r878 实测：解析 44.64%（25/56 有有效框）；风险漏报 38.7%、阴性自动 FP 80%（r865）；不能当自动判定引擎。"},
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
            "source": "reports/fusion/vlm_bench_r865/glm4v/REPORT.md",
            "items": [
                {"label": "当前 .env 模型 GLM-4V-Flash 风险（r865）", "value": "漏报 38.7%（12 / 31）· 阴性自动 FP 80.0%（32 / 40）", "note": "v3.1 长 prompt；r785 回溯诊断、非独立验收。"},
                {"label": "union + zoom 切片复核（r785 回溯）", "value": "保守漏报 6.45%（2 / 31）· 阴性自动 FP 15 / 40", "note": "v3.1 ∪ v3.2 + 3×3 切片 any-tile（r833）；r785 已参与设计，回溯诊断、非独立验收；auto10 / 人审34 / 无候选27，静默漏 2/31。"},
                {"label": "v3.1 单套 / union（r785 回溯）", "value": "12.9%（4 / 31） / 9.68%（3 / 31）", "note": "v3.1 阴性自动 FP 9/40；union FP 13/40；均为回溯，不等于总体漏报率。"},
                {"label": "gap 类型（零支持）", "value": "food_or_drink / container_bulging → 只允许 abstain / 人审", "note": "自动预测即违规；不能据此宣称召回率，漏报与 FP 是一对权衡。"},
            ],
        },
        {
            "id": "throughput", "title": "吞吐与延迟（r831–r835 + 视频 r876）", "badge": "离线实测 · 非验收",
            "source": "reports/fusion/resident_optimizer/throughput/throughput_v31_paced_long_r833.md",
            "items": [
                {"label": "VLM v3.1 · 90 帧 / 24 workers（r833）", "value": "in_stream 1.000 FPS · 含尾 0.817 FPS", "note": "p95 14.86s，max 27.10s；in_stream 是 r833 起的统一主口径，含尾是排空后的真实完成速度。"},
                {"label": "60 帧 · 8 / 16 / 32 workers（r831–r833）", "value": "in_stream 0.980 / 0.980 / 1.041 FPS", "note": "w8/w16 旧 mid5 窗口 1.023/1.046 仅作对照；w16 有 1 次 finish_reason=length 截断并 fail-closed 转人审；w32 含尾 0.875。"},
                {"label": "3 摄 × 1FPS gated · 16 workers（r835）", "value": "offered 3 FPS · VLM 1.207 次/s · 72 / 72 有效", "note": "多摄并发证据；到达→结果 p95 8.32s；非 SLA、非准确率。"},
                {"label": "视频上传 1FPS 逐帧（r876 合成视频）", "value": "w8 1.042 · w12 1.247 FPS（24 帧）；60 帧 w12 1.674 FPS", "note": "DS V4.1 Flash；GLM-4V-Flash w8 仅 0.605 FPS；measured_fps 含抽帧；无标注 GT、非准确率、非验收。"},
                {"label": "完整监控链路 ≥1 FPS", "value": "尚未验收", "note": "以上是带图 API / 视频实测，不含真实摄像头、规则、账本与 UI 全链；0.33 ms/帧 是编排估算（measured_fps=null），不是 FPS。"},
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
        "pilot15 的 84.51% 是 in-sample 探索性结果；56 张 GT v2 仅 .3984，不能宣称稳定达标；旧 GT .4674 已作废。",
        "当前 .env 默认 GLM-4V-Flash：bbox AP50 0.0000、风险漏报 38.7% / 阴性自动 FP 80%；不适合作为自动判定引擎。",
        "风险主链的人审队列、证据账本与 GUI 的完整桥接仍有断点；原型通过不等于生产整链通过。在线主链完整度 ≈60%、完成度自评 ≈62%（两个不同指标，非通过率）。",
        "r785 风险与 r833/r835 吞吐均为离线 / 回溯，不是独立验收；r878 评测基准 bbox56 仍为旧 GT 439。",
        "1 FPS 全链（真实视频/多摄 + 规则 + 账本）、全新独立人工 GT 与多帧时序告警仍待验证。",
    ],
    "next_steps": [
        "接入带视觉识图能力的大模型（如 Kimi K3.1 Pro、CommandCode DeepSeek V4.1 Flash），并先用「模型评测」真跑一小档（8 / 16 张）看 AP50 / 漏报 / 延迟 / 估算花费，再决定用哪个。",
        "按 r833/r835 的并发建议接真实视频 / 多摄做全链路长测：1 FPS 采样 → 门控 → VLM 池 → 复核。Kimi 已授权纳入默认离线 bbox 融合；实时全帧带图仍慢（mean 88.75s/请求），在线全帧只建议低比例 / 离线精标。",
        "补充独立未触碰人工 GT 与预注册评测（不在测试集上调参），并对 r785 / fresh60b 的 FP 疑点做人工核查后再改阈值。",
        "补齐人审、证据链、回滚与多帧告警闭环，达到独立验收后再更新 NO-GO。",
    ],
    "key_reports": [
        {"title": "当前优化交接与硬边界", "path": "reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md"},
        {"title": "GT v2 重建 852 框 + 全量重评（r871）", "path": "reports/fusion/bbox_methods_r871/gt_repair/gt_v2_r871.md"},
        {"title": "VLM 单模型横评 · Kimi 统一 prompt（r865）", "path": "reports/fusion/vlm_bench_r865/kimi/REPORT.md"},
        {"title": "VLM 单模型横评 · DeepSeek（r865）", "path": "reports/fusion/vlm_bench_r865/ds/REPORT.md"},
        {"title": "CC 视觉专用三模型 · 56 张横评（r872）", "path": "reports/fusion/vlm_bench_r865/cc_vision/TABLE_r872.md"},
        {"title": "模型评测引擎 56 张基准实测（r878）", "path": "reports/fusion/qa/MODEL_BENCHMARK_r878.md"},
        {"title": "v3.1 真实请求吞吐与编排 · 90 帧 w24（r833）", "path": "reports/fusion/resident_optimizer/throughput/throughput_v31_paced_long_r833.md"},
        {"title": "3 摄 × 1FPS 多摄吞吐（r835）", "path": "reports/fusion/resident_optimizer/throughput/throughput_v31_multicam_r835.md"},
        {"title": "视频上传 1FPS 真分析（r876）", "path": "reports/fusion/qa/VIDEO_ANALYSIS_r876.md"},
        {"title": "口径 / 一致性审计（r883）", "path": "reports/fusion/qa/AUDIT_CONSISTENCY_r883.md"},
        {"title": "端到端风险回放与证据链", "path": "reports/fusion/e2e_replay_dsv2_r799.md"},
        {"title": "现成 YOLO 融合结果", "path": "reports/fusion/resident_optimizer/yolo_rescue/ensemble_result_r808.md"},
        {"title": "带图 VLM 吞吐与容量方案（r809）", "path": "reports/fusion/resident_optimizer/throughput/throughput_r809.md"},
    ],
}

#: GUI「识别准确率（参考）」只读表。全部为内部实测、仅供参考、非验收；
#: 测试集与标注口径不同（pilot15 in-sample / 56 张 AI 预标 GT / r785 回溯 / r831 单时段吞吐），
#: 不能横向当成验收准确率。r838 刷新：Kimi 已获授权纳入多路融合（2026-12-21）。
MODEL_ACCURACY_STATIC: Dict[str, Any] = {
    "snapshot_at": "2026-12-21T18:50:00+08:00",
    "refresh": "r892",
    "title": "识别准确率（参考）",
    "disclaimer": (
        "仅供参考、非验收；测试集/口径不同（pilot15 为 in-sample 探索性结果；"
        "56 张独立确认为 AI 预标 GT、未经用户确认：旧 GT 439 已被 GT v2（852 框，AI 重标、非 gold）取代，"
        "旧尺与新尺不可比；r785 为回溯诊断；吞吐为单 key 单时段实测，非 SLA），"
        "不能横向比较，也不等于验收准确率；用户自加模型未实测。"
        "表内 bbox 融合、v3.1/union+zoom、r833/r835 吞吐均为离线评测；当前在线 /api/analyze 用你在「模型设置」"
        "配置的模型（.env 默认 glm-4v-flash），不代表在线效果；主链完整度 ≈60% 与完成度自评 ≈62% 是不同指标。"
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
            "note": "仅供参考；同一 pilot 上选权重/方案，in-sample 探索性、结果偏乐观；不是独立测试集，非验收。",
        },
        {
            "id": "confirmed56",
            "title": "56 张独立确认（AI 预标 GT：旧 439 尺 → GT v2 852 尺）",
            "note": "仅供参考；旧 GT 439 已被 GT v2 取代、两套不可比（旧尺 .4674 仅作历史对照）；GT v2 为 AI 重标 852 框、非 gold、非验收；含 Kimi 搜索为同一批 56 图 in-sample 搜参，仅用于诊断，不是验收。",
        },
        {
            "id": "single_model",
            "title": "统一 prompt 单模型横评 · 56 张（r865/r871/r872；AI 预标 GT，非验收）",
            "note": "仅供参考；统一 prompt、同一批 56 张（旧 GT 439 尺）；只测 bbox。风险 glm 38.7% / 80% 见 risk 组（r785 回溯、不同 prompt）。",
        },
        {
            "id": "risk",
            "title": "VLM 风险盲评 · r785 holdout（回溯，非独立验收）",
            "note": "仅供参考；r785 已参与 v3/v3.1/v3.2/并集/zoom 设计，属回溯诊断；保守漏报口径，不等于总体漏报率。",
        },
        {
            "id": "throughput",
            "title": "吞吐 · VLM v3.1 真实协议 @1FPS（r831–r835 + 视频 r876；非准确率）",
            "note": "仅供参考；单 key 单时段实测；r833 起主口径为 in_stream（旧 mid5 窗口 1.023/1.046 仅作对照）；测的是 API 请求吞吐 + 真实编排，不是准确率/召回验收，不是 SLA。",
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
            "test_set": "56 张 · 旧 GT 439（已过时；AI GT 未经用户确认）",
            "metric": "容器 AP50",
            "value": "33.66%",
            "note": "旧 GT 439 · 已过时（已被 GT v2 852 框取代，不可与 GT v2 比）；仅供参考；AI GT 非人工金标，pilot15 结论未站住；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "vlm-v3-yolo-confirmed56", "group": "confirmed56",
            "method": "VLM v3 + YOLO 融合",
            "test_set": "56 张 · 旧 GT 439（已过时；AI GT 未经用户确认）",
            "metric": "容器 AP50",
            "value": "36.73%",
            "note": "旧 GT 439 · 已过时（已被 GT v2 取代）；仅供参考；AI GT 非人工金标；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "kimi-only-confirmed56", "group": "confirmed56",
            "method": "Kimi Code 单源（Kimi K3.1 Pro）",
            "test_set": "56 张 · 旧 GT 439（已过时；AI 预标 GT 未经用户确认）",
            "metric": "容器 AP50（TP / 439）",
            "value": "31.57%（TP 218 / 439）",
            "note": "旧 GT 439 · 已过时（GT v2 下 Kimi-only 为 .2732）；仅供参考；Kimi 已授权纳入融合；Kimi Code 单源 56 张 AI GT（864 框）；AI GT 非人工金标、未经用户确认；探索性、非验收。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "nokimi-best-confirmed56", "group": "confirmed56",
            "method": "无 Kimi 同预算重搜最佳（r837）",
            "test_set": "56 张 · 旧 GT 439（已过时；AI GT 未经用户确认）",
            "metric": "容器 AP50（TP / 439）",
            "value": "42.90%（TP 266 / 439）",
            "note": "旧 GT 439 · 已过时（GT v2 下无 Kimi 重搜为 .3654）；仅供参考；r837 同预算无 Kimi 重搜 in-sample 最佳（v3 0.3 + yolo 1.6 + gdino 3.0 + owl 1.0，iou .51 max / 框数归一；3156 框）；r817 旧最佳 41.69%（TP 262 / 3531 框）仍作对照；56 张为 AI GT 未经用户确认；探索性、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "kimi-fusion-confirmed56", "group": "confirmed56",
            "method": "含 Kimi 多路融合（r837 最新搜索）",
            "test_set": "56 张 · 旧 GT 439（已过时；AI 预标 GT 未经用户确认）",
            "metric": "容器 AP50（TP / 439）",
            "value": "46.74%（TP 255 / 439）",
            "note": "旧 GT 439 · 已过时（GT v2 852 框下同配方为 .3984，见 gtv2-best-confirmed56）；仅供参考；Kimi 已授权；v3 0.45 + yoloWBF 0.4 + owl 0.1 + kimi 1.0，WBF avg / iou .38 / 框数归一，in-sample 搜参（1424 框）；较 r817 无 Kimi 旧最佳 .4169 +5.05pp，较同预算无 Kimi 重搜 .4290 +3.84pp（bootstrap 均差 +4.17pp，95% CI +0.97~+8.26pp，p=0.997）；AI GT 非人工金标、未经用户确认；探索性、非验收。",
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
            "id": "gtv2-best-confirmed56", "group": "confirmed56",
            "method": "含 Kimi 多路融合 · GT v2 852 框（r871 重评）",
            "test_set": "56 张 · GT v2 852 框（AI 重标、非 gold、非验收）",
            "metric": "容器 AP50（TP / 852）",
            "value": "0.3984（TP 446 / 852）",
            "note": "仅供参考；GT v2 为 AI 重标 852 框（r871），非 gold、非验收；同配方旧 GT 439 下 .4674 已作废、两套尺不可比；较 GT v2 无 Kimi 重搜 .3654 高 3.30pp；in-sample 搜参；探索性、非验收。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "gtv2-v3-confirmed56", "group": "confirmed56",
            "method": "VLM v3（GT v2 重评）",
            "test_set": "56 张 · GT v2 852 框（AI 重标）",
            "metric": "容器 AP50",
            "value": "0.2167",
            "note": "仅供参考；GT v2 852 框重评；旧 GT 439 的 33.66% 已作废；AI 重标 GT、非 gold、非验收；探索性。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "gtv2-kimi-only-confirmed56", "group": "confirmed56",
            "method": "Kimi Code 单源（GT v2 重评）",
            "test_set": "56 张 · GT v2 852 框（AI 重标）",
            "metric": "容器 AP50",
            "value": "0.2732",
            "note": "仅供参考；GT v2 852 框重评；旧 GT 439 的 31.57% 已作废；AI 重标 GT、非 gold、非验收；探索性。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "gtv2-nokimi-r817-confirmed56", "group": "confirmed56",
            "method": "无 Kimi · r817（GT v2 重评）",
            "test_set": "56 张 · GT v2 852 框（AI 重标）",
            "metric": "容器 AP50",
            "value": "0.3390",
            "note": "仅供参考；GT v2 重评；旧 GT 439 的 r817 无 Kimi 最佳 .4169 已作废；非 gold、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "gtv2-nokimi-research-confirmed56", "group": "confirmed56",
            "method": "无 Kimi 重搜（GT v2 重评）",
            "test_set": "56 张 · GT v2 852 框（AI 重标）",
            "metric": "容器 AP50",
            "value": "0.3654",
            "note": "仅供参考；GT v2 重评；旧 GT 439 的 .4290 已作废；非 gold、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "gtv2-plus3px-confirmed56", "group": "confirmed56",
            "method": "+3px 框外扩（旧坏 GT 红利）",
            "test_set": "56 张 · 旧 GT 439 .4852 → GT v2 852 框 0.3032",
            "metric": "容器 AP50",
            "value": "旧 .4852 → GT v2 0.3032（−9.52pp，不应启用）",
            "note": "仅供参考；旧 GT 下的 +3px 外扩是坏 GT 红利；GT v2 下从 .3984 跌到 .3032，不应启用；非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "gtv2-oracle-confirmed56", "group": "confirmed56",
            "method": "Oracle 覆盖（并集 / 方法集）",
            "test_set": "56 张 · 旧 GT 8 源并集 / 6 方法 / GT v2 6 方法",
            "metric": "IoU≥.5 覆盖上限（天花板，不是准确率）",
            "value": "旧 8 源并集 74.26%（326/439）· 旧 6 方法 68.79%（302/439）· GT v2 6 方法 66.08%（563/852）",
            "note": "仅供参考；oracle 是并集覆盖上限，不是模型结果；旧 GT 8 源并集 74.26% 不能写成 6 源；GT v2 下 6 方法 66.08%；非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-kimi-unified56", "group": "single_model",
            "method": "Kimi K3.1 Pro（统一 prompt，r865）",
            "test_set": "56 张 · 旧 GT 439（统一 prompt；非 gold）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.4044（TP 220 / 439，845 框）",
            "note": "仅供参考；56 张统一 prompt 下最强单模型；严格 JSON 56/56；AI 预标 GT、非 gold、非验收；探索性。",
            "includes_kimi": True, "kimi_authorized": True, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-qwen38omni-unified56", "group": "single_model",
            "method": "Qwen3.8-Omni（CC 视觉专用，r872）",
            "test_set": "56 张 · 旧 GT 439（统一 prompt）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.3049（TP 179 / 439）",
            "note": "仅供参考；CommandCode 视觉专用；统一 prompt 56 张；AI 预标 GT、非 gold、非验收；探索性。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-nemotron-unified56", "group": "single_model",
            "method": "nemotron-3.5-super-vl（CC 视觉专用，r872）",
            "test_set": "56 张 · 旧 GT 439（统一 prompt）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.2391（TP 147 / 439）",
            "note": "仅供参考；CommandCode 视觉专用；统一 prompt 56 张；AI 预标 GT、非 gold、非验收；探索性。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-dsvision-unified56", "group": "single_model",
            "method": "DeepSeek-Vision（CC 视觉专用，r872）",
            "test_set": "56 张 · 旧 GT 439（统一 prompt）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.2202（TP 124 / 439）",
            "note": "仅供参考；CommandCode 视觉专用；统一 prompt 56 张；AI 预标 GT、非 gold、非验收；探索性。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-ds-latest-unified56", "group": "single_model",
            "method": "DeepSeek V4.1 latest（统一 prompt，r865）",
            "test_set": "56 张 · 旧 GT 439（统一 prompt）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.1628（TP 102 / 439）",
            "note": "仅供参考；统一 prompt（像素措辞）；显式 0–1000 归一化措辞见单列 .2360（TP 132，780 框，r871）；AI 预标 GT、非 gold、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-ds-latest-normalized56", "group": "single_model",
            "method": "DeepSeek V4.1 latest + 显式 0–1000 归一化措辞（r871）",
            "test_set": "56 张 · 旧 GT 439（统一 prompt）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.2360（TP 132 / 439，780 框）",
            "note": "仅供参考；显式 0–1000 归一化措辞把 DS latest 从 .1628 提到 .2360；AI 预标 GT、非 gold、非验收；探索性。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-qwen25vl3b-unified56", "group": "single_model",
            "method": "本地 qwen2.5vl:3b（统一 prompt）",
            "test_set": "56 张 · 旧 GT 439（统一 prompt）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.0117（TP 13 / 439）",
            "note": "仅供参考；本地 ollama 小模型；统一 prompt 56 张；AI 预标 GT、非 gold、非验收；探索性。qwen3-vl:8b 仅小样本尝试 9/12，不作结论。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "single-glm4vflash-bbox56", "group": "single_model",
            "method": "GLM-4V-Flash（当前 .env 生效模型，r878）",
            "test_set": "56 张 · 旧 GT 439（r878 基准包）",
            "metric": "容器 AP50（TP / 439）",
            "value": "0.0000（TP 0 / 439，44 框）",
            "note": "仅供参考；当前 .env 生效模型；解析 44.64%（25/56 有有效框）→ 54 张无有效框；AI 预标 GT、非 gold、非验收；探索性。",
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
            "id": "glm4v-risk-r865", "group": "risk",
            "method": "GLM-4V-Flash 风险盲评（v3.1 长 prompt，r865；当前 .env 生效模型）",
            "test_set": "r785 holdout（71 张 / 31 阳性 / 40 阴性）",
            "metric": "漏报率 / 阴性自动 FP（越低越好）",
            "value": "漏报 38.7%（12/31）· 阴性自动 FP 80.0%（32/40）",
            "note": "仅供参考；当前 .env 生效模型；与 v2 同为 38.7% 漏报但阴性自动 FP 80%；r785 回溯诊断、非独立验收；探索性。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "v31-throughput-w8", "group": "throughput",
            "method": "VLM v3.1 真实协议 · 8 workers",
            "test_set": "paced 60 帧 @1FPS（r831；r833 统一主口径 in_stream）",
            "metric": "严格完整帧 / in_stream FPS",
            "value": "60/60 · 0.980 FPS（in_stream）",
            "note": "单 key 单时段实测；in_stream 主口径 0.980 FPS（旧 mid5 窗口 1.023 FPS 仅作对照）；尾帧排空 5.37s，延迟 mean 6.00s / p95 10.00s；吞吐参考、非准确率、非 SLA、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "v31-throughput-w16", "group": "throughput",
            "method": "VLM v3.1 真实协议 · 16 workers",
            "test_set": "paced 60 帧 @1FPS（r831；r833 统一主口径 in_stream）",
            "metric": "严格完整帧 / in_stream FPS",
            "value": "59/60 · 0.980 FPS（in_stream）",
            "note": "单 key 单时段实测；in_stream 0.980 FPS（旧 mid5 窗口 1.046 仅作对照）；1 次 finish_reason=length 截断 → 严格失败并 fail-closed 转人审；尾帧排空 8.58s；吞吐参考、非准确率、非 SLA、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "v31-throughput-w24", "group": "throughput",
            "method": "VLM v3.1 真实协议 · 24 workers（90 帧）",
            "test_set": "paced 90 帧 @1FPS（r833）",
            "metric": "in_stream FPS / 含尾 FPS",
            "value": "90/90 · 1.000 FPS（in_stream；含尾 0.817）",
            "note": "单 key 单时段实测；p95 14.86s，max 27.10s；in_stream 1.000 FPS，含尾排空 0.817 FPS；吞吐参考、非准确率、非 SLA、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "v31-throughput-w32", "group": "throughput",
            "method": "VLM v3.1 真实协议 · 32 workers（60 帧）",
            "test_set": "paced 60 帧 @1FPS（r833）",
            "metric": "in_stream FPS / 含尾 FPS",
            "value": "60/60 · 1.041 FPS（in_stream；含尾 0.875）",
            "note": "单 key 单时段实测；in_stream 1.041 FPS，含尾 0.875 FPS；吞吐参考、非准确率、非 SLA、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "multicam-r835-throughput", "group": "throughput",
            "method": "3 摄 × 1FPS gated · 16 workers（r835 多摄）",
            "test_set": "3 摄 × 1 FPS · 180 帧（offered 3 FPS）",
            "metric": "VLM 成功调用 / 到达→结果 p95",
            "value": "offered 3 FPS · VLM 1.207 次/s · 72/72 有效",
            "note": "仅供参考；3 摄 × 1FPS、gated、16 workers：VLM 72 次 1.207 次/s，到达→结果 p95 8.32s；非 SLA、非准确率、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
        {
            "id": "video-1fps-r876-throughput", "group": "throughput",
            "method": "视频上传 1FPS 逐帧（r876 合成视频 24/60 帧）",
            "test_set": "r876 合成视频 640×640（无标注 GT，行为观测）",
            "metric": "measured_fps（帧数 / 墙钟，含抽帧）",
            "value": "DS V4.1 Flash w8 1.042 · w12 1.247 FPS（24 帧）；60 帧 w12 1.674 FPS",
            "note": "仅供参考；r876 合成视频实测；glm-4v-flash w8 24 帧 0.605 FPS（免费档慢）；measured_fps 含抽帧；无标注 GT、非准确率、非验收。",
            "includes_kimi": False, "exploratory": True, "acceptance": "参考 · 非验收",
        },
    ],
    "key_reports": [
        {"title": "GT v2 重建 852 框 + 全量重评（r871）", "path": "reports/fusion/bbox_methods_r871/gt_repair/gt_v2_r871.md"},
        {"title": "VLM 单模型横评 · Kimi 统一 prompt（r865）", "path": "reports/fusion/vlm_bench_r865/kimi/REPORT.md"},
        {"title": "VLM 单模型横评 · DeepSeek latest / fast（r865）", "path": "reports/fusion/vlm_bench_r865/ds/REPORT.md"},
        {"title": "VLM 风险盲评 · GLM-4V-Flash（r865）", "path": "reports/fusion/vlm_bench_r865/glm4v/REPORT.md"},
        {"title": "CC 视觉专用三模型 · 56 张横评（r872）", "path": "reports/fusion/vlm_bench_r865/cc_vision/TABLE_r872.md"},
        {"title": "DeepSeek 显式 0–1000 归一化措辞（r871）", "path": "reports/fusion/bbox_methods_r871/grid/REPORT.md"},
        {"title": "模型评测引擎 56 张基准实测（r878）", "path": "reports/fusion/qa/MODEL_BENCHMARK_r878.md"},
        {"title": "风险判读基准 71 张（r887）", "path": "reports/fusion/qa/BENCHMARK_RISK_r887.md"},
        {"title": "v3.1 真实请求吞吐与编排 · 90 帧 w24（r833）", "path": "reports/fusion/resident_optimizer/throughput/throughput_v31_paced_long_r833.md"},
        {"title": "3 摄 × 1FPS 多摄吞吐（r835）", "path": "reports/fusion/resident_optimizer/throughput/throughput_v31_multicam_r835.md"},
        {"title": "视频上传 1FPS 真分析（r876）", "path": "reports/fusion/qa/VIDEO_ANALYSIS_r876.md"},
        {"title": "多模型 / API Key 管理（r888）", "path": "reports/fusion/qa/MULTIMODEL_r888.md"},
        {"title": "口径 / 一致性审计（r883）", "path": "reports/fusion/qa/AUDIT_CONSISTENCY_r883.md"},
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
    r"(?<![A-Za-z0-9_:/\\])[A-Za-z]:[\\/][^\s，,；;。)\u4e00-\u9fff\"'<>]+"
)
#: UNC（\\server\share\file）。r896 S1-03。
_UNC_PATH_RE = re.compile(
    r"\\\\[^\\/\s]+[\\/][^\s，,；;。)\u4e00-\u9fff\"'<>]+"
)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """r896 S2-11：设置页「测试连接」不跟随 3xx，避免 Authorization 被带去别的地址。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _DispatchPreviewSkip(Exception):
    """调度器关闭时跳过真实候选预览（已写入 enabled:false 的 dispatch 块）。"""


_SETTINGS_TEST_OPENER_LOCK = threading.Lock()
_YOLO_CORRECTION_LOCK = threading.RLock()
_PDF_RENDER_LOCK = threading.Lock()


def _sanitize_note(text: str) -> str:
    """把 notes 里的本机 Windows 绝对路径替换为占位词（不隐藏相对仓库路径）。"""
    value = _LOCAL_PATH_RE.sub("（本机路径）", text or "")
    return _UNC_PATH_RE.sub("（本机路径）", value)


def _pagination_args(default_limit: int = 200, max_limit: int = 1000) -> tuple[int, int]:
    """r896 UI3-16/UI4-07：解析 limit/offset（cursor 是 offset 的整数字符串别名）。

    非法/负数 raise ValueError，由调用方转 400。limit 超过 max_limit 时收敛，保持旧上限。
    """
    raw_limit = request.args.get("limit")
    raw_offset = request.args.get("offset")
    raw_cursor = request.args.get("cursor")
    try:
        limit = default_limit if raw_limit in (None, "") else int(raw_limit)
        if raw_offset not in (None, ""):
            offset = int(raw_offset)
        elif raw_cursor not in (None, ""):
            offset = int(raw_cursor)
        else:
            offset = 0
    except (TypeError, ValueError):
        raise ValueError("limit / offset 必须是整数")
    if limit < 1:
        raise ValueError("limit 必须 >= 1")
    if offset < 0:
        raise ValueError("offset 不能为负")
    return min(limit, max_limit), offset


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


def _pending_review_count(findings: Any, review_loop: Any = None) -> int:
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
    seen: set = set()
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        # 与 EventStore.import_report 同一套身份：同 finding_id/同稳定签名只入一条。
        identity = _finding_identity(finding)
        if identity in seen:
            continue
        seen.add(identity)
        # import_report 并不把 finding.reviewer 写进 events（events.reviewer 只能由复核动作写），
        # 所以这里不能再按 finding.reviewer 过滤，否则 summary 会比 /api/events 队列少。
        status = str(finding.get("status") or "pending").strip().lower()
        if status in {"rejected", "resolved"}:
            continue
        # r896 R883-P2-6 handoff：传入 review_loop 时套用与 /api/events/review-queue
        # 完全相同的 _reasons（含 record_only、abstain、低置信度）口径。
        if review_loop is not None:
            try:
                _reasons, _, _ = review_loop._reasons({
                    "finding": finding,
                    "status": finding.get("status"),
                    "confidence": finding.get("confidence", finding.get("conf")),
                    "needs_human_review": finding.get("needs_human_review"),
                })
            except Exception:  # noqa: BLE001 - 口径函数异常时退回旧计数，不让分析失败
                _reasons = ["fallback"]
            if not _reasons:
                continue
        n += 1
    return n


def normalize_sample_stem(stem: Any) -> str:
    """r884 P1-4：把上传文件名 stem 归一成 ``safe_sample_id`` 允许的字符集（``[\\w.-]+``）。

    浏览器/手机常见名 ``IMG_1234 (1)``、``实验 照片 #2`` 里的空格/括号/# 会让
    sample_id 过不了寻址校验（分析成功但报告/反馈/媒体全 404）。这里只做最小归一：
    非法字符 → ``_``；折叠连续 ``.``/``_``；去首尾 ``._-``；限制 80 字符。
    """
    text = str(stem or "").strip()
    text = re.sub(r"[^\w.-]+", "_", text, flags=re.UNICODE)
    text = re.sub(r"_{2,}", "_", text)
    text = re.sub(r"\.{2,}", ".", text)
    text = text.strip("._-")
    if len(text) > 80:
        text = text[:80].rstrip("._-")
    return text or "sample"


def _analysis_report_from_payload(payload: Dict[str, Any]):
    """r884 P1-1：用后处理后的 payload 重建 AnalysisReport，供 ``_render_markdown`` 重渲染。

    PPE 豁免 / coverage 标注 / r884 失败事件 / 判官三态都在 pipeline 落盘之后做；
    之前只重写了 JSON，Markdown 仍是旧结论。这里用同一份最终 findings 重新生成 MD。
    """
    from dataclasses import fields
    from models import AgentTrace, AnalysisReport, RiskFinding

    trace_fields = {f.name for f in fields(AgentTrace)}
    report_fields = {f.name for f in fields(AnalysisReport)}
    traces = []
    for item in payload.get("traces") or []:
        if isinstance(item, dict):
            traces.append(AgentTrace(**{k: v for k, v in item.items() if k in trace_fields}))
    findings = [RiskFinding.from_dict(f) for f in (payload.get("findings") or []) if isinstance(f, dict)]
    known = {k: v for k, v in payload.items() if k in report_fields and k not in ("findings", "traces")}
    known.setdefault("sample_id", str(payload.get("sample_id") or "sample"))
    known.setdefault("input_path", str(payload.get("input_path") or ""))
    known.setdefault("scenario", str(payload.get("scenario") or ""))
    known.setdefault("mode", str(payload.get("mode") or "api"))
    known.setdefault("strategy_version", str(payload.get("strategy_version") or "unknown"))
    known.setdefault("generated_at", str(payload.get("generated_at") or ""))
    known.setdefault("disclaimer", str(payload.get("disclaimer") or "本结果用于教学与辅助分析，必须人工复核；未识别到风险不等于场景安全。"))
    known.setdefault("analysis_mode", str(payload.get("analysis_mode") or "multi_agent"))
    known.setdefault("config", payload.get("config") if isinstance(payload.get("config"), dict) else {})
    known["findings"] = findings
    known["traces"] = traces
    return AnalysisReport(**{k: v for k, v in known.items() if k in report_fields})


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
    # r896 S1-04：config 不可读时写接口会 409，界面不能再把行标成可编辑。
    can_edit = bool(config_loaded) and status != "excluded"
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


def _fusion_primary_weight(item: Dict[str, Any], default: float = 0.3) -> float:
    """Canonical fusion weight: ``weight`` first, then ``weight_for_fusion`` (R2-S2-04).

    与 bbox_fusion._normalise_entry / _load_registry_user_models 同一优先级；
    网关状态与在线调权的 before/after 都必须用它，不能再优先旧字段。
    """
    raw = item.get("weight")
    if raw is None:
        raw = item.get("weight_for_fusion")
    if raw is None:
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _builtin_for_settings_model(model: str, provider: str) -> str:
    """当前设置的模型若与某路内置来源同源，返回该内置来源名（仅作提醒，不阻止登记）。"""
    low_model = (model or "").lower()
    low_provider = (provider or "").lower()
    if "kimi" in low_model or low_provider == "kimicode":
        return "kimi_vlm"
    if "deepseek" in low_model or low_provider == "commandcode":
        return "deepseek_vlm"
    return ""


def _registry_entry_user_eligible(entry: Dict[str, Any]) -> bool:
    """与 bbox_fusion._registry_entries / model_gateway.fusion_sources_from_registry
    同一套 eligibility：capabilities 含 bbox/vision 且未显式 fusion_source=false。

    R2-S2-03：视图过滤与写入端（_fusion_find_target）必须共用这一口径。
    """
    caps = entry.get("capabilities") or []
    if isinstance(caps, str):
        caps = [caps]
    if not ({"bbox", "vision"} & {str(c).lower() for c in caps}):
        return False
    return entry.get("fusion_source") is not False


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
        # 与 bbox_fusion._registry_entries / model_gateway.fusion_sources_from_registry 同一套
        # eligibility：capabilities 不含 bbox/vision、或显式 fusion_source=false 的条目不加载。
        # r896 S1-05 / S2-03。
        if not _registry_entry_user_eligible(entry):
            continue
        ref = entry.get("tested_accuracy_ref")
        ref = ref if isinstance(ref, dict) else {}
        # R2-S1-02：与 model_gateway._is_tested 同口径（ref.tested 优先，否则看顶层 tested）。
        tested = bool(ref.get("tested")) if "tested" in ref else bool(entry.get("tested"))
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
        # 与 bbox_fusion._normalise_entry 同优先级：weight 优先于 weight_for_fusion。r896 S2-10。
        raw_weight = entry.get("weight") if entry.get("weight") is not None else entry.get("weight_for_fusion")
        try:
            weight = float(raw_weight) if raw_weight is not None else user_weight
        except (TypeError, ValueError):
            weight = user_weight
        excluded = entry.get("excluded") is True or str(entry.get("status") or "").strip().lower() == "excluded"
        kind = str(entry.get("kind") or "local_weights")
        out.append({
            # r838 G6：registry 源名与运行时（bbox_fusion.load_sources / WBF 归因）一致，直接用 <id>；
            # 否则按页面提示用同名去 configs/fusion_sources.json:user_models 覆盖时，GUI 会出现两行。
            "name": eid or f"user_registry:{len(out)}",
            "label": label,
            # r896 S1-06：保留原始 kind（api/local_weights/local_endpoint），
            # _fusion_source_view 才能用与 runtime 相同的路径判断 runtime_available。
            "family": "user", "kind": kind, "source_type": "user",
            "origin": "model_registry",
            "weight": weight,
            "enabled": entry.get("enabled", True) is not False,
            "local": kind != "api",
            "tested": tested,
            "tested_on_pilot15_ap50": ap,
            "pilot15_exploratory": True,
            "status": "excluded" if excluded else ("available" if tested else "untested"),
            "excluded": excluded,
            "model": str(entry.get("model") or ""),
            "provider": str(entry.get("provider") or entry.get("baseURL") or ""),
            "notes": notes,
            "weights_paths": entry.get("weights_paths") if isinstance(entry.get("weights_paths"), list) else [],
            # R2-S1-02：runtime (_is_available/_fusion_status) 还需要这些字段；旧投影把它们
            # 丢掉后，带 api_key_env / 缺失 preds_path 的条目会显示成 runtime_available=True。
            "preds_path": entry.get("preds_path"),
            "api_key_env": entry.get("api_key_env"),
            "requires_env": entry.get("requires_env"),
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
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"http", "https"} or not host:
        raise ValueError("接口地址必须是完整的 http(s) URL")
    if (parsed.scheme == "http" and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1"
            and not is_local_http_host(host)):
        if True:
            # R3-LLM-02 + R4-LF-01：远程 http 明文；SAFETY_ALLOW_PRIVATE_LLM=1 仍是逃生门。
            raise ValueError("远程 http:// 会明文发送 API Key 与图片；请改用 https://（本机回环可用 http）")
    if os.getenv("SAFETY_ALLOW_PRIVATE_LLM") == "1":
        return value
    if host == "localhost" or host.endswith(".local"):
        raise ValueError("默认禁止 localhost/链路本地接口；如确需本地模型请设置 SAFETY_ALLOW_PRIVATE_LLM=1")

    def _blocked(ip: "ipaddress._BaseAddress") -> bool:
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        return bool(ip.is_private or ip.is_loopback or ip.is_link_local
                    or ip.is_reserved or ip.is_multicast or ip.is_unspecified or not ip.is_global)

    def _reject() -> None:
        raise ValueError("默认禁止私网/链路本地接口；如确需本地模型请设置 SAFETY_ALLOW_PRIVATE_LLM=1")

    # 字面量 IP（含 ::ffff:127.0.0.1）。r896 S1-01。
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if _blocked(ip):
            _reject()
        return value

    # 整数/十六进制/八进制/省略段 IPv4（如 2130706433、0x7f000001、127.1）——
    # ipaddress.ip_address 拒绝它们，但系统解析器/浏览器会当 127.0.0.1。
    try:
        literal = socket.inet_ntoa(socket.inet_aton(host))
    except (OSError, ValueError):
        literal = ""
    if literal:
        if _blocked(ipaddress.ip_address(literal)):
            _reject()
        return value

    # 域名：解析到的**每一个**地址都必须是公网，否则拒绝（防 localhost./nip.io/内网 DNS）。
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        infos = []
    for info in infos:
        try:
            addr = info[4][0].split("%", 1)[0]
        except (ValueError, IndexError, TypeError):
            continue
        try:
            ip_from_dns = ipaddress.ip_address(addr)
        except ValueError:
            continue
        if _blocked(ip_from_dns):
            _reject()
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

    def _all_pending_review_events() -> list:
        """r896 UI3-16：完整复核队列（旧 list_pending 内部 cap 1000，会让 total 截断）。

        分页扫 EventStore（稳定 ORDER BY created_at DESC, rowid DESC），逐条套
        review_loop._reasons / confirmed 已复核 / record_only 的同一成员规则并补齐视图字段。
        """
        pending: list = []
        _off = 0
        while True:
            chunk = event_store.list_events(limit=1000, offset=_off)
            if not chunk:
                break
            for event in chunk:
                if str(event.get("status") or "") in ("rejected", "resolved"):
                    continue
                if event.get("status") == "confirmed" and (event.get("reviewed_at") or event.get("reviewer")):
                    continue
                reasons, confidence, confidence_problem = review_loop._reasons(event)
                if not reasons:
                    continue
                finding = _review_finding(event)
                reason_detail = str(finding.get("human_review_reason") or "").strip()
                suggestion = str(
                    finding.get("human_review_prompt") or finding.get("recommendation") or ""
                ).strip() or "请核对原始证据，然后确认、驳回或修改风险类型。"
                event.update({
                    "confidence": confidence,
                    "confidence_problem": confidence_problem,
                    "review_reasons": reasons,
                    "review_reason": reason_detail or ", ".join(reasons),
                    "suggestion": suggestion,
                    "review_suggestion": suggestion,
                    "evidence_chain": finding.get("evidence_chain") or [],
                })
                pending.append(event)
            _off += len(chunk)
            if len(chunk) < 1000:
                break
        return pending

    def _filter_pending_events(pending: list, *, status: str, sample_id: str,
                               severity: str, query: str) -> list:
        def _ok(event: dict) -> bool:
            if status and event.get("status") != status:
                return False
            if sample_id and event.get("sample_id") != sample_id:
                return False
            if severity and event.get("severity") != severity:
                return False
            if query and query.lower() not in str(event.get("sample_id") or "").lower():
                return False
            return True
        return [event for event in pending if _ok(event)]

    _ct01_pool = PipelinePool(
        max_size=int(os.getenv("SAFETY_PIPELINE_MAX_SIZE", "4")),
        global_limit=int(os.getenv("SAFETY_PIPELINE_GLOBAL_LIMIT", "2")),
        project_limit=int(os.getenv("SAFETY_PIPELINE_PROJECT_LIMIT", "1")),
        acquire_timeout=float(os.getenv("SAFETY_PIPELINE_ACQUIRE_TIMEOUT", "5")),
        factory=lambda *args, **kwargs: SafetyAnalysisPipeline(*args, **kwargs),
    )
    # r896 CT-01：pipeline 的 llm 在真正发请求前要经过预算门（用线程局部 run 识别本次 analyze）。
    # 放在池的 factory 上而不是 runtime.py：validate 阶段拿到的每个 pipeline 都装一次 wrapper。
    _ct01_base_factory = _ct01_pool._factory

    def _ct01_pool_factory(*args, **kwargs):
        _pipe = _ct01_base_factory(*args, **kwargs)
        try:
            _ct01_install_budget_llm(getattr(_pipe, "llm", None))
        except Exception:  # noqa: BLE001 - 守卫装不上不能弄坏正常分析（分析入口另有 preflight）
            logger.warning("ct01 budget guard install failed")
        return _pipe

    _ct01_pool._factory = _ct01_pool_factory
    app.config["PIPELINE_POOL"] = _ct01_pool

    # ---- r896 P2 handoff (PREFS-04/PREFS-10): default-path escalation + incident/ledger producers ----
    try:
        app.config["INCIDENT_SERVICE"] = IncidentService(project_root / "reports" / "incidents.sqlite3")
    except Exception:  # noqa: BLE001 - a broken optional observer must not block app startup
        logger.exception("incident service init failed")
        app.config["INCIDENT_SERVICE"] = None
    try:
        app.config["RISK_LEDGER"] = RiskLedger(
            enabled=True, path=str(project_root / "reports" / "risk_ledger.sqlite3")
        )
    except Exception:  # noqa: BLE001
        logger.exception("risk ledger init failed")
        app.config["RISK_LEDGER"] = None
    _esc_runtimes: Dict[str, Any] = {}
    _esc_runtimes_lock = threading.Lock()

    def _esc_env_number(name: str, default: float) -> float:
        try:
            value = float(os.getenv(name, "") or default)
        except (TypeError, ValueError):
            return default
        return value if math.isfinite(value) and value >= 0 else default

    def _deliver_escalation_message(message: Dict[str, Any]) -> bool:
        """Optional PREFS-01 webhook delivery for reminder/escalation messages.

        If notifications are disabled (or no webhook is configured) the reminder is
        still visible in the in-app alert feed, so return True (accepted by the
        in-app channel).  Never include the webhook URL in the message/audit.

        R2-S1-03：必须返回 webhook 的「实际送达结果」而不是异步入队的 bool。
        notifier_r885.notify 返回 ok=False（HTTP 500/超时/provider errcode 等）时，
        EscalationRuntime 会记 notification_failed 并按 max_send_attempts 重试。
        """
        try:
            prefs = mainpath_wiring.effective_prefs()
            url = str(prefs.get("notify_webhook") or "")
            if prefs.get("notify_enabled") is not True or not url:
                return True
            kind = str(message.get("kind") or "reminder")
            alert_id = str(message.get("alert_id") or "")
            risk = str(message.get("risk_type") or "")
            event = {
                "title": ("LabScope 告警升级：" if kind == "escalation" else "LabScope 告警提醒：") + alert_id,
                "message": (f"告警 {alert_id} 已升级（超过确认时限），请立即人工处理。"
                            if kind == "escalation" else
                            f"告警 {alert_id} 尚未确认，请查看告警升级面板并确认/处置。"),
                "risk_type": risk, "risk_types": [risk] if risk else [],
                "report_id": str(message.get("source_report_id") or ""), "alert_id": alert_id,
            }
            import notifier_r885

            outcome = notifier_r885.notify(
                event, {"notify_enabled": True, "notify_webhook": url}
            )
            return bool(isinstance(outcome, dict) and outcome.get("ok"))
        except Exception as err:  # noqa: BLE001 - a delivery error must not kill the escalation worker
            logger.warning("alert escalation webhook dispatch failed: %s", type(err).__name__)
            return False

    def _escalation_runtime():
        base = Path(app.config.get("ALERT_STATE_DIR") or (project_root / "reports" / "alerts_r884"))
        key = os.path.normcase(os.path.abspath(str(base)))
        with _esc_runtimes_lock:
            runtime = _esc_runtimes.get(key)
            if runtime is None:
                first = _esc_env_number("SAFETY_ALERT_FIRST_REMINDER_S", 30.0)
                escalate = _esc_env_number("SAFETY_ALERT_ESCALATE_AFTER_S", 120.0)
                interval_raw = os.getenv("SAFETY_ALERT_REMINDER_INTERVAL_S")
                interval = _esc_env_number("SAFETY_ALERT_REMINDER_INTERVAL_S", first) if interval_raw else None
                try:
                    max_reminders = max(0, int(os.getenv("SAFETY_ALERT_MAX_REMINDERS", "3")))
                except (TypeError, ValueError):
                    max_reminders = 3
                try:
                    max_attempts = max(1, int(os.getenv("SAFETY_ALERT_MAX_SEND_ATTEMPTS", "3")))
                except (TypeError, ValueError):
                    max_attempts = 3
                runtime = EscalationRuntime(
                    base, first_reminder_s=first, escalate_after_s=escalate,
                    max_reminders=max_reminders, reminder_interval_s=interval,
                    sender=_deliver_escalation_message, max_send_attempts=max_attempts,
                )
                _esc_runtimes[key] = runtime
            return runtime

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
        # r896 S2-13：Origin: null（sandboxed iframe / data: / file:）的 hostname 为 None，
        # 旧写法 (origin_host and ...) 会把它当「没有 Origin」放过。有 Origin 就必须是允许的主机。
        if host not in allowed_hosts or (origin is not None and (not origin_host or origin_host.lower() not in allowed_hosts)):
            return jsonify({"ok": False, "error": "Host/Origin 不在允许列表"}), 403

    # r906: 多账号登录门禁 + 统一操作审计必须成对安装，且与 r904 单密钥门禁互斥
    # （accounts_r906.install_accounts_access 在 SAFETY_REMOTE_ACCESS 同时开启时会 raise）。
    # accounts 关闭时保持旧行为：原样安装 r904（默认不启用）。
    # 放在 Host/Origin 白名单之后：先校验 Host/Origin，再校验登录/会话。
    accounts_enabled = accounts_r906.is_enabled()
    if accounts_enabled:
        accounts_r906.install_accounts_access(app, project_root)
        audit_r906.install_audit_r906(app, project_root)
    else:
        remote_access_r904.install_remote_access(app, project_root)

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
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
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

    def _status_backend():
        """r898：多模型档案（risk）可用时 /api/status 也要报 api —— 顶栏不能仍显示「模拟模式」。
        describe_backend 只看旧单模型 settings；这里用与 /api/analyze 同一候选构造补齐。"""
        backend = describe_backend(project_root)
        if backend.get("mode") == "api":
            return backend
        try:
            from dispatcher_llm_r884 import build_candidate_backends, dispatcher_enabled
            if dispatcher_enabled():
                _cands, _notes = build_candidate_backends(project_root=project_root)
                if _cands:
                    _b0 = _cands[0]
                    out = dict(backend)
                    out["mode"] = "api"
                    out["has_api_key"] = True
                    if getattr(_b0, "model", None):
                        out["model"] = str(_b0.model)
                    if getattr(_b0, "base_url", None):
                        out["base_url"] = str(_b0.base_url)
                    out["source"] = ("llm_profile"
                                     if str(getattr(_b0, "note", "") or "").startswith("llm_profile:")
                                     else "registry")
                    return out
        except Exception:  # noqa: BLE001 - 状态查询不因候选构造失败而 500
            pass
        return backend

    @app.get("/api/status")
    def api_status():
        backend = _status_backend()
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

    def _settings_public_view() -> Dict[str, Any]:
        """公共设置 + 是否配置了“已保存 Key”（env Key 与实际生效 has_api_key 分开）。"""
        view = public_llm_settings(_llm_settings())
        view["has_saved_key"] = bool(_saved_llm_settings().get("api_key"))
        return view

    @app.get("/api/settings")
    def api_settings_get():
        settings = _llm_settings()
        return jsonify({"ok": True, "settings": _settings_public_view()})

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
            # 只有最终 Key 会来自环境变量时才要求重输；config 已有同 base_url 的 saved_key
            # 时，勾选「覆盖环境变量」只是让页面配置生效，Key 仍是已保存的那把。r896 S2-06。
            if (settings.get("override_env") and os.getenv("SAFETY_LLM_API_KEY")
                    and placeholder and not saved_key):
                raise ValueError("启用页面覆盖环境变量时必须重新输入 API Key，避免把环境变量中的 Key 复制到配置文件")
            # r896 PF-03 FINAL：写盘前就加密（llm_config 的 key 从不以明文落盘/落 .tmp）。
            # 用与 llm.load_llm_settings 相同的 secret_store/account，读路径自动解密；
            # 旧明文迁移与 .bak 处理仍由 llm._migrate_plaintext_llm_config_key 保留。
            _disk_settings = dict(settings)
            if _disk_settings.get("api_key"):
                try:
                    from secret_store_r896 import protect_secret
                    _disk_settings["api_key"] = protect_secret(
                        _disk_settings["api_key"], account="llm_config"
                    )
                except Exception as err:  # noqa: BLE001 - 加密不可用绝不降级写明文
                    logger.warning("llm settings encryption unavailable: %s", type(err).__name__)
                    raise ValueError("安全存储不可用，未能加密保存 API Key；未写入配置") from err
            llm_config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = llm_config_path.with_suffix(llm_config_path.suffix + ".tmp")
            tmp_path.write_text(
                json.dumps(_disk_settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            if hasattr(os, "chmod"):
                os.chmod(tmp_path, 0o600)
            tmp_path.replace(llm_config_path)
        except (ValueError, OSError) as err:
            # r877：文案不变（兼容旧断言/旧客户端），额外给人话错误码与「怎么办」。
            if isinstance(err, OSError):
                logger.warning("settings save failed: %s", err)
                code = "internal"
                detail = ""
            else:
                code = llm_error_code(None, str(err))
                detail = str(err)
            return jsonify(error_payload(code, str(err), detail=detail)), 400
        # G3（r855）：把刚保存的视觉模型持久化进 configs/fusion_sources.json:user_models，
        # 让 bbox_fusion.load_sources 真正读到（权重默认 .3、untested、同源内置不重复计权）。
        # 持久化失败不影响设置本身的保存，但把错误显式带回给 GUI。
        try:
            with fusion_lock:
                fusion_user_model = _sync_settings_user_model(
                    settings,
                    actor=_actor(str(settings.get("provider") or "模型设置") + " / 模型设置保存"),
                )
        except Exception as err:  # noqa: BLE001
            fusion_user_model = {"action": "error", "error": f"{type(err).__name__}: {err}"}
        # 环境变量仍优先；界面明确提示当前实际生效的来源。
        return jsonify({
            "ok": True,
            "settings": _settings_public_view(),
            "fusion_user_model": fusion_user_model,
        })

    def _clear_saved_llm_api_key():
        """UI2-09/UI1-02 文字误编号：只清 configs/llm_config.json 的已保存 api_key。

        不清环境变量、不动 provider/base_url/model，也不碰模型档案的 Key（档案已有
        PATCH clear_key）。空 Key 写入是幂等的；任何回显只有布尔值。
        """
        if not llm_config_path.exists():
            return jsonify({"ok": True, "cleared": False, "had_saved_key": False,
                            "settings": _settings_public_view()})
        try:
            raw = json.loads(llm_config_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("not an object")
        except (OSError, ValueError, TypeError):
            return jsonify({"ok": False, "error": "已保存设置文件损坏，未做清除；请手工检查"}), 500
        had_key = bool(str(raw.get("api_key") or "").strip())
        if had_key:
            raw["api_key"] = ""
            try:
                llm_config_path.parent.mkdir(parents=True, exist_ok=True)
                tmp_path = llm_config_path.with_suffix(llm_config_path.suffix + ".tmp")
                tmp_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                if hasattr(os, "chmod"):
                    os.chmod(tmp_path, 0o600)
                tmp_path.replace(llm_config_path)
            except OSError as err:
                logger.warning("clear saved api key failed: %s", type(err).__name__)
                return jsonify({"ok": False, "error": "清除已保存 API Key 失败，请查看服务端日志"}), 500
        return jsonify({"ok": True, "cleared": had_key, "had_saved_key": had_key,
                        "settings": _settings_public_view(),
                        "note": "只清除了 llm_config 中保存的 Key；环境变量 SAFETY_LLM_API_KEY（若设置）仍然生效。"})

    @app.post("/api/settings/clear_api_key")
    def api_settings_clear_api_key():
        return _clear_saved_llm_api_key()

    @app.delete("/api/settings/api_key")
    def api_settings_delete_api_key():
        return _clear_saved_llm_api_key()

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
            # 两条协议共用同一份「测试连接」逻辑，只在端点/鉴权/请求体/响应校验上分支。
            protocol = ("anthropic" if is_anthropic_endpoint(settings.get("provider"), settings["base_url"])
                        else "openai")
            if protocol == "anthropic":
                url = anthropic_messages_url(settings["base_url"])
                payload = json.dumps(build_anthropic_payload(
                    settings["model"],
                    [{"role": "user", "content": [{"type": "text", "text": "Reply OK"}]}],
                    max_tokens=1,
                    temperature=0,
                )).encode("utf-8")
                headers = anthropic_headers(settings["api_key"])
            else:
                url = settings["base_url"].rstrip("/") + "/chat/completions"
                payload = json.dumps({
                    "model": settings["model"],
                    "messages": [{"role": "user", "content": "Reply OK"}],
                    "max_tokens": 1,
                    "temperature": 0,
                }).encode("utf-8")
                headers = {"Authorization": f"Bearer {settings['api_key']}",
                           "Content-Type": "application/json"}
            req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
            # r896 S2-11：与 llm.py 一致——内网端点不走系统代理；并且关闭自动重定向，
            # 3xx 会作为 HTTPError 进入原有错误分支（不把 Authorization 带给 Location）。
            # R2-S1-01：_NoRedirectHandler 必须作为 build_opener 的参数传入；先 build 再
            # add_handler 只是在默认 HTTPRedirectHandler 后面追加，3xx 仍被默认 handler 先跟随，
            # 会把 Authorization 带给 Location。内网端点仍显式不走代理（与 _no_proxy_opener 同判断）。
            handlers = [_NoRedirectHandler()]
            try:
                from llm import _is_intranet_host
                if _is_intranet_host(urlparse(settings["base_url"]).hostname or ""):
                    handlers.append(urllib.request.ProxyHandler({}))
            except Exception:  # noqa: BLE001
                pass
            opener = urllib.request.build_opener(*handlers)
            # 仍调用 urllib.request.urlopen（测试会 monkeypatch 它）；临时替换它使用的全局
            # opener 为已关闭重定向/内网绕过代理的实例，用完恢复。
            with _SETTINGS_TEST_OPENER_LOCK:
                _old_urlopen_opener = urllib.request._opener
                urllib.request._opener = opener
                try:
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        result = json.loads(resp.read().decode("utf-8"))
                finally:
                    urllib.request._opener = _old_urlopen_opener
            if not isinstance(result, dict):
                # R2-S2-05：200 + 数组/null 等非对象 JSON 不能抛 AttributeError 成 500。
                raise ValueError("接口已连通，但返回的 JSON 不是对象（可能不是兼容的模型端点）")
            if protocol == "anthropic":
                blocks = result.get("content")
                if not isinstance(blocks, list) or not any(
                        isinstance(block, dict) and block.get("type") == "text" for block in blocks):
                    raise ValueError(
                        "接口已连通，但返回结构中没有 content 文本块（这看起来不是 Anthropic Messages 协议）"
                    )
            elif not result.get("choices"):
                raise ValueError("接口已连通，但返回结构中没有 choices")
        except urllib.error.HTTPError as err:
            logger.warning("settings test HTTP error %s for %s", err.code, settings.get("base_url", ""))
            return jsonify(error_payload(
                llm_error_code(err.code),
                f"连接失败（HTTP {err.code}），请检查地址、模型和 Key",
                detail=f"HTTP {err.code} {getattr(err, 'reason', '')}",
                status=str(err.code),
            )), 400
        except (ValueError, OSError, urllib.error.URLError) as err:
            message = str(err)
            if settings.get("api_key"):
                message = message.replace(settings["api_key"], "********")
            code = llm_error_code(None, message)
            if code == "internal":
                logger.warning("settings test failed: %s: %s", type(err).__name__, message)
            return jsonify(error_payload(code, f"连接失败：{message}", detail=f"{type(err).__name__}: {message}")), 400
        suffix = "（Anthropic Messages 协议）" if protocol == "anthropic" else ""
        return jsonify({"ok": True, "message": f"连接成功：{settings['model']}{suffix}",
                        "protocol": protocol})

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
            # r896 PT-04：/api/analyze 传 template_id 已真接线；不传时仍用 strategy_current。
            "pipeline_wired": True,
            "note": "模板库可用于参考与自定义保存；/api/analyze 传入 template_id 时使用所选 risk 模板（仅感知/基线提示词）；未传时分析流水线仍使用 configs/strategy_current.json 等配置的原文。",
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
        # 浏览器跨站「简单请求」可不带 JSON 体（text/plain / 表单）就能打到这里；
        # 没声明 Content-Type 的本机 CLI/test_client 仍兼容。r896 S2-13。
        if data is None and request.content_type and not request.is_json:
            return _json_no_store({"ok": False, "error": "请求体必须是 JSON 对象"}, 400)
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
            # 实际协议：anthropic = Messages API，openai = /chat/completions（页面/文档如实展示）
            "protocol": public.get("protocol") or "openai",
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
                # R2-S2-03：视图已按 eligibility 过滤掉的条目不能被按 id 找到并在线改权/开关。
                if not _registry_entry_user_eligible(item):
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
                    # r896 S2-05：history 改按 target 保存（histories），另一目标的历史不再被覆盖。
                    histories_raw = meta.get("histories")
                    histories: Dict[str, list] = {}
                    if isinstance(histories_raw, dict):
                        for _t, _lst in histories_raw.items():
                            if isinstance(_lst, list):
                                _v = [h for h in _lst if isinstance(h, str) and h and (project_root / h).is_file()]
                                if _v:
                                    histories[str(_t)] = _v
                    if histories:
                        # 以栈顶备份文件的 mtime 选最近一次改动（回滚后的下一次回滚会弹另一个目标）。
                        latest_target, latest_mtime = None, -1
                        for _t, _h in histories.items():
                            try:
                                _m = (project_root / _h[-1]).stat().st_mtime_ns
                            except OSError:
                                _m = -1
                            if _m > latest_mtime:
                                latest_target, latest_mtime = _t, _m
                        meta["histories"] = histories
                        if latest_target:
                            meta["target"] = latest_target
                            meta["history"] = histories[latest_target]
                            meta["backup"] = histories[latest_target][-1]
                            return meta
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
        # 保留两个目标各自的历史栈；history/backup 仍是「本次写入目标」的兼容视图。
        prev_histories: Dict[str, list] = {}
        if isinstance(prev, dict):
            if isinstance(prev.get("histories"), dict):
                for _t, _lst in prev["histories"].items():
                    if isinstance(_lst, list):
                        _v = [h for h in _lst if isinstance(h, str) and h and (project_root / h).is_file()]
                        if _v:
                            prev_histories[str(_t)] = _v
            _pt = str(prev.get("target") or "fusion_sources")
            if _pt not in prev_histories and isinstance(prev.get("history"), list):
                _v = [h for h in prev["history"] if isinstance(h, str) and h and (project_root / h).is_file()]
                if _v:
                    prev_histories[_pt] = _v
        _target = str(meta.get("target") or "fusion_sources")
        if history is None:
            # 目标没变的旧逻辑只看 prev["target"]==新 target；现在 histories 里也保留
            # 另一目标的旧栈，必须从 prev_histories[_target] 续接，不能覆盖成只剩本次。
            hist = list(prev_histories.get(_target, []))
            _copy = meta.get("backup_copy")
            if isinstance(_copy, str) and _copy and (project_root / _copy).is_file():
                hist.append(_copy)
            hist = hist[-30:]
        prev_histories[_target] = hist
        out["histories"] = prev_histories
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
            # 只认精确同名/同 model（不再用子串：glm-4v-flash 不能吞掉 glm-4v-flash-9b 的条目）。r896 S2-04。
            if en.lower() == name or (em and em == low_model):
                match = e
                break
        if match is not None and str(match.get("origin") or "") != "settings":
            return {"action": "kept", "name": str(match.get("name") or ""), "reason": "existing_user_entry"}
        registry_user_raw, _registry_error = _load_registry_user_models(project_root, user_weight)
        for item in registry_user_raw:
            iname = str(item.get("name") or "").strip().lower()
            imodel = str(item.get("model") or "").strip().lower()
            if (imodel and imodel == low_model) or (iname and iname == name):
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
            # r896 S2-09：换模型会写 config 两次（add entries + 停用 stale）。第二次写前备份会
            # 把 .bak 覆盖成「两次写之间」的中间态（旧模型+新模型都启用）。留一份改动前字节，
            # 第二次写完后把 .bak 还原成真正的本次改前快照，manual restore 不会再双重计权。
            _original_cfg_bytes = fusion_config_path.read_bytes() if fusion_config_path.is_file() else None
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
                    if _original_cfg_bytes is not None:
                        _bak_tmp = fusion_backup_path.with_name(fusion_backup_path.name + ".restore.tmp")
                        _bak_tmp.write_bytes(_original_cfg_bytes)
                        os.replace(_bak_tmp, fusion_backup_path)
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
        # r896 S2-07：只在「当前模型确实已保存进 llm_config」时才把它合成融合来源。
        # 仅环境变量提供（saved_model 为空/不同）时，bbox_fusion 不会加载它，不能显示为 enabled
        # 并计入 counts.enabled。
        settings_added = (
            bool(settings_model) and settings_has_key
            and bool(saved_model) and saved_model == settings_model
        )
        if settings_added:
            target_name = f"user_model:{settings_provider}:{settings_model}".lower()
            low_model = settings_model.lower()
            matched = None
            for entry in config_user_raw:
                if (
                    str(entry.get("model") or "").strip().lower() == low_model
                    or str(entry.get("name") or "").strip().lower() == target_name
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
        # r896 S2-08：免责声明/开关字段跟实际配置走，不再写死“默认启用”。
        _kimi_source = next(
            (item for item in sources if item.get("name") == "kimi_vlm"), None
        )
        kimi_in_config = bool(
            loaded is not None and _kimi_source
            and _kimi_source.get("enabled") and _kimi_source.get("status") != "excluded"
        )
        _kimi_note = (
            "Kimi Code 已获授权纳入融合（当前 config 已启用 kimi_vlm）；"
            if kimi_in_config else
            "Kimi Code 已获授权可纳入融合，但当前 config 未启用 kimi_vlm；"
        )
        return {
            "ok": True,
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "exploratory": True,
            "independent_acceptance": False,
            "disclaimer": (
                "融合来源与权重为工程默认/探索性配置，未独立验收；" + _kimi_note +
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
            "kimi_in_default_fusion": kimi_in_config,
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
        actor = _actor(
            str(data.get("reviewer") or data.get("actor") or "local-gui").strip() or "local-gui"
        )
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
            # r896 S2-02：excluded 的 registry 条目运行时永远跳过，不能再在线启用/调权。
            if _fusion_status(entry, project_root) == "excluded" or entry.get("excluded") is True:
                return {
                    "ok": False,
                    "error": (
                        f"{name} 已排除（excluded），不能在线启用或调权；"
                        "如确需修改请手工编辑 config 并说明原因。"
                    ),
                }, 400
            before = {
                "enabled": entry.get("enabled", True) is not False,
                "weight": _fusion_primary_weight(entry),
                "where": where,
            }
            changed = []
            if new_enabled is not None and (entry.get("enabled", True) is not False) != new_enabled:
                entry["enabled"] = new_enabled
                changed.append("enabled")
            old_weight_f = _fusion_primary_weight(entry)
            if new_weight is not None and abs(old_weight_f - new_weight) > 1e-9:
                entry["weight_for_fusion"] = new_weight
                # bbox_fusion._normalise_entry 优先读 weight；两字段都在时一起改，避免页面调权
                # 后运行时权重不变（r896 S2-10）。
                if "weight" in entry:
                    entry["weight"] = new_weight
                changed.append("weight")
            after = {
                "enabled": entry.get("enabled", True) is not False,
                "weight": _fusion_primary_weight(entry),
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
        actor = _actor(
            str(data.get("reviewer") or data.get("actor") or "local-gui").strip() or "local-gui"
        )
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
            # R2-S2-02：回滚栈按 target 分开存；剩余次数必须统计全部 target，不能只看本 target。
            _after = _fusion_last_edit()
            _remaining_total = 0
            if isinstance(_after, dict):
                _hists = _after.get("histories")
                if isinstance(_hists, dict):
                    _remaining_total = sum(
                        len(v) for v in _hists.values() if isinstance(v, list)
                    )
                else:
                    _remaining_total = sum(
                        1 for h in (_after.get("history") or [])
                        if isinstance(h, str) and h
                    )
            payload_out = _fusion_sources_payload()
            return _json_no_store({
                "ok": True,
                "rolled_back": True,
                "target": target_name,
                "restored_from": _fus_rel(bp),
                "backup": current_backup,
                "backup_copy": current_copy,
                "remaining_rollbacks": _remaining_total,
                "backup_available": bool(_remaining_total),
                "audit_error": audit_err,
                "fusion": payload_out,
                "note": (
                    f"已恢复写前备份；还可继续回滚 {_remaining_total} 次更早的改动。"
                    if _remaining_total else "已恢复写前备份；没有更早的在线改动了。"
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
            # R2-S2-04：与融合页/runtime 同优先级（weight 优先，其次 weight_for_fusion）。
            weight = _fusion_primary_weight(raw, 0.3)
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
        # r884 D + r893：真实调度候选预览 —— 与 /api/analyze 的 DispatcherLLM 同一构造：
        # 当前生效配置（load_llm_settings，.env / 模型设置）优先 → 勾了「风险分析 risk」的
        # 模型档案（profiles_for('risk')，按保存顺序）→ registry 里 enabled 且有 key 的（同
        # base_url+model 去重）。老的 auto/local_only 注册表预览保留兼容；看「实际会先调谁」请读 dispatch 块。
        try:
            from dispatcher_llm_r884 import (
                DEFAULT_MAX_ATTEMPTS as _DEFAULT_MAX_ATTEMPTS,
                build_candidate_backends, dispatcher_enabled, normalize_policy,
            )
            from model_dispatcher_r880 import Dispatcher as _R880Dispatcher, describe_policy as _describe_policy
            _disp_policy = normalize_policy(os.getenv("SAFETY_MODEL_DISPATCH_POLICY") or "auto")
            # r896 S3-04：/api/analyze 在 SAFETY_MODEL_DISPATCH=0 时不走调度器；预览必须一致。
            if not dispatcher_enabled():
                route_preview["dispatch"] = {
                    "schema": "mainpath-wiring-r884-dispatch-preview",
                    "enabled": False, "reason": "SAFETY_MODEL_DISPATCH=0",
                    "policy": _disp_policy, "primary": None, "candidates": [], "order": [],
                    "budget": 0, "max_attempts": 0, "excluded": [], "fallback_chain": [],
                    "note": "当前 /api/analyze 走旧单模型直连；此块不生效。",
                }
                raise _DispatchPreviewSkip()
            try:
                _max_attempts = int(str(os.getenv("SAFETY_MODEL_DISPATCH_ATTEMPTS", "")).strip())
            except ValueError:
                _max_attempts = _DEFAULT_MAX_ATTEMPTS
            if _max_attempts < 0:
                _max_attempts = _DEFAULT_MAX_ATTEMPTS
            _max_attempts = max(1, _max_attempts)
            _disp_backends, _disp_notes = build_candidate_backends(policy=_disp_policy)
            _disp = _R880Dispatcher(_disp_backends, policy=_disp_policy, max_attempts=_max_attempts)
            _plan = _disp.candidates()
            _sel = list(_plan.get("selected") or [])
            _budget = int(_plan.get("budget") or 0)
            _order = [b.name for b in _sel[:_budget]]
            _cand_rows = []
            _profile_names = {}
            try:
                _pdoc = _disp_notes.get("profiles") if isinstance(_disp_notes, dict) else None
                for _pv in ((_pdoc or {}).get("built") or []):
                    if isinstance(_pv, dict) and _pv.get("id"):
                        _profile_names[str(_pv["id"])] = _pv.get("name") or _pv["id"]
            except Exception:  # noqa: BLE001
                _profile_names = {}
            for _idx, _b in enumerate(_sel, 1):
                _desc = _b.describe()
                _note = str(getattr(_b, "note", "") or "")
                if _b.name == "settings_llm":
                    _src, _pid, _reason = "llm_settings", None, "当前生效配置（.env / 模型设置）"
                elif _note.startswith("llm_profile:"):
                    _pid = _note.split(":", 1)[1]
                    _src = "llm_profile"
                    _reason = f"模型档案 {_pid}（勾了「风险分析 risk」用途）"
                else:
                    _src, _pid, _reason = "registry", None, "registry enabled 且有 key"
                _cand_rows.append({
                    "rank": _idx, "id": _b.name,
                    "display_name": (_profile_names.get(_pid) if _pid else None) or _b.note or _b.name,
                    "kind": _b.kind, "model": _b.model, "base_url": _b.base_url,
                    "health_status": _b.health,
                    "key_configured": bool(_desc.get("key_configured")),
                    "source": _src, "profile_id": _pid, "reason": _reason,
                    "will_attempt": _idx <= _budget,
                })
            _settings_candidate = _disp_notes.get("settings_candidate") if isinstance(_disp_notes, dict) else None
            route_preview["dispatch"] = {
                "schema": "mainpath-wiring-r884-dispatch-preview",
                "enabled": True,
                "policy": _disp_policy,
                "policy_hint": _describe_policy(_disp_policy),
                "primary": _order[0] if _order else None,
                "candidates": _cand_rows,
                "order": _order,
                "budget": _budget,
                "max_attempts": _max_attempts,
                "excluded": [
                    {"id": _e.get("backend"), "kind": _e.get("kind"), "model": _e.get("model"),
                     "reasons": list(_e.get("reasons") or [])}
                    for _e in (_plan.get("excluded") or []) if isinstance(_e, dict)
                ],
                "fallback_chain": _order + ["human_review"],
                "configured_model": (_settings_candidate or {}).get("model") if isinstance(_settings_candidate, dict) else None,
                "settings_candidate": _settings_candidate if isinstance(_settings_candidate, dict) else None,
                "registry": _disp_notes.get("registry") if isinstance(_disp_notes, dict) else None,
                "profiles": _disp_notes.get("profiles") if isinstance(_disp_notes, dict) else None,
                "candidate_sources": (_disp_notes.get("candidate_sources") if isinstance(_disp_notes, dict) else None) or [],
                "note": "与 /api/analyze 的 DispatcherLLM 用同一构造：settings 当前模型 → 勾了「风险分析 risk」的模型档案（按保存顺序）→ registry enabled 且已配 key；同 base_url+model 去重。本区块只读候选，不发请求。",
            }
            route_preview["notes"] = list(route_preview.get("notes") or []) + [
                "dispatch 块是按当前配置（load_llm_settings）+ profiles(risk) + registry 算出的真实调度候选（/api/analyze 实际走这条）；candidate.source=llm_settings / llm_profile（带 profile_id） / registry。auto/local_only 的注册表预览保留兼容。",
                "旧 route_preview 只按注册表 last_health 排序、未包含 .env 当前模型；看真实候选请读 route_preview.dispatch。",
            ]
        except _DispatchPreviewSkip:
            pass
        except Exception as err:  # noqa: BLE001 - 预览失败不影响网关其它区块
            route_preview["dispatch"] = {"error": f"真实候选预览失败（{type(err).__name__}）", "candidates": [], "order": []}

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
        # r896 PT-04：可选提示词模板 id（表单字段；JSON 请求体也兼容）。空 = 原 strategy 提示词。
        template_id = str(request.form.get("template_id") or "").strip()
        if not template_id and request.is_json:
            _tj = request.get_json(silent=True)
            if isinstance(_tj, dict):
                template_id = str(_tj.get("template_id") or "").strip()
        # r773: GUI toggle "此时为高危实验". False/absent => PPE missing waived (not counted);
        # only explicit user toggle true => require full PPE and keep ppe_missing findings.
        high_risk_experiment = request.form.get("high_risk_experiment", "false").strip().lower() in ("true", "1", "yes", "on")
        experiment_risk_level = "high" if high_risk_experiment else "unknown"
        observed_at = request.form.get("observed_at", "").strip() or None
        if observed_at and (len(observed_at) > 100 or any(ord(ch) < 32 for ch in observed_at)):
            return jsonify({"ok": False, "error": "observed_at 格式不合法"}), 400
        # R2-S3-02：camera_id 必须在创建目录/保存上传/任何模型调用之前校验；旧位置在
        # pipeline 已跑完并写好原始 report 之后才 400，会留下可被 /api/events 导入的未加工报告。
        raw_camera_id = str(request.form.get("camera_id") or "").strip()
        if raw_camera_id and (len(raw_camera_id) > 120
                              or any(ord(ch) < 32 for ch in raw_camera_id)):
            return jsonify({
                "ok": False,
                "error": "camera_id 非法：必须是 1–120 个字符且不能含控制字符；请修正或留空",
            }), 400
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
        _base_stamp = stamp
        safe_name = Path(upload.filename).name
        # r884 P1-4：上传文件名先归一成 [\w.-]+（空格/括号/# → _），并让落盘文件名与
        # sample_id 用同一个 stem —— 否则 `IMG_1234 (1).jpg` 分析成功但按 ID 寻址全 404。
        raw_stem = Path(safe_name).stem
        safe_suffix = Path(safe_name).suffix.lower()
        sample_id = normalize_sample_stem(raw_stem)
        saved_name = f"{sample_id}{safe_suffix}"
        # 时间戳放目录名，文件名用归一后的 stem：pipeline 用文件名 stem 作 sample_id，
        # 加了前缀就会和标注 CSV 对不上（评测全漏报的根因）。
        # r896 CT01-FLAKE-01：两个并发 analyze 可能落在同一微秒 → 同一个 stamp/out_dir，
        # 后写报告 .tmp 被另一个线程 replace 时 PermissionError。用 mkdir(exist_ok=False)
        # 原子抢 stamp；碰撞时追加 _1/_2，upload 和 report 目录都用抢到的唯一 stamp。
        _stamp_try = 0
        while True:
            _candidate_stamp = _base_stamp if _stamp_try == 0 else f"{_base_stamp}_{_stamp_try}"
            _candidate_upload = uploads_dir / _candidate_stamp
            try:
                _candidate_upload.mkdir(parents=True, exist_ok=False)
                stamp = _candidate_stamp
                upload_dir = _candidate_upload
                break
            except FileExistsError:
                _stamp_try += 1
                if _stamp_try > 1000:
                    raise
        saved = upload_dir / saved_name
        upload.save(saved)

        # r896 CT-01：真实模型 analyze 是新一轮 per-execution 预算桶；在调任何模型前
        # 先 start_execution + check_budget（budget=0 时这里就带 budget_exhausted 拒绝）。
        _ct01_run = None
        if not force_mock:
            try:
                _ct01_tracker = _r892_new_tracker()
                _ct01_execution_id = _ct01_tracker.start_execution()
                _r892_mark_latest_tracker(_ct01_tracker)
            except Exception as err:  # noqa: BLE001 - 预算初始化失败按保守策略停
                logger.exception("ct01 budget tracker init failed")
                return jsonify(error_payload(
                    "budget_exhausted",
                    f"预算检查初始化失败（{type(err).__name__}），已按保守策略停止，未调用模型。",
                    detail="budget_check_error",
                )), 402
            _ct01_pre = _ct01_gate(_ct01_tracker)
            if not _ct01_pre["allowed"]:
                return jsonify(error_payload(
                    "budget_exhausted", _ct01_pre["message"],
                    detail=str(_ct01_pre.get("reason") or ""),
                )), 402
            _ct01_run = {"tracker": _ct01_tracker, "execution_id": _ct01_execution_id,
                         "records": [], "usage_seen": 0, "blocked": None}

        # 目录名带时间戳（避免同图多次上传互相覆盖），但 report 里的 sample_id
        # 必须是（归一后的）原始文件名 stem —— 否则和标注 CSV 对不上，/api/compare 会把
        # 每个样本都算成"没有预测"，界面上显示 100% 漏报。
        out_dir = sessions_dir / f"{stamp}_{sample_id}"
        # r896 UI1-02 final: retention must never touch the session/upload being produced
        # by this request. Registration is per-request (g) and released on teardown.
        _retention_mark_active((out_dir, upload_dir))

        if _ct01_run is not None:
            _CT01_BUDGET_LOCAL.run = _ct01_run
        try:
            _pool_kwargs: Dict[str, Any] = {
                "project_root": project_root,
                "strategy_path": current_strategy,
                "scenario": scenario,
                "output_dir": out_dir,
                "force_mock": force_mock,
                "ablation": ablation or None,
                "sensor_events": sensor_events,
                "timestamp": observed_at,
            }
            if template_id:
                # 只传 template_id；prompt_template_path 绝不从请求读取/返回。
                _pool_kwargs["template_id"] = template_id
            report = app.config["PIPELINE_POOL"].analyze(saved, **_pool_kwargs)
        except cost_tracker_r885.BudgetExhausted as err:
            _resp = error_payload("budget_exhausted", str(err), detail="budget_exhausted")
            if _ct01_run is not None and _ct01_run.get("blocked"):
                _resp["budget"] = _ct01_run["blocked"].get("budget")
            return jsonify(_resp), 402
        except (PoolTimeoutError, PoolCapacityError, PoolClosedError) as err:
            logger.warning("analyze rejected by pool: %s", err)
            return jsonify(error_payload("busy", str(err), detail="")), 503
        except prompt_templates.PromptTemplateError as err:
            # PromptTemplateError 是 ValueError 子类：先给出明确的模板不可用 400。
            return jsonify(error_payload("bad_request", f"提示词模板不可用：{err}", detail=str(err))), 400
        except ValueError as err:
            return jsonify(error_payload("bad_request", f"分析参数无效：{err}", detail=str(err))), 400
        except Exception as err:  # noqa: BLE001
            # r877：不把英文堆栈甩给用户；完整 traceback 只进本地日志。
            logger.exception("analyze failed")
            return jsonify(error_payload(
                "internal",
                "分析失败：内部错误，已记入本地日志",
                detail="",
            )), 500
        finally:
            if _ct01_run is not None:
                _CT01_BUDGET_LOCAL.run = None

        payload = report.to_dict()
        if safe_name != saved_name:
            # r884 P1-4：保留原始上传名便于对照；sample_id 用归一后的合法 ID 供寻址。
            payload["original_filename"] = safe_name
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
                # r896 W3-BR-12 handoff：与 models.summary().high_risk 同语义
                # （排除 rejected/resolved/simulated 与 analysis_failed）。
                "high_risk": sum(
                    1 for _f in _fs
                    if _f.get("severity") == "high"
                    and str(_f.get("status") or "").lower() not in {"rejected", "resolved", "simulated"}
                    and _f.get("risk_type") != "analysis_failed"
                ),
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
        # ---- r884：失败不再静默 + 规则判官三态 + 告警防抖 + routing + 检测级账本 ----
        # 1) 非 mock 且 analysis_errors 非空 → 追加 analysis_failed 伪 finding（随 import_report 进复核队列）；
        # 2) findings 过 risk_judge_mainpath 判官 → auto_candidate / human_review_required / no_candidate；
        # 3) 同 camera 连续 N 帧 auto_candidate → shadow 告警候选（不自动确认、不真发通知）；
        # 4) 响应带 routing（用了哪个模型 / 是否降级 / 每次调用的 routing_log）。
        payload["report_id"] = out_dir.name
        # r895: 未显式给 camera_id 的单图上传 → 每次上传独立防抖 scope（不再共用 'default'，
        # 否则两张无关上传会被算成同一摄像头连续 2 帧）。显式 camera_id（视频/监控多帧）仍共享 debounce。
        camera_id = raw_camera_id
        if not camera_id:
            camera_id = mainpath_wiring.upload_debounce_camera(payload["report_id"])
        alerts_dir = app.config.get("ALERT_STATE_DIR") or (project_root / "reports" / "alerts_r884")
        _prefs_override = app.config.get("UX_PREFERENCES") if isinstance(app.config.get("UX_PREFERENCES"), dict) else None
        try:
            _frame_hasher = hashlib.sha256()
            with saved.open("rb") as _frame_file:
                for _chunk in iter(lambda: _frame_file.read(1024 * 1024), b""):
                    _frame_hasher.update(_chunk)
            _frame_content_hash = _frame_hasher.hexdigest()
        except OSError:
            _frame_content_hash = ""
        try:
            _has_api_key = bool(describe_backend().get("has_api_key"))
            mainpath_wiring.wire_analysis(
                payload,
                force_mock=force_mock,
                has_api_key=_has_api_key,
                camera_id=camera_id,
                alerts_dir=alerts_dir,
                preferences=_prefs_override,
                content_hash=_frame_content_hash,
                independent=True,
            )
        except Exception as err:  # noqa: BLE001 - 接线失败也要 fail-closed，不能把失败静默成 0 findings
            logger.exception("mainpath wiring failed")
            _wiring_err = f"{type(err).__name__}: {err}"[:200]
            _errs = [str(e) for e in (payload.get("analysis_errors") or []) if str(e).strip()]
            if _errs and payload.get("mode") != "mock":
                try:
                    if not any(isinstance(f, dict) and f.get("risk_type") == mainpath_wiring.ANALYSIS_FAILED for f in (payload.get("findings") or [])):
                        payload.setdefault("findings", []).append(mainpath_wiring.build_analysis_failed_finding(_errs))
                except Exception:  # noqa: BLE001
                    pass
            payload["routing"] = {"enabled": False, "mode": payload.get("mode"), "error": _wiring_err,
                                  "call_log": [], "attempts_total": 0, "fallback_used": False}
            payload["decision"] = "human_review_required" if _errs else "no_candidate"
            payload["frame_decision"] = payload["decision"]
            payload["decision_reasons"] = ["wiring_error"] + (["analysis_failed"] if _errs else [])
            payload["mainpath"] = {"schema": mainpath_wiring.SCHEMA, "error": _wiring_err,
                                   "decision": payload["decision"], "alert": {},
                                   "human_review_enabled": True}
            payload["wiring_error"] = _wiring_err
        # ---- r893：在线 usage → 花费台账（拿不到 usage 时 est_cost_usd=null，不编 0）----
        try:
            _r893_attach_online_cost(payload, _ct01_run)
        except Exception as err:  # noqa: BLE001 - 记账失败不影响分析结果
            logger.exception("online cost attach failed")
            payload["est_cost_usd"] = None
            payload["usage"] = None
            payload["cost"] = {"recorded": False, "error": f"{type(err).__name__}"[:120],
                               "note": "在线花费记账失败（不影响分析结果）；以 provider 账单为准。"}
        if _ct01_run is not None and _ct01_run.get("blocked"):
            _ct01_blk = _ct01_run["blocked"]
            _ct01_msg = str(_ct01_blk.get("message") or "预算已到上限，停止继续调用模型")
            payload["budget_exhausted"] = True
            payload["budget_warning"] = _ct01_msg
            payload["budget"] = _ct01_blk.get("budget") or {}
            # 预算停下 = 分析不完整，绝不能当作“未发现风险”；沿用现有 analysis_failed 通道。
            payload["analysis_failed"] = True
            if not isinstance(payload.get("summary"), dict):
                payload["summary"] = {}
            payload["summary"]["analysis_failed"] = True
            _ct01_errs = payload.setdefault("analysis_errors", [])
            if isinstance(_ct01_errs, list):
                _ct01_line = "budget_exhausted: " + _ct01_msg
                if _ct01_line not in _ct01_errs:
                    _ct01_errs.append(_ct01_line)
        _hr_enabled = bool((payload.get("mainpath") or {}).get("human_review_enabled", True))
        # r864: unify the 「待复核」 number.  The result card used to read
        # summary.needs_human_review (explicit flag: 1) while the duty overview
        # read the review queue (2: both uncertain findings).  Persist the queue
        # count in the report so both cards and /api/events agree.  The old
        # needs_human_review flag keeps its original per-finding meaning.
        # r884：人工复核开关关掉时，不再把线索算进待复核队列（decision 见 mainpath）。
        _pending = _pending_review_count(payload.get("findings"), review_loop=review_loop) if _hr_enabled else 0
        payload["pending_review"] = _pending
        if not isinstance(payload.get("summary"), dict):
            payload["summary"] = {}
        payload["summary"]["pending_review"] = _pending
        # r884 E：检测级账本 —— 同一 review_ledger 哈希链追加一条 run 级记录（含 routing/decision）。
        try:
            _run_record = mainpath_wiring.build_run_record(payload, payload["report_id"], payload.get("routing"))
            payload["evidence_ledger"] = mainpath_wiring.append_run_evidence(review_loop.evidence_store, _run_record)
        except Exception as err:  # noqa: BLE001 - 账本写失败不影响报告/事件
            payload["evidence_ledger"] = {"ok": False, "error": f"{type(err).__name__}: {err}"[:200]}
        report_path = out_dir / f"{sample_id}_report.json"
        tmp_report = report_path.with_suffix(".json.tmp")
        tmp_report.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        tmp_report.replace(report_path)
        md_path = report_path.with_suffix(".md")
        # r884 P1-1：PPE 豁免 / coverage 标注 / r884 失败事件与判官三态之后，用最终 payload
        # 重新渲染 Markdown，避免「JSON 已豁免、MD 还在报 ppe_missing」的双版本。
        try:
            from pipeline import SafetyAnalysisPipeline as _SafetyAnalysisPipeline
            _md = _SafetyAnalysisPipeline._render_markdown(_analysis_report_from_payload(payload))
            if _md:
                _md_lines = _md.splitlines()
                if not any(line.startswith("- 报告 ID：") for line in _md_lines[:5]):
                    _md_lines.insert(1, f"- 报告 ID：{payload['report_id']}")
                md_path.write_text("\n".join(_md_lines) + "\n", encoding="utf-8")
        except Exception as err:  # noqa: BLE001 - 重渲染失败不能丢已生成的报告
            logger.exception("markdown re-render failed")
            payload["markdown_warning"] = f"Markdown 重渲染失败：{type(err).__name__}"
            if md_path.exists():
                md_lines = md_path.read_text(encoding="utf-8").splitlines()
                if md_lines and not any(line.startswith("- 报告 ID：") for line in md_lines[:5]):
                    md_lines.insert(1, f"- 报告 ID：{payload['report_id']}")
                    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
        try:
            event_store.import_report(payload, report_id=payload["report_id"])
        except Exception as err:  # noqa: BLE001 - 事件库故障不应隐藏已生成的分析报告
            logger.exception("event import failed")
            payload["event_error"] = f"事件入库失败：{err}"
            # r896 S1-07：event_error 之前只在本次内存响应里（UI 也不读），重启就丢。
            # 写回报告 JSON，下一次 /api/events 增量 sync 可见/可重试。
            try:
                report_path.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
            except OSError:
                logger.exception("event_error writeback failed")
        # PREFS-10: only this freshly-written report feeds IncidentService / RiskLedger.
        # Best-effort: any failure is logged and never changes the analyze response.
        try:
            _p2_obs = observe_after_analyze(
                payload, event_store,
                app.config.get("INCIDENT_SERVICE"), app.config.get("RISK_LEDGER"),
            )
            payload["p2_observers"] = {
                "incidents": {"ok": bool((_p2_obs.get("incidents") or {}).get("ok")),
                              "seen_events": (_p2_obs.get("incidents") or {}).get("seen_events", 0)},
                "ledger": {"ok": bool((_p2_obs.get("ledger") or {}).get("ok")),
                           "observed": (_p2_obs.get("ledger") or {}).get("observed", 0)},
            }
        except Exception:  # noqa: BLE001
            logger.exception("post-analyze incident/ledger observers failed")
            payload["p2_observers"] = {"ok": False, "error": "observer_exception"}
        # PREFS-04: drive the persistent on-call state machine in the default path.
        try:
            _esc_rt = _escalation_runtime()
            _mp = payload.get("mainpath") if isinstance(payload.get("mainpath"), dict) else {}
            _alert_rec = _mp.get("alert") if isinstance(_mp.get("alert"), dict) else {}
            if _alert_rec.get("alert_triggered"):
                _esc_rt.ingest_alert(_alert_rec, payload)
            _esc_rt.tick()
        except Exception:  # noqa: BLE001
            logger.exception("alert escalation runtime failed")
        payload["ok"] = True
        payload["report_dir"] = str(out_dir)
        payload["event_count"] = len(payload.get("findings") or [])
        return jsonify(payload)

    # ------------------------------------------------------------ 事件与人工复核

    @app.get("/api/events")
    def api_events():
        try:
            # r896 S1-07：不再只在启动时 sync；上次 import 失败的报告在这里可自愈。
            event_store.sync_reports(sessions_dir)
        except Exception:  # noqa: BLE001 - 同步失败不影响读取历史事件
            logger.exception("event store sync before /api/events failed")
        status = request.args.get("status", "")
        if status and status not in STATUSES:
            return jsonify({"ok": False, "error": "非法事件状态"}), 400
        try:
            limit, offset = _pagination_args(default_limit=200, max_limit=1000)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        review_queue_only = request.args.get("review_queue", "false").lower() == "true"
        _hr_enabled = bool(mainpath_wiring.effective_prefs().get("human_review_enabled", True))
        if review_queue_only and not _hr_enabled:
            return jsonify({"ok": True, "events": [], "count": 0, "total": 0, "queue_count": 0,
                            "offset": offset, "limit": limit, "has_more": False,
                            "next_offset": None, "cursor": str(offset), "next_cursor": None,
                            "disabled": True, "note": "人工复核已在偏好设置中关闭"})
        # r896 S3-07 + UI3-16：review_queue 与专用队列共用完整 pending 列表（含 _reasons
        # 成员规则），有 total 且不受 1000 cap；queue_count 仍是全局待复核总数。
        _pending_all = _all_pending_review_events() if _hr_enabled else []
        _queue_count = len(_pending_all)
        _filter_kwargs = dict(status=status, sample_id=request.args.get("sample_id", ""),
                              severity=request.args.get("severity", ""), query=request.args.get("q", ""))
        if review_queue_only:
            _filtered = _filter_pending_events(
                _pending_all, status=status, sample_id=_filter_kwargs["sample_id"],
                severity=_filter_kwargs["severity"], query=_filter_kwargs["query"],
            )
            total = len(_filtered)
            events = _filtered[offset:offset + limit]
        else:
            total = event_store.count_events(review_queue=False, **_filter_kwargs)
            events = event_store.list_events(review_queue=False, limit=limit, offset=offset, **_filter_kwargs)
        _has_more = offset + len(events) < total
        _next = offset + len(events) if _has_more else None
        return jsonify({"ok": True, "events": events, "count": len(events), "total": total,
                        "queue_count": _queue_count, "offset": offset, "limit": limit,
                        "has_more": _has_more, "next_offset": _next,
                        "cursor": str(offset),
                        "next_cursor": str(_next) if _next is not None else None})

    @app.get("/api/events/review-queue")
    def api_event_review_queue():
        try:
            event_store.sync_reports(sessions_dir)
        except Exception:  # noqa: BLE001
            logger.exception("event store sync before review-queue failed")
        try:
            limit, offset = _pagination_args(default_limit=200, max_limit=1000)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        # r884：人工复核可在偏好里关掉（默认开）；关掉后队列为空，线索仍可在全部事件里查看。
        if not mainpath_wiring.effective_prefs().get("human_review_enabled", True):
            return jsonify({"ok": True, "events": [], "count": 0, "disabled": True,
                            "note": "人工复核已在偏好设置中关闭（human_review_enabled=false）"})
        # r896 S3-08 + UI3-16：完整 pending 列表（无 1000 cap），给真实 total/offset/limit。
        all_pending = _all_pending_review_events()
        total = len(all_pending)
        page = all_pending[offset:offset + limit]
        _has_more = offset + len(page) < total
        _next = offset + len(page) if _has_more else None
        return jsonify({"ok": True, "events": page, "count": len(page), "returned": len(page),
                        "total": total, "offset": offset, "limit": limit,
                        "has_more": _has_more, "next_offset": _next,
                        "cursor": str(offset),
                        "next_cursor": str(_next) if _next is not None else None})

    @app.get("/api/events/duty-alert-count")
    def api_duty_alert_count():
        # R2-DUTY-01：独立全库聚合；不能复用 /api/events 的 1000 行分页上限。
        try:
            event_store.sync_reports(sessions_dir)
        except Exception:  # noqa: BLE001
            logger.exception("event store sync before duty alert count failed")
        count = event_store.count_duty_alerts()
        return jsonify({"ok": True, "count": count, "duty_alert_count": count})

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

    @app.get("/api/evidence/verify")
    def api_evidence_verify():
        """r884 E：只读校验 review_ledger 哈希链 + 与 events 库的绑定（不回传本机绝对路径/密钥）。"""
        try:
            result = review_loop.verify_evidence()
        except Exception as err:  # noqa: BLE001 - 只读诊断接口失败也返回结构化结果
            result = {"ok": False, "error": f"{type(err).__name__}: {err}"[:300]}
        if not isinstance(result, dict):
            result = {"ok": False, "error": "verify_evidence 返回结构异常"}

        def _scrub(obj):
            if isinstance(obj, dict):
                return {k: _scrub(v) for k, v in obj.items() if k not in ("event_db", "path", "quarantine_file")}
            if isinstance(obj, list):
                return [_scrub(v) for v in obj]
            if isinstance(obj, str):
                # r896 S3-09：旧版只删 key 不清值，error detail 里的 db 绝对路径会原样回给浏览器。
                cleaned = _sanitize_note(obj)
                cleaned = re.sub(r"/(?:Users|home|root|tmp|var|etc)/[^\s\"'<>]+", "（本机路径）", cleaned)
                return cleaned
            return obj

        result = _scrub(result)
        result["ledger"] = "reports/review_ledger/ledger.jsonl"
        result["read_only"] = True
        result["checked_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        resp = jsonify(result)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/alerts")
    def api_alerts():
        """r884 C：告警防抖状态 + 最近 shadow 告警候选（只读；不自动确认、不发送真实通知）。"""
        try:
            limit = int(request.args.get("limit", "20"))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        if limit < 0:
            return jsonify({"ok": False, "error": "limit 不能为负数"}), 400
        limit = min(limit, 200)
        try:
            base = app.config.get("ALERT_STATE_DIR") or (project_root / "reports" / "alerts_r884")
            prefs = mainpath_wiring.effective_prefs()
            debouncer = mainpath_wiring.AlertDebouncer(base, prefs["alert_debounce_frames"])
            snap = debouncer.snapshot()
            # snapshot() 自带的 alerts 固定只取最近 50 条；接口承诺 1..200，必须按 limit 重读。
            # limit=0 返回空数组（旧代码 max(1, ...) 会静默变成 1）；负值已在上面 400。
            alerts = debouncer.recent_alerts(limit) if limit > 0 else []
            try:
                # PREFS-04: every read drives pending reminders/escalations for the default path.
                _escalation_runtime().tick()
            except Exception:  # noqa: BLE001 - timing state must not break the legacy alert list
                logger.exception("alert escalation tick failed")
            # r921 EA-08 server 接点：用 evidence ledger 的 run record alert digest 校验
            # alerts.jsonl 每一行；不通过的行不能把 confirmed/status 当可信结果展示。
            alert_bindings = {"ok": False, "checked": 0, "referenced_alerts": 0,
                              "errors": [{"error": "alert_verify_failed"}]}
            try:
                _ev_store = getattr(review_loop, "evidence_store", None)
                if _ev_store is None:
                    raise RuntimeError("evidence_store_unavailable")
                _raw_binding = _ev_store.verify_alert_bindings(
                    alerts_path=base / "alerts.jsonl"
                )
                alert_bindings = (_raw_binding if isinstance(_raw_binding, dict)
                                  else {"ok": False, "checked": 0, "referenced_alerts": 0,
                                        "errors": [{"error": "alert_verify_invalid_result"}]})
            except Exception as err:  # noqa: BLE001 - verification must not break alert listing
                logger.warning("alert evidence binding verify failed: %s", type(err).__name__)
            _bad_alert_ids = set()
            _safe_errors: List[Dict[str, str]] = []
            for _err in alert_bindings.get("errors") or []:
                if not isinstance(_err, dict):
                    continue
                _code = str(_err.get("error") or "invalid")
                # Only alert ids are safe/needed public detail; never leak filesystem paths.
                _alert_detail_codes = ("alert_missing", "alert_digest_mismatch", "alert_digest_missing", "alert_unreferenced",
                                       "alert_duplicate")
                _detail = (str(_err.get("detail") or "")[:160]
                           if _code in _alert_detail_codes else "")
                _safe_errors.append({"error": _code, "detail": _detail})
                if _detail and _code in _alert_detail_codes:
                    _bad_alert_ids.add(_detail)
            _global_untrusted = (not alert_bindings.get("ok")) and not _bad_alert_ids
            _annotated_alerts: List[Any] = []
            for _row in alerts:
                if not isinstance(_row, dict):
                    _annotated_alerts.append(_row)
                    continue
                _out = dict(_row)
                _aid = str(_row.get("alert_id") or "")
                if _global_untrusted or _aid in _bad_alert_ids:
                    _out.update({
                        "verified": False, "trusted": False, "evidence_verified": False,
                        "not_trusted": True, "invalid": True, "status": "invalid_evidence",
                        "confirmed": False, "auto_confirm": False,
                    })
                else:
                    _out.update({"verified": True, "trusted": True, "evidence_verified": True})
                _annotated_alerts.append(_out)
            alerts = _annotated_alerts
            _binding_public = {
                "ok": bool(alert_bindings.get("ok")),
                "checked": int(alert_bindings.get("checked") or 0),
                "referenced_alerts": int(alert_bindings.get("referenced_alerts") or 0),
                "errors": _safe_errors,
            }
            return jsonify({"ok": True, "schema": snap.get("schema"), "debounce_frames": snap.get("debounce_frames"),
                            "cameras": snap.get("cameras") or {}, "alerts": alerts,
                            "count": len(alerts), "shadow_only": True,
                            "evidence_ok": bool(alert_bindings.get("ok")),
                            "alert_bindings": _binding_public,
                            "note": "告警候选仅落盘/展示，pending_human_confirmation，不自动确认；"
                                    "仅用户开启 notify_enabled 后异步发送摘要通知；ack/升级见 /api/alerts/escalation。"})
        except Exception as err:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"告警状态读取失败：{type(err).__name__}"}), 200

    def _escalation_error_response(res: Dict[str, Any]):
        err = str(res.get("error") or "escalation_action_failed")
        code = 404 if err == "unknown_alert_id" else 409
        return jsonify({"ok": False, "error": err}), code

    @app.get("/api/alerts/escalation")
    def api_alert_escalation():
        """PREFS-04: default-path on-call reminders/escalation (tick on read)."""
        try:
            snap = _escalation_runtime().snapshot()
            return jsonify({"ok": True, **snap})
        except Exception as err:  # noqa: BLE001
            logger.exception("alert escalation snapshot failed")
            return jsonify({"ok": False, "error": f"读取告警升级状态失败：{type(err).__name__}"}), 500

    @app.post("/api/alerts/escalation/<alert_id>/ack")
    def api_alert_escalation_ack(alert_id: str):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        reviewer = _actor(str(data.get("reviewer") or data.get("by") or "").strip())
        if not reviewer:
            return jsonify({"ok": False, "error": "请填写确认人 reviewer"}), 400
        try:
            runtime = _escalation_runtime()
            result = runtime.acknowledge(alert_id, reviewer, str(data.get("note") or ""))
        except Exception as err:  # noqa: BLE001
            logger.exception("alert escalation ack failed")
            return jsonify({"ok": False, "error": f"确认失败：{type(err).__name__}"}), 500
        if not result.get("ok"):
            return _escalation_error_response(result)
        return jsonify({"ok": True, "result": result, "alert": runtime.manager.get_alert(alert_id)})

    @app.post("/api/alerts/escalation/<alert_id>/resolve")
    def api_alert_escalation_resolve(alert_id: str):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        reviewer = _actor(str(data.get("reviewer") or data.get("by") or "").strip())
        if not reviewer:
            return jsonify({"ok": False, "error": "请填写确认人 reviewer"}), 400
        try:
            runtime = _escalation_runtime()
            result = runtime.resolve(alert_id, reviewer, str(data.get("note") or data.get("resolution") or ""))
        except Exception as err:  # noqa: BLE001
            logger.exception("alert escalation resolve failed")
            return jsonify({"ok": False, "error": f"处置失败：{type(err).__name__}"}), 500
        if not result.get("ok"):
            return _escalation_error_response(result)
        return jsonify({"ok": True, "result": result, "alert": runtime.manager.get_alert(alert_id)})

    @app.get("/api/incidents")
    def api_incidents():
        """PREFS-10: read-only incident lifecycle records produced after analyze."""
        service = app.config.get("INCIDENT_SERVICE")
        if service is None:
            return jsonify({"ok": False, "error": "incident service unavailable"}), 503
        state = str(request.args.get("state") or "").strip()
        try:
            limit = int(request.args.get("limit", "100"))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        if limit <= 0:
            return jsonify({"ok": False, "error": "limit 必须是正整数"}), 400
        try:
            rows = service.list_incidents(state=state, limit=min(limit, 500))
            return jsonify({"ok": True, "count": len(rows), "incidents": rows, "health": service.health()})
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        except Exception as err:  # noqa: BLE001
            logger.exception("incidents list failed")
            return jsonify({"ok": False, "error": f"读取事件生命周期失败：{type(err).__name__}"}), 500

    @app.get("/api/risk-ledger")
    def api_risk_ledger():
        """PREFS-10: read-only RiskLedger entries produced after analyze (image evidence + priors)."""
        ledger = app.config.get("RISK_LEDGER")
        if ledger is None:
            return jsonify({"ok": False, "error": "risk ledger unavailable"}), 503
        try:
            listed = ledger.list_entries(include_stale=True)
            entries = []
            for row in listed.get("entries") or []:
                detail = ledger.get(str(row.get("container_id") or ""))
                item = dict(row)
                item["ledger_registered_facts"] = detail.get("ledger_registered_facts") or {}
                item["visible_image_evidence"] = detail.get("visible_image_evidence") or []
                item["last_decision"] = (detail.get("entry") or {}).get("last_decision")
                entries.append(item)
            return jsonify({"ok": True, "enabled": bool(listed.get("enabled")),
                            "count": len(entries), "entries": entries})
        except Exception as err:  # noqa: BLE001
            logger.exception("risk ledger list failed")
            return jsonify({"ok": False, "error": f"读取风险台账失败：{type(err).__name__}"}), 500

    @app.post("/api/events/<event_id>/review")
    @app.post("/api/events/<event_id>/<action>")
    def api_event_review(event_id: str, action: str = ""):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求必须是 JSON 对象"}), 400
        action = action or str(data.get("action") or "confirm")
        try:
            reviewer = _actor(data.get("reviewer") or data.get("approved_by") or "")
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
                event_id, _actor(data.get("reviewer") or data.get("approved_by") or ""),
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
        reviewer = _actor(str(data.get("reviewer") or "").strip())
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
            # r896 S3-05：CorrectionStore 是无锁读改写 + 固定 .tmp；同进程并发提交会丢台账。
            # server 是唯一 HTTP 写者，这里串行化 record/approve/reject（底层原子写仍 handoff）。
            with _YOLO_CORRECTION_LOCK:
                record = _correction_store().record(
                    source,
                    original,
                    corrected,
                    [x1, y1, x2, y2],
                    reviewer=reviewer,
                    aliases=aliases,
                    sample_id=sample_id,
                    report_id=str(data.get("report_id") or report.get("report_id")
                                  or report_id_for_path(report_path, sessions_dir, report)),
                    frame=frame,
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
        reviewer = _actor(str(data.get("reviewer") or "").strip())
        if not reviewer:
            return jsonify({"ok": False, "error": "人工确认必须填写复核人"}), 400
        try:
            with _YOLO_CORRECTION_LOCK:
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
        reviewer = _actor(data.get("reviewer", ""))
        try:
            memory_path = record_feedback(
                project_root,
                report_json,
                original,
                data.get("correct_risk_type"),
                data.get("correct_severity"),
                note,
                reviewer=reviewer,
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
                reviewer=str(reviewer or ""),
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
        if data.get("reviewer") is not None and not isinstance(data.get("reviewer"), str):
            return jsonify({"ok": False, "error": "reviewer 必须是字符串"}), 400  # R11-SRV-03
        reviewer = _actor((data.get("reviewer") or "").strip())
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
        if data.get("reviewer") is not None and not isinstance(data.get("reviewer"), str):
            return jsonify({"ok": False, "error": "reviewer 必须是字符串"}), 400  # R11-SRV-03
        reviewer = _actor((data.get("reviewer") or "").strip())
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

    def _inventory_error(err: InventoryDataError):
        """登记表文件损坏/不可读：如实报错、保留原文件，不返回 200 空表。"""
        logger.error("inventory data error: %s", err)
        return jsonify({"ok": False, "error": str(err), "inventory_corrupt": True}), 500

    @app.get("/api/inventory")
    def api_inventory():
        """人工登记的试剂/物品 + 当前所有相容性提醒。"""
        try:
            return jsonify(_inventory_payload())
        except InventoryDataError as err:
            return _inventory_error(err)

    @app.post("/api/inventory")
    def api_inventory_add():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        name = str(data.get("name") or "").strip()
        if not name:
            return jsonify({"ok": False, "error": "试剂名称不能为空"}), 400
        aliases = data.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [a for a in aliases.replace("，", ",").split(",") if a.strip()]
        elif not isinstance(aliases, list):
            return jsonify({"ok": False, "error": "aliases 必须是字符串或字符串列表"}), 400
        # r896 S3-06：list 里混入数字/对象/嵌套数组时旧代码在 lab_memory 里 .strip() 抛
        # AttributeError → 500。入口统一收敛成非空 short 字符串；非法就 400 且不写盘。
        clean_aliases = []
        for alias in aliases:
            if not isinstance(alias, str):
                return jsonify({"ok": False, "error": "aliases 只能包含字符串"}), 400
            alias = alias.strip()
            if not alias:
                continue
            if len(alias) > 100:
                return jsonify({"ok": False, "error": "单个别名最长 100 个字符"}), 400
            if alias not in clean_aliases:
                clean_aliases.append(alias)
        if len(clean_aliases) > 32:
            return jsonify({"ok": False, "error": "aliases 最多 32 个"}), 400
        aliases = clean_aliases
        # r896 W3-MISC-18 handoff：lab_memory.upsert 已支持 clear_fields（空字符串仍=沿用旧值），
        # Web 入口把请求的显式清空字段透传下去，未知字段让 lab_memory 抛 ValueError→400。
        clear_fields = data.get("clear_fields") or []
        if not isinstance(clear_fields, list) or any(not isinstance(x, str) for x in clear_fields):
            return jsonify({"ok": False, "error": "clear_fields 必须是字符串列表"}), 400
        try:
            item = _inventory().upsert(
                name,
                aliases=aliases,
                # R2F-04：未提供 hazard_class/state 时传 None，由 lab_memory 保留旧值
                # （旧代码默认传 inert/liquid 会把已登记的易燃属性静默降级）。
                hazard_class=(str(data["hazard_class"]) if data.get("hazard_class") not in (None, "") else None),
                state=(str(data["state"]) if data.get("state") not in (None, "") else None),
                container=str(data.get("container") or ""),
                storage=str(data.get("storage") or ""),
                hazard=str(data.get("hazard") or ""),
                annotated_by=_actor(str(data.get("by") or "")),
                notes=str(data.get("notes") or ""),
                clear_fields=clear_fields,
            )
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        except InventoryDataError as err:
            return _inventory_error(err)
        try:
            payload = _inventory_payload()
        except InventoryDataError as err:
            return _inventory_error(err)
        payload["item"] = item
        return jsonify(payload)

    @app.delete("/api/inventory/<path:name>")
    def api_inventory_remove(name: str):
        try:
            if not _inventory().remove(name):
                return jsonify({"ok": False, "error": f"登记表里没有「{name}」"}), 404
            return jsonify(_inventory_payload())
        except InventoryDataError as err:
            return _inventory_error(err)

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
        _fallback_record_id = ""
        path = _find_report_json(sessions_dir, sample_id, request.args.get("report_id"))
        if path is None:
            # R2-UI4-04：fusion run_artifacts 等其它 session root 的记录不在 reports/sessions。
            # 用 load_analysis_record（扫所有 root）按 record_id 兜底。
            try:
                import report_pdf_r875 as _rp
                _rid = request.args.get("report_id") or sample_id
                _loaded = _rp.load_analysis_record(_rid, root=project_root)
                _rec = _loaded.get("record") or {}
                _rpath = _rec.get("report_path")
                _rsid = str(_rec.get("sample_id") or "")
                _fallback_record_id = str(_rec.get("id") or "")
                # R9-C-05：兜底必须校验 sample_id（否则任意 sample_id + 别人的 report_id 能取到报告）
                if _rpath and (not _rsid or _rsid == sample_id):
                    path = Path(_rpath)
            except Exception:  # noqa: BLE001
                path = None
        if path is None:
            return jsonify({"ok": False, "error": "找不到报告"}), 404
        if fmt == "md":
            md = path.with_suffix(".md")
            if not md.exists():
                return jsonify({"ok": False, "error": "Markdown 报告不存在"}), 404
            data = json.loads(path.read_text(encoding="utf-8"))
            try:
                report_id = data.get("report_id") or report_id_for_path(path, sessions_dir, data)
            except ValueError:  # R9-C-04：fusion 记录不在 sessions_dir 下 → 不要 500
                report_id = str(data.get("report_id") or _fallback_record_id or path.stem)
            return send_file(md, mimetype="text/markdown; charset=utf-8", as_attachment=True,
                             download_name=f"{report_download_base_name(report_id, sample_id)}_report.md")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["ok"] = True
        try:
            data["report_id"] = data.get("report_id") or report_id_for_path(path, sessions_dir, data)
        except ValueError:
            data["report_id"] = str(data.get("report_id") or _fallback_record_id or path.stem)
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

    # ============================================================ r892 UI 第二波接线
    # 多模型档案 / 偏好与花费 / 模型评测 / 视频 1FPS / 监控流 / 分析记录 + PDF / 准确率自评。
    # 所有新路由都沿用本文件既有约定：只读本地、Host/Origin 守卫、错误不泄 Key/凭据。
    _R892_BENCH_JOBS: Dict[str, Dict[str, Any]] = {}
    _R892_VIDEO_JOBS: Dict[str, Dict[str, Any]] = {}
    _R892_VIDEO_CANCELS: Dict[str, threading.Event] = {}
    _R892_STREAM_JOBS: Dict[str, Dict[str, Any]] = {}
    _R892_STREAM_CANCELS: Dict[str, threading.Event] = {}
    _R892_LOCK = threading.Lock()
    _R892_COST_WRITE_LOCK = threading.Lock()  # 所有独立 tracker 共用：串行化同一 ledger 的 append
    _R892_BENCH_HISTORY_LOCK = threading.Lock()  # R11-SRV-02：history_r893.jsonl 并发 append 串行化
    _R892_MAX_JOBS = 24
    _r892_profiles_path = project_root / "configs" / "llm_profiles.json"
    _r892_prefs_path = project_root / "configs" / "ux_preferences.json"
    _r892_cost_ledger = project_root / "reports" / "cost_ledger_r885.jsonl"
    _r892_cost_prices = project_root / "configs" / "model_prices_r885.json"
    #: 最近一次计量（analyze 或 benchmark）的独立 tracker，仅用于 /api/cost/summary 的「本次」。
    #: 每个请求/评测各自 new 一个 CostTracker（共享 append-only 台账），不再共用 execution bucket。
    _r892_latest_tracker = None

    def _r892_now() -> str:
        return datetime.now().astimezone().isoformat(timespec="seconds")

    def _r892_new_tracker():
        """一次 analyze / benchmark 独占的 CostTracker（ledger 路径相同，execution 分桶独立）。"""
        import cost_tracker_r885

        class _R892SerializedLedgerTracker(cost_tracker_r885.CostTracker):
            # 每个 tracker 各有 self._lock；但所有 tracker 追加同一个 ledger 文件，
            # Windows 上并发 open("a")/write 会丢行（实测 2 个并发 analyze 只剩 2 行）。
            # HTTP 层共用一把写锁，只在落盘的那一小段串行化，互不阻塞各自的 bucket。
            def _append(self, record):
                with _R892_COST_WRITE_LOCK:
                    return super()._append(record)

        return _R892SerializedLedgerTracker(
            ledger_path=_r892_cost_ledger, prices_path=_r892_cost_prices
        )

    def _r892_tracker():
        """返回最近一次计量的 tracker（没有则返回空 tracker）；仅供 summary 读，不写。"""
        with _R892_LOCK:
            current = _r892_latest_tracker
        return current if current is not None else _r892_new_tracker()

    def _r892_mark_latest_tracker(tracker) -> None:
        nonlocal _r892_latest_tracker
        with _R892_LOCK:
            _r892_latest_tracker = tracker

    def _r892_prune(jobs: Dict[str, Dict[str, Any]]) -> None:
        evicted: list = []
        with _R892_LOCK:
            if len(jobs) <= _R892_MAX_JOBS:
                return
            finished = sorted(
                # R2-S4-02：stopped 也是终态（video/stream 停止后置 stopped）；之前只淘汰
                # done/error，停止的任务永不 pop，内存与 runs/ 产物无上限增长。
                (k for k, v in jobs.items()
                 if v.get("status") in ("done", "error", "stopped")),
                key=lambda k: jobs[k].get("created_ts") or 0.0,
            )
            for key in finished[: max(0, len(jobs) - _R892_MAX_JOBS)]:
                _job = jobs.pop(key, None)
                if isinstance(_job, dict):
                    evicted.append((key, _job))
        # r896 S4-08：被内存淘汰的 job 产物一起清（只清本服务自己生成、以 job_id 命名的
        # runs/ 子目录和 benchmark 结果文件；不碰用户上传之外的数据）。
        for _key, _job in evicted:
            try:
                if _job.get("masked_url") is not None:
                    _R892_STREAM_CANCELS.pop(_key, None)
                    shutil.rmtree(project_root / "runs" / "stream_r892" / _key, ignore_errors=True)
                elif _job.get("dataset") is not None:
                    (project_root / "reports" / "benchmark_r892" / f"{_key}_{_job.get('dataset')}.json").unlink(missing_ok=True)
                elif isinstance(_job.get("video"), dict):
                    _R892_VIDEO_CANCELS.pop(_key, None)
                    shutil.rmtree(project_root / "runs" / "video_r892" / _key, ignore_errors=True)
            except OSError:
                logger.exception("r892 prune artifact cleanup failed")

    # ---------------------------------------------------------------- r896 CT-01：单次花费预算门
    _CT01_BUDGET_LOCAL = threading.local()

    def _ct01_prefs() -> Dict[str, Any]:
        """与设置页 / /api/cost/summary 读同一份 preferences。"""
        try:
            import preferences_r885 as prefs_mod
            prefs, _warnings = prefs_mod.load_with_warnings(path=_r892_prefs_path)
            return prefs if isinstance(prefs, dict) else {}
        except Exception:  # noqa: BLE001 - 读不到偏好时 check_budget 用默认值
            return {}

    def _ct01_gate(tracker) -> Dict[str, Any]:
        """调用 CostTracker.check_budget，把 exceeded / 未知单价统一成 allowed+可读原因。"""
        try:
            budget = tracker.check_budget(_ct01_prefs())
        except Exception as err:  # noqa: BLE001 - 预算判断本身失败就保守停
            return {"allowed": False, "reason": "budget_check_error",
                    "message": f"预算检查失败（{type(err).__name__}），已按保守策略停止调用模型。",
                    "budget": {}}
        allowed = bool(budget.get(
            "can_proceed",
            (not budget.get("exceeded")) and int(budget.get("unknown_cost_calls") or 0) == 0,
        ))
        if allowed:
            return {"allowed": True, "reason": "", "message": "", "budget": budget}
        if budget.get("exceeded"):
            reason = "exceeded"
            msg = str(budget.get("message") or "本次估算花费已达单次花费上限")
            msg += "。已停止继续调用模型；请提高单次花费上限，或开始新一轮执行后再试。"
        else:
            reason = "unknown_price"
            n_unknown = int(budget.get("unknown_cost_calls") or 0)
            msg = (f"本次有 {n_unknown} 次调用的单价未知，无法确认是否超出单次花费上限；"
                   "按保守策略已停止继续调用模型。请先在 configs/model_prices_r885.json 配置该模型单价。")
        return {"allowed": False, "reason": reason, "message": msg, "budget": budget}

    # CT-01 server 接线（final）：请求前 reserve_call 需要保守 token 上界。
    # 说明：文本按字符数（中/英文均不低于常见 tokenizer 的保守上界）计；
    # 每张图固定 8192 token 上界（覆盖高分辨率多 tile）；补 1024 系统开销。
    _CT01_PROMPT_OVERHEAD_TOKENS = 1024
    _CT01_IMAGE_TOKEN_BOUND = 8192
    _CT01_COMPLETION_TOKEN_BOUND = 4096

    def _ct01_token_bounds(method_name: str, args: tuple, kwargs: Dict[str, Any], llm: Any):
        """给一次 LLM 方法调用保守 prompt/completion token 上界（不读取实际响应）。"""
        if method_name == "complete_json":
            system = kwargs.get("system", args[0] if len(args) > 0 else "")
            user = kwargs.get("user", args[1] if len(args) > 1 else "")
            text = str(system or "") + "\n" + str(user or "")
            n_images = 0
        else:
            prompt = kwargs.get("prompt", args[0] if len(args) > 0 else "")
            text = str(prompt or "")
            if method_name == "analyze_images":
                imgs = kwargs.get("image_paths", args[1] if len(args) > 1 else [])
                if isinstance(imgs, (str, bytes, os.PathLike)):
                    imgs = [imgs]
                n_images = len(list(imgs or []))
            elif method_name == "analyze_image":
                img = kwargs.get("image_path", args[1] if len(args) > 1 else None)
                n_images = 1 if img is not None else 0
            else:
                n_images = 0
        prompt_bound = (_CT01_PROMPT_OVERHEAD_TOKENS + len(text)
                        + n_images * _CT01_IMAGE_TOKEN_BOUND)
        try:
            mt = int(getattr(llm, "max_tokens", 0) or 0)
        except (TypeError, ValueError):
            mt = 0
        completion_bound = mt if mt > 0 else _CT01_COMPLETION_TOKEN_BOUND
        return max(1, int(prompt_bound)), max(1, int(completion_bound))

    def _ct01_reserve_for_llm_call(tracker, llm: Any, prompt_bound: int, completion_bound: int) -> Dict[str, Any]:
        """reserve one top-level LLM call; Dispatcher 按全部候选尝试的最坏情况先占。"""
        prefs = _ct01_prefs()
        # 普通 LLM 有单一 model；DispatcherLLM 可能在一次顶层调用中依次尝试多个候选。
        is_dispatcher = bool(getattr(llm, "backends", None)) or hasattr(llm, "dispatcher")
        try:
            if not is_dispatcher:
                model = str(getattr(llm, "model", "") or getattr(llm, "configured_model", "") or "unknown")
                return tracker.reserve_call(
                    prefs, model, max_prompt_tokens=prompt_bound,
                    max_completion_tokens=completion_bound,
                )
            plan = llm.dispatcher.candidates()
            selected = list(plan.get("selected") or [])
            try:
                budget = int(plan.get("budget") or 0)
            except (TypeError, ValueError):
                budget = 0
            ordered = selected[:max(0, budget)]
            if not ordered:
                # 无候选时原调用会抛 LLMCallError，不会花钱；不虚占预算。
                return {"allowed": True, "reason": "", "reservation_id": None,
                        "reserved_usd": 0.0, "budget": {}, "message": ""}
            total_bound = 0.0
            for backend in ordered:
                model = str(getattr(backend, "model", "") or "")
                price = tracker.price_for(model)
                bound = cost_tracker_r885._compute_cost(prompt_bound, completion_bound, price)
                if bound is None:
                    # 未知单价：让 reserve_call 统一给出 unknown_price（拒绝在花钱前）。
                    return tracker.reserve_call(
                        prefs, model, max_prompt_tokens=prompt_bound,
                        max_completion_tokens=completion_bound,
                    )
                total_bound += float(bound)
            # 传显式总上界（最大尝试次数 × 每次候选最坏价）；不用 token_bound 防止只按第一个候选计。
            return tracker.reserve_call(
                prefs, str(getattr(ordered[0], "model", "") or "dispatcher"),
                max_cost_usd=round(total_bound, 10),
            )
        except Exception as err:  # noqa: BLE001 - 预算判断本身失败就保守停
            return {"allowed": False, "reason": "budget_check_error",
                    "message": f"预算预留失败（{type(err).__name__}），已按保守策略停止调用模型。",
                    "budget": {}}

    def _ct01_append_record(run: Dict[str, Any], entry: Dict[str, Any], rec: Dict[str, Any]) -> None:
        run.setdefault("records", []).append({
            "model": str(entry.get("model") or rec.get("model") or "unknown"),
            "task": entry.get("task"),
            "prompt_tokens": rec.get("prompt_tokens"),
            "completion_tokens": rec.get("completion_tokens"),
            "est_cost_usd": rec.get("est_cost_usd"),
            "price_known": rec.get("price_known"),
            "ledger_written": rec.get("ledger_written"),
            "reservation_id": rec.get("reservation_id"),
        })

    def _ct01_settle_llm_usage(run: Dict[str, Any], llm: Any, reservation_id: Optional[str]) -> None:
        """请求返回后 settle 一次性 usage；无 usage / 异常则 release；多尝试逐条记但全程持预留。"""
        log = getattr(llm, "usage_log", None)
        entries: List[Dict[str, Any]] = []
        if isinstance(log, list):
            seen = int(run.get("usage_seen") or 0)
            if seen > len(log):
                seen = 0
            entries = [entry for entry in log[seen:] if isinstance(entry, dict)]
            run["usage_seen"] = len(log)
        tracker = run.get("tracker")
        if tracker is None:
            return
        try:
            if not entries:
                if reservation_id:
                    tracker.release_reservation(reservation_id)
                return
            usage_rows = [
                ({"prompt_tokens": int(e.get("prompt_tokens") or 0),
                  "completion_tokens": int(e.get("completion_tokens") or 0),
                  "total_tokens": int(e.get("total_tokens") or 0)},
                 str(e.get("model") or "unknown"), e)
                for e in entries
            ]
            if len(usage_rows) == 1 and reservation_id:
                usage, model, entry = usage_rows[0]
                try:
                    rec = tracker.settle_reservation(reservation_id, usage, model=model)
                except Exception as err:  # noqa: BLE001 - 结算失败释放预留，不影响响应
                    logger.warning("ct01 budget reservation settle failed: %s", type(err).__name__)
                    try:
                        tracker.release_reservation(reservation_id)
                    except Exception:  # noqa: BLE001
                        pass
                    return
                if rec.get("settled"):
                    _ct01_append_record(run, entry, rec)
                return
            # Dispatcher 多候选尝试：预留覆盖了最坏总上界，仍在占住时逐条按各自模型 record，
            # 避免把不同单价的 usage 错记到一个模型；最后 release 未用部分。
            for usage, model, entry in usage_rows:
                try:
                    rec = tracker.record(usage, model)
                except Exception as err:  # noqa: BLE001
                    logger.warning("ct01 budget usage record failed: %s", type(err).__name__)
                    continue
                _ct01_append_record(run, entry, rec)
        finally:
            if reservation_id and len(entries) != 1:
                try:
                    tracker.release_reservation(reservation_id)
                except Exception:  # noqa: BLE001
                    pass

    def _ct01_install_budget_llm(llm: Any) -> Any:
        """在 pipeline 的 LLM 实例上包一层：每个顶层请求前 gate，成功后立刻记 usage。

        只包 analyze_images / analyze_image / complete_json；depth 保证 analyze_image 内部
        再调 analyze_images 时不会重复 gate / 重复记账。mock 不拦截（它不发模型请求、不花钱）。
        """
        if llm is None or getattr(llm, "_ct01_budget_llm", False):
            return llm
        if str(getattr(llm, "mode", "") or "").strip().lower() == "mock":
            return llm
        for method_name in ("analyze_images", "analyze_image", "complete_json"):
            original = getattr(llm, method_name, None)
            if not callable(original):
                continue

            # R2-S3-01：method_name 必须按值绑定到每一轮的闭包；for 循环结束后它会变成
            # "complete_json"，导致 analyze_images / analyze_image 少算每图 8192 tokens。
            def _make_guarded(original_callable, _method_name=method_name):
                def _budget_guarded(*args, **kwargs):
                    run = getattr(_CT01_BUDGET_LOCAL, "run", None)
                    if run is None or int(getattr(_CT01_BUDGET_LOCAL, "depth", 0) or 0) > 0:
                        return original_callable(*args, **kwargs)
                    prompt_bound, completion_bound = _ct01_token_bounds(_method_name, args, kwargs, llm)
                    gate = _ct01_reserve_for_llm_call(
                        run["tracker"], llm, prompt_bound, completion_bound
                    )
                    if not gate.get("allowed"):
                        reason = str(gate.get("reason") or "")
                        msg = str(gate.get("message") or "预算检查未通过，未调用模型。")
                        if "未调用模型" not in msg:
                            if reason == "unknown_price":
                                msg += "。未调用模型；请先在 configs/model_prices_r885.json 配置该模型单价。"
                            elif reason == "exceeded":
                                msg += "。已停止继续调用模型；请提高单次花费上限，或开始新一轮执行后再试。"
                            else:
                                msg += "。未调用模型。"
                        run["blocked"] = {
                            "allowed": False, "reason": reason, "message": msg,
                            "budget": gate.get("budget") or {},
                        }
                        raise cost_tracker_r885.BudgetExhausted(msg)
                    _CT01_BUDGET_LOCAL.depth = 1
                    try:
                        return original_callable(*args, **kwargs)
                    finally:
                        _CT01_BUDGET_LOCAL.depth = 0
                        _ct01_settle_llm_usage(run, llm, gate.get("reservation_id"))
                return _budget_guarded

            try:
                setattr(llm, method_name, _make_guarded(original))
            except Exception:  # noqa: BLE001 - 个别 LLM 对象不可写时退回 preflight/请求后检查
                logger.warning("ct01 budget guard could not wrap %s", method_name)
        try:
            llm._ct01_budget_llm = True
        except Exception:  # noqa: BLE001
            pass
        return llm

    def _ct01_make_benchmark_guard(tracker, state: Dict[str, Any]):
        def _guard():
            if state.get("blocked"):
                return str(state["blocked"].get("message") or "预算已阻止继续调用模型")
            gate = _ct01_gate(tracker)
            if gate["allowed"]:
                return None
            state["blocked"] = gate
            return gate["message"]
        return _guard

    def _ct01_wrap_benchmark_call(call, tracker, model: str, state: Dict[str, Any]):
        """每个 benchmark 模型请求前原子 reserve；返回 usage 后 settle；异常/无 usage 必 release。"""
        def _wrapped(image_path: str, prompt: str) -> Dict[str, Any]:
            prompt_bound, completion_bound = _ct01_token_bounds(
                "analyze_image", (prompt, image_path), {}, call
            )
            try:
                gate = tracker.reserve_call(
                    _ct01_prefs(), model, max_prompt_tokens=prompt_bound,
                    max_completion_tokens=completion_bound,
                )
            except Exception as err:  # noqa: BLE001 - 预算失败保守停
                gate = {"allowed": False, "reason": "budget_check_error",
                        "message": f"预算预留失败（{type(err).__name__}），已按保守策略停止调用模型。",
                        "budget": {}}
            if not gate.get("allowed"):
                reason = str(gate.get("reason") or "")
                msg = str(gate.get("message") or "预算检查未通过，未调用模型。")
                if "未调用模型" not in msg:
                    if reason == "unknown_price":
                        msg += "。未调用模型；请先在 configs/model_prices_r885.json 配置该模型单价。"
                    else:
                        msg += "。未调用模型。"
                state["blocked"] = {"allowed": False, "reason": reason, "message": msg,
                                    "budget": gate.get("budget") or {}}
                raise cost_tracker_r885.BudgetExhausted(msg)
            rid = gate.get("reservation_id")
            try:
                resp = call(image_path, prompt)
            except BaseException:
                if rid:
                    try:
                        tracker.release_reservation(rid)
                    except Exception:  # noqa: BLE001
                        pass
                raise
            usage = resp.get("usage") if isinstance(resp, dict) else None
            if isinstance(usage, dict) and usage:
                try:
                    rec = tracker.settle_reservation(rid, {
                        "prompt_tokens": int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0),
                        "completion_tokens": int(usage.get("completion_tokens") or usage.get("output_tokens") or 0),
                        "total_tokens": int(usage.get("total_tokens") or 0),
                    }, model=model)
                    if rec.get("settled"):
                        state["recorded"] = int(state.get("recorded") or 0) + 1
                        state.setdefault("records", []).append(rec)
                except Exception as err:  # noqa: BLE001 - 下一轮 gate 仍会保守判断
                    logger.warning("ct01 benchmark usage record failed: %s", type(err).__name__)
                    if rid:
                        try:
                            tracker.release_reservation(rid)
                        except Exception:  # noqa: BLE001
                            pass
            else:
                if rid:
                    try:
                        tracker.release_reservation(rid)
                    except Exception:  # noqa: BLE001
                        pass
            return resp
        _wrapped.model = model  # type: ignore[attr-defined]
        return _wrapped

    # ---------------------------------------------------------------- r893：在线花费 / 评测按 profile+用途
    def _r893_attach_online_cost(payload: Dict[str, Any], budget_run: Optional[Dict[str, Any]] = None) -> None:
        """把本次 analyze 调度层拿到的 token usage 记入 cost_tracker 台账，并在响应里写明 est. 花费。

        数据来源：``report.config.dispatch``（DispatcherLLM.routing_summary）的 ``usage_log`` /
        ``usage``。mock / 旧直连 / 模型未回传 usage 时不记假账：``est_cost_usd=None``。
        """
        config = payload.get("config") if isinstance(payload.get("config"), dict) else {}
        dispatch = config.get("dispatch") if isinstance(config.get("dispatch"), dict) else {}
        raw_log = dispatch.get("usage_log") if isinstance(dispatch.get("usage_log"), list) else []
        entries = [e for e in raw_log if isinstance(e, dict)]
        try:
            calls = int(dispatch.get("calls") or 0)
        except (TypeError, ValueError):
            calls = 0
        base: Dict[str, Any] = {
            "currency": "USD", "cost_label": "est.", "calls": calls,
            "calls_with_usage": 0, "calls_without_usage": 0, "recorded": False,
        }
        if not entries:
            payload["est_cost_usd"] = None
            payload["usage"] = None
            payload["cost"] = {
                **base, "calls_without_usage": calls,
                "note": ("本次响应里没有 token usage（mock / 旧直连 / 模型未回传 usage），未记入花费台账；"
                         "est_cost_usd=null 不是 0。"),
            }
            return
        records: List[Dict[str, Any]] = []
        if budget_run is not None and budget_run.get("tracker") is not None:
            # r896 CT-01：analyze 开始时就建了独立 tracker 并在每次模型请求后立刻记账；
            # 这里绝不能再次 start_execution（会清掉预算桶）或重复记同一笔 usage。
            tracker = budget_run["tracker"]
            execution_id = budget_run.get("execution_id")
            records = [dict(r) for r in (budget_run.get("records") or []) if isinstance(r, dict)]
        else:
            tracker = _r892_new_tracker()
            try:
                execution_id = tracker.start_execution()  # 一次 analyze = 一次执行（「本次」花费）
                _r892_mark_latest_tracker(tracker)
            except Exception:  # noqa: BLE001
                execution_id = None
        # 已由请求前 wrapper 记过的 records 不再记；剩余的（例如测试用假 pool 直接回放 usage_log）补记。
        # 正常真实路径 len(records) == len(entries)，这里循环为空。
        for entry in entries[len(records):]:
            usage = {
                "prompt_tokens": int(entry.get("prompt_tokens") or 0),
                "completion_tokens": int(entry.get("completion_tokens") or 0),
                "total_tokens": int(entry.get("total_tokens") or 0),
            }
            model = str(entry.get("model") or "unknown")
            try:
                rec = tracker.record(usage, model)
            except Exception as err:  # noqa: BLE001 - 单笔记账失败不中断响应
                logger.warning("online cost record failed model=%s error_type=%s", model, type(err).__name__)
                continue
            records.append({
                "model": model, "task": entry.get("task"),
                "prompt_tokens": rec.get("prompt_tokens"),
                "completion_tokens": rec.get("completion_tokens"),
                "est_cost_usd": rec.get("est_cost_usd"),
                "price_known": rec.get("price_known"),
                "ledger_written": rec.get("ledger_written"),
            })
        known = [r["est_cost_usd"] for r in records
                 if isinstance(r.get("est_cost_usd"), (int, float))
                 and not isinstance(r.get("est_cost_usd"), bool)]
        unknown = sum(1 for r in records if r.get("est_cost_usd") is None)
        est = round(float(sum(known)), 10) if known else None
        prompt_tokens = sum(int(r.get("prompt_tokens") or 0) for r in records)
        completion_tokens = sum(int(r.get("completion_tokens") or 0) for r in records)
        missing = max(0, calls - len(records))
        payload["usage"] = {
            "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "calls_with_usage": len(records), "calls": calls, "calls_without_usage": missing,
        }
        payload["est_cost_usd"] = est
        payload["cost"] = {
            **base, "recorded": bool(records),
            "ledger_written": bool(records and any(r.get("ledger_written") for r in records)),
            "execution_id": execution_id, "records": records,
            "calls_with_usage": len(records), "calls_without_usage": missing,
            "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
            "est_cost_usd": est, "cost_complete": unknown == 0,
            "unknown_price_calls": unknown,
            "note": ("按 configs/model_prices_r885.json 估算（est.，不是账单），已写入 "
                     "reports/cost_ledger_r885.jsonl；未知单价的调用只记 token、est_cost_usd 为 null。"),
        }

    def _r893_bench_task(dataset: str) -> str:
        """基准 → profiles 用途：bbox56=识别(recognition)，risk71=风险分析(risk)。"""
        return "recognition" if dataset == "bbox56" else "risk"

    def _r893_bench_profile_view(profile_id: str, dataset: str):
        """校验档案能否用于该基准（存在 / 启用 / 勾了对应用途 / 可调用）。返回 (public view, error)。"""
        import model_profiles_r888 as mp

        try:
            view = mp.get_profile(profile_id, path=_r892_profiles_path, config_path=llm_config_path)
        except Exception:  # noqa: BLE001 - 不存在 / 文件损坏都按不可用返回 400
            return None, f"未找到模型档案：{str(profile_id)[:64]}"
        task = _r893_bench_task(dataset)
        label = "识别（bbox）" if task == "recognition" else "风险分析"
        name = view.get("name") or str(profile_id)[:64]
        if not view.get("enabled"):
            return None, f"模型档案「{name}」已停用，不能用于评测"
        if not (view.get("tasks") or {}).get(task):
            return None, (f"模型档案「{name}」未勾选「{label}」用途，不能用于 {dataset} 评测；"
                          f"请到「多模型 / API Key 管理」勾选对应用途，或改用当前生效模型")
        if not view.get("usable"):
            return None, f"模型档案「{name}」不可用（未配置 API Key，或三项任务都未勾选）"
        return view, None

    def _r893_bench_model_options() -> Dict[str, List[Dict[str, Any]]]:
        """评测下拉的模型选项：当前 settings 模型 + 全部已启用档案（可用的可选，不可用的置灰并写明原因）。

        每个选项带 ``name`` / ``model`` / ``tasks`` / ``task_label`` / ``usable`` / ``task_match`` /
        ``selectable`` / ``hint``，供 UI 显示「名字 · 用途 · 是否可用」。
        不可用原因分三类：未勾所选基准的用途、未配置 API Key、其它不可用。
        真正的拦截在 ``_r893_bench_profile_view``（plan/run 都校验），这里只是展示层。
        """
        import model_profiles_r888 as mp

        settings = _r892_current_settings()
        cur_model = str(settings.get("model") or "")
        cur_usable = bool(settings.get("api_key"))
        try:
            all_views = mp.list_profiles(path=_r892_profiles_path, config_path=llm_config_path)
        except Exception:  # noqa: BLE001 - 档案读不到时仍返回当前模型选项
            all_views = []
        enabled_views = [v for v in (all_views or []) if isinstance(v, dict) and v.get("enabled")]
        out: Dict[str, List[Dict[str, Any]]] = {}
        for dataset, task in (("bbox56", "recognition"), ("risk71", "risk")):
            task_label = "识别（bbox）" if task == "recognition" else "风险分析"
            cur_label = (f"当前生效模型 · {cur_model or '未配置'}（模型设置 · "
                         f"{'可用 · 通用' if cur_usable else '不可用：未配置 API Key，仅 mock 自检'}）")
            options: List[Dict[str, Any]] = [{
                "value": "", "profile_id": None,
                "label": cur_label,
                "name": "当前生效模型", "model": cur_model, "source": "current_settings",
                "provider": settings.get("provider") or "", "protocol": None,
                "tasks": {"recognition": True, "risk": True},
                "task_label": f"{task_label}（当前模型通用）",
                # 当前模型始终可选：没有 Key 时仍要能勾 mock 自检（真实 run 由后端 400 拦截）。
                "usable": cur_usable, "task_match": True, "selectable": True,
                "hint": ("可用：使用「模型设置」里的当前模型与 Key" if cur_usable else
                         "不可用：模型设置里没有 API Key；真实评测会被后端拒绝，仅可勾 mock 自检；"
                         "要真跑请改用已配 Key 的模型档案"),
                "disabled_reason": "" if cur_usable else "模型设置未配置 API Key",
            }]
            for view in enabled_views:
                pid = str(view.get("id") or "")
                name = str(view.get("name") or pid)
                tasks = view.get("tasks") or {}
                match = bool(tasks.get(task))
                usable = bool(view.get("usable"))
                selectable = bool(usable and match)
                if selectable:
                    reason = ""
                elif not match:
                    reason = f"未勾选「{task_label}」用途"
                elif not usable:
                    reason = "未配置 API Key"
                else:
                    reason = "档案不可用"
                label = (f"{name} · {view.get('model') or '—'}（档案 · 可用 · 用于{task_label}）"
                         if selectable else
                         f"{name} · {view.get('model') or '—'}（档案 · 不可用：{reason}）")
                options.append({
                    "value": pid, "profile_id": pid, "label": label,
                    "name": name, "model": view.get("model") or "", "source": "llm_profile",
                    "provider": view.get("provider"), "protocol": view.get("protocol"),
                    "tasks": tasks, "task_label": task_label,
                    "usable": usable, "task_match": match, "selectable": selectable,
                    "hint": (f"可用：用于 {dataset} 评测（用途：{task_label}；模型 {view.get('model') or '—'}）"
                             if selectable else f"不可用于 {dataset} 评测：{reason}"),
                    "disabled_reason": reason,
                })
            out[dataset] = options
        return out

    def _r892_current_settings() -> Dict[str, Any]:
        try:
            s = _llm_settings()
        except Exception:  # noqa: BLE001 - 配置坏了也要给「未配置」而不是 500
            return {}
        return s if isinstance(s, dict) else {}

    # ---------------------------------------------------------------- 多模型 / API Key 管理
    def _r892_mutation(payload: Dict[str, Any], status: int = 200):
        import model_profiles_r888 as mp

        try:
            payload["summary"] = mp.summary(path=_r892_profiles_path, config_path=llm_config_path)
        except Exception:  # noqa: BLE001 - 摘要失败不影响已完成的写操作
            pass
        payload["ok"] = True
        return jsonify(payload), status

    @app.get("/api/profiles")
    def api_profiles_list():
        import model_profiles_r888 as mp

        try:
            data = mp.public_state(path=_r892_profiles_path, config_path=llm_config_path)
        except mp.ProfileError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except Exception as err:  # noqa: BLE001
            logger.exception("profiles load failed")
            return jsonify({"ok": False, "error": f"读取模型档案失败：{type(err).__name__}"}), 500
        data["ok"] = True
        return jsonify(data)

    @app.post("/api/profiles")
    def api_profiles_add():
        import model_profiles_r888 as mp

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        try:
            view = mp.add_profile(
                body.get("name"), body.get("provider"), body.get("base_url", ""),
                body.get("model"), body.get("api_key", "") or "",
                protocol=body.get("protocol") or None,
                tasks=body.get("tasks") if isinstance(body.get("tasks"), dict) else None,
                path=_r892_profiles_path, config_path=llm_config_path,
            )
        except mp.ProfileNotFound as exc:
            return jsonify({"ok": False, "error": str(exc)}), 404
        except mp.ProfileError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return _r892_mutation({"profile": view}, 201)

    @app.patch("/api/profiles/<profile_id>")
    def api_profiles_update(profile_id: str):
        import model_profiles_r888 as mp

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        kwargs: Dict[str, Any] = {}
        for field in ("name", "provider", "base_url", "model", "protocol", "tasks", "enabled"):
            if field in body and body[field] is not None:
                kwargs[field] = body[field]
        # Key 只从请求体读取，不写日志、不回显；留空 / 掩码 = 不改。
        if isinstance(body.get("api_key"), str) and body["api_key"].strip() not in ("", "***", "********"):
            kwargs["api_key"] = body["api_key"]
        if body.get("clear_key") is True:
            kwargs["clear_key"] = True
        if not kwargs:
            return jsonify({"ok": False, "error": "没有可更新的字段"}), 400
        try:
            view = mp.update_profile(profile_id, path=_r892_profiles_path,
                                     config_path=llm_config_path, **kwargs)
        except mp.ProfileNotFound as exc:
            return jsonify({"ok": False, "error": str(exc)}), 404
        except mp.ProfileError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return _r892_mutation({"profile": view})

    @app.patch("/api/profiles/<profile_id>/tasks")
    def api_profiles_tasks(profile_id: str):
        import model_profiles_r888 as mp

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        if "recognition" not in body or "risk" not in body:
            return jsonify({"ok": False, "error": "tasks 需要同时给出 recognition 与 risk"}), 400
        try:
            view = mp.set_tasks(
                profile_id, body.get("recognition"), body.get("risk"),
                orchestrator=body.get("orchestrator"),
                path=_r892_profiles_path, config_path=llm_config_path,
            )
        except mp.ProfileNotFound as exc:
            return jsonify({"ok": False, "error": str(exc)}), 404
        except mp.ProfileError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return _r892_mutation({"profile": view})

    @app.delete("/api/profiles/<profile_id>")
    def api_profiles_delete(profile_id: str):
        import model_profiles_r888 as mp

        try:
            view = mp.delete_profile(profile_id, path=_r892_profiles_path, config_path=llm_config_path)
        except mp.ProfileNotFound as exc:
            return jsonify({"ok": False, "error": str(exc)}), 404
        except mp.ProfileError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return _r892_mutation({"deleted": view})

    @app.post("/api/profiles/<profile_id>/test")
    def api_profiles_test(profile_id: str):
        import model_profiles_r888 as mp

        body = request.get_json(silent=True)
        if body is None:
            body = {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        try:
            timeout = max(3, min(int(body.get("timeout") or 20), 60))
        except (TypeError, ValueError):
            timeout = 20
        try:
            result = mp.probe_profile(profile_id, timeout=timeout, path=_r892_profiles_path,
                                      config_path=llm_config_path)
        except mp.ProfileError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 404
        # 探活失败 = 200 + ok:false（前端直接显示 error），不是 500。
        return jsonify(result)

    @app.post("/api/profiles/<profile_id>/activate")
    def api_profiles_activate(profile_id: str):
        import model_profiles_r888 as mp

        try:
            active = mp.set_active_default(profile_id, path=_r892_profiles_path,
                                           config_path=llm_config_path)
        except mp.ProfileNotFound as exc:
            return jsonify({"ok": False, "error": str(exc)}), 404
        except mp.ProfileError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return _r892_mutation({"active_default": active})

    # ---------------------------------------------------------------- 偏好 / 花费 / 准确率自评
    @app.get("/api/preferences")
    def api_preferences_get():
        import preferences_r885 as prefs_mod

        try:
            prefs, warnings = prefs_mod.load_with_warnings(path=_r892_prefs_path)
        except Exception as err:  # noqa: BLE001
            logger.exception("preferences load failed")
            return jsonify({"ok": False, "error": f"读取偏好设置失败：{type(err).__name__}"}), 500
        return jsonify({"ok": True, "prefs": prefs, "warnings": warnings})

    @app.post("/api/preferences")
    def api_preferences_save():
        import preferences_r885 as prefs_mod

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        patch = body.get("patch") if isinstance(body.get("patch"), dict) else body
        patch = {k: v for k, v in patch.items()
                 if not str(k).startswith("_") and k not in ("ok", "patch")}
        if not patch:
            return jsonify({"ok": False, "error": "没有可保存的偏好字段"}), 400
        try:
            prefs = prefs_mod.update(patch, path=_r892_prefs_path)
        except prefs_mod.PreferenceError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        # 关闭 accuracy_optin 时清掉旧的本机估算结果（不留可被误读的旧数字）。
        if prefs.get("accuracy_optin") is False:
            try:
                import accuracy_estimator_r890 as ae

                ae.clear_estimate(path=project_root / "reports" / "accuracy_estimates_r890.json",
                                  project_root=project_root)
            except Exception:  # noqa: BLE001 - 清理失败不影响偏好保存
                pass
        try:
            _retention_after_preference_save(prefs)
        except Exception:  # noqa: BLE001 - scheduler must never break preference save
            logger.exception("retention scheduler preference hook failed")
        return jsonify({"ok": True, "prefs": prefs})

    @app.post("/api/preferences/reset")
    def api_preferences_reset():
        import preferences_r885 as prefs_mod

        try:
            prefs = prefs_mod.reset_defaults(path=_r892_prefs_path)
        except prefs_mod.PreferenceError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        try:
            import accuracy_estimator_r890 as ae

            ae.clear_estimate(path=project_root / "reports" / "accuracy_estimates_r890.json",
                              project_root=project_root)
        except Exception:  # noqa: BLE001
            pass
        try:
            _retention_after_preference_save(prefs)
        except Exception:  # noqa: BLE001
            logger.exception("retention scheduler preference hook failed")
        return jsonify({"ok": True, "prefs": prefs})

    # ---------------------------------------------------------------- r896 FB-09 反馈调优后端
    _R896_TUNING_SECRET_KEY_RE = re.compile(
        r"(api[_-]?key|authorization|secret|password|credential|access[_-]?token|refresh[_-]?token|bearer)",
        re.I,
    )

    def _r896_tuning_error(message: str, code: str = "invalid_feedback_tuning_request",
                           status: int = 400, **extra: Any):
        payload = {"ok": False, "error": message, "error_code": code}
        payload.update(extra)
        return jsonify(payload), status

    def _r896_tuning_options(raw: Any, *, from_query: bool) -> Dict[str, Any]:
        """Validate optional min_n/max_n/profile_id (JSON: int only; query: ASCII digits)."""
        import feedback_tuning_r891 as ft

        defaults = {"min_n": int(ft.MIN_N), "max_n": 6}
        if not hasattr(raw, "get"):
            raw = {}
        if not from_query:
            unknown = sorted(str(k) for k in raw if k not in ("min_n", "max_n", "profile_id"))
            if unknown:
                raise ValueError("只接受 min_n / max_n；收到未知字段：" + "、".join(unknown[:5]))
        out: Dict[str, int] = {}
        for key, lo, hi in (("min_n", 1, 10000), ("max_n", 0, 100)):
            value = raw.get(key)
            if value is None:
                out[key] = defaults[key]
                continue
            if from_query:
                text = str(value).strip()
                if not re.fullmatch(r"\d{1,6}", text):
                    raise ValueError(f"{key} 必须是非负整数")
                parsed = int(text)
            else:
                if isinstance(value, bool) or not isinstance(value, int):
                    raise ValueError(f"{key} 必须是整数")
                parsed = value
            if parsed < lo or parsed > hi:
                raise ValueError(f"{key} 必须在 {lo}..{hi} 之间")
            out[key] = parsed
        # r896 PF-06：显式选择 orchestrator profile；None=自动选 active/first eligible。
        profile_id = raw.get("profile_id") if hasattr(raw, "get") else None
        if profile_id is not None:
            if not isinstance(profile_id, str):
                raise ValueError("profile_id 必须是字符串")
            profile_id = profile_id.strip()
            if len(profile_id) > 120 or any(ord(ch) < 32 for ch in profile_id):
                raise ValueError("profile_id 不合法")
            out["profile_id"] = profile_id or None
        else:
            out["profile_id"] = None
        return out

    def _r896_tuning_prefs() -> Dict[str, Any]:
        import preferences_r885 as prefs_mod

        try:
            prefs_doc, _warnings = prefs_mod.load_with_warnings(path=_r892_prefs_path)
        except Exception:  # noqa: BLE001 - fail closed as disabled, never 500 on bad prefs
            prefs_doc = {}
        return prefs_doc if isinstance(prefs_doc, dict) else {}

    def _r896_tuning_sanitize(value: Any, root: Any) -> Any:
        """Drop secret-named fields and make the local project path relative-free."""
        if isinstance(value, dict):
            return {
                str(k): _r896_tuning_sanitize(v, root)
                for k, v in value.items()
                if not _R896_TUNING_SECRET_KEY_RE.search(str(k))
            }
        if isinstance(value, (list, tuple)):
            return [_r896_tuning_sanitize(v, root) for v in value]
        if isinstance(value, str):
            try:
                for needle in {str(root), str(Path(root).resolve())}:
                    if needle and needle not in (".", ".."):
                        value = value.replace(needle, ".")
            except Exception:  # noqa: BLE001
                pass
        return value

    @app.get("/api/feedback-tuning/preview")
    def api_feedback_tuning_preview():
        """Read-only local preview: opt-in -> stats/exemplars/advice; never calls a model."""
        import feedback_tuning_r891 as ft

        try:
            options = _r896_tuning_options(request.args, from_query=True)
        except ValueError as exc:
            return _r896_tuning_error(str(exc))
        prefs_doc = _r896_tuning_prefs()
        try:
            result = ft.run_tuning(
                project_root, prefs=prefs_doc, llm_call=None,
                min_n=options["min_n"], max_n=options["max_n"], write=False,
            )
        except Exception as err:  # noqa: BLE001
            logger.exception("feedback tuning preview failed")
            return _r896_tuning_error(
                f"读取反馈调优预览失败：{type(err).__name__}",
                "feedback_tuning_preview_failed", 500,
            )
        if result.get("enabled"):
            result["ai"] = {"skipped": True, "reason": "preview_only"}
            result["warnings"] = [
                w for w in (result.get("warnings") or [])
                if "未接入统筹调度AI" not in str(w)
            ]
        else:
            result.setdefault("stats", {})
            result.setdefault("exemplars", {"positive": [], "negative": []})
            result.setdefault("exemplar_block", "")
            result.setdefault("prompt_with_exemplars", "")
            result.setdefault("prompt_source", "")
            result.setdefault("n_feedback", 0)
            result.setdefault("local_only", True)
            result.setdefault("applied", False)
        result["preview_only"] = True
        result["draft_endpoint"] = "/api/feedback-tuning/draft"
        return jsonify({"ok": True, **_r896_tuning_sanitize(result, project_root)})

    @app.post("/api/feedback-tuning/draft")
    def api_feedback_tuning_draft():
        """Opt-in + configured provider -> validated pending draft. Never applies/writes anything."""
        import feedback_tuning_r891 as ft

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return _r896_tuning_error("请求体必须是 JSON 对象")
        try:
            options = _r896_tuning_options(body, from_query=False)
        except ValueError as exc:
            return _r896_tuning_error(str(exc))

        prefs_doc = _r896_tuning_prefs()
        info = ft.optin_info(prefs_doc)
        if not info.get("effective"):
            return _r896_tuning_error(
                "反馈调优未开启：只有显式设置 feedback_tuning_optin=true 才能生成 AI 草案。",
                "feedback_tuning_not_enabled", 403, enabled=False, optin=info,
            )
        # r896 PF-06：不再读旧 _llm_settings 直连 provider；改从模型档案里选
        # task=orchestrator 的 profile（显式 profile_id 或 active/first eligible），
        # fake/无网络由 model_profiles.build_llm_callable 负责。None → 安全 400。
        try:
            llm_call, provider_info = ft.build_orchestrator_llm_call(
                project_root, profile_id=options.get("profile_id")
            )
        except Exception as err:  # noqa: BLE001
            logger.exception("feedback tuning orchestrator build failed")
            return _r896_tuning_error(
                f"构造统筹调度 AI 失败：{type(err).__name__}，未调用模型、未生成草案。",
                "feedback_tuning_provider_unavailable", 400, enabled=True,
            )
        if llm_call is None:
            _why = str(provider_info.get("reason") or provider_info.get("status") or "") if isinstance(provider_info, dict) else ""
            return _r896_tuning_error(
                "未配置可用的统筹调度 AI" + (f"（{_why}）" if _why else "")
                + "，请先在模型档案中勾选“统筹调度 AI”并配置可用 Key；未调用模型、未生成草案。",
                "feedback_tuning_provider_unavailable", 400, enabled=True,
                provider=provider_info,
            )

        try:
            result = ft.run_tuning(
                project_root, prefs=prefs_doc, llm_call=llm_call,
                min_n=options["min_n"], max_n=options["max_n"], write=False,
            )
        except Exception as err:  # noqa: BLE001
            logger.exception("feedback tuning draft failed")
            return _r896_tuning_error(
                f"生成反馈调优草案失败：{type(err).__name__}",
                "feedback_tuning_draft_failed", 500,
            )
        result["applied"] = False
        result["pending_confirmation"] = True
        result["preview_only"] = False
        result["provider"] = provider_info
        return jsonify({"ok": True, **_r896_tuning_sanitize(result, project_root)})

    @app.get("/api/cost/summary")
    def api_cost_summary():
        import preferences_r885 as prefs_mod

        try:
            prefs, _warnings = prefs_mod.load_with_warnings(path=_r892_prefs_path)
        except Exception:  # noqa: BLE001
            prefs = {}
        tracker = _r892_tracker()
        try:
            execution = tracker.summary("execution")
            total = tracker.summary("all")
        except Exception as err:  # noqa: BLE001
            logger.exception("cost summary failed")
            return jsonify({"ok": False, "error": f"读取花费台账失败：{type(err).__name__}"}), 500
        try:
            budget = tracker.check_budget(prefs)
        except Exception:  # noqa: BLE001
            budget = {}
        return jsonify({
            "ok": True,
            "execution": execution,
            "all": total,
            "budget": budget,
            "currency": "USD",
            "cost_label": "est.",
            "note": ("est. 为按价格表估算，不是账单；累计来自本地台账 "
                     "reports/cost_ledger_r885.jsonl。真实模型评测与在线 analyze 的调度层 "
                     "token usage 都会记入台账；拿不到 usage 的调用（mock / 旧直连）不计费、不编 0。"
                     "「本次」= 最近一次计量（一次分析或一次评测）。"),
        })

    @app.get("/api/accuracy/estimate")
    def api_accuracy_estimate():
        import accuracy_estimator_r890 as ae

        prefs_file = _r892_prefs_path
        try:
            prefs_doc = ae._load_prefs_document(prefs_file)  # noqa: SLF001 - 同仓库内部协作
        except Exception:  # noqa: BLE001
            prefs_doc = {}
        try:
            optin = ae.is_optin(prefs_doc)
        except Exception:  # noqa: BLE001
            optin = False
        if not optin:
            return jsonify({"ok": True, **ae.disabled_status()})
        refresh = str(request.args.get("refresh") or "").strip().lower() in {"1", "true", "yes", "on"}
        out_path = project_root / "reports" / "accuracy_estimates_r890.json"
        try:
            result = None
            if not refresh:
                result = ae.load_estimate(prefs_doc, path=out_path, prefs_path=prefs_file)
            if result is None:
                result = ae.estimate_accuracy(prefs_doc, project_root=project_root,
                                              prefs_path=prefs_file, output_path=out_path, write=True)
        except Exception as err:  # noqa: BLE001
            logger.exception("accuracy estimate failed")
            return jsonify({"ok": False, "error": f"本机准确率估算失败：{type(err).__name__}"}), 500
        if result is None:
            return jsonify({"ok": True, **ae.disabled_status()})
        result["ok"] = True
        try:
            result["card"] = ae.describe_result(result)
        except Exception:  # noqa: BLE001
            result["card"] = ""
        return jsonify(result)

    # ---------------------------------------------------------------- 模型评测（bbox56 / risk71）
    def _r892_mock_bench_call(dataset: str):
        """不联网的评测自检假模型：只用于走通流程，结果不代表任何模型能力。"""
        import time as _time

        def _call(image_path: str, prompt: str) -> Dict[str, Any]:
            started = _time.perf_counter()
            if dataset == "risk71":
                text = '{"risk_types": [], "status": "no", "confidence": 0.0, "evidence": "mock 自检（未调用真实模型）", "review_needed": []}'
            else:
                text = '{"boxes": []}'
            return {"text": text, "usage": {"prompt_tokens": 100, "completion_tokens": 20},
                    "latency_s": round(_time.perf_counter() - started, 3), "model": "mock-selfcheck",
                    "error": None}

        _call.model = "mock-selfcheck"  # type: ignore[attr-defined]
        return _call

    def _r892_benchmark_datasets() -> Dict[str, Any]:
        mb = _import_src_r892("model_benchmark_r878")
        rb = _import_src_r892("risk_benchmark_r887")

        risk_meta = rb.describe_dataset()
        bbox = {
            "id": "bbox56", "name": "容器识别基准 · 56张/439框", "task": "recognition", "n": int(mb.N_TOTAL),
            "n_options": [8, 16, 32, 56], "task_label": "识别（bbox）", "metric": "容器 AP50",
            "metric_label": "容器 AP50（越高越好）",
            "caveat": ("GT 为 AI 预标（旧 439 框），非 gold、非人确认、非验收；"
                       "GT v2 852 框口径见「识别准确率（参考）」表（.3984）。"),
        }
        risk = {
            "id": "risk71", "name": risk_meta.get("name") or "风险判读基准 · 71张", "task": "risk",
            "n": int(risk_meta.get("n") or rb.N_TOTAL), "n_options": [8, 16, 32, 71],
            "task_label": "风险判读", "metric": "漏报率 / 阴性自动 FP",
            "metric_label": "保守漏报率、阴性自动 FP（越低越好）",
            "caveat": risk_meta.get("caveat") or "基准 = AI 共识 + 用户裁决，非独立人工双标、非 gold、非验收；holdout 禁止训练。",
        }
        return {"ok": True, "datasets": [bbox, risk], "by_id": {"bbox56": bbox, "risk71": risk},
                "default_workers": 8, "workers_max": 16}

    @app.get("/api/benchmark/datasets")
    def api_benchmark_datasets():
        try:
            payload = _r892_benchmark_datasets()
        except Exception as err:  # noqa: BLE001
            logger.exception("benchmark datasets failed")
            return jsonify({"ok": False, "error": f"读取评测基准失败：{type(err).__name__}"}), 500
        settings = _r892_current_settings()
        payload["model"] = settings.get("model") or ""
        payload["model_configured"] = bool(settings.get("api_key"))
        payload["model_roles"] = {"bbox56": "recognition", "risk71": "risk"}
        payload["model_options"] = _r893_bench_model_options()
        payload["notes"] = [
            "评测会真实调用模型、消耗 token / 费用（按当前模型的单价估算，实际以账单为准）。",
            "两个基准题集/任务不同：bbox56 看 AP50，risk71 看漏报/FP，不能互相比较或相加。",
            "结果是诊断参考，非 gold、非验收；holdout 基准禁止训练/调参。",
            "「用哪个模型评测」默认当前生效模型；也可选模型档案（只列已启用、已配 Key 且勾了对应"
            "用途的档案：bbox56→识别 recognition，risk71→风险分析 risk）。",
        ]
        return jsonify(payload)

    @app.get("/api/benchmark/plan")
    def api_benchmark_plan():
        mb = _import_src_r892("model_benchmark_r878")

        dataset = str(request.args.get("dataset") or "bbox56").strip()
        if dataset not in ("bbox56", "risk71"):
            return jsonify({"ok": False, "error": "dataset 只能是 bbox56 或 risk71"}), 400
        total_n = int(mb.N_TOTAL) if dataset == "bbox56" else 71
        try:
            n = max(1, min(int(request.args.get("n") or 16), total_n))
            workers = max(1, min(int(request.args.get("workers") or 8), 16))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "n / workers 必须是整数"}), 400
        profile_id = str(request.args.get("profile_id") or "").strip() or None
        profile_view = None
        if profile_id:
            profile_view, _perr = _r893_bench_profile_view(profile_id, dataset)
            if _perr:
                return jsonify({"ok": False, "error": _perr}), 400
            model = str(profile_view.get("model") or "")
            model_configured = True
        else:
            settings = _r892_current_settings()
            model = str(settings.get("model") or "")
            model_configured = bool(settings.get("api_key"))
        estimate = mb.estimate_cost(n_images=n, model=model, workers=workers)
        return jsonify({"ok": True, "dataset": dataset, "n": n, "workers": workers,
                        "model": model, "model_configured": model_configured,
                        "profile_id": profile_id,
                        "profile_name": (profile_view or {}).get("name"),
                        "task": _r893_bench_task(dataset),
                        "source": f"profile:{profile_id}" if profile_id else "current_settings",
                        **estimate})

    @app.post("/api/benchmark/run")
    def api_benchmark_run():
        mb = _import_src_r892("model_benchmark_r878")
        rb = _import_src_r892("risk_benchmark_r887")

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        dataset = str(body.get("dataset") or "").strip()
        if dataset not in ("bbox56", "risk71"):
            return jsonify({"ok": False, "error": "dataset 只能是 bbox56 或 risk71"}), 400
        if body.get("confirm") is not True:
            return jsonify({"ok": False,
                            "error": "请先勾选确认：评测会真实调用模型并消耗 token / 费用"}), 400
        total_n = int(mb.N_TOTAL) if dataset == "bbox56" else int(rb.N_TOTAL)
        try:
            n = int(body.get("n") or 16)
            workers = int(body.get("workers") or 8)
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "n / workers 必须是整数"}), 400
        if n < 1 or n > total_n:
            return jsonify({"ok": False, "error": f"n 必须在 1–{total_n} 之间"}), 400
        workers = max(1, min(workers, 16))
        mock_flag = body.get("mock") is True
        bench_root = Path(app.config.get("BENCHMARK_DATA_ROOT") or project_root)
        profile_id = str(body.get("profile_id") or "").strip() or None
        profile_view = None
        # r893：profile 的用途/可用性校验对 mock 同样生效（mock 只跳过真实调用，不跳过传参校验）。
        if profile_id:
            profile_view, _perr = _r893_bench_profile_view(profile_id, dataset)
            if _perr:
                return jsonify({"ok": False, "error": _perr}), 400

        if mock_flag:
            call, model, source = _r892_mock_bench_call(dataset), "mock-selfcheck", "mock"
        else:
            try:
                call, model, source = make_benchmark_llm_call(
                    settings=_r892_current_settings(),
                    profile_id=profile_id,
                    profiles_path=_r892_profiles_path, config_path=llm_config_path,
                )
            except ValueError as exc:
                return jsonify({"ok": False, "error": str(exc)}), 400

        # r896 CT-01：本次评测独占 per-execution 花费桶；在起线程/调模型前先做预算门。
        tracker = _r892_new_tracker()
        _ct01_budget_state: Dict[str, Any] = {"recorded": 0, "blocked": None, "records": []}
        _ct01_bench_guard = None
        if not mock_flag:
            try:
                tracker.start_execution()
                _r892_mark_latest_tracker(tracker)
            except Exception as err:  # noqa: BLE001 - 预算初始化失败按保守策略停
                logger.exception("ct01 benchmark budget tracker init failed")
                return jsonify(error_payload(
                    "budget_exhausted",
                    f"预算检查初始化失败（{type(err).__name__}），已按保守策略停止，未调用模型。",
                    detail="budget_check_error",
                )), 402
            _ct01_pre = _ct01_gate(tracker)
            if not _ct01_pre["allowed"]:
                return jsonify(error_payload(
                    "budget_exhausted", _ct01_pre["message"],
                    detail=str(_ct01_pre.get("reason") or ""),
                )), 402
            # plan 阶段：明显超过单次上限的评测在起线程前就拒掉（不花一分钱）。
            try:
                _pre_est = mb.estimate_cost(n_images=n, model=model, workers=workers)
                _pre_budget = (_ct01_pre.get("budget") or {}).get("budget_usd")
                _pre_mid = ((_pre_est or {}).get("cost") or {}).get("usd_mid")
                if (_pre_mid is not None and _pre_budget is not None
                        and float(_pre_mid) > float(_pre_budget)):
                    return jsonify(error_payload(
                        "budget_exhausted",
                        f"预估本轮约 ${float(_pre_mid):.6f}，超过单次花费上限 ${float(_pre_budget):.6f}；"
                        "未调用模型。请调小 n / 换更便宜的模型，或提高单次花费上限。",
                        detail="budget_plan_precheck",
                    )), 402
            except Exception:  # noqa: BLE001 - 估算失败不阻挡（请求前每步 gate 仍会拦）
                logger.debug("ct01 benchmark plan precheck estimate failed", exc_info=True)
            _ct01_bench_guard = _ct01_make_benchmark_guard(tracker, _ct01_budget_state)
            call = _ct01_wrap_benchmark_call(call, tracker, model, _ct01_budget_state)

        job_id = uuid.uuid4().hex[:12]
        job: Dict[str, Any] = {
            "job_id": job_id, "dataset": dataset, "status": "running", "done": 0, "total": n,
            "n": n, "workers": workers, "model": model, "source": source, "mock": mock_flag,
            "profile_id": profile_id, "profile_name": (profile_view or {}).get("name"),
            "task": _r893_bench_task(dataset),
            "created_ts": time.time(), "started_at": _r892_now(), "error": "",
        }
        with _R892_LOCK:
            _R892_BENCH_JOBS[job_id] = job
        _r892_prune(_R892_BENCH_JOBS)

        def _progress(done: int, total: int, _item: Any = None) -> None:
            with _R892_LOCK:
                cur = _R892_BENCH_JOBS.get(job_id)
                if cur is not None:
                    cur["done"] = int(done)
                    cur["total"] = int(total)
                    cur["updated_at"] = _r892_now()

        def _runner() -> None:
            started = time.perf_counter()
            try:
                if dataset == "bbox56":
                    result = mb.run_model_benchmark(
                        call, n_images=n, workers=workers, on_progress=_progress,
                        model_name=model, keep_items=False, root=bench_root,
                        budget_guard=_ct01_bench_guard,
                    )
                else:
                    doc = rb.load_benchmark(root=bench_root)
                    items = list(doc.get("items") or [])[:n]
                    result = rb.run_risk_benchmark(
                        call, items=items, workers=workers, model_name=model,
                        on_progress=_progress, keep_items=True, root=bench_root,
                        budget_guard=_ct01_bench_guard,
                    )
                    lats = [float(it["latency_s"]) for it in (result.get("items") or [])
                            if isinstance(it, dict) and it.get("latency_s") is not None]
                    conc = mb.recommend_concurrency(lats, target_fps=1.0, safety=1.5,
                                                    max_workers=mb.MAX_WORKERS_UI)
                    lag = mb.alert_lag(lats, workers=workers, target_fps=1.0)
                    result["concurrency"] = conc
                    result["recommended_workers"] = conc.get("recommended_workers")
                    result["min_workers_for_1fps"] = conc.get("min_workers_for_1fps")
                    result["alert_lag_seconds"] = lag
                    result["cost_estimate"] = mb.estimate_cost(
                        n_images=int(result.get("n") or n), model=model, workers=workers,
                        avg_latency_s=(result.get("latency") or {}).get("mean_s"),
                    )
                    result.pop("items", None)
                result["dataset_id"] = dataset
                result["mock_selfcheck"] = bool(mock_flag)
                result["profile_id"] = profile_id
                result["profile_name"] = (profile_view or {}).get("name")
                result["source"] = source
                result["task"] = _r893_bench_task(dataset)
                result["finished_at"] = _r892_now()
                result["saved_at"] = _r892_now()
                result["wall_s_total"] = round(time.perf_counter() - started, 2)
                if _ct01_budget_state.get("blocked") or result.get("budget_exhausted"):
                    result["budget_exhausted"] = True
                    _ct01_msg = str((_ct01_budget_state.get("blocked") or {}).get("message")
                                    or result.get("budget_exhausted_message") or "")
                    if _ct01_msg:
                        result["budget_exhausted_message"] = _ct01_msg
                out_dir = project_root / "reports" / "benchmark_r892"
                out_dir.mkdir(parents=True, exist_ok=True)
                result_path = out_dir / f"{job_id}_{dataset}.json"
                result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
                cost_recorded = False
                if not mock_flag:
                    try:
                        if int(_ct01_budget_state.get("recorded") or 0) > 0:
                            # r896 CT-01：每张成功请求的 usage 已在 wrapper 里立刻入 tracker；
                            # 再按总量 record 一次会双倍计费，这里只确认“已记过”。
                            cost_recorded = True
                        else:
                            tokens = result.get("tokens") or {}
                            tk_in = int(tokens.get("prompt_tokens") or 0)
                            tk_out = int(tokens.get("completion_tokens") or 0)
                            if tk_in + tk_out <= 0:
                                est_tokens = (result.get("cost_estimate") or {}).get("tokens") or {}
                                rng = est_tokens.get("out_total_range") or [0, 0]
                                tk_in = int(est_tokens.get("in_total") or 0)
                                tk_out = int((int(rng[0]) + int(rng[1])) / 2) if len(rng) == 2 else 0
                            if tk_in + tk_out > 0:
                                tracker.record({"prompt_tokens": tk_in, "completion_tokens": tk_out}, model)
                                cost_recorded = True
                    except Exception:  # noqa: BLE001 - 记账失败不影响评测结果
                        logger.exception("benchmark cost record failed")
                # 本地评测历史索引（只追加一行摘要；完整结果在上面 result_path 的 JSON 里）
                try:
                    acc = result.get("accuracy") or {}
                    row: Dict[str, Any] = {
                        "schema": "benchmark-history-r893-v1", "job_id": job_id,
                        "dataset": dataset, "n": n, "workers": workers, "model": model,
                        "source": source, "profile_id": profile_id,
                        "profile_name": (profile_view or {}).get("name"),
                        "mock": bool(mock_flag), "finished_at": result.get("finished_at"),
                        "result_path": f"reports/benchmark_r892/{job_id}_{dataset}.json",
                        "cost_recorded": cost_recorded,
                        "accuracy": {k: acc.get(k) for k in (
                            "ap50", "tp", "gt", "preds", "miss_rate_conservative", "fp_rate")
                            if k in acc},
                    }
                    with _R892_BENCH_HISTORY_LOCK:  # R11-SRV-02：Windows 并发 append 会丢行
                        with (out_dir / "history_r893.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
                            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                except Exception:  # noqa: BLE001 - 历史索引失败不影响评测结果
                    logger.exception("benchmark history append failed")
                with _R892_LOCK:
                    cur = _R892_BENCH_JOBS.get(job_id)
                    if cur is not None:
                        cur.update({"status": "done", "done": n, "total": n, "result": result,
                                    # r896 S4-04：与 history 行一致用仓库相对路径，不回传本机绝对路径。
                                    "result_path": f"reports/benchmark_r892/{job_id}_{dataset}.json",
                                    "finished_at": _r892_now(),
                                    "cost_recorded": cost_recorded,
                                    "budget_exhausted": bool(result.get("budget_exhausted")),
                                    "budget_exhausted_message": result.get("budget_exhausted_message", "")})
            except Exception as err:  # noqa: BLE001
                logger.exception("benchmark run failed")
                with _R892_LOCK:
                    cur = _R892_BENCH_JOBS.get(job_id)
                    if cur is not None:
                        cur.update({"status": "error",
                                    "error": f"评测失败：{type(err).__name__}: {str(err)[:200]}"})

        threading.Thread(target=_runner, daemon=True, name=f"r892-bench-{job_id}").start()
        return jsonify({"ok": True, "job_id": job_id, "job_url": f"/api/benchmark/jobs/{job_id}",
                        "dataset": dataset, "n": n, "workers": workers, "model": model,
                        "source": source, "profile_id": profile_id,
                        "profile_name": (profile_view or {}).get("name"),
                        "mock": mock_flag, "status": "running"}), 202

    @app.get("/api/benchmark/history")
    def api_benchmark_history():
        """r896 S4-09：history_r893.jsonl 之前只写不读；提供只读历史（新→旧），失效行跳过。"""
        try:
            limit = max(1, min(int(request.args.get("limit", "50")), 500))
        except ValueError:
            return jsonify({"ok": False, "error": "limit 必须是整数"}), 400
        hist_path = project_root / "reports" / "benchmark_r892" / "history_r893.jsonl"
        records: List[Dict[str, Any]] = []
        skipped = 0
        if hist_path.is_file():
            try:
                for line in hist_path.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        skipped += 1
                        continue
                    if isinstance(row, dict):
                        records.append(row)
                    else:
                        skipped += 1
            except OSError:
                return jsonify({"ok": False, "error": "评测历史读取失败"}), 500
        total = len(records)
        page = list(reversed(records[-limit:]))
        return jsonify({"ok": True, "records": page, "count": len(page), "total": total,
                        "skipped": skipped, "read_only": True,
                        "source": "reports/benchmark_r892/history_r893.jsonl"})

    @app.get("/api/benchmark/jobs/<job_id>")
    def api_benchmark_job(job_id: str):
        with _R892_LOCK:
            job = _R892_BENCH_JOBS.get(job_id)
            if job is None:
                return jsonify({"ok": False, "error": "找不到这次评测任务"}), 404
            payload = {k: v for k, v in job.items() if k != "created_ts"}
        return jsonify({"ok": True, "job": payload})

    # ---------------------------------------------------------------- 视频上传：1FPS 真分析
    @app.post("/api/video/analyze")
    def api_video_analyze():
        upload = request.files.get("file")
        if not upload or not upload.filename:
            return jsonify({"ok": False, "error": "请先选择一段视频"}), 400
        suffix = Path(upload.filename).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            return jsonify({"ok": False, "error": f"不支持的文件类型 {suffix}，请上传视频"}), 400
        try:
            fps = float(request.form.get("fps") or 1.0)
            workers = int(request.form.get("workers") or 8)
            max_frames = int(request.form.get("max_frames") or 120)
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "fps / workers / max_frames 必须是数字"}), 400
        fps = max(1.0, min(fps, 5.0))
        workers = max(1, min(workers, 16))
        max_frames = max(1, min(max_frames, 600))
        force_mock = str(request.form.get("mock") or "").strip().lower() in ("1", "true", "yes", "on")
        job_id = uuid.uuid4().hex[:12]
        cancel_event = threading.Event()
        job_dir = project_root / "runs" / "video_r892" / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        saved = job_dir / f"input{suffix}"
        upload.save(saved)
        try:
            import video_analyzer_r876 as va

            info = va.probe_video(saved)
        except Exception as err:  # noqa: BLE001 - 坏文件/缺 opencv 立即 400
            # r896 S4-08：probe 失败的上传/自建 job 目录立刻清掉，不留下一个永远 404 的目录。
            shutil.rmtree(job_dir, ignore_errors=True)
            return jsonify({"ok": False, "error": f"无法读取视频：{type(err).__name__}: {str(err)[:160]}"}), 400
        job: Dict[str, Any] = {
            "job_id": job_id, "status": "running", "created_ts": time.time(), "started_at": _r892_now(),
            "file_name": Path(upload.filename).name, "fps": fps, "workers": workers,
            "max_frames": max_frames, "force_mock": force_mock, "error": "",
            "progress": {"processed": 0, "total": 0, "fps": 0.0, "lag_s": 0.0, "elapsed_s": 0.0},
            "video": {"duration_s": info.get("duration_s"), "width": info.get("width"),
                      "height": info.get("height"), "native_fps": info.get("native_fps")},
        }
        with _R892_LOCK:
            _R892_VIDEO_JOBS[job_id] = job
            _R892_VIDEO_CANCELS[job_id] = cancel_event
        _r892_prune(_R892_VIDEO_JOBS)

        def _runner() -> None:
            started = time.perf_counter()
            try:
                from llm import MockLLM, build_vision_llm
                import video_analyzer_r876 as va

                settings = _r892_current_settings()
                simulated = bool(force_mock or not settings.get("api_key"))
                if simulated:
                    llm = MockLLM()
                else:
                    llm = build_vision_llm(
                        settings=settings, api_key=settings.get("api_key"),
                        base_url=settings.get("base_url"), model=settings.get("model"),
                        provider=settings.get("provider"),
                    )

                def _progress(done: int, total: int) -> None:
                    elapsed = max(0.001, time.perf_counter() - started)
                    lag = max(0.0, elapsed - float(done) / max(fps, 0.01))
                    with _R892_LOCK:
                        cur = _R892_VIDEO_JOBS.get(job_id)
                        if cur is not None:
                            cur["progress"] = {
                                "processed": int(done), "total": int(total),
                                "fps": round(float(done) / elapsed, 3),
                                "lag_s": round(lag, 2), "elapsed_s": round(elapsed, 2),
                            }

                try:
                    prompt_text = va.load_prompt()
                except Exception:  # noqa: BLE001 - clean 部署缺 reports/ 里的 prompt 文件时用内置兜底
                    prompt_text = _R892_FALLBACK_VIDEO_PROMPT
                result = va.analyze_video(
                    saved, fps=fps, workers=workers, max_frames=max_frames, llm=llm,
                    prompt=prompt_text, out_dir=job_dir / "frames", progress=_progress,
                    cancel_event=cancel_event, total_timeout_s=900.0,
                )
                result["job_id"] = job_id
                result["file_name"] = Path(upload.filename).name
                result["mock_selfcheck"] = simulated
                (job_dir / "result.json").write_text(
                    json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                elapsed = max(0.001, time.perf_counter() - started)
                total = int((result.get("meta") or {}).get("frames_analyzed") or 0)
                with _R892_LOCK:
                    cur = _R892_VIDEO_JOBS.get(job_id)
                    if cur is not None:
                        cur.update({
                            "status": "done", "result": result, "finished_at": _r892_now(),
                            "progress": {
                                "processed": total, "total": total,
                                "fps": round(total / elapsed, 3),
                                "lag_s": round(max(0.0, elapsed - total / max(fps, 0.01)), 2),
                                "elapsed_s": round(elapsed, 2),
                            },
                        })
            except Exception as err:  # noqa: BLE001
                try:
                    from video_analyzer_r876 import VideoAnalysisCancelled
                    _is_cancelled = isinstance(err, VideoAnalysisCancelled)
                except Exception:  # noqa: BLE001
                    _is_cancelled = False
                if _is_cancelled:
                    _reason = str(getattr(err, "reason", "cancel_event"))
                    with _R892_LOCK:
                        cur = _R892_VIDEO_JOBS.get(job_id)
                        if cur is not None:
                            cur.update({
                                "status": "stopped" if _reason == "cancel_event" else "error",
                                "error": ("离线视频分析已取消" if _reason == "cancel_event"
                                          else "离线视频分析总超时"),
                                "finished_at": _r892_now(),
                            })
                    return
                logger.exception("video analyze failed")
                with _R892_LOCK:
                    cur = _R892_VIDEO_JOBS.get(job_id)
                    if cur is not None:
                        cur.update({"status": "error",
                                    "error": f"视频分析失败：{type(err).__name__}: {str(err)[:200]}"})

        threading.Thread(target=_runner, daemon=True, name=f"r892-video-{job_id}").start()
        return jsonify({"ok": True, "job_id": job_id, "job_url": f"/api/video/jobs/{job_id}",
                        "video": job["video"], "fps": fps, "workers": workers,
                        "max_frames": max_frames}), 202

    def _r892_video_public(job_id: str, job: Dict[str, Any]) -> Dict[str, Any]:
        payload = {k: v for k, v in job.items() if k != "created_ts"}
        if isinstance(job.get("result"), dict):
            res = copy.deepcopy(job["result"])
            # r896 S4-04：只剥 frame_path 不够；va.analyze_video 还带 video/meta.frames_dir/
            # prompt.path 等本机绝对路径。这些字段 UI 不用，直接删。
            res.pop("video", None)
            _meta = res.get("meta")
            if isinstance(_meta, dict):
                for _key in ("video", "frames_dir", "input_path", "out_dir", "prompt_path"):
                    _meta.pop(_key, None)
            _prompt = res.get("prompt")
            if isinstance(_prompt, dict):
                _prompt.pop("path", None)
            for fr in res.get("frames") or []:
                if isinstance(fr, dict):
                    fr.pop("frame_path", None)
                    fr["frame_url"] = f"/api/video/jobs/{job_id}/frame/{fr.get('index')}"
            payload["result"] = res
        return payload

    @app.post("/api/video/jobs/<job_id>/stop")
    def api_video_job_stop(job_id: str):
        """r896 VID-07 server handoff：置 cancel_event，analyzer 在下个检查点抛
        VideoAnalysisCancelled；不等待在途模型调用。幂等。"""
        with _R892_LOCK:
            job = _R892_VIDEO_JOBS.get(job_id)
            if job is None:
                return jsonify({"ok": False, "error": "找不到这次视频分析任务"}), 404
            _status = str(job.get("status") or "")
            event = _R892_VIDEO_CANCELS.get(job_id)
            if _status in {"done", "error", "stopped"}:
                return jsonify({"ok": True, "stopping": False, "status": _status,
                                "note": "任务已结束，无需停止"})
            if event is None:
                return jsonify({"ok": False, "error": "该任务不支持停止"}), 409
            event.set()
            job["stop_requested"] = True
        return jsonify({"ok": True, "stopping": True, "status": _status})

    @app.get("/api/video/jobs/<job_id>")
    def api_video_job(job_id: str):
        with _R892_LOCK:
            job = _R892_VIDEO_JOBS.get(job_id)
            if job is None:
                return jsonify({"ok": False, "error": "找不到这次视频分析任务"}), 404
            payload = _r892_video_public(job_id, job)
        return jsonify({"ok": True, "job": payload})

    @app.get("/api/video/jobs/<job_id>/frame/<int:index>")
    def api_video_job_frame(job_id: str, index: int):
        with _R892_LOCK:
            job = _R892_VIDEO_JOBS.get(job_id)
            frames = list((job or {}).get("result", {}).get("frames") or []) if job else []
        target = None
        for fr in frames:
            if isinstance(fr, dict) and int(fr.get("index", -1)) == index:
                target = fr.get("frame_path")
                break
        base = (project_root / "runs" / "video_r892").resolve()
        if not target:
            return jsonify({"ok": False, "error": "找不到这一帧"}), 404
        try:
            resolved = Path(target).resolve()
            resolved.relative_to(base)
        except (OSError, ValueError):
            return jsonify({"ok": False, "error": "帧路径不合法"}), 404
        if not resolved.is_file():
            return jsonify({"ok": False, "error": "帧文件不存在"}), 404
        return send_file(resolved, mimetype="image/jpeg")

    # ---------------------------------------------------------------- 监控流（stream_ingest_r876）
    def _r892_stream_url(body: Dict[str, Any]) -> str:
        import stream_ingest_r876 as si

        url = str(body.get("url") or "").strip()
        if url:
            return url
        vendor = str(body.get("vendor") or "").strip()
        host = str(body.get("host") or "").strip()
        if not vendor or not host:
            raise ValueError("请粘贴监控流 URL，或选择品牌模板并填写主机地址")
        port = body.get("port")
        try:
            port_val = int(port) if str(port or "").strip() else None
            channel = int(body.get("channel") or 1)
        except (TypeError, ValueError):
            raise ValueError("端口 / 通道号必须是正整数")
        try:
            return si.build_url(
                vendor, host, str(body.get("user") or ""), str(body.get("password") or ""),
                channel=channel, stream=str(body.get("stream") or "main"), port=port_val,
                path=(str(body.get("path")) if str(body.get("path") or "").strip() else None),
            )
        except (ValueError, si.UnsupportedTemplateError) as exc:
            raise ValueError(str(exc))

    @app.get("/api/stream/templates")
    def api_stream_templates():
        import stream_ingest_r876 as si

        try:
            vendors = si.supported_vendors()
            protocols = si.supported_protocols()
        except Exception as err:  # noqa: BLE001
            logger.exception("stream templates failed")
            return jsonify({"ok": False, "error": f"读取监控流模板失败：{type(err).__name__}"}), 500
        return jsonify({"ok": True, "vendors": vendors, "protocols": protocols})

    @app.post("/api/stream/probe")
    def api_stream_probe():
        import stream_ingest_r876 as si

        body = request.get_json(silent=True)
        if body is None:
            body = {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        try:
            url = _r892_stream_url(body)
        except ValueError as exc:
            return jsonify({"ok": False, "reachable": False, "frame_read": False,
                            "error": str(exc)}), 400
        try:
            timeout = max(2.0, min(float(body.get("timeout") or 5.0), 20.0))
        except (TypeError, ValueError):
            timeout = 5.0
        try:
            result = si.probe(url, timeout=timeout)
        except Exception as err:  # noqa: BLE001 - 探测失败也走 200 + 中文原因
            result = {"reachable": False, "frame_read": False, "opened": False,
                      "error": f"探测失败：{type(err).__name__}", "url": si.mask_url(url)}
        result["ok"] = bool(result.get("frame_read"))
        return jsonify(result)

    @app.post("/api/stream/snapshot")
    def api_stream_snapshot():
        import stream_ingest_r876 as si

        body = request.get_json(silent=True)
        if body is None:
            body = {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        try:
            url = _r892_stream_url(body)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        snap_dir = project_root / "tmp" / "stream_r892" / "snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        try:
            timeout = max(2.0, min(float(body.get("timeout") or 8.0), 25.0))
        except (TypeError, ValueError):
            timeout = 8.0
        # R2-S4-01：pull_once 的 prefix="pull"+POS_MSEC=0 每次都会写同一个
        # snapshots/pull_001_000000.00s.jpg；并发请求共用它会互相覆盖/rename 踩空。
        # 每次用独立临时子目录，pull 完再原子 rename 到 snap_dir 下的唯一名，最后清理子目录。
        snap_tmp_dir = snap_dir / f".pull_{uuid.uuid4().hex}"
        try:
            result = si.pull_once(url, timeout=timeout, out_dir=snap_tmp_dir, save=True)
        except Exception as err:  # noqa: BLE001 - 非法 URL 的 ValueError 等给结构化 400，不再 500
            # r896 S4-06：pull_once 只 catch StreamIngestError；describe_stream 的 ValueError
            # （如端口非数字）会穿透。与 probe 一样返回可读错误，不回 traceback。
            shutil.rmtree(snap_tmp_dir, ignore_errors=True)
            msg = str(err)[:160]
            try:
                msg = msg.replace(url, si.mask_url(url))
            except Exception:  # noqa: BLE001
                pass
            # OSError 的消息可能带本机绝对路径；统一打码，不把路径回吐给浏览器。
            msg = _sanitize_note(msg)
            return jsonify({"ok": False, "error": f"抓帧失败：{type(err).__name__}: {msg}"}), 400
        path = result.pop("path", None)
        try:
            if result.get("ok") and path:
                try:
                    resolved = Path(path).resolve()
                    resolved.relative_to(snap_tmp_dir.resolve())
                except (OSError, ValueError):
                    return jsonify({"ok": False, "error": "抓帧路径不合法"}), 500
                # r896 S4-05 + R2-S4-01：每次落盘后改成唯一名（旧文件保留不删）。
                name = f"snap_{uuid.uuid4().hex[:16]}{Path(path).suffix.lower() or '.jpg'}"
                try:
                    os.replace(resolved, snap_dir / name)
                except OSError:
                    return jsonify({"ok": False, "error": "快照保存失败"}), 500
                result["frame_url"] = f"/api/stream/snapshots/{name}"
                result["saved"] = True
            return jsonify(result)
        finally:
            shutil.rmtree(snap_tmp_dir, ignore_errors=True)

    @app.get("/api/stream/snapshots/<path:name>")
    def api_stream_snapshot_file(name: str):
        snap_dir = project_root / "tmp" / "stream_r892" / "snapshots"
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name or "") or ".." in name:
            return jsonify({"ok": False, "error": "文件名不合法"}), 404
        if not (snap_dir / name).is_file():
            return jsonify({"ok": False, "error": "快照不存在"}), 404
        return send_from_directory(snap_dir, name, mimetype="image/jpeg")

    @app.post("/api/stream/start")
    def api_stream_start():
        import stream_ingest_r876 as si

        body = request.get_json(silent=True)
        if body is None:
            body = {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "请求体必须是 JSON 对象"}), 400
        try:
            url = _r892_stream_url(body)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        try:
            max_frames = max(1, min(int(body.get("max_frames") or 12), 60))
            workers = 1  # 逐帧顺序分析（时间线按序）；采样自带 1 FPS
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "max_frames 必须是整数"}), 400
        force_mock = body.get("mock") is True or str(body.get("mock") or "").strip().lower() in ("1", "true", "yes", "on")
        job_id = uuid.uuid4().hex[:12]
        stream_cancel_event = threading.Event()
        masked = si.mask_url(url)
        job: Dict[str, Any] = {
            "job_id": job_id, "status": "running", "phase": "capturing", "created_ts": time.time(),
            "started_at": _r892_now(), "masked_url": masked, "max_frames": max_frames,
            "force_mock": force_mock, "error": "", "frames": [], "timeline": [], "summary": {},
            "progress": {"processed": 0, "total": max_frames, "fps": 0.0, "lag_s": 0.0, "elapsed_s": 0.0},
            "stop_requested": False,
        }
        with _R892_LOCK:
            _R892_STREAM_JOBS[job_id] = job
            _R892_STREAM_CANCELS[job_id] = stream_cancel_event
        _r892_prune(_R892_STREAM_JOBS)
        job_dir = project_root / "runs" / "stream_r892" / job_id

        def _runner() -> None:
            started = time.perf_counter()
            try:
                from llm import MockLLM, build_vision_llm
                import video_analyzer_r876 as va

                settings = _r892_current_settings()
                simulated = bool(force_mock or not settings.get("api_key"))
                if simulated:
                    llm = MockLLM()
                else:
                    llm = build_vision_llm(
                        settings=settings, api_key=settings.get("api_key"),
                        base_url=settings.get("base_url"), model=settings.get("model"),
                        provider=settings.get("provider"),
                    )
                # 1) 采集：按 1 FPS 抓取帧（一条连接内连续采样；失败不抛给界面）
                grabbed = si.grab_frames(url, n=max_frames, fps=1.0, out_dir=job_dir,
                                         prefix="s", timeout=10.0,
                                         cancel_event=stream_cancel_event)
                try:
                    prompt_text = va.load_prompt()
                except Exception:  # noqa: BLE001
                    prompt_text = _R892_FALLBACK_VIDEO_PROMPT
                frames: list = []
                total = len(grabbed)
                with _R892_LOCK:
                    cur = _R892_STREAM_JOBS.get(job_id)
                    if cur is not None:
                        cur["phase"] = "analyzing"
                        cur["progress"].update({"processed": 0, "total": total})
                for i, g in enumerate(grabbed):
                    with _R892_LOCK:
                        cur = _R892_STREAM_JOBS.get(job_id)
                        if cur is None:
                            break
                        if cur.get("stop_requested"):
                            cur["status"] = "stopped"
                            break
                    t = float(g.get("timestamp") or i)
                    frame = {"index": i, "t": t, "frame_path": g.get("path")}
                    fprompt = va.build_frame_prompt(prompt_text, video_name="stream",
                                                    index=i, total=total, t=t)
                    rec = va._analyze_one_frame(llm, frame, fprompt, simulated)  # noqa: SLF001
                    rec["t"] = t
                    frames.append(rec)
                    timeline = va.build_timeline(frames, step=1.0)
                    elapsed = max(0.001, time.perf_counter() - started)
                    prog_elapsed = max(0.001, elapsed - float((grabbed[0].get("_grab_wall") or 0)))
                    lag = max(0.0, elapsed - float(len(frames)) / 1.0)
                    with _R892_LOCK:
                        cur = _R892_STREAM_JOBS.get(job_id)
                        if cur is not None:
                            cur["frames"] = frames
                            cur["timeline"] = timeline
                            cur["progress"] = {
                                "processed": len(frames), "total": total,
                                "fps": round(len(frames) / elapsed, 3),
                                "lag_s": round(lag, 2), "elapsed_s": round(elapsed, 2),
                            }
                elapsed = max(0.001, time.perf_counter() - started)
                meta = {"simulated": simulated,
                        "meets_1fps": bool(elapsed > 0 and len(frames) / elapsed >= 1.0),
                        "frames_analyzed": len(frames), "wall_s": round(elapsed, 3)}
                summary = va._summarize(frames, timeline, meta)  # noqa: SLF001
                summary["simulated"] = simulated
                with _R892_LOCK:
                    cur = _R892_STREAM_JOBS.get(job_id)
                    if cur is not None:
                        if cur.get("status") != "stopped":
                            cur["status"] = "done"
                        cur["phase"] = "done"
                        cur["frames"] = frames
                        cur["timeline"] = timeline
                        cur["summary"] = summary
                        cur["meta"] = {"simulated": simulated, "frames_analyzed": len(frames),
                                       "fps": round(len(frames) / elapsed, 3),
                                       "wall_s": round(elapsed, 3),
                                       "meets_1fps": bool(len(frames) / elapsed >= 1.0)}
                        cur["finished_at"] = _r892_now()
            except Exception as err:  # noqa: BLE001
                try:
                    from stream_ingest_r876 import StreamCancelledError
                    _is_stream_cancelled = isinstance(err, StreamCancelledError)
                except Exception:  # noqa: BLE001
                    _is_stream_cancelled = False
                if _is_stream_cancelled:
                    # r896 S4-11：采集阻塞（open/read）被 cancel_event 唤醒，不返回部分帧，
                    # 明确置 stopped（不是 error，也不伪装 done）。
                    with _R892_LOCK:
                        cur = _R892_STREAM_JOBS.get(job_id)
                        if cur is not None:
                            cur.update({"status": "stopped", "phase": "done",
                                        "error": "已取消采集", "finished_at": _r892_now()})
                    return
                logger.exception("stream job failed")
                with _R892_LOCK:
                    cur = _R892_STREAM_JOBS.get(job_id)
                    if cur is not None:
                        cur.update({"status": "error", "phase": "done",
                                    "error": f"监控流采集/分析失败：{type(err).__name__}: {str(err)[:200]}"})

        threading.Thread(target=_runner, daemon=True, name=f"r892-stream-{job_id}").start()
        return jsonify({"ok": True, "job_id": job_id, "job_url": f"/api/stream/jobs/{job_id}",
                        "masked_url": masked, "max_frames": max_frames}), 202

    def _r892_stream_public(job_id: str, job: Dict[str, Any]) -> Dict[str, Any]:
        payload = {k: v for k, v in job.items() if k != "created_ts"}
        frames = []
        for fr in job.get("frames") or []:
            if isinstance(fr, dict):
                item = dict(fr)
                item.pop("frame_path", None)
                item["frame_url"] = f"/api/stream/jobs/{job_id}/frame/{item.get('index')}"
                frames.append(item)
        payload["frames"] = frames
        payload["timeline"] = list(job.get("timeline") or [])
        return payload

    @app.get("/api/stream/jobs/<job_id>")
    def api_stream_job(job_id: str):
        with _R892_LOCK:
            job = _R892_STREAM_JOBS.get(job_id)
            if job is None:
                return jsonify({"ok": False, "error": "找不到这次监控流任务"}), 404
            payload = _r892_stream_public(job_id, job)
        return jsonify({"ok": True, "job": payload})

    @app.post("/api/stream/jobs/<job_id>/stop")
    def api_stream_job_stop(job_id: str):
        with _R892_LOCK:
            job = _R892_STREAM_JOBS.get(job_id)
            if job is None:
                return jsonify({"ok": False, "error": "找不到这次监控流任务"}), 404
            job["stop_requested"] = True
            _stream_cancel = _R892_STREAM_CANCELS.get(job_id)
            if _stream_cancel is not None:
                # r896 S4-11：采集阶段也立即取消（stream_ingest.grab_frames 0.1s 轮询）
                _stream_cancel.set()
            if job.get("status") == "running":
                job["status"] = "stopping"
        return jsonify({"ok": True, "job_id": job_id, "stopping": True,
                        "note": "已请求停止：当前帧分析完后停止；采集阶段约 0.1s 内退出"})

    @app.get("/api/stream/jobs/<job_id>/frame/<int:index>")
    def api_stream_job_frame(job_id: str, index: int):
        with _R892_LOCK:
            job = _R892_STREAM_JOBS.get(job_id)
            frames = list((job or {}).get("frames") or []) if job else []
        target = None
        for fr in frames:
            if isinstance(fr, dict) and int(fr.get("index", -1)) == index:
                target = fr.get("frame_path")
                break
        base = (project_root / "runs" / "stream_r892").resolve()
        if not target:
            return jsonify({"ok": False, "error": "找不到这一帧"}), 404
        try:
            resolved = Path(target).resolve()
            resolved.relative_to(base)
        except (OSError, ValueError):
            return jsonify({"ok": False, "error": "帧路径不合法"}), 404
        if not resolved.is_file():
            return jsonify({"ok": False, "error": "帧文件不存在"}), 404
        return send_file(resolved, mimetype="image/jpeg")

    # ---------------------------------------------------------------- 我的分析记录 + PDF
    def _analysis_record_key(value):
        """只允许索引里出现的纯 ID/title；路径、盘符、.. 与 .json 文件名一律拒绝。"""
        key = str(value or "").strip()
        if not key or len(key) > 240:
            return ""
        if any(ch in key for ch in ("/", "\\", ":", "\x00")) or ".." in key:
            return ""
        if any(ord(ch) < 32 for ch in key):
            return ""
        if ".json" in key.lower():
            return ""
        return key

    @app.get("/api/analysis_records")
    def api_analysis_records():
        import report_pdf_r875 as rp

        try:
            # r896 UI4-07：默认 50 保持不变；非法/负数 400；total 是截断前的全部记录数。
            limit, offset = _pagination_args(default_limit=50, max_limit=200)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400
        try:
            records = rp.list_analysis_records(root=project_root, limit=None)
        except Exception as err:  # noqa: BLE001
            logger.exception("analysis records failed")
            return jsonify({"ok": False, "error": f"读取分析记录失败：{type(err).__name__}"}), 500
        total = len(records)
        records = records[offset:offset + limit]
        safe = []
        for rec in records:
            item = dict(rec)
            item.pop("report_path", None)
            safe.append(item)
        _has_more = offset + len(safe) < total
        _next = offset + len(safe) if _has_more else None
        return jsonify({"ok": True, "records": safe, "count": len(safe), "total": total,
                        "offset": offset, "limit": limit, "has_more": _has_more,
                        "next_offset": _next, "cursor": str(offset),
                        "next_cursor": str(_next) if _next is not None else None})

    @app.get("/api/analysis_records/<path:record_id>")
    def api_analysis_record_detail(record_id: str):
        import report_pdf_r875 as rp

        rid = _analysis_record_key(record_id)
        if not rid:
            return jsonify({"ok": False, "error": "记录 ID 不合法"}), 400
        try:
            loaded = rp.load_analysis_record(rid, root=project_root)
        except KeyError:
            return jsonify({"ok": False, "error": "找不到这条分析记录"}), 404
        except Exception as err:  # noqa: BLE001
            logger.exception("analysis record detail failed")
            return jsonify({"ok": False, "error": f"读取分析记录失败：{type(err).__name__}"}), 500
        rec = dict(loaded.get("record") or {})
        report_path = rec.pop("report_path", None)
        report = loaded.get("report") or {}
        if isinstance(report, dict) and not report.get("report_id") and report_path:
            # R8-B-02：旧报告 JSON 没有 report_id → 与 /api/report 一样按路径兜底
            try:
                report = dict(report)
                report["report_id"] = report_id_for_path(Path(report_path), sessions_dir, report)
            except ValueError:
                report = dict(report)
                report["report_id"] = str(rec.get("id") or Path(report_path).parent.name or Path(report_path).stem)
            except Exception:  # noqa: BLE001
                pass
        return jsonify({"ok": True, "record": rec, "report": report})

    @app.get("/api/report/<path:record_key>/pdf")
    def api_report_pdf(record_key: str):
        """生成并下载「我的分析记录」一页纸 PDF（report_pdf_r875；Edge headless，本机生成）。"""
        import hashlib
        import report_pdf_r875 as rp

        path_key = _analysis_record_key(record_key)
        query_key_raw = request.args.get("record_id")
        query_key = _analysis_record_key(query_key_raw) if query_key_raw else ""
        if not path_key or (query_key_raw and not query_key):
            return jsonify({"ok": False, "error": "记录 ID 不合法"}), 400
        rid = query_key or path_key
        try:
            loaded = rp.load_analysis_record(rid, root=project_root)
        except KeyError:
            return jsonify({"ok": False, "error": "找不到这条分析记录"}), 404
        out_dir = project_root / "reports" / "pdf_r892"
        out_dir.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", rid)[:80] or "report"
        digest = hashlib.sha1(rid.encode("utf-8")).hexdigest()[:8]
        out_pdf = out_dir / f"{safe}_{digest}.pdf"
        meta_path = out_pdf.with_suffix(".meta.json")

        def _stat_sig(path: Any) -> str:
            try:
                st = Path(path).stat()
                return f"{st.st_mtime_ns}:{st.st_size}"
            except (OSError, TypeError, ValueError):
                return "-"

        def _cache_fingerprint() -> str:
            # r896 S4-10：不能只看 report mtime。模板代码/ux_copy/strategy/图片任何一项变了
            # 都应重生成；内容 hash 也更稳（同秒写回同一 mtime 不会误命中）。
            rec = loaded.get("record") or {}
            paths = [
                rec.get("report_path"),
                project_root / "configs" / "ux_copy_r875.json",
                project_root / "configs" / "strategy_current.json",
                getattr(rp, "__file__", ""),
                rec.get("input_path"), rec.get("image_path"),
            ]
            parts = [_stat_sig(p) for p in paths]
            try:
                rep = Path(rec["report_path"])
                parts.append(hashlib.sha256(rep.read_bytes()).hexdigest())
            except (OSError, KeyError, TypeError):
                parts.append("-")
            return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
        try:
            fingerprint = _cache_fingerprint()
            def _meta_fingerprint() -> str:
                try:
                    return str(json.loads(meta_path.read_text(encoding="utf-8")).get("fingerprint") or "")
                except (OSError, json.JSONDecodeError, AttributeError, TypeError):
                    return ""

            old_fp = _meta_fingerprint()
            stale = (not out_pdf.is_file()) or old_fp != fingerprint
            if stale:
                with _PDF_RENDER_LOCK:
                    # 并发请求只渲染一次；拿到锁后再确认一次缓存（可能已被前一个请求生成）。
                    # R2-S4-03：必须重新读 meta 指纹；复用锁前的 old_fp 会让复核条件恒真，
                    # 等待中的并发请求又完整渲染一次（不是 single-flight）。
                    if not out_pdf.is_file() or _meta_fingerprint() != fingerprint:
                        tmp_pdf = out_dir / f".{safe}_{digest}.{uuid.uuid4().hex[:10]}.tmp.pdf"
                        try:
                            res = rp.render_record_pdf(rid, tmp_pdf, root=project_root)
                            if not isinstance(res, dict) or not res.get("ok") or not tmp_pdf.is_file():
                                err = (res or {}).get("error") if isinstance(res, dict) else "未知原因"
                                return jsonify({"ok": False,
                                                "error": f"PDF 生成失败：{str(err or '未知原因')[:200]}"}), 500
                            # 成功后才替换缓存文件；失败/并发不会留下坏 PDF。
                            os.replace(tmp_pdf, out_pdf)
                            tmp_meta = meta_path.with_name(meta_path.name + f".{uuid.uuid4().hex[:8]}.tmp")
                            try:
                                tmp_meta.write_text(json.dumps({"fingerprint": fingerprint}), encoding="utf-8")
                                os.replace(tmp_meta, meta_path)
                            finally:
                                try:
                                    tmp_meta.unlink(missing_ok=True)
                                except OSError:
                                    pass
                        finally:
                            try:
                                tmp_pdf.unlink(missing_ok=True)
                            except OSError:
                                pass
            return send_file(out_pdf, mimetype="application/pdf", as_attachment=True,
                             download_name=f"LabScope_{safe}.pdf")
        except Exception as err:  # noqa: BLE001
            logger.exception("report pdf failed")
            return jsonify({"ok": False, "error": f"PDF 生成失败：{type(err).__name__}"}), 500

    # ---------------------------------------------------------------- r896 UI1-02 自动 retention
    _retention_module_cache: Dict[str, Any] = {}
    _retention_active_lock = threading.Lock()
    _retention_active_paths: set = set()
    # R2-RET-01：preview → run 的服务端绑定。token 随机、一次性、10 分钟过期；
    # 记录当前 prefs 指纹 + 本次 preview 的 days/cutoff + 候选清单 hash。
    _retention_preview_lock = threading.Lock()
    _retention_previews: Dict[str, Dict[str, Any]] = {}
    _RETENTION_PREVIEW_TTL_S = 600.0
    _RETENTION_PREVIEW_MAX = 32

    def _retention_module():
        "Load scripts/retention_cleanup_r896.py without relying on scripts/ sys.path order."
        if "mod" not in _retention_module_cache:
            import importlib.util
            path = PROJECT_ROOT_DEFAULT / "scripts" / "retention_cleanup_r896.py"
            spec = importlib.util.spec_from_file_location("_retention_cleanup_r896", path)
            if spec is None or spec.loader is None:
                raise RuntimeError("retention_cleanup_r896 unavailable")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _retention_module_cache["mod"] = mod
        return _retention_module_cache["mod"]

    def _retention_mark_active(paths):
        """Register the session/upload of the current analyze request until its teardown."""
        try:
            vals = {str(Path(p).resolve()) for p in paths}
        except Exception:  # noqa: BLE001
            return
        with _retention_active_lock:
            _retention_active_paths.update(vals)
        try:
            g._retention_active_paths = vals
        except Exception:  # noqa: BLE001
            pass

    @app.teardown_request
    def _retention_release_active(_exc=None):
        vals = getattr(g, "_retention_active_paths", None) if g else None
        if not vals:
            return
        with _retention_active_lock:
            for p in vals:
                _retention_active_paths.discard(p)

    def _retention_prefs_snapshot() -> Dict[str, Any]:
        try:
            import preferences_r885 as prefs_mod
            prefs, _warnings = prefs_mod.load_with_warnings(path=_r892_prefs_path)
            return prefs if isinstance(prefs, dict) else {}
        except Exception:  # noqa: BLE001 - 读不到偏好 = 不自动删
            return {}

    def _retention_interval_s() -> float:
        try:
            val = float(os.getenv("SAFETY_RETENTION_INTERVAL_S", "3600") or "3600")
        except (TypeError, ValueError):
            val = 3600.0
        return max(0.05, min(val, 86400.0))

    def _retention_execute(*, apply: bool, trigger: str, now: Optional[float] = None,
                           expected_delete_paths: Optional[list] = None,
                           days_override: Optional[int] = None) -> Dict[str, Any]:
        prefs = _retention_prefs_snapshot()
        try:
            days = int(prefs.get("retention_days", 1) if days_override is None else days_override)
        except (TypeError, ValueError):
            days = 1
        with _retention_active_lock:
            active = list(_retention_active_paths)
        try:
            return _retention_module().run(
                project_root, days, apply=apply, active_paths=active, trigger=trigger,
                now=now, expected_delete_paths=expected_delete_paths,
            )
        except Exception as err:  # noqa: BLE001 - background cleanup must not break analysis/API
            logger.exception("retention cleanup failed")
            return {"ok": False, "error": f"retention 执行失败：{type(err).__name__}",
                    "trigger": str(trigger), "dry_run": not apply,
                    "counts": {}, "deleted": {"sessions": 0, "uploads": 0, "files": 0, "bytes": 0},
                    "protected": [], "skipped": [], "delete": {"sessions": [], "uploads": []},
                    "errors": []}

    def _retention_prefs_fingerprint(prefs: Any) -> str:
        blob = json.dumps(prefs if isinstance(prefs, dict) else {}, sort_keys=True,
                          ensure_ascii=False, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def _retention_candidates_fingerprint(res: Dict[str, Any]) -> str:
        """候选清单 hash：只认 preview 计划里将删除的 sessions/uploads 路径（排序稳定）。"""
        delete = res.get("delete") if isinstance(res.get("delete"), dict) else {}

        def _paths(rows: Any) -> list:
            out: list = []
            for row in rows or []:
                if isinstance(row, dict):
                    out.append(str(row.get("path") or ""))
            return sorted(out)

        blob = json.dumps({
            "days": res.get("days"),
            # cutoff 由 token 的 preview_now 固定；不把浮点 cutoff 纳入 hash，避免
            # cutoff + seconds - seconds 的末位误差把一次正确删除误判成计划变化。
            "sessions": _paths(delete.get("sessions")),
            "uploads": _paths(delete.get("uploads")),
        }, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def _retention_issue_preview(res: Dict[str, Any]) -> Dict[str, Any]:
        now = time.time()
        token = uuid.uuid4().hex + uuid.uuid4().hex
        expires = now + _RETENTION_PREVIEW_TTL_S
        days = int(res.get("days") or 0)
        cutoff = float(res.get("cutoff") or 0.0)
        rec = {
            "created_at": now, "expires_at": expires,
            "days": days, "cutoff": cutoff,
            # 用同一 cutoff 重新算计划所需的时间基准（run 内部用 time.time()-days*86400）。
            "preview_now": cutoff + days * 86400.0,
            "prefs_fp": _retention_prefs_fingerprint(_retention_prefs_snapshot()),
            "candidates_hash": _retention_candidates_fingerprint(res),
            "delete_paths": sorted(
                str(row.get("path") or "")
                for group in ((res.get("delete") or {}).get("sessions") or [],
                              (res.get("delete") or {}).get("uploads") or [])
                for row in group if isinstance(row, dict)
            ),
        }
        with _retention_preview_lock:
            for _k in [k for k, v in _retention_previews.items()
                       if float(v.get("expires_at") or 0.0) <= now]:
                _retention_previews.pop(_k, None)
            while len(_retention_previews) >= _RETENTION_PREVIEW_MAX:
                _retention_previews.pop(next(iter(_retention_previews)))
            _retention_previews[token] = rec
        return {
            "preview_token": token,
            "preview_id": token,
            "preview_expires_at": datetime.fromtimestamp(expires).astimezone().isoformat(timespec="seconds"),
            "preview_days": days,
            "preview_cutoff": cutoff,
            "preview_candidates_hash": rec["candidates_hash"],
        }

    _retention_runtime: Dict[str, Any] = {
        "started": False, "thread": None, "stop": threading.Event(),
        "wake": threading.Event(), "lock": threading.Lock(),
    }

    def _retention_loop():
        while not _retention_runtime["stop"].is_set():
            try:
                if _retention_prefs_snapshot().get("retention_auto") is True:
                    _retention_execute(apply=True, trigger="auto")
            except Exception:  # noqa: BLE001 - daemon survives any single sweep failure
                logger.exception("retention scheduler loop failed")
            _retention_runtime["wake"].wait(_retention_interval_s())
            _retention_runtime["wake"].clear()

    def _retention_ensure_started():
        if _retention_runtime["started"]:
            return
        with _retention_runtime["lock"]:
            if _retention_runtime["started"]:
                return
            th = threading.Thread(target=_retention_loop, name="lab-safety-retention-r896",
                                  daemon=True)
            _retention_runtime["thread"] = th
            _retention_runtime["started"] = True
            th.start()

    def _retention_after_preference_save(prefs: Any) -> None:
        if isinstance(prefs, dict) and prefs.get("retention_auto") is True:
            _retention_ensure_started()
            _retention_runtime["wake"].set()

    @app.get("/api/retention/status")
    def api_retention_status():
        prefs = _retention_prefs_snapshot()
        try:
            state = _retention_module().read_state(project_root)
        except Exception:  # noqa: BLE001
            state = {}
        return jsonify({
            "ok": True, "retention_auto": prefs.get("retention_auto") is True,
            "retention_days": prefs.get("retention_days", 1),
            "last_run": state.get("last_run") if isinstance(state, dict) else None,
            "last_preview": state.get("last_preview") if isinstance(state, dict) else None,
            "scheduler_started": bool(_retention_runtime.get("started")),
        })

    @app.post("/api/retention/preview")
    def api_retention_preview():
        # Dry-run is always safe and never deletes. It also works while retention_auto=false.
        res = _retention_execute(apply=False, trigger="manual_preview")
        if res.get("ok"):
            res.update(_retention_issue_preview(res))
        return jsonify(res), (200 if res.get("ok") else 500)

    @app.post("/api/retention/run")
    def api_retention_run():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or data.get("confirm") is not True:
            return jsonify({"ok": False,
                            "error": "需要显式确认：请提交 JSON {\"confirm\": true} 后才会执行清理"}), 400
        # R2-RET-01：删除必须绑定用户实际看到的 preview，**必须显式传 preview_token**。
        # 不做“只有一份预览就自动绑定”的兼容：另一标签页的新预览会被误当成本次确认。
        supplied_token = data.get("preview_token", data.get("preview_id"))
        if not isinstance(supplied_token, str) or not supplied_token:
            return jsonify({"ok": False, "error": "缺少 preview_token；请先预览并提交预览返回的 token",
                            "code": "retention_preview_required"}), 409
        now = time.time()
        with _retention_preview_lock:
            for _k in [k for k, v in _retention_previews.items()
                       if float(v.get("expires_at") or 0.0) <= now]:
                _retention_previews.pop(_k, None)
            preview = _retention_previews.pop(supplied_token, None)
        if preview is None:
            return jsonify({"ok": False,
                            "error": "预览不存在、已过期或已使用；请重新预览后再确认清理",
                            "code": "retention_preview_required"}), 409
        current_prefs = _retention_prefs_snapshot()
        if (_retention_prefs_fingerprint(current_prefs) != preview["prefs_fp"]
                or int(current_prefs.get("retention_days", 1)) != preview["days"]):
            return jsonify({"ok": False, "error": "清理偏好已变化，请重新预览",
                            "code": "retention_preview_stale"}), 409
        # 固定 preview 的 cutoff，随后再算一次候选并比对 hash；任何新增/消失/保护状态
        # 变化都失败关闭，token 已消费，409 响应绝不会进入删除。
        res = _retention_execute(apply=True, trigger="manual", now=preview["preview_now"],
                                 expected_delete_paths=preview["delete_paths"],
                                 days_override=preview["days"])
        if (not res.get("ok")
                or _retention_candidates_fingerprint(res) != preview["candidates_hash"]):
            if any(int((res.get("deleted") or {}).get(k) or 0)
                   for k in ("sessions", "uploads", "files")):
                return jsonify(res), 500
            return jsonify({"ok": False, "error": "候选清单已变化或预检失败，未删除；请重新预览",
                            "code": "retention_candidates_changed"}), 409
        res["preview_candidates_hash"] = preview["candidates_hash"]
        return jsonify(res), (200 if res.get("ok") else 500)

    app.extensions["retention_r896"] = _retention_runtime
    try:
        if _retention_prefs_snapshot().get("retention_auto") is True:
            _retention_ensure_started()
    except Exception:  # noqa: BLE001 - scheduler startup must never block app creation
        logger.exception("retention scheduler startup failed")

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

    # r905：本机界面里的远程访问自主开关（仅 localhost 可管理）。
    remote_access_control_r905.install_remote_control(app, project_root)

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


#: r892：视频/监控流逐帧分析的兜底 prompt（clean 部署缺 reports/ 里的 v3.1 文件时用）。
#: 正常仓库仍用 video_analyzer_r876.load_prompt() 读 v3.1 全文；这里只保证 JSON 形状可被
#: normalize_frame_payload 解析，不冒充 v3.1 原文。
_R892_FALLBACK_VIDEO_PROMPT = (
    "你是实验室安全风险 reviewer。只看这张图，判断是否存在以下 4 类核心风险："
    "reagent_management（试剂管理异常）、packaging_damage（容器或包装破损）、"
    "spill_or_obstruction（洒漏或通道阻塞）、flammable_near_heat（易燃物靠近热源）。"
    "不要猜化学品身份，不要为了保守而 abstain。"
    '只输出一个 JSON 对象，不要解释：{"predicted_risk_types": [], "status": "yes|partial|no|abstain", '
    '"confidence": 0.0, "evidence": "一句话证据", "review_needed": []}。'
    "没有看到风险时 predicted_risk_types 为空、status=no。"
)


def make_benchmark_llm_call(settings=None, profile_id=None, *, profiles_path=None, config_path=None):
    """r892：把当前模型设置（或指定的多模型档案）包成 r878/r887 约定的 llm_call(image_path, prompt)。

    返回 ``(callable, model_name, source)``；构造阶段不联网。
    当前设置没有可用 Key、或档案不可用（缺 Key / 不存在）时抛 ``ValueError``（中文，不含 Key）。
    """
    import time as _time
    from pathlib import Path as _Path

    settings = settings if isinstance(settings, dict) else {}
    client = None
    source = "current_settings"
    if profile_id:
        try:
            import model_profiles_r888 as mp

            client = mp.build_llm_callable(
                profile_id, timeout=120, max_retries=1, rate_limit_retries=2,
                path=profiles_path, config_path=config_path,
            )
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"模型档案不可用：{exc}")
        source = f"profile:{profile_id}"
    else:
        if not settings.get("api_key"):
            raise ValueError(
                "当前没有可用的 API Key：请先在「模型设置」或「多模型 / API Key 管理」里配置，再跑评测。")
        try:
            from llm import build_vision_llm

            client = build_vision_llm(
                settings=settings, api_key=settings.get("api_key"),
                base_url=settings.get("base_url"), model=settings.get("model"),
                provider=settings.get("provider"),
            )
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"无法构造当前模型客户端：{type(exc).__name__}")
    model = str(getattr(client, "model", "") or settings.get("model") or profile_id or "") or "unknown"

    def _bench_usage_from_raw(raw: Any) -> Optional[Dict[str, int]]:
        """从 provider 原始响应里取 usage（兼容 OpenAI 与 Anthropic 字段）。"""
        if not isinstance(raw, dict) or not isinstance(raw.get("usage"), dict):
            return None
        usage = raw["usage"]
        prompt_tokens = usage.get("prompt_tokens")
        if prompt_tokens is None:
            prompt_tokens = usage.get("input_tokens")
        completion_tokens = usage.get("completion_tokens")
        if completion_tokens is None:
            completion_tokens = usage.get("output_tokens")
        if prompt_tokens is None and completion_tokens is None:
            # R10-B-02：只有 total_tokens 的网关 usage 不能丢（否则 benchmark 预算护栏被绕过）
            total_only = usage.get("total_tokens")
            try:
                tt = int(total_only or 0)
            except (TypeError, ValueError):
                return None
            if tt <= 0:
                return None
            return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": tt}
        try:
            p = max(0, int(prompt_tokens or 0))
            c = max(0, int(completion_tokens or 0))
        except (TypeError, ValueError):
            return None
        if p + c <= 0:
            return None
        return {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c}

    # r896：llm.py 的 analyze_image 只返回解析后的 JSON，provider 的 usage 在 _post
    # 的原始响应里就被丢掉了。这里在适配器层包装 _post 捕获它。评测引擎用
    # ThreadPoolExecutor 多 worker 共享同一个 client，所以 sink 必须是 thread-local。
    _usage_local = threading.local()
    _post = getattr(client, "_post", None)
    if callable(_post):
        def _post_with_usage(*args: Any, **kwargs: Any):
            raw = _post(*args, **kwargs)
            try:
                _usage_local.usage = _bench_usage_from_raw(raw)
            except Exception:  # noqa: BLE001 - 取 usage 失败不能影响正常调用
                _usage_local.usage = None
            return raw

        try:
            client._post = _post_with_usage
        except Exception:  # noqa: BLE001 - 只读/无 __dict__ 的客户端才放弃采集
            pass

    def _call(image_path: str, prompt: str) -> Dict[str, Any]:
        started = _time.perf_counter()
        _usage_local.usage = None
        try:
            data = client.analyze_image(prompt, _Path(image_path), task="benchmark")
            text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
            return {"text": text, "usage": getattr(_usage_local, "usage", None),
                    "latency_s": round(_time.perf_counter() - started, 3),
                    "model": model, "error": None}
        except Exception as err:  # noqa: BLE001 - 单张失败由评测引擎计入失败请求
            return {"text": "", "usage": getattr(_usage_local, "usage", None),
                    "latency_s": round(_time.perf_counter() - started, 3),
                    "model": model, "error": f"{type(err).__name__}: {str(err)[:240]}"}

    _call.model = model  # type: ignore[attr-defined]
    return _call, model, source


_R892_SRC_MODULES: Dict[str, Any] = {}


def _import_src_r892(name: str):
    """从 src/ 按文件路径导入（r892）。

    pytest 的 tests/conftest.py 会把 scripts/ 放在 sys.path 前面；scripts/ 里恰有同名
    CLI ``model_benchmark_r878.py``，直接 ``import model_benchmark_r878`` 会拿到 CLI 而不是
    评测引擎（缺 alert_lag 等）。这里按文件路径加载 src 版本并缓存，保证 server 与单测一致。
    """
    cached = _R892_SRC_MODULES.get(name)
    if cached is not None:
        return cached
    import importlib.util

    path = SRC_DIR / f"{name}.py"
    if not path.is_file():
        raise ImportError(f"找不到 src/{name}.py")
    private = "_r892_src_" + name
    spec = importlib.util.spec_from_file_location(private, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 src/{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[private] = module
    spec.loader.exec_module(module)
    _R892_SRC_MODULES[name] = module
    return module

"""r875：一页纸 PDF 报告 + 「我的分析记录」数据层（只读既有分析结果）。

设计约束（r875 任务书）：

- **只新增本模块**，不改 `app/server.py`、`ui/index.html`；接线留给下一步；
- `build_report_html(result)` 只依赖一份 report JSON dict，可离线渲染，不联网；
- PDF 用 Edge headless 打印，不引入新的必装依赖：Pillow / pypdf / PyMuPDF
  都按「有就用、没有就降级」处理，缺它们不影响出 HTML；
- 中文字体用系统自带（微软雅黑 / 苹方 / Noto CJK），不打包字体。

对外接口：

| 函数 | 作用 |
| --- | --- |
| `build_report_html(result, ...)` | report dict → 一页/两页 A4 完整 HTML |
| `write_report_html(result, out_html, ...)` | 落盘 HTML，返回路径 |
| `generate_pdf(html_path, pdf_path, ...)` | Edge headless 打印 PDF + 校验 + 页码 |
| `render_report_pdf(result, out_pdf, ...)` | 一步出 PDF（内部先写临时 HTML） |
| `list_analysis_records(root, ...)` | 磁盘上（reports/**/sessions）已有分析结果索引，时间倒序 |
| `load_analysis_record(record_id, ...)` | 按记录 id 读回一份完整报告 |
| `find_edge()` / `inspect_pdf(path)` | 环境探测 / PDF 体检（大小、头、页数） |

「我的分析记录」的 id 直接复用 `events.report_id_for_path()`：新报告 = 报告目录名
（形如 `20261221_140426_812753_flammable_01`），旧报告 = `legacy_<hash16>`，与
`/api/report/<sample_id>?report_id=...` 的寻址口径一致，接线时不用二次映射。

用法见 `reports/fusion/qa/REPORT_PDF_r875.md`。
"""

from __future__ import annotations

import base64
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:  # 允许脚本直接 import
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

try:  # 复用 server/ui 的 report_id 口径；events 只依赖标准库，导入很轻
    from events import report_id_for_path as _report_id_for_path
except Exception:  # pragma: no cover - 兜底：events 不可用时退化成目录名/散列
    _report_id_for_path = None

# UI4-18 / UX-05：与 ui/index.html 的 traceLlmStatusText / traceUiConflicts 同口径（纯函数、不改原数据）
from llm_trace_display_r896 import (  # noqa: E402
    trace_display_conflicts,
    trace_llm_attempted_label,
    trace_llm_status_text,
)

MODULE_VERSION = "r875"
REPORT_TITLE = "LabScope 实验室安全分析报告"
UX_COPY_RELPATH = Path("configs") / "ux_copy_r875.json"

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif"}

# ---------------------------------------------------------------------------
# 文案表：risk_type → 中文名 / 整改建议
# ---------------------------------------------------------------------------

#: 与 src/risk_registry.py 的 7 类视觉风险 + 5 类传感器融合风险保持一致。
RISK_TYPE_CN: Dict[str, str] = {
    "ppe_missing": "未戴防护装备（PPE 缺失）",
    "flammable_near_heat": "热源附近有易燃物",
    "reagent_management": "试剂管理异常",
    "food_or_drink": "实验区内饮食",
    "spill_or_obstruction": "洒漏或通道阻塞",
    "packaging_damage": "包装破损",
    "container_bulging": "容器鼓胀",
    "gas_exposure": "气体暴露",
    "overheating": "设备过热",
    "temperature_rising": "温度持续上升",
    "sensor_high_alarm": "传感器高值报警",
    "visual_inferred_risk": "视觉推测风险",
    "normal": "未见明显风险",
}

#: risk_type → 整改建议（configs/ux_copy_r875.json 缺失/未覆盖时的内置简版）。
DEFAULT_ADVICE: Dict[str, str] = {
    "ppe_missing": (
        "进入实验区前按风险等级佩戴护目镜（必须覆盖双眼）、实验服与手套；"
        "操作腐蚀性/挥发性试剂时加面屏。由实验室负责人当场纠正并登记。"
    ),
    "flammable_near_heat": (
        "立即移开热源附近的易燃物并保持 30 cm 以上间距或加不燃隔板；"
        "加热全程有人值守，旁边配备灭火毯/灭火器。"
    ),
    "reagent_management": (
        "核对试剂标签与台账，按危害类别分柜、避光通风存放；"
        "氧化剂与易燃物不得同柜，补齐领用/归还记录。"
    ),
    "food_or_drink": (
        "实验区内不得饮食或存放食品饮料；将水杯/食品移出实验区，"
        "并在入口与操作台张贴禁止饮食标识。"
    ),
    "spill_or_obstruction": (
        "按 SDS 中和/吸附清理洒漏物并加强通风；通道与安全出口保持净宽，"
        "移除堆放的纸箱、气瓶与杂物。"
    ),
    "packaging_damage": (
        "隔离破损包装，按危废流程转移内容物并更换容器；"
        "排查同批次包装，必要时联系供应商退换。"
    ),
    "container_bulging": (
        "立即停用并隔离鼓胀容器（防爆柜/通风柜内），禁止开盖；"
        "联系管理员按危化品流程处置并记录。"
    ),
    "gas_exposure": (
        "启动通风并撤离无关人员，用便携式检测仪确认浓度；"
        "按气体类型佩戴对应呼吸防护后再处置。"
    ),
    "overheating": (
        "切断加热电源并自然降温，禁止直接冷水骤冷；"
        "检查温控与超温保护是否失效并留存记录。"
    ),
    "temperature_rising": (
        "检查制冷/通风与温度曲线，隔离对温度敏感的试剂；"
        "超阈值时按应急预案转移。"
    ),
    "sensor_high_alarm": (
        "先按报警等级疏散并核实现场，确认无泄漏/火灾后再复位；报警记录需留存。"
    ),
    "visual_inferred_risk": "该条目为视觉推测，需现场核实后再处置。",
    "normal": "本次未识别到明确风险，仍需按常规巡检并人工复核。",
}

SEVERITY_CN: Dict[str, str] = {
    "high": "高",
    "medium": "中",
    "low": "低",
    "uncertain": "待复核",
    "warning": "预警",
    "resolved": "已处置",
    "rejected": "已驳回",
}

STATUS_CN: Dict[str, str] = {
    "pending": "待处理",
    "candidate": "候选",
    "analyzed": "已分析",
    "confirmed": "已确认",
    "uncertain": "待复核",
    "warning": "预警",
    "rejected": "已驳回",
    "simulated": "模拟",
    "resolved": "已处置",
}

MODE_CN: Dict[str, str] = {
    "mock": "模拟模式（mock，不构成真实识别结论）",
    "api": "真实模型（API）",
    "rules": "规则兜底（rules）",
    "human_review": "人工复核",
    "local": "本地模型",
}

SCENARIO_CN: Dict[str, str] = {
    "chemistry_lab": "化学实验室",
    "biology_lab": "生物实验室",
    "materials_lab": "材料实验室",
    "teaching_lab": "教学实验室",
}

#: 级别排序：数字越小越靠前。
_SEVERITY_RANK = {"high": 0, "medium": 1, "warning": 1, "low": 2, "uncertain": 3, "resolved": 4, "rejected": 5}
_SEVERITY_COLOR = {
    "high": "#c0392b",
    "medium": "#d68910",
    "warning": "#d68910",
    "low": "#1f618d",
    "uncertain": "#7b2d8e",
    "resolved": "#1f7a5a",
    "rejected": "#9aa4ae",
}

BOUNDARY_ITEMS: Tuple[str, ...] = (
    "本报告由 LabScope **研究原型**（v0.1 系列）自动生成，尚未走完正式 EHS 评估流程，"
    "不具备合规文件效力。",
    "当前项目整体结论为 **NO-GO**（`strategy_current.json` 的 evaluation_status 仍为 pending_api_evaluation），"
    "本报告不构成可执行的放行依据。",
    "结果**仅供参考**：必须由持证安全员/实验室负责人结合现场情况人工复核后才能作为整改依据。",
    "**不替代**正式安全评估、SDS 化学品安全技术说明书、法规审查与现场巡检。",
    "「未识别到风险」**不等于**「场景安全」；漏检始终存在，画面外与画面遮挡处不在检测范围内。",
)


# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------


def _esc(value: Any) -> str:
    """HTML 转义；None/空值返回空串。"""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def _text(value: Any, limit: int = 0) -> str:
    """把任意值压成一行文本，可选截断（按字符，末尾补省略号）。"""
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    text = re.sub(r"\s+", " ", str(value)).strip()
    if limit and len(text) > limit:
        text = text[: max(1, limit - 1)].rstrip() + "…"
    return text


def _risk_cn(risk_type: Any, labels: Optional[Dict[str, str]] = None) -> str:
    key = str(risk_type or "").strip()
    if labels and key in labels:
        return labels[key]
    return RISK_TYPE_CN.get(key, key or "未标注风险类型")


def _severity_cn(severity: Any, labels: Optional[Dict[str, str]] = None) -> str:
    key = str(severity or "").strip().lower()
    if labels and key in labels:
        return labels[key]
    return SEVERITY_CN.get(key, key or "未标注")


def _severity_key(finding: Dict[str, Any]) -> str:
    """定级优先取 severity；`uncertain` 等状态值时回落到 status，保证排序稳定。"""
    sev = str(finding.get("severity") or "").strip().lower()
    if sev in _SEVERITY_RANK:
        return sev
    status = str(finding.get("status") or "").strip().lower()
    if status in _SEVERITY_RANK:
        return status
    if status == "rejected":
        return "rejected"
    return "uncertain"


# ---------------------------------------------------------------------------
# UX 文案包（configs/ux_copy_r875.json，由 ux-content-r875 产出）
# ---------------------------------------------------------------------------


_NAME_KEYS = ("name", "name_zh", "label", "title", "short_label", "card_title")
_ADVICE_KEYS = ("advice", "recommendation", "suggestion", "fix", "fix_text", "summary")
_META_KEYS = {
    "schema", "version", "language", "audience", "status", "read_only_note",
    "companion_doc", "disclaimer", "note", "notes", "_meta", "meta",
}


def _pick_name(item: Any) -> str:
    """从条目里取「风险类型中文名」（不会误取整段建议）。"""
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        for key in _NAME_KEYS:
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""


def _pick_advice(item: Any) -> str:
    """从条目里取「整改建议」；只有 fixes 列表时拼成一句话。"""
    if isinstance(item, dict):
        for key in _ADVICE_KEYS:
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        fixes = item.get("fixes")
        if isinstance(fixes, (list, tuple)) and fixes:
            parts = [str(part).strip().rstrip("。；;，,") for part in fixes if str(part).strip()]
            if parts:
                return "；".join(parts) + "。"
    return ""


def _as_str(value: Any) -> str:
    """通用取值：名字优先，其次建议（给 finding.recommendation 这类单值字段用）。"""
    if isinstance(value, str):
        return value.strip()
    return _pick_advice(value) or _pick_name(value)


def load_ux_copy(root: Optional[Path] = None) -> Dict[str, Dict[str, str]]:
    """读取 UX 文案包，返回 `{"names": {...}, "advice": {...}, "severities": {...}}`。

    对 schema 很宽容（团队并行开发，不锁定单一形状）：

    - 当前团队口径：`{"risk_types": {"ppe_missing": {"name": "...", "advice": "...", "fixes": [...]}}}`
    - `{"risk_type_names": {...}, "advice": {...}}`
    - `{"recommendations": {...}}`
    - 顶层扁平 `{"ppe_missing": {"name": ..., "advice": ...}}`

    文件缺失或解析失败时返回空表，由内置简版兜底，绝不抛异常。
    """
    root = Path(root or PROJECT_ROOT)
    out: Dict[str, Dict[str, str]] = {
        "names": {}, "advice": {}, "severities": {}, "coverage": {}, "review_level": {},
    }
    path = root / UX_COPY_RELPATH
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return out
    if not isinstance(raw, dict):
        return out

    def _absorb(value: Any, *, want: str, advice_too: bool = False) -> None:
        if not isinstance(value, dict):
            return
        for key, item in value.items():
            key = str(key).strip()
            if not key or key.lower() in _META_KEYS:
                continue
            if want == "names":
                name = _pick_name(item)
                if name:
                    out["names"][key] = name
            elif want == "advice":
                advice = _pick_advice(item) or (_pick_name(item) if isinstance(item, str) else "")
                if advice:
                    out["advice"][key] = advice
            if advice_too:
                advice = _pick_advice(item)
                if advice:
                    out["advice"][key] = advice
                if isinstance(item, dict):
                    for field, bucket in (("coverage", "coverage"), ("review_level", "review_level")):
                        value = item.get(field)
                        if isinstance(value, str) and value.strip():
                            out[bucket][key] = value.strip()

    # risk_types 是当前主口径：一个条目里同时有 name / advice / fixes
    _absorb(raw.get("risk_types"), want="names", advice_too=True)
    for container in ("risk_type_names", "risk_names", "names", "labels", "risk_labels"):
        _absorb(raw.get(container), want="names", advice_too=True)
    for container in ("advice", "advices", "recommendations", "fixes", "rectification", "suggestions"):
        value = raw.get(container)
        if isinstance(value, dict):
            _absorb(value, want="advice")
        elif isinstance(value, list):
            continue
    severity_labels = raw.get("severity_labels") or raw.get("severities")
    if isinstance(severity_labels, dict):
        for key, value in severity_labels.items():
            key = str(key).strip().lower()
            text = _pick_name(value) if not isinstance(value, str) else value.strip()
            # 报告用正式措辞：只采纳 高/中/低，其余保留内置（「看不准」不适合写给领导）
            if key in {"high", "medium", "low"} and text:
                out["severities"][key] = text

    # 顶层扁平写法：{"ppe_missing": "整段建议"} 或 {"ppe_missing": {"name":..., "advice":...}}
    for key, item in raw.items():
        key = str(key).strip()
        if key.lower() in _META_KEYS or key not in RISK_TYPE_CN:
            continue
        if isinstance(item, str):
            out["advice"].setdefault(key, item.strip())
        elif isinstance(item, dict):
            name = _pick_name(item)
            if name:
                out["names"].setdefault(key, name)
            advice = _pick_advice(item)
            if advice:
                out["advice"].setdefault(key, advice)
    return out


# ---------------------------------------------------------------------------
# 原图与 bbox
# ---------------------------------------------------------------------------


def resolve_report_image(
    result: Dict[str, Any],
    root: Optional[Path] = None,
    report_path: Optional[Path] = None,
) -> Optional[Path]:
    """找到报告对应的原图（input_path / source_image / frames 目录），找不到返回 None。"""
    root = Path(root or PROJECT_ROOT)
    report_dir = Path(report_path).resolve().parent if report_path else None
    candidates: List[Path] = []

    for key in ("input_path", "image_path", "source_image", "frame"):
        raw = result.get(key)
        if not raw:
            continue
        try:
            path = Path(str(raw)).expanduser()
        except (TypeError, ValueError, OSError):
            continue
        if path.is_absolute():
            candidates.append(path)
        else:
            candidates.append(root / path)
            if report_dir is not None:
                candidates.append(report_dir / path)
                candidates.append(report_dir / "frames" / path)

    for finding in result.get("findings") or []:
        if isinstance(finding, dict) and finding.get("source_image"):
            name = Path(str(finding["source_image"]))
            if name.is_absolute():
                candidates.append(name)
            else:
                candidates.append(root / name)
            if report_dir is not None:
                candidates.append(report_dir / name)
                candidates.append(report_dir / "frames" / name.name)

    for candidate in candidates:
        try:
            if not candidate.is_absolute():
                candidate = root / candidate
            resolved = candidate.resolve()
            # r896: 报告 JSON 可被改写/伪造，绝不接受任意绝对路径图片（原 AUDIT P3-5）。
            # 只允许项目根内（data / reports / uploads / runs）或当前报告目录内的图片。
            allowed_roots = [root.resolve()]
            if report_dir is not None:
                allowed_roots.append(report_dir.resolve())
            if not any(_path_within(resolved, allowed) for allowed in allowed_roots):
                continue
            if resolved.is_file() and resolved.suffix.lower() in IMAGE_SUFFIXES:
                return resolved
        except OSError:
            continue
    return None


def _path_within(path: Path, root: Path) -> bool:
    """path 是否位于 root 之内（按解析后的真实路径，符号链接也不能越界）。"""
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _image_size(path: Path) -> Optional[Tuple[int, int]]:
    try:
        from PIL import Image  # 已在 requirements.txt
    except Exception:
        return None
    try:
        with Image.open(path) as img:
            return int(img.width), int(img.height)
    except Exception:
        return None


def image_data_uri(path: Optional[Path], max_width: int = 1100, quality: int = 82) -> str:
    """图片 → data URI（自包含 HTML/PDF，不依赖 Edge 读本地文件）。

    Pillow 可用时缩到 `max_width` 内并转 JPEG；不可用时原样 base64。
    """
    if path is None:
        return ""
    try:
        path = Path(path)
        if not path.is_file() or path.stat().st_size > 12 * 1024 * 1024:
            return ""
        from PIL import Image  # noqa: WPS433
    except Exception:
        return _raw_data_uri(path)

    try:
        with Image.open(path) as img:
            fmt = (img.format or "").upper()
            if img.width > max_width:
                height = max(1, round(img.height * max_width / img.width))
                img = img.convert("RGB").resize((max_width, height), Image.LANCZOS)
                buffer = io.BytesIO()
                img.save(buffer, format="JPEG", quality=quality, optimize=True)
                return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
            if fmt == "JPEG":
                return _raw_data_uri(path, "image/jpeg")
            if fmt == "PNG":
                return _raw_data_uri(path, "image/png")
            # 其他格式（webp/bmp）统一转 PNG 内嵌，兼容性最好
            img = img.convert("RGB")
            buffer = io.BytesIO()
            img.save(buffer, format="PNG", optimize=True)
            return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception:
        return _raw_data_uri(path)


def _raw_data_uri(path: Optional[Path], mime: Optional[str] = None) -> str:
    if path is None:
        return ""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return ""
    if mime is None:
        ext = Path(path).suffix.lower()
        mime = {".png": "image/png", ".webp": "image/webp", ".gif": "image/gif", ".bmp": "image/bmp"}.get(
            ext, "image/jpeg"
        )
    return f"data:{mime};base64," + base64.b64encode(data).decode("ascii")


def _box_to_percent(
    raw: Any,
    size: Optional[Tuple[int, int]],
    *,
    normalized: Optional[bool] = None,
) -> Optional[Tuple[float, float, float, float]]:
    """bbox → (left, top, width, height) 百分比；支持像素 xyxy、归一化 xyxy、xywh。"""
    try:
        if isinstance(raw, dict):
            if {"x1", "y1", "x2", "y2"} <= set(raw):
                box = [float(raw["x1"]), float(raw["y1"]), float(raw["x2"]), float(raw["y2"])]
            elif {"left", "top", "width", "height"} <= set(raw):
                box = [float(raw["left"]), float(raw["top"]),
                       float(raw["left"]) + float(raw["width"]), float(raw["top"]) + float(raw["height"])]
            elif {"x", "y", "w", "h"} <= set(raw):
                box = [float(raw["x"]), float(raw["y"]), float(raw["x"]) + float(raw["w"]),
                       float(raw["y"]) + float(raw["h"])]
            else:
                return None
        elif isinstance(raw, (list, tuple)) and len(raw) == 4:
            box = [float(v) for v in raw]
        else:
            return None
    except (TypeError, ValueError):
        return None
    if not all(v == v and abs(v) != float("inf") for v in box):  # NaN / inf
        return None
    x1, y1, x2, y2 = box
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    if normalized is None:
        # 无来源标记的遗留调用：只有完全不知道图片尺寸时才保留启发式，避免
        # 「小图左上角 [0,0,1,1] 像素框被当全图」（r896 S4-14）。
        normalized = size is None and max(abs(v) for v in box) <= 1.5
    if normalized:
        left, top, right, bottom = x1, y1, x2, y2
    else:
        if not size or size[0] <= 0 or size[1] <= 0:
            return None
        left, top = x1 / size[0], y1 / size[1]
        right, bottom = x2 / size[0], y2 / size[1]
    left, top = min(max(left, 0.0), 1.0), min(max(top, 0.0), 1.0)
    right, bottom = min(max(right, 0.0), 1.0), min(max(bottom, 0.0), 1.0)
    width, height = right - left, bottom - top
    if width <= 0.004 or height <= 0.004:
        return None
    return left * 100, top * 100, width * 100, height * 100


def collect_boxes(
    result: Dict[str, Any],
    size: Optional[Tuple[int, int]] = None,
    *,
    findings: Optional[Sequence[Dict[str, Any]]] = None,
    number_by_id: Optional[Dict[int, int]] = None,
) -> List[Dict[str, Any]]:
    """从 findings 里收集可画的 bbox（有就画，没有就空表）。

    `findings` 给了就只画这些条目（报告里只列未驳回的），`number_by_id`
    把框和「发现清单」的序号对上（id(finding) → 序号），方便读者对照。
    """
    boxes: List[Dict[str, Any]] = []
    source = list(findings) if findings is not None else list(result.get("findings") or [])
    for finding in source:
        if not isinstance(finding, dict):
            continue
        number = None
        if number_by_id is not None:
            number = number_by_id.get(id(finding))
            if number is None:  # 不在清单里的条目（被驳回）不画
                continue
        severity = _severity_key(finding)
        label = _esc(_risk_cn(finding.get("risk_type")))
        raw_values: List[Tuple[Any, Optional[bool]]] = []
        for key in ("bbox", "bbox_xyxy", "box"):
            value = finding.get(key)
            if isinstance(value, (list, tuple)) and len(value) == 4:
                raw_values.append((value, False))  # 这些字段约定为像素 xyxy
        norm = finding.get("bbox_norm_xyxy")
        if isinstance(norm, (list, tuple)) and len(norm) == 4:
            raw_values.append((norm, True))
        for value in finding.get("boxes") or []:
            if isinstance(value, (list, tuple)) and len(value) == 4:
                raw_values.append((value, None))
        for raw, is_normalized in raw_values:
            percent = _box_to_percent(raw, size, normalized=is_normalized)
            if percent is None:
                continue
            boxes.append({
                "left": percent[0],
                "top": percent[1],
                "width": percent[2],
                "height": percent[3],
                "number": number,
                "label": label,
                "severity": severity,
                "color": _SEVERITY_COLOR.get(severity, "#7f8c8d"),
            })
            break  # 一条 finding 只画一个框，避免叠框
    if number_by_id is None:  # 没给序号时按出现顺序补上
        for index, box in enumerate(boxes, start=1):
            box["number"] = index
    return boxes


# ---------------------------------------------------------------------------
# 报告数据视图
# ---------------------------------------------------------------------------


def _select_findings(result: Dict[str, Any], limit: Optional[int] = None) -> Tuple[List[Dict[str, Any]], int]:
    """挑出要写进「发现清单」的条目，返回 (条目, 被隐藏的已驳回条数)。"""
    raw = result.get("findings")
    if not isinstance(raw, list):
        return [], 0
    kept: List[Dict[str, Any]] = []
    rejected = 0
    for finding in raw:
        if not isinstance(finding, dict):
            continue
        status = str(finding.get("status") or "").lower()
        if status == "rejected":
            rejected += 1
            continue
        kept.append(finding)
    kept.sort(key=lambda item: (_SEVERITY_RANK.get(_severity_key(item), 9), -_safe_float(item.get("confidence"))))
    if limit is not None:
        kept = kept[:limit]
    return kept, rejected


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if number == number else default


def _summary_counts(result: Dict[str, Any]) -> Dict[str, Any]:
    summary = result.get("summary") if isinstance(result.get("summary"), dict) else {}
    findings = result.get("findings") if isinstance(result.get("findings"), list) else []
    active = [f for f in findings if isinstance(f, dict)
              and str(f.get("status")).lower() not in {"rejected", "resolved"}]
    high = summary.get("high_risk")
    if high is None:
        high = sum(1 for f in findings if isinstance(f, dict) and str(f.get("severity")).lower() == "high"
                   and str(f.get("status")).lower() not in {"rejected", "resolved"})
    needs_review = summary.get("needs_human_review")
    if needs_review is None:
        needs_review = sum(1 for f in active if f.get("needs_human_review"))
    total = summary.get("total")
    if total is None:
        total = len(active)  # R3-REP-06：无 summary 的回退不再把 rejected/resolved 计入
    effective = summary.get("effective")
    if effective is None:
        effective = sum(1 for f in findings if isinstance(f, dict)
                        and str(f.get("status")).lower() in {"confirmed", "simulated", "uncertain"})
    return {
        "total": int(_safe_float(total)),
        "effective": int(_safe_float(effective)),
        "high": int(_safe_float(high)),
        "needs_review": int(_safe_float(needs_review)),
        "conflict": int(_safe_float(summary.get("conflict_count", len(result.get("conflicts") or [])))),
        "pending_review": int(_safe_float(result.get("pending_review", needs_review))),
    }


def _advice_items(
    findings: Sequence[Dict[str, Any]],
    result: Dict[str, Any],
    advice_map: Dict[str, str],
    labels: Optional[Dict[str, str]] = None,
    coverage_map: Optional[Dict[str, str]] = None,
    review_level_map: Optional[Dict[str, str]] = None,
) -> List[Dict[str, str]]:
    """按 risk_type 去重出整改建议；同类型只出一条，优先 UX 文案包。

    `coverage_gap` 的风险类型（当前是 food_or_drink / container_bulging）按团队口径
    标注「必须人工确认（系统不自动判定，只提示）」，不能写成「不必复核」。
    """
    coverage_map = coverage_map or {}
    review_level_map = review_level_map or {}
    items: List[Dict[str, str]] = []
    seen = set()
    for finding in findings:
        risk_type = str(finding.get("risk_type") or "").strip()
        key = risk_type or "unknown"
        if key in seen:
            continue
        seen.add(key)
        advice = advice_map.get(risk_type) or _as_str(finding.get("recommendation")) or DEFAULT_ADVICE.get(risk_type)
        if not advice:
            advice = DEFAULT_ADVICE["visual_inferred_risk"]
        note = ""
        if coverage_map.get(risk_type) == "coverage_gap":
            note = review_level_map.get(risk_type) or "必须人工确认（系统不自动判定，只提示）"
        items.append({
            "risk_type": risk_type,
            "name": _risk_cn(risk_type, labels),
            "advice": _text(advice, 220),
            "severity": _severity_key(finding),
            "note": note,
        })
    return items


def _report_number(result: Dict[str, Any]) -> str:
    explicit = _text(result.get("report_no") or result.get("report_number"))
    if explicit:
        return explicit
    stamp = _text(result.get("generated_at"))
    match = re.search(r"(\d{4})-?(\d{2})-?(\d{2})[ T]?(\d{2}):?(\d{2}):?(\d{2})", stamp)
    if match:
        return "R875-" + "".join(match.groups())
    return "R875-" + datetime.now().strftime("%Y%m%d%H%M%S")


def _record_id(result: Dict[str, Any], report_path: Optional[Path]) -> str:
    explicit = _text(result.get("report_id") or result.get("record_id"))
    if explicit:
        return explicit
    if report_path is not None:
        try:
            sessions_root = Path(report_path).resolve().parent.parent
            if _report_id_for_path is not None:
                return _report_id_for_path(Path(report_path).resolve(), sessions_root, result)
        except Exception:
            pass
        return Path(report_path).stem.removesuffix("_report") or "unknown"
    return _text(result.get("sample_id")) or "unknown"


# ---------------------------------------------------------------------------
# HTML 渲染
# ---------------------------------------------------------------------------

_CSS = """
@page { size: A4; margin: 11mm 11mm 14mm 11mm; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  font-family: "Microsoft YaHei", "微软雅黑", "PingFang SC", "Hiragino Sans GB",
               "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif;
  color: #1b1f24; font-size: 10pt; line-height: 1.5;
  -webkit-print-color-adjust: exact; print-color-adjust: exact;
}
.sheet { width: 188mm; margin: 0 auto; padding-bottom: 12mm; }
.hd { display: flex; justify-content: space-between; align-items: flex-end;
      border-bottom: 2px solid #0f5c8c; padding-bottom: 2.6mm; }
.brand { font-size: 17pt; font-weight: 700; letter-spacing: .5px; color: #0f5c8c; }
.brand span { color: #1b1f24; font-size: 13.5pt; font-weight: 600; }
.hd-right { text-align: right; font-size: 8.4pt; color: #5b6672; line-height: 1.62; }
.hd-right b { color: #1b1f24; font-weight: 600; }
.meta { display: flex; flex-wrap: wrap; gap: 1.2mm 5mm; margin: 1.8mm 0 0.4mm;
        font-size: 8.2pt; color: #43505c; }
.meta div { white-space: nowrap; }
h2 { font-size: 10.5pt; margin: 2.2mm 0 1.1mm; padding-left: 2.6mm;
     border-left: 3.2px solid #0f5c8c; color: #14364c; }
.grid { display: flex; gap: 3mm; margin-bottom: 0.6mm; }
.card { flex: 1; border: 1px solid #d7dde3; border-radius: 2mm; padding: 1.4mm 2.2mm; }
.card .k { font-size: 7.8pt; color: #5b6672; }
.card .v { font-size: 13.5pt; font-weight: 700; line-height: 1.2; }
.card .v small { font-size: 8pt; font-weight: 400; color: #5b6672; }
.danger { color: #c0392b; } .warn { color: #d68910; } .ok { color: #1f7a5a; } .mute { color: #5b6672; }
.figure { margin: 0.8mm auto 0.4mm; text-align: center; }
.shot { position: relative; display: inline-block; line-height: 0; }
.shot img { display: block; max-width: 150mm; max-height: 44mm; border: 1px solid #d7dde3; }
.box { position: absolute; border: 2px solid #c0392b; border-radius: 1mm;
       box-shadow: 0 0 0 1px #fff, 0 0 2px 1px rgba(0,0,0,.35); }
.box em { position: absolute; left: -2px; top: -2px; color: #fff; font-size: 7pt; font-style: normal;
          padding: 0.3mm 1.1mm; border-radius: 0 0 1mm 0; line-height: 1.3; white-space: nowrap; }
.cap { font-size: 7.6pt; color: #5b6672; margin-top: 0.9mm; }
table { width: 100%; border-collapse: collapse; font-size: 8.6pt; }
th, td { border: 1px solid #d7dde3; padding: 1.2mm 1.8mm; vertical-align: top; text-align: left; }
th { background: #eef3f7; font-weight: 600; color: #14364c; white-space: nowrap; }
td.no { width: 8mm; text-align: center; color: #5b6672; }
td.level { width: 16mm; white-space: nowrap; font-weight: 600; }
td.state { width: 16mm; white-space: nowrap; color: #43505c; }
td.loc { width: 17mm; color: #43505c; white-space: nowrap; }
.sev { display: inline-block; padding: 0 1.6mm; border-radius: 1mm; color: #fff; font-size: 8pt; }
ol.advice { margin: 0; padding-left: 5.5mm; font-size: 9.4pt; }
ol.advice li { margin-bottom: 0.8mm; }
ol.advice li b { color: #14364c; }
.tag { display: inline-block; background: #fdf0e3; border: 1px solid #e8b678; color: #8a4b00;
       border-radius: 1mm; padding: 0 1.2mm; font-size: 7.6pt; }
ul.boundary { margin: 0; padding-left: 5mm; font-size: 8.3pt; color: #333c44; }
ul.boundary li { margin-bottom: 0.5mm; }
ul.boundary b { color: #c0392b; }
.empty { border: 1px dashed #d7dde3; border-radius: 2mm; padding: 2.2mm; color: #5b6672;
         font-size: 8.8pt; text-align: center; }
.sign { width: 100%; border-collapse: collapse; margin-top: 1mm; font-size: 9pt; }
.sign td { border: 1px solid #d7dde3; height: 8.6mm; padding: 1.1mm 2mm; color: #5b6672; }
.sign td.lbl { width: 22mm; background: #f7f9fb; color: #14364c; font-weight: 600; }
.note { font-size: 7.6pt; color: #7b8794; margin-top: 1mm; }
.foot { position: fixed; left: 0; right: 0; bottom: 0; border-top: 1px solid #d7dde3;
        padding-top: 1.2mm; font-size: 7.5pt; color: #7b8794; background: #fff;
        display: flex; justify-content: space-between; }
.pagebreak { page-break-before: always; }
.avoid { page-break-inside: avoid; break-inside: avoid; }
"""


def build_report_html(
    result: Dict[str, Any],
    *,
    root: Optional[Path] = None,
    report_path: Optional[Path] = None,
    include_image: bool = True,
    max_findings: Optional[int] = 8,
    max_advice: int = 6,
    ux_copy: Optional[Dict[str, Dict[str, str]]] = None,
) -> str:
    """report dict → 一页/两页 A4 报告 HTML（自包含，可直接另存/打印）。

    参数：
        result       `/api/latest`、`/api/report/<sample_id>` 返回的那种 report JSON。
        root         项目根目录（默认按本文件位置推导），用于找 `configs/ux_copy_r875.json`。
        report_path  报告 JSON 的路径；给了就能解析相对路径图片与稳定 report id。
        include_image 是否嵌原图（False 时只出文字，适合无图/敏感场景）。
        max_findings 发现清单最多列几条（None = 全列）。
        ux_copy      已加载的文案包，避免批量生成时反复读盘。
    """
    root = Path(root or PROJECT_ROOT)
    if ux_copy is None:
        ux_copy = load_ux_copy(root)
    labels = ux_copy.get("names") or {}
    severity_labels = ux_copy.get("severities") or {}
    advice_map = dict(DEFAULT_ADVICE)
    advice_map.update(ux_copy.get("advice") or {})

    result = result if isinstance(result, dict) else {}
    counts = _summary_counts(result)
    all_findings, rejected = _select_findings(result, None)
    if max_findings is None:
        findings = all_findings
        hidden_findings = 0
    else:
        findings = all_findings[: max(0, int(max_findings))]
        hidden_findings = max(0, len(all_findings) - len(findings))
    all_advice = _advice_items(
        findings, result, advice_map,
        labels=labels,
        coverage_map=ux_copy.get("coverage") or {},
        review_level_map=ux_copy.get("review_level") or {},
    )
    advice = all_advice[: max(1, int(max_advice))]
    hidden_advice = max(0, len(all_advice) - len(advice))
    sample_id = _text(result.get("sample_id")) or "未命名样例"
    report_no = _report_number(result)
    record_id = _record_id(result, report_path)
    generated_at = _text(result.get("generated_at")) or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mode = _text(result.get("mode"))
    scenario = _text(result.get("scenario"))
    strategy = _text(result.get("strategy_version"))

    image_path = resolve_report_image(result, root, report_path) if include_image else None
    image_uri = image_data_uri(image_path) if image_path else ""
    size = _image_size(image_path) if image_path else None
    number_by_id = {id(finding): index for index, finding in enumerate(findings, start=1)}
    boxes = (
        collect_boxes(result, size, findings=findings, number_by_id=number_by_id)
        if image_uri else []
    )

    # ---- 头部
    parts: List[str] = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="zh-CN"><head><meta charset="utf-8">')
    parts.append(f'<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append(f"<title>{_esc(sample_id)} · {_esc(REPORT_TITLE)}</title>")
    parts.append(f"<style>{_CSS}</style></head><body>")
    parts.append('<div class="sheet">')

    parts.append('<div class="hd"><div>')
    parts.append('<div class="brand">LabScope <span>实验室安全分析报告</span></div>')
    parts.append('<div class="note">研究原型输出 · 仅供内部复核，不替代正式安全评估</div>')
    parts.append("</div><div class=\"hd-right\">")
    parts.append(f"报告编号：<b>{_esc(report_no)}</b><br>")
    parts.append(f"生成时间：{_esc(generated_at)}<br>")
    parts.append(f"分析样例：<b>{_esc(sample_id)}</b><br>")
    parts.append(f"记录编号：{_esc(record_id)}")
    parts.append("</div></div>")

    model_calls_n = int(_safe_float(result.get("model_calls")))
    call_label = "模拟调用" if mode.lower() == "mock" else "模型调用"
    call_value = f"{model_calls_n} 次（未真实调用）" if mode.lower() == "mock" else f"{model_calls_n} 次"
    meta_bits = [
        ("场景", SCENARIO_CN.get(scenario, scenario or "未标注")),
        ("运行模式", MODE_CN.get(mode, mode or "未标注")),
        ("策略版本", strategy or "未标注"),
        ("分析方式", _text(result.get("analysis_mode")) or "未标注"),
        ("帧数", str(int(_safe_float(result.get("frame_count"), 1)))),
        ("处理耗时", f"{int(_safe_float(result.get('duration_ms')))} ms"),
        (call_label, call_value),
    ]
    parts.append('<div class="meta">')
    for key, value in meta_bits:
        parts.append(f"<div>{_esc(key)}：{_esc(value)}</div>")
    parts.append("</div>")

    # ---- 模型调用状态（UI4-18 / UX-05；只做显示层归一，不改报告数据）
    traces = [t for t in (result.get("traces") or []) if isinstance(t, dict)]
    display_traces = []
    for trace in traces:
        agent = str(trace.get("agent") or "")
        has_llm_fields = ("llm_status" in trace) or ("llm_attempted" in trace)
        has_failure_conflict = any(
            isinstance(c, str) and "模型调用失败" in c for c in (trace.get("conflicts") or [])
        )
        if has_llm_fields or has_failure_conflict or agent == "风险分析 Agent":
            display_traces.append(trace)
    if display_traces:
        parts.append("<h2>模型调用状态（与工作台同口径）</h2>")
        parts.append(
            '<table class="avoid"><thead><tr><th>Agent</th><th>模型调用状态</th>'
            '<th>真实调用</th><th>来源</th></tr></thead><tbody>'
        )
        for trace in display_traces:
            status_text = trace_llm_status_text(trace, mode) or "未记录（旧报告无该字段）"
            attempted_text = trace_llm_attempted_label(trace, mode)
            source = _text(trace.get("llm_status_source") or trace.get("llm_failure_source") or "—", 80)
            parts.append(
                "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                    _esc(_text(trace.get("agent") or "Agent", 60)),
                    _esc(status_text),
                    _esc(attempted_text),
                    _esc(source or "—"),
                )
            )
        parts.append("</tbody></table>")
        for trace in display_traces:
            conflicts = trace_display_conflicts(trace, mode)
            if not conflicts:
                continue
            parts.append('<div class="note">')
            parts.append(
                f"<b>{_esc(_text(trace.get('agent') or 'Agent', 60))} · 冲突/说明（已按状态归一显示）：</b>"
            )
            for conflict in conflicts[:6]:
                parts.append(f"<div>↳ {_esc(_text(conflict, 260))}</div>")
            if len(conflicts) > 6:
                parts.append(f"<div>…另有 {len(conflicts) - 6} 条</div>")
            parts.append("</div>")

    # ---- 一、风险概览
    parts.append("<h2>一、风险概览</h2>")
    parts.append('<div class="grid avoid">')
    high_cls = "danger" if counts["high"] else "ok"
    parts.append(
        f'<div class="card"><div class="k">有效风险条目</div>'
        f'<div class="v">{counts["effective"]} <small>/ 共 {counts["total"]} 条</small></div></div>'
    )
    parts.append(
        f'<div class="card"><div class="k">高风险</div>'
        f'<div class="v {high_cls}">{counts["high"]} <small>条</small></div></div>'
    )
    parts.append(
        f'<div class="card"><div class="k">待人工复核</div>'
        f'<div class="v {"warn" if counts["pending_review"] else "ok"}">{counts["pending_review"]} <small>条</small></div></div>'
    )
    parts.append(
        f'<div class="card"><div class="k">Agent 分歧 / 已驳回</div>'
        f'<div class="v {"warn" if counts["conflict"] else "mute"}">{counts["conflict"]} <small>处 / {rejected} 条</small></div></div>'
    )
    parts.append("</div>")

    if counts["total"] == 0 or not findings:
        parts.append(
            '<div class="empty avoid">未识别到明确风险。<b>这不等于场景安全</b>：'
            "画面外、遮挡处与规则未覆盖的风险类型不在本次检测范围内，仍需人工巡检。</div>"
        )

    # ---- 二、现场画面
    if image_uri:
        parts.append("<h2>二、现场画面</h2>")
        parts.append('<div class="figure avoid">')
        parts.append('<span class="shot">')
        parts.append(f'<img src="{image_uri}" alt="分析原图">')
        for box in boxes:
            parts.append(
                f'<div class="box" style="left:{box["left"]:.2f}%;top:{box["top"]:.2f}%;'
                f'width:{box["width"]:.2f}%;height:{box["height"]:.2f}%;'
                f'border-color:{box["color"]}">'
                f'<em style="background:{box["color"]}">{box["number"]}</em></div>'
            )
        parts.append("</span>")
        caption = "图 1　待分析画面（原图）"
        if boxes:
            caption += (f"，标注 {len(boxes)} 处模型给出的疑似风险区域"
                        "（框上编号对应下方发现清单，是否成立需现场核实）")
        parts.append(f'<div class="cap">{_esc(caption)}</div>')
        parts.append("</div>")

    # ---- 发现清单
    heading = "三、发现清单" if image_uri else "二、发现清单"
    parts.append(f"<h2>{heading}</h2>")
    if findings:
        parts.append('<table class="avoid">')
        parts.append(
            "<thead><tr><th>#</th><th>风险类型</th><th>级别</th>"
            "<th>证据（一句话）</th><th>位置</th><th>状态</th></tr></thead><tbody>"
        )
        for index, finding in enumerate(findings, start=1):
            severity = _severity_key(finding)
            color = _SEVERITY_COLOR.get(severity, "#7f8c8d")
            evidence = _text(finding.get("evidence") or finding.get("observation")
                             or finding.get("uncertainty") or "（无证据描述）", 96)
            confidence = _safe_float(finding.get("confidence"))
            if confidence > 0:
                evidence += f"（置信度 {confidence:.2f}）"
            location = _text(finding.get("location")) or "未标注"
            status = STATUS_CN.get(str(finding.get("status") or "").lower(), _text(finding.get("status")) or "—")
            parts.append(
                f'<tr><td class="no">{index}</td>'
                f"<td>{_esc(_risk_cn(finding.get('risk_type'), labels))}</td>"
                f'<td class="level"><span class="sev" style="background:{color}">'
                f"{_esc(_severity_cn(finding.get('severity') or severity, severity_labels))}</span></td>"
                f"<td>{_esc(evidence)}</td>"
                f'<td class="loc">{_esc(location)}</td>'
                f'<td class="state">{_esc(status)}</td></tr>'
            )
        parts.append("</tbody></table>")
        if rejected:
            parts.append(f'<div class="note">另有 {rejected} 条模型候选已被复核驳回，未列入本清单。</div>')
        if hidden_findings:
            parts.append(
                f'<div class="note">另有 {hidden_findings} 条有效风险因篇幅限制未逐条列出；'
                "请以完整报告 JSON 或工作台清单为准。</div>"
            )
    else:
        parts.append('<div class="empty">本次没有可列出的风险条目。</div>')

    # ---- 整改建议
    heading = "四、整改建议" if image_uri else "三、整改建议"
    parts.append(f"<h2>{heading}</h2>")
    if advice:
        parts.append('<ol class="advice avoid">')
        for item in advice:
            note = ""
            if item.get("note"):
                note = f' <span class="tag">{_esc(item["note"])}</span>'
            parts.append(
                f"<li><b>{_esc(item['name'])}</b>：{_esc(item['advice'])}{note}</li>"
            )
        parts.append("</ol>")
        if hidden_advice:
            parts.append(
                f'<div class="note">另有 {hidden_advice} 类整改建议因篇幅限制未列出；请查看完整报告。</div>'
            )
        parts.append(
            '<div class="note">建议按「先隔离/停机 → 再纠正/清理 → 最后复核留痕」的顺序执行；'
            "涉及化学品的处置以 SDS 与本单位危化品管理流程为准。</div>"
        )
    else:
        parts.append('<div class="empty">本次无需专项整改；按常规巡检执行。</div>')

    # ---- 边界声明
    heading = "五、边界声明（必读）" if image_uri else "四、边界声明（必读）"
    parts.append(f"<h2>{heading}</h2>")
    parts.append('<ul class="boundary avoid">')
    for item in BOUNDARY_ITEMS:
        parts.append(f"<li>{_boundary_html(item)}</li>")
    parts.append("</ul>")
    disclaimer = _text(result.get("disclaimer"), 240)
    if disclaimer:
        parts.append(f'<div class="note">系统原始免责声明：{_esc(disclaimer)}</div>')

    # ---- 签字栏
    heading = "六、签字确认" if image_uri else "五、签字确认"
    parts.append(f"<h2>{heading}</h2>")
    parts.append('<table class="sign avoid">')
    parts.append(
        '<tr><td class="lbl">检查人</td><td>签字：</td><td class="lbl">日期</td><td>年&nbsp;&nbsp;月&nbsp;&nbsp;日</td></tr>'
    )
    parts.append(
        '<tr><td class="lbl">复核人</td><td>签字：</td><td class="lbl">日期</td><td>年&nbsp;&nbsp;月&nbsp;&nbsp;日</td></tr>'
    )
    parts.append(
        '<tr><td class="lbl">整改确认</td><td>签字：</td><td class="lbl">日期</td><td>年&nbsp;&nbsp;月&nbsp;&nbsp;日</td></tr>'
    )
    parts.append("</table>")
    parts.append(
        '<div class="note">本页签字仅表示已阅读并人工复核本报告结论，不代表通过正式安全评估。</div>'
    )

    # ---- 页脚（打印时每页重复；页码由 generate_pdf 用 PyMuPDF 盖在页边距）
    parts.append('<div class="foot">')
    parts.append(
        f"<span>LabScope · 研究原型 · 仅供内部复核 · 报告编号 {_esc(report_no)}</span>"
        f"<span>NO-GO · 不替代正式安全评估</span>"
    )
    parts.append("</div>")

    parts.append("</div></body></html>")
    return "\n".join(parts)


def _boundary_html(item: str) -> str:
    """边界声明里的 **强调** 用 <b>，其余转义。"""
    escaped = _esc(item)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)


def write_report_html(
    result: Dict[str, Any],
    out_html: Path | str,
    **kwargs: Any,
) -> Path:
    """把报告 HTML 落盘（UTF-8），返回绝对路径。"""
    out_html = Path(out_html).expanduser()
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(build_report_html(result, **kwargs), encoding="utf-8")
    return out_html.resolve()


# ---------------------------------------------------------------------------
# PDF（Edge headless）
# ---------------------------------------------------------------------------

EDGE_CANDIDATES: Tuple[str, ...] = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
)
PDF_MAGIC = b"%PDF"


def find_edge(explicit: Optional[str] = None) -> Optional[str]:
    """找 Edge 可执行文件；找不到返回 None（测试里据此 skip）。"""
    if explicit:
        path = Path(explicit).expanduser()
        return str(path) if path.is_file() else None
    env = os.environ.get("EDGE_PATH")
    if env and Path(env).is_file():
        return env
    for candidate in EDGE_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    found = shutil.which("msedge") or shutil.which("msedge.exe")
    if found:
        try:
            return str(Path(found))
        except OSError:
            return None
    return None


def inspect_pdf(pdf_path: Path | str) -> Dict[str, Any]:
    """PDF 体检：大小、`%PDF` 头、页数（有 pypdf/PyMuPDF 才算页数）。"""
    path = Path(pdf_path)
    info: Dict[str, Any] = {"path": str(path), "exists": path.is_file(), "bytes": 0,
                            "header_ok": False, "pages": None, "reader": None}
    if not info["exists"]:
        return info
    try:
        info["bytes"] = path.stat().st_size
        head = path.open("rb").read(5)
        info["header_ok"] = head.startswith(PDF_MAGIC)
    except OSError as err:
        info["error"] = str(err)
        return info
    try:
        import pypdf  # type: ignore
        info["pages"] = len(pypdf.PdfReader(str(path)).pages)
        info["reader"] = "pypdf"
        return info
    except Exception:
        pass
    try:
        import pymupdf  # type: ignore
        with pymupdf.open(str(path)) as doc:
            info["pages"] = doc.page_count
        info["reader"] = "pymupdf"
    except Exception:
        pass
    return info


def _stamp_page_numbers(pdf_path: Path) -> Dict[str, Any]:
    """在每页底部居中盖「第 i 页 / 共 n 页」；没有 PyMuPDF 就跳过。"""
    result: Dict[str, Any] = {"stamped": False, "pages": None, "reason": ""}
    tmp: Optional[Path] = None
    try:
        import pymupdf  # type: ignore
    except Exception:
        result["reason"] = "no pymupdf"
        return result
    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as err:
        result["reason"] = f"open failed: {err}"
        return result
    try:
        pages = doc.page_count
        result["pages"] = pages
        for index, page in enumerate(doc, start=1):
            text = f"第 {index} 页 / 共 {pages} 页"
            try:
                width = pymupdf.get_text_length(text, fontname="china-s", fontsize=8)
            except Exception:
                width = len(text) * 4.0
            x = (page.rect.width - width) / 2
            y = page.rect.height - 14  # 落在下页边距里，不压正文与页脚条
            try:
                page.insert_text((x, y), text, fontsize=8, fontname="china-s",
                                 color=(0.42, 0.47, 0.52))
            except Exception:
                page.insert_text((x, y), f"{index} / {pages}", fontsize=8,
                                 fontname="helv", color=(0.42, 0.47, 0.52))
        # 同目录并发时绝不能共用固定临时名（r896 S4-16）
        tmp = pdf_path.with_name(f".{pdf_path.stem}.{os.getpid()}.{os.urandom(4).hex()}.stamped.pdf")
        doc.save(str(tmp), garbage=3, deflate=True)
        doc.close()
        os.replace(tmp, pdf_path)
        result["stamped"] = True
        return result
    except Exception as err:
        result["reason"] = f"stamp failed: {err}"
        try:
            doc.close()
        except Exception:
            pass
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
        return result


def generate_pdf(
    html_path: Path | str,
    pdf_path: Path | str,
    *,
    edge: Optional[str] = None,
    timeout: float = 120.0,
    stamp_pages: bool = True,
    extra_args: Sequence[str] = (),
) -> Dict[str, Any]:
    """用 Edge headless 把本地 HTML 打成 PDF，并做存在性/头部/页数校验。

    返回 `{"ok": bool, "path", "bytes", "pages", "edge", "stderr", ...}`；
    失败不抛异常（`ok=False` + `error`），CLI 据此决定退出码。
    """
    html_path = Path(html_path).expanduser().resolve()
    pdf_path = Path(pdf_path).expanduser().resolve()
    out: Dict[str, Any] = {
        "ok": False, "html": str(html_path), "path": str(pdf_path),
        "bytes": 0, "pages": None, "edge": None, "error": "",
    }
    if not html_path.is_file():
        out["error"] = f"HTML 不存在：{html_path}"
        return out
    browser = find_edge(edge)
    if not browser:
        out["error"] = "找不到 Microsoft Edge（可用 --edge 指定或设置 EDGE_PATH）"
        return out
    out["edge"] = browser
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    # r896 S4-16：先写同目录唯一临时文件，成功后 os.replace 覆盖旧 PDF。
    # 失败/超时/并发都不会破坏上一份可用 PDF，也不会互相抢同一个输出文件。
    tmp_pdf = pdf_path.with_name(f".{pdf_path.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp.pdf")
    try:
        workdir = Path(tempfile.mkdtemp(prefix="labsafe_edge_"))
        command = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=4000",
            "--no-pdf-header-footer",
            f"--user-data-dir={workdir / 'profile'}",
            f"--print-to-pdf={tmp_pdf}",
            html_path.as_uri(),
            *extra_args,
        ]
        try:
            proc = subprocess.run(
                command,
                capture_output=True,
                timeout=timeout,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            out["returncode"] = proc.returncode
            out["stderr"] = _text(proc.stderr or "", 600)
            out["stdout"] = _text(proc.stdout or "", 400)
        except subprocess.TimeoutExpired:
            out["error"] = f"Edge 打印超时（>{timeout:.0f}s）"
            return out
        except OSError as err:
            out["error"] = f"Edge 启动失败：{err}"
            return out
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

        inspected = inspect_pdf(tmp_pdf)
        out.update({
            "bytes": inspected.get("bytes", 0),
            "header_ok": inspected.get("header_ok", False),
            "pages": inspected.get("pages"),
            "reader": inspected.get("reader"),
        })
        if not inspected.get("exists"):
            out["error"] = out.get("error") or "Edge 退出但没生成 PDF（检查 headless 参数/权限）"
            return out
        if not inspected.get("header_ok"):
            out["error"] = "生成的文件不是 PDF（缺少 %PDF 头）"
            return out
        if int(inspected.get("bytes") or 0) < 1000:
            out["error"] = f"PDF 体积异常（{inspected.get('bytes')} B）"
            return out
        if stamp_pages:
            out["stamp"] = _stamp_page_numbers(tmp_pdf)
            if out["stamp"].get("pages"):
                out["pages"] = out["stamp"]["pages"]
        try:
            os.replace(tmp_pdf, pdf_path)
        except OSError as err:
            out["error"] = f"PDF 写入目标失败：{err}"
            return out
        out["ok"] = True
        return out
    finally:
        if tmp_pdf.exists():
            try:
                tmp_pdf.unlink()
            except OSError:
                pass


def render_report_pdf(
    result: Dict[str, Any],
    out_pdf: Path | str,
    *,
    out_html: Optional[Path | str] = None,
    edge: Optional[str] = None,
    **html_kwargs: Any,
) -> Dict[str, Any]:
    """一步出 PDF：report dict → 临时/指定 HTML → Edge 打印 → 校验。"""
    out_pdf = Path(out_pdf).expanduser().resolve()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    temp_html = None
    try:
        if out_html:
            html_path = write_report_html(result, Path(out_html), **html_kwargs)
            temp_html = None
        else:
            handle = tempfile.NamedTemporaryFile(
                "w", suffix=".html", prefix="labsafe_report_", delete=False, encoding="utf-8"
            )
            handle.write(build_report_html(result, **html_kwargs))
            handle.close()
            html_path = Path(handle.name)
            temp_html = html_path
        payload = generate_pdf(html_path, out_pdf, edge=edge)
        payload["html"] = str(html_path) if not temp_html else ""
        return payload
    finally:
        if temp_html is not None:
            try:
                temp_html.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# 「我的分析记录」索引
# ---------------------------------------------------------------------------


def _default_session_roots(root: Path) -> List[Path]:
    """默认扫描位置：会话报告目录 + fusion 跑批里落盘的 sessions 快照。"""
    roots: List[Path] = [root / "reports" / "sessions"]
    fusion = root / "reports" / "fusion"
    for pattern in ("*/run_artifacts/sessions", "*/*/run_artifacts/sessions",
                    "*/*/*/run_artifacts/sessions"):  # R3-REP-05：去掉重复 pattern
        try:
            roots.extend(sorted(path for path in fusion.glob(pattern) if path.is_dir()))
        except OSError:
            continue
    return [path for path in roots if path.is_dir()]


def _iter_report_files(
    roots: Iterable[Path],
    max_depth: int = 3,
) -> Iterable[Tuple[Path, Path]]:
    """遍历 (session_root, report_json_path)，跳过 frames/tools/crops 等噪音目录。"""
    skip = {"frames", "tools", "crops", "uploads", "downloads", "__pycache__"}
    for session_root in roots:
        session_root = Path(session_root)
        base_depth = len(session_root.parts)
        for dirpath, dirnames, filenames in os.walk(session_root):
            current = Path(dirpath)
            depth = len(current.parts) - base_depth
            dirnames[:] = [name for name in dirnames if name not in skip and depth < max_depth]
            for name in filenames:
                if not name.endswith("_report.json"):
                    continue
                if name.startswith("."):
                    continue
                yield session_root, current / name


def _meta_from_report(
    report_path: Path,
    session_root: Path,
    data: Dict[str, Any],
    root: Path,
) -> Dict[str, Any]:
    sample_id = _text(data.get("sample_id")) or report_path.stem.removesuffix("_report")
    record_id = _record_id(data, report_path)
    labels = load_ux_copy(root).get("names") or {}
    findings, rejected = _select_findings(data)
    counts = _summary_counts(data)
    top = None
    for finding in findings:
        top = finding
        break
    top_risk = top.get("risk_type") if isinstance(top, dict) else None
    try:
        mtime = report_path.stat().st_mtime
    except OSError:
        mtime = 0.0
    generated_at = _text(data.get("generated_at")) or datetime.fromtimestamp(mtime).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    try:
        rel = report_path.resolve().relative_to(root.resolve()).as_posix()
    except (OSError, ValueError):
        rel = report_path.as_posix()
    return {
        "id": record_id,
        "time": generated_at,
        "mtime": mtime,
        "title": sample_id,
        "sample_id": sample_id,
        "summary": (
        f"风险 {counts['effective']} 条（高 {counts['high']}，待复核 {counts['pending_review']}）"
            if counts["total"]
            else "未识别到明确风险"
        ),
        "top_risk": top_risk,
        "top_risk_cn": _risk_cn(top_risk, labels) if top_risk else "无",
        "high_risk": counts["high"],
        "finding_count": counts["effective"],
        "needs_human_review": counts["needs_review"],
        "pending_review": counts["pending_review"],
        "status": STATUS_CN.get(str((top or {}).get("status") or "").lower(), "") if top else "",
        "severity": _severity_cn((top or {}).get("severity")) if top else "—",
        "mode": _text(data.get("mode")),
        "scenario": _text(data.get("scenario")),
        "path": rel,
        "report_path": str(report_path.resolve()),
        "has_md": report_path.with_suffix(".md").is_file(),
        "has_image": resolve_report_image(data, root, report_path) is not None,
    }


def list_analysis_records(
    root: Optional[Path | str] = None,
    *,
    dirs: Optional[Sequence[Path | str]] = None,
    limit: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """扫磁盘上已有分析结果，按时间倒序返回记录索引。

    每条记录：
        id / time / title / summary / top_risk / top_risk_cn / high_risk /
        finding_count / needs_human_review / mode / scenario / path / report_path /
        has_md / has_image

    `dirs` 可以覆盖默认扫描位置（默认：`reports/sessions` + fusion 跑批的
    `run_artifacts/sessions`）。解析失败的文件会被跳过，不影响其它记录。
    """
    root = Path(root or PROJECT_ROOT)
    roots = [Path(item).expanduser() for item in dirs] if dirs else _default_session_roots(root)
    records: List[Dict[str, Any]] = []
    seen_ids: set = set()
    for session_root, report_path in _iter_report_files(roots):
        try:
            data = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        try:
            meta = _meta_from_report(report_path, session_root, data, root)
        except Exception:  # 单条记录坏掉不影响整体列表
            continue
        if meta["id"] in seen_ids:  # 同一份报告在多处快照里出现时只留一条
            continue
        seen_ids.add(meta["id"])
        records.append(meta)
    records.sort(key=lambda item: (item.get("mtime") or 0.0, item.get("time") or ""), reverse=True)
    if limit is not None:
        records = records[: int(limit)]
    return records


def load_analysis_record(
    record_id: str,
    root: Optional[Path | str] = None,
    *,
    dirs: Optional[Sequence[Path | str]] = None,
    allow_path: bool = False,
) -> Dict[str, Any]:
    """按记录 id 读回完整报告，返回 `{"record": 索引项, "report": 原始 JSON}`。

    `record_id` 可以是索引里的 id、报告目录名或 `sample_id`。直接给
    `*_report.json` 路径默认拒绝；本机 CLI 等可信调用方如确需按路径读取，
    必须显式传 ``allow_path=True``，且解析后的路径仍须位于允许的 session
    roots（`dirs`，默认同 `list_analysis_records` 的扫描位置）之内。
    找不到、路径越界或非法时抛 `KeyError`。
    """
    root = Path(root or PROJECT_ROOT)
    wanted = _text(record_id)
    if not wanted:
        raise KeyError("record_id 不能为空")

    try:
        if dirs:
            roots = [Path(item).expanduser().resolve() for item in dirs]
        else:
            roots = [path.resolve() for path in _default_session_roots(root)]
    except (OSError, TypeError, ValueError):
        raise KeyError("找不到分析记录") from None
    roots = [path for path in roots if path.is_dir()]
    if not roots:
        raise KeyError("找不到分析记录")

    def _within_roots(path: Path) -> Optional[Path]:
        """返回包含 path 的允许 root；不在任何 root 下返回 None。"""
        for session_root in roots:
            try:
                path.relative_to(session_root)
                return session_root
            except ValueError:
                continue
        return None

    # 形如路径/文件名的入参默认直接拒绝；不能再由 “文件不存在” 绕过索引边界。
    looks_like_path = (
        "/" in wanted or "\\" in wanted or ":" in wanted
        or ".." in wanted or wanted.lower().endswith(".json")
    )
    if looks_like_path and not allow_path:
        raise KeyError("找不到分析记录")

    candidates: List[Tuple[Path, Path]] = []
    if allow_path:
        try:
            direct = Path(wanted).expanduser()
            resolved_direct = direct.resolve() if direct.is_file() else None
        except (OSError, ValueError):
            resolved_direct = None
        if resolved_direct is not None and resolved_direct.suffix.lower() == ".json":
            owner = _within_roots(resolved_direct)
            if owner is not None:
                candidates.append((owner, resolved_direct))

    if not candidates:
        for found in list_analysis_records(root, dirs=roots):
            if wanted in {found["id"], found["sample_id"], found["title"]}:
                try:
                    path = Path(found["report_path"]).resolve()
                except (OSError, ValueError):
                    break
                owner = _within_roots(path)
                if owner is not None:
                    candidates.append((owner, path))
                break

    for session_root, report_path in candidates:
        if _within_roots(report_path) is None:
            continue
        if not report_path.is_file():
            continue
        try:
            data = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        meta = _meta_from_report(report_path, session_root, data, root)
        return {"record": meta, "report": data}
    raise KeyError("找不到分析记录")


def render_record_pdf(
    record_id: str,
    out_pdf: Path | str,
    *,
    root: Optional[Path | str] = None,
    edge: Optional[str] = None,
    out_html: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """按记录 id 直接出 PDF（CLI 的主要路径）。"""
    root = Path(root or PROJECT_ROOT)
    loaded = load_analysis_record(record_id, root)
    report = loaded["report"]
    report_path = Path(loaded["record"]["report_path"])
    payload = render_report_pdf(
        report,
        out_pdf,
        out_html=out_html,
        edge=edge,
        root=root,
        report_path=report_path,
    )
    payload["record"] = loaded["record"]
    return payload


__all__ = [
    "BOUNDARY_ITEMS",
    "DEFAULT_ADVICE",
    "MODULE_VERSION",
    "REPORT_TITLE",
    "RISK_TYPE_CN",
    "SEVERITY_CN",
    "build_report_html",
    "collect_boxes",
    "find_edge",
    "generate_pdf",
    "image_data_uri",
    "inspect_pdf",
    "list_analysis_records",
    "load_analysis_record",
    "load_ux_copy",
    "render_record_pdf",
    "render_report_pdf",
    "resolve_report_image",
    "write_report_html",
]

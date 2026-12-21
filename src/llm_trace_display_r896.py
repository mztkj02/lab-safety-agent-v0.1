# -*- coding: utf-8 -*-
"""UI4-18 / UX-05 的纯显示口径（与 `ui/index.html` 的 traceLlmStatusText / traceUiConflicts 对齐）。

PDF（`report_pdf_r875.build_report_html`）与测试、回填脚本共用此模块。
这里只做**显示层**归一：不修改 verdict / confidence / findings / 原始 conflicts。
旧报告（没有 llm_status/llm_attempted）只有在 mode == "mock" 等可证实场景下才
保守显示为“未调用真实模型”；api 旧报告没有证据时保持原文，不擅自改写。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

DEMO_STATUS_TEXT = "演示：未调用真实模型，按规则默认等级。"
DEMO_ADVICE_TEXT = "演示：未调用真实模型，保留确定性规则建议。"
FAILED_STATUS_TEXT = "模型调用失败（真实调用异常）。"
INVALID_STATUS_TEXT = "模型返回无法解析（已尝试调用）。"
OK_STATUS_TEXT = "已调用成功。"
ATTEMPTED_TEXT = "已尝试调用模型。"
_FAILURE_TOKEN = "模型调用失败"


def _trace_dict(trace: Any) -> Dict[str, Any]:
    return trace if isinstance(trace, dict) else {}


def _mode_is_mock(report_mode: Optional[str]) -> bool:
    return str(report_mode or "").lower() == "mock"


def trace_should_normalize_as_skipped(trace: Any, report_mode: Optional[str] = None) -> bool:
    """与 UI traceUiConflicts 的 skipped 判定一致（并支持旧 mock 报告保守归一）。"""
    t = _trace_dict(trace)
    if t.get("llm_status") == "skipped_not_enabled":
        return True
    if t.get("llm_attempted") is False:
        return True
    # JS: !t.llm_status && t.llm_attempted === undefined && data.mode === 'mock'
    if not t.get("llm_status") and "llm_attempted" not in t and _mode_is_mock(report_mode):
        return True
    return False


def trace_llm_status_text(trace: Any, report_mode: Optional[str] = None) -> str:
    """把 trace 的状态变成 UI 同款中文（未知/旧 api 无字段返回空串）。"""
    t = _trace_dict(trace)
    status = t.get("llm_status")
    if status == "skipped_not_enabled":
        return DEMO_STATUS_TEXT
    if status == "failed_exception":
        return FAILED_STATUS_TEXT
    if status == "invalid_json":
        return INVALID_STATUS_TEXT
    if status == "ok":
        return OK_STATUS_TEXT
    attempted = t.get("llm_attempted")
    if attempted is True:
        return ATTEMPTED_TEXT
    if attempted is False:
        return DEMO_STATUS_TEXT
    if not status and _mode_is_mock(report_mode):
        return DEMO_STATUS_TEXT
    return ""


def trace_display_conflicts(trace: Any, report_mode: Optional[str] = None) -> List[Any]:
    """返回给界面/PDF 展示的 conflicts（不修改入参、不改原 JSON 里的冲突文本）。"""
    t = _trace_dict(trace)
    conflicts = t.get("conflicts")
    if not isinstance(conflicts, list):
        return []
    skipped = trace_should_normalize_as_skipped(t, report_mode)
    out: List[Any] = []
    for conflict in conflicts:
        if skipped and isinstance(conflict, str) and _FAILURE_TOKEN in conflict:
            conflict = DEMO_ADVICE_TEXT if "处置建议" in conflict else DEMO_STATUS_TEXT
        out.append(conflict)
    return out


def trace_llm_attempted_label(trace: Any, report_mode: Optional[str] = None) -> str:
    """PDF 表里的「真实调用」列：是 / 否 / 未记录。"""
    t = _trace_dict(trace)
    attempted = t.get("llm_attempted")
    if attempted is True:
        return "是"
    if attempted is False:
        return "否"
    if trace_should_normalize_as_skipped(t, report_mode):
        return "否"
    return "未记录"


__all__ = [
    "DEMO_STATUS_TEXT",
    "DEMO_ADVICE_TEXT",
    "FAILED_STATUS_TEXT",
    "INVALID_STATUS_TEXT",
    "OK_STATUS_TEXT",
    "trace_should_normalize_as_skipped",
    "trace_llm_status_text",
    "trace_display_conflicts",
    "trace_llm_attempted_label",
]

# -*- coding: utf-8 -*-
"""LabScope 统一操作审计日志（r906，MVP）。

设计边界（务必如实对外说明）
----------------------------
* 这是 **MVP 通用审计**：POST/PUT/PATCH/DELETE 由 Flask ``after_request`` 兜底记录，
  覆盖成功与失败响应。它**不与业务写同事务**；进程在业务提交后、审计写入前崩溃，
  或业务回滚但 after_request 仍执行时，可能出现漏记 / 多记一条“成功”审计。
  后续若要做到“业务成功与审计同事务提交”，需各业务路由显式调用本模块并把
  审计 INSERT 放进业务 SQLite 事务，不能只靠本文件的 hook。
* 存入独立的 ``reports/audit_r906.sqlite3``（环境变量 ``SAFETY_AUDIT_R906_DB``
  可覆盖）；不碰业务库，业务 retention 不会删到它。
* 审计表**只追加**：除无 UPDATE/DELETE API 外，还有 SQLite trigger 拒绝更新/删除。
* 自动 hook 从不读取请求体 / query / Authorization / Cookie；actor 只取
  ``flask.g.user`` 或 Flask 签名 session；target 只取路由 ``view_args`` 中的
  少量白名单标识。details 走明确白名单 + 长度上限。
* 手工 sink（accounts 模块）在请求内先排队，于 after_request 用真实 HTTP 状态
  落库并跳过自动记录，避免同一请求重复；在请求外则立即落库。

Public API
----------
``AuditLog(path).record(...)`` / ``.recent(after_id=None, limit=100)``
``install_audit_r906(app, project_root) -> AuditLog``
``get_audit_r906(app) -> AuditLog | None``
``audit_sink(event, actor=None, target=None, summary='', status='success', **details)``
``record_auth_event(event, username=None, display_name=None, actor_id=None,
                   result='ok', summary='', status=None, details=None)``
``audit_route_coverage(app)`` / ``audit_known_endpoints()``
"""
from __future__ import annotations

import json
import logging
import math
import os
import random
import re
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

from flask import current_app, g, has_app_context, has_request_context, jsonify, request, session

logger = logging.getLogger("labsafety.audit_r906")

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
DEFAULT_LIMIT = 100
MAX_LIMIT = 200
_MAX_DETAILS_JSON = 1600
_MAX_SUMMARY = 320
_MAX_EVENT = 100
_MAX_TARGET_ID = 200

_DETAIL_WHITELIST = frozenset({
    # API 从 details_json.action 取 action；其余均为少量结构化、无自由的字段。
    "action", "event_id", "alert_id", "correction_id", "profile_id", "template_id",
    "job_id", "record_id", "name", "username", "ip", "role", "enabled", "dry_run",
    "confirm", "days", "count", "deleted_count", "kept_count", "changes",
    "sensitive_changed", "http_status", "reason", "revoked",
})
_SENSITIVE_VALUE_RE = re.compile(
    r"(?i)(password|passwd|passcode|secret|token|cookie|authorization|bearer\s|"
    r"api[\s_-]?key|credential|csrf|session[\s_-]?id|sid=)"
)
_ACTION_RE = re.compile(r"[^a-z0-9_.\-]+")
_UTF8_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    actor_id INTEGER,
    username TEXT,
    display_name TEXT,
    event TEXT NOT NULL,
    method TEXT,
    path TEXT,
    target_type TEXT,
    target_id TEXT,
    summary TEXT NOT NULL,
    status INTEGER,
    result TEXT NOT NULL,
    details_json TEXT,
    ip TEXT,
    request_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_log_ts ON audit_log(ts);
CREATE INDEX IF NOT EXISTS idx_audit_log_event ON audit_log(event);
CREATE INDEX IF NOT EXISTS idx_audit_log_actor ON audit_log(actor_id, id);
CREATE INDEX IF NOT EXISTS idx_audit_log_request ON audit_log(request_id);
CREATE TRIGGER IF NOT EXISTS audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;
CREATE TRIGGER IF NOT EXISTS audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;
"""


def utc_now() -> str:
    """UTC ISO8601（毫秒 + Z），例如 2026-12-24T01:56:03.123Z。"""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _clean_text(value: Any, limit: int, default: str = "") -> str:
    if value is None:
        return default
    try:
        text = str(value)
    except Exception:  # noqa: BLE001
        return default
    text = _UTF8_CTRL_RE.sub(" ", text)
    text = " ".join(text.split())
    if limit and len(text) > limit:
        text = text[:limit]
    return text


def _clean_path(value: Any) -> Optional[str]:
    """只保存 path，不保存 query/fragment；这是日志脱敏的关键边界。"""
    text = _clean_text(value, 600)
    if not text:
        return None
    for sep in ("?", "#"):
        idx = text.find(sep)
        if idx >= 0:
            text = text[:idx]
    return text[:500] or None


def _clean_token(value: Any, limit: int = 40) -> str:
    text = _clean_text(value, limit).lower()
    text = _ACTION_RE.sub("-", text).strip("-._")
    return (text or "other")[:limit]


def _coerce_actor_id(value: Any) -> Optional[int]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        s = value.strip()
        if s and (s.isdigit() or (s.startswith("-") and s[1:].isdigit())):
            try:
                return int(s)
            except ValueError:
                return None
    return None


def _coerce_status(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if 0 <= value <= 999 else None
    if isinstance(value, str) and value.strip().isdigit():
        n = int(value.strip())
        return n if 0 <= n <= 999 else None
    return None


def _normalise_result(result: Any, status: Optional[int] = None) -> str:
    """规范成 'ok' / 'error'（API 的 result 只有这两个值）。"""
    if isinstance(result, bool):
        return "ok" if result else "error"
    if isinstance(result, (int, float)) and not isinstance(result, bool):
        return _result_from_status(int(result))
    text = _clean_text(result, 30).lower()
    if text in {"ok", "success", "succeeded", "successful", "pass", "passed", "allow", "allowed", "true"}:
        return "ok"
    if text in {"error", "fail", "failed", "failure", "deny", "denied", "blocked", "false"}:
        return "error"
    if text.isdigit():
        return _result_from_status(int(text))
    if status is not None:
        return _result_from_status(status)
    return "error" if text else "ok"


def _result_from_status(status: int) -> str:
    return "ok" if 200 <= int(status) < 400 else "error"


def _semantic_result(status_value: Any) -> Optional[str]:
    """accounts sink 的 status='success'/'failure' 或 numeric http status。"""
    if isinstance(status_value, bool):
        return "ok" if status_value else "error"
    if isinstance(status_value, (int, float)):
        return _result_from_status(int(status_value))
    text = _clean_text(status_value, 20).lower()
    if text in {"success", "ok", "succeeded", "successful", "true"}:
        return "ok"
    if text in {"failure", "fail", "failed", "error", "false"}:
        return "error"
    if text.isdigit():
        return _result_from_status(int(text))
    return None


def _actor_from_obj(actor: Any) -> dict:
    """从 dict / 对象里取 actor；只认固定字段，绝不看请求体/headers/query。"""
    out = {"id": None, "username": None, "display_name": None}
    if actor is None:
        return out
    if isinstance(actor, Mapping):
        get = actor.get
    else:
        get = lambda key, default=None: getattr(actor, key, default)  # noqa: E731
    aid = get("id", None)
    if aid is None:
        aid = get("user_id", None)
    if aid is None:
        aid = get("actor_id", None)
    out["id"] = _coerce_actor_id(aid)
    out["username"] = _clean_text(get("username", None), 100) or None
    dn = get("display_name", None)
    if dn is None:
        dn = get("name", None)
    out["display_name"] = _clean_text(dn, 120) or None
    return out


def _current_actor_fields() -> Optional[dict]:
    """actor 只来自 flask.g.user 或 Flask 签名 session（绝不来自请求参数/头）。"""
    fields = _actor_from_obj(getattr(g, "user", None))
    if any(fields.values()):
        return fields
    try:
        sess = session
        for key in ("user", "account", "current_user"):
            val = sess.get(key)
            if isinstance(val, Mapping):
                fields = _actor_from_obj(val)
                if any(fields.values()):
                    return fields
        # 有些登录实现只把 id/username 放在 session 顶层；都是 Flask 签名值。
        aid = sess.get("user_id")
        if aid is None:
            aid = sess.get("account_user_id")
        if aid is None:
            aid = sess.get("actor_id")
        un = sess.get("username")
        dn = sess.get("display_name")
        fields = {
            "id": _coerce_actor_id(aid),
            "username": _clean_text(un, 100) or None,
            "display_name": _clean_text(dn, 120) or None,
        }
        if any(fields.values()):
            return fields
    except Exception:  # noqa: BLE001 - 没有 session 上下文时就是匿名
        pass
    return None


def _detail_value(key: str, value: Any) -> Any:
    """details 白名单值清洗：只允许标量/短字符串列表；不透传嵌套对象。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value if abs(value) <= 10 ** 12 else None
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        limit = 80 if key == "username" else (120 if key == "name" else 160)
        text = _clean_text(value, limit)
        if not text:
            return None
        if key not in {"username", "name"} and _SENSITIVE_VALUE_RE.search(text):
            return None
        return text[:limit]
    if key == "changes":
        return _detail_changes(value)
    # 嵌套 dict / 其它对象一律不入 details_json
    return None


def _detail_scalar(value: Any, limit: int = 80) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int) and abs(value) <= 10 ** 9:
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    if isinstance(value, str):
        text = _clean_text(value, limit)
        return text[:limit] if text else None
    return None


def _detail_changes(value: Any) -> Any:
    """accounts 的 changes：列表或 {字段: {before,after}}；仅白名单业务字段。"""
    if isinstance(value, (list, tuple)):
        out: list = []
        for item in list(value)[:10]:
            if isinstance(item, bool) or (isinstance(item, int) and abs(item) <= 10 ** 9):
                out.append(item)
            elif isinstance(item, str):
                text = _clean_text(item, 80)
                if text and not _SENSITIVE_VALUE_RE.search(text):
                    out.append(text[:80])
        return out or None
    if isinstance(value, Mapping):
        out_dict: dict = {}
        for field in ("enabled", "role", "display_name"):
            if field not in value:
                continue
            raw = value[field]
            if isinstance(raw, Mapping):
                out_dict[field] = {
                    "before": _detail_scalar(raw.get("before")),
                    "after": _detail_scalar(raw.get("after")),
                }
            else:
                scalar = _detail_scalar(raw)
                if scalar is not None:
                    out_dict[field] = scalar
        return out_dict or None
    return None


def _encode_details(details: Any, action: str) -> str:
    safe: dict = {"action": _clean_token(action, 32)}
    if isinstance(details, Mapping):
        for key, value in details.items():
            if not isinstance(key, str) or key == "action" or key not in _DETAIL_WHITELIST:
                continue
            cleaned = _detail_value(key, value)
            if cleaned is None:
                continue
            safe[key] = cleaned
            if len(json.dumps(safe, ensure_ascii=False, separators=(",", ":"))) > _MAX_DETAILS_JSON:
                safe.pop(key, None)
                break
    raw = json.dumps(safe, ensure_ascii=False, separators=(",", ":"))
    if len(raw) > _MAX_DETAILS_JSON:
        raw = json.dumps({"action": safe.get("action", "other")}, ensure_ascii=False, separators=(",", ":"))
    return raw


def _decode_details(raw: Any) -> dict:
    try:
        val = json.loads(raw or "{}")
    except Exception:  # noqa: BLE001
        return {}
    return val if isinstance(val, dict) else {}


# ---------------------------------------------------------------------------
# Route -> event/action/target/summary 映射
# 只依赖 request.endpoint / request.view_args / method；不解析 body、不读 query。
# ---------------------------------------------------------------------------
_STATIC_ROUTE_SPECS: dict[str, dict] = {
    # 风险推演 / 设置
    "api_twin": {"event": "twin_simulate", "action": "simulate", "type": "twin", "summary": "触发风险推演"},
    "api_settings_save": {"event": "settings_save", "action": "save", "type": "settings", "summary": "保存系统设置"},
    "api_settings_clear_api_key": {"event": "settings_clear_api_key", "action": "clear_key", "type": "settings", "summary": "清除 API Key"},
    "api_settings_delete_api_key": {"event": "settings_delete_api_key", "action": "delete_key", "type": "settings", "summary": "删除 API Key"},
    "api_settings_test": {"event": "settings_test", "action": "test", "type": "settings", "summary": "测试模型连接"},
    # 提示词模板
    "api_prompt_templates_save": {"event": "prompt_template_save", "action": "save", "type": "prompt_template", "summary": "保存提示词模板"},
    "api_prompt_templates_delete": {"event": "prompt_template_delete", "action": "delete", "type": "prompt_template", "arg": "template_id", "summary": "删除提示词模板"},
    "api_prompt_templates_copy": {"event": "prompt_template_copy", "action": "copy", "type": "prompt_template", "arg": "template_id", "summary": "复制提示词模板"},
    # 融合数据源（同一函数注册了 PATCH /api/fusion_sources 与 POST /api/fusion_sources/update）
    "api_fusion_sources_update": {"event": "fusion_source_update", "action": "update", "type": "fusion_source", "summary": "修改融合数据源"},
    "api_fusion_sources_toggle": {"event": "fusion_source_toggle", "action": "toggle", "type": "fusion_source", "summary": "切换融合数据源启用状态"},
    "api_fusion_sources_weight": {"event": "fusion_source_weight", "action": "weight", "type": "fusion_source", "summary": "调整融合数据源权重"},
    "api_fusion_sources_rollback": {"event": "fusion_source_rollback", "action": "rollback", "type": "fusion_source", "summary": "回滚融合数据源配置"},
    # 分析 / 告警 / 复核
    "api_analyze": {"event": "analysis_run", "action": "run", "type": "analysis", "summary": "触发风险分析"},
    "api_alert_escalation_ack": {"event": "alert_ack", "action": "ack", "type": "alert", "arg": "alert_id", "summary": "确认升级告警"},
    "api_alert_escalation_resolve": {"event": "alert_resolve", "action": "resolve", "type": "alert", "arg": "alert_id", "summary": "解决升级告警"},
    "api_event_review_undo": {"event": "event_review:undo", "action": "undo", "type": "event", "arg": "event_id", "summary": "撤销事件复核"},
    "api_yolo_correction_create": {"event": "yolo_correction_create", "action": "create", "type": "yolo_correction", "summary": "提交 YOLO 纠错"},
    # 反馈 / 版本
    "api_feedback": {"event": "feedback_submit", "action": "submit", "type": "feedback", "summary": "提交人工纠错反馈"},
    "api_promote": {"event": "version_promote", "action": "promote", "type": "version", "summary": "晋升模型版本"},
    "api_rollback": {"event": "version_rollback", "action": "rollback", "type": "version", "summary": "回滚模型版本"},
    # 库存
    "api_inventory_add": {"event": "inventory_add", "action": "add", "type": "inventory", "summary": "新增或更新库存"},
    "api_inventory_remove": {"event": "inventory_remove", "action": "remove", "type": "inventory", "arg": "name", "summary": "删除库存项"},
    # 模型资产 / 配置（profiles）
    "api_profiles_add": {"event": "profile_create", "action": "create", "type": "model_profile", "summary": "新增模型配置"},
    "api_profiles_update": {"event": "profile_update", "action": "update", "type": "model_profile", "arg": "profile_id", "summary": "更新模型配置"},
    "api_profiles_tasks": {"event": "profile_tasks_update", "action": "update_tasks", "type": "model_profile", "arg": "profile_id", "summary": "更新模型任务分配"},
    "api_profiles_delete": {"event": "profile_delete", "action": "delete", "type": "model_profile", "arg": "profile_id", "summary": "删除模型配置"},
    "api_profiles_test": {"event": "profile_test", "action": "test", "type": "model_profile", "arg": "profile_id", "summary": "测试模型配置"},
    "api_profiles_activate": {"event": "profile_activate", "action": "activate", "type": "model_profile", "arg": "profile_id", "summary": "启用模型配置"},
    # 偏好 / 反馈调优
    "api_preferences_save": {"event": "preferences_save", "action": "save", "type": "preferences", "summary": "保存偏好设置"},
    "api_preferences_reset": {"event": "preferences_reset", "action": "reset", "type": "preferences", "summary": "重置偏好设置"},
    "api_feedback_tuning_draft": {"event": "feedback_tuning_draft", "action": "draft", "type": "feedback_tuning", "summary": "生成反馈调优草稿"},
    # 基准测试 / 视频 / 流
    "api_benchmark_run": {"event": "benchmark_run", "action": "run", "type": "benchmark", "summary": "触发基准测试"},
    "api_video_analyze": {"event": "video_analyze", "action": "analyze", "type": "video", "summary": "提交视频分析任务"},
    "api_video_job_stop": {"event": "video_job_stop", "action": "stop", "type": "video_job", "arg": "job_id", "summary": "停止视频分析任务"},
    "api_stream_probe": {"event": "stream_probe", "action": "probe", "type": "stream", "summary": "探测视频流"},
    "api_stream_snapshot": {"event": "stream_snapshot", "action": "snapshot", "type": "stream", "summary": "抓取视频流快照"},
    "api_stream_start": {"event": "stream_start", "action": "start", "type": "stream", "summary": "启动视频流分析"},
    "api_stream_job_stop": {"event": "stream_job_stop", "action": "stop", "type": "stream_job", "arg": "job_id", "summary": "停止视频流分析"},
    # retention
    "api_retention_preview": {"event": "retention_preview", "action": "preview", "type": "retention", "summary": "预览数据清理"},
    "api_retention_run": {"event": "retention_run", "action": "run", "type": "retention", "summary": "执行数据清理"},
    # r904 旧单密钥远程访问（与 accounts 不会同时打开）
    "remote_login_submit": {"event": "remote_login", "action": "login", "type": "remote_access", "summary": "远程访问登录"},
    "remote_logout": {"event": "remote_logout", "action": "logout", "type": "remote_access", "summary": "退出远程访问"},
    # r905 本机远程访问开关
    "remote_access_control_enable": {"event": "remote_access_enable", "action": "enable", "type": "remote_access", "summary": "启用远程访问"},
    "remote_access_control_disable": {"event": "remote_access_disable", "action": "disable", "type": "remote_access", "summary": "停用远程访问"},
    "remote_access_control_rotate": {"event": "remote_access_rotate", "action": "rotate", "type": "remote_access", "summary": "轮换远程访问密钥"},
    "remote_access_control_channel": {"event": "remote_access_channel", "action": "channel", "type": "remote_access", "summary": "切换远程访问公网通道"},
    # accounts_r906 的写路由：正常会走 accounts 自己的 sink（本模块跳过自动，避免重复）；
    # 若 sink 未注册/漏发，这些映射仍能给出中文事件，不让账号写操作变成 write_request。
    "accounts_r906_login_submit": {"event": "account_login", "action": "login", "type": "account", "summary": "账号登录请求"},
    "accounts_r906_setup_submit": {"event": "account_setup", "action": "setup", "type": "account", "summary": "首次设置 OP 账号"},
    "accounts_r906_logout": {"event": "account_logout", "action": "logout", "type": "account", "summary": "退出登录"},
    "accounts_r906_change_password": {"event": "account_change_password", "action": "change_password", "type": "account", "summary": "修改账号密码"},
    "accounts_r906_accounts_create": {"event": "account_create", "action": "create", "type": "account", "summary": "创建账号"},
    "accounts_r906_accounts_patch": {"event": "account_update", "action": "update", "type": "account", "arg": "user_id", "summary": "修改账号"},
    "accounts_r906_accounts_reset_password": {"event": "account_reset_password", "action": "reset_password", "type": "account", "arg": "user_id", "summary": "重置账号密码"},
    "accounts_r906_accounts_force_logout": {"event": "account_force_logout", "action": "force_logout", "type": "account", "arg": "user_id", "summary": "强制下线账号"},
}

_REVIEW_SUMMARIES = {
    "confirm": "确认事件复核",
    "reject": "驳回事件复核",
    "change-type": "改判事件风险类型",
    "change-types": "改判事件风险类型",
    "note": "添加事件复核备注",
    "resolve": "记录事件处置结果",
    "undo": "撤销事件复核",
}
_YOLO_SUMMARIES = {"approve": "批准 YOLO 纠错", "reject": "驳回 YOLO 纠错"}

# accounts_r906 的 sink 事件名统一成 account_*（与 lead 约定一致）；summary 仍用
# accounts 传入的中文摘要（没有时用下面的兜底）。
_ACCOUNT_EVENT_ALIASES = {
    "login_success": "account_login",
    "login_failed": "account_login_failed",
    "logout": "account_logout",
    "account_created": "account_create",
    "account_updated": "account_update",
    "account_password_reset": "account_reset_password",
    "account_password_changed": "account_change_password",
}
_AUTH_SUMMARIES = {
    "account_setup": "首次设置创建 OP（群主）",
    "account_login": "账号登录成功",
    "account_login_failed": "账号登录失败",
    "account_logout": "退出登录",
    "account_create": "创建账号",
    "account_update": "修改账号",
    "account_reset_password": "重置账号密码",
    "account_change_password": "修改账号密码",
    "remote_login": "远程访问登录",
    "remote_logout": "退出远程访问",
}
_ACCOUNT_ACTIONS = {
    "account_login": "login",
    "account_login_failed": "login",
    "account_logout": "logout",
    "account_create": "create",
    "account_update": "update",
    "account_reset_password": "reset_password",
    "account_force_logout": "force_logout",
    "account_setup": "setup",
    "account_change_password": "change_password",
}


def _normalise_event(event: Any) -> str:
    text = _clean_text(event, _MAX_EVENT)
    if not text:
        return "write_request"
    return _ACCOUNT_EVENT_ALIASES.get(text, text)


def _derive_action(event: str) -> str:
    if ":" in event:
        return _clean_token(event.rsplit(":", 1)[1], 32)
    if event in _ACCOUNT_ACTIONS:
        return _ACCOUNT_ACTIONS[event]
    return _clean_token(event, 32)


def _summary_with_target(summary: str, target_id: Optional[str]) -> str:
    if target_id:
        return _clean_text(f"{summary}（{target_id}）", _MAX_SUMMARY)
    return _clean_text(summary, _MAX_SUMMARY)


def _classify_request(req=None) -> dict:
    """把当前 Flask 请求归成一条审计规格。**不读 body / query / headers**。"""
    req = req or request
    endpoint = str(getattr(req, "endpoint", None) or "")
    view_args = getattr(req, "view_args", None) or {}
    method = str(getattr(req, "method", "POST") or "POST").upper()
    path = _clean_path(getattr(req, "path", "/")) or "/"

    if endpoint == "api_event_review":
        raw_action = view_args.get("action") or "confirm"
        action = _clean_token(raw_action, 32)
        target_id = _clean_text(view_args.get("event_id", ""), _MAX_TARGET_ID) or None
        summary = _REVIEW_SUMMARIES.get(action, f"复核事件（{action}）")
        return {
            "event": f"event_review:{action}", "action": action, "type": "event",
            "id": target_id, "summary": _summary_with_target(summary, target_id),
        }
    if endpoint == "api_yolo_correction_review":
        action = _clean_token(view_args.get("action") or "review", 32)
        target_id = _clean_text(view_args.get("correction_id", ""), _MAX_TARGET_ID) or None
        summary = _YOLO_SUMMARIES.get(action, f"YOLO 纠错复核（{action}）")
        return {
            "event": f"yolo_correction:{action}", "action": action, "type": "yolo_correction",
            "id": target_id, "summary": _summary_with_target(summary, target_id),
        }
    spec = _STATIC_ROUTE_SPECS.get(endpoint)
    if spec:
        arg = spec.get("arg")
        target_id = None
        if arg:
            target_id = _clean_text(view_args.get(arg, ""), _MAX_TARGET_ID) or None
        return {
            "event": spec["event"], "action": spec["action"], "type": spec["type"],
            "id": target_id, "summary": _summary_with_target(spec["summary"], target_id),
        }
    # 未登记写路由 fallback：仍然记录，但绝不能因此不记录。
    return {
        "event": "write_request", "action": _clean_token(method.lower(), 32), "type": None,
        "id": None, "summary": _clean_text(f"未登记写操作：{method} {path}", _MAX_SUMMARY),
    }


def _target_label(target_type: Optional[str], target_id: Optional[str], path: Optional[str] = None) -> str:
    labels = {
        "event": "事件", "alert": "告警", "yolo_correction": "YOLO 纠错",
        "settings": "系统设置", "prompt_template": "提示词模板", "fusion_source": "融合数据源",
        "model_profile": "模型配置", "inventory": "库存项", "preferences": "偏好设置",
        "retention": "数据清理", "video": "视频", "video_job": "视频任务", "stream": "视频流",
        "stream_job": "流任务", "benchmark": "基准测试", "analysis": "风险分析",
        "feedback": "反馈", "version": "模型版本", "remote_access": "远程访问",
        "account": "账号", "twin": "风险推演", "feedback_tuning": "反馈调优",
    }
    label = labels.get(target_type or "", target_type or "")
    if target_id:
        return f"{label} {target_id}".strip()
    if label:
        return label
    return path or "—"


class AuditLog:
    """独立 SQLite 审计日志；每次操作新建连接并 close；写操作进程内加锁 + SQLite busy 重试。"""

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        try:
            self.busy_timeout_ms = max(500, int(os.getenv("SAFETY_AUDIT_R906_BUSY_TIMEOUT_MS", "8000") or 8000))
        except ValueError:
            self.busy_timeout_ms = 8000
        self._retry_seconds = max(2.0, self.busy_timeout_ms / 1000.0 + 2.0)
        self._init_schema()

    # -- connection / init / retry ------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self.path), timeout=self.busy_timeout_ms / 1000.0, isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        try:
            conn.execute(f"PRAGMA busy_timeout={int(self.busy_timeout_ms)}")
            conn.execute("PRAGMA synchronous=NORMAL")
        except Exception:
            conn.close()
            raise
        return conn

    def _init_schema(self) -> None:
        key = str(self.path.resolve())
        with _INIT_GUARD:
            lock = _INIT_LOCKS.setdefault(key, threading.Lock())
        deadline = time.monotonic() + self._retry_seconds
        attempt = 0
        with lock:
            while True:
                conn = None
                try:
                    conn = self._connect()
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.executescript(_SCHEMA_SQL)
                    return
                except sqlite3.OperationalError as exc:
                    if not _is_busy(exc) or time.monotonic() >= deadline:
                        raise
                    time.sleep(min(0.01 * (2 ** min(attempt, 6)), 0.2) + random.random() * 0.01)
                    attempt += 1
                finally:
                    if conn is not None:
                        conn.close()

    def _with_retry(self, fn):
        deadline = time.monotonic() + self._retry_seconds
        attempt = 0
        while True:
            try:
                return fn()
            except sqlite3.OperationalError as exc:
                if not _is_busy(exc) or time.monotonic() >= deadline:
                    raise
                time.sleep(min(0.005 * (2 ** min(attempt, 6)), 0.2) + random.random() * 0.01)
                attempt += 1

    def _write_conn(self, fn):
        with self._lock:
            conn = self._connect()
            try:
                return fn(conn)
            finally:
                conn.close()

    # -- write --------------------------------------------------------------------
    def record(
        self, event: Any, summary: Any = "", *, action: Any = None,
        actor_id: Any = None, username: Any = None, display_name: Any = None,
        method: Any = None, path: Any = None, target_type: Any = None, target_id: Any = None,
        status: Any = None, result: Any = "ok", details: Any = None,
        ip: Any = None, request_id: Any = None, ts: Any = None,
    ) -> int:
        """追加一条审计，返回 id。**故意没有 update/delete 方法。**

        ``details`` 只接受白名单键（见 _DETAIL_WHITELIST）、标量/短列表、总长上限；
        超出白名单（password/api_key/cookie/body…）的键值一律静默丢弃。
        ``action`` 存入 ``details_json.action``，API 读取时还原到条目顶层 action。
        """
        event_s = _normalise_event(event)
        summary_s = _clean_text(summary, _MAX_SUMMARY) or event_s
        action_s = _clean_token(action, 32) if action else _derive_action(event_s)
        details_json = _encode_details(details, action_s)
        actor_id_i = _coerce_actor_id(actor_id)
        username_s = _clean_text(username, 100) or None
        display_s = _clean_text(display_name, 120) or None
        method_s = _clean_text(method, 16).upper() or None
        path_s = _clean_path(path)
        target_type_s = _clean_text(target_type, 60) or None
        target_id_s = _clean_text(target_id, _MAX_TARGET_ID) or None
        status_i = _coerce_status(status)
        result_s = _normalise_result(result, status_i)
        ip_s = _clean_text(ip, 64) or None
        request_id_s = _clean_text(request_id, 64) or None
        ts_s = _clean_text(ts, 40) or utc_now()
        params = (
            ts_s, actor_id_i, username_s, display_s, event_s, method_s, path_s,
            target_type_s, target_id_s, summary_s, status_i, result_s, details_json,
            ip_s, request_id_s,
        )

        def op():
            def run(conn: sqlite3.Connection):
                cur = conn.execute(
                    "INSERT INTO audit_log (ts, actor_id, username, display_name, event, method, path, "
                    "target_type, target_id, summary, status, result, details_json, ip, request_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    params,
                )
                return int(cur.lastrowid)
            return self._write_conn(run)

        return self._with_retry(op)

    # -- read ---------------------------------------------------------------------
    def recent_page(self, after_id: Optional[int] = None, limit: int = DEFAULT_LIMIT) -> dict:
        """分页查询（读操作绝不写审计）。

        无 after：取最近 limit 条并按 id 升序返回（items 可直接 append）。
        有 after：取 id>after 的升序最多 limit 条。返回 has_more/has_gap 让 UI
        知道“满页且仍有更新”时不要直接跳到 latest_id，而要继续追 items 末条 id。
        """
        limit_i = _coerce_limit(limit)
        after_i = None if after_id is None else _coerce_after_id(after_id)

        def read(conn: sqlite3.Connection):
            conn.execute("BEGIN")
            try:
                latest = int(conn.execute("SELECT COALESCE(MAX(id), 0) FROM audit_log").fetchone()[0])
                if after_i is None:
                    rows = conn.execute(
                        "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit_i,)
                    ).fetchall()
                    rows = list(reversed(rows))
                    has_more = False
                    has_older = False
                    if rows:
                        has_older = conn.execute(
                            "SELECT 1 FROM audit_log WHERE id < ? LIMIT 1", (int(rows[0]["id"]),)
                        ).fetchone() is not None
                else:
                    rows = conn.execute(
                        "SELECT * FROM audit_log WHERE id > ? ORDER BY id ASC LIMIT ?",
                        (after_i, limit_i),
                    ).fetchall()
                    has_more = bool(rows) and len(rows) == limit_i and int(rows[-1]["id"]) < latest
                    has_older = False
            finally:
                try:
                    conn.execute("COMMIT")
                except Exception:  # noqa: BLE001
                    pass
            return rows, latest, has_more, has_older

        def op():
            with self._lock:
                conn = self._connect()
                try:
                    return read(conn)
                finally:
                    conn.close()

        rows, latest, has_more, has_older = self._with_retry(op)
        return {
            "items": [self._row_to_item(r) for r in rows],
            "latest_id": latest,
            "has_more": bool(has_more),
            "has_gap": bool(has_more),
            "has_older": bool(has_older),
            "limit": limit_i,
            "after": after_i,
        }

    def recent(self, after_id: Optional[int] = None, limit: int = DEFAULT_LIMIT) -> list[dict]:
        """安全 dict 列表：details 从 API 省略，action 从 details_json.action 还原。"""
        return self.recent_page(after_id=after_id, limit=limit)["items"]

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> dict:
        details = _decode_details(row["details_json"])
        action = details.get("action") if isinstance(details.get("action"), str) and details.get("action") else _derive_action(row["event"])
        target_type = row["target_type"]
        target_id = row["target_id"]
        return {
            "id": int(row["id"]),
            "ts": row["ts"],
            "actor": {
                "id": row["actor_id"],
                "username": row["username"],
                "display_name": row["display_name"],
            },
            "event": row["event"],
            "action": action,
            "summary": row["summary"],
            "target": {
                "type": target_type,
                "id": target_id,
                "label": _target_label(target_type, target_id, row["path"]),
            },
            "result": row["result"],
            "status": row["status"],
            "method": row["method"],
            "path": row["path"],
            "request_id": row["request_id"],
        }


def _is_busy(exc: BaseException) -> bool:
    code = getattr(exc, "sqlite_errorcode", None)
    try:
        if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            return True
    except Exception:  # noqa: BLE001
        pass
    msg = str(exc).lower()
    return "locked" in msg or "busy" in msg


_INIT_GUARD = threading.Lock()
_INIT_LOCKS: dict[str, threading.Lock] = {}


def _coerce_limit(limit: Any) -> int:
    try:
        n = int(limit)
    except (TypeError, ValueError):
        n = DEFAULT_LIMIT
    if n < 1:
        n = 1
    return min(n, MAX_LIMIT)


def _coerce_after_id(after_id: Any) -> int:
    if isinstance(after_id, bool):
        raise ValueError("after 必须是非负整数")
    if isinstance(after_id, int) and after_id >= 0:
        return after_id
    if isinstance(after_id, str) and after_id.strip().isdigit():
        return int(after_id.strip())
    raise ValueError("after 必须是非负整数")


# ---------------------------------------------------------------------------
# 安装 / hook
# ---------------------------------------------------------------------------
_LAST_LOG: Optional[AuditLog] = None
_PENDING_KEY = "_audit_r906_manual_pending"
_DONE_KEY = "_audit_r906_auto_done"
_RID_KEY = "_audit_r906_request_id"


def _ensure_request_id() -> str:
    rid = getattr(g, _RID_KEY, None)
    if not rid:
        rid = uuid.uuid4().hex
        setattr(g, _RID_KEY, rid)
    return str(rid)


def _pending_bucket() -> list:
    bucket = getattr(g, _PENDING_KEY, None)
    if not isinstance(bucket, list):
        bucket = []
        setattr(g, _PENDING_KEY, bucket)
    return bucket


def _pending_username_fallback(details: Mapping) -> Optional[str]:
    raw = details.get("username") if isinstance(details, Mapping) else None
    if isinstance(raw, str):
        return _clean_text(raw, 100) or None
    return None


def _queue_or_write_manual(
    log: AuditLog, *, event: str, actor: Any, target: Any, summary: str,
    status: Any, semantic: Optional[str], numeric_status: Optional[int],
    details: Any, allow_current_actor: bool = True,
) -> Optional[int]:
    """手动事件：请求内排队等 after_request 用真实 HTTP 状态落一条；请求外立即落。"""
    event_s = _normalise_event(event)
    actor_fields = _actor_from_obj(actor)
    if allow_current_actor and not any(actor_fields.values()):
        cur = _current_actor_fields()
        if cur:
            actor_fields = cur
    ttype = tid = None
    if isinstance(target, Mapping):
        ttype = _clean_text(target.get("type"), 60) or None
        tid = _clean_text(target.get("id"), _MAX_TARGET_ID) or None
        if ttype is None and tid is not None and event_s.startswith("account_"):
            ttype = "account"
    if isinstance(target, str) and target:
        tid = _clean_text(target, _MAX_TARGET_ID) or None
    summary_s = _clean_text(summary, _MAX_SUMMARY) or _clean_text(_AUTH_SUMMARIES.get(event_s, event_s), _MAX_SUMMARY)
    details_safe = details if isinstance(details, Mapping) else {}
    username_s = actor_fields["username"] or _pending_username_fallback(details_safe)
    display_s = actor_fields["display_name"]
    action_s = _clean_token(details_safe.get("action"), 32) if isinstance(details_safe.get("action"), str) else _derive_action(event_s)
    safe_details = {
        k: v for k, v in details_safe.items()
        if isinstance(k, str) and k in _DETAIL_WHITELIST and k != "action"
    }

    if has_request_context():
        rid = _ensure_request_id()
        actual_path = _clean_path(request.path)
        method = str(request.method or "").upper() or None
        # accounts 的 _client_ip 只在直连回环时才采用 CF/XFF，可信度比裸 remote_addr
        # 更贴近隧道后的真实来源；我们只使用它显式提供的 details.ip（非请求头直读）。
        ip = _clean_text(details_safe.get("ip"), 64) or _clean_text(request.remote_addr, 64) or None
        # 排队；同一请求里同一 (event,target,summary) 的重复 sink 调用去重。
        key = (event_s, ttype, tid, summary_s)
        bucket = _pending_bucket()
        if not any(tuple(e.get("_dedupe", ())) == key for e in bucket):
            bucket.append({
                "_dedupe": key, "event": event_s, "summary": summary_s, "action": action_s,
                "actor_id": actor_fields["id"], "username": username_s,
                "display_name": display_s, "target_type": ttype, "target_id": tid,
                "details": safe_details, "method": method, "path": actual_path,
                "ip": ip, "request_id": rid, "semantic": semantic,
                "numeric_status": numeric_status,
            })
        return None

    return log.record(
        event_s, summary_s, action=action_s, actor_id=actor_fields["id"], username=username_s,
        display_name=display_s, method=None, path=None, target_type=ttype, target_id=tid,
        status=numeric_status, result=semantic if semantic is not None else "ok",
        details=safe_details, ip=_clean_text(details_safe.get("ip"), 64) or None,
        request_id=None,
    )


def _flush_pending(log: AuditLog, bucket: list, http_status: int) -> None:
    for ent in bucket:
        status_i = ent.get("numeric_status")
        if not isinstance(status_i, int):
            status_i = http_status
        semantic = ent.get("semantic")
        result = "error" if (semantic == "error" or status_i >= 400) else "ok"
        log.record(
            ent["event"], ent["summary"], action=ent["action"], actor_id=ent["actor_id"],
            username=ent["username"], display_name=ent["display_name"],
            method=ent["method"], path=ent["path"], target_type=ent["target_type"],
            target_id=ent["target_id"], status=status_i, result=result,
            details=ent.get("details"), ip=ent.get("ip"), request_id=ent.get("request_id"),
        )


def _write_auto(log: AuditLog, spec: dict, status_i: int) -> int:
    actor = _current_actor_fields() or {"id": None, "username": None, "display_name": None}
    result = _result_from_status(status_i) if status_i else "error"
    return log.record(
        spec["event"], spec["summary"], action=spec["action"], actor_id=actor.get("id"),
        username=actor.get("username"), display_name=actor.get("display_name"),
        method=str(request.method or "").upper() or None, path=_clean_path(request.path),
        target_type=spec.get("type"), target_id=spec.get("id"), status=status_i or 500,
        result=result, details=None, ip=_clean_text(request.remote_addr, 64) or None,
        request_id=_ensure_request_id(),
    )


def _after_request(log: AuditLog, response):
    """先 flush 手工 sink（真实 HTTP 状态），否则对写请求自动记一条；GET 不自动记。"""
    try:
        if not has_request_context():
            return response
        status_i = int(getattr(response, "status_code", 0) or 0)
        bucket = getattr(g, _PENDING_KEY, None)
        if isinstance(bucket, list) and bucket:
            try:
                _flush_pending(log, list(bucket), status_i)
            except Exception:  # noqa: BLE001
                logger.exception("r906 audit: flush manual sink failed")
            setattr(g, _PENDING_KEY, [])
            setattr(g, _DONE_KEY, True)
            return response
        if getattr(g, _DONE_KEY, False):
            return response
        if str(request.method or "").upper() not in WRITE_METHODS:
            return response
        # r906 安全复核：未登录请求（accounts gate 401/403）不得写自动审计。
        # 否则匿名 POST 任意路径即可无上限灌满 audit_log，并冲掉真实记录。
        # 登录失败/限流等账号事件走上面的手工 sink（已先 flush，不丢）。
        if not getattr(g, "user", None):
            setattr(g, _DONE_KEY, True)
            return response
        spec = _classify_request(request)
        try:
            _write_auto(log, spec, status_i)
        except Exception:  # noqa: BLE001
            logger.exception("r906 audit: auto record failed")
        else:
            setattr(g, _DONE_KEY, True)
        return response
    except Exception:  # noqa: BLE001 - 审计失败绝不能改写业务响应
        logger.exception("r906 audit: after_request hook failed")
        return response


def _teardown(log: AuditLog, exc):
    """未捕获异常 / testing 下 after_request 未执行的兜底；已记录则绝不重复。"""
    try:
        if exc is None or not has_request_context():
            return
        if getattr(g, _DONE_KEY, False):
            return
        status_i = 500
        bucket = getattr(g, _PENDING_KEY, None)
        if isinstance(bucket, list) and bucket:
            _flush_pending(log, list(bucket), status_i)
            setattr(g, _PENDING_KEY, [])
        elif str(request.method or "").upper() in WRITE_METHODS and getattr(g, "user", None):
            spec = _classify_request(request)
            _write_auto(log, spec, status_i)
        setattr(g, _DONE_KEY, True)
    except Exception:  # noqa: BLE001
        logger.exception("r906 audit: teardown fallback failed")


def resolve_audit_db_path(project_root: Any) -> Path:
    env = os.getenv("SAFETY_AUDIT_R906_DB", "").strip()
    if env:
        return Path(env).expanduser()
    return Path(project_root) / "reports" / "audit_r906.sqlite3"


def get_audit_r906(app: Any) -> Optional[AuditLog]:
    try:
        log = app.extensions.get("audit_r906")
    except Exception:  # noqa: BLE001
        return None
    return log if isinstance(log, AuditLog) else None


def _log_for_sink() -> Optional[AuditLog]:
    try:
        if has_app_context():
            app = current_app._get_current_object()  # noqa: SLF001
            log = get_audit_r906(app)
            if log is not None:
                return log
    except Exception:  # noqa: BLE001
        pass
    return _LAST_LOG


def audit_sink(
    event: Any, actor: Any = None, target: Any = None, summary: Any = "", status: Any = "success",
    **details: Any,
) -> Optional[int]:
    """accounts_r906 / 其它模块的通用审计 sink 入口（可传给 ``register_audit_sink``）。

    * 请求内：排队，由 after_request 用真实 HTTP status 落库，并抑制自动 hook 重复。
    * 请求外：立即落库（status='success'→result ok；'failure'→result error）。
    * 返回：请求外为 row id；请求内为 None（id 在响应结束后才产生）。
    * details 仅白名单字段（ip/username/changes/...）进入 DB；其余丢弃。
    """
    log = _log_for_sink()
    if log is None:
        logger.debug("r906 audit sink called before install; dropped event=%s", event)
        return None
    try:
        semantic = _semantic_result(status)
        numeric_status = None
        if isinstance(status, (int, float)) and not isinstance(status, bool):
            numeric_status = _coerce_status(int(status))
        elif isinstance(status, str) and status.strip().isdigit():
            numeric_status = _coerce_status(status.strip())
        return _queue_or_write_manual(
            log, event=event, actor=actor, target=target, summary=summary, status=status,
            semantic=semantic, numeric_status=numeric_status, details=details,
            allow_current_actor=False,  # accounts 显式传 actor=None 就是匿名（失败登录）
        )
    except Exception:  # noqa: BLE001 - sink 绝不允许把业务/登录打断
        logger.exception("r906 audit sink failed for event=%s", event)
        return None


def record_auth_event(
    event: Any, username: Any = None, display_name: Any = None, actor_id: Any = None,
    result: Any = "ok", summary: Any = "", status: Any = None, details: Any = None,
) -> Optional[int]:
    """accounts 可直接调用的登录/账号事件快捷 sink。

    请求内排队，由 after_request 用真实 HTTP status 落库；请求外立即落库。
    注意：result='ok' 默认只用于非请求上下文；请求内最终以实际响应状态为准。
    """
    log = _log_for_sink()
    if log is None:
        logger.debug("r906 audit record_auth_event before install; dropped event=%s", event)
        return None
    try:
        actor = None
        if any(v is not None for v in (username, display_name, actor_id)):
            actor = {"id": actor_id, "username": username, "display_name": display_name}
        semantic = _normalise_result(result) if result is not None else "ok"
        numeric_status = _coerce_status(status)
        merged_details = dict(details) if isinstance(details, Mapping) else {}
        if username and "username" not in merged_details:
            merged_details["username"] = username
        return _queue_or_write_manual(
            log, event=event, actor=actor, target={"type": "account", "id": str(actor_id) if actor_id is not None else (username or None)},
            summary=summary, status=result, semantic=semantic, numeric_status=numeric_status,
            details=merged_details, allow_current_actor=True,
        )
    except Exception:  # noqa: BLE001 - 审计失败不能伤登录/账号操作
        logger.exception("r906 audit record_auth_event failed for event=%s", event)
        return None


def _try_register_accounts_sink() -> bool:
    """若 accounts_r906 已存在，把本模块的 sink 注册给它（失败不伤安装）。"""
    try:
        import accounts_r906  # type: ignore  # noqa: PLC0415
        registrar = getattr(accounts_r906, "register_audit_sink", None) or getattr(accounts_r906, "set_audit_sink", None)
        if callable(registrar):
            registrar(audit_sink)
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def install_audit_r906(app: Any, project_root: Any) -> AuditLog:
    """安装审计：SQLite + after_request 自动记录 + teardown 兜底 + GET /api/audit/recent。

    可重复调用（幂等）：已安装则返回同一个 AuditLog，不会重复注册 hook/路由。
    必须在 accounts gate 之后/之外？before_request gate 的顺序由注册顺序决定；本模块
    不注册 before_request。路由内也会对无 g.user/session 用户返回 401 作为兜底。
    accounts sink 若尚未加载，可稍后由账户模块安装时 ``register_audit_sink(audit_r906.audit_sink)``。
    """
    existing = get_audit_r906(app)
    if existing is not None:
        return existing
    log = AuditLog(resolve_audit_db_path(project_root))
    app.extensions["audit_r906"] = log
    global _LAST_LOG
    _LAST_LOG = log

    def after_hook(response):
        return _after_request(log, response)

    def teardown_hook(exc=None):
        _teardown(log, exc)

    app.after_request(after_hook)
    app.teardown_request(teardown_hook)

    @app.get("/api/audit/recent")
    def api_audit_recent_r906():
        # accounts gate 是第一道；若未安装/未拦截，这里也拒绝匿名读取。
        if _current_actor_fields() is None:
            return jsonify({
                "ok": False, "error": "需要登录后查看审计日志",
                "error_code": "account_auth_required", "login_url": "/login",
            }), 401
        raw_after = request.args.get("after")
        try:
            after = None if raw_after in (None, "") else _coerce_after_id(raw_after)
        except ValueError:
            return jsonify({"ok": False, "error": "after 必须是非负整数"}), 400
        raw_limit = request.args.get("limit")
        if raw_limit is None or raw_limit == "":
            limit = DEFAULT_LIMIT
        else:
            try:
                limit = int(raw_limit)
            except (TypeError, ValueError):
                return jsonify({"ok": False, "error": "limit 必须是 1–200 的整数"}), 400
            if limit < 1:
                return jsonify({"ok": False, "error": "limit 必须是 1–200 的整数"}), 400
            limit = min(limit, MAX_LIMIT)
        page = log.recent_page(after_id=after, limit=limit)
        return jsonify({"ok": True, **page})

    # 如果 accounts_r906 已经加载，顺手注册 sink；否则它在 install 时也能拿到 audit_sink。
    _try_register_accounts_sink()
    return log


def audit_known_endpoints() -> frozenset:
    """所有有专门中文 label/target 映射的 endpoint（动态 event_review 等也算）。"""
    return frozenset(_STATIC_ROUTE_SPECS) | frozenset({
        "api_event_review", "api_yolo_correction_review",
    })


def audit_route_coverage(app: Any) -> dict:
    """真实 app.url_map 的写路由覆盖率（给启动报告/测试用）。"""
    covered: list[dict] = []
    unmapped: list[dict] = []
    read_rules = 0
    for rule in app.url_map.iter_rules():
        methods = sorted((set(rule.methods or set()) & WRITE_METHODS))
        if not methods:
            read_rules += 1
            continue
        row = {"endpoint": rule.endpoint, "rule": rule.rule, "methods": methods}
        if rule.endpoint in audit_known_endpoints():
            covered.append(row)
        else:
            unmapped.append(row)
    covered.sort(key=lambda x: (x["endpoint"], x["rule"]))
    unmapped.sort(key=lambda x: (x["endpoint"], x["rule"]))
    return {
        "covered": covered, "unmapped": unmapped, "read_rules": read_rules,
        "write_rule_count": len(covered) + len(unmapped),
    }


__all__ = [
    "AuditLog", "WRITE_METHODS", "DEFAULT_LIMIT", "MAX_LIMIT",
    "install_audit_r906", "get_audit_r906", "resolve_audit_db_path",
    "audit_sink", "record_auth_event", "audit_route_coverage", "audit_known_endpoints",
    "utc_now",
]

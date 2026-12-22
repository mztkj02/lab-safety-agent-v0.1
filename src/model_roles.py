"""模型角色注册表、独立性校验与调用预算治理（默认 off，不接主流程）。

本模块只提供纯数据、纯函数与内存账本：

- 不发起任何网络请求，不导入 ``llm`` / ``pipeline`` / ``agents``；
- 不读取、不落盘、不回显任何明文凭据；``credential_ref`` 只是引用名；
- 不修改传入的 strategy；缺失/错误配置一律 fail-closed 为 disabled；
- 当前默认策略 ``configs/strategy_current.json`` 没有 ``agents.roles``，
  因此注册表里所有模型角色都是 disabled，现有主流程行为不变。

角色白名单（orchestrator 明确不是模型角色，只由代码状态机统筹）::

    perception.primary   强多模态主 VLM，默认 off（本模块不自动接管现有 self.llm）
    review.secondary     独立第二意见（异 provider / 异 endpoint host / 异模型族 /
                         异凭据与凭据组），默认 off
    review.focused       定向复核模型（默认 off；focused 既有直出 confirmed 问题
                         未修复前不应启用）

配置位置: ``strategy["agents"]["roles"]``，可为角色对象列表或 角色ID -> 角色对象
的映射。字段见 ``ROLE_FIELDS``；启用（enabled=true）时必须全部齐全且合法::

    role, enabled, provider, base_url, model, model_family, credential_ref,
    timeout_s, max_calls, max_tokens, budget, independence_group

其中 ``max_calls`` 是单样本调用上限，``max_tokens`` 是单次调用 token 上限，
``budget = {"max_calls": 总次数上限, "max_tokens": 总 token 上限}``，
``timeout_s`` 是单次调用超时秒数，``credential_ref`` 是凭据引用名。
""" 

from __future__ import annotations

import copy
import ipaddress
import math
import os
from url_safety import is_local_http_host
import re
import threading
import time
from dataclasses import dataclass, field, replace
from functools import wraps
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple
from urllib.parse import parse_qsl, urlsplit


SCHEMA_VERSION = "model_roles_registry/v1"
REGISTRY_AUDIT_SCHEMA = "model_roles_audit/v1"
CALL_AUDIT_SCHEMA = "model_role_call_audit/v1"

PERCEPTION_PRIMARY = "perception.primary"
REVIEW_SECONDARY = "review.secondary"
REVIEW_FOCUSED = "review.focused"
MODEL_ROLES: Tuple[str, ...] = (PERCEPTION_PRIMARY, REVIEW_SECONDARY, REVIEW_FOCUSED)
REVIEW_ROLES: Tuple[str, ...] = (REVIEW_SECONDARY, REVIEW_FOCUSED)
SECOND_MODEL_ROLES: Tuple[str, ...] = REVIEW_ROLES

#: 明确不是模型角色的 ID：统筹只由代码状态机执行，不得配置成 LLM 角色。
NON_MODEL_ROLES: Tuple[str, ...] = ("orchestrator",)

FALLBACK_DETERMINISTIC_REVIEW = "deterministic_review"
FALLBACK_HUMAN_REVIEW_NO_FACTS = "human_review_no_facts"
FALLBACK_HUMAN_REVIEW = "human_review"

#: 单条角色配置的合法字段（严格白名单；未知字段/明文凭据字段 fail-closed）。
ROLE_FIELDS: Tuple[str, ...] = (
    "role",
    "enabled",
    "provider",
    "base_url",
    "model",
    "model_family",
    "credential_ref",
    "timeout_s",
    "max_calls",
    "max_tokens",
    "budget",
    "independence_group",
)
ALLOWED_ENTRY_FIELDS = frozenset(ROLE_FIELDS)
REQUIRED_ENABLED_FIELDS: Tuple[str, ...] = ROLE_FIELDS[:1] + ROLE_FIELDS[2:]

#: 绝不允许出现在角色配置里的明文字段名（发现即整条角色 disabled，且不回显值）。
FORBIDDEN_SECRET_FIELDS = frozenset({
    "api_key",
    "api-key",
    "apikey",
    "key",
    "secret",
    "secret_key",
    "client_secret",
    "password",
    "passwd",
    "token",
    "access_token",
    "refresh_token",
    "auth_token",
    "authorization",
    "bearer",
    "credential",
    "credentials",
})

MAX_TIMEOUT_S = 600.0
MAX_PROVIDER_LEN = 128
MAX_MODEL_LEN = 256
MAX_FAMILY_LEN = 128
MAX_GROUP_LEN = 128
MAX_CREDENTIAL_REF_LEN = 128

MAX_AUDIT_EVENTS = 256

_STRATEGY_MARKERS = frozenset({
    "version",
    "scenario",
    "risk_types",
    "default_architecture",
    "evaluation_status",
    "runtime",
    "ablation",
    "agents",
    "arbitration",
    "review",
    "prompts",
    "change_log",
    "proposed_rules",
    "history_note",
    "risk_type_notes",
})

_CREDENTIAL_REF_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.:/-]{0,127}$")
_PLACEHOLDER_REFS = frozenset({
    "none",
    "null",
    "nil",
    "changeme",
    "change-me",
    "placeholder",
    "redacted",
    "todo",
    "tbd",
    "your_api_key",
    "your-api-key",
    "api_key",
    "apikey",
    "key",
    "token",
    "secret",
    "********",
    "<redacted>",
})

# 只用于识别“这看起来像明文凭据”，命中后拒绝保存/回显；不用于任何实际鉴权。
_SECRET_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"^sk-[A-Za-z0-9_-]{10,}$"),
    re.compile(r"^sk_(live|test|proj)_[A-Za-z0-9_-]{8,}$", re.IGNORECASE),
    re.compile(r"^gh[pousr]_[A-Za-z0-9]{20,}$"),
    re.compile(r"^github_pat_[A-Za-z0-9_]{20,}$"),
    re.compile(r"^xox[baprs]-[A-Za-z0-9-]{10,}$"),
    re.compile(r"^glpat-[A-Za-z0-9_-]{10,}$"),
    re.compile(r"^(AKIA|ASIA)[A-Z0-9]{16}$"),
    re.compile(r"^AIza[0-9A-Za-z_-]{20,}$"),
    re.compile(r"^eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$"),
    re.compile(r"^-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    # 32+ 位混合大小写 + 数字的连续串，典型裸 token；带 : / 等分隔的引用名不命中。
    re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)[A-Za-z0-9+/_=-]{32,}$"),
)
_SENSITIVE_QUERY_KEY_RE = re.compile(
    r"(?i)(key|token|secret|password|passwd|auth|credential|sig|signature|access)"
)

_TRUE_STRINGS = frozenset({"1", "true", "yes", "on"})
_FALSE_STRINGS = frozenset({"0", "false", "no", "off"})

_MISSING = object()


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _looks_like_secret(value: Any) -> bool:
    """启发式判断字符串是否像明文凭据；只用于拒绝，不作为鉴权或日志依据。"""
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text:
        return False
    for pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            return True
    return False


def _safe_label(value: Any) -> str:
    """错误/审计里的角色名展示：过长或疑似凭据时脱敏。"""
    if not isinstance(value, str):
        return "<invalid>"
    text = value.strip()
    if not text or _looks_like_secret(text) or len(text) > 64:
        return "<redacted>"
    return text


def _error(code: str, message: str, *, role: Optional[str] = None, field: Optional[str] = None) -> Dict[str, Any]:
    return {"code": code, "role": role, "field": field, "message": message}


def _ordered_unique(values: List[str]) -> List[str]:
    seen: List[str] = []
    for value in values:
        if value not in seen:
            seen.append(value)
    return seen


def _parse_enabled(raw: Any) -> Tuple[bool, bool]:
    """返回 (enabled, error)。缺省为 False；非法值 fail-closed 为 False + error。"""
    if isinstance(raw, bool):
        return raw, False
    if isinstance(raw, int) and raw in (0, 1):
        return bool(raw), False
    if isinstance(raw, str):
        folded = raw.strip().casefold()
        if folded in _TRUE_STRINGS:
            return True, False
        if folded in _FALSE_STRINGS:
            return False, False
    return False, True


def _dedupe_errors(errors: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: List[Dict[str, Any]] = []
    for item in errors:
        if item not in seen:
            seen.append(item)
    return seen


# ---------------------------------------------------------------------------
# 角色配置数据结构
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RoleBudget:
    """角色运行期总预算：总调用次数上限 + 总 token 上限。"""

    max_calls: int = 0
    max_tokens: int = 0

    def to_dict(self) -> Dict[str, int]:
        return {"max_calls": self.max_calls, "max_tokens": self.max_tokens}


@dataclass(frozen=True)
class RoleConfig:
    """规范化后的单条角色配置；永不含明文凭据。"""

    role: str
    enabled: bool = False
    provider: str = ""
    base_url: str = ""
    model: str = ""
    model_family: str = ""
    credential_ref: str = ""
    timeout_s: float = 0.0
    max_calls: int = 0
    max_tokens: int = 0
    budget: RoleBudget = field(default_factory=RoleBudget)
    independence_group: str = ""
    endpoint_host: str = ""
    present: bool = False
    errors: Tuple[Dict[str, Any], ...] = ()

    @property
    def missing(self) -> bool:
        """配置里没有这一条角色（缺省即 disabled）。"""
        return not self.present

    @property
    def valid(self) -> bool:
        return self.present and not self.errors

    @property
    def configured_enabled(self) -> bool:
        return self.enabled

    def to_dict(self) -> Dict[str, Any]:
        return {
            "role": self.role,
            "enabled": self.enabled,
            "provider": self.provider,
            "base_url": self.base_url,
            "model": self.model,
            "model_family": self.model_family,
            "credential_ref": self.credential_ref,
            "timeout_s": self.timeout_s,
            "max_calls": self.max_calls,
            "max_tokens": self.max_tokens,
            "budget": self.budget.to_dict(),
            "independence_group": self.independence_group,
            "endpoint_host": self.endpoint_host,
            "present": self.present,
            "errors": [dict(item) for item in self.errors],
        }


# ---------------------------------------------------------------------------
# strategy.agents.roles 解析
# ---------------------------------------------------------------------------


def _extract_roles_payload(config: Any) -> Tuple[Any, bool, List[Dict[str, Any]], str]:
    """从 strategy 或直接 roles 载荷提取 agents.roles；不修改传入对象。

    返回 (roles_payload, source_present, errors, strategy_version)。
    """
    if config is None:
        return None, False, [], ""
    if not isinstance(config, Mapping):
        return None, False, [_error("invalid_strategy", "strategy / roles payload must be an object")], ""
    version = config.get("version") if isinstance(config.get("version"), str) else ""
    if "agents" in config:
        agents = config.get("agents")
        if not isinstance(agents, Mapping):
            return None, False, [_error("invalid_agents_section", "strategy.agents must be an object")], version
        if "roles" not in agents:
            return None, False, [], version
        roles = agents.get("roles")
        if roles is None:
            return None, False, [], version
        return roles, True, [], version
    if any(marker in config for marker in _STRATEGY_MARKERS):
        # 看起来是 strategy，但没有 agents.roles：缺省即全部 disabled。
        return None, False, [], version
    if "roles" in config:
        roles = config.get("roles")
        if roles is None:
            return None, False, [], version
        return roles, True, [], version
    # 直接把角色映射/列表当作 payload。
    return config, True, [], version


def _string_field(
    raw: Mapping[str, Any],
    field_name: str,
    *,
    role: str,
    errors: List[Dict[str, Any]],
    enabled: bool,
    max_len: int,
    invalid_code: str,
) -> str:
    if field_name not in raw or raw.get(field_name) is None:
        if enabled:
            errors.append(_error("missing_field", f"{field_name} is required when the role is enabled", role=role, field=field_name))
        return ""
    value = raw.get(field_name)
    if not isinstance(value, str):
        errors.append(_error(invalid_code, f"{field_name} must be a string", role=role, field=field_name))
        return ""
    text = value.strip()
    if not text:
        if enabled:
            errors.append(_error("missing_field", f"{field_name} is required when the role is enabled", role=role, field=field_name))
        return ""
    if _looks_like_secret(text):
        errors.append(_error(
            "embedded_secret_not_allowed",
            f"{field_name} looks like a plaintext credential; only reference names are allowed (never keys)",
            role=role,
            field=field_name,
        ))
        return ""
    if len(text) > max_len:
        errors.append(_error(invalid_code, f"{field_name} exceeds {max_len} characters", role=role, field=field_name))
        return ""
    return text


def _base_url_field(
    raw: Mapping[str, Any],
    *,
    role: str,
    errors: List[Dict[str, Any]],
    enabled: bool,
) -> Tuple[str, str]:
    """校验 base_url 并返回 (sanitized_url, endpoint_host)。非法/可疑时不回显原值。"""
    field_name = "base_url"
    if field_name not in raw or raw.get(field_name) is None:
        if enabled:
            errors.append(_error("missing_field", "base_url is required when the role is enabled", role=role, field=field_name))
        return "", ""
    value = raw.get(field_name)
    if not isinstance(value, str):
        errors.append(_error("invalid_base_url", "base_url must be an http(s) URL string", role=role, field=field_name))
        return "", ""
    text = value.strip()
    if not text:
        if enabled:
            errors.append(_error("missing_field", "base_url is required when the role is enabled", role=role, field=field_name))
        return "", ""
    if any(ch.isspace() or ord(ch) < 32 for ch in text):
        errors.append(_error("invalid_base_url", "base_url must not contain whitespace or control characters", role=role, field=field_name))
        return "", ""
    if _looks_like_secret(text):
        errors.append(_error(
            "embedded_secret_not_allowed",
            "base_url looks like it embeds a plaintext credential; use credential_ref and a plain endpoint URL",
            role=role,
            field=field_name,
        ))
        return "", ""
    try:
        parts = urlsplit(text)
    except ValueError:
        errors.append(_error("invalid_base_url", "base_url is not a valid URL", role=role, field=field_name))
        return "", ""
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        errors.append(_error("invalid_base_url", "base_url must be a complete http(s) URL with a host", role=role, field=field_name))
        return "", ""
    if parts.scheme.lower() == "http":
        _host = (parts.hostname or "").lower().rstrip(".")
        _is_local = is_local_http_host(_host)
        if not _is_local and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1":
            # R3-LLM-03：角色端点远程 http 会明文发送凭据/图片。
            # R5-B-04：与 settings 路径一致，SAFETY_ALLOW_PRIVATE_LLM=1 是逃生门。
            errors.append(_error("insecure_remote_http", "remote base_url must use https:// (loopback may use http)", role=role, field=field_name))
            return "", ""
    if parts.username is not None or parts.password is not None:
        errors.append(_error(
            "base_url_userinfo_not_allowed",
            "base_url must not embed user:pass@ credentials; use credential_ref",
            role=role,
            field=field_name,
        ))
        return "", ""
    if parts.fragment:
        errors.append(_error("invalid_base_url", "base_url must not contain a URL fragment", role=role, field=field_name))
        return "", ""
    if parts.query:
        try:
            pairs = parse_qsl(parts.query, keep_blank_values=True)
        except ValueError:
            pairs = []
        for key, val in pairs:
            if _SENSITIVE_QUERY_KEY_RE.search(key) or _looks_like_secret(val):
                errors.append(_error(
                    "base_url_sensitive_query_not_allowed",
                    "base_url query contains a credential-like parameter; use credential_ref and a plain endpoint URL",
                    role=role,
                    field=field_name,
                ))
                return "", ""
    host = parts.hostname.strip().lower().rstrip(".")
    if not host:
        errors.append(_error("invalid_base_url", "base_url has no usable host", role=role, field=field_name))
        return "", ""
    return text, host


def _credential_ref_field(
    raw: Mapping[str, Any],
    *,
    role: str,
    errors: List[Dict[str, Any]],
    enabled: bool,
) -> str:
    field_name = "credential_ref"
    if field_name not in raw or raw.get(field_name) is None:
        if enabled:
            errors.append(_error("missing_field", "credential_ref is required when the role is enabled", role=role, field=field_name))
        return ""
    value = raw.get(field_name)
    if not isinstance(value, str):
        errors.append(_error("invalid_credential_ref", "credential_ref must be a reference name string", role=role, field=field_name))
        return ""
    text = value.strip()
    if not text:
        if enabled:
            errors.append(_error("missing_field", "credential_ref is required when the role is enabled", role=role, field=field_name))
        return ""
    if _looks_like_secret(text):
        errors.append(_error(
            "credential_ref_looks_like_secret",
            "credential_ref looks like a plaintext API key; only a reference name is allowed (never a key)",
            role=role,
            field=field_name,
        ))
        return ""
    if text.casefold() in _PLACEHOLDER_REFS:
        errors.append(_error(
            "credential_ref_placeholder",
            "credential_ref is a placeholder, not a usable credential reference",
            role=role,
            field=field_name,
        ))
        return ""
    if not _CREDENTIAL_REF_RE.match(text):
        errors.append(_error(
            "invalid_credential_ref",
            "credential_ref must be a reference name (starts with a letter; letters, digits, . _ : / - only), never a plaintext key",
            role=role,
            field=field_name,
        ))
        return ""
    return text


def _integer_field(
    raw: Mapping[str, Any],
    field_name: str,
    *,
    role: str,
    errors: List[Dict[str, Any]],
    enabled: bool,
    invalid_code: str,
) -> int:
    if field_name not in raw or raw.get(field_name) is None:
        if enabled:
            errors.append(_error("missing_field", f"{field_name} is required when the role is enabled", role=role, field=field_name))
        return 0
    value = raw.get(field_name)
    if not _is_int(value) or value < 1:
        errors.append(_error(invalid_code, f"{field_name} must be a positive integer", role=role, field=field_name))
        return 0
    return value


def _timeout_field(
    raw: Mapping[str, Any],
    *,
    role: str,
    errors: List[Dict[str, Any]],
    enabled: bool,
) -> float:
    field_name = "timeout_s"
    if field_name not in raw or raw.get(field_name) is None:
        if enabled:
            errors.append(_error("missing_field", "timeout_s is required when the role is enabled", role=role, field=field_name))
        return 0.0
    value = raw.get(field_name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(_error("invalid_timeout_s", "timeout_s must be a finite positive number of seconds", role=role, field=field_name))
        return 0.0
    number = float(value)
    if not math.isfinite(number) or number <= 0 or number > MAX_TIMEOUT_S:
        errors.append(_error(
            "invalid_timeout_s",
            f"timeout_s must be > 0 and <= {MAX_TIMEOUT_S:g} seconds",
            role=role,
            field=field_name,
        ))
        return 0.0
    return number


def _budget_field(
    raw: Mapping[str, Any],
    *,
    role: str,
    errors: List[Dict[str, Any]],
    enabled: bool,
) -> RoleBudget:
    field_name = "budget"
    if field_name not in raw or raw.get(field_name) is None:
        if enabled:
            errors.append(_error("missing_field", "budget is required when the role is enabled", role=role, field=field_name))
        return RoleBudget()
    value = raw.get(field_name)
    if not isinstance(value, Mapping):
        errors.append(_error(
            "invalid_budget",
            "budget must be an object with max_calls and max_tokens (total run budget)",
            role=role,
            field=field_name,
        ))
        return RoleBudget()
    unknown = [str(key) for key in value.keys() if key not in ("max_calls", "max_tokens")]
    if unknown:
        errors.append(_error(
            "invalid_budget",
            "budget only allows keys max_calls and max_tokens",
            role=role,
            field=field_name,
        ))
    resolved: Dict[str, int] = {}
    for key in ("max_calls", "max_tokens"):
        if key not in value or value.get(key) is None:
            if enabled:
                errors.append(_error("missing_field", f"budget.{key} is required when the role is enabled", role=role, field=f"budget.{key}"))
            resolved[key] = 0
            continue
        item = value.get(key)
        if not _is_int(item) or item < 1:
            errors.append(_error("invalid_budget", f"budget.{key} must be a positive integer", role=role, field=f"budget.{key}"))
            resolved[key] = 0
            continue
        resolved[key] = item
    return RoleBudget(max_calls=resolved["max_calls"], max_tokens=resolved["max_tokens"])


def _normalize_entry(
    raw: Any,
    *,
    key_role: Optional[str],
    position: int,
    credential_resolver: Optional[Callable[[str], bool]],
) -> Tuple[Optional[str], Optional[RoleConfig], List[Dict[str, Any]]]:
    """校验单条角色；返回 (role, RoleConfig|None, errors)。

    RoleConfig 一定 disabled 除非 enabled 显式为真且无任何错误。
    未知角色 / 非模型角色 / 非对象条目不生成 RoleConfig。
    """
    errors: List[Dict[str, Any]] = []
    if not isinstance(raw, Mapping):
        role = key_role.strip() if isinstance(key_role, str) and key_role.strip() else None
        errors.append(_error("invalid_entry", f"roles[{position}] must be an object", role=_safe_label(role) if role else None))
        return role, None, errors

    role_mismatch = False
    if key_role is not None:
        if not isinstance(key_role, str) or not key_role.strip():
            errors.append(_error("invalid_role", f"roles[{position}] mapping key must be a non-empty role id"))
            return None, None, errors
        role = key_role.strip()
        if "role" in raw and raw.get("role") is not None:
            raw_role = raw.get("role")
            if not isinstance(raw_role, str) or not raw_role.strip():
                errors.append(_error("invalid_role", f"roles[{position}].role must be a non-empty string", role=_safe_label(role), field="role"))
            else:
                entry_role = raw_role.strip()
                if entry_role != role:
                    role_mismatch = True
                    errors.append(_error(
                        "role_key_mismatch",
                        f"roles[{position}]: mapping key '{_safe_label(role)}' does not match entry role '{_safe_label(entry_role)}'",
                        role=_safe_label(role),
                        field="role",
                    ))
    else:
        if "role" not in raw or raw.get("role") is None:
            errors.append(_error("missing_role", f"roles[{position}] is missing required field 'role'"))
            return None, None, errors
        raw_role = raw.get("role")
        if not isinstance(raw_role, str) or not raw_role.strip():
            errors.append(_error("invalid_role", f"roles[{position}].role must be a non-empty string"))
            return None, None, errors
        role = raw_role.strip()

    if role in NON_MODEL_ROLES:
        errors.append(_error(
            "non_model_role",
            f"role '{role}' is not a model role: orchestrator is code-only (state machine) and must never be configured as an LLM role",
            role=role,
            field="role",
        ))
        return role, None, errors
    if role not in MODEL_ROLES:
        errors.append(_error(
            "unknown_role",
            f"unknown model role '{_safe_label(role)}'; allowed model roles: {', '.join(MODEL_ROLES)}",
            role=_safe_label(role),
            field="role",
        ))
        return None, None, errors

    # 明文字段 / 未知字段：整条 disabled；绝不回显值。
    for key in raw.keys():
        if not isinstance(key, str):
            errors.append(_error("unknown_field", f"roles[{position}] has a non-string field name", role=role, field=str(key)))
            continue
        if key in FORBIDDEN_SECRET_FIELDS:
            errors.append(_error(
                "embedded_secret_not_allowed",
                f"roles[{position}] field '{key}' is a plaintext-credential field; use credential_ref (a reference name) only",
                role=role,
                field=key,
            ))
        elif key not in ALLOWED_ENTRY_FIELDS:
            errors.append(_error("unknown_field", f"roles[{position}] has unknown field '{key}'", role=role, field=key))

    enabled_flag, enabled_err = _parse_enabled(raw.get("enabled", False))
    if enabled_err:
        errors.append(_error(
            "invalid_enabled",
            "enabled must be a boolean (or one of true/false/1/0/yes/no/on/off)",
            role=role,
            field="enabled",
        ))

    provider = _string_field(
        raw, "provider", role=role, errors=errors, enabled=enabled_flag,
        max_len=MAX_PROVIDER_LEN, invalid_code="invalid_provider",
    )
    base_url, endpoint_host = _base_url_field(raw, role=role, errors=errors, enabled=enabled_flag)
    model = _string_field(
        raw, "model", role=role, errors=errors, enabled=enabled_flag,
        max_len=MAX_MODEL_LEN, invalid_code="invalid_model",
    )
    model_family = _string_field(
        raw, "model_family", role=role, errors=errors, enabled=enabled_flag,
        max_len=MAX_FAMILY_LEN, invalid_code="invalid_model_family",
    )
    credential_ref = _credential_ref_field(raw, role=role, errors=errors, enabled=enabled_flag)
    timeout_s = _timeout_field(raw, role=role, errors=errors, enabled=enabled_flag)
    max_calls = _integer_field(
        raw, "max_calls", role=role, errors=errors, enabled=enabled_flag, invalid_code="invalid_max_calls"
    )
    max_tokens = _integer_field(
        raw, "max_tokens", role=role, errors=errors, enabled=enabled_flag, invalid_code="invalid_max_tokens"
    )
    budget = _budget_field(raw, role=role, errors=errors, enabled=enabled_flag)
    independence_group = _string_field(
        raw, "independence_group", role=role, errors=errors, enabled=enabled_flag,
        max_len=MAX_GROUP_LEN, invalid_code="invalid_independence_group",
    )

    # 凭据存在性：本模块不读 Key、不打印 Key；只可选地问调用方“这个引用是否可解析”。
    if enabled_flag and not errors and credential_ref and credential_resolver is not None:
        try:
            resolved = bool(credential_resolver(credential_ref))
        except Exception:  # noqa: BLE001 - resolver 异常一律 fail-closed，且不回显异常内容
            resolved = False
        if not resolved:
            errors.append(_error(
                "credential_unavailable",
                f"credential reference '{credential_ref}' could not be resolved; role disabled (fail-closed, no key printed)",
                role=role,
                field="credential_ref",
            ))

    final_enabled = bool(enabled_flag and not errors and not role_mismatch)
    config = RoleConfig(
        role=role,
        enabled=final_enabled,
        provider=provider,
        base_url=base_url,
        model=model,
        model_family=model_family,
        credential_ref=credential_ref,
        timeout_s=timeout_s,
        max_calls=max_calls,
        max_tokens=max_tokens,
        budget=budget,
        independence_group=independence_group,
        endpoint_host=endpoint_host,
        present=True,
        errors=tuple(errors),
    )
    return role, config, errors


class RoleRegistry:
    """只读角色注册表视图；``roles`` 始终包含全部三个模型角色（缺省为 disabled）。"""

    def __init__(
        self,
        *,
        roles: Mapping[str, RoleConfig],
        errors: List[Dict[str, Any]],
        source_present: bool,
        missing_roles: List[str],
        unknown_roles: List[str],
        non_model_roles: List[str],
        duplicate_roles: List[str],
        strategy_version: str = "",
    ):
        self.roles: Dict[str, RoleConfig] = {
            role: roles.get(role) or RoleConfig(role=role, present=False) for role in MODEL_ROLES
        }
        self.errors: List[Dict[str, Any]] = [dict(item) for item in errors]
        self.source_present: bool = bool(source_present)
        self.missing_roles: List[str] = list(missing_roles)
        self.unknown_roles: List[str] = list(unknown_roles)
        self.non_model_roles: List[str] = list(non_model_roles)
        self.duplicate_roles: List[str] = list(duplicate_roles)
        self.strategy_version: str = strategy_version
        self.schema: str = SCHEMA_VERSION

    def get(self, role: str, default: Any = None) -> Any:
        return self.roles.get(role, default)

    def __getitem__(self, role: str) -> RoleConfig:
        return self.roles[role]

    def __contains__(self, role: object) -> bool:
        return role in self.roles

    def __iter__(self):
        return iter(self.roles)

    def is_enabled(self, role: str) -> bool:
        config = self.roles.get(role)
        return bool(config is not None and config.enabled)

    def enabled_roles(self) -> List[str]:
        return [role for role in MODEL_ROLES if self.roles[role].enabled]

    def second_models_enabled(self) -> List[str]:
        """任何被启用的 review.* 第二模型；默认策略必须为空列表。"""
        return [role for role in REVIEW_ROLES if self.roles[role].enabled]

    @property
    def all_disabled(self) -> bool:
        return not self.enabled_roles()

    def report(self) -> Dict[str, Any]:
        """可嵌入报告/审计的 JSON 安全片段（不含任何明文凭据）。"""
        return {
            "schema": REGISTRY_AUDIT_SCHEMA,
            "valid": not self.errors,
            "fail_closed": True,
            "source_present": self.source_present,
            "strategy_version": self.strategy_version,
            "roles": {role: self.roles[role].to_dict() for role in MODEL_ROLES},
            "enabled_roles": self.enabled_roles(),
            "second_models_enabled": self.second_models_enabled(),
            "missing_roles": list(self.missing_roles),
            "unknown_roles": list(self.unknown_roles),
            "non_model_roles": list(self.non_model_roles),
            "duplicate_roles": list(self.duplicate_roles),
            "errors": [dict(item) for item in self.errors],
        }

    def audit_fragment(self) -> Dict[str, Any]:
        return self.report()

    def independence_report(
        self,
        *,
        primary_role: str = PERCEPTION_PRIMARY,
    ) -> Dict[str, Any]:
        """对每个第二意见角色给出独立性结论；未启用者不算独立证据。"""
        primary = self.roles.get(primary_role) or RoleConfig(role=primary_role, present=False)
        reviews: Dict[str, Any] = {}
        for role in REVIEW_ROLES:
            config = self.roles[role]
            assessed = assess_independence(primary, config)
            reviews[role] = {
                "role": role,
                "configured": config.present,
                "enabled": config.enabled,
                "independent": assessed["independent"],
                "reasons": assessed["reasons"],
                "shared_factors": assessed["shared_factors"],
                # P1 MR-01 收尾：独立证据必须带非空 reasons 才能被允许（不能只凭布尔）。
                "independent_evidence_allowed": bool(
                    config.enabled and primary.enabled and assessed["independent"]
                    and assessed["reasons"]
                ),
            }
        enabled_reviews = [role for role in REVIEW_ROLES if self.roles[role].enabled]
        return {
            "primary_role": primary_role,
            "primary_configured": primary.present,
            "primary_enabled": primary.enabled,
            "reviews": reviews,
            "enabled_review_roles": enabled_reviews,
            "all_enabled_reviews_independent": all(reviews[role]["independent"] for role in enabled_reviews),
        }


def load_role_config(
    strategy: Any,
    *,
    credential_resolver: Optional[Callable[[str], bool]] = None,
) -> RoleRegistry:
    """读取可选 ``strategy["agents"]["roles"]``，返回 fail-closed 的 RoleRegistry。

    - 不修改传入对象；缺省/错误一律 disabled，并记录 errors；
    - ``credential_resolver`` 可选：只接收 credential_ref 引用名、返回 bool
      （引用能否解析到可用凭据）。本模块自身不读环境变量、不读 Key 文件；
      不传 resolver 时只做结构校验（缺 credential_ref / 占位符 / 密钥样式仍禁用）。
    """
    if credential_resolver is not None and not callable(credential_resolver):
        raise TypeError("credential_resolver must be callable or None")

    payload, present, top_errors, version = _extract_roles_payload(strategy)
    errors: List[Dict[str, Any]] = list(top_errors)
    roles: Dict[str, RoleConfig] = {role: RoleConfig(role=role, present=False) for role in MODEL_ROLES}
    missing_roles: List[str] = []
    unknown_roles: List[str] = []
    non_model_roles: List[str] = []
    duplicate_roles: List[str] = []

    raw_entries: Optional[List[Tuple[Optional[str], Any, int]]] = None
    if not top_errors:
        if payload is None:
            raw_entries = []
        elif isinstance(payload, Mapping):
            raw_entries = [(str(key) if isinstance(key, str) else key, value, pos) for pos, (key, value) in enumerate(payload.items())]
        elif isinstance(payload, (list, tuple)):
            raw_entries = [(None, value, pos) for pos, value in enumerate(payload)]
        else:
            errors.append(_error(
                "invalid_roles_section",
                "agents.roles must be an object (role id -> role config) or a list of role objects",
            ))
            raw_entries = None

    if raw_entries is not None:
        results: List[Tuple[Optional[str], Optional[RoleConfig], List[Dict[str, Any]]]] = []
        for key_role, raw, position in raw_entries:
            role, config, entry_errors = _normalize_entry(
                raw,
                key_role=key_role if isinstance(key_role, str) else None,
                position=position,
                credential_resolver=credential_resolver,
            )
            results.append((role, config, entry_errors))

        by_role: Dict[str, List[Tuple[RoleConfig, List[Dict[str, Any]]]]] = {}
        for role, config, entry_errors in results:
            if config is None:
                errors.extend(entry_errors)
                for item in entry_errors:
                    if item["code"] == "unknown_role" and isinstance(item.get("role"), str):
                        unknown_roles.append(item["role"])
                    elif item["code"] == "non_model_role" and isinstance(item.get("role"), str):
                        non_model_roles.append(item["role"])
                continue
            assert role is not None
            by_role.setdefault(role, []).append((config, entry_errors))

        for role in MODEL_ROLES:
            entries = by_role.get(role, [])
            if not entries:
                missing_roles.append(role)
                roles[role] = RoleConfig(role=role, present=False)
                continue
            role_errors: List[Dict[str, Any]] = []
            for _config, entry_errors in entries:
                role_errors.extend(entry_errors)
            if len(entries) > 1:
                duplicate_roles.append(role)
                dup_message = (
                    f"role '{role}' appears {len(entries)} times; all copies are disabled (fail-closed)"
                )
                for _config, _entry_errors in entries:
                    role_errors.append(_error("duplicate_role", dup_message, role=role, field="role"))
            role_errors = _dedupe_errors(role_errors)
            errors.extend(role_errors)
            base_config = entries[0][0]
            if len(entries) > 1 or role_errors != entries[0][1]:
                roles[role] = replace(
                    base_config,
                    enabled=bool(base_config.enabled and len(entries) == 1),
                    errors=tuple(role_errors),
                )
            else:
                roles[role] = replace(base_config, errors=tuple(role_errors))

    return RoleRegistry(
        roles=roles,
        errors=errors,
        source_present=present,
        missing_roles=missing_roles,
        unknown_roles=_ordered_unique(unknown_roles),
        non_model_roles=_ordered_unique(non_model_roles),
        duplicate_roles=_ordered_unique(duplicate_roles),
        strategy_version=version,
    )


def validate_roles_config(
    strategy_or_roles: Any,
    *,
    credential_resolver: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    """校验并返回审计报告（不抛配置异常；输入可为完整 strategy 或 roles 载荷）。"""
    return load_role_config(strategy_or_roles, credential_resolver=credential_resolver).report()


# ---------------------------------------------------------------------------
# 独立性校验：同源不能作为独立证据
# ---------------------------------------------------------------------------

INDEPENDENCE_FACTORS: Tuple[str, ...] = (
    "provider",
    "endpoint_host",
    "model_family",
    "credential_ref",
    "independence_group",
)

_FACTOR_LABELS = {
    "provider": "same_provider",
    "endpoint_host": "same_endpoint_host",
    "model_family": "same_model_family",
    "credential_ref": "same_credential_ref",
    "independence_group": "same_independence_group",
}


def _host_from_url(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return ""
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        return ""
    return parts.hostname.strip().lower().rstrip(".")


def _factor_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _extract_independence_factors(obj: Any) -> Tuple[Dict[str, str], List[str]]:
    """从 RoleConfig 或原始映射抽取独立性因子；返回 (canonical_values, input_errors)。"""
    input_errors: List[str] = []
    if isinstance(obj, RoleConfig):
        source: Mapping[str, Any] = {
            "provider": obj.provider,
            "base_url": obj.base_url,
            "endpoint_host": obj.endpoint_host,
            "model_family": obj.model_family,
            "credential_ref": obj.credential_ref,
            "independence_group": obj.independence_group,
        }
    elif isinstance(obj, Mapping):
        source = obj
    else:
        return {}, ["invalid_input: expected RoleConfig or mapping"]
    provider = _factor_text(source.get("provider"))
    family = _factor_text(source.get("model_family"))
    credential = _factor_text(source.get("credential_ref"))
    group = _factor_text(source.get("independence_group"))
    host = _factor_text(source.get("endpoint_host"))
    if not host:
        host = _host_from_url(source.get("base_url"))
    factors = {
        "provider": provider.casefold(),
        "endpoint_host": host.casefold().rstrip("."),
        "model_family": family.casefold(),
        "credential_ref": credential.casefold(),
        "independence_group": group.casefold(),
    }
    # 展示用原文（去首尾空白，不用于比较）
    display = {
        "provider": provider,
        "endpoint_host": host.strip().lower().rstrip("."),
        "model_family": family,
        "credential_ref": credential,
        "independence_group": group,
    }
    return {"factors": factors, "display": display}, input_errors  # type: ignore[return-value]


def assess_independence(primary: Any, reviewer: Any) -> Dict[str, Any]:
    """判断第二意见是否真正独立于主模型。

    只有以下五项全部可得且互不相同才算 independent=True：
    provider、endpoint host（base_url 的 host，忽略端口/路径）、model_family、
    credential_ref、independence_group。任一项相同 → 同源，不能作为独立证据；
    任一项缺失 → 无法证明独立，fail-closed 为 False。

    返回 structured::

        {"independent": bool, "reasons": [str, ...], "shared_factors": [str, ...]}

    ``shared_factors`` 取值仅来自 INDEPENDENCE_FACTORS 的子集。
    """
    primary_view, primary_input_errors = _extract_independence_factors(primary)
    reviewer_view, reviewer_input_errors = _extract_independence_factors(reviewer)

    reasons: List[str] = []
    shared: List[str] = []
    missing: List[str] = []

    if "invalid_input" in " ".join(primary_input_errors) or (not primary_view.get("factors")):
        reasons.append("invalid_input: primary must be a RoleConfig or mapping with independence metadata")
    if "invalid_input" in " ".join(reviewer_input_errors) or (not reviewer_view.get("factors")):
        reasons.append("invalid_input: reviewer must be a RoleConfig or mapping with independence metadata")
    if reasons:
        return {"independent": False, "reasons": reasons, "shared_factors": []}

    primary_factors = primary_view["factors"]
    reviewer_factors = reviewer_view["factors"]
    primary_display = primary_view["display"]
    reviewer_display = reviewer_view["display"]

    for factor in INDEPENDENCE_FACTORS:
        p_val = primary_factors[factor]
        r_val = reviewer_factors[factor]
        if not p_val:
            missing.append(f"primary.{factor}")
        if not r_val:
            missing.append(f"reviewer.{factor}")
        if p_val and r_val and p_val == r_val:
            shared.append(factor)

    for item in missing:
        reasons.append(f"missing_metadata: {item}")
    for factor in shared:
        label = _FACTOR_LABELS[factor]
        if factor == "provider":
            detail = f"both use provider '{primary_display['provider']}'"
        elif factor == "endpoint_host":
            detail = f"both use endpoint host '{primary_display['endpoint_host']}'"
        elif factor == "model_family":
            detail = f"both use model_family '{primary_display['model_family']}'"
        elif factor == "credential_ref":
            detail = f"both reference credential '{primary_display['credential_ref']}'"
        else:
            detail = f"both use independence_group '{primary_display['independence_group']}'"
        reasons.append(f"{label}: {detail}")

    independent = not missing and not shared
    if independent:
        reasons = [f"distinct_{factor}" for factor in INDEPENDENCE_FACTORS]
    if independent and not reasons:  # 防御：独立判断必须给出可审计理由
        independent = False
        reasons = ["independence_reasons_missing"]
    return {"independent": independent, "reasons": reasons, "shared_factors": shared}


# ---------------------------------------------------------------------------
# 调用治理：预算 / 超时 / 熔断 / 降级计数
# ---------------------------------------------------------------------------


def fallback_target(role: Any) -> str:
    """超限/失败/超时后的降级目标信号（纯函数）。

    - review.secondary / review.focused → deterministic_review（回落确定性复核，
      不阻塞、不升级；预算尽 → uncertain + 人审由接入层执行）；
    - perception.primary → human_review_no_facts（主 VLM 失败不得输出 normal/safe）；
    - 其他/未知 → human_review。
    """
    if isinstance(role, str):
        key = role.strip()
        if key in REVIEW_ROLES:
            return FALLBACK_DETERMINISTIC_REVIEW
        if key == PERCEPTION_PRIMARY:
            return FALLBACK_HUMAN_REVIEW_NO_FACTS
    return FALLBACK_HUMAN_REVIEW


@dataclass(frozen=True)
class CallDecision:
    """调用准入决定（begin_call 的返回）。拒绝时 fallback_signal 非空。"""

    allowed: bool
    reason: str
    role: str = ""
    sample_id: str = ""
    fallback_signal: Optional[str] = None
    remaining_sample_calls: int = 0
    remaining_total_calls: int = 0
    remaining_tokens: int = 0
    circuit_open: bool = False
    reservation_id: str = ""

    @property
    def fallback(self) -> Optional[str]:
        return self.fallback_signal

    def to_dict(self) -> Dict[str, Any]:
        data = {
            "allowed": self.allowed,
            "reason": self.reason,
            "role": self.role,
            "sample_id": self.sample_id,
            "fallback": self.fallback_signal,
            "remaining_sample_calls": self.remaining_sample_calls,
            "remaining_total_calls": self.remaining_total_calls,
            "remaining_tokens": self.remaining_tokens,
            "circuit_open": self.circuit_open,
            "reservation_id": self.reservation_id,
        }
        return data


@dataclass(frozen=True)
class CallOutcome:
    """一次调用的回执（record_success / record_failure / record_timeout）。

    ok=False 表示该结果不可作为权威结果使用（超时 / 超预算 / 单次 token 超限 /
    失败），必须采用 fallback_signal；失败同时参与熔断计数。
    """

    ok: bool
    reason: str
    role: str = ""
    sample_id: str = ""
    timed_out: bool = False
    circuit_opened: bool = False
    circuit_open: bool = False
    consecutive_failures: int = 0
    total_failures: int = 0
    tokens_used: int = 0
    total_budget_exceeded: bool = False
    per_call_token_cap_exceeded: bool = False
    fallback_signal: Optional[str] = None

    @property
    def fallback(self) -> Optional[str]:
        return self.fallback_signal

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "reason": self.reason,
            "role": self.role,
            "sample_id": self.sample_id,
            "timed_out": self.timed_out,
            "fallback": self.fallback_signal,
            "circuit_opened": self.circuit_opened,
            "circuit_open": self.circuit_open,
            "consecutive_failures": self.consecutive_failures,
            "total_failures": self.total_failures,
            "tokens_used": self.tokens_used,
            "total_budget_exceeded": self.total_budget_exceeded,
            "per_call_token_cap_exceeded": self.per_call_token_cap_exceeded,
        }


def _positive_int(name: str, value: Any) -> int:
    if not _is_int(value) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _nonneg_int(name: str, value: Any) -> int:
    if not _is_int(value) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def _nonneg_seconds(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a non-negative finite number of seconds")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a non-negative finite number of seconds")
    return number


def _budget_locked(method):
    """r896 MR-02：CallBudget 的内存状态用可重入锁串行化（record_timeout → record_failure
    会再次进入，所以必须是 RLock）。"""
    @wraps(method)
    def _wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return _wrapped


class CallBudget:
    """单角色内存调用账本：每样本调用上限 + 总调用/token 预算 + 超时 + 熔断 + 降级计数。

    该类不做 I/O，也不接管真实请求；接入层按以下顺序使用::

        decision = budget.begin_call(sample_id, estimated_tokens=...)
        if not decision.allowed:
            # decision.fallback_signal -> 确定性复核 / 人审；不得升级
        else:
            try:
                ... provider call with timeout=budget.timeout_s ...
                outcome = budget.record_success(sample_id, tokens=used, elapsed_s=elapsed)
            except TimeoutError:
                outcome = budget.record_timeout(sample_id, elapsed_s=elapsed, tokens=0)
            except Exception:
                outcome = budget.record_failure(sample_id, reason="error", tokens=0)
        if not outcome.ok:
            # outcome.fallback_signal 非空；该结果不可作为权威结果

    超限原因：circuit_open / sample_call_limit / total_call_limit /
    token_budget_exhausted / per_call_token_limit（准入），以及回执阶段的
    timeout / token_budget_exhausted / per_call_token_cap_exceeded。
    """

    def __init__(
        self,
        *,
        role: str = "",
        sample_max_calls: int,
        max_total_calls: int,
        max_total_tokens: int,
        timeout_s: float,
        per_call_max_tokens: Optional[int] = None,
        max_consecutive_failures: int = 2,
        max_total_failures: Optional[int] = None,
        cooldown_s: float = 30.0,
    ):
        if not isinstance(role, str):
            raise TypeError("role must be a string")
        self.role = role.strip()
        self.fallback_target = fallback_target(self.role)
        self.sample_max_calls = _positive_int("sample_max_calls", sample_max_calls)
        self.max_total_calls = _positive_int("max_total_calls", max_total_calls)
        self.max_total_tokens = _positive_int("max_total_tokens", max_total_tokens)
        if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)):
            raise ValueError("timeout_s must be a finite positive number of seconds")
        timeout_value = float(timeout_s)
        if not math.isfinite(timeout_value) or timeout_value <= 0:
            raise ValueError("timeout_s must be a finite positive number of seconds")
        self.timeout_s = timeout_value
        self.per_call_max_tokens = (
            None if per_call_max_tokens is None else _positive_int("per_call_max_tokens", per_call_max_tokens)
        )
        self.max_consecutive_failures = _positive_int("max_consecutive_failures", max_consecutive_failures)
        self.max_total_failures = (
            None if max_total_failures is None else _positive_int("max_total_failures", max_total_failures)
        )
        # r896 MR-04：熔断冷却 —— 到期后允许一次半开探测，失败立即重开。
        self.cooldown_s = _nonneg_seconds("cooldown_s", cooldown_s)
        self._lock = threading.RLock()
        self._reserved_tokens = 0
        self._pending_estimates: Dict[str, List[int]] = {}
        # R11-CORE-03 / R12-CORE-02：并发回执可能乱序 → begin_call 返回 reservation_id，
        # 回执带回该 id 精确匹配（线程身份不可靠：同线程可非 LIFO、回执也可能在别的线程）
        self._pending_aids: Dict[str, List[int]] = {}
        self._admission_seq = 0
        self._circuit_opened_at: Optional[float] = None
        self._half_open_probe = False

        # 用量
        self.tokens_used = 0
        self.calls_allowed = 0
        self.calls_recorded = 0
        self.successful_calls = 0
        self.failed_calls = 0
        self.timed_out_calls = 0
        self.per_sample_calls: Dict[str, int] = {}
        self._in_flight = 0
        # 熔断
        self.circuit_open = False
        self.circuit_open_count = 0
        self.consecutive_failures = 0
        self.total_failures = 0
        # 降级 / 拒绝 / 超预算计数
        self.rejected_calls = 0
        self.degradation_count = 0
        self.budget_exceeded_count = 0
        self.per_call_cap_exceeded_count = 0
        self.rejections_by_reason: Dict[str, int] = {}
        self.failures_by_reason: Dict[str, int] = {}
        self.fallback_signals: Dict[str, int] = {}
        # 审计事件（有界）
        self._events: List[Dict[str, Any]] = []
        self._event_seq = 0
        self._events_dropped = 0

    # -- 构造 -------------------------------------------------------------

    @classmethod
    def from_role(
        cls,
        role_config: RoleConfig,
        *,
        max_consecutive_failures: int = 2,
        max_total_failures: Optional[int] = None,
        cooldown_s: float = 30.0,
    ) -> "CallBudget":
        """由已启用且通过校验的 RoleConfig 构造账本；disabled 角色直接拒绝。"""
        if not isinstance(role_config, RoleConfig):
            raise TypeError("role_config must be a RoleConfig")
        if not role_config.enabled:
            raise ValueError(
                f"role '{role_config.role}' is disabled or invalid; refusing to create a CallBudget (fail-closed)"
            )
        if role_config.max_calls < 1 or role_config.budget.max_calls < 1 or role_config.budget.max_tokens < 1:
            raise ValueError(f"role '{role_config.role}' has no usable call/token budget; refusing to create a CallBudget")
        if role_config.timeout_s <= 0 or role_config.max_tokens < 1:
            raise ValueError(f"role '{role_config.role}' has no usable timeout/max_tokens; refusing to create a CallBudget")
        return cls(
            role=role_config.role,
            sample_max_calls=role_config.max_calls,
            max_total_calls=role_config.budget.max_calls,
            max_total_tokens=role_config.budget.max_tokens,
            timeout_s=role_config.timeout_s,
            per_call_max_tokens=role_config.max_tokens,
            max_consecutive_failures=max_consecutive_failures,
            max_total_failures=max_total_failures,
            cooldown_s=cooldown_s,
        )

    # -- 内部工具 ---------------------------------------------------------

    @staticmethod
    def _validate_sample_id(sample_id: Any) -> str:
        if not isinstance(sample_id, str) or not sample_id.strip():
            raise ValueError("sample_id must be a non-empty string")
        return sample_id.strip()

    def _event(self, event: str, **fields: Any) -> None:
        self._event_seq += 1
        record: Dict[str, Any] = {"seq": self._event_seq, "event": event}
        record.update({key: value for key, value in fields.items() if value is not None})
        self._events.append(record)
        if len(self._events) > MAX_AUDIT_EVENTS:
            drop = len(self._events) - MAX_AUDIT_EVENTS
            self._events = self._events[-MAX_AUDIT_EVENTS:]
            self._events_dropped += drop

    def _add_tokens(self, tokens: int) -> None:
        was_exceeded = self.tokens_used > self.max_total_tokens
        self.tokens_used += tokens
        now_exceeded = self.tokens_used > self.max_total_tokens
        if now_exceeded and not was_exceeded:
            self.budget_exceeded_count += 1

    def _remaining_sample_calls(self, sample_id: str) -> int:
        return max(0, self.sample_max_calls - self.per_sample_calls.get(sample_id, 0))

    def _remaining_total_calls(self) -> int:
        return max(0, self.max_total_calls - self.calls_allowed)

    def _remaining_tokens(self) -> int:
        return max(0, self.max_total_tokens - self.tokens_used)

    def _reject(self, sample_id: str, reason: str) -> CallDecision:
        self.rejected_calls += 1
        self.rejections_by_reason[reason] = self.rejections_by_reason.get(reason, 0) + 1
        self.degradation_count += 1
        self.fallback_signals[self.fallback_target] = self.fallback_signals.get(self.fallback_target, 0) + 1
        self._event(
            "call_rejected",
            sample_id=sample_id,
            reason=reason,
            fallback=self.fallback_target,
            circuit_open=self.circuit_open,
        )
        return CallDecision(
            allowed=False,
            reason=reason,
            role=self.role,
            sample_id=sample_id,
            fallback_signal=self.fallback_target,
            remaining_sample_calls=self._remaining_sample_calls(sample_id),
            remaining_total_calls=self._remaining_total_calls(),
            remaining_tokens=self._remaining_tokens(),
            circuit_open=self.circuit_open,
        )

    def _failure_outcome(
        self,
        sample_id: str,
        *,
        reason: str,
        timed_out: bool,
        tokens: int,
        elapsed_s: float,
    ) -> CallOutcome:
        """记录一次失败（token 已计入、calls_recorded 已加一）。"""
        self.failed_calls += 1
        self.total_failures += 1
        self.consecutive_failures += 1
        self.failures_by_reason[reason] = self.failures_by_reason.get(reason, 0) + 1
        if timed_out:
            self.timed_out_calls += 1
        cap_exceeded = self.per_call_max_tokens is not None and tokens > self.per_call_max_tokens
        if cap_exceeded:
            # MR-03：不管 timeout 先到还是 per-call cap 先到，只要 outcome 标 True 就计数。
            self.per_call_cap_exceeded_count += 1
        opened = False
        if not self.circuit_open:
            consecutive_hit = self.consecutive_failures >= self.max_consecutive_failures
            total_hit = (
                self.max_total_failures is not None and self.total_failures >= self.max_total_failures
            )
            if self._half_open_probe or consecutive_hit or total_hit:
                self.circuit_open = True
                self.circuit_open_count += 1
                opened = True
                self._circuit_opened_at = time.monotonic()
        self._half_open_probe = False
        self.degradation_count += 1
        self.fallback_signals[self.fallback_target] = self.fallback_signals.get(self.fallback_target, 0) + 1
        self._event(
            "call_failure",
            sample_id=sample_id,
            reason=reason,
            timed_out=timed_out,
            tokens=tokens,
            elapsed_s=elapsed_s,
            fallback=self.fallback_target,
            circuit_opened=opened,
        )
        if opened:
            self._event(
                "circuit_opened",
                sample_id=sample_id,
                consecutive_failures=self.consecutive_failures,
                total_failures=self.total_failures,
            )
        return CallOutcome(
            ok=False,
            reason=reason,
            role=self.role,
            sample_id=sample_id,
            timed_out=timed_out,
            circuit_opened=opened,
            circuit_open=self.circuit_open,
            consecutive_failures=self.consecutive_failures,
            total_failures=self.total_failures,
            tokens_used=self.tokens_used,
            total_budget_exceeded=self.tokens_used > self.max_total_tokens,
            per_call_token_cap_exceeded=cap_exceeded,
            fallback_signal=self.fallback_target,
        )

    # -- 调用准入 ---------------------------------------------------------

    def _maybe_half_open(self) -> None:
        """MR-04：冷却到期后放行一次半开探测（不直接恢复满额）。"""
        if not self.circuit_open or self._circuit_opened_at is None or self.cooldown_s <= 0:
            return
        if time.monotonic() - self._circuit_opened_at >= self.cooldown_s:
            self.circuit_open = False
            self._half_open_probe = True
            self.consecutive_failures = 0
            self._event("circuit_half_open", consecutive_failures=0, total_failures=self.total_failures)

    def _take_admission(self, sample_id: str, action: str,
                        reservation_id: Optional[str] = None) -> None:
        """MR-05：回执必须有对应的 begin_call 准入；带 reservation_id 时精确匹配该次准入。"""
        pending = self._pending_estimates.get(sample_id)
        if not pending:
            raise ValueError(
                f"no admitted call for sample '{sample_id}' before record_{action}; call begin_call first"
            )
        aids = self._pending_aids.get(sample_id) or []
        idx = 0
        if reservation_id not in (None, ""):
            try:
                idx = [str(a) for a in aids].index(str(reservation_id))
            except ValueError:
                raise ValueError(
                    f"unknown reservation_id {reservation_id!r} for sample '{sample_id}'"
                ) from None
        estimate = pending.pop(idx)
        if idx < len(aids):
            aids.pop(idx)
        if not pending:
            self._pending_estimates.pop(sample_id, None)
        if not aids:
            self._pending_aids.pop(sample_id, None)
        self._reserved_tokens = max(0, self._reserved_tokens - int(estimate))
        self._in_flight = max(0, self._in_flight - 1)

    @_budget_locked
    def begin_call(self, sample_id: str = "default", *, estimated_tokens: int = 0) -> CallDecision:
        """在发起一次模型调用前申请预算；拒绝时不消耗次数并返回 fallback 信号。"""
        sample_id = self._validate_sample_id(sample_id)
        estimated_tokens = _nonneg_int("estimated_tokens", estimated_tokens)

        self._maybe_half_open()
        if self.circuit_open:
            return self._reject(sample_id, "circuit_open")
        if self._half_open_probe and self._in_flight > 0:
            return self._reject(sample_id, "circuit_open")
        if self.per_sample_calls.get(sample_id, 0) >= self.sample_max_calls:
            return self._reject(sample_id, "sample_call_limit")
        if self.calls_allowed >= self.max_total_calls:
            return self._reject(sample_id, "total_call_limit")
        if self.per_call_max_tokens is not None and estimated_tokens > self.per_call_max_tokens:
            return self._reject(sample_id, "per_call_token_limit")
        if (self.tokens_used >= self.max_total_tokens
                or self.tokens_used + self._reserved_tokens + estimated_tokens > self.max_total_tokens):
            return self._reject(sample_id, "token_budget_exhausted")

        self.per_sample_calls[sample_id] = self.per_sample_calls.get(sample_id, 0) + 1
        self.calls_allowed += 1
        self._in_flight += 1
        self._reserved_tokens += estimated_tokens
        self._pending_estimates.setdefault(sample_id, []).append(estimated_tokens)
        self._admission_seq += 1
        self._pending_aids.setdefault(sample_id, []).append(self._admission_seq)
        self._event(
            "call_allowed",
            sample_id=sample_id,
            estimated_tokens=estimated_tokens,
            remaining_total_calls=self._remaining_total_calls(),
            remaining_tokens=self._remaining_tokens(),
        )
        return CallDecision(
            allowed=True,
            reason="allowed",
            role=self.role,
            sample_id=sample_id,
            fallback_signal=None,
            remaining_sample_calls=self._remaining_sample_calls(sample_id),
            remaining_total_calls=self._remaining_total_calls(),
            remaining_tokens=self._remaining_tokens(),
            circuit_open=False,
            reservation_id=str(self._admission_seq),
        )

    # -- 回执 -------------------------------------------------------------

    @_budget_locked
    def record_success(self, sample_id: str = "default", *, tokens: int = 0, elapsed_s: float = 0.0,
                       reservation_id: Optional[str] = None) -> CallOutcome:
        """回执一次成功调用；超时或 token 预算违规会被拒绝并给出 fallback 信号。"""
        sample_id = self._validate_sample_id(sample_id)
        tokens = _nonneg_int("tokens", tokens)
        elapsed_s = _nonneg_seconds("elapsed_s", elapsed_s)

        self._take_admission(sample_id, "success", reservation_id)
        self.calls_recorded += 1
        self._add_tokens(tokens)

        if elapsed_s > self.timeout_s:
            return self._failure_outcome(
                sample_id, reason="timeout", timed_out=True, tokens=tokens, elapsed_s=elapsed_s
            )
        if self.per_call_max_tokens is not None and tokens > self.per_call_max_tokens:
            return self._failure_outcome(
                sample_id,
                reason="per_call_token_cap_exceeded",
                timed_out=False,
                tokens=tokens,
                elapsed_s=elapsed_s,
            )
        if self.tokens_used > self.max_total_tokens:
            return self._failure_outcome(
                sample_id,
                reason="token_budget_exhausted",
                timed_out=False,
                tokens=tokens,
                elapsed_s=elapsed_s,
            )

        self.successful_calls += 1
        self.consecutive_failures = 0
        self._half_open_probe = False
        self._event(
            "call_success",
            sample_id=sample_id,
            tokens=tokens,
            elapsed_s=elapsed_s,
            circuit_open=self.circuit_open,
        )
        return CallOutcome(
            ok=True,
            reason="ok",
            role=self.role,
            sample_id=sample_id,
            timed_out=False,
            circuit_opened=False,
            circuit_open=self.circuit_open,
            consecutive_failures=self.consecutive_failures,
            total_failures=self.total_failures,
            tokens_used=self.tokens_used,
            total_budget_exceeded=False,
            per_call_token_cap_exceeded=False,
            fallback_signal=None,
        )

    @_budget_locked
    def record_failure(
        self,
        sample_id: str = "default",
        *,
        reason: str = "error",
        tokens: int = 0,
        elapsed_s: float = 0.0,
        reservation_id: Optional[str] = None,
    ) -> CallOutcome:
        """回执一次失败调用；失败/超时参与熔断计数并返回 fallback 信号。"""
        sample_id = self._validate_sample_id(sample_id)
        tokens = _nonneg_int("tokens", tokens)
        elapsed_s = _nonneg_seconds("elapsed_s", elapsed_s)
        if not isinstance(reason, str):
            raise ValueError("reason must be a string")
        reason = reason.strip()[:64] or "error"

        self._take_admission(sample_id, "failure", reservation_id)
        self.calls_recorded += 1
        self._add_tokens(tokens)

        timed_out = reason.casefold() == "timeout" or elapsed_s > self.timeout_s
        if timed_out:
            reason = "timeout"
        return self._failure_outcome(
            sample_id, reason=reason, timed_out=timed_out, tokens=tokens, elapsed_s=elapsed_s
        )

    @_budget_locked
    def record_timeout(
        self,
        sample_id: str = "default",
        *,
        elapsed_s: Optional[float] = None,
        tokens: int = 0,
        reservation_id: Optional[str] = None,
    ) -> CallOutcome:
        """回执一次超时（显式声明，即使 elapsed_s 未记录）；返回 fallback 信号。"""
        if elapsed_s is None:
            elapsed_s = self.timeout_s
        elapsed_s = _nonneg_seconds("elapsed_s", elapsed_s)
        tokens = _nonneg_int("tokens", tokens)
        return self.record_failure(
            sample_id, reason="timeout", tokens=tokens, elapsed_s=elapsed_s,
            reservation_id=reservation_id,
        )

    @_budget_locked
    def reset_circuit(self) -> bool:
        """手动复位熔断（半开由接入层控制）；返回复位前是否处于打开状态。"""
        was_open = self.circuit_open
        self.circuit_open = False
        self.consecutive_failures = 0
        self._circuit_opened_at = None
        self._half_open_probe = False
        self._event("circuit_reset", was_open=was_open)
        return was_open

    # -- 统计 / 审计 -------------------------------------------------------

    @_budget_locked
    def stats(self) -> Dict[str, Any]:
        """返回统计快照（纯 JSON 安全 dict，不含任何凭据）。"""
        return {
            "role": self.role,
            "limits": {
                "sample_max_calls": self.sample_max_calls,
                "max_total_calls": self.max_total_calls,
                "max_total_tokens": self.max_total_tokens,
                "timeout_s": self.timeout_s,
                "per_call_max_tokens": self.per_call_max_tokens,
                "max_consecutive_failures": self.max_consecutive_failures,
                "max_total_failures": self.max_total_failures,
            },
            "usage": {
                "calls_allowed": self.calls_allowed,
                "calls_recorded": self.calls_recorded,
                "successful_calls": self.successful_calls,
                "failed_calls": self.failed_calls,
                "timed_out_calls": self.timed_out_calls,
                "rejected_calls": self.rejected_calls,
                "tokens_used": self.tokens_used,
                "tokens_remaining": self._remaining_tokens(),
                "per_sample_calls": dict(self.per_sample_calls),
                "in_flight": self._in_flight,
            },
            "circuit": {
                "open": self.circuit_open,
                "consecutive_failures": self.consecutive_failures,
                "total_failures": self.total_failures,
                "open_count": self.circuit_open_count,
            },
            "degradation": {
                "degradation_count": self.degradation_count,
                "budget_exceeded_count": self.budget_exceeded_count,
                "call_token_cap_exceeded_count": self.per_call_cap_exceeded_count,
                "rejections_by_reason": dict(self.rejections_by_reason),
                "failures_by_reason": dict(self.failures_by_reason),
                "fallback_signals": dict(self.fallback_signals),
                "fallback_target": self.fallback_target,
            },
            "reservations": {
                "tokens": self._reserved_tokens,
                "pending_by_sample": {k: list(v) for k, v in self._pending_estimates.items()},
            },
            "cooldown_s": self.cooldown_s,
            "events_total": self._event_seq,
            "events_dropped": self._events_dropped,
        }

    @_budget_locked
    def audit_fragment(self, *, include_events: bool = True) -> Dict[str, Any]:
        """可嵌入调用审计/报告的片段（schema=model_role_call_audit/v1）。"""
        snapshot = self.stats()
        return {
            "schema": CALL_AUDIT_SCHEMA,
            "role": snapshot["role"],
            "fallback_target": self.fallback_target,
            "limits": snapshot["limits"],
            "usage": snapshot["usage"],
            "circuit": snapshot["circuit"],
            "degradation": snapshot["degradation"],
            "reservations": snapshot["reservations"],
            "cooldown_s": snapshot["cooldown_s"],
            "events_total": snapshot["events_total"],
            "events_dropped": snapshot["events_dropped"],
            "events": [dict(item) for item in self._events] if include_events else [],
        }

    @_budget_locked
    def snapshot(self) -> Dict[str, Any]:
        return self.stats()


__all__ = [
    "CALL_AUDIT_SCHEMA",
    "CallBudget",
    "CallDecision",
    "CallOutcome",
    "FALLBACK_DETERMINISTIC_REVIEW",
    "FALLBACK_HUMAN_REVIEW",
    "FALLBACK_HUMAN_REVIEW_NO_FACTS",
    "INDEPENDENCE_FACTORS",
    "MODEL_ROLES",
    "NON_MODEL_ROLES",
    "PERCEPTION_PRIMARY",
    "REGISTRY_AUDIT_SCHEMA",
    "REVIEW_FOCUSED",
    "REVIEW_ROLES",
    "REVIEW_SECONDARY",
    "ROLE_FIELDS",
    "RoleBudget",
    "RoleConfig",
    "RoleRegistry",
    "SCHEMA_VERSION",
    "SECOND_MODEL_ROLES",
    "assess_independence",
    "fallback_target",
    "load_role_config",
    "validate_roles_config",
]

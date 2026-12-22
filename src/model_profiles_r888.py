"""r888：多 API Key / 多模型档案 + 按任务用途勾选（识别 / 风险分析 / 统筹调度 AI）。

用户需求（17:55 + 18:02 补充）：
- 可以接多个 API Key（不止一个），能删除；删除后该 Key 的用途一并撤销，配置里不再保留它。
- 多个模型时给用户开关：哪些模型做图像识别（bbox / recognition）、哪些做风险分析（risk）、
  哪些两者都做；可多选。18:02 又补充第三类可选角色 orchestrator（统筹调度 AI）：
  用于反馈→prompt 提案、路由/兜底决策等，**不是必须**——不配也能跑，主调度仍是本地确定性代码。

存储：``configs/llm_profiles.json``（api_key 以 DPAPI/keyring 密文 token 落盘，已 gitignore，绝不提交/外传）。
    {
      "schema": "llm_profiles_v1",
      "profiles": [{
        "id": "p_xxx", "name": "...", "provider": "openai|anthropic|commandcode|zhipu|kimicode|ollama|custom",
        "base_url": "...", "model": "...", "api_key": "...", "protocol": "openai|anthropic",
        "tasks": {"recognition": true, "risk": true, "orchestrator": false},
        "enabled": true, "created_at": "...", "updated_at": "..."
      }],
      "active_default": "p_xxx"
    }

关键约定：
- ``load_profiles()`` 返回**内部原始数据（含 key）**，只给本模块/调用方内部用；对外一律用
  ``public_state()`` / ``list_profiles()`` / ``public_view()``，它们**永不回显 key**。
- ``profiles_for(task)`` 返回 public view（无 key），顺序 = 用户保存顺序（稳定，不按 active_default 重排）。
- ``to_dispatcher_candidates(task)`` 返回带 key 的 ``ProfileCandidate``（dict 子类）：
  ``c["api_key"]``/``c.get("api_key")``/``c.api_key`` 可取到 key（给 dispatcher 用），但底层 dict、
  ``repr``/``str``/``json.dumps`` 都不含 key；需要完整 settings dict 请显式调用 ``c.to_settings()``。
- 所有写操作：锁内读改写 + 临时文件 fsync + os.replace 原子替换 + 一份 ``.bak`` 备份；
  备份里**所有**档案的 api_key 一律清空；主文件里的 api_key 写盘前转 DPAPI/keyring token。
- POSIX 用 chmod 0600；Windows 用 icacls 去继承，仅当前用户 + SYSTEM + Administrators。
  已有旧 ``.bak`` 在下次保存时也会脱敏并收紧 ACL。
- 日志只记 id / provider / protocol / tasks / enabled / has_key 或字段名，**不记 key，也不记 key 片段**。
- 首次 load 且档案文件不存在时，从 ``configs/llm_config.json`` 迁移出一个 id="default" 的档案；
  档案迁移本身不改旧 llm_config（旧文件的 api_key 由 ``llm.load_llm_settings`` 首次读取时加密迁移）。
  用户删空档案后再次 load 不会自动“复活”。
"""

from __future__ import annotations

import copy
import csv
import ipaddress
import json
import logging
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional
from urllib.parse import urlsplit, urlunsplit

from secret_store_r896 import (
    SecretDecryptError,
    SecretStoreError,
    looks_like_protected_secret,
    protect_secret,
    unprotect_secret,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "configs"
DEFAULT_PATH = CONFIG_DIR / "llm_profiles.json"
DEFAULT_LLM_CONFIG = CONFIG_DIR / "llm_config.json"

SCHEMA = "llm_profiles_v1"
TASKS = ("recognition", "risk", "orchestrator")
PROVIDERS = ("openai", "anthropic", "commandcode", "zhipu", "kimicode", "ollama", "custom")
PROTOCOLS = ("openai", "anthropic")
DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
    "ollama": "http://localhost:11434/v1",
}
MASK = "***"
_MASK_SENTINELS = frozenset({"***", "********", "••••••••"})
_DEFAULT_TASKS = {"recognition": True, "risk": True, "orchestrator": False}  # orchestrator 可选，默认不勾
_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_PROVIDER_ALIASES = {"claude": "anthropic"}
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0", "host.docker.internal"}
_ANTHROPIC_PROVIDERS = {"anthropic", "claude", "anthropic_api", "anthropic-messages", "anthropic_messages"}

_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()
_REPAIRED_PATHS: set[str] = set()


class ProfileError(ValueError):
    """模型档案校验/操作错误。错误消息不含 api_key 原值。"""


class ProfileNotFound(ProfileError):
    """按 id 找不到档案。"""


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _lock_for(path: "Path | str") -> threading.RLock:
    key = str(Path(path).resolve())
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCKS[key] = lock
        return lock


def _resolve_path(path: Optional[Any]) -> Path:
    return Path(path) if path is not None else DEFAULT_PATH


def _resolve_config_path(path: Path, config_path: Optional[Any]) -> Path:
    """默认与档案文件同目录的 llm_config.json（临时目录测试不会误读仓库真实配置）。"""
    return Path(config_path) if config_path is not None else path.parent / "llm_config.json"


def _is_local_url(base_url: Any) -> bool:
    try:
        host = (urlsplit(str(base_url or "")).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if not host:
        return False
    if host in _LOCAL_HOSTS:
        return True
    # 只能信任真正的回环 IP；不能把 127.evil.example / foo.local 这类域名当作本机。
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _is_insecure_remote_url(base_url: Any) -> bool:
    """http:// 且非明确本机地址：会把 API Key 与图片明文发到外部。"""
    try:
        scheme = urlsplit(str(base_url or "")).scheme.lower()
    except ValueError:
        return False
    return scheme == "http" and not _is_local_url(base_url)


def _infer_protocol(provider: Any, base_url: Any) -> str:
    """按 provider / base_url 推断协议：anthropic 或 openai。

    命中任意一条即 Anthropic：provider 是 anthropic/claude 系；host 是 anthropic.com 或其子域；
    base_url 路径以 /messages 结尾（用户把完整 Messages 端点贴进来）。其余一律 OpenAI 兼容。
    """
    name = str(provider or "").strip().lower()
    if name in _ANTHROPIC_PROVIDERS:
        return "anthropic"
    try:
        parts = urlsplit(str(base_url or "").strip())
        host = (parts.hostname or "").lower()
        path = (parts.path or "").rstrip("/").lower()
    except ValueError:
        return "openai"
    if host == "anthropic.com" or host.endswith(".anthropic.com"):
        return "anthropic"
    if path.endswith("/messages"):
        return "anthropic"
    return "openai"


def infer_protocol(provider: Any, base_url: Any) -> str:
    """公开的协议推断（返回 ``"openai"`` 或 ``"anthropic"``）。"""
    return _infer_protocol(provider, base_url)


def _would_auto_anthropic(provider: Any, base_url: Any) -> bool:
    """与 ``llm.OpenAICompatibleVisionLLM.__new__`` 的自动切换条件保持一致。

    仅用于 ``build_llm_callable``：用户显式把 protocol 设为 openai、但 provider/base_url
    长得像 Anthropic 时，绕过旧的自动切换，尊重档案里的 protocol。
    """
    name = str(provider or "").strip().lower()
    if name in _ANTHROPIC_PROVIDERS:
        return True
    try:
        host = (urlsplit(str(base_url or "")).hostname or "").lower()
    except ValueError:
        return False
    return host == "anthropic.com" or host.endswith(".anthropic.com")


def _origin(base_url: Any) -> tuple[str, str, Optional[int]]:
    try:
        parts = urlsplit(str(base_url or "").strip())
        scheme = parts.scheme.lower()
        try:
            port = parts.port
        except ValueError:
            port = None
        # None 与显式默认端口是同一源站（如 https://h / https://h:443）。
        if port is None:
            port = 443 if scheme == "https" else 80 if scheme == "http" else None
        return (scheme, (parts.hostname or "").lower().rstrip("."), port)
    except ValueError:
        return ("", "", None)


def _scrub_secret(text: Any, secret: str = "") -> str:
    """把错误文本里的 key / Authorization 片段擦成 ***（只用于对外返回的错误字符串）。"""
    out = str(text or "")
    if secret:
        out = out.replace(secret, MASK)
    out = re.sub(r"(?i)(bearer\s+)[^\s,;\"']+", r"\1" + MASK, out)
    out = re.sub(r"(?i)(x-api-key\s*[:=]\s*)[^\s,;\"']+", r"\1" + MASK, out)
    return out


# ---------------------------------------------------------------------------
# 校验 / 规范化
# ---------------------------------------------------------------------------


def validate_base_url(base_url: Any, *, allow_insecure_remote: bool = False) -> str:
    """校验并规范化 base_url（返回去掉末尾 / 的规范形式）。错误消息不回显原值。

    默认拒绝远程 http://（API Key 与图片会明文出网）；读取历史档案时由调用方传
    ``allow_insecure_remote=True``，让它可读但在 public_view 中不可用并告警。
    """
    if not isinstance(base_url, str):
        raise ProfileError("base_url 必须是字符串")
    raw = base_url.strip()
    if not raw:
        raise ProfileError("base_url 不能为空")
    if len(raw) > 2048:
        raise ProfileError("base_url 过长（最多 2048 字符）")
    if any(ord(ch) < 32 or ch.isspace() for ch in raw):
        raise ProfileError("base_url 不能包含空白或控制字符")
    if "\\" in raw:
        raise ProfileError("base_url 不能包含反斜杠")
    try:
        parts = urlsplit(raw)
        _ = parts.port  # 端口不是数字时抛 ValueError
    except ValueError:
        raise ProfileError("base_url 格式不合法（检查主机/端口）") from None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise ProfileError("base_url 必须以 http:// 或 https:// 开头")
    if parts.username is not None or parts.password is not None:
        raise ProfileError("base_url 不能内嵌用户名或密码（凭据请填在 api_key）")
    if not parts.hostname:
        raise ProfileError("base_url 缺少主机名")
    if parts.query or parts.fragment:
        raise ProfileError("base_url 不能包含查询串或 # 片段")
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/")
    normalized = urlunsplit((scheme, netloc, path, "", ""))
    if (not allow_insecure_remote and _is_insecure_remote_url(normalized)
            and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1"):
        raise ProfileError("远程端点必须使用 https://（本机回环地址可用 http://）；明文传输会泄露 API Key 与图片")
    return normalized


def _clean_name(value: Any) -> str:
    if not isinstance(value, str):
        raise ProfileError("name 必须是字符串")
    text = value.strip()
    if not text:
        raise ProfileError("name 不能为空")
    if len(text) > 80:
        raise ProfileError("name 过长（最多 80 字符）")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise ProfileError("name 不能包含控制字符")
    return text


def _clean_model(value: Any) -> str:
    if not isinstance(value, str):
        raise ProfileError("model 必须是字符串")
    text = value.strip()
    if not text:
        raise ProfileError("model 不能为空")
    if len(text) > 200:
        raise ProfileError("model 过长（最多 200 字符）")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise ProfileError("model 不能包含控制字符")
    return text


def _clean_api_key(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ProfileError("api_key 必须是字符串")
    key = value.strip()
    if any(ch in key for ch in ("\r", "\n", "\t", "\0")):
        raise ProfileError("api_key 不能包含换行或控制字符")
    if len(key) > 8192:
        raise ProfileError("api_key 过长（最多 8192 字符）")
    return key


def _clean_provider(value: Any, *, strict: bool) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ProfileError("provider 不能为空")
    name = value.strip().lower()
    name = _PROVIDER_ALIASES.get(name, name)
    if name in PROVIDERS:
        return name
    if strict:
        raise ProfileError("provider 必须是以下之一：" + " / ".join(PROVIDERS))
    # 读取旧配置 / 旧文件时，不在枚举内的 provider 一律归 custom（保证落盘 schema 合规）
    return "custom"


def _as_bool(value: Any, field: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"true", "1", "yes", "y", "on"}:
            return True
        if text in {"false", "0", "no", "n", "off"}:
            return False
    raise ProfileError(f"{field} 必须是布尔值")


def _normalize_tasks(tasks: Any, *, default: Optional[Mapping[str, Any]] = None) -> dict[str, bool]:
    """把 tasks 规范成 ``{"recognition": bool, "risk": bool, "orchestrator": bool}``。

    - None：用 default（add_profile 默认 recognition+risk 开、orchestrator 关）；
    - Mapping：缺的键按 False；
    - 字符串：``all``/``*``=三项全开，``both``=识别+风险（兼容旧语义），``none``/空=全关，
      也可写 ``"recognition,risk"`` / ``"recognition+orchestrator"``；
    - 列表/集合：命中项为 True。
    """
    if tasks is None:
        base = _DEFAULT_TASKS if default is None else default
        return {t: bool(base.get(t, False)) for t in TASKS}
    if isinstance(tasks, Mapping):
        unknown = sorted(str(k) for k in tasks if k not in TASKS)
        if unknown:
            raise ProfileError("tasks 含未知任务：" + ", ".join(unknown))
        return {t: _as_bool(tasks.get(t, False), f"tasks.{t}") for t in TASKS}
    if isinstance(tasks, str):
        raw = tasks.strip().lower()
        if raw in {"", "none"}:
            return {t: False for t in TASKS}
        if raw in {"all", "*", "all_three"}:
            return {t: True for t in TASKS}
        if raw == "both":
            return {"recognition": True, "risk": True, "orchestrator": False}
        names = [x.strip() for x in raw.replace("+", ",").split(",") if x.strip()]
    elif isinstance(tasks, (bytes, bytearray)):
        raise ProfileError("tasks 必须是 dict、任务名列表或字符串")
    else:
        try:
            names = [str(x).strip().lower() for x in tasks]
        except TypeError:
            raise ProfileError("tasks 必须是 dict、任务名列表或字符串") from None
    unknown = sorted({n for n in names if n not in TASKS})
    if unknown:
        raise ProfileError("tasks 含未知任务：" + ", ".join(unknown))
    return {t: t in names for t in TASKS}


def _selected_tasks(tasks: Mapping[str, Any]) -> list[str]:
    return [t for t in TASKS if bool(tasks.get(t))]


def _coerce_profile(raw: Any, *, strict: bool, now: Optional[str] = None) -> dict[str, Any]:
    """校验/规范化单个 profile；返回只含 schema 字段的 dict（顺序固定）。"""
    if not isinstance(raw, Mapping):
        raise ProfileError("profile 必须是对象")
    raw_id = raw.get("id")
    if not isinstance(raw_id, str) or not raw_id.strip():
        raise ProfileError("profile.id 不能为空")
    pid = raw_id.strip()
    if not _ID_RE.fullmatch(pid):
        raise ProfileError("profile.id 只能由字母、数字、_ . - 组成（1-64 位，字母/数字开头）")

    name_raw = raw.get("name")
    if name_raw is None and not strict:
        name = pid
    else:
        name = _clean_name(name_raw)

    provider = _clean_provider(raw.get("provider"), strict=strict)
    base_url = validate_base_url(raw.get("base_url"), allow_insecure_remote=True)
    model = _clean_model(raw.get("model"))
    api_key = _clean_api_key(raw.get("api_key"))

    proto_raw = raw.get("protocol")
    if isinstance(proto_raw, str) and proto_raw.strip():
        protocol = proto_raw.strip().lower()
        if protocol not in PROTOCOLS:
            if strict:
                raise ProfileError("protocol 必须是 openai 或 anthropic")
            protocol = _infer_protocol(provider, base_url)
    else:
        protocol = _infer_protocol(provider, base_url)

    tasks = _normalize_tasks(raw.get("tasks"))
    enabled_raw = raw.get("enabled", True)
    enabled = True if enabled_raw is None else _as_bool(enabled_raw, "enabled")
    if not any(tasks.values()):
        enabled = False  # 三项全不勾 → 标 disabled

    stamp = now or _now_iso()
    created = raw.get("created_at") or stamp
    updated = raw.get("updated_at") or created
    if not isinstance(created, str):
        created = str(created)
    if not isinstance(updated, str):
        updated = str(updated)

    return {
        "id": pid,
        "name": name,
        "provider": provider,
        "base_url": base_url,
        "model": model,
        "api_key": api_key,
        "protocol": protocol,
        "tasks": tasks,
        "enabled": bool(enabled),
        "created_at": created,
        "updated_at": updated,
    }


def _validate_store(data: Any) -> dict[str, Any]:
    if not isinstance(data, Mapping):
        raise ProfileError("模型档案顶层必须是 JSON 对象")
    schema = data.get("schema")
    if schema != SCHEMA:
        raise ProfileError(f"不支持的模型档案 schema：{schema!r}（期望 {SCHEMA}）")
    raw_profiles = data.get("profiles")
    if not isinstance(raw_profiles, list):
        raise ProfileError("profiles 必须是列表")
    now = _now_iso()
    profiles: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw_profiles:
        profile = _coerce_profile(item, strict=False, now=now)
        if profile["id"] in seen:
            raise ProfileError(f"profile.id 重复：{profile['id']}")
        seen.add(profile["id"])
        profiles.append(profile)
    active = data.get("active_default")
    if not isinstance(active, str) or active not in seen:
        active = profiles[0]["id"] if profiles else None
    return {"schema": SCHEMA, "profiles": profiles, "active_default": active}


def _find_index(data: Mapping[str, Any], profile_id: Any) -> int:
    pid = str(profile_id) if profile_id is not None else ""
    for idx, profile in enumerate(data.get("profiles") or []):
        if profile.get("id") == pid:
            return idx
    raise ProfileNotFound(f"未找到模型档案：{pid[:80]}")


# ---------------------------------------------------------------------------
# 对外视图（永不回显 key）
# ---------------------------------------------------------------------------


def public_view(profile: Mapping[str, Any]) -> dict[str, Any]:
    """把单个 profile 变成可安全返回给 UI/日志/报告的对象：**不含 api_key 原值**。"""
    if not isinstance(profile, Mapping):
        raise ProfileError("profile 必须是对象")
    tasks = _normalize_tasks(profile.get("tasks"))
    key = str(profile.get("api_key") or "")
    has_key = bool(key)
    enabled = bool(profile.get("enabled", False))
    local = _is_local_url(profile.get("base_url"))
    insecure_remote = _is_insecure_remote_url(profile.get("base_url"))
    selected = _selected_tasks(tasks)
    warnings: list[str] = []
    if not selected:
        warnings.append("三项任务都未勾选：该档案已标为 disabled，不会参与任何任务")
    if not has_key and not local:
        warnings.append("未配置 API Key：该档案不可调用")
    if insecure_remote:
        warnings.append("远程地址使用 http://，API Key 与图片将明文传输；请改用 https://")
    return {
        "id": profile.get("id"),
        "name": profile.get("name"),
        "provider": profile.get("provider"),
        "base_url": profile.get("base_url"),
        "model": profile.get("model"),
        "protocol": profile.get("protocol"),
        "tasks": tasks,
        "enabled": enabled,
        "created_at": profile.get("created_at"),
        "updated_at": profile.get("updated_at"),
        # ---- 以下为派生展示字段，绝不包含 key 原值 ----
        "api_key_masked": MASK if has_key else "",
        "has_key": has_key,
        "selected_tasks": selected,
        "usable": bool(enabled and selected and (has_key or local) and not insecure_remote),
        "warnings": warnings,
    }


def _view_with_warnings(profile: Mapping[str, Any], extra: Iterable[str]) -> dict[str, Any]:
    view = public_view(profile)
    merged = list(view.get("warnings") or [])
    for item in extra or ():
        if item and item not in merged:
            merged.append(item)
    view["warnings"] = merged
    return view


def _summary_of(data: Mapping[str, Any]) -> dict[str, Any]:
    profiles = list(data.get("profiles") or [])
    enabled = [p for p in profiles if p.get("enabled")]
    rec = [p for p in enabled if (p.get("tasks") or {}).get("recognition")]
    risk = [p for p in enabled if (p.get("tasks") or {}).get("risk")]
    orch = [p for p in enabled if (p.get("tasks") or {}).get("orchestrator")]
    both = [p for p in enabled if (p.get("tasks") or {}).get("recognition") and (p.get("tasks") or {}).get("risk")]
    return {
        "total": len(profiles),
        "enabled": len(enabled),
        "disabled": len(profiles) - len(enabled),
        "recognition": len(rec),
        "risk": len(risk),
        "orchestrator": len(orch),
        "both": len(both),  # 识别 + 风险都勾（不要求 orchestrator）
        "all_three": sum(
            1 for p in enabled
            if all((p.get("tasks") or {}).get(t) for t in TASKS)
        ),
        "neither": sum(1 for p in profiles if not any((p.get("tasks") or {}).values())),
        "with_key": sum(1 for p in profiles if p.get("api_key")),
        "active_default": data.get("active_default"),
    }


# ---------------------------------------------------------------------------
# 存储：原子写 + 备份
# ---------------------------------------------------------------------------


def _dump_json(data: Mapping[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _profile_secret_account(profile_id: Any) -> str:
    return f"profile:{profile_id or 'unknown'}"


def _decrypt_profile_api_key(value: Any, profile_id: Any) -> str:
    """DPAPI/keyring/env token -> plaintext; damaged token -> '' (never ciphertext-as-key)."""
    if not isinstance(value, str):
        return value
    token = value.strip()
    if not token:
        return ""
    if not looks_like_protected_secret(token):
        return token  # legacy plaintext, migrated by the caller
    try:
        return unprotect_secret(token, account=_profile_secret_account(profile_id))
    except SecretDecryptError:
        logger.warning("profile_api_key_unreadable id=%s reason=secret_decrypt_error", profile_id)
        return ""


def _decrypt_store_for_memory(data: Any) -> tuple[Any, bool]:
    """Return a copy with api_key decrypted + whether the file had legacy plaintext keys."""
    if not isinstance(data, dict):
        return data, False
    out = copy.deepcopy(data)
    had_plaintext = False
    profiles = out.get("profiles")
    if isinstance(profiles, list):
        for item in profiles:
            if not isinstance(item, dict):
                continue
            key = item.get("api_key")
            if isinstance(key, str) and key.strip():
                text = key.strip()
                if text.startswith("env:v1:"):
                    continue  # R2-SM-02：环境变量引用不是明文 key，不能标成待加密明文
                if looks_like_protected_secret(text):
                    item["api_key"] = _decrypt_profile_api_key(text, item.get("id"))
                else:
                    had_plaintext = True
    return out, had_plaintext


def _encrypt_store_for_disk(data: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy safe to write: every plaintext non-empty api_key becomes a token."""
    out = copy.deepcopy(dict(data))
    for item in out.get("profiles") or []:
        if not isinstance(item, dict):
            continue
        key = item.get("api_key")
        if not isinstance(key, str) or not key.strip():
            continue
        text = key.strip()
        if text.startswith("env:v1:"):
            # R2-SM-02：env:v1:NAME 是“只读环境变量引用”，任意保存都必须保持引用原样，
            # 不能把解析出的值加密写回文件（否则环境变量轮换失效、引用被固化）。
            item["api_key"] = text
            continue
        if looks_like_protected_secret(text):
            item["api_key"] = text
            continue
        try:
            item["api_key"] = protect_secret(text, account=_profile_secret_account(item.get("id")))
        except SecretStoreError as exc:
            raise ProfileError(
                "无法安全保存 API Key：当前系统没有可用的加密存储（拒绝写入明文）"
            ) from exc
    return out


@lru_cache(maxsize=1)
def _current_windows_user_sid() -> str:
    """当前 Windows 用户的字符串 SID；查询失败返回空串。"""
    if os.name != "nt":
        return ""
    try:
        proc = subprocess.run(
            ["whoami", "/user", "/fo", "csv", "/nh"],
            capture_output=True, text=True, errors="replace", timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False,
        )
        for line in (proc.stdout or "").splitlines():
            row = next(csv.reader([line]), [])
            if len(row) >= 2 and row[1].strip().startswith("S-1-"):
                return row[1].strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def _harden_windows_acl(path: Path) -> None:
    """去掉继承，只给当前用户、SYSTEM、Administrators 完全控制（避免 chmod 在 Windows 失效）。"""
    sid = _current_windows_user_sid()
    principal = f"*{sid}" if sid else ""
    if not principal:
        domain = (os.environ.get("USERDOMAIN") or "").strip()
        user = (os.environ.get("USERNAME") or "").strip()
        if user:
            principal = f"{domain}\\{user}" if domain else user
    if not principal:
        raise OSError("无法确定当前 Windows 用户，拒绝写入未收紧 ACL 的模型档案")
    args = [
        "icacls", str(path), "/inheritance:r", "/grant:r",
        f"{principal}:(F)", "*S-1-5-18:(F)", "*S-1-5-32-544:(F)",
    ]
    try:
        proc = subprocess.run(
            args, capture_output=True, text=True, errors="replace", timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise OSError("icacls 调用失败，无法收紧模型档案 ACL") from exc
    if proc.returncode != 0:
        raise OSError(f"icacls 收紧模型档案 ACL 失败（exit {proc.returncode}）")


def _restrict_file_access(path: Path, mode: int = 0o600) -> None:
    """POSIX 用 chmod；Windows 用 icacls 设置真实 DACL（chmod 在那里不收紧 ACL）。"""
    if os.name == "nt":
        _harden_windows_acl(path)
        return
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def _atomic_write_text(target: Path, text: str, mode: int = 0o600) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            # 先收紧临时文件 ACL，再往里面写可能含明文 Key 的内容，避免竞态窗口。
            _restrict_file_access(tmp, mode)
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
        _restrict_file_access(target, mode)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _backup_text_for(old_text: str, redact_ids: Iterable[str] = ()) -> Optional[str]:
    """生成备份文本：清空**所有**档案的 api_key；旧内容不是档案 JSON 时返回 None。"""
    try:
        old_data = json.loads(old_text)
    except (ValueError, TypeError):
        return None
    if not isinstance(old_data, dict) or not isinstance(old_data.get("profiles"), list):
        return None
    for item in old_data["profiles"]:
        if isinstance(item, dict) and item.get("api_key"):
            item["api_key"] = ""
    return _dump_json(old_data)


def _scrub_existing_backup(backup_path: Path, redact_ids: Iterable[str] = ()) -> None:
    """兜底清理已存在的旧 .bak（包括 backup=False 的迁移路径）：清掉其明文 key。"""
    if not backup_path.is_file():
        return
    try:
        text = backup_path.read_text(encoding="utf-8")
        cleaned = _backup_text_for(text)
    except OSError:
        return
    if cleaned is not None and cleaned != text:
        _atomic_write_text(backup_path, cleaned)


def save_profiles(
    data: Mapping[str, Any],
    path: Optional[Any] = None,
    *,
    backup: bool = True,
    redact_ids: Iterable[str] = (),
) -> dict[str, Any]:
    """校验后原子写盘；写前把旧文件备份为 ``<name>.bak``。

    备份文本会清空**所有**档案的 api_key；主文件仍保留明文 key（用户接受的设计）。
    ``redact_ids`` 仅为兼容旧调用保留，不再依赖具体 id。
    返回规范化后的 data（含 key，仅内部用）。
    """
    target = _resolve_path(path)
    normalized = _validate_store(data)
    _ = redact_ids  # compatibility: all profiles' keys are redacted from backups now
    with _lock_for(target):
        old_text: Optional[str] = None
        try:
            if target.is_file():
                old_text = target.read_text(encoding="utf-8")
        except OSError:
            old_text = None
        backup_path = target.with_name(target.name + ".bak")
        if backup and old_text is not None:
            btext = _backup_text_for(old_text)
            if btext is not None:
                _atomic_write_text(backup_path, btext)
            else:
                logger.warning("profile_backup_skipped reason=invalid_or_unrecognized_json path=%s", backup_path)
        _atomic_write_text(target, _dump_json(_encrypt_store_for_disk(normalized)))
        # 已有的旧 .bak 也要脱敏/收紧 ACL（即使本次 backup=False 未重写备份）。
        if backup_path.is_file():
            _scrub_existing_backup(backup_path)
            _restrict_file_access(backup_path, 0o600)
    return normalized


def _repair_existing_security_once(target: Path) -> None:
    """升级兼容：旧版写出的主文件/.bak 是继承 ACL，首次读取时补收紧并脱敏旧 .bak。

    每个进程、每个 store 路径只做一次；失败只记录 warning，不让读取失败。
    """
    if os.name != "nt":
        return
    cache_key = str(target)
    with _LOCKS_GUARD:
        if cache_key in _REPAIRED_PATHS:
            return
    try:
        if target.is_file():
            _restrict_file_access(target, 0o600)
        backup_path = target.with_name(target.name + ".bak")
        if backup_path.is_file():
            _scrub_existing_backup(backup_path)
            _restrict_file_access(backup_path, 0o600)
    except OSError as exc:
        logger.warning("profile_acl_repair_failed path=%s detail=%s", target, exc)
        return
    with _LOCKS_GUARD:
        _REPAIRED_PATHS.add(cache_key)


def _read_store_file(target: Path) -> dict[str, Any]:
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError:
        raise ProfileError(f"读取模型档案失败：{target}") from None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProfileError(f"模型档案不是合法 JSON：{target}（第 {exc.lineno} 行）") from None
    memory_data, had_plaintext = _decrypt_store_for_memory(data)
    normalized = _validate_store(memory_data)
    if had_plaintext:
        # 读旧明文 -> 写回加密（save_profiles 会把旧文的 key 从 .bak 清掉）
        try:
            save_profiles(normalized, target, backup=True)
        except (SecretStoreError, OSError, ProfileError) as exc:
            logger.warning("profile_key_migration_failed reason=%s", type(exc).__name__)
    return normalized


def _migrate_profile_from_config(cfg: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    """把旧 ``llm_config.json`` 转成一个 profile（id 固定 "default"）；无有效配置返回 None。"""
    provider_raw = cfg.get("provider")
    provider = _clean_provider("openai" if provider_raw in (None, "") else provider_raw, strict=False)
    base_raw = cfg.get("base_url")
    base_text = base_raw.strip() if isinstance(base_raw, str) else ""
    model_raw = cfg.get("model")
    model_text = model_raw.strip() if isinstance(model_raw, str) else ""
    # 完全空的旧配置（{} 或只有默认 provider）：视为“没有配置”，不生成空壳档案
    if not model_text and not base_text and not cfg.get("api_key"):
        return None
    if not base_text and provider in DEFAULT_BASE_URLS:
        base_text = DEFAULT_BASE_URLS[provider]
    if not base_text and not model_text:
        return None
    if not model_text:
        raise ProfileError("llm_config 缺少 model，跳过迁移")
    if not base_text:
        raise ProfileError("llm_config 缺少 base_url，跳过迁移")
    # 历史 llm_config 可能仍是 http 远程地址：先允许迁移进来（随后 public_view
    # 会告警并置 unusable，调度/调用也会跳过），不要因此把整次迁移变成空档案。
    base_url = validate_base_url(base_text, allow_insecure_remote=True)
    # 只从 llm_config 文件迁移 key；**不把环境变量/.env 里的 key 写进新文件**
    raw_key = cfg.get("api_key")
    if isinstance(raw_key, str) and looks_like_protected_secret(raw_key.strip()):
        try:
            raw_key = unprotect_secret(raw_key, account="llm_config")
        except SecretDecryptError:
            logger.warning("profile_migration_key_unreadable reason=secret_decrypt_error")
            raw_key = ""
    api_key = _clean_api_key(raw_key)
    protocol_raw = cfg.get("protocol")
    if isinstance(protocol_raw, str) and protocol_raw.strip().lower() in PROTOCOLS:
        protocol = protocol_raw.strip().lower()
    else:
        protocol = _infer_protocol(provider, base_url)
    now = _now_iso()
    return {
        "id": "default",
        "name": "默认模型（迁移自模型设置）",
        "provider": provider,
        "base_url": base_url,
        "model": _clean_model(model_text),
        "api_key": api_key,
        "protocol": protocol,
        # orchestrator 是新可选角色，迁移不擅自开启
        "tasks": {"recognition": True, "risk": True, "orchestrator": False},
        "enabled": True,
        "created_at": now,
        "updated_at": now,
    }


def migrate_from_llm_config(
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
    *,
    force: bool = False,
) -> dict[str, Any]:
    """从旧 ``llm_config.json`` 迁移一个 id="default" 的档案；**不修改原文件**。

    只在“首次 load”（档案文件不存在）时由 ``load_profiles`` 自动调用。规则：
    - 档案文件已有 profiles → 不迁移（reason="store_exists"），永远不覆盖/追加；
    - 档案文件存在但为空（用户删空）→ 不自动迁移（reason="store_empty"）；显式 ``force=True`` 才重建；
    - 无旧配置 / 旧配置为空 / 旧配置非法 → **不写 store**（不生成空档案），返回对应 reason
      且不抛错；下次 load 会再尝试迁移，直到旧配置可用或用户主动创建档案。
    - 已存在且 ``profiles=[]`` 的 store（用户主动删空）仍返回 ``store_empty``，只有 force 才迁；
    - 旧配置文件只读，字节不变。

    返回：``{"migrated": bool, "reason": str, "profile_id": str|None, "total": int, ...}``。
    """
    target = _resolve_path(path)
    cfg_path = _resolve_config_path(target, config_path)
    with _lock_for(target):
        existed = target.exists()
        data: dict[str, Any]
        if existed:
            data = _read_store_file(target)
            if data["profiles"]:
                return {
                    "migrated": False, "reason": "store_exists", "profile_id": None,
                    "total": len(data["profiles"]), "config_path": str(cfg_path),
                }
            if not force:
                return {
                    "migrated": False, "reason": "store_empty", "profile_id": None,
                    "total": 0, "config_path": str(cfg_path),
                }
        else:
            data = {"schema": SCHEMA, "profiles": [], "active_default": None}

        result: dict[str, Any] = {
            "migrated": False, "reason": "no_llm_config", "profile_id": None,
            "total": len(data["profiles"]), "config_path": str(cfg_path),
        }

        def _finish_empty(reason: str) -> dict[str, Any]:
            result["reason"] = reason
            return result

        if not cfg_path.is_file():
            return _finish_empty("no_llm_config")
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("profile_migration_skipped reason=invalid_llm_config path=%s", cfg_path)
            return _finish_empty("invalid_llm_config")
        if not isinstance(cfg, Mapping):
            return _finish_empty("invalid_llm_config")
        try:
            profile = _migrate_profile_from_config(cfg)
        except ProfileError as exc:
            logger.warning("profile_migration_skipped reason=invalid_llm_config detail=%s", exc)
            return _finish_empty("invalid_llm_config")
        if profile is None:
            return _finish_empty("empty_llm_config")

        data["profiles"].append(profile)
        data["active_default"] = profile["id"]
        save_profiles(data, target, backup=existed)
        logger.info(
            "profile_migrated id=default provider=%s protocol=%s enabled=%s has_key=%s",
            profile["provider"], profile["protocol"], profile["enabled"], bool(profile["api_key"]),
        )
        result.update({
            "migrated": True, "reason": "ok", "profile_id": profile["id"],
            "total": 1, "enabled": profile["enabled"], "has_key": bool(profile["api_key"]),
        })
        return result


def load_profiles(path: Optional[Any] = None, config_path: Optional[Any] = None) -> dict[str, Any]:
    """读取档案（**含 key，内部用**）。首次且文件不存在时自动从旧 llm_config 迁移。

    返回规范化 data：``{"schema": "llm_profiles_v1", "profiles": [...], "active_default": ...}``。
    对外/给 UI 请用 ``public_state()`` / ``list_profiles()``。
    """
    target = _resolve_path(path)
    with _lock_for(target):
        if not target.exists():
            migrate_from_llm_config(target, _resolve_config_path(target, config_path))
            if not target.exists():
                # 迁移失败/无旧配置时不写空 store；仍返回空 data，之后可重试。
                return {"schema": SCHEMA, "profiles": [], "active_default": None}
        _repair_existing_security_once(target)
        return _read_store_file(target)


# ---------------------------------------------------------------------------
# 对外只读 API
# ---------------------------------------------------------------------------


def public_state(path: Optional[Any] = None, config_path: Optional[Any] = None) -> dict[str, Any]:
    """给 GET /api/profiles 用的完整公开状态：profiles（无 key）+ active_default + summary。"""
    data = load_profiles(path, config_path)
    return {
        "schema": SCHEMA,
        "profiles": [public_view(p) for p in data["profiles"]],
        "active_default": data["active_default"],
        "summary": _summary_of(data),
    }


def list_profiles(path: Optional[Any] = None, config_path: Optional[Any] = None) -> list[dict[str, Any]]:
    """按保存顺序返回 public view 列表（无 key）。"""
    data = load_profiles(path, config_path)
    return [public_view(p) for p in data["profiles"]]


def get_profile(
    profile_id: Any,
    *,
    include_key: bool = False,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> dict[str, Any]:
    """按 id 取单个档案；默认返回 public view。``include_key=True`` 仅限内部使用。"""
    data = load_profiles(path, config_path)
    idx = _find_index(data, profile_id)
    profile = data["profiles"][idx]
    return copy.deepcopy(profile) if include_key else public_view(profile)


def profiles_for(
    task: str,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> list[dict[str, Any]]:
    """返回 enabled 且勾了 ``task`` 的档案 **public view**，顺序 = 用户保存顺序（稳定）。

    task ∈ {"recognition", "risk", "orchestrator"}；不再检查 key（key 可用性看 has_key/usable，
    dispatcher 用 ``to_dispatcher_candidates(task, require_key=True)`` 过滤）。
    """
    if task not in TASKS:
        raise ProfileError("task 必须是以下之一：" + " / ".join(TASKS))
    data = load_profiles(path, config_path)
    return [
        public_view(p) for p in data["profiles"]
        if p.get("enabled") and (p.get("tasks") or {}).get(task)
    ]


def summary(path: Optional[Any] = None, config_path: Optional[Any] = None) -> dict[str, Any]:
    """计数：total / enabled / disabled / recognition / risk / orchestrator / both / all_three /
    neither / with_key / active_default。任务计数只算 enabled 且勾了该任务的档案。"""
    return _summary_of(load_profiles(path, config_path))


# ---------------------------------------------------------------------------
# 写操作：add / update / delete / set_tasks / set_enabled / set_active_default
# ---------------------------------------------------------------------------


def _new_profile_id(existing: Iterable[str]) -> str:
    used = set(existing)
    for _ in range(32):
        candidate = "p_" + secrets.token_hex(6)
        if candidate not in used:
            return candidate
    raise ProfileError("无法生成唯一 profile.id，请重试")


def add_profile(
    name: Any,
    provider: Any,
    base_url: Any,
    model: Any,
    api_key: Any = "",
    protocol: Optional[str] = None,
    tasks: Any = None,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
    id: Optional[str] = None,
    enabled: Optional[bool] = None,
) -> dict[str, Any]:
    """新增一个模型档案，返回 public view（无 key）。

    - ``provider`` 必须在 ``PROVIDERS`` 内；``base_url`` 为空时 openai/anthropic/ollama 用默认地址；
    - ``protocol`` 省略时按 provider/base_url 推断；显式传入则严格校验；
    - ``tasks`` 省略：recognition=True, risk=True, orchestrator=False；三项全 False → enabled=False；
    - ``id`` 省略自动生成 ``p_<12hex>``；显式 id 重复会报 ProfileError；
    - ``api_key`` 允许为空（如本机 Ollama；远程无 key 时仍可保存，但 usable=False）。
    """
    target = _resolve_path(path)
    with _lock_for(target):
        data = load_profiles(target, config_path)
        provider_n = _clean_provider(provider, strict=True)
        base_candidate: Any = base_url
        if (base_candidate is None or (isinstance(base_candidate, str) and not base_candidate.strip())):
            base_candidate = DEFAULT_BASE_URLS.get(provider_n, "")
        base_n = validate_base_url(base_candidate)

        if protocol is None or (isinstance(protocol, str) and not protocol.strip()):
            protocol_n = _infer_protocol(provider_n, base_n)
        else:
            if not isinstance(protocol, str) or protocol.strip().lower() not in PROTOCOLS:
                raise ProfileError("protocol 必须是 openai 或 anthropic")
            protocol_n = protocol.strip().lower()

        tasks_n = _normalize_tasks(tasks)
        key_n = _clean_api_key(api_key)
        name_n = _clean_name(name)
        model_n = _clean_model(model)
        enabled_n = True if enabled is None else _as_bool(enabled, "enabled")
        warnings: list[str] = []
        if not any(tasks_n.values()):
            enabled_n = False
            warnings.append("三项任务都未勾选：已标为 disabled")
            logger.warning("profile_added_without_tasks provider=%s", provider_n)

        existing_ids = [p["id"] for p in data["profiles"]]
        if id is not None:
            pid = str(id).strip()
            if not _ID_RE.fullmatch(pid):
                raise ProfileError("profile.id 只能由字母、数字、_ . - 组成（1-64 位，字母/数字开头）")
            if pid in existing_ids:
                raise ProfileError(f"profile.id 已存在：{pid}")
        else:
            pid = _new_profile_id(existing_ids)

        now = _now_iso()
        profile = {
            "id": pid,
            "name": name_n,
            "provider": provider_n,
            "base_url": base_n,
            "model": model_n,
            "api_key": key_n,
            "protocol": protocol_n,
            "tasks": tasks_n,
            "enabled": bool(enabled_n),
            "created_at": now,
            "updated_at": now,
        }
        data["profiles"].append(profile)
        if not data.get("active_default") or data["active_default"] not in [p["id"] for p in data["profiles"]]:
            data["active_default"] = pid
        save_profiles(data, target)
        logger.info(
            "profile_added id=%s provider=%s protocol=%s tasks=%s enabled=%s has_key=%s",
            pid, provider_n, protocol_n, ",".join(_selected_tasks(tasks_n)) or "none",
            profile["enabled"], bool(key_n),
        )
        return _view_with_warnings(profile, warnings)


def update_profile(
    profile_id: Any,
    *,
    name: Any = None,
    provider: Any = None,
    base_url: Any = None,
    model: Any = None,
    api_key: Any = None,
    protocol: Any = None,
    tasks: Any = None,
    enabled: Any = None,
    clear_key: bool = False,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> dict[str, Any]:
    """更新档案（只改传入的字段），返回 public view（无 key）。

    key 语义（防掩码误写 / 换端点串 key）：
    - ``api_key`` 省略 / None / "" / "***" / "********"：保持原 key；
    - ``api_key`` 为其它非空字符串：换成新 key；
    - ``clear_key=True``：清空 key 并停用档案；
    - **base_url 的 scheme://host:port 变了且本次没给新 key**：旧 key 自动清空并停用（防止旧 key 被发到
      新端点）；同源只改路径则保留 key。显式给新 key（可同时 enabled=True）才绑定新端点。
    - ``tasks`` 变化时：只要还有任一任务为 True 自动 enabled=True；三项全 False 自动 enabled=False。
    """
    target = _resolve_path(path)
    with _lock_for(target):
        data = load_profiles(target, config_path)
        idx = _find_index(data, profile_id)
        old = data["profiles"][idx]
        new = copy.deepcopy(old)
        changed: list[str] = []
        warnings: list[str] = []

        # ---- provider / base_url / protocol ----
        if provider is not None:
            pn = _clean_provider(provider, strict=True)
            if pn != old["provider"]:
                new["provider"] = pn
                changed.append("provider")
                if (
                    base_url is None
                    and old["base_url"] == DEFAULT_BASE_URLS.get(old["provider"])
                    and pn in DEFAULT_BASE_URLS
                ):
                    new["base_url"] = DEFAULT_BASE_URLS[pn]
                    changed.append("base_url")
        if base_url is not None:
            bn = validate_base_url(base_url)
            if bn != new["base_url"]:
                new["base_url"] = bn
                changed.append("base_url")
        origin_changed = _origin(old["base_url"]) != _origin(new["base_url"])

        # ---- key ----
        clear_requested = bool(clear_key)
        fresh_key_supplied = False
        if clear_requested:
            if new.get("api_key"):
                new["api_key"] = ""
                changed.append("api_key")
            warnings.append("已清除 API Key：档案已停用，重新填写 Key 后再启用")
        elif api_key is not None:
            if not isinstance(api_key, str):
                raise ProfileError("api_key 必须是字符串")
            probe = api_key.strip()
            if probe not in _MASK_SENTINELS and probe != "":
                fresh_key_supplied = True
                key_n = _clean_api_key(api_key)
                if key_n != old.get("api_key"):
                    new["api_key"] = key_n
                    changed.append("api_key")
        if origin_changed and not fresh_key_supplied and not clear_requested and old.get("api_key"):
            new["api_key"] = ""
            changed.append("api_key")
            warnings.append("base_url 源站已变化且未提供新 Key：旧 Key 已清除并停用档案，请重新填写 Key 后启用")
            logger.warning("profile_key_cleared_on_origin_change id=%s", old["id"])

        # ---- protocol ----
        if protocol is not None:
            if not isinstance(protocol, str) or protocol.strip().lower() not in PROTOCOLS:
                raise ProfileError("protocol 必须是 openai 或 anthropic")
            pn_proto = protocol.strip().lower()
            if pn_proto != old["protocol"]:
                new["protocol"] = pn_proto
                changed.append("protocol")
        elif new["provider"] != old["provider"] or new["base_url"] != old["base_url"]:
            inferred = _infer_protocol(new["provider"], new["base_url"])
            if inferred != old["protocol"]:
                new["protocol"] = inferred
                changed.append("protocol")

        # ---- name / model ----
        if name is not None:
            nn = _clean_name(name)
            if nn != old["name"]:
                new["name"] = nn
                changed.append("name")
        if model is not None:
            mn = _clean_model(model)
            if mn != old["model"]:
                new["model"] = mn
                changed.append("model")

        # ---- tasks / enabled ----
        tasks_given = tasks is not None
        if tasks_given:
            new["tasks"] = _normalize_tasks(tasks)
            changed.append("tasks")
        cur_enabled = old["enabled"]
        if enabled is not None:
            cur_enabled = _as_bool(enabled, "enabled")
        if tasks_given:
            if any(new["tasks"].values()):
                if enabled is None:
                    cur_enabled = True  # 勾了任务 = 启用
            else:
                cur_enabled = False
                warnings.append("三项任务都未勾选：已标为 disabled")
        if clear_requested or "api_key" in changed and origin_changed and not fresh_key_supplied:
            cur_enabled = False
        if not any(new["tasks"].values()):
            cur_enabled = False
            if enabled is not None and not tasks_given and "三项任务都未勾选" not in " ".join(warnings):
                warnings.append("三项任务都未勾选：无法启用，已标为 disabled")
        new["enabled"] = bool(cur_enabled)
        if new["enabled"] != old["enabled"]:
            changed.append("enabled")

        if not changed:
            return _view_with_warnings(new, warnings)

        new["updated_at"] = _now_iso()
        data["profiles"][idx] = new
        # key 被换掉/清掉时，旧备份里该档案的 api_key 也要清空，避免旧 key 留在 .bak 里
        key_changed = old.get("api_key") != new.get("api_key")
        save_profiles(data, target, redact_ids=[old["id"]] if key_changed else ())
        logger.info("profile_updated id=%s fields=%s enabled=%s", old["id"], ",".join(changed), new["enabled"])
        return _view_with_warnings(new, warnings)


def set_tasks(
    profile_id: Any,
    recognition: Any,
    risk: Any,
    orchestrator: Any = None,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> dict[str, Any]:
    """设置三类任务开关（recognition / risk / orchestrator），返回 public view。

    - ``orchestrator`` 省略（None）时保留原值（兼容旧的两参数调用）；
    - 只要还有任一任务为 True → enabled=True（勾选即启用）；
    - 三项全 False → 允许保存，但自动标 enabled=False（不在任何任务里出现），warnings 里说明。
    """
    target = _resolve_path(path)
    with _lock_for(target):
        data = load_profiles(target, config_path)
        idx = _find_index(data, profile_id)
        old = data["profiles"][idx]
        new = copy.deepcopy(old)
        new_tasks = {
            "recognition": _as_bool(recognition, "recognition"),
            "risk": _as_bool(risk, "risk"),
            "orchestrator": _as_bool(old["tasks"].get("orchestrator", False), "orchestrator")
            if orchestrator is None else _as_bool(orchestrator, "orchestrator"),
        }
        warnings: list[str] = []
        any_task = any(new_tasks.values())
        if not any_task:
            warnings.append("三项任务都未勾选：档案已标为 disabled，不参与任何任务")
            logger.warning("profile_tasks_none id=%s enabled=False", old["id"])
        new["tasks"] = new_tasks
        new["enabled"] = bool(any_task)
        new["updated_at"] = _now_iso()
        data["profiles"][idx] = new
        save_profiles(data, target)
        logger.info(
            "profile_tasks_updated id=%s tasks=%s enabled=%s",
            old["id"], ",".join(_selected_tasks(new_tasks)) or "none", new["enabled"],
        )
        return _view_with_warnings(new, warnings)


def set_enabled(
    profile_id: Any,
    enabled: Any,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> dict[str, Any]:
    """显式启用/停用档案。三项任务全 False 时无法启用（保持 enabled=False 并给 warning）。"""
    target = _resolve_path(path)
    with _lock_for(target):
        data = load_profiles(target, config_path)
        idx = _find_index(data, profile_id)
        old = data["profiles"][idx]
        new = copy.deepcopy(old)
        want = _as_bool(enabled, "enabled")
        warnings: list[str] = []
        if want and not any((new.get("tasks") or {}).values()):
            warnings.append("三项任务都未勾选：无法启用，先勾选至少一个任务")
            want = False
            logger.warning("profile_enable_refused_no_tasks id=%s", old["id"])
        if bool(want) != old["enabled"]:
            new["enabled"] = bool(want)
            new["updated_at"] = _now_iso()
            data["profiles"][idx] = new
            save_profiles(data, target)
            logger.info("profile_enabled_changed id=%s enabled=%s", old["id"], new["enabled"])
        return _view_with_warnings(new, warnings)


def set_active_default(
    profile_id: Any,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> str:
    """设置 UI 默认选中的档案（不改变候选顺序）。返回 id。"""
    target = _resolve_path(path)
    with _lock_for(target):
        data = load_profiles(target, config_path)
        _find_index(data, profile_id)
        data["active_default"] = str(profile_id)
        save_profiles(data, target)
        logger.info("profile_active_default_changed id=%s", str(profile_id)[:80])
        return data["active_default"]


def delete_profile(
    profile_id: Any,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> dict[str, Any]:
    """删除档案（含其 key）并返回被删档案的 public view。

    - 主配置文件里该 profile / api_key 被移除；
    - 备份 ``.bak`` 里该 id 的 api_key 同时被清空（避免旧 key 留在备份里）；
    - 若删的是 active_default，改为剩余第一个；删空后为 None；
    - 删空后再次 load 不会自动从 llm_config 复活（除非显式 migrate force）。
    """
    target = _resolve_path(path)
    with _lock_for(target):
        data = load_profiles(target, config_path)
        idx = _find_index(data, profile_id)
        removed = data["profiles"].pop(idx)
        if data.get("active_default") == removed["id"]:
            data["active_default"] = data["profiles"][0]["id"] if data["profiles"] else None
        save_profiles(data, target, redact_ids=[removed["id"]])
        logger.info("profile_deleted id=%s remaining=%d", removed["id"], len(data["profiles"]))
        return public_view(removed)


# ---------------------------------------------------------------------------
# 给 dispatcher / route / llm 的衔接
# ---------------------------------------------------------------------------


class ProfileCandidate(dict):
    """给 dispatcher/route 的候选（dict 子类）。

    - 底层 dict 只含安全字段（id/name/provider/base_url/model/protocol/tasks/...），
      **不含 api_key**；``repr/str/json.dumps`` 都不会出现 key；
    - ``c["api_key"]`` / ``c.get("api_key")`` / ``c.api_key`` 才取得到 key（给后端构造用）；
    - 需要完整 settings dict（如喂给 ``model_dispatcher_r880.backend_from_llm_settings``）
      请显式调用 ``c.to_settings()``。
    """

    __slots__ = ("_api_key",)

    def __init__(self, data: Mapping[str, Any], api_key: str = "") -> None:
        super().__init__(data)
        self._api_key = str(api_key or "")

    @property
    def api_key(self) -> str:
        return self._api_key

    def get(self, key: Any, default: Any = None) -> Any:
        if key == "api_key":
            return self._api_key
        return super().get(key, default)

    def __getitem__(self, key: Any) -> Any:
        if key == "api_key":
            return self._api_key
        return super().__getitem__(key)

    def __contains__(self, key: Any) -> bool:  # type: ignore[override]
        if key == "api_key":
            return True
        return super().__contains__(key)

    def to_settings(self, *, include_key: bool = True) -> dict[str, Any]:
        """完整 settings dict（给后端构造）；``include_key=False`` 时 api_key 用 ***/空。"""
        out = dict(self)
        out["api_key"] = self._api_key if include_key else (MASK if self._api_key else "")
        return out

    def redacted(self) -> dict[str, Any]:
        """可安全打印/落日志的 dict（api_key 为 *** 或空）。"""
        return self.to_settings(include_key=False)

    def __repr__(self) -> str:
        return f"ProfileCandidate({self.redacted()!r})"

    __str__ = __repr__


def _candidate_from_profile(profile: Mapping[str, Any]) -> ProfileCandidate:
    safe = {
        "id": profile["id"],
        "profile_id": profile["id"],
        "name": profile["name"],
        "provider": profile["provider"],
        "base_url": profile["base_url"],
        "model": profile["model"],
        "protocol": profile["protocol"],
        "image_format": "data_uri",
        "tasks": dict(profile["tasks"]),
        "enabled": True,
        "source": "llm_profile",
        "has_key": bool(profile.get("api_key")),
    }
    return ProfileCandidate(safe, profile.get("api_key") or "")


def to_dispatcher_candidates(
    task: str,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
    require_key: bool = False,
) -> list[ProfileCandidate]:
    """给 dispatcher/route 用：返回 enabled 且勾了 ``task`` 的候选（含 key，但 repr/JSON 不泄露）。

    - 顺序 = 用户保存顺序（稳定，不按 active_default 重排）；
    - ``require_key=True`` 时跳过“无 key 且非本机端点”的档案（本机 Ollama 允许无 key）；
    - 候选的 ``protocol`` 可用于分流：openai → OpenAICompatBackend；anthropic → AnthropicBackend；
    - 可直接 ``backend_from_llm_settings(c.to_settings(), ...)``，或调用 ``to_dispatcher_backends(task)``。
    """
    if task not in TASKS:
        raise ProfileError("task 必须是以下之一：" + " / ".join(TASKS))
    data = load_profiles(path, config_path)
    out: list[ProfileCandidate] = []
    for profile in data["profiles"]:
        if not (profile.get("enabled") and (profile.get("tasks") or {}).get(task)):
            continue
        if _is_insecure_remote_url(profile.get("base_url")):
            continue
        if require_key and not profile.get("api_key") and not _is_local_url(profile["base_url"]):
            continue
        out.append(_candidate_from_profile(profile))
    return out


def to_dispatcher_backends(
    task: str,
    *,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
    timeout: int = 120,
    max_tokens: int = 1024,
    require_key: bool = True,
) -> list[Any]:
    """构造 ``model_dispatcher_r880`` 可用的 VisionBackend 列表（不发请求）。

    按档案里**显式保存的 protocol** 选 r880 的后端类：``anthropic`` → AnthropicBackend；
    ``openai`` + 本机地址 → LocalBackend；其余 → OpenAICompatBackend。
    （不用 r880 的 ``backend_from_llm_settings`` 猜协议，因为用户可能把自定义代理显式设成
    anthropic 协议而域名不像 Anthropic，猜会选错类。）
    无 key 的远程档案默认跳过。任何构造失败只记 id 与异常类型，不泄露 key。
    """
    try:
        from model_dispatcher_r880 import AnthropicBackend, LocalBackend, OpenAICompatBackend
    except Exception:  # noqa: BLE001 - 作为包导入时的回退
        from src.model_dispatcher_r880 import AnthropicBackend, LocalBackend, OpenAICompatBackend  # type: ignore

    backends: list[Any] = []
    used_names: set[str] = set()
    for idx, cand in enumerate(
        to_dispatcher_candidates(task, path=path, config_path=config_path, require_key=require_key)
    ):
        base_name = "profile_" + re.sub(r"[^A-Za-z0-9_]+", "_", str(cand["id"]))[:40]
        name = base_name
        suffix = 1
        while name in used_names:
            suffix += 1
            name = f"{base_name}_{suffix}"
        try:
            key = cand.api_key or None
            common = {
                "base_url": cand["base_url"], "api_key": key,
                "timeout": int(timeout), "max_tokens": int(max_tokens),
                "note": f"llm_profile:{cand['id']}",
            }
            if cand["protocol"] == "anthropic":
                backend = AnthropicBackend(name, cand["model"], **common)
            elif _is_local_url(cand["base_url"]):
                backend = LocalBackend(
                    name, cand["model"], **{**common, "api_key": key or "ollama", "image_format": "data_uri"},
                )
            else:
                backend = OpenAICompatBackend(
                    name, cand["model"], **{**common, "image_format": cand.get("image_format") or "data_uri"},
                )
        except Exception as exc:  # noqa: BLE001 - 单个档案失败不影响其它候选
            logger.warning(
                "profile_backend_build_failed id=%s error_type=%s", cand["id"], type(exc).__name__,
            )
            continue
        used_names.add(name)
        backends.append(backend)
    return backends


def _load_llm_classes() -> tuple[Any, Any]:
    """延迟导入 llm 的客户端类（测试可 monkeypatch 本函数）。"""
    try:
        from llm import AnthropicVisionLLM, OpenAICompatibleVisionLLM
    except Exception:  # noqa: BLE001 - 作为 src.xxx 包导入时回退
        from src.llm import AnthropicVisionLLM, OpenAICompatibleVisionLLM  # type: ignore
    return OpenAICompatibleVisionLLM, AnthropicVisionLLM


def build_llm_callable(
    profile: Any,
    *,
    timeout: int = 120,
    max_retries: int = 2,
    rate_limit_retries: int = 6,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> Any:
    """按 profile 构造可调用的视觉/文本 LLM 客户端（llm.py 的既有类；不发请求）。

    - ``profile`` 可以是 profile id、带 key 的内部 dict，或 public view（有 id 但无 key → 按 id 重读）；
    - protocol="anthropic" → ``AnthropicVisionLLM``；protocol="openai" → ``OpenAICompatibleVisionLLM``
      （即使用户显式把 anthropic 风格端点设成 openai，也尊重 profile.protocol，绕过旧的自动切换）；
    - 远程端点缺 key → 抛 ProfileError（消息不含 key）；本机端点（Ollama 等）无 key 时用占位 key；
    - 返回对象支持 ``analyze_image`` / ``analyze_images`` / ``complete_json``。
    """
    if isinstance(profile, str):
        raw = get_profile(profile, include_key=True, path=path, config_path=config_path)
    elif isinstance(profile, Mapping):
        if profile.get("api_key") is None and profile.get("id"):
            # public view：按 id 重读内部档案拿 key
            raw = get_profile(str(profile["id"]), include_key=True, path=path, config_path=config_path)
        else:
            raw = _coerce_profile(profile, strict=False)
    else:
        raise ProfileError("profile 必须是 profile id 或 profile 对象")

    if _is_insecure_remote_url(raw.get("base_url")) and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1":
        raise ProfileError("该模型档案的 base_url 使用远程 http://，会明文发送 API Key 与图片；请改用 https://")

    protocol = raw["protocol"] if raw["protocol"] in PROTOCOLS else _infer_protocol(raw["provider"], raw["base_url"])
    api_key = raw.get("api_key") or ""
    local = _is_local_url(raw["base_url"])
    if not api_key and not local:
        raise ProfileError("该模型档案未配置 API Key，无法调用；请先更新档案后再试")
    if not api_key and local:
        api_key = "local"  # 本机端点不校验鉴权；占位避免 llm 客户端报“缺少 API Key”

    OpenAICompatibleVisionLLM, AnthropicVisionLLM = _load_llm_classes()
    kwargs = {
        "api_key": api_key,
        "base_url": raw["base_url"],
        "model": raw["model"],
        "timeout": int(timeout),
        "max_retries": int(max_retries),
        "rate_limit_retries": int(rate_limit_retries),
        "provider": raw["provider"],
    }
    if protocol == "anthropic":
        return AnthropicVisionLLM(**kwargs)
    if _would_auto_anthropic(raw["provider"], raw["base_url"]):
        # 显式 protocol="openai" 但 provider/base_url 像 Anthropic：绕过 __new__ 的自动切换
        instance = object.__new__(OpenAICompatibleVisionLLM)
        OpenAICompatibleVisionLLM.__init__(instance, **kwargs)
        return instance
    return OpenAICompatibleVisionLLM(**kwargs)


def probe_profile(
    profile_id: Any,
    *,
    timeout: int = 20,
    path: Optional[Any] = None,
    config_path: Optional[Any] = None,
) -> dict[str, Any]:
    """给 ``POST /api/profiles/<id>/test`` 用：发一次最小 JSON 探活调用，返回脱敏结果。

    返回 ``{"ok": bool, "profile_id", "model", "protocol", "latency_ms", "error"?}``；
    错误文本里的 key / Bearer 片段会被擦成 ***，不回显 key。
    """
    started = time.monotonic()
    raw: Optional[dict[str, Any]] = None
    key = ""
    try:
        raw = get_profile(profile_id, include_key=True, path=path, config_path=config_path)
        key = raw.get("api_key") or ""
    except Exception as exc:  # noqa: BLE001 - 找不到档案也返回 ok=False
        return {
            "ok": False, "profile_id": str(profile_id), "latency_ms": 0,
            "error": _scrub_secret(f"{type(exc).__name__}: {exc}", key)[:300],
        }
    base = {"profile_id": raw["id"], "model": raw["model"], "protocol": raw["protocol"]}
    try:
        llm = build_llm_callable(
            raw, timeout=timeout, max_retries=0, rate_limit_retries=0,
            path=path, config_path=config_path,
        )
        reply = llm.complete_json(
            "你是连接测试助手。", '请只返回一个 JSON：{"ok": true}',
        )
    except Exception as exc:  # noqa: BLE001 - 探活失败不抛，返回脱敏错误
        return {
            **base, "ok": False,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "error": _scrub_secret(f"{type(exc).__name__}: {exc}", key)[:300],
        }
    ok = bool(reply.get("ok", True)) if isinstance(reply, Mapping) else False
    result: dict[str, Any] = {
        **base, "ok": ok, "latency_ms": int((time.monotonic() - started) * 1000),
    }
    if not ok:
        result["error"] = "模型返回的 JSON 未包含 ok=true"
    return result


__all__ = [
    "SCHEMA", "TASKS", "PROVIDERS", "PROTOCOLS", "MASK", "DEFAULT_PATH", "DEFAULT_LLM_CONFIG",
    "ProfileError", "ProfileNotFound", "ProfileCandidate",
    "infer_protocol", "validate_base_url", "public_view",
    "load_profiles", "save_profiles", "public_state", "list_profiles", "get_profile",
    "profiles_for", "summary", "migrate_from_llm_config",
    "add_profile", "update_profile", "delete_profile", "set_tasks", "set_enabled",
    "set_active_default", "to_dispatcher_candidates", "to_dispatcher_backends",
    "build_llm_callable", "probe_profile",
]

"""模型能力网关（Model Capability Gateway） — r816。

纯标准库实现：统一模型注册表 + 健康检查 + 本地端点发现 + 路由 + 多路融合来源。

边界（与 ``reports/fusion/MODEL_GATEWAY_PLAN_r817.md`` 一致）：
- 只做「注册 / 探测 / 排序」；**不调用任何聊天/视觉生成接口**。唯一的网络请求是
  ``GET {baseURL}/models``（以及本地端点发现时的 ``GET /v1/models``）。
- ``apiKeyEnv`` 只保存环境变量**名字**，key 只从 ``os.environ``（或传入 env）读取；
  任何返回值 / 落盘文件 / 日志都不回显 key。
- 模块不写注册表（除了显式调用 ``save_registry`` / ``add_user_model``），不 import 项目内
  其它模块，不依赖 requests。

主要 API::

    load_registry(path=None) -> dict
    save_registry(registry, path=None) -> Path
    check_health(entry, timeout=3.0, env=None) -> dict
    discover_local_endpoints(timeout=1.0, probes=None, host="127.0.0.1") -> list[dict]
    probe_local_endpoints(timeout=1.0, probes=None, host="127.0.0.1") -> list[dict]
    add_user_model(model_id, *, kind="api", base_url=None, api_key_env=None,
                   weights_paths=None, capabilities=None, ...) -> dict
    route(task, require_vision=False, policy="auto", registry=None) -> dict
    fusion_sources_from_registry(registry=None) -> list[dict]

注册表顶层形状::

    {"schema_version": 1, "updated_at": "<ISO8601>", "models": [entry, ...]}

entry 字段见 ``configs/model_registry.json`` 与 ``reports/fusion/resident_optimizer/
model_gateway/model_gateway_r816.md``。
"""

from __future__ import annotations

import copy
import ipaddress
import json
import os
import re
import socket
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

__all__ = [
    "ROOT",
    "REGISTRY_PATH",
    "SCHEMA_VERSION",
    "LOCAL_ENDPOINT_PROBES",
    "VALID_KINDS",
    "VALID_CAPABILITIES",
    "VALID_POLICIES",
    "TASK_CAPABILITIES",
    "normalize_registry",
    "load_registry",
    "save_registry",
    "resolve_weights_path",
    "check_health",
    "probe_local_endpoints",
    "discover_local_endpoints",
    "add_user_model",
    "route",
    "fusion_sources_from_registry",
    "tested_accuracy_score",
]

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "configs" / "model_registry.json"
SCHEMA_VERSION = 1

#: 与蓝图一致的本机端点探测清单（顺序即展示顺序）。
#: Ollama 11434 / LM Studio 1234 / vLLM 8000 / llama.cpp 8080
LOCAL_ENDPOINT_PROBES: tuple[tuple[str, int], ...] = (
    ("ollama", 11434),
    ("lm_studio", 1234),
    ("vllm", 8000),
    ("llama_cpp", 8080),
)
DEFAULT_DISCOVERY_TIMEOUT = 1.0
DEFAULT_HEALTH_TIMEOUT = 3.0

VALID_KINDS = ("api", "local_weights", "local_endpoint")
VALID_CAPABILITIES = ("vision", "bbox", "risk", "text")
VALID_POLICIES = ("auto", "local_only", "api_only")

#: task -> 任一命中即算能力匹配（OR）。
TASK_CAPABILITIES: dict[str, tuple[str, ...]] = {
    "bbox": ("bbox",),
    "risk": ("risk",),
    "review_second_opinion": ("vision", "risk"),
    "text": ("text",),
}

#: 失败 / 不可用，不能进入候选的健康状态。
UNUSABLE_HEALTH = ("needs_key", "unreachable", "missing_weights")

TERMINAL_RULES = "rules"
TERMINAL_HUMAN = "human_review"
TERMINAL_LOCAL_FUSION = "local_bbox_fusion"
_TERMINAL_NOTES = {
    TERMINAL_RULES: "规则/确定性兜底（不外发，不调用模型）",
    TERMINAL_LOCAL_FUSION: "本地 bbox 多路融合兜底（具体源见 local_fusion_sources；融合后仍需 rules/人审判定）",
    TERMINAL_HUMAN: "风险条件始终可转人审（人工复核是最终兜底）",
}

_CST = timezone(timedelta(hours=8))
_ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ALLOWED_HTTP_SCHEMES = ("http", "https")
_WEIGHTS_KEYS = ("weights_paths", "weights_path", "weights")
_REGISTRY_LOCK = threading.RLock()


def _now() -> str:
    return datetime.now(_CST).isoformat(timespec="seconds")


def _scrub(text: Any, secrets: Iterable[Any]) -> str:
    """把可能意外出现在文本里的 key 值替换为 ***（防御性，正常路径不回显）。"""
    out = str(text)
    for secret in secrets:
        if secret is None:
            continue
        s = str(secret)
        if len(s) >= 3 and s in out:
            out = out.replace(s, "***")
    return out


def _scrub_tree(value: Any, secrets: tuple[Any, ...]) -> Any:
    """递归擦除所有字符串字段里的 secret（不仅 detail）。"""
    if isinstance(value, str):
        return _scrub(value, secrets)
    if isinstance(value, Mapping):
        return {k: _scrub_tree(v, secrets) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_tree(v, secrets) for v in value]
    if isinstance(value, tuple):
        return tuple(_scrub_tree(v, secrets) for v in value)
    return value


# ---------------------------------------------------------------------------
# 注册表读写
# ---------------------------------------------------------------------------


def normalize_registry(data: Any) -> dict:
    """把几种可容忍的形状归一为 ``{"schema_version", "models": [...]}``。

    接受：标准 dict（``models`` 为列表）、模型列表、或 ``id -> entry`` 映射。
    不修改入参（返回新 dict / 新 entry 浅拷贝）。
    """
    if data is None:
        return {"schema_version": SCHEMA_VERSION, "updated_at": None, "models": []}
    if isinstance(data, list):
        models = [dict(m) for m in data if isinstance(m, Mapping)]
        return {"schema_version": SCHEMA_VERSION, "updated_at": None, "models": models}
    if isinstance(data, Mapping):
        if isinstance(data.get("models"), list):
            reg = dict(data)
            reg["models"] = [dict(m) for m in reg["models"] if isinstance(m, Mapping)]
            reg.setdefault("schema_version", SCHEMA_VERSION)
            reg.setdefault("updated_at", None)
            return reg
        # 容忍 {"deepseek_vlm": {...}, ...} 这种 id -> entry 映射
        models = []
        for key, value in data.items():
            if isinstance(value, Mapping) and (
                "kind" in value or "capabilities" in value or "enabled" in value
            ):
                entry = dict(value)
                entry.setdefault("id", str(key))
                models.append(entry)
        if models:
            return {
                "schema_version": SCHEMA_VERSION,
                "updated_at": None,
                "models": models,
            }
        reg = dict(data)
        reg["models"] = []
        reg.setdefault("schema_version", SCHEMA_VERSION)
        reg.setdefault("updated_at", None)
        return reg
    raise TypeError("模型注册表必须是 dict 或 list")


def load_registry(path: str | os.PathLike | None = None) -> dict:
    """读取注册表；文件不存在时返回空注册表（不报错、不创建文件）。"""
    p = Path(path) if path is not None else REGISTRY_PATH
    if not p.exists():
        return {"schema_version": SCHEMA_VERSION, "updated_at": None, "models": []}
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"模型注册表不是合法 JSON: {p.name}（{exc.msg}，line {exc.lineno}）") from None
    return normalize_registry(raw)


def save_registry(registry: Any, path: str | os.PathLike | None = None) -> Path:
    """原子写注册表（同目录唯一临时文件 + os.replace + 进程内锁），返回写入路径。不修改入参。"""
    p = Path(path) if path is not None else REGISTRY_PATH
    reg = normalize_registry(copy.deepcopy(registry))
    reg["schema_version"] = SCHEMA_VERSION
    reg["updated_at"] = _now()
    with _REGISTRY_LOCK:
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(reg, ensure_ascii=False, indent=2) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, p)
        except BaseException:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
    return p


def _model_list(registry: Any) -> list[dict]:
    """取 entry 列表：None -> 读默认注册表；也容忍 list / id->entry 映射。"""
    if registry is None:
        registry = load_registry()
    if isinstance(registry, list):
        return [m for m in registry if isinstance(m, dict)]
    if isinstance(registry, Mapping):
        models = registry.get("models")
        if isinstance(models, list):
            return [m for m in models if isinstance(m, dict)]
        return normalize_registry(registry)["models"]
    raise TypeError("registry 必须是 dict 或 list")


def _ensure_registry_dict(registry: Any) -> dict:
    """保证 add_user_model 拿到的是可就地修改的 dict（尽量保留调用方对象身份）。"""
    if isinstance(registry, dict) and isinstance(registry.get("models"), list):
        return registry
    reg = normalize_registry(registry)
    if isinstance(registry, dict):
        registry.clear()
        registry.update(reg)
        return registry
    return reg


def resolve_weights_path(path: str | os.PathLike) -> Path:
    """相对路径按仓库根目录解析；绝对路径原样返回。"""
    p = Path(str(path))
    if not p.is_absolute():
        p = ROOT / p
    return p


# ---------------------------------------------------------------------------
# HTTP 基础（仅 GET /models；同源重定向；不回显 key）
# ---------------------------------------------------------------------------


class _SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """只允许同 scheme+host+port 的重定向，避免 Authorization 被带到别的主机。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        if (old.scheme.lower(), old.netloc.lower()) != (new.scheme.lower(), new.netloc.lower()):
            raise urllib.error.HTTPError(newurl, code, "cross-origin redirect blocked", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameOriginRedirectHandler())


def _is_local_url(base_url: Any) -> bool:
    """仅把明确的回环地址（及少数显式本机别名）当作本机；不能信域名前缀。"""
    try:
        host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if not host:
        return False
    if host in ("localhost", "0.0.0.0", "host.docker.internal"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _is_insecure_remote_url(base_url: Any) -> bool:
    try:
        scheme = urllib.parse.urlsplit(str(base_url or "")).scheme.lower()
    except ValueError:
        return False
    return scheme == "http" and not _is_local_url(base_url)


def _models_url(base_url: Any) -> str:
    """baseURL -> GET /models 的完整 URL（纯字符串处理，不发请求）。

    - ``http://127.0.0.1:11434``            -> ``.../v1/models``
    - ``http://127.0.0.1:11434/v1``         -> ``.../v1/models``
    - ``https://api.commandcode.ai/provider/v1`` -> ``.../provider/v1/models``
    - ``https://host/api/paas/v4``          -> ``.../api/paas/v4/models``
    - query 参数保留在 /models 之后，fragment 丢弃（不会拼进路径）。
    """
    base = str(base_url or "").strip()
    if not base:
        return ""
    parts = urllib.parse.urlsplit(base)
    if parts.scheme.lower() not in _ALLOWED_HTTP_SCHEMES or not parts.netloc:
        return ""
    path = (parts.path or "").rstrip("/")
    if path.endswith("/models"):
        out_path = path
    elif not path:
        out_path = "/v1/models"
    else:
        out_path = path + "/models"
    return urllib.parse.urlunsplit((parts.scheme.lower(), parts.netloc, out_path, parts.query, ""))


def _parse_model_ids(payload: Any) -> list[str]:
    """从 OpenAI 风格 / Ollama 兼容响应里取模型 id（容错）。"""
    ids: list[str] = []
    candidates: Any = None
    if isinstance(payload, Mapping):
        candidates = payload.get("data")
        if not isinstance(candidates, list):
            candidates = payload.get("models")
    elif isinstance(payload, list):
        candidates = payload
    if isinstance(candidates, list):
        for item in candidates:
            if isinstance(item, str):
                ids.append(item)
            elif isinstance(item, Mapping):
                for key in ("id", "name", "model"):
                    value = item.get(key)
                    if isinstance(value, str) and value.strip():
                        ids.append(value.strip())
                        break
    # 去重保序
    seen: set[str] = set()
    out: list[str] = []
    for value in ids:
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


def _get_models(
    url: str, headers: Mapping[str, str] | None = None, timeout: float = 3.0
) -> tuple[int | None, list[str], str]:
    """GET 一个 /models URL。返回 (http_status|None, model_ids, detail)。

    detail 只含 HTTP 状态码或异常类型，不含 URL / 请求头 / 响应体，避免 key 泄漏。
    跨源重定向会被拦截并当作失败。
    """
    if _is_insecure_remote_url(url):
        return None, [], "拒绝向非本机 http 地址发送请求（请改用 https://）"
    request_headers = {"Accept": "application/json", "User-Agent": "lab-safety-model-gateway/1.0"}
    if headers:
        request_headers.update({str(k): str(v) for k, v in headers.items()})
    req = urllib.request.Request(url, headers=request_headers, method="GET")
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200) or 200)
            raw = resp.read(2_000_000)
    except urllib.error.HTTPError as exc:
        return int(exc.code), [], f"HTTP {int(exc.code)}"
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return None, [], f"请求失败（{type(reason).__name__}）"
    except Exception as exc:  # 防御：不让任何网络异常冒泡到路由/探针
        return None, [], f"请求失败（{type(exc).__name__}）"

    try:
        payload = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return status, [], f"HTTP {status}（响应非 JSON）"
    ids = _parse_model_ids(payload)
    if 200 <= status < 300:
        return status, ids, f"HTTP {status}，{len(ids)} 个模型"
    return status, ids, f"HTTP {status}"


# ---------------------------------------------------------------------------
# 健康检查
# ---------------------------------------------------------------------------


def _finish_health(
    result: dict, started: float, entry: Any, secrets: Iterable[Any] = ()
) -> dict:
    secret_values = tuple(s for s in secrets if s is not None)
    result = _scrub_tree(result, secret_values)
    result["latency_ms"] = round((time.perf_counter() - started) * 1000.0, 2)
    result["at"] = result.get("at") or _now()
    result["checked_at"] = result["at"]
    if isinstance(entry, dict):
        # 结果缓存到 entry["last_health"]；不打印/不落盘 key。
        entry["last_health"] = copy.deepcopy(result)
    return result


def check_health(
    entry: Mapping[str, Any],
    timeout: float = DEFAULT_HEALTH_TIMEOUT,
    env: Mapping[str, str] | None = None,
) -> dict:
    """检查单个注册表 entry 的健康状态。

    - ``api``: 需要 ``apiKeyEnv`` 指向的环境变量；无 key -> ``needs_key``，**不发请求**；
      有 key -> ``GET {baseURL}/models``（``Authorization: Bearer <key>``），不调用聊天。
    - ``local_endpoint``: ``GET {baseURL}/models``（即 /v1/models）；若配了 apiKeyEnv 且
      环境里有值则带上 Authorization，否则匿名请求；401/403 -> ``needs_key``。
    - ``local_weights``: 逐个检查 ``weights_paths`` 是否存在；全部存在 -> ``ok``；
      否则 ``missing_weights``（带 ``missing_paths``）。不发网络请求。

    返回 dict：``status``（ok/unreachable/needs_key/missing_weights）、``latency_ms``、
    ``at``/``checked_at``、``detail``、``http_status``（如有）、``endpoint_models``（如有），
    并就地写回 ``entry["last_health"]``（entry 为可变 dict 时）。任何字段都不含 key 值。
    """
    entry_map: Mapping[str, Any] = entry if isinstance(entry, Mapping) else {}
    kind = str(entry_map.get("kind") or "").strip()
    started = time.perf_counter()
    result: dict[str, Any] = {
        "status": "unreachable",
        "latency_ms": 0.0,
        "at": _now(),
        "http_status": None,
        "detail": "",
    }

    if kind == "local_weights":
        paths = entry_map.get("weights_paths")
        if paths is None:
            paths = entry_map.get("weights_path")
        if isinstance(paths, (str, os.PathLike)):
            paths = [paths]
        paths = [str(p) for p in (paths or []) if str(p).strip()]
        if not paths:
            result["status"] = "missing_weights"
            result["detail"] = "未配置 weights_paths"
            return _finish_health(result, started, entry)
        missing = [p for p in paths if not resolve_weights_path(p).exists()]
        result["missing_paths"] = missing
        if missing:
            result["status"] = "missing_weights"
            result["detail"] = f"缺失 {len(missing)}/{len(paths)} 个权重路径"
        else:
            result["status"] = "ok"
            result["detail"] = f"{len(paths)}/{len(paths)} 个权重路径存在"
        return _finish_health(result, started, entry)

    if kind not in ("api", "local_endpoint"):
        result["detail"] = f"未知 kind={kind!r}"
        return _finish_health(result, started, entry)

    base_url = entry_map.get("baseURL") or entry_map.get("base_url") or entry_map.get("endpoint")
    url = _models_url(base_url)
    if not url:
        result["detail"] = "缺少合法 baseURL（需 http/https）"
        return _finish_health(result, started, entry)
    if _is_insecure_remote_url(base_url):
        result["detail"] = "拒绝向非本机 http 端点发健康检查（API Key 会明文出网；请改用 https://）"
        return _finish_health(result, started, entry)

    env_map: Mapping[str, str] = os.environ if env is None else env
    env_name = str(entry_map.get("apiKeyEnv") or "").strip()
    secret = str(env_map.get(env_name) or "").strip() if env_name else ""
    result["key_env"] = env_name or None
    result["key_configured"] = bool(secret)

    if kind == "api" and not secret:
        result["status"] = "needs_key"
        result["detail"] = (
            f"未配置环境变量 {env_name}，未发送请求" if env_name else "未配置 apiKeyEnv，未发送请求"
        )
        return _finish_health(result, started, entry)

    headers: dict[str, str] = {}
    if secret:
        headers["Authorization"] = f"Bearer {secret}"

    status, ids, detail = _get_models(url, headers=headers, timeout=timeout)
    result["http_status"] = status
    result["detail"] = detail
    if status is not None and 200 <= status < 300:
        result["status"] = "ok"
        result["endpoint_models"] = ids[:20]
    elif status in (401, 403):
        result["status"] = "needs_key"
        result["detail"] = f"{detail}（key 被拒绝或未授权）"
    else:
        result["status"] = "unreachable"
        if status is None:
            result["detail"] = f"无法连接 {kind} 端点：{detail}"
        else:
            result["detail"] = f"{kind} 端点返回 {detail}"
    return _finish_health(result, started, entry, secrets=(secret,))


# ---------------------------------------------------------------------------
# 本地端点发现（1s 超时；端口没开不报错）
# ---------------------------------------------------------------------------

#: 名称启发式：含这些子串即视为视觉模型（-> capabilities ["vision", "risk"]）。
_VISION_SUBSTRINGS = (
    "vision",
    "vlm",
    "llava",
    "minicpm-v",
    "pixtral",
    "internvl",
    "cogvlm",
    "moondream",
    "smolvlm",
    "idefics",
    "paligemma",
    "janus",
    "ovis",
    "kosmos",
    "florence",
    "glm-4v",
    "glm-4.1v",
    "glm-4v-plus",
    "deepseek-vl",
    "kimi-vl",
    "yi-vl",
    "qwen-vl",
    "qwen2-vl",
    "qwen2.5-vl",
    "qwen3-vl",
    "qwenvl",
    "xcomposer",
    "llama3.2-vision",
    "llama-3.2-vision",
    "phi-3.5-vision",
    "phi-4-multimodal",
    "gemma3",
    "gemma-3",
    "video-llava",
    "bunny",
)
#: 单独成词的 "vl" / "vlm"（如 qwen2.5vl:3b、qwen25-vl、foo-vl-instruct）。
_VISION_TOKEN_RE = re.compile(r"(?<![a-z])vlm?(?![a-z])")


def _looks_vision(name: str) -> bool:
    """按模型名启发式判断是否视觉模型（vision -> vision+risk）。"""
    lower = str(name or "").lower()
    if not lower:
        return False
    if _VISION_TOKEN_RE.search(lower):
        return True
    return any(token in lower for token in _VISION_SUBSTRINGS)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_") or "model"


def _discovered_entry(provider: str, port: int, model_name: str, host: str = "127.0.0.1") -> dict:
    vision = _looks_vision(model_name)
    caps = ["vision", "risk"] if vision else ["text"]
    base = f"http://{host}:{port}/v1"
    return {
        "id": f"{provider}_{_slug(model_name)}",
        "name": model_name,
        "model": model_name,
        "display_name": f"{model_name} @ {provider}:{port}",
        "provider": provider,
        "port": port,
        "baseURL": base,
        "endpoint": base,
        "kind": "local_endpoint",
        "family": "user",
        "capabilities": caps,
        "vision": vision,
        "source": "discovered",
    }


def probe_local_endpoints(
    timeout: float = DEFAULT_DISCOVERY_TIMEOUT,
    probes: Sequence[tuple[str, int]] | None = None,
    host: str = "127.0.0.1",
) -> list[dict]:
    """逐个探测本机端点（默认 127.0.0.1:11434/1234/8000/8080 的 ``/v1/models``）。

    返回每个端点的探测记录（含 unreachable 的），供探针/诊断使用：
    ``{provider, port, url, status: "ok"|"unreachable", latency_ms, model_count,
       models, entries, detail}``。端口没开不会抛异常。
    """
    probe_list = tuple(LOCAL_ENDPOINT_PROBES if probes is None else probes)
    results: list[dict] = []
    for item in probe_list:
        provider, port = str(item[0]), int(item[1])
        url = f"http://{host}:{port}/v1/models"
        started = time.perf_counter()
        status, ids, detail = _get_models(url, headers=None, timeout=timeout)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        ok = status is not None and 200 <= status < 300
        entries = [_discovered_entry(provider, port, name, host=host) for name in ids] if ok else []
        results.append(
            {
                "provider": provider,
                "port": port,
                "url": url,
                "status": "ok" if ok else "unreachable",
                "latency_ms": latency_ms,
                "model_count": len(ids),
                "models": ids,
                "entries": entries,
                "detail": detail if not ok else "",
            }
        )
    return results


def discover_local_endpoints(
    timeout: float = DEFAULT_DISCOVERY_TIMEOUT,
    probes: Sequence[tuple[str, int]] | None = None,
    host: str = "127.0.0.1",
) -> list[dict]:
    """发现本机 Ollama / LM Studio / vLLM / llama.cpp 上的模型。

    只看 ``GET /v1/models``；命名启发式：``vl / vision / llava / qwen-vl / minicpm-v``
    等 -> capabilities ``["vision", "risk"]``，否则 ``["text"]``。
    端口没开、超时、返回非 JSON 都当作「无模型」，不抛异常。返回模型条目列表
    （含 ``id/name/model/baseURL/provider/port/capabilities/vision/kind/source``），
    可直接传给 :func:`add_user_model`。
    """
    models: list[dict] = []
    seen: set[str] = set()
    try:
        probed = probe_local_endpoints(timeout=timeout, probes=probes, host=host)
    except Exception:
        return []
    for record in probed:
        for entry in record.get("entries", []):
            key = str(entry.get("id"))
            if key in seen:
                continue
            seen.add(key)
            models.append(entry)
    return models


# ---------------------------------------------------------------------------
# 注册用户模型
# ---------------------------------------------------------------------------


def _normalize_capabilities(capabilities: Any) -> list[str]:
    if capabilities is None:
        return []
    if isinstance(capabilities, str):
        raw = [part.strip() for part in capabilities.replace(";", ",").split(",")]
    else:
        raw = [str(part).strip() for part in capabilities]
    out: list[str] = []
    for cap in raw:
        low = cap.lower()
        if not low:
            continue
        if low not in VALID_CAPABILITIES:
            raise ValueError(
                f"未知 capability {cap!r}；只能是 {', '.join(VALID_CAPABILITIES)} 的子集"
            )
        if low not in out:
            out.append(low)
    # 固定顺序，便于比较/落盘稳定
    return [cap for cap in VALID_CAPABILITIES if cap in out]


def _is_tested(entry: Mapping[str, Any]) -> bool:
    ref = entry.get("tested_accuracy_ref")
    if isinstance(ref, Mapping) and "tested" in ref:
        return bool(ref.get("tested"))
    return bool(entry.get("tested"))


def tested_accuracy_score(entry: Mapping[str, Any]) -> float | None:
    """从 ``tested_accuracy_ref`` 取一个可比较的参考准确率（AP50 / accuracy）。

    支持 ``pilot15_container_ap50`` / ``pilot15_ap50`` / ``ap50`` / ``accuracy``。
    未实测或没有数值 -> None。数值仅为探索性参考，不是验收。
    """
    if not isinstance(entry, Mapping):
        return None
    ref = entry.get("tested_accuracy_ref")
    if not isinstance(ref, Mapping):
        return None
    if ref.get("tested") is False:
        return None
    for key in ("pilot15_container_ap50", "pilot15_ap50", "ap50", "accuracy", "score"):
        value = ref.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


def add_user_model(
    model_id: str | None = None,
    *,
    id: str | None = None,
    display_name: str | None = None,
    name: str | None = None,
    kind: str = "api",
    base_url: str | None = None,
    baseURL: str | None = None,
    api_key_env: str | None = None,
    apiKeyEnv: str | None = None,
    model: str | None = None,
    weights_paths: Sequence[str] | str | None = None,
    capabilities: Sequence[str] | str | None = None,
    family: str | None = None,
    cost_tier: str | None = None,
    latency_tier: str = "medium",
    weight_for_fusion: float = 0.3,
    enabled: bool = True,
    tested: bool = False,
    tested_accuracy_ref: Mapping[str, Any] | None = None,
    notes: str = "",
    registry: dict | list | None = None,
    registry_path: str | os.PathLike | None = None,
    save: bool = True,
    replace: bool = False,
    **extra: Any,
) -> dict:
    """注册一个用户模型（``api`` / ``local_endpoint`` / ``local_weights``）。

    默认 ``enabled=True``、``weight_for_fusion=0.3``、``tested=False``、
    ``weight_for_fusion`` 之外的能力相关项：``capabilities`` 含 ``vision`` 或 ``bbox``
    -> ``fusion_source=True``（自动进多路融合来源）。

    连接参数：``api`` 需要 ``base_url`` + ``apiKeyEnv``（只接受环境变量**名字**）；
    ``local_endpoint`` 需要 ``base_url``（如 ``http://127.0.0.1:11434/v1``）；
    ``local_weights`` 需要 ``weights_paths``（相对仓库根或绝对路径）。

    ``registry`` 传入时会就地追加（便于测试/批量注册）；``registry_path`` 指定落盘位置；
    ``save=True`` 时：传了 registry_path 就写它；否则仅当 registry 未传入时写默认
    ``configs/model_registry.json``。``replace=True`` 允许覆盖同 id 条目。
    返回新 entry（同时已在 registry["models"] 中）。

    ``**extra`` 只为兼容 ``discover_local_endpoints`` 返回的完整条目（它带
    ``provider`` / ``port`` / ``endpoint`` / ``vision`` / ``source`` 等展示字段），
    未知关键字被忽略、不落盘；因此 ``add_user_model(**discovered)`` 可直接使用。
    """
    model_id = str(model_id or id or "").strip()
    if not model_id:
        raise ValueError("model_id 不能为空")
    display_name = str(display_name or name or model_id).strip() or model_id
    base_url = base_url if base_url is not None else baseURL
    api_key_env = api_key_env if api_key_env is not None else apiKeyEnv
    kind = str(kind or "").strip()

    if kind not in VALID_KINDS:
        raise ValueError(f"未知 kind {kind!r}；只能是 {' / '.join(VALID_KINDS)}")

    caps = _normalize_capabilities(capabilities)
    if not caps:
        caps = ["text"]

    if latency_tier not in ("low", "medium", "high"):
        raise ValueError("latency_tier 只能是 low / medium / high")

    try:
        weight = float(weight_for_fusion)
    except (TypeError, ValueError):
        raise ValueError("weight_for_fusion 必须是 0~1 的数字") from None
    if not (0.0 <= weight <= 1.0):
        raise ValueError("weight_for_fusion 必须在 0~1 之间")

    if api_key_env is not None:
        api_key_env = str(api_key_env).strip()
        if api_key_env and not _ENV_NAME_RE.match(api_key_env):
            # 注意：错误信息只描述格式，不回显传入值（它可能是一个真实 key）。
            raise ValueError("apiKeyEnv 必须是大写/下划线组成的环境变量名（只存 env 名，不能填 key 值）")
        api_key_env = api_key_env or None

    wpaths: list[str] = []
    if weights_paths is not None:
        if isinstance(weights_paths, (str, os.PathLike)):
            wpaths = [str(weights_paths)]
        else:
            wpaths = [str(p) for p in weights_paths if str(p).strip()]

    if kind in ("api", "local_endpoint"):
        base_url = str(base_url or "").strip()
        parsed = urllib.parse.urlsplit(base_url)
        if parsed.scheme.lower() not in _ALLOWED_HTTP_SCHEMES or not parsed.netloc:
            raise ValueError(f"kind={kind} 需要合法的 base_url（http/https）")
        if _is_insecure_remote_url(base_url):
            raise ValueError(
                f"kind={kind} 的远程端点必须使用 https（本机回环地址可用 http）；"
                "明文 http 会泄露 API Key 与图片"
            )
        if kind == "api" and not api_key_env:
            raise ValueError("kind=api 需要 api_key_env（环境变量名，不是 key 值）")
        if kind == "local_endpoint" and not _is_local_url(base_url):
            raise ValueError("kind=local_endpoint 只接受本机回环地址；远端模型请登记为 kind=api")
    else:  # local_weights
        base_url = None
        if not wpaths:
            raise ValueError("kind=local_weights 需要 weights_paths（至少一个权重路径）")

    if cost_tier is None:
        cost_tier = "paid_api" if kind == "api" else "free_local"
    if cost_tier not in ("free_local", "paid_api"):
        raise ValueError("cost_tier 只能是 free_local / paid_api")

    ref: dict[str, Any]
    if isinstance(tested_accuracy_ref, Mapping):
        ref = copy.deepcopy(dict(tested_accuracy_ref))
        ref.setdefault("tested", bool(tested))
    else:
        ref = {"tested": bool(tested)}
    if not ref.get("tested"):
        ref.setdefault("note", "未实测 · 用户自加，仅供参考")
    is_tested = bool(ref.get("tested"))

    origin = {"api": "user_api", "local_endpoint": "user_endpoint", "local_weights": "user_weights"}[kind]
    fusion_source = bool({"vision", "bbox"} & set(caps))

    entry: dict[str, Any] = {
        "id": model_id,
        "display_name": display_name,
        "family": str(family or "user"),
        "kind": kind,
        "baseURL": base_url if base_url else None,
        "apiKeyEnv": api_key_env,
        "model": model,
        "weights_paths": wpaths,
        "capabilities": caps,
        "cost_tier": cost_tier,
        "latency_tier": latency_tier,
        "enabled": (enabled.strip().lower() in ("1", "true", "yes", "on")
                    if isinstance(enabled, str) else bool(enabled)),
        "fusion_source": fusion_source,
        "weight_for_fusion": weight,
        "tested": is_tested,
        "tested_accuracy_ref": ref,
        "last_health": {"status": "unknown", "at": None, "latency_ms": None},
        "source": "user",
        "user_added": True,
        "origin": origin,
        "notes": str(notes or ""),
    }

    # load→改→save 必须在同一把锁内：否则两个线程各自读旧盘再写回，会丢更新。
    with _REGISTRY_LOCK:
        target_path: Path | None = None
        if registry is None:
            target_path = Path(registry_path) if registry_path is not None else REGISTRY_PATH
            reg = load_registry(target_path)
        else:
            reg = _ensure_registry_dict(registry)
            if registry_path is not None:
                target_path = Path(registry_path)

        models = reg["models"]
        existing = next((i for i, m in enumerate(models) if str(m.get("id")) == model_id), None)
        if existing is not None:
            if not replace:
                raise ValueError(f"模型 id 已存在：{model_id}（如需覆盖请传 replace=True）")
            models[existing] = entry
        else:
            models.append(entry)

        if isinstance(registry, list):
            # 文档承诺“registry 传入时就地追加”；list 不能只改内部规范化副本。
            registry[:] = models
        if save and target_path is not None:
            save_registry(reg, target_path)
    return entry


# ---------------------------------------------------------------------------
# 路由（只读注册表；不调用模型）
# ---------------------------------------------------------------------------


def _health_status(entry: Mapping[str, Any]) -> str:
    last = entry.get("last_health")
    if isinstance(last, Mapping):
        return str(last.get("status") or "unknown").strip().lower()
    return "unknown"


def _route_tier(kind: str, task: str, policy: str) -> int:
    """路由层级（越小越先）。体现策略与「主路 / 补漏 / 回退」角色。"""
    if policy == "auto":
        if kind == "api":
            return 0  # auto：VLM API 主路优先
        if task == "bbox":
            return 1 if kind == "local_weights" else 2
        return 1 if kind == "local_endpoint" else 2
    if policy == "local_only":
        if task == "bbox":
            return 0 if kind == "local_weights" else 1
        return 0 if kind == "local_endpoint" else 1
    return 0  # api_only：只看 api


def _tier_reason(kind: str, task: str, policy: str) -> str:
    if policy == "auto":
        if kind == "api":
            return "策略 auto：API 视觉主路优先"
        if task == "bbox":
            if kind == "local_weights":
                return "策略 auto：本地 bbox 融合/补漏候选"
            return "策略 auto：本地端点 bbox 补漏候选"
        return "策略 auto：本地端点回退候选" if kind == "local_endpoint" else "策略 auto：本地权重回退候选"
    if policy == "local_only":
        return "策略 local_only：仅本地模型、不外发"
    return "策略 api_only：仅 API 模型"


def route(
    task: str,
    require_vision: bool = False,
    policy: str = "auto",
    registry: dict | list | None = None,
) -> dict:
    """按任务给出有序候选 + 理由 + fallback 链（不实际调用模型、不发网络请求）。

    ``task``: ``bbox`` / ``risk`` / ``review_second_opinion`` / ``text``。
    ``policy``: ``auto``（默认：API 视觉主路 -> 本地 bbox/端点补漏 -> rules -> human_review）、
    ``local_only``（仅 local_weights/local_endpoint，不外发）、
    ``api_only``（仅 api）。

    排序：健康可用（ok 先于 unknown；needs_key/unreachable/missing_weights 进 excluded）
    -> 策略层级（API 主路 / 本地补漏）-> 已实测优先 -> 参考 AP50 高者优先 -> 融合权重大者优先
    -> 注册表顺序。health 只读 ``entry["last_health"]``（不重新探测）。

    返回::

        {"task", "policy", "require_vision", "generated_at",
         "primary": id|None,
         "candidates": [{rank, id, display_name, kind, capabilities, cost_tier,
                         health_status, tested, accuracy, weight_for_fusion,
                         reasons: [...], reason: "..."}],
         "fallback_chain": [id, ..., "local_bbox_fusion", "rules", "human_review"],
         "local_fusion_sources": [{id, weight_for_fusion, tested, accuracy, ...}],
         "excluded": [{id, reasons: [...], health_status}],
         "terminal_notes": {...}, "notes": [...]}

    ``fallback_chain`` 是完整调用顺序（含主候选与终端兜底）；``primary`` 是第一个候选。
    对 ``risk`` / ``review_second_opinion``，当策略允许本地时链中含一个合成阶段
    ``local_bbox_fusion``（VLM API 不可用时的本地 bbox 多路融合兜底，具体源在
    ``local_fusion_sources``；bbox 源本身不是风险判定器，融合结果需经 rules/人审）。
    """
    task_key = str(task or "").strip().lower()
    if task_key not in TASK_CAPABILITIES:
        raise ValueError(f"未知 task {task!r}；支持：{', '.join(TASK_CAPABILITIES)}")
    if policy not in VALID_POLICIES:
        raise ValueError(f"未知 policy {policy!r}；支持：{', '.join(VALID_POLICIES)}")

    models = _model_list(registry)
    needed_any = TASK_CAPABILITIES[task_key]
    need_set = set(needed_any)

    scored: list[tuple[tuple, int, dict]] = []
    excluded: list[dict] = []

    for index, entry in enumerate(models):
        entry_id = str(entry.get("id") or f"model_{index}")
        health = _health_status(entry)
        caps = [str(c) for c in (entry.get("capabilities") or [])]
        cap_set = set(caps)
        kind = str(entry.get("kind") or "")

        reasons_out: list[str] = []
        if not entry.get("enabled", False):
            reasons_out.append("enabled=false（已停用）")
        hit = sorted(cap_set & need_set)
        if not hit:
            reasons_out.append(f"能力不匹配：缺少 {'/'.join(needed_any)}（实际 {', '.join(caps) or '无'}）")
        if task_key == "review_second_opinion" and kind == "local_weights":
            # 本地 bbox 权重只会出框，不能当第二意见模型；它们走 local_bbox_fusion 兜底阶段。
            reasons_out.append("local_weights 只作 bbox 融合源，不直接做 second opinion（见 local_bbox_fusion）")
        if require_vision and "vision" not in cap_set:
            reasons_out.append("require_vision=True 但缺少 vision")
        # R2-SM-01：local_only 不能只信 kind —— local_endpoint 也可能是远端 https 地址。
        if policy == "local_only" and (kind == "api" or (
                kind == "local_endpoint" and not _is_local_url(entry.get("baseURL")))):
            reasons_out.append("policy=local_only 排除 API 或非本机地址模型（不外发）")
        if policy == "api_only" and kind != "api":
            reasons_out.append("policy=api_only 仅保留 API 模型")
        if kind not in VALID_KINDS:
            reasons_out.append(f"未知 kind={kind!r}")
        if health in UNUSABLE_HEALTH:
            reasons_out.append(f"健康状态 {health}，不进入候选（先 check_health）")
        if reasons_out:
            excluded.append({"id": entry_id, "reasons": reasons_out, "health_status": health})
            continue

        health_rank = 0 if health == "ok" else 1
        tier = _route_tier(kind, task_key, policy)
        is_tested = _is_tested(entry)
        accuracy = tested_accuracy_score(entry)
        try:
            weight = float(entry.get("weight_for_fusion", 0.3))
        except (TypeError, ValueError):
            weight = 0.0

        reasons: list[str] = []
        reasons.append(f"能力匹配（{'/'.join(hit)}）" + ("；require_vision 满足" if require_vision else ""))
        reasons.append(_tier_reason(kind, task_key, policy))
        if health == "ok":
            reasons.append("健康 ok")
        else:
            reasons.append("健康 unknown（尚未检查，调用前请 check_health）")
        if is_tested and accuracy is not None:
            reasons.append(f"实测参考 AP50={accuracy:.4f}（探索性，非验收）")
        elif is_tested:
            reasons.append("已标注实测（无 AP50 数值）")
        else:
            reasons.append("未实测·仅供参考")
        reasons.append(f"融合权重={weight:g}")

        candidate = {
            "rank": 0,  # 排序后回填
            "id": entry_id,
            "display_name": entry.get("display_name", entry_id),
            "family": entry.get("family"),
            "kind": kind,
            "capabilities": caps,
            "cost_tier": entry.get("cost_tier"),
            "health_status": health,
            "tested": is_tested,
            "accuracy": accuracy,
            "weight_for_fusion": weight,
            "user_added": bool(entry.get("user_added", False)),
            "reasons": reasons,
            "reason": "；".join(reasons),
        }
        sort_key = (
            health_rank,
            tier,
            0 if is_tested else 1,
            -(accuracy if accuracy is not None else -1.0),
            -weight,
            index,
        )
        scored.append((sort_key, index, candidate))

    scored.sort(key=lambda item: item[0])
    candidates: list[dict] = []
    for rank, (_, _, candidate) in enumerate(scored, start=1):
        candidate["rank"] = rank
        candidates.append(candidate)

    chain = [c["id"] for c in candidates]
    local_fusion_sources: list[dict] = []
    if policy in ("auto", "local_only") and task_key in ("risk", "review_second_opinion"):
        # 蓝图 fallback：VLM API 不可用 -> 本地多路融合（YOLO 集成/开放词表/专用模型）-> 规则。
        # 这些 bbox 源不做风险判定，只作为本地融合兜底阶段，不混进「直接候选」。
        fusion_scored: list[tuple[tuple, int, dict]] = []
        for index, entry in enumerate(models):
            if not entry.get("enabled", False):
                continue
            caps = set(str(c) for c in (entry.get("capabilities") or []))
            if "bbox" not in caps:
                continue
            kind = str(entry.get("kind") or "")
            if kind not in ("local_weights", "local_endpoint"):
                continue
            if kind == "local_endpoint" and not _is_local_url(entry.get("baseURL")):
                continue  # R2-SM-01：远端 local_endpoint 不能作为本地融合源
            if entry.get("cost_tier") == "paid_api":
                continue
            if entry.get("fusion_source") is False:
                continue
            health = _health_status(entry)
            if health in UNUSABLE_HEALTH:
                continue
            is_tested = _is_tested(entry)
            accuracy = tested_accuracy_score(entry)
            try:
                weight = float(entry.get("weight_for_fusion", 0.3))
            except (TypeError, ValueError):
                weight = 0.0
            item = {
                "id": str(entry.get("id") or f"model_{index}"),
                "display_name": entry.get("display_name", entry.get("id")),
                "kind": kind,
                "capabilities": sorted(caps),
                "health_status": health,
                "tested": is_tested,
                "accuracy": accuracy,
                "weight_for_fusion": weight,
                "user_added": bool(entry.get("user_added", False)),
            }
            fusion_scored.append(
                (
                    (
                        0 if health == "ok" else 1,
                        0 if is_tested else 1,
                        -(accuracy if accuracy is not None else -1.0),
                        -weight,
                        index,
                    ),
                    index,
                    item,
                )
            )
        fusion_scored.sort(key=lambda pair: pair[0])
        local_fusion_sources = [item for _, _, item in fusion_scored]
        if local_fusion_sources:
            chain.append(TERMINAL_LOCAL_FUSION)
    if task_key in ("bbox", "risk", "review_second_opinion"):
        if policy in ("auto", "local_only"):
            chain.append(TERMINAL_RULES)
    chain.append(TERMINAL_HUMAN)

    notes = [
        "route 只读注册表 last_health，不重新探测、不调用任何模型。",
        "fallback_chain 是完整调用顺序（含主候选与终端兜底）；primary 为第一个候选。",
        "本地多路融合：risk/review_second_opinion 的 local_bbox_fusion 阶段源见 local_fusion_sources；bbox 任务的结果始终应经 src/bbox_fusion.py 融合（源见 fusion_sources_from_registry）。",
        "准确率数字仅为探索性参考，不是验收；未实测模型仅供参考。",
    ]
    if policy == "auto":
        notes.append("policy=auto：API 视觉主路优先；本地 bbox 源作为多路融合/补漏，失败时逐级回退。")
    elif policy == "local_only":
        notes.append("policy=local_only：只返回本地模型，不外发任何数据。")
    else:
        notes.append("policy=api_only：只返回 API 模型；本地模型不进入候选。")

    return {
        "task": task_key,
        "policy": policy,
        "require_vision": bool(require_vision),
        "generated_at": _now(),
        "primary": candidates[0]["id"] if candidates else None,
        "candidates": candidates,
        "fallback_chain": chain,
        "local_fusion_sources": local_fusion_sources,
        "excluded": excluded,
        "terminal_notes": {k: v for k, v in _TERMINAL_NOTES.items() if k in chain},
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# 多路融合来源
# ---------------------------------------------------------------------------


def fusion_sources_from_registry(registry: dict | list | None = None) -> list[dict]:
    """返回应进入多路融合的源（已启用、且为视觉/bbox 源）。

    规则：``enabled`` 为真，且 ``fusion_source`` 不为 False，且 capabilities 含
    ``vision`` 或 ``bbox``。``add_user_model`` 对 vision/bbox 用户模型自动置
    ``fusion_source=True``。保持注册表顺序（稳定优先级）。
    每项：``id, display_name, family, kind, capabilities, supports_bbox, weight,
    weight_for_fusion, tested, accuracy, tested_accuracy_ref, fusion_source,
    user_added, source, weights_paths, baseURL, note``。
    ``note`` 对未实测模型为「未实测·仅供参考」。
    """
    out: list[dict] = []
    for entry in _model_list(registry):
        if not entry.get("enabled", False):
            continue
        caps = [str(c) for c in (entry.get("capabilities") or [])]
        visual = {"bbox", "vision"} & set(caps)
        if not visual:
            continue
        fs = entry.get("fusion_source")
        if fs is False:
            continue
        if fs is not True and not visual:
            continue
        ref = entry.get("tested_accuracy_ref")
        tested = _is_tested(entry)
        weight = entry.get("weight_for_fusion", 0.3)
        try:
            weight = float(weight)
        except (TypeError, ValueError):
            weight = 0.3
        out.append(
            {
                "id": entry.get("id"),
                "display_name": entry.get("display_name", entry.get("id")),
                "family": entry.get("family"),
                "kind": entry.get("kind"),
                "capabilities": caps,
                "supports_bbox": "bbox" in caps,
                "weight": weight,
                "weight_for_fusion": weight,
                "tested": tested,
                "accuracy": tested_accuracy_score(entry),
                "tested_accuracy_ref": copy.deepcopy(ref) if isinstance(ref, Mapping) else ref,
                "fusion_source": True,
                "user_added": bool(entry.get("user_added", False)),
                "source": entry.get("source", "builtin"),
                "weights_paths": list(entry.get("weights_paths") or []),
                "baseURL": entry.get("baseURL"),
                "note": "未实测·仅供参考" if not tested else "",
            }
        )
    return out

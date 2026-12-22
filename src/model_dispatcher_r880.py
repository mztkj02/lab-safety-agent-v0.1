"""统一模型调度器（r880）：把「路由预览」变成「真派活 + 失败降级 + 记录」。

r816 的 ``src/model_gateway.py::route()`` 只回答「**如果**要调，候选顺序是什么」——
它不建连接、不发请求、不重试、不降级。本模块补上后半截：

    route()（预览：谁先谁后、为什么） -> Dispatcher（执行：真调、失败换人、全失败转人审）

边界（与 ``reports/fusion/qa/DISPATCHER_r880.md`` 一致）：

- **只做视觉调用编排**：``call_vision(image, prompt)`` 一个入口；不写结论、不改判定阈值、
  不落判定结果。风险判定仍然由 pipeline / rules / 人审负责。
- 三类后端统一到同一接口，可注入、可 mock：
  ``OpenAICompatBackend``（OpenAI / 智谱 / Kimi / CommandCode / 本地 Ollama 等
  OpenAI 兼容端点）、``AnthropicBackend``（``src/llm.py::AnthropicVisionLLM``）、
  ``LocalBackend``（Ollama 端点，OpenAI 兼容子类）。
- **绝不抛异常、绝不静默丢**：``dispatch_vision`` 永远返回 dict；全失败时
  ``{"ok": False, "fallback": "human_review", ...}``，并把每一步写进 ``routing_log``。
- **只有一个后端也能调度**：调度 = 编排 + 容错 + 并发 + 降级，不等于「多模型投票」。
  单候选成功即返回；单候选失败就直接进人审兜底（见 ``demo_single_model_mode()``）。
- Key 只从环境变量 / 显式入参读，**任何返回值、routing_log、JSONL 都不回显 key**。

主要 API::

    OpenAICompatBackend(name, model, base_url=..., api_key=..., api_key_env=...)
    AnthropicBackend(name, model, base_url=..., api_key=..., api_key_env=...)
    LocalBackend(name, model, base_url="http://127.0.0.1:11434/v1")   # Ollama

    Dispatcher(backends, policy="auto"|"local_only"|"api_only"|"local_first",
               max_attempts=2, ledger_path=None)
        .dispatch_vision(task, image, prompt, max_tokens=..., expect_json=False) -> dict
        .describe() -> dict                     # 给 UI「当前怎么调度」用
        .candidates() -> dict                   # 只看候选/排除，不调用

    describe_policy(policy) -> str               # 一句人话
    available_policies() -> list[dict]
    build_backends_from_registry(registry=None, env=None) -> (backends, notes)
    append_ledger(record, path=None) / read_ledger(path) / verify_ledger(path)
    demo_single_model_mode() -> dict              # 单模型场景演算（不发请求）

``call_vision`` 返回::

    {"backend", "kind", "model", "ok", "text", "data", "latency_s", "usage",
     "error_kind", "error_kind_zh", "error"}

``error_kind``：``rate_limit`` / ``timeout`` / ``auth`` / ``http`` / ``network`` /
``empty`` / ``parse`` / ``config`` / ``unknown``。前四类是可换候选重试的，``auth`` /
``config`` 换候选通常也没用（但调度器仍按顺序试完再用光预算，理由写进 routing_log）。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import socket
import tempfile
import threading
import time
import urllib.error
import urllib.parse
from url_safety import is_local_http_host
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Sequence

# Windows 的 mimetypes 数据库可能没有 .webp（实测 guess_type → None）；注册后
# OpenAI data URI 与 llm._anthropic_image_payload 的 media_type 才会是 image/webp。
if mimetypes.guess_type("x.webp")[0] != "image/webp":
    mimetypes.add_type("image/webp", ".webp")

try:  # 包内导入
    from .llm import (
        AnthropicVisionLLM,
        OpenAICompatibleVisionLLM,
        _anthropic_image_payload,
        anthropic_response_text,
        extract_json,
        is_anthropic_endpoint,
        load_llm_settings,
    )
    from .model_gateway import load_registry
except ImportError:  # 直接把 src/ 放进 sys.path 的脚本 / 测试
    from llm import (  # type: ignore[no-redef]
        AnthropicVisionLLM,
        OpenAICompatibleVisionLLM,
        _anthropic_image_payload,
        anthropic_response_text,
        extract_json,
        is_anthropic_endpoint,
        load_llm_settings,
    )
    from model_gateway import load_registry  # type: ignore[no-redef]

__all__ = [
    "ROOT",
    "SCHEMA",
    "LEDGER_PATH",
    "POLICIES",
    "VALID_POLICIES",
    "ERROR_KINDS",
    "HUMAN_REVIEW",
    "MODEL_POLICIES",
    "normalize_model_policy",
    "load_model_policy_preference",
    "VisionBackend",
    "OpenAICompatBackend",
    "AnthropicBackend",
    "LocalBackend",
    "Dispatcher",
    "describe_policy",
    "available_policies",
    "build_backends_from_registry",
    "backend_from_llm_settings",
    "append_ledger",
    "read_ledger",
    "verify_ledger",
    "ledger_anchor",
    "LEDGER_HMAC_ENV",
    "classify_error",
    "demo_single_model_mode",
]

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "model-dispatcher-r880-v1"

#: 调度台账默认落点（默认不写：``Dispatcher(ledger_path=...)`` 显式开启）。
#: r896 MD-12：落仓库根的 tmp/（.gitignore 已忽略 /tmp*/），不再写进 QA 目录。
LEDGER_PATH = ROOT / "tmp" / "dispatcher_ledger_r880.jsonl"

#: 策略：auto=云端主路→本地兜底；local_only=只本地；api_only=只云端；local_first=本地主路→云端兜底。
POLICIES = ("auto", "local_only", "api_only", "local_first")
VALID_POLICIES = POLICIES

HUMAN_REVIEW = "human_review"
TERMINAL_OK = "ok"

#: 可换候选的失败类型（其余类型也照样按顺序试完预算，只是「换一个大概率也没用」）。
RETRYABLE_KINDS = ("rate_limit", "timeout", "http", "network", "empty", "parse", "unknown")

ERROR_KINDS = (
    "rate_limit", "timeout", "auth", "http", "network",
    "empty", "parse", "config", "unknown",
)

ERR_KIND_ZH = {
    "rate_limit": "限流（429/配额）",
    "timeout": "超时",
    "auth": "鉴权失败（key 错/过期）",
    "http": "HTTP 错误（4xx/5xx，非 401/403/429）",
    "network": "网络不可达/连接被拒",
    "empty": "返回空正文（可能被 max_tokens 截断）",
    "parse": "返回内容无法解析为 JSON",
    "config": "配置缺失（无 key / 协议不匹配）",
    "unknown": "未知错误",
}

#: 不能进候选的健康状态（与 model_gateway 的口径对齐）。
UNUSABLE_HEALTH = ("down", "unreachable", "needs_key", "missing_weights")
VALID_HEALTH = ("ok", "unknown") + UNUSABLE_HEALTH

#: 成本档位排序：同层级（本地/云端）内先试便宜的。
COST_ORDER = {"free_local": 0, "free_api": 1, "paid_api": 2}
#: PREFS-14：preferences.model_policy 的受支持取值；其它值/读取失败 fail-open 为 auto。
MODEL_POLICIES = ("auto", "cheap", "quality")


def normalize_model_policy(value: Any) -> str:
    text = str(value or "").strip().lower()
    return text if text in MODEL_POLICIES else "auto"


def load_model_policy_preference() -> str:
    """读 preferences 的 model_policy；缺文件/坏 JSON/非法值/任何异常都回 auto。"""
    try:
        import preferences_r885 as prefs  # 懒导入：偏好层坏了也不影响调度器导入
        data = prefs.load()
    except Exception:  # noqa: BLE001 - fail-open 到原来的 auto 选路
        return "auto"
    if not isinstance(data, Mapping):
        return "auto"
    return normalize_model_policy(data.get("model_policy"))

_GENESIS = "0" * 64
_CST = timezone(timedelta(hours=8))
_RATE_LIMIT_RE = re.compile(r"\b429\b")
_HTTP_STATUS_RE = re.compile(r"\bHTTP\s+[45]\d\d\b")
_LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1", "0.0.0.0")


def _now() -> str:
    return datetime.now(_CST).isoformat(timespec="seconds")


def _canonical(obj: Any) -> str:
    """稳定序列化（台账哈希需要跨机器可复算）。"""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _text_len(value: Any) -> int:
    return len(value) if isinstance(value, str) else 0


def _scrub(text: Any, secrets: Iterable[Any] = ()) -> str:
    """把可能意外出现在错误文本/台账里的 key 值替成 ``***``（r883 审计要求）。"""
    out = str(text)
    for secret in secrets:
        value = str(secret or "")
        if len(value) >= 6 and value in out:
            out = out.replace(value, "***")
    return out


def _scrub_obj(value: Any, secrets: Iterable[Any], depth: int = 0) -> Any:
    """递归擦除 dict/list 里的 key 值（台账用）。"""
    if depth > 8:
        return "<max_depth>"
    if isinstance(value, str):
        return _scrub(value, secrets)
    if isinstance(value, Mapping):
        return {str(k): _scrub_obj(v, secrets, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub_obj(v, secrets, depth + 1) for v in value]
    return value


# ---------------------------------------------------------------------------
# 图片入参归一：路径 / bytes 都接受
# ---------------------------------------------------------------------------


def _image_suffix_for_bytes(data: bytes) -> str:
    """Return a file suffix matching the image magic bytes (default .jpg).

    r896 MD-02：bytes 以前一律写 .jpg，PNG/WebP bytes 会被 OpenAI data URI /
    Anthropic media_type 标成 image/jpeg。后缀只影响 MIME 猜测，不需要完整解码。
    """
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:2] == b"BM":
        return ".bmp"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tif"
    return ".jpg"


@contextmanager
def as_image_path(image: Any) -> Iterator[Path]:
    """把 ``image``（路径或 bytes）变成一个可读的本地路径；bytes 用临时文件承载。"""
    if isinstance(image, (str, os.PathLike)):
        path = Path(image)
        if not path.exists():
            raise FileNotFoundError(f"图片不存在：{path}")
        yield path
        return
    if isinstance(image, (bytes, bytearray)):
        if not image:
            raise ValueError("图片 bytes 为空")
        raw = bytes(image)
        fd, name = tempfile.mkstemp(prefix="dispatcher_r880_", suffix=_image_suffix_for_bytes(raw))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
            yield Path(name)
        finally:
            try:
                os.unlink(name)
            except OSError:
                pass
        return
    raise TypeError(f"image 只接受路径或 bytes，收到 {type(image).__name__}")


# ---------------------------------------------------------------------------
# 错误分类
# ---------------------------------------------------------------------------


def classify_error(exc: BaseException | None) -> str:
    """把客户端抛出的异常折叠成 ``ERROR_KINDS`` 里的一类，供换候选/记录用。

    ``llm.py`` 的客户端把 HTTP 状态码写进了异常消息（``HTTP 429: ...``），这里的
    分类是字符串判定，不依赖具体异常类型——客户端的重试策略以后改了也不会失效。
    **只看消息首行**：客户端在超时/重试耗尽的异常末尾统一追加「若是 429，说明…」提示，
    不截断会把「连接被拒」「超时」误判成 rate_limit（r880 真调时踩到过）。
    """
    if exc is None:
        return "unknown"
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return "timeout"
        if isinstance(reason, (ConnectionError, OSError)):
            return "network"
    msg = str(exc)
    lines = msg.splitlines()
    head = lines[0] if lines else msg
    low = head.lower()
    if "缺少 api key" in low or "缺 key" in low or "未配置环境变量" in head:
        return "config"
    if "timed out" in low or "timeout" in low or "超时" in head:
        return "timeout"
    if ("urlopen error" in low or "winerror 10061" in low or "refused" in low
            or "connection" in low or "网络不可达" in head):
        return "network"
    if _RATE_LIMIT_RE.search(head) or "rate limit" in low or "限流" in head or "quota" in low:
        return "rate_limit"
    if "鉴权失败" in head or "api key" in low or "unauthorized" in low:
        return "auth"
    if "401" in head or "403" in head:
        return "auth"
    if _HTTP_STATUS_RE.search(head):
        return "http"
    if "无法从模型返回中解析" in msg:
        return "parse"
    if "模型返回为空" in msg or "空正文" in msg:
        return "empty"
    if "图片不存在" in msg:
        return "config"
    if "protocol" in low or "协议" in msg or "anthropic 协议" in low:
        return "config"
    if isinstance(exc, (ConnectionError, OSError)) and "connect" in low:
        return "network"
    return "unknown"


def _tune_client(client: Any, timeout: int) -> Any:
    """把 ``llm.py`` 客户端调成「单次尝试 + 按后端自己的超时」。

    两处坑（r880 真调实测）：

    1. 客户端 ``__init__`` 会被环境变量 ``SAFETY_LLM_TIMEOUT``（项目 .env=90）覆盖
       timeout，后端传的 ``timeout=`` 不生效 → 这里写回；
    2. 客户端重试公式 ``max(max_retries + 1, 2) + rate_limit_retries`` 有 2 的下限，
       即使 ``max_retries=0`` 也会发 2 次 → ``rate_limit_retries=-1`` 让实际只发 1 次。

    r896 MD-08 澄清：调度器**不做同后端重试/退避**——``max_attempts`` 只数候选，
    每候选一次；单候选失败即 human_review（有意 fail-fast，不原地等 timeout）。
    """
    try:
        client.timeout = int(timeout)
        client.max_retries = 0
        client.rate_limit_retries = -1
    except Exception:  # noqa: BLE001 - 假 client 没有这些属性也不影响
        pass
    return client


def _usage_from_raw(raw: Mapping[str, Any] | None) -> dict:
    """挑出 token 用量（OpenAI 与 Anthropic 的字段名一致，嵌套位置不同）。"""
    if not isinstance(raw, Mapping):
        return {}
    usage = raw.get("usage")
    if not isinstance(usage, Mapping):
        return {}
    out = {}
    for key in ("prompt_tokens", "completion_tokens", "total_tokens",
                "input_tokens", "output_tokens"):
        if key in usage:
            try:
                out[key] = int(usage[key])
            except (TypeError, ValueError):
                out[key] = usage[key]
    return out or {k: v for k, v in usage.items() if isinstance(v, (int, float))}


# ---------------------------------------------------------------------------
# 后端：统一 call_vision
# ---------------------------------------------------------------------------


class VisionBackend:
    """一个可调用的视觉后端。

    ``call_vision`` 是唯一对外入口，保证：

    - 永远返回 dict（不抛）；
    - ``latency_s`` 含整个 HTTP 往返 + 解析；
    - ``error_kind`` 用 :func:`classify_error` 归类；
    - ``expect_json=True`` 时才要求正文可解析为 JSON（否则原样返回文本）。
    """

    kind = "api"

    def __init__(
        self,
        name: str,
        model: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        api_key_env: str | None = None,
        timeout: int = 120,
        max_tokens: int = 1024,
        reasoning_effort: str | None = None,
        image_format: str | None = None,
        cost_tier: str = "paid_api",
        health: str = "unknown",
        capabilities: Sequence[str] = ("vision",),
        note: str = "",
    ) -> None:
        if not str(name or "").strip():
            raise ValueError("backend name 不能为空")
        self.name = str(name).strip()
        self.model = str(model or "").strip()
        self.base_url = (base_url or "").strip() or None
        self.api_key = api_key
        self.api_key_env = api_key_env
        self.timeout = int(timeout)
        self.max_tokens = int(max_tokens)
        self.reasoning_effort = reasoning_effort
        self.image_format = image_format
        self.cost_tier = cost_tier
        self.health = health
        self.capabilities = tuple(str(c) for c in capabilities) or ("vision",)
        self.note = note
        self._client_obj: Any = None
        # r896 MD-09：client 是可变对象（invoke 会写 max_tokens/reasoning_effort）；
        # 缓存必须按线程隔离，否则并发线程会互相串限。
        self._client_local = threading.local()

    def _cached_client(self) -> Any:
        return getattr(self._client_local, "client", None)

    def _cache_client(self, client: Any) -> Any:
        self._client_local.client = client
        return client

    # --- key 解析 ---------------------------------------------------------
    def resolve_api_key(self, env: Mapping[str, str] | None = None) -> str:
        """显式 key 优先；否则按 ``api_key_env`` 从环境变量读。不回显。"""
        if self.api_key:
            return str(self.api_key)
        if not self.api_key_env:
            return ""
        source = env if env is not None else os.environ
        return str(source.get(self.api_key_env) or "")

    def key_configured(self) -> bool:
        return bool(self.resolve_api_key())

    def key_env_name(self) -> str | None:
        return self.api_key_env

    # --- 对外入口 ---------------------------------------------------------
    def call_vision(
        self,
        image: Any,
        prompt: str,
        max_tokens: int | None = None,
        expect_json: bool = False,
    ) -> dict:
        started = time.perf_counter()
        out: dict[str, Any] = {
            "backend": self.name,
            "kind": self.kind,
            "model": self.model,
            "ok": False,
            "text": "",
            "data": None,
            "latency_s": 0.0,
            "usage": {},
            "error_kind": None,
            "error_kind_zh": "",
            "error": None,
        }
        try:
            with as_image_path(image) as path:
                client = self.make_client()
                text, raw = self.invoke(client, path, prompt, max_tokens or self.max_tokens)
            out["usage"] = _usage_from_raw(raw)
            body = (text or "").strip()
            if not body:
                out["error_kind"] = "empty"
                out["error"] = "模型返回空正文（max_tokens 被 reasoning 占满或链路截断）"
            elif expect_json:
                try:
                    out["data"] = extract_json(body)
                    out["text"] = body
                    out["ok"] = True
                except ValueError as exc:  # 正文不可解析：换候选，而不是诈成功
                    out["text"] = body
                    out["error_kind"] = "parse"
                    out["error"] = str(exc)[:300]
            else:
                out["text"] = body
                out["ok"] = True
        except Exception as exc:  # noqa: BLE001 - 调度器边界：一律折叠成 error_kind
            out["error_kind"] = classify_error(exc)
            # r883：错误文本可能被上游响应回显 key（如 "invalid key sk-..."）→ 落盘/返回前擦掉
            out["error"] = _scrub(f"{type(exc).__name__}: {exc}", [self.resolve_api_key()])[:500]
        finally:
            out["latency_s"] = round(time.perf_counter() - started, 4)
            if out["error_kind"]:
                out["error_kind_zh"] = ERR_KIND_ZH.get(out["error_kind"], "")
        return out

    # --- 子类实现 ---------------------------------------------------------
    def make_client(self) -> Any:
        """懒加载客户端；测试可覆盖为假 client / 直接覆盖 :meth:`invoke`。"""
        raise NotImplementedError

    def invoke(self, client: Any, path: Path, prompt: str, max_tokens: int) -> tuple[str, Any]:
        """返回 ``(正文字符串, 原始响应 dict)``；原始响应只用于取 usage。"""
        raise NotImplementedError

    # --- 给 UI / 台账 -----------------------------------------------------
    def describe(self) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "model": self.model,
            "capabilities": list(self.capabilities),
            "cost_tier": self.cost_tier,
            "health": self.health,
            "key_env": self.api_key_env,
            "key_configured": self.key_configured(),
            "note": self.note,
        }

    def __repr__(self) -> str:  # pragma: no cover - 调试友好
        return f"<{type(self).__name__} {self.name} kind={self.kind} model={self.model}>"


class OpenAICompatBackend(VisionBackend):
    """OpenAI 兼容端点：OpenAI / 智谱 / Kimi / CommandCode / Ollama……

    复用 ``src/llm.py::OpenAICompatibleVisionLLM`` 的鉴权、代理绕行、错误解码与
    400 降级逻辑，但把两个重试开关关到 0：**重试策略归调度器**（换候选比原地重试快，
    尤其 429 的原退避 6 次能睡几分钟，会把单次判定拖死）。
    """

    kind = "api"

    def __init__(self, name: str, model: str, **kwargs: Any) -> None:
        kwargs.setdefault("cost_tier", "paid_api")
        super().__init__(name, model, **kwargs)

    def make_client(self) -> Any:
        cached = self._cached_client()
        if cached is not None:
            return cached
        key = self.resolve_api_key()
        if not key:
            raise ValueError(
                f"缺少 API Key：backend={self.name} 需要环境变量 {self.api_key_env or '(未指定)'}"
            )
        client = OpenAICompatibleVisionLLM(
            api_key=key,
            base_url=self.base_url,
            model=self.model or None,
            timeout=self.timeout,
            max_retries=0,
            rate_limit_retries=0,
        )
        # 透明切换的坑：base_url 命中 anthropic 时 __new__ 会返回 AnthropicVisionLLM，
        # 它的 _post 签名不同，继续走 OpenAI 路径会报莫名其妙的 TypeError。
        if isinstance(client, AnthropicVisionLLM):
            raise ValueError(
                f"backend={self.name} 的 base_url 是 Anthropic 协议，请改用 AnthropicBackend"
            )
        if self.image_format:
            client.image_format = self.image_format
        _tune_client(client, self.timeout)
        return self._cache_client(client)

    def invoke(self, client: Any, path: Path, prompt: str, max_tokens: int) -> tuple[str, Any]:
        image_format = self.image_format or getattr(client, "image_format", "data_uri")
        mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        url = b64 if image_format == "base64" else f"data:{mime};base64,{b64}"
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": url}},
                ],
            }
        ]
        if max_tokens:
            client.max_tokens = int(max_tokens)
        if self.reasoning_effort is not None:
            client.reasoning_effort = str(self.reasoning_effort)
        # response_format=False：调度器要的是「模型说了什么」，不是「必须是 JSON」；
        # 强制 json_object 会让不支持该参数的国内端点 400（客户端会再降级重发一次，浪费一次往返）。
        data = client._post(messages, response_format=False)  # noqa: SLF001 - 同仓库内部协作
        return client._content(data), data  # noqa: SLF001


class AnthropicBackend(VisionBackend):
    """Anthropic Messages 协议（``src/llm.py::AnthropicVisionLLM``）。"""

    kind = "api"

    def __init__(self, name: str, model: str, **kwargs: Any) -> None:
        kwargs.setdefault("cost_tier", "paid_api")
        kwargs.setdefault("base_url", "https://api.anthropic.com/v1")
        super().__init__(name, model, **kwargs)

    def make_client(self) -> Any:
        cached = self._cached_client()
        if cached is not None:
            return cached
        key = self.resolve_api_key()
        if not key:
            raise ValueError(
                f"缺少 API Key：backend={self.name} 需要环境变量 {self.api_key_env or '(未指定)'}"
            )
        client = AnthropicVisionLLM(
            api_key=key,
            base_url=self.base_url,
            model=self.model or None,
            timeout=self.timeout,
            max_retries=0,
            rate_limit_retries=0,
            provider="anthropic",
        )
        _tune_client(client, self.timeout)
        return self._cache_client(client)

    def invoke(self, client: Any, path: Path, prompt: str, max_tokens: int) -> tuple[str, Any]:
        media_type, data_b64 = _anthropic_image_payload(path)
        blocks: list[dict] = [
            {"type": "text", "text": prompt},
            {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data_b64}},
        ]
        if max_tokens:
            client.max_tokens = int(max_tokens)  # Anthropic 的 max_tokens 是必填字段
        data = client._post([{"role": "user", "content": blocks}])  # noqa: SLF001
        return anthropic_response_text(data), data


class LocalBackend(OpenAICompatBackend):
    """本机端点（默认 Ollama ``127.0.0.1:11434/v1``，OpenAI 兼容，key 随便填）。

    Ollama 不校验 key，但 ``llm.py`` 的客户端要求非空，所以默认 ``api_key="ollama"``。
    **图片格式固定默认 data_uri**：实测 Ollama 的 ``/v1/chat/completions`` 只吃
    ``data:image/jpeg;base64,...``，裸 base64 会 400 ``invalid image input``；而项目
    ``.env`` 里的 ``SAFETY_LLM_IMAGE_FORMAT=base64`` 是给智谱配的，不能被本机后端继承。
    """

    kind = "local"
    DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"

    def __init__(self, name: str, model: str, **kwargs: Any) -> None:
        kwargs.setdefault("base_url", self.DEFAULT_BASE_URL)
        if not str(kwargs.get("base_url") or "").strip():
            # 显式传 None/"" 时不能落进 OpenAI 客户端的 settings 回退（那可能是云端地址）
            kwargs["base_url"] = self.DEFAULT_BASE_URL
        kwargs.setdefault("api_key", "ollama")
        kwargs.setdefault("image_format", "data_uri")
        kwargs.setdefault("cost_tier", "free_local")
        kwargs.setdefault("health", "unknown")
        super().__init__(name, model, **kwargs)

    def probe(self, timeout: float = 2.0) -> dict:
        """轻量健康检查：只 ``GET /models``，不调模型、不烧 token。"""
        started = time.perf_counter()
        url = f"{(self.base_url or self.DEFAULT_BASE_URL).rstrip('/')}/models"
        out: dict[str, Any] = {"backend": self.name, "url": url, "ok": False,
                               "latency_s": 0.0, "models": [], "error": None}
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            models = [str(m.get("id")) for m in (data.get("data") or []) if isinstance(m, Mapping)]
            out["models"] = models
            out["ok"] = True
            if not self.model and models:
                self.model = models[0]
        except Exception as exc:  # noqa: BLE001
            out["error"] = f"{type(exc).__name__}: {exc}"[:300]
        finally:
            out["latency_s"] = round(time.perf_counter() - started, 4)
        self.health = "ok" if out["ok"] else "down"
        return out


# ---------------------------------------------------------------------------
# 台账：prev_hash -> hash 的 JSONL（一次性写入，防篡改/断链可验）
# ---------------------------------------------------------------------------

# r889 (AUDIT_CODE_r883 P2-11): 读末尾 hash → 追加新行必须是一个临界区。
# AdaptivePool 会多线程同时 dispatch_vision；没有锁时两个 worker 读到同一个
# prev_hash，第二条记录就断链。模块级锁覆盖所有 ledger 路径（写少、读多，不热）。
_LEDGER_LOCK = threading.Lock()
LEDGER_HMAC_ENV = "SAFETY_DISPATCH_LEDGER_HMAC_KEY"


def _ledger_hmac_key(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    return str(source.get(LEDGER_HMAC_ENV) or "").strip()


def _ledger_digest(prev_hash: str, body: Mapping[str, Any], hash_alg: str = "sha256") -> str:
    """台账条目的摘要。sha256 兼容旧链；hmac-sha256 需环境变量密钥（r896 MD-11）。"""
    payload = (str(prev_hash) + "|" + _canonical(body)).encode("utf-8")
    if hash_alg == "hmac-sha256":
        key = _ledger_hmac_key()
        if not key:
            raise ValueError(f"台账使用 hmac-sha256 但缺少环境变量 {LEDGER_HMAC_ENV}")
        return hmac.new(key.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    if hash_alg != "sha256":
        raise ValueError(f"未知台账 hash_alg={hash_alg!r}")
    return _sha256(str(prev_hash) + "|" + _canonical(body))


def _decode_ledger_entry(raw_line: bytes, line_no: int) -> dict:
    """单行台账解码：合法对象原样返回；坏行（含非 UTF-8/非对象）转 _broken 记录，不抛。"""
    try:
        text = raw_line.decode("utf-8")
    except UnicodeDecodeError:
        return {"_broken": True, "_line": line_no, "_reason": "invalid_utf8",
                "_raw": raw_line[:200].decode("utf-8", errors="replace")}
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return {"_broken": True, "_line": line_no, "_reason": "invalid_json", "_raw": text[:200]}
    if not isinstance(obj, dict):
        return {"_broken": True, "_line": line_no, "_reason": "not_object", "_raw": text[:200]}
    return obj


def append_ledger(record: Mapping[str, Any], path: str | os.PathLike | None = None) -> dict:
    """把一条记录接到台账尾部，回填 ``ts`` / ``prev_hash`` / ``hash`` 后返回。"""
    target = Path(path) if path is not None else LEDGER_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    # 整段「读尾 hash → 计算 → 追加」在锁内完成；flush + fsync 后返回，
    # 保证下一个线程读到的是已经落盘的完整一行。
    with _LEDGER_LOCK:
        prev_hash = _GENESIS
        hash_alg = "hmac-sha256" if _ledger_hmac_key() else "sha256"
        if target.exists():
            try:
                lines = target.read_bytes().splitlines()
            except OSError:
                raise
            for raw_line in reversed(lines):
                if not raw_line.strip():
                    continue
                try:
                    tail = json.loads(raw_line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError("台账尾行损坏，拒绝追加（请先修复/归档）") from exc
                if not isinstance(tail, dict):
                    raise ValueError("台账尾行不是 JSON 对象，拒绝追加（请先修复/归档）")
                prev_hash = str(tail.get("hash") or _GENESIS)
                break

        body = {k: v for k, v in dict(record).items() if k not in ("hash", "prev_hash")}
        body.setdefault("schema", SCHEMA)
        body.setdefault("ts", _now())
        body["prev_hash"] = prev_hash
        body["hash_alg"] = hash_alg
        entry = dict(body)
        entry["hash"] = _ledger_digest(prev_hash, body, hash_alg)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(_canonical(entry) + "\n")
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
    return entry


def read_ledger(path: str | os.PathLike | None = None) -> list[dict]:
    """读台账（坏行跳过并记 ``_broken``，不抛）。"""
    target = Path(path) if path is not None else LEDGER_PATH
    if not target.exists():
        return []
    try:
        raw = target.read_bytes()
    except OSError as exc:
        return [{"_broken": True, "_line": 0, "_reason": "read_error",
                 "_raw": f"{type(exc).__name__}"}]
    out: list[dict] = []
    for index, raw_line in enumerate(raw.split(b"\n"), start=1):
        raw_line = raw_line.rstrip(b"\r")
        if not raw_line.strip():
            continue
        out.append(_decode_ledger_entry(raw_line, index))
    return out


def verify_ledger(
    path: str | os.PathLike | None = None,
    *,
    expected_entries: int | None = None,
    expected_hash: str | None = None,
) -> dict:
    """逐条复算哈希链；返回 ``{"ok", "entries", "broken_at", "reason"}``。

    r896 MD-11：设 ``SAFETY_DISPATCH_LEDGER_HMAC_KEY`` 后新条目用 HMAC-SHA256
    （整链重写没有密钥就不通过）。链本身无长度锚点 —— 删尾必须由调用方把
    :func:`ledger_anchor` 的结果存到外部，再传 ``expected_entries``/``expected_hash`` 校验。
    无密钥时只是 tamper-evident（防误改），不是 tamper-proof。
    """
    records = read_ledger(path)
    prev = _GENESIS
    for index, entry in enumerate(records):
        if entry.get("_broken"):
            why = entry.get("_reason") or "invalid"
            return {"ok": False, "entries": len(records), "broken_at": index,
                    "reason": f"第 {index + 1} 行不是合法 JSON 对象（{why}）"}
        body = {k: v for k, v in entry.items() if k != "hash"}
        expected_prev = body.get("prev_hash") or _GENESIS
        if expected_prev != prev:
            return {"ok": False, "entries": len(records), "broken_at": index,
                    "reason": f"第 {index + 1} 条 prev_hash 与上一条 hash 不接"}
        hash_alg = str(entry.get("hash_alg") or "sha256")
        try:
            recomputed = _ledger_digest(prev, body, hash_alg)
        except ValueError as exc:
            return {"ok": False, "entries": len(records), "broken_at": index,
                    "reason": f"第 {index + 1} 条无法验证：{exc}"}
        if recomputed != entry.get("hash"):
            return {"ok": False, "entries": len(records), "broken_at": index,
                    "reason": f"第 {index + 1} 条内容被改过（hash 不符）"}
        prev = str(entry["hash"])
    if expected_entries is not None and len(records) != int(expected_entries):
        return {"ok": False, "entries": len(records), "broken_at": None,
                "reason": f"台账条数 {len(records)} 与外部锚点 {expected_entries} 不符"}
    if expected_hash is not None and prev != str(expected_hash):
        return {"ok": False, "entries": len(records), "broken_at": None,
                "reason": "台账尾 hash 与外部锚点不符（可能被删尾/换链）"}
    return {"ok": True, "entries": len(records), "broken_at": None, "reason": ""}


def ledger_anchor(path: str | os.PathLike | None = None) -> dict:
    """返回可另存外部锚点 ``{"entries": N, "hash": 尾 hash}``（r896 MD-11）。"""
    records = read_ledger(path)
    last = records[-1] if records else {}
    tip = last.get("hash") if isinstance(last, dict) and not last.get("_broken") else _GENESIS
    return {"entries": len(records), "hash": str(tip or _GENESIS)}


# ---------------------------------------------------------------------------
# 策略人话
# ---------------------------------------------------------------------------

_POLICY_HINTS = {
    "auto": "先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。",
    "local_only": "只在本机模型上跑，照片不出本机（隐私优先）；本机失败直接转人工复核。",
    "api_only": "只调用云端 API，失败按顺序换下一个 API；全都不行转人工复核。",
    "local_first": "先试本机模型（省钱、不出网），不行再退到云端 API；全都不行转人工复核。",
}


def describe_policy(policy: str) -> str:
    """给 UI 用的一句人话（未知策略不抛，返回提示）。"""
    key = str(policy or "").strip().lower()
    if key in _POLICY_HINTS:
        return _POLICY_HINTS[key]
    return f"未知调度策略 {policy!r}；可选：{', '.join(POLICIES)}"


def available_policies() -> list[dict]:
    """UI 下拉框：策略 + 一句人话。"""
    return [{"policy": p, "hint": _POLICY_HINTS[p]} for p in POLICIES]


# ---------------------------------------------------------------------------
# 调度器
# ---------------------------------------------------------------------------


class Dispatcher:
    """把「候选顺序」变成「真调用 + 降级 + 记录」。

    - ``policy`` 决定候选顺序（见 :func:`describe_policy`），不改变「只试 N 个」的预算；
    - ``max_attempts`` 是**候选个数预算**（不是单个后端的重试次数）：2 表示最多换 1 个候选；
    - 候选按 **策略层级 > 健康(ok 先于 unknown) > 成本 > 注册顺序** 排序：
      策略是用户显式选择的主路（auto=云端主路、local_first=本机主路），必须压过
      「谁刚探活过」；健康只用来排除 down/needs_key 和同层级内排序
      （注：``model_gateway.route()`` 把 health 排在最前，因为它只读 ``last_health``
      快照且主路写死为 API；调度器以「策略人话必须与实际顺序一致」为准）；
    - 全失败返回 ``ok=False, fallback="human_review"``，不抛、不静默丢。
    """

    def __init__(
        self,
        backends: Sequence[VisionBackend],
        policy: str = "auto",
        max_attempts: int = 2,
        *,
        ledger_path: str | os.PathLike | None = None,
        require_vision: bool = True,
        ledger_meta: Mapping[str, Any] | None = None,
        model_policy: str | None = None,
        failure_threshold: int = 1,
        failure_cooldown_s: float = 60.0,
    ) -> None:
        key = str(policy or "auto").strip().lower()
        if key not in VALID_POLICIES:
            raise ValueError(f"未知 policy {policy!r}；支持：{', '.join(POLICIES)}")
        self.policy = key
        self.backends = [b for b in backends if isinstance(b, VisionBackend)]
        self.max_attempts = max(1, int(max_attempts)) if max_attempts is not None else None
        self.ledger_path = Path(ledger_path) if ledger_path is not None else None
        self.require_vision = bool(require_vision)
        self.ledger_meta = dict(ledger_meta or {})
        # PREFS-14：None = 每次候选排序时重读 preferences.model_policy（缺省/坏值→auto；
        # 已缓存 pipeline 的旧 Dispatcher 也能感知修改）；显式参数则固定。
        # auto 不改变原排序；cheap=健康优先后按成本档（可越过 auto 的云端主路层级）；
        # quality=保留 locality 策略层级，同层先健康、再 paid_api 高档优先。
        self._model_policy_explicit = model_policy is not None
        self.model_policy = (
            normalize_model_policy(model_policy) if self._model_policy_explicit
            else load_model_policy_preference()
        )
        # r896 MD-06：调度失败回写 health + 短暂熔断（TTL 后自动恢复，可再探一次）。
        self.failure_threshold = max(1, int(failure_threshold))
        try:
            self.failure_cooldown_s = max(0.0, float(failure_cooldown_s))
        except (TypeError, ValueError) as exc:
            raise ValueError("failure_cooldown_s 必须是非负数字") from exc
        self._health_restore: dict[int, tuple[VisionBackend, str, float]] = {}
        self._failure_streak: dict[int, int] = {}

    def _restore_expired_health(self, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        for key in list(self._health_restore):
            backend, previous, until = self._health_restore[key]
            if current >= until:
                if backend.health == "down":
                    backend.health = previous
                self._health_restore.pop(key, None)

    def _record_backend_success(self, backend: VisionBackend) -> None:
        """一次成功调用把后端标回 ok，并清掉连续失败/冷却状态。"""
        if self.failure_cooldown_s <= 0:
            return  # failure_cooldown_s=0 = 关闭此次健康回写/短熔断（兼容旧排序语义）
        key = id(backend)
        self._health_restore.pop(key, None)
        self._failure_streak.pop(key, None)
        backend.health = "ok"

    def _record_backend_failure(self, backend: VisionBackend) -> None:
        """连续失败达到阈值后把后端标 down 并进入冷却；candidates 开始时会恢复过期项。"""
        if self.failure_cooldown_s <= 0:
            return
        key = id(backend)
        streak = self._failure_streak.get(key, 0) + 1
        self._failure_streak[key] = streak
        if streak < self.failure_threshold:
            return
        current = time.monotonic()
        previous = backend.health if backend.health != "down" else "unknown"
        self._health_restore[key] = (backend, previous, current + self.failure_cooldown_s)
        backend.health = "down"

    # --- 候选 -------------------------------------------------------------
    def _secrets(self) -> list[str]:
        """所有后端当前解析到的 key 值（只用于擦除，绝不进返回值/台账）。"""
        out: list[str] = []
        for backend in self.backends:
            try:
                value = backend.resolve_api_key()
            except Exception:  # noqa: BLE001
                value = ""
            if value:
                out.append(str(value))
        return out

    def _tier(self, backend: VisionBackend) -> int:
        if self.policy == "local_first":
            return 0 if backend.kind == "local" else 1
        # auto / api_only：云端主路；local_only 全是本地
        return 0 if backend.kind == "api" else 1

    def candidates(self) -> dict:
        """只算候选/排除，不发请求。返回 ``{"selected", "excluded", "budget"}``。"""
        # PREFS-14：未显式传参时每次算候选都重读偏好；同一 Dispatcher 在已缓存
        # pipeline 里也能感知 preferences 修改（读失败仍是 auto，不抛）。
        if not self._model_policy_explicit:
            self.model_policy = load_model_policy_preference()
        self._restore_expired_health()
        selected: list[tuple[tuple, int, VisionBackend]] = []
        excluded: list[dict] = []
        for order, backend in enumerate(self.backends):
            reasons: list[str] = []
            caps = set(backend.capabilities)
            if self.require_vision and "vision" not in caps:
                reasons.append(f"能力不匹配：缺少 vision（实际 {', '.join(sorted(caps)) or '无'}）")
            if self.policy == "local_only" and backend.kind != "local":
                reasons.append("policy=local_only 排除云端后端（照片不外发）")
            if (self.policy == "local_only" and backend.kind == "local"
                    and not _is_local_url(backend.base_url)):
                reasons.append(
                    "policy=local_only 排除 base_url 不是本机回环地址的本地后端（照片不外发）"
                )
            if self.policy == "api_only" and backend.kind != "api":
                reasons.append("policy=api_only 只保留云端后端")
            if backend.health in UNUSABLE_HEALTH:
                reasons.append(f"健康状态 {backend.health}，不进入候选（先 probe）")
            if reasons:
                excluded.append({"backend": backend.name, "kind": backend.kind,
                                 "model": backend.model, "reasons": reasons})
                continue
            health_rank = 0 if backend.health == "ok" else 1
            cost_rank = COST_ORDER.get(backend.cost_tier, len(COST_ORDER))
            selected.append((self._candidate_rank(backend, health_rank, cost_rank, order), order, backend))

        selected.sort(key=lambda item: item[0])
        ordered = [b for _, _, b in selected]
        budget = len(ordered) if self.max_attempts is None else min(len(ordered), self.max_attempts)
        return {
            "selected": ordered,
            "excluded": excluded,
            "budget": budget,
            "policy": self.policy,
        }

    def _candidate_rank(
        self, backend: VisionBackend, health_rank: int, cost_rank: int, order: int,
    ) -> tuple:
        """PREFS-14 的排序键。auto 与旧实现逐项一致；policy 的硬约束仍先于 model_policy。"""
        tier = self._tier(backend)
        if self.model_policy == "cheap":
            # R3-LLM-04：local_first 的 tier 必须在 cheap 的 health/cost 之前，否则会先发云端。
            # auto 的 cheap 仍按成本档排序（既有语义，见 test_prefs14）。
            if self.policy == "local_first":
                return (tier, health_rank, cost_rank, order)
            return (health_rank, cost_rank, tier, order)
        if self.model_policy == "quality":
            # 保持 locality 策略层级（local_first/api_only/local_only 不被覆盖）；
            # 同层健康优先，再 paid_api 高档优先（当前数据无独立质量分，成本档仅为代理）。
            # 未知 cost_tier 不能因取负反而排到最前 → 单列放到所有已知档之后。
            quality_rank = (
                -COST_ORDER[backend.cost_tier] if backend.cost_tier in COST_ORDER
                else len(COST_ORDER)
            )
            return (tier, health_rank, quality_rank, order)
        return (tier, health_rank, cost_rank, order)

    # --- 执行 -------------------------------------------------------------
    def dispatch_vision(
        self,
        task: str,
        image: Any,
        prompt: str,
        *,
        max_tokens: int | None = None,
        expect_json: bool = False,
    ) -> dict:
        """按策略逐个尝试，返回统一结果 dict（永不抛）。"""
        started = time.perf_counter()
        task_key = str(task or "vision").strip() or "vision"
        try:
            plan = self.candidates()
        except Exception as exc:  # noqa: BLE001 - 候选计算本身也不许中断主链
            plan = {"selected": [], "excluded": [], "budget": 0, "policy": self.policy}
            plan_error = f"{type(exc).__name__}: {exc}"[:300]
        else:
            plan_error = None

        ordered = plan["selected"][: plan["budget"]]
        attempts: list[dict] = []
        chosen: VisionBackend | None = None
        text = ""
        data: Any = None
        usage: dict = {}

        for backend in ordered:
            try:
                attempt = backend.call_vision(
                    image, prompt, max_tokens=max_tokens, expect_json=expect_json
                )
            except Exception as exc:  # noqa: BLE001 - 第三方/自定义后端抛了也不许中断调度
                kind = classify_error(exc)
                attempt = {
                    "backend": backend.name,
                    "kind": backend.kind,
                    "model": backend.model,
                    "ok": False,
                    "text": "",
                    "data": None,
                    "latency_s": 0.0,
                    "usage": {},
                    "error_kind": kind,
                    "error_kind_zh": ERR_KIND_ZH.get(kind, ""),
                    "error": f"{type(exc).__name__}: {exc}"[:500],
                }
            # r896 MD-05：自定义/第三方后端返回残缺 dict/None 也不能让 dispatch_vision 抛。
            if not isinstance(attempt, Mapping):
                attempt = {
                    "ok": False, "error_kind": "unknown",
                    "error": f"后端返回非 dict：{type(attempt).__name__}", "latency_s": 0.0,
                }
            ok_attempt = bool(attempt.get("ok"))
            error_kind = attempt.get("error_kind")
            if error_kind is not None and not isinstance(error_kind, str):
                error_kind = str(error_kind)
            if not ok_attempt and not error_kind:
                error_kind = "unknown"
            error_kind_zh = attempt.get("error_kind_zh")
            if not isinstance(error_kind_zh, str) or not error_kind_zh:
                error_kind_zh = ERR_KIND_ZH.get(str(error_kind), "") if error_kind else ""
            raw_error = attempt.get("error")
            error_text = None if raw_error is None else _scrub(str(raw_error), self._secrets())[:500]
            try:
                latency_s = float(attempt.get("latency_s") or 0.0)
            except (TypeError, ValueError):
                latency_s = 0.0
            raw_usage = attempt.get("usage")
            attempt_usage = dict(raw_usage) if isinstance(raw_usage, Mapping) else {}
            attempts.append(
                {
                    "backend": str(attempt.get("backend") or backend.name),
                    "kind": str(attempt.get("kind") or backend.kind),
                    "model": str(attempt.get("model") or backend.model),
                    "ok": ok_attempt,
                    "latency_s": latency_s,
                    "error_kind": error_kind,
                    "error_kind_zh": error_kind_zh,
                    "error": error_text,
                    # LLM-07 上游 handoff：每次尝试（含 parse/空正文等失败）的 usage 都要给下游记账；
                    # dispatcher_llm._attempt_usage 兼容原始/归一两种字段名。
                    "usage": attempt_usage,
                }
            )
            if ok_attempt:
                chosen = backend
                raw_text = attempt.get("text")
                text = raw_text if isinstance(raw_text, str) else ("" if raw_text is None else str(raw_text))
                data = attempt.get("data")
                usage = dict(attempt_usage)
                self._record_backend_success(backend)
                break
            self._record_backend_failure(backend)

        fallback_used = bool(chosen is not None and len(attempts) > 1)
        if chosen is not None:
            ok = True
            fallback = None
            reason = (
                "首个候选即成功"
                if len(attempts) == 1
                else f"第 {len(attempts)} 个候选成功（前 {len(attempts) - 1} 个失败后降级）"
            )
        elif not plan["selected"]:
            ok = False
            fallback = HUMAN_REVIEW
            reason = (
                f"无可用候选（共 {len(self.backends)} 个后端，全部被策略/健康条件排除），转人工复核"
                if self.backends
                else "未配置任何后端，转人工复核"
            )
        else:
            ok = False
            fallback = HUMAN_REVIEW
            kinds = "/".join(dict.fromkeys(a["error_kind"] or "unknown" for a in attempts))
            reason = f"{len(attempts)} 个候选全部失败（{kinds}），转人工复核"

        total_latency = round(time.perf_counter() - started, 4)
        routing_log = {
            "schema": SCHEMA,
            "ts": _now(),
            "task": task_key,
            "policy": self.policy,
            "policy_hint": describe_policy(self.policy),
            "model_policy": self.model_policy,
            "candidates": [b.name for b in plan["selected"]],
            "excluded": plan["excluded"],
            "attempt_budget": plan["budget"],
            "attempts": attempts,
            "tried": [a["backend"] for a in attempts],
            "error_kinds": [a["error_kind"] or "ok" for a in attempts],
            "chosen": chosen.name if chosen else None,
            "reason": reason,
            "fallback_used": fallback_used,
            "fallback": fallback,
            "total_latency_s": total_latency,
            "text_chars": _text_len(text),
        }
        if plan_error:
            routing_log["plan_error"] = plan_error

        record = {
            "ok": ok,
            "task": task_key,
            "policy": self.policy,
            "text": text,
            "data": data,
            "model_used": chosen.name if chosen else None,
            "backend_kind_used": chosen.kind if chosen else None,
            "attempts": attempts,
            "fallback_used": fallback_used,
            "fallback": fallback,
            "reason": reason,
            "usage": usage,
            "latency_s": total_latency,
            "routing_log": routing_log,
        }

        if self.ledger_path is not None:
            record["routing_log"]["ledger"] = self._write_ledger(task_key, routing_log, text)
        return record

    def _ledger_display_path(self) -> str | None:
        """describe/返回值里不暴露本机绝对台账路径（r896 MD-12）。"""
        if self.ledger_path is None:
            return None
        try:
            return self.ledger_path.resolve().relative_to(ROOT.resolve()).as_posix()
        except (OSError, ValueError):
            return self.ledger_path.name

    def _write_ledger(self, task: str, routing_log: Mapping[str, Any], text: str) -> dict:
        """台账只记「怎么调度」+ 正文摘要，不落整段模型输出、不落图片。"""
        display_path = self._ledger_display_path()
        body = {
            "kind": "dispatch",
            "task": task,
            "policy": self.policy,
            "candidates": routing_log.get("candidates"),
            "excluded": routing_log.get("excluded"),
            "attempts": routing_log.get("attempts"),
            "chosen": routing_log.get("chosen"),
            "reason": routing_log.get("reason"),
            "fallback": routing_log.get("fallback"),
            "fallback_used": routing_log.get("fallback_used"),
            "total_latency_s": routing_log.get("total_latency_s"),
            "text_chars": _text_len(text),
            # r896 MD-12：不再落正文前 200 字；留长度+摘要，仍可核对但不泄内容。
            "text_sha256": _sha256(text or "")[:16],
            "meta": self.ledger_meta,
        }
        body = _scrub_obj(body, self._secrets())  # r883：台账不落 key（防上游回显）
        try:
            entry = append_ledger(body, self.ledger_path)
        except Exception as exc:  # noqa: BLE001 - 台账写失败不许影响判定结果
            safe_error = _scrub(f"{type(exc).__name__}: {exc}", self._secrets())[:200]
            return {"ok": False, "path": display_path, "error": safe_error}
        return {"ok": True, "path": display_path, "hash": entry["hash"],
                "prev_hash": entry["prev_hash"], "ts": entry["ts"]}

    # --- 给 UI ------------------------------------------------------------
    def describe(self) -> dict:
        plan = self.candidates()
        return {
            "schema": SCHEMA,
            "policy": self.policy,
            "policy_hint": describe_policy(self.policy),
            "model_policy": self.model_policy,
            "max_attempts": self.max_attempts,
            "budget": plan["budget"],
            "backends": [b.describe() for b in self.backends],
            # r896 MD-04：只返回名字（可 JSON）；对象细节单独放 candidate_details。
            "candidates": [b.name for b in plan["selected"]],
            "candidate_details": [b.describe() for b in plan["selected"]],
            "order": [b.name for b in plan["selected"]],
            "excluded": plan["excluded"],
            "ledger": self._ledger_display_path(),
        }


# ---------------------------------------------------------------------------
# 从注册表构建后端（下一步接 server.py 用）
# ---------------------------------------------------------------------------


def _is_local_url(base_url: Any) -> bool:
    """只有真正的 loopback（或 unspecified 0.0.0.0）才算本机，按 host 值判断。

    r896 MD-13：不能用 ``host.startswith("127.")`` —— ``127.evil.example`` 是公网域名，
    会被 ``backend_from_llm_settings`` 误造成 kind=local 的 LocalBackend 并进入 local_only。
    """
    try:
        host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").strip().lower().rstrip(".")
    except ValueError:
        return False
    if host == "localhost":
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    # IPv4-mapped IPv6（::ffff:127.0.0.1）也算 loopback。
    mapped = getattr(addr, "ipv4_mapped", None)
    if mapped is not None:
        addr = mapped
    return bool(addr.is_loopback or addr.is_unspecified)


def _is_insecure_remote_http(base_url: Any) -> bool:
    """R3-LLM-11：http:// 且非 loopback → 明文泄露。R4-LF-07：与其它三处同一名单。"""
    try:
        _parts = urllib.parse.urlsplit(str(base_url or ""))
        scheme = _parts.scheme.lower()
        host = _parts.hostname or ""
    except ValueError:
        return False
    return scheme == "http" and not is_local_http_host(host)


def backend_from_llm_settings(
    settings: Mapping[str, Any] | None = None,
    *,
    name: str = "settings_llm",
    timeout: int = 120,
    max_tokens: int = 1024,
    reasoning_effort: str | None = None,
    env: Mapping[str, str] | None = None,
) -> VisionBackend | None:
    """从 ``llm.load_llm_settings()``（GUI「模型设置」/ .env / llm_config.json）造 1 个后端。

    为什么需要它：r881 审计发现**现役的 glm-4v-flash 只在 settings 里、不在
    ``configs/model_registry.json``**——只按 registry 建候选会漏掉真正在用的模型。
    接线时用 ``build_backends_from_registry(..., include_llm_settings=True)``，
    或单独调本函数把「settings 当前模型」补进候选。

    - base_url 命中 Anthropic（``provider=anthropic`` 或 anthropic.com）→ ``AnthropicBackend``；
    - base_url 是本机地址（127.0.0.1/localhost）→ ``LocalBackend``（kind=local，image_format 强制 data_uri）；
    - 其余 → ``OpenAICompatBackend``，``image_format`` 取 settings（.env 的 base64 给智谱用）；
    - ``api_key`` 取 settings["api_key"]（已由 llm.py 从 .env/配置解析）；``env`` 仅在 settings
      没带 key 时兜底查 ``SAFETY_LLM_API_KEY``。key 只留在内存，不写 notes/日志。
    - settings 里 model 为空 → 返回 ``None``。
    """
    if settings is None:
        settings = load_llm_settings()
    model = str(settings.get("model") or "").strip()
    if not model:
        return None
    base_url = str(settings.get("base_url") or "").strip() or None
    if _is_insecure_remote_http(base_url) and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1":
        # R4-LF-02：env/settings 覆盖的远程 http 不能进候选（明文发 Key/图片）。
        raise ValueError("远程 http:// 会明文发送 API Key 与图片；请改用 https://")
    provider = settings.get("provider")
    api_key = str(settings.get("api_key") or "").strip() or None
    key_env = "SAFETY_LLM_API_KEY"
    if api_key is None and env is not None:
        api_key = str(env.get(key_env) or "").strip() or None
    if is_anthropic_endpoint(provider, base_url):
        return AnthropicBackend(
            name, model, base_url=base_url, api_key=api_key, api_key_env=key_env,
            timeout=timeout, max_tokens=max_tokens, reasoning_effort=reasoning_effort,
            note="llm settings 当前模型",
        )
    if _is_local_url(base_url):
        return LocalBackend(
            name, model, base_url=base_url, timeout=timeout, max_tokens=max_tokens,
            note="llm settings 当前模型（本机端点）",
        )
    return OpenAICompatBackend(
        name, model, base_url=base_url, api_key=api_key, api_key_env=key_env,
        timeout=timeout, max_tokens=max_tokens, reasoning_effort=reasoning_effort,
        image_format=(str(settings.get("image_format") or "").strip() or None),
        note="llm settings 当前模型",
    )


def build_backends_from_registry(
    registry: Any = None,
    policy: str | None = None,
    *,
    env: Mapping[str, str] | None = None,
    timeout: int = 120,
    max_tokens: int = 1024,
    reasoning_effort: str | None = None,
    require_key: bool = True,
    include_discovered_local: bool = False,
    include_llm_settings: bool = False,
    llm_settings: Mapping[str, Any] | None = None,
    llm_backend_name: str = "settings_llm",
) -> tuple[list[VisionBackend], dict]:
    """把 ``configs/model_registry.json`` 转成后端列表（**不建连接、不发请求**）。

    - ``kind=api`` → 依 base_url 选 ``AnthropicBackend`` 或 ``OpenAICompatBackend``；
      ``require_key=True`` 时，``apiKeyEnv`` 未配置的后端直接跳过（避免每次都撞 401）；
    - ``kind=local_endpoint`` → ``LocalBackend``；
    - ``kind=local_weights`` → 跳过（YOLO 权重只出框，不是对话后端）；
    - ``policy`` 只用于给 ``notes`` 写一句人话，不在这里过滤（过滤归 Dispatcher，
      这样 UI 能看到「被排除的是什么、为什么」）。

    返回 ``(backends, notes)``；``notes`` 里 ``skipped`` 记录每个被跳过的 id 及原因。

    ``include_llm_settings=True``：把 ``llm.load_llm_settings()`` 的现役模型（或传入的
    ``llm_settings``）作为第 1 个候选插到最前，与 registry 同 (base_url, model) 的去重。
    这是 r881 审计指出的缺口：现役 glm-4v-flash 不在 registry，只按 registry 会漏掉它。
    """
    from model_gateway import normalize_registry  # 局部导入：避免顶层多一次依赖

    reg = normalize_registry(registry) if registry is not None else load_registry()
    source_env = env if env is not None else os.environ
    backends: list[VisionBackend] = []
    skipped: list[dict] = []
    built: list[dict] = []

    def _registry_health(item: Mapping[str, Any]) -> str:
        """r896 MD-07：registry 的 last_health.status 要被候选构造消费。"""
        last = item.get("last_health")
        if isinstance(last, Mapping):
            status = str(last.get("status") or "").strip().lower()
            if status in VALID_HEALTH:
                return status
        return "unknown"

    if include_llm_settings:
        try:
            settings_backend = backend_from_llm_settings(
                llm_settings, name=llm_backend_name, timeout=timeout, max_tokens=max_tokens,
                reasoning_effort=reasoning_effort, env=env,
            )
        except Exception as exc:  # noqa: BLE001 - settings 坏了也不影响 registry 候选
            settings_backend = None
            skipped.append({"id": llm_backend_name,
                            "reason": f"settings 后端构造失败：{type(exc).__name__}: {exc}"[:200]})
        else:
            if (settings_backend is not None and require_key
                    and settings_backend.kind != "local"):
                try:
                    settings_has_key = bool(settings_backend.resolve_api_key(env))
                except Exception:  # noqa: BLE001
                    settings_has_key = False
                if not settings_has_key:
                    skipped.append({"id": llm_backend_name,
                                    "reason": "settings 当前模型无 API key（require_key=True 先跳过）"})
                    settings_backend = None
            if settings_backend is not None:
                backends.append(settings_backend)
                built.append({"id": llm_backend_name, "backend": settings_backend.name,
                              "kind": settings_backend.kind, "model": settings_backend.model,
                              "source": "llm_settings"})

    for entry in reg.get("models") or []:
        if not isinstance(entry, Mapping):
            continue
        entry_id = str(entry.get("id") or "model")
        if not entry.get("enabled", False):
            skipped.append({"id": entry_id, "reason": "enabled=false（已停用）"})
            continue
        caps = [str(c) for c in (entry.get("capabilities") or [])]
        if "vision" not in caps:
            skipped.append({"id": entry_id, "reason": f"非视觉后端（capabilities={caps}）"})
            continue
        kind = str(entry.get("kind") or "")
        model = str(entry.get("model") or "")
        base_url = entry.get("baseURL") or None
        key_env = entry.get("apiKeyEnv") or None

        if kind == "local_weights":
            skipped.append({"id": entry_id, "reason": "本地权重只出框，不是对话后端（走 bbox_fusion）"})
            continue
        if kind == "api":
            if _is_insecure_remote_http(base_url) and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1":
                # R3-LLM-11：历史 registry 条目的远程 http 同样会明文发 Key 与图片。
                skipped.append({"id": entry_id, "reason": "远程 http:// 会明文发送 API Key 与图片；请改用 https://"})
                continue
            key = str(source_env.get(key_env) or "") if key_env else ""
            if require_key and not key:
                skipped.append({"id": entry_id, "reason": f"未配置环境变量 {key_env}（无 key 先跳过）"})
                continue
            if is_anthropic_endpoint(None, base_url):
                backend: VisionBackend = AnthropicBackend(
                    entry_id, model, base_url=base_url, api_key=key or None,
                    api_key_env=key_env, timeout=timeout, max_tokens=max_tokens,
                    reasoning_effort=reasoning_effort,
                    health=_registry_health(entry), note=str(entry.get("display_name") or ""),
                )
            else:
                backend = OpenAICompatBackend(
                    entry_id, model, base_url=base_url, api_key=key or None,
                    api_key_env=key_env, timeout=timeout, max_tokens=max_tokens,
                    reasoning_effort=reasoning_effort,
                    image_format=(entry.get("image_format") or None),
                    health=_registry_health(entry), note=str(entry.get("display_name") or ""),
                )
        elif kind == "local_endpoint":
            if _is_insecure_remote_http(base_url) and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1":
                # R4-LF-06：local_endpoint 指向远程 http 同样明文。
                skipped.append({"id": entry_id, "reason": "local_endpoint 远程 http:// 会明文发送图片；请改用 https://"})
                continue
            backend = LocalBackend(
                entry_id, model, base_url=base_url or LocalBackend.DEFAULT_BASE_URL,
                timeout=timeout, max_tokens=max_tokens, health=_registry_health(entry),
                note=str(entry.get("display_name") or ""),
            )
        else:
            skipped.append({"id": entry_id, "reason": f"未知 kind={kind!r}"})
            continue
        if include_llm_settings and any(
            b.model == backend.model
            and (b.base_url or "").rstrip("/") == (backend.base_url or "").rstrip("/")
            for b in backends
        ):
            skipped.append({"id": entry_id, "reason": "与 llm settings 当前模型重复（同一 base_url+model）"})
            continue
        backends.append(backend)
        built.append({"id": entry_id, "backend": backend.name, "kind": backend.kind,
                      "model": backend.model})

    if include_discovered_local:
        try:  # 可选：把本机正在跑的 Ollama 也加上（会发一次 GET /models）
            from model_gateway import discover_local_endpoints

            for found in discover_local_endpoints(timeout=1.0):
                if str(found.get("kind") or "local_endpoint") != "local_endpoint":
                    continue
                name = str(found.get("id") or f"local_{len(backends)}")
                if any(b.name == name for b in backends):
                    continue
                backend = LocalBackend(
                    name, str(found.get("model") or ""),
                    base_url=found.get("baseURL") or LocalBackend.DEFAULT_BASE_URL,
                )
                probe = backend.probe(timeout=1.0)
                backends.append(backend)
                built.append({"id": name, "backend": backend.name, "kind": backend.kind,
                              "model": backend.model, "probe_ok": probe["ok"],
                              "probe_models": probe["models"]})
        except Exception as exc:  # noqa: BLE001 - 发现失败不影响主链
            skipped.append({"id": "discovered_local", "reason": f"本机端点发现失败：{type(exc).__name__}: {exc}"[:200]})

    notes = {
        "schema": SCHEMA,
        "registry_models": len(reg.get("models") or []),
        "built": built,
        "skipped": skipped,
        "policy_hint": describe_policy(policy) if policy else None,
        "llm_settings_included": bool(include_llm_settings),
        "note": "只做构造，不发请求；key 只从环境变量读，不回显。",
    }
    return backends, notes


# ---------------------------------------------------------------------------
# 单模型场景演算（不发网络请求，测试与报告共用）
# ---------------------------------------------------------------------------


class _ScriptedBackend(VisionBackend):
    """回放预先写好的 ``call_vision`` 结果；只用于 ``demo_single_model_mode`` 与测试。"""

    def __init__(self, name: str, script: Sequence[Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        kind = str(kwargs.pop("kind", "api"))
        if kind == "local":
            kwargs.setdefault("cost_tier", "free_local")
        super().__init__(name, kwargs.pop("model", "scripted"), **kwargs)
        self.kind = kind
        self.script = [dict(item) for item in (script or [])]
        self.calls = 0

    def call_vision(self, image: Any, prompt: str, max_tokens: int | None = None,
                    expect_json: bool = False) -> dict:
        started = time.perf_counter()
        item = dict(self.script[self.calls]) if self.calls < len(self.script) else {"ok": False, "error_kind": "unknown"}
        self.calls += 1
        out = {
            "backend": self.name,
            "kind": self.kind,
            "model": self.model,
            "ok": bool(item.get("ok", False)),
            "text": str(item.get("text") or ""),
            "data": item.get("data"),
            "latency_s": round(float(item.get("latency_s", 0.01)), 4),
            "usage": dict(item.get("usage") or {}),
            "error_kind": item.get("error_kind"),
            "error_kind_zh": ERR_KIND_ZH.get(str(item.get("error_kind") or ""), ""),
            "error": item.get("error"),
        }
        # 与真实后端同语义：expect_json 且正文不可解析时算 parse 失败（不是成功）。
        if out["ok"] and expect_json and out["data"] is None:
            try:
                out["data"] = extract_json(out["text"])
            except ValueError as exc:
                out.update(ok=False, error_kind="parse", error=str(exc)[:300],
                           error_kind_zh=ERR_KIND_ZH["parse"])
        out["latency_s"] = round(max(out["latency_s"], time.perf_counter() - started), 4)
        return out


def demo_single_model_mode() -> dict:
    """「只配了 1 个 API / 1 个视觉模型」时的调度演算。

    结论：**调度不依赖多模型**。单候选时调度器做的是：

    1. 该用谁（只有它，候选=1）；
    2. 调不通怎么办（重试由后端/运维负责，调度器负责「不抛、不留空、转人审」）；
    3. 每一步留痕（routing_log / 台账），事后能回答「这张图为什么没结论」。

    本函数不发网络请求，返回两组结果 + 一句结论。
    """
    ok_backend = _ScriptedBackend(
        "only_api", kind="api", model="single-vl",
        script=[{"ok": True, "text": '{"risk_type": "none", "evidence": "画面未见明显隐患"}',
                 "latency_s": 0.42, "usage": {"total_tokens": 380}}],
    )
    first = Dispatcher([ok_backend], policy="api_only", max_attempts=2).dispatch_vision(
        "vision", "demo://frame.jpg", "描述画面中的实验室安全隐患", expect_json=True,
    )

    fail_backend = _ScriptedBackend(
        "only_api", kind="api", model="single-vl",
        script=[{"ok": False, "error_kind": "rate_limit", "error": "HTTP 429: Too Many Requests", "latency_s": 0.08}],
    )
    second = Dispatcher([fail_backend], policy="api_only", max_attempts=2).dispatch_vision(
        "vision", "demo://frame.jpg", "描述画面中的实验室安全隐患",
    )

    scenario_ok = bool(first["ok"] and first["model_used"] == "only_api" and not first["fallback_used"])
    scenario_fail = bool(
        (not second["ok"])
        and second["fallback"] == HUMAN_REVIEW
        and len(second["attempts"]) == 1
        and second["attempts"][0]["error_kind"] == "rate_limit"
    )
    return {
        "schema": SCHEMA,
        "single_backend_success": {
            "ok": first["ok"],
            "model_used": first["model_used"],
            "attempts": len(first["attempts"]),
            "fallback_used": first["fallback_used"],
            "routing_log_reason": first["routing_log"]["reason"],
        },
        "single_backend_429": {
            "ok": second["ok"],
            "fallback": second["fallback"],
            "attempts": len(second["attempts"]),
            "error_kind": second["attempts"][0]["error_kind"] if second["attempts"] else None,
            "routing_log_reason": second["routing_log"]["reason"],
        },
        "scenario_ok": scenario_ok,
        "scenario_fail": scenario_fail,
        "passed": bool(scenario_ok and scenario_fail),
        "conclusion": (
            "单模型 = 单候选：调通就直接用（不因「只有一个」而判失败）；"
            "调不通就带 error_kind 转人工复核，不抛异常、不静默丢。"
            "多模型只是多给了几个候选，调度逻辑与单模型完全同一条路径。"
        ),
    }

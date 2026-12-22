"""大模型客户端。

三种实现：
- MockLLM：无 API 时的确定性模拟，用于跑通流程与课堂演示。
  它的输出一律标记为 simulated，绝不会冒充真实识别结论。
- OpenAICompatibleVisionLLM：任意 OpenAI 兼容的视觉模型接口（默认路径）。
- AnthropicVisionLLM：Anthropic Messages API（Claude 及 Anthropic 兼容代理）。
  协议差异见类注释；`provider=anthropic` 或 base_url 命中 anthropic.com 时自动启用。

任务类型（task）：
- "perception"：图像 -> 场景描述 + 候选风险
- "lab_inventory"：图像 -> 实验室仪器/设施/试剂清单
- "review"    ：图像 + 单条风险 -> 证据是否支持该结论
- 文本任务（analysis / review_text）走 complete_json()
"""

import base64
import io
import ipaddress
from url_safety import is_local_http_host
import json
import logging
import mimetypes
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
from typing import Any, Dict, List, Optional

from secret_store_r896 import (
    SecretDecryptError,
    SecretStoreError,
    looks_like_protected_secret,
    protect_secret,
    unprotect_secret,
)

#: 值得重试的 HTTP 状态码。429=限流，5xx=服务端临时故障，408/409/425=瞬时冲突，
#: 529=Anthropic 的服务过载（overloaded_error，官方明确建议重试）。
#: 其余 4xx 属于请求本身有问题（模型名写错、参数非法），重试只会浪费额度。
RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LLM_CONFIG_PATH = PROJECT_ROOT / "configs" / "llm_config.json"
LLM_DEFAULTS = {
    "provider": "openai",
    "base_url": "https://api.openai.com/v1",
    "model": "gpt-4o-mini",
    "image_format": "data_uri",
}

#: Anthropic Messages API 的版本头。官方要求必填，当前稳定版即 2023-06-01。
ANTHROPIC_VERSION = "2023-06-01"
#: Anthropic 要求 max_tokens 必填（OpenAI 兼容接口可省略）；默认给正文留够 JSON 的空间。
ANTHROPIC_DEFAULT_MAX_TOKENS = 2048
#: 官方端点；用户只填 host 或代理根路径时用它兜底 `/v1/messages`。
ANTHROPIC_DEFAULT_BASE_URL = "https://api.anthropic.com/v1"
#: 只设 provider=anthropic（没填 model）时的默认模型；避免把 OpenAI 的 gpt-4o-mini 发到 Messages API。
ANTHROPIC_DEFAULT_MODEL = "claude-sonnet-4-5"
#: Anthropic 图片块只认这几种 media_type（BMP/TIFF 等需本地转 JPEG）。
ANTHROPIC_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


_LOCAL_HTTP_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0", "host.docker.internal"}


def is_insecure_remote_http(base_url: Any) -> bool:
    """R3-LLM-02：http:// 且非本机回环 → API Key 与图片会明文出网。"""
    try:
        parts = urlparse(str(base_url or "").strip())
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if parts.scheme.lower() != "http" or not host:
        return False
    if is_local_http_host(host):
        return False
    return True


def validate_llm_settings(data: Dict[str, Any], existing_key: str = "") -> Dict[str, str]:
    """校验 GUI/配置文件设置；空 Key 表示保留原 Key。"""
    settings = {key: str(data.get(key) or LLM_DEFAULTS[key]).strip()
                for key in ("provider", "base_url", "model", "image_format")}
    if "model" in data and not str(data.get("model") or "").strip():
        raise ValueError("模型名称不能为空")
    parsed = urlparse(settings["base_url"])
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("接口地址必须是完整的 http(s) URL")
    if is_insecure_remote_http(settings["base_url"]) and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1":
        raise ValueError("远程 http:// 会明文发送 API Key 与图片；请改用 https://（本机回环可用 http）")
    if not settings["model"] or len(settings["model"]) > 200:
        raise ValueError("模型名称不能为空且不能超过 200 字符")
    if settings["image_format"] not in ("data_uri", "base64"):
        raise ValueError("图片格式必须为 data_uri 或 base64")
    if len(settings["provider"]) > 50:
        raise ValueError("provider 名称不能超过 50 字符")
    key = str(data.get("api_key") or "").strip()
    if key == "********":
        key = ""
    elif key and looks_like_protected_secret(key):
        try:
            key = unprotect_secret(key, account="llm_config")
        except SecretDecryptError:
            logger.warning("llm_config_api_key_unreadable reason=secret_decrypt_error")
            key = ""
    if not key:
        key = existing_key
    if len(key) > 4096:
        raise ValueError("API Key 过长")
    settings["api_key"] = key
    # 只有用户显式选择时，GUI 保存的配置才允许覆盖环境变量。
    _override = data.get("override_env", False)
    if isinstance(_override, str):
        # R3-LLM-10：bool("false") 是 True → 严格解析字符串布尔
        settings["override_env"] = _override.strip().lower() in {"1", "true", "yes", "on"}
    else:
        settings["override_env"] = bool(_override)
    return settings


def _migrate_plaintext_llm_config_key(path: Path, raw: Any) -> None:
    """Old plaintext llm_config api_key -> DPAPI token (write backup first, no key in backup)."""
    if not isinstance(raw, dict):
        return
    raw_key = raw.get("api_key")
    if not isinstance(raw_key, str) or not raw_key.strip():
        return
    text = raw_key.strip()
    if looks_like_protected_secret(text):
        return
    try:
        token = protect_secret(text, account="llm_config")
    except SecretStoreError:
        logger.warning("llm_config_key_migration_failed reason=secret_store_unavailable")
        return
    new_data = dict(raw)
    new_data["api_key"] = token
    backup = path.with_name(path.name + ".bak")
    try:
        from model_profiles_r888 import _atomic_write_text
        backup_data = dict(raw)
        backup_data["api_key"] = ""
        _atomic_write_text(backup, json.dumps(backup_data, ensure_ascii=False, indent=2) + "\n")
        _atomic_write_text(path, json.dumps(new_data, ensure_ascii=False, indent=2) + "\n")
    except OSError:
        logger.warning("llm_config_key_migration_failed reason=write_error")
        return
    logger.info("llm_config_key_migrated scheme=%s", token.split(":", 1)[0])


def load_llm_settings(project_root: Path | None = None) -> Dict[str, str]:
    """环境变量优先；未设置时读取 configs/llm_config.json。"""
    path = Path(project_root) / "configs" / "llm_config.json" if project_root else LLM_CONFIG_PATH
    saved: Dict[str, Any] = {}
    raw_payload: Any = None
    if path.exists():
        try:
            raw_payload = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw_payload, dict):
                raise ValueError("llm_config.json 必须是 JSON 对象")  # R3-LLM-07
            saved = validate_llm_settings(raw_payload)
        except (OSError, ValueError, TypeError):
            saved = {}
    settings = {key: saved.get(key, default) for key, default in LLM_DEFAULTS.items()}
    settings["api_key"] = saved.get("api_key", "")
    settings["override_env"] = bool(saved.get("override_env", False))
    if not settings.get("override_env", False):
        # provider 也要能由环境变量/.env 提供：Anthropic 兼容代理的域名不一定含 anthropic.com，
        # 只能靠 SAFETY_LLM_PROVIDER=anthropic 指明协议。
        for field, env in (("provider", "SAFETY_LLM_PROVIDER"), ("base_url", "SAFETY_LLM_BASE_URL"),
                           ("model", "SAFETY_LLM_MODEL"), ("image_format", "SAFETY_LLM_IMAGE_FORMAT"),
                           ("api_key", "SAFETY_LLM_API_KEY")):
            value = os.getenv(env)
            if value:
                settings[field] = value.strip()
    # r884 P2-3：只设 provider=anthropic（没填 base_url / model）时，不能把 OpenAI 的默认地址
    # （api.openai.com/v1）与默认模型（gpt-4o-mini）拿去打 Anthropic Messages → 必然 404。
    if is_anthropic_endpoint(settings.get("provider"), settings.get("base_url")):
        if not str(settings.get("base_url") or "").strip() or \
                str(settings.get("base_url") or "").rstrip("/") == LLM_DEFAULTS["base_url"].rstrip("/"):
            settings["base_url"] = ANTHROPIC_DEFAULT_BASE_URL
        if not str(settings.get("model") or "").strip() or \
                str(settings.get("model") or "").strip() == LLM_DEFAULTS["model"]:
            settings["model"] = ANTHROPIC_DEFAULT_MODEL
    if raw_payload is not None:
        _migrate_plaintext_llm_config_key(path, raw_payload)
    return settings


def public_llm_settings(settings: Dict[str, str]) -> Dict[str, Any]:
    """返回可安全展示的配置，绝不回显 Key。"""
    provider = settings.get("provider", LLM_DEFAULTS["provider"])
    base_url = settings.get("base_url", LLM_DEFAULTS["base_url"])
    return {
        "provider": provider,
        "base_url": base_url,
        "model": settings.get("model", LLM_DEFAULTS["model"]),
        "image_format": settings.get("image_format", LLM_DEFAULTS["image_format"]),
        "has_api_key": bool(settings.get("api_key")),
        "api_key": "********" if settings.get("api_key") else "",
        # 实际会走的协议，供 GUI/文档如实展示（anthropic = Messages API，openai = /chat/completions）
        "protocol": "anthropic" if is_anthropic_endpoint(provider, base_url) else "openai",
        "key_source": "config" if settings.get("override_env") else (
            "env" if os.getenv("SAFETY_LLM_API_KEY") else "config"
        ),
        "override_env": bool(settings.get("override_env", False)),
    }


def _positive_int(raw: Any, default: int = 0) -> int:
    """把环境变量里的数字解析成正整数；非法/缺失时返回 default。"""
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def _backoff_seconds(attempt: int, base: float = 2.0, cap: float = 60.0) -> float:
    """指数退避 + 抖动。

    抖动很重要：组内几个人同时跑同一个免费额度时，固定间隔会让所有请求
    在同一时刻再次撞上，抖动能把它们错开。
    """
    delay = min(cap, base * (2 ** (attempt - 1)))
    return delay * (0.5 + random.random() * 0.5)


def _retry_after_seconds(err: "urllib.error.HTTPError") -> float:
    """优先采用服务端给的 Retry-After，没有就返回 0 表示用退避值。"""
    try:
        raw = err.headers.get("Retry-After") if err.headers else None
        if raw and str(raw).strip().isdigit():
            return min(float(str(raw).strip()), 120.0)
    except Exception:  # noqa: BLE001 - 头信息读不到就退回退避
        pass
    return 0.0


def _decode_error_body(raw: bytes, limit: int = 500) -> str:
    """Decode an HTTP error body defensively (some gateways return GBK/UTF-16).

    Prefer strict UTF-8, then GB18030 (superset of GBK/GB2312), then UTF-16
    when a BOM is present; never let a decoding error hide the HTTP status.
    """
    data = raw or b""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        candidates = ("utf-16", "utf-8-sig", "gb18030")
    else:
        candidates = ("utf-8-sig", "gb18030", "utf-16")
    for encoding in candidates:
        try:
            return data.decode(encoding)[:limit]
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "ignore")[:limit]


def _scrub_error_text(text: Any, secrets: Any = ()) -> str:
    """把错误文本中出现的真实凭据替换为星号（API Key 绝不进入异常/日志）。"""
    out = str(text or "")
    for secret in secrets or ():
        value = str(secret or "")
        if len(value) >= 4 and value in out:
            out = out.replace(value, "********")
    return out


JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)

#: 校内网关（agi.tongji.edu.cn 解析到 10.67.x.x 内网地址）如果走系统代理，
#: 请求会从公网出口发出，网关直接返回 403 {"message":"当前网络环境不支持"}。
#: 这不是 Key 错误。这里对私网地址自动绕过代理。
_PRIVATE_NETS = (
    ("10.", "10.0.0.0/8"),
    ("192.168.", "192.168.0.0/16"),
    ("127.", "127.0.0.0/8"),
)


def _is_intranet_host(host: str) -> bool:
    """判断主机是否属于内网/本机，需要绕过系统代理直连。"""
    if not host:
        return False
    host = host.lower().strip("[]").rstrip(".")
    if host in ("localhost",) or is_local_http_host(host):
        return True  # R3-LLM-08：::1 / 0.0.0.0 / localhost. 也走直连
    for prefix, _ in _PRIVATE_NETS:
        if host.startswith(prefix):
            return True
    # 172.16.0.0/12
    if host.startswith("172."):
        try:
            second = int(host.split(".")[1])
            if 16 <= second <= 31:
                return True
        except (IndexError, ValueError):
            pass
    # 显式配置的直连域名，逗号分隔，例如 SAFETY_LLM_DIRECT_HOSTS=agi.tongji.edu.cn
    extra = os.getenv("SAFETY_LLM_DIRECT_HOSTS", "")
    for item in extra.replace(";", ",").split(","):
        item = item.strip().lower()
        if item and (host == item or host.endswith("." + item)):
            return True
    return False


class _SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """只允许同源重定向；跨源的 30x 不转发 Authorization / x-api-key。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(urllib.parse.urljoin(req.full_url, newurl))

        def origin(parts):
            scheme = (parts.scheme or "").lower()
            port = parts.port
            if port is None:
                port = 443 if scheme == "https" else 80 if scheme == "http" else None
            return scheme, (parts.hostname or "").lower(), port

        if origin(old) != origin(new):
            reason = "拒绝跨源重定向（不转发 API Key/Authorization）"
            raise urllib.error.HTTPError(
                req.full_url, code, reason, headers,
                io.BytesIO(reason.encode("utf-8")),
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _http_opener(url: str):
    """带同源重定向保护的标准 opener；内网/本机地址自动不走系统代理。"""
    try:
        host = urllib.parse.urlparse(url).hostname or ""
    except Exception:  # noqa: BLE001 - 解析失败就按默认走
        host = ""
    handlers = [_SameOriginRedirectHandler()]
    if _is_intranet_host(host):
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def _no_proxy_opener(url: str):
    """兼容旧契约：内网地址返回不走代理的 opener；其它地址返回 None。"""
    try:
        host = urllib.parse.urlparse(url).hostname or ""
    except Exception:  # noqa: BLE001 - 解析失败就按默认走
        return None
    if not _is_intranet_host(host):
        return None
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _open_url(req: urllib.request.Request, timeout: Optional[float] = None):
    """唯一的模型 HTTP 入口（同源重定向保护）；测试替换本函数，不联网。"""
    return _http_opener(req.full_url).open(req, timeout=timeout)

#: 项目根目录下的 .env（已在 .gitignore 中排除，不会进版本库）
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def load_env_file(path: Path = ENV_FILE) -> int:
    """从 .env 载入配置，返回载入的条目数。

    只做最小实现，不引入 python-dotenv 依赖：
    - 支持 `KEY=VALUE`、`export KEY=VALUE`、`#` 注释、空行
    - 值可以用单/双引号包裹
    - **已存在的环境变量优先，不会被文件覆盖**（便于临时用 export 覆盖）

    这样 API Key 只写在本地文件里，既不进命令行历史，也不进版本库。
    """
    if not path.exists():
        return 0
    loaded = 0
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return 0

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.lower().startswith("export "):
            line = line[7:].strip()
        key, _, value = line.partition("=")
        key = key.strip()
        if not key or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key not in os.environ:  # 环境变量优先
            os.environ[key] = value
            loaded += 1
    return loaded


# import 时即生效，保证任何入口（CLI / Web / 脚本）都能读到 .env
load_env_file()


def _balanced_objects(text: str) -> List[str]:
    """扫描出文本中所有括号配平的顶层 JSON 对象片段（按出现顺序）。"""
    spans: List[str] = []
    depth = 0
    start = -1
    in_string = False
    escape = False
    for i, ch in enumerate(text):
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    spans.append(text[start : i + 1])
                    start = -1
    return spans


def _try_load(raw: str) -> Optional[Dict[str, Any]]:
    raw = raw.strip()
    if not raw:
        return None
    for candidate in (raw, re.sub(r",\s*([}\]])", r"\1", raw)):
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    return None


def extract_json(text: str) -> Dict[str, Any]:
    """从模型返回里尽力抽出 JSON 对象。

    模型常见毛病：包在 ```json 围栏里、前后带解释性文字、结尾多逗号。
    另外，当我们自己拼的提示词里也带有 JSON 示例时（模拟模式需要回读提示词），
    真正的载荷通常在最末尾，所以候选顺序是：围栏块（取最后一个）→ 整段文本 → 配平对象（倒序）。
    """
    if not text:
        raise ValueError("模型返回为空")

    # 模型常先给一个 JSON 示例，再在最后给正式答案；围栏块要倒序取最后一个。
    candidates: List[str] = [m.group(1) for m in reversed(list(JSON_BLOCK_RE.finditer(text)))]
    candidates.append(text)
    candidates.extend(reversed(_balanced_objects(text)))

    for raw in candidates:
        data = _try_load(raw)
        if data is not None:
            return data
    raise ValueError(f"无法从模型返回中解析 JSON：{text[:200]}")


#: 文件名关键词 -> 模拟识别结果。仅用于演示流程，不代表真实识别。
_MOCK_NAME_RULES = [
    (["no_goggle", "noglasses", "noglass", "ppe", "no_ppe", "goggle"], {
        "risk_type": "ppe_missing", "severity": "medium", "location": "画面中央",
        "evidence": "模拟：文件名提示该样本涉及个人防护装备缺失场景。",
    }),
    (["open_bottle", "reagent", "bottle", "label"], {
        "risk_type": "reagent_management", "severity": "medium", "location": "实验台区域",
        "evidence": "模拟：文件名提示该样本涉及试剂管理异常场景。",
    }),
    (["flammable", "heater", "alcohol", "fire", "hotplate"], {
        "risk_type": "flammable_near_heat", "severity": "high", "location": "加热设备附近",
        "evidence": "模拟：文件名提示该样本涉及热源附近易燃物场景。",
    }),
    (["drink", "cup", "food", "water", "beverage"], {
        "risk_type": "food_or_drink", "severity": "low", "location": "实验台边缘",
        "evidence": "模拟：文件名提示该样本涉及实验区饮食场景。",
    }),
    (["spill", "leak", "obstruct", "wire", "cable", "aisle"], {
        "risk_type": "spill_or_obstruction", "severity": "medium", "location": "地面/通道",
        "evidence": "模拟：文件名提示该样本涉及洒漏或通道阻塞场景。",
    }),
]

_MOCK_DISCLAIMER = "模拟模式输出：未接入真实视觉模型，不能作为实际识别证据。"


# ---------------------------------------------------------------- Anthropic 协议
#
# Anthropic Messages API 与 OpenAI 兼容接口是两套不同的协议，硬差异四处：
#   1. 端点：`{base_url}/v1/messages`（不是 /chat/completions）
#   2. 鉴权：请求头 `x-api-key` + `anthropic-version`，不是 `Authorization: Bearer`
#   3. 请求体：`system` 是顶层字段；`max_tokens` 必填；`messages[].content` 是 block 数组
#   4. 响应：`content:[{type:"text",text}]`，没有 `choices`
# 下面几个纯函数把所有协议细节集中在一处，GUI「测试连接」与客户端共用，免得两处写歪。


def is_anthropic_endpoint(provider: Optional[str] = None, base_url: Optional[str] = None) -> bool:
    """是否需要走 Anthropic Messages 协议（而不是 OpenAI 兼容 /chat/completions）。

    命中任意一条即算 Anthropic：
    - provider 写成 anthropic / claude（自建 Anthropic 兼容代理的域名通常不含 anthropic.com，
      只能靠用户在「模型设置」显式选 Anthropic 或写 SAFETY_LLM_PROVIDER=anthropic）；
    - base_url 的域名是 anthropic.com 或其子域（官方直连，无需额外配置）。
    其余一律保持原来的 OpenAI 兼容路径，避免影响既有客户端与测试。
    """
    name = str(provider or "").strip().lower()
    if name in {"anthropic", "claude", "anthropic_api", "anthropic-messages", "anthropic_messages"}:
        return True
    try:
        host = (urlparse(str(base_url or "")).hostname or "").lower()
    except ValueError:
        return False
    return host == "anthropic.com" or host.endswith(".anthropic.com")


def anthropic_messages_url(base_url: str) -> str:
    """把用户填的 base_url 规范成 Messages 端点（幂等）。

    - `https://api.anthropic.com`           -> `https://api.anthropic.com/v1/messages`
    - `https://api.anthropic.com/v1`        -> `https://api.anthropic.com/v1/messages`
    - `https://proxy.example/anthropic/v1`  -> `https://proxy.example/anthropic/v1/messages`
    - 已以 `/messages` 结尾的保持原样（兼容把完整路径写进配置的代理）
    """
    base = str(base_url or "").strip().rstrip("/")
    if not base:
        raise ValueError("接口地址不能为空")
    if base.endswith("/messages"):
        return base
    if base.endswith("/v1"):
        return base + "/messages"
    return base + "/v1/messages"


def anthropic_headers(api_key: str) -> Dict[str, str]:
    """Anthropic 鉴权/版本头；客户端与「测试连接」共用同一份。"""
    return {
        "x-api-key": str(api_key or ""),
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }


def _blocks_to_text(content: Any) -> str:
    """把 block 数组里的 text 拼成纯文本（system 块/日志用）。"""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return str(content or "")
    return "\n".join(
        str(block.get("text") or "")
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    )


def build_anthropic_payload(
    model: str,
    messages: List[Dict[str, Any]],
    *,
    system: Optional[str] = None,
    max_tokens: int = ANTHROPIC_DEFAULT_MAX_TOKENS,
    temperature: Optional[float] = 0.0,
) -> Dict[str, Any]:
    """把内部统一的消息格式拼成 Anthropic Messages 请求体。

    只做三件事：system 提到顶层、content 统一成 block 数组、temperature 夹到 0~1。
    图片块由调用方（`AnthropicVisionLLM.analyze_images`）直接按 Anthropic schema 构造。
    """
    system_parts: List[str] = []
    if str(system or "").strip():
        system_parts.append(str(system).strip())
    converted: List[Dict[str, Any]] = []
    for message in messages:
        role = str(message.get("role") or "user").strip().lower()
        content = message.get("content")
        if role == "system":
            text = _blocks_to_text(content).strip()
            if text:
                system_parts.append(text)
            continue
        if role not in ("user", "assistant"):
            raise ValueError(f"Anthropic 消息角色只支持 user/assistant，收到 {role!r}")
        blocks = content if isinstance(content, list) else [
            {"type": "text", "text": str(content or "")}
        ]
        converted.append({"role": role, "content": blocks})
    if not converted:
        raise ValueError("Anthropic 请求至少需要一条 user 消息")
    payload: Dict[str, Any] = {
        "model": str(model),
        # Anthropic 强制要求 max_tokens；给 0 会直接被 400 拒绝。
        "max_tokens": max(1, int(max_tokens or ANTHROPIC_DEFAULT_MAX_TOKENS)),
        "messages": converted,
    }
    if system_parts:
        payload["system"] = "\n\n".join(system_parts)
    if temperature is not None:
        try:
            payload["temperature"] = min(1.0, max(0.0, float(temperature)))
        except (TypeError, ValueError):
            payload["temperature"] = 0.0
    return payload


def anthropic_response_text(data: Dict[str, Any]) -> str:
    """从 Messages 响应里取正文：content 是 block 数组，拼接所有 text 块。"""
    blocks = data.get("content") if isinstance(data, dict) else None
    if not isinstance(blocks, list):
        raise RuntimeError(f"Anthropic 返回结构异常（缺少 content 数组）：{str(data)[:300]}")
    text = "\n".join(
        str(block.get("text") or "")
        for block in blocks
        if isinstance(block, dict) and block.get("type") == "text"
    ).strip()
    if not text:
        stop = str(data.get("stop_reason") or "unknown")
        raise RuntimeError(
            f"Anthropic 返回没有文本内容（stop_reason={stop}）；"
            "常见原因是 max_tokens 太小被截断，可设 SAFETY_LLM_MAX_TOKENS=4096 后重试"
        )
    return text


def _anthropic_image_payload(path: Path) -> tuple[str, str]:
    """读图并返回 `(media_type, 裸 base64)`。

    Anthropic 只支持 jpeg/png/gif/webp；BMP/TIFF 等本地格式先用 Pillow 转 JPEG，
    避免 GUI 上传 bmp/tiff 时被 400 拒绝。
    """
    path = Path(path)
    mime = (mimetypes.guess_type(path.name)[0] or "image/jpeg").lower()
    if mime == "image/jpg":
        mime = "image/jpeg"
    raw = path.read_bytes()
    if mime in ANTHROPIC_IMAGE_TYPES:
        return mime, base64.b64encode(raw).decode("ascii")
    try:
        from PIL import Image  # 延迟导入：不用 Anthropic 的路径不装 Pillow 也能跑

        with Image.open(io.BytesIO(raw)) as image:
            buffer = io.BytesIO()
            image.convert("RGB").save(buffer, format="JPEG", quality=92)
        return "image/jpeg", base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception as err:  # noqa: BLE001 - 转码失败要给出可操作信息
        raise RuntimeError(
            f"Anthropic 不支持该图片格式（{mime}）：{path.name}；"
            "请改用 JPG/PNG/GIF/WEBP，或安装 Pillow 以便自动转码"
        ) from err


class BaseLLM:
    mode = "base"
    #: 累计模型调用次数，用于报告中统计调用成本
    calls: int = 0

    def analyze_image(self, prompt: str, image_path: Path, task: str = "perception") -> Dict[str, Any]:
        return self.analyze_images(prompt, [image_path], task=task)

    def analyze_images(self, prompt: str, image_paths: List[Path], task: str = "perception") -> Dict[str, Any]:
        raise NotImplementedError

    def complete_json(self, system: str, user: str) -> Dict[str, Any]:
        raise NotImplementedError

    @property
    def is_simulated(self) -> bool:
        return self.mode == "mock"

    def _count_call(self) -> None:
        self.calls = int(getattr(self, "calls", 0)) + 1


class MockLLM(BaseLLM):
    """确定性模拟，用于无 API 环境跑通全流程。

    为了在课堂上演示「Agent 自主调用工具」的**界面效果**，当提示词里确实带有
    工具清单时，第一轮会先申请工具、拿到观察结果后再给结论。

    注意两点，别把模拟当证据：
    1. 这里的工具申请是写死的，不代表真实模型一定会调（实测真实运行时
       模型一次都没申请过工具，所以后来单独加了“工具规划”步骤）。
    2. 提示词里没有工具清单（例如 `--no-agent-tools` 消融）时不再模拟申请，
       否则关掉工具的那一组会一个风险都报不出来，消融对比就失去意义。
    """

    mode = "mock"

    def analyze_images(self, prompt: str, image_paths: List[Path], task: str = "perception") -> Dict[str, Any]:
        self._count_call()
        primary = image_paths[0]
        name = primary.name.lower()

        if task == "review":
            # 模拟复核：一律判定证据不足，避免模拟结果被当成确认结论。
            return {
                "verdict": "uncertain",
                "reason": "模拟模式无法真正核验图像证据。",
                "supported": False,
            }

        if task == "lab_inventory":
            return {"items": [], "note": _MOCK_DISCLAIMER}

        findings = []
        for keywords, payload in _MOCK_NAME_RULES:
            if any(k in name for k in keywords):
                findings.append({
                    "risk_type": payload["risk_type"],
                    "severity": payload["severity"],
                    "evidence": payload["evidence"],
                    "location": payload["location"],
                    "time_range": "unknown",
                    "confidence": 0.40,
                    "uncertainty": _MOCK_DISCLAIMER,
                })
                break  # 文件名只对应一个演示场景，避免模拟数据过度触发

        # 第一轮：先申请工具，模拟“Agent 根据分析需要选择工具”
        # 仅对场景感知任务生效；基础对照系统(baseline)与 --no-agent-tools
        # 消融组都不会带工具清单，此时直接给结论（否则对照组一个风险都报不出）。
        has_tool_manifest = "可用工具" in prompt
        if task == "tool_plan" and has_tool_manifest:
            # 模拟模式也要演示「先规划工具」这一阶段，否则 mock 下工具调用会凭空消失
            actions = [
                {"tool": "search_rules", "args": {"query": findings[0]["risk_type"] if findings else "spill_or_obstruction"},
                 "reason": "确认该风险类型在规则库中的等级依据"},
                {"tool": "search_cases", "args": {"risk_type": findings[0]["risk_type"] if findings else "spill_or_obstruction"},
                 "reason": "查历史上同类风险是否被人工纠正过"},
            ]
            return {"tool_requests": actions}
        if task == "perception" and findings and has_tool_manifest and "【工具调用结果】" not in prompt:
            # 模拟模式也要写清申请理由：报告会原样展示「为什么调这个工具」，
            # 空着会变成「未说明」，演示时看着像没想清楚。
            rt = findings[0]["risk_type"]
            requests = [
                {"tool": "search_rules", "args": {"query": rt},
                 "reason": "确认该风险类型在规则库中的等级依据"},
                {"tool": "search_cases", "args": {"risk_type": rt},
                 "reason": "查历史上同类风险是否被人工纠正过"},
            ]
            if len(image_paths) == 1:
                requests.append({
                    "tool": "crop_region",
                    "args": {"left": 0.25, "top": 0.10, "right": 0.85, "bottom": 0.95, "tag": "key_region"},
                    "reason": "放大关键区域，确认证据细节是否支持定级",
                })
            return {
                "scene_description": f"模拟模式：已读取 {primary.name}，需要补充信息后再定级。",
                "findings": [],
                "tool_requests": requests,
            }

        return {
            "scene_description": f"模拟模式：已读取 {primary.name}，未进行真实视觉理解。",
            "findings": findings,
            "tool_requests": [],
        }

    def complete_json(self, system: str, user: str) -> Dict[str, Any]:
        """模拟文本任务。把 user 里的候选风险原样回填，等级沿用规则默认值。"""
        self._count_call()
        try:
            payload = extract_json(user)
        except ValueError:
            return {"results": []}

        candidates = payload.get("candidates", [])
        results = []
        for item in candidates:
            results.append({
                "index": item.get("index"),
                "severity": item.get("default_severity", "uncertain"),
                "recommendation": item.get("default_recommendation", ""),
                "confidence": item.get("confidence", 0.0),
                "uncertainty": item.get("uncertainty", "") or _MOCK_DISCLAIMER,
                "reasoning": "模拟模式：沿用规则库默认等级，未进行真实推理。",
            })
        return {"results": results}


class OpenAICompatibleVisionLLM(BaseLLM):
    mode = "api"

    def __new__(cls, *args: Any, **kwargs: Any):
        """显式给了 Anthropic 的 provider/base_url 时，透明切换到 Anthropic 客户端。

        这样 GUI、模型网关（`src/model_zoo.py`）等既有调用点只传 base_url/model 也能走对协议，
        不用把每个调用点都改一遍。只拦截本类，子类（如评测脚本的 UsageTrackingLLM）行为不变。
        不带 provider/base_url 构造时按生效配置判断（与 __init__ 同源），仍是原 OpenAI 路径。
        """
        if cls is OpenAICompatibleVisionLLM:
            names = ("api_key", "base_url", "model", "timeout", "max_retries",
                     "rate_limit_retries", "provider", "image_format")
            bound = dict(zip(names, args))
            bound.update(kwargs)
            provider = bound.get("provider")
            base_url = bound.get("base_url")
            if provider is None and base_url is None:
                try:
                    settings = load_llm_settings()
                except Exception:  # noqa: BLE001 - 配置读不到就按 OpenAI 兼容处理
                    settings = {}
                provider = settings.get("provider")
                base_url = settings.get("base_url")
            if is_anthropic_endpoint(provider, base_url):
                instance = object.__new__(AnthropicVisionLLM)
                # 手工初始化：__new__ 返回的不是本类实例，type.__call__ 不会再调 __init__。
                instance.__init__(*args, **kwargs)
                return instance
        return object.__new__(cls)

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 120,
        max_retries: int = 2,
        rate_limit_retries: int = 6,
        provider: Optional[str] = None,
        image_format: Optional[str] = None,
    ):
        settings = load_llm_settings()
        self.provider = str(provider or settings.get("provider") or "openai").strip() or "openai"
        self.api_key = api_key if api_key is not None else settings["api_key"]
        self.base_url = (base_url or settings["base_url"]).rstrip("/")
        self.model = model or settings["model"]
        # 图片传参格式：data_uri（OpenAI 标准，"data:image/jpeg;base64,..."）
        # 或 base64（只给裸 base64 串）。智谱 GLM-4V 等国内接口有的只吃后者。
        self.image_format = image_format if image_format is not None else settings["image_format"]
        # 超时可从环境变量覆盖：视觉模型遇到大图（长视频帧）会明显变慢，
        # 国内免费模型高峰期尤其明显，默认 120s 不设死。
        env_timeout = os.getenv("SAFETY_LLM_TIMEOUT")
        if env_timeout and str(env_timeout).strip().isdigit():
            timeout = int(str(env_timeout).strip())
        self.timeout = timeout
        self.max_retries = max_retries
        # 429 单独的额外重试次数：批量跑 80 张时这是决定成败的参数
        env_rl = os.getenv("SAFETY_LLM_RATE_LIMIT_RETRIES")
        if env_rl and str(env_rl).strip().isdigit():
            rate_limit_retries = int(str(env_rl).strip())
        self.rate_limit_retries = max(0, rate_limit_retries)
        #: 正文 token 上限（.env 里的 SAFETY_LLM_MAX_TOKENS）。推理模型的
        #: reasoning token 也计入 completion，给少了会把 JSON 正文截断成空串。
        self.max_tokens = _positive_int(os.getenv("SAFETY_LLM_MAX_TOKENS"), 0)
        #: none 表示关掉思维链。DeepSeek-V4.1-Flash / Qwen3.8-27B 等默认会思考，
        #: 实测单次视觉调用多烧 168~523 个 reasoning token，且慢 2~4 秒。
        self.reasoning_effort = (os.getenv("SAFETY_LLM_REASONING_EFFORT") or "").strip()
        if not self.api_key:
            raise ValueError("缺少 API Key：请在 GUI「模型设置」填写，或设置 SAFETY_LLM_API_KEY")

    # ---------- 底层请求 ----------
    def _post(self, messages: list, response_format: bool = True,
              temperature: Optional[float] = None) -> Dict[str, Any]:
        # 温度默认 0：同图重跑应给同样结论。实测 0.1 时测试集误报样本数在 4~9 之间漂移，
        # 评测数字跟着抖 ±10 个百分点，没法判断改进有没有效。
        if temperature is None:
            try:
                temperature = float(os.getenv("SAFETY_LLM_TEMPERATURE", "0"))
            except ValueError:
                temperature = 0.0
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = {"type": "json_object"}
        # 推理模型的坑：默认会先花几百个 reasoning token 再吐正文，
        # 若 max_tokens 给小了，正文会被挤成空串（content=null），
        # 表现成「模型什么都没说」。这里把 .env 的两个参数真正发出去：
        #   SAFETY_LLM_REASONING_EFFORT=none  → 关掉思维链（实测 399→0 token）
        #   SAFETY_LLM_MAX_TOKENS=2048        → 给正文留够空间
        if self.max_tokens:
            payload["max_tokens"] = self.max_tokens
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort

        body = json.dumps(payload).encode("utf-8")
        last_err: Optional[Exception] = None
        # 429 是免费模型的常态（并发通常只有 1~2），必须给足耐心：
        # 按指数退避 + 抖动重试，而不是像普通错误那样撞三次就放弃。
        max_attempts = max(self.max_retries + 1, 2) + self.rate_limit_retries
        attempt = 0
        while attempt < max_attempts:
            attempt += 1
            req = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=body,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "python-requests/2.34.2",
                },
                method="POST",
            )
            try:
                with _open_url(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                self._count_call()  # 只统计真正成功的调用，成本数字才可信
                return data
            except urllib.error.HTTPError as err:
                detail = _scrub_error_text(_decode_error_body(err.read()), (self.api_key,))
                last_err = RuntimeError(f"HTTP {err.code}: {detail}")
                # 鉴权失败重试没有意义，立刻报错，避免浪费时间。
                # 403 有两种常见成因，区分开写清楚，否则会误导人去反复改 Key：
                #   1) Key 错/过期（401 或 403 且响应体提到 api key / 鉴权）
                #   2) 内网网关被系统代理转发到公网出口（响应体是"当前网络环境不支持"）
                if err.code in (401, 403):
                    if "网络环境" in detail or "network environment" in detail.lower():
                        raise RuntimeError(
                            f"API 拒绝访问（{err.code}）：{detail}\n"
                            "  这是校内网关只允许内网直连导致的，不是 Key 错误。\n"
                            "  本机开着系统代理时，请求会从公网出口发出。\n"
                            "  处理：关闭系统代理，或设置环境变量 "
                            "SAFETY_LLM_DIRECT_HOSTS=agi.tongji.edu.cn 后重试。"
                        ) from err
                    raise RuntimeError(
                        f"API 鉴权失败（{err.code}），请在 GUI「模型设置」检查 API Key。"
                    ) from err
                # 400 通常是该模型不支持 response_format，降级重试一次
                if err.code == 400 and response_format:
                    response_format = False
                    payload.pop("response_format", None)
                    body = json.dumps(payload).encode("utf-8")
                    attempt -= 1  # R3-LLM-01：降级重试不消耗 attempt（_tune_client max_attempts=1）
                    continue
                if err.code not in RETRYABLE_STATUS:
                    # 其余 4xx（模型名写错、请求体非法等）重试无益
                    raise RuntimeError(f"调用模型失败（不可重试）：{last_err}") from err
                if attempt >= max_attempts:
                    break
                wait = _retry_after_seconds(err) or _backoff_seconds(attempt)
                time.sleep(wait)
            except Exception as err:  # noqa: BLE001 - 网络类异常统一重试
                last_err = err
                if attempt >= max_attempts:
                    break
                time.sleep(_backoff_seconds(attempt))
        raise RuntimeError(
            f"调用模型失败（已重试 {attempt} 次）：{_scrub_error_text(last_err, (self.api_key,))}\n"
            "若是 429，说明触发了免费模型的并发/频率限制，可稍等几分钟再跑，"
            "或把批量脚本的 --sleep 调大。"
        )


    @staticmethod
    def _content(data: Dict[str, Any]) -> str:
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as err:
            raise RuntimeError(f"模型返回结构异常：{str(data)[:300]}") from err

    # ---------- 对外接口 ----------
    def analyze_images(self, prompt: str, image_paths: List[Path], task: str = "perception") -> Dict[str, Any]:
        content: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
        for path in image_paths:
            mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
            image_b64 = base64.b64encode(path.read_bytes()).decode("ascii")
            url = (image_b64 if self.image_format == "base64"
                   else f"data:{mime};base64,{image_b64}")
            content.append({
                "type": "image_url",
                "image_url": {"url": url},
            })
        data = self._post([{"role": "user", "content": content}])
        return extract_json(self._content(data))

    def analyze_image(self, prompt: str, image_path: Path, task: str = "perception") -> Dict[str, Any]:
        return self.analyze_images(prompt, [image_path], task=task)

    def complete_json(self, system: str, user: str) -> Dict[str, Any]:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        data = self._post(messages)
        return extract_json(self._content(data))


class AnthropicVisionLLM(BaseLLM):
    """Anthropic Messages API 客户端（Claude 及 Anthropic 兼容代理）。

    与 `OpenAICompatibleVisionLLM` 的差异：
    - 端点：`{base_url}/v1/messages`（base_url 已带 `/v1` 时就是 `/messages`）；
    - 鉴权：`x-api-key` + `anthropic-version: 2023-06-01`，不用 Bearer；
    - 请求体：`model` / `max_tokens`（必填）/ `system`（顶层）/ `messages` block 数组；
    - 图片块：`{"type":"image","source":{"type":"base64","media_type":"image/jpeg","data":...}}`；
    - 响应：`content:[{"type":"text","text":...}]`，没有 `choices`。

    不支持 `response_format` / `reasoning_effort`（Anthropic 没有这两个参数），
    JSON 输出靠提示词约束 + `extract_json` 解析，与模拟模式同一套容错。
    """

    mode = "api"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 120,
        max_retries: int = 2,
        rate_limit_retries: int = 6,
        provider: Optional[str] = None,
        image_format: Optional[str] = None,
    ):
        settings = load_llm_settings()
        settings_are_anthropic = is_anthropic_endpoint(
            settings.get("provider"), settings.get("base_url"),
        )
        self.provider = str(
            provider or (settings.get("provider") if settings_are_anthropic else "anthropic")
            or "anthropic"
        ).strip() or "anthropic"
        self.api_key = api_key if api_key is not None else settings["api_key"]
        if base_url:
            self.base_url = base_url.rstrip("/")
        elif settings_are_anthropic:
            self.base_url = settings["base_url"].rstrip("/")
        else:
            self.base_url = ANTHROPIC_DEFAULT_BASE_URL.rstrip("/")
        if model:
            self.model = model
        elif settings_are_anthropic:
            self.model = settings["model"]
        else:
            self.model = ANTHROPIC_DEFAULT_MODEL
        self.image_format = image_format or settings.get("image_format") or "data_uri"
        self.messages_url = anthropic_messages_url(self.base_url)
        env_timeout = os.getenv("SAFETY_LLM_TIMEOUT")
        if env_timeout and str(env_timeout).strip().isdigit():
            timeout = int(str(env_timeout).strip())
        self.timeout = timeout
        self.max_retries = max_retries
        env_rl = os.getenv("SAFETY_LLM_RATE_LIMIT_RETRIES")
        if env_rl and str(env_rl).strip().isdigit():
            rate_limit_retries = int(str(env_rl).strip())
        self.rate_limit_retries = max(0, rate_limit_retries)
        # Anthropic 必须带 max_tokens；默认 2048，可用 SAFETY_LLM_MAX_TOKENS 覆盖。
        self.max_tokens = _positive_int(os.getenv("SAFETY_LLM_MAX_TOKENS"), ANTHROPIC_DEFAULT_MAX_TOKENS)
        if not self.api_key:
            raise ValueError(
                "缺少 API Key：Anthropic 协议用 x-api-key 鉴权，请在 GUI「模型设置」填写，"
                "或设置 SAFETY_LLM_API_KEY"
            )

    def _headers(self) -> Dict[str, str]:
        headers = anthropic_headers(self.api_key)
        headers["User-Agent"] = "lab-safety-agent (anthropic-messages)"
        return headers

    # ---------- 底层请求 ----------
    def _post(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> Dict[str, Any]:
        if temperature is None:
            try:
                temperature = float(os.getenv("SAFETY_LLM_TEMPERATURE", "0"))
            except ValueError:
                temperature = 0.0
        payload = build_anthropic_payload(
            self.model, messages, system=system, max_tokens=self.max_tokens, temperature=temperature,
        )
        body = json.dumps(payload).encode("utf-8")
        last_err: Optional[Exception] = None
        max_attempts = max(self.max_retries + 1, 2) + self.rate_limit_retries
        attempt = 0
        while attempt < max_attempts:
            attempt += 1
            req = urllib.request.Request(
                self.messages_url, data=body, headers=self._headers(), method="POST",
            )
            try:
                with _open_url(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                self._count_call()  # 只统计真正成功的调用
                return data
            except urllib.error.HTTPError as err:
                detail = _scrub_error_text(_decode_error_body(err.read()), (self.api_key,))
                last_err = RuntimeError(f"HTTP {err.code}: {detail}")
                if err.code in (401, 403):
                    raise RuntimeError(
                        f"Anthropic 鉴权失败（{err.code}），请检查 API Key（请求头 x-api-key）：{detail[:200]}"
                    ) from err
                if err.code == 404:
                    raise RuntimeError(
                        f"Anthropic 端点不存在（404）：{self.messages_url}\n"
                        "  官方地址填 https://api.anthropic.com/v1（程序自动补 /messages）；"
                        "自建代理请确认它按 Messages 协议转发。"
                    ) from err
                if err.code not in RETRYABLE_STATUS:
                    # 400 多半是模型名/max_tokens/图片格式不对，重试无益
                    raise RuntimeError(f"调用 Anthropic 失败（不可重试）：{last_err}") from err
                if attempt >= max_attempts:
                    break
                wait = _retry_after_seconds(err) or _backoff_seconds(attempt)
                time.sleep(wait)
            except Exception as err:  # noqa: BLE001 - 网络类异常统一重试
                last_err = err
                if attempt >= max_attempts:
                    break
                time.sleep(_backoff_seconds(attempt))
        raise RuntimeError(
            f"调用 Anthropic 失败（已重试 {attempt} 次）：{_scrub_error_text(last_err, (self.api_key,))}\n"
            "若是 429/529，说明触发了限流或服务过载，稍后再试，或把批量脚本的 --sleep 调大。"
        )

    # ---------- 对外接口 ----------
    def analyze_images(self, prompt: str, image_paths: List[Path], task: str = "perception") -> Dict[str, Any]:
        blocks: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
        for path in image_paths:
            media_type, data_b64 = _anthropic_image_payload(path)
            blocks.append({
                "type": "image",
                "source": {"type": "base64", "media_type": media_type, "data": data_b64},
            })
        data = self._post([{"role": "user", "content": blocks}])
        return extract_json(anthropic_response_text(data))

    def analyze_image(self, prompt: str, image_path: Path, task: str = "perception") -> Dict[str, Any]:
        return self.analyze_images(prompt, [image_path], task=task)

    def complete_json(self, system: str, user: str) -> Dict[str, Any]:
        # Anthropic 的 system 必须是顶层字段，不能放 messages 里。
        data = self._post(
            [{"role": "user", "content": [{"type": "text", "text": user}]}], system=system,
        )
        return extract_json(anthropic_response_text(data))


def describe_backend(project_root: Path | None = None) -> Dict[str, Any]:
    """给界面/报告用：当前会走真实 API 还是模拟模式。"""
    settings = load_llm_settings(project_root)
    has_key = bool(settings["api_key"])
    return {
        "has_api_key": has_key,
        "provider": settings.get("provider", LLM_DEFAULTS["provider"]),
        "base_url": settings["base_url"],
        "model": settings["model"],
        "image_format": settings["image_format"],
        "protocol": "anthropic" if is_anthropic_endpoint(settings.get("provider"), settings["base_url"]) else "openai",
        "mode": "api" if has_key else "mock",
    }


def build_vision_llm(settings: Optional[Dict[str, str]] = None, **kwargs: Any) -> BaseLLM:
    """按生效配置选择协议：Anthropic Messages 或 OpenAI 兼容。

    settings 缺省时读 `load_llm_settings()`；显式传入 settings 时整份使用（只补默认值，
    不再回读全局配置）；kwargs 里的 api_key/base_url/model/provider/image_format 优先。
    GUI 保存、`.env`、环境变量三条路径最终都汇到这里，所以只有一处需要判断协议。
    """
    supplied = dict(settings) if settings is not None else load_llm_settings()
    for key in ("api_key", "base_url", "model", "timeout", "max_retries",
                "rate_limit_retries", "provider", "image_format"):
        if kwargs.get(key) is not None:
            supplied[key] = kwargs[key]
    provider = str(supplied.get("provider") or LLM_DEFAULTS["provider"]).strip() \
        or LLM_DEFAULTS["provider"]
    base_url = str(supplied.get("base_url") or "").strip()
    anthropic = is_anthropic_endpoint(provider, base_url or None)
    if anthropic:
        if not base_url or base_url.rstrip("/") == LLM_DEFAULTS["base_url"].rstrip("/"):
            base_url = ANTHROPIC_DEFAULT_BASE_URL
        model = str(supplied.get("model") or "").strip()
        if not model or model == LLM_DEFAULTS["model"]:
            model = ANTHROPIC_DEFAULT_MODEL
    else:
        base_url = base_url or LLM_DEFAULTS["base_url"]
        model = str(supplied.get("model") or "").strip() or LLM_DEFAULTS["model"]
    if is_insecure_remote_http(base_url) and os.getenv("SAFETY_ALLOW_PRIVATE_LLM") != "1":
        # R4-LF-02：SAFETY_LLM_BASE_URL 等 env 覆盖路径不经过 validate_llm_settings，这里兜住。
        raise ValueError("远程 http:// 会明文发送 API Key 与图片；请改用 https://（本机回环可用 http）")
    ctor_kwargs: Dict[str, Any] = {
        "api_key": supplied.get("api_key") or "",
        "base_url": base_url,
        "model": model,
        "provider": provider,
        "image_format": str(supplied.get("image_format") or LLM_DEFAULTS["image_format"]).strip()
        or LLM_DEFAULTS["image_format"],
    }
    for key in ("timeout", "max_retries", "rate_limit_retries"):
        if supplied.get(key) is not None:
            ctor_kwargs[key] = supplied[key]
    if anthropic:
        return AnthropicVisionLLM(**ctor_kwargs)
    return OpenAICompatibleVisionLLM(**ctor_kwargs)


LAST_LLM_FALLBACK_REASON: Optional[str] = None


def get_llm(force_mock: bool = False) -> BaseLLM:
    """构造 LLM。

    r884：默认（``SAFETY_MODEL_DISPATCH`` 未显式置 0）走 ``DispatcherLLM``——
    候选 = 当前生效配置模型（.env / 模型设置）+ registry 里 enabled 且有 key 的视觉模型，
    单图调用真走 ``model_dispatcher_r880.Dispatcher``（降级 / routing_log / 全失败抛错→人审）。
    没有任何可用候选（通常是没配 API Key）时回落 ``MockLLM``，由 server 明确标「未配置 key 的 mock」。
    ``SAFETY_MODEL_DISPATCH=0`` 可一键回退到 r884 之前的单模型直连路径，但只有
    ``SAFETY_MODEL_DISPATCH_POLICY=auto``（或缺省）时允许走旧直连回退；
    受限策略（local_only/api_only/local_first）下 dispatcher 关闭、无候选或构造失败
    必须 fail-closed，非法 policy 直接抛 ValueError，不能绕过策略去调旧单模型。
    """
    global LAST_LLM_FALLBACK_REASON
    LAST_LLM_FALLBACK_REASON = None
    if force_mock:
        LAST_LLM_FALLBACK_REASON = "force_mock"
        return MockLLM()
    try:
        from dispatcher_llm_r884 import build_dispatcher_llm, dispatcher_enabled, normalize_policy
    except Exception:  # noqa: BLE001 - 适配层不可用时退回旧路径，不影响旧行为
        build_dispatcher_llm = None
        dispatcher_enabled = None
        normalize_policy = None
    policy_raw = str(os.environ.get("SAFETY_MODEL_DISPATCH_POLICY") or "").strip().lower()
    try:
        if callable(normalize_policy):
            effective_policy = normalize_policy(policy_raw or "auto")
        else:
            if policy_raw and policy_raw not in {"auto", "local_only", "api_only", "local_first"}:
                raise ValueError(f"未知 policy {policy_raw!r}")
            effective_policy = policy_raw or "auto"
    except ValueError:
        LAST_LLM_FALLBACK_REASON = "policy 无效：拒绝回退旧直连"
        raise
    direct_fallback_allowed = effective_policy == "auto"
    if callable(dispatcher_enabled) and dispatcher_enabled():
        try:
            llm = build_dispatcher_llm()
        except Exception as exc:  # noqa: BLE001 - 构造失败退回旧直连（旧路径自己会处理无 key → Mock）
            if not direct_fallback_allowed:
                LAST_LLM_FALLBACK_REASON = (
                    f"dispatcher 构造失败：{type(exc).__name__}；"
                    f"policy={effective_policy} 不允许回退旧直连"
                )
                logger.warning(
                    "dispatcher LLM construction failed with restricted policy=%s; fail-closed: %s",
                    effective_policy, type(exc).__name__,
                )
                raise
            LAST_LLM_FALLBACK_REASON = f"dispatcher 构造失败：{type(exc).__name__}"
            logger.warning("dispatcher LLM construction failed; falling back to direct client: %s",
                           type(exc).__name__)
        else:
            if llm is not None:
                return llm
            if not direct_fallback_allowed:
                LAST_LLM_FALLBACK_REASON = (
                    f"dispatcher 无可用候选；policy={effective_policy} 不允许回退旧直连"
                )
                return MockLLM()
            LAST_LLM_FALLBACK_REASON = "dispatcher 无可用候选"
    elif not direct_fallback_allowed:
        LAST_LLM_FALLBACK_REASON = (
            f"dispatcher 已关闭；policy={effective_policy} 不允许回退旧直连"
        )
        return MockLLM()
    try:
        return build_vision_llm()
    except Exception as exc:  # noqa: BLE001
        direct_reason = f"旧直连构造失败：{type(exc).__name__}"
        LAST_LLM_FALLBACK_REASON = (
            f"{LAST_LLM_FALLBACK_REASON}；{direct_reason}"
            if LAST_LLM_FALLBACK_REASON else direct_reason
        )
        logger.warning("direct LLM client construction failed; using mock: %s", type(exc).__name__)
        return MockLLM()

"""大模型客户端。

两种实现：
- MockLLM：无 API 时的确定性模拟，用于跑通流程与课堂演示。
  它的输出一律标记为 simulated，绝不会冒充真实识别结论。
- OpenAICompatibleVisionLLM：任意 OpenAI 兼容的视觉模型接口。

任务类型（task）：
- "perception"：图像 -> 场景描述 + 候选风险
- "lab_inventory"：图像 -> 实验室仪器/设施/试剂清单
- "review"    ：图像 + 单条风险 -> 证据是否支持该结论
- 文本任务（analysis / review_text）走 complete_json()
"""

import base64
import json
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

#: 值得重试的 HTTP 状态码。429=限流，5xx=服务端临时故障，408/409/425=瞬时冲突。
#: 其余 4xx 属于请求本身有问题（模型名写错、参数非法），重试只会浪费额度。
RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LLM_CONFIG_PATH = PROJECT_ROOT / "configs" / "llm_config.json"
LLM_DEFAULTS = {
    "provider": "openai",
    "base_url": "https://api.openai.com/v1",
    "model": "gpt-4o-mini",
    "image_format": "data_uri",
}


def validate_llm_settings(data: Dict[str, Any], existing_key: str = "") -> Dict[str, str]:
    """校验 GUI/配置文件设置；空 Key 表示保留原 Key。"""
    settings = {key: str(data.get(key) or LLM_DEFAULTS[key]).strip()
                for key in ("provider", "base_url", "model", "image_format")}
    if "model" in data and not str(data.get("model") or "").strip():
        raise ValueError("模型名称不能为空")
    parsed = urlparse(settings["base_url"])
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("接口地址必须是完整的 http(s) URL")
    if not settings["model"] or len(settings["model"]) > 200:
        raise ValueError("模型名称不能为空且不能超过 200 字符")
    if settings["image_format"] not in ("data_uri", "base64"):
        raise ValueError("图片格式必须为 data_uri 或 base64")
    if len(settings["provider"]) > 50:
        raise ValueError("provider 名称不能超过 50 字符")
    key = str(data.get("api_key") or "").strip()
    if key in ("********",) or not key:
        key = existing_key
    if len(key) > 4096:
        raise ValueError("API Key 过长")
    settings["api_key"] = key
    # 只有用户显式选择时，GUI 保存的配置才允许覆盖环境变量。
    settings["override_env"] = bool(data.get("override_env", False))
    return settings


def load_llm_settings(project_root: Path | None = None) -> Dict[str, str]:
    """环境变量优先；未设置时读取 configs/llm_config.json。"""
    path = Path(project_root) / "configs" / "llm_config.json" if project_root else LLM_CONFIG_PATH
    saved: Dict[str, Any] = {}
    if path.exists():
        try:
            saved = validate_llm_settings(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            saved = {}
    settings = {key: saved.get(key, default) for key, default in LLM_DEFAULTS.items()}
    settings["api_key"] = saved.get("api_key", "")
    settings["override_env"] = bool(saved.get("override_env", False))
    if not settings.get("override_env", False):
        for field, env in (("base_url", "SAFETY_LLM_BASE_URL"), ("model", "SAFETY_LLM_MODEL"),
                           ("image_format", "SAFETY_LLM_IMAGE_FORMAT"), ("api_key", "SAFETY_LLM_API_KEY")):
            value = os.getenv(env)
            if value:
                settings[field] = value.strip()
    return settings


def public_llm_settings(settings: Dict[str, str]) -> Dict[str, Any]:
    """返回可安全展示的配置，绝不回显 Key。"""
    return {
        "provider": settings.get("provider", LLM_DEFAULTS["provider"]),
        "base_url": settings.get("base_url", LLM_DEFAULTS["base_url"]),
        "model": settings.get("model", LLM_DEFAULTS["model"]),
        "image_format": settings.get("image_format", LLM_DEFAULTS["image_format"]),
        "has_api_key": bool(settings.get("api_key")),
        "api_key": "********" if settings.get("api_key") else "",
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
    host = host.lower().strip("[]")
    if host in ("localhost",):
        return True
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


def _no_proxy_opener(url: str):
    """内网地址返回一个不走代理的 opener，其余返回 None（沿用系统默认）。"""
    try:
        host = urllib.parse.urlparse(url).hostname or ""
    except Exception:  # noqa: BLE001 - 解析失败就按默认走
        return None
    if not _is_intranet_host(host):
        return None
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))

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

    candidates: List[str] = [m.group(1) for m in JSON_BLOCK_RE.finditer(text)]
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

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 120,
        max_retries: int = 2,
        rate_limit_retries: int = 6,
    ):
        settings = load_llm_settings()
        self.api_key = api_key or settings["api_key"]
        self.base_url = (base_url or settings["base_url"]).rstrip("/")
        self.model = model or settings["model"]
        # 图片传参格式：data_uri（OpenAI 标准，"data:image/jpeg;base64,..."）
        # 或 base64（只给裸 base64 串）。智谱 GLM-4V 等国内接口有的只吃后者。
        self.image_format = settings["image_format"]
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
                _opener = _no_proxy_opener(f"{self.base_url}/chat/completions")
                if _opener is not None:
                    with _opener.open(req, timeout=self.timeout) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                else:
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                self._count_call()  # 只统计真正成功的调用，成本数字才可信
                return data
            except urllib.error.HTTPError as err:
                detail = _decode_error_body(err.read())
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
            f"调用模型失败（已重试 {attempt} 次）：{last_err}\n"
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


def describe_backend(project_root: Path | None = None) -> Dict[str, Any]:
    """给界面/报告用：当前会走真实 API 还是模拟模式。"""
    settings = load_llm_settings(project_root)
    has_key = bool(settings["api_key"])
    return {
        "has_api_key": has_key,
        "base_url": settings["base_url"],
        "model": settings["model"],
        "image_format": settings["image_format"],
        "mode": "api" if has_key else "mock",
    }


def get_llm(force_mock: bool = False) -> BaseLLM:
    if force_mock:
        return MockLLM()
    try:
        return OpenAICompatibleVisionLLM()
    except Exception:
        return MockLLM()

"""常见主流监控流接入模块（r876）：URL 模板 / 协议识别 / 连通性探测 / 1 FPS 抽帧。

这个模块只做「把摄像头流变成可用的帧」，不碰检测、规则和界面：

* **URL 模板**：海康 / 大华 / 宇视 / 天地伟业 / TP-LINK / 通用，主码流与子码流；
* **协议识别**：rtsp、rtmp、HLS(m3u8)、HTTP-FLV、MJPEG、ONVIF（RTSP 控制面）、
  本地视频文件；
* **probe**：打开流并读一帧，返回分辨率 / 帧率 / 编码 / 中文失败原因；
* **grab_frames**：按 ≥1 FPS 采样抓帧存 jpg，返回路径与时间戳；
* **pull_once**：抓一帧验证「这个流现在能不能用」。

安全约定
--------
摄像头 URL 里的用户名密码 **不打印、不入日志、不出现在 repr / to_dict() / JSON 里**。
`build_url()` 为了能真正连上，返回的是含明文密码的 URL —— 调用方不要把它写日志；
需要展示时用 `redact_url()` / `StreamSource.masked_url` / `StreamSource.to_dict()`。
`redact_url()` 对畸形 URL 也做 best-effort 打码（`rtsp:user:pass@host`、非法端口、
urlsplit 抛 `ValueError` 的串）；`_sanitize_error()` 负责把报错/ffprobe stderr 等
任意文本里的 `user:pass@` 与 `token=`/`pass=`/`api_key=` 等 query 值打码。
`StreamSource` 提供了 `__repr__`，打印对象本身是安全的。

r896 安全默认：`describe_stream/probe/grab_frames/pull_once` 默认拒绝本地视频文件
（本机 CLI 显式 `allow_local=True`），并拒绝 loopback / link-local / 元数据 / 私网等
非公网地址；私网摄像头必须通过 `SAFETY_STREAM_ALLOWED_HOSTS` 的主机名、IP 或 CIDR
显式放行，主机名解析出的每个地址都会校验。

依赖
----
模板生成、协议识别、打码是纯标准库函数，永远可用。
`probe` / `grab_frames` / `pull_once` 需要 opencv-python（cv2.VideoCapture，FFMPEG 后端）；
ffprobe 只是「cv2 读不到时」的解释与兜底，不存在也能工作。
"""
from __future__ import annotations

import json
import ipaddress
import math
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import quote, unquote, urlsplit, urlunsplit

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = PROJECT_ROOT / "tmp" / "stream_r876"

#: 打码替换串。返回给界面 / 写进 JSON 的一律是它。
MASK = "***"

#: 本模块能识别的流协议（`describe_stream().protocol` 的取值域）。
PROTOCOLS: Tuple[str, ...] = (
    "rtsp",
    "rtmp",
    "hls",
    "http-flv",
    "mjpeg",
    "onvif",
    "http",
    "http-file",
    "file",
)

#: 协议的中文名，用于 CLI / 报告。
PROTOCOL_LABELS: Dict[str, str] = {
    "rtsp": "RTSP（实时流，安防摄像头最常见）",
    "rtmp": "RTMP（推/拉流）",
    "hls": "HLS（.m3u8 分段拉流）",
    "http-flv": "HTTP-FLV（低延迟 HTTP 拉流）",
    "mjpeg": "MJPEG（HTTP 逐帧 JPEG 推流）",
    "onvif": "ONVIF（设备发现/控制，媒体仍走 RTSP）",
    "http": "未识别的 HTTP 视频地址",
    "http-file": "HTTP 上的视频文件",
    "file": "本地视频文件",
}

#: 支持的品牌 -> 模板说明。
VENDORS: Tuple[str, ...] = ("hikvision", "dahua", "uniview", "tiandy", "tplink", "generic")

VENDOR_LABELS: Dict[str, str] = {
    "hikvision": "海康威视 Hikvision",
    "dahua": "大华 Dahua",
    "uniview": "宇视 Uniview",
    "tiandy": "天地伟业 Tiandy",
    "tplink": "TP-LINK / VIGI",
    "generic": "通用（自填路径）",
}

#: 用户可能写中文品牌名，统一收敛到 VENDORS。
VENDOR_ALIASES: Dict[str, str] = {
    "hik": "hikvision",
    "hikvision": "hikvision",
    "海康": "hikvision",
    "海康威视": "hikvision",
    "dahua": "dahua",
    "dh": "dahua",
    "大华": "dahua",
    "uniview": "uniview",
    "unv": "uniview",
    "宇视": "uniview",
    "tiandy": "tiandy",
    "td": "tiandy",
    "天地伟业": "tiandy",
    "tplink": "tplink",
    "tp-link": "tplink",
    "tp link": "tplink",
    "普联": "tplink",
    "generic": "generic",
    "通用": "generic",
    "other": "generic",
    "其他": "generic",
}

#: 每个品牌的主/子码流路径模板；`{ch}` 是通道号（海康 101 = 第 1 通道主码流）。
#: `sub=None` 表示该品牌的子码流路径随固件不同，无法给出可靠模板（fail closed，
#: 调用方改用 path= 显式指定），绝不瞎编一个连不上的地址。
_TEMPLATES: Dict[str, Dict[str, Optional[str]]] = {
    "hikvision": {"main": "/Streaming/Channels/{ch}01", "sub": "/Streaming/Channels/{ch}02", "port": 554},
    "dahua": {"main": "/cam/realmonitor?channel={ch}&subtype=0", "sub": "/cam/realmonitor?channel={ch}&subtype=1", "port": 554},
    "uniview": {"main": "/media/video{ch}", "sub": None, "port": 554},
    "tiandy": {"main": "/stream1", "sub": "/stream2", "port": 554},
    "tplink": {"main": "/stream1", "sub": "/stream2", "port": 554},
    "generic": {"main": "", "sub": "", "port": 554},
}

_TEMPLATE_NOTES: Dict[str, str] = {
    "hikvision": "海康：通道 N 的主码流 10N01、子码流 10N02（第 1 通道 = 101 / 102）。",
    "dahua": "大华：subtype=0 主码流、subtype=1 子码流，channel 从 1 开始。",
    "uniview": "宇视：主码流常见 /media/video{ch}；子码流路径随型号/固件不同，请用 path= 明确指定。",
    "tiandy": "天地伟业：/stream1 主码流、/stream2 子码流（部分固件要带通道号，用 path= 覆盖）。",
    "tplink": "TP-LINK VIGI：/stream1 主码流、/stream2 子码流。",
    "generic": "通用：只生成 rtsp://user:pass@host:port 基地址，路径用 path= 给。",
}

#: 识别本地/HTTP 视频文件用的后缀。
VIDEO_EXTS: Tuple[str, ...] = (
    ".mp4", ".avi", ".mkv", ".mov", ".ts", ".flv", ".m4v", ".mpg", ".mpeg", ".webm",
)

#: MJPEG 常见路径/查询关键字（不同厂商与开源工具写法差异很大）。
_MJPEG_HINTS: Tuple[str, ...] = (
    "mjpg", "mjpeg", "action=stream", "videostream.cgi", "video.cgi",
    "mjpg-streamer", "/stream.cgi", "camera.mjpg",
)

_CODE_TAGS: Dict[bytes, str] = {
    b"H264": "h264",
    b"AVC1": "h264",
    b"X264": "h264",
    b"HEVC": "hevc",
    b"H265": "hevc",
    b"HVC1": "hevc",
    b"MJPG": "mjpeg",
    b"JPEG": "mjpeg",
    b"MP4V": "mpeg4",
    b"AV01": "av1",
    b"VP90": "vp9",
    b"VP80": "vp8",
    b"MPEG": "mpeg2",
}

_QUERY_SECRET_KEYS = re.compile(r"(pass|pwd|passwd|password|secret|token|key|auth)", re.IGNORECASE)

#: 文本里「像 URL」的片段（合法或畸形都算，用于先把整条 URL 交给 redact_url）。
_URL_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://[^\s'\"<>]+")

#: 任意位置的 user:pass@（覆盖 rtsp://user:pass@、rtsp:user:pass@、user:pass@host）。
#: user 只允许「URL userinfo 常见 ASCII 符号 + Unicode 字母」，避免把中文报错前缀
#: （如「无法识别的流地址：」里的全角冒号）当成 userinfo 的一部分吞掉。
_USERINFO_RE = re.compile(
    r"(?<![A-Za-z0-9_.\-])"
    # 两个分支的字符集互不相交（ASCII 允许集 vs 非 ASCII 字母），避免嵌套量词回溯爆炸。
    r"(?P<prefix>(?:[A-Za-z][A-Za-z0-9+.\-]*:)?(?://)?(?:[A-Za-z0-9._~%+\-]|[^\W\d_\x00-\x7f])+):"
    r"(?P<secret>[^\s/?#@'\"<>]+(?:@[^\s/?#@'\"<>]+)*)@"
)

#: 带 scheme:// 但 urlsplit 不可信的畸形串：密码里可能含未编码的 ``/``（兜底用，宁可多打码）。
_SCHEME_USERINFO_RE = re.compile(
    r"(?P<prefix>[A-Za-z][A-Za-z0-9+.\-]*://)"
    r"(?P<user>[^\s/@]+?):(?P<secret>[^\s]+?)@"
)

#: 任意位置的敏感键值赋值（?token=、&pass=、api_key=、独立 token= 等）。
_SECRET_ASSIGN_RE = re.compile(
    r"(?P<prefix>[?&;]|(?<![A-Za-z0-9_.\-]))"
    r"(?P<name>[A-Za-z0-9_.\-\[\]]*(?:pass|pwd|passwd|password|secret|token|key|auth)[A-Za-z0-9_.\-\[\]]*)"
    r"=(?P<value>[^&#\s'\"<>，。；：、（）【】「」『』《》〈〉“”‘’]*)",
    re.IGNORECASE,
)


class StreamIngestError(RuntimeError):
    """接入层的基础异常：消息一律是给人看的中文。"""

    def __init__(self, message: object = "") -> None:
        # 兜底：无论哪条错误路径拼出的消息，离开模块前都先过统一打码。
        super().__init__(_sanitize_error(str(message)))


class StreamNotReachableError(StreamIngestError):
    """流打不开：地址、网络、鉴权、协议任一环节失败。"""


class StreamReadError(StreamIngestError):
    """流能打开但抽不到帧 / 抽帧超时。"""


class StreamCancelledError(StreamIngestError):
    """调用方显式取消采集（cancel_event）；不返回已抓到的一半帧。"""


class StreamPolicyError(StreamIngestError, ValueError):
    """地址被安全策略拒绝（本地文件、回环/内网/元数据地址等）。

    同时继承 ValueError 以兼容 CLI 对参数错误的既有处理；HTTP 路由会把它当成
    ``reachable=False`` 的失败（probe）或结构化的 ``ok=False``（pull_once）。
    """


class UnsupportedTemplateError(ValueError):
    """这个品牌 + 码流组合没有可靠模板（例如宇视子码流）。"""


# --------------------------------------------------------------------------- 密码打码


def _mask_query_string(query: str) -> str:
    """把 query/fragment 里名字像密码的参数值换成 ``***``。"""
    if not query:
        return query
    pairs: List[str] = []
    for item in query.split("&"):
        name, eq, _value = item.partition("=")
        if eq and _QUERY_SECRET_KEYS.search(name):
            pairs.append(f"{name}={MASK}")
        else:
            pairs.append(item)
    return "&".join(pairs)


def _redact_fragments(text: str, *, scheme_userinfo: bool = False) -> str:
    """不依赖 urlsplit 的兜底打码：处理任意文本里的 user:pass@ 与敏感键值赋值。"""
    # 快速跳过：长路径/长文本里没有 @ 或 = 时不做无谓的正则扫描（也避免回溯耗时）。
    if "@" in text and ":" in text:
        if scheme_userinfo:
            text = _SCHEME_USERINFO_RE.sub(
                lambda m: f"{m.group('prefix')}{m.group('user')}:{MASK}@", text
            )
        text = _USERINFO_RE.sub(lambda m: f"{m.group('prefix')}:{MASK}@", text)
    if "=" in text and _QUERY_SECRET_KEYS.search(text):
        text = _SECRET_ASSIGN_RE.sub(
            lambda m: f"{m.group('prefix')}{m.group('name')}={MASK}", text
        )
    return text


def redact_url(value: str) -> str:
    """统一的 URL 打码入口：userinfo 密码与 query/fragment 里的 token/pass/key 等一律 ``***``。

    与旧 ``mask_url`` 不同，本函数**不假设输入是合法 URL**：

    * ``rtsp://admin:pw@host:554/live?token=abc`` -> 正常按 urlsplit 打码；
    * ``rtsp:admin:pw@host`` / ``rtsp:/admin:pw@host`` / ``admin:pw@host`` -> 按文本兜底打码；
    * 端口非法、IPv6 括号不配对等让 urlsplit 抛 ``ValueError`` 的串 -> 同样兜底打码；
    * 相对路径 ``/live?token=abc`` -> 只打码 query；没有凭据的普通路径原样返回；
    * 空串返回空串；非字符串返回 ``***``。

    拿不准时按敏感处理（宁可多打码，也不原样回显）。
    """
    if not isinstance(value, str):
        return MASK
    raw = value.strip()
    if not raw:
        return ""

    parts: Any = None
    try:
        parts = urlsplit(raw)
    except ValueError:
        parts = None

    if parts is not None and parts.netloc:
        try:
            # parts.port 会校验端口；端口里可能就藏着用户误写的密码（如 host:secret）。
            _ = parts.port
            _ = parts.hostname
        except ValueError:
            parts = None

    if parts is not None and parts.netloc:
        netloc = parts.netloc
        userinfo, sep, hostport = netloc.rpartition("@")
        if sep:
            user, colon, _secret = userinfo.partition(":")
            if colon:
                netloc = f"{user}:{MASK}@{hostport}"
            else:
                # 没有冒号也可能是「token 当用户名」的凭据（rtsp://TOKEN@host），
                # 不能确认它不敏感时整段打码（fail closed）。
                netloc = f"{MASK}@{hostport}"
        result = urlunsplit((
            parts.scheme,
            netloc,
            parts.path,
            _mask_query_string(parts.query),
            _mask_query_string(parts.fragment),
        ))
        # 再做一遍文本兜底（例如 query 值里嵌套的 url、路径里的 user:pass@）。
        return _redact_fragments(result)

    # 没有 netloc / 解析失败 / 端口非法：按文本兜底，宁可多打码。
    return _redact_fragments(raw, scheme_userinfo=True)


def mask_url(url: str) -> str:
    """兼容旧名；等价于 :func:`redact_url`。"""
    return redact_url(url)


def _looks_like_malformed_userinfo(parts: Any) -> bool:
    """R5-B-01：netloc 无 @（不是正常 userinfo）但 path/query/fragment 出现 user:secret@host 形态。"""
    path = getattr(parts, "path", "") or ""
    if "@" in path:
        return True
    for chunk in (getattr(parts, "query", "") or "", getattr(parts, "fragment", "") or ""):
        if "@" in chunk:
            pre = chunk.split("@", 1)[0]
            if "=" not in pre and "&" not in pre:
                return True
    return False


def _sanitize_error(text: Any) -> str:
    """把任意报错/日志文本里出现的 URL 凭据打码（user:pass@、token/pass/api_key 等）。"""
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    if not text:
        return ""
    if "://" not in text:
        return _redact_fragments(text, scheme_userinfo=True)
    # R4-LF-04：URL 片段交给 redact_url（已成功解析的合法 URL 不再被 scheme 正则二次误伤）；
    # 只有 URL 之外的文本才走 scheme_userinfo 兜底。
    out = []
    last = 0
    for m in _URL_TOKEN_RE.finditer(text):
        out.append(_redact_fragments(text[last:m.start()], scheme_userinfo=True))
        token = m.group(0)
        cleaned_token = redact_url(token)
        # R5-B-01：urlsplit 成功、端口数字，但 path/query 里藏着 user:secret@host 的畸形串
        # （如 rtsp://admin:1234/secret@host/live）也要走 scheme 兜底，否则密码明文回显。
        try:
            _parts = urlsplit(token)
        except ValueError:
            _parts = None
        if _parts is not None and "@" not in (_parts.netloc or "") and "@" in token:
            # R6-B-01：path/query/fragment 里出现 @ 一律按畸形 userinfo 兜底（宁可多打码；
            # 合法 URL 的 query 里带 @ 会被改坏，是已知 P3 误伤，不能反过来漏密码）。
            cleaned_token = _redact_fragments(token, scheme_userinfo=True)
        out.append(cleaned_token)
        last = m.end()
    out.append(_redact_fragments(text[last:], scheme_userinfo=True))
    return "".join(out)


def _mask_text(text: str) -> str:
    """兼容旧名；等价于 :func:`_sanitize_error`。"""
    return _sanitize_error(text)


# --------------------------------------------------------------------------- 网络地址安全策略

#: 私网摄像头需要显式放行时使用：逗号分隔的主机名、IP 或 CIDR。
#: 例：``SAFETY_STREAM_ALLOWED_HOSTS=192.168.1.0/24,cam-01.lan``。
STREAM_ALLOWED_HOSTS_ENV = "SAFETY_STREAM_ALLOWED_HOSTS"
#: 兼容别名：只放 CIDR 的部署可只设这个变量。
STREAM_ALLOWED_CIDRS_ENV = "SAFETY_STREAM_ALLOWED_CIDRS"


def _allowed_stream_entries() -> Tuple[set, List[Any]]:
    """返回 (允许的主机名集合, 允许的 IP 网络列表)，全部来自环境变量。"""
    raw = ",".join(
        os.environ.get(name, "") for name in (STREAM_ALLOWED_HOSTS_ENV, STREAM_ALLOWED_CIDRS_ENV)
    )
    names: set = set()
    networks: List[Any] = []
    for item in raw.split(","):
        token = item.strip().strip("\"'").lower()
        if not token:
            continue
        if token.startswith("[") and token.endswith("]"):
            token = token[1:-1]
        token = token.rstrip(".")
        try:
            if "/" in token:
                networks.append(ipaddress.ip_network(token, strict=False))
                continue
            address = ipaddress.ip_address(token)
        except ValueError:
            names.add(token)
            continue
        networks.append(ipaddress.ip_network(f"{address}/{address.max_prefixlen}", strict=False))
    return names, networks


def _stream_ip_is_public(address: Any) -> bool:
    mapped = getattr(address, "ipv4_mapped", None)
    if mapped is not None:
        address = mapped
    return (
        address.is_global
        and not address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_multicast
        and not address.is_reserved
        and not address.is_unspecified
    )


def _stream_ip_allowed(address: Any, networks: Sequence[Any]) -> bool:
    mapped = getattr(address, "ipv4_mapped", None)
    candidates = (address, mapped) if mapped is not None else (address,)
    for candidate in candidates:
        for network in networks:
            if candidate.version == network.version and candidate in network:
                return True
    return False


def _resolve_stream_ips(host: str, port: Optional[int]) -> List[Any]:
    """解析主机名并返回去重后的 IP 对象；解析失败按 fail-closed 拒绝。"""
    try:
        infos = socket.getaddrinfo(host, port or 0, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError) as exc:
        raise StreamPolicyError(
            f"无法解析流主机 {host!r}（{_sanitize_error(str(exc))}），已拒绝连接"
        ) from None
    addresses: List[Any] = []
    for info in infos:
        try:
            address = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        except (ValueError, IndexError, TypeError):
            continue
        if address not in addresses:
            addresses.append(address)
    if not addresses:
        raise StreamPolicyError(f"流主机 {host!r} 没有可校验的解析地址，已拒绝连接")
    return addresses


def _validate_stream_network(source: "StreamSource", *, allow_local: bool = False) -> None:
    """对即将连接的主机执行安全默认策略：只允许公网或显式白名单。

    - ``protocol='file'`` 永远不再走到连接层（describe_stream 默认已先拒绝）；
    - IP 字面量直接校验；主机名先解析，再校验*每一个*结果地址（防 DNS 指向 127.0.0.1）；
    - loopback / link-local / 元数据 / 私网 / 保留 / 组播默认全部拒绝；
    - 摄像头私网必须通过 ``SAFETY_STREAM_ALLOWED_HOSTS`` 的主机名、IP 或 CIDR 显式放行。
    """
    if source.protocol == "file":
        if allow_local:
            return
        raise StreamPolicyError("本地视频文件禁止从 HTTP 接口访问；本机 CLI 请显式传 allow_local=True")
    host = (source.host or "").strip().lower().rstrip(".")
    if not host:
        raise StreamPolicyError("流地址缺少可校验的主机名，已拒绝连接")
    allowed_names, allowed_networks = _allowed_stream_entries()
    if host in allowed_names:
        return
    try:
        literal = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        literal = None
    addresses = [literal] if literal is not None else _resolve_stream_ips(host, source.port)
    blocked = [
        str(address) for address in addresses
        if not (_stream_ip_is_public(address) or _stream_ip_allowed(address, allowed_networks))
    ]
    if blocked:
        raise StreamPolicyError(
            f"目标主机 {host} 解析到内网/回环/链路本地地址 {', '.join(blocked)}，已被安全策略拒绝；"
            f"如确为摄像头，请将主机或网段加入 {STREAM_ALLOWED_HOSTS_ENV}"
        )


def _quote_userinfo(value: str) -> str:
    """用户名/密码按 RFC 3986 百分号编码，避免密码里的 @ / : 弄坏 URL。"""
    return quote(str(value), safe="")


# --------------------------------------------------------------------------- 协议识别


@dataclass(frozen=True)
class StreamSource:
    """一条监控流的解析结果（URL、协议、厂商、是否实时、注意事项）。

    密码字段只在内存里给 `grab_frames` 用；`repr()`、`str()`、`to_dict()`、`masked_url`
    全部是打码后的版本，可以直接写日志或返回给前端。
    """

    url: str
    protocol: str
    host: str = ""
    port: Optional[int] = None
    path: str = ""
    username: str = ""
    password: str = ""
    vendor: str = ""
    is_live: bool = True
    notes: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.protocol not in PROTOCOLS:
            raise ValueError(f"未知协议 {self.protocol!r}，可选：{', '.join(PROTOCOLS)}")
        if self.vendor and self.vendor not in VENDORS and self.vendor != "":
            raise ValueError(f"未知品牌 {self.vendor!r}，可选：{', '.join(VENDORS)}")

    # -- 安全表示 --------------------------------------------------------
    @property
    def masked_url(self) -> str:
        return mask_url(self.url)

    @property
    def has_credentials(self) -> bool:
        return bool(self.username or self.password)

    def __repr__(self) -> str:  # 永远不返回明文密码
        return (
            f"StreamSource(protocol={self.protocol!r}, url={self.masked_url!r}, "
            f"is_live={self.is_live!r}, vendor={self.vendor!r})"
        )

    __str__ = __repr__

    def to_dict(self) -> Dict[str, Any]:
        """JSON 安全的字典；不含密码，只有 `has_password`。path 里的 query token 也已打码。"""
        return {
            "url": self.masked_url,
            "protocol": self.protocol,
            "protocol_label": PROTOCOL_LABELS.get(self.protocol, self.protocol),
            "vendor": self.vendor,
            "host": self.host,
            "port": self.port,
            "path": redact_url(self.path),
            # username 也可能是 token（URL 无密码时尤其常见）；公开 JSON 只暴露是否存在。
            "username": MASK if self.username else "",
            "has_username": bool(self.username),
            "has_password": bool(self.password),
            "is_live": self.is_live,
            "notes": list(self.notes),
        }


def _guess_vendor(path: str, query: str) -> str:
    """从路径反推品牌；猜不出就是空串（不硬猜）。"""
    haystack = f"{path}?{query}".lower()
    if "/streaming/channels/" in haystack:
        return "hikvision"
    if "/cam/realmonitor" in haystack:
        return "dahua"
    if "/media/video" in haystack:
        return "uniview"
    if re.search(r"/stream[12](\b|$|/)", haystack):
        return "tplink"
    return ""


def _safe_port(parts: Any, raw: str) -> Optional[int]:
    try:
        return parts.port
    except ValueError as exc:
        raise ValueError(f"端口不合法：{redact_url(raw)}") from None


def describe_stream(url: str, *, allow_local: bool = False) -> StreamSource:
    """解析流地址：协议 / 主机 / 端口 / 路径 / 品牌 / 是否实时。

    * 空串、缺协议头的裸 IP、非法端口 -> ``ValueError``（中文说明，URL 已打码）；
    * 协议无法识别（如 ``ftp://``）-> ``ValueError``；
    * 本地视频文件默认拒绝（``StreamPolicyError``）；本机 CLI 等可信调用方需显式
      ``allow_local=True``；
    * 返回对象的 `repr()` / `to_dict()` 不含明文密码或 query token。

    所有错误消息在离开本函数前都会经 :func:`_sanitize_error` 再过一遍：
    畸形 URL（``rtsp:admin:pw@host``）、urlsplit 自己抛的 ``ValueError``、
    非法端口里藏着的密码，都不会原样回显。
    """
    if not isinstance(url, str):
        raise TypeError("流地址必须是字符串")
    try:
        return _describe_stream(url, allow_local=allow_local)
    except StreamPolicyError as exc:
        # 保留 StreamPolicyError 类型（仍是 StreamIngestError + ValueError）；
        # 不把可能含明文的底层异常挂到 __cause__/traceback 上。
        raise StreamPolicyError(_sanitize_error(str(exc))) from None
    except ValueError as exc:
        # from None：不把可能含明文的底层异常挂到 __cause__/traceback 上。
        raise ValueError(_sanitize_error(str(exc))) from None


def _describe_stream(url: str, *, allow_local: bool = False) -> StreamSource:
    """解析流地址：协议 / 主机 / 端口 / 路径 / 品牌 / 是否实时。

    * 空串、缺协议头的裸 IP、非法端口 -> ``ValueError``（中文说明）；
    * 协议无法识别（如 ``ftp://``）-> ``ValueError``；
    * 返回对象的 `repr()` / `to_dict()` 不含明文密码。
    """
    raw = url.strip()
    if not raw:
        raise ValueError("流地址为空")

    if "://" not in raw:
        try:
            suffix = Path(raw).suffix.lower()
            looks_like_file = Path(raw).is_file() or suffix in VIDEO_EXTS
        except (OSError, ValueError):
            # 含 NUL 等非法字符的串：不是本地文件，按坏 URL 走错误路径。
            looks_like_file = False
        if looks_like_file:
            if not allow_local:
                raise StreamPolicyError(
                    "默认不允许把本地视频文件当流地址（HTTP 接口禁止 file 协议）；"
                    "本机 CLI 等可信调用方请显式传 allow_local=True"
                )
            return StreamSource(
                url=raw,
                protocol="file",
                path=str(Path(raw)),
                is_live=False,
                notes=("本地视频文件（非实时流），适合离线回放与端到端自测。",),
            )
        raise ValueError(
            f"无法识别的流地址：{redact_url(raw)}（缺少 rtsp:// 或 http(s):// 协议头）"
        )

    try:
        parts = urlsplit(raw)
    except ValueError as exc:
        raise ValueError(
            f"无法解析的流地址：{redact_url(raw)}（{_sanitize_error(str(exc))}）"
        ) from None
    scheme = parts.scheme.lower()
    try:
        host = (parts.hostname or "").lower()
        username = unquote(parts.username or "")
        password = unquote(parts.password or "")
    except ValueError as exc:
        raise ValueError(
            f"无法解析的流地址：{redact_url(raw)}（{_sanitize_error(str(exc))}）"
        ) from None
    port = _safe_port(parts, raw)
    path = parts.path or ""
    query = parts.query or ""
    vendor = _guess_vendor(path, query)
    notes: List[str] = []
    is_live = True

    if not host:
        raise ValueError(f"流地址缺少主机名：{redact_url(raw)}")

    if scheme in ("rtsp", "rtsps"):
        if scheme == "rtsps":
            notes.append("rtsps 为 RTSP over TLS，需要摄像头支持加密传输。")
        if "onvif" in path.lower() or "onvif" in host:
            protocol = "onvif"
            notes.append(
                "ONVIF 只是设备发现/控制协议，媒体实际仍走 RTSP；本模块不实现 WS-Discovery，"
                "请填设备给出的 RTSP 媒体地址。"
            )
        else:
            protocol = "rtsp"
            notes.append("RTSP 建议用 TCP 传输（FFmpeg 默认自动协商，遇丢包可加 ?tcp）。")
    elif scheme in ("rtmp", "rtmps"):
        protocol = "rtmp"
        notes.append("RTMP 多用于推流；拉流同样可用，但延迟/兼容性不如 RTSP。")
    elif scheme == "onvif":
        protocol = "onvif"
        notes.append(
            "ONVIF 不是媒体协议：本模块不实现 WS-Discovery/GetStreamUri，"
            "请改用设备给出的 RTSP 地址。"
        )
    elif scheme in ("http", "https"):
        haystack = f"{path}?{query}".lower()
        if ".m3u8" in haystack:
            protocol = "hls"
            notes.append("HLS 为分段拉流，首帧通常有 2-10 秒延迟，切片过短时帧率不稳。")
        elif ".flv" in haystack:
            protocol = "http-flv"
            notes.append("HTTP-FLV 延迟低、适合实时预览，但依赖 FFmpeg 对 FLV 的解码支持。")
        elif any(hint in haystack for hint in _MJPEG_HINTS):
            protocol = "mjpeg"
            notes.append("MJPEG 是逐帧 JPEG 推送，实际帧率由摄像头决定，通常 5-25 FPS。")
        elif Path(path).suffix.lower() in VIDEO_EXTS:
            protocol = "http-file"
            is_live = False
            notes.append("HTTP 上的视频文件（非实时流），可作为没有摄像头时的端到端测试源。")
        else:
            protocol = "http"
            notes.append(
                "未识别的 HTTP 流：可能是 MJPEG/HLS/FLV 的别名地址，建议确认响应 Content-Type。"
            )
    else:
        raise ValueError(
            f"不支持的协议 {scheme}://（本模块支持 rtsp/rtmp/hls/http-flv/mjpeg/本地文件）"
        )

    return StreamSource(
        url=raw,
        protocol=protocol,
        host=host,
        port=port,
        path=path + (f"?{query}" if query else ""),
        username=username,
        password=password,
        vendor=vendor,
        is_live=is_live,
        notes=tuple(notes),
    )


# --------------------------------------------------------------------------- URL 模板


def normalize_vendor(vendor: str) -> str:
    """把 ``HIK`` / ``海康`` / ``hikvision`` 统一成规范名。"""
    if not isinstance(vendor, str) or not vendor.strip():
        raise ValueError(f"品牌为空，可选：{', '.join(VENDORS)}")
    key = vendor.strip().lower()
    if key in VENDOR_ALIASES:
        return VENDOR_ALIASES[key]
    raise ValueError(f"未知品牌 {vendor!r}，可选：{', '.join(VENDORS)}（也可用中文名/简称）")


def _clean_host(host: str) -> str:
    if not isinstance(host, str):
        raise TypeError("host 必须是字符串")
    value = host.strip()
    if not value:
        raise ValueError("host 为空")
    if "://" in value:
        raise ValueError(f"host 不要带协议头（直接给 IP/域名）：{mask_url(value)}")
    if "/" in value or "@" in value:
        raise ValueError(f"host 只能是 IP 或域名：{mask_url(value)}")
    return value


def _split_host_port(host: str, port: Optional[int]) -> Tuple[str, int]:
    """允许 ``host='192.168.1.64:8554'`` 这种写法；与显式 port 冲突时报错。"""
    host_part, sep, port_part = host.partition(":")
    if sep and port_part:
        if port is not None:
            raise ValueError("host 里已带端口，又给了 port 参数；只保留一个")
        try:
            parsed = int(port_part)
        except ValueError as exc:
            raise ValueError(f"host 里的端口不合法：{mask_url(host)}") from exc
        return host_part, parsed
    return host, 554 if port is None else int(port)


def build_url(
    vendor: str,
    host: str,
    user: str = "",
    password: str = "",
    channel: int = 1,
    stream: str = "main",
    port: Optional[int] = None,
    path: Optional[str] = None,
) -> str:
    """按品牌生成 RTSP 地址（含明文密码，**不要写日志**；展示请用 mask_url）。

    参数
    ----
    vendor : 海康/大华/宇视/天地伟业/TP-LINK/通用（中英文别名都行）
    host   : IP 或域名，可带端口
    channel: 通道号，从 1 开始（海康第 1 通道主码流 = 101）
    stream : ``"main"`` 主码流 / ``"sub"`` 子码流
    port   : 默认 554；host 已带端口时不要重复给
    path   : 显式指定 RTSP 路径（覆盖品牌模板；宇视子码流必须用它）

    常见结果
    --------
    * 海康 ``rtsp://u:p@h:554/Streaming/Channels/101`` / ``.../102``
    * 大华 ``rtsp://u:p@h:554/cam/realmonitor?channel=1&subtype=0`` / ``subtype=1``
    * 宇视 ``rtsp://u:p@h:554/media/video1``
    * 天地伟业 / TP-LINK ``rtsp://u:p@h:554/stream1`` / ``stream2``
    """
    name = normalize_vendor(vendor)
    template = _TEMPLATES[name]

    host_part, port_value = _split_host_port(_clean_host(host), port)
    if not 1 <= port_value <= 65535:
        raise ValueError(f"端口越界：{port_value}")
    if isinstance(channel, bool):
        raise ValueError("channel 必须是正整数")
    try:
        channel_value = int(channel)
    except (TypeError, ValueError) as exc:
        raise ValueError("channel 必须是正整数") from exc
    if channel_value < 1:
        raise ValueError("channel 从 1 开始")
    stream_key = str(stream or "").strip().lower()
    if stream_key in ("main", "主", "主码流", "0"):
        stream_key = "main"
    elif stream_key in ("sub", "子", "子码流", "1"):
        stream_key = "sub"
    else:
        raise ValueError("stream 只能是 'main' 或 'sub'")

    if path is not None:
        route = str(path)
        if route and not route.startswith("/"):
            route = "/" + route
        if not route:
            route = "/"
    else:
        route_template = template.get(stream_key)
        if route_template is None:
            raise UnsupportedTemplateError(
                f"{VENDOR_LABELS[name]} 的{ '子码流' if stream_key == 'sub' else '主码流'}路径随型号/固件不同，"
                "没有可靠模板；请用 path= 显式给出 RTSP 路径（例如 path='/media/video2'），"
                "或直接传完整 URL 给 probe/grab_frames。"
            )
        route = str(route_template).format(ch=channel_value)
        if not route:
            route = "/"

    credentials = ""
    if user or password:
        if not user:
            raise ValueError("给了密码但没有给用户名")
        credentials = f"{_quote_userinfo(user)}:{_quote_userinfo(password)}@"
    return f"rtsp://{credentials}{host_part}:{port_value}{route}"


def template_help(vendor: str) -> Dict[str, Any]:
    """返回某品牌模板的说明（给 CLI `--help` / 报告用，不含任何凭据）。"""
    name = normalize_vendor(vendor)
    template = _TEMPLATES[name]
    return {
        "vendor": name,
        "label": VENDOR_LABELS[name],
        "port": template["port"],
        "main": template["main"],
        "sub": template["sub"],
        "note": _TEMPLATE_NOTES[name],
    }


# --------------------------------------------------------------------------- 工具函数


def _cv2_module() -> Any:
    try:
        import cv2  # noqa: PLC0415 - 延迟导入，缺 opencv 时纯函数仍可用
    except Exception as exc:  # noqa: BLE001
        raise StreamIngestError(
            "缺少 opencv-python，无法打开视频流（pip install opencv-python）"
        ) from exc
    return cv2


def _ffprobe_bin() -> Optional[str]:
    """找 ffprobe：环境变量 -> PATH -> ffmpeg 同目录 -> ~/.dsh/bin。"""
    env = os.environ.get("FFPROBE_BIN") or os.environ.get("FFPROBE_PATH")
    if env and Path(env).is_file():
        return env
    found = shutil.which("ffprobe")
    if found:
        return str(found)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        candidate = Path(ffmpeg).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if candidate.is_file():
            return str(candidate)
    home = Path.home()
    for candidate in (home / ".dsh" / "bin" / "ffprobe.exe", home / ".dsh" / "bin" / "ffprobe"):
        if candidate.is_file():
            return str(candidate)
    return None


def _positive_float(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} 必须是正数")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} 必须是正数") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} 必须是正数")
    return number


def _short(text: str, limit: int = 240) -> str:
    cleaned = " ".join(str(text or "").split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "…"


def _fourcc_to_codec(value: Any) -> str:
    try:
        code = int(float(value))
    except (TypeError, ValueError):
        return ""
    if code <= 0:
        return ""
    try:
        tag = code.to_bytes(4, "little", signed=False)
    except (OverflowError, ValueError):
        return ""
    return _CODE_TAGS.get(tag, tag.decode("ascii", "replace").strip().lower())


def _classify_error(text: str, protocol: str) -> str:
    """把 FFmpeg/OpenCV 的英文报错翻译成可执行的中文原因。"""
    haystack = str(text or "").lower()
    if any(token in haystack for token in ("401", "unauthorized", "authentication", "auth failed", "401 unauthorized")):
        return "认证失败（401）：用户名或密码不对，或该通道未授权"
    if any(token in haystack for token in ("403", "forbidden")):
        return "被拒绝（403）：账号无该通道权限，或触发了摄像头登录锁定"
    if any(token in haystack for token in ("404", "not found", "no such stream")):
        return "地址不存在（404）：通道号/码流路径写错，或摄像头没有该通道"
    if any(token in haystack for token in ("connection refused", "refused", "10061")):
        return "连接被拒绝：端口未开放（RTSP 默认 554）或服务未启动"
    if any(token in haystack for token in ("timed out", "timeout", "10060", "operation timed out", "deadline")):
        return "连接超时：IP/端口不通、被防火墙拦截，或摄像头未响应"
    if any(token in haystack for token in ("name or service not known", "getaddrinfo", "no address", "11001")):
        return "域名解析失败：主机名写错或本机没有可用 DNS"
    if any(token in haystack for token in ("protocol not found", "unsupported", "unknown protocol")):
        return f"协议不受支持：FFmpeg 无法处理该 {protocol} 地址"
    if any(token in haystack for token in ("invalid data found", "could not find codec", "moov atom")):
        return "不是有效的视频流：地址返回的不是可解码的视频数据"
    if any(token in haystack for token in ("network is unreachable", "no route to host", "10065")):
        return "网络不可达：本机与该网段不通（检查 IP/网关/VPN）"
    return ""


def _with_deadline(
    func: Any,
    timeout: float,
    *,
    cancel_event: Optional[threading.Event] = None,
    on_timeout: Optional[Callable[[], None]] = None,
    external_cancel_event: Optional[Any] = None,
) -> Tuple[bool, Any, Optional[BaseException]]:
    """在守护线程里跑 ``func``，最多等 ``timeout`` 秒（cv2 的 open 超时不一定生效）。

    r889 (AUDIT_CODE_r883 P2-9): cv2 的 open/read 可能无视超时。超时后不能只把
    守护线程丢下不管——这里会置位 ``cancel_event`` 并调用 ``on_timeout``（由调用方
    释放已经打开的 capture、叫醒阻塞的 read），再给 worker 一个很短的收尾窗口。
    调用方的 worker 在拿到 capture / read 返回后必须检查 ``cancel_event`` 并释放。
    ``external_cancel_event``（可选，event-like）由调用方置位时同样立刻取消并
    ``on_timeout``；调用方凭它区分「外部取消」与「超时」。
    """
    box: Dict[str, Any] = {}
    cancel = cancel_event if cancel_event is not None else threading.Event()

    def runner() -> None:
        try:
            box["value"] = func()
        except BaseException as exc:  # noqa: BLE001 - 原样带回主线程
            box["error"] = exc

    thread = threading.Thread(target=runner, name="stream-ingest-io", daemon=True)
    thread.start()
    deadline = time.monotonic() + timeout
    while thread.is_alive() and time.monotonic() < deadline:
        if external_cancel_event is not None and external_cancel_event.is_set():
            cancel.set()
            if on_timeout is not None:
                try:
                    on_timeout()
                except Exception:  # noqa: BLE001
                    pass
            thread.join(0.2)
            return False, None, None
        thread.join(min(0.1, max(0.0, deadline - time.monotonic())))
    if thread.is_alive():
        cancel.set()
        if on_timeout is not None:
            try:
                on_timeout()
            except Exception:  # noqa: BLE001 - 清理失败不能盖住「已超时」的结论
                pass
        # release() 通常会让阻塞的 read() 立刻返回；等一小会儿让它走完 finally。
        thread.join(0.2)
        return False, None, None
    if "error" in box:
        return True, None, box["error"]
    return True, box.get("value"), None


def _open_capture(url: str, timeout: float, read_timeout: Optional[float] = None) -> Tuple[Any, str]:
    """打开 cv2.VideoCapture（FFMPEG 后端 + 打开/读取超时）。返回 (capture, 错误文本)。

    cv2 的 ``params`` 必须是**扁平整数列表** ``[prop, value, prop, value]``
    （OpenCV >= 4.5.2）。不设超时时，FFmpeg 对不通的 RTSP 地址会挂 30 秒以上，
    所以优先带超时参数；老版本 cv2 不接受时退回两参数重载。
    """
    cv2 = _cv2_module()
    read_timeout = timeout if read_timeout is None else read_timeout
    params: List[int] = []
    for name, value in (
        ("CAP_PROP_OPEN_TIMEOUT_MSEC", timeout),
        ("CAP_PROP_READ_TIMEOUT_MSEC", read_timeout),
    ):
        prop = getattr(cv2, name, None)
        if isinstance(prop, int):
            params.extend([int(prop), int(max(1.0, float(value)) * 1000)])

    errors: List[str] = []
    backend = getattr(cv2, "CAP_FFMPEG", None)
    attempts: List[Tuple[Any, ...]] = []
    if backend is not None and params:
        attempts.append((url, backend, params))
    if backend is not None:
        attempts.append((url, backend))
    attempts.append((url,))

    for index, attempt in enumerate(attempts):
        capture = None
        try:
            capture = cv2.VideoCapture(*attempt)
        except Exception as exc:  # noqa: BLE001 - 重载/参数版本差异
            # cv2 / 后端异常可能把带密码的 URL 原样写进消息，入列表前先打码。
            errors.append(_sanitize_error(f"{type(exc).__name__}: {exc}"))
            continue
        if capture is not None and capture.isOpened():
            return capture, ""
        if capture is not None:
            try:
                capture.release()
            except Exception:  # noqa: BLE001
                pass
        errors.append("cv2 无法打开该流")
        if index == 0 and params:
            # 带超时的第一路径都打不开，通常就是流本身不通；
            # 再试无超时重载可能一挂 30 秒以上，直接放弃（错误按超时/拒绝分类）。
            break
    return None, errors[-1] if errors else "cv2.VideoCapture 返回空对象"


def _ffprobe_media(url: str, timeout: float) -> Dict[str, Any]:
    """用 ffprobe 读元数据；不可用/失败时返回 ``{"ok": False, "error": ...}``。"""
    binary = _ffprobe_bin()
    if not binary:
        return {"ok": False, "error": "ffprobe 不可用"}
    command = [
        binary, "-v", "error", "-hide_banner",
        "-rw_timeout", str(int(timeout * 1_000_000)),
        "-analyzeduration", "2000000", "-probesize", "2000000",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,width,height,avg_frame_rate",
        "-of", "json", "-i", url,
    ]
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout + 2.0, check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "ffprobe 超时"}
    except OSError as exc:
        return {"ok": False, "error": _sanitize_error(f"ffprobe 无法执行：{exc}")}
    # ffprobe 的 stderr 常把整条输入 URL（含 ?token=/&pass=）原样回显；先打码再入 notes。
    stderr = _sanitize_error(completed.stderr or "")
    if completed.returncode != 0:
        return {"ok": False, "error": _short(stderr) or f"ffprobe 退出码 {completed.returncode}"}
    try:
        payload = json.loads(completed.stdout or "{}")
    except json.JSONDecodeError:
        return {"ok": False, "error": "ffprobe 输出不是合法 JSON"}
    streams = payload.get("streams") or []
    if not streams:
        return {"ok": False, "error": _short(stderr) or "ffprobe 没有找到视频流"}
    stream = streams[0]
    fps = 0.0
    rate = str(stream.get("avg_frame_rate") or "")
    if "/" in rate:
        numerator, _, denominator = rate.partition("/")
        try:
            fps = float(numerator) / float(denominator) if float(denominator) else 0.0
        except ValueError:
            fps = 0.0
    return {
        "ok": True,
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "fps": round(fps, 3),
        "codec": str(stream.get("codec_name") or ""),
        "error": "",
    }


# --------------------------------------------------------------------------- probe


def _probe_failed_result(
    url: str, started: float, error: str, *, error_code: str = ""
) -> Dict[str, Any]:
    """probe 在解析/顺序参数阶段失败时的完整返回值（不抛异常）。"""
    return {
        "url": redact_url(url),
        "protocol": "",
        "protocol_label": "",
        "vendor": "",
        "reachable": False,
        "frame_read": False,
        "opened": False,
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "codec": "",
        "backend": "",
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 1),
        "error": _sanitize_error(error),
        "notes": [],
        "error_code": error_code,
    }


def probe(
    url: str,
    timeout: float = 5.0,
    *,
    allow_ffprobe: bool = True,
    allow_local: bool = False,
) -> Dict[str, Any]:
    """打开一条流并读一帧，判断「现在能不能用」。

    返回 dict：
        reachable   至少一条探测路径读到了流（见 frame_read）
        frame_read  cv2 实际读到了帧（下游抽帧依赖它，最关键）
        opened      cv2 打开了流
        width/height/fps/codec  元数据，未知为 0 / ""
        backend     "cv2" 或 "ffprobe"
        elapsed_ms  探测耗时
        error       中文失败原因（成功为 ""）
        url         打码后的地址，password 不会出现
        notes       协议相关提示

    失败不抛异常，`reachable=False` + 中文 `error`（这是「测试连接」按钮要的语义）。
    ``allow_ffprobe=False`` 时 cv2 读不到就直接返回，不再用 ffprobe 解释原因（更快）。
    默认拒绝本地文件及未列入 ``SAFETY_STREAM_ALLOWED_HOSTS`` 的内网/回环/元数据地址；
    本机 CLI 读取本地视频时传 ``allow_local=True``（HTTP 路由永远用默认 False）。
    """
    started = time.perf_counter()
    try:
        timeout = _positive_float("timeout", timeout)
    except (TypeError, ValueError) as exc:
        return _probe_failed_result(
            url, started, _sanitize_error(str(exc)), error_code="invalid_argument"
        )
    try:
        source = describe_stream(url, allow_local=allow_local)
    except StreamPolicyError as exc:
        # 本地文件在解析阶段就被拒绝；仍返回 probe 的完整 dict 形状，server 路由
        # 会把 error 原样带回 200，而不是把策略原因吞成异常类名。
        return _probe_failed_result(url, started, _sanitize_error(str(exc)), error_code="blocked")
    except (TypeError, ValueError) as exc:
        # r896 VID-19: 文档承诺 probe 不抛异常 -> 畸形 URL 也返回结构化失败，
        # CLI 靠 error_code 保持 BAD_ARGS 退出码。
        return _probe_failed_result(
            url, started, _sanitize_error(str(exc)), error_code="invalid_argument"
        )
    notes = list(source.notes)

    result: Dict[str, Any] = {
        "url": source.masked_url,
        "protocol": source.protocol,
        "protocol_label": PROTOCOL_LABELS.get(source.protocol, source.protocol),
        "vendor": source.vendor,
        "reachable": False,
        "frame_read": False,
        "opened": False,
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "codec": "",
        "backend": "",
        "elapsed_ms": 0.0,
        "error": "",
        "notes": notes,
    }

    capture_lock = threading.Lock()
    capture_box: Dict[str, Any] = {}
    cancel = threading.Event()

    def read_one() -> Dict[str, Any]:
        # 打开最多占 timeout，读一帧最多占 0.5*timeout，整体仍在硬超时之内。
        capture, open_error = _open_capture(
            source.url, timeout, read_timeout=max(1.0, timeout * 0.5)
        )
        if capture is None:
            return {
                "opened": False,
                "frame_read": False,
                "error": _sanitize_error(open_error) or "无法打开该流",
            }
        # r889 P2-9: 超时后不再让 capture 泄漏。先登记；若登记时已取消，就地释放。
        with capture_lock:
            cancelled = cancel.is_set()
            if not cancelled:
                capture_box["capture"] = capture
        if cancelled:
            try:
                capture.release()
            except Exception:  # noqa: BLE001
                pass
            return {
                "opened": False, "frame_read": False,
                "error": "探测超时，已取消并释放刚打开的连接",
            }
        try:
            ok, frame = capture.read()
            width = int(capture.get(3) or 0)  # CAP_PROP_FRAME_WIDTH
            height = int(capture.get(4) or 0)  # CAP_PROP_FRAME_HEIGHT
            fps = float(capture.get(5) or 0.0)  # CAP_PROP_FPS
            codec = ""
            try:
                import cv2  # noqa: PLC0415

                codec = _fourcc_to_codec(capture.get(cv2.CAP_PROP_FOURCC))
            except Exception:  # noqa: BLE001 - 拿不到编码名不影响可用性
                codec = ""
            if ok and frame is not None and getattr(frame, "shape", None):
                height = height or int(frame.shape[0])
                width = width or int(frame.shape[1])
                return {
                    "opened": True, "frame_read": True, "width": width,
                    "height": height, "fps": round(fps, 3), "codec": codec, "error": "",
                }
            return {
                "opened": True, "frame_read": False, "width": width,
                "height": height, "fps": round(fps, 3), "codec": codec,
                "error": "已连上但读不到视频帧（可能是鉴权失败/加密流/纯音频流）",
            }
        finally:
            try:
                capture.release()
            except Exception:  # noqa: BLE001
                pass
            with capture_lock:
                if capture_box.get("capture") is capture:
                    capture_box.pop("capture", None)

    def release_on_timeout() -> None:
        """超时回调：释放已登记 capture，通常会叫醒阻塞中的 read()。"""
        with capture_lock:
            pending = capture_box.pop("capture", None)
        if pending is not None:
            try:
                pending.release()
            except Exception:  # noqa: BLE001
                pass

    def finish() -> Dict[str, Any]:
        """所有返回路径的统一出口：error / notes 再打一次码，并补齐耗时。"""
        result["error"] = _sanitize_error(result["error"])
        result["notes"] = [_sanitize_error(note) for note in result["notes"]]
        result["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
        return result

    try:
        _validate_stream_network(source, allow_local=allow_local)
    except StreamPolicyError as exc:
        result["error"] = _sanitize_error(str(exc))
        return finish()

    cv2_started = time.perf_counter()
    finished, value, error = _with_deadline(
        read_one, timeout + 1.0, cancel_event=cancel, on_timeout=release_on_timeout
    )
    cv2_seconds = time.perf_counter() - cv2_started
    if not finished:
        result["error"] = f"探测超时：{timeout:.1f} 秒内没有打开/读到流"
        return finish()
    if error is not None:
        result["error"] = f"探测失败：{_short(_sanitize_error(str(error)))}"
        return finish()

    payload = value or {}
    for key in ("opened", "frame_read", "width", "height", "fps", "codec", "error"):
        if key in payload:
            result[key] = _sanitize_error(payload[key]) if key == "error" else payload[key]

    if result["frame_read"]:
        result["reachable"] = True
        result["backend"] = "cv2"
        result["error"] = ""
    else:
        # cv2 打开阶段就耗满超时 -> 基本可判定网络不通，不再花时间跑 ffprobe。
        open_exhausted = cv2_seconds >= timeout * 0.75
        fallback: Optional[Dict[str, Any]] = None
        if allow_ffprobe and not open_exhausted:
            fallback = _ffprobe_media(source.url, min(timeout, 2.5))
        if fallback is not None and fallback.get("ok"):
            result.update({
                "reachable": True,
                "width": int(fallback["width"] or result["width"]),
                "height": int(fallback["height"] or result["height"]),
                "fps": float(fallback["fps"] or result["fps"]),
                "codec": str(fallback["codec"] or result["codec"]),
                "backend": "ffprobe",
                # 元数据可达 != 可抽帧（r896 VID-05）：绝不能把 error 清空，否则
                # server 会把 ok=false 的响应变成无原因的「HTTP 200」。
                "error": (
                    "流元数据可达，但 cv2 未能解码/抽取视频帧；"
                    "请检查编码格式或先转码（如 H.264/MJPEG）"
                ),
            })
            notes.append(
                "cv2 未取到帧但 ffprobe 能读元数据：流本身可达，抽帧仍需 cv2 能解码。"
            )
        else:
            if open_exhausted:
                result["error"] = (
                    f"连接超时：{timeout:.1f} 秒内没有收到视频数据"
                    "（IP/端口不通、被防火墙拦截，或摄像头未响应）"
                )
                notes.append("cv2 打开阶段已用满超时，未再调用 ffprobe。")
            else:
                hint = _classify_error(
                    f"{str((fallback or {}).get('error') or '')} {result['error']}",
                    source.protocol,
                )
                result["error"] = hint or _sanitize_error(result["error"]) or "无法打开该流"
                if fallback is not None:
                    notes.append(
                        f"ffprobe 也失败：{_short(_sanitize_error(str(fallback.get('error') or '')))}"
                    )

    return finish()


# --------------------------------------------------------------------------- 抽帧


def _default_out_dir() -> Path:
    """默认输出目录：时间戳含微秒/纳秒 + 随机后缀，同秒并发也不会互相覆盖。"""
    stamp = (
        time.strftime("%Y%m%d_%H%M%S")
        + f"_{time.time_ns() % 1_000_000_000:09d}_{os.urandom(3).hex()}"
    )
    return DEFAULT_OUT_DIR / stamp


def _save_jpeg(cv2: Any, frame: Any, path: Path, quality: int = 88) -> int:
    """写 jpg 并返回字节数；用 imencode 避免 Windows 上的路径编码问题。"""
    ok, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        raise StreamReadError(f"帧编码为 JPEG 失败：{path.name}")
    data = buffer.tobytes()
    path.write_bytes(data)
    return len(data)


def grab_frames(
    url: str,
    n: int = 3,
    fps: float = 1.0,
    max_seconds: Optional[float] = None,
    out_dir: Optional[str | Path] = None,
    prefix: str = "frame",
    timeout: float = 10.0,
    allow_local: bool = False,
    cancel_event: Any = None,
) -> List[Dict[str, Any]]:
    """从流里按 ≥1 FPS 采样抓 ``n`` 帧存成 jpg，返回路径与时间戳。

    * ``fps`` 默认 1.0（每秒一帧）；小于 1.0 直接报错——本模块的采样下限就是 1 FPS；
    * 时间戳优先用流自己的 PTS（``CAP_PROP_POS_MSEC``），本地/HTTP 文件因此能秒抓
      第 0/1/2 秒的帧；实时流取不到 PTS 时退化为墙钟时间；
    * ``max_seconds`` 是整段抓取的墙钟上限，默认 ``max(n/fps*3, 5)``；
    * 一帧都没取到 -> :class:`StreamReadError`；取到一部分则原样返回（调用方比对 len）。
    * 默认拒绝本地文件与未白名单的内网/回环/元数据地址；本机 CLI 需显式
      ``allow_local=True``。
    * ``cancel_event``（可选、event-like，``.is_set()``）：采集阻塞在 open/read 时
      也能在约 0.1 秒内被打断；触发后抛 :class:`StreamCancelledError`，关闭 capture，
      不返回部分帧（r896 S4-11 handoff）。
    """
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("n 必须是不小于 1 的整数")
    fps = _positive_float("fps", fps)
    if fps < 1.0:
        raise ValueError("fps 必须 >= 1.0（本模块按 ≥1 FPS 采样）")
    if fps > 30.0:
        raise ValueError("fps 上限 30（监控流抽帧不需要更高）")
    timeout = _positive_float("timeout", timeout)
    max_seconds = float(max_seconds) if max_seconds is not None else max(n / fps * 3.0, 5.0)
    max_seconds = _positive_float("max_seconds", max_seconds)
    if (
        not isinstance(prefix, str)
        or not re.fullmatch(r"[A-Za-z0-9_.-]+", prefix)
        or ".." in prefix
    ):
        # prefix 直接参与文件名：../escape、绝对路径、PATH 分隔符一律拒绝。
        raise ValueError("prefix 只能包含字母、数字、下划线、点和连字符，且不能含 ..")
    if cancel_event is not None and cancel_event.is_set():
        raise StreamCancelledError("监控流采集已取消")

    source = describe_stream(url, allow_local=allow_local)
    _validate_stream_network(source, allow_local=allow_local)
    if cancel_event is not None and cancel_event.is_set():
        raise StreamCancelledError("监控流采集已取消")
    cv2 = _cv2_module()

    open_lock = threading.Lock()
    open_box: Dict[str, Any] = {}
    open_cancel = threading.Event()

    def open_with_cancel() -> Tuple[Any, str]:
        # r889 P2-9: open 若在超时后才返回 capture，必须就地释放，不能送给已放弃的调用方。
        capture, open_error = _open_capture(source.url, timeout, read_timeout=max(2.0, timeout))
        if capture is not None:
            with open_lock:
                cancelled = open_cancel.is_set()
                if not cancelled:
                    open_box["capture"] = capture
            if cancelled:
                try:
                    capture.release()
                except Exception:  # noqa: BLE001
                    pass
                return None, "打开视频流超时，已取消并释放连接"
        return capture, open_error

    def release_pending_open() -> None:
        with open_lock:
            pending = open_box.pop("capture", None)
        if pending is not None:
            try:
                pending.release()
            except Exception:  # noqa: BLE001
                pass

    open_started = time.perf_counter()
    finished, opened, error = _with_deadline(
        open_with_cancel,
        timeout + 2.0,
        cancel_event=open_cancel,
        on_timeout=release_pending_open,
        external_cancel_event=cancel_event,
    )
    open_seconds = time.perf_counter() - open_started
    if cancel_event is not None and cancel_event.is_set():
        raise StreamCancelledError("监控流采集已取消")
    if not finished:
        raise StreamNotReachableError(
            f"打开视频流超时：{timeout:.1f} 秒内没有连上 {source.masked_url}"
        )
    if error is not None:
        raise StreamIngestError(f"打开视频流时出错：{_short(_sanitize_error(str(error)))}")
    capture, open_error = opened if opened is not None else (None, "")
    if capture is not None:
        with open_lock:
            open_box.pop("capture", None)
    if capture is None:
        if open_seconds >= timeout * 0.75:
            raise StreamNotReachableError(
                f"连接超时：{timeout:.1f} 秒内没有连上 {source.masked_url}"
                "（IP/端口不通、被防火墙拦截，或摄像头未响应）"
            )
        raise StreamNotReachableError(
            _classify_error(open_error, source.protocol)
            or f"无法打开视频流 {source.masked_url}：{_short(_sanitize_error(open_error))}"
        )

    # 打开成功后才建目录：连不上的地址不该在磁盘上留下空目录。
    target_dir = Path(out_dir) if out_dir is not None else _default_out_dir()
    if cancel_event is not None and cancel_event.is_set():
        raise StreamCancelledError("监控流采集已取消")

    frames: List[Dict[str, Any]] = []
    interval = 1.0 / fps
    started = time.perf_counter()
    deadline_at = open_started + max_seconds
    read_lock = threading.Lock()
    read_box: Dict[str, Any] = {}
    read_cancel = threading.Event()

    def read_with_cancel() -> Tuple[Any, Any]:
        pair = capture.read()
        with read_lock:
            if not read_cancel.is_set():
                read_box["value"] = pair
        return pair

    def abort_read() -> None:
        read_cancel.set()
        try:
            capture.release()
        except Exception:  # noqa: BLE001
            pass

    index = 0
    last_ts = 0.0
    first_ts: Optional[float] = None
    next_target_at: Optional[float] = None
    offset: Optional[float] = None
    try:
        # r896: mkdir 失败也必须进 finally 释放已打开的 capture（VID-03）。
        target_dir.mkdir(parents=True, exist_ok=True)
        source_fps = float(capture.get(5) or 0.0)  # CAP_PROP_FPS
        file_like = source.protocol in ("file", "http-file") and source_fps > 0
        while len(frames) < n:
            if cancel_event is not None and cancel_event.is_set():
                raise StreamCancelledError("监控流采集已取消")
            remaining = deadline_at - time.perf_counter()
            if remaining <= 0:
                break
            # r896: max_seconds 是硬上限。cv2.read() 可被后端读超时拖住；用
            # _with_deadline 让每个 read 最多等「剩余预算」，超时就 release 跳出。
            read_finished, read_value, read_error = _with_deadline(
                read_with_cancel,
                remaining,
                cancel_event=read_cancel,
                on_timeout=abort_read,
                external_cancel_event=cancel_event,
            )
            if cancel_event is not None and cancel_event.is_set():
                raise StreamCancelledError("监控流采集已取消")
            if not read_finished:
                break
            if read_error is not None:
                raise StreamReadError(
                    f"读取视频流失败：{_short(_sanitize_error(str(read_error)))}"
                )
            ok, frame = read_value if read_value is not None else (False, None)
            if not ok or frame is None:
                break  # 流结束 / 断流；已抓到的照常返回
            if cancel_event is not None and cancel_event.is_set():
                raise StreamCancelledError("监控流采集已取消")
            wall = time.perf_counter() - started
            position = 0.0
            try:
                position = float(capture.get(cv2.CAP_PROP_POS_MSEC) or 0.0) / 1000.0
            except Exception:  # noqa: BLE001 - 个别后端不支持 POS_MSEC
                position = 0.0
            if position > 0.0:
                if offset is None:
                    offset = max(0.0, wall - position)
                timestamp = position + offset
            elif file_like:
                timestamp = index / source_fps
            else:
                timestamp = wall
            timestamp = max(timestamp, last_ts)
            last_ts = timestamp
            if first_ts is None:
                first_ts = timestamp
                # 采样窗口从「第一帧到达时刻」开始：直播流可能已经跑了很久，
                # 用绝对时间当基准会连丢前几帧；文件/HTTP 源首帧就是 0 秒，行为不变。
                next_target_at = timestamp
            if timestamp + 1e-3 >= next_target_at:
                if cancel_event is not None and cancel_event.is_set():
                    raise StreamCancelledError("监控流采集已取消")
                sequence = len(frames) + 1
                name = f"{prefix}_{sequence:03d}_{timestamp:09.2f}s.jpg"
                path = target_dir / name
                size = _save_jpeg(cv2, frame, path)
                frames.append({
                    "path": str(path),
                    "timestamp": round(timestamp, 3),
                    "target_seconds": round((sequence - 1) * interval, 3),
                    "frame_index": index,
                    "width": int(getattr(frame, "shape", (0, 0))[1]),
                    "height": int(getattr(frame, "shape", (0, 0))[0]),
                    "size_bytes": size,
                })
                next_target_at += interval
                while timestamp + 1e-3 >= next_target_at:
                    next_target_at += interval  # 断流/卡顿后跳过错过的采样点，不重复存同一画面
            index += 1
    finally:
        try:
            capture.release()
        except Exception:  # noqa: BLE001
            pass

    # 取消时不返回已经抓到的部分帧（调用方应按 cancelled 处理，而不是把一半当结果）。
    if cancel_event is not None and cancel_event.is_set():
        raise StreamCancelledError("监控流采集已取消")
    if not frames:
        elapsed = time.perf_counter() - started
        raise StreamReadError(
            f"在 {elapsed:.1f} 秒内没有从 {source.masked_url} 取到任何视频帧"
            "（断流、流已结束、或该地址不是可解码的视频流）"
        )
    return frames


def pull_once(
    url: str,
    timeout: float = 10.0,
    out_dir: Optional[str | Path] = None,
    save: bool = True,
    allow_local: bool = False,
) -> Dict[str, Any]:
    """抓一帧验证「这条流现在能不能用」；安全策略/连接失败返回结构化结果。

    默认拒绝本地文件与未白名单的内网/回环/元数据地址；本机 CLI 显式
    ``allow_local=True``。异常一律转为结构化 ``ok=False`` + ``error``/``error_code``
    （r896 VID-19：文档本就不该抛异常；server snapshot 因此不会再 500）。
    """
    started = time.perf_counter()
    result: Dict[str, Any] = {
        "ok": False,
        "url": redact_url(url),
        "protocol": "",
        "path": None,
        "timestamp": None,
        "width": 0,
        "height": 0,
        "size_bytes": 0,
        "elapsed_ms": 0.0,
        "error": "",
        "saved": False,
        "error_code": "",
    }
    try:
        timeout = _positive_float("timeout", timeout)
        source = describe_stream(url, allow_local=allow_local)
    except StreamPolicyError as exc:
        # StreamPolicyError（本地文件被禁/内网被拒）按结构化失败返回。
        result["error"] = _short(_sanitize_error(str(exc))) or "抓帧失败"
        result["error_code"] = "blocked"
        result["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
        return result
    except StreamIngestError as exc:
        result["error"] = _short(_sanitize_error(str(exc))) or "抓帧失败"
        result["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
        return result
    except (TypeError, ValueError) as exc:
        # 畸形 URL / 非正 timeout：同样是调用参数错误，不再抛 ValueError。
        result["error"] = _short(_sanitize_error(str(exc))) or "抓帧失败"
        result["error_code"] = "invalid_argument"
        result["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
        return result
    result["url"] = source.masked_url
    result["protocol"] = source.protocol
    try:
        _validate_stream_network(source, allow_local=allow_local)
        frames = grab_frames(
            source.url, n=1, fps=1.0, max_seconds=timeout,
            out_dir=out_dir, prefix="pull", timeout=timeout, allow_local=allow_local,
        )
    except StreamIngestError as exc:
        result["error"] = _short(_sanitize_error(str(exc))) or "抓帧失败"
        result["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
        return result
    frame = frames[0]
    result.update({
        "ok": True,
        "timestamp": frame["timestamp"],
        "width": frame["width"],
        "height": frame["height"],
        "size_bytes": frame["size_bytes"],
    })
    if save:
        result["path"] = frame["path"]
        result["saved"] = True
    else:
        try:
            Path(frame["path"]).unlink(missing_ok=True)
        except OSError:
            pass
    result["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
    return result


# --------------------------------------------------------------------------- 自检 / CLI 共用


def supported_protocols() -> List[Dict[str, Any]]:
    """协议清单（给 CLI `list` / 报告用）。"""
    return [{"protocol": name, "label": PROTOCOL_LABELS[name]} for name in PROTOCOLS]


def supported_vendors() -> List[Dict[str, Any]]:
    """品牌模板清单（不含凭据）。"""
    return [template_help(name) for name in VENDORS]


__all__ = [
    "DEFAULT_OUT_DIR",
    "MASK",
    "PROTOCOLS",
    "PROTOCOL_LABELS",
    "VENDOR_LABELS",
    "VENDORS",
    "StreamIngestError",
    "StreamCancelledError",
    "StreamNotReachableError",
    "StreamPolicyError",
    "StreamReadError",
    "StreamSource",
    "STREAM_ALLOWED_CIDRS_ENV",
    "STREAM_ALLOWED_HOSTS_ENV",
    "UnsupportedTemplateError",
    "build_url",
    "describe_stream",
    "grab_frames",
    "mask_url",
    "normalize_vendor",
    "probe",
    "pull_once",
    "redact_url",
    "supported_protocols",
    "supported_vendors",
    "template_help",
]

"""Generic webhook notifier for LabScope alerts (r885).

``notify(event, prefs)`` POSTs a JSON body with ``urllib`` (3 s timeout by
default) only when the user enabled notifications **and** supplied a webhook.
It never raises for network / HTTP / bad-URL failures: callers get a result
dict and the pipeline keeps running.  Disabled / missing webhook -> ``skipped``.

Payload formats (auto-detected by URL host, override with ``format=``):

* ``generic``  - any URL: ``{"schema": ..., "source": "labscope", "sent_at",
  "title", "text", "event": {...}}`` (good for email gateways / relays).
* ``wecom``    - ``qyapi.weixin.qq.com``: ``{"msgtype":"text","text":{"content":...}}``
* ``dingtalk`` - ``oapi.dingtalk.com`` / ``*.dingtalk.com``: same text body;
  a DingTalk "custom keyword" bot needs the keyword ``LabScope`` in the text
  (our title always starts with ``LabScope``).  Signed (加签) robots are NOT
  supported - use keyword mode or a generic relay.

Security notes
--------------
* The URL is user-supplied and may embed a bot key/token.  It is never written
  into the result, error text or logs here; only ``host`` is returned.
* Redirects are **not** followed: a 3xx is reported as ``redirect_blocked`` so
  a POST (and its alert content) is not forwarded to another origin.
* No Authorization / credential header is ever added by this module.
* Disabled by default (``notify_enabled=false``); see ``docs/NOTIFY_r885.md``.
"""
from __future__ import annotations

import json
import queue
import re
import socket
import threading
import time
from datetime import datetime, timezone
from typing import Any, Mapping, Optional
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import urlparse

DEFAULT_TIMEOUT_S = 3.0
MAX_RESPONSE_BYTES = 4096
WECOM_TEXT_LIMIT_BYTES = 2000  # WeCom text limit is 2048 bytes; keep headroom
SUPPORTED_FORMATS = ("auto", "generic", "wecom", "dingtalk")
_SCHEMA = "notify-r885-v1"
_SOURCE = "labscope"
_USER_AGENT = "LabScope-Notifier/r885"
_SECRET_QUERY_RE = re.compile(r"([?&](?:key|token|access_token|sign|secret|password)=)[^&\s\"']+", re.I)
_URL_USERINFO_RE = re.compile(r"(https?://)[^/\s@]+@", re.I)


# --------------------------------------------------------------------------- result helper
def _result(
    *,
    status: str,
    reason: Optional[str] = None,
    http_status: Optional[int] = None,
    error: Optional[str] = None,
    fmt: Optional[str] = None,
    host: Optional[str] = None,
    provider_errcode: Any = None,
    provider_errmsg: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "ok": status == "sent",
        "status": status,
        "skipped": status == "skipped",
        "attempted": status in ("sent", "error"),
        "reason": reason,
        "http_status": http_status,
        "error": error if status == "error" else None,
        "format": fmt,
        "host": host,
        "provider_errcode": provider_errcode,
        "provider_errmsg": provider_errmsg,
    }


def _host_of(url: str) -> str:
    """Hostname[:port] only - never userinfo, path or query (those hold secrets)."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if parsed.port:
            host = f"{host}:{parsed.port}"
        return host
    except ValueError:
        return ""


def _redact(text: Any, url: str = "") -> str:
    """Best-effort removal of URLs / query secrets from an error string."""
    out = str(text)
    if url:
        out = out.replace(url, _host_of(url) or "<webhook>")
    out = _URL_USERINFO_RE.sub(r"\1<redacted>@", out)
    out = _SECRET_QUERY_RE.sub(r"\1***", out)
    return out[:300]


# --------------------------------------------------------------------------- payload builders
def _truncate_bytes(text: str, limit: int) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    cut = raw[: max(0, limit - 3)].decode("utf-8", errors="ignore").rstrip()
    return cut + "…"


def _title_and_body(event: Any) -> tuple[str, str]:
    if isinstance(event, Mapping):
        title = ""
        for key in ("title", "event", "event_type", "type"):
            value = event.get(key)
            if isinstance(value, str) and value.strip():
                title = value.strip()
                break
        body = ""
        for key in ("message", "text", "summary", "detail"):
            value = event.get(key)
            if isinstance(value, str) and value.strip():
                body = value.strip()
                break
        extras = {k: v for k, v in event.items()
                  if k not in ("title", "event", "event_type", "type", "message", "text", "summary", "detail")}
        if extras:
            try:
                extra_text = json.dumps(extras, ensure_ascii=False, default=str)
            except (TypeError, ValueError):
                extra_text = str(extras)
            body = f"{body}\n{extra_text}".strip() if body else extra_text
        if not body:
            body = json.dumps(event, ensure_ascii=False, default=str)
        return title or "LabScope 告警", body
    return "LabScope 告警", str(event if event is not None else "")


def _content_text(event: Any, limit: int = WECOM_TEXT_LIMIT_BYTES) -> str:
    """Readable text for WeCom/DingTalk; always contains the keyword ``LabScope``."""
    title, body = _title_and_body(event)
    if "labscope" not in title.lower():
        title = f"LabScope {title}".strip()
    text = f"{title}\n{body}".rstrip() if body else title
    if not text.startswith("LabScope"):
        text = "LabScope " + text
    return _truncate_bytes(text, limit)


def _json_safe(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, default=str))
    except (TypeError, ValueError):
        return str(value)


def _detect_format(url: str, fmt: Optional[str] = None) -> str:
    chosen = str(fmt or "auto").strip().lower()
    if chosen not in SUPPORTED_FORMATS:
        raise ValueError(f"unsupported notify format: {chosen!r}")
    if chosen != "auto":
        return chosen
    host = _host_of(url).split(":")[0].lower()
    if host == "qyapi.weixin.qq.com":
        return "wecom"
    if host == "oapi.dingtalk.com" or host.endswith(".dingtalk.com") or host == "dingtalk.com":
        return "dingtalk"
    return "generic"


def build_payload(event: Any, url: str = "", fmt: Optional[str] = None,
                  now: Optional[float] = None) -> tuple[str, dict[str, Any]]:
    """Return ``(format, payload_dict)`` for an event; no network I/O."""
    chosen = _detect_format(url, fmt)
    ts = time.time() if now is None else float(now)
    if chosen in ("wecom", "dingtalk"):
        payload: dict[str, Any] = {
            "msgtype": "text",
            "text": {"content": _content_text(event)},
        }
        return chosen, payload
    title, body = _title_and_body(event)
    payload = {
        "schema": _SCHEMA,
        "source": _SOURCE,
        "sent_at": datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().isoformat(timespec="seconds"),
        "title": title,
        "text": _truncate_bytes(body, 4000),
        "event": _json_safe(event),
    }
    return chosen, payload


# --------------------------------------------------------------------------- HTTP
class _NoRedirectHandler(urlrequest.HTTPRedirectHandler):
    """Refuse redirects: urllib would otherwise replay the POST to a new origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - stdlib hook
        return None


_DEFAULT_OPENER = urlrequest.build_opener(_NoRedirectHandler())


def _provider_status(raw_body: bytes) -> tuple[Any, Optional[str]]:
    """Extract (errcode, errmsg) from a WeCom/DingTalk-style JSON response."""
    try:
        text = raw_body[:MAX_RESPONSE_BYTES].decode("utf-8", errors="replace")
        doc = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return None, None
    if not isinstance(doc, Mapping):
        return None, None
    errcode = doc.get("errcode", doc.get("code"))
    errmsg = doc.get("errmsg", doc.get("message", doc.get("msg")))
    if errcode is None:
        return None, None
    if isinstance(errmsg, str):
        errmsg = errmsg[:200]
    else:
        errmsg = None if errmsg is None else str(errmsg)[:200]
    return errcode, errmsg


def notify(
    event: Any,
    prefs: Any,
    *,
    timeout: float = DEFAULT_TIMEOUT_S,
    format: Optional[str] = None,  # noqa: A002 - documented kwarg name
    opener: Any = None,
    now: Optional[float] = None,
) -> dict[str, Any]:
    """POST ``event`` to the configured webhook.  Never raises for delivery errors.

    Returns a dict: ``ok`` (True only when delivered), ``status`` in
    ``sent | skipped | error``, ``skipped``, ``attempted``, ``reason``,
    ``http_status``, ``error``, ``format``, ``host``, ``provider_errcode``,
    ``provider_errmsg``.
    """
    if not isinstance(prefs, Mapping):
        return _result(status="error", reason="invalid_prefs", error="prefs 必须是 dict")
    if prefs.get("notify_enabled") is not True:
        return _result(status="skipped", reason="notify_disabled")
    webhook = prefs.get("notify_webhook")
    if not isinstance(webhook, str) or not webhook.strip():
        return _result(status="skipped", reason="webhook_missing")
    url = webhook.strip()

    try:
        parsed = urlparse(url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            return _result(status="error", reason="invalid_webhook_url",
                           error="notify_webhook 必须是 http/https URL")
    except ValueError:
        return _result(status="error", reason="invalid_webhook_url",
                       error="notify_webhook 不是合法 URL")
    host = _host_of(url)

    try:
        fmt, payload = build_payload(event, url, format, now=now)
    except ValueError as exc:
        return _result(status="error", reason="invalid_notify_format", error=str(exc), host=host)

    try:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        return _result(status="error", reason="payload_encode_error",
                       error=f"{type(exc).__name__}: payload 无法序列化", fmt=fmt, host=host)

    request = urlrequest.Request(
        url, data=body, method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": _USER_AGENT,
        },
    )
    try:
        timeout_s = max(0.1, float(timeout))
    except (TypeError, ValueError):
        timeout_s = DEFAULT_TIMEOUT_S

    try:
        active_opener = opener or _DEFAULT_OPENER
        response = active_opener.open(request, timeout=timeout_s)
        try:
            http_status = int(getattr(response, "status", None) or response.getcode() or 0)
            raw_body = response.read(MAX_RESPONSE_BYTES + 1)
        finally:
            close = getattr(response, "close", None)
            if callable(close):
                close()
        # Provider errcode semantics are only known for WeCom/DingTalk; a
        # generic gateway may return e.g. {"code": 200} and 2xx is success.
        if fmt in ("wecom", "dingtalk"):
            errcode, errmsg = _provider_status(raw_body)
            if errcode is None:
                # R2-EV-07：2xx 但非 JSON / 缺 errcode 不是成功（门户登录页/劫持）。
                return _result(status="error", reason="provider_response_invalid",
                               http_status=http_status or None,
                               error="provider response missing errcode (non-JSON or malformed)",
                               fmt=fmt, host=host, provider_errcode=None, provider_errmsg=None)
        else:
            errcode, errmsg = None, None
        if errcode not in (None, 0, "0"):
            return _result(status="error", reason="provider_errcode",
                           http_status=http_status or None,
                           error=f"provider errcode {errcode}: {errmsg or 'unknown'}",
                           fmt=fmt, host=host, provider_errcode=errcode, provider_errmsg=errmsg)
        if not 200 <= http_status < 300:
            return _result(status="error", reason="http_error", http_status=http_status,
                           error=f"HTTP {http_status}", fmt=fmt, host=host,
                           provider_errcode=errcode, provider_errmsg=errmsg)
        return _result(status="sent", http_status=http_status, fmt=fmt, host=host,
                       provider_errcode=errcode, provider_errmsg=errmsg)
    except urlerror.HTTPError as exc:
        code = int(getattr(exc, "code", 0) or 0)
        try:
            raw_body = exc.read(MAX_RESPONSE_BYTES + 1)
        except Exception:  # noqa: BLE001 - response body is best-effort diagnostics
            raw_body = b""
        finally:
            try:
                exc.close()
            except Exception:  # noqa: BLE001
                pass
        errcode, errmsg = _provider_status(raw_body)  # diagnostics only on error responses
        if 300 <= code < 400:
            return _result(status="error", reason="redirect_blocked", http_status=code,
                           error=f"redirect_blocked: HTTP {code}（不跟随重定向，避免 POST 转到其他来源）",
                           fmt=fmt, host=host, provider_errcode=errcode, provider_errmsg=errmsg)
        detail = f"HTTP {code}" + (f" ({errmsg})" if errmsg else "")
        return _result(status="error", reason="http_error", http_status=code or None,
                       error=detail, fmt=fmt, host=host,
                       provider_errcode=errcode, provider_errmsg=errmsg)
    except (TimeoutError, socket.timeout) as exc:
        return _result(status="error", reason="timeout", fmt=fmt, host=host,
                       error=_redact(f"{type(exc).__name__}: {exc}", url))
    except urlerror.URLError as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return _result(status="error", reason="timeout", fmt=fmt, host=host,
                           error="URLError: timed out")
        return _result(status="error", reason="network_error", fmt=fmt, host=host,
                       error=_redact(f"URLError: {reason}", url))
    except Exception as exc:  # noqa: BLE001 - notify must never crash the caller
        return _result(status="error", reason="notify_exception", fmt=fmt, host=host,
                       error=_redact(f"{type(exc).__name__}: {exc}", url))


class AsyncNotifier:
    """Bounded single-worker queue so callers never block on a webhook timeout.

    The daemon worker calls ``sender(event, prefs)`` (default :func:`notify`) and
    then the optional ``callback(result)``.  ``submit`` uses ``put_nowait`` and
    returns False when the queue is full; ``wait_idle`` is for tests/graceful
    shutdown and is not used by the request path.
    """

    def __init__(self, sender: Any = None, *, max_queue: int = 100,
                 name: str = "labscope-notify"):
        self._sender = sender or notify
        self._queue: "queue.Queue[tuple[Any, Any, Any]]" = queue.Queue(maxsize=max(1, int(max_queue)))
        self._name = name
        self._thread: Optional[threading.Thread] = None
        self._state_lock = threading.Lock()
        self._idle = threading.Condition(self._state_lock)
        self._pending = 0
        self._dropped = 0

    def submit(self, event: Any, prefs: Any, *, callback: Any = None) -> bool:
        """Enqueue one notification without waiting; False means queue full."""
        with self._idle:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, name=self._name, daemon=True)
                self._thread.start()
            try:
                self._queue.put_nowait((event, prefs, callback))
            except queue.Full:
                self._dropped += 1
                return False
            self._pending += 1
            return True

    def _run(self) -> None:
        while True:
            event, prefs, callback = self._queue.get()
            try:
                try:
                    result = self._sender(event, prefs)
                except Exception as exc:  # noqa: BLE001 - sender must never kill the worker
                    result = {"ok": False, "status": "error", "reason": "notify_exception",
                              "attempted": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
                if callback is not None:
                    try:
                        callback(result)
                    except Exception:  # noqa: BLE001 - audit failure must not kill the worker
                        pass
            finally:
                self._queue.task_done()
                with self._idle:
                    self._pending -= 1
                    self._idle.notify_all()

    def wait_idle(self, timeout: Optional[float] = None) -> bool:
        """Wait until every accepted job (including its callback) has finished."""
        deadline = None if timeout is None else time.monotonic() + max(0.0, float(timeout))
        with self._idle:
            while self._pending > 0:
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    return False
                self._idle.wait(remaining)
            return True

    @property
    def pending(self) -> int:
        with self._idle:
            return self._pending

    @property
    def dropped(self) -> int:
        with self._idle:
            return self._dropped


__all__ = [
    "DEFAULT_TIMEOUT_S",
    "SUPPORTED_FORMATS",
    "notify",
    "build_payload",
    "AsyncNotifier",
]

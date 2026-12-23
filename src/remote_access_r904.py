# -*- coding: utf-8 -*-
"""r904 单专属密钥远程访问层。

默认完全不启用（SAFETY_REMOTE_ACCESS != 1），不会改变现有本地使用和测试。
启用后只允许一个共享的专属密钥进入完整 LabScope 页面：

    GET  /login              LabScope 风格自包含解锁页（公开）
    POST /api/auth/login     {"key": "...", "next": "/..."} -> 设置会话 cookie
    POST /api/auth/logout    清空会话
    GET  /api/auth/status    {"enabled": true, "authenticated": bool}（公开，无敏感信息）

除上述公开项、/robots.txt、/favicon.ico 外，所有页面/API 都必须先登录：
- /api/* 未登录 → 401 JSON (error_code=remote_auth_required)
- 页面/静态未登录 → 302 /login?next=<原路径>

配置（configs/remote_access_r904.json，绝不入库）：
    {"schema": "labscope_remote_access_v1",
     "key_hash": "pbkdf2_sha256$310000$<salt hex>$<digest hex>",
     "fingerprint": "<sha256(key_hash)[:16]>",
     "session_secret": "<64 hex>",
     "session_hours": 12,
     "created_at": "..."}

安全边界：
- 明文密钥只在创建时出现在管理员手里；文件只存 PBKDF2-SHA256 摘要。
- 会话用 Flask 签名 cookie（SECRET_KEY=config.session_secret），HttpOnly +
  SameSite=Lax + Secure（可用 SAFETY_REMOTE_COOKIE_SECURE=0 仅本地测试）。
- 修改密钥（重新生成 config）会改 fingerprint，旧会话立即失效。
- 登录失败按客户端 IP 限流：窗口内 5 次失败锁 10 分钟；审计日志不记密钥。
- Cloudflare Tunnel 只在回环连接本服务；CF-Connecting-IP 只在本机回环时采用。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import html
import ipaddress
import json
import os
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit, urlencode

SCHEMA = "labscope_remote_access_v1"
CONFIG_REL = Path("configs") / "remote_access_r904.json"
COOKIE_NAME = "__Host-labscope_remote"
PBKDF2_ITERATIONS = 600_000
DEFAULT_SESSION_HOURS = 12
MAX_FAILS = 5
WINDOW_SECONDS = 600
GLOBAL_MAX_FAILS = 20
GLOBAL_WINDOW_SECONDS = 300
GLOBAL_LOCK_SECONDS = 900


class RemoteAccessConfigError(RuntimeError):
    """远程访问已开启但配置缺失/损坏：必须拒绝启动，不能裸奔。"""


# ---------------------------------------------------------------------------
# Key hashing / config
# ---------------------------------------------------------------------------
def generate_access_key() -> str:
    """高熵、手机可复制的专属密钥（43 个 urlsafe 字符 ≈ 256 bit）。"""
    return secrets.token_urlsafe(32)


def hash_access_key(key: str, *, salt: bytes | None = None,
                    iterations: int = PBKDF2_ITERATIONS) -> str:
    if not isinstance(key, str) or len(key) < 16:
        raise ValueError("access key must be a string of at least 16 characters")
    salt = salt if salt is not None else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", key.encode("utf-8"), salt, int(iterations))
    return "pbkdf2_sha256$%d$%s$%s" % (int(iterations), salt.hex(), dk.hex())


def verify_access_key(key: object, stored_hash: str) -> bool:
    """恒定时间校验；任何格式错误都返回 False，不抛异常。"""
    try:
        if not isinstance(key, str) or not key:
            return False
        algo, its, salt_hex, digest_hex = str(stored_hash).split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(its)
        if iterations < 100_000 or iterations > 5_000_000:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        if len(salt) < 8 or len(expected) != 32:
            return False
        got = hashlib.pbkdf2_hmac("sha256", key.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(got, expected)
    except Exception:  # noqa: BLE001 - 损坏摘要一律拒绝
        return False


def _fingerprint(key_hash: str) -> str:
    return hashlib.sha256(str(key_hash).encode("utf-8")).hexdigest()[:16]


def new_remote_config(*, session_hours: int = DEFAULT_SESSION_HOURS,
                      key: str | None = None) -> tuple[dict, str]:
    """返回 (config, plaintext key)。明文 key 只返回给调用方，不写进 config。"""
    key = key or generate_access_key()
    key_hash = hash_access_key(key)
    cfg = {
        "schema": SCHEMA,
        "key_hash": key_hash,
        "fingerprint": _fingerprint(key_hash),
        "session_secret": secrets.token_hex(32),
        "session_hours": int(session_hours),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return cfg, key


def load_remote_config(path: Path) -> dict:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        raise RemoteAccessConfigError("远程访问配置不可读：%s" % path.name) from exc
    if not isinstance(raw, dict) or raw.get("schema") != SCHEMA:
        raise RemoteAccessConfigError("远程访问配置 schema 不对")
    key_hash = str(raw.get("key_hash") or "")
    if not key_hash.startswith("pbkdf2_sha256$"):
        raise RemoteAccessConfigError("远程访问配置缺少有效 key_hash")
    secret = str(raw.get("session_secret") or "")
    if len(secret) < 32:
        raise RemoteAccessConfigError("远程访问配置缺少有效 session_secret")
    try:
        hours = int(raw.get("session_hours") or DEFAULT_SESSION_HOURS)
    except (TypeError, ValueError):
        raise RemoteAccessConfigError("session_hours 不是整数") from None
    if hours < 1 or hours > 168:
        raise RemoteAccessConfigError("session_hours 必须在 1–168 之间")
    cfg = dict(raw)
    cfg["session_hours"] = hours
    cfg["fingerprint"] = _fingerprint(key_hash)
    return cfg


def write_remote_config(path: Path, cfg: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, p)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _is_enabled() -> bool:
    return str(os.getenv("SAFETY_REMOTE_ACCESS", "")).strip().lower() in ("1", "true", "yes", "on")


def _safe_next(raw: object) -> str:
    """仅允许站内相对路径，防开放重定向。"""
    s = str(raw or "").strip()
    if not s or len(s) > 2000:
        return "/"
    if any(ch in s for ch in ("\r", "\n", "\x00", "\\")):
        return "/"
    try:
        p = urlsplit(s)
    except Exception:  # noqa: BLE001
        return "/"
    if p.scheme or p.netloc:
        return "/"
    path = p.path or "/"
    if not path.startswith("/") or path.startswith("//"):
        return "/"
    if path == "/login":
        return "/"
    out = path
    if p.query:
        out += "?" + p.query
    return out


def _valid_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
        return True
    except ValueError:
        return False


def _client_ip(req) -> str:
    """Cloudflare Tunnel 从本机回环进来：只有这时才采用 CF-Connecting-IP。"""
    remote = (req.remote_addr or "").strip()
    if remote in ("127.0.0.1", "::1", "localhost"):
        cf = (req.headers.get("CF-Connecting-IP") or "").strip()
        if cf and _valid_ip(cf):
            return cf
        # 兼容测试/其他本地反代：X-Forwarded-For 的第一项
        xff = (req.headers.get("X-Forwarded-For") or "").split(",", 1)[0].strip()
        if xff and _valid_ip(xff):
            return xff
    return remote or "unknown"


class LoginLimiter:
    """固定窗口失败计数，进程内；上限与生产单进程一致。"""

    def __init__(self, max_fails: int = MAX_FAILS, window_s: int = WINDOW_SECONDS):
        self.max_fails = int(max_fails)
        self.window_s = int(window_s)
        self._fails: dict[str, deque] = {}
        self._locked: dict[str, float] = {}
        self._lock = threading.Lock()
        self._global_fails: deque = deque()
        self._global_locked_until = 0.0

    def check_global(self, now: float | None = None) -> tuple[bool, int]:
        now = time.time() if now is None else now
        with self._lock:
            if self._global_locked_until > now:
                return False, max(1, int(self._global_locked_until - now + 0.999))
            return True, 0

    def fail_global(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            self._global_fails.append(now)
            while self._global_fails and self._global_fails[0] < now - GLOBAL_WINDOW_SECONDS:
                self._global_fails.popleft()
            if len(self._global_fails) >= GLOBAL_MAX_FAILS:
                self._global_locked_until = now + GLOBAL_LOCK_SECONDS

    def check(self, ip: str, now: float | None = None) -> tuple[bool, int]:
        now = time.time() if now is None else now
        with self._lock:
            until = self._locked.get(ip)
            if until is not None:
                if until > now:
                    return False, max(1, int(until - now + 0.999))
                self._locked.pop(ip, None)
                self._fails.pop(ip, None)
            return True, 0

    def fail(self, ip: str, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            q = self._fails.setdefault(ip, deque())
            q.append(now)
            while q and q[0] < now - self.window_s:
                q.popleft()
            if len(q) >= self.max_fails:
                self._locked[ip] = now + self.window_s
            # 防内存无限增长
            if len(self._fails) > 5000:
                for k in list(self._fails):
                    dq = self._fails.get(k)
                    if not dq or dq[-1] < now - self.window_s:
                        self._fails.pop(k, None)

    def success(self, ip: str) -> None:
        with self._lock:
            self._fails.pop(ip, None)
            self._locked.pop(ip, None)


# ---------------------------------------------------------------------------
# Login page (self-contained; same LabScope teal/paper visual language)
# ---------------------------------------------------------------------------
_LOGIN_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, nofollow, noarchive" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'" />
<title>LabScope · 远程访问</title>
<link rel="icon" href="data:," />
<style>
:root{--blue:#008574;--blue-soft:#e6f7f3;--deep:#036b60;--ink:#0b3b3c;--muted:#5a6b70;--line:#d6e2e0;--paper:#f4fbf9;}
*{box-sizing:border-box}
html,body{min-height:100%}
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px 16px;
 font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",system-ui,-apple-system,"Segoe UI",sans-serif;
 background:radial-gradient(1200px 600px at 15% 8%,#dff7f1 0%,transparent 60%),radial-gradient(900px 500px at 95% 100%,#e8f4ef 0%,transparent 65%),#f4fbf9;color:var(--ink)}
.card{width:min(430px,100%);background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:0 24px 60px rgba(4,60,55,.12);overflow:hidden}
.top{padding:30px 26px 8px;display:flex;align-items:center;gap:12px}
.logo{width:46px;height:46px;flex:0 0 46px;border-radius:12px;background:var(--blue);display:flex;align-items:center;justify-content:center}
.logo svg{width:28px;height:28px;display:block}
.brand{font-size:21px;font-weight:800;letter-spacing:.2px;line-height:1.15}
.brand small{display:block;font-size:11.5px;font-weight:500;color:var(--muted);letter-spacing:.4px;margin-top:3px}
.body{padding:14px 26px 26px}
h1{font-size:19px;margin:0 0 6px;letter-spacing:.2px}
p.hint{font-size:13px;line-height:1.7;color:var(--muted);margin:0 0 18px}
label{display:block;font-size:12.5px;color:var(--muted);margin:0 0 6px}
.keyrow{display:flex;gap:8px}
input[type=password],input[type=text]{flex:1;min-width:0;width:100%;font:16px/1.4 ui-monospace,Consolas,"Courier New",monospace;border:1.5px solid var(--line);border-radius:10px;padding:12px 13px;color:var(--ink);background:#fff;outline:none}
input:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(0,133,116,.16)}
.toggle{border:1px solid var(--line);border-radius:10px;background:#fff;color:var(--deep);font-size:13px;font-weight:600;padding:0 13px;cursor:pointer;white-space:nowrap}
.toggle:hover{background:var(--blue-soft)}
button.go{width:100%;margin-top:14px;border:0;border-radius:10px;background:var(--blue);color:#fff;font-size:16px;font-weight:700;padding:13px 16px;cursor:pointer;letter-spacing:.2px}
button.go:hover{background:var(--deep)}
button.go:disabled{opacity:.65;cursor:default}
.msg{min-height:22px;font-size:13px;line-height:1.55;margin:12px 0 0;color:#b45309}
.msg.err{color:#b42318}
.note{margin-top:18px;padding-top:14px;border-top:1px solid var(--line);font-size:12px;line-height:1.7;color:var(--muted)}
.note b{color:var(--ink)}
.foot{font-size:11.5px;color:#8a9aa0;text-align:center;padding:0 22px 20px}
</style>
</head>
<body>
<main class="card">
  <div class="top">
    <div class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 17a3 3 0 0 0 2.7 4.2h7.4a3 3 0 0 0 2.7-4.2L14 8.2V3" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><path d="M7.4 14.4h9.2l1.4 3.1a1.3 1.3 0 0 1-1.2 1.8H7.2A1.3 1.3 0 0 1 6 17.5l1.4-3.1Z" fill="#8ce3d3"/></svg></div>
    <div class="brand">LabScope<small>实验室安全分析系统 · 远程访问</small></div>
  </div>
  <div class="body">
    <h1>输入专属密钥</h1>
    <p class="hint">这是受保护的 LabScope 远程入口。输入管理员发给你的专属密钥后，才会进入告警与复核界面。</p>
    <form id="f" autocomplete="off">
      <label for="key">专属密钥</label>
      <div class="keyrow">
        <input id="key" name="key" type="password" autocomplete="current-password" placeholder="粘贴专属密钥" required autofocus />
        <button type="button" class="toggle" id="tg" aria-label="显示密钥">显示</button>
      </div>
      <button type="submit" class="go" id="go">进入 LabScope</button>
      <div class="msg" id="m" role="alert" aria-live="assertive"></div>
    </form>
    <div class="note"><b>提醒：</b>本系统只提供辅助复核，结果须经人工判断。密钥不会出现在链接里；请勿转发给无关人员。</div>
  </div>
  <div class="foot">LabScope · 本地服务经加密隧道访问</div>
</main>
<script>
(function(){
  var NEXT = __NEXT_JSON__;
  var f=document.getElementById('f'), k=document.getElementById('key'), m=document.getElementById('m'), go=document.getElementById('go'), tg=document.getElementById('tg');
  tg.addEventListener('click', function(){ var show=k.type==='password'; k.type=show?'text':'password'; tg.textContent=show?'隐藏':'显示'; tg.setAttribute('aria-label',show?'隐藏密钥':'显示密钥'); k.focus(); });
  f.addEventListener('submit', async function(e){
    e.preventDefault();
    var val=k.value.trim();
    if(!val){ m.textContent='请先输入专属密钥。'; m.className='msg err'; k.focus(); return; }
    go.disabled=true; go.textContent='验证中…'; m.textContent=''; m.className='msg';
    try{
      var r=await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:val,next:NEXT})});
      var d=await r.json().catch(function(){return {};});
      if(r.ok && d && d.ok){ go.textContent='验证成功，正在进入…'; location.replace(d.next || NEXT || '/'); return; }
      if(r.status===429){ m.textContent=d.error || ('尝试次数过多，请稍后再试。'); m.className='msg err'; }
      else if(r.status===401){ m.textContent='专属密钥不正确，请核对后重试。'; m.className='msg err'; }
      else { m.textContent=(d && d.error) || ('登录失败（HTTP '+r.status+'）'); m.className='msg err'; }
      k.value=''; k.focus();
    }catch(err){ m.textContent='网络连接失败，请检查网络后重试。'; m.className='msg err'; }
    finally{ go.disabled=false; go.textContent='进入 LabScope'; }
  });
})();
</script>
</body>
</html>
"""


def render_login_page(next_path: str = "/") -> str:
    next_json = json.dumps(_safe_next(next_path)).replace("</", "<\\/")
    return _LOGIN_HTML.replace("__NEXT_JSON__", next_json)


# ---------------------------------------------------------------------------
# Install into Flask app
# ---------------------------------------------------------------------------
def install_remote_access(app, project_root: Path, *, config_path: Path | None = None) -> bool:
    """在 create_app 中调用。默认（未设 SAFETY_REMOTE_ACCESS=1）什么都不做。"""
    if not _is_enabled():
        return False

    # 延迟 import，避免循环依赖 / 未安装 flask 时影响局部单元测试
    from flask import Response, jsonify, make_response, redirect, request, session

    cfg_path = Path(config_path) if config_path is not None else Path(os.getenv("SAFETY_REMOTE_ACCESS_CONFIG") or (Path(project_root) / CONFIG_REL))
    cfg = load_remote_config(cfg_path)
    session_hours = int(cfg["session_hours"])

    app.config["REMOTE_ACCESS_ENABLED"] = True
    app.config["SECRET_KEY"] = str(cfg["session_secret"])
    secure_cookie = str(os.getenv("SAFETY_REMOTE_COOKIE_SECURE", "1")).strip().lower() not in ("0", "false", "no", "off")
    # __Host- 前缀强制 Secure/Path=/：只用于真实 HTTPS；本地 HTTP 单测用普通名。
    app.config["SESSION_COOKIE_NAME"] = COOKIE_NAME if secure_cookie else "labscope_remote_insecure_test"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SECURE"] = secure_cookie
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_PATH"] = "/"
    app.config["SESSION_COOKIE_DOMAIN"] = None
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=session_hours)
    app.config["REMOTE_ACCESS_LOG"] = str(Path(project_root) / "reports" / "logs" / "remote_access_r904.log")

    key_hash = str(cfg["key_hash"])
    fingerprint = str(cfg["fingerprint"])
    log_path = Path(app.config["REMOTE_ACCESS_LOG"])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    limiter = LoginLimiter()
    auth_slot = threading.Lock()  # 单进程内同一时刻只做一次 PBKDF2 校验（含限流判定的原子化）
    delay_s = float(os.getenv("SAFETY_REMOTE_LOGIN_DELAY_S", "0.6") or 0)
    audit_lock = threading.Lock()
    sessions: dict[str, dict] = {}
    sessions_lock = threading.Lock()
    public_origins = {
        o.strip().rstrip("/").lower()
        for o in (os.getenv("SAFETY_REMOTE_PUBLIC_ORIGIN") or "").split(",")
        if o.strip()
    }
    def audit(event: str, **fields) -> None:
        try:
            rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event}
            rec.update(fields)
            with audit_lock:
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:  # noqa: BLE001 - 审计失败不能伤登录
            pass

    def _sid8(sid: str) -> str:
        return hashlib.sha256(str(sid).encode("utf-8")).hexdigest()[:8]

    def _session_authed() -> bool:
        try:
            sid = str(session.get("remote_sid") or "")
            if not sid or str(session.get("remote_key_fp") or "") != fingerprint:
                return False
            now = time.time()
            with sessions_lock:
                ent = sessions.get(sid)
                if not ent:
                    session.clear()
                    return False
                if now >= float(ent.get("exp") or 0):
                    sessions.pop(sid, None)
                    session.clear()
                    return False
            return True
        except Exception:  # noqa: BLE001
            return False

    def _origin_ok() -> bool:
        """unsafe 方法必须同源：Origin 优先；缺失时看 Referer；都没有→拒绝。

        设置了 SAFETY_REMOTE_PUBLIC_ORIGIN（逗号分隔，如 https://abc.tunnelmole.net）时
        按完整 origin（scheme + host + port）精确匹配，隧道 TLS 在代理侧终止也不误判。
        未设置时（本机/测试）按 request scheme+host+port 做同源比较。
        """
        src = request.headers.get("Origin")
        if src is None:
            src = request.headers.get("Referer")
        if src is None:
            return False
        val = str(src).strip()
        if not val or val.lower() == "null":
            return False
        try:
            p = urlsplit(val)
            port = p.port
            hostname = (p.hostname or "").lower()
        except Exception:  # noqa: BLE001
            return False
        scheme = (p.scheme or "").lower()
        if scheme not in ("http", "https") or not hostname or p.username is not None or p.password is not None:
            return False
        host_for_url = "[" + hostname + "]" if ":" in hostname else hostname
        origin = scheme + "://" + host_for_url + ((":" + str(port)) if port else "")
        if public_origins:
            return origin in public_origins
        try:
            req_hostport = urlsplit("//" + (request.host or ""))
            req_host = (req_hostport.hostname or "").lower()
            req_port = req_hostport.port
        except Exception:  # noqa: BLE001
            return False
        req_scheme = (request.scheme or "").lower()
        default_port = 443 if scheme == "https" else 80
        req_default = 443 if req_scheme == "https" else 80
        if scheme != req_scheme or hostname != req_host:
            return False
        return (port or default_port) == (req_port or req_default)

    def _unauth_api():
        return jsonify({
            "ok": False,
            "error": "需要输入专属密钥后使用",
            "error_code": "remote_auth_required",
            "login_url": "/login",
        }), 401

    @app.before_request
    def remote_access_guard():
        path = request.path or "/"
        if path in ("/login", "/api/auth/login", "/api/auth/status", "/api/auth/logout", "/robots.txt", "/favicon.ico"):
            return None
        if _session_authed():
            # 会话 cookie 已经 SameSite=Lax；unsafe 方法必须同源（严格，无 Origin/Referer 即拒绝）。
            if request.method not in ("GET", "HEAD", "OPTIONS") and not _origin_ok():
                return jsonify({"ok": False, "error": "跨站写请求已拒绝",
                                "error_code": "remote_cross_origin_blocked"}), 403
            # 浏览器跨站顶层导航仍可能带 Lax cookie；/api/ 的跨站导航一律拒绝，
            # 防 GET 路由的既有副作用（events sync、alerts tick）被链接触发。
            if path.startswith("/api/") and (request.headers.get("Sec-Fetch-Site") or "").lower() == "cross-site":
                return jsonify({"ok": False, "error": "跨站 API 请求已拒绝",
                                "error_code": "remote_cross_site_blocked"}), 403
            return None
        if path.startswith("/api/"):
            return _unauth_api()
        nxt = path
        if request.query_string:
            nxt += "?" + request.query_string.decode("utf-8", "ignore")
        # 只对 GET/HEAD 尝试保留原路径
        if request.method not in ("GET", "HEAD"):
            nxt = "/"
        return redirect("/login?" + urlencode({"next": _safe_next(nxt)}), code=302)

    @app.after_request
    def remote_security_headers(resp):
        try:
            resp.headers.setdefault("X-Content-Type-Options", "nosniff")
            resp.headers.setdefault("X-Frame-Options", "DENY")
            resp.headers.setdefault("Referrer-Policy", "same-origin")
            resp.headers.setdefault("X-Robots-Tag", "noindex, nofollow, noarchive")
            resp.headers.setdefault("Strict-Transport-Security", "max-age=86400")
            if request.path not in ("/robots.txt", "/favicon.ico"):
                resp.headers["Cache-Control"] = "no-store"
        except Exception:  # noqa: BLE001
            pass
        return resp

    @app.get("/robots.txt")
    def remote_robots():
        return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")

    @app.get("/favicon.ico")
    def remote_favicon():
        return Response(status=204)

    @app.get("/login")
    def remote_login_page():
        next_path = _safe_next(request.args.get("next") or "/")
        if _session_authed():
            return redirect(next_path, code=302)
        resp = make_response(render_login_page(next_path))
        resp.headers["Content-Type"] = "text/html; charset=utf-8"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.post("/api/auth/login")
    def remote_login_submit():
        if not _origin_ok():
            return jsonify({"ok": False, "error": "跨站登录请求已拒绝",
                            "error_code": "remote_cross_origin_blocked"}), 403
        # 最多只读 16 KB+1 字节，防 chunked/缺 Content-Length 绕过（不再依赖 get_json 整包读入）。
        try:
            raw = request.stream.read(16385) or b""
        except Exception:  # noqa: BLE001
            raw = b""
        if len(raw) > 16384:
            return jsonify({"ok": False, "error": "请求体过大", "error_code": "too_large"}), 413
        try:
            parsed = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:  # noqa: BLE001
            parsed = {}
        body = parsed if isinstance(parsed, dict) else {}
        raw_key = body.get("key") if isinstance(body, dict) else ""
        if not isinstance(raw_key, str):
            raw_key = ""
        next_path = _safe_next(body.get("next") if isinstance(body, dict) else "/")
        # 并发闸门：上个请求还在 PBKDF2/失败延迟时，新请求立即 429，不分配更多线程做昂贵校验。
        if not auth_slot.acquire(blocking=False):
            resp = jsonify({"ok": False, "error": "登录验证正忙，请稍后再试。",
                            "error_code": "login_busy"})
            resp.headers["Retry-After"] = "1"
            return resp, 429
        try:
            ip = _client_ip(request)
            allowed, retry_after = limiter.check(ip)
            g_allowed, g_retry = limiter.check_global()
            if not allowed or not g_allowed:
                retry_after = max(retry_after, g_retry)
                resp = jsonify({
                    "ok": False,
                    "error": "尝试次数过多，请约 %d 分钟后再试。" % max(1, (retry_after + 59) // 60),
                    "error_code": "too_many_attempts",
                    "retry_after_seconds": int(retry_after),
                })
                if retry_after:
                    resp.headers["Retry-After"] = str(int(retry_after))
                return resp, 429
            if verify_access_key(raw_key, key_hash):
                limiter.success(ip)
                old_sid = str(session.get("remote_sid") or "")
                if old_sid:
                    with sessions_lock:
                        sessions.pop(old_sid, None)
                session.clear()
                sid = secrets.token_urlsafe(24)
                now = time.time()
                # 顺手清掉已过期或超过 12h 的陈旧条目
                with sessions_lock:
                    for k in list(sessions):
                        s = sessions.get(k) or {}
                        if now >= float(s.get("exp") or 0):
                            sessions.pop(k, None)
                    sessions[sid] = {"iat": now, "exp": now + session_hours * 3600}
                session["remote_sid"] = sid
                session["remote_key_fp"] = fingerprint
                session["remote_auth_at"] = now
                session.permanent = True
                session.modified = True
                audit("login_success", ip=ip, sid8=_sid8(sid),
                      ua=str(request.headers.get("User-Agent") or "")[:180])
                return jsonify({"ok": True, "next": next_path})
            limiter.fail(ip)
            limiter.fail_global()
            audit("login_failed", ip=ip, ua=str(request.headers.get("User-Agent") or "")[:180])
            if delay_s > 0:
                time.sleep(delay_s)
            return jsonify({"ok": False, "error": "专属密钥不正确。", "error_code": "invalid_key"}), 401
        finally:
            auth_slot.release()

    @app.post("/api/auth/logout")
    def remote_logout():
        if not _origin_ok():
            return jsonify({"ok": False, "error": "跨站写请求已拒绝",
                            "error_code": "remote_cross_origin_blocked"}), 403
        sid = str(session.get("remote_sid") or "")
        if sid:
            with sessions_lock:
                sessions.pop(sid, None)
        session.clear()
        session.modified = True
        audit("logout", ip=_client_ip(request), sid8=_sid8(sid) if sid else "")
        return jsonify({"ok": True})

    @app.get("/api/auth/status")
    def remote_auth_status():
        authed = _session_authed()
        left = 0
        if authed:
            with sessions_lock:
                ent = sessions.get(str(session.get("remote_sid") or "")) or {}
            now = time.time()
            left = max(0, int(float(ent.get("exp") or now) - now))
        return jsonify({"ok": True, "enabled": True, "authenticated": bool(authed),
                        "expires_in_seconds": left, "session_hours": session_hours})

    audit("service_ready", session_hours=session_hours)
    return True

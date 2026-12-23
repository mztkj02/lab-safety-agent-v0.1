# -*- coding: utf-8 -*-
"""r905：LabScope 本机界面里的「远程访问」自主开关。

只在本地回环（Host=127.0.0.1/localhost）的管理页/API 可操作；远端登录用户即使有
会话也不能通过隧道启用/关闭/轮换（Host 是隧道域名 → 403）。

开关做的事：
  enable  : 起 127.0.0.1:8011 的 r904 门禁实例 → 起 tunnelmole → 拿到 https URL →
            用该 URL 的域名重启门禁实例（ALLOWED_HOSTS + PUBLIC_ORIGIN）→ 公网验活。
  disable : 杀掉门禁实例与 tunnelmole 进程（旧链接立即不可达）。
  rotate  : 生成全新 key/session_secret，覆写 configs/remote_access_r904.json；若在运行中
            就重启门禁实例（旧会话/旧 key 立即失效），并把新 key 一次性返回给页面。

默认 close。8011 子进程在账号模式下用 SAFETY_ACCOUNTS_R906=1 启动（同一 accounts 库，
登录后即可访问）；本地 8000 页面也受 accounts 门禁保护（只监听回环）。
"""
from __future__ import annotations

import atexit
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

from flask import Response, jsonify, request  # 模块级引用，避免嵌套路由闭包捕获 LocalProxy
from urllib.request import ProxyHandler, build_opener

import remote_access_r904 as ra

DEFAULT_PORT = 8011
DEFAULT_CHANNEL = "tunnelmole"
CHANNEL_ORDER = ("tunnelmole", "localhostrun", "cloudflare")
CHANNEL_SETTINGS_NAME = "remote_access_r905_settings.json"
CHANNEL_SETTINGS_ENV = "SAFETY_REMOTE_CHANNEL_CONFIG"
TUNNEL_RE = re.compile(r"https://([a-z0-9][a-z0-9.-]*\.tunnelmole\.net)")
LOCALHOSTRUN_RE = re.compile(r"https://([a-z0-9][a-z0-9-]*\.(?:app\.)?lhr\.life)\b", re.I)
CLOUDFLARE_RE = re.compile(r"https://([a-z0-9-]+\.trycloudflare\.com)\b", re.I)
_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_TUNNEL_TIMEOUT = 30.0
_CREATE_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

CHANNEL_SPECS = {
    "tunnelmole": {
        "label": "Tunnelmole（当前默认）",
        "description": "地址含服务器公网 IP；本机当前正在用",
        "tags": ["默认"],
    },
    "localhostrun": {
        "label": "localhost.run",
        "description": "免费随机域名，不含IP；免费域名可能轮换、共享带宽较慢",
        "tags": ["不含IP"],
    },
    "cloudflare": {
        "label": "Cloudflare Quick Tunnel",
        "description": "不含IP；当前机器实测常被 Cloudflare 429 限流，可能启动失败",
        "tags": ["不含IP", "可能限流"],
    },
}


class RemoteControlError(RuntimeError):
    pass


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "")


def parse_tunnel_host(channel: str, text: str) -> str | None:
    """从子进程 stdout（可能带 ANSI / 429 噪声）提取公网 host；找不到返回 None。"""
    text = _strip_ansi(text)
    cid = str(channel or "").strip().lower()
    if cid == "tunnelmole":
        low = text.lower()
        if not ("localhost" in low or "→" in text or "⟶" in text or "url" in low):
            return None
        for m in TUNNEL_RE.finditer(text):
            host = m.group(1).lower().rstrip(".")
            if host.split(".")[0] in ("dashboard", "docs", "www", "api"):
                continue
            return host
        return None
    if cid == "localhostrun":
        m = LOCALHOSTRUN_RE.search(text)
        return m.group(1).lower().rstrip(".") if m else None
    if cid == "cloudflare":
        for m in CLOUDFLARE_RE.finditer(text):
            host = m.group(1).lower().rstrip(".")
            if host.split(".")[0] in ("api", "www", "developers", "dash", "blog", "community"):
                continue
            return host
        return None
    return None


def _ssh_exe() -> str | None:
    cand = Path(r"C:\Windows\System32\OpenSSH\ssh.exe")
    if cand.is_file():
        return str(cand)
    return shutil.which("ssh")


def _cloudflared_exe(root: Path) -> str | None:
    override = os.getenv("LABSCOPE_CLOUDFLARED")
    if override:
        p = Path(override)
        return str(p) if p.is_file() else None
    cands = [Path(r"D:\XHHinfo\tools\valoboard\bin\cloudflared.exe")]
    root = Path(root)
    for parent in (root, *root.parents):
        cands.append(parent / "tools" / "valoboard" / "bin" / "cloudflared.exe")
    for cand in cands:
        if cand.is_file():
            return str(cand)
    return None


def _channel_available(root: Path, channel: str) -> tuple[bool, str | None]:
    if channel == "tunnelmole":
        node, pnpm = _node_and_pnpm(Path(root))
        if not pnpm or not Path(pnpm).is_file():
            return False, "找不到 bundled pnpm"
        if not (Path(node).is_file() or shutil.which(node)):
            return False, "找不到 node 运行时"
        return True, None
    if channel == "localhostrun":
        return (True, None) if _ssh_exe() else (False, "找不到系统 ssh（OpenSSH）")
    if channel == "cloudflare":
        return (True, None) if _cloudflared_exe(Path(root)) else (False, "找不到 cloudflared 可执行文件")
    return False, "未知通道"


def list_channels(root: Path) -> list[dict]:
    out = []
    for cid in CHANNEL_ORDER:
        spec = CHANNEL_SPECS[cid]
        available, note = _channel_available(Path(root), cid)
        item = {
            "id": cid, "label": spec["label"], "description": spec["description"],
            "tags": list(spec["tags"]), "default": cid == DEFAULT_CHANNEL,
            "available": available,
        }
        if note:
            item["note"] = note
        out.append(item)
    return out


def _node_and_pnpm(root: Path) -> tuple[str, str]:
    node = os.getenv("LABSCOPE_NODE_EXE") or ""
    if not node:
        cand = Path(r"C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe")
        node = str(cand) if cand.is_file() else ("node")
    pnpm = os.getenv("LABSCOPE_PNPM_CJS") or ""
    if not pnpm:
        cand = Path(r"C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\pnpm\bin\pnpm.cjs")
        pnpm = str(cand) if cand.is_file() else ""
    return node, pnpm


def _http_status(port: int, path: str, timeout: float = 2.0) -> int | None:
    c = None
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
        c.request("GET", path, headers={"Host": "127.0.0.1:%d" % port})
        r = c.getresponse()
        r.read(200)
        return r.status
    except Exception:  # noqa: BLE001
        return None
    finally:
        try:
            if c:
                c.close()
        except Exception:  # noqa: BLE001
            pass


def _port_open(port: int) -> bool:
    return _http_status(port, "/api/auth/status", timeout=0.7) is not None


def _stop_pid_tree(pid: int | None) -> None:
    if not pid:
        return
    try:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                       timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:  # noqa: BLE001
        pass


class RemoteAccessController:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.port = int(os.getenv("LABSCOPE_REMOTE_PORT", str(DEFAULT_PORT)))
        self.cfg_path = self.root / "configs" / "remote_access_r904.json"
        self.log_dir = self.root / "reports" / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._server_pid: int | None = None
        self._tunnel_pid: int | None = None
        self._host: str | None = None
        self._url: str | None = None
        self._started_at: str | None = None
        self._last_error: str | None = None
        self._active_channel: str | None = None
        self._selected_channel, self._channel_config_error = self._read_channel_setting()

    # --------------------------------------------------------------- channel settings
    def _channel_settings_path(self) -> Path:
        override = os.getenv(CHANNEL_SETTINGS_ENV)
        if override:
            p = Path(override).expanduser()
            return p if p.is_absolute() else self.root / p
        return self.root / "configs" / CHANNEL_SETTINGS_NAME

    def _read_channel_setting(self) -> tuple[str, str | None]:
        path = self._channel_settings_path()
        if not path.is_file():
            return DEFAULT_CHANNEL, None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            cid = data.get("channel") if isinstance(data, dict) else None
            cid = cid.strip().lower() if isinstance(cid, str) else ""
            if cid in CHANNEL_SPECS:
                return cid, None
            return DEFAULT_CHANNEL, "通道配置无效，已回退默认通道 tunnelmole"
        except Exception as exc:  # noqa: BLE001
            return DEFAULT_CHANNEL, "通道配置损坏，已回退默认通道 tunnelmole（%s）" % type(exc).__name__

    def _write_channel_setting(self, channel: str) -> None:
        path = self._channel_settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".%d.tmp" % os.getpid())
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"channel": channel}, fh, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, path)
        except Exception as exc:  # noqa: BLE001
            try:
                tmp.unlink(missing_ok=True)
            except Exception:  # noqa: BLE001
                pass
            raise RemoteControlError("保存通道设置失败：%s" % type(exc).__name__) from exc

    @property
    def selected_channel(self) -> str:
        return self._selected_channel

    def current_channel(self) -> str:
        with self._lock:
            if self._running() and self._active_channel in CHANNEL_SPECS:
                return self._active_channel
            return self._selected_channel

    def set_channel(self, channel: str) -> dict:
        cid = str(channel or "").strip().lower()
        if cid not in CHANNEL_SPECS:
            raise RemoteControlError("不支持的远程访问通道：%s（可选：%s）" % (
                str(channel)[:40], " / ".join(CHANNEL_ORDER)))
        with self._lock:
            running = self._running()
            self._write_channel_setting(cid)
            self._selected_channel = cid
            self._channel_config_error = None
            out = self.status()
            out.update({
                "ok": True, "requires_restart": running,
                "message": ("已保存，下次开启生效（当前运行中的通道不变）。" if running
                            else "已保存，下次开启生效。"),
            })
            return out

    # --------------------------------------------------------------- state
    def _server_alive(self) -> bool:
        if not self._server_pid:
            return False
        return _http_status(self.port, "/api/auth/status", timeout=0.8) == 200

    def _running(self) -> bool:
        return bool(self._server_alive() and self._url)

    def status(self) -> dict:
        with self._lock:
            running = self._running()
            try:
                hours = int(ra.load_remote_config(self.cfg_path).get("session_hours") or 12) if self.cfg_path.is_file() else None
            except Exception:  # noqa: BLE001
                hours = None
            return {
                "ok": True, "running": running, "link": self._url if running else None,
                "host": self._host if running else None,
                "started_at": self._started_at if running else None,
                "config_exists": self.cfg_path.is_file(),
                "session_hours": hours, "port": self.port,
                "last_error": self._last_error,
                "materials_url": "/materials/index.html",
                "channel": (self._active_channel if running and self._active_channel in CHANNEL_SPECS
                            else self._selected_channel),
                "selected_channel": self._selected_channel,
                "channels": list_channels(self.root),
                "channel_config_error": self._channel_config_error,
            }

    # --------------------------------------------------------------- processes
    def _server_env(self, host: str | None) -> dict:
        env = os.environ.copy()
        # r906 起：8011 子实例用多账号账密登录，不再走 r904 单密钥门禁。
        env.pop("SAFETY_REMOTE_ACCESS", None)
        env.pop("SAFETY_REMOTE_ACCESS_CONFIG", None)
        env["SAFETY_ACCOUNTS_R906"] = "1"
        # 8011 子实例不再注册 /remote-access 管理与开关 API（Host 可被隧道透传伪造）。
        env["SAFETY_REMOTE_TUNNEL_CHILD"] = "1"
        env["SAFETY_ACCOUNTS_COOKIE_SECURE"] = "1"  # 8011 只经 HTTPS 隧道访问
        # accounts_r906._client_ip 按通道决定是否信任/信任哪些代理 IP 头
        # （tunnelmole→X-Real-IP/末位XFF；cloudflare→CF-Connecting-IP；localhostrun→不信）。
        env["SAFETY_REMOTE_PROXY_CHANNEL"] = self.selected_channel
        allowed = "127.0.0.1,localhost"
        if host:
            allowed += "," + host
            env["SAFETY_REMOTE_PUBLIC_ORIGIN"] = "https://" + host
        else:
            env.pop("SAFETY_REMOTE_PUBLIC_ORIGIN", None)
        env["SAFETY_ALLOWED_HOSTS"] = allowed
        return env

    def _start_server(self, host: str | None) -> None:
        if _port_open(self.port):
            raise RemoteControlError("端口 %d 已被占用，请先关闭旧的远程访问实例。" % self.port)
        logfile = self.log_dir / "remote_access_r905_server.log"
        logfile.parent.mkdir(parents=True, exist_ok=True)
        fh = open(logfile, "ab")
        try:
            p = subprocess.Popen(
                [sys.executable, "-u", str(self.root / "src" / "main.py"), "serve", "--port", str(self.port)],
                cwd=str(self.root), env=self._server_env(host), stdout=fh, stderr=subprocess.STDOUT,
                creationflags=_CREATE_FLAGS,
            )
        finally:
            fh.close()
        self._server_pid = p.pid
        deadline = time.time() + 25
        while time.time() < deadline:
            if p.poll() is not None:
                self._server_pid = None
                raise RemoteControlError("远程门禁实例启动失败（退出码 %s）" % p.returncode)
            if _http_status(self.port, "/api/auth/status", timeout=1) == 200:
                return
            time.sleep(0.25)
        self._stop_server()
        raise RemoteControlError("远程门禁实例启动超时")

    def _stop_server(self) -> None:
        pid = self._server_pid
        self._server_pid = None
        if not pid:
            return  # 没启动过就不碰端口（也避免 atexit 等待正在运行的 8011 直到超时）
        _stop_pid_tree(pid)
        # 等端口释放，避免紧接着重启时仍被旧进程占用
        for _ in range(40):
            if not _port_open(self.port):
                break
            time.sleep(0.15)

    def _start_tunnel(self, channel: str | None = None) -> str:
        cid = str(channel or self.selected_channel or DEFAULT_CHANNEL).strip().lower()
        if cid not in CHANNEL_SPECS:
            raise RemoteControlError("不支持的远程访问通道：%s" % channel)
        logname = "remote_access_r905_tunnel_%s.log" % cid
        logfile = self.log_dir / logname
        logfile.parent.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        if cid == "tunnelmole":
            node, pnpm = _node_and_pnpm(self.root)
            if not pnpm or not Path(pnpm).exists():
                raise RemoteControlError(
                    "tunnelmole 通道无法启动：找不到 bundled pnpm（见 reports/logs/%s）" % logname)
            env["PATH"] = str(Path(node).parent) + os.pathsep + env.get("PATH", "")
            cmd = [node, pnpm, "dlx", "tunnelmole", str(self.port)]
        elif cid == "localhostrun":
            ssh = _ssh_exe()
            if not ssh:
                raise RemoteControlError(
                    "localhostrun 通道无法启动：找不到系统 ssh（见 reports/logs/%s）" % logname)
            known = self.root / "tmp" / "known_hosts_r905_lhr"
            known.parent.mkdir(parents=True, exist_ok=True)
            cmd = [
                ssh, "-T",
                "-o", "BatchMode=yes",
                "-o", "StrictHostKeyChecking=accept-new",
                "-o", "UserKnownHostsFile=%s" % known,
                "-o", "ServerAliveInterval=30",
                "-o", "ExitOnForwardFailure=yes",
                "-o", "ConnectTimeout=20",
                "-R", "80:127.0.0.1:%d" % self.port,
                "nokey@localhost.run",
            ]
        else:
            exe = _cloudflared_exe(self.root)
            if not exe:
                raise RemoteControlError(
                    "cloudflare 通道无法启动：找不到 cloudflared（见 reports/logs/%s）" % logname)
            cmd = [exe, "tunnel", "--url", "http://127.0.0.1:%d" % self.port, "--no-autoupdate"]
        try:
            p = subprocess.Popen(
                cmd, cwd=str(self.root), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                creationflags=_CREATE_FLAGS,
            )
        except Exception as exc:  # noqa: BLE001
            raise RemoteControlError(
                "%s 通道启动失败：%s（见 reports/logs/%s）" % (cid, type(exc).__name__, logname)) from exc
        self._tunnel_pid = p.pid
        state: dict = {}
        done = threading.Event()

        def reader():
            try:
                with open(logfile, "ab") as fh:
                    for raw in iter(p.stdout.readline, b""):
                        fh.write(raw)
                        fh.flush()
                        if "host" not in state:
                            got = parse_tunnel_host(cid, raw.decode("utf-8", "replace"))
                            if got:
                                state["host"] = got
                                state["url"] = "https://" + got + "/"
                                done.set()
            except Exception:  # noqa: BLE001
                pass
            finally:
                state["eof"] = True
                done.set()

        threading.Thread(target=reader, daemon=True, name="r905-tunnel-reader-%s" % cid).start()
        deadline = time.time() + _TUNNEL_TIMEOUT
        while time.time() < deadline:
            if state.get("host"):
                self._host = state["host"]
                self._url = state["url"]
                return state["host"]
            if p.poll() is not None:
                break
            if state.get("eof"):
                break
            done.wait(0.2)
        self._stop_tunnel()
        raise RemoteControlError(
            "%s 通道启动失败或超时（见 reports/logs/%s）" % (cid, logname))

    def _stop_tunnel(self) -> None:
        _stop_pid_tree(self._tunnel_pid)
        self._tunnel_pid = None

    def _verify_public(self, host: str) -> None:
        opener = build_opener(ProxyHandler({}))
        login_url = "https://" + host + "/login"
        last = None
        for _ in range(20):
            try:
                with opener.open(login_url, timeout=10) as r:
                    if r.status == 200:
                        break
                last = "status %s" % getattr(r, "status", "?")
            except Exception as exc:  # noqa: BLE001
                last = type(exc).__name__
            time.sleep(0.75)
        else:
            raise RemoteControlError("公网登录页验活失败：%s" % last)
        try:
            opener.open("https://" + host + "/api/status", timeout=10)
            raise RemoteControlError("未登录的 /api/status 竟然返回 200，拒绝启用")
        except HTTPError as exc:
            if exc.code != 401:
                raise RemoteControlError("未登录 API 返回 %s（应为 401）" % exc.code)

    def _stop_all(self) -> None:
        self._stop_tunnel()
        self._stop_server()
        self._host = None
        self._url = None
        self._started_at = None
        self._active_channel = None

    # --------------------------------------------------------------- actions
    def enable(self) -> dict:
        with self._lock:
            if self._running():
                return {"ok": True, "already": True, "link": self._url, "key": None,
                        "message": "远程访问已在运行。"}
            self._last_error = None
            if _port_open(self.port):
                raise RemoteControlError("端口 %d 被占用：请先在原界面关闭旧的远程访问实例。" % self.port)
            new_key = None
            if not self.cfg_path.is_file():
                cfg, new_key = ra.new_remote_config()
                ra.write_remote_config(self.cfg_path, cfg)
            # 校验配置（损坏时拒绝启用，而不是裸奔）
            ra.load_remote_config(self.cfg_path)
            try:
                self._start_server(None)       # 先把门禁实例起在回环上
                channel = self.selected_channel
                host = self._start_tunnel(channel)  # 按选中的预设拿本次随机 https 域名
                self._stop_server()
                self._start_server(host)        # 带 ALLOWED_HOSTS + PUBLIC_ORIGIN 重启
                self._verify_public(host)       # 未登录登录页 200 / api 401 才返回成功
                self._active_channel = channel
                self._started_at = time.strftime("%Y-%m-%d %H:%M:%S")
                return {"ok": True, "already": False, "link": self._url, "key": new_key,
                        "channel": channel, "selected_channel": self._selected_channel,
                        "message": "已开启远程访问。" + ("新密钥只显示这一次。" if new_key else "沿用已有密钥。")}
            except Exception as exc:  # noqa: BLE001
                self._stop_all()
                self._last_error = str(exc)[:400]
                if isinstance(exc, RemoteControlError):
                    raise
                raise RemoteControlError("开启失败：%s" % type(exc).__name__) from exc

    def disable(self) -> dict:
        with self._lock:
            self._stop_all()
            self._last_error = None
            return {"ok": True, "running": False, "message": "已关闭远程访问；旧链接不再可达。"}

    def rotate(self) -> dict:
        with self._lock:
            running = self._running()
            old_hours = ra.DEFAULT_SESSION_HOURS
            try:
                old_hours = int(ra.load_remote_config(self.cfg_path).get("session_hours") or old_hours)
            except Exception:  # noqa: BLE001
                pass
            cfg, new_key = ra.new_remote_config(session_hours=old_hours)
            ra.write_remote_config(self.cfg_path, cfg)
            self._last_error = None
            if running:
                host = self._host
                self._stop_server()
                try:
                    self._start_server(host)
                except Exception as exc:  # noqa: BLE001
                    self._last_error = str(exc)[:400]
                    raise RemoteControlError("新密钥已写入，但重启门禁实例失败；请点关闭后重新开启。") from exc
            return {"ok": True, "running": self._running(), "link": self._url if running else None,
                    "key": new_key, "message": "密钥已重置；旧密钥/旧会话已失效。新密钥只显示这一次。"}


_CONTROL_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" /><meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, nofollow" /><title>LabScope · 远程访问设置</title>
<style>
:root{--teal:#008574;--deep:#036b60;--ink:#0b3b3c;--muted:#5a6b70;--line:#d6e2e0;--soft:#e6f7f3;--danger:#b42318}
*{box-sizing:border-box}body{margin:0;min-height:100vh;padding:24px 15px;color:var(--ink);font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif;background:radial-gradient(1100px 560px at 12% 4%,#dff7f1 0,transparent 60%),#f4fbf9}
.wrap{width:min(540px,100%);margin:0 auto}.head{display:flex;align-items:center;gap:12px;margin:0 0 16px}.logo{width:42px;height:42px;border-radius:11px;background:var(--teal);display:flex;align-items:center;justify-content:center}.logo svg{width:26px;height:26px}
.brand{font-size:20px;font-weight:800}.brand small{display:block;font-size:11px;color:var(--muted);font-weight:500;margin-top:2px}
.card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px;box-shadow:0 16px 38px rgba(4,60,55,.08);margin-bottom:14px}
h1{font-size:19px;margin:0 0 5px}p{font-size:13px;line-height:1.7;color:var(--muted);margin:0 0 14px}
.state{display:inline-block;border-radius:99px;padding:5px 11px;font-size:12px;font-weight:700;background:var(--soft);color:var(--deep);margin-bottom:13px}.state.off{background:#eef2f3;color:#5a6b70}.state.busy{background:#fff1d6;color:#8a4b00}
button{font:inherit;border:0;border-radius:9px;padding:11px 15px;cursor:pointer;font-size:14px;font-weight:700;margin:0 6px 8px 0;background:var(--teal);color:#fff}button.ghost{background:#fff;color:var(--deep);border:1px solid var(--line)}button.danger{background:#fff;color:var(--danger);border:1px solid #efc8c4}button:disabled{opacity:.55;cursor:wait}
.field{margin:12px 0 4px;background:var(--soft);border:1px solid #cfeae4;border-radius:11px;padding:12px}.field label{display:block;font-size:11.5px;color:var(--muted);margin-bottom:5px}.field code,.keybox{font-family:Consolas,ui-monospace,monospace;font-size:13px;word-break:break-all;color:var(--ink)}.row{display:flex;gap:7px;align-items:center}.row input{flex:1;min-width:0;border:1px solid var(--line);border-radius:8px;padding:9px 10px;font:13px/1.4 Consolas,monospace;background:#fff;color:var(--ink)}.row button{margin:0;padding:8px 11px;font-size:12px;white-space:nowrap}
.msg{min-height:22px;font-size:13px;line-height:1.65;margin:8px 0 0;color:var(--deep);word-break:break-word}.msg.err{color:var(--danger)}.msg.warn{color:#8a4b00}
.warnbox{background:#fff8e9;border:1px solid #f0dfb9;border-radius:11px;padding:11px 13px;font-size:12px;line-height:1.7;color:#705222;margin-top:13px}
a.back{display:inline-block;margin-top:4px;color:var(--teal);font-weight:700;font-size:13px;text-decoration:none}
h2{font-size:15px;margin:0 0 5px}
.channels{display:grid;gap:9px;margin:12px 0}
.chan{display:flex;align-items:flex-start;gap:10px;border:1px solid var(--line);border-radius:11px;padding:11px 12px;cursor:pointer;background:#fff}
.chan:hover{border-color:#9fd9cf}.chan.on{border-color:var(--teal);background:var(--soft);box-shadow:0 0 0 1px var(--teal)}.chan.off{opacity:.6;cursor:not-allowed}
.chan input{width:18px;height:18px;margin:2px 0 0;flex:0 0 auto;accent-color:var(--teal)}
.chan-body{display:block;min-width:0}.chan-label{display:block;font-size:14px;font-weight:700;color:var(--ink);line-height:1.45;word-break:break-word}
.chan-desc{display:block;font-size:12px;line-height:1.6;color:var(--muted);margin-top:3px}
.chan-note{display:block;font-size:11.5px;line-height:1.5;color:#8a4b00;margin-top:3px}
.tags{display:inline-flex;gap:4px;flex-wrap:wrap;margin-left:5px;vertical-align:2px}
.tag{display:inline-block;border-radius:99px;padding:1px 7px;font-size:10.5px;font-weight:700;background:#e6f7f3;color:var(--deep);white-space:nowrap}
.selectedline{font-size:12.5px;color:var(--deep);line-height:1.6;margin:4px 0 9px;word-break:break-word}
@media(max-width:520px){body{padding:16px 10px}.card{padding:16px;border-radius:14px}.brand{font-size:18px}#btnOn,#btnRotate,#btnOff,#btnSaveChannel{display:block;width:100%;margin:0 0 8px}}
</style></head>
<body><main class="wrap">
<div class="head"><div class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 17a3 3 0 0 0 2.7 4.2h7.4a3 3 0 0 0 2.7-4.2L14 8.2V3" stroke="#fff" stroke-width="1.7" stroke-linecap="round"/><path d="M7.4 14.4h9.2l1.4 3.1a1.3 1.3 0 0 1-1.2 1.8H7.2A1.3 1.3 0 0 1 6 17.5l1.4-3.1Z" fill="#8ce3d3"/></svg></div><div class="brand">LabScope<small>远程访问设置 · 仅本机管理</small></div></div>
<section class="card">
  <div id="state" class="state off">读取状态…</div>
  <h1>远程访问设置</h1>
  <p>远程访问开关：开启后，LabScope 会生成一个 HTTPS 链接和一把专属密钥。别人打开链接先看到 LabScope 解锁页，输密钥后才能进入现有完整界面。关闭后旧链接立即不可达。</p>
  <div><button id="btnOn" type="button">开启远程访问</button><button id="btnRotate" type="button" class="ghost">重置密钥</button><button id="btnOff" type="button" class="danger">关闭远程访问</button></div>
  <div id="msg" class="msg" role="status" aria-live="polite"></div>
  <div id="linkBox" class="field" hidden><label>远程访问链接</label><div class="row"><input id="linkInput" readonly /><button id="btnCopyLink" type="button" class="ghost">复制</button></div></div>
  <div id="keyBox" class="field" hidden><label>新密钥（只显示这一次，请立刻复制保存，勿公开转发）</label><div class="row"><input id="keyInput" readonly /><button id="btnCopyKey" type="button" class="ghost">复制</button></div></div>
  <div class="warnbox">仅当前电脑（127.0.0.1 / localhost）可打开此管理页。手机通过公网链接不能管理开关。开启后这把密钥=全部界面权限，请只发给要用的同学。</div>
  <div style="margin-top:14px"><a class="back" href="/">← 返回 LabScope</a>　<a class="back" href="/materials/index.html" target="_blank" rel="noopener">汇报材料 →</a></div>
</section>
<section class="card" aria-labelledby="channelTitle">
  <h2 id="channelTitle">公网通道预设</h2>
  <p>选择下次开启远程访问时使用的公网通道。保存选择不会中断正在运行的隧道，下次开启才生效。</p>
  <div id="channels" class="channels" role="radiogroup" aria-label="公网通道预设"></div>
  <noscript><p>公网通道预设：默认 Tunnelmole（当前默认）；不含IP：localhost.run；不含IP、可能限流：Cloudflare Quick Tunnel。请启用 JavaScript 选择并保存。</p></noscript>
  <div id="selectedLine" class="selectedline"></div>
  <button id="btnSaveChannel" type="button">保存通道</button>
  <div id="chanMsg" class="msg" role="status" aria-live="polite"></div>
</section>
</main>
<script>
(function(){
const el=id=>document.getElementById(id); let busy=false, latest=null, pickedChannel=null, chanSig='';
function msg(text,kind){el('msg').textContent=text||'';el('msg').className='msg'+(kind?' '+kind:'');}
function chanMsg(text,kind){el('chanMsg').textContent=text||'';el('chanMsg').className='msg'+(kind?' '+kind:'');}
function renderChannels(d){
const box=el('channels'), list=(d&&Array.isArray(d.channels))?d.channels:[], sig=JSON.stringify(list);
if(sig!==chanSig){chanSig=sig;box.textContent='';
for(const c of list){
const lab=document.createElement('label');lab.className='chan';
const input=document.createElement('input');input.type='radio';input.name='r905channel';input.value=String(c.id||'');
input.addEventListener('change',()=>{if(input.checked){pickedChannel=input.value;chanMsg('','');renderChannels(latest);}});
const body=document.createElement('span');body.className='chan-body';
const top=document.createElement('span');top.className='chan-label';
const nm=document.createElement('span');nm.textContent=String(c.label||c.id||'');top.appendChild(nm);
const tags=document.createElement('span');tags.className='tags';
for(const t of (c.tags||[])){const tg=document.createElement('span');tg.className='tag';tg.textContent=String(t);tags.appendChild(tg);}
top.appendChild(tags);body.appendChild(top);
const desc=document.createElement('span');desc.className='chan-desc';desc.textContent=String(c.description||'');body.appendChild(desc);
if(c.note){const note=document.createElement('span');note.className='chan-note';note.textContent='不可用：'+String(c.note);body.appendChild(note);}
lab.appendChild(input);lab.appendChild(body);box.appendChild(lab);
}}
const sel=pickedChannel||(d&&d.selected_channel)||'';
for(const inp of box.querySelectorAll('input[name="r905channel"]')){
inp.checked=inp.value===sel;
const c=list.find(x=>x.id===inp.value);
inp.disabled=!!busy||!c||c.available===false;
const lab=inp.closest('label');if(lab)lab.className='chan'+(inp.checked?' on':'')+(inp.disabled?' off':'');
}
let selLabel=sel;for(const c of list){if(c.id===sel)selLabel=c.label||c.id;}
let line='当前选中（下次开启生效）：'+selLabel;
if(d&&d.running&&d.channel&&d.channel!==sel){let runLabel=d.channel;for(const c of list){if(c.id===d.channel)runLabel=c.label||c.id;}line+='；当前运行中：'+runLabel;}
el('selectedLine').textContent=line;
el('btnSaveChannel').disabled=!!busy||!d||!list.length;
el('btnSaveChannel').textContent=busy?'保存中…':'保存通道';
if(d&&d.channel_config_error&&!el('chanMsg').textContent&&!busy){el('chanMsg').textContent=d.channel_config_error;el('chanMsg').className='msg warn';}
}
function render(d){latest=d;let st=el('state');if(busy){st.textContent='处理中…';st.className='state busy';}else if(d&&d.running){st.textContent='已开启';st.className='state';}else{st.textContent='已关闭';st.className='state off';}
const lb=el('linkBox');if(d&&d.running&&d.link){el('linkInput').value=d.link;lb.hidden=false;}else if(d){lb.hidden=true;}
for(const id of ['btnOn','btnRotate','btnOff']) el(id).disabled=!!busy||!d; el('btnOn').textContent=busy?'处理中…':(d&&d.running?'已开启':'开启远程访问');
renderChannels(d);}
function csrf(){let m=document.cookie.match(/(?:^|;\s*)labscope_csrf=([^;]+)/);return m?decodeURIComponent(m[1]):'';}
async function get(){try{let r=await fetch('/api/remote-access/status',{cache:'no-store'});render(await r.json());}catch(e){msg('读取状态失败：'+e.message,'err');}}
async function call(action){if(busy)return;busy=true;render(latest);msg(action==='enable'?'正在启动门禁与隧道，约 5–20 秒，请不要关闭此页…':'处理中…','warn');if(action==='enable'||action==='rotate'){el('keyBox').hidden=true;el('keyInput').value='';}
try{let r=await fetch('/api/remote-access/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf()},body:'{}',cache:'no-store'});let d=await r.json().catch(()=>({}));busy=false;if(!r.ok||!d.ok){if(r.status===401){location.href='/login?next=%2Fremote-access';return;}latest=await (await fetch('/api/remote-access/status',{cache:'no-store'})).json().catch(()=>({}));render(latest);msg(d.error||('失败：HTTP '+r.status),'err');return;}
if(d.key){el('keyInput').value=d.key;el('keyBox').hidden=false;}
if(d.link)el('linkInput').value=d.link;
latest=await (await fetch('/api/remote-access/status',{cache:'no-store'})).json();render(latest);msg(d.message||'完成。','');
}catch(e){busy=false;render(latest);msg('请求失败：'+e.message,'err');}}
for(const [id,act] of [['btnOn','enable'],['btnOff','disable'],['btnRotate','rotate']]){el(id).addEventListener('click',()=>{if(act==='disable'&&!confirm('确定关闭远程访问？关闭后公网链接立即失效。'))return;if(act==='rotate'&&!confirm('确定重置密钥？旧密钥和已登录会话都会失效。'))return;call(act);});}
for(const [b,i] of [['btnCopyLink','linkInput'],['btnCopyKey','keyInput']]){el(b).addEventListener('click',async()=>{let v=el(i).value;if(!v)return;try{await navigator.clipboard.writeText(v);msg('已复制。','');}catch(e){el(i).select();document.execCommand('copy');msg('已复制。','');}});}
async function saveChannel(){if(busy)return;const inp=document.querySelector('input[name="r905channel"]:checked');if(!inp){chanMsg('请先选择一个通道。','err');return;}const channel=inp.value;busy=true;pickedChannel=channel;render(latest);chanMsg('正在保存通道设置…','warn');
try{const r=await fetch('/api/remote-access/channel',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf()},body:JSON.stringify({channel:channel}),cache:'no-store',credentials:'same-origin'});const d=await r.json().catch(()=>({}));busy=false;
if(!r.ok||!d.ok){if(r.status===401){location.href='/login?next=%2Fremote-access';return;}latest=await (await fetch('/api/remote-access/status',{cache:'no-store'})).json().catch(()=>({}));pickedChannel=null;render(latest);chanMsg(d.error||('保存失败：HTTP '+r.status),'err');return;}
latest=await (await fetch('/api/remote-access/status',{cache:'no-store'})).json();pickedChannel=null;render(latest);
if(d.requires_restart)chanMsg('已保存，下次开启生效（当前运行中的通道不变）','warn');else chanMsg(d.message||'已保存，下次开启生效。','');
}catch(e){busy=false;pickedChannel=null;render(latest);chanMsg('保存通道失败：'+e.message,'err');}}
el('btnSaveChannel').addEventListener('click',saveChannel);
get();
})();
</script></body></html>"""


def install_remote_control(app, project_root: Path) -> RemoteAccessController | None:
    """把本机管理页与 API 注册进 Flask app（始终注册；API 仅在本地 Host 可达）。"""
    if os.environ.get("SAFETY_REMOTE_TUNNEL_CHILD") == "1":
        return None
    ctl = RemoteAccessController(Path(project_root))
    app.extensions["remote_access_control_r905"] = ctl
    atexit.register(ctl._stop_all)

    def local_only():
        host = (request.host or "").split(":")[0].lower()
        return host in ("127.0.0.1", "localhost")

    def manager_role_ok():
        """账号模式下，远程访问开关只给 OP/管理员；默认关闭账号门时保持旧行为。"""
        try:
            import accounts_r906
            if not accounts_r906.is_enabled():
                return True
            u = accounts_r906.get_authenticated_user() or {}
            return u.get("role") in ("owner", "admin")
        except Exception:  # noqa: BLE001
            return False

    def origin_ok():
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        o = request.headers.get("Origin")
        if not o:
            return False
        try:
            return (urlsplit(o).hostname or "").lower() in ("127.0.0.1", "localhost")
        except Exception:  # noqa: BLE001
            return False

    def blocked():
        if not local_only():
            return jsonify({"ok": False, "error": "远程访问开关只允许在本机 localhost 管理"}), 403
        if not manager_role_ok():
            return jsonify({"ok": False, "error": "远程访问开关只允许 OP 或管理员管理",
                            "error_code": "remote_control_admin_required"}), 403
        if not origin_ok():
            return jsonify({"ok": False, "error": "缺少本机同源 Origin，已拒绝写操作", "error_code": "local_origin_required"}), 403
        return None

    @app.get("/remote-access")
    def remote_access_control_page():
        if not local_only() or not manager_role_ok():
            return Response("远程访问开关仅能在本机（127.0.0.1 / localhost）打开。", status=403, mimetype="text/plain")
        resp = Response(_CONTROL_HTML, mimetype="text/html; charset=utf-8")
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/remote-access/status")
    def remote_access_control_status():
        if not local_only() or not manager_role_ok():
            return jsonify({"ok": False, "error": "仅本机可管理"}), 403
        return jsonify(ctl.status())

    @app.get("/api/remote-access/channels")
    def remote_access_control_channels():
        if not local_only() or not manager_role_ok():
            return jsonify({"ok": False, "error": "仅本机可管理"}), 403
        st = ctl.status()
        return jsonify({"ok": True, "channel": st["channel"],
                        "selected_channel": st["selected_channel"], "channels": st["channels"]})

    @app.post("/api/remote-access/channel")
    def remote_access_control_channel():
        b = blocked()
        if b is not None:
            return b
        body = request.get_json(silent=True)
        channel = body.get("channel") if isinstance(body, dict) else None
        try:
            return jsonify(ctl.set_channel(channel))
        except RemoteControlError as exc:
            return jsonify({"ok": False, "error": str(exc) or "不支持的远程访问通道"}), 400
        except Exception as exc:  # noqa: BLE001
            return jsonify({"ok": False, "error": "操作异常：%s" % type(exc).__name__}), 500

    def _post_action(action: str):
        b = blocked()
        if b is not None:
            return b
        try:
            if action == "enable":
                d = ctl.enable()
            elif action == "disable":
                d = ctl.disable()
            else:
                d = ctl.rotate()
            return jsonify(d)
        except RemoteControlError as exc:
            return jsonify({"ok": False, "error": str(exc) or "操作失败"}), 502
        except Exception as exc:  # noqa: BLE001
            return jsonify({"ok": False, "error": "操作异常：%s" % type(exc).__name__}), 500

    @app.post("/api/remote-access/enable")
    def remote_access_control_enable():
        return _post_action("enable")

    @app.post("/api/remote-access/disable")
    def remote_access_control_disable():
        return _post_action("disable")

    @app.post("/api/remote-access/rotate")
    def remote_access_control_rotate():
        return _post_action("rotate")

    return ctl

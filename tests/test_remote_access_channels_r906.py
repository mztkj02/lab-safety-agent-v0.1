# -*- coding: utf-8 -*-
"""r906: 远程访问公网通道预设（tunnelmole / localhostrun / cloudflare）的离线测试。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from flask import Flask  # noqa: E402

import remote_access_control_r905 as rac  # noqa: E402
import remote_access_r904 as ra  # noqa: E402

_CLEAN_ENV = (
    "SAFETY_REMOTE_ACCESS", "SAFETY_REMOTE_ACCESS_CONFIG", "SAFETY_REMOTE_PUBLIC_ORIGIN",
    "SAFETY_ALLOWED_HOSTS", "SAFETY_ACCOUNTS_R906", "SAFETY_REMOTE_TUNNEL_CHILD",
    "SAFETY_REMOTE_CHANNEL_CONFIG", "LABSCOPE_CLOUDFLARED", "LABSCOPE_NODE_EXE",
    "LABSCOPE_PNPM_CJS",
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in _CLEAN_ENV:
        monkeypatch.delenv(k, raising=False)


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True, exist_ok=True)
    return root


def _client(root: Path):
    app = Flask("remote_access_channels_test")
    ctl = rac.install_remote_control(app, root)
    return app.test_client(), ctl


def test_channels_default_and_shape(tmp_path):
    root = _root(tmp_path)
    ctl = rac.RemoteAccessController(root)
    st = ctl.status()
    assert st["channel"] == "tunnelmole" and st["selected_channel"] == "tunnelmole"
    assert ctl.current_channel() == "tunnelmole"
    assert ctl.selected_channel == "tunnelmole"
    ids = [c["id"] for c in st["channels"]]
    assert ids == ["tunnelmole", "localhostrun", "cloudflare"]
    assert [c["id"] for c in st["channels"] if c["default"]] == ["tunnelmole"]
    for chan in st["channels"]:
        assert {"id", "label", "description", "default", "available"} <= set(chan)
        assert chan["label"] and chan["description"]
        assert isinstance(chan["available"], bool)
        if not chan["available"]:
            assert chan.get("note")
    assert not (root / "configs" / "remote_access_r905_settings.json").exists()
    assert st["channel_config_error"] is None
    # 旧字段不删
    for old in ("ok", "running", "link", "host", "started_at", "config_exists",
                "session_hours", "port", "last_error", "materials_url"):
        assert old in st


def test_set_channel_invalid_raises_and_does_not_write(tmp_path):
    root = _root(tmp_path)
    ctl = rac.RemoteAccessController(root)
    with pytest.raises(rac.RemoteControlError):
        ctl.set_channel("does-not-exist")
    assert not (root / "configs" / "remote_access_r905_settings.json").exists()
    assert ctl.selected_channel == "tunnelmole"


def test_set_channel_persists_atomically_and_roundtrips(tmp_path):
    root = _root(tmp_path)
    ctl = rac.RemoteAccessController(root)
    res = ctl.set_channel("localhostrun")
    assert res["ok"] is True and res["requires_restart"] is False
    assert res["selected_channel"] == "localhostrun" and res["channel"] == "localhostrun"
    settings = root / "configs" / "remote_access_r905_settings.json"
    assert json.loads(settings.read_text(encoding="utf-8")) == {"channel": "localhostrun"}
    assert not list(settings.parent.glob("remote_access_r905_settings.json.*"))
    assert rac.RemoteAccessController(root).selected_channel == "localhostrun"
    ctl.set_channel("cloudflare")
    assert rac.RemoteAccessController(root).selected_channel == "cloudflare"


def test_bad_settings_fall_back_to_default_and_report(tmp_path):
    root = _root(tmp_path)
    settings = root / "configs" / "remote_access_r905_settings.json"
    settings.write_text("{not-json", encoding="utf-8")
    bad = rac.RemoteAccessController(root)
    st = bad.status()
    assert bad.selected_channel == "tunnelmole" and st["channel"] == "tunnelmole"
    assert st["channel_config_error"]
    settings.write_text(json.dumps({"channel": "unknown"}), encoding="utf-8")
    unknown = rac.RemoteAccessController(root)
    assert unknown.selected_channel == "tunnelmole"
    assert unknown.status()["channel_config_error"]
    # 下一次合法保存会修复
    unknown.set_channel("cloudflare")
    fixed = rac.RemoteAccessController(root)
    assert fixed.selected_channel == "cloudflare"
    assert fixed.status()["channel_config_error"] is None


def test_channel_settings_env_override(tmp_path, monkeypatch):
    root = _root(tmp_path)
    custom = tmp_path / "custom" / "channels.json"
    monkeypatch.setenv("SAFETY_REMOTE_CHANNEL_CONFIG", str(custom))
    ctl = rac.RemoteAccessController(root)
    ctl.set_channel("cloudflare")
    assert json.loads(custom.read_text(encoding="utf-8")) == {"channel": "cloudflare"}
    assert not (root / "configs" / "remote_access_r905_settings.json").exists()
    assert rac.RemoteAccessController(root).selected_channel == "cloudflare"


def test_set_channel_while_running_keeps_active_and_requires_restart(tmp_path, monkeypatch):
    root = _root(tmp_path)
    ctl = rac.RemoteAccessController(root)
    ctl._active_channel = "tunnelmole"
    ctl._url = "https://old.tunnelmole.net/"
    seen = []

    def boom(*a, **k):
        raise AssertionError("set_channel must not stop the running tunnel")

    monkeypatch.setattr(ctl, "_stop_tunnel", boom)
    monkeypatch.setattr(ctl, "_stop_all", boom)
    monkeypatch.setattr(ctl, "_running", lambda: True)
    res = ctl.set_channel("localhostrun")
    assert res["requires_restart"] is True
    assert "已保存，下次开启生效" in res["message"]
    assert res["channel"] == "tunnelmole"  # 当前运行中的通道不变
    assert res["selected_channel"] == "localhostrun"
    assert ctl.current_channel() == "tunnelmole"
    assert ctl.status()["selected_channel"] == "localhostrun"
    assert ctl._url == "https://old.tunnelmole.net/"
    assert not seen
    # 停止后运行中的 active 通道被清掉（另起一个没有 pid 的 controller，安全）
    stopped = rac.RemoteAccessController(root)
    stopped._active_channel = "localhostrun"
    assert stopped.disable()["running"] is False
    assert stopped._active_channel is None
    assert stopped.current_channel() == "localhostrun"


def test_routes_channels_and_channel_post(tmp_path):
    root = _root(tmp_path)
    c, ctl = _client(root)
    st = c.get("/api/remote-access/status").get_json()
    assert st["ok"] is True and [x["id"] for x in st["channels"]] == [
        "tunnelmole", "localhostrun", "cloudflare"]
    ch = c.get("/api/remote-access/channels")
    assert ch.status_code == 200
    j = ch.get_json()
    assert j["ok"] is True and j["selected_channel"] == "tunnelmole"
    assert [x["id"] for x in j["channels"]] == ["tunnelmole", "localhostrun", "cloudflare"]

    no_origin = c.post("/api/remote-access/channel", json={"channel": "localhostrun"})
    assert no_origin.status_code == 403
    evil = c.post("/api/remote-access/channel", json={"channel": "localhostrun"},
                  headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    ok = c.post("/api/remote-access/channel", json={"channel": "localhostrun"},
                headers={"Origin": "http://localhost"})
    assert ok.status_code == 200
    j = ok.get_json()
    assert j["ok"] is True and j["selected_channel"] == "localhostrun"
    assert j["requires_restart"] is False
    assert ctl.selected_channel == "localhostrun"
    bad = c.post("/api/remote-access/channel", json={"channel": "nope"},
                 headers={"Origin": "http://localhost"})
    assert bad.status_code == 400 and bad.get_json()["ok"] is False
    assert ctl.selected_channel == "localhostrun"
    # 远程 Host 不能管理
    remote = c.get("/api/remote-access/channels", base_url="https://tunnel.example")
    assert remote.status_code == 403


def test_child_instance_does_not_install_remote_control(tmp_path, monkeypatch):
    root = _root(tmp_path)
    monkeypatch.setenv("SAFETY_REMOTE_TUNNEL_CHILD", "1")
    app = Flask("remote_access_child_test")
    assert rac.install_remote_control(app, root) is None
    assert "remote_access_control_r905" not in app.extensions
    c = app.test_client()
    assert c.get("/api/remote-access/status").status_code == 404
    assert c.get("/remote-access").status_code == 404


def test_server_env_marks_child_and_allows_tunnel_host(tmp_path, monkeypatch):
    root = _root(tmp_path)
    monkeypatch.setenv("SAFETY_REMOTE_ACCESS", "1")
    monkeypatch.setenv("SAFETY_REMOTE_ACCESS_CONFIG", "x")
    ctl = rac.RemoteAccessController(root)
    env = ctl._server_env("abc.tunnelmole.net")
    assert env["SAFETY_REMOTE_TUNNEL_CHILD"] == "1"
    assert env["SAFETY_ACCOUNTS_R906"] == "1"
    assert env["SAFETY_ACCOUNTS_COOKIE_SECURE"] == "1"
    assert env["SAFETY_REMOTE_PROXY_CHANNEL"] == "tunnelmole"
    assert env["SAFETY_ALLOWED_HOSTS"] == "127.0.0.1,localhost,abc.tunnelmole.net"
    assert env["SAFETY_REMOTE_PUBLIC_ORIGIN"] == "https://abc.tunnelmole.net"
    assert "SAFETY_REMOTE_ACCESS" not in env
    assert "SAFETY_REMOTE_ACCESS_CONFIG" not in env
    ctl.set_channel("cloudflare")
    assert ctl._server_env("x.trycloudflare.com")["SAFETY_REMOTE_PROXY_CHANNEL"] == "cloudflare"


def test_parse_tunnel_hosts_with_ansi_and_429_noise():
    tm = "\x1b[32mhttps://calm-otter-7.tunnelmole.net\x1b[0m ⟶   http://localhost:8011\r\n"
    assert rac.parse_tunnel_host("tunnelmole", tm) == "calm-otter-7.tunnelmole.net"
    assert rac.parse_tunnel_host("tunnelmole", "https://dashboard.tunnelmole.net/docs") is None

    lhr = "\x1b[33mopen https://a1b2c3d4e5f6.app.lhr.life now\x1b[0m\r\n"
    assert rac.parse_tunnel_host("localhostrun", lhr) == "a1b2c3d4e5f6.app.lhr.life"

    noise = ('2026-12-24T03:00:00Z ERR failed to request quick Tunnel: '
             'Post "https://api.trycloudflare.com/tunnel": 429 Too Many Requests\n')
    assert rac.parse_tunnel_host("cloudflare", noise) is None
    cf = noise + "\x1b[36mINF |  https://bright-lab-42.trycloudflare.com  |\x1b[0m\n"
    assert rac.parse_tunnel_host("cloudflare", cf) == "bright-lab-42.trycloudflare.com"


class _FakeStdout:
    def __init__(self, chunks):
        self._it = iter(chunks)

    def readline(self):
        return next(self._it, b"")


def _fake_popen(chunks, rc=None, pid=0):
    captured = []

    class FakeProc:
        def __init__(self, cmd, kwargs):
            self.args = cmd
            self.kwargs = kwargs
            self.pid = pid
            self.returncode = rc
            self.stdout = _FakeStdout(chunks)

        def poll(self):
            return self.returncode

    def factory(cmd, **kwargs):
        p = FakeProc(list(cmd), kwargs)
        captured.append(p)
        return p

    return factory, captured


def test_start_tunnel_commands_and_parsing_without_spawning(tmp_path, monkeypatch):
    root = _root(tmp_path)
    ctl = rac.RemoteAccessController(root)

    # localhostrun
    factory, captured = _fake_popen([
        b"Authenticating...\n",
        b"\x1b[32mhttps://a1b2c3d4e5f6.app.lhr.life\x1b[0m\r\n",
    ])
    monkeypatch.setattr(rac.subprocess, "Popen", factory)
    host = ctl._start_tunnel("localhostrun")
    assert host == "a1b2c3d4e5f6.app.lhr.life"
    assert ctl._url == "https://a1b2c3d4e5f6.app.lhr.life/"
    cmd = captured[-1].args
    assert cmd[-1] == "nokey@localhost.run"
    assert "BatchMode=yes" in cmd and "StrictHostKeyChecking=accept-new" in cmd
    assert "UserKnownHostsFile=%s" % (root / "tmp" / "known_hosts_r905_lhr") in cmd
    assert "ServerAliveInterval=30" in cmd and "ExitOnForwardFailure=yes" in cmd
    assert "ConnectTimeout=20" in cmd
    idx = cmd.index("-R")
    assert cmd[idx + 1] == "80:127.0.0.1:%d" % ctl.port
    assert "localhost" not in cmd[idx + 1].replace("localhost.run", "")
    log = root / "reports" / "logs" / "remote_access_r905_tunnel_localhostrun.log"
    assert log.is_file() and b"a1b2c3d4e5f6.app.lhr.life" in log.read_bytes()

    # cloudflare（env 覆盖路径）+ 429 logger 噪声后仍能解析成功
    exe = tmp_path / "cloudflared.exe"
    exe.write_bytes(b"")
    monkeypatch.setenv("LABSCOPE_CLOUDFLARED", str(exe))
    factory, captured = _fake_popen([
        b'2026-12-24 ERR Post "https://api.trycloudflare.com/tunnel": 429\n',
        b"\x1b[36mhttps://bright-lab-42.trycloudflare.com\x1b[0m\n",
    ])
    monkeypatch.setattr(rac.subprocess, "Popen", factory)
    host = ctl._start_tunnel("cloudflare")
    assert host == "bright-lab-42.trycloudflare.com"
    cmd = captured[-1].args
    assert cmd == [str(exe), "tunnel", "--url", "http://127.0.0.1:%d" % ctl.port,
                   "--no-autoupdate"]

    # tunnelmole 原命令保留
    factory, captured = _fake_popen([
        b"https://calm-otter-7.tunnelmole.net \xe2\x9f\xb6 http://localhost:8011\n"])
    monkeypatch.setattr(rac.subprocess, "Popen", factory)
    host = ctl._start_tunnel("tunnelmole")
    assert host == "calm-otter-7.tunnelmole.net"
    cmd = captured[-1].args
    assert cmd[2:] == ["dlx", "tunnelmole", str(ctl.port)]


def test_start_tunnel_failure_names_channel_log_and_kills(tmp_path, monkeypatch):
    root = _root(tmp_path)
    ctl = rac.RemoteAccessController(root)
    exe = tmp_path / "cloudflared.exe"
    exe.write_bytes(b"")
    monkeypatch.setenv("LABSCOPE_CLOUDFLARED", str(exe))
    factory, _ = _fake_popen([b"429 Too Many Requests https://api.trycloudflare.com/tunnel\n"], rc=1)
    monkeypatch.setattr(rac.subprocess, "Popen", factory)
    stopped = []
    orig = ctl._stop_tunnel
    monkeypatch.setattr(ctl, "_stop_tunnel", lambda: (stopped.append(1), orig())[1])
    with pytest.raises(rac.RemoteControlError) as ei:
        ctl._start_tunnel("cloudflare")
    msg = str(ei.value)
    assert "cloudflare" in msg
    assert "remote_access_r905_tunnel_cloudflare.log" in msg
    assert stopped and ctl._tunnel_pid is None

    # 可执行文件缺失也带 preset 与日志文件名
    monkeypatch.setenv("LABSCOPE_CLOUDFLARED", str(tmp_path / "missing.exe"))
    with pytest.raises(rac.RemoteControlError) as ei:
        ctl._start_tunnel("cloudflare")
    assert "cloudflare" in str(ei.value)
    assert "remote_access_r905_tunnel_cloudflare.log" in str(ei.value)


def test_enable_uses_selected_channel_and_sets_active(tmp_path, monkeypatch):
    root = _root(tmp_path)
    ctl = rac.RemoteAccessController(root)
    cfg, _ = ra.new_remote_config(session_hours=2)
    ra.write_remote_config(ctl.cfg_path, cfg)
    ctl.set_channel("localhostrun")
    events = []
    monkeypatch.setattr(rac, "_port_open", lambda port: False)
    monkeypatch.setattr(ctl, "_start_server", lambda host=None: events.append(("server", host)))
    monkeypatch.setattr(ctl, "_stop_server", lambda: events.append(("stop_server",)))
    monkeypatch.setattr(ctl, "_start_tunnel",
                        lambda channel=None: (events.append(("tunnel", channel)),
                                              "abc.app.lhr.life")[1])
    monkeypatch.setattr(ctl, "_verify_public", lambda host: events.append(("verify", host)))
    res = ctl.enable()
    assert res["ok"] is True and res["channel"] == "localhostrun"
    assert ("tunnel", "localhostrun") in events
    assert ("verify", "abc.app.lhr.life") in events
    assert ctl._active_channel == "localhostrun"
    assert ctl.current_channel() == "localhostrun"
    assert ctl.disable()["ok"] is True and ctl._active_channel is None


def test_settings_page_has_channel_controls(tmp_path):
    root = _root(tmp_path)
    c, _ = _client(root)
    page = c.get("/remote-access")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "远程访问设置" in html and "远程访问开关" in html
    assert "保存通道" in html
    assert "/api/remote-access/channel" in html
    assert "X-CSRF-Token" in html and "credentials:'same-origin'" in html
    assert "requires_restart" in html and "已保存，下次开启生效" in html
    assert "textContent" in html

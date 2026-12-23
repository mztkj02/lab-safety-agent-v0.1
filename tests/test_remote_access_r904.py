# -*- coding: utf-8 -*-
"""r904: 单专属密钥远程访问层的测试（默认关闭，不影响本地模式）。"""
from __future__ import annotations

import json
import shutil
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from server import create_app  # noqa: E402
import remote_access_r904 as ra  # noqa: E402


def _post(c, path, **kw):
    """测试客户端默认 host 是 localhost；严格 CSRF 要求带同源 Origin。"""
    headers = dict(kw.pop("headers", {}) or {})
    headers.setdefault("Origin", "http://localhost")
    return c.post(path, headers=headers, **kw)


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text("<!doctype html><title>LabScope test</title>", encoding="utf-8")
    for rel in ("configs/strategy_current.json", "rules/lab_safety_rules.json",
                "configs/ux_preferences.json", "configs/model_prices_r885.json",
                "configs/ux_copy_r875.json"):
        shutil.copy(ROOT / rel, root / rel)
    (root / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "openai", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "api_key": "",
    }), encoding="utf-8")
    (root / "versions" / "rules_v0.1.json").write_text(
        json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    return root


@pytest.fixture()
def remote_project(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    cfg, key = ra.new_remote_config(session_hours=2)
    cfg_path = root / "configs" / "remote_access_r904.json"
    ra.write_remote_config(cfg_path, cfg)
    monkeypatch.setenv("SAFETY_REMOTE_ACCESS", "1")
    monkeypatch.setenv("SAFETY_REMOTE_ACCESS_CONFIG", str(cfg_path))
    monkeypatch.setenv("SAFETY_REMOTE_COOKIE_SECURE", "0")
    monkeypatch.setenv("SAFETY_REMOTE_LOGIN_DELAY_S", "0")
    return {"root": root, "cfg": cfg, "key": key, "cfg_path": cfg_path}


def test_disabled_by_default_no_login_route(tmp_path):
    root = _make_project(tmp_path)
    app = create_app(root)
    c = app.test_client()
    # 默认关闭：不注册 /login（通用静态 catch-all 会 404）
    assert c.get("/login").status_code == 404
    assert c.get("/api/auth/status").status_code == 404


def test_enabled_requires_auth_everywhere(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    r = c.get("/")
    assert r.status_code == 302
    assert r.headers["Location"].startswith("/login?next=")
    r = c.get("/api/status")
    assert r.status_code == 401
    assert r.get_json()["error_code"] == "remote_auth_required"
    assert c.post("/api/analyze").status_code == 401
    login = c.get("/login")
    assert login.status_code == 200
    html = login.get_data(as_text=True)
    assert "LabScope" in html and "专属密钥" in html
    assert "X-Frame-Options" in login.headers


def test_wrong_key_rejected_and_right_key_logs_in(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    bad = _post(c, "/api/auth/login", json={"key": "nope"})
    assert bad.status_code == 401
    ok = _post(c, "/api/auth/login", json={"key": remote_project["key"], "next": "/#events"})
    assert ok.status_code == 200 and ok.get_json()["ok"] is True
    # 会话 cookie 属性
    set_cookie = ok.headers.get("Set-Cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie.replace("samesite", "SameSite")
    # 登录后原 API 可用
    assert c.get("/api/status").status_code == 200
    assert c.get("/").status_code == 200
    st = c.get("/api/auth/status").get_json()
    assert st["authenticated"] is True and st["enabled"] is True
    assert st["expires_in_seconds"] > 0
    # 严格 CSRF：已登录但无 Origin/Referer 的写请求被拒；带同源 Origin 才能过。
    no_origin = c.post("/api/analyze")
    assert no_origin.status_code == 403
    assert no_origin.get_json()["error_code"] == "remote_cross_origin_blocked"
    with_origin = _post(c, "/api/analyze")
    assert with_origin.status_code != 403
    # 端口不同不是同源（旧 bug：只比 hostname 会放过 :9999）
    bad_port = c.post("/api/analyze", headers={"Origin": "http://localhost:9999"})
    assert bad_port.status_code == 403


def test_login_next_is_safe(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    for hostile in ("https://evil.example/", "//evil.example/", "\\\\evil.example\\x", "/login?next=/x"):
        r = _post(c, "/api/auth/login", json={"key": remote_project["key"], "next": hostile})
        assert r.status_code == 200
        assert r.get_json()["next"] == "/"
        _post(c, "/api/auth/logout")
    r = _post(c, "/api/auth/login", json={"key": remote_project["key"], "next": "/api/events?x=1"})
    assert r.get_json()["next"] == "/api/events?x=1"
    page = c.get("/login?next=https%3A//evil.example/").get_data(as_text=True)
    assert "evil.example" not in page


def test_logout_clears_session(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    _post(c, "/api/auth/login", json={"key": remote_project["key"]})
    assert c.get("/api/status").status_code == 200
    r = _post(c, "/api/auth/logout")
    assert r.status_code == 200
    assert c.get("/api/status").status_code == 401


def test_logout_revokes_stolen_cookie_replay(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    ok = _post(c, "/api/auth/login", json={"key": remote_project["key"]})
    cookie = c.get_cookie(app.config["SESSION_COOKIE_NAME"])
    assert cookie is not None
    stolen = cookie.value
    # 复制这份 cookie 的另一个客户端，登出前可以使用
    c2 = app.test_client()
    c2.set_cookie(app.config["SESSION_COOKIE_NAME"], stolen)
    assert c2.get("/api/status").status_code == 200
    # 原客户端登出后，旧的/stolen cookie 不能再重放
    _post(c, "/api/auth/logout")
    assert c2.get("/api/status").status_code == 401


def test_failed_attempts_are_rate_limited(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    for _ in range(5):
        assert _post(c, "/api/auth/login", json={"key": "wrong"}).status_code == 401
    r = _post(c, "/api/auth/login", json={"key": "wrong"})
    assert r.status_code == 429
    assert int(r.headers.get("Retry-After", "0")) >= 1
    # 被锁期间即使密钥正确也不能绕过
    assert _post(c, "/api/auth/login", json={"key": remote_project["key"]}).status_code == 429


def test_concurrent_wrong_attempts_are_serialized(remote_project):
    """并发 burst 不得绕过 5 次/IP 上限：auth slot 只放一个 PBKDF2，其余 429 busy。"""
    app = create_app(remote_project["root"])
    barrier = threading.Barrier(10)
    statuses = []
    lock = threading.Lock()

    def worker(i):
        c = app.test_client()
        barrier.wait()
        r = _post(c, "/api/auth/login", json={"key": "wrong-concurrent-%d" % i})
        with lock:
            statuses.append(r.status_code)

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert all(s in (401, 429) for s in statuses)
    assert statuses.count(401) <= ra.MAX_FAILS
    # 继续串行试到锁生效为止：整个并发+后续过程中，真正做校验的 401 仍不得超过 5 次
    c = app.test_client()
    for _ in range(10):
        r = _post(c, "/api/auth/login", json={"key": "wrong-again"})
        if r.status_code == 429:
            break
        assert r.status_code == 401
        with lock:
            statuses.append(401)
    assert statuses.count(401) <= ra.MAX_FAILS
    assert _post(c, "/api/auth/login", json={"key": remote_project["key"]}).status_code == 429


def test_audit_log_does_not_contain_key(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    _post(c, "/api/auth/login", json={"key": remote_project["key"]})
    _post(c, "/api/auth/login", json={"key": "definitely-wrong-123"})
    log = remote_project["root"] / "reports" / "logs" / "remote_access_r904.log"
    text = log.read_text(encoding="utf-8")
    assert "login_success" in text and "login_failed" in text
    assert remote_project["key"] not in text
    assert "definitely-wrong-123" not in text


def test_hash_verify_constant_api():
    key = ra.generate_access_key()
    h = ra.hash_access_key(key)
    assert key not in h and h.startswith("pbkdf2_sha256$")
    assert ra.verify_access_key(key, h) is True
    assert ra.verify_access_key(key + "x", h) is False
    assert ra.verify_access_key(None, h) is False
    assert ra.verify_access_key(key, "garbage") is False


def test_global_limiter_blocks_after_20_failures():
    lim = ra.LoginLimiter()
    assert lim.check_global() == (True, 0)
    now = 1000.0
    for _ in range(ra.GLOBAL_MAX_FAILS):
        lim.fail_global(now)
    allowed, retry = lim.check_global(now + 1)
    assert allowed is False and retry > 0
    assert lim.check_global(now + ra.GLOBAL_LOCK_SECONDS + 2)[0] is True


def test_enabled_login_without_origin_is_forbidden(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    r = c.post("/api/auth/login", json={"key": remote_project["key"]})
    assert r.status_code == 403
    assert r.get_json()["error_code"] == "remote_cross_origin_blocked"


def test_public_origin_requires_exact_scheme_host_port(remote_project, monkeypatch):
    monkeypatch.setenv("SAFETY_ALLOWED_HOSTS", "localhost,example.test")
    monkeypatch.setenv("SAFETY_REMOTE_PUBLIC_ORIGIN", "https://example.test")
    app = create_app(remote_project["root"])
    c = app.test_client()
    base = "https://example.test"
    # 缺省 https:443 是同源；换端口 / 换 scheme 都不是。
    bad_port = c.post("/api/auth/login", base_url=base, headers={"Origin": "https://example.test:444"},
                      json={"key": remote_project["key"]})
    assert bad_port.status_code == 403
    bad_scheme = c.post("/api/auth/login", base_url=base, headers={"Origin": "http://example.test"},
                        json={"key": remote_project["key"]})
    assert bad_scheme.status_code == 403
    ok = c.post("/api/auth/login", base_url=base, headers={"Origin": "https://example.test"},
                json={"key": remote_project["key"]})
    assert ok.status_code == 200
    good_post = c.post("/api/analyze", base_url=base, headers={"Origin": "https://example.test"})
    assert good_post.status_code != 403
    assert c.post("/api/analyze", base_url=base, headers={"Origin": "https://example.test:444"}).status_code == 403


def test_config_does_not_store_plaintext(remote_project):
    raw = remote_project["cfg_path"].read_text(encoding="utf-8")
    assert remote_project["key"] not in raw
    assert "plaintext" not in raw.lower()
    assert remote_project["cfg"]["key_hash"].startswith("pbkdf2_sha256$")


def test_robots_and_status_public(remote_project):
    app = create_app(remote_project["root"])
    c = app.test_client()
    assert c.get("/robots.txt").status_code == 200
    assert "Disallow" in c.get("/robots.txt").get_data(as_text=True)
    st = c.get("/api/auth/status").get_json()
    assert st == {"ok": True, "enabled": True, "authenticated": False,
                  "expires_in_seconds": 0, "session_hours": 2}


# ---- r905: 本机自主开关（只测 localhost guard / 状态 / 离线 rotate；不真起子进程） ----
def _local_control_app(tmp_path, monkeypatch):
    for k in ("SAFETY_REMOTE_ACCESS", "SAFETY_REMOTE_ACCESS_CONFIG", "SAFETY_REMOTE_COOKIE_SECURE",
              "SAFETY_REMOTE_PUBLIC_ORIGIN", "SAFETY_ALLOWED_HOSTS"):
        monkeypatch.delenv(k, raising=False)
    return create_app(_make_project(tmp_path))


def test_r905_local_control_page_and_status(tmp_path, monkeypatch):
    app = _local_control_app(tmp_path, monkeypatch)
    c = app.test_client()
    page = c.get("/remote-access")
    assert page.status_code == 200
    assert "远程访问开关" in page.get_data(as_text=True)
    st = c.get("/api/remote-access/status")
    assert st.status_code == 200
    j = st.get_json()
    assert j["ok"] is True and j["running"] is False and j["config_exists"] is False
    # 没有本机同源 Origin 的写请求不得触发子进程（fail closed）
    assert c.post("/api/remote-access/enable").status_code == 403
    assert c.post("/api/remote-access/enable", headers={"Origin": "https://evil.example"}).status_code == 403


def test_r905_remote_host_cannot_manage(tmp_path, monkeypatch):
    _local_control_app(tmp_path, monkeypatch)
    monkeypatch.setenv("SAFETY_ALLOWED_HOSTS", "127.0.0.1,localhost,tunnel.example")
    app = create_app(Path(tmp_path / "proj"))
    c = app.test_client()
    r = c.get("/api/remote-access/status", base_url="https://tunnel.example")
    assert r.status_code == 403
    page = c.get("/remote-access", base_url="https://tunnel.example")
    assert page.status_code == 403


def test_r905_rotate_offline_generates_new_config_key(tmp_path, monkeypatch):
    app = _local_control_app(tmp_path, monkeypatch)
    ctl = app.extensions["remote_access_control_r905"]
    result = ctl.rotate()
    assert result["ok"] is True and result["key"]
    cfg = ra.load_remote_config(Path(tmp_path / "proj" / "configs" / "remote_access_r904.json"))
    assert ra.verify_access_key(result["key"], cfg["key_hash"]) is True
    assert ctl.status()["config_exists"] is True
    assert ctl.status()["running"] is False
    # UI 主界面挂有本机管理入口和材料入口
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert 'id="remoteAccessLink"' in html and 'id="materialsLink"' in html


def test_r905_materials_exist_and_ui_link():
    mdir = ROOT / "ui" / "materials"
    assert (mdir / "index.html").is_file()
    assert (mdir / "LabScope_R899_汇报PPT_GUI版.pptx").stat().st_size == 5339566
    assert (mdir / "LabScope_R903_发言稿_扩写版.pdf").stat().st_size == 549492

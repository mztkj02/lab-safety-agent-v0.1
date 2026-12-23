# -*- coding: utf-8 -*-
"""r906 多账号 / 会话 / CSRF / 账号管理 / 审计钩子测试（全程 Flask test client，无网络）。"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from flask import Flask  # noqa: E402
from server import create_app  # noqa: E402

import accounts_r906 as ac  # noqa: E402

ADMIN_USERNAME = "rootadmin"
ADMIN_PASSWORD = "Admin-Pass-1234!"
ADMIN_DISPLAY = "系统管理员"
MEMBER_USERNAME = "member01"
MEMBER_PASSWORD = "Member-Pass-1234!"
MEMBER_DISPLAY = "成员一号"
ORIGIN = {"Origin": "http://localhost"}
INSECURE_COOKIE = ac.COOKIE_NAME_INSECURE

_ENV_KEYS = (
    "SAFETY_ACCOUNTS_R906", "SAFETY_ACCOUNTS_R906_DB", "SAFETY_ACCOUNTS_COOKIE_SECURE",
    "SAFETY_ACCOUNTS_IDLE_SECONDS", "SAFETY_ACCOUNTS_ABSOLUTE_SECONDS",
    "SAFETY_ACCOUNTS_LOGIN_DELAY_S", "SAFETY_REMOTE_ACCESS", "SAFETY_REMOTE_ACCESS_CONFIG",
    "SAFETY_REMOTE_COOKIE_SECURE", "SAFETY_REMOTE_PUBLIC_ORIGIN", "SAFETY_ALLOWED_HOSTS",
    "SAFETY_REMOTE_TUNNEL_CHILD",
)


@pytest.fixture(autouse=True)
def _clean_accounts_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SAFETY_ALLOWED_HOSTS", "127.0.0.1,localhost")
    ac.clear_audit_sinks()
    yield
    ac.clear_audit_sinks()


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text(
        "<!doctype html><title>LabScope test</title>", encoding="utf-8")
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


def _set_accounts_env(monkeypatch, db_path, *, secure="0"):
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906", "1")
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906_DB", str(db_path))
    monkeypatch.setenv("SAFETY_ACCOUNTS_COOKIE_SECURE", secure)
    monkeypatch.setenv("SAFETY_ACCOUNTS_LOGIN_DELAY_S", "0")


@pytest.fixture()
def accounts_project(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    db_path = tmp_path / "accounts_r906.sqlite3"
    _set_accounts_env(monkeypatch, db_path)
    monkeypatch.setenv("SAFETY_ACCOUNTS_IDLE_SECONDS", "28800")
    monkeypatch.setenv("SAFETY_ACCOUNTS_ABSOLUTE_SECONDS", "86400")
    app = create_app(root)
    assert ac.install_accounts_access(app, root) is True
    store = ac.AccountStore(ac.get_db_path(root))
    # 三层权限：首账号是唯一启用的 owner（OP/群主）；旧测试里“管理员能做的”由 owner 承接。
    admin = store.create_first_admin(ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_DISPLAY)
    member = store.create_user(MEMBER_USERNAME, MEMBER_PASSWORD, MEMBER_DISPLAY, role="member")
    events: list = []
    unregister = ac.register_audit_sink(
        lambda event, **kw: events.append({"event": event, **kw}))
    try:
        yield {"root": root, "app": app, "store": store, "db_path": db_path,
               "admin": admin, "member": member, "events": events}
    finally:
        unregister()


@pytest.fixture()
def empty_accounts_project(tmp_path, monkeypatch):
    """空账号库 + 已安装 accounts 的 app（首次使用向导测试；不在库里预建 owner）。"""
    root = _make_project(tmp_path)
    db_path = tmp_path / "accounts_r906_setup.sqlite3"
    _set_accounts_env(monkeypatch, db_path)
    app = create_app(root)
    assert ac.install_accounts_access(app, root) is True
    events: list = []
    unregister = ac.register_audit_sink(
        lambda event, **kw: events.append({"event": event, **kw}))
    try:
        yield {"root": root, "app": app, "store": ac.AccountStore(ac.get_db_path(root)),
               "db_path": db_path, "events": events}
    finally:
        unregister()


def _find_set_cookie(resp, name):
    for value in resp.headers.getlist("Set-Cookie"):
        if value.startswith(name + "="):
            return value
    return None


def _login(app, username, password, **kwargs):
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": username, "password": password},
                       headers=ORIGIN, **kwargs)
    return client, resp


def _login_ok(app, username, password, **kwargs):
    client, resp = _login(app, username, password, **kwargs)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    status = client.get("/api/auth/status").get_json()
    assert status["authenticated"] is True
    return client, status["csrf_token"]


def _post_json(client, path, payload, csrf=None, **kwargs):
    headers = {"Origin": "http://localhost"}
    if csrf is not None:
        headers["X-CSRF-Token"] = csrf
    return client.post(path, json=payload, headers=headers, **kwargs)


def _patch_json(client, path, payload, csrf, **kwargs):
    return client.patch(path, json=payload, headers={
        "Origin": "http://localhost", "X-CSRF-Token": csrf}, **kwargs)


def _session_row(db_path, sid_hash):
    import sqlite3

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM sessions WHERE sid_hash=?", (sid_hash,)).fetchone()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 1) 默认关闭 / 路由不注册
# ---------------------------------------------------------------------------
def test_disabled_by_default_no_login_route(tmp_path):
    root = _make_project(tmp_path)
    app = create_app(root)
    client = app.test_client()
    assert client.get("/login").status_code == 404
    assert client.get("/api/auth/status").status_code == 404
    assert client.get("/api/auth/login").status_code in (404, 405)
    assert ac.install_accounts_access(app, root) is False
    assert client.get("/login").status_code == 404


def test_disabled_install_does_not_touch_db_or_secret(tmp_path):
    root = _make_project(tmp_path)
    app = create_app(root)
    before = app.config.get("SECRET_KEY")
    assert ac.install_accounts_access(app, root) is False
    assert app.config.get("SECRET_KEY") == before
    assert not (root / "configs" / "accounts_r906.sqlite3").exists()


# ---------------------------------------------------------------------------
# 2) 启用后门禁 / 登录页 / 无账号提示
# ---------------------------------------------------------------------------
def test_enabled_gate_login_page_and_api_401(accounts_project):
    app = accounts_project["app"]
    client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 302
    assert resp.headers["Location"].startswith("/login?next=")
    page = client.get(resp.headers["Location"])
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "LabScope" in html and "用户名" in html and "密码" in html
    assert "专属密钥" not in html
    assert "X-Frame-Options" in page.headers
    assert page.headers.get("Cache-Control") == "no-store"
    assert page.headers.get("X-Content-Type-Options") == "nosniff"
    assert "<script src" not in html and "<link rel=\"stylesheet\"" not in html

    for method in ("get", "post"):
        r = getattr(client, method)("/api/status")
        assert r.status_code == 401
        body = r.get_json()
        assert body["error_code"] == "account_auth_required"
        assert body["login_url"] == "/login"
    r = client.post("/api/accounts", json={"username": "x", "password": "y" * 12})
    assert r.status_code == 401
    assert r.get_json()["error_code"] == "account_auth_required"
    assert client.get("/robots.txt").status_code == 200
    assert client.get("/favicon.ico").status_code == 204
    # hostile next 不能出现在页面 HTML 中
    hostile = client.get("/login?next=https%3A%2F%2Fevil.example%2F")
    assert hostile.status_code == 200
    assert "evil.example" not in hostile.get_data(as_text=True)


def test_login_page_without_accounts_shows_local_setup_form(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    _set_accounts_env(monkeypatch, tmp_path / "empty.sqlite3")
    app = create_app(root)
    assert ac.install_accounts_access(app, root) is True
    client = app.test_client()
    page = client.get("/login")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "当前还没有任何账号" in html
    assert "首次使用：创建 OP（群主）" in html
    assert "仅命令行" not in html
    for field in ('name="username"', 'name="display_name"', 'name="password"',
                  'name="confirm_password"'):
        assert field in html
    st = client.get("/api/auth/status").get_json()
    assert st["authenticated"] is False and st.get("needs_setup") is True
    r = client.post("/api/auth/login", json={"username": "admin", "password": "a" * 20},
                    headers=ORIGIN)
    assert r.status_code == 401
    assert r.get_json()["error_code"] == "account_invalid_credentials"
    # 未鉴权不能通过 HTTP 创建账号 / 初始化管理员
    assert client.post("/api/accounts", json={}).status_code == 401
    assert client.post("/api/auth/init_admin", json={}).status_code in (401, 404, 405)


# ---------------------------------------------------------------------------
# 2b) 首次使用向导：空库 + 本机 localhost 创建第一个 OP（群主）
# ---------------------------------------------------------------------------
def test_setup_local_flow_success_duplicate_and_audit(empty_accounts_project):
    app = empty_accounts_project["app"]
    store = empty_accounts_project["store"]
    events = empty_accounts_project["events"]
    client = app.test_client()
    page = client.get("/login")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "首次使用：创建 OP（群主）" in html and "仅命令行" not in html
    setup_pw = "Owner-Setup-Pass-1!"
    valid = {"username": "setupowner", "display_name": "首任群主",
             "password": setup_pw, "confirm_password": setup_pw}
    # Origin 缺失 / 端口不同：403，且不创建账号
    r = client.post("/api/auth/setup", json=valid)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_cross_origin_blocked"
    r = client.post("/api/auth/setup", json=valid,
                    headers={"Origin": "http://localhost:9999"})
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_cross_origin_blocked"
    assert store.count_users() == 0
    # 弱密码 / 两次不一致：400，且不创建账号；不回显密码
    weak = {"username": "setupowner", "password": "short-1",
            "confirm_password": "short-1"}
    r = client.post("/api/auth/setup", json=weak, headers=ORIGIN)
    assert r.status_code == 400 and r.get_json()["error_code"] == "account_password_too_weak"
    assert "short-1" not in r.get_data(as_text=True)
    mismatch = {"username": "setupowner", "password": setup_pw,
                "confirm_password": setup_pw + "x"}
    r = client.post("/api/auth/setup", json=mismatch, headers=ORIGIN)
    assert r.status_code == 400 and r.get_json()["error_code"] == "account_password_mismatch"
    assert setup_pw not in r.get_data(as_text=True)
    assert store.count_users() == 0
    # 成功：创建唯一 owner，自动登录（session + csrf cookie 与登录相同）
    r = client.post("/api/auth/setup", json=valid, headers=ORIGIN)
    assert r.status_code == 200, r.get_data(as_text=True)
    data = r.get_json()
    assert data["ok"] is True and data["next"] == "/"
    assert data["user"]["role"] == "owner" and data["user"]["username"] == "setupowner"
    assert data["user"]["display_name"] == "首任群主"
    assert setup_pw not in r.get_data(as_text=True)
    assert "pbkdf2" not in r.get_data(as_text=True).lower()
    cookie = _find_set_cookie(r, INSECURE_COOKIE)
    assert cookie is not None and "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Path=/" in cookie and "Secure" not in cookie
    csrf_cookie = _find_set_cookie(r, ac.CSRF_COOKIE_NAME)
    assert csrf_cookie is not None and "HttpOnly" not in csrf_cookie
    st = client.get("/api/auth/status").get_json()
    assert st["authenticated"] is True
    assert st["user"]["role"] == "owner" and st["user"]["username"] == "setupowner"
    assert st["csrf_token"] and not st.get("needs_setup")
    # 已是 owner：受保护 API 与 /accounts 页面都可访问
    assert client.get("/api/status").status_code == 200
    assert client.get("/api/accounts").status_code == 200
    assert client.get("/accounts").status_code == 200
    # 有账号后：新访客只看到普通登录，不再出现创建 OP 表单
    anon = app.test_client()
    lp = anon.get("/login")
    assert lp.status_code == 200
    login_html = lp.get_data(as_text=True)
    assert "首次使用：创建 OP（群主）" not in login_html
    assert 'name="confirm_password"' not in login_html
    assert "登录 LabScope" in login_html
    # 第二次 setup（即使带合法 Origin 与强密码）→ 409，仍只有一个 owner
    r = anon.post("/api/auth/setup", json={
        "username": "secondowner", "password": "Second-Owner-Pass-2!",
        "confirm_password": "Second-Owner-Pass-2!"}, headers=ORIGIN)
    assert r.status_code == 409 and r.get_json()["error_code"] == "account_setup_already_done"
    users = store.list_users()
    assert len(users) == 1 and users[0]["role"] == "owner"
    # 审计：account_setup 事件 + 对象摘要；密码/哈希绝不出现
    setup_events = [e for e in events if e["event"] == "account_setup"]
    assert len(setup_events) == 1
    ev = setup_events[0]
    assert ev["status"] == "success"
    assert ev["actor"]["username"] == "setupowner" and ev["target"]["username"] == "setupowner"
    assert "OP" in ev["summary"]
    blob = json.dumps(events, ensure_ascii=False, default=str)
    assert setup_pw not in blob and "pbkdf2_sha256$" not in blob
    assert "Second-Owner-Pass-2!" not in blob


def test_setup_rejected_for_non_local_host_or_remote(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    db_path = tmp_path / "accounts_r906_setup_remote.sqlite3"
    _set_accounts_env(monkeypatch, db_path)
    monkeypatch.setenv("SAFETY_ALLOWED_HOSTS", "127.0.0.1,localhost,labscope.example")
    app = create_app(root)
    assert ac.install_accounts_access(app, root) is True
    store = ac.AccountStore(ac.get_db_path(root))
    body = {"username": "setupowner", "password": "Owner-Setup-Pass-1!",
            "confirm_password": "Owner-Setup-Pass-1!"}
    # Host 非回环（经隧道域名）：不显示 setup 表单，POST 403 local_only
    remote = app.test_client()
    page = remote.get("/login", base_url="http://labscope.example")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "首次使用：创建 OP（群主）" not in html
    assert 'name="confirm_password"' not in html
    assert "当前还没有任何账号" in html and "请管理员" in html
    r = remote.post("/api/auth/setup", json=body,
                    headers={"Origin": "http://labscope.example"},
                    base_url="http://labscope.example")
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_setup_local_only"
    assert store.count_users() == 0
    # Host 看起来是 localhost，但 remote_addr 非回环：同样 403
    r = app.test_client().post("/api/auth/setup", json=body, headers=ORIGIN,
                               environ_base={"REMOTE_ADDR": "203.0.113.9"})
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_setup_local_only"
    assert store.count_users() == 0
    # 同一 app 上真正的本机请求仍显示 setup（证明上面不是全局禁用）
    local = app.test_client().get("/login").get_data(as_text=True)
    assert "首次使用：创建 OP（群主）" in local

    # 8011 隧道子进程：即使伪造 Host localhost + remote_addr 回环，也一律拒绝 setup
    monkeypatch.setenv("SAFETY_REMOTE_TUNNEL_CHILD", "1")
    tunnel = app.test_client()
    tpage = tunnel.get("/login").get_data(as_text=True)
    assert "首次使用：创建 OP（群主）" not in tpage
    assert 'name="confirm_password"' not in tpage
    assert "当前还没有任何账号" in tpage and "请管理员" in tpage
    r = tunnel.post("/api/auth/setup", json=body, headers=ORIGIN)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_setup_local_only"
    assert store.count_users() == 0


def test_setup_concurrent_two_requests_only_one_owner(empty_accounts_project):
    app = empty_accounts_project["app"]
    store = empty_accounts_project["store"]
    events = empty_accounts_project["events"]
    pw = "Concurrent-Setup-Pass-1!"
    barrier = threading.Barrier(2)
    results: list = []
    lock = threading.Lock()

    def _worker(i):
        client = app.test_client()
        barrier.wait()
        r = client.post("/api/auth/setup", json={
            "username": "boss%d" % i, "password": pw, "confirm_password": pw,
        }, headers=ORIGIN)
        with lock:
            results.append((r.status_code, r.get_json()))

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    statuses = sorted(code for code, _data in results)
    assert statuses == [200, 409], results
    loser = next(data for code, data in results if code == 409)
    assert loser["error_code"] == "account_setup_already_done"
    users = store.list_users()
    assert len(users) == 1 and users[0]["role"] == "owner"
    assert sum(1 for u in users if u["role"] == "owner") == 1
    assert sum(1 for e in events if e["event"] == "account_setup") == 1


# ---------------------------------------------------------------------------
# 3) 登录错误统一 / 成功 / cookie 属性 / CSRF token 只在已登录 status
# ---------------------------------------------------------------------------
def test_login_errors_uniform_success_cookie_and_status(accounts_project):
    app = accounts_project["app"]
    anon = app.test_client()
    st = anon.get("/api/auth/status")
    assert st.status_code == 200
    assert st.get_json() == {"ok": True, "enabled": True, "authenticated": False}
    assert "csrf_token" not in st.get_data(as_text=True)

    bad_existing, r1 = _login(app, ADMIN_USERNAME, "wrong-password-123")
    bad_unknown, r2 = _login(app, "no-such-user-xyz", "wrong-password-123")
    assert r1.status_code == 401 and r2.status_code == 401
    assert r1.get_json() == r2.get_json()
    assert r1.get_json()["error"] == "用户名或密码错误"
    assert r1.get_json()["error_code"] == "account_invalid_credentials"
    assert "pbkdf2" not in r1.get_data(as_text=True).lower()
    assert _find_set_cookie(r1, INSECURE_COOKIE) is None

    client, resp = _login(app, ADMIN_USERNAME, ADMIN_PASSWORD)
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True, "next": "/"}
    cookie = _find_set_cookie(resp, INSECURE_COOKIE)
    assert cookie is not None
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Path=/" in cookie
    assert "Secure" not in cookie and "Domain=" not in cookie
    # 登录响应本身不泄露 csrf；只有已登录用户调用 status 才拿到
    assert "csrf_token" not in resp.get_data(as_text=True)

    status = client.get("/api/auth/status").get_json()
    assert status["authenticated"] is True and status["enabled"] is True
    user = status["user"]
    assert user["id"] == accounts_project["admin"]["id"]
    assert user["username"] == ADMIN_USERNAME and user["display_name"] == ADMIN_DISPLAY
    assert user["role"] == "owner"
    assert "password_hash" not in status and "password" not in user
    csrf = status["csrf_token"]
    assert isinstance(csrf, str) and len(csrf) >= 32
    assert status["expires_in_seconds"] > 0 and status["idle_seconds"] == 28800
    assert status["absolute_seconds"] == 86400
    # CSRF cookie 给前端 fetch wrapper 用：JS 可读、SameSite=Lax、无 HttpOnly
    csrf_cookie = _find_set_cookie(client.get("/api/auth/status"), ac.CSRF_COOKIE_NAME)
    assert csrf_cookie is not None
    assert csrf_cookie.startswith(ac.CSRF_COOKIE_NAME + "=" + csrf)
    assert "HttpOnly" not in csrf_cookie and "SameSite=Lax" in csrf_cookie
    # 登录后的普通既有 API 可访问
    assert client.get("/api/status").status_code == 200


def test_secure_cookie_names_and_flags(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    _set_accounts_env(monkeypatch, tmp_path / "secure.sqlite3", secure="1")
    app = create_app(root)
    assert ac.install_accounts_access(app, root) is True
    store = ac.AccountStore(ac.get_db_path(root))
    admin = store.create_user(ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_DISPLAY, role="admin")
    assert admin["role"] == "admin"
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
                       headers={"Origin": "https://localhost"}, base_url="https://localhost")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    cookie = _find_set_cookie(resp, ac.COOKIE_NAME_SECURE)
    assert cookie is not None
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Path=/" in cookie and "Domain=" not in cookie
    assert _find_set_cookie(resp, ac.COOKIE_NAME_INSECURE) is None
    csrf_cookie = _find_set_cookie(resp, ac.CSRF_COOKIE_NAME)
    assert csrf_cookie is not None and "Secure" in csrf_cookie and "HttpOnly" not in csrf_cookie
    st = client.get("/api/auth/status", base_url="https://localhost").get_json()
    assert st["authenticated"] is True


# ---------------------------------------------------------------------------
# 4) CSRF / CSRF cookie 清理 / logout
# ---------------------------------------------------------------------------
def test_csrf_required_and_cookie_cleanup(accounts_project):
    app = accounts_project["app"]
    client, csrf = _login_ok(app, ADMIN_USERNAME, ADMIN_PASSWORD)
    payload = {"username": "csrf-new", "password": "Csrf-New-Pass-1!"}
    r = _post_json(client, "/api/accounts", payload)  # 无 header
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_csrf_invalid"
    r = _post_json(client, "/api/accounts", payload, csrf="wrong-token")
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_csrf_invalid"
    # 正确 header 通过门禁（空 body 400 而非 403/200）
    r = _post_json(client, "/api/accounts", {}, csrf=csrf)
    assert r.status_code == 400
    # 正确 header + 合法 body → 201
    r = _post_json(client, "/api/accounts", payload, csrf=csrf)
    assert r.status_code == 201 and r.get_json()["ok"] is True
    # GET 不需要 CSRF
    assert client.get("/api/accounts").status_code == 200
    # 正确 header 的登出 → 200
    resp = _post_json(client, "/api/auth/logout", {}, csrf=csrf)
    assert resp.status_code == 200 and resp.get_json()["ok"] is True
    cleared = _find_set_cookie(resp, ac.CSRF_COOKIE_NAME)
    assert cleared is not None and "Max-Age=0" in cleared
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/auth/status").get_json()["authenticated"] is False


def test_logout_revokes_stolen_cookie_replay(accounts_project):
    app = accounts_project["app"]
    db = accounts_project["db_path"]
    client, csrf = _login_ok(app, MEMBER_USERNAME, MEMBER_PASSWORD)
    raw_cookie = client.get_cookie(INSECURE_COOKIE).value
    with client.session_transaction() as sess:
        raw_sid = sess["accounts_sid"]
    sid_hash = hashlib.sha256(raw_sid.encode("utf-8")).hexdigest()
    assert _session_row(db, sid_hash)["revoked_at"] is None
    assert _post_json(client, "/api/auth/logout", {}, csrf=csrf).status_code == 200
    row = _session_row(db, sid_hash)
    assert row is not None and row["revoked_at"] is not None
    replay = app.test_client()
    r = replay.get("/api/status", headers={"Cookie": "%s=%s" % (INSECURE_COOKIE, raw_cookie)})
    assert r.status_code == 401
    assert replay.get("/api/auth/status", headers={
        "Cookie": "%s=%s" % (INSECURE_COOKIE, raw_cookie)}).get_json()["authenticated"] is False


# ---------------------------------------------------------------------------
# 5) 会话存储哈希 / 空闲与绝对过期 / session_version / 滑动续期
# ---------------------------------------------------------------------------
def test_session_db_hash_sliding_expiry_and_version_revoke(accounts_project):
    app = accounts_project["app"]
    db = accounts_project["db_path"]
    member_id = accounts_project["member"]["id"]
    client, _ = _login_ok(app, MEMBER_USERNAME, MEMBER_PASSWORD)
    with client.session_transaction() as sess:
        raw_sid = sess["accounts_sid"]
    sid_hash = hashlib.sha256(raw_sid.encode("utf-8")).hexdigest()
    assert len(raw_sid) >= 43
    row = _session_row(db, sid_hash)
    assert row is not None and row["sid_hash"] == sid_hash and row["sid_hash"] != raw_sid
    import sqlite3
    conn = sqlite3.connect(str(db))
    try:
        assert conn.execute("SELECT COUNT(*) FROM sessions WHERE sid_hash=?", (raw_sid,)).fetchone()[0] == 0
        ph = conn.execute("SELECT password_hash FROM users WHERE id=?", (member_id,)).fetchone()[0]
        assert ph.startswith("pbkdf2_sha256$600000$")
        _, its, salt_hex, digest_hex = ph.split("$", 3)
        assert int(its) == 600000 and len(bytes.fromhex(salt_hex)) == 16
        assert len(bytes.fromhex(digest_hex)) == 32
        assert MEMBER_PASSWORD not in ph
    finally:
        conn.close()
    assert client.get("/api/auth/status").get_json()["authenticated"] is True
    row2 = _session_row(db, sid_hash)
    assert row2["last_seen_at"] >= row["last_seen_at"]
    assert row2["idle_expires_at"] >= row["idle_expires_at"]

    # 空闲过期
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("UPDATE sessions SET idle_expires_at=? WHERE sid_hash=?", (time.time() - 5, sid_hash))
        conn.commit()
    finally:
        conn.close()
    assert client.get("/api/status").status_code == 401
    assert _session_row(db, sid_hash)["revoked_at"] is not None
    assert client.get("/api/auth/status").get_json()["authenticated"] is False

    # 绝对过期（即使空闲时间还很长）
    client2, _ = _login_ok(app, MEMBER_USERNAME, MEMBER_PASSWORD)
    with client2.session_transaction() as sess:
        sid2 = sess["accounts_sid"]
    h2 = hashlib.sha256(sid2.encode("utf-8")).hexdigest()
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("UPDATE sessions SET idle_expires_at=?, absolute_expires_at=? WHERE sid_hash=?",
                     (time.time() + 3600, time.time() - 5, h2))
        conn.commit()
    finally:
        conn.close()
    assert client2.get("/api/status").status_code == 401
    assert _session_row(db, h2)["revoked_at"] is not None

    # 只提升 users.session_version（不显式写 revoked_at）也必须立即失效
    client3, _ = _login_ok(app, MEMBER_USERNAME, MEMBER_PASSWORD)
    with client3.session_transaction() as sess:
        sid3 = sess["accounts_sid"]
    h3 = hashlib.sha256(sid3.encode("utf-8")).hexdigest()
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("UPDATE users SET session_version=session_version+1 WHERE id=?", (member_id,))
        conn.commit()
    finally:
        conn.close()
    assert client3.get("/api/auth/status").get_json()["authenticated"] is False
    assert _session_row(db, h3)["revoked_at"] is not None


# ---------------------------------------------------------------------------
# 6) 禁用 / 重置 / 降权立即 revoke
# ---------------------------------------------------------------------------
def test_disable_reset_role_change_revoke_sessions_immediately(accounts_project):
    app = accounts_project["app"]
    store = accounts_project["store"]
    db = accounts_project["db_path"]
    admin_id = accounts_project["admin"]["id"]
    member_id = accounts_project["member"]["id"]
    admin, admin_csrf = _login_ok(app, ADMIN_USERNAME, ADMIN_PASSWORD)
    member, _ = _login_ok(app, MEMBER_USERNAME, MEMBER_PASSWORD)
    old_member_cookie = member.get_cookie(INSECURE_COOKIE).value
    with member.session_transaction() as sess:
        old_member_sid = sess["accounts_sid"]
    old_member_hash = hashlib.sha256(old_member_sid.encode("utf-8")).hexdigest()
    assert member.get("/api/auth/status").get_json()["authenticated"] is True

    # 禁用
    r = _patch_json(admin, "/api/accounts/%d" % member_id, {"enabled": False}, admin_csrf)
    assert r.status_code == 200 and r.get_json()["user"]["enabled"] is False
    assert member.get("/api/status").status_code == 401
    assert _session_row(db, old_member_hash)["revoked_at"] is not None
    r = _post_json(app.test_client(), "/api/auth/login",
                   {"username": MEMBER_USERNAME, "password": MEMBER_PASSWORD})
    assert r.status_code == 401
    # 重新启用后旧会话仍不可用，旧密码可重新登录
    r = _patch_json(admin, "/api/accounts/%d" % member_id, {"enabled": True}, admin_csrf)
    assert r.status_code == 200 and r.get_json()["user"]["enabled"] is True
    replay = app.test_client()
    assert replay.get("/api/status", headers={
        "Cookie": "%s=%s" % (INSECURE_COOKIE, old_member_cookie)}).status_code == 401
    member2, _ = _login_ok(app, MEMBER_USERNAME, MEMBER_PASSWORD)

    # 重置密码 → 该用户全部会话立即失效，旧密码失败、新密码成功
    with member2.session_transaction() as sess:
        sid2 = sess["accounts_sid"]
    h2 = hashlib.sha256(sid2.encode("utf-8")).hexdigest()
    new_password = "Member-New-Pass-9!"
    r = _post_json(admin, "/api/accounts/%d/reset_password" % member_id,
                   {"password": new_password}, admin_csrf)
    assert r.status_code == 200 and "password" not in r.get_json()
    assert member2.get("/api/status").status_code == 401
    assert _session_row(db, h2)["revoked_at"] is not None
    assert _login(app, MEMBER_USERNAME, MEMBER_PASSWORD)[1].status_code == 401
    member3, _ = _login_ok(app, MEMBER_USERNAME, new_password)
    st = member3.get("/api/auth/status").get_json()
    assert st["user"]["must_change_password"] is False
    # 成员不能访问管理员 API
    r = member3.get("/api/accounts")
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_admin_required"
    # 成员也不能写管理员 API
    r = _post_json(member3, "/api/accounts", {"username": "zzz", "password": "Zzz-Pass-12345!"},
                   st["csrf_token"])
    assert r.status_code == 403

    # 降权另一名管理员：其会话立即失效，之后不再有 admin 权限
    admin2 = store.create_user("admin02", "Admin2-Pass-1234!", "二号管理员", role="admin")
    admin2_client, admin2_csrf = _login_ok(app, "admin02", "Admin2-Pass-1234!")
    with admin2_client.session_transaction() as sess:
        sid_a2 = sess["accounts_sid"]
    h_a2 = hashlib.sha256(sid_a2.encode("utf-8")).hexdigest()
    r = _patch_json(admin, "/api/accounts/%d" % admin2["id"], {"role": "member"}, admin_csrf)
    assert r.status_code == 200 and r.get_json()["user"]["role"] == "member"
    assert admin2_client.get("/api/status").status_code == 401
    assert _session_row(db, h_a2)["revoked_at"] is not None
    admin2_again, csrf_a2 = _login_ok(app, "admin02", "Admin2-Pass-1234!")
    r = admin2_again.get("/api/accounts")
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_admin_required"


# ---------------------------------------------------------------------------
# 7) 最后 admin 保护 / 自我禁用 / 自我降权
# ---------------------------------------------------------------------------
def test_last_admin_and_self_protection(accounts_project):
    app = accounts_project["app"]
    store = accounts_project["store"]
    admin_id = accounts_project["admin"]["id"]
    admin_client, csrf = _login_ok(app, ADMIN_USERNAME, ADMIN_PASSWORD)

    r = _patch_json(admin_client, "/api/accounts/%d" % admin_id, {"enabled": False}, csrf)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_self_forbidden"
    r = _patch_json(admin_client, "/api/accounts/%d" % admin_id, {"role": "member"}, csrf)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_self_forbidden"
    still = store.get_user(admin_id)
    assert still["enabled"] is True and still["role"] == "owner"

    # 绕过 HTTP 的 store 调用同样不能拿掉最后一名启用 owner
    with pytest.raises(ac.LastAdminError):
        store.set_enabled(admin_id, False)
    with pytest.raises(ac.LastAdminError):
        store.set_role(admin_id, "member")
    assert store.get_user(admin_id)["enabled"] is True
    assert store.get_user(admin_id)["role"] == "owner"

    # 增加第二名管理员后，可以禁用第二名；此后 owner 仍是最后一名启用 owner
    r = _post_json(admin_client, "/api/accounts", {
        "username": "admin03", "password": "Admin3-Pass-1234!", "role": "admin",
    }, csrf)
    assert r.status_code == 201
    admin3_id = r.get_json()["user"]["id"]
    r = _patch_json(admin_client, "/api/accounts/%d" % admin3_id, {"enabled": False}, csrf)
    assert r.status_code == 200 and r.get_json()["user"]["enabled"] is False
    with pytest.raises(ac.LastAdminError):
        store.set_enabled(admin_id, False)
    assert store.get_user(admin_id)["enabled"] is True


# ---------------------------------------------------------------------------
# 8) 管理员账号 API / 无密码泄露 / 审计 sink（含晚注册）/ 秘密扫描
# ---------------------------------------------------------------------------
def test_accounts_api_audit_events_and_no_secret_leak(accounts_project):
    app = accounts_project["app"]
    events = accounts_project["events"]
    # 晚注册一个 sink：模块已加载并安装之后才设置，也必须能收到事件
    late_events: list = []
    late = ac.register_audit_sink(lambda event, **kw: late_events.append({"event": event, **kw}))

    # 失败 + 成功登录（成功不抹掉 IP 维度已记录的失败）
    _, bad = _login(app, ADMIN_USERNAME, "Definitely-Wrong-99!")
    assert bad.status_code == 401
    admin, csrf = _login_ok(app, ADMIN_USERNAME, ADMIN_PASSWORD)
    accounts_text = admin.get("/api/accounts").get_data(as_text=True)
    assert "pbkdf2_sha256" not in accounts_text and "password_hash" not in accounts_text
    parsed = json.loads(accounts_text)
    assert parsed["ok"] is True and len(parsed["accounts"]) == 2
    for item in parsed["accounts"]:
        assert set(("id", "username", "display_name", "role", "enabled")) <= set(item)
        assert "password" not in item and "password_hash" not in item

    new_pw = "NewMember-Pass-1!"
    r = _post_json(admin, "/api/accounts", {
        "username": "newmember", "password": new_pw, "display_name": "新成员", "role": "member",
    }, csrf)
    assert r.status_code == 201
    created = r.get_json()["user"]
    assert created["username"] == "newmember" and created["role"] == "member"
    assert new_pw not in r.get_data(as_text=True) and "pbkdf2" not in r.get_data(as_text=True)
    r = _patch_json(admin, "/api/accounts/%d" % created["id"], {"display_name": "改名成员"}, csrf)
    assert r.status_code == 200 and r.get_json()["user"]["display_name"] == "改名成员"
    created = r.get_json()["user"]
    # 大小写不敏感重名 / 弱密码
    r = _post_json(admin, "/api/accounts", {"username": "NewMember", "password": new_pw}, csrf)
    assert r.status_code == 409 and r.get_json()["error_code"] == "account_username_taken"
    weak_pw = "short-11ch!"
    assert len(weak_pw) == 11
    r = _post_json(admin, "/api/accounts",
                   {"username": "weakuser", "password": weak_pw}, csrf)
    assert r.status_code == 400 and r.get_json()["error_code"] == "account_password_too_weak"
    assert weak_pw not in r.get_data(as_text=True)
    # GET 也不能回显哈希；reset_password 不回显密码
    assert "pbkdf2" not in admin.get("/api/accounts").get_data(as_text=True)
    reset_pw = "Reset-Pass-New-2!"
    r = _post_json(admin, "/api/accounts/%d/reset_password" % created["id"],
                   {"password": reset_pw}, csrf)
    assert r.status_code == 200
    assert reset_pw not in r.get_data(as_text=True) and "pbkdf2" not in r.get_data(as_text=True)
    # 被重置用户旧密码不行、新密码可以
    assert _login(app, "newmember", new_pw)[1].status_code == 401
    new_client, new_csrf = _login_ok(app, "newmember", reset_pw)
    assert new_client.get("/api/accounts").status_code == 403
    _post_json(new_client, "/api/auth/logout", {}, new_csrf)

    # 登出
    assert _post_json(admin, "/api/auth/logout", {}, csrf).status_code == 200
    # 审计事件（通用 sink + 晚注册 sink 都收到）
    names = [e["event"] for e in events]
    for wanted in ("login_failed", "login_success", "account_created", "account_updated",
                   "account_password_reset", "logout"):
        assert wanted in names, names
    assert any(e["event"] == "login_success" and e.get("actor", {}).get("id")
               == accounts_project["admin"]["id"] for e in events)
    assert any(e["event"] == "account_created" and e.get("target", {}).get("username") == "newmember"
               for e in events)
    assert any(e["event"] == "account_password_reset"
               and e.get("target", {}).get("username") == "newmember" for e in events)
    assert any(e["event"] == "login_failed" and e.get("status") == "failure"
               and e.get("actor") is None for e in events)
    assert [e["event"] for e in late_events]  # 晚注册的 sink 也收到事件

    # 所有审计事件中绝不能出现密码明文 / PBKDF2 哈希 / cookie / sid / csrf / session_secret
    blob = json.dumps(events, ensure_ascii=False, default=str)
    blob += "\n" + json.dumps(late_events, ensure_ascii=False, default=str)
    secrets_to_scan = [ADMIN_PASSWORD, MEMBER_PASSWORD, new_pw, reset_pw, "short-11ch!",
                       "pbkdf2_sha256$", "session_secret"]
    for secret in secrets_to_scan:
        assert secret not in blob, secret

    def _walk_keys(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                yield k
                yield from _walk_keys(v)
        elif isinstance(obj, list):
            for item in obj:
                yield from _walk_keys(item)

    keys = set(_walk_keys(events)) | set(_walk_keys(late_events))
    for forbidden in ("password", "password_hash", "csrf_token", "csrf", "sid", "sid_hash",
                      "cookie", "session_secret"):
        assert forbidden not in keys, forbidden
    late_unregister = late
    late_unregister()
    # 原 fixture sink 在 `events` 里，事件 actor 不应含密码相关字段
    assert all("password_hash" not in (e.get("actor") or {}) for e in events)


# ---------------------------------------------------------------------------
# 9) 严格 Origin / safe next / 公开 origin 配置
# ---------------------------------------------------------------------------
def test_login_origin_strict_and_safe_next(accounts_project):
    app = accounts_project["app"]
    client = app.test_client()
    body = {"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    for headers in ({}, {"Origin": "null"}, {"Origin": "http://localhost:9999"},
                    {"Origin": "https://localhost"}, {"Origin": "https://evil.example"},
                    {"Origin": "http://localhost", "Sec-Fetch-Site": "cross-site"}):
        r = client.post("/api/auth/login", json=body, headers=headers)
        # 最后一个是同源 Origin：Sec-Fetch-Site 不是我们的门禁项，允许；其余都必须 403
        if headers.get("Sec-Fetch-Site"):
            assert r.status_code == 200
        else:
            assert r.status_code == 403, (headers, r.status_code)
            # 被 guard_local_host 先拦的 Origin 没有 error_code；落到登录门禁的必须是我们的一致错误码
            payload = r.get_json() or {}
            if "error_code" in payload:
                assert payload["error_code"] == "account_cross_origin_blocked"
    # Referer 回退：跨站 Referer 拒绝，未带 Origin 的合法 Referer 允许
    assert client.post("/api/auth/login", json=body,
                       headers={"Referer": "https://evil.example/x"}).status_code == 403
    r = client.post("/api/auth/login", json=body, headers={"Referer": "http://localhost/"})
    assert r.status_code == 200

    # next 只允许站内相对路径
    for hostile in ("https://evil.example/", "//evil.example/x", "\\\\evil.example\\x",
                    "/login?next=/x"):
        r = client.post("/api/auth/login", json={**body, "next": hostile}, headers=ORIGIN)
        assert r.status_code == 200, r.get_data(as_text=True)
        assert r.get_json()["next"] == "/", hostile
    r = client.post("/api/auth/login", json={**body, "next": "/api/status?x=1"}, headers=ORIGIN)
    assert r.get_json()["next"] == "/api/status?x=1"
    r = client.get("/login?next=https%3A%2F%2Fevil.example%2F")
    assert r.status_code == 302 and "evil.example" not in r.headers.get("Location", "")


def test_public_origin_env_exact_match(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    _set_accounts_env(monkeypatch, tmp_path / "origin.sqlite3")
    monkeypatch.setenv("SAFETY_REMOTE_PUBLIC_ORIGIN", "https://labscope.example")
    monkeypatch.setenv("SAFETY_ALLOWED_HOSTS", "127.0.0.1,localhost,labscope.example")
    app = create_app(root)
    assert ac.install_accounts_access(app, root) is True
    store = ac.AccountStore(ac.get_db_path(root))
    store.create_user(ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_DISPLAY, role="admin")
    client = app.test_client()
    body = {"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    bad = client.post("/api/auth/login", json=body,
                      headers={"Origin": "http://labscope.example"},
                      base_url="https://labscope.example")
    assert bad.status_code == 403
    bad2 = client.post("/api/auth/login", json=body,
                       headers={"Origin": "https://labscope.example:8443"},
                       base_url="https://labscope.example")
    assert bad2.status_code == 403
    ok = client.post("/api/auth/login", json=body,
                     headers={"Origin": "https://labscope.example"},
                     base_url="https://labscope.example")
    assert ok.status_code == 200
    # 公网 origin 精确匹配后，即使内部 Host 不同也按配置判断
    ok2 = client.post("/api/auth/login", json=body,
                      headers={"Origin": "https://labscope.example"},
                      base_url="https://localhost")
    assert ok2.status_code == 200


# ---------------------------------------------------------------------------
# 10) 登录限流（IP 与 IP+用户名各 5 次失败/10 分钟；无全站锁、无裸用户名跨 IP 锁）
# ---------------------------------------------------------------------------
def test_login_rate_limit_ip_and_atomic_concurrency(accounts_project):
    app = accounts_project["app"]
    ip = {"REMOTE_ADDR": "203.0.113.50"}
    for _ in range(5):
        r = app.test_client().post("/api/auth/login",
                                   json={"username": ADMIN_USERNAME, "password": "wrong-pass-123"},
                                   headers=ORIGIN, environ_base=ip)
        assert r.status_code == 401
    r = app.test_client().post("/api/auth/login",
                               json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
                               headers=ORIGIN, environ_base=ip)
    assert r.status_code == 429
    assert r.get_json()["error_code"] == "account_too_many_attempts"
    assert "Retry-After" in r.headers
    # 同一 admin 用户名从另一个 IP 仍能正确登录（没有裸用户名跨 IP 锁）
    other_admin = app.test_client().post(
        "/api/auth/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
        headers=ORIGIN, environ_base={"REMOTE_ADDR": "203.0.113.52"})
    assert other_admin.status_code == 200, other_admin.get_data(as_text=True)
    # 另一个 IP + 另一个用户名也不受连坐
    ok = app.test_client().post("/api/auth/login",
                                json={"username": MEMBER_USERNAME, "password": MEMBER_PASSWORD},
                                headers=ORIGIN, environ_base={"REMOTE_ADDR": "203.0.113.51"})
    assert ok.status_code == 200

    # 并发同一 IP/用户：恰好 5 个拿到尝试配额，其余被拒
    limiter = ac.LoginRateLimiter()
    barrier = threading.Barrier(12)
    results: list = []
    lock = threading.Lock()

    def _worker():
        barrier.wait()
        allowed, _retry = limiter.acquire("198.51.100.7", "sameuser")
        with lock:
            results.append(allowed)

    threads = [threading.Thread(target=_worker) for _ in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sum(1 for x in results if x) == 5
    assert sum(1 for x in results if not x) == 7

    # 不再有全站 20 次锁：20 个不同 IP 各失败一次同一用户名后，新 IP 的该用户仍可登录
    limiter2 = ac.LoginRateLimiter()
    for i in range(20):
        allowed, _ = limiter2.acquire("10.0.0.%d" % i, "shared-admin")
        assert allowed is True
        limiter2.failed("10.0.0.%d" % i, "shared-admin")
    fresh, _retry = limiter2.acquire("10.9.9.9", "shared-admin")
    assert fresh is True
    limiter2.succeeded("10.9.9.9", "shared-admin")
    # IP 维度仍生效：同 IP 打满后，换其它用户名也暂时被这个 IP 连坐（仅该 IP）
    limiter3 = ac.LoginRateLimiter()
    for _ in range(5):
        allowed, _ = limiter3.acquire("192.0.2.9", "victim-admin")
        assert allowed is True
        limiter3.failed("192.0.2.9", "victim-admin")
    blocked, retry = limiter3.acquire("192.0.2.9", "other-user")
    assert blocked is False and retry > 0
    other_ip, _ = limiter3.acquire("192.0.2.10", "other-user")
    assert other_ip is True


# ---------------------------------------------------------------------------
# 11) 自改密码（可选接口）
# ---------------------------------------------------------------------------
def test_change_password_revokes_and_requires_relogin(accounts_project):
    app = accounts_project["app"]
    client, csrf = _login_ok(app, MEMBER_USERNAME, MEMBER_PASSWORD)
    r = _post_json(client, "/api/auth/change_password",
                   {"current_password": "wrong-current-123", "new_password": "Another-Pass-456!"},
                   csrf)
    assert r.status_code == 400
    assert r.get_json()["error_code"] == "account_current_password_invalid"
    assert client.get("/api/auth/status").get_json()["authenticated"] is True
    new_pw = "Another-Pass-456!"
    r = _post_json(client, "/api/auth/change_password",
                   {"current_password": MEMBER_PASSWORD, "new_password": new_pw}, csrf)
    assert r.status_code == 200
    changed = r.get_json()
    # 其它设备/旧会话撤销；当前端在同一次响应里拿到续期的新会话与新 CSRF。
    assert changed["authenticated"] is True and changed["reauth_required"] is False
    assert changed["csrf_token"] and changed["csrf_token"] != csrf
    assert client.get("/api/auth/status").get_json()["authenticated"] is True
    assert client.get("/api/status").status_code == 200
    # 旧 CSRF 随旧会话失效；新 CSRF 可以继续写。
    r = _post_json(client, "/api/auth/change_password",
                   {"current_password": new_pw, "new_password": "Another-Pass-789!"}, csrf)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_csrf_invalid"
    assert _login(app, MEMBER_USERNAME, MEMBER_PASSWORD)[1].status_code == 401
    _login_ok(app, MEMBER_USERNAME, new_pw)
    # 弱新密码被拒绝且不撤销当前会话
    client2, csrf2 = _login_ok(app, MEMBER_USERNAME, new_pw)
    weak = "too-short-1"
    assert len(weak) < 12
    r = _post_json(client2, "/api/auth/change_password",
                   {"current_password": new_pw, "new_password": weak}, csrf2)
    assert r.status_code == 400 and r.get_json()["error_code"] == "account_password_too_weak"
    assert client2.get("/api/auth/status").get_json()["authenticated"] is True


# ---------------------------------------------------------------------------
# 11b) must_change_password 强制门禁 / 改密成功后清 flag
# ---------------------------------------------------------------------------
def test_must_change_password_gate_and_clear_after_change(accounts_project):
    app = accounts_project["app"]
    store = accounts_project["store"]
    member_id = accounts_project["member"]["id"]
    admin, admin_csrf = _login_ok(app, ADMIN_USERNAME, ADMIN_PASSWORD)
    first_pw = "First-Login-Pass-7!"
    r = _post_json(admin, "/api/accounts/%d/reset_password" % member_id,
                   {"password": first_pw, "must_change_password": True}, admin_csrf)
    assert r.status_code == 200
    member, csrf = _login_ok(app, MEMBER_USERNAME, first_pw)
    st = member.get("/api/auth/status").get_json()
    assert st["authenticated"] is True
    assert st["user"]["must_change_password"] is True
    assert st["csrf_token"] == csrf
    # 页面可加载（前端据此弹改密表单），但其它 API 全部被 must-change 门禁拦下
    assert member.get("/").status_code == 200
    for path in ("/api/status", "/api/lab_members", "/api/accounts", "/api/accounts/roster"):
        r = member.get(path)
        assert r.status_code == 403, (path, r.status_code)
        assert r.get_json()["error_code"] == "account_password_change_required"
    # 即使没有 CSRF（写请求）也先命中 must-change 错误码
    r = member.post("/api/accounts", json={})
    assert r.status_code == 403
    assert r.get_json()["error_code"] == "account_password_change_required"
    r = _post_json(member, "/api/accounts", {}, csrf)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_password_change_required"
    # logout 仍被允许（用另开的同 flag 会话验证，主会话留着测改密）
    other, other_csrf = _login_ok(app, MEMBER_USERNAME, first_pw)
    r = _post_json(other, "/api/auth/logout", {}, other_csrf)
    assert r.status_code == 200
    assert other.get("/api/auth/status").get_json()["authenticated"] is False
    # 弱密码被拒，flag 不变
    r = _post_json(member, "/api/auth/change_password",
                   {"current_password": first_pw, "new_password": "too-short"}, csrf)
    assert r.status_code == 400 and r.get_json()["error_code"] == "account_password_too_weak"
    assert store.get_user(member_id)["must_change_password"] is True
    # 成功改密：store 清 flag，全部会话撤销，需重新登录
    second_pw = "After-Change-Pass-8!"
    r = _post_json(member, "/api/auth/change_password",
                   {"current_password": first_pw, "new_password": second_pw}, csrf)
    assert r.status_code == 200 and r.get_json()["reauth_required"] is False
    assert r.get_json()["authenticated"] is True
    assert store.get_user(member_id)["must_change_password"] is False
    # 当前端自动续期后门禁解除，无需重新登录；member 仍不能访问管理员 API。
    assert member.get("/api/status").status_code == 200
    assert member.get("/api/lab_members").status_code == 200
    r = member.get("/api/accounts")
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_admin_required"
    # 新密码可以正常重新登录。
    _login_ok(app, MEMBER_USERNAME, second_pw)


# ---------------------------------------------------------------------------
# 11c) revoke 故障注入：不得吞异常后宣称成功、不得清 cookie
# ---------------------------------------------------------------------------
def test_logout_revoke_failure_returns_503_keeps_session(accounts_project, monkeypatch):
    app = accounts_project["app"]
    db = accounts_project["db_path"]
    client, csrf = _login_ok(app, ADMIN_USERNAME, ADMIN_PASSWORD)
    with client.session_transaction() as sess:
        sid = sess["accounts_sid"]
    sid_hash = hashlib.sha256(sid.encode("utf-8")).hexdigest()
    original = ac.AccountStore.revoke_session_hash

    def _boom(self, sid_hash):
        raise RuntimeError("revoke db down")

    monkeypatch.setattr(ac.AccountStore, "revoke_session_hash", _boom)
    r = _post_json(client, "/api/auth/logout", {}, csrf)
    assert r.status_code == 503
    assert r.get_json()["error_code"] == "account_revoke_failed"
    # 不能清掉会话 cookie
    set_cookies = r.headers.getlist("Set-Cookie")
    assert not any(c.startswith(INSECURE_COOKIE + "=") and
                   ("Max-Age=0" in c or "Expires=Thu, 01 Jan 1970" in c)
                   for c in set_cookies)
    # 旧会话仍然有效，DB 中未撤销
    assert client.get("/api/auth/status").get_json()["authenticated"] is True
    assert _session_row(db, sid_hash)["revoked_at"] is None
    events = accounts_project["events"]
    assert any(e["event"] == "logout" and e.get("status") == "failure"
               and e.get("reason") == "revoke_failed" for e in events)
    # 恢复后可以正常退出
    monkeypatch.setattr(ac.AccountStore, "revoke_session_hash", original)
    assert _post_json(client, "/api/auth/logout", {}, csrf).status_code == 200
    assert _session_row(db, sid_hash)["revoked_at"] is not None


def test_login_old_session_revoke_failure_aborts_without_new_session(accounts_project, monkeypatch):
    import sqlite3

    app = accounts_project["app"]
    db = accounts_project["db_path"]
    admin_id = accounts_project["admin"]["id"]
    client, csrf = _login_ok(app, ADMIN_USERNAME, ADMIN_PASSWORD)
    with client.session_transaction() as sess:
        old_sid = sess["accounts_sid"]
    old_hash = hashlib.sha256(old_sid.encode("utf-8")).hexdigest()

    def _count_sessions():
        conn = sqlite3.connect(str(db))
        try:
            return conn.execute("SELECT COUNT(*) FROM sessions WHERE user_id=?",
                                (admin_id,)).fetchone()[0]
        finally:
            conn.close()

    before = _count_sessions()
    original = ac.AccountStore.revoke_session_hash

    def _boom(self, sid_hash):
        raise RuntimeError("revoke db down")

    monkeypatch.setattr(ac.AccountStore, "revoke_session_hash", _boom)
    r = client.post("/api/auth/login",
                    json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD,
                          "next": "/api/status"}, headers=ORIGIN)
    assert r.status_code == 503
    assert r.get_json()["error_code"] == "account_revoke_failed"
    # 旧会话未被撤销、cookie 未清，也没有签发新会话
    assert client.get("/api/auth/status").get_json()["authenticated"] is True
    assert _session_row(db, old_hash)["revoked_at"] is None
    assert _count_sessions() == before
    events = accounts_project["events"]
    assert any(e["event"] == "login_failed" and e.get("status") == "failure"
               and e.get("reason") == "revoke_failed" for e in events)
    # 恢复后同一会话可正常重新登录（旧会话被撤销、新会话签发）
    monkeypatch.setattr(ac.AccountStore, "revoke_session_hash", original)
    r = client.post("/api/auth/login",
                    json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
                    headers=ORIGIN)
    assert r.status_code == 200
    assert client.get("/api/auth/status").get_json()["authenticated"] is True
    assert _session_row(db, old_hash)["revoked_at"] is not None


# ---------------------------------------------------------------------------
# 12) 与 r904 互斥（fail-closed） / 重复 install 幂等
# ---------------------------------------------------------------------------
def test_r904_conflict_fails_closed_and_reinstall_idempotent(tmp_path, monkeypatch):
    root = tmp_path / "p"
    root.mkdir()
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906", "1")
    monkeypatch.setenv("SAFETY_REMOTE_ACCESS", "1")
    app = Flask(__name__)
    with pytest.raises(ac.AccountsConfigError) as excinfo:
        ac.install_accounts_access(app, root)
    assert "r904" in str(excinfo.value) and "不兼容" in str(excinfo.value)
    # 没有因失败而注册路由
    assert "accounts_r906_login_submit" not in app.view_functions
    assert not ac.get_db_path(root).exists()

    monkeypatch.delenv("SAFETY_REMOTE_ACCESS", raising=False)
    app2 = Flask(__name__)
    app2.config["REMOTE_ACCESS_ENABLED"] = True
    with pytest.raises(ac.AccountsConfigError):
        ac.install_accounts_access(app2, root)

    app3 = Flask(__name__)
    assert ac.install_accounts_access(app3, root) is True
    assert ac.install_accounts_access(app3, root) is True
    assert "accounts_r906_login_submit" in app3.view_functions


# ---------------------------------------------------------------------------
# 13) store 层直接校验：密码哈希格式 / 12 位下限 / 禁用用户登录
# ---------------------------------------------------------------------------
def test_store_password_policy_and_disabled_login(tmp_path, monkeypatch):
    root = tmp_path / "proj-store"
    root.mkdir()
    db = tmp_path / "store.sqlite3"
    store = ac.AccountStore(db)
    store.initialize()
    with pytest.raises(ac.PasswordTooWeakError):
        store.create_user("shorty", "11-char-pw!", "短密码")
    with pytest.raises(ac.PasswordTooWeakError):
        store.create_user("shorty", "elevenchars", "短密码")
    with pytest.raises(ac.AccountValidationError):
        store.create_user("longname", "twelve-chars", "名" * 51)
    good = "twelve-chars"  # 12 chars exactly
    assert len(good) == 12
    u = store.create_user("twelve", good, "十二位")
    assert store.authenticate("TWELVE", good) is not None
    with pytest.raises(ac.DuplicateUsernameError):
        store.create_user("Twelve", good, "重名")
    # 禁用（store 层无 actor）后 authenticate 返回 None，普通密码错误也是 None
    store.set_enabled(u["id"], False)
    assert store.authenticate("twelve", good) is None
    assert store.authenticate("twelve", "wrong-password!") is None
    # 改回启用后 reset_password 的 11 位密码被拒
    store.set_enabled(u["id"], True)
    with pytest.raises(ac.PasswordTooWeakError):
        store.reset_password(u["id"], "short-again")
    assert store.authenticate("twelve", good) is not None
    # WAL 已启用
    import sqlite3
    conn = sqlite3.connect(str(db))
    try:
        assert str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal"
    finally:
        conn.close()

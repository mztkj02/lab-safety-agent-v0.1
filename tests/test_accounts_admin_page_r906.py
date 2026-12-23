# -*- coding: utf-8 -*-
"""r906 /accounts 管理员账号管理页：Flask test client + tmp 项目根（无网络、无真实服务）。"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from server import create_app  # noqa: E402

import accounts_r906 as ac  # noqa: E402

ADMIN_USERNAME = "pageadmin"
ADMIN_PASSWORD = "Page-Admin-Pass-1!"
ADMIN_DISPLAY = "页面管理员"
MEMBER_USERNAME = "pagemember"
MEMBER_PASSWORD = "Page-Member-Pass-1!"
MEMBER_DISPLAY = "页面成员"

_ENV_KEYS = (
    "SAFETY_ACCOUNTS_R906", "SAFETY_ACCOUNTS_R906_DB", "SAFETY_ACCOUNTS_COOKIE_SECURE",
    "SAFETY_ACCOUNTS_IDLE_SECONDS", "SAFETY_ACCOUNTS_ABSOLUTE_SECONDS",
    "SAFETY_ACCOUNTS_LOGIN_DELAY_S", "SAFETY_REMOTE_ACCESS", "SAFETY_REMOTE_ACCESS_CONFIG",
    "SAFETY_REMOTE_COOKIE_SECURE", "SAFETY_REMOTE_PUBLIC_ORIGIN", "SAFETY_ALLOWED_HOSTS",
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


@pytest.fixture()
def accounts_project(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906", "1")
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906_DB", str(tmp_path / "accounts_page.sqlite3"))
    monkeypatch.setenv("SAFETY_ACCOUNTS_COOKIE_SECURE", "0")
    monkeypatch.setenv("SAFETY_ACCOUNTS_LOGIN_DELAY_S", "0")
    monkeypatch.setenv("SAFETY_ACCOUNTS_IDLE_SECONDS", "28800")
    monkeypatch.setenv("SAFETY_ACCOUNTS_ABSOLUTE_SECONDS", "86400")
    app = create_app(root)
    assert ac.install_accounts_access(app, root) is True
    store = ac.AccountStore(ac.get_db_path(root))
    admin = store.create_first_admin(ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_DISPLAY)
    member = store.create_user(MEMBER_USERNAME, MEMBER_PASSWORD, MEMBER_DISPLAY, role="member")
    try:
        yield {"root": root, "app": app, "store": store, "admin": admin, "member": member}
    finally:
        ac.clear_audit_sinks()


def _login(app, username, password):
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": username, "password": password},
                       headers={"Origin": "http://localhost"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    status = client.get("/api/auth/status").get_json()
    assert status["authenticated"] is True
    return client, status["csrf_token"]


# ---------------------------------------------------------------------------
# 1) admin GET /accounts 200，页面内容 / 自包含 / 防 XSS 基础断言
# ---------------------------------------------------------------------------
def test_admin_accounts_page_200_and_self_contained(accounts_project):
    client, _csrf = _login(accounts_project["app"], ADMIN_USERNAME, ADMIN_PASSWORD)
    resp = client.get("/accounts")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert resp.headers["Content-Type"].startswith("text/html")
    html = resp.get_data(as_text=True)
    # 标题、当前管理员显示名、返回 LabScope 链接
    assert "<title>LabScope · 账号管理</title>" in html
    assert "<h1>账号管理</h1>" in html
    assert 'id="admin-name"' in html and ADMIN_DISPLAY in html
    # 三层角色标签：owner 页面显示 OP（群主）/管理员/成员，且角色文案走统一映射
    assert "OP（群主）" in html and "管理员" in html and "成员" in html
    assert "ROLE_LABELS" in html
    assert 'href="/"' in html and "返回 LabScope" in html
    # 文案：操作日志 / 密码只存哈希 / 不把密码发到日志
    assert "账号操作会写入操作日志" in html
    assert "哈希" in html and "请勿把密码发到日志" in html
    # 自包含：无外部脚本 / 样式 / CDN；全部动态字段用 textContent
    assert "<script src" not in html and '<link rel="stylesheet"' not in html
    assert "cdn." not in html.lower() and "https://cdn" not in html.lower()
    assert "textContent" in html and "innerHTML" not in html
    assert "console." not in html and "alert(" not in html and "prompt(" not in html
    # 新增成员表单 & 每行操作所需字段 / 最小长度
    for name in ('name="username"', 'name="display_name"', 'name="role"', 'name="password"'):
        assert name in html
    assert 'minlength="12"' in html
    assert 'value="member" selected' in html
    # 手机端点创建后必须在按钮下方看到成功/校验原因（顶部 flash 在屏外会被输入框滚动跳过）
    assert 'id="create-msg"' in html and "function showCreateMsg" in html
    assert "临时密码至少需要 12 个字符（你输入了" in html
    assert "X-CSRF-Token" in html and "credentials: 'same-origin'" in html
    assert "/api/auth/status" in html and "/reset_password" in html
    # 现有安全响应头沿用 after_request
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("Cache-Control") == "no-store"


# ---------------------------------------------------------------------------
# 2) member GET /accounts → 403 友好页（不暴露管理表格）
# ---------------------------------------------------------------------------
def test_member_accounts_page_forbidden(accounts_project):
    client, _csrf = _login(accounts_project["app"], MEMBER_USERNAME, MEMBER_PASSWORD)
    resp = client.get("/accounts")
    assert resp.status_code == 403
    assert resp.headers["Content-Type"].startswith("text/html")
    html = resp.get_data(as_text=True)
    assert "需要管理员权限" in html
    assert MEMBER_DISPLAY in html
    assert 'href="/"' in html and "返回 LabScope" in html
    assert "create-form" not in html and "<table" not in html
    assert resp.headers.get("X-Frame-Options") == "DENY"


# ---------------------------------------------------------------------------
# 3) 未登录 GET /accounts → 302 /login?next=%2Faccounts
# ---------------------------------------------------------------------------
def test_anonymous_accounts_redirects_to_login(accounts_project):
    anon = accounts_project["app"].test_client()
    resp = anon.get("/accounts")
    assert resp.status_code == 302
    location = resp.headers["Location"]
    parts = urlsplit(location)
    assert parts.path == "/login"
    assert parse_qs(parts.query).get("next") == ["/accounts"]
    login_page = anon.get(location)
    assert login_page.status_code == 200
    assert "登录 LabScope" in login_page.get_data(as_text=True)


# ---------------------------------------------------------------------------
# 4) 管理员显示名按 HTML 转义输出（页面其余用户字段走 textContent）
# ---------------------------------------------------------------------------
def test_admin_display_name_is_html_escaped_on_page(accounts_project):
    hostile_name = "<img src=x onerror=alert(1)>"
    ac.AccountStore(ac.get_db_path(accounts_project["root"])).create_user(
        "xssadmin", "Xss-Admin-Pass-1!", hostile_name, role="admin")
    client, _csrf = _login(accounts_project["app"], "xssadmin", "Xss-Admin-Pass-1!")
    resp = client.get("/accounts")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert hostile_name not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html

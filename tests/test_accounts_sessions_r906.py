# -*- coding: utf-8 -*-
"""r906 追加：多端会话、改密轮转、强制下线、成员在线状态与 OP 配置写门禁。

全部使用临时 SQLite + Flask test client；不启动真实服务、不接触生产 DB。
"""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from flask import Flask, jsonify  # noqa: E402

import accounts_r906 as ac  # noqa: E402

OWNER_USER = "owner1"
OWNER_PW = "Owner-Pass-1234!"
ADMIN_USER = "admin1"
ADMIN_PW = "Admin-Pass-1234!"
ADMIN2_USER = "admin2"
ADMIN2_PW = "Admin2-Pass-1234!"
MEMBER_USER = "member1"
MEMBER_PW = "Member-Pass-1234!"
MEMBER2_USER = "member2"
MEMBER2_PW = "Member2-Pass-1234!"
ORIGIN = {"Origin": "http://localhost"}

_ENV_KEYS = (
    "SAFETY_ACCOUNTS_R906", "SAFETY_ACCOUNTS_R906_DB", "SAFETY_ACCOUNTS_COOKIE_SECURE",
    "SAFETY_ACCOUNTS_IDLE_SECONDS", "SAFETY_ACCOUNTS_ABSOLUTE_SECONDS",
    "SAFETY_ACCOUNTS_LOGIN_DELAY_S", "SAFETY_REMOTE_ACCESS", "SAFETY_REMOTE_ACCESS_CONFIG",
    "SAFETY_REMOTE_COOKIE_SECURE", "SAFETY_REMOTE_PUBLIC_ORIGIN", "SAFETY_ALLOWED_HOSTS",
    "SAFETY_REMOTE_PROXY_CHANNEL",
)
ROSTER_FIELDS = {
    "id", "username", "display_name", "role", "enabled", "online",
    "online_devices", "created_at", "last_seen",
}


@pytest.fixture(autouse=True)
def _clean_accounts_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SAFETY_ALLOWED_HOSTS", "127.0.0.1,localhost")
    ac.clear_audit_sinks()
    yield
    ac.clear_audit_sinks()


@pytest.fixture()
def env(tmp_path, monkeypatch):
    db = tmp_path / "sessions.sqlite3"
    for key, value in {
        "SAFETY_ACCOUNTS_R906": "1",
        "SAFETY_ACCOUNTS_R906_DB": str(db),
        "SAFETY_ACCOUNTS_COOKIE_SECURE": "0",
        "SAFETY_ACCOUNTS_LOGIN_DELAY_S": "0",
        "SAFETY_ACCOUNTS_IDLE_SECONDS": "28800",
        "SAFETY_ACCOUNTS_ABSOLUTE_SECONDS": "86400",
    }.items():
        monkeypatch.setenv(key, value)
    app = Flask(__name__)

    @app.get("/")
    def home():
        return "ok"

    # 测试探针：任何未被账号路由占用的 /api/... 都落到这里，用来证明
    # 权限门禁放行/拦截到了视图层（不会 404 掩盖门禁结果）。
    @app.route("/api/<path:subpath>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def probe(subpath):
        return jsonify({"ok": True, "probe": True, "subpath": subpath})

    assert ac.install_accounts_access(app, tmp_path) is True
    store = ac.AccountStore(db)
    owner = store.create_first_admin(OWNER_USER, OWNER_PW, "群主一号")
    admin = store.create_user(ADMIN_USER, ADMIN_PW, "管理员一号", role="admin")
    admin2 = store.create_user(ADMIN2_USER, ADMIN2_PW, "管理员二号", role="admin")
    member = store.create_user(MEMBER_USER, MEMBER_PW, "成员一号", role="member")
    member2 = store.create_user(MEMBER2_USER, MEMBER2_PW, "成员二号", role="member")
    events: list = []
    unregister = ac.register_audit_sink(lambda event, **kw: events.append({"event": event, **kw}))
    try:
        yield {
            "app": app, "store": store, "db": db, "events": events,
            "owner": owner, "admin": admin, "admin2": admin2,
            "member": member, "member2": member2,
        }
    finally:
        unregister()


def _login(app, username, password):
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": username, "password": password},
                       headers=ORIGIN)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    status = client.get("/api/auth/status").get_json()
    assert status["authenticated"] is True
    return client, status["csrf_token"]


def _headers(csrf=None):
    headers = {"Origin": "http://localhost", "Content-Type": "application/json"}
    if csrf is not None:
        headers["X-CSRF-Token"] = csrf
    return headers


def _post(client, path, payload, csrf=None):
    return client.post(path, json=payload, headers=_headers(csrf))


def _patch(client, path, payload, csrf):
    return client.patch(path, json=payload, headers=_headers(csrf))


def _sid(client):
    with client.session_transaction() as sess:
        return sess.get("accounts_sid")


def _probe_write(client, csrf):
    """所有登录角色都应能做的普通业务写操作（只验证 CSRF 与会话可用）。"""
    return _post(client, "/api/__probe_write", {"probe": True}, csrf)


def _roster_by_username(store):
    return {m["username"]: m for m in store.list_roster()}


def _db_conn(db):
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    return conn


def _session_version(db, user_id):
    conn = _db_conn(db)
    try:
        return int(conn.execute("SELECT session_version FROM users WHERE id=?",
                                (int(user_id),)).fetchone()[0])
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 1) 同账号多端同时有效；登出一端不影响另一端
# ---------------------------------------------------------------------------
def test_multiple_sessions_coexist_and_logout_only_current(env):
    app, store = env["app"], env["store"]
    a, a_csrf = _login(app, MEMBER_USER, MEMBER_PW)
    b, b_csrf = _login(app, MEMBER_USER, MEMBER_PW)
    assert _sid(a) and _sid(b) and _sid(a) != _sid(b)
    assert a_csrf != b_csrf

    for client, csrf in ((a, a_csrf), (b, b_csrf)):
        st = client.get("/api/auth/status").get_json()
        assert st["authenticated"] is True and st["csrf_token"] == csrf
        assert client.get("/api/lab_members").status_code == 200
        assert _probe_write(client, csrf).status_code == 200

    member = _roster_by_username(store)[MEMBER_USER]
    assert member["online"] is True and member["online_devices"] == 2

    # A 登出：只撤销 A 自己的会话，B 的旧会话继续有效且可 CSRF 写。
    assert _post(a, "/api/auth/logout", {}, a_csrf).status_code == 200
    assert a.get("/api/auth/status").get_json()["authenticated"] is False
    assert a.get("/api/lab_members").status_code == 401
    assert b.get("/api/auth/status").get_json()["authenticated"] is True
    assert b.get("/api/lab_members").status_code == 200
    assert _probe_write(b, b_csrf).status_code == 200
    member = _roster_by_username(store)[MEMBER_USER]
    assert member["online"] is True and member["online_devices"] == 1

    # A 的旧 CSRF 也不能再作为未认证凭据使用（缺少/无效会话先 401）。
    assert _post(a, "/api/auth/logout", {}, a_csrf).status_code == 401


# ---------------------------------------------------------------------------
# 2) 自改密码：所有旧会话立即失效，当前端自动续期（旧 sid 也失效）
# ---------------------------------------------------------------------------
def test_change_password_revokes_all_old_sessions_and_renews_current(env):
    app, store = env["app"], env["store"]
    member_id = env["member"]["id"]
    new_pw = "Renewed-Pass-5678!"
    a, a_csrf = _login(app, MEMBER_USER, MEMBER_PW)
    b, b_csrf = _login(app, MEMBER_USER, MEMBER_PW)
    old_a_sid, old_b_sid = _sid(a), _sid(b)
    assert old_a_sid != old_b_sid

    r = _post(a, "/api/auth/change_password",
              {"current_password": MEMBER_PW, "new_password": new_pw}, a_csrf)
    assert r.status_code == 200, r.get_data(as_text=True)
    body = r.get_json()
    assert body["ok"] is True and body["authenticated"] is True
    assert body["reauth_required"] is False
    new_csrf = body["csrf_token"]
    assert isinstance(new_csrf, str) and new_csrf and new_csrf != a_csrf

    # 其它端旧 cookie 下一次请求立即 401。
    rb = b.get("/api/lab_members")
    assert rb.status_code == 401
    assert rb.get_json()["error_code"] == "account_auth_required"

    # 当前端用响应里的新 cookie 仍有效，新 CSRF 可写。
    st = a.get("/api/auth/status").get_json()
    assert st["authenticated"] is True and st["csrf_token"] == new_csrf
    assert st["user"]["must_change_password"] is False
    assert a.get("/api/lab_members").status_code == 200
    assert _probe_write(a, new_csrf).status_code == 200
    roster = _roster_by_username(store)[MEMBER_USER]
    assert roster["online"] is True and roster["online_devices"] == 1

    # 旧 CSRF 令牌随旧会话失效；旧 A/B sid 重放均无效。
    r_old = _probe_write(a, a_csrf)
    assert r_old.status_code == 403 and r_old.get_json()["error_code"] == "account_csrf_invalid"
    for old_sid in (old_a_sid, old_b_sid):
        replay = app.test_client()
        with replay.session_transaction() as sess:
            sess["accounts_sid"] = old_sid
        assert replay.get("/api/lab_members").status_code == 401

    # 旧密码不可登录；新密码正常。
    bad = app.test_client().post("/api/auth/login",
                                 json={"username": MEMBER_USER, "password": MEMBER_PW},
                                 headers=ORIGIN)
    assert bad.status_code == 401
    fresh, _ = _login(app, MEMBER_USER, new_pw)
    assert fresh.get("/api/lab_members").status_code == 200
    assert store.get_user(member_id)["must_change_password"] is False


def test_admin_reset_password_still_revokes_target_all_sessions(env):
    app, store = env["app"], env["store"]
    member_id = env["member"]["id"]
    new_pw = "Reset-By-Admin-9012!"
    m1, _ = _login(app, MEMBER_USER, MEMBER_PW)
    m2, _ = _login(app, MEMBER_USER, MEMBER_PW)
    admin, admin_csrf = _login(app, ADMIN_USER, ADMIN_PW)
    r = _post(admin, "/api/accounts/%d/reset_password" % member_id,
              {"password": new_pw}, admin_csrf)
    assert r.status_code == 200
    assert m1.get("/api/lab_members").status_code == 401
    assert m2.get("/api/lab_members").status_code == 401
    old = app.test_client().post("/api/auth/login",
                                 json={"username": MEMBER_USER, "password": MEMBER_PW},
                                 headers=ORIGIN)
    assert old.status_code == 401
    fresh, _ = _login(app, MEMBER_USER, new_pw)
    assert fresh.get("/api/lab_members").status_code == 200
    assert store.get_user(member_id)["must_change_password"] is False


def test_must_change_password_user_regains_normal_access_after_change(env):
    app, store = env["app"], env["store"]
    member_id = env["member"]["id"]
    first_pw = "First-Login-Pass-7!"
    second_pw = "Second-Login-Pass-8!"
    admin, admin_csrf = _login(app, ADMIN_USER, ADMIN_PW)
    r = _post(admin, "/api/accounts/%d/reset_password" % member_id,
              {"password": first_pw, "must_change_password": True}, admin_csrf)
    assert r.status_code == 200

    member, csrf = _login(app, MEMBER_USER, first_pw)
    st = member.get("/api/auth/status").get_json()
    assert st["user"]["must_change_password"] is True
    blocked = member.get("/api/lab_members")
    assert blocked.status_code == 403
    assert blocked.get_json()["error_code"] == "account_password_change_required"

    other, _ = _login(app, MEMBER_USER, first_pw)
    r = _post(member, "/api/auth/change_password",
              {"current_password": first_pw, "new_password": second_pw}, csrf)
    assert r.status_code == 200
    body = r.get_json()
    assert body["authenticated"] is True and body["reauth_required"] is False
    assert body["csrf_token"] and body["csrf_token"] != csrf
    assert store.get_user(member_id)["must_change_password"] is False
    st = member.get("/api/auth/status").get_json()
    assert st["authenticated"] is True
    assert st["user"]["must_change_password"] is False
    assert member.get("/api/lab_members").status_code == 200
    assert _probe_write(member, body["csrf_token"]).status_code == 200
    assert other.get("/api/lab_members").status_code == 401


# ---------------------------------------------------------------------------
# 3) 管理员/OP 强制下线：层级、CSRF、审计、不 bump session_version
# ---------------------------------------------------------------------------
def test_force_logout_hierarchy_sessions_and_audit(env):
    app, store, events = env["app"], env["store"], env["events"]
    owner, owner_csrf = _login(app, OWNER_USER, OWNER_PW)
    admin, admin_csrf = _login(app, ADMIN_USER, ADMIN_PW)
    admin2, admin2_csrf = _login(app, ADMIN2_USER, ADMIN2_PW)
    member, member_csrf = _login(app, MEMBER_USER, MEMBER_PW)
    member2_a, _ = _login(app, MEMBER2_USER, MEMBER2_PW)
    member2_b, _ = _login(app, MEMBER2_USER, MEMBER2_PW)
    admin2_version = _session_version(env["db"], env["admin2"]["id"])

    # member：无强制下线权限。
    r = _post(member, "/api/accounts/%d/force_logout" % env["owner"]["id"], {}, member_csrf)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_admin_required"

    # admin：不能动 owner / 其它 admin / 自己。
    for target_id in (env["owner"]["id"], env["admin2"]["id"], env["admin"]["id"]):
        r = _post(admin, "/api/accounts/%d/force_logout" % target_id, {}, admin_csrf)
        assert r.status_code == 403, target_id
        assert r.get_json()["error_code"] in (
            "account_permission_denied", "account_self_forbidden")
    assert owner.get("/api/lab_members").status_code == 200
    assert admin2.get("/api/lab_members").status_code == 200
    assert admin.get("/api/lab_members").status_code == 200

    # admin：可强制下线普通成员（两个会话都被撤销，数量正确）。
    r = _post(admin, "/api/accounts/%d/force_logout" % env["member2"]["id"], {}, admin_csrf)
    assert r.status_code == 200 and r.get_json()["session_count"] == 2
    assert member2_a.get("/api/lab_members").status_code == 401
    assert member2_b.get("/api/lab_members").status_code == 401
    # 不 bump session_version：目标立刻能重新登录。
    assert _session_version(env["db"], env["member2"]["id"]) == 1
    again, _ = _login(app, MEMBER2_USER, MEMBER2_PW)
    assert again.get("/api/lab_members").status_code == 200

    # owner：可强制下线 admin 和 member。
    r = _post(owner, "/api/accounts/%d/force_logout" % env["admin2"]["id"], {}, owner_csrf)
    assert r.status_code == 200 and r.get_json()["session_count"] == 1
    assert admin2.get("/api/lab_members").status_code == 401
    assert _session_version(env["db"], env["admin2"]["id"]) == admin2_version
    r = _post(owner, "/api/accounts/%d/force_logout" % env["member"]["id"], {}, owner_csrf)
    assert r.status_code == 200 and r.get_json()["session_count"] == 1
    assert member.get("/api/lab_members").status_code == 401

    # 不能对自己使用；目标不存在 404；缺 CSRF 403。
    r = _post(owner, "/api/accounts/%d/force_logout" % env["owner"]["id"], {}, owner_csrf)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_self_forbidden"
    assert owner.get("/api/lab_members").status_code == 200
    r = _post(owner, "/api/accounts/999999/force_logout", {}, owner_csrf)
    assert r.status_code == 404 and r.get_json()["error_code"] == "account_not_found"
    r = _post(admin, "/api/accounts/%d/force_logout" % env["member2"]["id"], {}, None)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_csrf_invalid"

    # 审计事件：account_force_logout + 中文摘要 + session_count。
    audits = [e for e in events if e["event"] == "account_force_logout"]
    assert len(audits) >= 3
    first = [e for e in audits if e["target"]["id"] == env["member2"]["id"]
             and e.get("session_count") == 2]
    assert first and "强制下线账号" in first[0]["summary"]
    assert first[0]["actor"]["id"] == env["admin"]["id"]
    assert first[0]["status"] == "success"


# ---------------------------------------------------------------------------
# 4) 成员名单在线字段：实时、安全、随会话/过期/禁用变化
# ---------------------------------------------------------------------------
def test_roster_online_fields_track_active_sessions(env):
    app, store, db = env["app"], env["store"], env["db"]
    member_a, a_csrf = _login(app, MEMBER_USER, MEMBER_PW)
    member_b, _ = _login(app, MEMBER_USER, MEMBER_PW)
    admin, _ = _login(app, ADMIN_USER, ADMIN_PW)

    roster = _roster_by_username(store)
    for m in roster.values():
        assert set(m) == ROSTER_FIELDS
    mine = roster[MEMBER_USER]
    assert mine["online"] is True and mine["online_devices"] == 2
    assert isinstance(mine["last_seen"], float)
    assert roster[ADMIN_USER]["online"] is True and roster[ADMIN_USER]["online_devices"] == 1
    assert roster[OWNER_USER]["online"] is False and roster[OWNER_USER]["online_devices"] == 0
    assert roster[OWNER_USER]["last_seen"] is None
    assert roster[MEMBER2_USER]["online"] is False and roster[MEMBER2_USER]["online_devices"] == 0

    # /api/lab_members 所有已登录成员可读，字段只有安全名单字段。
    r = member_a.get("/api/lab_members")
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True and len(data["members"]) == 5
    assert all(set(m) == ROSTER_FIELDS for m in data["members"])
    raw = r.get_data(as_text=True).lower()
    for forbidden in ("password", "pbkdf2", "password_hash", "csrf", "session",
                      "secret", "sid", "must_change_password", "session_version"):
        assert forbidden not in raw, forbidden

    # 登出一端，在线端数立即减一。
    assert _post(member_a, "/api/auth/logout", {}, a_csrf).status_code == 200
    mine = _roster_by_username(store)[MEMBER_USER]
    assert mine["online"] is True and mine["online_devices"] == 1
    assert member_b.get("/api/auth/status").get_json()["authenticated"] is True

    # 空闲过期：不再算在线，但 last_seen 仍保留（历史）。
    conn = _db_conn(db)
    try:
        conn.execute("UPDATE sessions SET idle_expires_at=? WHERE user_id=? AND revoked_at IS NULL",
                     (time.time() - 10, env["member"]["id"]))
        conn.commit()
    finally:
        conn.close()
    mine = _roster_by_username(store)[MEMBER_USER]
    assert mine["online"] is False and mine["online_devices"] == 0
    assert isinstance(mine["last_seen"], float)
    assert member_b.get("/api/lab_members").status_code == 401

    # enabled=0 即使会话行仍未撤销/未过期，也不算在线。
    conn = _db_conn(db)
    try:
        conn.execute("UPDATE users SET enabled=0 WHERE id=?", (env["admin"]["id"],))
        conn.commit()
    finally:
        conn.close()
    admin_row = _roster_by_username(store)[ADMIN_USER]
    assert admin_row["enabled"] is False and admin_row["online"] is False
    assert admin_row["online_devices"] == 0
    assert isinstance(admin_row["last_seen"], float)


# ---------------------------------------------------------------------------
# 5) /members 页面：初始在线值 + 3 秒轮询 JS + 自助改密表单（无浏览器 E2E）
# ---------------------------------------------------------------------------
def test_members_page_polling_and_self_service_password_form(env):
    app, store = env["app"], env["store"]
    member, _ = _login(app, MEMBER_USER, MEMBER_PW)
    resp = member.get("/members")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    # 首屏由服务器渲染出当前在线值（不用等 JS）。
    marker = 'data-user-id="%d"' % env["member"]["id"]
    assert marker in html
    row = html.split(marker, 1)[1].split("</tr>", 1)[0]
    assert "online-badge" in row and ">在线<" in row
    assert 'online-devices muted">1 端<' in row
    assert 'last-seen muted">' in row
    assert "在线状态" in html and "在线端数" in html and "最后在线" in html

    # 3 秒轮询、失败保留旧数据并提示、只用 textContent 更新动态字段。
    assert "/api/lab_members" in html
    assert "setInterval(pollMembers, 3000)" in html
    assert "document.visibilityState" in html
    assert "visibilitychange" in html
    assert "textContent" in html and "innerHTML" not in html
    assert "稍后自动重试" in html
    assert "credentials: 'same-origin'" in html and "cache: 'no-store'" in html
    assert "console." not in html and "alert(" not in html and "prompt(" not in html

    # 自助改密表单与 CSRF 读取（status / cookie）。
    assert 'id="change-password-form"' in html
    for field in ('name="current_password"', 'name="new_password"',
                  'name="confirm_password"'):
        assert field in html, field
    assert 'minlength="12"' in html
    assert "/api/auth/change_password" in html and "X-CSRF-Token" in html
    assert "/api/auth/status" in html and "labscope_csrf" in html
    assert "密码已修改，其他设备已下线" in html
    assert "script-src 'unsafe-inline'" in html and "connect-src 'self'" in html

    # 存储型 XSS：名字里的标签必须被转义（动态更新也只用 textContent）。
    hostile = "<img src=x onerror=alert(1)>"
    store.create_user("xssmember", "Xss-Member-Pass-1!", hostile)
    page2 = member.get("/members").get_data(as_text=True)
    assert hostile not in page2
    assert "&lt;img src=x onerror=alert(1)&gt;" in page2


# ---------------------------------------------------------------------------
# 6) OP-only 配置写门禁；普通业务写对所有登录成员放行
# ---------------------------------------------------------------------------
def test_owner_only_config_writes_and_business_writes_allowed(env):
    app = env["app"]
    owner, owner_csrf = _login(app, OWNER_USER, OWNER_PW)
    admin, admin_csrf = _login(app, ADMIN_USER, ADMIN_PW)
    member, member_csrf = _login(app, MEMBER_USER, MEMBER_PW)

    prefixes = (
        "/api/settings", "/api/prompt_templates", "/api/fusion_sources", "/api/profiles",
        "/api/preferences", "/api/promote", "/api/rollback", "/api/retention",
        "/api/feedback-tuning", "/api/remote-access",
    )
    assert tuple(ac.OWNER_ONLY_WRITE_PREFIXES) == prefixes
    for prefix in prefixes:
        for method in ("POST", "PATCH", "PUT", "DELETE"):
            assert ac.is_owner_only_write(method, prefix) is True
            assert ac.is_owner_only_write(method, prefix + "/sub/path") is True
        for method in ("GET", "HEAD", "OPTIONS"):
            assert ac.is_owner_only_write(method, prefix) is False

        # admin / member 写：403 JSON account_owner_required（CSRF 合法前提）。
        for client, csrf in ((admin, admin_csrf), (member, member_csrf)):
            r = _post(client, prefix, {"probe": True}, csrf)
            assert r.status_code == 403, (prefix, r.status_code)
            assert r.get_json()["error_code"] == "account_owner_required"
        # owner 写：通过门禁到达视图。
        r = _post(owner, prefix, {"probe": True}, owner_csrf)
        assert r.status_code == 200, (prefix, r.get_data(as_text=True))
        assert r.get_json().get("probe") is True
        # 读请求不受 OP-only 限制。
        assert admin.get(prefix).status_code == 200
        assert member.get(prefix).status_code == 200

    # 路径变形仍被拦截；未列出的相似前缀不误伤。
    assert ac.is_owner_only_write("POST", "/api//settings//clear_api_key") is True
    assert ac.is_owner_only_write("PATCH", "/api/profiles/./p1/../p1/tasks") is True
    assert ac.is_owner_only_write("POST", "/api/settings%2fclear_api_key") is True
    for path in ("/api/settingsx", "/api/feedback", "/api/events/e1/confirm",
                 "/api/accounts/1/force_logout", "/api/reports", "/api/analyze"):
        assert ac.is_owner_only_write("POST", path) is False, path

    # OP-only 写请求即使不带 CSRF 也不会被误报为权限通过（owner 仍受 CSRF 约束）。
    r = owner.post("/api/settings", json={"probe": True}, headers=ORIGIN)
    assert r.status_code == 403 and r.get_json()["error_code"] == "account_csrf_invalid"

    # 普通业务写：member 也放行（探针视图 200）。
    business_paths = (
        "/api/events/e1/confirm", "/api/yolo-corrections/c1", "/api/alerts/a1/resolve",
        "/api/feedback", "/api/reports", "/api/analyze", "/api/stream/start",
        "/api/video/analyze", "/api/benchmark/run", "/api/inventory/add",
    )
    for path in business_paths:
        assert ac.is_owner_only_write("POST", path) is False, path
        r = _post(member, path, {"probe": True}, member_csrf)
        assert r.status_code == 200, (path, r.status_code, r.get_data(as_text=True))
        assert r.get_json().get("probe") is True


# ---------------------------------------------------------------------------
# 7) 客户端 IP：仅 Tunnel/反代后的可信头；伪造 CF / XFF 首项不改变限流或审计
# ---------------------------------------------------------------------------
def test_client_ip_trusted_only_behind_tunnel(env, monkeypatch):
    app = env["app"]
    from flask import request
    monkeypatch.setenv("SAFETY_REMOTE_PROXY_CHANNEL", "tunnelmole")

    def ip_for(remote, host, headers):
        hdrs = dict(headers or {})
        hdrs["Host"] = host
        with app.test_request_context("/", environ_base={"REMOTE_ADDR": remote},
                                      headers=hdrs):
            return ac._client_ip(request)

    spoof = {"CF-Connecting-IP": "5.6.7.8", "X-Real-IP": "8.8.8.8",
             "X-Forwarded-For": "9.9.9.9"}
    # 本机直连：Host 是本机名时完全忽略转发头。
    assert ip_for("127.0.0.1", "localhost:5000", spoof) == "127.0.0.1"
    assert ip_for("127.0.0.1", "127.0.0.1:5000", spoof) == "127.0.0.1"
    assert ip_for("::1", "[::1]:5000", spoof) == "::1"
    # 非回环 remote_addr：不信任任何代理头。
    assert ip_for("198.51.100.23", "demo.tunnelmole.net", spoof) == "198.51.100.23"
    # 经 Tunnel（回环 remote + 非本机 Host）：优先合法 X-Real-IP。
    assert ip_for("127.0.0.1", "demo.tunnelmole.net", {
        "CF-Connecting-IP": "5.6.7.8", "X-Real-IP": "203.0.113.5",
        "X-Forwarded-For": "5.6.7.8, 203.0.113.5"}) == "203.0.113.5"
    # X-Real-IP 缺失/非法时取 XFF 最后一个合法 IP（忽略客户端伪造的首项）。
    assert ip_for("127.0.0.1", "demo.tunnelmole.net", {
        "X-Forwarded-For": "5.6.7.8, 10.0.0.2, 203.0.113.5"}) == "203.0.113.5"
    assert ip_for("127.0.0.1", "demo.tunnelmole.net", {
        "X-Real-IP": "not-an-ip", "X-Forwarded-For": "5.6.7.8, 203.0.113.5"
    }) == "203.0.113.5"
    # CF-Connecting-IP 是客户端透传的，单独存在时绝不采用。
    assert ip_for("127.0.0.1", "demo.tunnelmole.net", {
        "CF-Connecting-IP": "5.6.7.8"}) == "127.0.0.1"
    assert ip_for("::1", "demo.tunnelmole.net", {
        "X-Real-IP": "2001:db8::5"}) == "2001:db8::5"


def test_proxy_header_trust_is_channel_specific(env, monkeypatch):
    """Kimi 复审：只有已验证代理行为的通道可采信对应头，别让 cloudflare/localhostrun 冒用 X-Real-IP。"""
    app = env["app"]
    from flask import request

    def ip_for(headers):
        hdrs = dict(headers)
        hdrs["Host"] = "demo.example"
        with app.test_request_context("/", environ_base={"REMOTE_ADDR": "127.0.0.1"},
                                      headers=hdrs):
            return ac._client_ip(request)

    all_spoof = {"X-Real-IP": "8.8.8.8", "X-Forwarded-For": "9.9.9.9",
                 "CF-Connecting-IP": "5.6.7.8"}
    # cloudflare：只信边缘覆盖的 CF-Connecting-IP，X-Real-IP/XFF 都不能带节奏。
    monkeypatch.setenv("SAFETY_REMOTE_PROXY_CHANNEL", "cloudflare")
    assert ip_for(all_spoof) == "5.6.7.8"
    assert ip_for({"X-Real-IP": "8.8.8.8", "X-Forwarded-For": "9.9.9.9"}) == "127.0.0.1"
    # localhost.run 实测透传客户端头，不能相信任何转发头。
    monkeypatch.setenv("SAFETY_REMOTE_PROXY_CHANNEL", "localhostrun")
    assert ip_for(all_spoof) == "127.0.0.1"
    # 未知/缺失通道：安全降级到 remote_addr。
    monkeypatch.delenv("SAFETY_REMOTE_PROXY_CHANNEL", raising=False)
    assert ip_for(all_spoof) == "127.0.0.1"
    monkeypatch.setenv("SAFETY_REMOTE_PROXY_CHANNEL", "some-future-tunnel")
    assert ip_for(all_spoof) == "127.0.0.1"


def test_spoofed_headers_do_not_bypass_localhost_rate_limit(env):
    app, events = env["app"], env["events"]
    client = app.test_client()
    for i in range(6):
        headers = {
            **ORIGIN, "Host": "localhost",
            "CF-Connecting-IP": "5.6.7.%d" % (i + 1),
            "X-Forwarded-For": "9.9.9.%d" % (i + 1),
            "X-Real-IP": "8.8.8.%d" % (i + 1),
        }
        r = client.post("/api/auth/login",
                        json={"username": MEMBER_USER, "password": "Wrong-Pass-12345!"},
                        headers=headers, environ_base={"REMOTE_ADDR": "127.0.0.1"})
        if i < 5:
            assert r.status_code == 401, r.get_data(as_text=True)
        else:
            # 伪造头轮换不能让第 6 次失败绕过按 IP 的限流。
            assert r.status_code == 429, r.get_data(as_text=True)
            assert r.get_json()["error_code"] == "account_too_many_attempts"
    failed = [e for e in events if e["event"] == "login_failed"]
    assert len(failed) == 6
    assert all(e.get("ip") == "127.0.0.1" for e in failed), [e.get("ip") for e in failed]
    assert failed[-1].get("reason") == "rate_limited"


def test_tunnel_uses_real_ip_for_audit_and_rate_limit(env, monkeypatch):
    app, events = env["app"], env["events"]
    monkeypatch.setenv("SAFETY_REMOTE_PROXY_CHANNEL", "tunnelmole")
    real_ip = "203.0.113.77"
    client = app.test_client()
    tunnel_base = {
        "Origin": "http://demo.tunnelmole.net", "Host": "demo.tunnelmole.net",
        "X-Real-IP": real_ip,
    }
    # Tunnelmole 转发：X-Real-IP 真实 IP，XFF 末尾是真实 IP；CF 不可信。
    r = client.post("/api/auth/login",
                    json={"username": MEMBER_USER, "password": MEMBER_PW},
                    headers={**tunnel_base, "CF-Connecting-IP": "192.0.2.100",
                             "X-Forwarded-For": "5.6.7.8, " + real_ip},
                    environ_base={"REMOTE_ADDR": "127.0.0.1"})
    assert r.status_code == 200, r.get_data(as_text=True)
    success = [e for e in events if e["event"] == "login_success"]
    assert success and success[-1]["ip"] == real_ip

    for i in range(6):
        headers = {
            **tunnel_base,
            "CF-Connecting-IP": "192.0.2.%d" % (i + 1),
            "X-Forwarded-For": "5.6.7.%d, %s" % (i + 1, real_ip),
        }
        r = client.post("/api/auth/login",
                        json={"username": MEMBER_USER, "password": "Wrong-Pass-12345!"},
                        headers=headers, environ_base={"REMOTE_ADDR": "127.0.0.1"})
        if i < 5:
            assert r.status_code == 401, (i, r.get_data(as_text=True))
        else:
            assert r.status_code == 429, r.get_data(as_text=True)
    failed = [e for e in events if e["event"] == "login_failed"]
    assert len(failed) == 6
    assert all(e.get("ip") == real_ip for e in failed), [e.get("ip") for e in failed]
    assert failed[-1].get("reason") == "rate_limited"

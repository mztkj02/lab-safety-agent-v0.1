# -*- coding: utf-8 -*-
"""r906 三层权限（owner > admin > member）、实验室成员名单、旧库自动迁移测试（全程临时库/Flask test client）。"""
from __future__ import annotations

import hashlib
import json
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
from flask import Flask  # noqa: E402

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
)


@pytest.fixture(autouse=True)
def _clean_accounts_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    ac.clear_audit_sinks()
    yield
    ac.clear_audit_sinks()


def _set_env(monkeypatch, db_path):
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906", "1")
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906_DB", str(db_path))
    monkeypatch.setenv("SAFETY_ACCOUNTS_COOKIE_SECURE", "0")
    monkeypatch.setenv("SAFETY_ACCOUNTS_LOGIN_DELAY_S", "0")
    monkeypatch.setenv("SAFETY_ACCOUNTS_IDLE_SECONDS", "28800")
    monkeypatch.setenv("SAFETY_ACCOUNTS_ABSOLUTE_SECONDS", "86400")


def _new_app(root):
    app = Flask(__name__)

    @app.get("/")
    def _home():
        return "ok"

    assert ac.install_accounts_access(app, root) is True
    return app


@pytest.fixture()
def env(tmp_path, monkeypatch):
    db = tmp_path / "roles.sqlite3"
    _set_env(monkeypatch, db)
    app = _new_app(tmp_path)
    store = ac.AccountStore(db)
    owner = store.create_first_admin(OWNER_USER, OWNER_PW, "群主一号")
    admin = store.create_user(ADMIN_USER, ADMIN_PW, "管理员一号", role="admin")
    admin2 = store.create_user(ADMIN2_USER, ADMIN2_PW, "管理员二号", role="admin")
    member = store.create_user(MEMBER_USER, MEMBER_PW, "成员一号")
    member2 = store.create_user(MEMBER2_USER, MEMBER2_PW, "成员二号")
    yield {
        "app": app, "store": store, "db": db, "tmp": tmp_path,
        "owner": owner, "admin": admin, "admin2": admin2,
        "member": member, "member2": member2,
    }


def _login(app, username, password):
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": username, "password": password},
                       headers=ORIGIN)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    status = client.get("/api/auth/status").get_json()
    assert status["authenticated"] is True
    return client, status["csrf_token"]


def _patch(client, path, payload, csrf):
    return client.patch(path, json=payload, headers={
        "Origin": "http://localhost", "X-CSRF-Token": csrf})


def _post(client, path, payload, csrf):
    return client.post(path, json=payload, headers={
        "Origin": "http://localhost", "X-CSRF-Token": csrf})


def _error(resp):
    return resp.get_json() or {}


# ---------------------------------------------------------------------------
# 1) 角色取值 / 首管理员直接是 owner / 新库不创建 owner
# ---------------------------------------------------------------------------
def test_roles_accept_three_values_first_admin_is_owner_and_empty_db_has_no_owner(tmp_path):
    for role in ("owner", "admin", "member"):
        assert ac._clean_role(role) == role
    with pytest.raises(ac.AccountValidationError):
        ac._clean_role("root")
    assert ac.ROLE_LABELS["owner"] == "OP（群主）"
    assert ac.ROLE_LABELS["admin"] == "管理员"
    assert ac.ROLE_LABELS["member"] == "成员"

    db = tmp_path / "fresh.sqlite3"
    store = ac.AccountStore(db)
    store.initialize()
    assert store.count_users() == 0 and store.list_roster() == []
    # 空库 initialize 不创建任何账号/owner
    owner = store.create_first_admin("boss", "Boss-Pass-1234!", "大群主")
    assert owner["role"] == "owner"
    with pytest.raises(ac.AccountsError):
        store.create_first_admin("boss2", "Boss2-Pass-1234!", "第二个")


# ---------------------------------------------------------------------------
# 2) owner：提/撤管理员、停用/启用 admin、改显示名（含自己）
# ---------------------------------------------------------------------------
def test_owner_can_promote_demote_admin_disable_admin_and_rename_self(env):
    app, store = env["app"], env["store"]
    owner_id = env["owner"]["id"]
    admin_id = env["admin"]["id"]
    member_id = env["member"]["id"]
    oc, ocsr = _login(app, OWNER_USER, OWNER_PW)

    # promote member -> admin
    r = _patch(oc, "/api/accounts/%d" % member_id, {"role": "admin"}, ocsr)
    assert r.status_code == 200 and r.get_json()["user"]["role"] == "admin"
    mc, mcsr = _login(app, MEMBER_USER, MEMBER_PW)
    assert mc.get("/api/auth/status").get_json()["user"]["role"] == "admin"
    # admin 的账号列表只含可管理的普通成员
    listed = mc.get("/api/accounts").get_json()["accounts"]
    assert listed and all(a["role"] == "member" for a in listed)
    # admin 不能把其他成员提为 admin（被提升过的人也受同样约束）
    r = _patch(mc, "/api/accounts/%d" % env["member2"]["id"], {"role": "admin"}, mcsr)
    assert r.status_code == 403 and _error(r)["error_code"] == "account_permission_denied"
    assert store.get_user(env["member2"]["id"])["role"] == "member"

    # demote admin -> member：会话立即失效，再登录就没有管理 API 权限
    r = _patch(oc, "/api/accounts/%d" % member_id, {"role": "member"}, ocsr)
    assert r.status_code == 200 and r.get_json()["user"]["role"] == "member"
    assert mc.get("/api/accounts").status_code == 401
    mc2, _ = _login(app, MEMBER_USER, MEMBER_PW)
    assert mc2.get("/api/accounts").status_code == 403

    # owner 可停用 admin，再启用
    ac_client, _ = _login(app, ADMIN_USER, ADMIN_PW)
    r = _patch(oc, "/api/accounts/%d" % admin_id, {"enabled": False}, ocsr)
    assert r.status_code == 200 and r.get_json()["user"]["enabled"] is False
    assert ac_client.get("/api/accounts").status_code == 401
    r = _patch(oc, "/api/accounts/%d" % admin_id, {"enabled": True}, ocsr)
    assert r.status_code == 200 and r.get_json()["user"]["enabled"] is True

    # owner 可改 admin/member 的显示名
    r = _patch(oc, "/api/accounts/%d" % admin_id, {"display_name": "改名管理员"}, ocsr)
    assert r.status_code == 200 and r.get_json()["user"]["display_name"] == "改名管理员"

    # owner 可改自己的 display_name（不能禁用/降权自己）
    r = _patch(oc, "/api/accounts/%d" % owner_id, {"display_name": "新群主名"}, ocsr)
    assert r.status_code == 200 and r.get_json()["user"]["display_name"] == "新群主名"
    assert oc.get("/api/auth/status").get_json()["user"]["display_name"] == "新群主名"
    for payload in ({"enabled": False}, {"role": "member"}):
        r = _patch(oc, "/api/accounts/%d" % owner_id, payload, ocsr)
        assert r.status_code == 403
        assert _error(r)["error_code"] == "account_self_forbidden"
    still = store.get_user(owner_id)
    assert still["enabled"] is True and still["role"] == "owner"


# ---------------------------------------------------------------------------
# 3) admin：只能管理普通成员；不能改角色（role 字段一提交就 403）
# ---------------------------------------------------------------------------
def test_admin_can_manage_only_members_and_role_field_is_403(env):
    app, store = env["app"], env["store"]
    ac_client, csrf = _login(app, ADMIN_USER, ADMIN_PW)
    member = env["member"]["id"]
    member2 = env["member2"]["id"]

    # 列表只含 member，不暴露 owner/admin 账号行
    listed = ac_client.get("/api/accounts").get_json()["accounts"]
    assert {a["id"] for a in listed} == {member, member2}
    assert all(a["role"] == "member" for a in listed)

    # 停用 / 启用 member
    r = _patch(ac_client, "/api/accounts/%d" % member2, {"enabled": False}, csrf)
    assert r.status_code == 200 and r.get_json()["user"]["enabled"] is False
    r = _patch(ac_client, "/api/accounts/%d" % member2, {"enabled": True}, csrf)
    assert r.status_code == 200 and r.get_json()["user"]["enabled"] is True

    # 改 member 显示名
    r = _patch(ac_client, "/api/accounts/%d" % member2, {"display_name": "管理员改的成员名"}, csrf)
    assert r.status_code == 200 and r.get_json()["user"]["display_name"] == "管理员改的成员名"

    # 重置 member 密码：旧密码失效、新密码可登录
    new_pw = "Member2-Reset-Pass-9!"
    r = _post(ac_client, "/api/accounts/%d/reset_password" % member2, {"password": new_pw}, csrf)
    assert r.status_code == 200
    assert app.test_client().post("/api/auth/login", json={
        "username": MEMBER2_USER, "password": MEMBER2_PW}, headers=ORIGIN).status_code == 401
    verify_client, _ = _login(app, MEMBER2_USER, new_pw)
    assert verify_client.get("/api/lab_members").status_code == 200

    # 新增 member（不带 role 字段）可以；带 role 字段（哪怕是 member）一律 403
    r = _post(ac_client, "/api/accounts", {
        "username": "newbymember", "password": "NewByMember-Pass-1!"}, csrf)
    assert r.status_code == 201 and r.get_json()["user"]["role"] == "member"
    for role in ("admin", "member", "owner"):
        r = _post(ac_client, "/api/accounts", {
            "username": "evil" + role, "password": "Evil-New-Pass-123!",
            "role": role}, csrf)
        assert r.status_code == 403, (role, r.get_data(as_text=True))
        assert _error(r)["error_code"] == "account_permission_denied"
    assert store.get_user_by_username("eviladmin") is None

    # 改角色：任何 role 值（包括没变化的 member）都 403，role 不变
    for role in ("admin", "member", "owner"):
        r = _patch(ac_client, "/api/accounts/%d" % member, {"role": role}, csrf)
        assert r.status_code == 403 and _error(r)["error_code"] == "account_permission_denied"
    assert store.get_user(member)["role"] == "member"

    # 不能动 owner/admin（含自己）
    for target in (env["owner"]["id"], env["admin"]["id"], env["admin2"]["id"]):
        for payload in ({"enabled": False}, {"display_name": "hacked"}, {"role": "member"}):
            r = _patch(ac_client, "/api/accounts/%d" % target, payload, csrf)
            assert r.status_code == 403, (target, payload)
            assert _error(r)["error_code"] in (
                "account_permission_denied", "account_self_forbidden")
        r = _post(ac_client, "/api/accounts/%d/reset_password" % target,
                  {"password": "New-Pass-123456!"}, csrf)
        assert r.status_code == 403 and _error(r)["error_code"] == "account_permission_denied"
    assert store.get_user(env["owner"]["id"])["enabled"] is True
    assert store.get_user(env["admin"]["id"])["role"] == "admin"
    assert store.get_user(env["admin2"]["id"])["enabled"] is True

    # 管理员页面：可进入，但不含任何角色修改控件
    resp = ac_client.get("/accounts")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'id="new-role"' not in html
    assert "roleSelect = document.createElement" not in html
    assert "payload.role" not in html
    assert '<option value="owner"' not in html
    assert "改显示名" in html and "重置密码" in html

    # owner 页面才提供提升/降级管理员，且选项只到 admin（绝不提供 owner）
    oc, _ = _login(app, OWNER_USER, OWNER_PW)
    ohtml = oc.get("/accounts").get_data(as_text=True)
    assert 'id="new-role"' in ohtml
    assert "roleSelect = document.createElement" in ohtml
    assert '<option value="owner"' not in ohtml


# ---------------------------------------------------------------------------
# 4) 不能创建/提升第二个 owner；最后一名启用 owner 保护（store + HTTP）
# ---------------------------------------------------------------------------
def test_last_owner_protection_and_owner_is_unique(env):
    app, store = env["app"], env["store"]
    owner_id = env["owner"]["id"]
    admin_id = env["admin"]["id"]
    oc, csrf = _login(app, OWNER_USER, OWNER_PW)

    # HTTP：不能把任何账号设为 owner；不能创建 owner
    r = _patch(oc, "/api/accounts/%d" % admin_id, {"role": "owner"}, csrf)
    assert r.status_code == 403 and _error(r)["error_code"] == "account_permission_denied"
    r = _post(oc, "/api/accounts", {
        "username": "owner2", "password": "Owner2-Pass-123!", "role": "owner"}, csrf)
    assert r.status_code == 403 and _error(r)["error_code"] == "account_permission_denied"
    assert store.get_user_by_username("owner2") is None

    # store 层（含 actor=None 的可信内部调用）同样不能制造第二个 owner
    with pytest.raises(ac.AccountPermissionError):
        store.update_user(admin_id, actor_id=owner_id, role="owner")
    with pytest.raises(ac.AccountPermissionError):
        store.set_role(admin_id, "owner")
    assert store.get_user(admin_id)["role"] == "admin"
    assert [u["id"] for u in store.list_users() if u["role"] == "owner"] == [owner_id]

    # 最后一名启用 owner 不能禁用/降权（store 无 actor 的内部路径也拦住）
    with pytest.raises(ac.LastOwnerError):
        store.set_enabled(owner_id, False)
    with pytest.raises(ac.LastOwnerError):
        store.set_role(owner_id, "member")
    with pytest.raises(ac.SelfActionForbiddenError):
        store.update_user(owner_id, actor_id=owner_id, enabled=False)
    with pytest.raises(ac.SelfActionForbiddenError):
        store.update_user(owner_id, actor_id=owner_id, role="member")
    still = store.get_user(owner_id)
    assert still["enabled"] is True and still["role"] == "owner"

    # HTTP 也不能自禁/自降
    r = _patch(oc, "/api/accounts/%d" % owner_id, {"enabled": False}, csrf)
    assert r.status_code == 403 and _error(r)["error_code"] == "account_self_forbidden"
    r = _patch(oc, "/api/accounts/%d" % owner_id, {"role": "member"}, csrf)
    assert r.status_code == 403 and _error(r)["error_code"] == "account_self_forbidden"


# ---------------------------------------------------------------------------
# 5) member：只读成员名单；不能访问账号管理；名单不泄密
# ---------------------------------------------------------------------------
def test_member_roster_readonly_and_no_secret_leak(env):
    app, store = env["app"], env["store"]
    mc, csrf = _login(app, MEMBER_USER, MEMBER_PW)

    r = mc.get("/api/lab_members")
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True and len(data["members"]) == 5
    expected = {"id", "username", "display_name", "role", "enabled", "online",
                "online_devices", "created_at", "last_seen"}
    for m in data["members"]:
        assert set(m) == expected
        assert isinstance(m["id"], int) and isinstance(m["username"], str)
        assert m["role"] in ("owner", "admin", "member")
        assert isinstance(m["enabled"], bool)
        assert isinstance(m["online"], bool)
        assert isinstance(m["online_devices"], int) and m["online_devices"] >= 0
        assert m["online"] == (m["enabled"] and m["online_devices"] > 0)
        assert isinstance(m["created_at"], (int, float))
        assert m["last_seen"] is None or isinstance(m["last_seen"], (int, float))
    assert {m["role"] for m in data["members"]} == {"owner", "admin", "member"}
    by_user = {m["username"]: m for m in data["members"]}
    assert by_user[MEMBER_USER]["last_seen"] is not None  # 刚登录过
    assert by_user[MEMBER2_USER]["last_seen"] is None    # 从未登录过
    assert by_user[MEMBER_USER]["online"] is True and by_user[MEMBER_USER]["online_devices"] == 1
    assert by_user[MEMBER2_USER]["online"] is False and by_user[MEMBER2_USER]["online_devices"] == 0
    assert by_user[OWNER_USER]["online"] is False and by_user[OWNER_USER]["online_devices"] == 0

    raw = r.get_data(as_text=True).lower()
    for forbidden in ("password", "pbkdf2", "password_hash", "csrf", "session", "secret",
                      "sid", "must_change_password", "session_version"):
        assert forbidden not in raw, forbidden

    # /api/accounts/roster 是同一份只读名单的别名
    r2 = mc.get("/api/accounts/roster")
    assert r2.status_code == 200
    roster2 = json.loads(r2.get_data(as_text=True))["members"]
    assert [m["id"] for m in roster2] == [m["id"] for m in data["members"]]
    assert {m["role"] for m in roster2} == {"owner", "admin", "member"}
    assert set(roster2[0]) == expected

    # 管理 API 全部 403（读/写/重置）
    assert mc.get("/api/accounts").status_code == 403
    assert _error(mc.get("/api/accounts"))["error_code"] == "account_admin_required"
    r = _post(mc, "/api/accounts", {"username": "zzz", "password": "Zzz-Pass-1234!"}, csrf)
    assert r.status_code == 403
    r = _patch(mc, "/api/accounts/%d" % env["member2"]["id"], {"enabled": False}, csrf)
    assert r.status_code == 403
    r = _post(mc, "/api/accounts/%d/reset_password" % env["owner"]["id"],
              {"password": "Zzz-Pass-1234!"}, csrf)
    assert r.status_code == 403
    assert store.get_user(env["owner"]["id"])["enabled"] is True
    assert store.get_user(env["member2"]["id"])["enabled"] is True

    # /accounts 403 更加友好页（不含管理表格，引导去 /members）；/members 可读
    r = mc.get("/accounts")
    assert r.status_code == 403
    html = r.get_data(as_text=True)
    assert "需要管理员权限" in html and 'href="/members"' in html and "<table" not in html
    r = mc.get("/members")
    assert r.status_code == 200
    page = r.get_data(as_text=True)
    assert "实验室成员" in page and "返回 LabScope" in page
    for label in ("OP（群主）", "管理员", "成员"):
        assert label in page
    for username in (OWNER_USER, ADMIN_USER, MEMBER_USER, MEMBER2_USER):
        assert username in page
    # /members 现在是自包含页面：内联网成员状态轮询 + 自助改密表单（无外部脚本/样式）
    assert "<script" in page and "<script src" not in page
    assert "/api/lab_members" in page and "setInterval" in page and "3000" in page
    assert "textContent" in page and "innerHTML" not in page
    assert "在线状态" in page and "在线端数" in page and "最后在线" in page
    assert "/api/auth/change_password" in page and 'name="current_password"' in page
    assert 'name="new_password"' in page and 'name="confirm_password"' in page
    assert "X-CSRF-Token" in page and "密码已修改，其他设备已下线" in page
    assert "https://" not in page and "http://" not in page  # 自包含，无外部资源

    # 未登录：API 401；页面 302 去登录
    anon = app.test_client()
    assert anon.get("/api/lab_members").status_code == 401
    resp = anon.get("/members")
    assert resp.status_code == 302 and "/login" in resp.headers.get("Location", "")


# ---------------------------------------------------------------------------
# 6) 旧 DB（users CHECK 只有 admin/member）自动迁移：角色/哈希/会话/外键/序列
# ---------------------------------------------------------------------------
OLD_SCHEMA_SQL = """
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('admin','member')),
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
    must_change_password INTEGER NOT NULL DEFAULT 0 CHECK (must_change_password IN (0,1)),
    session_version INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE sessions (
    sid_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    session_version INTEGER NOT NULL,
    created_at REAL NOT NULL,
    last_seen_at REAL NOT NULL,
    idle_expires_at REAL NOT NULL,
    absolute_expires_at REAL NOT NULL,
    revoked_at REAL
);
CREATE INDEX idx_sessions_user_r906 ON sessions(user_id);
CREATE INDEX idx_sessions_abs_r906 ON sessions(absolute_expires_at);
"""


def _build_old_db(db_path, now):
    p1, p2, p3, p4 = ("Old-Admin-Pass-1!", "Old-Admin2-Pass-2!",
                      "Old-Member-Pass-3!", "Old-DisabledAdmin-Pass-4!")
    h1 = ac.hash_password(p1, iterations=100_000)
    h2 = ac.hash_password(p2, iterations=100_000)
    h3 = ac.hash_password(p3, iterations=100_000)
    h4 = ac.hash_password(p4, iterations=100_000)
    conn = sqlite3.connect(str(db_path))
    conn.executescript(OLD_SCHEMA_SQL)
    conn.execute("INSERT INTO meta(key,value) VALUES('session_secret',?)", ("a" * 64,))
    rows = [
        (1, "oldadmin", "老管理员", h1, "admin", 1, 0, 1, 1001.0, 1001.0),
        (2, "oldadmin2", "老管理员二", h2, "admin", 1, 0, 1, 1002.0, 1002.0),
        (3, "oldmember", "老成员", h3, "member", 1, 0, 1, 1003.0, 1003.0),
        (4, "olddisabled", "老停用管理", h4, "admin", 0, 0, 1, 1004.0, 1004.0),
    ]
    conn.executemany(
        "INSERT INTO users(id,username,display_name,password_hash,role,enabled,"
        "must_change_password,session_version,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)", rows)
    # 两个仍有效（session_version 匹配、未过期、未撤销）的旧会话
    sid1 = "old-session-sid-1"
    sid2 = "old-session-sid-2"
    sessions = [
        (hashlib.sha256(sid1.encode()).hexdigest(), 1, "old-csrf-1", 1,
         now - 100, now - 10, now + 3600, now + 7200, None),
        (hashlib.sha256(sid2.encode()).hexdigest(), 3, "old-csrf-2", 1,
         now - 100, now - 10, now + 3600, now + 7200, None),
    ]
    conn.executemany(
        "INSERT INTO sessions(sid_hash,user_id,csrf_token,session_version,created_at,"
        "last_seen_at,idle_expires_at,absolute_expires_at,revoked_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)", sessions)
    # 自增序列被人为抬高，验证迁移不会回退序列
    conn.execute("UPDATE sqlite_sequence SET seq=42 WHERE name='users'")
    conn.commit()
    conn.row_factory = sqlite3.Row
    before_users = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY id")]
    before_sessions = [dict(r) for r in conn.execute(
        "SELECT * FROM sessions ORDER BY sid_hash")]
    fk_before = [tuple(r) for r in conn.execute("PRAGMA foreign_key_list(sessions)")]
    seq_before = int(conn.execute(
        "SELECT seq FROM sqlite_sequence WHERE name='users'").fetchone()[0])
    conn.close()
    return {"passwords": [p1, p2, p3, p4], "sid1": sid1, "sid2": sid2,
            "users": before_users, "sessions": before_sessions,
            "fk": fk_before, "seq": seq_before, "now": now}


def test_old_schema_db_migration_preserves_hashes_sessions_fk_sequence_and_promotes_oldest_admin(
        tmp_path, monkeypatch):
    db = tmp_path / "old_accounts.sqlite3"
    old = _build_old_db(db, time.time())
    assert old["seq"] == 42

    store = ac.AccountStore(db)
    store.initialize()

    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    try:
        sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'").fetchone()["sql"]
        assert "role IN ('owner','admin','member')" in sql
        after_users = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY id")]
        after_sessions = [dict(r) for r in conn.execute(
            "SELECT * FROM sessions ORDER BY sid_hash")]
        fk_after = [tuple(r) for r in conn.execute("PRAGMA foreign_key_list(sessions)")]
        seq_after = int(conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='users'").fetchone()[0])
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()

    # 行数、密码哈希、全部列都保留；只有最早的启用 admin (id=1) 升为 owner
    assert len(after_users) == len(old["users"]) == 4
    for before, after in zip(old["users"], after_users):
        assert after["id"] == before["id"]
        assert after["username"] == before["username"]
        assert after["password_hash"] == before["password_hash"]
        assert after["must_change_password"] == before["must_change_password"]
        assert after["session_version"] == before["session_version"]
        assert after["created_at"] == before["created_at"]
        assert after["enabled"] == before["enabled"]
        if before["id"] == 1:
            assert before["role"] == "admin" and after["role"] == "owner"
            # 仅“提升为 owner”这一行会把 updated_at 记为提升时间（审计时间戳）
            assert after["updated_at"] >= before["updated_at"]
        else:
            assert after["role"] == before["role"]
            assert after["updated_at"] == before["updated_at"]
    assert [u["role"] for u in after_users] == ["owner", "admin", "member", "admin"]
    assert old["passwords"] and ac.verify_password(old["passwords"][0], after_users[0]["password_hash"])
    for pw, row in zip(old["passwords"], old["users"]):
        assert ac.verify_password(pw, row["password_hash"])

    # 会话、外键、自增序列完整保留
    assert after_sessions == old["sessions"]
    assert fk_after == old["fk"]
    assert any(("users" in str(part)) for part in fk_after[0])
    assert seq_after == 42

    # 新 CHECK 接受 owner、拒绝非法角色（在临时库里验证，回滚不留数据）
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("BEGIN")
        conn.execute(
            "INSERT INTO users(username,display_name,password_hash,role,enabled,"
            "must_change_password,session_version,created_at,updated_at) "
            "VALUES('checkowner','x','x','owner',1,0,1,?,?)", (1.0, 1.0))
        conn.execute("ROLLBACK")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO users(username,display_name,password_hash,role,enabled,"
                "must_change_password,session_version,created_at,updated_at) "
                "VALUES('badrole','x','x','superadmin',1,0,1,?,?)", (1.0, 1.0))
    finally:
        conn.close()

    # initialize 幂等：再次运行不重复改角色/不丢序列/不动会话
    store.initialize()
    conn = sqlite3.connect(str(db))
    try:
        assert int(conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='users'").fetchone()[0]) == 42
        assert conn.execute("SELECT COUNT(*) FROM users WHERE role='owner'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 2
    finally:
        conn.close()

    # 旧会话仍有效，并随用户角色迁移立即成为 owner 会话
    got = store.get_session(old["sid1"], idle_seconds=28800)
    assert got is not None and got["user"]["id"] == 1 and got["user"]["role"] == "owner"

    # 旧密码仍可登录（真实安装流程会再走一次 initialize）
    _set_env(monkeypatch, db)
    app = _new_app(tmp_path)
    client, _ = _login(app, "oldadmin", old["passwords"][0])
    me = client.get("/api/auth/status").get_json()["user"]
    assert me["id"] == 1 and me["role"] == "owner" and me["display_name"] == "老管理员"
    # 迁移后 owner 拥有原来的管理能力
    r = _patch(client, "/api/accounts/3", {"role": "admin"}, _)
    assert r.status_code == 200 and r.get_json()["user"]["role"] == "admin"
    # 另一名老 admin 仍为 admin（不会被误升）
    assert store.get_user(2)["role"] == "admin"

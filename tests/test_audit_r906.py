# -*- coding: utf-8 -*-
"""r906 统一操作审计日志的测试（独立 SQLite，不影响 app/server.py / UI）。

覆盖：写请求一条日志、GET 不写、4xx/5xx 失败也写、actor 只取 g.user/签名 session、
不记 body/query/Authorization/Cookie/password、endpoint 映射与 fallback、
after cursor 分页（升序、limit 截断 200、has_more/has_gap）、并发不丢不 locked、
retention 后审计仍在、append-only trigger、accounts sink 去重、静态写路由覆盖。
"""
from __future__ import annotations

import ast
import json
import os
import sqlite3
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from flask import Flask, g, jsonify, request, session  # noqa: E402

import audit_r906 as audit  # noqa: E402

USERS = {
    "alice": {
        "id": 7, "username": "alice", "display_name": "Alice 审核员",
        "role": "member", "enabled": True, "must_change_password": False,
    },
    "bob": {
        "id": 8, "username": "bob", "display_name": "Bob 管理员",
        "role": "admin", "enabled": True, "must_change_password": False,
    },
}


def _rows(db: Path) -> list[dict]:
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM audit_log ORDER BY id ASC").fetchall()]
    finally:
        conn.close()


def _count(db: Path) -> int:
    conn = sqlite3.connect(str(db))
    try:
        return int(conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0])
    finally:
        conn.close()


def _login(client, uid: str = "alice") -> None:
    with client.session_transaction() as sess:
        sess["test_uid"] = uid


def _json_no_secret(values: list[str], secrets: list[str]) -> None:
    blob = "\n".join(values)
    for secret in secrets:
        assert secret not in blob, f"secret leaked: {secret}"


def _add_dummy_routes(app: Flask, tmp_path: Path) -> None:
    """endpoint 名与真实 server/accounts 一致，便于测映射；不依赖真实 server。"""

    def _review(event_id: str, action: str = ""):
        data = request.get_json(silent=True) or {}
        if data.get("fail") is True:
            return jsonify({"ok": False, "error": "forced fail"}), 400
        return jsonify({"ok": True, "event_id": event_id, "action": action or data.get("action", "confirm")})

    app.add_url_rule("/api/events/<event_id>/<action>", "api_event_review", _review, methods=["POST"])

    def _undo(event_id: str):
        return jsonify({"ok": True, "event_id": event_id})

    app.add_url_rule("/api/events/<event_id>/review/undo", "api_event_review_undo", _undo, methods=["POST"])

    def _settings():
        data = request.get_json(silent=True) or {}
        if data.get("fail") is True:
            return jsonify({"ok": False, "error": "bad settings"}), 400
        return jsonify({"ok": True})

    app.add_url_rule("/api/settings", "api_settings_save", _settings, methods=["POST"])

    def _retention():
        # 模拟业务 retention：只删业务库与业务文件，绝不碰 audit sqlite。
        bconn = sqlite3.connect(str(tmp_path / "business.sqlite3"))
        try:
            bconn.execute("CREATE TABLE IF NOT EXISTS samples (id INTEGER PRIMARY KEY, note TEXT)")
            bconn.execute("INSERT INTO samples(note) VALUES ('x')")
            bconn.execute("DELETE FROM samples")
            bconn.commit()
        finally:
            bconn.close()
        (tmp_path / "reports").mkdir(parents=True, exist_ok=True)
        (tmp_path / "reports" / "business_sample.txt").write_text("old", encoding="utf-8")
        (tmp_path / "reports" / "business_sample.txt").unlink(missing_ok=True)
        return jsonify({"ok": True, "deleted": {"files": 1}})

    app.add_url_rule("/api/retention/run", "api_retention_run", _retention, methods=["POST"])

    def _unregistered_write():
        data = request.get_json(silent=True) or {}
        code = int(data.get("status", 200))
        return jsonify({"ok": code < 400, "status": code}), code

    app.add_url_rule("/api/test/fallback-write", "r906_dummy_unregistered_write", _unregistered_write, methods=["POST"])
    app.add_url_rule("/api/test/fallback-put", "r906_dummy_unregistered_put", _unregistered_write, methods=["PUT"])

    def _ping():
        return jsonify({"ok": True})

    app.add_url_rule("/api/ping", "r906_dummy_ping", _ping, methods=["GET"])

    def _sink_ok():
        audit.audit_sink(
            "login_success", actor=USERS["alice"], target=USERS["alice"],
            summary="手工 sink 登录成功", status="success", ip="203.0.113.9", username="alice",
        )
        return jsonify({"ok": True})

    app.add_url_rule("/api/test/manual-sink", "r906_dummy_manual_sink", _sink_ok, methods=["POST"])

    def _sink_fail():
        audit.audit_sink(
            "login_failed", actor=None, target=None,
            summary="手工 sink 登录失败", status="failure", username="attempted-name",
            reason="invalid_credentials", password="SHOULD-NOT-LEAK",
        )
        return jsonify({"ok": False, "error": "bad login"}), 401

    app.add_url_rule("/api/test/manual-sink-fail", "r906_dummy_manual_sink_fail", _sink_fail, methods=["POST"])

    def _boom():
        raise RuntimeError("R906-BOOM-UNCLASSIFIED")

    app.add_url_rule("/api/test/boom", "r906_dummy_boom", _boom, methods=["POST"])


@pytest.fixture()
def env(tmp_path: Path, monkeypatch):
    db = tmp_path / "custom_audit.sqlite3"
    monkeypatch.setenv("SAFETY_AUDIT_R906_DB", str(db))
    app = Flask(__name__)
    app.config.update(SECRET_KEY="r906-test-secret-key", PROPAGATE_EXCEPTIONS=False)
    _add_dummy_routes(app, tmp_path)

    @app.before_request
    def _test_identity_from_signed_session():
        # 测试模拟 accounts gate 的 g.user 注入：只从签名 session 的测试用户 id 取。
        uid = session.get("test_uid")
        if uid in USERS:
            g.user = dict(USERS[uid])

    log = audit.install_audit_r906(app, tmp_path)
    return {"app": app, "client": app.test_client(), "log": log, "db": db, "tmp": tmp_path}


# ---------------------------------------------------------------------------
# 1. 安装、写一条、GET 不写、失败也写、actor/sensitive
# ---------------------------------------------------------------------------
def test_anonymous_write_is_not_auto_logged(env):
    """r906 安全复核：未认证请求被 gate 401 后不得自动写审计（否则匿名可灌库）。"""
    client, db = env["client"], env["db"]
    before = _count(db)
    resp = client.post("/api/test/fallback-write", json={"status": 401})
    assert resp.status_code == 401
    assert _count(db) == before


def test_install_env_override_idempotent_and_single_write_log(env):
    app, client, log, db, tmp = env["app"], env["client"], env["log"], env["db"], env["tmp"]
    assert log.path == db
    assert app.extensions["audit_r906"] is log
    assert audit.get_audit_r906(app) is log
    assert not (tmp / "reports" / "audit_r906.sqlite3").exists()
    # 重复安装幂等：不重复 hook，不重复路由
    assert audit.install_audit_r906(app, tmp) is log

    _login(client)
    before = _count(db)
    resp = client.post("/api/settings", json={
        "reviewer": "mallory", "actor": {"id": 999, "username": "mallory"},
        "approved_by": "mallory", "password": "PW-UNIQUE-A", "api_key": "SK-UNIQUE-B",
        "nested": {"token": "TOK-UNIQUE-C"},
    }, query_string={"token": "QS-UNIQUE-D", "reviewer": "mallory"},
        headers={
            "Authorization": "Bearer AUTH-UNIQUE-E", "Cookie": "session=COOKIE-UNIQUE-F",
            "X-Forwarded-User": "mallory",
        })
    assert resp.status_code == 200
    rows = _rows(db)
    assert len(rows) == before + 1
    row = rows[-1]
    assert row["event"] == "settings_save"
    assert row["summary"] == "保存系统设置"
    assert row["actor_id"] == 7
    assert row["username"] == "alice"
    assert row["display_name"] == "Alice 审核员"
    assert row["method"] == "POST"
    assert row["path"] == "/api/settings"  # 不含 query
    assert row["target_type"] == "settings"
    assert row["status"] == 200 and row["result"] == "ok"
    assert row["request_id"]
    details = json.loads(row["details_json"])
    assert details["action"] == "save"
    blob = "\n".join(str(v) for v in row.values())
    _json_no_secret([blob], [
        "PW-UNIQUE-A", "SK-UNIQUE-B", "TOK-UNIQUE-C", "QS-UNIQUE-D",
        "AUTH-UNIQUE-E", "COOKIE-UNIQUE-F", "mallory", "Bearer", "password", "api_key",
    ])

    # GET 不写审计；查询本身也是 GET，同样不写
    c_before = _count(db)
    assert client.get("/api/ping").status_code == 200
    got = client.get("/api/audit/recent?limit=10")
    assert got.status_code == 200
    assert _count(db) == c_before

    # 失败也记：4xx + 5xx（含未登记 endpoint fallback）
    assert client.post("/api/test/fallback-write", json={"status": 400}).status_code == 400
    assert client.post("/api/test/fallback-write", json={"status": 503}).status_code == 503
    assert client.put("/api/test/fallback-put", json={"status": 422}).status_code == 422
    rows2 = _rows(db)
    tail = rows2[-3:]
    assert [(r["event"], r["status"], r["result"]) for r in tail] == [
        ("write_request", 400, "error"), ("write_request", 503, "error"), ("write_request", 422, "error"),
    ]
    assert all("未登记写操作" in r["summary"] for r in tail)
    assert all(r["actor_id"] == 7 for r in tail)
    # 每个请求只记一次：fallback 3 笔请求只新增 3 行
    assert len(rows2) == len(rows) + 3

    # 未处理异常也记录（500），且不是 traceback/异常消息入 summary
    boom = client.post("/api/test/boom", json={})
    assert boom.status_code == 500
    last = _rows(db)[-1]
    assert last["status"] == 500 and last["result"] == "error"
    assert "R906-BOOM-UNCLASSIFIED" not in json.dumps(last, ensure_ascii=False)


def test_query_requires_login_and_actor_from_g_user(env):
    app, client, db = env["app"], env["client"], env["db"]
    anon = app.test_client()
    assert anon.get("/api/audit/recent").status_code == 401
    assert anon.get("/api/audit/recent").get_json()["error_code"] == "account_auth_required"
    assert _count(db) == 0  # 未登录 GET 不写审计

    # 请求里伪造 reviewer/actor，actor 仍只能来自测试 gate 写的 g.user
    _login(client, "bob")
    r = client.post("/api/test/fallback-write", json={
        "reviewer": "mallory", "actor": {"id": 1, "username": "mallory"},
        "username": "mallory", "actor_id": 1,
    })
    assert r.status_code == 200
    row = _rows(db)[-1]
    assert (row["actor_id"], row["username"], row["display_name"]) == (8, "bob", "Bob 管理员")
    item = client.get("/api/audit/recent").get_json()["items"][-1]
    assert item["actor"] == {"id": 8, "username": "bob", "display_name": "Bob 管理员"}


# ---------------------------------------------------------------------------
# 2. 语义映射：改判/复核、undo、target 从 view_args 拼接；无 query 泄漏
# ---------------------------------------------------------------------------
def test_review_event_undo_mapping_and_api_contract(env):
    client, db = env["client"], env["db"]
    _login(client)
    r = client.post(
        "/api/events/evt_ABC%20123/reject?reviewer=mallory&token=QS-LEAK",
        json={"reviewer": "mallory", "action": "confirm", "note": "NOTE-SHOULD-NOT-LEAK"},
        headers={"Authorization": "Bearer AUTH-LEAK"},
    )
    assert r.status_code == 200
    row = _rows(db)[-1]
    assert row["event"] == "event_review:reject"
    assert row["actor_id"] == 7 and row["username"] == "alice"
    assert row["target_type"] == "event"
    assert row["target_id"] == "evt_ABC 123"
    assert "驳回" in row["summary"] and "evt_ABC 123" in row["summary"]
    assert "QS-LEAK" not in row["path"] and "?" not in row["path"]
    blob = json.dumps(row, ensure_ascii=False)
    assert "NOTE-SHOULD-NOT-LEAK" not in blob and "AUTH-LEAK" not in blob

    r2 = client.post("/api/events/evt_ABC%20123/review/undo", json={"reviewer": "mallory"})
    assert r2.status_code == 200
    row2 = _rows(db)[-1]
    assert row2["event"] == "event_review:undo"
    assert row2["target_type"] == "event" and row2["target_id"] == "evt_ABC 123"
    assert "撤销" in row2["summary"]

    data = client.get("/api/audit/recent?limit=10").get_json()
    assert data["ok"] is True and data["latest_id"] == row2["id"]
    item = data["items"][-2]
    assert item["id"] == row["id"] and item["event"] == "event_review:reject"
    assert item["action"] == "reject"
    assert item["actor"] == {"id": 7, "username": "alice", "display_name": "Alice 审核员"}
    assert item["target"] == {"type": "event", "id": "evt_ABC 123", "label": "事件 evt_ABC 123"}
    assert item["result"] == "ok" and item["status"] == 200
    assert "details" not in item  # API 不暴露 details_json


# ---------------------------------------------------------------------------
# 3. 游标分页 / has_more / has_gap / limit 200
# ---------------------------------------------------------------------------
def test_cursor_pagination_ascending_and_no_writes(env):
    client, log, db = env["client"], env["log"], env["db"]
    ids = [log.record("manual_op", f"条目 {i}", actor_id=1, username="tester") for i in range(5)]
    before = _count(db)
    _login(client)

    page = client.get("/api/audit/recent?limit=3").get_json()
    assert page["ok"] and [x["id"] for x in page["items"]] == ids[-3:]
    assert page["latest_id"] == ids[-1]
    assert page["has_more"] is False and page["has_older"] is True
    assert page["limit"] == 3

    p2 = client.get(f"/api/audit/recent?after={ids[1]}&limit=2").get_json()
    assert [x["id"] for x in p2["items"]] == ids[2:4]
    assert p2["has_more"] is True and p2["has_gap"] is True
    assert p2["latest_id"] == ids[4]

    p3 = client.get(f"/api/audit/recent?after={ids[3]}&limit=2").get_json()
    assert [x["id"] for x in p3["items"]] == [ids[4]]
    assert p3["has_more"] is False and p3["has_gap"] is False

    p4 = client.get(f"/api/audit/recent?after={ids[4]}&limit=2").get_json()
    assert p4["items"] == [] and p4["latest_id"] == ids[4]

    # 非法参数 400；不写审计
    assert client.get("/api/audit/recent?after=abc").status_code == 400
    assert client.get("/api/audit/recent?limit=0").status_code == 400
    assert client.get("/api/audit/recent?limit=abc").status_code == 400
    assert _count(db) == before


def test_limit_truncates_and_caps_at_200(env):
    client, log, db = env["client"], env["log"], env["db"]
    records = [log.record("bulk_op", f"批量 {i}", username="bulk") for i in range(205)]
    assert records == sorted(records)
    _login(client)

    p = client.get("/api/audit/recent?after=0&limit=500").get_json()
    assert p["ok"] and p["limit"] == 200
    assert len(p["items"]) == 200
    assert [x["id"] for x in p["items"]] == records[:200]
    assert p["latest_id"] == records[-1]
    assert p["has_more"] is True and p["has_gap"] is True

    p2 = client.get(f"/api/audit/recent?after={p['items'][-1]['id']}&limit=500").get_json()
    assert [x["id"] for x in p2["items"]] == records[200:]
    assert p2["has_more"] is False
    assert len(log.recent(limit=999)) == 200


# ---------------------------------------------------------------------------
# 4. 并发：每次新建连接 + 锁 + busy retry；不丢不 locked
# ---------------------------------------------------------------------------
def test_threads_concurrent_records_no_loss_no_database_locked(env):
    log, db = env["log"], env["db"]
    workers = 8
    per_worker = 20
    errors: list[BaseException] = []
    err_lock = threading.Lock()

    def work(i: int):
        try:
            local = log if i % 2 == 0 else audit.AuditLog(log.path)
            for j in range(per_worker):
                local.record("concurrency_op", f"t{i}-{j}", actor_id=i, username=f"user{i}")
        except BaseException as exc:  # noqa: BLE001
            with err_lock:
                errors.append(exc)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for fut in [pool.submit(work, i) for i in range(workers)]:
            fut.result()
    assert not errors, [f"{type(e).__name__}: {e}" for e in errors]
    rows = _rows(db)
    assert len(rows) == workers * per_worker
    ids = [r["id"] for r in rows]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)
    conn = sqlite3.connect(str(db))
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 5. retention 不删审计；append-only trigger；敏感 details
# ---------------------------------------------------------------------------
def test_retention_keeps_audit_and_sqlite_is_append_only(env):
    client, db, tmp = env["client"], env["db"], env["tmp"]
    _login(client)
    assert client.post("/api/retention/run", json={"confirm": True, "preview_token": "dummy"}).status_code == 200
    rows = _rows(db)
    assert len(rows) == 1
    assert rows[0]["event"] == "retention_run"
    assert rows[0]["target_type"] == "retention"
    assert rows[0]["status"] == 200 and rows[0]["result"] == "ok"
    assert (tmp / "business.sqlite3").exists()  # 业务库文件仍在，但业务表已删
    bconn = sqlite3.connect(str(tmp / "business.sqlite3"))
    try:
        assert bconn.execute("SELECT COUNT(*) FROM samples").fetchone()[0] == 0
    finally:
        bconn.close()

    conn = sqlite3.connect(str(db))
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM audit_log")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE audit_log SET summary = 'tampered'")
        assert conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == 1
        assert conn.execute("SELECT summary FROM audit_log").fetchone()[0] == "执行数据清理"
    finally:
        conn.close()
    # 另一实例再写仍可追加
    audit.AuditLog(db).record("after_retention", "retention 之后仍可追加")
    assert _count(db) == 2


def test_sensitive_details_whitelist_and_length_limits(env):
    log, db = env["log"], env["db"]
    rid = log.record(
        "settings_save", "保存设置",
        details={
            "password": "PW-SECRET", "api_key": "SK-SECRET", "cookie": "COOKIE-SECRET",
            "authorization": "Bearer BAD", "body": "RAW-BODY-SECRET",
            "nested": {"secret": "NESTED-SECRET"}, "username": "alice",
            "role": "admin", "enabled": True, "count": 3, "days": 7,
            "reason": "rate_limited", "changes": ["role", "enabled"],
            "note": "AUTH Beautiful", "long": "x" * 500,
        },
    )
    row = _rows(db)[-1]
    details = json.loads(row["details_json"])
    assert details["action"] == "settings_save"
    assert details["username"] == "alice" and details["role"] == "admin"
    assert details["enabled"] is True and details["count"] == 3 and details["days"] == 7
    assert details["changes"] == ["role", "enabled"] and details["reason"] == "rate_limited"
    blob = row["details_json"]
    _json_no_secret([blob], [
        "PW-SECRET", "SK-SECRET", "COOKIE-SECRET", "Bearer BAD", "RAW-BODY-SECRET",
        "NESTED-SECRET", "nested", "password", "api_key", "cookie", "authorization",
        "note", "long",
    ])
    assert len(blob) <= audit._MAX_DETAILS_JSON
    assert row["id"] == rid

    # 嵌套 changes（accounts 的 before/after 结构）只保留白名单业务字段
    rid2 = log.record("account_update", "修改账号", details={"changes": {
        "enabled": {"before": True, "after": False},
        "role": {"before": "member", "after": "admin"},
        "display_name": {"before": "A", "after": "B"},
        "password": {"before": "PW-X", "after": "PW-Y"},
    }})
    d2 = json.loads(_rows(db)[-1]["details_json"])
    assert d2["changes"]["enabled"] == {"before": True, "after": False}
    assert "password" not in d2["changes"]
    assert "PW-X" not in json.dumps(d2)
    assert rid2


# ---------------------------------------------------------------------------
# 6. accounts 通用 sink：请求内排队、真实状态、跳过自动、无重复；请求外直接落
# ---------------------------------------------------------------------------
def test_accounts_sink_dedup_real_status_and_outside_request(env):
    client, db, log = env["client"], env["db"], env["log"]
    _login(client)
    r = client.post("/api/test/manual-sink", json={"reviewer": "mallory"})
    assert r.status_code == 200
    rows = _rows(db)
    assert len(rows) == 1  # 手工 sink 有记录，自动 fallback 没有再加一条
    row = rows[0]
    assert row["event"] == "account_login"  # login_success 归一到 account_login
    assert row["summary"] == "手工 sink 登录成功"
    assert row["status"] == 200 and row["result"] == "ok"
    assert row["actor_id"] == 7 and row["username"] == "alice"
    assert row["target_type"] == "account" and row["target_id"] == "7"
    assert row["path"] == "/api/test/manual-sink"
    d = json.loads(row["details_json"])
    assert d["ip"] == "203.0.113.9"
    assert d["username"] == "alice"

    # actor=None 的失败登录：真实 401，仍只有一条；attempted username 可见
    f = client.post("/api/test/manual-sink-fail", json={"username": "body-name"})
    assert f.status_code == 401
    rows = _rows(db)
    assert len(rows) == 2
    fail = rows[-1]
    assert fail["event"] == "account_login_failed"
    assert fail["actor_id"] is None and fail["username"] == "attempted-name"
    assert fail["status"] == 401 and fail["result"] == "error"
    assert "SHOULD-NOT-LEAK" not in json.dumps(fail, ensure_ascii=False)
    assert "body-name" not in json.dumps(fail, ensure_ascii=False)

    # 请求外：直接落库，返回 id
    rid = audit.audit_sink("account_created", actor={"id": 1, "username": "admin"},
                           target={"type": "account", "id": 99}, summary="创建账号",
                           status="success", username="newuser")
    assert isinstance(rid, int) and rid > 0
    assert _rows(db)[-1]["event"] == "account_create"

    rid2 = audit.record_auth_event("account_login_failed", username="tried",
                                   result="error", summary="登录失败", status=401)
    assert isinstance(rid2, int)
    last = _rows(db)[-1]
    assert last["event"] == "account_login_failed" and last["result"] == "error" and last["status"] == 401


# ---------------------------------------------------------------------------
# 7. 静态写路由覆盖：server 44 + r905 3 + accounts 6（另加 r904 条件 2）全映射
# ---------------------------------------------------------------------------
def _write_endpoints_from_source(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            attr = dec.func.attr
            if attr not in {"route", "get", "post", "put", "patch", "delete"}:
                continue
            methods = {attr.upper()} if attr != "route" else set()
            for kw in dec.keywords:
                if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                    methods = {e.value for e in kw.value.elts if isinstance(e, ast.Constant)}
            if methods & {"POST", "PUT", "PATCH", "DELETE"}:
                found.add(node.name)
    return found


def test_static_write_routes_all_mapped(env):
    sources = [
        ROOT / "app" / "server.py",
        ROOT / "src" / "remote_access_control_r905.py",
        ROOT / "src" / "remote_access_r904.py",
        ROOT / "src" / "accounts_r906.py",
    ]
    all_write: set[str] = set()
    by_file = {}
    for src in sources:
        if src.exists():
            eps = _write_endpoints_from_source(src)
            by_file[src.name] = len(eps)
            all_write |= eps
    known = audit.audit_known_endpoints()
    unmapped = sorted(all_write - known)
    print("r906-audit write endpoints by file:", by_file, "total:", len(all_write))
    print("r906-audit covered endpoints:", ", ".join(sorted(all_write & known)))
    print("r906-audit unmapped write endpoints:", unmapped)
    assert not unmapped, f"write endpoints without audit mapping: {unmapped}"

    # 真实 app.url_map 覆盖率（dummy app：映射内 + 一个未登记 fallback 仍被 hook 记录）
    cov = audit.audit_route_coverage(env["app"])
    cov_names = {r["endpoint"] for r in cov["covered"]}
    assert "api_event_review" in cov_names and "api_settings_save" in cov_names
    assert "r906_dummy_unregistered_write" in {r["endpoint"] for r in cov["unmapped"]}
    print("r906-audit dummy app coverage:", json.dumps(cov, ensure_ascii=False))


def test_default_db_path_when_env_missing(tmp_path, monkeypatch):
    monkeypatch.delenv("SAFETY_AUDIT_R906_DB", raising=False)
    assert audit.resolve_audit_db_path(tmp_path) == tmp_path / "reports" / "audit_r906.sqlite3"
    app = Flask(__name__)
    app.config.update(SECRET_KEY="x", PROPAGATE_EXCEPTIONS=False)
    _add_dummy_routes(app, tmp_path)
    log = audit.install_audit_r906(app, tmp_path)
    assert log.path == tmp_path / "reports" / "audit_r906.sqlite3"
    assert log.path.exists()

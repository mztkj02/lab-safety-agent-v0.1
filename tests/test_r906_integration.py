# -*- coding: utf-8 -*-
"""r906 集成：accounts 登录 / CSRF 门禁 + 写路由操作人来自会话 + 统一审计。"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from server import create_app  # noqa: E402
import accounts_r906 as ac  # noqa: E402
from events import EventStore  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402

ADMIN_USERNAME = "rootadmin"
ADMIN_PASSWORD = "Admin-Pass-1234!"
ADMIN_DISPLAY = "登录显示名"
SPOOF_ADMIN = "冒名 admin"
ORIGIN = {"Origin": "http://localhost"}

_ENV_KEYS = (
    "SAFETY_ACCOUNTS_R906", "SAFETY_ACCOUNTS_R906_DB", "SAFETY_ACCOUNTS_COOKIE_SECURE",
    "SAFETY_ACCOUNTS_IDLE_SECONDS", "SAFETY_ACCOUNTS_ABSOLUTE_SECONDS",
    "SAFETY_ACCOUNTS_LOGIN_DELAY_S", "SAFETY_AUDIT_R906_DB", "SAFETY_REMOTE_ACCESS",
    "SAFETY_REMOTE_ACCESS_CONFIG", "SAFETY_REMOTE_COOKIE_SECURE",
    "SAFETY_REMOTE_PUBLIC_ORIGIN", "SAFETY_ALLOWED_HOSTS",
)


@pytest.fixture(autouse=True)
def _clean_r906_env(monkeypatch):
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


def _write_review_report(root: Path) -> None:
    session = root / "reports" / "sessions" / "20261224_r906"
    session.mkdir(parents=True, exist_ok=True)
    report = {
        "sample_id": "r906sample", "report_id": "20261224_r906",
        "generated_at": "2026-12-24T01:00:00+08:00",
        "findings": [{
            "finding_id": "f_r906", "risk_type": "ppe_missing", "status": "uncertain",
            "severity": "high", "evidence": "画面中人员未佩戴护目镜", "confidence": 0.4,
            "recommendation": "现场核对并补齐护目镜",
        }],
    }
    (session / "r906sample_report.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf-8")


def _enable_accounts_env(monkeypatch, tmp_path: Path) -> tuple[Path, Path]:
    accounts_db = tmp_path / "accounts_r906.sqlite3"
    audit_db = tmp_path / "audit_r906.sqlite3"
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906", "1")
    monkeypatch.setenv("SAFETY_ACCOUNTS_R906_DB", str(accounts_db))
    monkeypatch.setenv("SAFETY_AUDIT_R906_DB", str(audit_db))
    monkeypatch.setenv("SAFETY_ACCOUNTS_COOKIE_SECURE", "0")
    monkeypatch.setenv("SAFETY_ACCOUNTS_LOGIN_DELAY_S", "0")
    return accounts_db, audit_db


@pytest.fixture()
def app_env(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    _write_review_report(root)
    accounts_db, audit_db = _enable_accounts_env(monkeypatch, tmp_path)
    ac.init_admin(root, ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_DISPLAY)
    app = create_app(root)
    return {"root": root, "app": app, "accounts_db": accounts_db, "audit_db": audit_db}


def _login(app):
    client = app.test_client()
    resp = client.post("/api/auth/login", json={"username": ADMIN_USERNAME,
                                                "password": ADMIN_PASSWORD}, headers=ORIGIN)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    status = client.get("/api/auth/status")
    assert status.status_code == 200
    payload = status.get_json()
    assert payload["authenticated"] is True and payload["enabled"] is True
    assert payload["user"]["display_name"] == ADMIN_DISPLAY
    assert payload["csrf_token"]
    return client, payload["csrf_token"]


def _post(client, path, payload, csrf):
    return client.post(path, json=payload,
                       headers={**ORIGIN, "X-CSRF-Token": csrf})


def _first_event_id(client):
    resp = client.get("/api/events/review-queue")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    payload = resp.get_json()
    assert payload["ok"] and payload["count"] >= 1, payload
    return payload["events"][0]["event_id"]


def test_accounts_gate_requires_login_and_csrf(app_env):
    app = app_env["app"]
    # accounts + audit must be installed; r904 must not be (mutually exclusive).
    assert "accounts_r906" in app.extensions and "audit_r906" in app.extensions
    assert "accounts_r906_login_page" in app.view_functions
    assert "remote_login_page" not in app.view_functions
    assert app.config.get("REMOTE_ACCESS_ENABLED") is not True

    c = app.test_client()
    anon = c.get("/api/events/review-queue")
    assert anon.status_code == 401
    assert anon.get_json()["error_code"] == "account_auth_required"
    assert c.get("/api/audit/recent").status_code == 401
    assert c.post("/api/events/missing/confirm", json={"reviewer": SPOOF_ADMIN}).status_code == 401
    # status stays readable before login; says anonymous.
    st = c.get("/api/auth/status").get_json()
    assert st["enabled"] is True and st["authenticated"] is False

    c, csrf = _login(app)
    assert c.get("/api/events/review-queue").status_code == 200

    # Logged in but no CSRF -> 403, handler not reached.
    no_csrf = c.post("/api/events/missing/confirm", json={"reviewer": SPOOF_ADMIN}, headers=ORIGIN)
    assert no_csrf.status_code == 403
    assert no_csrf.get_json()["error_code"] == "account_csrf_invalid"
    # With CSRF -> passes the gate and reaches the handler's own 404.
    with_csrf = _post(c, "/api/events/missing/confirm", {"reviewer": SPOOF_ADMIN}, csrf)
    assert with_csrf.status_code == 404


def test_event_review_actor_is_session_display_not_spoofed_body(app_env):
    c, csrf = _login(app_env["app"])
    event_id = _first_event_id(c)
    resp = _post(c, f"/api/events/{event_id}/confirm", {
        "reviewer": SPOOF_ADMIN, "approved_by": SPOOF_ADMIN,
        "review_note": "r906 集成：确认事件",
    }, csrf)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    event = resp.get_json()["event"]
    assert event["status"] == "confirmed"
    assert event["reviewer"] == ADMIN_DISPLAY
    assert event["reviewer"] != SPOOF_ADMIN

    detail = c.get(f"/api/events/{event_id}").get_json()["event"]
    assert detail["reviewer"] == ADMIN_DISPLAY
    assert detail["reviews"][-1]["reviewer"] == ADMIN_DISPLAY

    # Direct DB evidence: event_reviews.reviewer is the login display name.
    con = sqlite3.connect(app_env["root"] / "reports" / "events.sqlite3")
    try:
        rows = con.execute(
            "SELECT reviewer FROM event_reviews WHERE event_id=? ORDER BY rowid", (event_id,)
        ).fetchall()
        assert rows and all(row[0] == ADMIN_DISPLAY for row in rows)
        actions = con.execute(
            "SELECT reviewer FROM human_review_actions WHERE event_id=?", (event_id,)
        ).fetchall()
        assert actions and all(row[0] == ADMIN_DISPLAY for row in actions)
    finally:
        con.close()


def test_undo_actor_is_current_session_and_old_history_is_kept(app_env):
    root = app_env["root"]
    c, csrf = _login(app_env["app"])
    event_id = _first_event_id(c)

    # Seed a review authored by someone else (legacy history), then undo it HTTP-side
    # while the client body still claims that old reviewer.
    loop = HumanReviewLoop(EventStore(root / "reports" / "events.sqlite3"),
                           project_root=root, auto_evolve=False, auto_dataset=False)
    seeded = loop.submit(event_id, "confirm", "旧复核人", "旧历史")
    assert seeded and seeded["event"]["reviewer"] == "旧复核人"

    resp = _post(c, f"/api/events/{event_id}/review/undo", {
        "reviewer": "旧复核人", "approved_by": "旧复核人", "note": "r906 撤销",
    }, csrf)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    event = resp.get_json()["event"]
    assert event["status"] == "uncertain"

    detail = c.get(f"/api/events/{event_id}").get_json()["event"]
    history = detail["review_actions"]
    confirm_rows = [row for row in history if row["action"] == "confirm"]
    assert confirm_rows and confirm_rows[0]["reviewer"] == "旧复核人"  # old history preserved
    assert confirm_rows[0]["undone_by"] == ADMIN_DISPLAY
    # Undo rows live in event_reviews (not human_review_actions); this request's actor
    # must be the current session user, never the old reviewer echoed by the body.
    undo_rows = [row for row in detail["reviews"] if row["action"] == "undo"]
    assert undo_rows and undo_rows[-1]["reviewer"] == ADMIN_DISPLAY
    assert all(row["reviewer"] != "旧复核人" for row in undo_rows)

    con = sqlite3.connect(root / "reports" / "events.sqlite3")
    try:
        undo_reviewers = [r[0] for r in con.execute(
            "SELECT reviewer FROM event_reviews WHERE event_id=? AND action='undo'", (event_id,))]
        assert undo_reviewers and all(name == ADMIN_DISPLAY for name in undo_reviewers)
        old = con.execute(
            "SELECT reviewer FROM event_reviews WHERE event_id=? AND action='confirm'", (event_id,)
        ).fetchone()
        assert old and old[0] == "旧复核人"
    finally:
        con.close()


def test_audit_recent_has_login_actor_and_never_records_sensitive_body(app_env):
    c, csrf = _login(app_env["app"])
    event_id = _first_event_id(c)
    sentinel = "R906-REVIEW-NOTE-SECRET-8f3a"
    resp = _post(c, f"/api/events/{event_id}/confirm", {
        "reviewer": SPOOF_ADMIN, "approved_by": SPOOF_ADMIN,
        "review_note": sentinel,
    }, csrf)
    assert resp.status_code == 200, resp.get_data(as_text=True)

    audit_resp = c.get("/api/audit/recent?limit=200")
    assert audit_resp.status_code == 200, audit_resp.get_data(as_text=True)
    audit = audit_resp.get_json()
    assert audit["ok"] is True
    items = audit["items"]
    confirm_rows = [row for row in items if row["event"] == "event_review:confirm"]
    assert confirm_rows, [row.get("event") for row in items]
    row = confirm_rows[-1]
    assert row["actor"]["username"] == ADMIN_USERNAME
    assert row["actor"]["display_name"] == ADMIN_DISPLAY
    assert row["target"]["id"] == event_id
    assert row["result"] == "ok"
    # accounts' own login event is also present through the audit sink.
    login_rows = [row for row in items if row["event"] == "account_login"]
    assert login_rows and login_rows[-1]["actor"]["username"] == ADMIN_USERNAME

    # Neither the serialized API page nor the raw audit rows contain secrets/body.
    page_text = json.dumps(audit, ensure_ascii=False)
    for secret in (ADMIN_PASSWORD, csrf, sentinel, SPOOF_ADMIN):
        assert secret not in page_text
    con = sqlite3.connect(app_env["audit_db"])
    try:
        raw_rows = con.execute("SELECT * FROM audit_log").fetchall()
        raw_text = "\n".join(repr(row) for row in raw_rows)
        for secret in (ADMIN_PASSWORD, csrf, sentinel, SPOOF_ADMIN):
            assert secret not in raw_text
    finally:
        con.close()


def test_inventory_actor_is_session_display_not_body(app_env):
    c, csrf = _login(app_env["app"])
    resp = _post(c, "/api/inventory", {
        "name": "r906-测试试剂", "by": SPOOF_ADMIN, "hazard_class": "inert", "state": "liquid",
    }, csrf)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    item = resp.get_json()["item"]
    assert item["annotated_by"] == ADMIN_DISPLAY
    assert item["annotated_by"] != SPOOF_ADMIN


def test_accounts_off_keeps_legacy_body_actor(tmp_path):
    root = _make_project(tmp_path)
    _write_review_report(root)
    app = create_app(root)
    assert "accounts_r906" not in app.extensions and "audit_r906" not in app.extensions
    c = app.test_client()
    event_id = _first_event_id(c)
    resp = c.post(f"/api/events/{event_id}/confirm", json={"reviewer": "本地复核员"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert resp.get_json()["event"]["reviewer"] == "本地复核员"


def test_accounts_and_r904_cannot_be_enabled_together(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    _enable_accounts_env(monkeypatch, tmp_path)
    monkeypatch.setenv("SAFETY_REMOTE_ACCESS", "1")
    with pytest.raises(ac.AccountsConfigError):
        create_app(root)

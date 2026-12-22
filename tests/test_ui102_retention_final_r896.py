"""r896 UI1-02 final: safe automatic retention of old sessions/uploads."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "scripts"),
           str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import retention_cleanup_r896 as rc  # noqa: E402
import server as server_mod  # noqa: E402
from events import EventStore  # noqa: E402
from test_ui_wave2_r892 import _make_project  # noqa: E402

HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")


def _age(path: Path, ts: float) -> None:
    if path.is_file():
        os.utime(path, (ts, ts))
        return
    for p in sorted(path.rglob("*"), key=lambda x: len(x.parts), reverse=True):
        try:
            os.utime(p, (ts, ts))
        except OSError:
            pass
    try:
        os.utime(path, (ts, ts))
    except OSError:
        pass


def _old_pair(root: Path, tag: str, *, old_ts: float, sample_id: str = "sample",
              report_id: str | None = None) -> tuple[Path, Path, str, dict]:
    sessions = root / "reports" / "sessions"
    units = root / "reports" / "uploads"
    updir = units / tag
    updir.mkdir(parents=True, exist_ok=True)
    image = updir / f"{sample_id}.jpg"
    image.write_bytes(b"old image")
    sdir = sessions / f"{tag}_{sample_id}"
    sdir.mkdir(parents=True, exist_ok=True)
    data = {"sample_id": sample_id, "generated_at": "2026-01-01T00:00:00+08:00",
            "summary": {"total": 0}, "findings": [], "input_path": str(image)}
    if report_id is not None:
        data["report_id"] = report_id
    report = sdir / f"{sample_id}_report.json"
    report.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    (sdir / f"{sample_id}_report.md").write_text("# old report\n", encoding="utf-8")
    _age(sdir, old_ts)
    _age(updir, old_ts)
    rid = report_id or sdir.name
    return sdir, updir, rid, data


def _fresh_pair(root: Path, tag: str, *, sample_id: str = "sample") -> tuple[Path, Path]:
    now = time.time()
    return _old_pair(root, tag, old_ts=now, sample_id=sample_id)[:2]


def _add_event_ref(root: Path, data: dict, rid: str) -> None:
    sessions = root / "reports" / "sessions"
    store = EventStore(root / "reports" / "events.sqlite3")
    rep = dict(data)
    rep["findings"] = [{
        "finding_id": "f1", "risk_type": "reagent_management", "severity": "high",
        "status": "pending", "confidence": 0.7, "evidence": "old event",
    }]
    store.import_report(rep, report_id=rid)


def test_retention_preview_then_apply_deletes_only_old_unreferenced_pair(tmp_path):
    root = tmp_path / "proj"
    (root / "reports" / "sessions").mkdir(parents=True)
    (root / "reports" / "uploads").mkdir(parents=True)
    old = time.time() - 3 * 86400
    old_s, old_u, rid, data = _old_pair(root, "20250101_000000_old", old_ts=old)
    fresh_s, fresh_u = _fresh_pair(root, "20261222_000000_fresh")

    preview = rc.run(root, 1, apply=False, now=time.time())
    assert preview["ok"] is True and preview["dry_run"] is True
    assert preview["counts"]["sessions_to_delete"] == 1
    assert preview["counts"]["uploads_to_delete"] == 1
    assert old_s.exists() and old_u.exists(), "preview must delete nothing"

    applied = rc.run(root, 1, apply=True, now=time.time())
    assert applied["ok"] is True and applied["dry_run"] is False
    assert applied["deleted"]["sessions"] == 1 and applied["deleted"]["uploads"] == 1
    assert not old_s.exists() and not old_u.exists()
    assert fresh_s.exists() and fresh_u.exists(), "recent pair must survive"
    assert (root / rc.AUDIT_REL).is_file()
    audit_text = (root / rc.AUDIT_REL).read_text(encoding="utf-8")
    assert '"apply": false' in audit_text and '"apply": true' in audit_text
    state = rc.read_state(root)
    assert state["last_run"]["ok"] is True
    second = rc.run(root, 1, apply=True, now=time.time())
    assert second["counts"]["sessions_to_delete"] == 0
    assert second["deleted"]["sessions"] == 0


def test_retention_protects_events_ledger_active_and_unknown_dirs(tmp_path):
    root = tmp_path / "proj"
    (root / "reports" / "sessions").mkdir(parents=True)
    (root / "reports" / "uploads").mkdir(parents=True)
    old = time.time() - 3 * 86400
    ev_s, ev_u, ev_rid, ev_data = _old_pair(root, "20250101_000001_event", old_ts=old)
    _add_event_ref(root, ev_data, ev_rid)
    ledger_s, ledger_u, ledger_rid, _ = _old_pair(root, "20250101_000002_ledger", old_ts=old)
    ldir = root / "reports" / "review_ledger"
    ldir.mkdir(parents=True, exist_ok=True)
    (ldir / "ledger.jsonl").write_text(json.dumps({"record": {"report_id": ledger_rid}}) + "\n",
                                       encoding="utf-8")
    act_s, act_u, _, _ = _old_pair(root, "20250101_000003_active", old_ts=old)
    unknown = root / "reports" / "sessions" / "totally_unknown"
    unknown.mkdir()
    (unknown / "random.txt").write_text("do not touch", encoding="utf-8")
    _age(unknown, old)

    res = rc.run(root, 1, apply=True, now=time.time(), active_paths=[act_s])
    assert res["ok"] is True
    assert ev_s.exists() and ev_u.exists()
    assert ledger_s.exists() and ledger_u.exists()
    assert act_s.exists() and act_u.exists()
    assert unknown.exists()
    assert res["deleted"]["sessions"] == 0
    reasons = {x["path"]: x["reason"] for x in res["protected"]}
    assert reasons[ev_s.relative_to(root).as_posix()] == "referenced_by_events_or_ledger"
    assert reasons[ledger_s.relative_to(root).as_posix()] == "referenced_by_events_or_ledger"
    assert reasons[act_s.relative_to(root).as_posix()] == "active_run"
    assert any(x["reason"] == "no_or_ambiguous_report" for x in res["skipped"])


def test_retention_fails_closed_when_reference_database_is_corrupt(tmp_path):
    root = tmp_path / "proj"
    (root / "reports" / "sessions").mkdir(parents=True)
    old = time.time() - 3 * 86400
    sdir, udir, _, _ = _old_pair(root, "20250101_000004_bad_db", old_ts=old)
    (root / "reports" / "events.sqlite3").write_bytes(b"not a sqlite database")
    res = rc.run(root, 1, apply=True, now=time.time())
    assert res["ok"] is False and "events_reference_read_failed" in res["error"]
    assert sdir.exists() and udir.exists(), "unknown reference state must block every delete"


def test_retention_keeps_upload_referenced_by_surviving_report_and_never_follows_outside_path(tmp_path):
    root = tmp_path / "proj"
    (root / "reports" / "sessions").mkdir(parents=True)
    (root / "reports" / "uploads").mkdir(parents=True)
    old = time.time() - 3 * 86400
    old_s, shared_u, old_rid, old_data = _old_pair(root, "20250101_000007_shared", old_ts=old)
    # A fresh surviving report points at the same upload directory -> upload must survive.
    bdir = root / "reports" / "sessions" / "20261222_000007_shared"
    bdir.mkdir(parents=True)
    bdata = {"sample_id": "sample", "generated_at": "2026-12-22T00:00:00+08:00",
             "summary": {}, "findings": [], "input_path": old_data["input_path"]}
    (bdir / "sample_report.json").write_text(json.dumps(bdata), encoding="utf-8")

    # A report pointing outside reports/uploads must not cause any outside deletion.
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("keep me", encoding="utf-8")
    os.utime(outside, (old, old))
    odir = root / "reports" / "sessions" / "20250101_000008_outside"
    odir.mkdir()
    odata = {"sample_id": "outside", "report_id": "20250101_000008_outside",
             "summary": {}, "findings": [], "input_path": str(outside)}
    (odir / "outside_report.json").write_text(json.dumps(odata), encoding="utf-8")
    _age(odir, old)

    res = rc.run(root, 1, apply=True, now=time.time())
    assert res["ok"] is True
    assert not old_s.exists() and bdir.exists()
    assert shared_u.exists(), "upload referenced by a surviving report must be protected"
    assert any(x["path"] == shared_u.relative_to(root).as_posix()
               and x["reason"] == "referenced_by_surviving_session" for x in res["protected"])
    assert outside.exists(), "a path outside reports/uploads must never be deleted"
    assert not odir.exists()


def test_retention_api_preview_requires_confirm_and_status_tracks_last_run(tmp_path):
    root = _make_project(tmp_path)
    old = time.time() - 3 * 86400
    sdir, udir, _, _ = _old_pair(root, "20250101_000005_api", old_ts=old)
    client = server_mod.create_app(root).test_client()
    pre = client.get("/api/retention/status").get_json()
    assert pre["ok"] is True and pre["retention_auto"] is False and pre["last_run"] is None

    pv = client.post("/api/retention/preview", json={})
    assert pv.status_code == 200
    pdata = pv.get_json()
    assert pdata["dry_run"] is True and pdata["counts"]["sessions_to_delete"] == 1
    assert sdir.exists() and udir.exists()
    assert client.post("/api/retention/run", json={}).status_code == 400
    assert sdir.exists(), "missing confirm must not delete"
    # R2-RET-01：删除必须绑定本次预览 token。
    ran = client.post("/api/retention/run", json={
        "confirm": True, "preview_token": pdata["preview_token"]})
    assert ran.status_code == 200, ran.get_data(as_text=True)
    assert ran.get_json()["deleted"]["sessions"] == 1
    assert not sdir.exists() and not udir.exists()
    st = client.get("/api/retention/status").get_json()
    assert st["last_run"]["ok"] is True
    assert st["last_preview"]["dry_run"] is True
    assert (root / "reports" / "logs" / "retention_r896.jsonl").is_file()


def test_retention_auto_false_does_not_delete_and_true_runs_in_daemon(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    monkeypatch.setenv("SAFETY_RETENTION_INTERVAL_S", "0.05")
    old = time.time() - 3 * 86400
    sdir, udir, _, _ = _old_pair(root, "20250101_000006_auto", old_ts=old)
    app = server_mod.create_app(root)
    time.sleep(0.2)
    assert app.extensions["retention_r896"]["started"] is False
    assert sdir.exists() and udir.exists(), "retention_auto defaults false"

    # Enabling via the real preferences API starts the daemon and triggers a sweep.
    c = app.test_client()
    r = c.post("/api/preferences", json={"patch": {"retention_auto": True, "retention_days": 1}})
    assert r.status_code == 200, r.get_data(as_text=True)
    deadline = time.time() + 6.0
    while time.time() < deadline and (sdir.exists() or udir.exists()):
        time.sleep(0.03)
    runtime = app.extensions["retention_r896"]
    assert runtime["thread"] is not None and runtime["thread"].daemon is True
    assert not sdir.exists() and not udir.exists(), "enabled daemon must delete the old unreferenced pair"
    st = c.get("/api/retention/status").get_json()
    assert st["retention_auto"] is True and st["last_run"]["ok"] is True
    # An unknown dir remains untouched even by the automatic sweep.
    unknown = root / "reports" / "sessions" / "unknown_do_not_delete"
    unknown.mkdir()
    (unknown / "x.txt").write_text("x", encoding="utf-8")
    time.sleep(0.15)
    assert unknown.exists()


def test_ui_retention_auto_controls_replace_stale_manual_only_text():
    for needle in ("prefRetentionAuto", "retention_auto", "/api/retention/preview",
                   "/api/retention/run", "retentionPreviewBtn", "retentionApplyBtn",
                   "自动清理旧报告 / 上传", "retentionBrief"):
        assert needle in HTML, needle
    assert "系统不会自动删除" not in HTML
    assert "仅作为清理脚本的参数" not in HTML
    assert "本页没有接后端删除 API" not in HTML
    assert "recordsCleanupCopy" not in HTML
    assert "prefRetentionAuto').checked = p.retention_auto" in HTML
    assert "retention_auto: $('prefRetentionAuto').checked" in HTML


def test_retention_auto_enabled_in_prefs_starts_daemon_at_create_app(tmp_path, monkeypatch):
    root = _make_project(tmp_path)
    monkeypatch.setenv("SAFETY_RETENTION_INTERVAL_S", "0.05")
    pref_path = root / "configs" / "ux_preferences.json"
    prefs = json.loads(pref_path.read_text(encoding="utf-8"))
    prefs["retention_auto"] = True
    prefs["retention_days"] = 1
    pref_path.write_text(json.dumps(prefs, ensure_ascii=False), encoding="utf-8")
    sdir, udir, _, _ = _old_pair(root, "20250101_000009_startup", old_ts=time.time() - 3 * 86400)
    app = server_mod.create_app(root)
    deadline = time.time() + 6.0
    while time.time() < deadline and (sdir.exists() or udir.exists()):
        time.sleep(0.03)
    assert app.extensions["retention_r896"]["started"] is True
    assert not sdir.exists() and not udir.exists()

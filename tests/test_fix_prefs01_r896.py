"""R896 PREFS-01 回归：真实 alert_triggered → 后台 webhook 摘要通知 + 告警审计。

只读本地 127.0.0.1 mock HTTP；不联网、不改真实 configs。
"""
from __future__ import annotations

import copy
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from test_wiring_mainpath_r884 import REAGENT_AUTO, _api_payload
import mainpath_wiring_r884 as mw

SECRET = "SECRET-TOKEN-997"


class _HookHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        self.server.requests.append({"path": self.path, "raw": raw, "headers": dict(self.headers)})
        delay = getattr(self.server, "delay", 0.0)
        if delay:
            time.sleep(delay)
        body = getattr(self.server, "reply_body", b'{"ok":true}')
        self.send_response(getattr(self.server, "reply_status", 200))
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # noqa: D401
        return


@pytest.fixture()
def hook():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _HookHandler)
    srv.requests = []
    srv.delay = 0.0
    srv.reply_body = b'{"ok":true}'
    srv.reply_status = 200
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield srv, f"http://127.0.0.1:{srv.server_port}/hook?token={SECRET}"
    finally:
        srv.shutdown()
        srv.server_close()


def _prefs(url, **overrides):
    out = {
        "human_review_enabled": True,
        "alert_debounce_frames": 2,
        "high_risk_immediate": False,
        "notify_enabled": True,
        "notify_webhook": url,
    }
    out.update(overrides)
    return out


def _frame(report_id, camera="cam1"):
    payload = _api_payload([copy.deepcopy(REAGENT_AUTO)], report_id=report_id)
    return payload


def _wire(payload, alerts, prefs, camera="cam1"):
    return mw.wire_analysis(
        payload, has_api_key=True, camera_id=camera, alerts_dir=alerts, preferences=prefs,
    )


def _read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_alert_trigger_sends_summary_async_and_records_audit(hook, tmp_path):
    srv, url = hook
    alerts = tmp_path / "alerts"
    prefs = _prefs(url)

    out1 = _wire(_frame("rep-1"), alerts, prefs)
    assert out1["decision"] == mw.AUTO and out1["alert"]["alert_triggered"] is False
    assert srv.requests == [], "first (accumulating) frame must not notify"

    srv.delay = 0.7
    started = time.perf_counter()
    out2 = _wire(_frame("rep-2"), alerts, prefs)
    elapsed = time.perf_counter() - started
    assert out2["decision"] == mw.AUTO and out2["alert"]["alert_triggered"] is True
    # 后台线程：wire_analysis 必须远快于慢 webhook（同步发会 >= 0.7s）。
    assert elapsed < 0.5, f"wire_analysis blocked on webhook: {elapsed:.2f}s"
    note = out2["alert"].get("notification")
    assert isinstance(note, dict) and note.get("status") == "queued"
    wait = getattr(mw, "wait_for_notifications", None)
    assert callable(wait), "mainpath_wiring must expose wait_for_notifications for tests/graceful flush"
    assert wait(5.0) is True

    assert len(srv.requests) == 1
    raw = srv.requests[0]["raw"].decode("utf-8")
    body = json.loads(raw)
    assert SECRET not in raw
    event = body["event"]
    assert set(event) <= {"title", "message", "risk_type", "risk_types", "report_id", "alert_id"}
    assert event["title"] and "LabScope" in event["title"]
    assert event["message"]
    assert event["risk_type"] == "reagent_management"
    assert event["risk_types"] == ["reagent_management"]
    assert event["report_id"] == "rep-2"
    assert event["alert_id"] == out2["alert"]["alert_id"]
    for forbidden in ("evidence", "findings", "image", "bbox", "webhook", "api_key", "notify_webhook"):
        assert forbidden not in event, forbidden
    assert "unlabeled bottle" not in raw  # finding evidence must not leak into the webhook

    recs = _read_jsonl(alerts / "alerts.jsonl")
    target = next(r for r in recs if r.get("alert_id") == out2["alert"]["alert_id"])
    notif = target.get("notification")
    assert isinstance(notif, dict)
    assert notif["status"] == "sent" and notif["ok"] is True
    assert notif["host"] == f"127.0.0.1:{srv.server_port}"
    assert SECRET not in json.dumps(target, ensure_ascii=False)
    assert "key=" not in json.dumps(target, ensure_ascii=False)

    audit = _read_jsonl(alerts / "notifications.jsonl")
    assert len(audit) == 1
    assert audit[0]["alert_id"] == out2["alert"]["alert_id"]
    assert audit[0]["notification"]["status"] == "sent"
    assert audit[0]["notification"]["host"] == f"127.0.0.1:{srv.server_port}"
    audit_text = (alerts / "notifications.jsonl").read_text(encoding="utf-8")
    assert SECRET not in audit_text and "http://" not in audit_text

    # 第三帧仍 alert_active 但 alert_triggered=False → 不再重复发送。
    out3 = _wire(_frame("rep-3"), alerts, prefs)
    assert out3["alert"]["alert_active"] is True and out3["alert"]["alert_triggered"] is False
    assert wait(5.0) is True
    assert len(srv.requests) == 1


def test_alert_payload_and_return_do_not_contain_webhook_url(hook, tmp_path):
    srv, url = hook
    alerts = tmp_path / "alerts"
    prefs = _prefs(url)
    _wire(_frame("rep-a"), alerts, prefs)
    out = _wire(_frame("rep-b"), alerts, prefs)
    assert callable(getattr(mw, "wait_for_notifications", None))
    assert mw.wait_for_notifications(5.0) is True

    # payload 会被 server 落成 report.json；返回的 preferences 可能被日志打印 → 都不能带 URL。
    assert SECRET not in json.dumps(out, ensure_ascii=False)
    assert "token=" not in json.dumps(out, ensure_ascii=False)
    assert out["preferences"].get("notify_enabled") is True
    assert "notify_webhook" not in out["preferences"]


def test_disabled_notification_sends_nothing(hook, tmp_path):
    srv, url = hook
    alerts = tmp_path / "alerts"
    prefs = _prefs(url, notify_enabled=False)
    _wire(_frame("rep-x1"), alerts, prefs)
    out = _wire(_frame("rep-x2"), alerts, prefs)
    assert out["alert"]["alert_triggered"] is True
    assert "notification" not in out["alert"]
    wait = getattr(mw, "wait_for_notifications", None)
    if callable(wait):
        assert wait(2.0) is True
    assert srv.requests == []
    assert not (alerts / "notifications.jsonl").exists()


def test_failed_webhook_is_recorded_without_leaking_credentials(hook, tmp_path):
    srv, url = hook
    srv.reply_status = 500
    srv.reply_body = b'{"errcode":500,"errmsg":"boom"}'
    alerts = tmp_path / "alerts"
    prefs = _prefs(url)
    _wire(_frame("rep-e1"), alerts, prefs)
    out = _wire(_frame("rep-e2"), alerts, prefs)
    assert callable(getattr(mw, "wait_for_notifications", None))
    assert mw.wait_for_notifications(5.0) is True
    assert len(srv.requests) == 1

    target = next(r for r in _read_jsonl(alerts / "alerts.jsonl")
                  if r.get("alert_id") == out["alert"]["alert_id"])
    notif = target["notification"]
    assert notif["status"] == "error" and notif["ok"] is False
    assert notif["reason"] == "http_error" and notif["http_status"] == 500
    assert "HTTP 500" in notif["error"]
    assert notif["host"] == f"127.0.0.1:{srv.server_port}"
    text = json.dumps(target, ensure_ascii=False) + (alerts / "notifications.jsonl").read_text(encoding="utf-8")
    assert SECRET not in text and "token=" not in text
    assert mw.wait_for_notifications(1.0) is True

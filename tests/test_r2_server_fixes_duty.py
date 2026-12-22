"""R2-DUTY-01: on-call alert count is a full-database aggregate."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server as server_mod  # noqa: E402
from events import EventStore  # noqa: E402
from test_ui_wave2_r892 import _make_project  # noqa: E402


def _import(store, findings, report_id):
    store.import_report({"sample_id": report_id, "generated_at": "2026-12-22T00:00:00+08:00",
                         "findings": findings}, report_id=report_id)


def _finding(i, severity="low", status="confirmed", needs_review=False):
    return {"finding_id": f"f{i}", "risk_type": "ppe_missing", "severity": severity,
            "status": status, "evidence": "test", "needs_human_review": needs_review}


def test_duty_alert_count_empty_and_mixed_semantics(tmp_path):
    root = _make_project(tmp_path)
    client = server_mod.create_app(root).test_client()
    empty = client.get("/api/events/duty-alert-count")
    assert empty.status_code == 200 and empty.get_json()["duty_alert_count"] == 0
    store = EventStore(root / "reports" / "events.sqlite3")
    _import(store, [
        _finding(1), _finding(2, severity="high"), _finding(3, severity="uncertain"),
        _finding(4, status="uncertain"), _finding(5, needs_review=True),
    ], "mixed")
    body = client.get("/api/events/duty-alert-count").get_json()
    assert body == {"ok": True, "count": 4, "duty_alert_count": 4}


def test_duty_alert_count_over_1000_and_events_pagination_unchanged(tmp_path):
    root = _make_project(tmp_path)
    client = server_mod.create_app(root).test_client()
    store = EventStore(root / "reports" / "events.sqlite3")
    _import(store, [_finding(i) for i in range(1001)], "ordinary")
    _import(store, [_finding(2000, severity="high"), _finding(2001, needs_review=True)], "alerts")
    duty = client.get("/api/events/duty-alert-count")
    assert duty.status_code == 200 and duty.get_json()["duty_alert_count"] == 2
    page = client.get("/api/events?limit=100000")
    assert page.status_code == 200
    assert page.get_json()["count"] == 1000
    assert page.get_json()["total"] == 1003
    assert "duty_alert_count" not in page.get_json(), "existing pagination response stays compatible"

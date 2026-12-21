"""r896 P2 handoff: UI3-16 / UI4-07 server pagination."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from events import EventStore  # noqa: E402
from server import create_app  # noqa: E402
from test_ui_wave2_r892 import _make_project, _write_report  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_LLM_DEFAULT"):
        monkeypatch.delenv(key, raising=False)
    yield


def _seed_events(project: Path, n: int = 1005) -> None:
    store = EventStore(project / "reports" / "events.sqlite3")
    findings = [
        {"finding_id": f"lf-{i:05d}", "risk_type": "flammable_near_heat",
         "severity": "high", "status": "pending", "needs_human_review": True,
         "confidence": 0.9, "evidence": f"e{i}", "location": "台面"}
        for i in range(n)
    ]
    store.import_report({"sample_id": "pagination_demo", "findings": findings},
                        report_id="pagination_seed")


def _assert_no_dup_no_gap(pages: list[list[dict]], total: int):
    ids = [e["event_id"] for page in pages for e in page]
    assert len(ids) == total
    assert len(set(ids)) == total


def test_events_default_limit_keeps_contract_and_total_is_untruncated(tmp_path):
    project = _make_project(tmp_path)
    _seed_events(project, 205)
    client = create_app(project).test_client()
    data = client.get("/api/events").get_json()
    assert data["ok"] is True
    assert data["count"] == 200 == len(data["events"])
    assert data["total"] == 205
    assert data["limit"] == 200 and data["offset"] == 0
    assert data["has_more"] is True
    assert data["next_offset"] == 200
    # 非 review_queue 查询的 queue_count 仍是全局待复核总数。
    assert data["queue_count"] == 205


def test_events_offset_and_cursor_pages_no_dup_no_gap(tmp_path):
    project = _make_project(tmp_path)
    _seed_events(project, 205)
    client = create_app(project).test_client()
    pages = [client.get("/api/events", query_string={"limit": 50, "offset": off}).get_json()["events"]
             for off in (0, 50, 100, 150, 200)]
    _assert_no_dup_no_gap(pages, 205)
    assert all(len(p) == 50 for p in pages[:4]) and len(pages[4]) == 5
    # cursor 是 offset 的整数字符串别名（供不保存 offset 的调用方翻下一页）。
    cur = client.get("/api/events?limit=50&cursor=200").get_json()
    assert cur["offset"] == 200 and cur["count"] == 5 and cur["has_more"] is False
    assert set(e["event_id"] for e in cur["events"]) == set(e["event_id"] for e in pages[4])


def test_events_review_queue_total_pagination_and_shared_queue_count(tmp_path):
    project = _make_project(tmp_path)
    _seed_events(project, 1005)
    client = create_app(project).test_client()
    first = client.get("/api/events/review-queue").get_json()
    assert first["count"] == 200 and first["total"] == 1005
    assert first["has_more"] is True and first["next_offset"] == 200
    pages = [client.get("/api/events/review-queue", query_string={"limit": 250, "offset": off}).get_json()
             for off in (0, 250, 500, 750, 1000)]
    assert [p["count"] for p in pages] == [250, 250, 250, 250, 5]
    assert all(p["total"] == 1005 for p in pages)
    _assert_no_dup_no_gap([p["events"] for p in pages], 1005)
    # 通用接口的 review_queue 视图与专用队列 total/queue_count 同口径。
    common = client.get("/api/events", query_string={"review_queue": "true", "limit": 50, "offset": 1000}).get_json()
    assert common["count"] == 5 and common["total"] == 1005 and common["queue_count"] == 1005
    _assert_no_dup_no_gap([client.get("/api/events", query_string={"review_queue": "true", "limit": 1000, "offset": 0}).get_json()["events"],
                           common["events"]], 1005)


@pytest.mark.parametrize("path", ["/api/events", "/api/events/review-queue"])
@pytest.mark.parametrize("query", [
    {"limit": "abc"}, {"limit": "-1"}, {"limit": "0"}, {"offset": "-1"}, {"offset": "abc"},
    {"cursor": "abc"}, {"cursor": "-3"},
])
def test_events_pagination_rejects_invalid_values(tmp_path, path, query):
    project = _make_project(tmp_path)
    _seed_events(project, 3)
    client = create_app(project).test_client()
    assert client.get(path, query_string=query).status_code == 400


def test_analysis_records_total_and_offset_without_dup_or_gap(tmp_path):
    project = _make_project(tmp_path)
    for i in range(205):
        _write_report(project, rid=f"20261222_120000_{i:06d}_pag_r892", sample_id=f"pag_r892_{i:03d}")
    client = create_app(project).test_client()
    first = client.get("/api/analysis_records").get_json()
    assert first["ok"] is True and first["count"] == 50 == len(first["records"])
    assert first["total"] == 205 and first["limit"] == 50 and first["offset"] == 0
    assert first["has_more"] is True and first["next_offset"] == 50
    ids = []
    for off in (0, 50, 100, 150, 200):
        d = client.get("/api/analysis_records", query_string={"limit": 50, "offset": off}).get_json()
        assert d["total"] == 205 and d["offset"] == off
        ids.extend(r["id"] for r in d["records"])
    assert len(ids) == 205 and len(set(ids)) == 205
    # 超出末尾：空页但 total 不丢。
    tail = client.get("/api/analysis_records", query_string={"limit": 50, "offset": 500}).get_json()
    assert tail["count"] == 0 and tail["total"] == 205 and tail["has_more"] is False


@pytest.mark.parametrize("query", [{"limit": "abc"}, {"limit": "-1"}, {"limit": "0"},
                                   {"offset": "-1"}, {"offset": "abc"}, {"cursor": "abc"}])
def test_analysis_records_rejects_invalid_pagination(tmp_path, query):
    project = _make_project(tmp_path)
    _write_report(project, rid="20261222_120000_000001_pag_bad", sample_id="pag_bad")
    client = create_app(project).test_client()
    assert client.get("/api/analysis_records", query_string=query).status_code == 400

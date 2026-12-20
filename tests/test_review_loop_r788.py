"""Human review queue writeback, audit, feedback, and undo regression tests."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

pytest.importorskip("flask")
from events import EventStore  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402
from server import create_app  # noqa: E402


def finding(risk_type="ppe_missing", status="uncertain", **extra):
    return {"risk_type": risk_type, "status": status, "severity": "high",
            "evidence": "原图可见人员未佩戴护目镜", "recommendation": "现场核对并补齐护目镜",
            "confidence": 0.4, **extra}


def report(findings):
    return {"sample_id": "sample", "generated_at": "2026-12-20T12:00:00+08:00",
            "findings": findings}


def test_pending_queue_filters_and_explains_reason_evidence_suggestion(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(report([
        finding(finding_id="flagged", status="confirmed", confidence=0.99, needs_human_review=True,
                human_review_reason="evidence_boundary"),
        finding("food_or_drink", "confirmed", finding_id="low", confidence=0.2),
        finding("spill_or_obstruction", "confirmed", finding_id="clean", confidence=0.99),
        finding("reagent_management", "pending", finding_id="abstain", confidence=0.99,
                decision="abstain"),
    ]), report_id="report")
    queue = HumanReviewLoop(store).list_pending()

    assert len(queue) == 3
    by_id = {row["finding"]["finding_id"]: row for row in queue}
    assert by_id["flagged"]["review_reasons"] == ["needs_human_review", "human_review_reason"]
    assert by_id["flagged"]["review_reason"] == "evidence_boundary"
    assert "low_confidence" in by_id["low"]["review_reasons"]
    assert "abstain" in by_id["abstain"]["review_reasons"]
    assert by_id["low"]["evidence"] == "原图可见人员未佩戴护目镜"
    assert by_id["low"]["suggestion"] == "现场核对并补齐护目镜"
    assert "clean" not in by_id


def test_change_types_note_feedback_and_undo_are_persistent(tmp_path):
    path = tmp_path / "events.sqlite3"
    store = EventStore(path)
    store.import_report(report([finding(finding_id="stable")]), report_id="report")
    event_id = store.list_events()[0]["event_id"]
    loop = HumanReviewLoop(store)

    noted = loop.submit(event_id, "note", "张三", "需要第二人查看")
    assert noted["event"]["status"] == "uncertain"
    assert loop.list_pending()[0]["event_id"] == event_id
    undo_note = loop.undo(event_id, "张三", "撤回备注", noted["review_id"])
    assert undo_note["event"]["reviews"][-1]["action"] == "undo"

    changed = loop.submit(event_id, "change-type", "李四", "原风险类型误判",
                          risk_types=["food_or_drink", "spill_or_obstruction"])
    event = changed["event"]
    assert event["status"] == "confirmed" and event["risk_type"] == "food_or_drink"
    assert event["finding"]["risk_type"] == "ppe_missing"
    assert event["finding"]["reviewed_risk_types"] == ["food_or_drink", "spill_or_obstruction"]
    assert loop.list_pending() == []

    # Stable machine identity permits re-import; the human writeback survives it.
    store.import_report(report([finding(finding_id="stable")]), report_id="report")
    assert store.get_event(event_id)["risk_type"] == "food_or_drink"

    undone = loop.undo(event_id, "王五", "撤销改类", changed["review_id"])
    assert undone["event"]["status"] == "uncertain"
    assert undone["event"]["risk_type"] == "ppe_missing"
    assert undone["event"]["reviewer"] == ""
    assert loop.list_pending()[0]["event_id"] == event_id
    history = loop.history(event_id)
    assert history[-1]["undone"] is True
    assert history[-1]["before"]["risk_type"] == "ppe_missing"
    assert history[-1]["after"]["risk_type"] == "food_or_drink"

    reloaded = HumanReviewLoop(EventStore(path)).feedback()
    assert reloaded["summary"]["by_action"] == {"note": 1, "undo": 2, "change-types": 1}
    assert reloaded["summary"]["undone"] == 2
    assert reloaded["summary"]["effective"] == 0


def test_verdict_validation_and_cannot_undo_superseded_review(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(report([finding(finding_id="stable")]), report_id="report")
    event_id = store.list_events()[0]["event_id"]
    loop = HumanReviewLoop(store)
    with pytest.raises(ValueError, match="复核人"):
        loop.submit(event_id, "confirm", "")
    with pytest.raises(ValueError, match="风险类型"):
        loop.submit(event_id, "change-types", "张三", risk_type="invented")
    with pytest.raises(ValueError, match="复核说明"):
        loop.submit(event_id, "note", "张三", "")

    rejected = loop.submit(event_id, "reject", "张三", "现场确认为误报")
    assert rejected["event"]["status"] == "rejected" and loop.list_pending() == []
    assert loop.undo(event_id, "张三", review_id=rejected["review_id"])["event"]["status"] == "uncertain"

    first = loop.submit(event_id, "confirm", "张三")
    loop.submit(event_id, "note", "李四", "补充现场说明")
    with pytest.raises(ValueError, match="最新"):
        loop.undo(event_id, "王五", review_id=first["review_id"])


@pytest.fixture()
def client(tmp_path):
    root = tmp_path / "project"
    (root / "ui").mkdir(parents=True)
    (root / "ui" / "index.html").write_text("ok", encoding="utf-8")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    session = root / "reports" / "sessions" / "report"
    session.mkdir(parents=True)
    (session / "sample_report.json").write_text(json.dumps(report([
        finding(finding_id="stable"),
    ]), ensure_ascii=False), encoding="utf-8")
    return create_app(root).test_client()


def test_review_api_legacy_and_new_aliases_undo_and_feedback(client):
    events = client.get("/api/events/review-queue").get_json()
    assert events["ok"] and events["count"] == 1
    event_id = events["events"][0]["event_id"]

    missing = client.post(f"/api/events/{event_id}/change-type", json={
        "reviewer": "张三", "correct_risk_type": "not_registered",
    })
    assert missing.status_code == 400
    changed = client.post(f"/api/events/{event_id}/change-type", json={
        "reviewer": "张三", "correct_risk_type": "food_or_drink", "review_note": "现场核实",
    })
    assert changed.status_code == 200
    assert changed.get_json()["event"]["risk_type"] == "food_or_drink"
    review_id = changed.get_json()["review_id"]
    assert client.get("/api/events/review-queue").get_json()["count"] == 0

    detail = client.get(f"/api/events/{event_id}").get_json()["event"]
    assert detail["review_actions"][0]["action"] == "change-types"
    undone = client.post(f"/api/events/{event_id}/review/undo", json={
        "reviewer": "李四", "review_id": review_id, "note": "误操作",
    })
    assert undone.status_code == 200
    assert undone.get_json()["event"]["status"] == "uncertain"
    assert client.get("/api/events/review-queue").get_json()["count"] == 1
    feedback = client.get("/api/review-loop/feedback").get_json()
    assert feedback["count"] == 2 and feedback["summary"]["undone"] == 1

    # Legacy paths still accept their original JSON and resolve remains supported.
    confirmed = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "图片核实成立",
    })
    assert confirmed.status_code == 200 and confirmed.get_json()["event"]["status"] == "confirmed"
    resolved = client.post(f"/api/events/{event_id}/review", json={
        "action": "resolve", "reviewer": "李四", "resolution": "已通知负责人",
    })
    assert resolved.status_code == 200 and resolved.get_json()["event"]["status"] == "resolved"
    assert client.post("/api/events/missing/confirm", json={"reviewer": "张三"}).status_code == 404

"""SQLite 事件库、复核 API、唯一报告 ID 与 YOLO 框选纠错回归。"""

import io
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

pytest.importorskip("flask")
from events import EVENT_COLUMNS, EventStore  # noqa: E402
from models import STATUSES, AnalysisReport, RiskFinding  # noqa: E402
from risk_rules import evaluate_risk  # noqa: E402
from server import create_app  # noqa: E402


def _finding(risk_type="ppe_missing", status="uncertain", **extra):
    return {
        "risk_type": risk_type,
        "severity": "high",
        "status": status,
        "evidence": "未佩戴护目镜",
        "recommendation": "补齐护目镜后再继续实验",
        "uncertainty": "现场状态需确认",
        "rule_id": "RR-PPE-MISSING-001",
        "arbitration": {"selected_source": "rules", "reason": "确定性规则候选"},
        "fusion": {"rule_id": "HF-TEST-001", "evidence_ids": ["sensor:gas-1"]},
        "instance_id": "person-7",
        "bbox": [1, 2, 30, 40],
        "track_id": "track-7",
        **extra,
    }


def _report(sample_id="sample", findings=None, report_id="", generated_at="2026-12-11 12:00:00"):
    return {
        "sample_id": sample_id,
        "report_id": report_id,
        "generated_at": generated_at,
        "findings": findings if findings is not None else [_finding()],
    }


def _write_report(root: Path, folder: str, payload: dict, with_md: bool = False):
    session = root / "reports" / "sessions" / folder
    session.mkdir(parents=True)
    path = session / f"{payload['sample_id']}_report.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    if with_md:
        path.with_suffix(".md").write_text(f"# 安全分析报告：{payload['sample_id']}\n", encoding="utf-8")
    return path


def _write_compare_labels(root: Path):
    data = root / "data"
    data.mkdir(exist_ok=True)
    (data / "web_labels_test.csv").write_text(
        "sample_id,risk_type\ns1,normal\n", encoding="utf-8",
    )


@pytest.fixture()
def api_project(tmp_path):
    root = tmp_path / "project"
    (root / "ui").mkdir(parents=True)
    (root / "ui" / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root


def test_event_store_schema_import_is_idempotent_and_keeps_review(tmp_path):
    path = tmp_path / "events.sqlite3"
    store = EventStore(path)
    with sqlite3.connect(path) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(events)")}
        review_columns = {row[1] for row in conn.execute("PRAGMA table_info(event_reviews)")}
    assert set(EVENT_COLUMNS) <= columns
    assert {"review_id", "event_id", "action", "status", "reviewer", "review_note",
            "resolution", "reviewed_at"} <= review_columns

    report = _report(report_id="report-1")
    assert store.import_report(report, report_id="report-1") == 1
    assert store.import_report(report, report_id="report-1") == 1
    events = store.list_events()
    assert len(events) == 1
    event = events[0]
    assert event["bbox"] == [1.0, 2.0, 30.0, 40.0]
    assert event["track_id"] == "track-7"
    assert event["report_id"] == "report-1"
    assert event["finding"]["rule_id"] == "RR-PPE-MISSING-001"
    assert event["finding"]["arbitration"]["selected_source"] == "rules"
    assert event["finding"]["fusion"]["evidence_ids"] == ["sensor:gas-1"]
    assert event["finding"]["instance_id"] == "person-7"

    reviewed = store.review_event(event["event_id"], "confirm", "张三", "现场核实成立")
    assert reviewed["status"] == "confirmed"
    store.import_report(report, report_id="report-1")
    again = store.get_event(event["event_id"])
    assert again["status"] == "confirmed"
    assert again["reviewer"] == "张三"
    assert again["review_note"] == "现场核实成立"
    resolved = store.review_event(event["event_id"], "resolve", "李四", resolution="已移走热源")
    assert resolved["status"] == "resolved"
    assert resolved["reviewed_at"]
    assert [row["action"] for row in resolved["reviews"]] == ["confirm", "resolve"]
    assert [row["reviewer"] for row in resolved["reviews"]] == ["张三", "李四"]


def test_warning_status_round_trips(tmp_path):
    assert "warning" in STATUSES
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(findings=[_finding(status="warning")]), report_id="report-warning")

    event = store.list_events()[0]
    assert event["status"] == "warning"
    assert event["finding"]["status"] == "warning"
    assert [row["event_id"] for row in store.list_events(status="warning")] == [event["event_id"]]


def test_reordered_findings_keep_review_bound_to_stable_identity(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(findings=[
        _finding("ppe_missing", "candidate"),
        _finding("food_or_drink", "candidate"),
    ]), report_id="report-reorder")
    original = {row["risk_type"]: row for row in store.list_events()}
    ppe_id = original["ppe_missing"]["event_id"]
    food_id = original["food_or_drink"]["event_id"]
    store.review_event(ppe_id, "confirm", "张三", "PPE 已核实")

    store.import_report(_report(findings=[
        _finding("food_or_drink", "confirmed"),
        _finding("ppe_missing", "rejected"),
    ]), report_id="report-reorder")
    reordered = {row["risk_type"]: row for row in store.list_events()}

    assert reordered["ppe_missing"]["event_id"] == ppe_id
    assert reordered["food_or_drink"]["event_id"] == food_id
    assert reordered["ppe_missing"]["status"] == "confirmed"
    assert reordered["ppe_missing"]["reviewer"] == "张三"
    assert reordered["ppe_missing"]["review_note"] == "PPE 已核实"
    assert reordered["food_or_drink"]["status"] == "confirmed"
    assert reordered["food_or_drink"]["reviewer"] == ""


def test_reimport_rejects_identity_change_for_reviewed_event(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(findings=[
        _finding("ppe_missing", "candidate", finding_id="stable-finding-1"),
    ]), report_id="report-stable")
    event = store.list_events()[0]
    store.review_event(event["event_id"], "confirm", "张三", "已核实")

    with pytest.raises(ValueError, match="身份"):
        store.import_report(_report(findings=[
            _finding("food_or_drink", "confirmed", finding_id="stable-finding-1"),
        ]), report_id="report-stable")

    unchanged = store.get_event(event["event_id"])
    assert unchanged["risk_type"] == "ppe_missing"
    assert unchanged["status"] == "confirmed"
    assert unchanged["review_note"] == "已核实"


def test_analysis_report_summary_uses_effective_statuses():
    report = AnalysisReport(
        sample_id="sample", input_path="sample.jpg", scenario="chemistry_lab",
        mode="api", strategy_version="v1", traces=[],
        findings=[
            RiskFinding(risk_type="ppe_missing", status="candidate"),
            RiskFinding(risk_type="food_or_drink", status="confirmed"),
            RiskFinding(risk_type="spill_or_obstruction", status="warning"),
        ],
    )

    assert report.summary()["effective"] == 1
    assert report.summary()["by_status"]["candidate"] == 1


def test_risk_finding_serializes_audit_and_detection_link_fields(tmp_path):
    finding = RiskFinding(
        risk_type="ppe_missing",
        rule_id="RR-PPE-001",
        evidence_chain=[{"fact": "未佩戴护目镜", "source": "yolo", "value": True}],
        rule_status="confirmed",
        rule_facts={"person": {"goggles": False}},
        arbitration={"selected_source": "rules", "review_opinion": {"verdict": "confirm"}},
        bbox=[1, 2, 30, 40],
        track_id=7,
        instance_id="person-7",
    )
    payload = finding.to_dict()
    assert payload["rule_id"] == "RR-PPE-001"
    assert payload["evidence_chain"][0]["fact"] == "未佩戴护目镜"
    assert payload["arbitration"]["selected_source"] == "rules"
    assert payload["bbox"] == [1, 2, 30, 40]
    assert payload["track_id"] == 7
    assert RiskFinding.from_dict(payload).to_dict() == payload
    aliased = RiskFinding.from_dict({
        "risk_type": "ppe_missing", "bbox_xyxy": [1, 2, 30, 40], "tracker_id": 7,
    })
    assert aliased.bbox == [1, 2, 30, 40]
    assert aliased.track_id == 7

    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(findings=[payload]), report_id="report-real-finding")
    event = store.list_events()[0]
    assert event["bbox"] == [1.0, 2.0, 30.0, 40.0]
    assert event["track_id"] == "7"


def test_analysis_report_to_event_store_keeps_detection_link(tmp_path):
    finding = RiskFinding(
        risk_type="ppe_missing", severity="high", status="confirmed",
        evidence="未佩戴护目镜", bbox=[1, 2, 30, 40], track_id=9, instance_id="person-9",
        rule_id="RR-PPE-MISSING-001", arbitration={"selected_source": "rules"},
    )
    report = AnalysisReport(
        sample_id="sample", input_path="sample.jpg", scenario="chemistry_lab",
        mode="api", strategy_version="v1", findings=[finding], traces=[],
    )
    payload = report.to_dict()
    assert payload["findings"][0]["bbox"] == [1, 2, 30, 40]
    assert payload["findings"][0]["arbitration"] == {"selected_source": "rules"}
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(payload, report_id="report-analysis")
    event = store.list_events()[0]
    assert event["bbox"] == [1.0, 2.0, 30.0, 40.0]
    assert event["track_id"] == "9"


def test_rule_card_detection_fields_flow_into_event_store(tmp_path):
    facts = {"ppe_checks": [{
        "person_id": "p1", "location": "通风橱前", "visible": True,
        "face_visible": True, "hands_visible": True, "body_visible": True,
        "goggles": False, "gloves": True, "coat": True, "confidence": 0.95,
        "bbox_xyxy": [10, 20, 30, 40], "track_id": 7,
    }]}
    finding = evaluate_risk(facts)[0]
    assert finding["bbox_xyxy"] == [10.0, 20.0, 30.0, 40.0]
    assert finding["instance_id"] == "p1"
    assert finding["track_id"] == 7

    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(findings=[finding]), report_id="report-rule")
    event = store.list_events()[0]
    assert event["bbox"] == [10.0, 20.0, 30.0, 40.0]
    assert event["track_id"] == "7"


def test_event_store_extracts_bbox_and_track_from_nested_detection(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(findings=[{
        "risk_type": "ppe_missing",
        "severity": "high",
        "status": "uncertain",
        "evidence": "检测到人员未佩戴护目镜",
        "detection": {"bbox_xyxy": [10, 20, 30, 40], "tracker_id": 0},
    }]), report_id="report-detection")
    event = store.list_events()[0]
    assert event["bbox"] == [10.0, 20.0, 30.0, 40.0]
    assert event["track_id"] == "0"

    store.import_report(_report(sample_id="instance", findings=[{
        "risk_type": "food_or_drink",
        "severity": "low",
        "status": "uncertain",
        "instance_id": "cup-3",
    }]), report_id="report-instance")
    assert store.list_events(sample_id="instance")[0]["track_id"] == "cup-3"


def test_event_store_queue_and_review_validation(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    store.import_report(_report(findings=[
        _finding("ppe_missing", "uncertain"),
        _finding("food_or_drink", "confirmed"),
        _finding("spill_or_obstruction", "rejected"),
    ]), report_id="report-1")
    queued = store.list_events(review_queue=True)
    assert len(queued) == 2
    first = next(row for row in queued if row["risk_type"] == "ppe_missing")
    with pytest.raises(ValueError, match="复核人"):
        store.review_event(first["event_id"], "confirm", "")
    with pytest.raises(ValueError, match="处置记录"):
        store.review_event(first["event_id"], "resolve", "张三")
    resolved = store.review_event(first["event_id"], "resolve", "张三", resolution="已移走热源")
    assert resolved["status"] == "resolved"
    assert resolved["resolution"] == "已移走热源"
    assert len(store.list_events(review_queue=True)) == 1
    assert len(store.list_events(status="resolved")) == 1


def test_event_store_migrates_report_link_column(tmp_path):
    path = tmp_path / "old-events.sqlite3"
    with sqlite3.connect(path) as conn:
        conn.execute(
            "CREATE TABLE events (event_id TEXT PRIMARY KEY, sample_id TEXT NOT NULL,"
            "risk_type TEXT NOT NULL, severity TEXT, status TEXT, evidence TEXT, bbox TEXT,"
            "track_id TEXT, created_at TEXT, reviewer TEXT, review_note TEXT, resolution TEXT)"
        )
    EventStore(path)
    with sqlite3.connect(path) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(events)")}
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"report_id", "finding_json", "reviewed_at"} <= columns
    assert "event_reviews" in tables


def test_sync_reports_uses_mtime_index(tmp_path):
    store = EventStore(tmp_path / "events.sqlite3")
    path = _write_report(tmp_path, "session", _report(report_id="session"))
    sessions = tmp_path / "reports" / "sessions"
    assert store.sync_reports(sessions) == 1
    assert store.sync_reports(sessions) == 0
    payload = _report(report_id="session", findings=[_finding(evidence="更新后的证据")])
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    assert store.sync_reports(sessions) == 1
    assert store.list_events()[0]["finding"]["evidence"] == "更新后的证据"


def test_event_api_incrementally_syncs_new_report_without_restart(api_project):
    # r896 S1-07：不再只启动时 sync；新报告在下次 /api/events 读取时经 mtime 索引增量入库
    #（不会重新导入已同步且 mtime 没变的报告，避免重复/全量重扫）。
    app = create_app(api_project)
    _write_report(api_project, "late_report", _report(report_id="late_report"))
    client = app.test_client()
    assert client.get("/api/events").get_json()["count"] == 1
    # 再次读取仍只有 1 条（已同步 mtime 未变，不重复入库）。
    assert client.get("/api/events").get_json()["count"] == 1


def test_event_api_lists_details_queue_and_review_actions(api_project):
    _write_report(api_project, "20261211_sample", _report(report_id="20261211_sample", findings=[
        _finding("ppe_missing", "uncertain"),
        _finding("food_or_drink", "confirmed"),
    ]))
    client = create_app(api_project).test_client()

    listing = client.get("/api/events")
    assert listing.status_code == 200
    payload = listing.get_json()
    assert payload["count"] == 2
    assert payload["queue_count"] == 2
    event_id = payload["events"][0]["event_id"]

    detail = client.get(f"/api/events/{event_id}")
    assert detail.status_code == 200
    assert detail.get_json()["event"]["evidence"] == "未佩戴护目镜"
    assert client.get("/api/events/review-queue").get_json()["count"] == 2
    assert client.post(f"/api/events/{event_id}/confirm", json={"reviewer": ""}).status_code == 400

    confirmed = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "图片核实成立",
    })
    assert confirmed.status_code == 200
    assert confirmed.get_json()["event"]["status"] == "confirmed"
    assert client.get("/api/events/review-queue").get_json()["count"] == 1

    resolved = client.post(f"/api/events/{event_id}/review", json={
        "action": "resolve", "reviewer": "李四", "resolution": "已通知负责人",
    })
    assert resolved.status_code == 200
    assert resolved.get_json()["event"]["resolution"] == "已通知负责人"
    assert resolved.get_json()["event"]["reviewed_at"]
    assert [row["action"] for row in resolved.get_json()["event"]["reviews"]] == ["confirm", "resolve"]
    assert client.get("/api/events?status=resolved").get_json()["count"] == 1
    assert client.post("/api/events/missing/confirm", json={"reviewer": "张三"}).status_code == 404
    assert client.post(f"/api/events/{event_id}/invalid", json={"reviewer": "张三"}).status_code == 400


def test_event_api_filters_warning_status(api_project):
    _write_report(api_project, "20261211_warning", _report(
        report_id="20261211_warning", findings=[_finding(status="warning")],
    ))
    client = create_app(api_project).test_client()

    response = client.get("/api/events?status=warning")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["count"] == 1
    assert payload["events"][0]["status"] == "warning"
    assert client.get("/api/events?status=not-a-status").status_code == 400


def test_compare_rejects_unknown_prediction_status(api_project):
    _write_compare_labels(api_project)
    _write_report(api_project, "s1", _report(sample_id="s1", findings=[_finding(status="typo")]))

    response = create_app(api_project).test_client().get("/api/compare")
    assert response.status_code == 400
    assert "未知风险状态" in response.get_json()["error"]


def test_compare_rejects_duplicate_sample_reports(api_project):
    _write_compare_labels(api_project)
    _write_report(api_project, "s1", _report(sample_id="s1", findings=[]))
    source = api_project / "reports" / "sessions" / "s1" / "s1_report.json"
    duplicate_dir = api_project / "reports" / "sessions" / "duplicate"
    duplicate_dir.mkdir()
    shutil.copy(source, duplicate_dir / "s1_report.json")

    response = create_app(api_project).test_client().get("/api/compare")
    assert response.status_code == 400
    assert "重复 sample_id" in response.get_json()["error"]


def test_report_id_selects_exact_duplicate_and_latest_fallback(api_project):
    old = _write_report(api_project, "20261201_120000_sample", _report(
        report_id="20261201_120000_sample", generated_at="2026-12-01 12:00:00"), with_md=True)
    new = _write_report(api_project, "20261211_120000_sample", _report(
        report_id="20261211_120000_sample", generated_at="2026-12-11 12:00:00"), with_md=True)
    os.utime(old, (1000, 1000))
    os.utime(new, (2000, 2000))
    client = create_app(api_project).test_client()

    exact = client.get("/api/report/sample?report_id=20261201_120000_sample")
    assert exact.status_code == 200
    assert exact.get_json()["generated_at"] == "2026-12-01 12:00:00"
    fallback = client.get("/api/report/sample")
    assert fallback.get_json()["report_id"] == "20261211_120000_sample"
    assert client.get("/api/latest").get_json()["report_id"] == "20261211_120000_sample"
    assert client.get("/api/report/sample?report_id=missing").status_code == 404


def test_analyze_assigns_unique_report_ids_and_indexes_events(api_project, monkeypatch):
    import server as server_module

    class FakePipeline:
        def __init__(self, *args, **kwargs):
            pass

        def analyze(self, saved, scenario, out_dir, sensor_events=None, timestamp=None):
            assert sensor_events is None
            assert timestamp is None
            out_dir.mkdir(parents=True, exist_ok=True)
            payload = _report(sample_id=saved.stem, findings=[_finding(status="simulated")])
            (out_dir / f"{saved.stem}_report.json").write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )
            (out_dir / f"{saved.stem}_report.md").write_text(
                f"# 安全分析报告：{saved.stem}\n", encoding="utf-8"
            )
            return SimpleNamespace(to_dict=lambda: payload)

    monkeypatch.setattr(server_module, "SafetyAnalysisPipeline", FakePipeline)
    client = create_app(api_project).test_client()
    ids = []
    for _ in range(2):
        response = client.post("/api/analyze", data={
            "file": (io.BytesIO(b"fake-image"), "same_name.jpg"), "mock": "true",
            # r773: PPE finding counts only when user marks high-risk experiment.
            "high_risk_experiment": "true",
        }, content_type="multipart/form-data")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["event_count"] == 1
        ids.append(payload["report_id"])
    assert ids[0] != ids[1]
    assert client.get("/api/events").get_json()["count"] == 2
    for report_id in ids:
        assert client.get(f"/api/report/same_name?report_id={report_id}").status_code == 200
        saved = json.loads((api_project / "reports" / "sessions" / report_id / "same_name_report.json").read_text(encoding="utf-8"))
        assert saved["report_id"] == report_id
        assert f"报告 ID：{report_id}" in (api_project / "reports" / "sessions" / report_id / "same_name_report.md").read_text(encoding="utf-8")


def test_yolo_bbox_correction_uses_report_source_and_requires_approval(api_project):
    from PIL import Image

    uploads = api_project / "reports" / "uploads" / "sample_source"
    uploads.mkdir(parents=True)
    source = uploads / "source.png"
    Image.new("RGB", (100, 80), "white").save(source)
    _write_report(api_project, "20261211_sample", _report(
        report_id="20261211_sample", findings=[]).__ior__({"input_path": str(source)}))
    client = create_app(api_project).test_client()

    created = client.post("/api/yolo/corrections", json={
        "sample_id": "sample", "report_id": "20261211_sample",
        "original_label": "goggles", "corrected_label": "face",
        "bbox": [10, 20, 30, 40], "reviewer": "张三",
    })
    assert created.status_code == 200
    record = created.get_json()["correction"]
    assert record["status"] == "pending"
    assert record["bbox"] == [10.0, 20.0, 30.0, 40.0]
    assert client.get("/api/yolo/corrections?status=pending").get_json()["corrections"][0]["correction_id"] == record["correction_id"]
    assert client.post(f"/api/yolo/corrections/{record['correction_id']}/approve", json={}).status_code == 400
    approved = client.post(f"/api/yolo/corrections/{record['correction_id']}/approve", json={"reviewer": "李四"})
    assert approved.status_code == 200
    assert approved.get_json()["correction"]["status"] == "approved"
    assert approved.get_json()["correction"]["reviewer"] == "李四"

    invalid = client.post("/api/yolo/corrections", json={
        "sample_id": "sample", "report_id": "20261211_sample",
        "original_label": "goggles", "corrected_label": "face", "bbox": [90, 0, 110, 20],
    })
    assert invalid.status_code == 400


def test_video_frame_bbox_source_is_scoped_to_report(api_project):
    from PIL import Image

    report_path = _write_report(api_project, "20261211_video", _report(
        sample_id="video", report_id="20261211_video", findings=[]).__ior__({"input_path": "missing.mp4"}))
    frames_dir = report_path.parent / "frames"
    frames_dir.mkdir()
    Image.new("RGB", (64, 48), "white").save(frames_dir / "frame_001.jpg")
    client = create_app(api_project).test_client()

    assert client.get("/api/report/video/frames?report_id=20261211_video").get_json()["frames"] == ["frame_001.jpg"]
    assert client.get("/api/report/video/media?report_id=20261211_video&frame=frame_001.jpg").status_code == 200
    created = client.post("/api/yolo/corrections", json={
        "sample_id": "video", "report_id": "20261211_video", "frame": "frame_001.jpg",
        "original_label": "cup", "corrected_label": "bottle", "bbox": [1, 1, 20, 20],
        "reviewer": "张三",
    })
    assert created.status_code == 200
    assert created.get_json()["correction"]["image_path"].endswith("frame_001.jpg")
    traversal = client.post("/api/yolo/corrections", json={
        "sample_id": "video", "report_id": "20261211_video", "frame": "../frame_001.jpg",
        "original_label": "cup", "corrected_label": "bottle", "bbox": [1, 1, 20, 20],
    })
    assert traversal.status_code == 400

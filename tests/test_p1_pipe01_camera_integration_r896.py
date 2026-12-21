# -*- coding: utf-8 -*-
"""PIPE-01 残余验证：Flask /api/analyze → wire_analysis → AlertDebouncer 真主链的 camera_id 集成。

此前只有 UI 控件静态/Node 测试 + wire_analysis 单元测试；本文件用 create_app(test_client)
真实走 multipart 上传 → request.form camera_id → wire_analysis → debounce，证明：
- 同一 camera_id 的两张不同帧在第 2 帧触发 alert（streak=2, alert_triggered=True）；
- 不带 camera_id 仍按每次 upload 独立 scope（原 r895 语义不变）；
- 不同 camera_id 各自 streak、互不串。
"""
from __future__ import annotations

import copy
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "app"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import mainpath_wiring_r884 as mw  # noqa: E402
from test_wiring_mainpath_r884 import (  # noqa: E402
    PNG,
    REAGENT_AUTO,
    _FakePool,
    _api_payload,
    _project,
)

flask = pytest.importorskip("flask")
from server import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def _fixed_debounce_env(monkeypatch):
    monkeypatch.setenv("SAFETY_ALERT_DEBOUNCE_FRAMES", "2")
    monkeypatch.setenv("SAFETY_HUMAN_REVIEW_ENABLED", "true")
    monkeypatch.delenv("SAFETY_MODEL_DISPATCH", raising=False)
    monkeypatch.delenv("SAFETY_MODEL_DISPATCH_POLICY", raising=False)
    yield


def _post_bytes(client, body: bytes, name: str = "frame.png", **form):
    data = {"file": (io.BytesIO(body), name), "scenario": "chemistry_lab"}
    data.update(form)
    return client.post("/api/analyze", data=data, content_type="multipart/form-data")


def _client_for(tmp_path):
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([copy.deepcopy(REAGENT_AUTO)]))
    return app.test_client(), app


def test_flask_same_camera_id_two_distinct_frames_trigger_on_second(tmp_path):
    client, _app = _client_for(tmp_path)
    cam = "pipe01-cam-main"

    r1 = _post_bytes(client, PNG + b"-pipe01-frame-one", name="one.png", camera_id=cam)
    j1 = r1.get_json()
    assert r1.status_code == 200 and j1["ok"] is True, j1
    assert j1["decision"] == mw.AUTO
    a1 = j1["mainpath"]["alert"]
    assert a1["camera_id"] == cam, "显式 camera_id 必须从 request.form 透传到 debounce scope"
    assert a1["consecutive_auto_frames"] == 1
    assert a1["alert_triggered"] is False and a1["alert_active"] is False

    r2 = _post_bytes(client, PNG + b"-pipe01-frame-two", name="two.png", camera_id=cam)
    j2 = r2.get_json()
    assert r2.status_code == 200 and j2["ok"] is True, j2
    assert j2["decision"] == mw.AUTO and j2["report_id"] != j1["report_id"]
    a2 = j2["mainpath"]["alert"]
    assert a2["camera_id"] == cam
    assert a2["consecutive_auto_frames"] == 2, "同 camera 的第 2 张不同帧必须累计到 2"
    assert a2["required_frames"] == 2
    assert a2["alert_triggered"] is True and a2["alert_active"] is True
    assert j2["mainpath"]["alert_triggered_this_frame"] is True
    assert j2["mainpath"]["alert_candidate_after_debounce"] is True

    snap = client.get("/api/alerts").get_json()
    assert snap["count"] == 1, "同一 camera 第 2 帧只应落 1 条 shadow 告警候选"
    assert snap["cameras"][cam]["streak"] == 2
    alerts = [ln for ln in (tmp_path / "proj" / "reports" / "alerts_r884" / "alerts.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    rows = [json.loads(ln) for ln in alerts]
    assert len(rows) == 1
    assert rows[0]["camera_id"] == cam and rows[0]["consecutive_auto_frames"] == 2
    assert rows[0]["shadow_only"] is True and rows[0]["status"] == "pending_human_confirmation"


def test_flask_no_camera_id_keeps_per_upload_isolated_scopes(tmp_path):
    client, _app = _client_for(tmp_path)
    j1 = _post_bytes(client, PNG + b"-pipe01-no-cam-one", name="one.png").get_json()
    j2 = _post_bytes(client, PNG + b"-pipe01-no-cam-two", name="two.png").get_json()
    a1, a2 = j1["mainpath"]["alert"], j2["mainpath"]["alert"]
    assert a1["camera_id"].startswith("upload:") and a2["camera_id"].startswith("upload:")
    assert a1["camera_id"] != a2["camera_id"]
    assert a1["consecutive_auto_frames"] == 1 and a1["alert_triggered"] is False
    assert a2["consecutive_auto_frames"] == 1 and a2["alert_triggered"] is False
    snap = client.get("/api/alerts").get_json()
    assert snap["count"] == 0
    assert "default" not in (snap.get("cameras") or {})


def test_flask_different_camera_ids_do_not_share_streak(tmp_path):
    client, _app = _client_for(tmp_path)
    cam_a, cam_b = "pipe01-cam-A", "pipe01-cam-B"

    a1 = _post_bytes(client, PNG + b"-pipe01-A-one", name="a1.png", camera_id=cam_a).get_json()
    b1 = _post_bytes(client, PNG + b"-pipe01-B-one", name="b1.png", camera_id=cam_b).get_json()
    a2 = _post_bytes(client, PNG + b"-pipe01-A-two", name="a2.png", camera_id=cam_a).get_json()

    assert a1["mainpath"]["alert"]["consecutive_auto_frames"] == 1
    assert b1["mainpath"]["alert"]["camera_id"] == cam_b
    assert b1["mainpath"]["alert"]["consecutive_auto_frames"] == 1
    assert b1["mainpath"]["alert"]["alert_triggered"] is False
    # cam_b 的一帧不能给 cam_a 凑数：cam_a 的第 2 帧才是 2
    assert a2["mainpath"]["alert"]["consecutive_auto_frames"] == 2
    assert a2["mainpath"]["alert"]["alert_triggered"] is True

    snap = client.get("/api/alerts").get_json()
    assert snap["cameras"][cam_a]["streak"] == 2
    assert snap["cameras"][cam_b]["streak"] == 1
    assert snap["count"] == 1
    assert snap["cameras"][cam_b]["alert_active"] is False

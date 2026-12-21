"""r895 AlertDebouncer 回归：跨上传隔离 / 8 线程共享锁 / 同帧不涨 streak / 真不同帧第 2 张触发。

背景（r891/r893/r894-T4）：
① 未给 camera_id 的上传共用 'default' camera → 两张无关图被算成连续 2 帧误触发；
② wire_analysis 每次 new AlertDebouncer → 实例内锁不互斥，8 线程并发丢 streak；
③ 缓存/合并/同帧重复被重复计 streak，1 次独立判定可被凑成 2 帧。
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import sys
import threading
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
    # 不依赖工作区 configs/ux_preferences.json 当前值，测试固定 2 帧阈值。
    monkeypatch.setenv("SAFETY_ALERT_DEBOUNCE_FRAMES", "2")
    monkeypatch.delenv("SAFETY_HUMAN_REVIEW_ENABLED", raising=False)
    yield


def _h(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _post_bytes(client, body: bytes, name: str = "frame.png", **form):
    data = {"file": (io.BytesIO(body), name), "scenario": "chemistry_lab"}
    data.update(form)
    return client.post("/api/analyze", data=data, content_type="multipart/form-data")


def test_uploads_without_camera_id_use_isolated_debounce_scopes(tmp_path):
    """跨上传隔离：两次未带 camera_id 的 auto 上传各自 streak=1、不触发、不碰 default。"""
    proj = _project(tmp_path)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = _FakePool(_api_payload([copy.deepcopy(REAGENT_AUTO)]))
    client = app.test_client()

    d1 = _post_bytes(client, PNG + b"-upload-a", name="a.png").get_json()
    d2 = _post_bytes(client, PNG + b"-upload-b", name="b.png").get_json()
    assert d1["ok"] is True and d2["ok"] is True
    assert d1["decision"] == mw.AUTO and d2["decision"] == mw.AUTO
    a1 = d1["mainpath"]["alert"]
    a2 = d2["mainpath"]["alert"]
    assert a1["consecutive_auto_frames"] == 1 and a1["alert_triggered"] is False and a1["alert_active"] is False
    assert a2["consecutive_auto_frames"] == 1 and a2["alert_triggered"] is False and a2["alert_active"] is False
    assert a1["camera_id"].startswith("upload:") and a2["camera_id"].startswith("upload:")
    assert a1["camera_id"] != a2["camera_id"]
    assert d1["report_id"] != d2["report_id"]

    snap = client.get("/api/alerts").get_json()
    assert snap["count"] == 0
    assert "default" not in snap["cameras"]
    assert set(snap["cameras"]) == {a1["camera_id"], a2["camera_id"]}


def test_wire_analysis_default_camera_is_per_upload_scope(tmp_path):
    """wire_analysis 不传 camera_id 时按 report_id 派生 upload scope，不污染 default。"""
    alerts = tmp_path / "alerts"
    p1 = _api_payload([copy.deepcopy(REAGENT_AUTO)], report_id="up-1")
    p2 = _api_payload([copy.deepcopy(REAGENT_AUTO)], report_id="up-2")
    o1 = mw.wire_analysis(p1, has_api_key=True, alerts_dir=alerts, content_hash=_h("one"))
    o2 = mw.wire_analysis(p2, has_api_key=True, alerts_dir=alerts, content_hash=_h("two"))
    assert o1["alert"]["camera_id"] == "upload:up-1"
    assert o2["alert"]["camera_id"] == "upload:up-2"
    assert o1["alert"]["consecutive_auto_frames"] == 1 and o1["alert"]["alert_active"] is False
    assert o2["alert"]["consecutive_auto_frames"] == 1 and o2["alert"]["alert_triggered"] is False
    snap = mw.AlertDebouncer(alerts).snapshot()
    assert "default" not in snap["cameras"]
    assert snap["alerts"] == []


def test_shared_lock_across_instances_8_threads(tmp_path):
    """并发 8 线程、每线程各自 new AlertDebouncer(同目录)：不丢 streak、只触发 1 次。"""
    n = 8
    for rnd in range(8):
        base = tmp_path / f"alerts-{rnd}"
        barrier = threading.Barrier(n)
        results: list = [None] * n
        errors: list = []

        def worker(i: int) -> None:
            try:
                barrier.wait(timeout=5)
                d = mw.AlertDebouncer(base, debounce_frames=2)
                results[i] = d.observe(
                    camera_id="cam-concurrent",
                    report_id=f"rep-{rnd}-{i}",
                    decision=mw.AUTO,
                    risk_types=["reagent_management"],
                    content_hash=_h(f"frame-{rnd}-{i}"),
                )
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=15)
        assert not errors, errors
        assert all(not t.is_alive() for t in threads)

        snap = mw.AlertDebouncer(base, debounce_frames=2).snapshot()
        assert snap["cameras"]["cam-concurrent"]["streak"] == n
        assert len(snap["alerts"]) == 1
        assert sum(1 for r in results if r and r["alert_triggered"]) == 1


def test_repeated_same_frame_does_not_increase_streak(tmp_path):
    """同内容哈希的 auto 帧（不同 report_id）只记 1 次；换真不同帧第 2 张才触发。"""
    d = mw.AlertDebouncer(tmp_path / "alerts", debounce_frames=2)
    h_same = _h("same-frame")
    r1 = d.observe(camera_id="cam-dup", report_id="f1", decision=mw.AUTO, content_hash=h_same)
    r2 = d.observe(camera_id="cam-dup", report_id="f2", decision=mw.AUTO, content_hash=h_same)
    assert r1["consecutive_auto_frames"] == 1 and r1["counted"] is True
    assert r2["consecutive_auto_frames"] == 1 and r2["previous_streak"] == 1
    assert r2["alert_active"] is False and r2["alert_triggered"] is False
    assert r2["duplicate_frame"] is True and r2["counted"] is False
    assert r2["evidence_independent"] is False
    snap = d.snapshot()
    assert snap["cameras"]["cam-dup"]["streak"] == 1 and snap["alerts"] == []

    r3 = d.observe(camera_id="cam-dup", report_id="f3", decision=mw.AUTO, content_hash=_h("other-frame"))
    assert r3["consecutive_auto_frames"] == 2 and r3["alert_triggered"] is True
    # 已触发后，同内容再次送审也不涨 streak、不再触发
    r4 = d.observe(camera_id="cam-dup", report_id="f4", decision=mw.AUTO, content_hash=_h("other-frame"))
    assert r4["consecutive_auto_frames"] == 2 and r4["alert_triggered"] is False
    assert r4["alert_active"] is True and r4["duplicate_frame"] is True
    assert len(d.snapshot()["alerts"]) == 1


def test_cache_or_coalesced_frame_is_not_new_evidence(tmp_path):
    """independent=False（缓存命中/neardup 合并帧）不涨 streak、不 reset、不触发。"""
    d = mw.AlertDebouncer(tmp_path / "alerts", debounce_frames=2)
    r1 = d.observe(camera_id="cam-cache", report_id="base", decision=mw.AUTO, content_hash=_h("base"))
    assert r1["consecutive_auto_frames"] == 1 and r1["alert_active"] is False
    r2 = d.observe(camera_id="cam-cache", report_id="cached", decision=mw.AUTO,
                   content_hash=_h("different-but-not-independent"), independent=False)
    assert r2["consecutive_auto_frames"] == 1 and r2["previous_streak"] == 1
    assert r2["alert_active"] is False and r2["alert_triggered"] is False
    assert r2["duplicate_frame"] is True and r2["evidence_independent"] is False
    r3 = d.observe(camera_id="cam-cache", report_id="next-real", decision=mw.AUTO,
                   content_hash=_h("next-real"))
    assert r3["consecutive_auto_frames"] == 2 and r3["alert_triggered"] is True


def test_two_distinct_auto_frames_trigger_on_second(tmp_path):
    """两张内容真正不同的 auto 帧：第 1 张只累计，第 2 张触发且只落 1 条 shadow 候选。"""
    d = mw.AlertDebouncer(tmp_path / "alerts", debounce_frames=2)
    r1 = d.observe(camera_id="cam-distinct", report_id="a", decision=mw.AUTO, content_hash=_h("frame-a"))
    r2 = d.observe(camera_id="cam-distinct", report_id="b", decision=mw.AUTO, content_hash=_h("frame-b"))
    assert r1["consecutive_auto_frames"] == 1 and r1["alert_active"] is False
    assert r2["consecutive_auto_frames"] == 2 and r2["alert_active"] is True
    assert r2["alert_triggered"] is True and r2["duplicate_frame"] is False
    alerts = [json.loads(x) for x in (tmp_path / "alerts" / "alerts.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(alerts) == 1 and alerts[0]["shadow_only"] is True
    # 非 auto 重置后，同 hash 的 auto 重新从 1 累计（reset 会清 last_frame_hash，不误伤）
    r3 = d.observe(camera_id="cam-distinct", report_id="c", decision=mw.HUMAN, content_hash=_h("frame-b"))
    assert r3["consecutive_auto_frames"] == 0 and r3["alert_active"] is False
    r4 = d.observe(camera_id="cam-distinct", report_id="d", decision=mw.AUTO, content_hash=_h("frame-b"))
    assert r4["consecutive_auto_frames"] == 1 and r4["alert_active"] is False

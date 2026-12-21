"""r896 S4-11 server side: stop a stream job while capture is blocked."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from server import create_app  # noqa: E402
from test_ui_wave2_r892 import _make_project  # noqa: E402
import stream_ingest_r876 as si  # noqa: E402


def test_s4_11_stop_cancels_blocked_stream_capture_and_returns_stopped(tmp_path, monkeypatch):
    project = _make_project(tmp_path)
    app = create_app(project)
    client = app.test_client()
    entered = threading.Event()
    seen = {}

    def blocking_grab(url, **kwargs):
        seen["cancel_event"] = kwargs.get("cancel_event")
        seen["n"] = kwargs.get("n")
        entered.set()
        ev = kwargs.get("cancel_event")
        if ev is None:
            pytest_timeout = 3.0
            time.sleep(pytest_timeout)
            return []
        # 旧 server 不传 cancel_event：这里会睡 3 秒，stop 后拿不到 stopped；
        # 新 server 传 Event，stop 置位后在 1 秒内抛 StreamCancelledError。
        if not ev.wait(2.0):
            raise AssertionError("server did not pass/trigger cancel_event")
        raise si.StreamCancelledError("cancelled by stop")

    monkeypatch.setattr(si, "grab_frames", blocking_grab)
    r = client.post("/api/stream/start", json={
        "url": "http://127.0.0.1:9/live", "max_frames": 5, "mock": True,
    })
    assert r.status_code == 202, r.get_data(as_text=True)
    job_id = r.get_json()["job_id"]
    assert entered.wait(2.0), "runner did not start capture"

    before = client.get(f"/api/stream/jobs/{job_id}").get_json()["job"]
    assert before["status"] == "running" and before["stop_requested"] is False
    assert isinstance(seen.get("cancel_event"), threading.Event)

    t0 = time.perf_counter()
    stopped = client.post(f"/api/stream/jobs/{job_id}/stop")
    assert stopped.status_code == 200
    assert stopped.get_json()["ok"] is True and stopped.get_json()["stopping"] is True
    assert time.perf_counter() - t0 < 0.8, "stop route must return quickly while capture blocks"

    deadline = time.monotonic() + 2.0
    job = None
    while time.monotonic() < deadline:
        job = client.get(f"/api/stream/jobs/{job_id}").get_json()["job"]
        if job["status"] == "stopped":
            break
        time.sleep(0.02)
    assert job is not None
    assert job["status"] == "stopped", job
    assert job["phase"] == "done"
    assert job["stop_requested"] is True
    assert job["frames"] == [] and job["timeline"] == []
    # public payload 不序列化 threading.Event
    assert "cancel_event" not in job and "cancel" not in job

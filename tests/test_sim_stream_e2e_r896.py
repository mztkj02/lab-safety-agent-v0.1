"""模拟监控流 E2E（非真 RTSP）：ffmpeg 合成 MP4 -> 本地 HTTP -> Flask /api/stream/* -> MockLLM。

- 正常链路：start -> 真实 cv2 解码 3 帧 -> 逐帧 MockLLM -> done -> frame URL。
- 停止链路：HTTP 首字节阻塞时 stop -> cancel_event 唤醒 grab_frames -> stopped，不返回部分帧。
- 不访问外网、不花钱；不会触碰真实 project 的 reports/runs。
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src", ROOT / "app"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

pytest.importorskip("flask")
from server import create_app  # noqa: E402

HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text(HTML, encoding="utf-8")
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


class _QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args, **kwargs):
        pass


class _SlowFirstByteHandler(_QuietHTTPHandler):
    """HTTP 响应先睡 2.5s：模拟慢摄像头，让 /api/stream/start 的采集阻塞在 open。"""
    def do_GET(self):
        time.sleep(2.5)
        super().do_GET()


def _serve(directory: Path, handler_cls=_QuietHTTPHandler):
    handler = functools.partial(handler_cls, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _make_ffmpeg_video(path: Path, seconds: float = 12.0, size: str = "160x120", fps: int = 5) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        candidate = Path.home() / ".dsh" / "bin" / "ffmpeg.exe"
        if candidate.is_file():
            ffmpeg = str(candidate)
    if not ffmpeg:
        pytest.skip("本机没有 ffmpeg，无法生成模拟视频")
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size={size}:rate={fps}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    assert proc.returncode == 0, proc.stderr[-1000:]
    assert path.is_file() and path.stat().st_size > 0
    return path


def _wait_job(client, job_id: str, timeout: float = 30.0):
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        r = client.get(f"/api/stream/jobs/{job_id}")
        assert r.status_code == 200, r.get_data(as_text=True)
        last = r.get_json().get("job") or {}
        if last.get("status") in ("done", "error", "stopped"):
            return last
        time.sleep(0.05)
    raise AssertionError(f"模拟流任务超时：{last.get('status')} phase={last.get('phase')} err={last.get('error')}")


def _wait_thread_gone(prefix: str, timeout: float = 3.0) -> list:
    deadline = time.time() + timeout
    while time.time() < deadline:
        live = [t.name for t in threading.enumerate() if t.name.startswith(prefix) and t.is_alive()]
        if not live:
            return []
        time.sleep(0.05)
    return [t.name for t in threading.enumerate() if t.name.startswith(prefix) and t.is_alive()]


def test_sim_stream_http_ffmpeg_to_mock_analysis_e2e(tmp_path, monkeypatch, request):
    """ffmpeg 合成视频 -> 本地 HTTP -> 真实 Flask -> 真 cv2 解码 -> MockLLM 分析。"""
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1")
    project = _make_project(tmp_path)
    application = create_app(project)
    application.config["TESTING"] = True
    client = application.test_client()

    video = _make_ffmpeg_video(tmp_path / "sim_stream_e2e.mp4", seconds=12.0)
    server, base = _serve(tmp_path)
    request.addfinalizer(server.server_close)
    request.addfinalizer(server.shutdown)
    url = f"{base}/{video.name}"

    started = client.post("/api/stream/start", json={"url": url, "max_frames": 3, "mock": True})
    assert started.status_code == 202, started.get_data(as_text=True)
    sj = started.get_json()
    assert sj["ok"] is True and sj["max_frames"] == 3 and sj["job_id"]
    job_id = sj["job_id"]
    job = _wait_job(client, job_id, timeout=30)

    # 起点成功、3 帧、done、FPS 有值
    assert job["status"] == "done", job.get("error")
    assert job["phase"] == "done"
    assert len(job["frames"]) == 3
    assert job["progress"]["processed"] == 3 and job["progress"]["total"] == 3
    assert job["progress"]["fps"] > 0
    assert job["meta"]["frames_analyzed"] == 3
    assert job["meta"]["simulated"] is True
    # 至少一帧真的经过（MockLLM）分析：有模拟状态、无 error、不是空表征
    assert all(fr.get("status") == "simulated" for fr in job["frames"])
    assert all(not fr.get("error") for fr in job["frames"])
    assert all(fr.get("simulated") is True for fr in job["frames"])
    assert isinstance(job["summary"], dict) and job["summary"]["simulated"] is True
    # 公共 payload 不泄漏本地 frame_path；frame URL 可取回 JPEG
    assert all("frame_path" not in fr for fr in job["frames"])
    img = client.get(job["frames"][0]["frame_url"])
    assert img.status_code == 200 and img.data[:2] == b"\xff\xd8"
    # stop 的已完成 contract：200/stop 幂等；404 未知 job
    post_done_stop = client.post(f"/api/stream/jobs/{job_id}/stop")
    assert post_done_stop.status_code == 200
    assert post_done_stop.get_json()["ok"] is True
    assert client.post("/api/stream/jobs/not-a-job/stop").status_code == 404
    assert client.get("/api/stream/jobs/not-a-job").status_code == 404
    # 线程已经收尾（正常 done 不应留 r892-stream 线程）
    assert _wait_thread_gone(f"r892-stream-{job_id}", 2.0) == []


def test_sim_stream_stop_during_blocked_capture_cancels_real_grab(tmp_path, monkeypatch, request):
    """http 源首字节慢 -> stop -> 真 grab_frames 的 cancel_event 唤醒 -> stopped/无部分帧。"""
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1")
    project = _make_project(tmp_path)
    application = create_app(project)
    application.config["TESTING"] = True
    client = application.test_client()

    video = _make_ffmpeg_video(tmp_path / "sim_stream_stop.mp4", seconds=12.0)
    server, base = _serve(tmp_path, _SlowFirstByteHandler)
    request.addfinalizer(server.server_close)
    request.addfinalizer(server.shutdown)
    url = f"{base}/{video.name}"

    started = client.post("/api/stream/start", json={"url": url, "max_frames": 12, "mock": True})
    assert started.status_code == 202, started.get_data(as_text=True)
    job_id = started.get_json()["job_id"]
    # 给 runner 一点时间进入 cv2 open（此时 HTTP handler 正在 sleep 2.5s）
    time.sleep(0.25)
    before = (client.get(f"/api/stream/jobs/{job_id}").get_json().get("job") or {}).get("status")
    assert before in ("running", "stopping"), before

    t0 = time.perf_counter()
    stopped = client.post(f"/api/stream/jobs/{job_id}/stop")
    stop_resp = stopped.get_json()
    assert stopped.status_code == 200 and stop_resp["ok"] is True and stop_resp["stopping"] is True
    job = _wait_job(client, job_id, timeout=5.0)
    elapsed = time.perf_counter() - t0
    assert elapsed < 3.0, f"stop 后任务迟迟未停：{elapsed:.2f}s status={job.get('status')}"
    assert job["status"] == "stopped" and job["phase"] == "done", job.get("error")
    assert "已取消采集" in (job.get("error") or "")
    # 取消不能伪造完成/部分帧
    assert job["frames"] == []
    assert job["progress"]["processed"] == 0
    assert not list((project / "runs" / "stream_r892" / job_id).glob("**/*.jpg"))
    assert _wait_thread_gone(f"r892-stream-{job_id}", 2.0) == []
    # public payload 不序列化 event/cancel 对象
    assert "cancel_event" not in job and "cancel" not in job
    json.dumps(job)
    # 幂等 stop 对已停止任务仍 200，不产生 error
    again = client.post(f"/api/stream/jobs/{job_id}/stop")
    assert again.status_code == 200 and again.get_json()["ok"] is True

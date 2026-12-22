"""本地 RTSP server 协议实测（非真摄像头）：MediaMTX + ffmpeg lavfi 推流。

本测试需要本机已有 mediamtx.exe（repo tmp/mediamtx 或 MEDIAMTX_EXE）和 ffmpeg；
没有时 pytest.skip（不下载、不访问外网、不花钱）。Flask 用 create_app/test_client。
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src", ROOT / "app"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

pytest.importorskip("flask")
from server import create_app  # noqa: E402
import stream_ingest_r876 as si  # noqa: E402

HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")


def _find_ffmpeg():
    return shutil.which("ffmpeg") or (
        str(Path.home() / ".dsh" / "bin" / "ffmpeg.exe")
        if (Path.home() / ".dsh" / "bin" / "ffmpeg.exe").is_file() else None
    )


def _find_mediamtx():
    env = os.environ.get("MEDIAMTX_EXE")
    candidates = [env] if env else []
    candidates += [str(ROOT / "tmp" / "mediamtx" / "mediamtx.exe"),
                   shutil.which("mediamtx")]
    for c in candidates:
        if c and Path(c).is_file():
            return Path(c)
    return None


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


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


def _wait_rtsp_path(api_base: str, timeout: float = 15.0):
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(api_base + "/v3/paths/list", timeout=1.5) as r:
                data = json.loads(r.read().decode("utf-8"))
            items = data.get("items") or []
            last = json.dumps(items, ensure_ascii=False)[:1000]
            for it in items:
                if it.get("name") == "live" and it.get("ready") and "H264" in (it.get("tracks") or []):
                    return it
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(0.25)
    raise AssertionError(f"MediaMTX path 未 ready：{last}")


def _wait_job(client, job_id: str, timeout: float = 40.0):
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        r = client.get(f"/api/stream/jobs/{job_id}")
        assert r.status_code == 200, r.get_data(as_text=True)
        last = r.get_json().get("job") or {}
        if last.get("status") in ("done", "error", "stopped"):
            return last
        time.sleep(0.05)
    raise AssertionError(f"RTSP job 超时：{last.get('status')} phase={last.get('phase')} err={last.get('error')}")


def _wait_thread_gone(prefix: str, timeout: float = 3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        live = [t.name for t in threading.enumerate() if t.name.startswith(prefix) and t.is_alive()]
        if not live:
            return []
        time.sleep(0.05)
    return [t.name for t in threading.enumerate() if t.name.startswith(prefix) and t.is_alive()]


def _start_mediamtx(tmp_path: Path):
    exe = _find_mediamtx()
    if exe is None:
        pytest.skip("本机没有 mediamtx.exe（放 tmp/mediamtx 或设 MEDIAMTX_EXE）")
    mtx_dir = tmp_path / "mtx"
    mtx_dir.mkdir()
    shutil.copy(exe, mtx_dir / "mediamtx.exe")
    src_yml = exe.parent / "mediamtx.yml"
    if not src_yml.is_file():
        src_yml = ROOT / "tmp" / "mediamtx" / "mediamtx.yml"
    shutil.copy(src_yml, mtx_dir / "mediamtx.yml")
    rtsp_port, api_port = _free_port(), _free_port()
    env = os.environ.copy()
    env.update({
        "MTX_API": "yes", "MTX_APIADDRESS": f"127.0.0.1:{api_port}",
        "MTX_RTSPADDRESS": f"127.0.0.1:{rtsp_port}",
        "MTX_RTMP": "no", "MTX_HLS": "no", "MTX_WEBRTC": "no", "MTX_SRT": "no",
    })
    log = open(tmp_path / "mediamtx.log", "wb")
    proc = subprocess.Popen(
        [str(mtx_dir / "mediamtx.exe"), str(mtx_dir / "mediamtx.yml")],
        cwd=str(mtx_dir), env=env, stdout=log, stderr=subprocess.STDOUT,
        creationflags=0x08000000,
    )
    api = f"http://127.0.0.1:{api_port}"
    deadline = time.time() + 10
    while time.time() < deadline:
        if proc.poll() is not None:
            log.close()
            raise AssertionError("MediaMTX 提前退出：" + (tmp_path / "mediamtx.log").read_text(errors="replace")[-1000:])
        try:
            with urllib.request.urlopen(api + "/v3/paths/list", timeout=1) as r:
                if r.status == 200:
                    return proc, api, rtsp_port, log
        except Exception:
            time.sleep(0.2)
    proc.kill()
    log.close()
    raise AssertionError("MediaMTX API 未就绪")


def test_local_mediamtx_rtsp_protocol_e2e(tmp_path, monkeypatch, request):
    """真实 RTSP 协议（本地 MediaMTX server，非摄像头）：probe -> grab -> Flask -> stop。"""
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        pytest.skip("本机没有 ffmpeg")
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1")
    proc, api, rtsp_port, mtx_log = _start_mediamtx(tmp_path)
    pub = None
    pub_log = open(tmp_path / "publisher.log", "wb")

    def cleanup():
        nonlocal pub
        if pub is not None:
            try:
                pub.terminate()
                pub.wait(timeout=3)
            except Exception:
                pub.kill()
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
        pub_log.close()
        mtx_log.close()

    request.addfinalizer(cleanup)
    url = f"rtsp://127.0.0.1:{rtsp_port}/live"
    # 实时 lavfi 合成源（无限时），H.264 LowLatency 推 RTSP/TCP；不是真摄像头
    pub = subprocess.Popen(
        [ffmpeg, "-hide_banner", "-loglevel", "warning", "-re",
         "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=5:duration=3600",
         "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
         "-g", "10", "-pix_fmt", "yuv420p", "-f", "rtsp", "-rtsp_transport", "tcp", url],
        stdout=pub_log, stderr=subprocess.STDOUT, creationflags=0x08000000,
    )
    path_info = _wait_rtsp_path(api, timeout=15)
    print(f"[RTSP] MediaMTX path ready: {json.dumps(path_info, ensure_ascii=False)[:400]}")
    assert path_info.get("source", {}).get("type") == "rtspSession"

    # 1) stream_ingest 直接 probe：走 OpenCV/FFmpeg 的真实 RTSP 客户端
    probe = si.probe(url, timeout=8.0, allow_local=True)
    print("[RTSP] probe:", {k: probe.get(k) for k in ("reachable", "frame_read", "width", "height", "fps", "codec", "backend", "error")})
    assert probe["reachable"] is True and probe["frame_read"] is True
    assert (probe["width"], probe["height"]) == (160, 120)
    assert probe["fps"] == pytest.approx(5.0, abs=0.1)
    assert probe["codec"] == "h264" and probe["backend"] == "cv2"
    assert probe["error"] == ""

    # 2) stream_ingest 真实抓帧（RTSP 逐帧）
    frames = si.grab_frames(url, n=3, timeout=10.0, max_seconds=20.0,
                            out_dir=tmp_path / "grab", prefix="rtsp", allow_local=True)
    print("[RTSP] grab frames:", [(f["timestamp"], f["width"], f["height"], f["size_bytes"]) for f in frames])
    assert len(frames) == 3
    for f in frames:
        assert (f["width"], f["height"]) == (160, 120)
        assert Path(f["path"]).is_file() and f["size_bytes"] > 0
    assert [f["timestamp"] for f in frames] == sorted(f["timestamp"] for f in frames)

    # 3) 走真实 Flask /api/stream/start (MockLLM)，仍读同一个 RTSP server
    project = _make_project(tmp_path)
    application = create_app(project)
    application.config["TESTING"] = True
    client = application.test_client()
    started = client.post("/api/stream/start", json={"url": url, "max_frames": 3, "mock": True})
    assert started.status_code == 202, started.get_data(as_text=True)
    job_id = started.get_json()["job_id"]
    job = _wait_job(client, job_id, timeout=40)
    print("[RTSP] flask job done:", job.get("status"), "frames", len(job.get("frames") or []),
          "progress", job.get("progress"), "meta", job.get("meta"))
    assert job["status"] == "done", job.get("error")
    assert len(job["frames"]) == 3
    assert job["progress"]["processed"] == 3 and job["progress"]["total"] == 3
    assert job["meta"]["simulated"] is True and job["meta"]["frames_analyzed"] == 3
    assert all(fr.get("status") == "simulated" and not fr.get("error") for fr in job["frames"])
    assert client.get(job["frames"][0]["frame_url"]).data[:2] == b"\xff\xd8"
    assert _wait_thread_gone(f"r892-stream-{job_id}", 3.0) == []

    # 4) 长一点的 max_frames：采集尚未结束时 stop（RTSP 实时流）
    started2 = client.post("/api/stream/start", json={"url": url, "max_frames": 12, "mock": True})
    assert started2.status_code == 202
    job_id2 = started2.get_json()["job_id"]
    deadline = time.time() + 10.0
    phase = ""
    while time.time() < deadline:
        j = client.get(f"/api/stream/jobs/{job_id2}").get_json()["job"]
        phase = j.get("phase") or ""
        if phase == "capturing":
            break
        if j.get("status") in ("done", "error", "stopped"):
            break
        time.sleep(0.05)
    assert phase == "capturing", f"未在采集中：phase={phase}"
    time.sleep(0.5)
    t0 = time.perf_counter()
    stop = client.post(f"/api/stream/jobs/{job_id2}/stop")
    assert stop.status_code == 200 and stop.get_json()["stopping"] is True
    job2 = _wait_job(client, job_id2, timeout=5.0)
    stop_elapsed = time.perf_counter() - t0
    print("[RTSP] stop->", job2.get("status"), job2.get("phase"), repr(job2.get("error")),
          f"{stop_elapsed:.2f}s", "frames", len(job2.get("frames") or []))
    assert stop_elapsed < 3.0, f"RTSP stop 后迟迟未停：{stop_elapsed:.2f}s"
    assert job2["status"] == "stopped" and job2["phase"] == "done"
    assert "已取消采集" in (job2.get("error") or "") or job2.get("error") == ""
    assert job2["frames"] == []
    assert _wait_thread_gone(f"r892-stream-{job_id2}", 3.0) == []

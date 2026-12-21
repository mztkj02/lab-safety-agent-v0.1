"""r896：stream_ingest 的 URL/本地路径安全默认（VID-01/02/04）。

安全语义：
- 默认（HTTP 路由走的就是默认）不允许本地视频文件、loopback、link-local/元数据地址；
- 私网摄像头只能通过 SAFETY_STREAM_ALLOWED_HOSTS 的主机名、IP 或 CIDR 显式放行；
- 主机名解析后的每个地址都要校验（防 DNS rebinding / 名字指向 127.0.0.1）；
- 本机 CLI 才传 allow_local=True，HTTP 层不传。

Flask test_client 测试只读调用现有 create_app，不修改 app/server.py。
"""

from __future__ import annotations

import json
import shutil
import socket
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import stream_ingest_r876 as si  # noqa: E402

pytest.importorskip("flask")

_POLICY_ENV = (
    "SAFETY_STREAM_ALLOWED_HOSTS",
    "SAFETY_STREAM_ALLOWED_CIDRS",
    "SAFETY_STREAM_ALLOW_LOCAL",
)


@pytest.fixture(autouse=True)
def _clear_policy_env(monkeypatch):
    for key in _POLICY_ENV:
        monkeypatch.delenv(key, raising=False)


def _make_video(path: Path) -> Path:
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 5.0, (160, 120))
    assert writer.isOpened(), "测试环境缺 mp4v 编码器"
    for i in range(15):
        img = np.full((120, 160, 3), 40 + i * 10, np.uint8)
        writer.write(img)
    writer.release()
    assert path.is_file() and path.stat().st_size > 0
    return path


def _make_project(tmp_path: Path) -> Path:
    """与 test_ui_wave2_r892 相同的临时项目根；只放 create_app 必需文件。"""
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text("<html></html>", encoding="utf-8")
    for rel in (
        "configs/strategy_current.json", "rules/lab_safety_rules.json",
        "configs/ux_preferences.json", "configs/model_prices_r885.json",
        "configs/ux_copy_r875.json",
    ):
        src = ROOT / rel
        if src.is_file():
            shutil.copy(src, root / rel)
    (root / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "openai", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "api_key": "",
    }), encoding="utf-8")
    (root / "versions" / "rules_v0.1.json").write_text(
        json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    return root


@pytest.fixture()
def client(tmp_path):
    from server import create_app

    application = create_app(_make_project(tmp_path))
    application.config["TESTING"] = True
    return application.test_client()


def _wait_job(client, job_id: str, timeout: float = 8.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        response = client.get(f"/api/stream/jobs/{job_id}")
        last = response.get_json().get("job") or {}
        if last.get("status") in ("done", "error", "stopped"):
            return last
        time.sleep(0.05)
    raise AssertionError(f"stream job 在 {timeout}s 内没有结束：{last!r}")


# --------------------------------------------------------------------------- pure / stream_ingest


def test_describe_stream_local_file_blocked_by_default(tmp_path):
    video = tmp_path / "secret.mp4"
    video.write_bytes(b"not a real video")
    with pytest.raises(si.StreamPolicyError) as excinfo:
        si.describe_stream(str(video))
    assert "本地" in str(excinfo.value)
    assert isinstance(excinfo.value, ValueError)  # CLI 仍按参数错误处理
    source = si.describe_stream(str(video), allow_local=True)
    assert source.protocol == "file"


def test_probe_local_file_blocked_by_default(tmp_path, monkeypatch):
    video = tmp_path / "secret.mp4"
    video.write_bytes(b"not a real video")
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, "mock open"))
    result = si.probe(str(video), timeout=0.2, allow_ffprobe=False)
    assert called == [], "默认 probe 不应尝试打开本地视频"
    assert result["reachable"] is False and result["frame_read"] is False
    assert "本地" in result["error"]


def test_probe_rejects_loopback_link_local_metadata(monkeypatch):
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, "mock open"))
    urls = (
        "http://127.0.0.1:9/x.mp4",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]:9/live",
    )
    for url in urls:
        called.clear()
        result = si.probe(url, timeout=0.2, allow_ffprobe=False)
        assert called == [], f"内网地址不应触发连接：{url}"
        assert result["reachable"] is False
        assert result["error"], url
        assert ("内网" in result["error"] or "安全策略" in result["error"] or "解析" in result["error"])


def test_private_camera_requires_explicit_allowlist_cidr(monkeypatch):
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, "mock open"))
    url = "rtsp://192.168.1.64:554/live"
    assert si.probe(url, timeout=0.2, allow_ffprobe=False)["reachable"] is False
    assert called == []
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "192.168.1.0/24")
    result = si.probe(url, timeout=0.2, allow_ffprobe=False)
    assert called == [1], "CIDR allowlist 明确放行的私网摄像头应进入连接"
    assert "mock open" in result["error"]


def test_dns_resolution_result_is_checked(monkeypatch):
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, "mock open"))
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))],
    )
    url = "http://camera.example/live"
    result = si.probe(url, timeout=0.2, allow_ffprobe=False)
    assert called == [], "主机名解析到回环地址也必须拒绝"
    assert result["reachable"] is False and result["error"]
    # 明确将解析后的私网地址加入 CIDR 白名单才放行
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.0/8")
    si.probe(url, timeout=0.2, allow_ffprobe=False)
    assert called == [1]
    # 主机名精确 allowlist 也同样放行（不要求 DNS 返回公网）
    called.clear()
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "camera.example")
    si.probe(url, timeout=0.2, allow_ffprobe=False)
    assert called == [1]


def test_userinfo_mask(monkeypatch):
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, "mock open"))
    url = "rtsp://DummyTokenOnlyX@cam.example/live"
    assert "DummyTokenOnlyX" not in si.redact_url(url)
    source = si.describe_stream(url)
    dumped = json.dumps(source.to_dict(), ensure_ascii=False)
    assert "DummyTokenOnlyX" not in dumped
    assert source.username == "DummyTokenOnlyX"  # 内存属性仅供连接使用，公开字典必须打码


def test_grab_frames_rejects_prefix_path_traversal(monkeypatch):
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, "必须在校验 prefix 之前被拒绝"))
    with pytest.raises(ValueError, match="prefix"):
        si.grab_frames("http://127.0.0.1:9/x.mp4", n=1, prefix="../escaped", timeout=0.2)
    with pytest.raises(ValueError, match="prefix"):
        si.grab_frames("http://127.0.0.1:9/x.mp4", n=1, prefix="sub/evil", timeout=0.2)


# --------------------------------------------------------------------------- Flask test_client


def test_flask_stream_endpoints_reject_local_video(client, tmp_path):
    video = _make_video(tmp_path / "local_stream.mp4")
    probe = client.post("/api/stream/probe", json={"url": str(video), "timeout": 2})
    assert probe.status_code == 200, probe.get_data(as_text=True)
    pdata = probe.get_json()
    assert pdata["ok"] is False and pdata["frame_read"] is False
    assert "本地" in (pdata.get("error") or "")

    snap = client.post("/api/stream/snapshot", json={"url": str(video), "timeout": 2})
    assert snap.status_code == 200, snap.get_data(as_text=True)
    sdata = snap.get_json()
    assert sdata["ok"] is False and sdata["saved"] is False
    assert "frame_url" not in sdata and "path" not in sdata
    assert "本地" in (sdata.get("error") or "")

    started = client.post("/api/stream/start", json={"url": str(video), "max_frames": 1, "mock": True})
    assert started.status_code == 202, started.get_data(as_text=True)
    job = _wait_job(client, started.get_json()["job_id"])
    assert job["status"] == "error"
    assert "本地" in (job.get("error") or "")


def test_flask_stream_endpoints_reject_loopback_and_metadata(client, monkeypatch):
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, "mock open"))
    for url in ("http://127.0.0.1:9/x.mp4", "http://169.254.169.254/latest/meta-data/"):
        called.clear()
        probe = client.post("/api/stream/probe", json={"url": url, "timeout": 1})
        assert probe.status_code == 200
        assert probe.get_json()["ok"] is False
        assert called == []
        snap = client.post("/api/stream/snapshot", json={"url": url, "timeout": 1})
        assert snap.status_code == 200
        assert snap.get_json()["ok"] is False
        assert called == []


def test_flask_stream_probe_allows_explicit_allowlisted_host(client, monkeypatch):
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, "mock allowed"))
    monkeypatch.setattr(si, "_ffprobe_media", lambda *a, **k: {"ok": False, "error": "mock ffprobe"})
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1")
    response = client.post("/api/stream/probe", json={"url": "http://127.0.0.1:9/x.mp4", "timeout": 1})
    assert response.status_code == 200
    assert called == [1], "显式 allowlist 后应放行到连接层"
    assert "mock allowed" in (response.get_json().get("error") or "")

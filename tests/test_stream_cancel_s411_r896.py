"""r896 S4-11 handoff：grab_frames 的 cancel_event 在 open/read 阻塞时要快退。

server 尚未传 event（handoff 给 server owner）；这里验证 stream_ingest 层契约：
cancel 后约 0.1s 检查点触发、release capture、抛 StreamCancelledError、不返回部分帧。
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import stream_ingest_r876 as si  # noqa: E402


@pytest.fixture(autouse=True)
def _loopback(monkeypatch):
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1")


class _Cap:
    def __init__(self, read=None):
        self.released = 0
        self._read = read
    def get(self, prop): return 30.0 if prop == 5 else 0.0
    def read(self): return self._read() if self._read else (False, None)
    def release(self): self.released += 1


def test_grab_frames_cancel_during_blocking_read_is_fast_and_releases(tmp_path, monkeypatch):
    started = threading.Event()
    cancel = threading.Event()

    def blocking_read():
        started.set()
        time.sleep(5.0)
        return True, object()

    cap = _Cap(blocking_read)
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (cap, ""))

    def set_cancel():
        started.wait(2.0)
        time.sleep(0.05)
        cancel.set()

    threading.Thread(target=set_cancel, daemon=True).start()
    t0 = time.perf_counter()
    with pytest.raises(si.StreamCancelledError):
        si.grab_frames(
            "http://127.0.0.1:9/x.mp4", n=2, timeout=10.0, max_seconds=10.0,
            out_dir=tmp_path / "frames", cancel_event=cancel,
        )
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.5, f"cancel_event 在阻塞 read 上没有快退：{elapsed:.2f}s"
    assert cap.released >= 1


def test_grab_frames_cancel_during_blocking_open_is_fast_and_releases_later(tmp_path, monkeypatch):
    open_started = threading.Event()
    release_open = threading.Event()
    cancel = threading.Event()
    cap = _Cap(lambda: (False, None))

    def blocking_open(*a, **k):
        open_started.set()
        release_open.wait(10.0)
        return cap, ""

    monkeypatch.setattr(si, "_open_capture", blocking_open)

    def set_cancel():
        open_started.wait(2.0)
        time.sleep(0.05)
        cancel.set()

    threading.Thread(target=set_cancel, daemon=True).start()
    t0 = time.perf_counter()
    try:
        with pytest.raises(si.StreamCancelledError):
            si.grab_frames(
                "http://127.0.0.1:9/x.mp4", n=1, timeout=10.0, max_seconds=10.0,
                out_dir=tmp_path / "frames", cancel_event=cancel,
            )
        elapsed = time.perf_counter() - t0
    finally:
        release_open.set()
    assert elapsed < 1.5, f"cancel_event 在阻塞 open 上没有快退：{elapsed:.2f}s"
    # open_with_cancel 在 open 返回后看到内部 cancel 标记会 release 迟到 capture
    deadline = time.time() + 2.0
    while cap.released == 0 and time.time() < deadline:
        time.sleep(0.02)
    assert cap.released >= 1


def test_grab_frames_cancel_before_start_does_no_io(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: called.append(1) or (None, ""))
    cancel = threading.Event()
    cancel.set()
    out = tmp_path / "never"
    with pytest.raises(si.StreamCancelledError):
        si.grab_frames("http://127.0.0.1:9/x.mp4", n=1, timeout=0.2, out_dir=out, cancel_event=cancel)
    assert called == []
    assert not out.exists()


def test_cancel_after_partial_reads_raises_instead_of_returning_partial(monkeypatch, tmp_path):
    """读到第一帧后置位：不返回半分结果给 server，而是明确 cancellation。"""
    cancel = threading.Event()
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    cap = _Cap()
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (cap, ""))
    # 假 capture 返回真实 numpy 帧；在首帧落盘时置位 cancel。下一轮循环顶部就会
    # 抛 StreamCancelledError，而不是把已经写了一张图的半成品 list 返回。
    real_save = si._save_jpeg
    def save_then_cancel(*a, **k):
        cancel.set()
        return real_save(*a, **k)

    monkeypatch.setattr(si, "_save_jpeg", save_then_cancel)
    frames = iter([np.zeros((8, 8, 3), np.uint8)])
    cap._read = lambda: (True, next(frames))
    with pytest.raises(si.StreamCancelledError):
        si.grab_frames("http://127.0.0.1:9/x.mp4", n=2, timeout=1.0, max_seconds=1.0,
                       out_dir=tmp_path / "frames", cancel_event=cancel)
    # 即便第一帧已写，也不把半成品 list 返回

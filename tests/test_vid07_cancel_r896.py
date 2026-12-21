"""VID-07 analyzer 侧：cancel_event / 总超时必须尽早退出、不返回半成品。"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import video_analyzer_r876 as va  # noqa: E402


def _make_video(path: Path, frames: int = 8) -> Path:
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (64, 48))
    assert writer.isOpened()
    for i in range(frames):
        writer.write(np.full((48, 64, 3), 20 + i * 5, np.uint8))
    writer.release()
    return path


class _BlockingLLM:
    """每个调用阻塞到 release；用于模拟取消/超时时仍有 in-flight 模型调用。"""

    def __init__(self):
        self.calls = 0
        self.started = threading.Event()
        self.release = threading.Event()
        self._lock = threading.Lock()

    def analyze_image(self, prompt, image_path, task="perception"):
        with self._lock:
            self.calls += 1
        self.started.set()
        self.release.wait(timeout=5.0)
        return {"predicted_risk_types": [], "prediction_status": "no",
                "confidence": 0.0, "evidence": ""}


def test_cancel_event_during_analysis_returns_fast_and_cancels_pending(tmp_path):
    video = _make_video(tmp_path / "clip.mp4")
    llm = _BlockingLLM()
    cancel = threading.Event()
    canceller = threading.Thread(
        target=lambda: (llm.started.wait(2.0), time.sleep(0.05), cancel.set()), daemon=True
    )
    canceller.start()
    started = time.perf_counter()
    try:
        with pytest.raises(va.VideoAnalysisCancelled) as excinfo:
            va.analyze_video(
                video, fps=10.0, max_frames=8, workers=2, llm=llm,
                prompt="test", out_dir=tmp_path / "frames", cancel_event=cancel,
            )
        elapsed = time.perf_counter() - started
    finally:
        llm.release.set()
        canceller.join(1.0)
    assert excinfo.value.reason == "cancel_event"
    assert elapsed < 1.5, f"取消后仍等了 {elapsed:.2f}s（可能忽略了 in-flight）"
    assert llm.calls <= 2, f"取消后仍启动了新模型调用：{llm.calls}"
    # 再等一小会儿：pool 已 shutdown(wait=False)，不应该有排队 future 继续被启动
    time.sleep(0.1)
    assert llm.calls <= 2


def test_cancel_event_before_start_does_not_sample_or_call_llm(tmp_path):
    video = _make_video(tmp_path / "clip.mp4")
    llm = _BlockingLLM()
    cancel = threading.Event()
    cancel.set()
    out_dir = tmp_path / "never_created"
    with pytest.raises(va.VideoAnalysisCancelled) as excinfo:
        va.analyze_video(
            video, fps=10.0, max_frames=2, workers=2, llm=llm,
            prompt="test", out_dir=out_dir, cancel_event=cancel,
        )
    assert excinfo.value.reason == "cancel_event"
    assert llm.calls == 0
    assert not out_dir.exists()


def test_total_timeout_raises_and_does_not_wait_for_inflight(tmp_path):
    video = _make_video(tmp_path / "clip.mp4")
    llm = _BlockingLLM()
    started = time.perf_counter()
    try:
        with pytest.raises(va.VideoAnalysisCancelled) as excinfo:
            va.analyze_video(
                video, fps=10.0, max_frames=8, workers=2, llm=llm,
                prompt="test", out_dir=tmp_path / "frames", total_timeout_s=0.25,
            )
        elapsed = time.perf_counter() - started
    finally:
        llm.release.set()
    assert excinfo.value.reason == "timeout"
    assert elapsed < 1.5
    assert llm.calls <= 2


def test_sample_frames_cancel_event_stops_before_sampling(tmp_path):
    video = _make_video(tmp_path / "clip.mp4")
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(va.VideoAnalysisCancelled) as excinfo:
        va.sample_frames(video, fps=10.0, max_frames=2, out_dir=tmp_path / "never", cancel_event=cancel)
    assert excinfo.value.reason == "cancel_event"
    assert not (tmp_path / "never").exists()

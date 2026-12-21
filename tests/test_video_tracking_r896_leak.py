"""r896 VID-06：video_tracking 在引擎构造 / probe / reset 抛错时也必须释放 VideoCapture。"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src",):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import video_tracking as vt  # noqa: E402


class _FakeCapture:
    def __init__(self):
        self.released = 0

    def isOpened(self):
        return True

    def get(self, prop):
        return 30.0 if prop == 5 else 0.0

    def read(self):
        return True, object()

    def release(self):
        self.released += 1


class _ResetBoomEngine:
    def probe(self):
        return SimpleNamespace(status="ok", reason="")

    def reset(self):
        raise RuntimeError("reset boom")


def _patch_capture(monkeypatch):
    cv2 = pytest.importorskip("cv2")
    fake = _FakeCapture()
    monkeypatch.setattr(cv2, "VideoCapture", lambda *a, **k: fake)
    return fake


def test_engine_reset_error_does_not_leak_capture(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"not a real video")  # cv2 被替换，不真正解码
    fake = _patch_capture(monkeypatch)
    with pytest.raises(RuntimeError, match="reset boom"):
        vt.run_video_tracking(video, lambda frame: [], engine=_ResetBoomEngine())
    assert fake.released >= 1, "reset 抛错后也必须 release 已打开的 VideoCapture"


def test_engine_constructor_error_does_not_leak_capture(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"not a real video")
    fake = _patch_capture(monkeypatch)
    with pytest.raises(ValueError, match="unknown rule types"):
        vt.run_video_tracking(
            video, lambda frame: [],
            config={"rules": {"bogus": {}}},
        )
    assert fake.released >= 1, "TrackingEngine 构造失败后也必须 release"

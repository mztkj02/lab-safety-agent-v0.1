"""r896 P2 清零：audit-video 范围的最小回归。"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src", ROOT / "app"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import report_pdf_r875 as rpt  # noqa: E402
import stream_ingest_r876 as si  # noqa: E402
import video_analyzer_r876 as va  # noqa: E402


# --------------------------------------------------------------------------- report_pdf


def _summary_result(findings, *, needs=0, pending=None):
    result = {
        "sample_id": "p2_sample",
        "summary": {
            "total": len(findings), "effective": len(findings), "high_risk": 0,
            "needs_human_review": needs,
        },
        "findings": findings,
    }
    if pending is not None:
        result["pending_review"] = pending
    return result


def test_pdf_pending_review_uses_pending_review_queue_count(tmp_path):
    findings = [
        {"risk_type": "reagent_management", "severity": "medium", "status": "uncertain",
         "evidence": "a", "needs_human_review": True},
        {"risk_type": "spill_or_obstruction", "severity": "medium", "status": "uncertain",
         "evidence": "b"},
    ]
    html = rpt.build_report_html(
        _summary_result(findings, needs=1, pending=3), root=tmp_path, include_image=False
    )
    assert '待人工复核</div><div class="v warn">3 <small>条</small>' in html


def test_pdf_pixel_bbox_001_is_not_treated_as_normalized():
    finding = {"risk_type": "spill_or_obstruction", "severity": "high",
               "bbox": [0.0, 0.0, 1.0, 1.0]}
    pixel = rpt._box_to_percent([0.0, 0.0, 1.0, 1.0], (100, 100), normalized=False)
    assert pixel is not None and pixel[2] == pytest.approx(1.0)  # 1% 像素框，不是 100%
    assert pixel[0] == pytest.approx(0.0)
    # 显式 bbox_norm_xyxy 仍按归一化坐标解析
    boxes_norm = rpt.collect_boxes({"findings": [{**finding, "bbox_norm_xyxy": [0.1, 0.2, 0.3, 0.5]}]})
    assert boxes_norm[0]["left"] == pytest.approx(10.0)


def test_pdf_rejects_image_outside_project_root(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    Image.new("RGB", (8, 8), (10, 20, 30)).save(tmp_path / "outside.png")
    root = tmp_path / "proj"
    allowed = root / "reports" / "uploads" / "ok.png"
    allowed.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), (10, 20, 30)).save(allowed)
    assert rpt.resolve_report_image({"input_path": str(tmp_path / "outside.png")}, root=root) is None
    assert rpt.resolve_report_image({"input_path": str(allowed)}, root=root) == allowed.resolve()


def test_pdf_truncation_is_disclosed(tmp_path):
    risks = [r for r in rpt.RISK_TYPE_CN if r not in ("normal",)][:10]
    findings = [{"risk_type": r, "severity": "medium", "status": "confirmed",
                 "evidence": "x", "confidence": 0.5} for r in risks]
    html = rpt.build_report_html(
        _summary_result(findings), root=tmp_path, include_image=False,
        max_findings=8, max_advice=6,
    )
    assert f"另有 {len(risks) - 8} 条有效风险" in html
    assert "类整改建议" in html


def test_pdf_failed_generation_keeps_old_pdf_and_unique_tmp(tmp_path, monkeypatch):
    html = tmp_path / "x.html"
    html.write_text("<html><body>hi</body></html>", encoding="utf-8")
    pdf = tmp_path / "out.pdf"
    pdf.write_bytes(b"%PDF-1.4 OLD GOOD PDF")
    seen = []

    def fake_run(cmd, **kwargs):
        seen.append(list(cmd))
        raise subprocess.TimeoutExpired(cmd, 1)

    monkeypatch.setattr(rpt, "find_edge", lambda *_: "fake-edge")
    monkeypatch.setattr(rpt.subprocess, "run", fake_run)
    first = rpt.generate_pdf(html, pdf, edge="x", timeout=1)
    assert first["ok"] is False and "超时" in first["error"]
    assert pdf.read_bytes() == b"%PDF-1.4 OLD GOOD PDF"
    tmp1 = [Path(a.split("=", 1)[1]) for a in seen[0] if a.startswith("--print-to-pdf=")][0]
    assert tmp1 != pdf and not tmp1.exists()
    seen.clear()
    rpt.generate_pdf(html, pdf, edge="x", timeout=1)
    tmp2 = [Path(a.split("=", 1)[1]) for a in seen[0] if a.startswith("--print-to-pdf=")][0]
    assert tmp2 != tmp1


# --------------------------------------------------------------------------- stream_ingest


def _loopback(monkeypatch):
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1")


class _Cap:
    def __init__(self, read=None):
        self.released = 0
        self._read = read
    def isOpened(self): return True
    def get(self, prop): return 30.0 if prop == 5 else 0.0
    def read(self):
        if self._read:
            return self._read()
        return False, None
    def release(self):
        self.released += 1


def test_grab_frames_mkdir_failure_releases_capture(tmp_path, monkeypatch):
    _loopback(monkeypatch)
    not_dir = tmp_path / "not_a_dir"
    not_dir.write_text("x", encoding="utf-8")
    cap = _Cap(lambda: (False, None))
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (cap, ""))
    with pytest.raises(FileExistsError):
        si.grab_frames("http://127.0.0.1:9/x.mp4", n=1, out_dir=not_dir, timeout=0.2)
    assert cap.released >= 1


def test_probe_ffprobe_ok_but_no_frame_has_actionable_error(monkeypatch):
    _loopback(monkeypatch)
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, "cv2 opening failed"))
    monkeypatch.setattr(si, "_ffprobe_media", lambda *a, **k: {
        "ok": True, "width": 640, "height": 480, "fps": 25.0, "codec": "h264"})
    result = si.probe("http://127.0.0.1:9/x.mp4", timeout=0.2, allow_ffprobe=True)
    assert result["reachable"] is True and result["frame_read"] is False
    assert result["backend"] == "ffprobe"
    assert result["error"] and "元数据可达" in result["error"]


def test_grab_frames_max_seconds_is_a_hard_deadline(monkeypatch, tmp_path):
    _loopback(monkeypatch)
    def slow_read():
        time.sleep(3.0)
        return True, object()
    cap = _Cap(slow_read)
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (cap, ""))
    started = time.perf_counter()
    with pytest.raises(si.StreamReadError):
        si.grab_frames("http://127.0.0.1:9/x.mp4", n=1, timeout=0.2,
                       max_seconds=0.2, out_dir=tmp_path / "frames")
    assert time.perf_counter() - started < 1.5


def test_probe_and_pull_once_malformed_url_do_not_raise():
    bad = "rtsp:admin:TopSecretX@cam:554/live?token=QuerySecret77"
    probe = si.probe(bad, timeout=0.2, allow_ffprobe=False)
    assert probe["reachable"] is False and probe["error_code"] == "invalid_argument"
    assert "TopSecretX" not in json.dumps(probe, ensure_ascii=False)
    pulled = si.pull_once(bad, timeout=0.2)
    assert pulled["ok"] is False and pulled["error_code"] == "invalid_argument"
    assert "TopSecretX" not in json.dumps(pulled, ensure_ascii=False)


def test_stream_default_out_dir_is_unique_within_same_second():
    assert si._default_out_dir() != si._default_out_dir()


# --------------------------------------------------------------------------- video_analyzer


def _make_video(path: Path, frames: int = 20, fps: float = 10.0):
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (64, 48))
    if not writer.isOpened():
        pytest.skip("mp4v 编码器不可用")
    for i in range(frames):
        img = np.full((48, 64, 3), 30 + i * 4, np.uint8)
        writer.write(img)
    writer.release()
    return path


class _NoRiskLLM:
    def __init__(self):
        self.calls = 0
    def analyze_image(self, prompt, image_path, task="perception"):
        self.calls += 1
        return {"predicted_risk_types": [], "prediction_status": "no",
                "confidence": 0.0, "evidence": ""}


def test_analyze_video_fps_zero_is_value_error():
    with pytest.raises(ValueError, match="fps"):
        va.analyze_video("unused.mp4", fps=0)


def test_timeline_splits_on_timestamp_gap():
    records = [
        {"index": 0, "t": 0.0, "risk_types": ["spill_or_obstruction"], "confidence": 0.5, "error": None},
        {"index": 2, "t": 2.0, "risk_types": ["spill_or_obstruction"], "confidence": 0.6, "error": None},
    ]
    events = va.build_timeline(records, step=1.0)
    assert len(events) == 2 and events[0]["count"] == 1 and events[1]["count"] == 1


def test_measured_fps_matches_displayed_wall_s(tmp_path):
    video = _make_video(tmp_path / "clip.mp4")
    result = va.analyze_video(
        video, fps=10.0, max_frames=4, workers=2, llm=_NoRiskLLM(),
        prompt="test prompt", out_dir=tmp_path / "frames",
    )
    meta = result["meta"]
    assert meta["wall_s"] > 0
    assert meta["measured_fps"] == round(meta["sampled_frames"] / meta["wall_s"], 3)
    assert meta["meets_1fps"] == (meta["measured_fps"] >= 1.0)


def test_zero_native_fps_does_not_use_frame_index_as_seconds(monkeypatch):
    class Frame:
        shape = (8, 8, 3)
    class FakeCap:
        def __init__(self, *a):
            self.i = 0
        def isOpened(self): return True
        def read(self):
            if self.i >= 3:
                return False, None
            self.i += 1
            return True, Frame()
        def get(self, prop): return 0.0
        def set(self, *a): return True
        def release(self): pass
    class FakeCv2:
        CAP_PROP_FPS = 5
        CAP_PROP_POS_MSEC = 0
        def VideoCapture(self, *a): return FakeCap()
    monkeypatch.setattr(va, "_cv2", lambda: FakeCv2())
    monkeypatch.setattr(va, "probe_video", lambda p: {
        "video": str(p), "native_fps": 0.0, "native_frames": 0,
        "width": 8, "height": 8, "duration_s": 0.0,
    })
    with pytest.raises(ValueError, match="帧率/PTS"):
        va.sample_frames("dummy.mp4", fps=1.0, max_frames=3, out_dir=None, max_side=0)


def test_default_frames_dir_is_unique_per_run(tmp_path, monkeypatch):
    video = _make_video(tmp_path / "clip.mp4")
    monkeypatch.setattr(va, "DEFAULT_FRAMES_ROOT", tmp_path / "default_frames")
    first = va.sample_frames(video, fps=10.0, max_frames=2)
    second = va.sample_frames(video, fps=10.0, max_frames=2)
    assert first["out_dir"] != second["out_dir"]
    assert Path(first["out_dir"]).is_dir() and Path(second["out_dir"]).is_dir()

"""r876 视频 ≥1 帧/秒 真分析的单元测试（全部用 fake llm，不烧钱、不联网）。

覆盖任务书要求的五件事：采样 fps、并发、时间线合并、异常容错、measured_fps 字段。
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

import video_analyzer_r876 as va


# ---------------------------------------------------------------- 测试素材
def _make_video(path: Path, *, seconds: float, fps: int = 10, size: tuple[int, int] = (96, 64)) -> Path:
    """用 OpenCV 造一段每秒画面都变的测试视频；mp4v 不可用时退 MJPG/.avi。"""
    import cv2
    import numpy as np

    path.parent.mkdir(parents=True, exist_ok=True)
    attempts = [("mp4v", ".mp4"), ("MJPG", ".avi")]
    for fourcc, suffix in attempts:
        target = path.with_suffix(suffix)
        writer = cv2.VideoWriter(str(target), cv2.VideoWriter_fourcc(*fourcc), float(fps), size)
        if not writer.isOpened():
            writer.release()
            continue
        total = int(round(seconds * fps))
        for i in range(total):
            image = np.zeros((size[1], size[0], 3), dtype=np.uint8)
            image[:, :, 0] = i * 7 % 255
            image[:, :, 1] = i * 13 % 255
            cv2.putText(image, f"{i / fps:.1f}s", (4, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
            writer.write(image)
        writer.release()
        if target.exists() and target.stat().st_size > 0:
            return target
    pytest.skip("本机 OpenCV 写不出测试视频（缺编码器）")


@pytest.fixture(scope="module")
def video_4s(tmp_path_factory) -> Path:
    return _make_video(tmp_path_factory.mktemp("vid") / "clip4s", seconds=4)


@pytest.fixture(scope="module")
def video_6s(tmp_path_factory) -> Path:
    return _make_video(tmp_path_factory.mktemp("vid") / "clip6s", seconds=6)


class FakeLLM:
    """记录调用次数的最小视觉客户端；按帧时间戳返回不同风险。"""

    def __init__(self, risk_map=None, default=None, delay: float = 0.0):
        self.risk_map = {round(float(k), 1): v for k, v in (risk_map or {}).items()}
        self.default = default if default is not None else []
        self.delay = delay
        self.calls = 0
        self.prompts: list[str] = []
        self.seen_ts: list[float] = []

    def analyze_image(self, prompt: str, image_path: Path, task: str = "perception") -> dict:
        self.calls += 1
        self.prompts.append(prompt)
        # 从文件名 f00003_t0003.00.jpg 里读回帧时间戳，验证「帧-结论」不会串行
        stem = Path(image_path).stem
        t = float(stem.split("_t")[-1])
        self.seen_ts.append(t)
        if self.delay:
            time.sleep(self.delay)
        risk_types = self.risk_map.get(round(t, 1), self.default)
        return {
            "sample_id": stem,
            "predicted_risk_types": list(risk_types),
            "prediction_status": "yes" if risk_types else "no",
            "confidence": 0.9 if risk_types else 0.1,
            "evidence": f"fake t={t}",
            "auto_decision_allowed": True,
        }


class ExplodingLLM:
    """对指定时刻抛异常，验证单帧失败不拖垮全片。"""

    def __init__(self, fail_at: float):
        self.fail_at = round(float(fail_at), 1)
        self.calls = 0

    def analyze_image(self, prompt: str, image_path: Path, task: str = "perception") -> dict:
        self.calls += 1
        t = float(Path(image_path).stem.split("_t")[-1])
        if round(t, 1) == self.fail_at:
            raise RuntimeError("模拟 429/超时")
        return {"predicted_risk_types": [], "prediction_status": "no", "confidence": 0.2}


# ---------------------------------------------------------------- 采样
def test_probe_video_reads_metadata(video_4s: Path):
    info = va.probe_video(video_4s)
    assert info["native_fps"] == pytest.approx(10.0, abs=0.2)
    assert info["duration_s"] == pytest.approx(4.0, abs=0.2)
    assert info["width"] == 96 and info["height"] == 64


def test_sample_frames_one_per_second(video_4s: Path, tmp_path: Path):
    sampled = va.sample_frames(video_4s, fps=1.0, out_dir=tmp_path / "frames")
    frames = sampled["frames"]
    assert len(frames) == 4  # 4 秒 → t=0,1,2,3
    times = [frame["t"] for frame in frames]
    assert times == sorted(times) and len(set(times)) == len(times)  # 严格递增
    for expected, frame in zip((0.0, 1.0, 2.0, 3.0), frames):
        assert frame["t"] == pytest.approx(expected, abs=0.11)  # 时间戳是实际解到的帧
        assert Path(frame["frame_path"]).exists()
        assert Path(frame["frame_path"]).stat().st_size > 0
    assert sampled["sample_fps"] == 1.0
    assert sampled["truncated"] is False
    assert sampled["sampling_wall_s"] >= 0


def test_sample_frames_can_go_above_one_per_second(video_4s: Path, tmp_path: Path):
    sampled = va.sample_frames(video_4s, fps=2.0, out_dir=tmp_path / "frames2")
    assert len(sampled["frames"]) == 8
    times = [frame["t"] for frame in sampled["frames"]]
    assert times[1] == pytest.approx(0.5, abs=0.11)
    assert times[2] == pytest.approx(1.0, abs=0.11)


def test_sample_frames_truncates_and_reports(video_6s: Path, tmp_path: Path):
    sampled = va.sample_frames(video_6s, fps=1.0, max_frames=3, out_dir=tmp_path / "frames3")
    assert len(sampled["frames"]) == 3
    assert sampled["truncated"] is True
    assert sampled["expected_frames"] == 3


def test_sample_frames_downscales_long_side(video_4s: Path, tmp_path: Path):
    sampled = va.sample_frames(video_4s, fps=1.0, max_frames=1, max_side=48, out_dir=tmp_path / "small")
    frame = sampled["frames"][0]
    assert max(frame["width"], frame["height"]) <= 48


def test_sample_frames_rejects_bad_arguments(video_4s: Path, tmp_path: Path):
    with pytest.raises(ValueError, match="fps"):
        va.sample_frames(video_4s, fps=0, out_dir=tmp_path / "x")
    with pytest.raises(ValueError, match="max_frames"):
        va.sample_frames(video_4s, max_frames=0, out_dir=tmp_path / "x")
    with pytest.raises(FileNotFoundError):
        va.sample_frames(tmp_path / "nope.mp4", out_dir=tmp_path / "x")


def test_sample_frames_rejects_broken_file(tmp_path: Path):
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(b"not a video" * 50)
    with pytest.raises((ValueError, FileNotFoundError)):
        va.sample_frames(broken, out_dir=tmp_path / "frames")


# ---------------------------------------------------------------- 并发与分析
def test_analyze_video_frame_results_are_ordered_and_labelled(video_4s: Path, tmp_path: Path):
    fake = FakeLLM(risk_map={1.0: ["spill_or_obstruction"], 2.0: ["spill_or_obstruction"]}, delay=0.01)
    result = va.analyze_video(video_4s, fps=1.0, workers=4, llm=fake, out_dir=tmp_path / "frames")

    assert [frame["index"] for frame in result["frames"]] == [0, 1, 2, 3]
    times = [frame["t"] for frame in result["frames"]]
    assert times == sorted(times)
    assert result["frames"][1]["risk_types"] == ["spill_or_obstruction"]
    assert result["frames"][0]["risk_types"] == []
    assert result["frames"][0]["status"] == "no"
    assert fake.calls == 4
    # prompt 里必须带上该帧的时间戳与 v3.1 正文，帧与帧之间不能混
    assert "t=1.00s" in fake.prompts[1]
    assert "Stage 1" in fake.prompts[0]
    # 时间线：t=1、2 两帧连续，合并成一个 2 帧事件
    assert len(result["timeline"]) == 1
    event = result["timeline"][0]
    assert event["type"] == "spill_or_obstruction"
    assert event["start_t"] == pytest.approx(1.0, abs=0.11)
    assert event["end_t"] == pytest.approx(2.0, abs=0.11)
    assert event["count"] == 2
    assert event["covered_s"] == pytest.approx(2.0, abs=0.2)


def test_analyze_video_meta_has_measured_fps(video_4s: Path, tmp_path: Path):
    result = va.analyze_video(video_4s, fps=1.0, workers=4, llm=FakeLLM(), out_dir=tmp_path / "frames")
    meta = result["meta"]
    for key in ("duration_s", "sampled_frames", "sample_fps", "wall_s", "measured_fps",
                "measured_fps_analyze", "frames_ok", "frames_failed", "meets_1fps", "workers"):
        assert key in meta
    assert meta["sampled_frames"] == 4
    assert meta["wall_s"] > 0
    # measured_fps 就是「帧数 / 墙钟秒」，不许偷偷用别的口径
    # wall_s 只保留 3 位小数，几十毫秒的墙钟上这点取整会放大到 ~1%，放宽到 2%
    assert meta["measured_fps"] == pytest.approx(4 / meta["wall_s"], rel=2e-2)
    assert isinstance(meta["meets_1fps"], bool)
    assert meta["meets_1fps"] == (meta["measured_fps"] >= 1.0)
    assert result["summary"]["frames_total"] == 4
    assert result["summary"]["frames_ok"] == 4


def test_analyze_video_runs_frames_in_parallel(video_4s: Path, tmp_path: Path):
    fake = FakeLLM(delay=0.25)
    result = va.analyze_video(video_4s, fps=1.0, workers=4, llm=fake, out_dir=tmp_path / "frames")
    # 4 帧 × 0.25s 串行至少 1.0s；4 并发应显著低于此
    assert result["meta"]["analyze_wall_s"] < 0.75, result["meta"]["analyze_wall_s"]
    assert result["meta"]["measured_fps_analyze"] > 2.0


def test_single_frame_failure_does_not_abort(video_4s: Path, tmp_path: Path):
    fake = ExplodingLLM(fail_at=1.0)
    result = va.analyze_video(video_4s, fps=1.0, workers=2, llm=fake, out_dir=tmp_path / "frames")
    assert result["summary"]["frames_failed"] == 1
    failed = [frame for frame in result["frames"] if frame["error"]]
    assert failed and failed[0]["index"] == 1
    assert "模拟 429" in failed[0]["error"]
    assert failed[0]["status"] == "error"
    # 其余帧照常出结论
    assert result["summary"]["frames_ok"] == 3


def test_timeline_split_by_failed_frame():
    records = [
        {"index": 0, "t": 0.0, "risk_types": ["spill_or_obstruction"], "confidence": 0.6, "error": None},
        {"index": 1, "t": 1.0, "risk_types": ["spill_or_obstruction"], "confidence": 0.7, "error": None},
        {"index": 2, "t": 2.0, "risk_types": [], "confidence": 0.0, "error": "timeout"},
        {"index": 3, "t": 3.0, "risk_types": ["spill_or_obstruction"], "confidence": 0.8, "error": None},
    ]
    events = va.build_timeline(records, step=1.0)
    assert len(events) == 2  # 失败帧不许把前后两段拼成一段
    assert events[0]["start_t"] == 0.0 and events[0]["end_t"] == 1.0 and events[0]["count"] == 2
    assert events[1]["start_t"] == 3.0 and events[1]["count"] == 1
    assert events[1]["max_conf"] == 0.8


def test_timeline_keeps_types_independent():
    records = [
        {"index": 0, "t": 0.0, "risk_types": ["spill_or_obstruction", "packaging_damage"], "confidence": 0.5, "error": None},
        {"index": 1, "t": 1.0, "risk_types": ["spill_or_obstruction"], "confidence": 0.6, "error": None},
        {"index": 2, "t": 2.0, "risk_types": ["packaging_damage"], "confidence": 0.7, "error": None},
    ]
    events = va.build_timeline(records, step=1.0)
    # spill 在 t=0、1 连续 → 一段；packaging 在 t=0、2 中间断了一帧 → 两段，各自独立
    kinds = [(event["type"], event["start_t"], event["end_t"], event["count"]) for event in events]
    assert kinds == [
        ("packaging_damage", 0.0, 0.0, 1),
        ("spill_or_obstruction", 0.0, 1.0, 2),
        ("packaging_damage", 2.0, 2.0, 1),
    ]


# ---------------------------------------------------------------- 归一化 / 边界
def test_normalize_keeps_core_and_quarantines_gap_and_unknown():
    payload = {
        "predicted_risk_types": ["spill_or_obstruction", "food_or_drink", "made_up_type"],
        "prediction_status": "partial",
        "confidence": 1.7,
        "evidence": "台面有湿滩",
        "review_needed": ["cleanup_in_progress"],
    }
    normalized = va.normalize_frame_payload(payload)
    assert normalized["risk_types"] == ["spill_or_obstruction"]
    assert normalized["gap_types"] == ["food_or_drink"]
    assert normalized["unknown_types"] == ["made_up_type"]
    assert normalized["status"] == "partial"
    assert normalized["confidence"] == 1.0  # 越界置信度压回 [0,1]
    assert normalized["review_needed"] == ["cleanup_in_progress"]


def test_normalize_infers_status_when_missing():
    normalized = va.normalize_frame_payload({"predicted_risk_types": ["packaging_damage"]})
    assert normalized["status"] == "partial"
    assert normalized["status_source"] == "inferred"
    assert normalized["auto_decision_allowed"] is None


def test_normalize_accepts_mock_findings_shape():
    normalized = va.normalize_frame_payload({
        "scene_description": "模拟",
        "findings": [{"risk_type": "spill_or_obstruction", "confidence": 0.4}],
        "tool_requests": [],
    })
    assert normalized["risk_types"] == ["spill_or_obstruction"]


def test_mock_llm_marks_simulated(video_4s: Path, tmp_path: Path):
    from llm import MockLLM

    result = va.analyze_video(video_4s, fps=1.0, workers=2, llm=MockLLM(), out_dir=tmp_path / "frames")
    assert result["meta"]["simulated"] is True
    assert result["summary"]["simulated"] is True
    assert all(frame["status"] == "simulated" for frame in result["frames"])
    assert result["llm"]["mode"] == "mock"  # 沿用 BaseLLM 自己的 mode，不假报 api


def test_write_result_roundtrip(video_4s: Path, tmp_path: Path):
    result = va.analyze_video(video_4s, fps=1.0, workers=2, llm=FakeLLM(), out_dir=tmp_path / "frames")
    out = va.write_result(result, tmp_path / "nested" / "result.json")
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["engine"] == "video_analyzer_r876"
    assert loaded["meta"]["sampled_frames"] == result["meta"]["sampled_frames"]
    assert out.read_text(encoding="utf-8").startswith("{")


def test_prompt_contains_v31_full_text():
    prompt = va.load_prompt()
    assert "packaging_damage guard" in prompt
    assert "perdict" not in prompt
    meta = va.prompt_meta(prompt)
    assert meta["chars"] > 3000
    assert len(meta["sha256_16"]) == 16


# ---------------------------------------------------------------- CLI
def test_cli_mock_end_to_end(video_4s: Path, tmp_path: Path):
    out = tmp_path / "cli_result.json"
    cmd = [
        sys.executable,
        str(Path(va.PROJECT_ROOT) / "scripts" / "video_analyze_r876.py"),
        "--video", str(video_4s),
        "--fps", "1",
        "--workers", "2",
        "--max-frames", "2",
        "--mock",
        "--out", str(out),
        "--frames-dir", str(tmp_path / "cli_frames"),
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True, timeout=180, cwd=str(va.PROJECT_ROOT))
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["meta"]["sampled_frames"] == 2
    assert payload["meta"]["simulated"] is True
    assert "measured_fps" in payload["meta"]
    assert "simulated" in completed.stdout


def test_sample_frames_unicode_output(video_4s: Path, tmp_path: Path):
    target = tmp_path / "工科导论项目" / "视频帧"
    sampled = va.sample_frames(video_4s, fps=1.0, out_dir=target)
    assert len(sampled["frames"]) == 4
    for frame in sampled["frames"]:
        path = Path(frame["frame_path"])
        assert path.parent == target
        assert path.read_bytes().startswith(b"\xff\xd8")

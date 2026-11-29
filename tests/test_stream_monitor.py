"""准实时监控模块（scripts/stream_monitor.py）的测试：不依赖摄像头、不依赖 API Key。

覆盖：
1. `should_analyze` 的画面去重判定（含真实 JPEG 的近重复）；
2. 目录源端到端：去重生效 + `events.jsonl` 字段 + `stream_summary.json` 字段；
3. 单帧命中只能是「瞬时观察」，连续两个不同画面才升级为「事件」；
4. `--duration` 截断取样；
5. 空目录 / 不存在的源各自的退出码与报错；
6. 没有 API Key 时自动降级并在终端说明；
7. 收尾清理：frames/ 只留最后 1 帧、analysis/ 只留最后 1 份报告。

所有用例都把 `SAFETY_TOOL_LOG` 指到 tmp，避免往仓库的 reports/tool_calls.jsonl 里写东西。
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "stream_monitor.py"
SRC = ROOT / "src"
if str(SRC) not in sys.path:  # 单独跑本文件时也要能 import pipeline
    sys.path.insert(0, str(SRC))

pytest.importorskip("PIL")
from PIL import Image, ImageDraw  # noqa: E402


def _load_monitor():
    """按文件路径加载脚本模块（scripts/ 不是包），避免污染 sys.path。"""
    spec = importlib.util.spec_from_file_location("stream_monitor_under_test", SCRIPT)
    assert spec and spec.loader, "无法加载 scripts/stream_monitor.py"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


stream = _load_monitor()


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    """双保险：conftest 已重定向日志，这里再显式指一次；并保证任何用例都不会真的打 API。"""
    monkeypatch.setenv("SAFETY_TOOL_LOG", str(tmp_path / "tool_calls.jsonl"))
    monkeypatch.delenv("SAFETY_LLM_API_KEY", raising=False)


def _frame(path: Path, bg, block=None, quality: int = 90) -> Path:
    """造一张 96×96 的 JPEG 帧；block 是白色矩形，用来让不同帧的签名明显不同。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (96, 96), bg)
    if block is not None:
        ImageDraw.Draw(img).rectangle(block, outline=(250, 250, 250), width=3)
    img.save(path, "JPEG", quality=quality)
    return path


def _run(argv):
    """CLI 入口直接在进程内调用：既能拿到退出码，也不用再起一个解释器。"""
    return stream.main([str(item) for item in argv])


# ------------------------------------------------------------------ 纯函数

def test_event_requires_two_distinct_pictures():
    """帧数 ≠ 画面数：一个画面里的重复帧再多，也只是「瞬时观察」。"""
    assert stream.event_status(0) == "transient"
    assert stream.event_status(1) == "transient"
    assert stream.event_status(stream.MIN_EVENT_SCENES) == "event"


def test_should_analyze_compares_with_last_analyzed_picture(tmp_path):
    first = _frame(tmp_path / "a.jpg", (200, 60, 60), (10, 10, 70, 80))
    # 同一画面重新编码：字节不同，但平均绝对差远小于阈值
    near = _frame(tmp_path / "b.jpg", (200, 60, 60), (10, 10, 70, 80), quality=78)
    other = _frame(tmp_path / "c.jpg", (60, 120, 200), (40, 20, 80, 70))

    sig_first = stream._frame_signature(first)
    assert stream.should_analyze(None, sig_first) is True, "第一帧必须分析"
    assert stream.should_analyze(sig_first, sig_first) is False, "同一画面应跳过"
    assert stream.should_analyze(sig_first, stream._frame_signature(near)) is False
    assert stream.should_analyze(sig_first, stream._frame_signature(other)) is True
    assert stream.should_analyze(sig_first, None) is True, "算不出签名时也不能静默丢帧"


def test_prune_keeps_only_latest(tmp_path):
    frames = tmp_path / "frames"
    frames.mkdir()
    for index in (1, 2, 3):
        (frames / f"{index:04d}_x.jpg").write_bytes(b"x")
    assert stream.prune_to_latest(frames, keep=1) == 2
    assert [p.name for p in frames.iterdir()] == ["0003_x.jpg"]

    reports = tmp_path / "analysis"
    reports.mkdir()
    for index in (1, 2):
        (reports / f"{index:04d}").mkdir()
        (reports / f"{index:04d}" / "r.json").write_text("{}", encoding="utf-8")
    assert stream.prune_to_latest(reports, keep=1) == 1
    assert [p.name for p in reports.iterdir()] == ["0002"]


# ------------------------------------------------------------------ 目录源端到端

def test_directory_source_dedupes_and_writes_artifacts(tmp_path):
    """两张几乎相同 + 一张明显不同：只分析 2 帧，但仍能成立一个事件。"""
    frames = tmp_path / "src_frames"
    _frame(frames / "01_ppe_missing.jpg", (196, 64, 58), (20, 20, 60, 80))
    _frame(frames / "02_ppe_missing.jpg", (196, 64, 58), (20, 20, 60, 80), quality=78)
    _frame(frames / "03_ppe_missing.jpg", (58, 116, 196), (40, 15, 75, 75))
    out = tmp_path / "out"

    assert _run(["--source", frames, "--interval", "1.0", "--duration", "10",
                 "--out", out, "--mock", "--scenario", "chemistry_lab"]) == 0

    summary = json.loads((out / "stream_summary.json").read_text(encoding="utf-8"))
    for key in stream.SUMMARY_FIELDS:
        assert key in summary, f"stream_summary.json 缺少字段 {key}"
    assert summary["frames_taken"] == 3
    assert summary["frames_analyzed"] == 2
    assert summary["frames_analyzed"] < summary["frames_taken"], "近似重复的画面必须被去重"
    assert summary["skipped_identical"] == 1
    assert summary["mode"] == "mock"
    assert summary["event_count"] == 1
    assert summary["model_calls"] > 0, "复用同一个 pipeline，调用数应是累计值而不是每帧归零"

    lines = (out / "events.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1, "一个事件只写一行"
    event = json.loads(lines[0])
    for key in stream.EVENT_FIELDS:
        assert key in event, f"events.jsonl 缺少字段 {key}"
    assert event["risk_type"] == "ppe_missing"
    assert event["status"] == "event"
    assert event["frames"] == 2 and event["distinct_scenes"] == 2
    assert 0.0 <= event["first_seen_s"] <= event["last_seen_s"]

    # 结束时只留最后 1 帧 / 最后 1 份逐帧报告，避免目录随运行时长膨胀
    kept = [p for p in (out / "frames").iterdir() if p.is_file()]
    assert len(kept) == 1 and kept[0].name.startswith("0003")
    assert [p.name for p in (out / "analysis").iterdir()] == ["0003"]


def test_single_frame_hit_is_transient_not_event(tmp_path, capsys):
    frames = tmp_path / "src_frames"
    _frame(frames / "01_ppe_missing.jpg", (200, 70, 60), (10, 10, 60, 80))
    _frame(frames / "02_plain.jpg", (60, 120, 200), (40, 20, 80, 70))
    out = tmp_path / "out"

    assert _run(["--source", frames, "--interval", "1.0", "--duration", "10",
                 "--out", out, "--mock"]) == 0

    summary = json.loads((out / "stream_summary.json").read_text(encoding="utf-8"))
    assert summary["frames_analyzed"] == 2
    assert summary["event_count"] == 0, "只在一个画面里出现的风险不能升级为事件"
    assert (out / "events.jsonl").read_text(encoding="utf-8").strip() == ""
    assert summary["transient_observations"] == 1
    assert summary["transients"][0]["risk_type"] == "ppe_missing"
    assert summary["transients"][0]["distinct_scenes"] == 1
    assert "瞬时观察" in capsys.readouterr().out


def test_consecutive_hits_promote_to_event(tmp_path, capsys):
    frames = tmp_path / "src_frames"
    _frame(frames / "01_ppe_missing.jpg", (200, 70, 60), (10, 10, 60, 80))
    _frame(frames / "02_ppe_missing.jpg", (58, 116, 196), (45, 20, 85, 75))
    out = tmp_path / "out"

    assert _run(["--source", frames, "--interval", "1.0", "--duration", "10",
                 "--out", out, "--mock"]) == 0

    event = json.loads((out / "events.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert event["status"] == "event" and event["event_id"] == "event_0001"
    assert event["first_seen_s"] == 0.0 and event["last_seen_s"] == 1.0
    assert event["frames"] == 2 and event["distinct_scenes"] == 2

    text = capsys.readouterr().out
    assert "[瞬时观察]" in text, "第一帧应当先记为瞬时观察"
    assert "[事件 event_0001]" in text, "第二个不同画面命中后升级为事件"
    assert text.index("[瞬时观察]") < text.index("[事件 event_0001]")


def test_duration_truncates_sampling(tmp_path):
    frames = tmp_path / "src_frames"
    for index, color in enumerate([(200, 60, 60), (60, 120, 200), (60, 180, 90),
                                   (150, 70, 180), (214, 186, 60)], start=1):
        _frame(frames / f"{index:02d}_plain.jpg", color, (10 * index, 10, 70, 80))
    out = tmp_path / "out"

    assert _run(["--source", frames, "--interval", "1.0", "--duration", "2.5",
                 "--out", out, "--mock"]) == 0

    summary = json.loads((out / "stream_summary.json").read_text(encoding="utf-8"))
    assert summary["frames_taken"] == 3, "t=0/1/2 秒各一帧，t=3 秒被 --duration 截断"
    assert summary["frames_analyzed"] == 3
    assert summary["elapsed_s"] < 30, "目录源不应真的等 2.5 秒才结束"


# ------------------------------------------------------------------ 源不可用

def test_empty_directory_exits_3(tmp_path, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    out = tmp_path / "out"

    assert _run(["--source", empty, "--out", out, "--mock"]) == 3
    assert stream.EXIT_EMPTY_DIR == 3
    assert "没有可用图片帧" in capsys.readouterr().out
    assert not (out / "stream_summary.json").exists(), "源不可用时不该留下半成品产物"


def test_missing_source_exits_2(tmp_path, capsys):
    out = tmp_path / "out"

    assert _run(["--source", tmp_path / "nope.mp4", "--out", out, "--mock"]) == 2
    assert stream.EXIT_BAD_SOURCE == 2
    assert "不存在" in capsys.readouterr().out
    assert not out.exists()


# ------------------------------------------------------------------ 降级

def test_missing_api_key_degrades_to_mock_with_notice(tmp_path, capsys):
    frames = tmp_path / "src_frames"
    _frame(frames / "01_plain.jpg", (90, 90, 90), (10, 10, 60, 60))
    out = tmp_path / "out"

    # 不给 --mock，也不给 SAFETY_LLM_API_KEY（autouse fixture 已删除）
    assert _run(["--source", frames, "--interval", "1.0", "--duration", "5",
                 "--out", out]) == 0

    summary = json.loads((out / "stream_summary.json").read_text(encoding="utf-8"))
    assert summary["mode"] == "mock"
    assert "SAFETY_LLM_API_KEY" in summary["degraded_reason"]
    text = capsys.readouterr().out
    assert "自动降级" in text, "降级必须在终端明确说明，不能静默"
    assert "--mock" in text

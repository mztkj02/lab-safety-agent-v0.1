"""r896 audit fixes: RT-01 / RT-02 / RT-03 / ST-01 failing-first regression tests.

RT-01  ReorderBuffer 缺口超时要能给「下一帧本身缺席」补 skip 占位并推进前缀
RT-02  build_dispatcher_analyze_fn 对缺 schema / 错类型的 payload fail-closed
RT-03  JobRuntime/AdaptivePool 有在飞超时；stop() 能在有限时间内结束在飞等待
ST-01  StreamingAnalyzer 慢任务超时后归还 slow_pending 槽；close() 不被挂死慢任务无限拖住

全部 fake、零网络。只测调度/统计语义，不测准确率。
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

import job_runtime_r882 as jr
import streaming


# ------------------------------------------------------------------ helpers
def _job(i: int = 0) -> jr.FrameJob:
    return jr.FrameJob(
        job_id=f"fix-{i}", camera_id="cam-fix", frame_no=i, t_seconds=float(i),
        image_path=f"mock://fix/{i}.jpg",
    )


def _result(i: int, **kw) -> jr.FrameResult:
    return jr.FrameResult(frame_no=i, t_seconds=float(i), **kw)


class _FakeClock:
    def __init__(self, now: float = 0.0) -> None:
        self.now = float(now)

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> float:
        self.now += float(seconds)
        return self.now


# ================================================================== RT-01
def test_r896_rt01_missing_next_frame_times_out_and_advances_with_placeholder():
    clock = _FakeClock(0.0)
    buf = jr.ReorderBuffer(start_frame_no=1, window=8, stale_after_s=5.0, clock=clock)
    assert buf.push(_result(2)) == []          # 1 缺席，2 先到
    clock.advance(4.9)
    assert buf.tick() == []                    # 未到时限
    clock.advance(0.2)
    emitted = buf.tick()
    assert [r.frame_no for r in emitted] == [1, 2]
    assert emitted[0].skipped is True and emitted[0].ok is False
    assert emitted[0].skip_reason == "stale_timeout"
    assert emitted[1].skipped is True and emitted[1].skip_reason == "stale_timeout"
    stats = buf.stats()
    assert stats["next_frame_no"] == 3
    assert stats["pending"] == 0
    assert stats["stale_skips"] == 2           # 1 是缺口占位，2 是超时 pending
    assert stats["dropped"] == 2
    # 迟到真值不覆盖占位
    assert buf.push(_result(1)) == []
    assert buf.stats()["duplicates"] == 1


def test_r896_rt01_gap_timeout_does_not_wait_for_window_or_flush():
    clock = _FakeClock(0.0)
    buf = jr.ReorderBuffer(start_frame_no=0, window=64, stale_after_s=5.0, clock=clock)
    assert buf.push(_result(1)) == []
    clock.advance(5.1)
    emitted = buf.tick()
    assert [r.frame_no for r in emitted] == [0, 1]
    assert emitted[0].skipped is True and emitted[0].skip_reason == "stale_timeout"
    assert buf.stats()["gap_skips"] == 0       # 不是 window 强跳/flush 缺口
    assert buf.stats()["next_frame_no"] == 2


# ================================================================== RT-02
class _StaticDispatcher:
    def __init__(self, *, data=None, text="", ok=True):
        self.data = data
        self.text = text
        self.ok = ok

    def dispatch_vision(self, task, image, prompt, *, max_tokens=None, expect_json=False):
        return {
            "ok": self.ok, "data": self.data, "text": self.text,
            "model_used": "fake", "fallback_used": False, "latency_s": 0.01,
        }


def _analyze_once(dispatcher):
    analyze = jr.build_dispatcher_analyze_fn(dispatcher, "prompt")
    return analyze(_job(0))


@pytest.mark.parametrize("payload", [{}, {"foo": 1}, {"answer": "looks fine"}])
def test_r896_rt02_missing_schema_fails_closed(payload):
    result = _analyze_once(_StaticDispatcher(data=payload))
    assert result.ok is False
    assert result.status == "invalid_response"
    assert "schema" in (result.error or "")
    assert result.risk_types == ()


def test_r896_rt02_string_risk_types_is_normalized_not_split():
    result = _analyze_once(_StaticDispatcher(data={"risk_types": "spill_or_obstruction"}))
    assert result.ok is True
    assert result.risk_types == ("spill_or_obstruction",)
    assert result.status == "yes"


def test_r896_rt02_rejects_bad_types_and_conflicting_verdict():
    bad = _analyze_once(_StaticDispatcher(data={"risk_types": 123, "status": "yes"}))
    assert bad.ok is False and bad.status == "invalid_response"
    conflict = _analyze_once(_StaticDispatcher(data={"risk_types": ["spill"], "status": "no"}))
    assert conflict.ok is False and conflict.status == "invalid_response"
    # status-only "no" 是合法的最小无风险 payload
    minimal = _analyze_once(_StaticDispatcher(data={"status": "no"}))
    assert minimal.ok is True and minimal.status == "no" and minimal.risk_types == ()


# ================================================================== RT-03
def test_r896_rt03_job_timeout_frees_worker_and_marks_frame_failed():
    def analyze(job):
        time.sleep(0.8)
        return jr.FrameResult(frame_no=job.frame_no)

    started = time.monotonic()
    res = jr.run_stream_jobs(
        [_job(0)], analyze, workers=1, cap=1, scale_interval_s=10.0, max_retries=0,
        job_timeout_s=0.05,
    )
    elapsed = time.monotonic() - started
    assert elapsed < 0.5, f"job_timeout_s=0.05 仍等了 {elapsed:.2f}s"
    frame = res["frames"][0]
    assert frame["ok"] is False and frame["status"] == "timeout"
    assert "timeout" in (frame["error"] or "").lower()
    assert res["summary"]["failed"] == 1
    assert res["summary"]["timeouts"] == 1
    assert res["pool"]["in_flight"] == 0
    assert res["pool"]["timeouts"] == 1
    assert res["completed"] is True


def test_r896_rt03_stop_does_not_wait_for_hung_inflight_job():
    entered = threading.Event()
    release = threading.Event()

    def analyze(job):
        entered.set()
        release.wait(30)
        return jr.FrameResult(frame_no=job.frame_no)

    runtime = jr.JobRuntime(
        analyze, workers=1, cap=1, scale_interval_s=10.0, max_retries=0,
        job_timeout_s=60.0, job_id="rt03-stop",
    )
    holder: list[dict] = []
    runner = threading.Thread(target=lambda: holder.append(runtime.run([_job(0)])), daemon=True)
    runner.start()
    try:
        assert entered.wait(1.0)
        stopper = threading.Thread(target=runtime.stop, daemon=True)
        t0 = time.monotonic()
        stopper.start()
        stopper.join(0.4)
        stop_elapsed = time.monotonic() - t0
        assert not stopper.is_alive(), "stop() 仍阻塞在挂死的在飞任务上"
        assert stop_elapsed < 0.4
        runner.join(1.5)
        assert not runner.is_alive(), "run() 在 stop 后仍阻塞"
        res = holder[0]
        assert res["stopped"] is True
        assert res["pool"]["in_flight"] == 0
        assert res["pool"]["cancelled"] >= 1
        assert res["summary"]["failed"] == 1
    finally:
        release.set()
        runner.join(2.0)


# ================================================================== ST-01
def _sframe(index: int) -> streaming.StreamFrame:
    return streaming.StreamFrame(index, object(), float(index), datetime.now(timezone.utc))


def test_r896_st01_slow_task_timeout_releases_pending_slot_and_recovers():
    release = threading.Event()

    def vlm(image, context):
        release.wait(30)
        return {"findings": []}

    analyzer = streaming.StreamingAnalyzer(
        None, vlm=vlm,
        config={
            "slow_path": {"tasks": ["vlm"], "max_workers": 1, "max_pending": 1,
                          "cooldown_seconds": 0.0, "task_timeout_seconds": 0.05},
            "keyframes": {"interval_seconds": 0.0},
        },
    )
    try:
        first = analyzer.process_frame(_sframe(0))
        assert first.slow_scheduled == ["vlm"]
        deadline = time.monotonic() + 0.8
        while time.monotonic() < deadline and analyzer.stats()["counters"].get("slow_timeouts", 0) < 1:
            time.sleep(0.01)
        stats = analyzer.stats()
        assert stats["counters"].get("slow_timeouts") == 1, "慢任务挂死不超时"
        assert stats["workers"]["slow_pending"] == 0, "超时后槽未归还"
        assert "timeout" in stats["degradations"].get("vlm", "")
        # 槽已归还：下一关键帧应重新可调度，而不是 forever slow_rejected
        second = analyzer.process_frame(_sframe(1))
        assert second.slow_scheduled == ["vlm"]
    finally:
        release.set()
        analyzer.close()


def test_r896_st01_close_aborts_hung_slow_task_quickly():
    release = threading.Event()
    entered = threading.Event()

    def vlm(image, context):
        entered.set()
        release.wait(30)
        return {"findings": []}

    analyzer = streaming.StreamingAnalyzer(
        None, vlm=vlm,
        config={"slow_path": {"tasks": ["vlm"], "max_workers": 1, "max_pending": 1,
                               "cooldown_seconds": 0.0, "task_timeout_seconds": 30.0}},
    )
    closer = None
    try:
        analyzer.process_frame(_sframe(0))
        assert entered.wait(1.0)
        closer = threading.Thread(target=analyzer.close, daemon=True)
        closer.start()
        closer.join(0.6)
        assert not closer.is_alive(), "close() 被挂死的慢任务无限拖住"
    finally:
        release.set()
        if closer is not None:
            closer.join(2.0)

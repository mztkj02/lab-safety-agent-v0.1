"""r882 调度运行层单测：乱序重排 + 自适应并发 + 进度/滞后 + stop/预算，全部 fake，不联网。

覆盖任务书要求：
- ReorderBuffer：3,1,2 → 1,2,3；重复先到为准；缺口/超时 skip 不阻塞；窗口强制前进；flush；
- workers_from_bench：p95=9.9/1fps → 15；p95=1 → 2；cap 夹取；
- AdaptivePolicy / AdaptivePool：滞后持续涨 → 加；空闲 → 减（≥1）；cap；
- JobRuntime：progress() 字段与 lag/eta 口径；on_progress；retries/failed；max_frames；
  max_cost_usd；stop() 中断；乱序完成仍按序发射；
- run_stream_jobs：list / iterator reader；dict 返回值归一化；dispatcher 适配器；demo 冒烟。
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

import job_runtime_r882 as jr


# ---------------------------------------------------------------- helpers
def job(i: int, t: float | None = None, **kw) -> jr.FrameJob:
    return jr.FrameJob(
        job_id=f"cam-{i}",
        camera_id=kw.pop("camera_id", "cam-0"),
        frame_no=i,
        t_seconds=float(i if t is None else t),
        image_path=kw.pop("image_path", f"mock://{i}.jpg"),
        **kw,
    )


def result(i: int, risk=None, **kw) -> jr.FrameResult:
    return jr.FrameResult(
        frame_no=i,
        ok=kw.pop("ok", True),
        risk_types=tuple(risk or ()),
        t_seconds=kw.pop("t_seconds", float(i)),
        **kw,
    )


class FakeClock:
    def __init__(self, now: float = 0.0) -> None:
        self.now = float(now)

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> float:
        self.now += float(seconds)
        return self.now


# ================================================================ ReorderBuffer
def test_reorder_emits_contiguous_prefix_in_order_3_1_2():
    buf = jr.ReorderBuffer(start_frame_no=1, window=8, stale_after_s=None)
    emitted: list[jr.FrameResult] = []
    emitted += buf.push(result(3, ["c"]))  # 等 1/2，先不发
    emitted += buf.push(result(1, ["a"]))  # 1 到了，但 2 没到 → 只发 1
    assert [r.frame_no for r in emitted] == [1]
    emitted += buf.push(result(2, ["b"]))  # 2 到了 → 连着 3 一起发
    assert [r.frame_no for r in emitted] == [1, 2, 3]
    assert [r.risk_types for r in emitted] == [("a",), ("b",), ("c",)]
    stats = buf.stats()
    assert stats["emitted"] == 3
    assert stats["pending"] == 0
    assert stats["dropped"] == 0


def test_reorder_duplicate_first_wins_and_late_old_is_dropped():
    buf = jr.ReorderBuffer(start_frame_no=1, window=8, stale_after_s=None)
    emitted: list[jr.FrameResult] = []
    emitted += buf.push(result(1, ["first"]))
    assert [r.frame_no for r in emitted] == [1]
    # 重复 1（已发射）→ 丢弃，先到为准
    assert buf.push(result(1, ["second"])) == []
    # 还在 pending 的重复 2 → 丢弃，先到为准
    assert buf.push(result(3, ["three"])) == []
    assert buf.push(result(3, ["three-dup"])) == []
    emitted += buf.push(result(2, ["two"]))  # 2 到了 → 2,3 一起发
    emitted += buf.push(result(4, ["four"]))
    assert [r.frame_no for r in emitted] == [1, 2, 3, 4]
    assert [r.risk_types for r in emitted] == [("first",), ("two",), ("three",), ("four",)]
    stats = buf.stats()
    assert stats["emitted"] == 4
    assert stats["duplicates"] == 2
    assert stats["dropped"] == 2
    assert stats["pending"] == 0


def test_reorder_explicit_skip_fills_gap_without_blocking():
    buf = jr.ReorderBuffer(start_frame_no=1, window=8, stale_after_s=None)
    assert buf.push(result(3, ["c"])) == []
    assert buf.skip(2, reason="upstream_lost") == []  # 1 还没到，继续等
    assert buf.next_frame_no == 1
    emitted = buf.push(result(1, ["a"]))
    assert [r.frame_no for r in emitted] == [1, 2, 3]
    assert emitted[1].skipped is True and emitted[1].ok is False
    assert emitted[1].skip_reason == "upstream_lost"
    stats = buf.stats()
    assert stats["emitted"] == 2
    assert stats["emitted_skips"] == 1
    assert stats["pending"] == 0
    assert stats["dropped"] == 0


def test_reorder_stale_timeout_fills_missing_next_and_marks_pending_skip():
    clock = FakeClock(0.0)
    buf = jr.ReorderBuffer(start_frame_no=1, window=8, stale_after_s=5.0, clock=clock)
    assert buf.push(result(2, ["b"])) == []
    clock.advance(4.9)
    assert buf.tick() == []  # 还没超时
    clock.advance(0.2)
    # r896 RT-01：2 超时的同时，缺席的 1 也补 stale_timeout 占位并推进前缀
    emitted = buf.tick()
    assert [r.frame_no for r in emitted] == [1, 2]
    assert emitted[0].skipped is True and emitted[0].skip_reason == "stale_timeout"
    assert emitted[0].t_seconds is None
    assert emitted[1].skipped is True and emitted[1].skip_reason == "stale_timeout"
    stats = buf.stats()
    assert stats["emitted"] == 0
    assert stats["emitted_skips"] == 2
    assert stats["stale_skips"] == 2
    assert stats["dropped"] == 2
    assert stats["pending"] == 0
    assert stats["next_frame_no"] == 3
    # 迟到真值不覆盖已经发射的占位
    assert buf.push(result(1, ["a"])) == []
    stats = buf.stats()
    assert stats["duplicates"] == 1 and stats["dropped"] == 3


def test_reorder_window_overflow_forces_advance_and_counts_drops():
    buf = jr.ReorderBuffer(start_frame_no=0, window=2, stale_after_s=None)
    assert buf.push(result(5, ["f"])) == []
    assert buf.push(result(6, ["g"])) == []
    # pending=2 未超窗；再来 7 → 3>2，强制跳到最小 pending=5，缺口 0..4 记 drop
    emitted = buf.push(result(7, ["h"]))
    assert [r.frame_no for r in emitted] == [5, 6, 7]
    stats = buf.stats()
    assert stats["gap_skips"] == 5
    assert stats["dropped"] == 5
    assert stats["pending"] == 0
    assert stats["next_frame_no"] == 8
    # 迟到的 3 已过时 → 记 duplicate/dropped，不再发射
    assert buf.push(result(3, ["late"])) == []
    assert buf.stats()["duplicates"] == 1
    assert buf.stats()["dropped"] == 6


def test_reorder_flush_emits_remaining_with_gap_markers():
    buf = jr.ReorderBuffer(start_frame_no=1, window=8, stale_after_s=None)
    assert buf.push(result(3, ["c"])) == []
    assert buf.push(result(4, ["d"])) == []
    flushed = buf.flush()
    assert [r.frame_no for r in flushed] == [1, 2, 3, 4]
    assert [r.skipped for r in flushed] == [True, True, False, False]
    assert flushed[0].skip_reason == "missing_at_flush"
    assert flushed[2].risk_types == ("c",)
    stats = buf.stats()
    assert stats["emitted"] == 2
    assert stats["emitted_skips"] == 2
    assert stats["gap_skips"] == 2
    assert stats["pending"] == 0
    assert buf.flush() == []  # 幂等


def test_reorder_stats_contains_required_keys():
    buf = jr.ReorderBuffer(start_frame_no=0)
    stats = buf.stats()
    for key in ("emitted", "pending", "dropped"):
        assert key in stats
    assert stats["emitted"] == 0 and stats["pending"] == 0 and stats["dropped"] == 0


# ================================================================ workers_from_bench
def test_workers_from_bench_r876_measured_values():
    # p95=9.9s、1 FPS、safety=1.5 → ceil(14.85)=15（cap 16 不触发）
    assert jr.workers_from_bench(9.9, target_fps=1.0, safety=1.5, cap=16) == 15
    # p95=1s → ceil(1.5)=2
    assert jr.workers_from_bench(1.0, target_fps=1.0, safety=1.5, cap=16) == 2
    # 小延迟也至少 1 个 worker
    assert jr.workers_from_bench(0.01, target_fps=1.0, safety=1.5, cap=16) == 1
    # cap 生效
    assert jr.workers_from_bench(9.9, target_fps=1.0, safety=1.5, cap=12) == 12
    assert jr.workers_from_bench(100.0, target_fps=1.0, safety=1.5, cap=16) == 16
    # 高目标帧率线性放大：0.9*2*1.5=2.7 → 3
    assert jr.workers_from_bench(0.9, target_fps=2.0, safety=1.5, cap=16) == 3
    # safety=1 时正好 ceil(p95*target_fps)
    assert jr.workers_from_bench(2.1, target_fps=1.0, safety=1.0, cap=16) == 3


def test_workers_from_bench_rejects_bad_inputs():
    with pytest.raises(ValueError):
        jr.workers_from_bench(0.0)
    with pytest.raises(ValueError):
        jr.workers_from_bench(-1.0)
    with pytest.raises(ValueError):
        jr.workers_from_bench(float("nan"))
    with pytest.raises(ValueError):
        jr.workers_from_bench(1.0, target_fps=0.0)
    with pytest.raises(ValueError):
        jr.workers_from_bench(1.0, safety=0.5)
    with pytest.raises(ValueError):
        jr.workers_from_bench(1.0, cap=0)


# ================================================================ AdaptivePolicy
def test_policy_increases_when_lag_keeps_rising():
    policy = jr.AdaptivePolicy(min_workers=2, cap=8, scale_interval_s=5.0)
    # 队列不满（1 < 2×workers）→ 第一次只建立 lag 基线
    first = policy.observe(now=0.0, queue_len=1, in_flight=2, workers=2, lag_s=0.4)
    assert first["action"] == "hold"  # 建立基线
    second = policy.observe(now=5.0, queue_len=1, in_flight=2, workers=2, lag_s=1.0)
    assert second["action"] == "increase"
    assert second["target_workers"] == 3
    third = policy.observe(now=10.0, queue_len=1, in_flight=3, workers=3, lag_s=2.2)
    assert third["action"] == "increase"
    assert third["target_workers"] == 4
    assert "lag_rising" in third["reason"]


def test_policy_respects_interval_between_scales():
    policy = jr.AdaptivePolicy(min_workers=2, cap=8, scale_interval_s=5.0)
    policy.observe(now=0.0, queue_len=10, in_flight=2, workers=2, lag_s=0.4)
    early = policy.observe(now=1.0, queue_len=10, in_flight=2, workers=2, lag_s=3.0)
    assert early["action"] == "hold" and early["reason"] == "interval"
    at_tick = policy.observe(now=5.0, queue_len=10, in_flight=2, workers=2, lag_s=3.0)
    assert at_tick["action"] == "increase"


def test_policy_backlog_and_latency_shortfall_trigger_increase():
    # 没有 lag 数据，仅积压 ≥ 2×workers 也该加
    policy = jr.AdaptivePolicy(min_workers=1, cap=8, scale_interval_s=5.0)
    d = policy.observe(now=0.0, queue_len=8, in_flight=2, workers=2, lag_s=None)
    assert d["action"] == "increase" and "backlog" in d["reason"]

    # 实测延迟 EMA 算出的 desired(15) > workers(4) 且仍有积压 → 加
    policy2 = jr.AdaptivePolicy(min_workers=1, cap=16, target_fps=1.0, safety=1.5, scale_interval_s=5.0)
    d2 = policy2.observe(now=0.0, queue_len=1, in_flight=4, workers=4, lag_s=0.0, latency_s=9.9)
    assert d2["action"] == "increase"
    assert d2["desired_workers"] == 15
    assert "latency_short" in d2["reason"]


def test_policy_does_not_increase_when_steady_or_at_cap():
    policy = jr.AdaptivePolicy(min_workers=2, cap=4, scale_interval_s=5.0)
    d = policy.observe(now=0.0, queue_len=8, in_flight=4, workers=4, lag_s=0.2)
    assert d["action"] == "hold" and d["reason"] == "cap"

    steady = jr.AdaptivePolicy(min_workers=1, cap=8, scale_interval_s=5.0)
    steady.observe(now=0.0, queue_len=1, in_flight=2, workers=2, lag_s=1.0)
    d = steady.observe(now=5.0, queue_len=1, in_flight=2, workers=2, lag_s=1.05)
    assert d["action"] == "hold" and d["reason"] == "steady"


def test_policy_decreases_after_sustained_idle_and_never_below_one():
    policy = jr.AdaptivePolicy(min_workers=1, cap=8, scale_interval_s=5.0, idle_rounds=2)
    d = policy.observe(now=0.0, queue_len=0, in_flight=0, workers=4)
    assert d["action"] == "hold"  # 第 1 轮 idle
    d = policy.observe(now=5.0, queue_len=0, in_flight=0, workers=4)
    assert d["action"] == "decrease" and d["target_workers"] == 3
    # 忙起来会清零 idle 计数
    policy.observe(now=10.0, queue_len=2, in_flight=2, workers=3, lag_s=0.1)
    assert policy._idle_streak == 0
    d = policy.observe(now=15.0, queue_len=0, in_flight=0, workers=3)
    assert d["action"] == "hold"
    d = policy.observe(now=20.0, queue_len=0, in_flight=0, workers=3)
    assert d["action"] == "decrease" and d["target_workers"] == 2

    # 一路降到 1 后不再减
    floor = jr.AdaptivePolicy(min_workers=1, cap=8, scale_interval_s=1.0, idle_rounds=1)
    workers = 3
    now = 0.0
    for _ in range(10):
        d = floor.observe(now=now, queue_len=0, in_flight=0, workers=workers)
        if d["action"] == "decrease":
            workers = d["target_workers"]
        now += 1.0
    assert workers == 1


# ================================================================ AdaptivePool
def test_pool_runs_all_jobs_and_collects_results():
    collected: list[jr.FrameResult] = []
    lock = threading.Lock()

    def on_result(res: jr.FrameResult) -> None:
        with lock:
            collected.append(res)

    pool = jr.AdaptivePool(
        lambda j: jr.FrameResult(frame_no=j.frame_no, risk_types=("x",) if j.frame_no % 2 else ()),
        workers=2,
        cap=3,
        scale_interval_s=10.0,
        on_result=on_result,
    )
    pool.start()
    for i in range(12):
        assert pool.submit(job(i)) is True
    assert pool.drain(timeout=5.0) is True
    pool.close(drain=True)
    assert sorted(r.frame_no for r in collected) == list(range(12))
    stats = pool.stats()
    assert stats["completed"] == 12
    assert stats["queue"] == 0 and stats["in_flight"] == 0
    assert stats["dropped"] == 0
    assert stats["workers"] == pool.workers <= 3
    assert stats["latency"]["count"] == 12
    assert stats["latency"]["p95_s"] is not None


def test_pool_grows_under_sustained_backlog():
    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep(0.03)
        return jr.FrameResult(frame_no=j.frame_no)

    pool = jr.AdaptivePool(analyze, workers=2, min_workers=1, cap=6, scale_interval_s=0.02)
    pool.start()
    for i in range(36):
        pool.submit(job(i))
    assert pool.drain(timeout=15.0) is True
    peak = pool.stats()["workers_peak"]
    pool.close(drain=True)
    assert peak >= 4, f"积压 36 帧 / 0.03s 延迟下并发应涨到 ≥4，实际 {peak}"
    assert peak <= 6
    assert any(d["action"] == "increase" for d in pool.decisions)


def test_pool_shrinks_when_idle():
    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep(0.005)
        return jr.FrameResult(frame_no=j.frame_no)

    pool = jr.AdaptivePool(
        analyze, workers=6, min_workers=1, cap=8, scale_interval_s=0.02
    )
    pool.start()
    pool.submit(job(0))
    assert pool.drain(timeout=5.0) is True
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline and pool.workers > 1:
        time.sleep(0.01)
    workers_after_idle = pool.workers
    decisions = list(pool.decisions)
    pool.close(drain=True)
    assert workers_after_idle < 6, f"空闲后并发应下降，实际 {workers_after_idle}"
    assert workers_after_idle >= 1
    assert any(d["action"] == "decrease" for d in decisions)


def test_pool_retries_failed_job_then_counts_failures():
    attempts: dict[int, int] = {}

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        attempts[j.frame_no] = attempts.get(j.frame_no, 0) + 1
        if j.frame_no == 0:
            raise RuntimeError("boom")  # 永远失败 → 重试一次后记 failed
        if j.frame_no == 1 and attempts[j.frame_no] == 1:
            raise TimeoutError("first try timeout")  # 第二次成功
        return jr.FrameResult(frame_no=j.frame_no, risk_types=("flammable_near_heat",))

    results: dict[int, jr.FrameResult] = {}

    def on_result(res: jr.FrameResult) -> None:
        results[res.frame_no] = res

    pool = jr.AdaptivePool(
        analyze, workers=2, cap=2, scale_interval_s=10.0, max_retries=1, on_result=on_result
    )
    pool.start()
    for i in range(3):
        pool.submit(job(i))
    assert pool.drain(timeout=5.0) is True
    stats = pool.stats()
    pool.close(drain=True)

    assert attempts[0] == 2 and attempts[1] == 2 and attempts[2] == 1
    assert results[0].ok is False and "RuntimeError: boom" in (results[0].error or "")
    assert results[0].attempts == 2
    assert results[1].ok is True and results[1].attempts == 2
    assert results[1].risk_types == ("flammable_near_heat",)
    assert stats["failures"] == 1
    assert stats["retries"] == 2
    assert stats["completed"] == 3


def test_pool_stop_drops_queued_jobs():
    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep(0.05)
        return jr.FrameResult(frame_no=j.frame_no)

    pool = jr.AdaptivePool(analyze, workers=1, cap=1, scale_interval_s=10.0)
    pool.start()
    for i in range(10):
        pool.submit(job(i))
    time.sleep(0.07)
    pool.stop()
    stats = pool.stats()
    assert stats["dropped"] >= 1
    assert stats["completed"] < 10
    assert pool.queue_len == 0


# ================================================================ JobRuntime
def test_job_runtime_emits_in_order_even_when_completions_are_out_of_order():
    delays = {0: 0.09, 1: 0.05, 2: 0.01, 3: 0.04, 4: 0.002, 5: 0.01}
    completion_order: list[int] = []
    lock = threading.Lock()

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep(delays[j.frame_no])
        with lock:
            completion_order.append(j.frame_no)
        return jr.FrameResult(
            frame_no=j.frame_no,
            risk_types=("spill_or_obstruction",) if j.frame_no in (1, 2) else (),
            confidence=0.8 if j.frame_no in (1, 2) else 0.0,
        )

    jobs = [job(i) for i in range(6)]
    res = jr.run_stream_jobs(
        jobs, analyze, workers=4, cap=4, scale_interval_s=10.0, max_retries=0, job_id="order-test"
    )

    assert completion_order != sorted(completion_order), "fake 延迟应制造乱序完成"
    assert [f["frame_no"] for f in res["frames"]] == [0, 1, 2, 3, 4, 5]
    assert [f["t_seconds"] for f in res["frames"]] == [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]
    assert res["completed"] is True and res["stopped"] is False
    assert res["summary"]["ok"] == 6
    assert res["summary"]["failed"] == 0
    assert res["summary"]["skipped"] == 0
    assert res["summary"]["with_risk"] == 2
    assert res["summary"]["risk_type_counts"] == {"spill_or_obstruction": 2}
    assert res["frames"][1]["risk_types"] == ["spill_or_obstruction"]
    assert res["frames"][0]["risk_types"] == []
    assert res["frames"][0]["t_seconds"] == 0.0
    assert res["progress"]["latest_emitted_t"] == 5.0
    assert res["progress"]["lag_seconds"] == 0.0
    assert res["progress"]["eta_s"] == 0.0
    assert res["progress"]["processed"] == 6
    assert res["progress"]["workers"] == 4


def test_job_runtime_window_forces_skip_of_stuck_frame():
    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep({0: 0.01, 1: 0.3, 2: 0.06, 3: 0.06, 4: 0.06}.get(j.frame_no, 0.02))
        return jr.FrameResult(frame_no=j.frame_no)

    res = jr.run_stream_jobs(
        [job(i) for i in range(5)],
        analyze,
        workers=5,
        cap=5,
        window=2,
        scale_interval_s=10.0,
        max_retries=0,
    )
    # 帧 0 先发射；2,3,4 在 pending 里超过窗口(2) → 跳过缺口 1，继续按序发射 2,3,4；
    # 帧 1 迟到 → 记 duplicate/dropped，不破坏有序性。
    assert [f["frame_no"] for f in res["frames"]] == [0, 2, 3, 4]
    assert all(f["skipped"] is False for f in res["frames"])
    summary = res["summary"]
    assert summary["gap_skips"] == 1
    assert summary["duplicates"] == 1
    assert summary["dropped"] == 2
    assert summary["ok"] == 4
    assert res["progress"]["lag_seconds"] == 0.0


def test_job_runtime_progress_snapshot_lag_eta_and_callbacks():
    snapshots: list[dict] = []
    captured: list[dict] = []
    runtime: jr.JobRuntime

    def on_progress(snap: dict) -> None:
        snapshots.append(dict(snap))

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        if j.frame_no == 5:
            # 单 worker 顺序执行：此刻 0..4 已发射，5 在飞，后面还有帧已进队列
            captured.append(runtime.progress())
        time.sleep(0.01)
        return jr.FrameResult(frame_no=j.frame_no, risk_types=("reagent_management",) if j.frame_no == 9 else ())

    runtime = jr.JobRuntime(
        analyze,
        workers=1,
        cap=1,
        scale_interval_s=10.0,
        max_retries=0,
        job_id="lag-test",
        camera_id="cam-7",
        on_progress=on_progress,
    )
    res = runtime.run([job(i) for i in range(10)])

    required = {
        "job_id",
        "total",
        "processed",
        "in_flight",
        "queue",
        "retries",
        "failed",
        "fps_1min",
        "latest_emitted_t",
        "lag_seconds",
        "eta_s",
        "workers",
    }
    assert len(captured) == 1
    snap = captured[0]
    assert required <= set(snap)
    assert snap["job_id"] == "lag-test"
    assert snap["camera_id"] == "cam-7"
    assert snap["total"] == 10
    assert snap["processed"] == 5
    assert snap["in_flight"] == 1
    assert snap["workers"] == 1
    assert snap["latest_emitted_t"] == 4.0
    assert snap["newest_ingested_t"] is not None and snap["newest_ingested_t"] >= 8.0
    # lag 口径：已进入调度器的最新帧源时刻 − 已发射的最新结果源时刻
    assert snap["lag_seconds"] == pytest.approx(
        max(0.0, snap["newest_ingested_t"] - snap["latest_emitted_t"]), abs=1e-3
    )
    assert snap["lag_seconds"] >= 4.0, "1 帧/秒输入下，用户看到的画面应落后至少 4 秒"
    assert snap["eta_s"] is not None and snap["eta_s"] > 0
    assert snap["fps_1min"] > 0
    assert snap["failed"] == 0 and snap["retries"] == 0

    # 每帧完成回调一次（含最后一帧），共 10 次；快照彼此独立
    assert len(snapshots) == 10
    for s in snapshots:
        assert required <= set(s)
        assert s["job_id"] == "lag-test"
    assert snapshots[0]["processed"] == 1
    assert snapshots[-1]["processed"] == 10
    assert snapshots[-1]["eta_s"] == 0.0
    assert snapshots[-1]["latest_emitted_t"] == 9.0

    final = res["progress"]
    assert final["processed"] == 10 and final["eta_s"] == 0.0
    assert final["lag_seconds"] == 0.0
    assert final["latest_emitted_t"] == 9.0
    assert final["fps_1min"] > 0
    assert res["summary"]["risk_type_counts"] == {"reagent_management": 1}
    assert res["summary"]["with_risk"] == 1


def test_job_runtime_stale_timeout_marks_pending_as_skip():
    """慢 0 号缺席超过 stale_after_s → tick 同时补 0 号缺口占位并跳过超时的 1/2。"""

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep({0: 0.40, 1: 0.005, 2: 0.005, 3: 0.09}.get(j.frame_no, 0.02))
        return jr.FrameResult(frame_no=j.frame_no, risk_types=("spill_or_obstruction",))

    res = jr.run_stream_jobs(
        [job(i) for i in range(4)],
        analyze,
        workers=4,
        cap=4,
        window=64,  # 窗口不触发，只能靠超时
        stale_after_s=0.03,
        scale_interval_s=10.0,
        max_retries=0,
    )
    frames = res["frames"]
    assert [f["frame_no"] for f in frames] == [0, 1, 2, 3]
    assert frames[0]["skipped"] is True and frames[0]["skip_reason"] == "stale_timeout"
    assert frames[0]["t_seconds"] is None
    assert frames[1]["skipped"] is True and frames[1]["skip_reason"] == "stale_timeout"
    assert frames[2]["skipped"] is True and frames[2]["skip_reason"] == "stale_timeout"
    assert frames[3]["ok"] is True and frames[3]["skipped"] is False
    summary = res["summary"]
    assert summary["stale_skips"] == 3
    assert summary["skipped"] == 3
    assert summary["ok"] == 1
    assert summary["gap_skips"] == 0
    assert summary["with_risk"] == 1
    assert summary["duplicates"] == 1  # 0 号迟到真值被占位后的 duplicate 丢弃
    # 被 skip 的 1/2 不阻塞后续 3：3 的源时间仍按序保留
    assert [f["t_seconds"] for f in frames] == [None, 1.0, 2.0, 3.0]


def test_job_runtime_progress_before_run_is_safe():
    runtime = jr.JobRuntime(lambda j: jr.FrameResult(frame_no=j.frame_no), workers=3, cap=6)
    snap = runtime.progress()
    assert snap["job_id"] and snap["camera_id"] == "cam-0"
    assert snap["processed"] == 0 and snap["in_flight"] == 0 and snap["queue"] == 0
    assert snap["total"] is None and snap["eta_s"] is None
    assert snap["lag_seconds"] == 0.0 and snap["latest_emitted_t"] is None
    assert snap["workers"] == 3
    assert snap["emitted"] == 0 and snap["pending"] == 0


def test_job_runtime_retries_and_failures_kept_in_order():
    attempts: dict[int, int] = {}
    lock = threading.Lock()

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        with lock:
            attempts[j.frame_no] = attempts.get(j.frame_no, 0) + 1
            attempt = attempts[j.frame_no]
        if j.frame_no == 0:
            raise RuntimeError("boom")
        if j.frame_no == 1 and attempt == 1:
            raise TimeoutError("first try timeout")
        return jr.FrameResult(
            frame_no=j.frame_no,
            risk_types=("flammable_near_heat",),
            confidence=0.5,
            extras={"attempt_seen": attempt},
        )

    res = jr.run_stream_jobs(
        [job(i) for i in range(3)],
        analyze,
        workers=2,
        cap=2,
        scale_interval_s=10.0,
        max_retries=1,
    )
    frames = res["frames"]
    assert [f["frame_no"] for f in frames] == [0, 1, 2]
    assert frames[0]["ok"] is False
    assert "RuntimeError: boom" in frames[0]["error"]
    assert frames[0]["attempts"] == 2
    assert frames[1]["ok"] is True and frames[1]["attempts"] == 2
    assert frames[1]["risk_types"] == ["flammable_near_heat"]
    assert frames[2]["ok"] is True and frames[2]["attempts"] == 1

    summary = res["summary"]
    assert summary["ok"] == 2 and summary["failed"] == 1
    assert summary["retries"] == 2
    assert summary["with_risk"] == 2
    assert res["progress"]["failed"] == 1
    assert res["progress"]["retries"] == 2
    assert res["progress"]["processed"] == 3
    # 失败的帧不算 skip，也不阻塞后面的帧
    assert summary["skipped"] == 0
    assert res["completed"] is True


def test_job_runtime_max_frames_truncates():
    calls: list[int] = []

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        calls.append(j.frame_no)
        return jr.FrameResult(frame_no=j.frame_no)

    res = jr.run_stream_jobs(
        [job(i) for i in range(10)],
        analyze,
        workers=2,
        cap=2,
        max_frames=4,
        scale_interval_s=10.0,
    )
    assert res["truncated"] is True
    assert res["completed"] is False
    assert res["total"] == 10
    assert res["summary"]["submitted"] == 4
    assert res["summary"]["processed"] == 4
    assert sorted(calls) == [0, 1, 2, 3]
    assert [f["frame_no"] for f in res["frames"]] == [0, 1, 2, 3]
    assert res["progress"]["truncated"] is True


def test_job_runtime_max_cost_usd_stops():
    calls: list[int] = []

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        calls.append(j.frame_no)
        return jr.FrameResult(frame_no=j.frame_no)

    res = jr.run_stream_jobs(
        [job(i) for i in range(10)],
        analyze,
        workers=2,
        cap=2,
        max_cost_usd=0.03,
        cost_per_frame_usd=0.01,
        scale_interval_s=10.0,
    )
    assert res["cost_limit_hit"] is True
    assert res["completed"] is False
    assert res["truncated"] is False
    assert res["summary"]["submitted"] == 3
    assert sorted(calls) == [0, 1, 2]
    assert res["progress"]["cost_usd"] == pytest.approx(0.03)
    assert res["progress"]["cost_limit_hit"] is True


def test_job_runtime_stop_interrupts_mid_stream():
    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep(0.05)
        return jr.FrameResult(frame_no=j.frame_no)

    runtime = jr.JobRuntime(analyze, workers=2, cap=2, scale_interval_s=10.0, job_id="stop-test")
    holder: list[dict] = []
    thread = threading.Thread(target=lambda: holder.append(runtime.run([job(i) for i in range(20)])))
    started = time.monotonic()
    thread.start()
    time.sleep(0.13)
    runtime.stop("user-clicked-stop")
    thread.join(timeout=5.0)
    elapsed = time.monotonic() - started
    assert not thread.is_alive(), "stop() 后 run 应在 5s 内返回"
    assert holder, "run 应返回部分结果"
    res = holder[0]
    assert res["stopped"] is True
    assert res["stop_reason"] == "user-clicked-stop"
    assert res["completed"] is False
    assert 0 < len(res["frames"]) < 20
    assert all(f["frame_no"] < 20 for f in res["frames"])
    assert [f["frame_no"] for f in res["frames"]] == sorted(f["frame_no"] for f in res["frames"])
    assert res["elapsed_s"] < 3.0, "stop() 必须尽快返回，不能等完剩余帧"
    assert res["progress"]["stopped"] is True
    # 已完成的帧都在时间线里，未开始/被丢弃的不伪造
    assert len(res["frames"]) == res["progress"]["emitted"]
    assert len(res["frames"]) <= res["summary"]["processed"]
    # 已完成后再 stop 不报错
    runtime.stop()
    assert runtime.progress()["stopped"] is True


def test_job_runtime_iterator_reader_and_unknown_total():
    def gen():
        for i in range(5):
            time.sleep(0.002)
            yield job(i)

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        return jr.FrameResult(frame_no=j.frame_no, t_seconds=j.t_seconds)

    res = jr.run_stream_jobs(
        gen(), analyze, workers=2, cap=2, scale_interval_s=10.0, job_id="iter-test"
    )
    assert res["total"] is None
    assert res["progress"]["eta_s"] is None
    assert [f["frame_no"] for f in res["frames"]] == [0, 1, 2, 3, 4]
    assert res["summary"]["ok"] == 5
    assert res["progress"]["processed"] == 5
    assert res["progress"]["latest_emitted_t"] == 4.0
    assert res["completed"] is True


def test_job_runtime_normalizes_analyze_fn_return_shapes():
    def analyze(j: jr.FrameJob):
        if j.frame_no == 0:
            return {"ok": True, "risk_types": ["spill_or_obstruction"], "confidence": 0.8, "model": "mock-vlm"}
        if j.frame_no == 1:
            return ["flammable_near_heat"]  # 直接返回风险类型列表
        if j.frame_no == 2:
            return jr.FrameResult(frame_no=j.frame_no, ok=True, status="no")
        if j.frame_no == 3:
            return None  # 无法解析 → failed
        return {"ok": False, "error": "bad json", "status": "error"}

    res = jr.run_stream_jobs(
        [job(i) for i in range(5)], analyze, workers=2, cap=2, scale_interval_s=10.0, max_retries=0
    )
    frames = res["frames"]
    assert [f["frame_no"] for f in frames] == [0, 1, 2, 3, 4]
    assert frames[0]["ok"] is True and frames[0]["risk_types"] == ["spill_or_obstruction"]
    assert frames[0]["confidence"] == 0.8
    assert frames[0]["extras"]["model"] == "mock-vlm"  # 未知字段保留在 extras
    assert frames[1]["ok"] is True and frames[1]["risk_types"] == ["flammable_near_heat"]
    assert frames[2]["ok"] is True and frames[2]["status"] == "no"
    assert frames[3]["ok"] is False and "None" in (frames[3]["error"] or "")
    assert frames[4]["ok"] is False and frames[4]["error"] == "bad json"
    assert res["summary"]["ok"] == 3 and res["summary"]["failed"] == 2
    assert res["progress"]["failed"] == 2


def test_job_runtime_progress_callback_errors_are_swallowed():
    calls = {"n": 0}

    def bad_progress(snap: dict) -> None:
        calls["n"] += 1
        raise RuntimeError("SSE 客户端断了")

    res = jr.run_stream_jobs(
        [job(i) for i in range(3)],
        lambda j: jr.FrameResult(frame_no=j.frame_no),
        workers=1,
        cap=1,
        scale_interval_s=10.0,
        on_progress=bad_progress,
    )
    assert calls["n"] == 3
    assert res["summary"]["ok"] == 3
    assert res["completed"] is True


def test_job_runtime_progress_interval_throttles_callbacks():
    seen: list[int] = []
    res = jr.run_stream_jobs(
        [job(i) for i in range(6)],
        lambda j: (time.sleep(0.005), jr.FrameResult(frame_no=j.frame_no))[1],
        workers=2,
        cap=2,
        scale_interval_s=10.0,
        on_progress=lambda s: seen.append(s["processed"]),
        progress_interval_s=10.0,
    )
    assert len(seen) == 1
    assert res["summary"]["ok"] == 6


def test_job_runtime_starts_from_bench_derived_workers():
    res = jr.run_stream_jobs(
        [job(i) for i in range(9)],
        lambda j: (time.sleep(0.01), jr.FrameResult(frame_no=j.frame_no))[1],
        workers=None,
        latency_p95_s=1.0,
        target_fps=1.0,
        safety=1.5,
        cap=16,
        scale_interval_s=10.0,
    )
    assert res["workers_start"] == 2
    assert res["summary"]["ok"] == 9
    assert res["progress"]["workers"] >= 1

    res2 = jr.run_stream_jobs(
        [job(i) for i in range(4)],
        lambda j: jr.FrameResult(frame_no=j.frame_no),
        workers=None,
        latency_p95_s=9.9,
        target_fps=1.0,
        safety=1.5,
        cap=16,
        scale_interval_s=10.0,
    )
    assert res2["workers_start"] == 15


def test_job_runtime_grows_workers_under_backlog_end_to_end():
    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        time.sleep(0.03)
        return jr.FrameResult(frame_no=j.frame_no)

    res = jr.run_stream_jobs(
        [job(i) for i in range(36)],
        analyze,
        workers=2,
        cap=6,
        scale_interval_s=0.02,
        target_fps=1.0,
        safety=1.5,
        max_retries=0,
    )
    assert res["workers_start"] == 2
    assert res["workers_peak"] >= 4
    assert res["workers_peak"] <= 6
    assert res["summary"]["ok"] == 36
    assert [f["frame_no"] for f in res["frames"]] == list(range(36))
    assert any(d["action"] == "increase" for d in res["scaling_decisions"])


# ================================================================ jobs_from_frames / dispatcher adapter
def test_jobs_from_frames_accepts_sample_frames_and_grab_frames_shapes():
    sampled = [
        {"index": 0, "t": 0.0, "frame_path": "runs/a/f00000.jpg", "width": 64},
        {"index": 1, "t": 1.0, "frame_path": "runs/a/f00001.jpg", "width": 64},
    ]
    grabbed = [
        {"path": "runs/b/frame_001.jpg", "timestamp": 12.5, "frame_index": 7, "target_seconds": 0.0},
        {"path": "runs/b/frame_002.jpg", "timestamp": 13.5, "frame_index": 9, "target_seconds": 1.0},
    ]
    jobs_a = jr.jobs_from_frames(sampled, camera_id="video-a")
    assert [j.frame_no for j in jobs_a] == [0, 1]
    assert [j.t_seconds for j in jobs_a] == [0.0, 1.0]
    assert [j.image_path for j in jobs_a] == ["runs/a/f00000.jpg", "runs/a/f00001.jpg"]
    assert all(j.camera_id == "video-a" for j in jobs_a)
    assert all(j.job_id.startswith("video-a-") for j in jobs_a)

    jobs_b = jr.jobs_from_frames(grabbed, camera_id="cam-3", frame_no_offset=100, job_id_prefix="stream")
    assert [j.frame_no for j in jobs_b] == [107, 109]
    assert [j.t_seconds for j in jobs_b] == [12.5, 13.5]
    assert [j.image_path for j in jobs_b] == ["runs/b/frame_001.jpg", "runs/b/frame_002.jpg"]
    assert [j.job_id for j in jobs_b] == ["stream-107", "stream-109"]
    assert all(j.camera_id == "cam-3" for j in jobs_b)

    original = jr.FrameJob(job_id="x", camera_id="c", frame_no=5, t_seconds=5.0)
    assert jr.jobs_from_frames([original]) == [original]

    # 转换结果可直接进 run_stream_jobs（以 grab_frames 的 timestamp 作为 t）
    res = jr.run_stream_jobs(
        jobs_b,
        lambda j: jr.FrameResult(frame_no=j.frame_no, t_seconds=j.t_seconds),
        workers=2,
        cap=2,
        scale_interval_s=10.0,
    )
    # 107→109 之间缺 108（抓帧序号不连续）→ 按设计补 skip 占位，不阻塞 109
    assert [f["frame_no"] for f in res["frames"]] == [107, 108, 109]
    assert [f["skipped"] for f in res["frames"]] == [False, True, False]
    assert res["frames"][1]["skip_reason"] == "missing_at_flush"
    assert res["frames"][0]["t_seconds"] == 12.5
    assert res["frames"][1]["t_seconds"] is None  # 缺口帧没有源时间，不编造
    assert res["frames"][2]["t_seconds"] == 13.5


def test_build_dispatcher_analyze_fn_maps_ok_failure_and_json_text():
    class FakeDispatcher:
        def __init__(self) -> None:
            self.calls: list[tuple] = []

        def dispatch_vision(self, task, image, prompt, *, max_tokens=None, expect_json=False):
            self.calls.append((task, str(image), prompt, bool(expect_json)))
            if str(image).endswith("bad.jpg"):
                return {
                    "ok": False,
                    "reason": "2 个候选全部失败（timeout），转人工复核",
                    "fallback": "human_review",
                    "attempts": [{"backend": "fake", "ok": False}],
                    "latency_s": 0.02,
                }
            if str(image).endswith("text.jpg"):
                return {
                    "ok": True,
                    "data": None,
                    "text": '{"risk_types": ["food_or_drink"], "status": "yes"}',
                    "model_used": "fake-vlm",
                    "fallback_used": False,
                    "latency_s": 0.01,
                }
            return {
                "ok": True,
                "data": {"predicted_risk_types": ["reagent_management"], "status": "yes", "confidence": 0.7},
                "text": "",
                "model_used": "fake-vlm",
                "fallback_used": True,
                "latency_s": 0.03,
            }

    dispatcher = FakeDispatcher()
    analyze = jr.build_dispatcher_analyze_fn(dispatcher, "PROMPT-X", task="video-frame")
    jobs = [
        jr.FrameJob("j0", "cam", 0, 0.0, "a.jpg"),
        jr.FrameJob("j1", "cam", 1, 1.0, "bad.jpg"),
        jr.FrameJob("j2", "cam", 2, 2.0, "text.jpg"),
        jr.FrameJob("j3", "cam", 3, 3.0, None),
    ]
    res = jr.run_stream_jobs(jobs, analyze, workers=2, cap=2, scale_interval_s=10.0, max_retries=0)
    frames = res["frames"]
    assert [f["frame_no"] for f in frames] == [0, 1, 2, 3]
    assert frames[0]["ok"] is True and frames[0]["risk_types"] == ["reagent_management"]
    assert frames[0]["extras"]["model_used"] == "fake-vlm"
    assert frames[0]["extras"]["fallback_used"] is True
    assert frames[1]["ok"] is False and "全部失败" in (frames[1]["error"] or "")
    assert frames[2]["ok"] is True and frames[2]["risk_types"] == ["food_or_drink"]
    assert frames[3]["ok"] is False and "image_path" in (frames[3]["error"] or "")
    # 无图的任务不应调用 dispatcher
    assert len(dispatcher.calls) == 3
    assert all(call[0] == "video-frame" and call[2] == "PROMPT-X" and call[3] is True for call in dispatcher.calls)


# ================================================================ demo
def test_demo_smoke_orders_frames_and_uses_adaptive_workers():
    res = jr.demo_job_runtime(
        num_frames=12, start_workers=2, cap=4, delay_s=0.012, scale_interval_s=0.02, seed=7
    )
    demo = res["demo"]
    assert demo["num_frames"] == 12
    assert demo["emitted"] == 12
    assert demo["emitted_order"] == sorted(demo["emitted_order"]) == list(range(12))
    assert demo["emitted_order_sorted"] is True
    assert demo["workers_start"] == 2
    assert 2 <= demo["workers_peak"] <= 4
    assert demo["measured_fps"] > 0
    assert demo["lag_seconds"] == 0.0
    assert res["summary"]["failed"] == 1  # 帧 5 是 mock 超时
    assert res["summary"]["skipped"] == 0
    assert res["summary"]["dropped"] == 0
    assert any(d["action"] == "increase" for d in demo["scaling_decisions"])


# ================================================================ 可选真链路：r876 抽帧 + r880 调度器（脚本后端，零 API）
def test_integration_r876_sample_frames_with_r880_dispatcher_adapter(tmp_path):
    """真视频抽 8 帧 → FrameJob → build_dispatcher_analyze_fn(r880 Dispatcher) → run_stream_jobs。

    用 r880 的 `_ScriptedBackend` 回放 JSON 文本（不发任何网络请求）；验证三模块接口真的对得上：
    sample_frames 的 dict 字段、Dispatcher 的返回结构、r882 的结果归一化。
    """
    pytest.importorskip("cv2")
    import model_dispatcher_r880 as md
    import video_analyzer_r876 as va

    video = Path(__file__).resolve().parents[1] / "data" / "web_video" / "video_spill_persist.mp4"
    if not video.exists():
        pytest.skip("缺少示例视频 data/web_video/video_spill_persist.mp4")

    sampled = va.sample_frames(video, fps=1.0, max_frames=8, out_dir=tmp_path / "frames")
    jobs = jr.jobs_from_frames(sampled["frames"], camera_id="video-spill")
    assert len(jobs) == 8
    assert [j.frame_no for j in jobs] == list(range(8))
    assert all(Path(j.image_path).exists() for j in jobs)
    assert [j.t_seconds for j in jobs] == sorted(j.t_seconds for j in jobs)

    script = []
    for i in range(8):
        payload = (
            '{"predicted_risk_types": ["spill_or_obstruction"], "status": "yes", "confidence": 0.82}'
            if i < 3
            else '{"predicted_risk_types": [], "status": "no", "confidence": 0.1}'
        )
        script.append({"ok": True, "text": payload, "latency_s": 0.02})
    backend = md._ScriptedBackend("scripted-vlm", script=script, kind="api", model="scripted")
    dispatcher = md.Dispatcher([backend], policy="api_only", max_attempts=1)
    analyze = jr.build_dispatcher_analyze_fn(dispatcher, "r882 integration prompt", task="video-frame")

    # R13 flake：_ScriptedBackend 按调用序号回放（无锁，按到达顺序发脚本）；workers=4 下哪个
    # 帧拿到第 1 条脚本不确定 → 偶发 frames[0].status=="no"。这里用 workers=1 保证脚本-帧对应。
    res = jr.run_stream_jobs(jobs, analyze, workers=1, cap=8, scale_interval_s=10.0, max_retries=0)
    assert backend.calls == 8, "8 帧应有 8 次 dispatcher 调用"
    assert [f["frame_no"] for f in res["frames"]] == list(range(8))
    assert [f["t_seconds"] for f in res["frames"]] == [j.t_seconds for j in jobs]
    assert all(f["ok"] for f in res["frames"])
    assert res["summary"]["risk_type_counts"] == {"spill_or_obstruction": 3}
    assert res["summary"]["with_risk"] == 3
    assert res["frames"][0]["extras"]["model_used"] == "scripted-vlm"
    assert res["frames"][0]["extras"]["fallback_used"] is False
    assert res["frames"][0]["status"] == "yes"
    assert res["frames"][7]["status"] == "no"
    assert res["progress"]["processed"] == 8
    assert res["progress"]["latest_emitted_t"] == jobs[-1].t_seconds


# ================================================================ r889 审计边界（P1-3 / P2-1 / P2-2）
def test_policy_decreases_when_idle_at_cap():
    """r889 P2-1：加满 cap 后持续空闲仍要能降并发，且不低于 min_workers。"""
    policy = jr.AdaptivePolicy(min_workers=1, cap=4, scale_interval_s=5.0, idle_rounds=2)
    first = policy.observe(now=0.0, queue_len=0, in_flight=0, workers=4)
    assert first["action"] == "hold"
    second = policy.observe(now=5.0, queue_len=0, in_flight=0, workers=4)
    assert second["action"] == "decrease" and second["target_workers"] == 3

    workers = 4
    now = 10.0
    for _ in range(12):
        d = policy.observe(now=now, queue_len=0, in_flight=0, workers=workers)
        if d["action"] == "decrease":
            workers = d["target_workers"]
        now += 5.0
    assert workers == 1

    # 满并发且真的在忙（in_flight == workers）时仍应 hold cap，不误降
    busy = jr.AdaptivePolicy(min_workers=1, cap=4, scale_interval_s=5.0, idle_rounds=2)
    d = busy.observe(now=0.0, queue_len=6, in_flight=4, workers=4, lag_s=0.2)
    assert d["action"] == "hold" and d["reason"] == "cap"


def test_job_runtime_exact_max_frames_is_not_truncated():
    """r889 P1-3：帧数恰好 == max_frames 属于正常完成，不是截断。"""
    calls: list[int] = []

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        calls.append(j.frame_no)
        return jr.FrameResult(frame_no=j.frame_no)

    res = jr.run_stream_jobs(
        [job(i) for i in range(5)], analyze, workers=2, cap=2,
        max_frames=5, scale_interval_s=10.0,
    )
    assert res["truncated"] is False
    assert res["completed"] is True
    assert res["summary"]["submitted"] == 5
    assert sorted(calls) == [0, 1, 2, 3, 4]

    more = jr.run_stream_jobs(
        [job(i) for i in range(5)], analyze, workers=2, cap=2,
        max_frames=10, scale_interval_s=10.0,
    )
    assert more["truncated"] is False and more["completed"] is True


def test_job_runtime_exact_cost_budget_is_not_limit_hit():
    """r889 P1-3：恰好花完预算不算超限；再有一帧时不能多花那一帧。"""
    calls: list[int] = []

    def analyze(j: jr.FrameJob) -> jr.FrameResult:
        calls.append(j.frame_no)
        return jr.FrameResult(frame_no=j.frame_no)

    exact = jr.run_stream_jobs(
        [job(i) for i in range(5)], analyze, workers=2, cap=2,
        max_cost_usd=0.10, cost_per_frame_usd=0.02, scale_interval_s=10.0,
    )
    assert exact["cost_limit_hit"] is False
    assert exact["completed"] is True
    assert exact["summary"]["submitted"] == 5
    assert exact["progress"]["cost_usd"] == pytest.approx(0.10)
    assert sorted(calls) == [0, 1, 2, 3, 4]

    calls.clear()
    over = jr.run_stream_jobs(
        [job(i) for i in range(6)], analyze, workers=2, cap=2,
        max_cost_usd=0.10, cost_per_frame_usd=0.02, scale_interval_s=10.0,
    )
    assert over["cost_limit_hit"] is True
    assert over["completed"] is False
    assert over["summary"]["submitted"] == 5
    assert over["progress"]["cost_usd"] == pytest.approx(0.10), "不允许超出预算一帧"
    assert sorted(calls) == [0, 1, 2, 3, 4]

    calls.clear()
    # 审计复现口径：max_cost=0.05、单价 0.02 → 最多 2 帧（$0.04），不是 3 帧（$0.06）
    odd = jr.run_stream_jobs(
        [job(i) for i in range(10)], analyze, workers=2, cap=2,
        max_cost_usd=0.05, cost_per_frame_usd=0.02, scale_interval_s=10.0,
    )
    assert odd["cost_limit_hit"] is True
    assert odd["summary"]["submitted"] == 2
    assert sorted(calls) == [0, 1]
    assert odd["progress"]["cost_usd"] == pytest.approx(0.04)


def test_job_runtime_records_invalid_frames_in_summary():
    """r889 P2-2：FrameJob 解析失败的帧要计数并给出前 3 条原因，不能静默 continue。"""
    good = [job(2), job(3)]
    reader = [{"not": "a frame"}, object(), None, *good]
    res = jr.run_stream_jobs(
        reader, lambda j: jr.FrameResult(frame_no=j.frame_no),
        workers=2, cap=2, scale_interval_s=10.0,
    )
    assert res["summary"]["submitted"] == 2
    assert res["summary"]["invalid_jobs"] == 3
    assert len(res["summary"]["invalid_job_reasons"]) == 3
    assert all(res["summary"]["invalid_job_reasons"])
    assert res["progress"]["invalid_jobs"] == 3


def test_jobs_from_frames_uses_position_when_index_missing():
    """r889 P2-2：无 index/frame_no 的 dict 用位置兜底，不再全部 frame_no=0 互相丢帧。"""
    frames = [{"image_path": "a.jpg"}, {"image_path": "b.jpg"}, {"image_path": "c.jpg"}]
    jobs = jr.jobs_from_frames(frames, frame_no_offset=10)
    assert [j.frame_no for j in jobs] == [10, 11, 12]
    assert [j.t_seconds for j in jobs] == [0.0, 1.0, 2.0]
    assert len({j.job_id for j in jobs}) == 3

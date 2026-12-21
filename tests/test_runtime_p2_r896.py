"""r896 P2 audit-runtime regressions: RT-04..11, ST-02..04 (fake, no network)."""
from __future__ import annotations

import sys
import threading
import time
import types

import pytest

import job_runtime_r882 as jr
import streaming


def _job(i: int = 0) -> jr.FrameJob:
    return jr.FrameJob(
        job_id=f"p2-{i}", camera_id="cam-p2", frame_no=i, t_seconds=float(i),
        image_path=f"mock://p2/{i}.jpg",
    )


def _sframe(index: int = 0) -> streaming.StreamFrame:
    return streaming.StreamFrame(
        index, object(), float(index), streaming.datetime.now(streaming.timezone.utc)
    )


# ============================================================ RT-04
def test_rt04_maybe_scale_reads_latency_snapshot_not_live_deque(monkeypatch):
    seen: dict[str, str] = {}
    real = jr._percentile

    def spy(values, q):
        seen["type"] = type(values).__name__
        return real(values, q)

    monkeypatch.setattr(jr, "_percentile", spy)
    pool = jr.AdaptivePool(
        lambda j: jr.FrameResult(frame_no=j.frame_no),
        workers=1, cap=2, scale_interval_s=0.0, job_timeout_s=None,
    )
    pool.start()
    try:
        pool._latencies.extend([0.01, 0.02])
        pool._maybe_scale()
    finally:
        pool.stop()
    # 旧实现把活的 deque 直接传给 _percentile → sorted(generator) 可撞 mutation；
    # 新实现在 _cond 内取 list 快照后再算分位。
    assert seen.get("type") == "list"


# ============================================================ RT-05
def test_rt05_max_frames_does_not_pull_blocking_next_item():
    pulled: list[int] = []
    release = threading.Event()

    def source():
        for i in range(3):
            pulled.append(i)
            yield _job(i)
        release.wait(1.5)           # 若到限后还 next()，这里会阻塞 1.5s
        pulled.append(3)
        yield _job(3)

    t0 = time.monotonic()
    res = jr.run_stream_jobs(
        source(), lambda j: jr.FrameResult(frame_no=j.frame_no),
        workers=1, cap=1, max_frames=3, scale_interval_s=10.0, max_retries=0,
    )
    elapsed = time.monotonic() - t0
    assert elapsed < 0.8, f"到 max_frames 后仍阻塞等下一帧 {elapsed:.2f}s"
    assert pulled == [0, 1, 2], "max_frames 不应多拉一帧"
    assert [f["frame_no"] for f in res["frames"]] == [0, 1, 2]
    assert res["summary"]["submitted"] == 3
    assert res["limit_reached"] is True
    assert res["progress"]["limit_reached"] is True
    assert res["truncated"] is False   # 未知长度的 iterator 无法确认还有更多


# ============================================================ RT-06
def test_rt06_two_tuple_jobs_use_sequence_positions_not_all_zero():
    calls: list[int] = []

    def analyze(j):
        calls.append(j.frame_no)
        return jr.FrameResult(frame_no=j.frame_no)

    res = jr.run_stream_jobs(
        [(0.0, "a.jpg"), (1.0, "b.jpg"), (2.0, "c.jpg")], analyze,
        workers=1, cap=2, scale_interval_s=10.0, max_retries=0,
    )
    assert calls == [0, 1, 2]
    assert [f["frame_no"] for f in res["frames"]] == [0, 1, 2]
    assert res["summary"]["duplicates"] == 0
    assert res["summary"]["dropped"] == 0
    # 直接 submit 两元组也不能都变成 0 号
    got: list[jr.FrameResult] = []
    pool = jr.AdaptivePool(
        lambda j: jr.FrameResult(frame_no=j.frame_no), workers=1, cap=1,
        scale_interval_s=10.0, on_result=got.append, job_timeout_s=1.0,
    )
    try:
        assert pool.submit((0.0, "a.jpg"))
        assert pool.submit((1.0, "b.jpg"))
        assert pool.drain(timeout=2.0)
    finally:
        pool.close(timeout=1.0)
    assert [r.frame_no for r in got] == [0, 1]


# ============================================================ RT-07
def test_rt07_summary_and_progress_dropped_include_pool_queue_drops():
    started = threading.Event()

    def analyze(j):
        started.set()
        time.sleep(0.05)
        return jr.FrameResult(frame_no=j.frame_no)

    rt = jr.JobRuntime(analyze, workers=1, cap=1, scale_interval_s=10.0, job_timeout_s=60.0,
                       job_id="p2-dropped")
    holder: list[dict] = []
    th = threading.Thread(target=lambda: holder.append(rt.run([_job(i) for i in range(10)])))
    th.start()
    try:
        assert started.wait(1.0)
        rt.stop()
        th.join(3.0)
    finally:
        rt.stop()
    assert not th.is_alive()
    res = holder[0]
    summary = res["summary"]
    assert res["pool"]["dropped"] > 0
    assert summary["pool_dropped"] == res["pool"]["dropped"]
    assert summary["buffer_dropped"] == res["buffer"]["dropped"]
    assert summary["dropped"] == summary["buffer_dropped"] + summary["pool_dropped"]
    assert res["progress"]["dropped"] == summary["dropped"]


# ============================================================ RT-08
def test_rt08_second_run_raises_instead_of_returning_stale_frames():
    rt = jr.JobRuntime(lambda j: jr.FrameResult(frame_no=j.frame_no),
                       workers=1, cap=1, scale_interval_s=10.0, job_id="p2-single-use")
    first = rt.run([_job(0), _job(1)])
    assert [f["frame_no"] for f in first["frames"]] == [0, 1]
    with pytest.raises(RuntimeError, match="单次使用"):
        rt.run([_job(2)])


# ============================================================ RT-09
def test_rt09_retention_bounds_frames_but_summary_and_progress_count_all():
    res = jr.run_stream_jobs(
        [_job(i) for i in range(12)], lambda j: jr.FrameResult(frame_no=j.frame_no),
        workers=2, cap=2, scale_interval_s=10.0, max_retries=0, retain_frames=5,
    )
    assert [f["frame_no"] for f in res["frames"]] == [7, 8, 9, 10, 11]
    assert len(res["frames"]) == 5
    assert res["summary"]["frames"] == 12
    assert res["summary"]["ok"] == 12
    assert res["summary"]["first_frame_no"] == 0
    assert res["summary"]["last_frame_no"] == 11
    assert res["progress"]["emitted"] == 12
    assert res["retain_frames"] == 5
    assert res["frames_retained"] == 5


def test_rt09_unused_result_times_and_redundant_seen_are_not_kept():
    rt = jr.JobRuntime(lambda j: jr.FrameResult(frame_no=j.frame_no),
                       workers=1, cap=1, scale_interval_s=10.0, job_id="p2-no-times")
    rt.run([_job(0)])
    assert not hasattr(rt, "_result_times")
    buf = jr.ReorderBuffer(stale_after_s=None)
    for i in range(4):
        buf.push(jr.FrameResult(frame_no=i))
    assert not hasattr(buf, "_seen")


# ============================================================ RT-10
def test_rt10_close_from_worker_does_not_join_current_thread():
    errors: list[BaseException] = []
    pool: jr.AdaptivePool

    def on_result(_result):
        try:
            pool.close(timeout=1.0)
        except BaseException as exc:  # noqa: BLE001 - 测试需要看到旧代码的 RuntimeError
            errors.append(exc)

    pool = jr.AdaptivePool(
        lambda j: jr.FrameResult(frame_no=j.frame_no), workers=1, cap=1,
        scale_interval_s=10.0, on_result=on_result, job_timeout_s=1.0,
        name="p2-close-cb",
    )
    assert pool.submit(_job(0))
    assert pool.drain(timeout=2.0)
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and (errors or pool.running_workers):
        if errors:
            break
        time.sleep(0.01)
    pool.close(timeout=1.0)
    assert errors == [], f"close() from worker should not raise: {errors!r}"
    assert pool.stats()["closed"] is True


# ============================================================ RT-11
def test_rt11_on_progress_callbacks_are_serialized_and_monotonic():
    lock = threading.Lock()
    active = 0
    max_active = 0
    seen: list[int] = []

    def on_progress(snapshot):
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.03)
        with lock:
            active -= 1
            seen.append(int(snapshot["processed"]))

    jr.run_stream_jobs(
        [_job(i) for i in range(12)],
        lambda j: (time.sleep(0.01), jr.FrameResult(frame_no=j.frame_no))[1],
        workers=4, cap=4, scale_interval_s=10.0, max_retries=0,
        on_progress=on_progress, progress_interval_s=0.0,
    )
    assert max_active == 1, f"on_progress 被 {max_active} 个线程并发调用"
    assert seen == sorted(seen), f"on_progress 快照乱序: {seen}"
    assert len(seen) >= 12


# ============================================================ ST-02
def test_st02_event_sink_queue_is_bounded_and_drops_are_counted():
    release = threading.Event()
    entered = threading.Event()

    def sink(_event):
        entered.set()
        release.wait(5.0)

    analyzer = streaming.StreamingAnalyzer(
        None, event_sink=sink,
        config={"events": {"sink_queue_maxsize": 2}},
    )
    try:
        for i in range(8):
            analyzer._emit_event({
                "event_id": f"p2-evt-{i}", "_dedup_key": f"p2-key-{i}",
                "type": "gas_exposure", "risk_type": "gas_exposure",
                "timestamp": "2026-12-22T01:00:00+00:00", "zone": "bench",
                "severity": "high", "source": "sensor_fusion", "quality": 0.9,
                "status": "uncertain", "confidence": 0.9, "evidence": "p2",
            })
        assert entered.wait(1.0)
        stats = analyzer.stats()
        assert stats["event_sink_queue_depth"] <= 2, "event sink 队列超过 maxsize"
        assert stats["counters"].get("events_dropped", 0) >= 1
        assert stats["event_sink_queue_maxsize"] == 2
        assert "event_sink" in stats["degradations"]
    finally:
        release.set()
        analyzer.close()


# ============================================================ ST-03
def test_st03_out_of_order_dedup_does_not_move_last_seen_at_backwards():
    analyzer = streaming.StreamingAnalyzer(None, config={"slow_path": {"tasks": []}})
    try:
        newest = {
            "_dedup_key": "gas:bench", "type": "gas_exposure", "risk_type": "gas_exposure",
            "timestamp": "2026-12-11T06:00:10+00:00", "zone": "bench",
            "severity": "high", "source": "sensor_fusion", "quality": 0.9,
            "status": "uncertain", "confidence": 0.9, "evidence": "late event",
        }
        older = {**newest, "timestamp": "2026-12-11T06:00:00+00:00"}
        analyzer._emit_event(newest)
        analyzer._emit_event(older)
        row = analyzer.stats()["events"][0]
        assert row["timestamp"] == "2026-12-11T06:00:10+00:00"
        assert row["last_seen_at"] == "2026-12-11T06:00:10+00:00"
        assert row["count"] == 2
    finally:
        analyzer.close()


# ============================================================ ST-04
def test_st04_source_errors_redact_rtsp_credentials(monkeypatch):
    class _NotOpen:
        def isOpened(self):  # noqa: N802 - matches OpenCV API
            return False

        def release(self):
            return None

    fake_cv2 = types.SimpleNamespace(VideoCapture=lambda _target: _NotOpen())
    monkeypatch.setitem(sys.modules, "cv2", fake_cv2)
    analyzer = streaming.StreamingAnalyzer(None, config={"slow_path": {"tasks": []}})
    try:
        analyzer._reader_loop("rtsp://alice:s3cr3t@127.0.0.1:8554/live", 0.0, 0, False)
        stats = analyzer.stats()
        blob = repr(stats)
        assert "s3cr3t" not in blob
        assert "alice" not in blob
        assert "***" in stats["source_error"]
        assert "***" in stats["degradations"].get("source", "")
    finally:
        analyzer.close()

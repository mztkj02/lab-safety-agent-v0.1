"""r882 · 调度运行层：乱序重排缓冲 + 实时进度/滞后 + 按实测延迟定并发 + 自适应增减。

为什么单独一层：r876 的 `video_analyzer_r876` 和 r880 的 `model_dispatcher_r880` 都在做
「单帧怎么分析」，r876 的 `stream_ingest_r876` 在做「帧从哪来」，但视频/监控流真正上线
时缺的是**运行层**：并发分析的结果会乱序回来（快的先回、慢的拖尾），用户要看的是按时间
有序、且看得出「现在显示的画面落后几秒」的进度。这一层只负责调度运行时，不碰模型：

1. 任务/结果的显式契约：`FrameJob`（带 `frame_no` 单调序号）→ worker → `FrameResult`
   （可能乱序返回）；序号是唯一的排序依据，`t_seconds` 是给人看的源时间。
2. `ReorderBuffer`：只按**连续前缀**发射；重复序号先到为准；缺口/超时标 skip 占位，
   不让单个慢帧堵死整条时间线；窗口超限时强制跳到最小 pending 序号（统计里记 drop）。
3. `AdaptivePool`：线程数可增可减；起点由实测 p95 延迟算
   （`:func:`workers_from_bench` = `ceil(p95 * target_fps * safety)`，夹到 [1, cap]），
   运行中按「滞后是否持续上涨 / 队列是否积压 / 空闲是否过多」每 `scale_interval_s` 调一次。
4. `JobRuntime`：把 reader、缓冲、并发池、进度快照、成本护栏串起来；`progress()` 是给
   SSE/轮询的纯数据快照，`on_progress(snapshot)` 在每帧完成时回调。`stop()` 可中断。
5. `run_stream_jobs(reader, analyze_fn, workers, ...)`：一次性跑完的便捷入口；reader 可以是
   `list[FrameJob]` 也可以是 iterator（监控流），`analyze_fn(job) -> FrameResult` 可注入 mock。

滞后（lag）口径要先说清楚，避免 UI 上出现「看着很实时」的错觉：这里 `lag_seconds` 用的是
**源时间口径** —— 已经进入调度器的最新帧时刻（`newest_ingested_t`）减去已经发射给用户的最新
结果时刻（`latest_emitted_t`）。1 FPS 输入时它正好等于「用户看到的最新结果对应几秒前的画面」，
与网络/处理抖动无关；另外单独给 `lag_wall_seconds`（距上次发射结果过了多久）看是否卡死。
延迟本身（模型慢 0.3s）不计入 lag，而是体现在 `fps_1min`/`eta_s`/`workers` 上。

边界：本模块不写报告、不改默认配置、不发网络请求；`analyze_fn` 抛异常只会让该帧记 failed
（重试上限 `max_retries` 次），不会中断整条流。单次尝试超过 `job_timeout_s`（默认 120s）
记 `status="timeout"`；`stop()` 让在飞等待立即返回 `status="cancelled"`（线程不能硬杀，
daemon 辅助线程可能仍跑到自己返回）。
"""

from __future__ import annotations

import json
import math
import queue
import threading
import time
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Any, Callable, Deque, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "FrameJob",
    "FrameResult",
    "ReorderBuffer",
    "AdaptivePolicy",
    "AdaptivePool",
    "JobRuntime",
    "run_stream_jobs",
    "workers_from_bench",
    "jobs_from_frames",
    "build_dispatcher_analyze_fn",
    "demo_job_runtime",
    "DEFAULT_CAP",
    "DEFAULT_WINDOW",
    "DEFAULT_TARGET_FPS",
    "DEFAULT_SAFETY",
    "DEFAULT_SCALE_INTERVAL_S",
    "DEFAULT_STALE_AFTER_S",
    "DEFAULT_JOB_TIMEOUT_S",
    "DEFAULT_RETAIN_FRAMES",
]

#: 并发上限：本机 12 路并行子进程的经验值再留一点余量；真实上限由调用方覆盖。
DEFAULT_CAP = 16
#: 起点并发（没有评测数据时的保守值）。
DEFAULT_WORKERS = 4
DEFAULT_MIN_WORKERS = 1
#: 监控流目标帧率：1 FPS 输入时，lag 的「几秒」才有意义。
DEFAULT_TARGET_FPS = 1.0
#: 评测口径的安全系数：实测 p95 是均值参考，留 1.5 倍吸收长尾。
DEFAULT_SAFETY = 1.5
#: 重排窗口：最多容忍多少帧的乱序（超出即强制前进，避免无限等待）。
DEFAULT_WINDOW = 64
#: 结果等待超时：超过即标 skip，不让一个丢帧卡住整条时间线。
DEFAULT_STALE_AFTER_S = 5.0
#: 自适应复评周期。
DEFAULT_SCALE_INTERVAL_S = 5.0
#: 单次 analyze_fn 调用（含重试中的一次尝试）的默认超时。挂死调用要能释放 worker，
#: 否则 stop()/drain() 会永远等它；None 表示关闭超时（由调用方自己保证客户端超时）。
DEFAULT_JOB_TIMEOUT_S = 120.0
#: 默认只保留最近这么多条已发射帧结果（summary/progress 仍按全量累计）；
#: None 表示全量保留（旧行为，内存随帧数线性增长）。
DEFAULT_RETAIN_FRAMES: Optional[int] = 10000


# ================================================================ 任务与结果契约
@dataclass
class FrameJob:
    """一个待分析的帧任务。

    `frame_no` 是**唯一**的排序依据（同一路相机内单调）；`t_seconds` 是源时间，
    只用于人看的进度/滞后；`image_path` 允许是 None 或 `mock://`（单测/演示）。
    """

    job_id: str
    camera_id: str
    frame_no: int
    t_seconds: float
    image_path: Optional[str] = None
    meta: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if isinstance(self.frame_no, bool) or not isinstance(self.frame_no, int):
            raise TypeError(f"frame_no 必须是整数，收到 {type(self.frame_no).__name__}")
        if self.frame_no < 0:
            raise ValueError("frame_no 不能为负")
        try:
            self.t_seconds = float(self.t_seconds)
        except (TypeError, ValueError) as exc:
            raise TypeError(f"t_seconds 必须是数字，收到 {self.t_seconds!r}") from exc
        if not math.isfinite(self.t_seconds) or self.t_seconds < 0:
            raise ValueError(f"t_seconds 必须是有限的非负数，收到 {self.t_seconds!r}")
        self.job_id = str(self.job_id)
        self.camera_id = str(self.camera_id)
        if self.image_path is not None:
            self.image_path = str(self.image_path)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "camera_id": self.camera_id,
            "frame_no": self.frame_no,
            "t_seconds": self.t_seconds,
            "image_path": self.image_path,
            "meta": dict(self.meta),
        }

    @classmethod
    def from_any(
        cls, raw: Any, *, camera_id: str = "cam-0", job_id: Optional[str] = None,
        position: Optional[int] = None,
    ) -> "FrameJob":
        """把 list/dict/tuple 归一化成 FrameJob（兼容 r876 sample_frames / grab_frames）。

        两元组 ``(t_seconds, image_path)`` 不带帧号：JobRuntime._feed 用 position 补
        序号；直接调用 from_any 仍默认 0（单个任务）。要显式帧号请用 3 元组或 dict。
        """
        if isinstance(raw, FrameJob):
            return raw
        if isinstance(raw, Mapping):
            frame_no = raw.get("frame_no", raw.get("index", raw.get("frame_index")))
            t = raw.get("t_seconds", raw.get("t", raw.get("timestamp")))
            path = raw.get("image_path", raw.get("frame_path", raw.get("path")))
            if frame_no is None:
                raise KeyError("帧数据缺少 frame_no/index/frame_index")
            if t is None:
                raise KeyError("帧数据缺少 t_seconds/t/timestamp")
            cam = raw.get("camera_id", camera_id)
            return cls(
                job_id=job_id or str(raw.get("job_id") or f"{cam}-{frame_no}"),
                camera_id=str(cam),
                frame_no=int(frame_no),
                t_seconds=float(t),
                image_path=path,
                meta=dict(raw.get("meta") or {}),
            )
        if isinstance(raw, (tuple, list)):
            if len(raw) == 2:  # (t_seconds, image_path)
                t, path, frame_no = raw[0], raw[1], 0 if position is None else int(position)
            elif len(raw) >= 3:  # (frame_no, t_seconds, image_path)
                frame_no, t, path = raw[0], raw[1], raw[2]
            else:
                raise TypeError(f"帧元组长度不支持：{raw!r}")
            return cls(
                job_id=job_id or f"{camera_id}-{frame_no}",
                camera_id=camera_id,
                frame_no=int(frame_no),
                t_seconds=float(t),
                image_path=None if path is None else str(path),
            )
        raise TypeError(f"无法识别的帧数据：{type(raw).__name__}")


def _normalize_risk_types(value: Any) -> Tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        value = [value]
    try:
        items = list(value)
    except TypeError:
        return ()
    out: List[str] = []
    for item in items:
        text = str(item).strip()
        if text and text not in out:
            out.append(text)
    return tuple(out)


@dataclass
class FrameResult:
    """一帧的分析结果。

    `ok=False` 表示**没看清/失败**，不是「无风险」；时间线合并时两者必须区分。
    `skipped=True` 是重排缓冲生成的占位结果（超时/缺帧），没有经过模型。
    """

    frame_no: int
    ok: bool = True
    risk_types: Tuple[str, ...] = ()
    status: str = "ok"
    confidence: float = 0.0
    error: Optional[str] = None
    skipped: bool = False
    skip_reason: Optional[str] = None
    job_id: Optional[str] = None
    camera_id: Optional[str] = None
    t_seconds: Optional[float] = None
    latency_s: float = 0.0
    attempts: int = 1
    extras: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if isinstance(self.frame_no, bool) or not isinstance(self.frame_no, int):
            raise TypeError("frame_no 必须是整数")
        self.risk_types = _normalize_risk_types(self.risk_types)
        self.ok = bool(self.ok)
        if self.t_seconds is not None:
            self.t_seconds = float(self.t_seconds)
        try:
            self.confidence = float(self.confidence)
        except (TypeError, ValueError):
            self.confidence = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "frame_no": self.frame_no,
            "ok": self.ok,
            "risk_types": list(self.risk_types),
            "status": self.status,
            "confidence": round(float(self.confidence), 4),
            "error": self.error,
            "skipped": self.skipped,
            "skip_reason": self.skip_reason,
            "job_id": self.job_id,
            "camera_id": self.camera_id,
            "t_seconds": None if self.t_seconds is None else round(float(self.t_seconds), 4),
            "latency_s": round(float(self.latency_s), 4),
            "attempts": int(self.attempts),
            "extras": dict(self.extras),
        }

    @classmethod
    def from_any(cls, raw: Any) -> "FrameResult":
        if isinstance(raw, FrameResult):
            return raw
        if isinstance(raw, Mapping):
            known = {
                "frame_no",
                "ok",
                "risk_types",
                "status",
                "confidence",
                "error",
                "skipped",
                "skip_reason",
                "job_id",
                "camera_id",
                "t_seconds",
                "latency_s",
                "attempts",
                "extras",
            }
            data = {key: value for key, value in raw.items() if key in known}
            extra = dict(raw.get("extras") or {})
            extra.update({key: value for key, value in raw.items() if key not in known})
            data["extras"] = extra
            if "frame_no" not in data:
                raise KeyError("结果缺少 frame_no")
            return cls(**data)
        raise TypeError(f"无法识别的结果类型：{type(raw).__name__}")


def _coerce_result(job: FrameJob, raw: Any, attempts: int = 1) -> FrameResult:
    """把 analyze_fn 的返回值归一化成 FrameResult，并补齐任务侧字段。"""
    if raw is None:
        return FrameResult(
            frame_no=job.frame_no,
            ok=False,
            error="analyze_fn 返回 None",
            job_id=job.job_id,
            camera_id=job.camera_id,
            t_seconds=job.t_seconds,
            attempts=attempts,
        )
    if isinstance(raw, FrameResult):
        result = raw
    elif isinstance(raw, Mapping):
        # worker 返回的 dict 可以不带 frame_no/job_id——任务侧字段由 job 补齐
        data = dict(raw)
        data.setdefault("frame_no", job.frame_no)
        result = FrameResult.from_any(data)
    elif isinstance(raw, (list, tuple, set, frozenset)) and all(
        isinstance(item, str) for item in raw
    ):
        result = FrameResult(frame_no=job.frame_no, risk_types=tuple(raw))
    else:
        return FrameResult(
            frame_no=job.frame_no,
            ok=False,
            error=f"无法解析 analyze_fn 返回值：{type(raw).__name__}",
            job_id=job.job_id,
            camera_id=job.camera_id,
            t_seconds=job.t_seconds,
            attempts=attempts,
        )

    if result.frame_no != job.frame_no:
        # 结果自报的序号与任务不一致时，以任务为准（防止 worker 串结果）。
        result.extras.setdefault("reported_frame_no", result.frame_no)
        result.frame_no = job.frame_no
    result.job_id = result.job_id or job.job_id
    result.camera_id = result.camera_id or job.camera_id
    if result.t_seconds is None:
        result.t_seconds = job.t_seconds
    result.attempts = max(int(result.attempts or 1), int(attempts or 1))
    return result


# ================================================================ 重排缓冲
class ReorderBuffer:
    """按 `frame_no` 收结果，只按连续前缀发射。

    - 重复序号（含已发射过的旧序号）先到为准，后来的记 duplicates/dropped；
    - 缺口不阻塞：`window` 超限时强制跳到最小 pending 序号，缺的帧记 gap_skips；
    - 超时不阻塞：`tick()` 把等待超过 `stale_after_s` 的 pending 结果换成 skip 占位，
      并为「下一号本身缺席」的缺口补 stale_timeout 占位（从更晚结果首次出现时计时）；
    - `flush()` 在流结束时把剩余 pending 和缺口一次性发射完（缺口标 missing_at_flush）。
    """

    def __init__(
        self,
        *,
        start_frame_no: int = 0,
        window: int = DEFAULT_WINDOW,
        stale_after_s: Optional[float] = DEFAULT_STALE_AFTER_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if isinstance(start_frame_no, bool) or not isinstance(start_frame_no, int):
            raise TypeError("start_frame_no 必须是整数")
        self.next_frame_no = int(start_frame_no)
        self.window = max(1, int(window))
        self.stale_after_s = None if stale_after_s is None else max(0.0, float(stale_after_s))
        self._clock = clock
        self._pending: Dict[int, Tuple[FrameResult, float]] = {}
        self._emitted = 0
        self._emitted_skips = 0
        self._dropped = 0
        self._duplicates = 0
        self._stale_skips = 0
        self._gap_skips = 0
        self._received = 0
        self._flushed = False
        # 下一号缺席时，从「首次出现更晚的 pending 结果」开始计等待；超时后补 skip 占位。
        self._gap_wait_since: Optional[float] = None

    # --- 输入 -------------------------------------------------------------
    def push(self, result: Any) -> List[FrameResult]:
        """收一个结果，返回本次可发射的连续前缀（可能为空）。"""
        res = FrameResult.from_any(result)
        now = self._clock()
        self._received += 1
        frame_no = int(res.frame_no)
        if frame_no < self.next_frame_no or frame_no in self._pending:
            self._duplicates += 1
            self._dropped += 1
            return []
        self._pending[frame_no] = (res, now)
        out = self._drain(now)
        self._sync_gap_wait(now)
        return out

    def skip(self, frame_no: int, reason: str = "skipped", t_seconds: Optional[float] = None) -> List[FrameResult]:
        """显式把一个帧号标成 skip（例如上游告诉我这帧丢了）。"""
        frame_no = int(frame_no)
        now = self._clock()
        if frame_no < self.next_frame_no:
            self._dropped += 1
            return []
        t = float(t_seconds) if t_seconds is not None else None
        existing = self._pending.get(frame_no)
        if existing is not None:
            t = t if t is not None else existing[0].t_seconds
            job_id = existing[0].job_id
            camera_id = existing[0].camera_id
        else:
            job_id = camera_id = None
        self._pending[frame_no] = (
            FrameResult(
                frame_no=frame_no,
                ok=False,
                skipped=True,
                skip_reason=reason,
                job_id=job_id,
                camera_id=camera_id,
                t_seconds=t,
            ),
            now,
        )
        out = self._drain(now)
        self._sync_gap_wait(now)
        return out

    def tick(self, now: Optional[float] = None) -> List[FrameResult]:
        """把等待超时的 pending 结果与缺席的下一号换成 skip 占位，并继续发射前缀。"""
        now = self._clock() if now is None else float(now)
        if self.stale_after_s is None:
            out = self._drain(now)
            self._sync_gap_wait(now)
            return out
        changed = False
        for frame_no in list(self._pending.keys()):
            res, added_at = self._pending[frame_no]
            if res.skipped:
                continue
            if now - added_at < self.stale_after_s:
                continue
            self._pending[frame_no] = (
                FrameResult(
                    frame_no=frame_no,
                    ok=False,
                    skipped=True,
                    skip_reason="stale_timeout",
                    job_id=res.job_id,
                    camera_id=res.camera_id,
                    t_seconds=res.t_seconds,
                ),
                added_at,
            )
            self._stale_skips += 1
            self._dropped += 1
            changed = True
        # r896 RT-01：next_frame_no 本身缺失时不会出现在 _pending 里，旧 tick 只扫
        # _pending，缺口要等 window 溢出/flush 才推进。这里在「已有更晚结果在等」
        # 且缺口已等待 >= stale_after_s 时，把 next_frame_no..min(pending)-1 补成
        # skip 占位（t_seconds=None，不编造源时间），让前缀继续走。
        if self._pending and self.next_frame_no not in self._pending:
            if self._gap_wait_since is None:
                self._gap_wait_since = now
            if now - self._gap_wait_since >= self.stale_after_s:
                target = min(self._pending)
                for frame_no in range(self.next_frame_no, target):
                    self._pending[frame_no] = (
                        FrameResult(
                            frame_no=frame_no,
                            ok=False,
                            skipped=True,
                            skip_reason="stale_timeout",
                            t_seconds=None,
                        ),
                        now,
                    )
                    self._stale_skips += 1
                    self._dropped += 1
                    changed = True
        if changed or self._pending:
            out = self._drain(now)
        else:
            out = []
        self._sync_gap_wait(now)
        return out

    def flush(self) -> List[FrameResult]:
        """流结束：把剩余 pending 与缺口全部按序发射（缺口标 missing_at_flush）。"""
        if self._flushed:
            return []
        self._flushed = True
        out: List[FrameResult] = []
        if self._pending:
            last = max(self._pending)
            for frame_no in range(self.next_frame_no, last + 1):
                if frame_no in self._pending:
                    continue
                self._pending[frame_no] = (
                    FrameResult(
                        frame_no=frame_no,
                        ok=False,
                        skipped=True,
                        skip_reason="missing_at_flush",
                        t_seconds=None,
                    ),
                    self._clock(),
                )
                self._gap_skips += 1
                self._dropped += 1
            out.extend(self._drain())
        return out

    # --- 发射 -------------------------------------------------------------
    def _drain(self, now: Optional[float] = None) -> List[FrameResult]:
        out: List[FrameResult] = []
        moved = False
        while True:
            while self.next_frame_no in self._pending:
                res, _added_at = self._pending.pop(self.next_frame_no)
                if res.skipped:
                    self._emitted_skips += 1
                else:
                    self._emitted += 1
                out.append(res)
                self.next_frame_no += 1
                moved = True
            if len(self._pending) > self.window:
                target = min(self._pending)
                gaps = target - self.next_frame_no
                if gaps > 0:
                    self._gap_skips += gaps
                    self._dropped += gaps
                self.next_frame_no = target
                moved = True
                continue
            break
        if moved:
            self._gap_wait_since = None
        return out

    def _sync_gap_wait(self, now: float) -> None:
        """维护「下一号缺席」的等待起点：只在确有更晚结果等待时计时。"""
        if self._pending and self.next_frame_no not in self._pending:
            if self._gap_wait_since is None:
                self._gap_wait_since = now
        else:
            self._gap_wait_since = None

    # --- 观测 -------------------------------------------------------------
    @property
    def pending_count(self) -> int:
        return len(self._pending)

    def stats(self) -> Dict[str, Any]:
        return {
            "emitted": self._emitted,
            "emitted_skips": self._emitted_skips,
            "pending": len(self._pending),
            "dropped": self._dropped,
            "duplicates": self._duplicates,
            "stale_skips": self._stale_skips,
            "gap_skips": self._gap_skips,
            "received": self._received,
            "next_frame_no": self.next_frame_no,
            "window": self.window,
        }


# ================================================================ 并发公式与自适应策略
def workers_from_bench(
    latency_p95_s: float,
    target_fps: float = DEFAULT_TARGET_FPS,
    safety: float = DEFAULT_SAFETY,
    cap: int = DEFAULT_CAP,
    min_workers: int = DEFAULT_MIN_WORKERS,
) -> int:
    """按实测 p95 延迟算起始并发：`ceil(p95 * target_fps * safety)`，夹到 [min, cap]。

    依据 r876 实测（DS latest：8 并发 1.042 FPS、12 并发 1.247 FPS → p95 约 9.6s 时
    8~12 路才够 1 FPS）：要达到 1 FPS，并发必须 ≥ 单帧延迟（秒）× 1 FPS；
    safety=1.5 是给长尾留的余量。p95=9.9、1 FPS → ceil(14.85)=15；p95=1 → 2。
    """
    try:
        latency = float(latency_p95_s)
        fps = float(target_fps)
        factor = float(safety)
    except (TypeError, ValueError) as exc:
        raise TypeError("latency_p95_s/target_fps/safety 必须是数字") from exc
    if not math.isfinite(latency) or latency <= 0:
        raise ValueError(f"latency_p95_s 必须是有限正数，收到 {latency_p95_s!r}")
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError(f"target_fps 必须是有限正数，收到 {target_fps!r}")
    if not math.isfinite(factor) or factor < 1.0:
        raise ValueError(f"safety 必须 >= 1.0，收到 {safety!r}")
    if isinstance(cap, bool) or int(cap) < 1:
        raise ValueError(f"cap 必须 >= 1，收到 {cap!r}")
    cap = int(cap)
    min_workers = max(1, min(int(min_workers), cap))
    needed = int(math.ceil(latency * fps * factor - 1e-9))
    return max(min_workers, min(cap, needed))


class AdaptivePolicy:
    """纯决策：看滞后趋势/积压/空闲，决定加一个 worker、减一个、还是不动。

    单独拆出来是为了可测：不需要真线程，喂 `observe(now=..., queue_len=..., lag_s=...)`
    就能复现「滞后持续涨 → 加」「长时间空闲 → 减」。真正的线程增减由 `AdaptivePool` 执行。
    """

    def __init__(
        self,
        *,
        min_workers: int = DEFAULT_MIN_WORKERS,
        cap: int = DEFAULT_CAP,
        target_fps: float = DEFAULT_TARGET_FPS,
        safety: float = DEFAULT_SAFETY,
        scale_interval_s: float = DEFAULT_SCALE_INTERVAL_S,
        lag_growth_ratio: float = 1.15,
        lag_growth_floor_s: float = 0.5,
        backlog_factor: float = 2.0,
        idle_rounds: int = 2,
        latency_alpha: float = 0.3,
    ) -> None:
        if int(cap) < 1:
            raise ValueError("cap 必须 >= 1")
        self.cap = int(cap)
        self.min_workers = max(1, min(int(min_workers), self.cap))
        self.target_fps = max(1e-6, float(target_fps))
        self.safety = max(1.0, float(safety))
        self.scale_interval_s = max(1e-3, float(scale_interval_s))
        self.lag_growth_ratio = max(1.0, float(lag_growth_ratio))
        self.lag_growth_floor_s = max(0.0, float(lag_growth_floor_s))
        self.backlog_factor = max(1.0, float(backlog_factor))
        self.idle_rounds = max(1, int(idle_rounds))
        self.latency_alpha = min(1.0, max(0.01, float(latency_alpha)))
        self._last_at: Optional[float] = None
        self._prev_lag: Optional[float] = None
        self._idle_streak = 0
        self._latency_ema: Optional[float] = None

    def _ema(self, latency_s: Optional[float]) -> Optional[float]:
        if latency_s is None:
            return self._latency_ema
        try:
            value = float(latency_s)
        except (TypeError, ValueError):
            return self._latency_ema
        if not math.isfinite(value) or value <= 0:
            return self._latency_ema
        if self._latency_ema is None:
            self._latency_ema = value
        else:
            self._latency_ema = (1.0 - self.latency_alpha) * self._latency_ema + self.latency_alpha * value
        return self._latency_ema

    def observe(
        self,
        *,
        now: float,
        queue_len: int,
        in_flight: int,
        workers: int,
        lag_s: Optional[float] = None,
        latency_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        """每 `scale_interval_s` 一次的决策；间隔内返回 hold（reason=interval）。

        返回 dict：action/workers/reason/lag_s/queue_len/in_flight/latency_ema/desired_workers。
        """
        now = float(now)
        workers = max(self.min_workers, min(self.cap, int(workers)))
        queue_len = max(0, int(queue_len))
        in_flight = max(0, int(in_flight))
        lag = None if lag_s is None else max(0.0, float(lag_s))
        ema = self._ema(latency_s)

        base: Dict[str, Any] = {
            "action": "hold",
            "workers": workers,
            "target_workers": workers,
            "reason": "",
            "lag_s": None if lag is None else round(lag, 4),
            "queue_len": queue_len,
            "in_flight": in_flight,
            "latency_ema": None if ema is None else round(ema, 4),
            "desired_workers": None,
            "now": now,
        }

        if self._last_at is not None and now - self._last_at < self.scale_interval_s:
            base["reason"] = "interval"
            return base
        interval_elapsed = self._last_at is not None
        self._last_at = now

        prev_lag = self._prev_lag
        self._prev_lag = lag

        lag_rising = bool(
            lag is not None
            and prev_lag is not None
            and lag >= prev_lag * self.lag_growth_ratio
            and lag >= self.lag_growth_floor_s
        )
        backlog_heavy = queue_len >= max(1, int(math.ceil(self.backlog_factor * workers)))
        desired = None
        if ema is not None:
            desired = workers_from_bench(ema, self.target_fps, self.safety, self.cap, self.min_workers)
            base["desired_workers"] = desired
        latency_short = desired is not None and desired > workers and queue_len > 0

        idle = queue_len == 0 and in_flight < workers

        # r889 (AUDIT_CODE_r883 P2-1): 先处理空闲降并发，再处理 cap 拦截。
        # 旧逻辑在 workers >= cap 时先 return，导致升到 cap 后 _idle_streak 虽然
        # 在涨，却永远走不到下面的 decrease 分支。
        if idle:
            self._idle_streak += 1
            if interval_elapsed and self._idle_streak >= self.idle_rounds and workers > self.min_workers:
                base.update(
                    action="decrease",
                    target_workers=max(self.min_workers, workers - 1),
                    reason="idle",
                )
                self._idle_streak = 0
                return base
            base["reason"] = "cap" if workers >= self.cap else "idle_pending"
            return base

        if workers >= self.cap:
            base["reason"] = "cap"
            self._idle_streak = 0
            return base

        if queue_len > 0 and (lag_rising or backlog_heavy or latency_short):
            reasons = []
            if lag_rising:
                reasons.append("lag_rising")
            if backlog_heavy:
                reasons.append("backlog")
            if latency_short:
                reasons.append("latency_short")
            base.update(
                action="increase",
                target_workers=min(self.cap, workers + 1),
                reason="+".join(reasons),
            )
            self._idle_streak = 0
            return base

        self._idle_streak = 0
        base["reason"] = "steady"
        return base


def _percentile(values: Sequence[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * max(0.0, min(1.0, q))
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


# ================================================================ 自适应线程池
class AdaptivePool:
    """线程数可增可减的帧分析池。

    - 起点 `workers`，硬上限 `cap`、下限 `min_workers`；
    - 每次任务完成 / 提交 / 观察线程 tick 时按 `AdaptivePolicy` 复评（受
      `scale_interval_s` 限频），只做 +1 / -1，避免抖动；
    - `analyze_fn(job)` 抛异常时按 `max_retries` 重试，最终失败产出 `FrameResult(ok=False)`；
    - `analyze_fn(job)` 单次尝试超过 `job_timeout_s`（默认 120s）→ 该帧 `status="timeout"`、
      worker 归还（挂死的调用在 daemon 辅助线程里被放弃；线程不能硬杀）；
    - `stop()` 清空未开始的队列（计入 dropped），并让在飞等待立即返回 cancelled 结果。
    """

    def __init__(
        self,
        analyze_fn: Callable[[FrameJob], Any],
        *,
        workers: int = DEFAULT_WORKERS,
        min_workers: int = DEFAULT_MIN_WORKERS,
        cap: int = DEFAULT_CAP,
        target_fps: float = DEFAULT_TARGET_FPS,
        safety: float = DEFAULT_SAFETY,
        scale_interval_s: float = DEFAULT_SCALE_INTERVAL_S,
        max_retries: int = 1,
        job_timeout_s: Optional[float] = DEFAULT_JOB_TIMEOUT_S,
        on_result: Optional[Callable[[FrameResult], None]] = None,
        lag_provider: Optional[Callable[[], float]] = None,
        policy: Optional[AdaptivePolicy] = None,
        clock: Callable[[], float] = time.monotonic,
        name: str = "r882-pool",
    ) -> None:
        if not callable(analyze_fn):
            raise TypeError("analyze_fn 必须可调用")
        if int(cap) < 1:
            raise ValueError("cap 必须 >= 1")
        self.cap = int(cap)
        self.min_workers = max(1, min(int(min_workers), self.cap))
        self._target = max(self.min_workers, min(int(workers), self.cap))
        self._start_workers = self._target
        self.max_retries = max(0, int(max_retries))
        if job_timeout_s is None:
            self.job_timeout_s: Optional[float] = None
        else:
            timeout = float(job_timeout_s)
            if not math.isfinite(timeout) or timeout <= 0:
                raise ValueError("job_timeout_s 必须是有限正数或 None")
            self.job_timeout_s = timeout
        self._fn = analyze_fn
        self._on_result = on_result
        self._lag_provider = lag_provider
        self._clock = clock
        self.name = name
        self._policy = policy or AdaptivePolicy(
            min_workers=self.min_workers,
            cap=self.cap,
            target_fps=target_fps,
            safety=safety,
            scale_interval_s=scale_interval_s,
        )
        self._cond = threading.Condition()
        # RT-04: observe/set_workers 的读-改-写必须串行，_latencies 只在 _cond 内读写。
        self._scale_lock = threading.Lock()
        self._queue: Deque[FrameJob] = deque()
        self._threads: Dict[int, threading.Thread] = {}
        self._next_idx = 0
        self._exit_tokens = 0
        self._in_flight = 0
        self._closed = False
        self._started = False
        self._submitted = 0
        self._completed = 0
        self._retries = 0
        self._failures = 0
        self._timeouts = 0
        self._cancelled = 0
        self._dropped = 0
        self._latencies: Deque[float] = deque(maxlen=512)
        self._peak_workers = self._target
        self.decisions: Deque[Dict[str, Any]] = deque(maxlen=256)
        self._watch_stop = threading.Event()
        self._watch_thread: Optional[threading.Thread] = None
        # stop()/close(drain=False) 置位：让正在等 analyze_fn 的 worker 立刻放弃等待。
        self._abort_event = threading.Event()

    # --- 生命周期 ---------------------------------------------------------
    def start(self) -> "AdaptivePool":
        with self._cond:
            if self._started:
                return self
            self._started = True
            self._closed = False
            self._spawn_locked()
            self._cond.notify_all()
        self._watch_thread = threading.Thread(
            target=self._watch_scale, name=f"{self.name}-scale", daemon=True
        )
        self._watch_thread.start()
        return self

    def submit(self, job: FrameJob) -> bool:
        """入队一个任务；池已关闭或队列已满（不会发生，队列无界）返回 False。"""
        if not isinstance(job, FrameJob):
            with self._cond:
                position = self._submitted
            job = FrameJob.from_any(job, position=position)
        if not self._started:
            self.start()
        with self._cond:
            if self._closed:
                return False
            self._queue.append(job)
            self._submitted += 1
            self._cond.notify_all()
        self._maybe_scale()
        return True

    @property
    def workers(self) -> int:
        with self._cond:
            return self._target

    @property
    def running_workers(self) -> int:
        with self._cond:
            return len(self._threads)

    @property
    def queue_len(self) -> int:
        with self._cond:
            return len(self._queue)

    @property
    def in_flight(self) -> int:
        with self._cond:
            return self._in_flight

    def set_workers(self, count: int) -> int:
        """显式设置目标并发（夹到 [min, cap]），返回实际目标值。"""
        with self._cond:
            target = max(self.min_workers, min(self.cap, int(count)))
            if target == self._target:
                return self._target
            self._target = target
            self._peak_workers = max(self._peak_workers, target)
            self._exit_tokens = max(0, len(self._threads) - target)
            self._spawn_locked()
            self._cond.notify_all()
            return self._target

    def _spawn_locked(self) -> None:
        while len(self._threads) < self._target:
            idx = self._next_idx
            self._next_idx += 1
            thread = threading.Thread(
                target=self._worker, args=(idx,), name=f"{self.name}-w{idx}", daemon=True
            )
            self._threads[idx] = thread
            thread.start()

    def _worker(self, idx: int) -> None:
        try:
            while True:
                with self._cond:
                    if self._exit_tokens > 0:
                        self._exit_tokens -= 1
                        self._threads.pop(idx, None)
                        return
                    while not self._queue and not self._closed:
                        self._cond.wait(0.1)
                        if self._exit_tokens > 0:
                            self._exit_tokens -= 1
                            self._threads.pop(idx, None)
                            return
                    if self._closed and not self._queue:
                        self._threads.pop(idx, None)
                        return
                    job = self._queue.popleft()
                    self._in_flight += 1
                started = self._clock()
                result = self._analyze(job)
                latency = self._clock() - started
                result.latency_s = round(latency, 4)
                with self._cond:
                    self._in_flight -= 1
                    self._completed += 1
                    self._latencies.append(latency)
                    if not result.ok and not result.skipped:
                        self._failures += 1
                    if result.status == "timeout":
                        self._timeouts += 1
                    elif result.status == "cancelled":
                        self._cancelled += 1
                    self._retries += max(0, result.attempts - 1)
                    self._cond.notify_all()
                if self._on_result is not None:
                    try:
                        self._on_result(result)
                    except Exception:  # noqa: BLE001 - 消费者回调坏了不许拖垮调度
                        pass
                try:
                    self._maybe_scale()
                except Exception:  # noqa: BLE001 - 自适应失败不许弄死 worker 线程
                    pass
        finally:
            with self._cond:
                self._threads.pop(idx, None)

    def _analyze(self, job: FrameJob) -> FrameResult:
        attempt = 0
        last_error: Optional[str] = None
        while True:
            attempt += 1
            kind, payload = self._run_attempt(job)
            if kind == "ok":
                try:
                    return _coerce_result(job, payload, attempts=attempt)
                except Exception as exc:  # noqa: BLE001 - 单帧失败不能拖垮整条流
                    last_error = f"{type(exc).__name__}: {exc}"[:400]
                    if attempt > self.max_retries:
                        return FrameResult(
                            frame_no=job.frame_no,
                            ok=False,
                            error=last_error,
                            job_id=job.job_id,
                            camera_id=job.camera_id,
                            t_seconds=job.t_seconds,
                            attempts=attempt,
                        )
                    continue
            if kind == "timeout":
                # r896 RT-03: 超时不重试（再等一次只会把挂死拉长一倍）；worker 槽立即归还。
                return FrameResult(
                    frame_no=job.frame_no,
                    ok=False,
                    status="timeout",
                    error=f"analyze timeout after {self.job_timeout_s}s",
                    job_id=job.job_id,
                    camera_id=job.camera_id,
                    t_seconds=job.t_seconds,
                    attempts=attempt,
                    extras={"timeout": True},
                )
            if kind == "cancelled":
                return FrameResult(
                    frame_no=job.frame_no,
                    ok=False,
                    status="cancelled",
                    error="cancelled by pool.stop()",
                    job_id=job.job_id,
                    camera_id=job.camera_id,
                    t_seconds=job.t_seconds,
                    attempts=attempt,
                    extras={"cancelled": True},
                )
            exc = payload
            last_error = f"{type(exc).__name__}: {exc}"[:400]
            if attempt > self.max_retries:
                return FrameResult(
                    frame_no=job.frame_no,
                    ok=False,
                    error=last_error,
                    job_id=job.job_id,
                    camera_id=job.camera_id,
                    t_seconds=job.t_seconds,
                    attempts=attempt,
                )

    def _run_attempt(self, job: FrameJob) -> Tuple[str, Any]:
        """跑一次 analyze_fn；超时/stop 时放弃等待（挂死调用留在 daemon 辅助线程里）。

        返回 ``("ok", raw) / ("error", exc) / ("timeout", None) / ("cancelled", None)``。
        线程不能硬杀，所以放弃后辅助线程可能仍存活到它自己返回；worker 槽已归还。
        """
        # R11-CORE-01：job_timeout_s=None 也走 daemon helper + 轮询 _abort_event，
        # 否则 stop() 打不断在飞的同步调用（run() 永久挂起）。
        box: Dict[str, Any] = {}
        done = threading.Event()

        def target() -> None:
            try:
                box["value"] = self._fn(job)
            except BaseException as exc:  # noqa: BLE001 - 交回 worker 归并
                box["exc"] = exc
            finally:
                done.set()

        helper = threading.Thread(target=target, name=f"{self.name}-call", daemon=True)
        try:
            helper.start()
        except Exception as exc:  # noqa: BLE001 - 起不了线程按普通失败重试
            return ("error", exc)
        deadline = None if self.job_timeout_s is None else time.monotonic() + float(self.job_timeout_s)
        while True:
            remaining = 0.05 if deadline is None else deadline - time.monotonic()
            if remaining <= 0:
                if done.is_set():
                    break
                return ("timeout", None)
            if done.wait(min(remaining, 0.05)):
                break
            if self._abort_event.is_set():
                return ("cancelled", None)
            if done.is_set():
                break
        if "exc" in box:
            return ("error", box["exc"])
        return ("ok", box.get("value"))

    # --- 复评 -------------------------------------------------------------
    def _watch_scale(self) -> None:
        interval = max(0.02, self._policy.scale_interval_s / 2.0)
        while not self._watch_stop.wait(interval):
            if self._closed:
                return
            try:
                self._maybe_scale()
            except Exception:  # noqa: BLE001 - 自适应失败不许影响在跑的任务
                pass

    def _proxy_lag(self, queue_len: int, in_flight: int) -> float:
        with self._cond:
            latencies = list(self._latencies)
            workers = max(1, self._target)
        ema = _percentile(latencies, 0.5) or self._policy._latency_ema or (1.0 / self._policy.target_fps)
        return max(0.0, (queue_len + in_flight) * float(ema) / workers)

    def _maybe_scale(self) -> Optional[Dict[str, Any]]:
        with self._scale_lock:
            return self._maybe_scale_serialized()

    def _maybe_scale_serialized(self) -> Optional[Dict[str, Any]]:
        with self._cond:
            if self._closed or not self._started:
                return None
            workers = self._target
            queue_len = len(self._queue)
            in_flight = self._in_flight
            latency = _percentile(list(self._latencies), 0.5) if self._latencies else None
        lag: Optional[float]
        if self._lag_provider is not None:
            try:
                lag = float(self._lag_provider())
            except Exception:  # noqa: BLE001
                lag = None
        else:
            lag = self._proxy_lag(queue_len, in_flight)
        decision = self._policy.observe(
            now=self._clock(),
            queue_len=queue_len,
            in_flight=in_flight,
            workers=workers,
            lag_s=lag,
            latency_s=latency,
        )
        if decision["action"] == "increase" and workers < self.cap:
            self.set_workers(workers + 1)
            self.decisions.append(decision)
        elif decision["action"] == "decrease" and workers > self.min_workers:
            self.set_workers(workers - 1)
            self.decisions.append(decision)
        return decision

    # --- 收尾与观测 -------------------------------------------------------
    def drain(self, timeout: Optional[float] = None) -> bool:
        """等队列与在飞任务都清空；返回是否在超时前完成。"""
        deadline = None if timeout is None else self._clock() + float(timeout)
        with self._cond:
            while self._queue or self._in_flight:
                if deadline is None:
                    self._cond.wait(0.05)
                    continue
                remaining = deadline - self._clock()
                if remaining <= 0:
                    return False
                self._cond.wait(min(0.05, remaining))
        return True

    def close(self, timeout: float = 10.0, *, drain: bool = False) -> bool:
        """关闭池：清空未开始队列（计入 dropped），等已在飞的任务返回。"""
        if drain:
            drained = self.drain(timeout=timeout)
            if not drained:
                # drain 超时也不能无限等：让在飞尝试放弃（job_timeout_s=None 时的兜底）。
                self._abort_event.set()
        else:
            # stop()/close() 立即取消在飞等待，worker 会产出 status=cancelled。
            self._abort_event.set()
        with self._cond:
            self._closed = True
            self._dropped += len(self._queue)
            self._queue.clear()
            self._exit_tokens = 0
            self._cond.notify_all()
        self._watch_stop.set()
        if self._watch_thread is not None:
            self._watch_thread.join(max(0.05, min(2.0, float(timeout))))
        deadline = self._clock() + max(0.1, float(timeout))
        current = threading.current_thread()
        called_from_worker = any(thread is current for thread in list(self._threads.values()))
        for thread in list(self._threads.values()):
            if thread is current:
                # RT-10: on_progress 回调里 stop()/close() 会从 worker 调进来；
                # join 自己会抛 RuntimeError，跳过它，当前 worker 返回后自行退出。
                continue
            if called_from_worker:
                # 其他 worker 可能正等 _progress_lock（当前 worker 的 on_progress
                # 还持着它）→ 在 worker 里 join 它们会等满 timeout/死锁。让它们
                # 看到 _closed 后自行退出，由 run() 线程的最后一次 close 收尾。
                continue
            thread.join(max(0.0, deadline - self._clock()))
        return not any(
            thread.is_alive()
            for thread in list(self._threads.values())
            if thread is not current
        )

    def stop(self, timeout: float = 10.0) -> bool:
        return self.close(timeout=timeout)

    def latency_stats(self) -> Dict[str, Optional[float]]:
        with self._cond:
            values = list(self._latencies)
        mean = sum(values) / len(values) if values else None
        return {
            "count": len(values),
            "mean_s": None if mean is None else round(mean, 4),
            "p50_s": _rounded(_percentile(values, 0.5)),
            "p95_s": _rounded(_percentile(values, 0.95)),
            "max_s": round(max(values), 4) if values else None,
        }

    def stats(self) -> Dict[str, Any]:
        with self._cond:
            workers = self._target
            running = len(self._threads)
            queue_len = len(self._queue)
            in_flight = self._in_flight
        return {
            "workers": workers,
            "workers_start": self._start_workers,
            "workers_peak": max(self._peak_workers, running, workers),
            "running_workers": running,
            "queue": queue_len,
            "in_flight": in_flight,
            "submitted": self._submitted,
            "completed": self._completed,
            "retries": self._retries,
            "failures": self._failures,
            "timeouts": self._timeouts,
            "cancelled": self._cancelled,
            "dropped": self._dropped,
            "latency": self.latency_stats(),
            "closed": self._closed,
        }


def _rounded(value: Optional[float], digits: int = 4) -> Optional[float]:
    return None if value is None else round(float(value), digits)


# ================================================================ 运行时
class JobRuntime:
    """帧级流式调度运行时：reader → 任务队列 → 自适应并发 → 重排缓冲 → 有序时间线。

    典型用法（监控流）::

        runtime = JobRuntime(analyze_fn, workers=workers_from_bench(9.9), cap=16)
        thread = threading.Thread(target=runtime.run, args=(frame_iterator,))
        thread.start()
        ...  # 别处轮询 runtime.progress() 或写 SSE
        runtime.stop()  # 用户点停止

    返回的 dict 里 `frames` 已按 `frame_no` 有序（含 skip 占位），`summary` 是计数汇总，
    `progress` 是收尾时的快照。
    """

    def __init__(
        self,
        analyze_fn: Callable[[FrameJob], Any],
        *,
        workers: int = DEFAULT_WORKERS,
        min_workers: int = DEFAULT_MIN_WORKERS,
        cap: int = DEFAULT_CAP,
        target_fps: float = DEFAULT_TARGET_FPS,
        safety: float = DEFAULT_SAFETY,
        window: int = DEFAULT_WINDOW,
        stale_after_s: Optional[float] = DEFAULT_STALE_AFTER_S,
        scale_interval_s: float = DEFAULT_SCALE_INTERVAL_S,
        max_retries: int = 1,
        job_timeout_s: Optional[float] = DEFAULT_JOB_TIMEOUT_S,
        max_frames: Optional[int] = None,
        max_cost_usd: Optional[float] = None,
        cost_per_frame_usd: float = 0.0,
        on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
        progress_interval_s: float = 0.0,
        lag_window_s: float = 60.0,
        retain_frames: Optional[int] = DEFAULT_RETAIN_FRAMES,
        job_id: Optional[str] = None,
        camera_id: str = "cam-0",
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not callable(analyze_fn):
            raise TypeError("analyze_fn 必须可调用")
        self.analyze_fn = analyze_fn
        self.camera_id = str(camera_id)
        self.job_id = str(job_id) if job_id else f"{self.camera_id}-{int(time.time())}"
        self._clock = clock
        self._window = max(1, int(window))
        self._stale_after_s = stale_after_s
        self._max_frames = max(1, int(max_frames)) if max_frames is not None else None
        self._max_cost_usd = None if max_cost_usd is None else max(0.0, float(max_cost_usd))
        self._cost_per_frame_usd = max(0.0, float(cost_per_frame_usd))
        self._on_progress = on_progress
        self._progress_interval_s = max(0.0, float(progress_interval_s))
        self._lag_window_s = max(1.0, float(lag_window_s))
        if retain_frames is None:
            self._retain_frames: Optional[int] = None
        else:
            retain = int(retain_frames)
            if retain < 1:
                raise ValueError("retain_frames 必须是正整数或 None")
            self._retain_frames = retain
        self._progress_lock = threading.Lock()
        self._created_at = clock()
        self._run_started_at: Optional[float] = None
        self._lock = threading.RLock()

        self._pool = AdaptivePool(
            analyze_fn,
            workers=workers,
            min_workers=min_workers,
            cap=cap,
            target_fps=target_fps,
            safety=safety,
            scale_interval_s=scale_interval_s,
            max_retries=max_retries,
            job_timeout_s=job_timeout_s,
            on_result=self._on_result,
            lag_provider=self._lag_for_pool,
            clock=clock,
            name=f"{self.job_id}-pool",
        )

        self._buffer: Optional[ReorderBuffer] = None
        self._emitted: Deque[FrameResult] = deque(maxlen=self._retain_frames)
        self._emitted_total = 0
        self._emit_times: Deque[float] = deque()
        self._sum_frames = 0
        self._sum_ok = 0
        self._sum_failed = 0
        self._sum_skipped = 0
        self._sum_with_risk = 0
        self._sum_risk_counts: Counter = Counter()
        self._sum_first_frame_no: Optional[int] = None
        self._sum_last_frame_no: Optional[int] = None
        self._sum_first_t: Optional[float] = None
        self._sum_last_t: Optional[float] = None
        self._newest_ingested_t: Optional[float] = None
        self._latest_emitted_t: Optional[float] = None
        self._latest_emitted_frame_no: Optional[int] = None
        self._last_emit_at: Optional[float] = None
        self._submitted = 0
        self._processed = 0
        self._failed = 0
        self._retries = 0
        self._stop_event = threading.Event()
        self._stop_reason: Optional[str] = None
        self._truncated = False
        self._limit_reached = False
        self._cost_limit_hit = False
        # r889 (AUDIT_CODE_r883 P2-2): 解析失败被跳过的帧不能静默消失。
        self._invalid_jobs = 0
        self._invalid_job_reasons: List[str] = []
        self._total: Optional[int] = None
        self._last_progress_at = 0.0
        self._result: Optional[Dict[str, Any]] = None
        self._final_progress: Optional[Dict[str, Any]] = None
        # 生产端背压：队列里最多堆多少未处理的帧，避免 iterator 被一次性抽干
        self._max_queue = max(8, int(cap) * 4)

    # --- 对外 -------------------------------------------------------------
    @property
    def stopped(self) -> bool:
        return self._stop_event.is_set()

    def stop(self, reason: str = "stopped") -> None:
        """中断：不再收新帧、清空未开始队列；在飞等待立即放弃为 status=cancelled。"""
        with self._lock:
            if not self._stop_event.is_set():
                self._stop_reason = reason
            self._stop_event.set()
        self._pool.stop()

    def progress(self) -> Dict[str, Any]:
        """实时进度快照（给 SSE/轮询；纯数据，不触发任何调度动作）。"""
        pool_stats = self._pool.stats()
        now = self._clock()
        with self._lock:
            started = self._run_started_at if self._run_started_at is not None else self._created_at
            elapsed = max(1e-9, now - started)
            while self._emit_times and now - self._emit_times[0] > self._lag_window_s:
                self._emit_times.popleft()
            # 最近一分钟内已发射帧数 / 窗口长度；窗口至少 1s —— 极短运行（几毫秒）
            # 不做分母会算出 1e9 这种天文 fps，UI 上没法看。
            window = max(1.0, min(self._lag_window_s, elapsed))
            fps_1min = round(len(self._emit_times) / window, 4)
            processed = self._processed
            total = self._total
            latest_t = self._latest_emitted_t
            newest_t = self._newest_ingested_t
            if latest_t is None or newest_t is None:
                lag = 0.0
            else:
                lag = round(max(0.0, newest_t - latest_t), 4)
            rate = processed / elapsed if elapsed > 0 else 0.0
            if total is None:
                eta: Optional[float] = None
            else:
                remaining = max(0, int(total) - processed)
                eta = 0.0 if remaining == 0 else (round(remaining / rate, 3) if rate > 0 else None)
            buffer_stats = self._buffer.stats() if self._buffer is not None else {
                "emitted": 0,
                "emitted_skips": 0,
                "pending": 0,
                "dropped": 0,
                "duplicates": 0,
                "stale_skips": 0,
                "gap_skips": 0,
                "received": 0,
                "next_frame_no": None,
                "window": self._window,
            }
            snapshot: Dict[str, Any] = {
                # --- 任务书要求的字段 ---
                "job_id": self.job_id,
                "total": total,
                "processed": processed,
                "in_flight": pool_stats["in_flight"],
                "queue": pool_stats["queue"],
                "retries": self._retries,
                "failed": self._failed,
                "fps_1min": fps_1min,
                "latest_emitted_t": None if latest_t is None else round(float(latest_t), 4),
                "lag_seconds": lag,
                "eta_s": eta,
                "workers": pool_stats["workers"],
                # --- 补充观测 ---
                "camera_id": self.camera_id,
                "emitted": self._emitted_total,
                "emitted_retained": len(self._emitted),
                "emitted_frame_no": self._latest_emitted_frame_no,
                "pending": buffer_stats["pending"],
                "dropped": buffer_stats["dropped"] + pool_stats["dropped"],
                "buffer_dropped": buffer_stats["dropped"],
                "pool_dropped": pool_stats["dropped"],
                "duplicates": buffer_stats["duplicates"],
                "newest_ingested_t": None if newest_t is None else round(float(newest_t), 4),
                "submitted": self._submitted,
                "lag_wall_seconds": (
                    None if self._last_emit_at is None else round(max(0.0, now - self._last_emit_at), 3)
                ),
                "workers_peak": pool_stats["workers_peak"],
                "elapsed_s": round(elapsed, 3),
                "processed_rate": round(rate, 4),
                "cost_usd": round(processed * self._cost_per_frame_usd, 6),
                "max_frames": self._max_frames,
                "max_cost_usd": self._max_cost_usd,
                "stopped": self._stop_event.is_set(),
                "stop_reason": self._stop_reason,
                "truncated": self._truncated,
                "limit_reached": self._limit_reached,
                "cost_limit_hit": self._cost_limit_hit,
                "invalid_jobs": self._invalid_jobs,
                "buffer": buffer_stats,
            }
        return snapshot

    def run(self, reader: Iterable[Any], *, total: Optional[int] = None) -> Dict[str, Any]:
        """跑完 reader 里的所有帧（或被打断），返回有序时间线与汇总。"""
        with self._lock:
            if self._run_started_at is not None:
                raise RuntimeError("JobRuntime 单次使用：同一实例不能 run() 两次，请新建实例")
            self._run_started_at = self._clock()
            self._total = int(total) if total is not None else _guess_total(reader)
        self._pool.start()
        try:
            self._feed(reader)
            self._pool.drain()
        finally:
            self._pool.close(drain=True)
        self._finish(flush=not self._stop_event.is_set())
        return self._result or {}

    # --- 内部 -------------------------------------------------------------
    def _feed(self, reader: Iterable[Any]) -> None:
        iterator: Iterator[Any] = iter(reader)
        # R2-JOB-01：next(iterator) 可能永久阻塞 → daemon feeder + 队列，stop() 可打断。
        _q: "queue.Queue[Any]" = queue.Queue(maxsize=1)
        _credit = threading.Semaphore(0)  # R8-A-03：reader 要一项才拉一项（零预取）
        _done = threading.Event()
        _feeder_stop = threading.Event()  # R7-A-04：feed 结束（限额/成本/异常）要停 feeder
        _err: List[BaseException] = []
        _sentinel = object()

        def _pump() -> None:
            try:
                while not self._stop_event.is_set() and not _feeder_stop.is_set():
                    if not _credit.acquire(timeout=0.1):
                        continue
                    if self._stop_event.is_set() or _feeder_stop.is_set():
                        break
                    try:
                        _item = next(iterator)
                    except StopIteration:
                        break
                    while not self._stop_event.is_set() and not _feeder_stop.is_set():
                        try:
                            _q.put(_item, timeout=0.1)
                            break
                        except queue.Full:
                            continue
            except BaseException as exc:  # noqa: BLE001
                _err.append(exc)
            finally:
                _done.set()

        threading.Thread(target=_pump, name="job-runtime-feeder", daemon=True).start()
        position = 0
        try:
            while True:
                if self._stop_event.is_set():
                    break
                # RT-05 (r896 P2): 先判上限，再 next()——旧顺序会让已到预算的实时
                # iterator 继续等下一帧（阻塞/多拉一帧/多副作用）。能由 len(reader)
                # 知道还有更多物品时才标 truncated；未知长度的 iterator 只标 limit_reached。
                if self._max_frames is not None and self._submitted >= self._max_frames:
                    self._limit_reached = True
                    self._truncated = bool(self._total is not None and self._total > self._submitted)
                    break
                # RT-05 + R2-JOB-02：成本护栏也必须在 next() 之前判（预算满不能再等/多拉一帧）。
                if (
                    self._max_cost_usd is not None
                    and (self._submitted + 1) * self._cost_per_frame_usd
                    > self._max_cost_usd + 1e-9
                ):
                    # R8-A-01：预算到点必须立刻停（不能等 feeder，阻塞 iterator 会挂死 run）。
                    # 是否算 hit：已知总数时按 total 判；否则只有队列里已有下一项才算
                    # （恰好花完预算的源不计 hit，r889 P1-3 契约；R7-A-05 慢收尾不再误报）。
                    _has_more = False
                    if self._total is not None:
                        _has_more = self._submitted < int(self._total)
                    elif not _q.empty():
                        _has_more = True
                    if _has_more:
                        self._cost_limit_hit = True
                    break
                item = _sentinel
                _credit.release()
                while not self._stop_event.is_set():
                    try:
                        item = _q.get(timeout=0.1)
                        break
                    except queue.Empty:
                        if _done.is_set():
                            break
                        continue
                if item is _sentinel:
                    if _err:
                        raise _err[0]
                    break
                position += 1  # 1-based 位置；两元组用它补 frame_no
                try:
                    job = FrameJob.from_any(item, camera_id=self.camera_id, position=position - 1)
                except (TypeError, KeyError, ValueError) as exc:
                    self._invalid_jobs += 1
                    if len(self._invalid_job_reasons) < 3:
                        self._invalid_job_reasons.append(f"{type(exc).__name__}: {exc}"[:160])
                    continue
                if not self._accept(job):
                    break
                # 背压：队列太深时等一下，iterator（实时流）不会把内存吃穿
                while (
                    not self._stop_event.is_set()
                    and self._pool.queue_len > self._max_queue
                    and not self._stop_event.wait(0.002)
                ):
                    pass
        finally:
            _feeder_stop.set()

    def _accept(self, job: FrameJob) -> bool:
        with self._lock:
            if self._buffer is None:
                self._buffer = ReorderBuffer(
                    start_frame_no=job.frame_no,
                    window=self._window,
                    stale_after_s=self._stale_after_s,
                    clock=self._clock,
                )
            self._submitted += 1
            if self._newest_ingested_t is None or job.t_seconds > self._newest_ingested_t:
                self._newest_ingested_t = job.t_seconds
        return self._pool.submit(job)

    def _on_result(self, result: FrameResult) -> None:
        now = self._clock()
        emitted: List[FrameResult] = []
        with self._lock:
            self._processed += 1
            if not result.ok and not result.skipped:
                self._failed += 1
            self._retries += max(0, int(result.attempts or 1) - 1)
            if self._buffer is not None:
                emitted = self._buffer.push(result)
                # 超时占位：结果在 pending 里等缺口等太久（stale_after_s）就标 skip，
                # 等缺口补上时前缀直接跳过它继续发射（每次有结果到达时顺带扫一次）。
                emitted += self._buffer.tick(now)
                for record in emitted:
                    self._record_emitted(record, now)
        self._emit_progress()

    def _record_emitted(self, record: FrameResult, now: float) -> None:
        self._emitted.append(record)
        self._emitted_total += 1
        self._sum_frames += 1
        if record.skipped:
            self._sum_skipped += 1
        elif record.ok:
            self._sum_ok += 1
            if record.risk_types:
                self._sum_with_risk += 1
                self._sum_risk_counts.update(record.risk_types)
        else:
            self._sum_failed += 1
        if self._sum_first_frame_no is None:
            self._sum_first_frame_no = record.frame_no
        self._sum_last_frame_no = record.frame_no
        if record.t_seconds is not None:
            if self._sum_first_t is None:
                self._sum_first_t = float(record.t_seconds)
            self._sum_last_t = float(record.t_seconds)
        self._emit_times.append(now)
        self._last_emit_at = now
        self._latest_emitted_frame_no = record.frame_no
        if record.t_seconds is not None:
            if self._latest_emitted_t is None or record.t_seconds >= self._latest_emitted_t:
                self._latest_emitted_t = float(record.t_seconds)

    def _lag_for_pool(self) -> float:
        with self._lock:
            if self._latest_emitted_t is None or self._newest_ingested_t is None:
                return 0.0
            return max(0.0, float(self._newest_ingested_t) - float(self._latest_emitted_t))

    def _emit_progress(self) -> None:
        if self._on_progress is None:
            return
        now = self._clock()
        # RT-11: 多个 worker 会同时完成；用独立锁串行化回调 + 间隔判断，避免
        # on_progress 被并发调用/收到乱序快照。锁内不拿 JobRuntime._lock（progress 自会拿）。
        with self._progress_lock:
            now = self._clock()
            if self._progress_interval_s > 0 and now - self._last_progress_at < self._progress_interval_s:
                return
            self._last_progress_at = now
            try:
                self._on_progress(self.progress())
            except Exception:  # noqa: BLE001 - 进度回调坏了不许影响分析
                pass

    def _finish(self, *, flush: bool) -> None:
        leftover: List[FrameResult] = []
        with self._lock:
            if flush and self._buffer is not None:
                leftover = self._buffer.flush()
                now = self._clock()
                for record in leftover:
                    self._record_emitted(record, now)
            total = self._total
            elapsed = max(1e-9, self._clock() - (self._run_started_at or self._created_at))
            frames = list(self._emitted)
            summary = self._summary_snapshot()
            buffer_stats = self._buffer.stats() if self._buffer is not None else {}
            pool_stats = self._pool.stats()
            buffer_dropped = buffer_stats.get("dropped", 0)
            pool_dropped = pool_stats.get("dropped", 0)
            summary.update(
                {
                    "submitted": self._submitted,
                    "processed": self._processed,
                    "retries": self._retries,
                    "failed_processing": self._failed,
                    "timeouts": pool_stats.get("timeouts", 0),
                    "cancelled": pool_stats.get("cancelled", 0),
                    "duplicates": buffer_stats.get("duplicates", 0),
                    "gap_skips": buffer_stats.get("gap_skips", 0),
                    "stale_skips": buffer_stats.get("stale_skips", 0),
                    "dropped": buffer_dropped + pool_dropped,
                    "buffer_dropped": buffer_dropped,
                    "pool_dropped": pool_dropped,
                    "pending": self._buffer.pending_count if self._buffer is not None else 0,
                    "truncated": self._truncated,
                    "limit_reached": self._limit_reached,
                    "truncated_unknown": bool(self._limit_reached and self._total is None),
                    "cost_limit_hit": self._cost_limit_hit,
                    "invalid_jobs": self._invalid_jobs,
                    "invalid_job_reasons": list(self._invalid_job_reasons),
                    "stopped": self._stop_event.is_set(),
                }
            )
            progress = self.progress()
            self._final_progress = progress
            self._result = {
                "engine": "job_runtime_r882",
                "job_id": self.job_id,
                "camera_id": self.camera_id,
                "frames": [record.to_dict() for record in frames],
                "frames_retained": len(frames),
                "retain_frames": self._retain_frames,
                "summary": summary,
                "progress": progress,
                "pool": pool_stats,
                "buffer": buffer_stats,
                "workers_start": pool_stats["workers_start"],
                "workers_peak": pool_stats["workers_peak"],
                "workers_final": pool_stats["workers"],
                "elapsed_s": round(elapsed, 4),
                "measured_fps": round(self._processed / elapsed, 4),
                "total": total,
                "stopped": self._stop_event.is_set(),
                "stop_reason": self._stop_reason,
                "truncated": self._truncated,
                "limit_reached": self._limit_reached,
                "truncated_unknown": bool(self._limit_reached and self._total is None),
                "cost_limit_hit": self._cost_limit_hit,
                "completed": bool(
                    not self._stop_event.is_set() and not self._truncated and not self._cost_limit_hit
                    # R11-CORE-05：未知长度到 max_frames 时无法确认源已耗尽 → 不算完整完成
                    and not (self._limit_reached and self._total is None)
                ),
                "scaling_decisions": list(self._pool.decisions),
            }

    def _summary_snapshot(self) -> Dict[str, Any]:
        """全量已发射帧的聚合（不受 retain_frames 只保留最近 N 条影响）。"""
        return {
            "frames": self._sum_frames,
            "ok": self._sum_ok,
            "failed": self._sum_failed,
            "skipped": self._sum_skipped,
            "with_risk": self._sum_with_risk,
            "risk_type_counts": dict(sorted(self._sum_risk_counts.items())),
            "first_frame_no": self._sum_first_frame_no,
            "last_frame_no": self._sum_last_frame_no,
            "first_t": None if self._sum_first_t is None else round(float(self._sum_first_t), 4),
            "last_t": None if self._sum_last_t is None else round(float(self._sum_last_t), 4),
        }

    @staticmethod
    def _summarize(frames: Sequence[FrameResult]) -> Dict[str, Any]:
        risk_counts: Counter = Counter()
        ok = failed = skipped = with_risk = 0
        for record in frames:
            if record.skipped:
                skipped += 1
                continue
            if record.ok:
                ok += 1
                if record.risk_types:
                    with_risk += 1
                    risk_counts.update(record.risk_types)
            else:
                failed += 1
        first_t = next((r.t_seconds for r in frames if r.t_seconds is not None), None)
        last_t = next(
            (r.t_seconds for r in reversed(frames) if r.t_seconds is not None), None
        )
        return {
            "frames": len(frames),
            "ok": ok,
            "failed": failed,
            "skipped": skipped,
            "with_risk": with_risk,
            "risk_type_counts": dict(sorted(risk_counts.items())),
            "first_frame_no": frames[0].frame_no if frames else None,
            "last_frame_no": frames[-1].frame_no if frames else None,
            "first_t": None if first_t is None else round(float(first_t), 4),
            "last_t": None if last_t is None else round(float(last_t), 4),
        }


def _guess_total(reader: Iterable[Any]) -> Optional[int]:
    try:
        return len(reader)  # type: ignore[arg-type]
    except (TypeError, AttributeError):
        return None


# ================================================================ 便捷入口 / 适配器
def jobs_from_frames(
    frames: Iterable[Any],
    *,
    camera_id: str = "cam-0",
    frame_no_offset: int = 0,
    job_id_prefix: Optional[str] = None,
) -> List[FrameJob]:
    """把 r876 的抽帧结果（sample_frames 或 grab_frames 的 dict）转成 FrameJob 列表。

    dict 的字段兼容：`frame_no/index/frame_index`、`t_seconds/t/timestamp`、
    `image_path/frame_path/path`。`frame_no_offset` 会加到所有序号上（接续上一段流）。
    """
    jobs: List[FrameJob] = []
    for position, item in enumerate(frames):
        if isinstance(item, FrameJob):
            jobs.append(item)
            continue
        if isinstance(item, Mapping):
            frame_no = item.get("frame_no", item.get("index", item.get("frame_index")))
            t = item.get("t_seconds", item.get("t", item.get("timestamp")))
            path = item.get("image_path", item.get("frame_path", item.get("path")))
            # r889 (AUDIT_CODE_r883 P2-2): 没有显式序号的 dict 用位置兜底；全落 0
            # 会让 ReorderBuffer 把后续任务当重复帧静默丢掉。
            frame_no = position if frame_no is None else int(frame_no)
            t = float(frame_no if t is None else t)
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            t, path = float(item[0]), item[1]
            frame_no = position
        else:
            raise TypeError(f"无法识别的帧数据：{type(item).__name__}")
        prefix = job_id_prefix or camera_id
        jobs.append(
            FrameJob(
                job_id=f"{prefix}-{frame_no + frame_no_offset}",
                camera_id=camera_id,
                frame_no=int(frame_no) + int(frame_no_offset),
                t_seconds=float(t),
                image_path=None if path is None else str(path),
            )
        )
    return jobs


def build_dispatcher_analyze_fn(
    dispatcher: Any,
    prompt: str,
    *,
    task: str = "vision",
    extra_risk_types: Sequence[str] = (),
) -> Callable[[FrameJob], FrameResult]:
    """把 r880 `Dispatcher.dispatch_vision` 包成 `analyze_fn(job)`。

    只做协议转换：`dispatcher` 失败 → `ok=False`（未知），不猜风险；
    成功时读 `predicted_risk_types` / `risk_types`，并保留 routing 摘要到 extras。
    """
    if not hasattr(dispatcher, "dispatch_vision"):
        raise TypeError("dispatcher 需要提供 dispatch_vision(task, image, prompt)")

    def analyze(job: FrameJob) -> FrameResult:
        if job.image_path is None:
            return FrameResult(
                frame_no=job.frame_no,
                ok=False,
                error="任务没有 image_path",
                job_id=job.job_id,
                camera_id=job.camera_id,
                t_seconds=job.t_seconds,
            )
        raw = dispatcher.dispatch_vision(
            task, job.image_path, prompt, expect_json=True
        )
        if not raw.get("ok"):
            return FrameResult(
                frame_no=job.frame_no,
                ok=False,
                error=str(raw.get("reason") or "dispatch 失败")[:400],
                job_id=job.job_id,
                camera_id=job.camera_id,
                t_seconds=job.t_seconds,
                extras={
                    "fallback": raw.get("fallback"),
                    "attempts": raw.get("attempts"),
                },
            )
        payload = raw.get("data")
        if not isinstance(payload, Mapping):
            text = raw.get("text") or ""
            try:
                payload = json.loads(text) if str(text).strip() else None
            except (TypeError, ValueError):
                payload = None

        def invalid(message: str) -> FrameResult:
            return FrameResult(
                frame_no=job.frame_no,
                ok=False,
                status="invalid_response",
                error=message[:400],
                job_id=job.job_id,
                camera_id=job.camera_id,
                t_seconds=job.t_seconds,
                extras={
                    "model_used": raw.get("model_used"),
                    "fallback_used": raw.get("fallback_used"),
                    "dispatch_latency_s": raw.get("latency_s"),
                },
            )

        # r896 RT-02: 缺 schema 的合法 JSON 对象绝不能当成「无风险」。至少要有
        # 一个可识别判定字段；字段类型不对/状态与 risk_types 冲突 → invalid_response。
        if not isinstance(payload, Mapping):
            return invalid("dispatcher payload schema invalid: not a JSON object")
        if not any(key in payload for key in ("predicted_risk_types", "risk_types", "status")):
            return invalid("dispatcher payload missing schema: no risk_types/status field")
        raw_risks = payload.get("predicted_risk_types")
        if not raw_risks:
            raw_risks = payload.get("risk_types")
        if raw_risks is None:
            normalized_risks: Tuple[str, ...] = ()
        elif isinstance(raw_risks, str):
            normalized_risks = _normalize_risk_types(raw_risks)
        elif isinstance(raw_risks, (list, tuple, set, frozenset)):
            if any(not isinstance(item, str) for item in raw_risks):
                return invalid("dispatcher payload schema invalid: risk_types must be strings")
            normalized_risks = _normalize_risk_types(raw_risks)
        else:
            return invalid("dispatcher payload schema invalid: risk_types must be a list or string")
        status_raw = payload.get("status")
        if status_raw is not None and not isinstance(status_raw, str):
            return invalid("dispatcher payload schema invalid: status must be a string")
        status = (status_raw or "").strip().casefold()
        if not status:
            status = "yes" if normalized_risks else "no"
        if status not in {"yes", "no"}:
            return invalid(f"dispatcher payload schema invalid: unknown status {status!r}")
        if status == "no" and normalized_risks:
            return invalid("dispatcher payload schema invalid: status=no but risk_types is not empty")
        if status == "yes" and not normalized_risks:
            return invalid("dispatcher payload schema invalid: status=yes but risk_types is empty")
        risk_types = list(normalized_risks)
        confidence = payload.get("confidence")
        try:
            confidence = float(0.0 if confidence is None else confidence)
        except (TypeError, ValueError):
            confidence = 0.0
        extras = {
            "model_used": raw.get("model_used"),
            "fallback_used": raw.get("fallback_used"),
            "dispatch_latency_s": raw.get("latency_s"),
            "in_prompt_extra_types": list(extra_risk_types),
        }
        return FrameResult(
            frame_no=job.frame_no,
            ok=True,
            risk_types=tuple(risk_types),
            status=status,
            confidence=confidence,
            job_id=job.job_id,
            camera_id=job.camera_id,
            t_seconds=job.t_seconds,
            extras=extras,
        )

    return analyze


def run_stream_jobs(
    reader: Iterable[Any],
    analyze_fn: Callable[[FrameJob], Any],
    workers: Optional[int] = None,
    *,
    latency_p95_s: Optional[float] = None,
    target_fps: float = DEFAULT_TARGET_FPS,
    safety: float = DEFAULT_SAFETY,
    cap: int = DEFAULT_CAP,
    min_workers: int = DEFAULT_MIN_WORKERS,
    window: int = DEFAULT_WINDOW,
    stale_after_s: Optional[float] = DEFAULT_STALE_AFTER_S,
    scale_interval_s: float = DEFAULT_SCALE_INTERVAL_S,
    max_retries: int = 1,
    job_timeout_s: Optional[float] = DEFAULT_JOB_TIMEOUT_S,
    retain_frames: Optional[int] = DEFAULT_RETAIN_FRAMES,
    max_frames: Optional[int] = None,
    max_cost_usd: Optional[float] = None,
    cost_per_frame_usd: float = 0.0,
    on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
    progress_interval_s: float = 0.0,
    job_id: Optional[str] = None,
    camera_id: str = "cam-0",
    total: Optional[int] = None,
    runtime: Optional[JobRuntime] = None,
) -> Dict[str, Any]:
    """跑完一段帧流，返回按序时间线 + 汇总 + 最终进度快照。

    - `workers=None` 且给了 `latency_p95_s` 时，起点按评测口径算
      （`workers_from_bench`）；否则默认 4；
    - `runtime=` 传入已有运行时（调用方保留 stop 句柄），此时忽略 `analyze_fn`/`workers`；
    - reader 可以是 list，也可以是 iterator（监控流）；iterator 时 `total=None`，`eta_s=None`。
    """
    if runtime is not None:
        return runtime.run(reader, total=total)
    if workers is None:
        if latency_p95_s is not None:
            workers = workers_from_bench(
                latency_p95_s, target_fps=target_fps, safety=safety, cap=cap, min_workers=min_workers
            )
        else:
            workers = DEFAULT_WORKERS
    runtime = JobRuntime(
        analyze_fn,
        workers=workers,
        min_workers=min_workers,
        cap=cap,
        target_fps=target_fps,
        safety=safety,
        window=window,
        stale_after_s=stale_after_s,
        scale_interval_s=scale_interval_s,
        max_retries=max_retries,
        job_timeout_s=job_timeout_s,
        retain_frames=retain_frames,
        max_frames=max_frames,
        max_cost_usd=max_cost_usd,
        cost_per_frame_usd=cost_per_frame_usd,
        on_progress=on_progress,
        progress_interval_s=progress_interval_s,
        job_id=job_id,
        camera_id=camera_id,
    )
    return runtime.run(reader, total=total)


# ================================================================ demo
def demo_job_runtime(
    num_frames: int = 40,
    *,
    start_workers: int = 4,
    cap: int = 8,
    delay_s: float = 0.3,
    scale_interval_s: float = 0.25,
    seed: int = 0,
) -> Dict[str, Any]:
    """零成本 demo：fake analyze（默认 0.3s 抖动延迟），40 帧、W=4→8。

    不联网、不调模型；用来展示「乱序完成 → 按序发射」「自适应加并发」「lag/fps」。
    """
    import random

    rng = random.Random(seed)
    jobs = [
        FrameJob(
            job_id=f"demo-{i:03d}",
            camera_id="demo-cam",
            frame_no=i,
            t_seconds=float(i),
            image_path=f"mock://frame/{i:03d}.jpg",
        )
        for i in range(int(num_frames))
    ]

    def analyze(job: FrameJob) -> FrameResult:
        # 模拟乱序：不同帧的耗时抖动，完成顺序与 frame_no 无关
        time.sleep(max(0.0, float(delay_s)) * rng.uniform(0.7, 1.3))
        risk_types = ("spill_or_obstruction",) if job.frame_no % 11 == 0 else ()
        if job.frame_no % 17 == 5:
            return FrameResult(
                frame_no=job.frame_no,
                ok=False,
                error="mock: 模型超时",
                t_seconds=job.t_seconds,
            )
        return FrameResult(
            frame_no=job.frame_no,
            risk_types=risk_types,
            status="yes" if risk_types else "no",
            t_seconds=job.t_seconds,
        )

    runtime = JobRuntime(
        analyze,
        workers=start_workers,
        cap=cap,
        scale_interval_s=scale_interval_s,
        job_id="demo-r882",
        camera_id="demo-cam",
    )
    result = runtime.run(jobs)
    emitted_order = [record["frame_no"] for record in result["frames"]]
    result["demo"] = {
        "num_frames": int(num_frames),
        "delay_s": float(delay_s),
        "workers_start": result["workers_start"],
        "workers_peak": result["workers_peak"],
        "workers_final": result["workers_final"],
        "emitted_order": emitted_order,
        "emitted_order_sorted": emitted_order == sorted(emitted_order),
        "emitted": len(emitted_order),
        "measured_fps": result["measured_fps"],
        "fps_1min": result["progress"]["fps_1min"],
        "lag_seconds": result["progress"]["lag_seconds"],
        "dropped": result["summary"]["dropped"],
        "skipped": result["summary"]["skipped"],
        "failed": result["summary"]["failed"],
        "scaling_decisions": [
            {"action": d["action"], "workers": d["workers"], "reason": d["reason"]}
            for d in result["scaling_decisions"]
        ],
    }
    return result


def main() -> int:  # pragma: no cover - CLI 演示
    result = demo_job_runtime()
    demo = result["demo"]
    print(json.dumps(
        {
            "engine": result["engine"],
            "frames": demo["num_frames"],
            "workers": f"{demo['workers_start']}→{demo['workers_peak']} (final {demo['workers_final']})",
            "emitted": demo["emitted"],
            "ordered": demo["emitted_order_sorted"],
            "first_10": demo["emitted_order"][:10],
            "measured_fps": demo["measured_fps"],
            "fps_1min": demo["fps_1min"],
            "lag_seconds": demo["lag_seconds"],
            "failed": demo["failed"],
            "skipped": demo["skipped"],
            "dropped": demo["dropped"],
            "elapsed_s": result["elapsed_s"],
            "risk_type_counts": result["summary"]["risk_type_counts"],
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

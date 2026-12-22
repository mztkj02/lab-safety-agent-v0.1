"""跨请求复用分析流水线，并限制全局 / 单项目并发。

Web 入口可直接使用模块级 ``analyze`` / ``stats``；需要自定义容量或测试时，
实例化 ``PipelinePool`` 并注入 ``factory``。TTL 回收是惰性的：请求、``stats``
和显式 ``prune`` 都会触发，不额外创建后台线程。
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict

from llm import load_llm_settings
from pipeline import SafetyAnalysisPipeline


class PoolClosedError(RuntimeError):
    """运行池已经关闭。"""


class PoolCapacityError(RuntimeError):
    """缓存容量已满且没有可回收的空闲实例。"""


class PoolTimeoutError(TimeoutError):
    """获取并发许可或 Pipeline 实例超时。"""


def _positive_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} 必须是正整数")
    return value


def _seconds(name: str, value: float | None, *, allow_none: bool = True) -> float | None:
    if value is None and allow_none:
        return None
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} 必须是有限的非负数")
    return value


def _freeze(value: Any) -> Any:
    """把构造参数变成稳定、可哈希的缓存键片段。"""
    if value is None or isinstance(value, (str, bool, int, float)):
        return (type(value).__name__, value)
    if isinstance(value, Path):
        return ("path", str(value))
    if isinstance(value, dict):
        return ("dict", tuple(sorted((str(k), _freeze(v)) for k, v in value.items())))
    if isinstance(value, (list, tuple)):
        return ("sequence", tuple(_freeze(v) for v in value))
    if isinstance(value, (set, frozenset)):
        return ("set", frozenset(_freeze(v) for v in value))
    return (type(value).__name__, repr(value))


def _api_key_digest(api_key: str) -> str:
    """只返回 API Key 的不可逆摘要；空 Key 用空串占位。"""
    if not api_key:
        return ""
    return hashlib.sha256(f"lab-safety-llm-key:{api_key}".encode("utf-8")).hexdigest()


def _llm_settings_digest(project_root: Path) -> str:
    """把项目当前生效的 LLM 设置压成摘要，明文 Key 不进入缓存键。"""
    settings = load_llm_settings(project_root)
    summary = {
        "provider": str(settings.get("provider") or ""),
        "base_url": str(settings.get("base_url") or ""),
        "model": str(settings.get("model") or ""),
        "image_format": str(settings.get("image_format") or ""),
        "api_key_sha256": _api_key_digest(str(settings.get("api_key") or "")),
        "override_env": bool(settings.get("override_env", False)),
    }
    canonical = json.dumps(summary, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class _Entry:
    key: tuple
    pipeline: Any = None
    lock: threading.Lock = field(default_factory=threading.Lock)
    users: int = 0
    creating: bool = False
    broken: bool = False
    closed: bool = False
    last_used: float = 0.0
    recency: int = 0


class PipelinePool:
    """按项目、策略、构造参数和生效 LLM 配置缓存 Pipeline 的线程安全运行池。"""

    def __init__(
        self,
        *,
        max_size: int = 4,
        idle_ttl: float | None = 300.0,
        global_limit: int = 2,
        project_limit: int = 1,
        acquire_timeout: float | None = 5.0,
        factory: Callable[..., Any] = SafetyAnalysisPipeline,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.max_size = _positive_int("max_size", max_size)
        self.idle_ttl = _seconds("idle_ttl", idle_ttl)
        self.global_limit = _positive_int("global_limit", global_limit)
        self.project_limit = _positive_int("project_limit", project_limit)
        self.acquire_timeout = _seconds("acquire_timeout", acquire_timeout)
        if not callable(factory) or not callable(clock):
            raise ValueError("factory 和 clock 必须可调用")
        self._factory = factory
        self._clock = clock

        self._condition = threading.Condition(threading.RLock())
        self._entries: Dict[tuple, _Entry] = {}
        self._project_semaphores: Dict[str, threading.BoundedSemaphore] = {}
        self._global_semaphore = threading.BoundedSemaphore(self.global_limit)
        self._closed = False

        self._hits = 0
        self._creates = 0
        self._destroys = 0
        self._destroy_errors = 0
        self._timeouts = 0
        self._capacity_errors = 0
        self._active = 0
        self._recency = 0
        self._wait_seconds = 0.0
        self._wait_count = 0
        self._max_wait_seconds = 0.0

    # ------------------------------------------------------------ 公开入口

    def analyze(
        self,
        image_path: str | Path,
        *,
        project_root: str | Path,
        strategy_path: str | Path,
        scenario: str,
        output_dir: str | Path,
        acquire_timeout: float | None = None,
        sensor_events: Any = None,
        timestamp: Any = None,
        **pipeline_kwargs: Any,
    ) -> Any:
        """复用 Pipeline 分析一张图片或一段视频。

        ``pipeline_kwargs`` 会传给 Pipeline 构造函数，并参与缓存键，避免
        ``force_mock``、``ablation`` 等不同配置串用同一个实例。缓存键还包含
        项目生效的 LLM 配置摘要（provider/base_url/model/image_format/API Key
        摘要/override_env）：保存新设置后，即使旧实例仍在 idle TTL 内也不会
        被复用；旧实例在空闲时立即关闭，使用中则等当前请求结束后关闭。
        ``timestamp`` 是每次请求的观测时间，不参与缓存键。分析过程中的异常
        会销毁当前实例，下一次请求重新创建。
        """
        root = Path(project_root).expanduser().resolve()
        strategy = Path(strategy_path).expanduser().resolve()
        root_key = os.path.normcase(str(root))
        strategy_key = os.path.normcase(str(strategy))
        strategy_digest = hashlib.sha256(strategy.read_bytes()).hexdigest()
        options = dict(pipeline_kwargs)
        # 前四段标识同一条「项目+策略+构造参数」流水线；末段是 LLM 配置摘要。
        base_key = (root_key, strategy_key, strategy_digest, _freeze(options))
        key = base_key + (_llm_settings_digest(root),)
        timeout = self.acquire_timeout if acquire_timeout is None else _seconds(
            "acquire_timeout", acquire_timeout, allow_none=False
        )
        deadline = None if timeout is None else time.monotonic() + timeout

        global_acquired = False
        project_acquired = False
        project_semaphore = None
        entry: _Entry | None = None
        pipeline: Any = None
        active_started = False
        wait_started = self._clock()
        try:
            try:
                # r896 P2-PREFS-05：先拿项目名额，再拿全局名额。等同一项目的线程
                # 不能再占着全局许可（原顺序会让别的项目被“全局并发上限”假超时）。
                with self._condition:
                    if self._closed:
                        raise PoolClosedError("运行池已经关闭")
                    project_semaphore = self._project_semaphores.get(root_key)
                    if project_semaphore is None:
                        project_semaphore = threading.BoundedSemaphore(self.project_limit)
                        self._project_semaphores[root_key] = project_semaphore
                self._acquire_semaphore(
                    project_semaphore, f"项目 {root}", self.project_limit, deadline, timeout
                )
                project_acquired = True
                self._acquire_semaphore(
                    self._global_semaphore, "全局", self.global_limit, deadline, timeout
                )
                global_acquired = True
                entry, pipeline = self._checkout(
                    key, root, strategy, options, deadline, base_key=base_key)
            finally:
                self._record_wait(self._clock() - wait_started)

            with self._condition:
                self._active += 1
            active_started = True
            try:
                analyze_kwargs = {"sensor_events": sensor_events}
                if timestamp is not None:
                    analyze_kwargs["timestamp"] = timestamp
                result = pipeline.analyze(
                    Path(image_path), scenario, Path(output_dir), **analyze_kwargs
                )
            except BaseException:
                failed_entry, entry = entry, None
                self._finish(failed_entry, failed=True)
                raise
            else:
                finished_entry, entry = entry, None
                self._finish(finished_entry, failed=False)
                return result
        finally:
            if entry is not None:
                self._finish(entry, failed=True)
            if active_started:
                with self._condition:
                    self._active -= 1
            if project_acquired:
                project_semaphore.release()
            if global_acquired:
                self._global_semaphore.release()

    def stats(self) -> Dict[str, Any]:
        """返回累计计数与当前资源占用快照。"""
        self.prune()
        with self._condition:
            average_wait = self._wait_seconds / self._wait_count if self._wait_count else 0.0
            return {
                "hits": self._hits,
                "creates": self._creates,
                "destroys": self._destroys,
                "destroy_errors": self._destroy_errors,
                "current_concurrency": self._active,
                "wait_seconds": round(self._wait_seconds, 6),
                "average_wait_seconds": round(average_wait, 6),
                "max_wait_seconds": round(self._max_wait_seconds, 6),
                "timeouts": self._timeouts,
                "capacity_errors": self._capacity_errors,
                "pool_size": len(self._entries),
                "max_size": self.max_size,
                "idle_ttl": self.idle_ttl,
                "global_limit": self.global_limit,
                "project_limit": self.project_limit,
            }

    def prune(self) -> int:
        """回收所有已过 idle_ttl 且无人使用的实例，返回回收数量。"""
        with self._condition:
            pipelines = self._prune_locked()
        self._dispose_many(pipelines)
        return len(pipelines)

    def close(self) -> None:
        """停止接收新请求；活跃实例会在最后一次使用后销毁。"""
        with self._condition:
            if self._closed:
                return
            self._closed = True
            pipelines = []
            for entry in self._entries.values():
                entry.broken = True
                if entry.users == 0 and not entry.creating:
                    pipeline = self._mark_closed_locked(entry)
                    if pipeline is not None:
                        pipelines.append(pipeline)
            self._entries.clear()
            self._condition.notify_all()
        self._dispose_many(pipelines)

    # ------------------------------------------------------------ 内部实现

    def _acquire_semaphore(
        self,
        semaphore: threading.BoundedSemaphore,
        scope: str,
        limit: int,
        deadline: float | None,
        timeout: float | None,
    ) -> None:
        remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
        if semaphore.acquire(timeout=remaining):
            return
        waited = "无限" if timeout is None else f"{timeout:g}s"
        raise self._timeout_error(
            f"分析队列繁忙：{scope}并发上限 {limit}，等待 {waited} 超时"
        )

    def _checkout(
        self,
        key: tuple,
        root: Path,
        strategy: Path,
        options: Dict[str, Any],
        deadline: float | None,
        base_key: tuple | None = None,
    ) -> tuple[_Entry, Any]:
        self.prune()
        while True:
            if base_key is not None:
                # R3-REP-01：等信号量/实例锁期间 LLM 配置可能已变，每轮重算摘要段。
                key = base_key + (_llm_settings_digest(root),)
            creator = False
            disposed = []
            with self._condition:
                if self._closed:
                    raise PoolClosedError("运行池已经关闭")
                entry = self._entries.get(key)
                if entry is not None and entry.creating:
                    self._wait_for_creation(deadline)
                    continue
                if entry is not None:
                    self._hits += 1
                    entry.users += 1
                else:
                    # 同一流水线换了 LLM 配置：先退役旧配置的实例，避免空闲旧
                    # pipeline（持有旧 self.llm）在 TTL 内继续占用额度/缓存。
                    disposed.extend(self._retire_superseded_locked(key))
                    disposed.extend(self._prune_locked())
                    if len(self._entries) >= self.max_size:
                        idle = [item for item in self._entries.values() if item.users == 0]
                        if not idle:
                            self._capacity_errors += 1
                            raise PoolCapacityError(
                                f"运行池已满（max_size={self.max_size}），所有实例都在使用"
                            )
                        victim = min(idle, key=lambda item: item.recency)
                        del self._entries[victim.key]
                        pipeline = self._mark_closed_locked(victim)
                        if pipeline is not None:
                            disposed.append(pipeline)
                    entry = _Entry(key=key)
                    self._touch_locked(entry)
                    entry.creating = True
                    entry.users = 1
                    self._entries[key] = entry
                    creator = True
            self._dispose_many(disposed)

            if creator:
                try:
                    pipeline = self._factory(root, strategy, **options)
                except BaseException:
                    with self._condition:
                        if self._entries.get(key) is entry:
                            del self._entries[key]
                        entry.creating = False
                        entry.users = 0
                        entry.closed = True
                        self._condition.notify_all()
                    raise

                # 先拿到实例锁再发布，避免等待者抢在创建者前面执行。
                entry.lock.acquire()
                with self._condition:
                    if self._closed:
                        entry.creating = False
                        entry.users = 0
                        entry.closed = True
                        abandoned = True
                    else:
                        # 创建期间若被新配置顶替，实例已从 _entries 摘除，但仍
                        # 交给发起请求使用；_finish 会在这批用户离开后销毁它。
                        entry.pipeline = pipeline
                        entry.creating = False
                        self._creates += 1
                        abandoned = False
                    self._condition.notify_all()
                if abandoned:
                    entry.lock.release()
                    self._dispose_many([pipeline])
                    raise PoolClosedError("运行池已经关闭")
                return entry, pipeline

            remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
            if not entry.lock.acquire(timeout=remaining):
                with self._condition:
                    entry.users -= 1
                    self._touch_locked(entry)
                    self._condition.notify_all()
                raise self._timeout_error("同一 Pipeline 正在执行，等待实例锁超时")
            with self._condition:
                broken = entry.broken or self._entries.get(key) is not entry or self._closed
            if not broken:
                return entry, entry.pipeline
            self._finish(entry, failed=True)

    def _retire_superseded_locked(self, key: tuple) -> list[Any]:
        """摘除同项目但 LLM 配置摘要不同的旧项，返回需在锁外关闭的实例。

        LLM 配置按项目生效，与策略、构造参数无关；因此保存新设置后，同一
        项目下所有持有旧配置摘要的 pipeline（含其他策略/force_mock 组合）
        都不应继续占用缓存。摘要相同的其他项不受影响。
        """
        root_key = key[0]
        pipelines = []
        superseded = [
            entry for entry_key, entry in self._entries.items()
            if entry_key[0] == root_key and entry_key[-1] != key[-1]
        ]
        for entry in superseded:
            del self._entries[entry.key]
            if entry.users == 0 and not entry.creating:
                pipeline = self._mark_closed_locked(entry)
                if pipeline is not None:
                    pipelines.append(pipeline)
            # 使用中/创建中的旧项不立即关闭：活跃请求仍持有它，_finish 或创建
            # 完成路径会因已不在 _entries 中而把它标记为 retired 并释放。
        return pipelines

    def _wait_for_creation(self, deadline: float | None) -> None:
        remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
        if remaining == 0.0 or not self._condition.wait(timeout=remaining):
            raise self._timeout_error("等待 Pipeline 初始化超时")

    def _finish(self, entry: _Entry, *, failed: bool) -> None:
        pipeline = None
        with self._condition:
            if failed:
                entry.broken = True
                if self._entries.get(entry.key) is entry:
                    del self._entries[entry.key]
            entry.users -= 1
            self._touch_locked(entry)
            retired = entry.broken or self._entries.get(entry.key) is not entry
            if entry.users == 0 and retired:
                pipeline = self._mark_closed_locked(entry)
            self._condition.notify_all()
        try:
            if pipeline is not None:
                self._dispose_many([pipeline])
        finally:
            entry.lock.release()

    def _prune_locked(self) -> list[Any]:
        if self.idle_ttl is None:
            return []
        now = self._clock()
        expired = [
            entry for entry in self._entries.values()
            if entry.users == 0 and not entry.creating and now - entry.last_used >= self.idle_ttl
        ]
        pipelines = []
        for entry in expired:
            del self._entries[entry.key]
            pipeline = self._mark_closed_locked(entry)
            if pipeline is not None:
                pipelines.append(pipeline)
        if expired:
            self._condition.notify_all()
        return pipelines

    @staticmethod
    def _mark_closed_locked(entry: _Entry) -> Any:
        if entry.closed:
            return None
        entry.closed = True
        pipeline, entry.pipeline = entry.pipeline, None
        return pipeline

    def _dispose_many(self, pipelines: list[Any]) -> None:
        for pipeline in pipelines:
            try:
                close = getattr(pipeline, "close", None)
                if callable(close):
                    close()
            except Exception:
                with self._condition:
                    self._destroy_errors += 1
            finally:
                with self._condition:
                    self._destroys += 1

    def _touch_locked(self, entry: _Entry) -> None:
        self._recency += 1
        entry.last_used = self._clock()
        entry.recency = self._recency

    def _record_wait(self, elapsed: float) -> None:
        elapsed = max(0.0, elapsed)
        with self._condition:
            self._wait_count += 1
            self._wait_seconds += elapsed
            self._max_wait_seconds = max(self._max_wait_seconds, elapsed)

    def _timeout_error(self, message: str) -> PoolTimeoutError:
        with self._condition:
            self._timeouts += 1
        return PoolTimeoutError(message)


_default_pool = PipelinePool()


def analyze(image_path: str | Path, **kwargs: Any) -> Any:
    """使用进程级默认运行池执行分析。"""
    return _default_pool.analyze(image_path, **kwargs)


def stats() -> Dict[str, Any]:
    """返回进程级默认运行池的统计快照。"""
    return _default_pool.stats()


def prune() -> int:
    """回收进程级默认运行池中的空闲过期实例。"""
    return _default_pool.prune()


def close() -> None:
    """关闭进程级默认运行池。"""
    _default_pool.close()

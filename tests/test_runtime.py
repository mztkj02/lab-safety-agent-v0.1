"""跨请求运行池的缓存、并发和回收回归。"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue

import pytest

from runtime import PipelinePool, PoolCapacityError, PoolClosedError, PoolTimeoutError


class FakePipeline:
    def __init__(self, project_root, strategy_path, **kwargs):
        self.project_root = Path(project_root)
        self.strategy_path = Path(strategy_path)
        self.kwargs = kwargs
        self.calls = 0
        self.closed = 0

    def analyze(self, image_path, scenario, output_dir, sensor_events=None):
        self.calls += 1
        return {
            "pipeline": self,
            "image_path": Path(image_path),
            "scenario": scenario,
            "output_dir": Path(output_dir),
            "sensor_events": sensor_events,
        }

    def close(self):
        self.closed += 1


@pytest.fixture()
def strategy_path(tmp_path):
    path = tmp_path / "strategy.json"
    path.write_text('{"version": "v1"}', encoding="utf-8")
    return path


def _analyze(pool, image_path, project_root, strategy_path, **kwargs):
    return pool.analyze(
        image_path,
        project_root=project_root,
        strategy_path=strategy_path,
        scenario="chemistry_lab",
        output_dir=image_path.parent / "out",
        **kwargs,
    )


def test_cache_hit_and_key_separation(tmp_path, strategy_path):
    created = []

    def factory(*args, **kwargs):
        pipeline = FakePipeline(*args, **kwargs)
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(max_size=8, idle_ttl=None, factory=factory)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"

    first = _analyze(pool, image, root, strategy_path)
    second = _analyze(pool, image, root, strategy_path)
    assert first["pipeline"] is second["pipeline"]
    assert first["pipeline"].calls == 2

    other_strategy = tmp_path / "strategy_v2.json"
    other_strategy.write_text('{"version": "v2"}', encoding="utf-8")
    third = _analyze(pool, image, root, other_strategy)
    assert third["pipeline"] is not first["pipeline"]

    # 同一路径内容变化必须生成新实例，不能继续使用旧策略。
    strategy_path.write_text('{"version": "v1.1"}', encoding="utf-8")
    fourth = _analyze(pool, image, root, strategy_path)
    assert fourth["pipeline"] is not first["pipeline"]

    # mock / ablation 等构造参数不同，也不能串用实例。
    fifth = _analyze(pool, image, root, strategy_path, force_mock=True)
    sixth = _analyze(
        pool, image, root, strategy_path, force_mock=True, ablation={"use_rules": False}
    )
    assert fifth["pipeline"] is not fourth["pipeline"]
    assert sixth["pipeline"] is not fifth["pipeline"]

    other_root = tmp_path / "other_project"
    seventh = _analyze(pool, image, other_root, strategy_path, force_mock=True)
    assert seventh["pipeline"] is not fifth["pipeline"]

    stats = pool.stats()
    assert stats["hits"] == 1
    assert stats["creates"] == len(created) == 6
    assert stats["pool_size"] == 6
    assert stats["destroys"] == 0


def test_max_size_evicts_least_recently_used_idle(tmp_path, strategy_path):
    created = []

    def factory(*args, **kwargs):
        pipeline = FakePipeline(*args, **kwargs)
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(max_size=2, idle_ttl=None, factory=factory)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"
    strategies = []
    for index in range(3):
        path = tmp_path / f"strategy_{index}.json"
        path.write_text("{}", encoding="utf-8")
        strategies.append(path)

    _analyze(pool, image, root, strategies[0])
    _analyze(pool, image, root, strategies[1])
    _analyze(pool, image, root, strategies[0])  # A 变为最近使用
    _analyze(pool, image, root, strategies[2])  # 淘汰 B

    assert created[1].closed == 1
    stats = pool.stats()
    assert stats["pool_size"] == 2
    assert stats["destroys"] == 1
    assert stats["hits"] == 1


def test_max_size_rejects_when_every_instance_is_busy(tmp_path, strategy_path):
    release = threading.Event()
    started = Queue()

    class BlockingPipeline(FakePipeline):
        def analyze(self, image_path, scenario, output_dir, sensor_events=None):
            started.put(self)
            assert release.wait(5)
            return super().analyze(image_path, scenario, output_dir, sensor_events)

    pool = PipelinePool(
        max_size=1,
        idle_ttl=None,
        global_limit=2,
        project_limit=2,
        acquire_timeout=1,
        factory=BlockingPipeline,
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"
    other_strategy = tmp_path / "other.json"
    other_strategy.write_text("{}", encoding="utf-8")

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_analyze, pool, image, root, strategy_path)
        try:
            started.get(timeout=2)
            with pytest.raises(PoolCapacityError, match="max_size=1"):
                _analyze(pool, image, root, other_strategy)
            assert pool.stats()["capacity_errors"] == 1
        finally:
            release.set()
        future.result(timeout=2)


def test_global_concurrency_limit_and_timeout_stats(tmp_path, strategy_path):
    release = threading.Event()
    started = Queue()

    class BlockingPipeline(FakePipeline):
        def analyze(self, image_path, scenario, output_dir, sensor_events=None):
            started.put(self)
            assert release.wait(5)
            return super().analyze(image_path, scenario, output_dir, sensor_events)

    pool = PipelinePool(
        max_size=4,
        idle_ttl=None,
        global_limit=2,
        project_limit=2,
        factory=BlockingPipeline,
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"
    strategies = []
    for index in range(3):
        path = tmp_path / f"strategy_{index}.json"
        path.write_text("{}", encoding="utf-8")
        strategies.append(path)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(_analyze, pool, image, root, strategies[0])
        second = executor.submit(_analyze, pool, image, root, strategies[1])
        try:
            started.get(timeout=2)
            started.get(timeout=2)
            assert pool.stats()["current_concurrency"] == 2
            with pytest.raises(PoolTimeoutError, match="全局并发上限 2"):
                _analyze(pool, image, root, strategies[2], acquire_timeout=0.05)
            stats = pool.stats()
            assert stats["timeouts"] == 1
            assert stats["wait_seconds"] > 0
            assert stats["average_wait_seconds"] > 0
            assert stats["max_wait_seconds"] >= stats["average_wait_seconds"]
        finally:
            release.set()
        first.result(timeout=2)
        second.result(timeout=2)

    assert pool.stats()["current_concurrency"] == 0


def test_project_concurrency_limit_has_clear_timeout(tmp_path, strategy_path):
    release = threading.Event()
    started = Queue()

    class BlockingPipeline(FakePipeline):
        def analyze(self, image_path, scenario, output_dir, sensor_events=None):
            started.put(self)
            assert release.wait(5)
            return super().analyze(image_path, scenario, output_dir, sensor_events)

    pool = PipelinePool(
        max_size=4,
        idle_ttl=None,
        global_limit=2,
        project_limit=1,
        factory=BlockingPipeline,
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"
    other_strategy = tmp_path / "other.json"
    other_strategy.write_text("{}", encoding="utf-8")

    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(_analyze, pool, image, root, strategy_path)
        try:
            started.get(timeout=2)
            with pytest.raises(PoolTimeoutError, match="项目 .*并发上限 1"):
                _analyze(pool, image, root, other_strategy, acquire_timeout=0.05)
        finally:
            release.set()
        first.result(timeout=2)


def test_analysis_exception_destroys_and_rebuilds(tmp_path, strategy_path):
    created = []

    class FailFirstPipeline(FakePipeline):
        def analyze(self, image_path, scenario, output_dir, sensor_events=None):
            self.calls += 1
            if len(created) == 1 and self.calls == 1:
                raise RuntimeError("broken pipeline")
            return {
                "pipeline": self,
                "image_path": Path(image_path),
                "scenario": scenario,
                "output_dir": Path(output_dir),
                "sensor_events": sensor_events,
            }

    def factory(*args, **kwargs):
        pipeline = FailFirstPipeline(*args, **kwargs)
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(max_size=2, idle_ttl=None, factory=factory)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"

    with pytest.raises(RuntimeError, match="broken pipeline"):
        _analyze(pool, image, root, strategy_path)
    assert created[0].closed == 1
    assert pool.stats()["pool_size"] == 0
    assert pool.stats()["destroys"] == 1

    result = _analyze(pool, image, root, strategy_path)
    assert result["pipeline"] is not created[0]
    assert result["pipeline"].calls == 1
    stats = pool.stats()
    assert stats["creates"] == 2
    assert stats["destroys"] == 1
    assert stats["pool_size"] == 1


def test_factory_exception_does_not_leave_placeholder(tmp_path, strategy_path):
    attempts = 0

    def factory(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("init failed")
        return FakePipeline(*args, **kwargs)

    pool = PipelinePool(max_size=1, idle_ttl=None, factory=factory)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"

    with pytest.raises(RuntimeError, match="init failed"):
        _analyze(pool, image, root, strategy_path)
    assert pool.stats()["pool_size"] == 0
    assert pool.stats()["creates"] == 0

    result = _analyze(pool, image, root, strategy_path)
    assert result["pipeline"].calls == 1
    assert pool.stats()["creates"] == 1


def test_idle_ttl_prunes_and_rebuilds(tmp_path, strategy_path):
    now = [100.0]
    created = []

    def factory(*args, **kwargs):
        pipeline = FakePipeline(*args, **kwargs)
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(
        max_size=2,
        idle_ttl=10,
        factory=factory,
        clock=lambda: now[0],
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"

    first = _analyze(pool, image, root, strategy_path)["pipeline"]
    now[0] = 109.0
    assert pool.prune() == 0
    now[0] = 110.0
    assert pool.prune() == 1
    assert first.closed == 1
    assert pool.stats()["pool_size"] == 0
    assert pool.stats()["destroys"] == 1

    second = _analyze(pool, image, root, strategy_path)["pipeline"]
    assert second is not first
    assert pool.stats()["creates"] == 2


def test_concurrent_cold_start_creates_one_pipeline(tmp_path, strategy_path):
    factory_count = 0
    factory_entered = threading.Event()
    release_factory = threading.Event()
    count_lock = threading.Lock()

    def factory(*args, **kwargs):
        nonlocal factory_count
        with count_lock:
            factory_count += 1
        factory_entered.set()
        assert release_factory.wait(5)
        return FakePipeline(*args, **kwargs)

    pool = PipelinePool(
        max_size=2,
        idle_ttl=None,
        global_limit=8,
        project_limit=8,
        acquire_timeout=5,
        factory=factory,
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"
    workers = 12
    barrier = threading.Barrier(workers + 1)

    def worker():
        barrier.wait(timeout=5)
        return _analyze(pool, image, root, strategy_path)

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(worker) for _ in range(workers)]
        barrier.wait(timeout=5)
        try:
            assert factory_entered.wait(timeout=2)
        finally:
            release_factory.set()
        results = [future.result(timeout=5) for future in futures]

    pipelines = {result["pipeline"] for result in results}
    assert len(pipelines) == 1
    assert next(iter(pipelines)).calls == workers
    assert factory_count == 1
    stats = pool.stats()
    assert stats["creates"] == 1
    assert stats["hits"] == workers - 1
    assert stats["current_concurrency"] == 0
    assert stats["pool_size"] == 1


def test_same_pipeline_is_serialized_when_project_allows_concurrency(tmp_path, strategy_path):
    release = threading.Event()
    started = threading.Event()
    state_lock = threading.Lock()
    active = 0
    max_active = 0

    class TrackingPipeline(FakePipeline):
        def analyze(self, image_path, scenario, output_dir, sensor_events=None):
            nonlocal active, max_active
            with state_lock:
                active += 1
                max_active = max(max_active, active)
            try:
                started.set()
                assert release.wait(5)
                time.sleep(0.01)  # 让第二个请求确实争用同一实例锁
                return super().analyze(image_path, scenario, output_dir, sensor_events)
            finally:
                with state_lock:
                    active -= 1

    pool = PipelinePool(
        max_size=1,
        idle_ttl=None,
        global_limit=2,
        project_limit=2,
        acquire_timeout=2,
        factory=TrackingPipeline,
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(_analyze, pool, image, root, strategy_path)
        assert started.wait(timeout=2)
        second = executor.submit(_analyze, pool, image, root, strategy_path)
        try:
            # 给第二个请求时间进入实例锁等待；它不能同时执行 analyze。
            time.sleep(0.02)
            assert pool.stats()["current_concurrency"] == 1
        finally:
            release.set()
        first.result(timeout=2)
        second.result(timeout=2)

    assert max_active == 1
    assert pool.stats()["creates"] == 1
    assert pool.stats()["hits"] == 1


def test_close_rejects_new_analysis(tmp_path, strategy_path):
    pool = PipelinePool(max_size=1, idle_ttl=None, factory=FakePipeline)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    root = tmp_path / "project"
    pipeline = _analyze(pool, image, root, strategy_path)["pipeline"]

    pool.close()
    pool.close()  # 幂等
    assert pipeline.closed == 1
    with pytest.raises(PoolClosedError):
        _analyze(pool, image, root, strategy_path)

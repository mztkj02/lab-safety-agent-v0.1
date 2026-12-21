"""跨请求运行池的缓存、并发和回收回归。"""

import json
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


def _llm_config(project_root, **overrides):
    """在临时项目里写一份完整的 llm_config.json，返回实际写入的内容。"""
    payload = {
        "provider": "openai",
        "base_url": "https://llm-a.example.invalid/v1",
        "model": "model-a",
        "image_format": "data_uri",
        "api_key": "sk-test-alpha",
        "override_env": False,
    }
    payload.update(overrides)
    config_dir = Path(project_root) / "configs"
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "llm_config.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )
    return payload


@pytest.fixture()
def llm_project(tmp_path, monkeypatch):
    """清空 LLM 环境变量，确保测试只观察临时项目自己的配置。"""
    for key in (
        "SAFETY_LLM_API_KEY",
        "SAFETY_LLM_BASE_URL",
        "SAFETY_LLM_MODEL",
        "SAFETY_LLM_IMAGE_FORMAT",
    ):
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "llm_project"
    root.mkdir()
    return root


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
    strategies = []
    roots = []
    for index in range(3):
        path = tmp_path / f"strategy_{index}.json"
        path.write_text("{}", encoding="utf-8")
        strategies.append(path)
        one_root = tmp_path / f"project_{index}"
        one_root.mkdir()
        roots.append(one_root)

    with ThreadPoolExecutor(max_workers=2) as executor:
        # r896 P2-PREFS-05：改成 3 个不同项目才真正测“全局并发上限”；
        # 旧写法同项目会把第 3 个请求先卡在项目名额上（现在先拿项目名额）。
        first = executor.submit(_analyze, pool, image, roots[0], strategies[0])
        second = executor.submit(_analyze, pool, image, roots[1], strategies[1])
        try:
            started.get(timeout=2)
            started.get(timeout=2)
            assert pool.stats()["current_concurrency"] == 2
            with pytest.raises(PoolTimeoutError, match="全局并发上限 2"):
                _analyze(pool, image, roots[2], strategies[2], acquire_timeout=0.05)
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


def test_llm_settings_changes_invalidate_cache_and_retire_old_pipeline(
    tmp_path, strategy_path, llm_project
):
    created = []

    def factory(*args, **kwargs):
        pipeline = FakePipeline(*args, **kwargs)
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(max_size=8, idle_ttl=None, factory=factory)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")

    current = _llm_config(llm_project)
    first = _analyze(pool, image, llm_project, strategy_path)
    second = _analyze(pool, image, llm_project, strategy_path)
    assert second["pipeline"] is first["pipeline"]
    assert first["pipeline"].calls == 2
    previous = first["pipeline"]
    expected_creates = 1
    expected_destroys = 0
    expected_hits = 1
    secrets = ["sk-test-alpha"]

    # 每个生效字段单独变化都必须产生新 pipeline，并关闭旧配置的空闲实例。
    mutations = [
        {"provider": "custom"},
        {"base_url": "https://llm-b.example.invalid/v1"},
        {"model": "model-b"},
        {"image_format": "base64"},
        {"api_key": "sk-test-beta"},
        {"override_env": True},
    ]
    for mutation in mutations:
        current.update(mutation)
        _llm_config(llm_project, **current)
        if "api_key" in mutation:
            secrets.append(mutation["api_key"])
        result = _analyze(pool, image, llm_project, strategy_path)
        new_pipeline = result["pipeline"]
        assert new_pipeline is not previous, mutation
        assert previous.closed == 1, mutation
        assert new_pipeline.calls == 1
        previous = new_pipeline
        expected_creates += 1
        expected_destroys += 1

        again = _analyze(pool, image, llm_project, strategy_path)
        assert again["pipeline"] is new_pipeline, mutation
        expected_hits += 1
        stats = pool.stats()
        assert stats["creates"] == expected_creates
        assert stats["destroys"] == expected_destroys
        assert stats["hits"] == expected_hits
        assert stats["pool_size"] == 1
        assert new_pipeline.calls == 2

    # 缓存键、stats 里都只能出现摘要，不能出现明文 Key。
    key_blob = repr([entry.key for entry in pool._entries.values()])
    stats_blob = repr(pool.stats())
    for secret in secrets:
        assert secret not in key_blob
        assert secret not in stats_blob
    key = next(iter(pool._entries))
    assert len(key) == 5
    assert len(key[-1]) == 64 and all(ch in "0123456789abcdef" for ch in key[-1])


def test_llm_env_changes_invalidate_cache_and_override_env_is_part_of_key(
    tmp_path, strategy_path, llm_project, monkeypatch
):
    created = []

    def factory(*args, **kwargs):
        pipeline = FakePipeline(*args, **kwargs)
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(max_size=8, idle_ttl=None, factory=factory)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key-one")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://env-a.example.invalid/v1")
    monkeypatch.setenv("SAFETY_LLM_MODEL", "env-model-a")
    monkeypatch.setenv("SAFETY_LLM_IMAGE_FORMAT", "base64")

    first = _analyze(pool, image, llm_project, strategy_path)
    assert _analyze(pool, image, llm_project, strategy_path)["pipeline"] is first["pipeline"]

    # 环境变量优先于未保存/未 override 的配置，改模型或 Key 都要新建实例。
    monkeypatch.setenv("SAFETY_LLM_MODEL", "env-model-b")
    second = _analyze(pool, image, llm_project, strategy_path)
    assert second["pipeline"] is not first["pipeline"]
    assert first["pipeline"].closed == 1

    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key-two")
    third = _analyze(pool, image, llm_project, strategy_path)
    assert third["pipeline"] is not second["pipeline"]
    assert second["pipeline"].closed == 1

    # override_env=True 后保存的配置生效，环境变量再变也不应击穿缓存。
    _llm_config(
        llm_project,
        provider="kimicode",
        base_url="https://saved.example.invalid/v1",
        model="saved-model",
        image_format="data_uri",
        api_key="saved-key-one",
        override_env=True,
    )
    fourth = _analyze(pool, image, llm_project, strategy_path)
    assert fourth["pipeline"] is not third["pipeline"]
    assert third["pipeline"].closed == 1

    monkeypatch.setenv("SAFETY_LLM_MODEL", "env-model-c")
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key-three")
    fifth = _analyze(pool, image, llm_project, strategy_path)
    assert fifth["pipeline"] is fourth["pipeline"]
    assert fourth["pipeline"].calls == 2

    stats = pool.stats()
    assert stats["creates"] == 4
    assert stats["destroys"] == 3
    assert stats["hits"] == 2
    assert stats["pool_size"] == 1
    key_blob = repr([entry.key for entry in pool._entries.values()])
    for secret in (
        "env-key-one",
        "env-key-two",
        "env-key-three",
        "saved-key-one",
    ):
        assert secret not in key_blob
        assert secret not in repr(stats)


def test_llm_config_change_retires_old_pipelines_across_options_and_strategies(
    tmp_path, strategy_path, llm_project
):
    created = []

    def factory(*args, **kwargs):
        pipeline = FakePipeline(*args, **kwargs)
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(max_size=8, idle_ttl=None, factory=factory)
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    other_strategy = tmp_path / "strategy_v2.json"
    other_strategy.write_text('{"version": "v2"}', encoding="utf-8")
    _llm_config(llm_project, model="model-a")

    default = _analyze(pool, image, llm_project, strategy_path)["pipeline"]
    mock = _analyze(pool, image, llm_project, strategy_path, force_mock=True)["pipeline"]
    other = _analyze(pool, image, llm_project, other_strategy)["pipeline"]
    assert len({default, mock, other}) == 3

    # LLM 配置按项目生效：新配置请求会退役同项目下旧摘要的全部 pipeline。
    _llm_config(llm_project, model="model-b")
    fresh = _analyze(pool, image, llm_project, strategy_path)["pipeline"]
    assert fresh is not default
    assert fresh not in {default, mock, other}
    assert default.closed == 1
    assert mock.closed == 1
    assert other.closed == 1
    stats = pool.stats()
    assert stats["creates"] == 4
    assert stats["destroys"] == 3
    assert stats["pool_size"] == 1

    # 其他策略/构造参数仍各自成项，但复用的是当前配置，不会碰旧摘要。
    fresh_mock = _analyze(
        pool, image, llm_project, other_strategy, force_mock=True
    )["pipeline"]
    assert fresh_mock is not fresh
    assert fresh_mock not in {default, mock, other}
    assert fresh_mock.calls == 1
    assert default.calls == mock.calls == other.calls == 1
    stats = pool.stats()
    assert stats["creates"] == 5
    assert stats["destroys"] == 3
    assert stats["pool_size"] == 2


def test_busy_old_pipeline_closes_after_inflight_request_finishes(
    tmp_path, strategy_path, llm_project
):
    started = threading.Event()
    release = threading.Event()
    created = []

    class BlockingPipeline(FakePipeline):
        block = False

        def analyze(self, image_path, scenario, output_dir, sensor_events=None):
            if self.block:
                started.set()
                assert release.wait(5)
            return super().analyze(image_path, scenario, output_dir, sensor_events)

    def factory(*args, **kwargs):
        pipeline = BlockingPipeline(*args, **kwargs)
        pipeline.block = len(created) == 0
        created.append(pipeline)
        return pipeline

    pool = PipelinePool(
        max_size=4,
        idle_ttl=None,
        global_limit=2,
        project_limit=2,
        acquire_timeout=2,
        factory=factory,
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    _llm_config(llm_project, model="model-a")

    with ThreadPoolExecutor(max_workers=2) as executor:
        old_future = executor.submit(_analyze, pool, image, llm_project, strategy_path)
        try:
            assert started.wait(timeout=2)
            _llm_config(llm_project, model="model-b")
            new_result = _analyze(pool, image, llm_project, strategy_path)
            assert new_result["pipeline"] is created[1]
            # 旧实例仍在执行当前请求，不能提前 close；但已从缓存摘除。
            assert created[0].closed == 0
            assert pool.stats()["pool_size"] == 1
        finally:
            release.set()
        old_result = old_future.result(timeout=2)

    assert old_result["pipeline"] is created[0]
    assert old_result["pipeline"].calls == 1
    assert created[0].closed == 1
    assert created[1].closed == 0
    stats = pool.stats()
    assert stats["creates"] == 2
    assert stats["destroys"] == 1
    assert stats["hits"] == 0
    assert stats["pool_size"] == 1
    again = _analyze(pool, image, llm_project, strategy_path)
    assert again["pipeline"] is created[1]
    assert again["pipeline"].calls == 2


def test_superseded_pipeline_creation_still_serves_creator_then_disposes(
    tmp_path, strategy_path, llm_project
):
    factory_entered = threading.Event()
    release_factory = threading.Event()
    created = {}
    calls = 0
    count_lock = threading.Lock()

    def factory(*args, **kwargs):
        nonlocal calls
        with count_lock:
            calls += 1
            call_no = calls
        if call_no == 1:
            factory_entered.set()
            assert release_factory.wait(5)
        pipeline = FakePipeline(*args, **kwargs)
        created[call_no] = pipeline
        return pipeline

    pool = PipelinePool(
        max_size=4,
        idle_ttl=None,
        global_limit=2,
        project_limit=2,
        acquire_timeout=2,
        factory=factory,
    )
    image = tmp_path / "sample.jpg"
    image.write_bytes(b"fake")
    _llm_config(llm_project, model="model-a")

    with ThreadPoolExecutor(max_workers=2) as executor:
        old_future = executor.submit(_analyze, pool, image, llm_project, strategy_path)
        try:
            assert factory_entered.wait(timeout=2)
            _llm_config(llm_project, model="model-b")
            new_future = executor.submit(_analyze, pool, image, llm_project, strategy_path)
            # 新配置不等旧工厂返回，先完成自己的创建与分析。
            new_result = new_future.result(timeout=2)
            assert new_result["pipeline"] is created[2]
            assert new_result["pipeline"].calls == 1
            assert 1 not in created
            stats = pool.stats()
            assert stats["creates"] == 1
            assert stats["pool_size"] == 1
        finally:
            release_factory.set()
        old_result = old_future.result(timeout=2)

    old_pipeline = old_result["pipeline"]
    assert old_pipeline is created[1]
    assert old_pipeline.calls == 1
    assert old_pipeline.closed == 1
    assert created[2].closed == 0
    stats = pool.stats()
    assert stats["creates"] == 2
    assert stats["destroys"] == 1
    assert stats["hits"] == 0
    assert stats["pool_size"] == 1
    again = _analyze(pool, image, llm_project, strategy_path)
    assert again["pipeline"] is created[2]
    assert again["pipeline"].calls == 2

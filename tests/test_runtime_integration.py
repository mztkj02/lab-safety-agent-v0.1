"""Web 分析入口与 PipelinePool、传感器观测时间的集成回归。"""

import io
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

pytest.importorskip("flask")
from runtime import PipelinePool, PoolTimeoutError  # noqa: E402
from server import create_app  # noqa: E402


@pytest.fixture()
def api_project(tmp_path):
    root = tmp_path / "project"
    (root / "ui").mkdir(parents=True)
    (root / "ui" / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root


def _write_report(image_path: Path, output_dir: Path, scenario: str, sensor_events=None, timestamp=None):
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "sample_id": image_path.stem,
        "input_path": str(image_path),
        "scenario": scenario,
        "mode": "mock",
        "analysis_mode": "multi_agent",
        "strategy_version": "v-test",
        "generated_at": "2026-12-11 15:00:00",
        "findings": [],
        "traces": [],
        "summary": {"total": 0},
        "config": {"sensor_events": sensor_events, "sensor_observed_at": timestamp},
    }
    (output_dir / f"{image_path.stem}_report.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / f"{image_path.stem}_report.md").write_text(
        f"# 安全分析报告：{image_path.stem}\n", encoding="utf-8"
    )
    return SimpleNamespace(to_dict=lambda: payload)


class _FakePool:
    def __init__(self):
        self.calls = []

    def analyze(self, image_path, **kwargs):
        self.calls.append({"image_path": image_path, **kwargs})
        return _write_report(image_path, kwargs["output_dir"], kwargs["scenario"],
                             kwargs.get("sensor_events"), kwargs.get("timestamp"))


def _post(client, **form):
    data = {"file": (io.BytesIO(b"fake-image"), "sample.jpg"), "mock": "true", **form}
    return client.post("/api/analyze", data=data, content_type="multipart/form-data")


def test_server_passes_observed_at_and_sensor_events_to_pool(api_project):
    app = create_app(api_project)
    pool = _FakePool()
    app.config["PIPELINE_POOL"] = pool
    events = [{"sensor_id": "gas-1", "type": "gas_detector", "value": "alarm",
               "timestamp": "2026-12-11T15:00:00+08:00", "zone": "fume_hood"}]
    response = _post(app.test_client(), observed_at="2026-12-11T07:00:00.000Z",
                     sensor_events=json.dumps(events))
    assert response.status_code == 200
    call = pool.calls[0]
    assert call["timestamp"] == "2026-12-11T07:00:00.000Z"
    assert call["sensor_events"] == events
    assert call["project_root"] == api_project
    assert call["strategy_path"] == api_project / "configs" / "strategy_current.json"


def test_server_without_sensor_fields_keeps_legacy_none_behavior(api_project):
    app = create_app(api_project)
    pool = _FakePool()
    app.config["PIPELINE_POOL"] = pool
    assert _post(app.test_client()).status_code == 200
    assert pool.calls[0]["timestamp"] is None
    assert pool.calls[0]["sensor_events"] is None


def test_server_rejects_bad_sensor_json_and_maps_pool_busy(api_project):
    app = create_app(api_project)
    pool = _FakePool()
    app.config["PIPELINE_POOL"] = pool
    client = app.test_client()
    assert _post(client, sensor_events="{bad-json").status_code == 400
    assert _post(client, sensor_events='["not-an-object"]').status_code == 400
    assert pool.calls == []

    class BusyPool:
        def analyze(self, *args, **kwargs):
            raise PoolTimeoutError("分析队列繁忙")

    app.config["PIPELINE_POOL"] = BusyPool()
    busy = _post(client)
    assert busy.status_code == 503
    assert "分析队列繁忙" in busy.get_json()["error"]


def test_server_reuses_pipeline_for_same_configuration(api_project, monkeypatch):
    import server as server_module

    constructed = []
    analyzed = []

    class FakePipeline:
        def __init__(self, *args, **kwargs):
            constructed.append(kwargs)

        def analyze(self, image_path, scenario, output_dir, sensor_events=None, timestamp=None):
            analyzed.append({"sensor_events": sensor_events, "timestamp": timestamp})
            return _write_report(image_path, output_dir, scenario, sensor_events, timestamp)

    monkeypatch.setattr(server_module, "SafetyAnalysisPipeline", FakePipeline)
    app = create_app(api_project)
    client = app.test_client()
    assert _post(client).status_code == 200
    assert _post(client).status_code == 200
    assert len(constructed) == 1
    assert len(analyzed) == 2
    stats = app.config["PIPELINE_POOL"].stats()
    assert stats["creates"] == 1
    assert stats["hits"] == 1
    assert stats["pool_size"] == 1


def test_pipeline_pool_forwards_timestamp_without_caching_it(tmp_path):
    strategy = tmp_path / "strategy.json"
    strategy.write_text("{}", encoding="utf-8")
    constructor_options = []
    analyze_calls = []

    class FakePipeline:
        def __init__(self, *args, **kwargs):
            constructor_options.append(kwargs)

        def analyze(self, image_path, scenario, output_dir, sensor_events=None, **kwargs):
            analyze_calls.append({"sensor_events": sensor_events, **kwargs})
            return "ok"

    pool = PipelinePool(max_size=2, idle_ttl=None, global_limit=1, project_limit=1,
                        factory=FakePipeline)
    events = [{"sensor_id": "gas-1"}]
    assert pool.analyze(
        tmp_path / "sample.jpg", project_root=tmp_path, strategy_path=strategy,
        scenario="chemistry_lab", output_dir=tmp_path / "out", force_mock=True,
        sensor_events=events, timestamp="2026-12-11T15:00:00+08:00",
    ) == "ok"
    assert pool.analyze(
        tmp_path / "sample.jpg", project_root=tmp_path, strategy_path=strategy,
        scenario="chemistry_lab", output_dir=tmp_path / "out", force_mock=True,
    ) == "ok"
    assert len(constructor_options) == 1
    assert "timestamp" not in constructor_options[0]
    assert analyze_calls[0] == {"sensor_events": events, "timestamp": "2026-12-11T15:00:00+08:00"}
    assert analyze_calls[1] == {"sensor_events": None}

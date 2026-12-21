"""model_zoo 的离线测试：全部使用 fake backend，不安装或下载模型。"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

import model_zoo as mz


class FakeBackend:
    def __init__(self, rows=None, error=None):
        self.rows = [] if rows is None else rows
        self.error = error
        self.calls = []

    def predict(self, image_path, **kwargs):
        self.calls.append((image_path, kwargs))
        if self.error is not None:
            raise self.error
        return self.rows


class FakeAdapter(mz.BaseVisionAdapter):
    name = "fake"
    default_model = "fake-model"
    requires_weights = False


def _write_weights(tmp_path: Path) -> Path:
    path = tmp_path / "models" / "fake.pt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fake")
    return path


def test_default_config_disables_every_adapter(project_root, monkeypatch):
    payload = json.loads((project_root / "configs" / "model_zoo.json").read_text(encoding="utf-8"))
    assert set(payload["adapters"]) == {
        "grounding_dino", "sam2", "rf_detr", "qwen3_vl",
        "anomalib", "supervision", "trackers",
    }
    assert all(row["enabled"] is False for row in payload["adapters"].values())
    assert payload["adapters"]["qwen3_vl"]["reuse_user_llm"] is True

    def forbidden_import(_name):
        pytest.fail("disabled adapters must not import backends")

    monkeypatch.setattr(mz.importlib, "import_module", forbidden_import)
    zoo = mz.ModelZoo(config=payload, project_root=project_root)
    for name in payload["adapters"]:
        result = zoo.predict(name, project_root / "unused.jpg")
        assert result.status == "unavailable"
        assert result.reason == "disabled"


def test_register_adapter_enable_and_unknown_adapter(monkeypatch):
    monkeypatch.setitem(mz._REGISTRY, "fake", FakeAdapter)
    zoo = mz.ModelZoo(config={"adapters": {"fake": {
        "enabled": True, "model": "fake-v1", "version": "test-version",
    }}})
    adapter = zoo.get_adapter("fake")
    assert isinstance(adapter, FakeAdapter)
    backend = FakeBackend([{"label": "beaker", "score": 0.8, "xyxy": [1, 2, 3, 4]}])
    adapter._backend_factory = lambda: backend
    image = Path("frame.jpg")

    result = zoo.predict("fake", image)
    assert result.status == "ok"
    assert result.detections[0].label == "beaker"
    assert backend.calls == [(image, {})]
    assert zoo.predict("not_registered", image).status == "unavailable"


def test_disabled_adapter_never_loads_backend():
    calls = []

    def factory():
        calls.append("loaded")
        return FakeBackend()

    adapter = FakeAdapter({"enabled": False}, backend_factory=factory)
    assert adapter.predict(Path("frame.jpg")).reason == "disabled"
    assert calls == []


def test_missing_dependency_is_lazy_and_degrades(tmp_path, monkeypatch):
    _write_weights(tmp_path)
    imports = []

    def missing(_name):
        imports.append(_name)
        raise ImportError("groundingdino is not installed")

    monkeypatch.setattr(mz.importlib, "import_module", missing)
    adapter = mz.GroundingDINOAdapter({
        "enabled": True,
        "weights_path": "models/fake.pt",
    }, project_root=tmp_path)
    assert imports == []

    result = adapter.predict(tmp_path / "frame.jpg")
    assert result.status == "unavailable"
    assert "missing dependency" in result.reason
    assert imports == ["groundingdino"]


def test_missing_weights_are_checked_before_import(tmp_path, monkeypatch):
    imports = []

    def forbidden_import(name):
        imports.append(name)
        raise AssertionError("dependency import should not happen")

    monkeypatch.setattr(mz.importlib, "import_module", forbidden_import)
    adapter = mz.GroundingDINOAdapter({
        "enabled": True,
        "weights_path": "models/missing.pt",
    }, project_root=tmp_path)

    result = adapter.predict(tmp_path / "frame.jpg")
    assert result.status == "unavailable"
    assert "weights not found" in result.reason
    assert imports == []


def test_schema_conversion_and_metadata_are_authoritative(tmp_path):
    _write_weights(tmp_path)
    backend = FakeBackend([
        {
            "class_name": "beaker",
            "score": 1.4,
            "xyxy": [1, 2, 3, 4],
            "masks": [[0, 1], [1, 0]],
            "source": "spoofed",
            "model": "spoofed",
            "version": "spoofed",
            "extra": "ignored",
        },
        {"label": "invalid-box", "confidence": float("nan"), "bbox": [0, 0, 0, 1]},
    ])
    adapter = mz.GroundingDINOAdapter({
        "enabled": True,
        "weights_path": "models/fake.pt",
        "model": "dino-test",
        "version": "v1",
    }, project_root=tmp_path, backend_factory=lambda: backend)

    result = adapter.predict(tmp_path / "frame.jpg")
    assert result.status == "ok"
    assert result.detections[0].to_dict() == {
        "label": "beaker",
        "confidence": 1.0,
        "bbox": [1.0, 2.0, 3.0, 4.0],
        "mask": [[0, 1], [1, 0]],
        "source": "grounding_dino",
        "model": "dino-test",
        "version": "v1",
    }
    assert result.detections[1].confidence == 0.0
    assert result.detections[1].bbox is None


def test_inference_failure_does_not_escape():
    adapter = mz.SupervisionAdapter(
        {"enabled": True},
        backend_factory=lambda: FakeBackend(error=RuntimeError("boom")),
    )
    result = adapter.predict(Path("frame.jpg"))
    assert result.status == "unavailable"
    assert "inference failed" in result.reason


def test_anomalib_can_only_emit_anomaly_candidate(tmp_path):
    _write_weights(tmp_path)
    adapter = mz.AnomalibAdapter({
        "enabled": True,
        "weights_path": "models/fake.pt",
    }, project_root=tmp_path, backend_factory=lambda: FakeBackend([
        {"label": "anomaly", "score": 0.91, "bbox": [0, 0, 10, 10]},
    ]))

    result = adapter.predict(tmp_path / "frame.jpg")
    assert result.status == "ok"
    item = result.detections[0].to_dict()
    assert item["label"] == "anomaly_candidate"
    assert item["source"] == "anomalib"
    assert "status" not in item
    assert "severity" not in item
    assert "confirmed" not in item


def test_qwen_reuses_user_config_and_ignores_weights_override(tmp_path, monkeypatch):
    settings = {
        "provider": "openai",
        "base_url": "https://example.invalid/v1",
        "model": "qwen3-vl-user-configured",
        "image_format": "data_uri",
        "api_key": "test-secret",
    }

    class FakeLLM:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def predict(self, image_path, **kwargs):
            return [{"label": "candidate", "score": 0.7, "bbox": [0, 0, 5, 5]}]

    fake_llm = types.SimpleNamespace(
        load_llm_settings=lambda _root: dict(settings),
        OpenAICompatibleVisionLLM=FakeLLM,
    )
    monkeypatch.setitem(sys.modules, "llm", fake_llm)
    real_import = mz.importlib.import_module
    imports = []

    def tracked_import(name):
        imports.append(name)
        return real_import(name)

    monkeypatch.setattr(mz.importlib, "import_module", tracked_import)
    adapter = mz.Qwen3VLAdapter({
        "enabled": True,
        "model": "must-not-override",
        "weights_path": "models/missing.pt",
    }, project_root=tmp_path)

    result = adapter.predict(tmp_path / "frame.jpg")
    assert result.status == "ok"
    assert result.detections[0].model == settings["model"]
    assert result.detections[0].version == "user-configured"
    assert adapter.weights_path is None
    assert adapter._backend.kwargs == {
        "api_key": settings["api_key"],
        "base_url": settings["base_url"],
        "model": settings["model"],
        "provider": settings["provider"],
    }
    assert imports == ["llm"]


def test_probe_reports_unwired_skeleton_without_inference(tmp_path, monkeypatch):
    _write_weights(tmp_path)
    monkeypatch.setattr(mz.importlib, "import_module", lambda _name: object())
    adapter = mz.GroundingDINOAdapter({
        "enabled": True,
        "weights_path": "models/fake.pt",
    }, project_root=tmp_path)

    result = adapter.probe()
    assert result.status == "unavailable"
    assert "inference not implemented" in result.reason

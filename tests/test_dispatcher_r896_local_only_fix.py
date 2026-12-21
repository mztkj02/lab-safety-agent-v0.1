"""r896 MD-01/MD-13 回归：local_only 必须验证 base_url 是否真的本机。

总原则：``kind == "local"`` 只是配置标签，不是“图片不出本机”的证据。
- local_only 下，local 后端的 base_url 必须是 loopback（或 unspecified 0.0.0.0）才可入候选；
- ``_is_local_url`` 不能再用 ``host.startswith("127.")`` 的前缀判断（127.evil.example 是公网域名）；
- registry 的 local_endpoint 填远端 URL、LocalBackend 直接填远端 URL、settings 的 127.* 伪装域名
  都必须在 local_only 被排除，且不会调用后端。

全部用 fake/scripted 或只算 candidates，不发网络请求。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src",):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import model_dispatcher_r880 as md  # noqa: E402

FAKE_KEY = "sk-r896-test-not-a-real-key"


def _sentinel_called():
    called = []

    def call_vision(image, prompt, max_tokens=None, expect_json=False):
        called.append(1)
        return {"ok": True, "text": "should-not-run", "data": {"risk": "none"},
                "backend": "remote_local", "kind": "local", "model": "m",
                "latency_s": 0.0, "usage": {}, "error_kind": None,
                "error_kind_zh": "", "error": None}

    return called, call_vision


@pytest.mark.parametrize("base_url", [
    "https://example.invalid/v1",
    "http://192.168.1.10:11434/v1",
    "http://127.evil.example/v1",
    "http://localhost.evil.com/v1",
    "http://127.0.0.1@evil.example/v1",
])
def test_local_only_excludes_kind_local_without_loopback_base_url(base_url):
    backend = md.LocalBackend("remote_local", "m", base_url=base_url)
    dispatcher = md.Dispatcher([backend], policy="local_only")
    plan = dispatcher.candidates()
    assert plan["selected"] == [], f"local_only selected non-loopback base_url={base_url!r}"
    assert plan["excluded"][0]["backend"] == "remote_local"
    assert any("base_url" in r for r in plan["excluded"][0]["reasons"])
    assert plan["budget"] == 0


def test_local_only_remote_local_dispatch_never_calls_backend():
    backend = md.LocalBackend("remote_local", "m", base_url="https://example.invalid/v1")
    called, sentinel = _sentinel_called()
    backend.call_vision = sentinel
    result = md.Dispatcher([backend], policy="local_only").dispatch_vision(
        "vision", b"not-even-opened", "看图",
    )
    assert result["ok"] is False
    assert result["fallback"] == "human_review"
    assert result["attempts"] == []
    assert result["model_used"] is None
    assert called == []


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:11434/v1",
    "http://localhost:11434/v1",
    "http://localhost.:11434/v1",
    "http://[::1]:11434/v1",
    "http://0.0.0.0:11434/v1",
])
def test_is_local_url_accepts_real_loopback_forms(url):
    assert md._is_local_url(url) is True


@pytest.mark.parametrize("url", [
    "http://127.evil.example/v1",
    "http://127.0.0.1.evil.example/v1",
    "http://127.0.0.1@evil.example/v1",
    "https://192.168.1.10:11434/v1",
    "https://10.0.0.5:11434/v1",
    "https://evil.example/?next=http://127.0.0.1:11434/v1",
    "not-a-url",
    "",
    None,
])
def test_is_local_url_rejects_spoofed_or_remote_hosts(url):
    assert md._is_local_url(url) is False


def test_backend_from_llm_settings_spoofed_127_host_is_api_and_excluded_by_local_only():
    backend = md.backend_from_llm_settings({
        "provider": "openai",
        "base_url": "https://127.evil.example/v1",
        "model": "m",
        "api_key": FAKE_KEY,
    })
    assert backend is not None
    assert isinstance(backend, md.OpenAICompatBackend)
    assert backend.kind == "api"
    plan = md.Dispatcher([backend], policy="local_only").candidates()
    assert plan["selected"] == []
    assert plan["excluded"][0]["backend"] == "settings_llm"


def test_backend_from_llm_settings_loopback_still_local():
    backend = md.backend_from_llm_settings({
        "provider": "openai", "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5-vl", "api_key": "",
    })
    assert isinstance(backend, md.LocalBackend)
    selected = md.Dispatcher([backend], policy="local_only").candidates()["selected"]
    assert [b.name for b in selected] == ["settings_llm"]


def test_registry_local_endpoint_with_remote_base_url_is_excluded_by_local_only():
    registry = {"schema_version": 1, "models": [{
        "id": "lan_ollama", "kind": "local_endpoint",
        "baseURL": "https://example.invalid/v1", "apiKeyEnv": None,
        "model": "m", "capabilities": ["vision"], "enabled": True,
    }]}
    backends, _notes = md.build_backends_from_registry(registry, env={})
    assert len(backends) == 1 and backends[0].kind == "local"
    plan = md.Dispatcher(backends, policy="local_only").candidates()
    assert plan["selected"] == []
    assert plan["excluded"][0]["backend"] == "lan_ollama"


def test_local_only_excludes_local_backend_without_base_url_metadata():
    # 没有 base_url 的“local”只是 label，不能证明本机；fail-closed 排除。
    backend = md._ScriptedBackend("label_only", kind="local")
    plan = md.Dispatcher([backend], policy="local_only").candidates()
    assert plan["selected"] == []
    assert plan["excluded"][0]["backend"] == "label_only"


def test_local_backend_with_none_base_url_normalizes_to_default_loopback():
    backend = md.LocalBackend("explicit_none", "m", base_url=None)
    assert backend.base_url == md.LocalBackend.DEFAULT_BASE_URL
    selected = md.Dispatcher([backend], policy="local_only").candidates()["selected"]
    assert [b.name for b in selected] == ["explicit_none"]

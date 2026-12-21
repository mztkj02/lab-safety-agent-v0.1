"""r896 regression tests for PF-01 (local-host spoof) and PF-02 (plain HTTP remote).

Only temp dirs / fake secrets; no network requests.
"""
from __future__ import annotations

import json

import pytest

import model_gateway as gw
import model_profiles_r888 as mp

LEGACY_KEY = "FAKE-PROFILES-SECURITY-R896"


def _legacy_http_profile() -> dict:
    return {
        "id": "legacy-http",
        "name": "legacy http",
        "provider": "custom",
        "base_url": "http://api.example.com/v1",
        "model": "m",
        "api_key": LEGACY_KEY,
        "protocol": "openai",
        "tasks": {"recognition": True, "risk": True, "orchestrator": False},
        "enabled": True,
        "created_at": "2026-12-21T00:00:00+00:00",
        "updated_at": "2026-12-21T00:00:00+00:00",
    }


def _write_store(path, profile: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "schema": mp.SCHEMA,
        "profiles": [profile],
        "active_default": profile["id"],
    }, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------
# PF-01: _is_local_url must not trust string prefixes/suffixes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("url", [
    "https://127.evil.example/v1",
    "https://127.0.0.1.evil.example/v1",
    "https://localhost.evil.example/v1",
    "https://foo.local/v1",
    "http://127.evil.example:11434/v1",
])
def test_is_local_url_rejects_spoofed_prefix_or_suffix(url):
    assert mp._is_local_url(url) is False


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:11434/v1",
    "http://127.0.0.2:11434/v1",
    "http://localhost:11434/v1",
    "http://localhost.:11434/v1",
    "http://[::1]:11434/v1",
])
def test_is_local_url_accepts_real_loopback(url):
    assert mp._is_local_url(url) is True


def test_spoofed_local_profile_is_not_usable_or_dispatchable(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    v = mp.add_profile(
        "spoofed", "custom", "https://127.evil.example/v1", "m",
        api_key="", tasks={"risk": True}, path=store,
    )
    assert v["usable"] is False
    assert any("API Key" in w for w in v["warnings"])
    assert mp.to_dispatcher_candidates("risk", path=store, require_key=True) == []
    assert mp.profiles_for("risk", path=store)[0]["usable"] is False

    # require_key=False may list it as a *remote* candidate, but never as LocalBackend.
    backends = mp.to_dispatcher_backends("risk", path=store, require_key=False)
    assert backends
    assert all(type(b).__name__ != "LocalBackend" for b in backends)
    assert all(b.kind != "local" for b in backends)


# ---------------------------------------------------------------------------
# PF-02: new remote plain HTTP profiles must be rejected
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("url", [
    "http://api.example.com/v1",
    "http://192.0.2.10:8000/v1",
    "http://127.evil.example/v1",
])
def test_add_profile_rejects_remote_plain_http(tmp_path, url):
    store = tmp_path / "configs" / "llm_profiles.json"
    with pytest.raises(mp.ProfileError, match="https"):
        mp.add_profile("plain", "custom", url, "m", api_key="FAKE-X",
                       tasks={"risk": True}, path=store)
    # add_profile 会先 load（首次可能建空 store），但不得留下这次被拒的档案。
    assert mp.list_profiles(store) == []


def test_validate_base_url_rejects_remote_http_but_allows_loopback_http():
    with pytest.raises(mp.ProfileError, match="https"):
        mp.validate_base_url("http://api.example.com/v1")
    assert mp.validate_base_url("http://localhost:11434/v1") == "http://localhost:11434/v1"
    assert mp.validate_base_url("http://127.0.0.1:11434/v1") == "http://127.0.0.1:11434/v1"
    assert mp.validate_base_url("https://api.example.com/v1") == "https://api.example.com/v1"


def test_update_profile_rejects_remote_http_and_keeps_old_key(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    added = mp.add_profile("safe", "openai", "https://api.openai.com/v1", "m",
                           api_key=LEGACY_KEY, path=store)
    with pytest.raises(mp.ProfileError, match="https"):
        mp.update_profile(added["id"], base_url="http://api.example.com/v1", path=store)
    raw = mp.get_profile(added["id"], include_key=True, path=store)
    assert raw["api_key"] == LEGACY_KEY
    assert raw["base_url"] == "https://api.openai.com/v1"


def test_legacy_remote_http_profile_loads_but_is_warned_and_unusable(tmp_path, monkeypatch):
    store = tmp_path / "configs" / "llm_profiles.json"
    _write_store(store, _legacy_http_profile())

    view = mp.get_profile("legacy-http", path=store)
    assert view["has_key"] is True
    assert view["usable"] is False
    assert any("https" in w and "明文" in w for w in view["warnings"])

    assert mp.to_dispatcher_candidates("risk", path=store, require_key=True) == []
    assert mp.to_dispatcher_backends("risk", path=store) == []

    # build/probe must refuse before any client class is constructed (no network).
    def _boom():
        raise AssertionError("_load_llm_classes must not be called for remote http")

    monkeypatch.setattr(mp, "_load_llm_classes", _boom)
    with pytest.raises(mp.ProfileError, match="https"):
        mp.build_llm_callable("legacy-http", path=store)
    result = mp.probe_profile("legacy-http", path=store)
    assert result["ok"] is False
    assert "https" in result.get("error", "")


# ---------------------------------------------------------------------------
# PF-02 on model_gateway: reject new remote http; never send health auth over it
# ---------------------------------------------------------------------------


def test_gateway_local_helper_rejects_spoofed_hosts():
    assert gw._is_local_url("https://127.evil.example/v1") is False
    assert gw._is_local_url("https://foo.local/v1") is False
    assert gw._is_local_url("http://127.0.0.1:11434/v1") is True
    assert gw._is_local_url("http://localhost:11434/v1") is True


@pytest.mark.parametrize("kind", ["api", "local_endpoint"])
def test_gateway_add_user_model_rejects_remote_plain_http(kind):
    registry = {"schema_version": 1, "models": []}
    with pytest.raises(ValueError, match="https"):
        gw.add_user_model(
            "plain", kind=kind, base_url="http://api.example.com/v1",
            api_key_env="GW_FAKE_KEY", registry=registry, save=False,
        )
    assert registry["models"] == []


def test_gateway_add_user_model_allows_local_http():
    registry = {"schema_version": 1, "models": []}
    entry = gw.add_user_model(
        "local", kind="local_endpoint", base_url="http://127.0.0.1:11434/v1",
        registry=registry, save=False,
    )
    assert entry["baseURL"] == "http://127.0.0.1:11434/v1"
    assert len(registry["models"]) == 1


def test_gateway_check_health_refuses_remote_http_without_network(monkeypatch):
    calls = []

    def fake_get_models(*args, **kwargs):
        calls.append((args, kwargs))
        return 200, ["m"], "HTTP 200"

    monkeypatch.setattr(gw, "_get_models", fake_get_models)
    entry = {
        "id": "legacy-http", "kind": "api",
        "baseURL": "http://api.example.com/v1", "apiKeyEnv": "GW_FAKE_KEY",
    }
    result = gw.check_health(entry, timeout=1.0, env={"GW_FAKE_KEY": LEGACY_KEY})
    assert calls == []
    assert result["status"] == "unreachable"
    assert "https" in result["detail"]
    assert LEGACY_KEY not in json.dumps(result, ensure_ascii=False)

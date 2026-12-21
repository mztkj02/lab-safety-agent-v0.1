"""r896 P1 final: API keys at rest are DPAPI-protected (Windows), with legacy migration.

No real API keys, no network. DPAPI-dependent tests skip on non-Windows.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

import model_profiles_r888 as mp
import secret_store_r896 as ss
from llm import load_llm_settings

KEY = "FAKE-DPAPI-PROFILE-KEY-0001"
LLM_KEY = "FAKE-DPAPI-LLM-KEY-0002"


def _profile(pid: str = "legacy", key: str = KEY) -> dict:
    return {
        "id": pid, "name": pid, "provider": "openai",
        "base_url": "https://api.openai.com/v1", "model": "m",
        "api_key": key, "protocol": "openai",
        "tasks": {"recognition": True, "risk": True, "orchestrator": False},
        "enabled": True,
        "created_at": "2026-12-22T00:00:00+00:00",
        "updated_at": "2026-12-22T00:00:00+00:00",
    }


def _legacy_store(key: str = KEY) -> str:
    return json.dumps({
        "schema": mp.SCHEMA, "profiles": [_profile("legacy", key)], "active_default": "legacy",
    }, ensure_ascii=False)


def _no_key_in_dir(folder: Path, key: str) -> None:
    for path in folder.rglob("*"):
        if path.is_file():
            assert key not in path.read_text(encoding="utf-8", errors="ignore"), path


# ---------------------------------------------------------------------------
# secret_store general contract
# ---------------------------------------------------------------------------


def test_plaintext_legacy_values_still_read_as_before():
    assert ss.unprotect_secret("sk-legacy-looking-plaintext") == "sk-legacy-looking-plaintext"


@pytest.mark.parametrize("token", [
    "dpapi:v1:not-valid-base64!!",
    "dpapi:v1:" + "A" * 20,
    "dpapi:v2:AAAA",
    "keyring:v1:missing-user",
    "env:v1:PF03_NO_SUCH_ENV_896",
])
def test_damaged_or_unknown_tokens_raise_secret_decrypt_error(token):
    with pytest.raises(ss.SecretDecryptError):
        ss.unprotect_secret(token)


def test_env_reference_token(monkeypatch):
    monkeypatch.setenv("PF03_ENV_REF_KEY_896", "env-secret-value")
    assert ss.unprotect_secret("env:v1:PF03_ENV_REF_KEY_896") == "env-secret-value"


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI test")
def test_dpapi_roundtrip_and_token_is_not_plaintext():
    token = ss.protect_secret(KEY, account="unit-test")
    assert token.startswith(ss.DPAPI_PREFIX)
    assert KEY not in token
    assert ss.looks_like_protected_secret(token)
    assert ss.unprotect_secret(token, account="unit-test") == KEY


# ---------------------------------------------------------------------------
# model_profiles.json: save encrypts, reload decrypts
# ---------------------------------------------------------------------------


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI test")
def test_profile_save_encrypts_disk_and_load_decrypts(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    a = mp.add_profile("enc", "openai", "https://api.openai.com/v1", "m",
                       api_key=KEY, path=store)
    raw = store.read_text(encoding="utf-8")
    assert KEY not in raw
    disk = json.loads(raw)
    assert ss.looks_like_protected_secret(disk["profiles"][0]["api_key"])

    loaded = mp.load_profiles(store)
    assert loaded["profiles"][0]["api_key"] == KEY
    assert mp.get_profile(a["id"], include_key=True, path=store)["api_key"] == KEY
    assert mp.get_profile(a["id"], path=store)["has_key"] is True
    _no_key_in_dir(tmp_path, KEY)


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI test")
def test_legacy_plaintext_profile_is_migrated_with_backup(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(_legacy_store(), encoding="utf-8")

    loaded = mp.load_profiles(store)
    assert loaded["profiles"][0]["api_key"] == KEY

    raw = store.read_text(encoding="utf-8")
    assert KEY not in raw
    assert ss.looks_like_protected_secret(json.loads(raw)["profiles"][0]["api_key"])
    bak = store.with_name(store.name + ".bak")
    assert bak.is_file() and KEY not in bak.read_text(encoding="utf-8")
    assert mp.load_profiles(store)["profiles"][0]["api_key"] == KEY


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI test")
def test_damaged_profile_ciphertext_does_not_crash_or_become_key(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    store.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(_legacy_store())
    data["profiles"][0]["api_key"] = "dpapi:v1:AAAA-not-a-valid-blob"
    store.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    loaded = mp.load_profiles(store)  # must not raise
    assert loaded["profiles"][0]["api_key"] == ""
    view = mp.get_profile("legacy", path=store)
    assert view["has_key"] is False and view["usable"] is False
    assert "dpapi:v1:AAAA-not-a-valid-blob" not in json.dumps(mp.public_state(store), ensure_ascii=False)
    assert view.get("api_key_masked", "") == ""


# ---------------------------------------------------------------------------
# llm_config.json: old plaintext migrated, load returns plaintext, damaged -> ""
# ---------------------------------------------------------------------------


def _clear_llm_env(monkeypatch):
    for name in ("SAFETY_LLM_PROVIDER", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                 "SAFETY_LLM_IMAGE_FORMAT", "SAFETY_LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def _write_llm_config(tmp_path: Path, key: str) -> Path:
    path = tmp_path / "configs" / "llm_config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "provider": "openai", "base_url": "https://api.example.com/v1",
        "model": "m", "image_format": "data_uri", "api_key": key,
    }), encoding="utf-8")
    return path


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI test")
def test_llm_config_plaintext_is_migrated_and_decrypts(tmp_path, monkeypatch):
    _clear_llm_env(monkeypatch)
    cfg = _write_llm_config(tmp_path, LLM_KEY)
    assert load_llm_settings(tmp_path)["api_key"] == LLM_KEY

    raw = cfg.read_text(encoding="utf-8")
    assert LLM_KEY not in raw
    assert ss.looks_like_protected_secret(json.loads(raw)["api_key"])
    bak = cfg.with_name(cfg.name + ".bak")
    assert bak.is_file() and LLM_KEY not in bak.read_text(encoding="utf-8")
    assert load_llm_settings(tmp_path)["api_key"] == LLM_KEY


def test_llm_config_damaged_ciphertext_does_not_crash_or_become_key(tmp_path, monkeypatch):
    _clear_llm_env(monkeypatch)
    cfg = _write_llm_config(tmp_path, "dpapi:v1:AAAA-not-a-valid-blob")
    assert load_llm_settings(tmp_path)["api_key"] == ""
    assert "dpapi:v1:AAAA-not-a-valid-blob" not in json.dumps(load_llm_settings(tmp_path))
    # damaged ciphertext must not trigger an endless rewrite loop
    assert cfg.read_text(encoding="utf-8").count("dpapi:v1:AAAA-not-a-valid-blob") == 1


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI test")
def test_encrypted_llm_config_migrates_into_profile_plaintext(tmp_path, monkeypatch):
    _clear_llm_env(monkeypatch)
    cfg = _write_llm_config(tmp_path, LLM_KEY)
    assert load_llm_settings(tmp_path)["api_key"] == LLM_KEY  # migrates llm_config to token
    assert LLM_KEY not in cfg.read_text(encoding="utf-8")

    store = tmp_path / "configs" / "llm_profiles.json"
    raw = mp.load_profiles(store, cfg)
    assert raw["profiles"][0]["api_key"] == LLM_KEY
    assert LLM_KEY not in store.read_text(encoding="utf-8")
    assert ss.looks_like_protected_secret(
        json.loads(store.read_text(encoding="utf-8"))["profiles"][0]["api_key"]
    )


def test_migrate_damaged_llm_config_key_yields_empty_profile_key(tmp_path, monkeypatch):
    _clear_llm_env(monkeypatch)
    cfg = _write_llm_config(tmp_path, "dpapi:v1:AAAA-not-a-valid-blob")
    store = tmp_path / "configs" / "llm_profiles.json"
    raw = mp.load_profiles(store, cfg)
    assert raw["profiles"][0]["api_key"] == ""
    assert "dpapi:v1:" not in store.read_text(encoding="utf-8")

"""R3 src-llm P2 回归：远程 http 拒绝（settings/server/roles/registry）、local_first+cheap 排序。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import llm  # noqa: E402
import model_roles as mr  # noqa: E402
import model_dispatcher_r880 as md  # noqa: E402


def test_r3_llm_02_validate_settings_rejects_remote_http():
    with pytest.raises(ValueError):
        llm.validate_llm_settings({"base_url": "http://api.example.com/v1", "api_key": "k"})
    ok = llm.validate_llm_settings({"base_url": "http://127.0.0.1:11434/v1", "api_key": "k"})
    assert ok["base_url"].startswith("http://127.0.0.1")


def test_r3_llm_03_model_roles_rejects_remote_http():
    entry = {
        "role": "review.secondary", "enabled": True,
        "provider": "openai", "base_url": "http://api.review.example.com/v1",
        "model": "m", "model_family": "fam", "credential_ref": "MY_ROLE_KEY",
        "timeout_s": 10, "max_calls": 1, "max_tokens": 100,
        "budget": {"max_calls": 1, "max_tokens": 100},
        "independence_group": "g",
    }
    reg = mr.load_role_config({"version": "t", "agents": {"roles": [entry]}},
                              credential_resolver=lambda ref: True)
    cfg = reg["review.secondary"]
    assert cfg.enabled is False
    assert any(e.get("code") == "insecure_remote_http" for e in cfg.errors)


def _backend(name, cost_tier, kind="api"):
    kwargs = {"base_url": "http://127.0.0.1:11434/v1"} if kind == "local" else {}
    b = md._ScriptedBackend(name, model=name, script=[{"ok": True, "text": "ok"}],
                            kind=kind, **kwargs)
    b.cost_tier = cost_tier
    return b


def test_r3_llm_04_local_first_cheap_prefers_local():
    cloud = _backend("cloud", "free_api", "api")
    local = _backend("local", "free_local", "local")
    cloud.health = "ok"
    local.health = "unknown"
    d = md.Dispatcher([cloud, local], policy="local_first", model_policy="cheap")
    selected = [b.name for b in d.candidates()["selected"]]
    assert selected == ["local", "cloud"]

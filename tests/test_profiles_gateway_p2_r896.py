"""r896 P2 regressions: PF-04/05/07/08/09/10 (audit-profiles).

All temp dirs, fake secrets, no network. PF-06 is a recorded handoff (see P2_FIX).
"""
from __future__ import annotations

import json
import threading

import pytest

import model_gateway as gw
import model_profiles_r888 as mp

P2_KEY = "FAKE-P2-PROFILES-KEY-0001"


def _valid_cfg() -> dict:
    return {
        "provider": "openai",
        "base_url": "https://api.example.com/v1",
        "model": "m",
        "api_key": P2_KEY,
    }


# ---------------------------------------------------------------------------
# PF-04  origin: default ports and trailing dot are equivalent
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("a,b", [
    ("https://api.example.com/v1", "https://api.example.com:443/v1"),
    ("http://api.example.com/v1", "http://api.example.com:80/v1"),
    ("https://api.example.com./v1", "https://api.example.com/v1"),
])
def test_pf04_origin_normalizes_default_port_and_trailing_dot(a, b):
    assert mp._origin(a) == mp._origin(b)


def test_pf04_update_to_explicit_default_port_keeps_key_and_enabled(tmp_path):
    store = tmp_path / "llm_profiles.json"
    a = mp.add_profile("Origin", "custom", "https://api.example.com/v1", "m",
                       api_key=P2_KEY, path=store)
    v = mp.update_profile(a["id"], base_url="https://api.example.com:443/v1", path=store)
    assert v["has_key"] is True and v["enabled"] is True
    assert not any("源站" in w for w in v["warnings"])
    assert mp.get_profile(a["id"], include_key=True, path=store)["api_key"] == P2_KEY


# ---------------------------------------------------------------------------
# PF-05  failed/empty migration must not poison future retry
# ---------------------------------------------------------------------------


def test_pf05_failed_migration_does_not_create_empty_store_and_retries(tmp_path):
    store = tmp_path / "llm_profiles.json"
    cfg = tmp_path / "llm_config.json"
    cfg.write_text("{bad json", encoding="utf-8")
    result = mp.migrate_from_llm_config(store, cfg)
    assert result["reason"] == "invalid_llm_config"
    assert not store.exists(), "失败迁移不得留下空 store（会挡住后续重试）"

    cfg.write_text(json.dumps(_valid_cfg()), encoding="utf-8")
    raw = mp.load_profiles(store)
    assert [p["id"] for p in raw["profiles"]] == ["default"]
    assert raw["profiles"][0]["api_key"] == P2_KEY


def test_pf05_first_load_without_config_does_not_create_empty_store(tmp_path):
    store = tmp_path / "llm_profiles.json"
    raw = mp.load_profiles(store)
    assert raw["profiles"] == [] and raw["active_default"] is None
    assert not store.exists()

    # 旧配置之后才出现（用户依次填/写入）仍能自动迁移
    cfg = tmp_path / "llm_config.json"
    cfg.write_text(json.dumps(_valid_cfg()), encoding="utf-8")
    raw2 = mp.load_profiles(store)
    assert [p["id"] for p in raw2["profiles"]] == ["default"]


# ---------------------------------------------------------------------------
# PF-07  add_user_model(registry=list) updates the caller's list
# ---------------------------------------------------------------------------


def test_pf07_add_user_model_mutates_list_registry(tmp_path):
    reg: list = []
    weights = [str(tmp_path / "w.pt")]
    first = gw.add_user_model("list_model", kind="local_weights", weights_paths=weights,
                              capabilities=["bbox"], registry=reg, save=False)
    assert [m["id"] for m in reg] == ["list_model"]
    assert reg[0] == first

    second = gw.add_user_model("list_model", kind="local_weights", weights_paths=weights,
                               capabilities=["bbox"], weight_for_fusion=0.7,
                               registry=reg, save=False, replace=True)
    assert len(reg) == 1
    assert reg[0] == second and reg[0]["weight_for_fusion"] == 0.7


# ---------------------------------------------------------------------------
# PF-08  check_health scrubs secrets in every returned field
# ---------------------------------------------------------------------------


def test_pf08_check_health_scrubs_secret_in_endpoint_models(monkeypatch):
    secret = "FAKE-P2-SECRET-ECHO-9999"
    monkeypatch.setattr(
        gw, "_get_models",
        lambda url, headers=None, timeout=3.0: (200, [secret, "normal-model"], "HTTP 200"),
    )
    entry = {
        "id": "echo", "kind": "api", "baseURL": "https://api.example.com/v1",
        "apiKeyEnv": "GW_FAKE_P2_KEY",
    }
    res = gw.check_health(entry, timeout=1.0, env={"GW_FAKE_P2_KEY": secret})
    assert res["status"] == "ok"
    assert secret not in json.dumps(res, ensure_ascii=False)
    assert secret not in json.dumps(entry["last_health"], ensure_ascii=False)
    assert "normal-model" in res["endpoint_models"]
    assert any("***" in item for item in res["endpoint_models"])


# ---------------------------------------------------------------------------
# PF-09  concurrent add_user_model: no lost updates / temp-file collision
# ---------------------------------------------------------------------------


def test_pf09_concurrent_add_user_model_no_lost_update(tmp_path):
    path = tmp_path / "model_registry.json"
    path.write_text('{"schema_version": 1, "models": []}', encoding="utf-8")
    n = 12
    barrier = threading.Barrier(n)
    errors: list[str] = []

    def work(i: int) -> None:
        try:
            barrier.wait(timeout=10)
            gw.add_user_model(
                f"m{i}", kind="local_weights", weights_paths=[str(tmp_path / f"w{i}.pt")],
                capabilities=["bbox"], registry_path=path,
            )
        except Exception as exc:  # noqa: BLE001 - test records everything
            errors.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert all(not t.is_alive() for t in threads)
    assert errors == []
    loaded = gw.load_registry(path)
    assert {m["id"] for m in loaded["models"]} == {f"m{i}" for i in range(n)}


# ---------------------------------------------------------------------------
# PF-10  _models_url: query preserved in the right place, fragment dropped
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("base, expected", [
    ("https://h.example/v1?api-version=1", "https://h.example/v1/models?api-version=1"),
    ("https://h.example/v1/?token=x", "https://h.example/v1/models?token=x"),
    ("https://h.example/v1#frag", "https://h.example/v1/models"),
    ("http://127.0.0.1:11434?x=1", "http://127.0.0.1:11434/v1/models?x=1"),
    ("https://h.example/v1/models?x=1", "https://h.example/v1/models?x=1"),
])
def test_pf10_models_url_handles_query_and_fragment(base, expected):
    assert gw._models_url(base) == expected

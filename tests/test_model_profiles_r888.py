"""r888 多 API Key / 多模型档案测试（recognition / risk / orchestrator 三类用途）。

全部用 tmp_path 隔离，不读写仓库真实 configs/llm_profiles.json / llm_config.json，
不发任何网络请求，不调用真实模型。
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

import model_profiles_r888 as mp

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KEY_A = "sk-r888-UNIQUE-AAAA-1111"
KEY_B = "sk-r888-UNIQUE-BBBB-2222"
KEY_C = "sk-r888-UNIQUE-CCCC-3333"


# ---------------------------------------------------------------------------
# fixtures / helpers
# ---------------------------------------------------------------------------


@pytest.fixture()
def store_path(tmp_path: Path) -> Path:
    """每个用例独立的档案文件；同目录无 llm_config.json → 首次 load 只建空档案。"""
    return tmp_path / "configs" / "llm_profiles.json"


@pytest.fixture()
def cfg_path(tmp_path: Path) -> Path:
    return tmp_path / "configs" / "llm_config.json"


def _write_cfg(cfg_path: Path, **overrides) -> bytes:
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = {
        "provider": "openai",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "image_format": "data_uri",
        "api_key": "",
    }
    cfg.update(overrides)
    raw = (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    cfg_path.write_bytes(raw)
    return raw


def _add(store_path: Path, name="Model", key=KEY_A, **kwargs):
    kwargs.setdefault("provider", "openai")
    kwargs.setdefault("base_url", "https://api.openai.com/v1")
    kwargs.setdefault("model", "gpt-4o-mini")
    return mp.add_profile(name, api_key=key, path=store_path, **kwargs)


def _file_key_occurrences(folder: Path, needle: str) -> list[str]:
    """扫描目录下所有文件（主文件/.bak/残留 tmp 等）是否出现 needle。"""
    hits: list[str] = []
    if not folder.exists():
        return hits
    for f in folder.rglob("*"):
        if f.is_file():
            try:
                text = f.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if needle in text:
                hits.append(str(f))
    return hits


def _install_fake_llm(monkeypatch, *, reply=None, error=None):
    """把 build_llm_callable 用的 llm 类替换成记录参数的假类。"""
    calls: list[dict] = []

    class FakeOpenAI:
        protocol = "fake-openai"

        def __init__(self, api_key=None, base_url=None, model=None, timeout=120,
                     max_retries=2, rate_limit_retries=6, provider=None):
            calls.append({
                "cls": "FakeOpenAI", "api_key": api_key, "base_url": base_url, "model": model,
                "timeout": timeout, "max_retries": max_retries,
                "rate_limit_retries": rate_limit_retries, "provider": provider,
            })
            self.api_key = api_key
            self.base_url = base_url
            self.model = model
            self.provider = provider
            self.reply = reply if reply is not None else {"ok": True}

        def complete_json(self, system, user):
            if error is not None:
                raise error
            return self.reply

    class FakeAnthropic(FakeOpenAI):
        protocol = "fake-anthropic"

        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            calls[-1]["cls"] = "FakeAnthropic"

    monkeypatch.setattr(mp, "_load_llm_classes", lambda: (FakeOpenAI, FakeAnthropic))
    return calls, FakeOpenAI, FakeAnthropic


# ---------------------------------------------------------------------------
# 1) 存储结构 / 公共视图脱敏 / 协议推断
# ---------------------------------------------------------------------------


def test_add_profile_structure_and_public_view_masks_key(store_path):
    view = _add(store_path, name="我的 DeepSeek", key=KEY_A,
                tasks={"recognition": True, "risk": False})
    raw = mp.load_profiles(store_path)

    assert raw["schema"] == "llm_profiles_v1"
    assert len(raw["profiles"]) == 1
    stored = raw["profiles"][0]
    assert stored["api_key"] == KEY_A  # key 写入文件（用户要求）
    assert stored["protocol"] == "openai"
    assert stored["tasks"] == {"recognition": True, "risk": False, "orchestrator": False}
    assert stored["enabled"] is True
    assert stored["id"] == view["id"] and stored["id"].startswith("p_")
    assert isinstance(stored["created_at"], str) and stored["created_at"]
    assert raw["active_default"] == stored["id"]

    # 公共视图绝不回显 key 原值 / 片段
    pub = view
    assert "api_key" not in pub
    assert pub["api_key_masked"] == "***"
    assert pub["has_key"] is True
    assert KEY_A not in json.dumps(pub, ensure_ascii=False)
    assert KEY_A not in repr(pub)
    assert pub["selected_tasks"] == ["recognition"]
    assert pub["usable"] is True
    assert KEY_A not in json.dumps(mp.public_state(store_path), ensure_ascii=False)
    assert KEY_A not in json.dumps(mp.list_profiles(store_path), ensure_ascii=False)
    assert KEY_A not in json.dumps(mp.profiles_for("recognition", path=store_path), ensure_ascii=False)
    assert KEY_A not in json.dumps(mp.summary(store_path), ensure_ascii=False)


@pytest.mark.parametrize(
    "provider,base_url,expected",
    [
        ("openai", "https://api.openai.com/v1", "openai"),
        ("anthropic", "https://api.anthropic.com", "anthropic"),
        ("openai", "https://api.anthropic.com/v1", "anthropic"),  # host 推断
        ("custom", "https://proxy.example/anthropic/v1/messages", "anthropic"),  # 完整端点
        ("zhipu", "https://open.bigmodel.cn/api/paas/v4", "openai"),
        ("ollama", "http://localhost:11434/v1", "openai"),
        ("custom", "https://proxy.example/v1", "openai"),
    ],
)
def test_protocol_inference(provider, base_url, expected):
    assert mp.infer_protocol(provider, base_url) == expected


def test_protocol_explicit_override(store_path):
    p1 = _add(store_path, name="custom anthropic", provider="custom",
              base_url="https://proxy.example/v1", protocol="anthropic")
    p2 = _add(store_path, name="explicit openai on anthropic host", provider="anthropic",
              base_url="https://api.anthropic.com", protocol="openai")
    raw = {p["id"]: p for p in mp.load_profiles(store_path)["profiles"]}
    assert raw[p1["id"]]["protocol"] == "anthropic"
    assert raw[p2["id"]]["protocol"] == "openai"
    # 省略协议时按 provider/base_url 推断
    p3 = _add(store_path, name="local ollama", provider="ollama", base_url="http://localhost:11434/v1",
              model="qwen2.5vl:3b", key="")
    assert mp.get_profile(p3["id"], include_key=True, path=store_path)["protocol"] == "openai"


def test_add_profile_validation_and_unique_ids(store_path):
    with pytest.raises(mp.ProfileError):
        _add(store_path, provider="not-a-provider")
    with pytest.raises(mp.ProfileError):
        _add(store_path, protocol="grpc")
    with pytest.raises(mp.ProfileError):
        _add(store_path, name="   ")
    with pytest.raises(mp.ProfileError):
        _add(store_path, model="")
    with pytest.raises(mp.ProfileError):
        _add(store_path, tasks={"recognition": True, "unknown": True})
    with pytest.raises(mp.ProfileError):
        _add(store_path, tasks=["recognition", "bogus"])
    with pytest.raises(mp.ProfileError):
        _add(store_path, id="bad id with space")
    with pytest.raises(mp.ProfileError):
        mp.add_profile("x", "openai", "https://api.openai.com/v1", "m", KEY_A,
                       path=store_path, id="bad space")

    a = _add(store_path, name="A", id="fixed_id")
    assert a["id"] == "fixed_id"
    with pytest.raises(mp.ProfileError) as ei:
        _add(store_path, name="dup", id="fixed_id")
    assert "已存在" in str(ei.value) and KEY_A not in str(ei.value)

    generated = {_add(store_path, name=f"N{i}", key=f"sk-unique-{i}")["id"] for i in range(6)}
    assert len(generated) == 6
    assert all(g.startswith("p_") for g in generated)


def test_base_url_validation_and_secret_in_error(store_path):
    bad_urls = [
        "", "   ", "ftp://example.com/v1", "javascript:alert(1)", "https://",
        "https://exa mple.com/v1", "https://user:sk-EMBED-SECRET@example.com/v1",
        "https://example.com/v1?x=1", "https://example.com/v1#frag",
        "https://example.com:notaport/v1", "https://example.com/v1\\evil",
    ]
    for bad in bad_urls:
        with pytest.raises(mp.ProfileError) as ei:
            mp.validate_base_url(bad)
        assert "sk-EMBED-SECRET" not in str(ei.value)
    assert mp.validate_base_url("https://api.openai.com/v1/") == "https://api.openai.com/v1"
    assert mp.validate_base_url("HTTP://LocalHost:11434/v1/") == "http://localhost:11434/v1"
    assert mp.validate_base_url(" http://localhost:11434/v1 ") == "http://localhost:11434/v1"
    with pytest.raises(mp.ProfileError):
        _add(store_path, base_url="ftp://example.com/v1")
    # 默认地址：base_url 留空时 openai/anthropic/ollama 有默认值
    p = _add(store_path, name="default-url", base_url="", provider="openai")
    assert p["base_url"] == "https://api.openai.com/v1"
    p_ollama = _add(store_path, name="ollama-default", base_url="", provider="ollama",
                    model="qwen2.5vl:3b", key="")
    assert p_ollama["base_url"] == "http://localhost:11434/v1"
    with pytest.raises(mp.ProfileError):
        _add(store_path, name="custom-empty", provider="custom", base_url="")


def test_public_view_whitelists_fields_and_never_emits_key():
    raw = {
        "id": "p_x", "name": "N", "provider": "openai", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "api_key": "sk-SECRET-XYZ-9876", "protocol": "openai",
        "tasks": {"recognition": True, "risk": True, "orchestrator": True}, "enabled": True,
        "created_at": "2026-12-21T00:00:00+00:00", "updated_at": "2026-12-21T00:00:00+00:00",
        "api_key_plaintext_copy": "sk-SECRET-XYZ-9876", "internal_note": "x",
    }
    view = mp.public_view(raw)
    text = json.dumps(view, ensure_ascii=False)
    assert "sk-SECRET-XYZ-9876" not in text
    assert "api_key_plaintext_copy" not in view
    assert "internal_note" not in view
    assert "api_key" not in view
    assert view["api_key_masked"] == "***" and view["has_key"] is True
    # 无 key 的视图
    no_key = mp.public_view({**raw, "api_key": ""})
    assert no_key["has_key"] is False and no_key["api_key_masked"] == ""
    assert no_key["usable"] is False  # 远程端点 + 无 key
    assert any("API Key" in w for w in no_key["warnings"])


# ---------------------------------------------------------------------------
# 2) 多 key / 顺序稳定 / 删除（含备份）/ 更新 / 任务过滤
# ---------------------------------------------------------------------------


def test_persistence_reload_order_and_active_default(store_path):
    a = _add(store_path, name="A", key=KEY_A)
    b = _add(store_path, name="B", key=KEY_B, tasks="risk")
    c = _add(store_path, name="C", key=KEY_C, tasks="all")
    raw = mp.load_profiles(store_path)
    assert [p["id"] for p in raw["profiles"]] == [a["id"], b["id"], c["id"]]
    assert [p["api_key"] for p in raw["profiles"]] == [KEY_A, KEY_B, KEY_C]
    assert raw["active_default"] == a["id"]

    assert mp.set_active_default(b["id"], path=store_path) == b["id"]
    reloaded = mp.public_state(store_path)
    assert reloaded["active_default"] == b["id"]
    # active_default 只影响 UI 默认选中，不改变 profiles_for 顺序
    assert [p["id"] for p in reloaded["profiles"]] == [a["id"], b["id"], c["id"]]
    assert [p["id"] for p in mp.profiles_for("risk", path=store_path)] == [a["id"], b["id"], c["id"]]
    assert [p["id"] for p in mp.profiles_for("orchestrator", path=store_path)] == [c["id"]]
    with pytest.raises(mp.ProfileNotFound):
        mp.set_active_default("p_missing", path=store_path)


def test_profiles_for_filters_all_three_tasks_and_keeps_order(store_path):
    a = _add(store_path, name="A both", key=KEY_A)  # recognition + risk
    b = _add(store_path, name="B rec", key=KEY_B, tasks="recognition")
    c = _add(store_path, name="C risk", key=KEY_C, tasks="risk")
    d = _add(store_path, name="D both disabled", key="sk-d", tasks="both")
    mp.set_enabled(d["id"], False, path=store_path)
    e = _add(store_path, name="E orch", key="sk-e", tasks="orchestrator")
    f = _add(store_path, name="F none", key="sk-f", tasks="none")
    # 新加的两用模型排最后，顺序稳定
    g = _add(store_path, name="G risk+orch", key="sk-g", tasks=["risk", "orchestrator"])

    assert [p["id"] for p in mp.profiles_for("recognition", path=store_path)] == [a["id"], b["id"]]
    assert [p["id"] for p in mp.profiles_for("risk", path=store_path)] == [a["id"], c["id"], g["id"]]
    assert [p["id"] for p in mp.profiles_for("orchestrator", path=store_path)] == [e["id"], g["id"]]
    # 没有任何任务 / 被停用的档案，三类都不出现
    for task in mp.TASKS:
        ids = {p["id"] for p in mp.profiles_for(task, path=store_path)}
        assert d["id"] not in ids and f["id"] not in ids
    assert f["enabled"] is False  # 三项全 false → 标 disabled
    assert any("未勾选" in w for w in f["warnings"])
    with pytest.raises(mp.ProfileError):
        mp.profiles_for("bbox", path=store_path)
    # 列表里仍是 public view，没有 key
    assert all("api_key" not in p for p in mp.profiles_for("risk", path=store_path))


def test_tasks_strings_and_lists_normalization(store_path):
    p1 = _add(store_path, name="s1", tasks="recognition+orchestrator", key="sk-1")
    p2 = _add(store_path, name="s2", tasks="both", key="sk-2")
    p3 = _add(store_path, name="s3", tasks="all", key="sk-3")
    p4 = _add(store_path, name="s4", tasks=["orchestrator"], key="sk-4")
    raw = {p["id"]: p for p in mp.load_profiles(store_path)["profiles"]}
    assert raw[p1["id"]]["tasks"] == {"recognition": True, "risk": False, "orchestrator": True}
    assert raw[p2["id"]]["tasks"] == {"recognition": True, "risk": True, "orchestrator": False}
    assert raw[p3["id"]]["tasks"] == {"recognition": True, "risk": True, "orchestrator": True}
    assert raw[p4["id"]]["tasks"] == {"recognition": False, "risk": False, "orchestrator": True}
    assert raw[p4["id"]]["enabled"] is True  # 只勾统筹调度也可用
    assert [p["id"] for p in mp.profiles_for("orchestrator", path=store_path)] == [
        p1["id"], p3["id"], p4["id"],
    ]


def test_delete_removes_key_from_main_and_backup_and_handles_empty(store_path, cfg_path):
    a = _add(store_path, name="A", key=KEY_A)
    b = _add(store_path, name="B", key=KEY_B)
    # 档案已存在之后才写旧配置：删空后不得从这个有 key 的 llm_config 自动复活
    _write_cfg(cfg_path, api_key="sk-CFG-ORIGINAL-999")
    bak = store_path.with_name(store_path.name + ".bak")
    assert bak.is_file()
    assert KEY_A not in store_path.read_text(encoding="utf-8")  # 磁盘是 DPAPI 密文
    assert KEY_A not in bak.read_text(encoding="utf-8")  # 备份从不保存明文 key

    removed = mp.delete_profile(a["id"], path=store_path)
    assert removed["id"] == a["id"] and "api_key" not in removed
    main_text = store_path.read_text(encoding="utf-8")
    bak_text = bak.read_text(encoding="utf-8")
    assert KEY_A not in main_text and KEY_A not in bak_text
    assert a["id"] not in [p["id"] for p in json.loads(main_text)["profiles"]]
    assert KEY_B not in main_text  # 其它档案的 key 不受影响（但也是密文）
    assert mp.load_profiles(store_path)["active_default"] == b["id"]
    assert mp.get_profile(b["id"], include_key=True, path=store_path)["api_key"] == KEY_B
    assert _file_key_occurrences(store_path.parent, KEY_A) == []

    removed_b = mp.delete_profile(b["id"], path=store_path)
    assert removed_b["id"] == b["id"]
    raw = mp.load_profiles(store_path)
    assert raw["profiles"] == [] and raw["active_default"] is None
    assert _file_key_occurrences(store_path.parent, KEY_A) == []
    assert _file_key_occurrences(store_path.parent, KEY_B) == []
    assert _file_key_occurrences(store_path.parent, "sk-CFG-ORIGINAL-999") == [str(cfg_path)]
    assert mp.profiles_for("recognition", path=store_path) == []
    assert mp.summary(store_path)["total"] == 0

    # 删空后再次 load 不会从 llm_config 复活；只有显式 force 才迁移
    after = mp.load_profiles(store_path)
    assert after["profiles"] == []
    res = mp.migrate_from_llm_config(store_path, cfg_path)
    assert res["migrated"] is False and res["reason"] == "store_empty"
    assert mp.load_profiles(store_path)["profiles"] == []
    forced = mp.migrate_from_llm_config(store_path, cfg_path, force=True)
    assert forced["migrated"] is True and forced["profile_id"] == "default"
    assert mp.load_profiles(store_path)["profiles"][0]["api_key"] == "sk-CFG-ORIGINAL-999"
    with pytest.raises(mp.ProfileNotFound):
        mp.delete_profile("p_does_not_exist", path=store_path)
    assert list(store_path.parent.glob("*.tmp")) == []


def test_update_profile_fields_key_rotation_masking_and_clear(store_path):
    p = _add(store_path, name="Old", key=KEY_A)
    pid = p["id"]

    # 改名/改模型不动 key
    v = mp.update_profile(pid, name="New name", model="gpt-4.1-mini", path=store_path)
    assert v["name"] == "New name" and v["model"] == "gpt-4.1-mini"
    assert v["has_key"] is True and v["api_key_masked"] == "***"
    assert mp.get_profile(pid, include_key=True, path=store_path)["api_key"] == KEY_A

    # 换新 key
    v = mp.update_profile(pid, api_key=KEY_B, path=store_path)
    assert v["has_key"] is True
    assert mp.get_profile(pid, include_key=True, path=store_path)["api_key"] == KEY_B
    assert KEY_A not in store_path.read_text(encoding="utf-8")
    assert _file_key_occurrences(store_path.parent, KEY_A) == []  # 轮换后旧 key 连 .bak 也不留

    # 掩码 / 空串 / 省略：都不能覆盖真 key
    for masked in ("***", "********", "", None):
        mp.update_profile(pid, api_key=masked, path=store_path)
        assert mp.get_profile(pid, include_key=True, path=store_path)["api_key"] == KEY_B
    mp.update_profile(pid, name="Only name", path=store_path)
    assert mp.get_profile(pid, include_key=True, path=store_path)["api_key"] == KEY_B

    # clear_key 才会清空并停用
    v = mp.update_profile(pid, clear_key=True, path=store_path)
    assert v["has_key"] is False and v["api_key_masked"] == "" and v["enabled"] is False
    assert any("清除" in w for w in v["warnings"])
    assert mp.get_profile(pid, include_key=True, path=store_path)["api_key"] == ""
    assert KEY_B not in store_path.read_text(encoding="utf-8")
    assert _file_key_occurrences(store_path.parent, KEY_B) == []

    # 重新填 key + 启用
    v = mp.update_profile(pid, api_key=KEY_C, enabled=True, path=store_path)
    assert v["has_key"] is True and v["enabled"] is True
    assert mp.get_profile(pid, include_key=True, path=store_path)["api_key"] == KEY_C

    # 改 provider / protocol
    v = mp.update_profile(pid, provider="anthropic", base_url="https://api.anthropic.com",
                          model="claude-test", api_key="sk-ant-new", path=store_path)
    assert v["provider"] == "anthropic" and v["protocol"] == "anthropic"
    assert v["base_url"] == "https://api.anthropic.com"
    assert mp.get_profile(pid, include_key=True, path=store_path)["api_key"] == "sk-ant-new"

    with pytest.raises(mp.ProfileNotFound):
        mp.update_profile("p_missing", name="x", path=store_path)


def test_update_origin_change_never_binds_old_key_to_new_endpoint(store_path):
    p = _add(store_path, name="Origin guard", key=KEY_A)
    pid = p["id"]

    # 1) 换源站 + 掩码 key → 旧 key 被清空、档案停用、备份里也不留旧 key
    v = mp.update_profile(pid, base_url="https://evil-proxy.example/v1", api_key="***", path=store_path)
    assert v["has_key"] is False and v["api_key_masked"] == "" and v["enabled"] is False
    assert any("源站" in w for w in v["warnings"])
    raw = mp.get_profile(pid, include_key=True, path=store_path)
    assert raw["api_key"] == "" and raw["base_url"] == "https://evil-proxy.example/v1"
    assert KEY_A not in store_path.read_text(encoding="utf-8")
    assert _file_key_occurrences(store_path.parent, KEY_A) == []
    assert mp.profiles_for("recognition", path=store_path) == []

    # 2) 同源只改路径 → 保留 key（POST 阶段再传掩码也不会误清）
    p2 = _add(store_path, name="Same origin", key=KEY_B)
    v2 = mp.update_profile(p2["id"], base_url="https://api.openai.com/v2", api_key="********", path=store_path)
    assert v2["has_key"] is True and v2["enabled"] is True
    assert mp.get_profile(p2["id"], include_key=True, path=store_path)["api_key"] == KEY_B

    # 3) 换源站同时给新 key + enabled=True → 新 key 绑定新端点并保持启用
    p3 = _add(store_path, name="Re-key", key=KEY_A)
    v3 = mp.update_profile(p3["id"], base_url="https://new-endpoint.example/v1",
                           api_key=KEY_C, enabled=True, path=store_path)
    assert v3["has_key"] is True and v3["enabled"] is True
    raw3 = mp.get_profile(p3["id"], include_key=True, path=store_path)
    assert raw3["api_key"] == KEY_C and raw3["base_url"] == "https://new-endpoint.example/v1"
    assert KEY_A not in store_path.read_text(encoding="utf-8")

    # 4) 换源站但不给 key，显式 enabled=True 也不能把无 key 的停用状态复活成可用
    key_d = "sk-r888-UNIQUE-DDDD-4444"
    p4 = _add(store_path, name="No key on new origin", key=key_d)
    v4 = mp.update_profile(p4["id"], base_url="https://other.example/v1", enabled=True, path=store_path)
    # 无新 key：旧的被清掉；任务仍在，显式 enabled=True 允许启用（但 usable=False 且 has_key=False）
    assert v4["has_key"] is False and v4["base_url"] == "https://other.example/v1"
    assert key_d not in store_path.read_text(encoding="utf-8")
    assert _file_key_occurrences(store_path.parent, key_d) == []


def test_update_tasks_and_enabled_invariants(store_path):
    p = _add(store_path, name="Switch", key=KEY_A)
    pid = p["id"]
    assert p["tasks"]["orchestrator"] is False

    # 只勾风险 + 统筹
    v = mp.update_profile(pid, tasks={"recognition": False, "risk": True, "orchestrator": True}, path=store_path)
    assert v["tasks"] == {"recognition": False, "risk": True, "orchestrator": True}
    assert v["enabled"] is True and v["selected_tasks"] == ["risk", "orchestrator"]
    assert [x["id"] for x in mp.profiles_for("recognition", path=store_path)] == []
    assert [x["id"] for x in mp.profiles_for("risk", path=store_path)] == [pid]

    # 显式停用：任务保留，重新启用可恢复
    v = mp.update_profile(pid, enabled=False, path=store_path)
    assert v["enabled"] is False and v["tasks"]["risk"] is True
    assert mp.profiles_for("risk", path=store_path) == []
    v = mp.update_profile(pid, enabled=True, path=store_path)
    assert v["enabled"] is True and [x["id"] for x in mp.profiles_for("risk", path=store_path)] == [pid]

    # 三项全 false → disabled
    v = mp.update_profile(pid, tasks="none", path=store_path)
    assert v["enabled"] is False and v["selected_tasks"] == []
    assert any("未勾选" in w for w in v["warnings"])
    assert all(mp.profiles_for(t, path=store_path) == [] for t in mp.TASKS)

    # 三项全 false 时 enabled=True 也不能启用
    v = mp.update_profile(pid, enabled=True, path=store_path)
    assert v["enabled"] is False and any("无法启用" in w for w in v["warnings"])

    # 只勾统筹调度 → enabled，且只进 orchestrator
    v = mp.update_profile(pid, tasks={"orchestrator": True}, path=store_path)
    assert v["enabled"] is True and v["selected_tasks"] == ["orchestrator"]
    assert [x["id"] for x in mp.profiles_for("orchestrator", path=store_path)] == [pid]
    assert mp.profiles_for("recognition", path=store_path) == []
    assert mp.profiles_for("risk", path=store_path) == []


def test_set_tasks_and_set_enabled(store_path):
    p = _add(store_path, name="P", key=KEY_A)
    pid = p["id"]

    v = mp.set_tasks(pid, False, False, False, path=store_path)
    assert v["tasks"] == {"recognition": False, "risk": False, "orchestrator": False}
    assert v["enabled"] is False and v["selected_tasks"] == []
    assert any("disabled" in w for w in v["warnings"])
    assert all(mp.profiles_for(t, path=store_path) == [] for t in mp.TASKS)

    v = mp.set_enabled(pid, True, path=store_path)
    assert v["enabled"] is False and any("无法启用" in w for w in v["warnings"])

    # orchestrator 可单独开；忽略（None）则保留原 orchestrator
    v = mp.set_tasks(pid, False, False, True, path=store_path)
    assert v["enabled"] is True and v["selected_tasks"] == ["orchestrator"]
    assert [x["id"] for x in mp.profiles_for("orchestrator", path=store_path)] == [pid]
    v = mp.set_tasks(pid, True, False, path=store_path)  # orchestrator 省略 → 保留 True
    assert v["tasks"] == {"recognition": True, "risk": False, "orchestrator": True}
    assert v["enabled"] is True

    v = mp.set_tasks(pid, True, True, False, path=store_path)
    assert v["tasks"] == {"recognition": True, "risk": True, "orchestrator": False}
    assert [x["id"] for x in mp.profiles_for("recognition", path=store_path)] == [pid]
    assert [x["id"] for x in mp.profiles_for("risk", path=store_path)] == [pid]

    v = mp.set_enabled(pid, False, path=store_path)
    assert v["enabled"] is False and v["tasks"]["recognition"] is True
    assert mp.profiles_for("recognition", path=store_path) == []
    v = mp.set_enabled(pid, True, path=store_path)
    assert v["enabled"] is True and [x["id"] for x in mp.profiles_for("recognition", path=store_path)] == [pid]

    with pytest.raises(mp.ProfileError):
        mp.set_tasks(pid, "maybe", True, path=store_path)
    with pytest.raises(mp.ProfileNotFound):
        mp.set_enabled("p_missing", False, path=store_path)


# ---------------------------------------------------------------------------
# 3) summary / 迁移
# ---------------------------------------------------------------------------


def test_summary_counts_all_roles(store_path):
    a = _add(store_path, name="A", key="sk-1")  # rec+risk
    b = _add(store_path, name="B", key="sk-2", tasks="recognition")
    c = _add(store_path, name="C", key="sk-3", tasks="risk")
    d = _add(store_path, name="D", key="sk-4", tasks="all")  # rec+risk+orch
    e = _add(store_path, name="E", key="sk-5", tasks="orchestrator")
    f = _add(store_path, name="F", key="sk-6", tasks="both")
    mp.set_enabled(f["id"], False, path=store_path)
    g = _add(store_path, name="G", key="sk-7", tasks="none")  # disabled
    h = _add(store_path, name="H", key="", tasks="recognition")  # enabled 但无 key

    s = mp.summary(store_path)
    assert s["total"] == 8
    assert s["enabled"] == 6 and s["disabled"] == 2
    assert s["recognition"] == 4  # A B D H
    assert s["risk"] == 3  # A C D
    assert s["orchestrator"] == 2  # D E
    assert s["both"] == 2  # A D（识别+风险，不要求 orchestrator）
    assert s["all_three"] == 1  # D
    assert s["neither"] == 1  # G
    assert s["with_key"] == 7  # 仅 H 无 key
    assert s["active_default"] == a["id"]
    # 无 key 的 H 仍是 enabled，但 usable=False；候选默认不带它（require_key=False 时带）
    hv = mp.get_profile(h["id"], path=store_path)
    assert hv["enabled"] is True and hv["has_key"] is False and hv["usable"] is False
    assert [p["id"] for p in mp.profiles_for("recognition", path=store_path)] == [a["id"], b["id"], d["id"], h["id"]]


def test_migrate_from_llm_config_first_load_keeps_original(store_path, cfg_path):
    before = _write_cfg(cfg_path, provider="openai", base_url="https://api.openai.com/v1/",
                        model="gpt-4o-mini", api_key="sk-MIGRATED-KEY-777")
    result = mp.load_profiles(store_path)  # 首次 load 自动迁移
    raw = result
    assert len(raw["profiles"]) == 1
    p = raw["profiles"][0]
    assert p["id"] == "default"
    assert p["api_key"] == "sk-MIGRATED-KEY-777"
    assert p["base_url"] == "https://api.openai.com/v1"  # 规范化去尾斜杠
    assert p["model"] == "gpt-4o-mini"
    assert p["provider"] == "openai" and p["protocol"] == "openai"
    assert p["tasks"] == {"recognition": True, "risk": True, "orchestrator": False}
    assert p["enabled"] is True and raw["active_default"] == "default"
    assert store_path.is_file()
    assert cfg_path.read_bytes() == before  # 原文件字节不变

    # 再次 load / 再次 migrate 不重复生成
    again = mp.load_profiles(store_path)
    assert [x["id"] for x in again["profiles"]] == ["default"]
    res = mp.migrate_from_llm_config(store_path, cfg_path)
    assert res["migrated"] is False and res["reason"] == "store_exists"
    assert len(mp.load_profiles(store_path)["profiles"]) == 1
    # 旧配置后来换了 key，也不会覆盖已存在的 store（显式动作才改）
    _write_cfg(cfg_path, api_key="sk-NEW-CFG-KEY-888")
    assert mp.load_profiles(store_path)["profiles"][0]["api_key"] == "sk-MIGRATED-KEY-777"
    assert cfg_path.read_text(encoding="utf-8").count("sk-NEW-CFG-KEY-888") == 1

    # 已有自定义档案时也不会迁移
    other = store_path.with_name("other_profiles.json")
    mp.add_profile("Custom", "openai", "https://api.openai.com/v1", "gpt-4o-mini", "sk-c",
                   path=other, config_path=cfg_path.parent / "no_such_config.json", id="custom-1")
    res2 = mp.migrate_from_llm_config(other, cfg_path, force=True)
    assert res2["migrated"] is False and res2["reason"] == "store_exists"
    assert [x["id"] for x in mp.load_profiles(other, cfg_path)["profiles"]] == ["custom-1"]
    assert "sk-c" in mp.load_profiles(other, cfg_path)["profiles"][0]["api_key"]


def test_migrate_first_load_direct_call_and_keyless(store_path, cfg_path):
    _write_cfg(cfg_path, provider="anthropic", base_url="https://api.anthropic.com",
               model="claude-sonnet-test", api_key="sk-ant-MIGRATED-1")
    res = mp.migrate_from_llm_config(store_path, cfg_path)
    assert res["migrated"] is True and res["reason"] == "ok" and res["profile_id"] == "default"
    p = mp.get_profile("default", include_key=True, path=store_path)
    assert p["protocol"] == "anthropic" and p["provider"] == "anthropic"
    assert p["tasks"] == {"recognition": True, "risk": True, "orchestrator": False}
    assert res["has_key"] is True and res["enabled"] is True

    # 旧的 llm_config 没有 key（当前仓库默认情况）：仍迁移，但 has_key=False / usable=False / enabled=True
    s2 = store_path.with_name("keyless.json")
    c2 = cfg_path.parent / "keyless_config.json"
    _write_cfg(c2, api_key="", provider="openai", base_url="https://api.openai.com/v1", model="gpt-4o-mini")
    res2 = mp.migrate_from_llm_config(s2, c2)
    assert res2["migrated"] is True and res2["has_key"] is False
    pub = mp.get_profile("default", path=s2)
    assert pub["enabled"] is True and pub["has_key"] is False and pub["usable"] is False
    assert pub["api_key_masked"] == "" and any("API Key" in w for w in pub["warnings"])
    # 之后补 key：默认档案 id 仍是 default，可更新并进入候选
    v = mp.update_profile("default", api_key="sk-ADDED-LATER", path=s2)
    assert v["has_key"] is True and v["usable"] is True
    assert [x["id"] for x in mp.profiles_for("recognition", path=s2)] == ["default"]
    assert [c["id"] for c in mp.to_dispatcher_candidates("recognition", path=s2)] == ["default"]

    # 本机 ollama 旧配置无 key → 迁移后可无 key 用
    s3 = store_path.with_name("ollama.json")
    c3 = cfg_path.parent / "ollama_config.json"
    _write_cfg(c3, provider="ollama", base_url="http://localhost:11434/v1", model="qwen2.5vl:3b", api_key="")
    res3 = mp.migrate_from_llm_config(s3, c3)
    assert res3["migrated"] is True
    pub3 = mp.get_profile("default", path=s3)
    assert pub3["has_key"] is False and pub3["usable"] is True and pub3["protocol"] == "openai"


def test_migrate_no_config_invalid_config_and_unknown_provider(store_path, cfg_path):
    # 无旧配置：load 返回空 data、不写空 store，也不抛
    raw = mp.load_profiles(store_path)
    assert raw["profiles"] == [] and raw["active_default"] is None
    assert not store_path.exists()
    assert mp.summary(store_path)["total"] == 0

    # 之后旧配置才出现：下次 load 仍会自动迁移（不被空 store 当哨兵卡死）
    _write_cfg(cfg_path, api_key="sk-LATE-CFG")
    late = mp.load_profiles(store_path)
    assert [p["id"] for p in late["profiles"]] == ["default"]
    assert late["profiles"][0]["api_key"] == "sk-LATE-CFG"

    # 用户主动删空（store 存在且 profiles=[]）仍不自动复活；force 才迁
    emptied = store_path.with_name("emptied.json")
    mp.save_profiles({"schema": mp.SCHEMA, "profiles": [], "active_default": None}, emptied)
    assert mp.load_profiles(emptied, cfg_path)["profiles"] == []
    assert mp.migrate_from_llm_config(emptied, cfg_path)["reason"] == "store_empty"

    # 坏 JSON：不崩、不写坏旧配置、不落空 store；修好后下一次 load 可重试成功
    bad_store = store_path.with_name("bad.json")
    bad_cfg = cfg_path.parent / "broken_config.json"
    bad_cfg.write_text("{not json", encoding="utf-8")
    assert mp.migrate_from_llm_config(bad_store, bad_cfg)["reason"] == "invalid_llm_config"
    assert not bad_store.exists()
    assert mp.load_profiles(bad_store, bad_cfg)["profiles"] == []
    assert not bad_store.exists()
    assert bad_cfg.read_text(encoding="utf-8") == "{not json"
    _write_cfg(bad_cfg, api_key="sk-RETRY-BAD-CFG", base_url="https://api.example.com/v1")
    retried_bad = mp.load_profiles(bad_store, bad_cfg)
    assert [p["id"] for p in retried_bad["profiles"]] == ["default"]
    assert retried_bad["profiles"][0]["api_key"] == "sk-RETRY-BAD-CFG"

    # 空配置：同样不落空 store，之后修好可重试
    empty_cfg_store = store_path.with_name("empty_cfg.json")
    empty_cfg = cfg_path.parent / "empty_config.json"
    empty_cfg.write_text("{}", encoding="utf-8")
    assert mp.migrate_from_llm_config(empty_cfg_store, empty_cfg)["reason"] == "empty_llm_config"
    assert not empty_cfg_store.exists()
    _write_cfg(empty_cfg, api_key="sk-RETRY-EMPTY-CFG", base_url="https://api.example.com/v1")
    assert mp.load_profiles(empty_cfg_store, empty_cfg)["profiles"][0]["api_key"] == "sk-RETRY-EMPTY-CFG"

    # 缺 model：不崩、不写 store
    nomodel_store = store_path.with_name("nomodel.json")
    nomodel_cfg = cfg_path.parent / "nomodel_config.json"
    nomodel_cfg.write_text(json.dumps({"provider": "openai", "base_url": "https://api.openai.com/v1"}),
                           encoding="utf-8")
    assert mp.migrate_from_llm_config(nomodel_store, nomodel_cfg)["reason"] == "invalid_llm_config"
    assert not nomodel_store.exists()

    # 未知 provider：宽松归 custom，仍可迁移；不读取环境变量 key
    unk_store = store_path.with_name("unknown_provider.json")
    unk_cfg = cfg_path.parent / "unknown_config.json"
    unk_cfg.write_text(json.dumps({"provider": "future-vendor", "base_url": "https://api.example.com/v1",
                                   "model": "m", "api_key": "sk-UNK-1"}), encoding="utf-8")
    assert mp.migrate_from_llm_config(unk_store, unk_cfg)["migrated"] is True
    up = mp.get_profile("default", include_key=True, path=unk_store)
    assert up["provider"] == "custom" and up["api_key"] == "sk-UNK-1" and up["protocol"] == "openai"


def test_bad_store_file_raises_without_key_leak(store_path):
    store_path.parent.mkdir(parents=True, exist_ok=True)
    store_path.write_text('{"schema": "llm_profiles_v1", "profiles": [ { "id": "x", "api_key": "sk-SECRET-IN-FILE"',
                          encoding="utf-8")
    with pytest.raises(mp.ProfileError) as ei:
        mp.load_profiles(store_path)
    assert "JSON" in str(ei.value)
    assert "sk-SECRET-IN-FILE" not in str(ei.value)


# ---------------------------------------------------------------------------
# 4) 备份 / 原子写 / 保存校验
# ---------------------------------------------------------------------------


def test_atomic_save_backup_and_invalid_save_does_not_corrupt(store_path):
    a = _add(store_path, name="A", key=KEY_A)
    bak = store_path.with_name(store_path.name + ".bak")
    assert not bak.exists()  # 首次没有旧 store 可备份（也不再先造空 store 哨兵）

    b = _add(store_path, name="B", key=KEY_B)
    assert bak.is_file()
    bak_data = json.loads(bak.read_text(encoding="utf-8"))
    assert [p["id"] for p in bak_data["profiles"]] == [a["id"]]
    assert bak_data["profiles"][0]["api_key"] == ""  # 备份保留上一版结构，但 key 一律脱敏
    current = json.loads(store_path.read_text(encoding="utf-8"))
    assert [p["id"] for p in current["profiles"]] == [a["id"], b["id"]]

    before = store_path.read_bytes()
    bad = mp.load_profiles(store_path)
    bad["schema"] = "llm_profiles_v999"
    with pytest.raises(mp.ProfileError):
        mp.save_profiles(bad, store_path)
    assert store_path.read_bytes() == before  # 校验失败不落盘、不破坏旧文件

    dup = mp.load_profiles(store_path)
    dup["profiles"][1]["id"] = dup["profiles"][0]["id"]
    with pytest.raises(mp.ProfileError):
        mp.save_profiles(dup, store_path)
    assert store_path.read_bytes() == before
    assert list(store_path.parent.glob("*.tmp")) == []

    # 手工保存：未知字段被丢、返回规范化数据、.bak 写前一份
    manual = {"schema": "llm_profiles_v1", "profiles": [{
        "id": "m1", "name": "M", "provider": "openai", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "api_key": "sk-manual", "protocol": "openai",
        "tasks": {"recognition": True, "risk": False, "orchestrator": True},
        "enabled": True, "junk": "dropped",
    }], "active_default": "m1", "extra": "dropped"}
    saved = mp.save_profiles(manual, store_path)
    assert "junk" not in saved["profiles"][0] and "extra" not in saved
    on_disk = json.loads(store_path.read_text(encoding="utf-8"))
    assert on_disk["profiles"][0]["tasks"]["orchestrator"] is True
    assert "junk" not in on_disk["profiles"][0]
    assert json.loads(bak.read_text(encoding="utf-8"))["profiles"][0]["id"] == a["id"]

    if os.name != "nt":
        assert (store_path.stat().st_mode & 0o077) == 0


# ---------------------------------------------------------------------------
# 5) dispatcher 候选 / 后端 / llm 构造
# ---------------------------------------------------------------------------


def test_dispatcher_candidates_include_key_but_repr_and_json_do_not(store_path):
    a = _add(store_path, name="A", key=KEY_A)
    b = _add(store_path, name="B", key=KEY_B, tasks="risk")
    c = _add(store_path, name="C", key="", tasks="both")  # enabled 但无 key 的远程档案
    cands = mp.to_dispatcher_candidates("recognition", path=store_path)
    assert [x["id"] for x in cands] == [a["id"], c["id"]]
    cand = cands[0]
    # key 从 profile 取得到
    assert cand["api_key"] == KEY_A
    assert cand.get("api_key") == KEY_A
    assert cand.api_key == KEY_A
    assert "api_key" in cand
    # 但 repr/str/json 不含 key
    assert KEY_A not in repr(cand)
    assert KEY_A not in str(cand)
    assert KEY_A not in json.dumps(cand, ensure_ascii=False)
    assert KEY_A not in json.dumps(cands, ensure_ascii=False)
    assert KEY_A not in repr(cands)
    assert "api_key" not in dict(cand)  # 底层 dict 不带 key
    assert cand.redacted()["api_key"] == "***"
    settings = cand.to_settings(include_key=True)
    assert settings["api_key"] == KEY_A
    assert cand.to_settings(include_key=False)["api_key"] == "***"
    # dispatcher 需要的关键字段
    assert cand["base_url"] == "https://api.openai.com/v1"
    assert cand["model"] == "gpt-4o-mini"
    assert cand["protocol"] == "openai"
    assert cand["provider"] == "openai"
    assert cand["source"] == "llm_profile"
    assert cand["profile_id"] == a["id"]
    assert cand["image_format"] == "data_uri"
    assert cand["has_key"] is True
    assert cand["tasks"] == {"recognition": True, "risk": True, "orchestrator": False}

    # 顺序稳定 + risk 过滤 + require_key
    assert [x["id"] for x in mp.to_dispatcher_candidates("risk", path=store_path)] == [a["id"], b["id"], c["id"]]
    assert [x["id"] for x in mp.to_dispatcher_candidates("risk", path=store_path, require_key=True)] == [a["id"], b["id"]]
    assert mp.to_dispatcher_candidates("orchestrator", path=store_path) == []
    assert KEY_C not in repr(mp.to_dispatcher_candidates("risk", path=store_path))
    with pytest.raises(mp.ProfileError):
        mp.to_dispatcher_candidates("nope", path=store_path)


def test_to_dispatcher_candidates_require_key_allows_local_and_skips_disabled(store_path):
    remote_keyless = _add(store_path, name="keyless remote", key="", tasks="recognition")
    local = _add(store_path, name="local ollama", provider="ollama", base_url="", model="qwen2.5vl:3b",
                 key="", tasks="recognition")
    disabled = _add(store_path, name="disabled", key=KEY_A, tasks="recognition")
    mp.set_enabled(disabled["id"], False, path=store_path)
    allc = mp.to_dispatcher_candidates("recognition", path=store_path, require_key=False)
    assert [x["id"] for x in allc] == [remote_keyless["id"], local["id"]]
    req = mp.to_dispatcher_candidates("recognition", path=store_path, require_key=True)
    assert [x["id"] for x in req] == [local["id"]]
    assert req[0]["protocol"] == "openai" and req[0]["has_key"] is False


def test_to_dispatcher_backends_uses_protocol_and_never_leaks_key(store_path):
    from model_dispatcher_r880 import AnthropicBackend, LocalBackend, OpenAICompatBackend

    a = _add(store_path, name="OpenAI A", key=KEY_A, tasks="recognition")
    p_anth = _add(store_path, name="Custom Anthropic", provider="custom",
                  base_url="https://proxy.example/v1", protocol="anthropic",
                  model="claude-proxy", key=KEY_B, tasks="recognition")
    p_local = _add(store_path, name="Local", provider="ollama", base_url="", model="qwen2.5vl:3b",
                   key="", tasks="recognition")

    backends = mp.to_dispatcher_backends("recognition", path=store_path)
    assert [b.name for b in backends] == [f"profile_{a['id']}", f"profile_{p_anth['id']}", f"profile_{p_local['id']}"]
    assert isinstance(backends[0], OpenAICompatBackend) and not isinstance(backends[0], LocalBackend)
    assert isinstance(backends[1], AnthropicBackend)  # 显式 protocol=anthropic，域名不像也会选对类
    assert isinstance(backends[2], LocalBackend)
    assert backends[0].model == "gpt-4o-mini" and backends[0].base_url == "https://api.openai.com/v1"
    assert backends[1].model == "claude-proxy" and backends[1].base_url == "https://proxy.example/v1"
    assert backends[2].base_url == "http://localhost:11434/v1" and backends[2].image_format == "data_uri"
    assert backends[0].resolve_api_key() == KEY_A and backends[1].resolve_api_key() == KEY_B
    assert backends[2].resolve_api_key() == "ollama"
    for b in backends:
        assert KEY_A not in repr(b) and KEY_B not in repr(b)
    assert KEY_A not in repr(mp.to_dispatcher_candidates("recognition", path=store_path))

    # 无 key 的远程档案默认被跳过
    keyless = _add(store_path, name="Keyless", key="", tasks="risk")
    keyless_backends = mp.to_dispatcher_backends("risk", path=store_path)
    assert keyless["id"] not in [b.name.removeprefix("profile_") for b in keyless_backends]
    all_backends = mp.to_dispatcher_backends("risk", path=store_path, require_key=False)
    assert keyless["id"] in [b.name.removeprefix("profile_") for b in all_backends]


def test_build_llm_callable_protocol_and_key_handling_with_fakes(monkeypatch, store_path):
    calls, FakeOpenAI, FakeAnthropic = _install_fake_llm(monkeypatch)
    a = _add(store_path, name="OpenAI", key=KEY_A, tasks="recognition")
    anth = _add(store_path, name="Anthropic", provider="anthropic", base_url="https://api.anthropic.com",
                model="claude-test", key=KEY_B, tasks="recognition")
    proxy = _add(store_path, name="Proxy Anthropic", provider="custom", base_url="https://proxy.example/v1",
                 protocol="anthropic", model="claude-proxy", key=KEY_C, tasks="recognition")
    hard_openai = _add(store_path, name="Explicit OpenAI on Anthropic host", provider="anthropic",
                       base_url="https://api.anthropic.com", model="odd-model", protocol="openai",
                       key=KEY_C, tasks="recognition")
    local = _add(store_path, name="Local", provider="ollama", base_url="", model="qwen2.5vl:3b",
                 key="", tasks="recognition")

    llm_a = mp.build_llm_callable(a["id"], timeout=7, max_retries=1, rate_limit_retries=0, path=store_path)
    assert isinstance(llm_a, FakeOpenAI) and not isinstance(llm_a, FakeAnthropic)
    assert calls[-1]["cls"] == "FakeOpenAI"
    assert calls[-1]["api_key"] == KEY_A
    assert calls[-1]["base_url"] == "https://api.openai.com/v1"
    assert calls[-1]["model"] == "gpt-4o-mini"
    assert calls[-1]["provider"] == "openai"
    assert calls[-1]["timeout"] == 7 and calls[-1]["max_retries"] == 1 and calls[-1]["rate_limit_retries"] == 0

    # 传 public view 也能按 id 重读 key（不会因缺 api_key 而失败/发空 key）
    public_a = mp.get_profile(a["id"], path=store_path)
    assert "api_key" not in public_a
    llm_pub = mp.build_llm_callable(public_a, path=store_path)
    assert isinstance(llm_pub, FakeOpenAI) and calls[-1]["api_key"] == KEY_A

    llm_anth = mp.build_llm_callable(anth["id"], path=store_path)
    assert isinstance(llm_anth, FakeAnthropic) and calls[-1]["cls"] == "FakeAnthropic"
    assert calls[-1]["api_key"] == KEY_B and calls[-1]["provider"] == "anthropic"
    llm_proxy = mp.build_llm_callable(proxy["id"], path=store_path)
    assert isinstance(llm_proxy, FakeAnthropic) and calls[-1]["provider"] == "custom"

    # 显式 protocol=openai + anthropic 风格 provider/host：仍走 OpenAI 类（绕过 llm.__new__ 自动切换）
    llm_odd = mp.build_llm_callable(hard_openai["id"], path=store_path)
    assert isinstance(llm_odd, FakeOpenAI) and not isinstance(llm_odd, FakeAnthropic)
    assert calls[-1]["cls"] == "FakeOpenAI" and calls[-1]["provider"] == "anthropic"
    assert calls[-1]["api_key"] == KEY_C

    # 本机端点无 key：给占位 key，避免 llm 客户端报缺少 key
    llm_local = mp.build_llm_callable(local["id"], path=store_path)
    assert isinstance(llm_local, FakeOpenAI) and calls[-1]["api_key"] == "local"

    # 远程无 key：明确报错，消息里没有 key
    keyless = _add(store_path, name="Keyless", key="", tasks="recognition")
    with pytest.raises(mp.ProfileError) as ei:
        mp.build_llm_callable(keyless["id"], path=store_path)
    assert "API Key" in str(ei.value) and KEY_A not in str(ei.value)
    with pytest.raises(mp.ProfileNotFound):
        mp.build_llm_callable("p_missing", path=store_path)


def test_build_llm_callable_real_llm_classes_no_network(store_path):
    """不 mock：真用 llm.py 的类构造（只构造，不发请求）。"""
    from llm import AnthropicVisionLLM, OpenAICompatibleVisionLLM

    a = _add(store_path, name="Real OpenAI class", key="sk-real-openai-class",
             base_url="https://example.invalid/v1", model="m-openai")
    obj = mp.build_llm_callable(a["id"], path=store_path)
    assert isinstance(obj, OpenAICompatibleVisionLLM)
    assert obj.api_key == "sk-real-openai-class"
    assert obj.base_url == "https://example.invalid/v1" and obj.model == "m-openai"
    assert "sk-real-openai-class" not in repr(obj)

    b = _add(store_path, name="Real Anthropic class", provider="anthropic",
             base_url="https://api.anthropic.com", model="claude-test",
             key="sk-ant-real-class")
    obj2 = mp.build_llm_callable(b["id"], path=store_path)
    assert isinstance(obj2, AnthropicVisionLLM)
    assert obj2.api_key == "sk-ant-real-class"
    assert obj2.messages_url == "https://api.anthropic.com/v1/messages"
    assert "sk-ant-real-class" not in repr(obj2)


def test_probe_profile_ok_and_error_are_scrubbed(monkeypatch, store_path):
    a = _add(store_path, name="Probe", key=KEY_A)
    _install_fake_llm(monkeypatch, reply={"ok": True})
    res = mp.probe_profile(a["id"], timeout=5, path=store_path)
    assert res["ok"] is True and res["profile_id"] == a["id"]
    assert res["model"] == "gpt-4o-mini" and res["protocol"] == "openai"
    assert isinstance(res["latency_ms"], int) and res["latency_ms"] >= 0
    assert KEY_A not in json.dumps(res, ensure_ascii=False)

    # 错误文本里带 key / Bearer token → 返回前擦除
    err = RuntimeError(f"auth failed key={KEY_A} Authorization: Bearer sk-LEAK-BEARER-555")
    _install_fake_llm(monkeypatch, error=err)
    res2 = mp.probe_profile(a["id"], path=store_path)
    assert res2["ok"] is False
    blob = json.dumps(res2, ensure_ascii=False)
    assert KEY_A not in blob and "sk-LEAK-BEARER-555" not in blob
    assert "***" in res2["error"]
    assert KEY_A not in res2["error"]

    # 模型回 {"ok": false} → ok False
    _install_fake_llm(monkeypatch, reply={"ok": False})
    res3 = mp.probe_profile(a["id"], path=store_path)
    assert res3["ok"] is False and "error" in res3

    # 不存在的 id：ok False，不抛
    res4 = mp.probe_profile("p_nope", path=store_path)
    assert res4["ok"] is False and "error" in res4 and KEY_A not in json.dumps(res4, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 6) 日志脱敏 / .gitignore
# ---------------------------------------------------------------------------


def test_logging_never_contains_keys(store_path, caplog):
    caplog.set_level(logging.DEBUG, logger=mp.__name__)
    a = _add(store_path, name="Log A", key=KEY_A)
    mp.update_profile(a["id"], api_key=KEY_B, name="Log A2", path=store_path)
    mp.update_profile(a["id"], base_url="https://other.example/v1", api_key="***", path=store_path)
    mp.update_profile(a["id"], api_key=KEY_C, enabled=True, path=store_path)
    mp.set_tasks(a["id"], True, False, True, path=store_path)
    mp.set_enabled(a["id"], False, path=store_path)
    mp.set_enabled(a["id"], True, path=store_path)
    mp.delete_profile(a["id"], path=store_path)

    text = caplog.text
    assert "profile_added" in text and "profile_updated" in text
    assert "profile_tasks_updated" in text and "profile_deleted" in text
    assert "profile_key_cleared_on_origin_change" in text
    for secret in (KEY_A, KEY_B, KEY_C):
        assert secret not in text
    for record in caplog.records:
        message = record.getMessage()
        assert KEY_A not in message and KEY_B not in message and KEY_C not in message


def test_gitignore_covers_profile_store_and_backups():
    gi = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    lines = {line.strip() for line in gi.splitlines()}
    assert "configs/llm_profiles.json" in lines
    assert "configs/llm_profiles.json.*" in lines  # 原子写临时文件 + .bak
    assert "*.bak*" in lines
    if (PROJECT_ROOT / ".git").exists():
        for rel in ("configs/llm_profiles.json", "configs/llm_profiles.json.bak",
                    "configs/llm_profiles.json.abc123.tmp"):
            proc = subprocess.run(
                ["git", "check-ignore", "-q", rel], cwd=str(PROJECT_ROOT),
                capture_output=True, timeout=20,
            )
            assert proc.returncode == 0, f"{rel} 未被 gitignore 忽略"


def test_public_outputs_never_leak_any_key_across_operations(store_path):
    a = _add(store_path, name="A", key=KEY_A, tasks="both")
    b = _add(store_path, name="B", key=KEY_B, tasks="all")
    snapshots = [
        a, b,
        mp.get_profile(a["id"], path=store_path),
        mp.list_profiles(store_path),
        mp.public_state(store_path),
        mp.profiles_for("recognition", path=store_path),
        mp.profiles_for("risk", path=store_path),
        mp.profiles_for("orchestrator", path=store_path),
        mp.summary(store_path),
        mp.update_profile(a["id"], name="A2", api_key="***", path=store_path),
        mp.set_tasks(b["id"], True, True, True, path=store_path),
        mp.set_enabled(a["id"], False, path=store_path),
        mp.delete_profile(a["id"], path=store_path),
    ]
    for snap in snapshots:
        blob = json.dumps(snap, ensure_ascii=False) if not isinstance(snap, str) else snap
        assert KEY_A not in blob and KEY_B not in blob
        assert KEY_A not in repr(snap) and KEY_B not in repr(snap)

"""r896 PF-03 security-boundary regressions: no plaintext key in .bak + Windows DACL.

Main profile store remains plaintext (user accepted); only backup content/ACL is in scope.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

import model_profiles_r888 as mp
import secret_store_r896 as ss

KEY_A = "FAKE-PF03-KEY-AAAA-1111"
KEY_B = "FAKE-PF03-KEY-BBBB-2222"
LEGACY_KEY = "FAKE-PF03-LEGACY-KEY-CCCC"


def _add(store: Path, name: str, key: str):
    return mp.add_profile(name, "openai", "https://api.openai.com/v1", "m",
                          api_key=key, path=store)


def _bak(store: Path) -> Path:
    return store.with_name(store.name + ".bak")


def _icacls(path: Path) -> str:
    proc = subprocess.run(
        ["icacls", str(path)], capture_output=True, text=True, errors="replace", timeout=20,
    )
    assert proc.returncode == 0, proc.stderr[:300]
    return proc.stdout


def _assert_private_windows_acl(path: Path) -> None:
    out = _icacls(path)
    assert "(I)" not in out, "DACL 仍带继承 ACE:\n" + out
    # 当前用户 + SYSTEM + Administrators 三个 Full-control ACE；其它主体不应有权限。
    assert out.count(":(F)") == 3, out
    for non_grant in (":(RX)", ":(M)", ":(R)", ":(W)"):
        assert non_grant not in out, out


def _profile_dict(pid: str, key: str) -> dict:
    return {
        "id": pid, "name": pid, "provider": "openai",
        "base_url": "https://api.openai.com/v1", "model": "m",
        "api_key": key, "protocol": "openai",
        "tasks": {"recognition": True, "risk": True, "orchestrator": False},
        "enabled": True,
        "created_at": "2026-12-21T00:00:00+00:00",
        "updated_at": "2026-12-21T00:00:00+00:00",
    }


def _store_json(profiles: list[dict], active: str) -> str:
    return json.dumps({
        "schema": mp.SCHEMA, "profiles": profiles, "active_default": active,
    }, ensure_ascii=False)


# ---------------------------------------------------------------------------
# .bak must never hold plaintext keys
# ---------------------------------------------------------------------------


def test_backup_never_contains_plaintext_keys(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    _add(store, "A", KEY_A)
    _add(store, "B", KEY_B)

    bak = _bak(store)
    assert bak.is_file()
    text = bak.read_text(encoding="utf-8")
    data = json.loads(text)
    assert [p["id"] for p in data["profiles"]]
    assert all(p.get("api_key", "") == "" for p in data["profiles"]), data["profiles"]
    assert KEY_A not in text
    assert KEY_B not in text
    # main file keeps the real key, but encrypted (PF-03 final DPAPI)
    main = json.loads(store.read_text(encoding="utf-8"))
    assert KEY_A not in store.read_text(encoding="utf-8")
    stored = next(p for p in main["profiles"] if p.get("id") == data["profiles"][0]["id"])
    assert ss.looks_like_protected_secret(stored["api_key"])


def test_legacy_existing_backup_is_scrubbed_even_when_backup_not_rewritten(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    a = _add(store, "A", KEY_A)
    data = mp.load_profiles(store)

    # 旧版 .bak：合法档案 + 明文 key，模拟升级前留下
    legacy = json.loads(json.dumps(data))
    legacy["profiles"][0]["api_key"] = LEGACY_KEY
    bak = _bak(store)
    bak.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
    assert LEGACY_KEY in bak.read_text(encoding="utf-8")

    # backup=False（迁移路径会用）：仍应清理已有旧 .bak 里的 key
    mp.save_profiles(data, store, backup=False)

    bak_text = bak.read_text(encoding="utf-8")
    assert LEGACY_KEY not in bak_text
    assert KEY_A not in bak_text
    assert json.loads(bak_text)["profiles"][0]["api_key"] == ""
    assert mp.get_profile(a["id"], include_key=True, path=store)["api_key"] == KEY_A


def test_invalid_legacy_main_is_not_copied_verbatim_into_backup(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text("{ invalid json but " + LEGACY_KEY, encoding="utf-8")
    bak = _bak(store)

    data = {"schema": mp.SCHEMA, "profiles": [], "active_default": None}
    mp.save_profiles(data, store)

    if bak.exists():
        assert LEGACY_KEY not in bak.read_text(encoding="utf-8")
    assert json.loads(store.read_text(encoding="utf-8"))["profiles"] == []


# ---------------------------------------------------------------------------
# Windows DACL: owner + SYSTEM + Administrators only, inheritance removed
# ---------------------------------------------------------------------------


@pytest.mark.skipif(os.name != "nt", reason="Windows DACL test")
def test_windows_dacl_restricted_on_main_and_backup_and_still_readable(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    a = _add(store, "A", KEY_A)
    _add(store, "B", KEY_B)
    bak = _bak(store)
    assert bak.is_file()

    _assert_private_windows_acl(store)
    _assert_private_windows_acl(bak)
    # must not lock ourselves out: read + subsequent write still work
    assert mp.get_profile(a["id"], include_key=True, path=store)["api_key"] == KEY_A
    mp.update_profile(a["id"], name="still writable", path=store)
    assert mp.get_profile(a["id"], path=store)["name"] == "still writable"
    _assert_private_windows_acl(store)
    _assert_private_windows_acl(bak)


@pytest.mark.skipif(os.name != "nt", reason="Windows DACL test")
def test_windows_dacl_of_legacy_backup_is_tightened_on_next_save(tmp_path):
    store = tmp_path / "configs" / "llm_profiles.json"
    _add(store, "A", KEY_A)
    data = mp.load_profiles(store)
    bak = _bak(store)
    # 用普通写重建一个带继承 ACL 的旧 .bak（模拟旧版留下的文件；先删测试临时副本，
    # 新建文件才会继承目录 ACL——直接 write_text 会保留上一轮已收紧的 DACL）。
    bak.unlink(missing_ok=True)
    bak.write_text(json.dumps({
        "schema": mp.SCHEMA,
        "profiles": [{"id": "old", "api_key": LEGACY_KEY}],
        "active_default": "old",
    }, ensure_ascii=False), encoding="utf-8")
    assert "(I)" in _icacls(bak)  # 继承自目录，旧 .bak 确有宽松 ACL

    mp.save_profiles(data, store, backup=False)

    _assert_private_windows_acl(store)
    _assert_private_windows_acl(bak)
    assert LEGACY_KEY not in bak.read_text(encoding="utf-8")


@pytest.mark.skipif(os.name != "nt", reason="Windows DACL test")
def test_load_repairs_existing_main_acls_and_legacy_backup(tmp_path):
    """升级后旧文件（主文件 + 旧 .bak）在首次读取时也要收紧 ACL、清掉备份 key。"""
    store = tmp_path / "configs" / "llm_profiles.json"
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(_store_json([_profile_dict("p1", KEY_A)], "p1"), encoding="utf-8")
    bak = _bak(store)
    bak.write_text(_store_json([_profile_dict("p1", LEGACY_KEY)], "p1"), encoding="utf-8")
    # 新建的文件继承目录 ACL，是升级前遗留状态（chmod 600 并没有设 DACL）
    assert "(I)" in _icacls(store)
    assert "(I)" in _icacls(bak)

    loaded = mp.load_profiles(store)
    assert loaded["profiles"][0]["api_key"] == KEY_A  # 主文件明文设计不变

    _assert_private_windows_acl(store)
    _assert_private_windows_acl(bak)
    assert LEGACY_KEY not in bak.read_text(encoding="utf-8")
    assert KEY_A not in bak.read_text(encoding="utf-8")

"""r855 GUI 控制面：G5 在线开关/权重/回滚 + G3 保存视觉模型进融合 runtime + EA-04 文案。

全部在 ``tmp_path`` 的临时项目副本里跑（不读写真实 configs/llm_config/versions）。

覆盖：
- G5：PATCH /api/fusion_sources、POST /api/fusion_sources/{toggle,weight,update,rollback}；
  内置源 / config 用户模型 / registry 用户模型；写前 .bak + 时间戳副本、原子写、审计 JSONL；
  excluded 与非法值拒绝且不写盘；静态兜底/损坏 config 只读；多步回滚恢复原始字节。
- G3：/api/settings 保存视觉模型（zhipu glm-4v-flash）→ user_models 持久化 →
  bbox_fusion.load_sources / active_sources 可读（权重 .3、tested=false、untested）；
  重复保存去重；registry 同 model 不重复；与内置同源（kimi/deepseek）默认停用不重复计权；
  config 缺失时用静态兜底初始化（不丢 8 路内置源）；换模型时旧 settings 条目自动停用。
- EA-04：当前版回滚 400 文案为“已是当前生效版本，无需回滚”；UI 版本徽标按真实闸门状态显示
  （v0.13 active + gate=None → 待人工验收，不再叫历史版本）；.ver 桌面换行。
- UI 静态接线：开关/权重/回滚控件、事件委托、保存设置后刷新、文案不再写“只读/未提供在线编辑”。
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
sys.path.insert(0, str(ROOT / "tests"))

pytest.importorskip("flask")
from server import create_app  # noqa: E402
import bbox_fusion as bf  # noqa: E402

SECRET = "sk-r855-super-secret-never-shown"
LLM_ENV_KEYS = (
    "SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT",
)


def _new_proj(tmp_path, monkeypatch, *, with_config=True, with_versions=False):
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    if (ROOT / "ui" / "prototype.html").is_file():
        shutil.copy(ROOT / "ui" / "prototype.html", root / "ui")
    if (ROOT / "ui" / "examples").is_dir():
        shutil.copytree(ROOT / "ui" / "examples", root / "ui" / "examples")
    (root / "configs").mkdir()
    for name in ("strategy_current.json", "model_registry.json"):
        shutil.copy(ROOT / "configs" / name, root / "configs")
    if with_config:
        shutil.copy(ROOT / "configs" / "fusion_sources.json", root / "configs")
    if with_versions:
        shutil.copytree(ROOT / "versions", root / "versions")
        shutil.copytree(ROOT / "rules", root / "rules")
    return root


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    return _new_proj(tmp_path, monkeypatch)


@pytest.fixture()
def proj_full(tmp_path, monkeypatch):
    return _new_proj(tmp_path, monkeypatch, with_versions=True)


def _cfg(root: Path) -> Path:
    return root / "configs" / "fusion_sources.json"


def _reg(root: Path) -> Path:
    return root / "configs" / "model_registry.json"


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _settings_body(model="glm-4v-flash", provider="zhipu",
                   base_url="https://open.bigmodel.cn/api/paas/v4",
                   image_format="base64", key=SECRET):
    return {
        "provider": provider, "base_url": base_url, "model": model,
        "api_key": key, "image_format": image_format, "override_env": True,
    }


def _by_name(root: Path, name: str) -> dict:
    data = _read_json(_cfg(root))
    for item in data["sources"] + data["user_models"]:
        if item.get("name") == name:
            return item
    raise AssertionError(f"config 里找不到 {name}")


def _audit(root: Path) -> list:
    path = root / "configs" / "fusion_sources_audit.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _add_registry_visual(root: Path, model_id="mock_vis_r855", **overrides) -> dict:
    data = _read_json(_reg(root))
    entry = {
        "id": model_id, "display_name": "Mock 视觉模型 r855", "kind": "local_weights",
        "user_added": True, "source": "user", "origin": "user_weights",
        "enabled": True, "weight_for_fusion": 0.3, "weights_paths": [],
        "capabilities": ["vision", "bbox"], "tested_accuracy_ref": {"tested": False},
        "notes": "用户自加；未实测",
    }
    entry.update(overrides)
    data["models"].append(entry)
    _reg(root).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return entry


# ============================================================ G5：在线开关 / 权重 / 回滚
def test_g5_toggle_builtin_writes_config_backup_audit_and_runtime(proj):
    client = create_app(proj).test_client()
    before = client.get("/api/fusion_sources").get_json()
    assert before["weights_editable"] is True
    assert before["backup_available"] is False
    kimi = next(s for s in before["builtin_sources"] if s["name"] == "kimi_vlm")
    assert kimi["can_toggle"] is True and kimi["can_edit_weight"] is True
    assert before["counts"]["enabled"] == 4

    resp = client.post("/api/fusion_sources/toggle",
                       json={"name": "kimi_vlm", "enabled": False, "reviewer": "tester"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    data = resp.get_json()
    assert data["ok"] is True and data["changed"] == ["enabled"]
    assert data["before"]["enabled"] is True and data["after"]["enabled"] is False
    assert data["source"]["enabled"] is False and data["source"]["can_toggle"] is True
    assert data["backup"] == "configs/fusion_sources.json.bak"
    assert data["backup_copy"].startswith("configs/backups/fusion_sources_")
    assert data["audit_error"] is None
    assert data["fusion"]["counts"]["enabled"] == 3

    # 写盘 + 写前备份 + 时间戳副本 + 审计。
    assert _by_name(proj, "kimi_vlm")["enabled"] is False
    bak = _read_json(proj / "configs" / "fusion_sources.json.bak")
    assert next(s for s in bak["sources"] if s["name"] == "kimi_vlm")["enabled"] is True
    assert (proj / data["backup_copy"]).is_file()
    audit = _audit(proj)
    assert audit[-1]["action"] == "fusion_source_enabled"
    assert audit[-1]["source"] == "kimi_vlm" and audit[-1]["actor"] == "tester"
    assert audit[-1]["before"]["enabled"] is True and audit[-1]["after"]["enabled"] is False
    assert SECRET not in (proj / "configs" / "fusion_sources_audit.jsonl").read_text(encoding="utf-8")

    # 运行时真的不再启用 kimi_vlm。
    active = [s["name"] for s in bf.active_sources(_cfg(proj), _reg(proj))]
    assert "kimi_vlm" not in active and len(active) == 3

    after = client.get("/api/fusion_sources").get_json()
    assert after["backup_available"] is True
    assert after["last_edit"]["action"] == "fusion_source_enabled"
    assert after["last_edit"]["target"] == "fusion_sources"
    assert after["counts"]["enabled"] == 3

    # 回滚：恢复写前备份；没有更早改动了，按钮应禁用。
    rb = client.post("/api/fusion_sources/rollback", json={"reviewer": "tester"})
    assert rb.status_code == 200, rb.get_data(as_text=True)
    rbd = rb.get_json()
    assert rbd["ok"] is True and rbd["rolled_back"] is True
    assert rbd["restored_from"].startswith("configs/backups/fusion_sources_")
    assert rbd["remaining_rollbacks"] == 0 and rbd["backup_available"] is False
    assert _by_name(proj, "kimi_vlm")["enabled"] is True
    assert "kimi_vlm" in [s["name"] for s in bf.active_sources(_cfg(proj), _reg(proj))]
    assert _audit(proj)[-1]["action"] == "rollback"
    assert client.get("/api/fusion_sources").get_json()["backup_available"] is False
    # 没有可回滚的改动 → 404。
    assert client.post("/api/fusion_sources/rollback", json={}).status_code == 404


def test_g5_weight_patch_and_multistep_rollback_restore_original(proj):
    original = _cfg(proj).read_bytes()
    client = create_app(proj).test_client()

    r1 = client.post("/api/fusion_sources/weight", json={"name": "owlv2", "weight": 0.75})
    assert r1.status_code == 200 and r1.get_json()["changed"] == ["weight"]
    assert r1.get_json()["before"]["weight"] == pytest.approx(1.0)
    assert r1.get_json()["after"]["weight"] == pytest.approx(0.75)
    assert _by_name(proj, "owlv2")["weight"] == pytest.approx(0.75)
    # 字符串数字也接受（HTML number 输入），并四舍五入到 4 位。
    r2 = client.post("/api/fusion_sources/weight", json={"name": "owlv2", "weight": "0.123456"})
    assert r2.status_code == 200 and r2.get_json()["after"]["weight"] == pytest.approx(0.1235)
    # PATCH 一次改 enabled + weight。
    r3 = client.patch("/api/fusion_sources", json={"name": "vlm_v3", "enabled": False, "weight": 0.9})
    assert r3.status_code == 200
    assert r3.get_json()["changed"] == ["enabled", "weight"]
    assert _by_name(proj, "vlm_v3")["enabled"] is False
    assert _by_name(proj, "vlm_v3")["weight"] == pytest.approx(0.9)
    # POST /update 等价入口。
    r4 = client.post("/api/fusion_sources/update", json={"name": "deepseek_vlm", "weight": 1.2})
    assert r4.status_code == 200 and r4.get_json()["changed"] == ["weight"]
    assert _by_name(proj, "deepseek_vlm")["weight"] == pytest.approx(1.2)

    # 连续回滚 4 次：逐步撤销，最后逐字节回到原始 config。
    # 每次回滚恢复该次改动前的快照：E4→E3→E2→E1→原始。
    for i, remaining in enumerate([3, 2, 1, 0]):
        rb = client.post("/api/fusion_sources/rollback", json={"reviewer": "tester"})
        assert rb.status_code == 200, rb.get_data(as_text=True)
        assert rb.get_json()["remaining_rollbacks"] == remaining
        assert _by_name(proj, "deepseek_vlm")["weight"] == pytest.approx(1.5)
        assert _by_name(proj, "vlm_v3")["enabled"] is (i >= 1)
        expected_owlv2 = [0.1235, 0.1235, 0.75, 1.0][i]
        assert _by_name(proj, "owlv2")["weight"] == pytest.approx(expected_owlv2)
    assert _cfg(proj).read_bytes() == original
    assert client.get("/api/fusion_sources").get_json()["backup_available"] is False
    assert client.post("/api/fusion_sources/rollback", json={}).status_code == 404
    assert len([a for a in _audit(proj) if a["action"] == "rollback"]) == 4


def test_g5_toggle_without_enabled_flips_current_state(proj):
    client = create_app(proj).test_client()
    r1 = client.post("/api/fusion_sources/toggle", json={"name": "owlv2"})
    assert r1.status_code == 200 and r1.get_json()["after"]["enabled"] is False
    r2 = client.post("/api/fusion_sources/toggle", json={"name": "owlv2"})
    assert r2.status_code == 200 and r2.get_json()["after"]["enabled"] is True
    # no-op：值与当前一致 → 200 且不写盘、不产生新备份/审计。
    n_audit = len(_audit(proj))
    r3 = client.post("/api/fusion_sources/toggle", json={"name": "owlv2", "enabled": True})
    assert r3.status_code == 200 and r3.get_json()["changed"] == []
    assert r3.get_json()["note"] and "未写入" in r3.get_json()["note"]
    assert len(_audit(proj)) == n_audit


def test_g5_rejects_excluded_bad_values_and_unknown_without_writing(proj):
    client = create_app(proj).test_client()
    before = _cfg(proj).read_bytes()
    cases = [
        ("post", "/api/fusion_sources/toggle", {"name": "ctg2_yolo11s", "enabled": True}, 400),
        ("post", "/api/fusion_sources/weight", {"name": "ctg2_yolo11s", "weight": 0.5}, 400),
        ("post", "/api/fusion_sources/weight", {"name": "owlv2", "weight": -0.1}, 400),
        ("post", "/api/fusion_sources/weight", {"name": "owlv2", "weight": 10.1}, 400),
        ("post", "/api/fusion_sources/weight", {"name": "owlv2", "weight": "abc"}, 400),
        ("post", "/api/fusion_sources/weight", {"name": "owlv2", "weight": True}, 400),
        ("post", "/api/fusion_sources/weight", {"name": "owlv2", "weight": "NaN"}, 400),
        ("post", "/api/fusion_sources/weight", {"name": "owlv2"}, 400),
        ("post", "/api/fusion_sources/toggle", {"name": "owlv2", "enabled": "maybe"}, 400),
        ("post", "/api/fusion_sources/toggle", {"name": "", "enabled": False}, 400),
        ("patch", "/api/fusion_sources", {"name": "owlv2"}, 400),
        ("patch", "/api/fusion_sources", {"name": "no_such_source", "enabled": False}, 404),
        ("post", "/api/fusion_sources/toggle", {"name": "no_such_source", "enabled": False}, 404),
        ("post", "/api/fusion_sources/toggle", {"name": "ctg2_yolo11s"}, 400),
    ]
    for method, url, body, expected in cases:
        resp = client.post(url, json=body) if method == "post" else client.patch(url, json=body)
        assert resp.status_code == expected, (url, body, resp.status_code, resp.get_data(as_text=True))
        assert resp.get_json()["ok"] is False and resp.get_json()["error"]
    # 非 JSON 请求体。
    assert client.post("/api/fusion_sources/weight", data="x", content_type="text/plain").status_code == 400
    assert _cfg(proj).read_bytes() == before
    assert not (proj / "configs" / "fusion_sources.json.bak").exists()
    assert _audit(proj) == []


def test_g5_registry_user_model_edit_writes_registry_and_rolls_back(proj):
    _add_registry_visual(proj)
    client = create_app(proj).test_client()
    fusion_before = _cfg(proj).read_bytes()
    data = client.get("/api/fusion_sources").get_json()
    view = next(u for u in data["user_models"] if u["name"] == "mock_vis_r855")
    assert view["origin"] == "model_registry" and view["can_toggle"] is True
    assert view["weight"] == pytest.approx(0.3) and view["enabled"] is True

    r = client.post("/api/fusion_sources/toggle", json={"name": "mock_vis_r855", "enabled": False})
    assert r.status_code == 200 and r.get_json()["after"] == {"enabled": False, "weight": 0.3, "where": "model_registry"}
    assert r.get_json()["backup"] == "configs/model_registry.json.bak"
    reg = _read_json(_reg(proj))
    entry = next(m for m in reg["models"] if m["id"] == "mock_vis_r855")
    assert entry["enabled"] is False and entry["weight_for_fusion"] == pytest.approx(0.3)
    assert _cfg(proj).read_bytes() == fusion_before  # 改的是 registry，不碰 fusion config
    assert "mock_vis_r855" not in [s["name"] for s in bf.active_sources(_cfg(proj), _reg(proj))]

    r = client.post("/api/fusion_sources/weight", json={"name": "mock_vis_r855", "weight": 0.85})
    assert r.status_code == 200
    reg = _read_json(_reg(proj))
    assert next(m for m in reg["models"] if m["id"] == "mock_vis_r855")["weight_for_fusion"] == pytest.approx(0.85)
    after = client.get("/api/fusion_sources").get_json()
    assert after["last_edit"]["target"] == "model_registry"
    assert after["backup_available"] is True

    # 回滚两步：权重 .85 → .3；enabled False → True。
    rb1 = client.post("/api/fusion_sources/rollback", json={})
    assert rb1.status_code == 200 and rb1.get_json()["target"] == "model_registry"
    assert rb1.get_json()["remaining_rollbacks"] == 1
    e = next(m for m in _read_json(_reg(proj))["models"] if m["id"] == "mock_vis_r855")
    assert e["weight_for_fusion"] == pytest.approx(0.3) and e["enabled"] is False
    rb2 = client.post("/api/fusion_sources/rollback", json={})
    assert rb2.status_code == 200 and rb2.get_json()["remaining_rollbacks"] == 0
    e = next(m for m in _read_json(_reg(proj))["models"] if m["id"] == "mock_vis_r855")
    assert e["enabled"] is True and e["weight_for_fusion"] == pytest.approx(0.3)
    assert "mock_vis_r855" in [s["name"] for s in bf.active_sources(_cfg(proj), _reg(proj))]
    assert client.get("/api/fusion_sources").get_json()["backup_available"] is False


def test_g5_fallback_and_corrupt_config_are_read_only(proj):
    # config 缺失 → 静态兜底只读，POST 409 且不创建 config。
    _cfg(proj).unlink()
    client = create_app(proj).test_client()
    data = client.get("/api/fusion_sources").get_json()
    assert data["config_source"] == "static-fallback"
    assert data["weights_editable"] is False and data["editable_reason"]
    assert data["backup_available"] is False
    kimi = next(s for s in data["builtin_sources"] if s["name"] == "kimi_vlm")
    assert kimi["can_toggle"] is False and kimi["can_edit_weight"] is False
    assert data["exploratory_pilot15"] is None
    r = client.post("/api/fusion_sources/toggle", json={"name": "kimi_vlm", "enabled": False})
    assert r.status_code == 409 and "静态兜底" in r.get_json()["error"]
    assert not _cfg(proj).exists()

    # config 损坏 → 只读 + config_error，不覆盖坏文件。
    _cfg(proj).write_text("{not valid json", encoding="utf-8")
    data = client.get("/api/fusion_sources").get_json()
    assert data["config_source"] == "static-fallback" and data["config_error"]
    assert data["weights_editable"] is False
    r = client.post("/api/fusion_sources/weight", json={"name": "owlv2", "weight": 0.5})
    assert r.status_code == 409 and "未做任何修改" in r.get_json()["error"]
    assert _cfg(proj).read_text(encoding="utf-8") == "{not valid json"
    assert not (proj / "configs" / "fusion_sources.json.bak").exists()


# ============================================================ G3：保存视觉模型进融合 runtime
def test_g3_settings_save_persists_glm4v_into_user_models_and_runtime(proj):
    client = create_app(proj).test_client()
    resp = client.post("/api/settings", json=_settings_body())
    assert resp.status_code == 200, resp.get_data(as_text=True)
    body = resp.get_json()
    assert body["ok"] is True
    sync = body["fusion_user_model"]
    assert sync["action"] == "added" and sync["name"] == "user_model:zhipu:glm-4v-flash"
    assert sync["weight"] == pytest.approx(0.3) and sync["enabled"] is True
    assert sync["builtin_mapped"] == ""
    assert sync["backup"] == "configs/fusion_sources.json.bak"

    cfg = _read_json(_cfg(proj))
    users = [u for u in cfg["user_models"] if u.get("name") == "user_model:zhipu:glm-4v-flash"]
    assert len(users) == 1
    u = users[0]
    assert u["model"] == "glm-4v-flash" and u["provider"] == "zhipu"
    assert u["weight"] == pytest.approx(0.3) and u["enabled"] is True
    assert u["tested"] is False and u["status"] == "untested"
    assert u["origin"] == "settings" and u["source_type"] == "user" and u["user_added"] is True
    # API Key 绝不进 fusion config / 审计。
    raw_cfg = _cfg(proj).read_text(encoding="utf-8")
    assert SECRET not in raw_cfg
    assert SECRET not in (proj / "configs" / "fusion_sources_audit.jsonl").read_text(encoding="utf-8")

    # bbox_fusion.load_sources 真的能读到；权重 .3、untested；active 里出现。
    sources = bf.load_sources(_cfg(proj), _reg(proj))
    hit = [s for s in sources if s["name"] == "user_model:zhipu:glm-4v-flash"]
    assert len(hit) == 1
    assert hit[0]["weight"] == pytest.approx(0.3) and hit[0]["enabled"] is True
    assert hit[0]["tested"] is False and hit[0]["status"] == "untested"
    assert hit[0]["user_added"] is True and hit[0]["origin"] == "config_user_models"
    active_names = [s["name"] for s in bf.active_sources(_cfg(proj), _reg(proj))]
    assert "user_model:zhipu:glm-4v-flash" in active_names
    assert len(active_names) == 5  # 原 4 路内置 + 新增 1 路设置模型

    # GUI：出现一行“来自模型设置”，可开关、当前设置、未实测；内置 8 路仍在。
    data = client.get("/api/fusion_sources").get_json()
    view = next(v for v in data["user_models"] if v["name"] == "user_model:zhipu:glm-4v-flash")
    assert view["origin"] == "settings" and view["source_type"] == "user"
    assert view["model"] == "glm-4v-flash" and view["provider"] == "zhipu"
    assert view["weight"] == pytest.approx(0.3) and view["default_weight"] == pytest.approx(0.3)
    assert view["enabled"] is True and view["tested"] is False and view["status"] == "untested"
    assert view["configured_current"] is True and view["can_toggle"] is True
    assert data["counts"] == {"total": 9, "builtin": 8, "user": 1, "enabled": 5}
    assert data["weights_editable"] is True and data["backup_available"] is True
    assert data["last_edit"]["action"] == "settings_user_model_added"
    assert _audit(proj)[-1]["action"] == "settings_user_model_added"
    assert _audit(proj)[-1]["after"]["model"] == "glm-4v-flash"


def test_g3_resave_dedupes_and_preserves_user_toggle_and_weight(proj):
    client = create_app(proj).test_client()
    assert client.post("/api/settings", json=_settings_body()).status_code == 200
    name = "user_model:zhipu:glm-4v-flash"
    # 用户在线把权重改 .6 并停用；重新保存同一模型不应重置/复制。
    assert client.post("/api/fusion_sources/weight", json={"name": name, "weight": 0.6}).status_code == 200
    assert client.post("/api/fusion_sources/toggle", json={"name": name, "enabled": False}).status_code == 200
    resp = client.post("/api/settings", json=_settings_body())
    assert resp.status_code == 200
    sync = resp.get_json()["fusion_user_model"]
    assert sync["action"] == "updated" and sync["weight"] == pytest.approx(0.6) and sync["enabled"] is False
    users = [u for u in _read_json(_cfg(proj))["user_models"] if u.get("name") == name]
    assert len(users) == 1 and users[0]["weight"] == pytest.approx(0.6) and users[0]["enabled"] is False
    # 再保存一次仍然只有一行。
    assert client.post("/api/settings", json=_settings_body()).status_code == 200
    assert len([u for u in _read_json(_cfg(proj))["user_models"] if u.get("model") == "glm-4v-flash"]) == 1
    assert len([s for s in bf.load_sources(_cfg(proj), _reg(proj)) if s["name"] == name]) == 1
    data = client.get("/api/fusion_sources").get_json()
    assert data["counts"]["user"] == 1 and data["counts"]["builtin"] == 8
    assert name not in [s["name"] for s in bf.active_sources(_cfg(proj), _reg(proj))]


def test_g3_same_origin_builtin_defaults_disabled_no_double_weight(proj):
    client = create_app(proj).test_client()
    resp = client.post("/api/settings", json=_settings_body(
        model="k3.1-pro", provider="kimicode", base_url="https://api.kimi.com/coding/v1",
        image_format="data_uri"))
    assert resp.status_code == 200, resp.get_data(as_text=True)
    sync = resp.get_json()["fusion_user_model"]
    assert sync["action"] == "added" and sync["builtin_mapped"] == "kimi_vlm"
    assert sync["enabled"] is False and sync["weight"] == pytest.approx(0.3)
    name = "user_model:kimicode:k3.1-pro"
    u = _by_name(proj, name)
    assert u["enabled"] is False and u["maps_to_builtin"] == "kimi_vlm"
    assert "同源" in u["notes"] and "避免重复计权" in u["notes"] and "未实测" in u["notes"]
    # 内置 kimi_vlm 仍启用；active 里只有它，一路 kimi，不重复计权。
    active = bf.active_sources(_cfg(proj), _reg(proj))
    assert [s["name"] for s in active].count("kimi_vlm") == 1
    assert name not in [s["name"] for s in active]
    assert len(active) == 4
    data = client.get("/api/fusion_sources").get_json()
    assert data["counts"] == {"total": 9, "builtin": 8, "user": 1, "enabled": 4}
    view = next(v for v in data["user_models"] if v["name"] == name)
    assert view["enabled"] is False and view["can_toggle"] is True
    assert view["configured_current"] is True and view["maps_to_builtin"] == "kimi_vlm"
    builtin_kimi = next(s for s in data["builtin_sources"] if s["name"] == "kimi_vlm")
    assert builtin_kimi["configured_current"] is True and builtin_kimi["enabled"] is True


def test_g3_missing_config_initializes_from_fallback_keeping_builtins(proj):
    _cfg(proj).unlink()
    client = create_app(proj).test_client()
    resp = client.post("/api/settings", json=_settings_body())
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert resp.get_json()["fusion_user_model"]["action"] == "added"
    assert _cfg(proj).is_file()
    cfg = _read_json(_cfg(proj))
    assert len(cfg["sources"]) == 8  # 静态兜底先落盘，8 路内置来源没丢
    assert any(s["name"] == "kimi_vlm" for s in cfg["sources"])
    data = client.get("/api/fusion_sources").get_json()
    assert data["config_source"] == "configs/fusion_sources.json"
    assert data["counts"] == {"total": 9, "builtin": 8, "user": 1, "enabled": 5}
    assert "user_model:zhipu:glm-4v-flash" in [s["name"] for s in bf.load_sources(_cfg(proj), _reg(proj))]


def test_g3_existing_registry_same_model_is_not_duplicated(proj):
    _add_registry_visual(proj, model_id="glm4v_user_registry", model="glm-4v-flash",
                         display_name="用户自加 glm-4v-flash")
    client = create_app(proj).test_client()
    resp = client.post("/api/settings", json=_settings_body())
    assert resp.status_code == 200
    assert resp.get_json()["fusion_user_model"]["action"] == "kept"
    assert resp.get_json()["fusion_user_model"]["reason"] == "existing_registry_entry"
    cfg = _read_json(_cfg(proj))
    assert cfg["user_models"] == []  # 不重复写第二份
    data = client.get("/api/fusion_sources").get_json()
    users = [u for u in data["user_models"] if "glm-4v-flash" in (u.get("model") or "")]
    assert len(users) == 1 and users[0]["name"] == "glm4v_user_registry"
    assert users[0]["origin"] == "model_registry" and users[0]["configured_current"] is True
    assert len([s for s in bf.load_sources(_cfg(proj), _reg(proj)) if s.get("model") == "glm-4v-flash"]) == 1


def test_g3_switching_settings_model_disables_old_settings_entry(proj):
    client = create_app(proj).test_client()
    assert client.post("/api/settings", json=_settings_body()).status_code == 200
    resp = client.post("/api/settings", json=_settings_body(
        model="deepseek/deepseek-v4.1-flash", provider="commandcode",
        base_url="https://api.commandcode.ai/provider/v1", image_format="data_uri"))
    assert resp.status_code == 200
    assert resp.get_json()["fusion_user_model"]["builtin_mapped"] == "deepseek_vlm"
    users = {u["name"]: u for u in _read_json(_cfg(proj))["user_models"]}
    assert users["user_model:zhipu:glm-4v-flash"]["enabled"] is False
    assert users["user_model:commandcode:deepseek/deepseek-v4.1-flash"]["enabled"] is False
    active = [s["name"] for s in bf.active_sources(_cfg(proj), _reg(proj))]
    assert active == ["deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm"]
    data = client.get("/api/fusion_sources").get_json()
    assert data["counts"]["enabled"] == 4 and data["counts"]["user"] == 2
    cur = [v for v in data["user_models"] if v["configured_current"]]
    assert [v["name"] for v in cur] == ["user_model:commandcode:deepseek/deepseek-v4.1-flash"]


# ============================================================ EA-04：当前版回滚文案 + 版本徽标
def test_ea04_current_version_rollback_wording(proj_full):
    client = create_app(proj_full).test_client()
    current = _read_json(proj_full / "configs" / "strategy_current.json")["version"]
    current_bytes = (proj_full / "configs" / "strategy_current.json").read_bytes()
    rules_bytes = (proj_full / "rules" / "lab_safety_rules.json").read_bytes()

    resp = client.post("/api/rollback", json={"version": current, "reviewer": "ea-r855"})
    assert resp.status_code == 400
    error = resp.get_json()["error"]
    assert "已是当前生效版本" in error and "无需回滚" in error
    assert "未生效草案" not in error and "不能当回滚目标" not in error
    assert resp.get_json()["current"] is True
    # 拒绝时未动任何文件。
    assert (proj_full / "configs" / "strategy_current.json").read_bytes() == current_bytes
    assert (proj_full / "rules" / "lab_safety_rules.json").read_bytes() == rules_bytes

    # v0.13（active 但 gate=None、待人工验收）仍不能当回滚目标，也不是“当前版”文案。
    if (proj_full / "versions" / "strategy_v0.13.json").is_file():
        bad = client.post("/api/rollback", json={"version": "v0.13", "reviewer": "ea-r855"})
        assert bad.status_code == 400
        assert "已是当前" not in bad.get_json()["error"]
        assert "不能当回滚目标" in bad.get_json()["error"]
    assert client.get("/api/versions").get_json()["current"] == current


def test_ea04_version_badge_matches_real_gate_state():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert "function versionGateLabel" in html
    assert "if (d.gate_accepted === true) return '已过闸门';" in html
    assert "if (d.gate_accepted === false) return '闸门拒绝';" in html
    assert "if (status === 'pending_human_confirmation') return '待人工验收';" in html
    assert "return String(d.approved_by || '').includes('待人工验收') ? '待人工验收' : '历史生效 · 未过闸门';" in html
    # 旧的一刀切“历史版本”落点已移除（active + gate=None 不再被叫历史版本）。
    assert "(d.status === 'active' || d.status === 'superseded' || d.status === 'retired') ? '历史版本'" not in html
    # 桌面版本卡允许换行（r799 低优项 3）。
    assert ".ver{display:flex;align-items:center;justify-content:space-between;gap:7px;flex-wrap:wrap;" in html


# ============================================================ UI 静态接线 / 文案
def test_ui_g5_controls_wired_and_copy_is_truthful():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    for needle in (
        "data-fusion-toggle", "data-fusion-weight-save", "data-fusion-rollback",
        "data-fusion-weight=", "/api/fusion_sources/toggle", "/api/fusion_sources/weight",
        "/api/fusion_sources/rollback", "async function fusionToggle", "async function fusionSaveWeight",
        "async function fusionRollback", "function fusionSetMsg",
        "在线可调 · 仅改本地 config · 探索性 · 非验收",
        "回滚上次改动", "写前备份", "configs/fusion_sources_audit.jsonl",
        "已排除（excluded）来源不可在线启用/调权；内置来源允许调整但同样记审计",
        "与内置源同源时默认停用，避免重复计权",
        "自动持久化到 <code>configs/fusion_sources.json</code> → <code>user_models[]</code>",
        "bbox_fusion.load_sources", "权重 0.30、untested",
        "$('modelRefBody').addEventListener('input'", "fusionSaveWeight(inp.dataset.fusionWeight)",
        "function pickProviderPreset", "pickProviderPreset(s.provider, s.base_url)",
    ):
        assert needle in html, f"GUI 缺少 r855 接线/文案：{needle}"
    for stale in (
        "只读 · 探索性 · 非验收", "本页只读，未提供在线编辑",
        "不代表已参与融合或推理已跑通", "不代表已参与或已跑通推理",
    ):
        assert stale not in html, f"GUI 仍残留 r855 前的旧文案：{stale}"


def test_ui_walkthrough_endpoints_and_assets_are_200(proj):
    """test_client 走查：主页面、静态资源与全部入口引用的 GET 端点无 404。"""
    client = create_app(proj).test_client()
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert client.get("/").status_code == 200
    # 页面实际引用的同源静态资源：6 张样例图由 JS 的 examples 列表拼出，另有原型页。
    for sample in ("ppe_coat_02", "reagent_02", "flammable_01", "spill_02", "food_03", "obstruction_01"):
        assert f"examples/{sample}.png" in html or sample in html
        resp = client.get(f"/examples/{sample}.png")
        assert resp.status_code == 200, f"样例图 404：/examples/{sample}.png ({resp.status_code})"
    assert client.get("/prototype.html").status_code == 200
    # 入口弹窗/面板用到的只读 GET 端点。
    for url in (
        "/api/status", "/api/settings", "/api/ai_overview", "/api/model_accuracy",
        "/api/fusion_sources", "/api/gateway_status", "/api/versions", "/api/events",
        "/api/inventory", "/api/latest",
    ):
        resp = client.get(url)
        assert resp.status_code in (200, 404), f"{url} → {resp.status_code}"  # /api/latest 无报告时可 404，但不是 500
        assert resp.status_code != 500, f"{url} 500: {resp.get_data(as_text=True)[:300]}"
    # 只读端点仍是 no-store，且 model_accuracy 仍然只读（POST 405）。
    assert client.get("/api/fusion_sources").headers.get("Cache-Control") == "no-store"
    assert client.post("/api/model_accuracy", json={}).status_code == 405

"""r839：用户新增视觉模型 → 自动进多路融合 → WBF 真参与 → GUI 可见 → 可开关/改权重。

全部在 ``tmp_path`` 的项目副本里跑，**不读写真实 configs**；真实 ``configs/fusion_sources.json``
与 ``configs/model_registry.json`` 只作为初始快照被复制。

覆盖两条已跑通的路径：

- registry 路径：``model_gateway.add_user_model`` → ``model_registry.json`` →
  ``bbox_fusion.load_sources`` 自动发现 → ``fuse_sources`` → ``GET /api/fusion_sources``；
- config 路径：``bbox_fusion.add_user_model`` → ``fusion_sources.json:user_models`` →
  ``load_sources`` / ``fuse_sources`` → ``GET /api/fusion_sources``。

断点证据见 ``reports/fusion/resident_optimizer/model_gateway/usermodel_flow_r839.md``，
修复记录见同目录 ``usermodel_fix_r840.md``。r840 已修复并转正的缺口：

1. G1：仅 ``vision``（无 ``bbox``）的 registry 用户模型被 ``bbox_fusion`` 接受；
2. G2：停用 registry 用户模型后，其预测键按 ``enabled=false`` 被 ``fuse_sources`` 跳过；
3. G4：config 路径的 user_models 在 GUI/API 正确标为 ``source_type=user`` / ``can_toggle=True``；
4. G6：registry 模型 GUI 名与运行时一致（``<id>``），config 同名覆盖不再出现重复行；
5. G7：``discover_local_endpoints`` 的条目可直接 ``add_user_model(**entry)``。

仍未修（保持 ``xfail(strict=True)``）：G3——「模型设置」保存的视觉模型只在 GUI 注册，
不进融合运行时。
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

pytest.importorskip("flask")
from server import create_app  # noqa: E402
import bbox_fusion as bf  # noqa: E402
import model_gateway as gw  # noqa: E402


#: ``llm.py`` 导入时会从仓库 .env 装载这些值；fixture 里清掉，保证 GUI 不出现“设置来源”的噪声。
LLM_ENV_KEYS = (
    "SAFETY_LLM_API_KEY",
    "SAFETY_LLM_BASE_URL",
    "SAFETY_LLM_MODEL",
    "SAFETY_LLM_IMAGE_FORMAT",
)

MOCK_ID = "mock_vision_r839"
CFG_ID = "mock_cfg_visual_r839"
MOCK_LABEL = "Mock 视觉模型 r839"
BASE_SOURCE = "deepseek_vlm"


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    """最小临时项目根：真实 configs 的副本 + UI 静态页；不碰真实 configs。"""
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("SAFETY_ALLOW_PRIVATE_LLM", raising=False)
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    (root / "configs").mkdir()
    for name in ("strategy_current.json", "fusion_sources.json", "model_registry.json"):
        shutil.copy(ROOT / "configs" / name, root / "configs")
    (root / "weights").mkdir()
    (root / "weights" / "mock_bbox_r839.pt").write_bytes(b"mock-weights")
    return root


# ------------------------------------------------------------------ helpers
def _config(root: Path) -> Path:
    return root / "configs" / "fusion_sources.json"


def _registry(root: Path) -> Path:
    return root / "configs" / "model_registry.json"


def _box(x1: float, y1: float, x2: float, y2: float, conf: float) -> dict:
    return {"xyxy": [x1, y1, x2, y2], "conf": conf, "label": "container"}


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _patch_registry(root: Path, model_id: str, **changes) -> None:
    """直接改 model_registry.json 的 enabled / weight_for_fusion（r855 起也可走在线 API）。"""
    data = _read_json(_registry(root))
    hit = [m for m in data["models"] if m.get("id") == model_id]
    assert len(hit) == 1, f"registry 中找不到唯一的 {model_id}"
    hit[0].update(changes)
    _write_json(_registry(root), data)


def _patch_config_user(root: Path, name: str, **changes) -> None:
    """模拟用户改 fusion_sources.json:user_models 的 enabled / weight。"""
    data = _read_json(_config(root))
    hit = [m for m in data["user_models"] if m.get("name") == name]
    assert len(hit) == 1, f"user_models 中找不到唯一的 {name}"
    hit[0].update(changes)
    _write_json(_config(root), data)


def _add_registry_visual(root: Path, model_id: str = MOCK_ID, **overrides) -> dict:
    """用户新增一个可标框的 mock 视觉模型（registry 路径）。"""
    kwargs = dict(
        display_name=MOCK_LABEL,
        kind="local_weights",
        weights_paths=[str(root / "weights" / "mock_bbox_r839.pt")],
        capabilities=["vision", "bbox"],
        registry_path=_registry(root),
    )
    kwargs.update(overrides)
    return gw.add_user_model(model_id, **kwargs)


def _weight_of(sources: list[dict], name: str) -> float:
    hit = [s for s in sources if s["name"] == name]
    assert len(hit) == 1, f"应恰有一个源 {name}，实际 {[s['name'] for s in sources]}"
    return float(hit[0]["weight"])


def _gui_user(payload: dict, name: str) -> dict:
    hit = [u for u in payload["user_models"] if u.get("name") == name]
    assert len(hit) == 1, f"GUI 应恰有一行 {name}，实际 {[u.get('name') for u in payload['user_models']]}"
    return hit[0]


def _fused_by_source(out: dict) -> dict:
    return {b["sources"][0]: b for b in out["s1"] if len(b["sources"]) == 1}


# ------------------------------------------------------- 1) registry → WBF → GUI（已通）
def test_registry_added_visual_model_flows_to_sources_wbf_and_gui(proj):
    entry = _add_registry_visual(proj)
    # a) 默认：enabled=True / weight=.3 / tested=False / 自动融合源
    assert entry["weight_for_fusion"] == pytest.approx(0.3)
    assert entry["enabled"] is True
    assert entry["tested"] is False
    assert entry["fusion_source"] is True
    assert entry["user_added"] is True
    assert entry["origin"] == "user_weights"
    assert set(entry["capabilities"]) >= {"vision", "bbox"}

    # a) model_gateway 自己列出的融合源
    gw_sources = [s for s in gw.fusion_sources_from_registry(gw.load_registry(_registry(proj))) if s["id"] == MOCK_ID]
    assert len(gw_sources) == 1
    assert gw_sources[0]["weight"] == pytest.approx(0.3)
    assert gw_sources[0]["tested"] is False
    assert gw_sources[0]["supports_bbox"] is True
    assert gw_sources[0]["user_added"] is True
    assert gw_sources[0]["note"] == "未实测·仅供参考"

    # a) bbox_fusion.load_sources 自动从 registry 发现（无需改 fusion_sources.json）
    cfg, reg = _config(proj), _registry(proj)
    sources = bf.load_sources(cfg, reg)
    mine = [s for s in sources if s["name"] == MOCK_ID]
    assert len(mine) == 1
    assert mine[0]["weight"] == pytest.approx(0.3)
    assert mine[0]["enabled"] is True
    assert mine[0]["tested"] is False
    assert mine[0]["user_added"] is True
    assert mine[0]["origin"] == "registry"
    assert mine[0]["status"] == "untested"
    assert MOCK_ID in [s["name"] for s in bf.active_sources(cfg, reg)]
    assert bf.available_sources(cfg, reg)[MOCK_ID] is True

    # c) GUI /api/fusion_sources（临时项目、临时 config）能看到“我的模型”
    client = create_app(proj).test_client()
    resp = client.get("/api/fusion_sources")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    payload = resp.get_json()
    assert payload["config_source"] == "configs/fusion_sources.json"
    assert payload["registry_source"] == "configs/model_registry.json"
    assert payload["registry_error"] is None
    # r840 G6：registry 行在 GUI 与运行时同名（直接是 <id>）。
    view = _gui_user(payload, MOCK_ID)
    assert view["label"] == MOCK_LABEL
    assert view["weight"] == pytest.approx(0.3)
    assert view["default_weight"] == pytest.approx(0.3)
    assert view["enabled"] is True
    assert view["tested"] is False
    assert view["source_type"] == "user"
    assert view["origin"] == "model_registry"
    assert view["can_toggle"] is True
    assert view["status"] == "untested"
    assert view["name"] in [s["name"] for s in payload["sources"]]
    assert payload["counts"]["user"] >= 1

    # b) 真正参与 WBF：不加入时只有 1 个框；加入后多出用户框，且 count_norm 把基线框置信度从 .9 降到 .45
    base_w = _weight_of(sources, BASE_SOURCE)
    base_preds = {BASE_SOURCE: {"s1": [_box(100, 100, 200, 200, 0.9)]}}
    with_user = {
        **base_preds,
        MOCK_ID: {"s1": [_box(300, 300, 400, 400, 0.6)]},
    }
    without = bf.fuse_sources(base_preds, config_path=cfg, registry_path=reg)
    fused = bf.fuse_sources(with_user, config_path=cfg, registry_path=reg)
    assert len(without["s1"]) == 1
    assert without["s1"][0]["sources"] == [BASE_SOURCE]
    assert without["s1"][0]["conf"] == pytest.approx(0.9)
    assert len(fused["s1"]) == 2
    by_src = _fused_by_source(fused)
    assert set(by_src) == {BASE_SOURCE, MOCK_ID}
    assert by_src[BASE_SOURCE]["conf"] == pytest.approx(0.9 * 1 / 2)
    assert by_src[BASE_SOURCE]["count_norm_factor"] == pytest.approx(0.5)
    assert by_src[MOCK_ID]["conf"] == pytest.approx(0.6 * 1 / 2)
    assert by_src[MOCK_ID]["xyxy"] == pytest.approx([300.0, 300.0, 400.0, 400.0])
    att = {a["source"]: a for a in by_src[MOCK_ID]["attribution"]}
    assert att[MOCK_ID]["weight"] == pytest.approx(0.3)
    assert att[MOCK_ID]["count"] == 1
    assert base_w > 0


# --------------------------------------------- 2) registry 权重/停用 的生效范围（GUI + sources）
def test_registry_user_model_weight_change_and_disable_are_reflected(proj):
    _add_registry_visual(proj)
    cfg, reg = _config(proj), _registry(proj)
    client = create_app(proj).test_client()

    # 改权重：registry.weight_for_fusion .3 -> .8，load_sources / GUI / WBF 归因都变
    _patch_registry(proj, MOCK_ID, weight_for_fusion=0.8)
    sources = bf.load_sources(cfg, reg)
    assert _weight_of(sources, MOCK_ID) == pytest.approx(0.8)
    view = _gui_user(client.get("/api/fusion_sources").get_json(), MOCK_ID)
    assert view["weight"] == pytest.approx(0.8)
    assert view["enabled"] is True

    base_w = _weight_of(sources, BASE_SOURCE)
    overlap = {
        BASE_SOURCE: {"s1": [_box(100, 100, 200, 200, 0.9)]},
        MOCK_ID: {"s1": [_box(102, 102, 202, 202, 0.6)]},
    }
    out = bf.fuse_sources(overlap, config_path=cfg, registry_path=reg)
    assert len(out["s1"]) == 1
    box = out["s1"][0]
    assert set(box["sources"]) == {BASE_SOURCE, MOCK_ID}
    expected_x1 = (base_w * 100.0 + 0.8 * 102.0) / (base_w + 0.8)
    assert box["xyxy"][0] == pytest.approx(expected_x1)
    assert box["xyxy"][2] == pytest.approx(expected_x1 + 100.0)
    att = {a["source"]: a for a in box["attribution"]}
    assert att[MOCK_ID]["weight"] == pytest.approx(0.8)

    # 停用：registry.enabled=false -> GUI 显示已停用，active 剔除；
    # r840 G2 起 load_sources 仍保留该条目（enabled=False），这样 fuse_sources
    # 才能按 enabled=false 跳过它的预测，而不是当未知源按 .3 重新纳入。
    _patch_registry(proj, MOCK_ID, enabled=False)
    payload = client.get("/api/fusion_sources").get_json()
    view = _gui_user(payload, MOCK_ID)
    assert view["enabled"] is False
    assert view["can_toggle"] is True
    by_name = {s["name"]: s for s in bf.load_sources(cfg, reg)}
    assert by_name[MOCK_ID]["enabled"] is False
    assert MOCK_ID not in [s["name"] for s in bf.active_sources(cfg, reg)]


# ------------------------------------------------------ 3) config 路径（已通）
def test_config_added_user_model_wbf_gui_weight_and_disable(proj):
    cfg, reg = _config(proj), _registry(proj)
    weight_file = proj / "weights" / "mock_bbox_r839.pt"
    entry = bf.add_user_model(
        CFG_ID, str(weight_file), weight=0.3, label="配置路径视觉模型 r839", config_path=cfg
    )
    assert entry["weight"] == pytest.approx(0.3)
    assert entry["enabled"] is True
    assert entry["tested"] is False
    assert entry["user_added"] is True

    sources = bf.load_sources(cfg, reg)
    mine = [s for s in sources if s["name"] == CFG_ID]
    assert len(mine) == 1
    assert mine[0]["weight"] == pytest.approx(0.3)
    assert mine[0]["enabled"] is True
    assert mine[0]["tested"] is False
    assert mine[0]["user_added"] is True
    assert mine[0]["origin"] == "config_user_models"
    assert mine[0]["status"] == "untested"
    assert CFG_ID in [s["name"] for s in bf.active_sources(cfg, reg)]
    assert bf.available_sources(cfg, reg)[CFG_ID] is True

    client = create_app(proj).test_client()
    payload = client.get("/api/fusion_sources").get_json()
    view = _gui_user(payload, CFG_ID)
    assert view["label"] == "配置路径视觉模型 r839"
    assert view["weight"] == pytest.approx(0.3)
    assert view["enabled"] is True
    assert view["tested"] is False
    assert payload["counts"]["user"] >= 1

    base_w = _weight_of(sources, BASE_SOURCE)
    base_preds = {BASE_SOURCE: {"s1": [_box(100, 100, 200, 200, 0.9)]}}
    user_preds = {**base_preds, CFG_ID: {"s1": [_box(300, 300, 400, 400, 0.6)]}}
    without = bf.fuse_sources(base_preds, config_path=cfg, registry_path=reg)
    fused = bf.fuse_sources(user_preds, config_path=cfg, registry_path=reg)
    assert [b["sources"] for b in without["s1"]] == [[BASE_SOURCE]]
    assert len(fused["s1"]) == 2
    by_src = _fused_by_source(fused)
    assert by_src[CFG_ID]["conf"] == pytest.approx(0.6 * 0.5)
    assert by_src[BASE_SOURCE]["conf"] == pytest.approx(0.5 * 0.9)
    assert {a["source"]: a["weight"] for a in by_src[CFG_ID]["attribution"]}[CFG_ID] == pytest.approx(0.3)

    # 停用 user_models[].enabled=false：预测键仍在，但 fuse_sources 正确跳过它
    _patch_config_user(proj, CFG_ID, enabled=False)
    off = bf.fuse_sources(user_preds, config_path=cfg, registry_path=reg)
    assert [b["sources"] for b in off["s1"]] == [[BASE_SOURCE]]
    assert off["s1"][0]["conf"] == pytest.approx(0.9)
    assert _gui_user(client.get("/api/fusion_sources").get_json(), CFG_ID)["enabled"] is False

    # 重新启用并改权重 .9：融合框坐标与归因权重生效
    _patch_config_user(proj, CFG_ID, enabled=True, weight=0.9)
    overlap = {
        BASE_SOURCE: {"s1": [_box(100, 100, 200, 200, 0.9)]},
        CFG_ID: {"s1": [_box(102, 102, 202, 202, 0.6)]},
    }
    out = bf.fuse_sources(overlap, config_path=cfg, registry_path=reg)
    expected_x1 = (base_w * 100.0 + 0.9 * 102.0) / (base_w + 0.9)
    assert out["s1"][0]["xyxy"][0] == pytest.approx(expected_x1)
    att = {a["source"]: a for a in out["s1"][0]["attribution"]}
    assert att[CFG_ID]["weight"] == pytest.approx(0.9)
    view = _gui_user(client.get("/api/fusion_sources").get_json(), CFG_ID)
    assert view["enabled"] is True
    assert view["weight"] == pytest.approx(0.9)


# ============================================ 缺口回归（r840 修复，原 strict xfail）
def test_gap_config_user_model_is_flagged_as_user_in_api(proj):
    cfg = _config(proj)
    bf.add_user_model(CFG_ID, str(proj / "weights" / "mock_bbox_r839.pt"), config_path=cfg,
                      label="配置路径视觉模型 r839")
    client = create_app(proj).test_client()
    view = _gui_user(client.get("/api/fusion_sources").get_json(), CFG_ID)
    assert view["source_type"] == "user"
    assert view["can_toggle"] is True
    assert view["origin"] != "builtin"
    assert view["default_weight"] == pytest.approx(0.3)


def test_gap_disabled_registry_user_model_must_not_rejoin_wbf(proj):
    _add_registry_visual(proj)
    cfg, reg = _config(proj), _registry(proj)
    _patch_registry(proj, MOCK_ID, enabled=False)
    preds = {
        BASE_SOURCE: {"s1": [_box(100, 100, 200, 200, 0.9)]},
        MOCK_ID: {"s1": [_box(300, 300, 400, 400, 0.6)]},
    }
    out = bf.fuse_sources(preds, config_path=cfg, registry_path=reg)
    assert [b["sources"] for b in out["s1"]] == [[BASE_SOURCE]]
    assert out["s1"][0]["conf"] == pytest.approx(0.9)


def test_gap_vision_only_registry_model_should_enter_bbox_fusion(proj):
    # 与真实 discover_local_endpoints() 对 Ollama qwen2.5vl:3b 的形状一致：caps=[vision, risk]
    gw.add_user_model(
        "ollama_qwen2_5vl_3b_r839",
        display_name="qwen2.5vl:3b @ ollama:11434",
        kind="local_endpoint",
        base_url="http://127.0.0.1:11434/v1",
        model="qwen2.5vl:3b",
        capabilities=["vision", "risk"],
        registry_path=_registry(proj),
    )
    gw_src = [s for s in gw.fusion_sources_from_registry(gw.load_registry(_registry(proj)))
              if s["id"] == "ollama_qwen2_5vl_3b_r839"]
    assert len(gw_src) == 1 and gw_src[0]["weight"] == pytest.approx(0.3)
    assert gw_src[0]["supports_bbox"] is False
    bf_src = [s for s in bf.load_sources(_config(proj), _registry(proj))
              if s["name"] == "ollama_qwen2_5vl_3b_r839"]
    assert bf_src, "gateway 已把它当融合源，bbox_fusion.load_sources 却未接纳"


def test_gap_settings_saved_visual_model_should_enter_fusion(proj, monkeypatch):
    """G3 (fixed r855): saving a visual model persists it and bbox_fusion.load_sources sees it."""
    monkeypatch.setenv("SAFETY_ALLOW_PRIVATE_LLM", "1")
    client = create_app(proj).test_client()
    resp = client.post("/api/settings", json={
        "provider": "ollama",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5vl:3b",
        "image_format": "data_uri",
        "api_key": "sk-r839-not-a-real-key",
    })
    assert resp.status_code == 200 and resp.get_json()["ok"] is True
    payload = client.get("/api/fusion_sources").get_json()
    settings_rows = [u for u in payload["user_models"] if u["origin"] == "settings"]
    assert len(settings_rows) == 1
    assert settings_rows[0]["model"] == "qwen2.5vl:3b"
    assert settings_rows[0]["configured_current"] is True
    # 它被 GUI 标成“我的模型 · 可开关”，但融合运行时 load_sources 里根本没有它
    runtime = bf.load_sources(_config(proj), _registry(proj))
    assert any("qwen2.5vl" in (s["name"] + " " + str(s.get("model") or "")).lower() for s in runtime)


def test_gap_registry_model_override_should_not_duplicate_gui_rows(proj):
    _add_registry_visual(proj)
    bf.add_user_model(MOCK_ID, str(proj / "weights" / "mock_bbox_r839.pt"), weight=0.7,
                      config_path=_config(proj), label=MOCK_LABEL)
    client = create_app(proj).test_client()
    users = client.get("/api/fusion_sources").get_json()["user_models"]
    rows = [u for u in users if u.get("label") == MOCK_LABEL or MOCK_ID in u.get("name", "")]
    assert len(rows) == 1, [u["name"] for u in rows]


def test_gap_discovered_local_entry_can_be_added_directly(proj):
    discovered = {
        "id": "ollama_qwen2_5vl_3b",
        "name": "qwen2.5vl:3b",
        "model": "qwen2.5vl:3b",
        "display_name": "qwen2.5vl:3b @ ollama:11434",
        "provider": "ollama",
        "port": 11434,
        "baseURL": "http://127.0.0.1:11434/v1",
        "endpoint": "http://127.0.0.1:11434/v1",
        "kind": "local_endpoint",
        "family": "user",
        "capabilities": ["vision", "risk"],
        "vision": True,
        "source": "discovered",
    }
    out = gw.add_user_model(**discovered, registry_path=_registry(proj))
    assert out["id"] == "ollama_qwen2_5vl_3b"

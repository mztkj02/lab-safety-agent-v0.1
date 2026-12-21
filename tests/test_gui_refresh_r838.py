"""r838：GUI「识别准确率（参考）」/ 文案刷新到 Kimi 授权纳入融合后的最新数。

覆盖：
- /api/model_accuracy：Kimi 已授权（2026-12-21）纳入融合、pilot15 含 Kimi .8451、无 Kimi 旧锚点
  .7918/.7951、56 含 Kimi .4674、Kimi-only 56 .3157、52 图事后子集 .4794/.6076、r785 风险
  v3.1 12.9% / union 9.68% / union+zoom 6.45%（any-tile 与 gated 两种口径）、v3.1 吞吐 w8/w16；
  免责声明保留“仅供参考、非验收 / in-sample 探索性 / 56=AI 预标 GT 未经用户确认 / r785 回溯”。
- /api/fusion_sources：读真实 config 时展示 kimi_vlm（enabled/weight 1.0/AP50 .6497/已授权备注），
  exploratory_pilot15 透出包含 Kimi 的默认融合与无 Kimi 锚点 / LOO；缺 config 的静态兜底也对齐含 Kimi 默认；
  Kimi 设置不会重复计权（maps_to_builtin=kimi_vlm）。
- ui/index.html：Kimi 行文案从“仅历史参考/不用”改为“已授权，可进融合（Kimi Code）”，不再出现旧文案。
- 所有 key_reports 路径真实存在。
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

pytest.importorskip("flask")
from server import create_app  # noqa: E402

SECRET = "sk-r838-kimi-secret-never-shown"
LLM_ENV_KEYS = (
    "SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT",
)


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root


@pytest.fixture()
def proj_with_config(proj):
    shutil.copy(ROOT / "configs" / "fusion_sources.json", proj / "configs")
    # r864: 预测缓存（preds_path）缺失时，API/缓存来源不再算 available。
    # 这个 fixture 原本只拷 config；真实项目还应带上其引用的 preds 文件，
    # 否则 "config 默认 4 路可用" 的断言验证的是一个没有预测缓存的空壳。
    cfg = json.loads((ROOT / "configs" / "fusion_sources.json").read_text(encoding="utf-8"))
    for src in cfg.get("sources", []):
        rel = src.get("preds_path")
        if isinstance(rel, str) and rel.strip() and (ROOT / rel).is_file():
            dest = proj / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, dest)
    return proj


def _get(client, path):
    response = client.get(path)
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json(), response


def _row(data, row_id):
    for row in data["rows"]:
        if row["id"] == row_id:
            return row
    raise AssertionError(f"缺少准确率行：{row_id}")


def _kimi_settings_body():
    return {
        "provider": "kimicode",
        "base_url": "https://api.kimi.com/coding/v1",
        "model": "k3.1-pro",
        "api_key": SECRET,
        "image_format": "data_uri",
        "override_env": True,
    }


# ---------------------------------------------------------------- /api/model_accuracy


def test_accuracy_refresh_has_latest_numbers_and_boundaries(proj):
    client = create_app(proj).test_client()
    data, response = _get(client, "/api/model_accuracy")

    assert response.headers.get("Cache-Control") == "no-store"
    assert data["ok"] is True and data["refresh"] == "r892"
    assert data["exploratory"] is True and data["independent_acceptance"] is False
    assert data["badge"] == "仅供参考 · 非验收"
    assert data["kimi_authorized"] is True
    policy = data["kimi_policy"]
    assert policy["authorized"] is True and policy["historical_only"] is False
    assert policy["authorized_at"] == "2026-12-21"
    assert "Kimi Code" in policy["source"] and "kimi_vlm" in policy["summary"]
    assert "授权" in policy["summary"] and "验收" in policy["boundary"]

    # 免责声明四要素：仅供参考/非验收；pilot15 in-sample 探索性；56=AI 预标 GT 未确认；r785 回溯。
    disclaimer = data["disclaimer"]
    for phrase in (
        "仅供参考", "非验收", "pilot15", "in-sample", "探索性",
        "56 张", "AI 预标 GT", "未经用户确认", "r785", "回溯",
        "不能横向比较", "用户自加模型未实测",
    ):
        assert phrase in disclaimer, f"免责声明缺少：{phrase}"

    assert [g["id"] for g in data["groups"]] == ["bbox", "confirmed56", "single_model", "risk", "throughput"]
    assert len(data["rows"]) == 43
    for row in data["rows"]:
        assert row["exploratory"] is True and row["acceptance"] == "参考 · 非验收"
        assert "参考" in row["note"] and ("非验收" in row["note"] or "非独立验收" in row["note"]), row["id"]

    blob = json.dumps(data, ensure_ascii=False)
    for value in (
        # pilot15：含 Kimi 当前 config 默认 .8451（TP 63/71）；无 Kimi 旧锚点 .7918/.7951
        "84.51%（TP 63 / 71）", "79.18% / 79.51%",
        # 56 张：无 Kimi 同预算重搜 .4290（旧最佳 .4169 仍作对照）；含 Kimi 最新搜索 .4674
        # （TP 255/439）；Kimi-only .3157；52 图事后子集 v3 .4794 / 融合 .6076
        "42.90%（TP 266 / 439）", "46.74%（TP 255 / 439）",
        "31.57%（TP 218 / 439）", "47.94% / 60.76%",
        # r785：v3.1 12.9%；union 9.68%；union+zoom 6.45%
        "12.9%（4 / 31）", "9.68%（3 / 31）", "6.45%（2 / 31）",
        # 吞吐（r892 统一主口径）：w8/w16 60/60·59/60 0.980；w24 90/90 1.000；w32 60/60 1.041
        "60/60 · 0.980 FPS（in_stream）", "59/60 · 0.980 FPS（in_stream）",
        "90/90 · 1.000 FPS（in_stream；含尾 0.817）", "60/60 · 1.041 FPS（in_stream；含尾 0.875）",
        # r892：GT v2 852 框 .3984；统一 prompt 单模型；glm 当前模型；glm 风险 38.7%/80%
        "0.3984（TP 446 / 852）", "0.4044（TP 220 / 439，845 框）", "0.3049（TP 179 / 439）",
        "0.1628（TP 102 / 439）", "0.2360（TP 132 / 439，780 框）", "0.0000（TP 0 / 439，44 框）",
        "漏报 38.7%（12/31）· 阴性自动 FP 80.0%（32/40）",
        "旧 .4852 → GT v2 0.3032（−9.52pp，不应启用）",
    ):
        assert value in blob, f"准确率表缺少最新数字：{value}"

    # 旧“仅 Kimi 参考”口径不得残留。
    for stale in ("仅历史参考", "不默认使用", "不推荐上线", "含 Kimi · 仅参考", "不含 Kimi"):
        assert stale not in blob, f"accuracy 仍含旧文案：{stale}"

    # r817 无 Kimi 旧最佳 .4169 保留为对照；同预算无 Kimi 重搜 .4290 为最新对照。
    nokimi = _row(data, "nokimi-best-confirmed56")
    assert "42.90%" in nokimi["value"] and "41.69%" in nokimi["note"]
    kimi56 = _row(data, "kimi-fusion-confirmed56")
    assert "同预算无 Kimi 重搜 .4290" in kimi56["note"]
    assert "+4.17pp" in kimi56["note"] and "p=0.997" in kimi56["note"]


def test_accuracy_union_zoom_variants_are_distinct_and_traceable(proj):
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/model_accuracy")

    union = _row(data, "union-v31-v32-risk-r785")
    assert "9.68%" in union["value"] and "FP 13/40" in union["note"]
    assert "auto10 / 人审32 / 无候选29" in union["note"] and "90.3%" in union["note"]

    anytile = _row(data, "union-zoom-anytile-risk-r785")
    assert "6.45%" in anytile["value"] and "FP 15/40" in anytile["note"]
    assert "auto10 / 人审34 / 无候选27" in anytile["note"]
    assert "29/31=93.5%" in anytile["note"] and "auto 10/10" in anytile["note"]
    assert "639" in anytile["note"] and "r833" in anytile["method"]

    gated = _row(data, "union-zoom-gated-risk-r785")
    assert "6.45%" in gated["value"] and "FP 13/40" in gated["note"]
    assert "r839" in gated["method"] and "r840" in gated["note"]
    assert "auto10 / 人审32 / 无候选29" in gated["note"]

    w8 = _row(data, "v31-throughput-w8")
    assert "60/60" in w8["value"] and "0.980 FPS" in w8["value"]
    assert "1.023" in w8["note"], "旧 mid5 窗口 1.023 应保留为对照"
    w16 = _row(data, "v31-throughput-w16")
    assert "59/60" in w16["value"] and "0.980 FPS" in w16["value"] and "length" in w16["note"]
    w24 = _row(data, "v31-throughput-w24")
    assert "90/90" in w24["value"] and "1.000" in w24["value"] and "0.817" in w24["value"]
    w32 = _row(data, "v31-throughput-w32")
    assert "1.041" in w32["value"] and "0.875" in w32["value"]


def test_accuracy_key_reports_all_exist(proj):
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/model_accuracy")
    assert len(data["key_reports"]) >= 10
    for report in data["key_reports"]:
        assert (ROOT / report["path"]).is_file(), f"关键报告路径不存在：{report['path']}"
    paths = " ".join(r["path"] for r in data["key_reports"])
    for needle in ("fusion_kimi_r836.md", "best_recipe_r837.json", "report_r833.md",
                   "REPORT_r840.md", "throughput_v31_e2e_r831.md", "openvocab_rows.json"):
        assert needle in paths, f"key_reports 缺少：{needle}"
    # 只读端点。
    assert client.post("/api/model_accuracy", json={"rows": []}).status_code == 405


# ---------------------------------------------------------------- /api/fusion_sources


def test_fusion_sources_real_config_shows_kimi_in_default_fusion(proj_with_config):
    client = create_app(proj_with_config).test_client()
    data, _ = _get(client, "/api/fusion_sources")

    assert data["config_source"] == "configs/fusion_sources.json"
    assert data["config_present"] is True and data["config_error"] is None
    assert data["kimi_in_default_fusion"] is True

    by_name = {s["name"]: s for s in data["builtin_sources"]}
    assert "kimi_vlm" in by_name and "vlm_v3" in by_name
    kimi = by_name["kimi_vlm"]
    assert kimi["enabled"] is True and kimi["weight"] == pytest.approx(1.0)
    assert kimi["tested"] is True and kimi["tested_on_pilot15_ap50"] == pytest.approx(0.6497)
    assert kimi["status"] == "available" and kimi["status_label"] == "可用"
    assert kimi["family"] == "kimi" and kimi["family_label"] == "Kimi 视觉标框（Kimi Code）"
    assert "2026-12-21" in kimi["notes"] and "授权" in kimi["notes"]
    assert "本机路径" not in json.dumps(kimi, ensure_ascii=False) or "D:/" not in kimi["notes"]

    enabled = {s["name"] for s in data["builtin_sources"] if s["enabled"]}
    assert enabled == {"deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm"}
    assert data["defaults"]["iou_thr"] == pytest.approx(0.46)
    assert data["defaults"]["conf_type"] == "max"
    assert data["defaults"]["count_norm"] is True
    enabled_weight = sum(s["weight"] for s in data["builtin_sources"] if s["enabled"])
    assert enabled_weight == pytest.approx(4.1)

    exp = data["exploratory_pilot15"]
    assert exp["config_default_ap50"] == pytest.approx(0.8451)
    assert exp["search_best_ap50"] == pytest.approx(0.8451)
    assert exp["config_default_tp"] == 63 and exp["config_default_gt"] == 71
    assert exp["config_default_preds"] == 252
    assert exp["includes_kimi"] is True and exp["kimi_authorized"] is True
    assert exp["recipe_sources"] == ["deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm"]
    assert exp["no_kimi_config_default_ap50"] == pytest.approx(0.7918)
    assert exp["no_kimi_search_best_ap50"] == pytest.approx(0.7951)
    assert exp["kimi_loo_ap50"] == pytest.approx(0.7224)
    assert exp["kimi_loo_delta_ap50"] == pytest.approx(0.1227)
    assert exp["gain_vs_no_kimi_config_default"] == pytest.approx(0.0533)
    assert "独立验收" in exp["protocol"] and "探索" in exp["protocol"]
    # config 的 note/description 仍是 r836 时点（“未做 56 含 Kimi 融合”），API 用补注指到 r837 最新数。
    assert "未做 56 含 Kimi" in exp["note"]
    assert ".4674" in exp["update_r838"] and "r837" in exp["update_r838"]
    assert "Kimi Code 已获授权纳入融合" in data["disclaimer"]


def test_fusion_sources_fallback_aligns_with_kimi_default(proj):
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/fusion_sources")
    assert data["config_source"] == "static-fallback"
    by_name = {s["name"]: s for s in data["builtin_sources"]}
    assert set(by_name) == {
        "deepseek_vlm", "coco_yolo_ens", "grounding_dino", "owlv2",
        "yolo_world", "ctg2_yolo11s", "vlm_v3", "kimi_vlm",
    }
    assert {s["name"] for s in data["builtin_sources"] if s["enabled"]} == {
        "deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm",
    }
    kimi = by_name["kimi_vlm"]
    assert kimi["enabled"] is True and kimi["weight"] == pytest.approx(1.0)
    assert "授权" in kimi["notes"] and "2026-12-21" in kimi["notes"]
    assert kimi["family_label"] == "Kimi 视觉标框（Kimi Code）"
    # 兜底里不再把已排除的 CTG2.0 标成“在训/未实测”。
    assert by_name["ctg2_yolo11s"]["status"] == "excluded"
    assert data["kimi_in_default_fusion"] is False  # 兜底无 exploratory_pilot15 数字


def test_kimi_settings_model_maps_to_builtin_and_never_leaks_key(proj):
    client = create_app(proj).test_client()
    response = client.post("/api/settings", json=_kimi_settings_body())
    assert response.status_code == 200, response.get_data(as_text=True)

    raw_response = client.get("/api/fusion_sources")
    raw = raw_response.get_data(as_text=True)
    assert SECRET not in raw and "********" not in raw
    data = raw_response.get_json()

    users = data["user_models"]
    assert len(users) == 1
    user = users[0]
    assert user["origin"] == "settings" and user["source_type"] == "user"
    assert user["model"] == "k3.1-pro" and user["provider"] == "kimicode"
    assert user["tested"] is False and user["status"] == "untested"
    assert user["maps_to_builtin"] == "kimi_vlm"
    assert "同源" in user["notes"] and "避免重复计权" in user["notes"]
    assert "kimi_vlm" in user["notes"] and "Kimi" in user["notes"]
    assert data["counts"]["builtin"] == 8 and data["counts"]["user"] == 1
    # r855 G3：与内置 kimi_vlm 同源 → 默认停用，避免重复计权；启用数仍为 4。
    assert data["counts"]["total"] == 9 and data["counts"]["enabled"] == 4


def test_ui_copy_and_wiring_refreshed_for_kimi_authorization():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")

    for phrase in (
        "含 Kimi · 已授权", "Kimi Code 已授权纳入多路融合",
        "Kimi Code 已于 2026-12-21 获授权纳入多路融合",
        "含 Kimi（已授权纳入）", "无 Kimi 旧锚点", "LOO 去 Kimi",
        "pilot15 为 in-sample 选权重", "AI 预标 GT 未经用户确认", "r785 为回溯诊断",
        "kimi_policy", "kimi_policy.authorized", "acc-kimi-note",
        "exp.no_kimi_config_default_ap50", "exp.kimi_loo_delta_ap50",
        "configs/model_registry.json", "weight_for_fusion", "同名时以 config 为准、只显示一行",
        "fusion-src",
    ):
        assert phrase in html, f"GUI 缺少刷新后的文案/接线：{phrase}"

    for stale in (
        "含 Kimi · 仅参考", "含 Kimi 的结果仅作历史参考，不默认使用",
        "不默认使用", "仅历史参考", "不含 Kimi）",
    ):
        assert stale not in html, f"GUI 仍残留旧 Kimi 文案：{stale}"

    # 表格是数据驱动：含 Kimi 标签由 includes_kimi 渲染，数字/备注来自 API。
    assert "if (r.includes_kimi) tags.push" in html
    assert "data.rows" in html and "data.columns" in html


# ---------------------------------------------------------------- G6：registry 与 config 同名覆盖去重


def _write_registry_visual_user(proj):
    registry = {
        "schema_version": 1,
        "models": [{
            "id": "mock_vision_r839",
            "display_name": "Mock 视觉模型 r839",
            "kind": "local_weights",
            "user_added": True,
            "source": "user",
            "origin": "user_weights",
            "enabled": True,
            "weight_for_fusion": 0.3,
            "weights_paths": [],
            "capabilities": ["vision", "bbox"],
            "tested_accuracy_ref": {"tested": False},
            "notes": "用户自加；未实测",
        }],
    }
    (proj / "configs" / "model_registry.json").write_text(
        json.dumps(registry, ensure_ascii=False), encoding="utf-8")


def test_registry_user_model_uses_runtime_name_and_is_user(proj_with_config):
    _write_registry_visual_user(proj_with_config)
    client = create_app(proj_with_config).test_client()
    data, _ = _get(client, "/api/fusion_sources")

    users = data["user_models"]
    assert len(users) == 1
    view = users[0]
    # G6：API 名与运行时源名一致（<id>，不再 user_registry:<id>）。
    assert view["name"] == "mock_vision_r839"
    assert view["origin"] == "model_registry"
    assert view["source_type"] == "user" and view["can_toggle"] is True
    assert view["weight"] == pytest.approx(0.3) and view["default_weight"] == pytest.approx(0.3)
    assert view["status"] == "untested" and view["label"] == "Mock 视觉模型 r839"
    assert "user_registry:" not in json.dumps(data, ensure_ascii=False)
    # 同名用户模型只在合并后的 sources 中出现一次（不再出现 user_registry:... 影子行）。
    assert [s["name"] for s in data["sources"]].count("mock_vision_r839") == 1
    assert data["counts"]["user"] == 1 and data["counts"]["total"] == 9


def test_config_same_name_override_dedups_registry_row_and_keeps_user_flags(proj_with_config):
    _write_registry_visual_user(proj_with_config)
    cfg_path = proj_with_config / "configs" / "fusion_sources.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg.setdefault("user_models", []).append({
        "name": "mock_vision_r839",
        "label": "Mock 视觉模型 r839（config 覆盖）",
        "family": "user", "kind": "local_weights",
        "weight": 0.7, "enabled": True, "tested": False,
        # 刻意不给 source_type，验证 user_added=true 的 API 层兜底（G4）。
        "user_added": True, "weights_paths": [],
        "notes": "用户自加；未实测",
    })
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    client = create_app(proj_with_config).test_client()
    data, _ = _get(client, "/api/fusion_sources")

    rows = [u for u in data["user_models"]
            if u.get("name") == "mock_vision_r839" or "mock_vision_r839" in (u.get("name") or "")]
    assert len(rows) == 1, [u["name"] for u in rows]
    view = rows[0]
    assert view["name"] == "mock_vision_r839"
    assert view["label"] == "Mock 视觉模型 r839（config 覆盖）"
    assert view["weight"] == pytest.approx(0.7)
    assert view["source_type"] == "user" and view["can_toggle"] is True
    assert view["default_weight"] == pytest.approx(0.3)
    assert view["origin"] != "builtin"
    # config 优先（运行时同一规则），registry 行被同名覆盖而不是再显示一行。
    assert data["counts"]["user"] == 1 and data["counts"]["total"] == 9
    assert [s["name"] for s in data["sources"]].count("mock_vision_r839") == 1

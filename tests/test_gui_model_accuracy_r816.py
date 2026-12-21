"""r816 起：GUI「识别准确率（参考）」+「本地多路融合 / 我的模型」（r838 已刷新到 Kimi 授权后的最新数）。

覆盖：
- GET /api/model_accuracy：口径/免责声明/关键数字（含 Kimi 默认融合 .8451、56 含 Kimi .4674、
  union+zoom 6.45%、v3.1 吞吐）、Kimi 已授权纳入融合、只读 no-store、报告路径存在；
- GET /api/fusion_sources：静态兜底、configs/fusion_sources.json 读取与损坏回退、
  configs/model_registry.json 用户自加模型、模型设置自动登记「我的模型」（权重 0.3 / 未实测 / 可开关）；
- 不泄露 API Key / 本机绝对路径；不把「我的模型」写成已实测；
- ui/index.html 的弹窗骨架、入口按钮、文案与前端接线（不新增侧栏 tab）。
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

SECRET = "sk-r816-super-secret-value-never-shown"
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


def _get(client, path):
    response = client.get(path)
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json(), response


def _user_settings_body(model="deepseek/deepseek-v4.1-flash", provider="commandcode",
                        base_url="https://api.commandcode.ai/provider/v1"):
    return {
        "provider": provider,
        "base_url": base_url,
        "model": model,
        "api_key": SECRET,
        "image_format": "data_uri",
        "override_env": True,
    }


def _row(data, row_id):
    for row in data["rows"]:
        if row["id"] == row_id:
            return row
    raise AssertionError(f"缺少准确率行：{row_id}")


# ---------------------------------------------------------------- /api/model_accuracy


def test_model_accuracy_contract_and_disclaimer(proj):
    client = create_app(proj).test_client()
    data, response = _get(client, "/api/model_accuracy")

    assert data["ok"] is True
    assert data["exploratory"] is True
    assert data["independent_acceptance"] is False
    assert data["title"] == "识别准确率（参考）"
    assert data["badge"] == "仅供参考 · 非验收"
    assert data["columns"] == ["模型/方法", "测试集", "指标", "数字", "备注"]
    assert response.headers.get("Cache-Control") == "no-store"
    assert data["generated_at"] and data["snapshot_at"]

    # 必须明确写出：仅供参考、非验收；测试集/口径不同；用户自加模型未实测。
    disclaimer = data["disclaimer"]
    for phrase in ("仅供参考", "非验收", "测试集/口径不同", "用户自加模型未实测", "不能横向比较"):
        assert phrase in disclaimer, f"免责声明缺少：{phrase}"
    assert data["badge"] == "仅供参考 · 非验收"

    # 分组：pilot15 探索性 / 56 张 AI GT / r785 风险盲评，不能混为一谈。
    groups = {group["id"]: group for group in data["groups"]}
    assert list(groups) == ["bbox", "confirmed56", "single_model", "risk", "throughput"]
    assert "pilot15" in groups["bbox"]["title"]
    assert "56" in groups["confirmed56"]["title"] and "AI 预标 GT" in groups["confirmed56"]["title"]
    assert "r785" in groups["risk"]["title"]
    assert "吞吐" in groups["throughput"]["title"] and "非准确率" in groups["throughput"]["title"]

    # 每一行都要带边界：探索性 + 非验收；“参考”口径不能写成验收结论。
    assert len(data["rows"]) >= 12
    for row in data["rows"]:
        assert row["id"] and row["method"] and row["value"]
        assert row["exploratory"] is True
        assert row["acceptance"] == "参考 · 非验收"
        assert "参考" in row["note"] and ("非验收" in row["note"] or "非独立验收" in row["note"]), row["id"]
        assert row["group"] in groups


def test_model_accuracy_required_numbers_all_present(proj):
    client = create_app(proj).test_client()
    data, response = _get(client, "/api/model_accuracy")
    blob = json.dumps(data, ensure_ascii=False)

    expected = (
        # DeepSeek V4.1 Flash bbox pilot15：容器 69.2 / 热源 95.7 / mAP 82.4
        "69.2%", "95.7%", "82.4%",
        # Kimi K3.1 单源（已授权纳入融合）
        "64.97%",
        # 自训 YOLO11n、COCO YOLO 集成、YOLO-World、GDINO-tiny
        "21.99%", "56.65%", "53.4%", "53.34%",
        # DeepSeek+YOLO 两个口径；含 Kimi 默认融合 .8451；无 Kimi 旧锚点 .7918/.7951
        "72.29% / 72.47%", "84.51%", "79.18% / 79.51%",
        # 56 张：v3 / +YOLO / Kimi 单源 / 无 Kimi 同预算重搜 / 含 Kimi 最新搜索 / 52 图事后子集
        "33.66%", "36.73%", "31.57%", "42.90%", "46.74%", "47.94% / 60.76%",
        # 风险 v2 漏报 38.7%；v3 回溯 16.1%；v3.1 12.9%；union 9.68%；union+zoom 6.45%
        "38.7%（12 / 31）", "16.1%（5 / 31）", "12.9%（4 / 31）",
        "9.68%（3 / 31）", "6.45%（2 / 31）",
        # v3.1 真实协议 paced @1FPS：r833 统一主口径 in_stream（w8/w16 0.980；w24 1.000；w32 1.041）
        "60/60 · 0.980 FPS（in_stream）", "59/60 · 0.980 FPS（in_stream）",
        "90/90 · 1.000 FPS（in_stream；含尾 0.817）", "60/60 · 1.041 FPS（in_stream；含尾 0.875）",
        # r892：GT v2 852 框 .3984 / 旧尺作废；统一 prompt 单模型；glm 当前模型 0.0000
        "0.3984（TP 446 / 852）", "旧 .4852 → GT v2 0.3032（−9.52pp，不应启用）",
        "0.4044（TP 220 / 439，845 框）", "0.3049（TP 179 / 439）",
        "0.1628（TP 102 / 439）", "0.2360（TP 132 / 439，780 框）",
        "0.0000（TP 0 / 439，44 框）",
        # GLM-4V-Flash 风险：漏报 38.7% / 阴性自动 FP 80%
        "漏报 38.7%（12/31）· 阴性自动 FP 80.0%（32/40）",
    )
    for value in expected:
        assert value in blob, f"识别准确率表缺少数字：{value}"

    deepseek = _row(data, "vlm-deepseek-pilot15")
    assert "pilot15" in deepseek["test_set"] and deepseek["exploratory"] is True
    assert "探索性" in deepseek["note"] and "非验收" in deepseek["note"]

    gdino = _row(data, "gdino-tiny-pilot15")
    assert "GroundingDINO" in gdino["method"] and gdino["value"] == "53.34%"

    fusion = _row(data, "deepseek-yolo-fusion-pilot15")
    assert "72.29%" in fusion["value"] and "72.47%" in fusion["value"]
    assert "vlm_ens" in fusion["note"] and "vlm_v3" in fusion["note"]

    yolo11 = _row(data, "yolo11n-pilot15")
    assert "自训" in yolo11["method"] and yolo11["value"] == "21.99%"

    v3_56 = _row(data, "vlm-v3-confirmed56")
    assert v3_56["value"] == "33.66%"
    assert "AI GT" in v3_56["test_set"] and "未经用户确认" in v3_56["test_set"]
    v3y_56 = _row(data, "vlm-v3-yolo-confirmed56")
    assert v3y_56["value"] == "36.73%"

    kimi_fusion = _row(data, "deepseek-kimi-wbf-pilot15")
    assert "84.51%" in kimi_fusion["value"] and "TP 63 / 71" in kimi_fusion["value"]
    assert kimi_fusion["includes_kimi"] is True
    kimi56 = _row(data, "kimi-fusion-confirmed56")
    assert "46.74%" in kimi56["value"] and "TP 255 / 439" in kimi56["value"]
    assert kimi56["includes_kimi"] is True
    zoom = _row(data, "union-zoom-anytile-risk-r785")
    assert "6.45%" in zoom["value"] and "639" in zoom["note"]


def test_model_accuracy_kimi_is_authorized_and_tagged(proj):
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/model_accuracy")
    assert data["kimi_authorized"] is True
    policy = data["kimi_policy"]
    assert policy["authorized"] is True and policy["historical_only"] is False
    assert "2026-12-21" in policy["authorized_at"]
    assert "Kimi Code" in policy["summary"] and "kimi_vlm" in policy["summary"]

    kimi_rows = [row for row in data["rows"] if row.get("includes_kimi")]
    assert {row["id"] for row in kimi_rows} == {
        "vlm-kimi-pilot15", "deepseek-kimi-wbf-pilot15",
        "kimi-only-confirmed56", "kimi-fusion-confirmed56",
        "gtv2-best-confirmed56", "gtv2-kimi-only-confirmed56", "single-kimi-unified56",
    }
    assert all(row.get("kimi_authorized") is True for row in kimi_rows)

    kimi = _row(data, "vlm-kimi-pilot15")
    assert kimi["value"] == "64.97%"
    assert "已授权" in kimi["note"] and "历史参考" not in kimi["note"] and "不默认使用" not in kimi["note"]
    combined = _row(data, "deepseek-kimi-wbf-pilot15")
    assert "Kimi 已授权纳入" in combined["note"] and "不推荐上线" not in combined["note"]
    # 不再写“仅历史参考 / 不默认使用 / 不推荐上线”。
    blob = json.dumps(data, ensure_ascii=False)
    for stale in ("仅历史参考", "不默认使用", "不推荐上线"):
        assert stale not in blob, f"准确率表仍含旧文案：{stale}"
    # 含 Kimi 的行都要在表格里显式打“已授权”标签（前端用 includes_kimi 渲染）。
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert "含 Kimi · 已授权" in html
    assert "含 Kimi · 仅参考" not in html
    assert "Kimi Code 已授权纳入多路融合" in html


def test_model_accuracy_key_reports_exist(proj):
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/model_accuracy")
    assert len(data["key_reports"]) >= 5
    for report in data["key_reports"]:
        assert report["title"] and report["path"]
        assert (ROOT / report["path"]).is_file(), f"关键报告路径不存在：{report['path']}"
    blob = json.dumps(data, ensure_ascii=False)
    assert "openvocab_rows.json" in blob


def test_model_accuracy_is_stable_and_read_only(proj):
    client = create_app(proj).test_client()
    first, _ = _get(client, "/api/model_accuracy")
    second, response = _get(client, "/api/model_accuracy")
    assert first["rows"] == second["rows"]
    assert first["snapshot_at"] == second["snapshot_at"]
    assert first["disclaimer"] == second["disclaimer"]
    # 只读端点：POST 不应修改数据。
    assert client.post("/api/model_accuracy", json={"rows": []}).status_code == 405
    third, _ = _get(client, "/api/model_accuracy")
    assert third["rows"] == first["rows"]


# ---------------------------------------------------------------- /api/fusion_sources：静态兜底


def test_fusion_sources_falls_back_when_config_absent(proj):
    client = create_app(proj).test_client()
    data, response = _get(client, "/api/fusion_sources")
    assert response.headers.get("Cache-Control") == "no-store"
    assert data["ok"] is True
    assert data["config_source"] == "static-fallback"
    assert data["config_present"] is False
    assert data["registry_present"] is False
    assert data["config_error"] is None
    assert data["exploratory"] is True
    assert data["independent_acceptance"] is False
    assert data["weights_editable"] is False
    assert data["method"] == "wbf"
    assert data["user_model_weight"] == 0.3
    assert data["exploratory_pilot15"] is None
    assert data["generated_at"]
    for phrase in ("未独立验收", "我的模型", "未实测", "不代表已实测或验收通过", "保存视觉模型后"):
        assert phrase in data["disclaimer"]

    builtin = data["builtin_sources"]
    assert [s["name"] for s in builtin] == [
        "deepseek_vlm", "coco_yolo_ens", "grounding_dino", "owlv2",
        "yolo_world", "ctg2_yolo11s", "vlm_v3", "kimi_vlm",
    ]
    labels = {s["name"]: s["label"] for s in builtin}
    assert labels["deepseek_vlm"] == "DeepSeek VLM"
    assert "COCO YOLO" in labels["coco_yolo_ens"]
    assert labels["yolo_world"] == "YOLO-World v2 large"
    assert labels["grounding_dino"] == "GroundingDINO"
    assert labels["owlv2"] == "OWLv2"
    assert labels["ctg2_yolo11s"] == "CTG2.0 微调"
    assert labels["vlm_v3"] == "DeepSeek VLM v3 单路"
    assert "Kimi Code" in labels["kimi_vlm"]
    assert data["user_models"] == []
    assert data["sources"] == builtin
    assert data["counts"] == {"total": 8, "builtin": 8, "user": 0, "enabled": 4}
    assert data["config_source"] == "static-fallback"
    # 兜底也与 Kimi 授权后的 config 默认一致：4 路启用含 kimi_vlm，权重合计 4.1。
    by_name = {s["name"]: s for s in builtin}
    assert {s["name"] for s in builtin if s["enabled"]} == {
        "deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm",
    }
    assert sum(s["weight"] for s in builtin if s["enabled"]) == pytest.approx(4.1)
    assert by_name["kimi_vlm"]["weight"] == pytest.approx(1.0)
    assert by_name["kimi_vlm"]["status"] == "available"
    assert by_name["kimi_vlm"]["family_label"] == "Kimi 视觉标框（Kimi Code）"
    assert "2026-12-21" in by_name["kimi_vlm"]["notes"] and "授权" in by_name["kimi_vlm"]["notes"]


def test_fusion_sources_builtin_status_weight_and_measured_refs(proj):
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/fusion_sources")
    by_name = {s["name"]: s for s in data["builtin_sources"]}

    for name, source in by_name.items():
        assert source["source_type"] == "builtin"
        assert source["can_toggle"] is False
        assert isinstance(source["enabled"], bool)
        assert isinstance(source["weight"], float) and source["weight"] >= 0
        assert source["status"] in {"available", "missing_weights", "untested", "training", "excluded"}
        assert source["status_label"] in {"可用", "权重缺失", "未实测", "在训", "已排除"}
        assert source["family_label"]
        assert "仅供参考" in source["notes"] or "未验收" in source["notes"] or "探索性" in source["notes"]

    # 实测参考：pilot15 容器 AP50（探索性，非验收）。
    expected_ap50 = {
        "deepseek_vlm": 0.6923, "coco_yolo_ens": 0.5665, "yolo_world": 0.534,
        "grounding_dino": 0.5334, "owlv2": 0.4761,
        "vlm_v3": 0.648, "kimi_vlm": 0.6497,
    }
    for name, ap50 in expected_ap50.items():
        assert by_name[name]["tested"] is True
        assert by_name[name]["tested_on_pilot15_ap50"] == pytest.approx(ap50)
        assert by_name[name]["status"] == "available"
        assert by_name[name]["status_label"] == "可用"
        assert by_name[name]["pilot15_exploratory"] is True

    # CTG2.0 已排除：AP50 仅 15.31%，默认停用，不能标“可用”。
    ctg2 = by_name["ctg2_yolo11s"]
    assert ctg2["tested"] is True
    assert ctg2["tested_on_pilot15_ap50"] == pytest.approx(0.1531)
    assert ctg2["status"] == "excluded" and ctg2["status_label"] == "已排除"
    assert ctg2["enabled"] is False

    # 权重：默认启用 4 路（含 Kimi）合计 4.1；停用源仍展示权重。
    assert by_name["deepseek_vlm"]["weight"] == pytest.approx(1.5)
    assert by_name["owlv2"]["enabled"] is True and by_name["owlv2"]["weight"] == pytest.approx(1.0)
    assert by_name["grounding_dino"]["enabled"] is False
    assert by_name["vlm_v3"]["enabled"] is True and by_name["vlm_v3"]["weight"] == pytest.approx(0.6)
    assert data["counts"]["enabled"] == 4


# ---------------------------------------------------------------- /api/fusion_sources：我的模型


def test_fusion_sources_auto_registers_settings_model_as_untested_user_model(proj):
    client = create_app(proj).test_client()
    response = client.post("/api/settings", json=_user_settings_body())
    assert response.status_code == 200, response.get_data(as_text=True)

    data, raw_response = _get(client, "/api/fusion_sources")
    raw = raw_response.get_data(as_text=True)
    assert SECRET not in raw and "********" not in raw

    users = data["user_models"]
    assert len(users) == 1
    user = users[0]
    assert user["source_type"] == "user" and user["origin"] == "settings"
    assert user["label"] == "我的视觉模型 · deepseek/deepseek-v4.1-flash"
    assert user["model"] == "deepseek/deepseek-v4.1-flash"
    assert user["provider"] == "commandcode"
    assert user["weight"] == pytest.approx(0.3)
    assert user["default_weight"] == pytest.approx(0.3)
    assert user["tested"] is False
    assert user["tested_on_pilot15_ap50"] is None
    assert user["status"] == "untested" and user["status_label"] == "未实测"
    # r855 G3：与内置 deepseek_vlm 同源 → 默认停用，避免重复计权（由内置源承载）。
    assert user["enabled"] is False
    assert user["can_toggle"] is True
    assert user["configured_current"] is True
    # 与内置 DeepSeek 同源时提示只启用一路，避免重复计权。
    assert user["maps_to_builtin"] == "deepseek_vlm"
    assert "同源" in user["notes"] and "避免重复计权" in user["notes"]
    assert "未实测" in user["notes"]

    # 用户模型必须同时出现在合并后的 sources，并计入 counts。
    assert data["sources"][-1]["name"] == user["name"]
    assert data["counts"]["user"] == 1 and data["counts"]["builtin"] == 8
    assert data["counts"]["total"] == 9
    assert data["counts"]["enabled"] == 4


def test_fusion_sources_settings_model_does_not_duplicate_existing_user_entry(proj):
    config = {
        "schema_version": 1,
        "defaults": {"method": "wbf", "user_model_weight": 0.3, "iou_thr": 0.5},
        "sources": [],
        "user_models": [{
            "name": "user_model:commandcode:deepseek/deepseek-v4.1-flash",
            "label": "我的 DeepSeek", "family": "user", "kind": "user",
            "weight": 0.3, "enabled": True, "tested": False,
            "tested_on_pilot15_ap50": None,
            "notes": "用户自加；未实测",
        }],
    }
    (proj / "configs" / "fusion_sources.json").write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8")
    client = create_app(proj).test_client()
    assert client.post("/api/settings", json=_user_settings_body()).status_code == 200

    data, _ = _get(client, "/api/fusion_sources")
    users = data["user_models"]
    assert len(users) == 1, "同源用户模型不应因设置而重复登记"
    assert users[0]["label"] == "我的 DeepSeek"
    assert users[0]["configured_current"] is True
    assert users[0]["weight"] == pytest.approx(0.3)
    assert users[0]["can_toggle"] is True


def test_fusion_sources_reads_config_file(proj):
    config = {
        "schema_version": 1,
        "updated_at": "2026-12-21T01:50:00+08:00",
        "defaults": {
            "method": "union_nms", "iou_thr": 0.5, "conf_thr": 0.0,
            "count_norm": True, "conf_type": "max", "max_det": 300, "user_model_weight": 0.3,
        },
        "description": "r816 测试用融合配置",
        "exploratory_pilot15": {
            "protocol": "pilot15 内部探索性协议；GT 为 Kimi 预标后用户确认；同一 pilot 上搜索，非独立验收。",
            "config_default_ap50": 0.7918,
            "search_best_ap50": 0.7951,
            "base_pair_best": {"ap50": 0.744},
        },
        "sources": [{
            "name": "deepseek_vlm", "label": "DeepSeek VLM（config）", "family": "vlm",
            "kind": "api", "weight": 0.6, "enabled": True, "local": False, "tested": True,
            "tested_on_pilot15_ap50": 0.6923, "status": "ready",
            "weights_paths": [], "notes": "pilot15 容器 AP50 69.23%（探索性、非验收）",
        }, {
            "name": "ctg2_yolo11s", "label": "CTG2.0 微调", "family": "special",
            "kind": "local_weights", "weight": 0.3, "enabled": False, "local": True,
            "tested": False, "tested_on_pilot15_ap50": None, "status": "pending",
            "weights_paths": ["weights/ctg2/not-there.pt"], "notes": "在训",
        }],
        "user_models": [{
            "name": "user:local-qwen-vl", "label": "我的本地 Qwen-VL", "family": "user",
            "kind": "user", "weight": 0.3, "enabled": True, "local": True,
            "tested": False, "tested_on_pilot15_ap50": None, "status": "untested",
            "notes": "用户本地模型；未实测；权重 0.3",
        }],
    }
    (proj / "configs" / "fusion_sources.json").write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8")
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/fusion_sources")

    assert data["config_source"] == "configs/fusion_sources.json"
    assert data["config_present"] is True and data["config_error"] is None
    assert data["schema"] == "1" and data["description"] == "r816 测试用融合配置"
    assert data["method"] == "union_nms"
    assert data["user_model_weight"] == pytest.approx(0.3)
    exp = data["exploratory_pilot15"]
    assert exp["config_default_ap50"] == pytest.approx(0.7918)
    assert exp["search_best_ap50"] == pytest.approx(0.7951)
    assert exp["base_pair_best_ap50"] == pytest.approx(0.744)
    assert "非独立验收" in exp["protocol"]
    params = {p["label"]: p["value"] for p in data["params"]}
    assert params["IoU 阈值"] == "0.5" and params["最大框数"] == "300"

    builtin = {s["name"]: s for s in data["builtin_sources"]}
    assert builtin["deepseek_vlm"]["label"] == "DeepSeek VLM（config）"
    assert builtin["deepseek_vlm"]["weight"] == pytest.approx(0.6)
    assert builtin["deepseek_vlm"]["status"] == "available"
    assert builtin["deepseek_vlm"]["local"] is False
    # pending + notes 写着“在训” → 在训（不冒充可用）；缺权重文件只作健康标记。
    assert builtin["ctg2_yolo11s"]["status"] == "training"
    assert builtin["ctg2_yolo11s"]["status_label"] == "在训"
    assert builtin["ctg2_yolo11s"]["weights_available"] is False

    users = data["user_models"]
    assert len(users) == 1
    assert users[0]["label"] == "我的本地 Qwen-VL"
    assert users[0]["source_type"] == "user" and users[0]["can_toggle"] is True
    assert users[0]["weight"] == pytest.approx(0.3) and users[0]["enabled"] is True
    assert users[0]["status"] == "untested"
    assert data["counts"] == {"total": 3, "builtin": 2, "user": 1, "enabled": 2}


def test_fusion_sources_user_model_weight_defaults_to_0_3_even_if_config_says_other(proj):
    config = {
        "defaults": {"user_model_weight": 0.3},
        "sources": [],
        "user_models": [{
            "name": "user:no-weight", "label": "没写权重的模型",
            "family": "user", "kind": "user", "enabled": True, "tested": False,
        }],
    }
    (proj / "configs" / "fusion_sources.json").write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8")
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/fusion_sources")
    user = data["user_models"][0]
    assert user["weight"] == pytest.approx(0.3)
    assert user["default_weight"] == pytest.approx(0.3)
    assert user["status"] == "untested"
    assert user["can_toggle"] is True


def test_fusion_sources_reads_model_registry_user_models(proj):
    registry = {
        "schema_version": 1,
        "updated_at": "2026-12-21T01:55:00+08:00",
        "models": [
            {
                "id": "deepseek_vlm", "display_name": "DeepSeek VLM", "family": "deepseek",
                "kind": "api", "user_added": False, "source": "builtin", "origin": "builtin",
                "enabled": True, "weight_for_fusion": 0.4,
                "tested_accuracy_ref": {"tested": True, "pilot15_container_ap50": 0.6923},
            },
            {
                "id": "user_api_my-vlm", "display_name": "我的 API 视觉模型",
                "family": "user", "kind": "api", "user_added": True, "source": "user",
                "origin": "user_api", "enabled": True, "weight_for_fusion": 0.3,
                # r896 S1-05: registry user entries must pass runtime eligibility
                # (capabilities intersects {bbox, vision}; fusion_source is not false).
                "capabilities": ["vision"],
                "weights_paths": [], "baseURL": "https://example.invalid/v1",
                "apiKeyEnv": "MY_VLM_API_KEY", "tested_accuracy_ref": {"tested": False},
                "notes": "用户自加 API 模型；未实测",
            },
            {
                "id": "user_weights_local", "display_name": "我的本地权重",
                "family": "local", "kind": "local_weights", "user_added": True,
                "source": "user", "origin": "user_weights", "enabled": False,
                "capabilities": ["bbox"],
                "weight_for_fusion": 0.3, "weights_paths": ["weights/mine.pt"],
                "tested_accuracy_ref": {"tested": True, "pilot15_container_ap50": 0.41},
                "notes": "用户自加本地权重",
            },
        ],
    }
    (proj / "configs" / "model_registry.json").write_text(
        json.dumps(registry, ensure_ascii=False), encoding="utf-8")
    # r896 S1-06: status now follows runtime path availability; provide the declared weight
    # file so the fixture's intended "tested + available" case still exercises that branch.
    (proj / "weights").mkdir(exist_ok=True)
    (proj / "weights" / "mine.pt").write_bytes(b"stub weights for availability check")
    client = create_app(proj).test_client()
    raw_response = client.get("/api/fusion_sources")
    assert raw_response.status_code == 200
    raw = raw_response.get_data(as_text=True)
    data = raw_response.get_json()

    # 内置模型（user_added False）不得混进「我的模型」。
    assert data["registry_present"] is True
    assert data["registry_source"] == "configs/model_registry.json"
    assert data["registry_error"] is None
    assert data["config_source"] == "static-fallback"
    assert [s["name"] for s in data["builtin_sources"]] == [
        "deepseek_vlm", "coco_yolo_ens", "grounding_dino", "owlv2",
        "yolo_world", "ctg2_yolo11s", "vlm_v3", "kimi_vlm",
    ]
    assert len(data["user_models"]) == 2
    by_label = {u["label"]: u for u in data["user_models"]}
    assert set(by_label) == {"我的 API 视觉模型", "我的本地权重"}

    api_model = by_label["我的 API 视觉模型"]
    assert api_model["origin"] == "model_registry"
    # r896 S1-04: this case deliberately has config_source=static-fallback (config missing/
    # unreadable); writes would 409, so the view must not advertise an editable toggle.
    assert api_model["source_type"] == "user" and api_model["can_toggle"] is False
    assert api_model["weight"] == pytest.approx(0.3)
    assert api_model["tested"] is False and api_model["status"] == "untested"
    assert api_model["local"] is False
    assert api_model["provider"] == "https://example.invalid/v1"
    assert "未实测" in api_model["notes"]

    local_model = by_label["我的本地权重"]
    assert local_model["tested"] is True
    assert local_model["tested_on_pilot15_ap50"] == pytest.approx(0.41)
    assert local_model["status"] == "available"
    assert local_model["enabled"] is False
    assert local_model["local"] is True

    # 不暴露 API Key 环境变量名/值，只展示注册状态。
    assert "MY_VLM_API_KEY" not in raw
    assert SECRET not in raw and "********" not in raw
    # 不把本机绝对路径带进返回体（weights_paths 只做存在性检查）。
    assert str(proj) not in raw and str(ROOT) not in raw
    assert data["counts"]["user"] == 2 and data["counts"]["total"] == 10


def test_fusion_sources_corrupt_config_falls_back_with_error(proj):
    (proj / "configs" / "fusion_sources.json").write_text("{not valid json", encoding="utf-8")
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/fusion_sources")
    assert data["config_source"] == "static-fallback"
    assert data["config_present"] is True
    assert "失败" in data["config_error"] and "回退静态数据" in data["config_error"]
    assert len(data["builtin_sources"]) == 8
    assert data["counts"]["builtin"] == 8


def test_fusion_sources_tolerates_wrong_shape_config(proj):
    (proj / "configs" / "fusion_sources.json").write_text(
        json.dumps({"sources": "not-a-list", "user_models": [1, 2, "x"]}), encoding="utf-8")
    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/fusion_sources")
    assert data["config_source"] == "configs/fusion_sources.json"
    assert data["builtin_sources"] == []
    assert data["user_models"] == []
    assert data["counts"]["total"] == 0
    # 默认参数仍在，不因坏结构 500。
    assert data["method"] == "wbf"
    assert data["user_model_weight"] == pytest.approx(0.3)


def test_fusion_sources_maps_excluded_status_and_sanitizes_local_paths(proj):
    config = {
        "defaults": {"user_model_weight": 0.3},
        "sources": [{
            "name": "ctg2_yolo11s", "label": "CTG2.0 微调 YOLO11s（自训，已排除）",
            "family": "yolo_ctg2", "kind": "local_weights", "weight": 0.3,
            "enabled": False, "local": True, "tested": True,
            "tested_on_pilot15_ap50": 0.1531, "status": "excluded",
            "weights_paths": ["reports/fusion/resident_optimizer/special_model/runs/ctg2/best.pt"],
            "notes": "已排除，默认不参与融合；权重位于 D:/XHHinfo/tmp/ctg2.pt 与 C:\\Users\\tester\\ctg2.pt，原始本机路径不应展示。",
        }],
        "user_models": [],
    }
    (proj / "configs" / "fusion_sources.json").write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8")
    client = create_app(proj).test_client()
    response = client.get("/api/fusion_sources")
    assert response.status_code == 200
    raw = response.get_data(as_text=True)
    data = response.get_json()

    source = data["builtin_sources"][0]
    # fusion-runtime 的 excluded 不能被误标成“可用”。
    assert source["status"] == "excluded" and source["status_label"] == "已排除"
    assert source["enabled"] is False
    assert source["tested"] is True
    assert source["tested_on_pilot15_ap50"] == pytest.approx(0.1531)
    assert "已排除" in source["notes"]
    # notes 中的本机绝对路径打码；weights_paths 本身不返回。
    assert "（本机路径）" in source["notes"]
    assert "D:/XHHinfo" not in raw and "XHHinfo" not in raw
    assert "C:\\\\Users" not in source["notes"] and "C:\\Users" not in raw
    assert "ctg2.pt" not in raw
    assert "weights_paths" not in source
    assert data["counts"] == {"total": 1, "builtin": 1, "user": 0, "enabled": 0}


def test_fusion_sources_never_leaks_key_or_absolute_paths(proj):
    client = create_app(proj).test_client()
    assert client.post("/api/settings", json=_user_settings_body()).status_code == 200
    response = client.get("/api/fusion_sources")
    raw = response.get_data(as_text=True)
    assert response.status_code == 200
    assert SECRET not in raw
    assert "********" not in raw
    assert str(proj) not in raw and str(ROOT) not in raw
    assert "api_key" not in response.get_json()


# ---------------------------------------------------------------- GUI 静态接线


def test_gui_has_model_accuracy_and_fusion_dialog_skeleton():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")

    for element_id in (
        "modelRef", "modelRefBody", "modelRefRefresh", "modelRefGoSettings",
        "settingsOpenModelRef", "aiOverviewModelRef", "aiGuideModelRef",
    ):
        assert html.count(f'id="{element_id}"') == 1, f"界面元素 {element_id} 缺失或重复"

    # 独立弹窗：有可访问名称、关闭按钮、可滚动内容与刷新入口。
    assert '<dialog id="modelRef" class="ai-dialog ai-overview-dialog" aria-labelledby="modelRefTitle">' in html
    assert 'id="modelRefTitle"' in html
    assert 'aria-label="关闭识别准确率与融合来源"' in html
    assert '<div class="dialog-body" id="modelRefBody" aria-live="polite">' in html
    assert 'id="modelRefRefresh"' in html and '识别准确率 / 融合来源' in html

    # r892 第二波新增 模型评测 / 监控流 / 分析记录 3 个侧栏 tab（共 12 个）；入口仍挂到现有 AI 透明/设置里。
    assert html.count('role="tab"') == 12
    assert html.count('id="openModelRef"') == 0
    assert "$('settingsOpenModelRef').addEventListener('click', openModelRef)" in html
    assert "$('aiOverviewModelRef').addEventListener('click', () => { closeAiOverview(); openModelRef(); })" in html
    assert "$('aiGuideModelRef').addEventListener('click', () => { closeAiGuide(); openModelRef(); })" in html


def test_gui_model_ref_is_wired_to_both_endpoints_and_renders_sections():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    for handler in (
        "/api/model_accuracy", "/api/fusion_sources",
        "function renderAccuracyTable", "function renderFusionItem",
        "function renderModelRef", "async function loadModelRef", "async function openModelRef",
        "Promise.allSettled", "FUSION_STATUS_CLASS",
    ):
        assert handler in html, f"缺少前端接线：{handler}"
    for section_id in ("modelAccuracySection", "modelAccuracyTitle", "fusionSourcesSection", "fusionSourcesTitle"):
        assert section_id in html, f"缺少渲染区块：{section_id}"
    # 设置保存后自动刷新「我的模型」。
    assert "loadAiOverview();\n      loadModelRef();" in html
    # 离线时明确提示需要本地服务，不伪造数据。
    assert "离线演示模式无法读取 /api/model_accuracy 与 /api/fusion_sources" in html


def test_gui_model_ref_copy_keeps_disclaimer_and_my_models_labels():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    for phrase in (
        "识别准确率（参考）", "本地多路融合 / 我的模型", "仅供参考 · 非验收",
        "含 Kimi · 已授权", "Kimi Code 已授权纳入多路融合", "我的模型 · 可开关", "默认权重 0.30",
        "Kimi Code 已于 2026-12-21 获授权纳入多路融合",
        "pilot15 为 in-sample 选权重", "AI 预标 GT 未经用户确认", "r785 为回溯诊断",
        "无 Kimi 旧锚点", "LOO 去 Kimi", "已授权纳入",
        "未实测", "已启用", "已停用", "权重", "静态兜底",
        "融合 pilot15（探索性、非验收）", "搜索上界", "in-sample", "不是独立验收",
        "不代表已实测或验收通过", "保存视觉模型后会持久化", "未识别到风险不代表现场安全",
    ):
        assert phrase in html, f"GUI 缺少关键文案：{phrase}"
    # 参考数字由 API 驱动（不在 HTML 里写死一份可能漂移的副本）；表格列来自 data.columns。
    assert "data.columns" in html or "Array.isArray(data.columns)" in html
    assert "Array.isArray(acc.key_reports)" in html
    # 表格容器可横向滚动，避免 390px 移动端横向溢出整个页面。
    assert ".acc-table{width:100%;min-width:760px;" in html
    assert 'class="acc-wrap" role="region" aria-label="识别准确率参考表（可横向滚动）" tabindex="0"' in html

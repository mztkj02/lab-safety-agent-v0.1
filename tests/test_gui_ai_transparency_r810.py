"""r810：GUI「AI 透明 / 能力与边界」+ 视觉大模型接入引导。

覆盖：
- GET /api/ai_overview 的结构、口径（探索性 / 非验收 / NO-GO）与关键数字；
- 视觉模型是否已配置的检测（配置 / 环境变量），以及绝不回显 Key；
- 首屏引导卡、接入指引与总览对话框的静态骨架、文案与交互接线；
- 不改动现有导航（未新增 .tab），不写 LLM 配置之外的文件。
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

SECRET = "sk-r810-super-secret-value-never-shown"


@pytest.fixture()
def ai_project(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT"):
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root


def _overview(client):
    response = client.get("/api/ai_overview")
    assert response.status_code == 200
    data = response.get_json()
    assert data["ok"] is True
    return data, response.get_data(as_text=True)


def test_ai_overview_returns_structured_transparency_snapshot(ai_project):
    client = create_app(ai_project).test_client()
    data, _ = _overview(client)

    # 边界：探索性、未经独立验收，默认不可宣称通过。
    assert data["exploratory"] is True
    assert data["independent_acceptance"] is False
    assert data["acceptance"]["status"] == "NO-GO"
    assert "未独立验收" in data["acceptance"]["label"]
    assert data["snapshot_at"] and data["generated_at"]

    sections = {section["id"]: section for section in data["sections"]}
    assert list(sections) == ["data", "vlm-bbox", "yolo", "vlm-risk", "throughput", "evidence"]

    blob = json.dumps(data, ensure_ascii=False)
    # r892 数字刷新：GT v2 .3984 / 含 Kimi pilot15 .8451 / 单模型横评 / glm 风险 38.7%·80% /
    # r833 in_stream 1.000·w32 1.041 / r835 1.207 次/s / 视频 r876 1.042·1.247 / 完成度 62%。
    for expected in (
        "335 图 / 3100 框", "15 图 / 94 框", "56 图 · 旧 GT 439 框 → GT v2 852 框",
        ".8451", ".3984", ".4044", ".3049", ".1628", ".2360", ".0117", "0.0000",
        "0.2199", "0.5210", "0.5665",
        "38.7%", "80.0%", "6.45%", "12.9%", "9.68%",
        "71 / 71", "1.207 次/s", "1.042", "1.247", "1.000 FPS", "0.817", "0.605 FPS",
        "尚未验收", "62%",
    ):
        assert expected in blob, f"AI 总览缺少关键口径：{expected}"

    # 每个分区都要有“探索性 / 非验收”类边界标签，不能只把数字堆出来。
    assert any("探索性" in s["badge"] for s in data["sections"])
    assert any("非验收" in s["badge"] for s in data["sections"])
    assert "容易出错" in sections["yolo"]["badge"]

    # 已知问题、下一步、关键报告齐全，且引用的报告在仓库里真实存在。
    assert len(data["known_issues"]) >= 4
    assert len(data["next_steps"]) >= 3
    assert len(data["key_reports"]) >= 5
    assert any("吞吐" in r["title"] for r in data["key_reports"])
    for report in data["key_reports"]:
        assert (ROOT / report["path"]).is_file(), f"关键报告路径不存在：{report['path']}"


def test_ai_overview_vision_model_unconfigured_by_default(ai_project):
    client = create_app(ai_project).test_client()
    data, raw = _overview(client)
    vision = data["vision_model"]

    assert vision["configured"] is False
    assert vision["label"] == "未检测到视觉模型"
    assert vision["has_api_key"] is False
    assert vision["configured_model"] == ""
    assert "YOLO" in vision["detection"]
    assert "api_key" not in vision and "apiKey" not in vision
    assert vision.get("api_key") is None
    names = [item["name"] for item in vision["recommendations"]]
    assert names == ["Kimi K3.1 Pro", "CommandCode DeepSeek V4.1 Flash"]
    assert vision["recommendations"][0]["provider"] == "kimicode"
    assert vision["recommendations"][1]["provider"] == "commandcode"
    assert "Kimi K3.1 Pro" in raw and "CommandCode DeepSeek V4.1 Flash" in raw


def test_ai_overview_detects_saved_vision_model_and_never_leaks_key(ai_project):
    client = create_app(ai_project).test_client()
    response = client.post("/api/settings", json={
        "provider": "kimicode",
        "base_url": "https://api.kimi.com/coding/v1",
        "model": "k3.1-pro",
        "api_key": SECRET,
        "image_format": "data_uri",
        "override_env": True,
    })
    assert response.status_code == 200, response.get_data(as_text=True)

    data, raw = _overview(client)
    vision = data["vision_model"]
    assert vision["configured"] is True
    assert vision["label"] == "已检测到：k3.1-pro ✓"
    assert vision["configured_model"] == "k3.1-pro"
    assert vision["model"] == "k3.1-pro"
    assert vision["has_api_key"] is True
    assert vision["key_source"] == "config"
    assert SECRET not in raw
    assert "********" not in raw

    # 回传掩码/留空后再次保存，配置仍视为已配置（Key 保留在 config，不回显）。
    masked = client.get("/api/settings").get_json()["settings"]
    response = client.post("/api/settings", json={**masked, "api_key": "********"})
    assert response.status_code == 200, response.get_data(as_text=True)
    data2, raw2 = _overview(client)
    assert data2["vision_model"]["configured"] is True
    assert SECRET not in raw2


def test_ai_overview_detects_environment_vision_model_without_leaking(ai_project, monkeypatch):
    monkeypatch.setenv("SAFETY_LLM_API_KEY", SECRET)
    monkeypatch.setenv("SAFETY_LLM_MODEL", "deepseek/deepseek-v4.1-flash")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://api.commandcode.ai/provider/v1")
    client = create_app(ai_project).test_client()
    data, raw = _overview(client)
    vision = data["vision_model"]

    assert vision["configured"] is True
    assert vision["label"] == "已检测到：deepseek/deepseek-v4.1-flash ✓"
    assert vision["key_source"] == "env"
    assert SECRET not in raw
    assert "********" not in raw
    # 探针返回的配置状态属于只读视角：未向磁盘写入任何 llm_config.json。
    assert not (ai_project / "configs" / "llm_config.json").exists()


def test_ai_overview_is_no_store_and_stable_across_calls(ai_project):
    client = create_app(ai_project).test_client()
    first, _ = _overview(client)
    response = client.get("/api/ai_overview")
    second = response.get_json()
    assert response.headers.get("Cache-Control") == "no-store"
    assert first["sections"] == second["sections"]
    assert first["vision_model"] == second["vision_model"]
    assert first["snapshot_at"] == second["snapshot_at"]


def test_gui_has_first_screen_vision_guide_and_ai_transparency_dialogs():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")

    # r896 UX-02：AI 接入长引导降级到结果之后（仍可访问）；浮层里的状态/指引按钮仍须存在。
    card_at = html.index('id="aiVisionGuide"')
    assert html.index('class="card source"') < card_at
    assert html.index('id="dutyCockpit"') < html.index('class="card source"')
    for element_id in (
        "aiVisionGuide", "aiVisionStatus", "openAiGuide", "openAiOverview",
        "aiGuide", "aiGuideStatus", "aiGuideGoSettings", "aiGuideOverview",
        "aiOverview", "aiOverviewBody", "aiOverviewRefresh", "aiOverviewGuide",
        "settingsAiPanel", "settingsVisionStatus", "settingsOpenAiOverview",
    ):
        assert f'id="{element_id}"' in html, f"缺少界面元素 {element_id}"

    # 用户要求的强引导文案：点名两类推荐模型、说明走项目逻辑链路、点明只靠 YOLO 容易出错。
    for phrase in (
        "强烈建议",
        "带视觉识图能力的大模型",
        "Kimi K3.1 Pro",
        "CommandCode DeepSeek V4.1 Flash",
    ):
        assert phrase in html, f"缺少视觉模型引导文案：{phrase}"
    assert "走项目逻辑链路" in html
    assert "不接外接模型、只靠内置 YOLO 容易出错" in html
    assert "自训 YOLO11n" in html and "AP50 仅约 0.22" in html

    # 探索性数字必须带边界标签；r892 起首屏 / 接入指引改为最新口径（不再印旧数 0.3366 / 82.4%）。
    assert "探索性 / 非验收" in html
    assert "56 张 GT v2 852 框 0.3984" in html
    assert "统一 prompt 单模型 Kimi 0.4044" in html
    assert "84.51%" in html and "0.3049" in html and "0.1628" in html
    for stale in ("56 张独立确认 0.3366", "mAP50 82.4%", "容器 AP50 69.2%"):
        assert stale not in html, f"首屏 / 接入指引仍印旧数：{stale}"

    # 接入指引：provider / Key 填哪里 / 怎么检测已配置。
    for phrase in (
        "服务商预设", "API Key", "SAFETY_LLM_API_KEY", "configs/llm_config.json",
        "测试连接", "保存设置", "已检测到：模型名 ✓", "已检测到：", "未检测到视觉模型",
    ):
        assert phrase in html, f"接入指引缺少：{phrase}"
    assert 'data-ai-preset="kimicode"' in html
    assert 'data-ai-preset="commandcode"' in html
    assert 'value="commandcode"' in html
    assert "deepseek/deepseek-v4.1-flash" in html

    # 前端接线：总览数据来自新端点，不是写死在 DOM 里的假数据。
    for handler in (
        "/api/ai_overview", "function loadAiOverview", "function renderAiOverview",
        "function renderAiGuide", "function renderAiVisionStatus", "function openAiGuide",
        "function openAiOverview", "function applyAiPreset", "function applyAiPresetFields",
        "loadAiOverview();",
    ):
        assert handler in html, f"缺少前端接线：{handler}"

    # r892 第二波新增 模型评测 / 监控流 / 分析记录 3 个侧栏 tab（共 12 个）；r906 再加「操作日志」= 13。
    assert html.count('role="tab"') == 13

    # 两个新对话框都有关闭按钮、可访问名称与可滚动内容；移动端宽度不得溢出。
    assert 'dialog id="aiGuide" class="ai-dialog" aria-labelledby="aiGuideTitleDlg"' in html
    assert 'dialog id="aiOverview" class="ai-dialog ai-overview-dialog" aria-labelledby="aiOverviewTitle"' in html
    assert "dialog.ai-dialog{width:min(730px,94vw)}" in html
    assert "dialog.ai-overview-dialog{width:min(1000px,96vw)}" in html
    assert "dialog.ai-dialog,dialog.ai-overview-dialog{width:96vw;max-height:92dvh}" in html
    assert "#aiVisionGuide .ai-guide-kicker,#aiVisionGuide h2,#aiVisionGuide .ai-guide-lead,#aiVisionGuide .ai-guide-evidence,.ai-guide-ico{display:none}" in html

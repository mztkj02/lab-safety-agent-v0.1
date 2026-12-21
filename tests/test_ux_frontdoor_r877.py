"""r877 UX 前门：首屏三步 / 演示模式黄条 / 人话错误 / 诚实边界 / 简单·专家 / 推荐模型。

覆盖两层：
1. 服务端：/api/settings、/api/settings/test、/api/analyze 的错误响应在保留旧 `error` 文案的同时，
   额外给出 `error_code` + `error_hint`（一句原因 + 一句怎么办），且不把 traceback / 英文堆栈甩给用户。
2. 界面：静态结构与接线（新 id、CSS、文案快照、renderRisk 的人话块、localStorage 持久化键）。
真实浏览器行为由 reports/fusion/qa/ui_frontdoor_r877_verify.mjs 在 Edge headless 里验证。
"""

from __future__ import annotations

import io
import json
import re
import shutil
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from server import create_app  # noqa: E402

UI = ROOT / "ui" / "index.html"
HTML = UI.read_text(encoding="utf-8")
UX_JSON = ROOT / "configs" / "ux_copy_r875.json"


# --------------------------------------------------------------------------- helpers
def _make_project(tmp_path):
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    shutil.copy(UI, root / "ui" / "index.html")
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    return root


@pytest.fixture()
def project(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL"):
        monkeypatch.delenv(key, raising=False)
    return _make_project(tmp_path)


def _test_payload(**overrides):
    data = {
        "provider": "custom",
        "base_url": "https://example.invalid/v1",
        "model": "demo-model",
        "api_key": "",
        "image_format": "data_uri",
    }
    data.update(overrides)
    return data


def _assert_human_hint(payload):
    code = payload.get("error_code")
    hint = payload.get("error_hint")
    assert code, "错误响应必须带 error_code"
    assert isinstance(hint, dict), "错误响应必须带 error_hint"
    assert hint.get("code") == code
    for field in ("label", "reason", "action"):
        assert hint.get(field), f"error_hint 缺 {field}"
    # 人话必须是中文、带动作，不能是 Python 异常类名/英文堆栈。
    blob = f"{hint['reason']}{hint['action']}"
    assert re.search(r"[\u4e00-\u9fff]", blob), "原因/怎么办必须是中文"
    assert "怎么办" not in blob  # 界面自己加「怎么办：」前缀
    assert "Traceback" not in blob


# ---------------------------------------------------------------- 服务端：人话错误
def test_settings_test_missing_key_keeps_legacy_error_and_adds_human_hint(project):
    client = create_app(project).test_client()
    response = client.post("/api/settings/test", json=_test_payload())
    assert response.status_code == 400
    data = response.get_json()
    # 旧文案（兼容既有断言 / 旧客户端）不变。
    assert data["error"].startswith("连接失败：")
    _assert_human_hint(data)
    assert data["error_code"] in ("missing_key", "key_change_guard")
    assert "Traceback" not in response.get_data(as_text=True)


def test_settings_test_http_401_maps_to_key_error(project, monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = create_app(project).test_client()
    response = client.post("/api/settings/test", json=_test_payload(api_key="bad-key"))
    assert response.status_code == 400
    data = response.get_json()
    assert data["error"] == "连接失败（HTTP 401），请检查地址、模型和 Key"
    assert data["error_code"] == "401"
    hint = data["error_hint"]
    assert "密钥" in hint["label"] + hint["reason"] + hint["action"]
    assert hint["status"] == "401"
    assert "bad-key" not in json.dumps(data, ensure_ascii=False), "Key 不能回显"
    _assert_human_hint(data)


def test_settings_test_http_429_maps_to_rate_limit(project, monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = create_app(project).test_client()
    data = client.post("/api/settings/test", json=_test_payload(api_key="some-key")).get_json()
    assert data["error_code"] == "429"
    assert "限流" in data["error_hint"]["label"] + data["error_hint"]["reason"]
    _assert_human_hint(data)


def test_settings_test_network_error_maps_to_network_hint(project, monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.URLError(OSError("getaddrinfo failed"))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = create_app(project).test_client()
    data = client.post("/api/settings/test", json=_test_payload(api_key="some-key")).get_json()
    assert data["error_code"] == "network"
    _assert_human_hint(data)


def test_settings_save_key_change_guard_has_actionable_hint(project):
    (project / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "custom", "base_url": "https://saved.example.invalid/v1",
        "model": "saved-model", "api_key": "saved-secret",
        "image_format": "data_uri", "override_env": False,
    }), encoding="utf-8")
    client = create_app(project).test_client()
    response = client.post("/api/settings", json=_test_payload(
        base_url="https://moved.example.invalid/v1", api_key="********"))
    assert response.status_code == 400
    data = response.get_json()
    assert "重新输入 API Key" in data["error"]
    assert data["error_code"] == "key_change_guard"
    assert "重新贴一次 Key" in data["error_hint"]["action"]
    assert "saved-secret" not in response.get_data(as_text=True)


def test_analyze_internal_failure_hides_traceback_but_logs(project, caplog):
    app = create_app(project)
    pool = app.config["PIPELINE_POOL"]

    def boom(*args, **kwargs):
        raise RuntimeError("secret internal english detail")

    pool.analyze = boom
    client = app.test_client()
    with caplog.at_level("ERROR", logger="labsafety.server"):
        response = client.post("/api/analyze", data={
            "file": (io.BytesIO(b"\x89PNG\r\n\x1a\nfake"), "shot.png"),
            "scenario": "chemistry_lab",
        }, content_type="multipart/form-data")
    assert response.status_code == 500
    data = response.get_json()
    body = response.get_data(as_text=True)
    assert data["error_code"] == "internal"
    assert data["error"] == "分析失败：内部错误，已记入本地日志"
    assert "Traceback" not in body and "RuntimeError" not in body
    # 异常类名/英文消息不下发；完整堆栈只进日志。
    assert "RuntimeError" not in data["error_hint"].get("detail", "")
    assert any("RuntimeError" in (rec.getMessage() or "") or rec.exc_info
               for rec in caplog.records), "服务端必须保留日志"


# ---------------------------------------------------------------- 界面：静态结构
def test_first_screen_has_start_guide_honesty_and_mock_banner():
    for element_id in ("startGuide", "startGuideTitle", "uxStartStatus", "startGoSettings",
                       "startUseRecommended", "startOpenAiGuide", "startCollapse",
                       "honestyBar", "honestyLine", "honestyMore", "honestyModes", "honestyStop",
                       "mockBanner", "uxModeToggle", "uxModeLabel"):
        assert f'id="{element_id}"' in HTML, f"缺少首屏元素 {element_id}"

    # r896 UX-02：三步/诚实边界/警示仍在首屏；上传区先于 AI 长引导（后者降到结果之后）。
    start_at = HTML.index('id="startGuide"')
    assert start_at < HTML.index('id="honestyBar"') < HTML.index('id="mockBanner"')
    assert HTML.index('id="mockBanner"') < HTML.index('id="dutyCockpit"') < HTML.index('class="card source"')
    assert HTML.index('class="card source"') < HTML.index('id="aiVisionGuide"')
    assert HTML.count('role="tab"') == 12  # r892 新增 模型评测 / 监控流 / 分析记录 3 个 tab

    # 三步文案与「用推荐模型直接去填」直达。
    for phrase in ("三步开始", "接入视觉模型", "选样例或传图", "开始分析",
                   "用推荐模型（CommandCode DeepSeek V4.1 Flash）直接去填",
                   "去配置模型"):
        assert phrase in HTML, f"三步开始缺少文案：{phrase}"

    # 演示模式黄条文案必须点明「模拟、不是真实识别」并给出去处。
    mock = re.search(r'<div id="mockBanner".*?</div>', HTML, re.S).group(0)
    assert "演示模式（未配置 API Key）" in mock
    assert "不是真实识别" in mock
    assert 'data-go="settings"' in mock


def test_honesty_panel_lists_failure_modes_with_numbers():
    assert "研究原型" in HTML and "NO-GO" in HTML
    assert "独立验收未通过" in HTML
    assert "不得替代正式安全评估" in HTML
    assert "它什么时候会不准" in HTML
    assert "function renderHonesty" in HTML
    # 文案快照里至少 4 条失效场景，且带实测数字。
    modes = _ux_copy()["failure_modes"]
    assert len(modes) >= 4
    numbered = [m for m in modes if re.search(r"\d", m["evidence"])]
    assert len(numbered) >= 4, "失效场景必须有实测数字"
    assert "有人工确认" not in json.dumps(modes)  # sanity: 不是空壳


def test_start_guide_reports_configured_model_and_can_collapse():
    fn = HTML.split("function renderStartGuide(", 1)[1].split("\n}\n", 1)[0]
    assert "backend.mode === 'api'" in fn
    assert "✓ 已接入：" in fn
    assert "uxStartCollapsed()" in fn
    assert "startCollapse" in HTML
    assert "UX_START_COLLAPSED_KEY" in HTML
    # 折叠/展开按钮文案与持久化写入。
    assert "收起三步" in HTML and "展开三步" in HTML
    assert "localStorage.setItem(UX_START_COLLAPSED_KEY" in HTML


def test_human_errors_are_wired_into_settings_and_analysis():
    assert "function humanErrorHtml" in HTML
    assert "function uxErrorCode" in HTML
    assert "function uxErrorParts" in HTML
    # 三个入口都用同一套人话渲染。
    assert "设置读取失败：${humanErrorHtml(err)}" in HTML
    assert "${testOnly ? '测试连接失败' : '保存失败'}：${humanErrorHtml(err)}" in HTML
    assert "分析失败：${humanErrorHtml(err)}" in HTML
    # 服务端 error_code / error_hint 被 api() 带进 Error 对象。
    assert "err.code = data.error_code || ''" in HTML
    assert "err.hint = data.error_hint || null" in HTML
    # 旧的技术原文仍可查（专家模式下展开）。
    assert "技术细节（专家排查用）" in HTML


def test_ux_copy_snapshot_covers_risk_types_errors_and_model_tiers():
    copy = _ux_copy()
    snapshot = HTML.split("const UX_COPY = ", 1)[1].split(";\n", 1)[0]
    data = json.loads(snapshot)
    assert set(data["risk_types"]) == set(copy["risk_types"]) == {
        "ppe_missing", "reagent_management", "flammable_near_heat", "spill_or_obstruction",
        "packaging_damage", "food_or_drink", "container_bulging",
    }
    for key, card in data["risk_types"].items():
        assert card["name"], key
        assert card["one_liner"], key
        assert 2 <= len(card["fixes"]) <= 4, key
    for code in ("401", "403", "402", "404", "429", "timeout", "network", "json_parse",
                 "missing_key", "key_change_guard", "internal"):
        assert code in data["errors"], f"错误码缺 {code}"
        entry = data["errors"][code]
        assert entry["reason"] and entry["action"]
    tiers = {r["tier"] for r in data["model_recommendations"]}
    assert {"budget", "recommended", "strongest"} <= tiers
    assert "仅供参考" in data["model_caveat"]
    # 快照来自 ux_copy：抽查两条硬文案一致。
    assert data["honesty"]["one_line"] == copy["honesty"]["one_line_disclaimer"]
    assert data["model_verdict"] == copy["model_verdict_line"]


def test_result_card_shows_chinese_name_one_liner_and_fixes():
    render_risk = re.search(r"function renderRisk\(f, i\) \{(.*?)\n\}\n\nfunction buildMarkdown", HTML, re.S).group(1)
    assert "const ux = uxRisk(f.risk_type);" in render_risk
    assert "uxName" in render_risk and "esc(uxName)" in render_risk
    assert 'class="ux-what"' in render_risk
    assert 'class="ux-fixes"' in render_risk
    assert "ux.fixes.slice(0, 4)" in render_risk
    assert "整改建议" in render_risk
    # 原有英文枚举 / 证据 / shelf 审计结构仍然保留（专家可看）。
    assert "esc(f.evidence)" in render_risk
    assert "const shelfAudit = f.fastpath === 'shelf_visible_region' && f.label_check_complete === false && f.needs_human_review === true;" in render_risk
    assert render_risk.count('class="banner warn shelf-audit"') == 1
    assert '<span class="badge ${stCls}">${esc(STATUS_LABELS[st] || st)}</span>' in render_risk


def test_simple_expert_mode_toggle_persists_and_hides_technical_fields():
    assert 'id="resultTechnical" class="result-technical expert-only" hidden' in HTML
    assert "body.ux-simple .expert-only{display:none!important}" in HTML
    assert "body.ux-simple .shelf-audit{display:none!important}" in HTML
    assert "const UX_MODE_KEY = 'labscope.uxMode';" in HTML
    assert "localStorage.setItem(UX_MODE_KEY, uxMode)" in HTML
    assert "localStorage.getItem(UX_MODE_KEY)" in HTML
    assert "切到专家模式" in HTML and "切到简单模式" in HTML
    # 默认简单：boot 时先按 localStorage 应用模式，默认值 simple。
    assert "savedUxMode = localStorage.getItem(UX_MODE_KEY) || 'simple'" in HTML
    assert "applyUxMode(savedUxMode, false)" in HTML
    # 置信度数值属于技术字段。
    assert '<dt class="expert-only">系统把握</dt>' in HTML


def test_test_connection_is_primary_and_reachable_from_guide():
    # 模型设置里「测试连接」改成主按钮并排在保存之前。
    assert '<button class="primary" id="testSettings">测试连接（先测再保存）</button>' in HTML
    assert HTML.index('id="testSettings"') < HTML.index('id="saveSettings"')
    assert 'id="testHint"' in HTML
    # 接入指引里也放一个测试入口。
    assert 'id="aiGuideTest"' in HTML
    assert "function runConnectionTestFromGuide" in HTML
    # anthropic 预设可预填（服务端测试连接已支持 Messages 协议）。
    assert 'data-ai-preset="anthropic"' in HTML


def test_model_recommendation_cards_are_rendered_from_snapshot():
    assert 'id="modelRecCards"' in HTML and 'id="modelRecCaveat"' in HTML
    assert "function renderModelRecCards" in HTML
    assert "renderModelRecCards();" in HTML
    assert "准确率仅供参考" in HTML
    assert "标框 AP50" in HTML


def _ux_copy():
    return json.loads(UX_JSON.read_text(encoding="utf-8"))

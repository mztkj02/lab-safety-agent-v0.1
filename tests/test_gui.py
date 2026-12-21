"""GUI 静态结构与模型设置接口回归。"""

import json
import re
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
from llm import load_llm_settings, public_llm_settings, validate_llm_settings  # noqa: E402
from models import RiskFinding  # noqa: E402
import secret_store_r896 as ss  # noqa: E402


@pytest.fixture()
def gui_project(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT",
                "SAFETY_PIPELINE_MAX_SIZE", "SAFETY_PIPELINE_GLOBAL_LIMIT",
                "SAFETY_PIPELINE_PROJECT_LIMIT", "SAFETY_PIPELINE_ACQUIRE_TIMEOUT"):
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "gui"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root


def test_gui_has_settings_controls_and_mobile_layout():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert 'name="viewport"' in html
    assert '<dl class="kv" id="envKv">' in html
    assert '@media (max-width: 1000px)' in html
    assert '.table-wrap' in html
    for element_id in ("fileInput", "runBtn", "tab-settings", "setProvider", "setBaseUrl",
                       "setModel", "setApiKey", "setImageFormat", "saveSettings", "testSettings",
                       "setOverrideEnv",
                       "tab-events", "eventStatus", "eventSearch", "eventQueueOnly", "refreshEvents",
                       "eventList", "eventDetail", "eventReviewForm", "eventReviewer", "eventAction",
                       "eventNote", "eventResolution", "submitEventReview", "tab-bbox", "bboxFrame",
                       "bboxEditor", "bboxImage", "bboxSelection", "bboxX1", "bboxY1", "bboxX2", "bboxY2",
                       "bboxOriginal", "bboxCorrected", "bboxReviewer", "submitBbox", "approveBbox",
                       "observedAt", "sensorEvents"):
        assert f'id="{element_id}"' in html
    # 所有动态控件必须有对应事件/API，避免出现“看得见但点不动”的按钮。
    for handler in ("submitInventory", "removeInventory", "runAnalysis", "submitFeedback",
                    "runTwin", "saveSettings", "download('md')", "download('json')",
                    "loadEvents", "openEvent", "submitEventReview", "loadBboxSource",
                    "bindBboxDrawing", "submitBboxCorrection", "approveBboxCorrection"):
        assert handler in html
    assert "/api/events" in html
    assert "/api/events/review-queue" in html
    assert "/api/yolo/corrections" in html
    assert "report_id" in html
    assert "报告原始结论" in html and "事件复核状态" in html and "复核历史" in html
    assert "SENSOR_KIND_LABELS" in html and "TRACKING_EVENT_LABELS" in html
    assert "renderSensorFusion" in html and "renderTracking" in html
    assert "pointerdown" in html and "pointermove" in html and "pointerup" in html
    assert "touch-action: none" in html
    assert 'value="kimicode"' in html
    assert 'https://api.kimi.com/coding/v1' in html
    assert "override_env" in html
    assert "function normalizeObservedAt" in html
    assert "new Date(value)" in html and "date.toISOString()" in html
    assert "fd.append('observed_at', observedAt)" in html
    assert "fd.append('sensor_events'" in html
    assert "@media (max-width: 640px)" in html
    assert "prefers-reduced-motion" in html
    assert 'id="resultBanner" aria-live=' not in html
    assert 'class="banner info" role="status"' in html
    assert "function showResultError" in html
    assert "function resetFileSelection" in html
    assert "setFile(input.files[0]); input.value = ''" in html
    assert "无法连接本地服务" in html
    assert "res.status === 413" in html
    assert "btn.setAttribute('aria-busy', 'true')" in html
    assert "正在分析，可能需要几十秒" in html
    assert "selectTab($('tab-result'));\n  $('resultBanner').innerHTML = '<div class=\"banner info\" role=\"status\">正在分析" in html
    assert "64 * 1024 * 1024" in html
    assert "文件类型不支持" in html
    assert "bmp / gif / tiff" in html
    assert "mkv / webm" in html
    assert 'id="dzHint" aria-live="polite"' in html
    assert "dzFormat dzHint" in html
    assert r"const isImage = /\.(jpe?g|png|webp|gif|bmp|tiff?)$/i.test(name);" in html


def test_settings_roundtrip_masks_key(gui_project):
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings", json={
        "provider": "zhipu", "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4v-flash", "api_key": "test-secret-value", "image_format": "base64",
    })
    assert response.status_code == 200
    assert "test-secret-value" not in response.get_data(as_text=True)
    settings = client.get("/api/settings").get_json()["settings"]
    assert settings["has_api_key"] is True
    assert settings["api_key"] == "********"
    assert settings["model"] == "glm-4v-flash"
    saved = json.loads((gui_project / "configs" / "llm_config.json").read_text(encoding="utf-8"))
    assert saved["api_key"] != "test-secret-value"
    assert _disk_api_key(gui_project / "configs" / "llm_config.json") == "test-secret-value"

    # 空 Key / 掩码都表示保留，不会把已经保存的 Key 清空。
    client.post("/api/settings", json={**saved, "api_key": ""})
    assert load_llm_settings(gui_project)["api_key"] == "test-secret-value"
    client.post("/api/settings", json={**saved, "api_key": "********"})
    assert load_llm_settings(gui_project)["api_key"] == "test-secret-value"


def test_settings_reject_invalid_configuration(gui_project):
    client = create_app(gui_project).test_client()
    assert client.post("/api/settings", json={"base_url": "file:///etc/passwd"}).status_code == 400
    assert client.post("/api/settings", json={"model": ""}).status_code == 400
    assert client.post("/api/settings", json={"image_format": "raw"}).status_code == 400
    assert client.post("/api/settings", json=[]).status_code == 400


def test_environment_precedes_saved_settings(gui_project, monkeypatch):
    (gui_project / "configs" / "llm_config.json").write_text(json.dumps({
        "base_url": "https://saved.example/v1", "model": "saved-model", "api_key": "saved-key",
    }), encoding="utf-8")
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://env.example/v1")
    settings = load_llm_settings(gui_project)
    assert settings["api_key"] == "env-key"
    assert settings["base_url"] == "https://env.example/v1"
    public = public_llm_settings(settings)
    assert "env-key" not in json.dumps(public)
    assert public["key_source"] == "env"


def test_gui_override_env_uses_saved_settings(gui_project, monkeypatch):
    (gui_project / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "kimicode", "base_url": "https://api.kimi.com/coding/v1",
        "model": "k3.1-pro", "api_key": "saved-key", "image_format": "data_uri",
        "override_env": True,
    }), encoding="utf-8")
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://env.example/v1")
    settings = load_llm_settings(gui_project)
    assert settings["base_url"] == "https://api.kimi.com/coding/v1"
    assert settings["model"] == "k3.1-pro"
    assert settings["api_key"] == "saved-key"
    public = public_llm_settings(settings)
    assert public["override_env"] is True
    assert public["key_source"] == "config"


def test_settings_save_override_env_takes_effect_and_masks_key(gui_project, monkeypatch):
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://env.example/v1")
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings", json={
        "provider": "kimicode", "base_url": "https://api.kimi.com/coding/v1",
        "model": "k3.1-pro", "api_key": "new-key", "image_format": "data_uri",
        "override_env": True,
    })
    assert response.status_code == 200
    settings = response.get_json()["settings"]
    assert settings["override_env"] is True
    assert settings["key_source"] == "config"
    assert settings["model"] == "k3.1-pro"
    assert settings["api_key"] == "********"
    saved = json.loads((gui_project / "configs" / "llm_config.json").read_text(encoding="utf-8"))
    assert saved["override_env"] is True
    assert _disk_api_key(gui_project / "configs" / "llm_config.json") == "new-key"
    assert "new-key" not in response.get_data(as_text=True)


def test_override_env_requires_new_key_when_env_key_exists(gui_project, monkeypatch):
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-key")
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings", json={
        "provider": "kimicode", "base_url": "https://api.kimi.com/coding/v1",
        "model": "k3.1-pro", "image_format": "data_uri", "override_env": True,
    })
    assert response.status_code == 400
    assert "重新输入 API Key" in response.get_json()["error"]


def test_connection_test_uses_supplied_settings_without_leaking_key(gui_project, monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"choices": [{"message": {"content": "OK"}}]}'

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings/test", json={
        "base_url": "https://example.invalid/v1", "model": "demo-model", "api_key": "secret-key",
    })
    assert response.status_code == 200
    assert captured["url"] == "https://example.invalid/v1/chat/completions"
    assert captured["timeout"] == 15
    assert "secret-key" not in response.get_data(as_text=True)


def test_connection_test_without_key_has_clear_error(gui_project):
    response = create_app(gui_project).test_client().post("/api/settings/test", json={
        "base_url": "https://example.invalid/v1", "model": "demo-model", "api_key": "",
    })
    assert response.status_code == 400
    assert response.get_json()["error"] == "连接失败：请先填写 API Key"


def _write_llm_config(project_root, **overrides):
    saved = {
        "provider": "custom",
        "base_url": "https://saved.example.invalid/v1",
        "model": "saved-model",
        "api_key": "saved-secret",
        "image_format": "data_uri",
        "override_env": False,
    }
    saved.update(overrides)
    path = project_root / "configs" / "llm_config.json"
    disk = dict(saved)
    if disk.get("api_key"):
        disk["api_key"] = ss.protect_secret(disk["api_key"], account="llm_config")
    path.write_text(json.dumps(disk), encoding="utf-8")
    return saved, path


def _disk_api_key(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    value = str(doc.get("api_key") or "")
    if ss.looks_like_protected_secret(value):
        return ss.unprotect_secret(value, account="llm_config")
    return value


class _ConnectionResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return b'{"choices": [{"message": {"content": "OK"}}]}'


def _record_connections(monkeypatch):
    calls = []

    def fake_urlopen(req, timeout=None):
        calls.append({
            "url": req.full_url,
            "timeout": timeout,
            "authorization": req.get_header("Authorization"),
            "body": json.loads(req.data.decode("utf-8")),
        })
        return _ConnectionResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    return calls


@pytest.mark.parametrize("api_key", ["", "   ", "********", " ******** "])
def test_settings_save_rejects_placeholder_key_when_base_url_changes(gui_project, api_key):
    saved, path = _write_llm_config(gui_project)
    before = path.read_bytes()
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings", json={
        "provider": "custom", "base_url": "https://moved.example.invalid/v1",
        "model": "moved-model", "api_key": api_key, "image_format": "data_uri",
    })
    assert response.status_code == 400
    assert "重新输入 API Key" in response.get_json()["error"]
    assert "saved-secret" not in response.get_data(as_text=True)
    assert path.read_bytes() == before
    assert load_llm_settings(gui_project)["base_url"] == saved["base_url"]
    assert load_llm_settings(gui_project)["api_key"] == "saved-secret"


def test_settings_save_mask_on_changed_base_without_saved_key_is_rejected(gui_project):
    response = create_app(gui_project).test_client().post("/api/settings", json={
        "provider": "custom", "base_url": "https://moved.example.invalid/v1",
        "model": "moved-model", "api_key": "********", "image_format": "data_uri",
    })
    assert response.status_code == 400
    assert "重新输入 API Key" in response.get_json()["error"]
    assert not (gui_project / "configs" / "llm_config.json").exists()


def test_settings_save_new_key_allows_base_url_change_and_replaces_saved_key(gui_project):
    _, path = _write_llm_config(gui_project)
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings", json={
        "provider": "custom", "base_url": "https://moved.example.invalid/v1",
        "model": "moved-model", "api_key": "brand-new-key", "image_format": "base64",
    })
    assert response.status_code == 200
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["base_url"] == "https://moved.example.invalid/v1"
    assert saved["model"] == "moved-model"
    assert saved["image_format"] == "base64"
    assert _disk_api_key(path) == "brand-new-key"
    assert "brand-new-key" not in path.read_text(encoding="utf-8")
    body = response.get_data(as_text=True)
    assert "saved-secret" not in body and "brand-new-key" not in body
    assert response.get_json()["settings"]["api_key"] == "********"
    loaded = load_llm_settings(gui_project)
    assert loaded["base_url"] == "https://moved.example.invalid/v1"
    assert loaded["api_key"] == "brand-new-key"


def test_settings_save_mask_same_base_trailing_slash_keeps_saved_key(gui_project):
    saved, path = _write_llm_config(gui_project)
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings", json={
        "provider": "custom", "base_url": saved["base_url"] + "/",
        "model": "saved-model-2", "api_key": "********", "image_format": "data_uri",
    })
    assert response.status_code == 200
    on_disk = json.loads(path.read_text(encoding="utf-8"))
    assert _disk_api_key(path) == "saved-secret"
    assert on_disk["model"] == "saved-model-2"
    assert "saved-secret" not in response.get_data(as_text=True)


def test_settings_save_preserves_config_key_when_env_key_exists(gui_project, monkeypatch):
    saved, path = _write_llm_config(gui_project)
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-secret")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", saved["base_url"])
    client = create_app(gui_project).test_client()
    for api_key, model in (("", "saved-model-blank"), ("********", "saved-model-mask")):
        response = client.post("/api/settings", json={
            "provider": "custom", "base_url": saved["base_url"],
            "model": model, "api_key": api_key, "image_format": "data_uri",
        })
        assert response.status_code == 200
        body = response.get_data(as_text=True)
        assert "env-secret" not in body and "saved-secret" not in body
        public = response.get_json()["settings"]
        assert public["key_source"] == "env"
        assert public["api_key"] == "********"
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        assert _disk_api_key(path) == "saved-secret"
        assert on_disk["model"] == model
    assert load_llm_settings(gui_project)["api_key"] == "env-secret"
    assert "env-secret" not in path.read_text(encoding="utf-8")


def test_settings_save_without_saved_key_never_persists_env_key(gui_project, monkeypatch):
    env_base = "https://env.example.invalid/v1"
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-secret")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", env_base)
    client = create_app(gui_project).test_client()
    before = client.get("/api/settings").get_json()["settings"]
    assert before["base_url"] == env_base
    assert before["key_source"] == "env"
    path = gui_project / "configs" / "llm_config.json"
    for api_key, model in (("********", "env-model-mask"), ("", "env-model-blank")):
        response = client.post("/api/settings", json={
            "provider": "custom", "base_url": env_base,
            "model": model, "api_key": api_key, "image_format": "data_uri",
        })
        assert response.status_code == 200
        assert "env-secret" not in response.get_data(as_text=True)
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        assert on_disk["api_key"] == ""
        assert on_disk["model"] == model
        assert "env-secret" not in path.read_text(encoding="utf-8")
    assert load_llm_settings(gui_project)["api_key"] == "env-secret"


def test_settings_save_under_different_env_base_never_rebinds_saved_key(gui_project, monkeypatch):
    saved, path = _write_llm_config(gui_project)
    env_base = "https://env.example.invalid/v1"
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-secret")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", env_base)
    before = path.read_bytes()
    client = create_app(gui_project).test_client()
    for base_url, api_key in ((env_base, ""), (env_base, "********"), (saved["base_url"], "********")):
        response = client.post("/api/settings", json={
            "provider": "custom", "base_url": base_url,
            "model": "env-model", "api_key": api_key, "image_format": "data_uri",
        })
        assert response.status_code == 400
        assert "重新输入 API Key" in response.get_json()["error"]
        assert "env-secret" not in response.get_data(as_text=True)
        assert path.read_bytes() == before
    assert load_llm_settings(gui_project)["api_key"] == "env-secret"


def test_override_env_save_with_placeholder_uses_saved_key_not_env_key(gui_project, monkeypatch):
    # r896 S2-06：环境变量与 config 都有 Key 时，勾选 override_env 不应再强制重输；
    # 留空/掩码沿用 config 里同 base_url 的 saved-secret（绝不把 env-secret 写盘）。
    saved, path = _write_llm_config(gui_project, override_env=True)
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-secret")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://env.example.invalid/v1")
    client = create_app(gui_project).test_client()
    for api_key in ("", "********"):
        response = client.post("/api/settings", json={
            "provider": "custom", "base_url": saved["base_url"],
            "model": "override-model", "api_key": api_key,
            "image_format": "data_uri", "override_env": True,
        })
        assert response.status_code == 200, response.get_data(as_text=True)
        assert "env-secret" not in response.get_data(as_text=True)
        saved_doc = json.loads(path.read_text(encoding="utf-8"))
        assert _disk_api_key(path) == "saved-secret"
        assert saved_doc["model"] == "override-model"
        assert saved_doc["override_env"] is True
    assert "env-secret" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("api_key", ["", "   ", "********", " ******** "])
def test_connection_test_rejects_placeholder_key_when_base_url_changes(gui_project, monkeypatch, api_key):
    _, path = _write_llm_config(gui_project)
    before = path.read_bytes()
    calls = _record_connections(monkeypatch)
    response = create_app(gui_project).test_client().post("/api/settings/test", json={
        "provider": "custom", "base_url": "https://moved.example.invalid/v1",
        "model": "moved-model", "api_key": api_key,
    })
    assert response.status_code == 400
    assert "重新输入 API Key" in response.get_json()["error"]
    assert calls == []
    assert "saved-secret" not in response.get_data(as_text=True)
    assert path.read_bytes() == before


def test_connection_test_mask_without_saved_key_is_rejected_without_call(gui_project, monkeypatch):
    calls = _record_connections(monkeypatch)
    response = create_app(gui_project).test_client().post("/api/settings/test", json={
        "provider": "custom", "base_url": "https://example.invalid/v1",
        "model": "demo-model", "api_key": "********",
    })
    assert response.status_code == 400
    assert response.get_json()["error"] == "连接失败：请先填写 API Key"
    assert calls == []


def test_connection_test_new_key_sends_only_new_key_to_changed_base(gui_project, monkeypatch):
    _, path = _write_llm_config(gui_project)
    before = path.read_bytes()
    calls = _record_connections(monkeypatch)
    response = create_app(gui_project).test_client().post("/api/settings/test", json={
        "provider": "custom", "base_url": "https://other.example.invalid/v1",
        "model": "other-model", "api_key": "brand-new-key",
    })
    assert response.status_code == 200
    assert len(calls) == 1
    call = calls[0]
    assert call["url"] == "https://other.example.invalid/v1/chat/completions"
    assert call["timeout"] == 15
    assert call["authorization"] == "Bearer brand-new-key"
    assert call["body"]["model"] == "other-model"
    assert "saved-secret" not in response.get_data(as_text=True)
    assert "brand-new-key" not in response.get_data(as_text=True)
    assert path.read_bytes() == before
    assert load_llm_settings(gui_project)["api_key"] == "saved-secret"


def test_connection_test_same_base_blank_or_mask_reuses_saved_key(gui_project, monkeypatch):
    saved, path = _write_llm_config(gui_project)
    before = path.read_bytes()
    calls = _record_connections(monkeypatch)
    client = create_app(gui_project).test_client()
    cases = (
        ("", "saved-model-blank", saved["base_url"]),
        ("********", "saved-model-mask", saved["base_url"] + "/"),
    )
    for api_key, model, base_url in cases:
        response = client.post("/api/settings/test", json={
            "provider": "custom", "base_url": base_url, "model": model, "api_key": api_key,
        })
        assert response.status_code == 200
        call = calls[-1]
        assert call["url"] == saved["base_url"] + "/chat/completions"
        assert call["authorization"] == "Bearer saved-secret"
        assert call["body"]["model"] == model
        assert call["body"]["max_tokens"] == 1
        assert "saved-secret" not in response.get_data(as_text=True)
    assert len(calls) == 2
    # 同 base_url 显式提交新 Key 时，只使用提交的新 Key 做测试，且不落盘。
    response = client.post("/api/settings/test", json={
        "provider": "custom", "base_url": saved["base_url"],
        "model": "submitted-model", "api_key": "submitted-key",
    })
    assert response.status_code == 200
    assert calls[-1]["authorization"] == "Bearer submitted-key"
    assert path.read_bytes() == before


def test_connection_test_uses_effective_key_only_at_effective_base(gui_project, monkeypatch):
    saved, path = _write_llm_config(gui_project)
    before = path.read_bytes()
    env_base = "https://env.example.invalid/v1"
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-secret")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", env_base)
    calls = _record_connections(monkeypatch)
    client = create_app(gui_project).test_client()
    for api_key, model in (("********", "env-model-mask"), ("", "env-model-blank")):
        response = client.post("/api/settings/test", json={
            "provider": "custom", "base_url": env_base, "model": model, "api_key": api_key,
        })
        assert response.status_code == 200
        call = calls[-1]
        assert call["url"] == env_base + "/chat/completions"
        assert call["authorization"] == "Bearer env-secret"
        assert call["body"]["model"] == model
        body = response.get_data(as_text=True)
        assert "env-secret" not in body and "saved-secret" not in body
    assert len(calls) == 2
    # env 生效时，旧保存 Key 所在的 base 和任意新 base 都不能借留空/掩码回退到 Key。
    for base_url in (saved["base_url"], "https://third.example.invalid/v1"):
        response = client.post("/api/settings/test", json={
            "provider": "custom", "base_url": base_url,
            "model": "moved-model", "api_key": "********",
        })
        assert response.status_code == 400
        assert "重新输入 API Key" in response.get_json()["error"]
    assert len(calls) == 2
    assert path.read_bytes() == before


def test_connection_test_does_not_send_saved_key_to_env_base_without_env_key(gui_project, monkeypatch):
    saved, path = _write_llm_config(gui_project)
    before = path.read_bytes()
    env_base = "https://env-base.example.invalid/v1"
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", env_base)
    assert load_llm_settings(gui_project)["base_url"] == env_base
    assert load_llm_settings(gui_project)["api_key"] == "saved-secret"
    calls = _record_connections(monkeypatch)
    client = create_app(gui_project).test_client()
    for base_url, api_key in ((env_base, "********"), (env_base, ""), (saved["base_url"], "********")):
        response = client.post("/api/settings/test", json={
            "provider": "custom", "base_url": base_url,
            "model": "moved-model", "api_key": api_key,
        })
        assert response.status_code == 400
        assert "重新输入 API Key" in response.get_json()["error"]
        assert "saved-secret" not in response.get_data(as_text=True)
    assert calls == []
    assert path.read_bytes() == before
    # 显式提交新 Key 后，才允许测试 env 指定的新端点。
    response = client.post("/api/settings/test", json={
        "provider": "custom", "base_url": env_base,
        "model": "env-model", "api_key": "fresh-key",
    })
    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0]["url"] == env_base + "/chat/completions"
    assert calls[0]["authorization"] == "Bearer fresh-key"
    assert path.read_bytes() == before


def test_report_lookup_does_not_match_partial_sample_ids(gui_project):
    client = create_app(gui_project).test_client()
    sessions = gui_project / "reports" / "sessions"
    for sample_id in ("abc", "abc_extra"):
        folder = sessions / f"20260101_{sample_id}"
        folder.mkdir(parents=True)
        (folder / f"{sample_id}_report.json").write_text(
            json.dumps({"sample_id": sample_id}), encoding="utf-8"
        )
    assert client.get("/api/report/abc").get_json()["sample_id"] == "abc"


def test_gui_script_has_balanced_braces():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    # 仅作快速结构检查；浏览器回归会真正执行这段脚本。
    assert script.count("{") == script.count("}")
    assert script.count("(") == script.count(")")


def test_shelf_audit_prompt_is_visible_but_limited_to_fastpath_findings():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    render_risk = re.search(r"function renderRisk\(f, i\) \{(.*?)\n\}\n\nfunction buildMarkdown", html, re.S).group(1)
    assert "const shelfAudit = f.fastpath === 'shelf_visible_region' && f.label_check_complete === false && f.needs_human_review === true;" in render_risk
    assert '${shelfAudit ? `<details class="banner warn shelf-audit" open>' in render_risk
    assert "证据详情 · Shelf 快通道审计与人审提示" in render_risk
    assert "标签检查不完整，需人工复核，不改变本次 confirmed。" in render_risk
    for field in ("fastpath", "label_check_complete", "needs_human_review",
                  "human_review_reason", "human_review_prompt", "evidence_caveat"):
        assert field in render_risk
    for value in ("${esc(f.fastpath)}", "${esc(f.human_review_reason || '—')}",
                  "${esc(f.human_review_prompt || '—')}", "${esc(f.evidence_caveat || '—')}"):
        assert value in render_risk
    assert '<span class="badge ${stCls}">${esc(STATUS_LABELS[st] || st)}</span>' in render_risk
    # 普通 finding 即使需要人审，也不会进入 shelf 专属审计块或获得额外标签。
    assert "${f.needs_human_review && f.fastpath" not in render_risk
    assert render_risk.count('class="banner warn shelf-audit"') == 1


def test_shelf_audit_fields_are_available_in_risk_finding_dict():
    audit = {
        "fastpath": "shelf_visible_region",
        "label_check_complete": False,
        "needs_human_review": True,
        "human_review_reason": "shelf_fastpath_incomplete_label_check",
        "human_review_prompt": "请核对可见标签/GHS 证据；不改变本次 confirmed。",
        "evidence_caveat": "visible_region_only_not_full_label_or_storage_mechanism_proof",
    }
    row = RiskFinding(risk_type="reagent_management", status="confirmed", **audit).to_dict()
    restored = RiskFinding.from_dict(row).to_dict()
    for key, value in audit.items():
        assert row[key] == value
        assert restored[key] == value

    ordinary = RiskFinding(risk_type="ppe_missing", status="confirmed").to_dict()
    assert ordinary["fastpath"] == ""
    assert ordinary["label_check_complete"] is None
    assert ordinary["needs_human_review"] is False
    assert ordinary["human_review_reason"] == ""
    assert ordinary["human_review_prompt"] == ""
    assert ordinary["evidence_caveat"] == ""


def test_event_refresh_keeps_open_detail_and_review_message():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    load_events = re.search(r"async function loadEvents\(\) \{(.*?)\n\}\n\nfunction renderEvents", html, re.S).group(1)
    assert "closeEventDetail()" not in load_events
    assert "state.selectedEvent && !state.events.some" in load_events
    assert "当前事件已不在当前筛选结果中，仍为你保留详情" in load_events
    assert "复核结果已保存。" in html


def test_stage_is_the_only_drop_handler_and_dropzone_stays_mounted():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert ".dropzone{position:absolute;inset:0;z-index:0;" in html
    assert "#preview{position:absolute;inset:0;z-index:1;" in html
    assert "#fileBar{position:absolute;inset:8px 8px auto;z-index:2;" in html
    assert html.count("stage.addEventListener('drop'") == 1
    assert "dz.addEventListener('drop'" not in html
    assert "$('dropzone').hidden" not in html
    stage_drop = re.search(r"stage\.addEventListener\('drop',e=>\{(.*?)\n  \}\);", html, re.S).group(1)
    assert "e.preventDefault()" in stage_drop
    assert "!$('fileInput').disabled && e.dataTransfer.files.length" in stage_drop
    assert stage_drop.count("setFile(e.dataTransfer.files[0])") == 1
    assert "e.target.closest('#dropzone')" not in stage_drop


def test_tabpanels_synchronize_visibility_and_focusability():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    select_tab = re.search(r"function selectTab\(tab\) \{(.*?)\n\}\n\n/\* ---------------- 事件", html, re.S).group(1)
    assert "p.hidden = !active" in select_tab
    assert "p.setAttribute('aria-hidden', String(!active))" in select_tab
    assert "p.tabIndex = active ? 0 : -1" in select_tab
    assert "t.tabIndex = active ? 0 : -1" in select_tab
    assert 'id="panel-result" role="tabpanel" aria-labelledby="tab-result" aria-hidden="false" class="panel active" tabindex="0"' in html
    inactive_panels = re.findall(r'<div class="panel" id="panel-(?!result)[^"]+"[^>]+>', html)
    assert inactive_panels
    for panel in inactive_panels:
        assert 'aria-hidden="true"' in panel
        assert 'tabindex="-1"' in panel
        assert " hidden>" in panel


def test_event_detail_receives_focus_and_close_restores_opener():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert 'id="eventDetail" style="display:none;" aria-label="事件详情与复核" tabindex="-1"' in html
    open_event = re.search(r"async function openEvent\(eventId\) \{(.*?)\n\}\n\nfunction renderEventDetail", html, re.S).group(1)
    close_event = re.search(r"function closeEventDetail\(restoreFocus = true\) \{(.*?)\n\}\n\nasync function loadEvents", html, re.S).group(1)
    assert "closeEventDetail(false)" in open_event
    assert "eventDetailOpener = opener?.matches('[data-event-open]') ? opener : null" in open_event
    assert "eventDetailOpenerId = eventId" in open_event
    assert "$('eventDetail').focus({preventScroll: true})" in open_event
    assert "$('eventDetail').scrollIntoView" in open_event
    assert "opener?.isConnected" in close_event
    assert ".find(button => button.dataset.eventOpen === openerId)" in close_event
    assert "if (target) target.focus()" in close_event

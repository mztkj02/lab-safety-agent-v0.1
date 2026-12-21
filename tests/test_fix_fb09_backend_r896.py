# -*- coding: utf-8 -*-
"""r896 FB-09 (backend): feedback-tuning HTTP API + independent opt-in preference.

Red tests written before the fix (pre-fix: routes 404, preference unknown -> 400,
and a preview endpoint has no opt-in / provider gate to exercise).
All offline: Flask test_client, temp project, fake LLM object (no network).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")

import server as server_mod  # noqa: E402
import feedback_tuning_r891 as ft  # noqa: E402


# --------------------------------------------------------------------------- helpers
def _project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    for rel in ("ui/index.html", "configs/strategy_current.json", "rules/lab_safety_rules.json",
                "configs/ux_preferences.json", "configs/model_prices_r885.json",
                "configs/ux_copy_r875.json", "configs/prompt_templates.json",
                "configs/feedback_optimizer_r891.json", "configs/llm_profiles.json"):
        src = ROOT / rel
        if src.is_file():
            shutil.copy(src, root / rel)
    cfg = json.loads((root / "configs" / "ux_preferences.json").read_text(encoding="utf-8"))
    cfg.pop("feedback_tuning_optin", None)
    cfg["accuracy_optin"] = False
    (root / "configs" / "ux_preferences.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    (root / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "openai", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "api_key": "",
    }), encoding="utf-8")
    cases = [
        {"report_sample_id": f"s{i}", "original_risk_type": "reagent_management",
         "correct_risk_type": "normal", "reviewer": "auto_dev_loop",
         "created_at": f"2026-11-29 17:{i:02d}:37"}
        for i in range(12)
    ]
    (root / "memory" / "cases.json").write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    return root


def _client(app):
    app.config["TESTING"] = True
    return app.test_client()


def _set_prefs(root: Path, **patch) -> None:
    path = root / "configs" / "ux_preferences.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc.update(patch)
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")


def _snapshot(root: Path) -> dict:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file()
    }


class _FakeLLM:
    def __init__(self):
        self.calls = []

    def complete_json(self, system, user):
        self.calls.append((system, user))
        return {"proposals": [], "no_change_reason": "证据不足，暂不建议改动。"}


_SETTINGS_NO_KEY = {
    "provider": "openai", "base_url": "https://api.openai.com/v1", "model": "fake-model",
    "api_key": "", "image_format": "data_uri", "override_env": False,
}
_SETTINGS_WITH_KEY = dict(_SETTINGS_NO_KEY, api_key="sk-FAKE-r896-secret")


# --------------------------------------------------------------------------- FB-09 preference
def test_fb09_preferences_has_independent_default_off_toggle(tmp_path):
    assert ft.is_optin({}) is False
    import preferences_r885 as prefs_mod

    assert prefs_mod.DEFAULTS.get("feedback_tuning_optin") is False

    root = _project(tmp_path)
    app = server_mod.create_app(root)
    client = _client(app)

    # default response must expose the new field, without enabling anything
    res = client.get("/api/preferences")
    assert res.status_code == 200
    assert res.get_json()["prefs"]["feedback_tuning_optin"] is False

    res = client.post("/api/preferences", json={"patch": {"feedback_tuning_optin": True}})
    assert res.status_code == 200, res.get_data(as_text=True)
    assert res.get_json()["prefs"]["feedback_tuning_optin"] is True
    assert res.get_json()["prefs"]["accuracy_optin"] is False

    res = client.post("/api/preferences/reset")
    assert res.status_code == 200
    assert res.get_json()["prefs"]["feedback_tuning_optin"] is False


# --------------------------------------------------------------------------- preview: opt-in gate + no model
def test_fb09_preview_disabled_by_default_and_accuracy_optin_is_not_consent(tmp_path, monkeypatch):
    root = _project(tmp_path)
    _set_prefs(root, accuracy_optin=True)  # deliberately NOT feedback_tuning_optin
    app = server_mod.create_app(root)
    client = _client(app)

    def forbidden(*args, **kwargs):
        raise AssertionError("preview must not read feedback when not opted in")

    monkeypatch.setattr(ft, "_load_feedback_with_diag", forbidden)

    res = client.get("/api/feedback-tuning/preview")
    assert res.status_code == 200, res.get_data(as_text=True)
    d = res.get_json()
    assert d["ok"] is True and d["enabled"] is False and d["status"] == "not_enabled"
    assert d["local_only"] is True and d["applied"] is False
    assert d["optin"]["effective"] is False
    assert d["optin"]["accuracy_optin"] is True
    # preferences adds the independent default false, so the rule is the
    # dedicated switch (with an explicit false value) rather than a fallback.
    assert d["optin"]["rule"] == "feedback_tuning_optin"
    assert d["stats"] == {} and d["threshold_suggestions"] == []
    assert d["exemplars"] == {"positive": [], "negative": []}
    assert d["preview_only"] is True and d["draft_endpoint"] == "/api/feedback-tuning/draft"

    res = client.post("/api/feedback-tuning/draft", json={})
    assert res.status_code == 403, res.get_data(as_text=True)
    body = res.get_json()
    assert body["ok"] is False and body["error_code"] == "feedback_tuning_not_enabled"


def test_fb09_preview_enabled_is_read_only_and_sanitized(tmp_path, monkeypatch):
    root = _project(tmp_path)
    _set_prefs(root, feedback_tuning_optin=True)
    # A dummy key in the config must never leak into a preview response.
    (root / "configs" / "llm_config.json").write_text(json.dumps(dict(
        _SETTINGS_WITH_KEY, api_key="sk-FAKE-r896-preview-secret")), encoding="utf-8")

    import llm as llm_mod

    def forbidden_model(*args, **kwargs):
        raise AssertionError("GET preview must not construct/call a model")

    monkeypatch.setattr(llm_mod, "build_vision_llm", forbidden_model)
    app = server_mod.create_app(root)
    client = _client(app)
    before = _snapshot(root)

    res = client.get("/api/feedback-tuning/preview")
    assert res.status_code == 200, res.get_data(as_text=True)
    d = res.get_json()
    assert d["ok"] is True and d["enabled"] is True and d["status"] == "ok"
    assert d["preview_only"] is True and d["applied"] is False and d["local_only"] is True
    assert set(d) >= {"stats", "exemplars", "threshold_suggestions", "warnings", "optin"}
    assert d["stats"]["n_records"] == 12
    assert d["exemplars"] == {"positive": [], "negative": d["exemplars"]["negative"]}
    assert any("自动回路" in w and "不是人工复核" in w for w in d["warnings"])
    assert d["ai"] == {"skipped": True, "reason": "preview_only"}
    assert not any("未接入统筹调度AI" in w for w in d["warnings"])
    text = res.get_data(as_text=True)
    assert "sk-FAKE-r896-preview-secret" not in text
    assert str(root) not in text
    assert _snapshot(root) == before, "preview must not write prompt/config/threshold/prefs"


def test_fb09_preview_rejects_bad_params_with_400(tmp_path):
    root = _project(tmp_path)
    _set_prefs(root, feedback_tuning_optin=True)
    app = server_mod.create_app(root)
    client = _client(app)
    for query in ("min_n=0", "min_n=abc", "max_n=-1", "max_n=101", "min_n=1.5"):
        res = client.get(f"/api/feedback-tuning/preview?{query}")
        assert res.status_code == 400, (query, res.get_data(as_text=True))
        assert res.get_json()["ok"] is False
        assert res.get_json().get("error_code") == "invalid_feedback_tuning_request"


# --------------------------------------------------------------------------- draft: bad input + provider gate
def test_fb09_draft_rejects_bad_input_with_400(tmp_path):
    root = _project(tmp_path)
    _set_prefs(root, feedback_tuning_optin=True)
    app = server_mod.create_app(root)
    client = _client(app)
    res = client.post("/api/feedback-tuning/draft", data="not json", content_type="text/plain")
    assert res.status_code == 400
    assert res.get_json()["ok"] is False and res.get_json()["error_code"] == "invalid_feedback_tuning_request"
    for body in ({"min_n": "10"}, {"min_n": True}, {"min_n": 0}, {"max_n": 101},
                 {"unknown_field": 1}, {"prompt_text": "hack"},
                 {"write": True}, {"apply": True}):
        res = client.post("/api/feedback-tuning/draft", json=body)
        assert res.status_code == 400, (body, res.get_data(as_text=True))
        assert res.get_json()["ok"] is False and res.get_json()["error_code"] == "invalid_feedback_tuning_request"


def test_fb09_draft_requires_configured_provider_without_calling_model(tmp_path, monkeypatch):
    root = _project(tmp_path)
    _set_prefs(root, feedback_tuning_optin=True)
    # r896 PF-06: provider selection is now orchestrator-profile based; no eligible profile.
    monkeypatch.setattr(ft, "build_orchestrator_llm_call",
                        lambda *_a, **_k: (None, {"status": "no_orchestrator_profile", "reason": "none"}))
    monkeypatch.setattr(server_mod, "load_llm_settings",
                        lambda _root=None: dict(_SETTINGS_NO_KEY))
    import llm as llm_mod

    def forbidden_model(*args, **kwargs):
        raise AssertionError("no provider -> must not build a model")

    monkeypatch.setattr(llm_mod, "build_vision_llm", forbidden_model)
    app = server_mod.create_app(root)
    client = _client(app)
    res = client.post("/api/feedback-tuning/draft", json={})
    assert res.status_code == 400, res.get_data(as_text=True)
    d = res.get_json()
    assert d["ok"] is False and d["error_code"] == "feedback_tuning_provider_unavailable"
    assert d["enabled"] is True


# --------------------------------------------------------------------------- draft: opt-in + provider -> pending, no writes
def test_fb09_draft_with_optin_and_provider_returns_pending_draft_and_never_writes(tmp_path, monkeypatch):
    root = _project(tmp_path)
    _set_prefs(root, feedback_tuning_optin=True)
    monkeypatch.setattr(server_mod, "load_llm_settings",
                        lambda _root=None: dict(_SETTINGS_WITH_KEY))
    fake = _FakeLLM()
    import llm as llm_mod

    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda settings: fake)
    # r896 PF-06: the draft route now consumes an orchestrator-profile llm_call (fake, no network).
    monkeypatch.setattr(
        ft, "build_orchestrator_llm_call",
        lambda *_a, **_k: (
            lambda system_prompt, user_prompt: fake.complete_json(system_prompt, user_prompt),
            {"status": "ready", "profile_id": "fake-orch", "provider": "fake", "model": "fake-model"},
        ),
    )
    app = server_mod.create_app(root)
    client = _client(app)
    before = _snapshot(root)

    res = client.post("/api/feedback-tuning/draft", json={"min_n": 10, "max_n": 6})
    assert res.status_code == 200, res.get_data(as_text=True)
    d = res.get_json()
    assert d["ok"] is True and d["enabled"] is True and d["applied"] is False
    assert d["pending_confirmation"] is True and d["preview_only"] is False
    assert d["ai"]["skipped"] is False and d["proposals"] == []
    assert d["rationale"]
    assert len(fake.calls) == 1
    text = res.get_data(as_text=True)
    assert "sk-FAKE-r896-secret" not in text
    assert str(root) not in text
    assert _snapshot(root) == before, "draft endpoint must not write/apply prompt, threshold or config"

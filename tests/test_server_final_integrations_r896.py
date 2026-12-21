"""r896 server final integrations: PT-04 / PF-06 / PF-03 / clear saved API key."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server as server_mod  # noqa: E402
from server import create_app  # noqa: E402
from test_ui_wave2_r892 import _make_project  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL"):
        monkeypatch.delenv(key, raising=False)
    yield


def test_pt04_analyze_accepts_template_id_and_reports_provenance(tmp_path):
    project = _make_project(tmp_path)
    shutil.copy(ROOT / "configs" / "prompt_templates.json",
                project / "configs" / "prompt_templates.json")
    client = create_app(project).test_client()
    listing = client.get("/api/prompt_templates?full=1").get_json()
    assert listing["pipeline_wired"] is True
    builtin = next(t for t in listing["templates"] if t.get("builtin") and t.get("task") == "risk")
    saved = client.post("/api/prompt_templates", json={
        "name": "PT04 Server 回归", "task": "risk", "text": builtin["text"],
    })
    assert saved.status_code == 200, saved.get_data(as_text=True)
    tid = saved.get_json()["id"]
    image = (ROOT / "data" / "dev" / "ppe_example.jpg").read_bytes()
    base_data = {"scenario": "chemistry_lab", "mock": "true"}

    ok = client.post("/api/analyze", data={
        "file": (io.BytesIO(image), "ppe_example.jpg"), "template_id": tid, **base_data,
    }, content_type="multipart/form-data")
    assert ok.status_code == 200, ok.get_data(as_text=True)[:800]
    payload = ok.get_json()
    meta = (payload.get("config") or {}).get("prompt_template")
    assert meta, "report.config.prompt_template missing"
    assert meta["id"] == tid and meta["version"]
    assert meta["sha256"] == hashlib.sha256(builtin["text"].encode("utf-8")).hexdigest()
    raw = ok.get_data(as_text=True)
    assert "prompt_template_path" not in raw
    assert str(project / "configs" / "prompt_templates.json") not in raw

    # missing template is a client error, never a 500.
    bad = client.post("/api/analyze", data={
        "file": (io.BytesIO(image), "ppe_example.jpg"), "template_id": "user_does_not_exist_pt04",
        **base_data,
    }, content_type="multipart/form-data")
    assert bad.status_code == 400
    assert bad.get_json()["ok"] is False

    # no template_id keeps the old path: no prompt_template provenance is added.
    plain = client.post("/api/analyze", data={
        "file": (io.BytesIO(image), "ppe_example.jpg"), **base_data,
    }, content_type="multipart/form-data")
    assert plain.status_code == 200, plain.get_data(as_text=True)[:800]
    assert "prompt_template" not in (plain.get_json().get("config") or {})


def test_pf06_feedback_draft_uses_orchestrator_profile_and_none_is_400(tmp_path, monkeypatch):
    import feedback_tuning_r891 as ft
    import model_profiles_r888 as mp
    from test_p2_pf06_feedback_orchestrator import _valid_payload, _write_cases

    project = _make_project(tmp_path)
    pref_path = project / "configs" / "ux_preferences.json"
    prefs = json.loads(pref_path.read_text(encoding="utf-8"))
    prefs["feedback_tuning_optin"] = True
    pref_path.write_text(json.dumps(prefs, ensure_ascii=False), encoding="utf-8")
    _write_cases(project)
    mp.add_profile(
        "orch-test", "openai", "https://api.example.test/v1", "model-orch",
        api_key="sk-FAKE-pf06-orchestrator", tasks="orchestrator",
        path=project / "configs" / "llm_profiles.json",
        config_path=project / "configs" / "llm_config.json", id="orch-test",
    )
    seen: list[str] = []
    calls: list[tuple[str, str]] = []

    class FakeClient:
        def complete_json(self, system_prompt, user_prompt):
            calls.append((system_prompt, user_prompt))
            return json.dumps(_valid_payload(), ensure_ascii=False)

    def fake_build(profile, **kwargs):
        seen.append(profile["id"])
        return FakeClient()

    monkeypatch.setattr(mp, "build_llm_callable", fake_build)
    client = create_app(project).test_client()
    r = client.post("/api/feedback-tuning/draft", json={
        "min_n": 1, "max_n": 2, "profile_id": "orch-test",
    })
    assert r.status_code == 200, r.get_data(as_text=True)[:1000]
    draft = r.get_json()
    assert draft["ok"] is True and draft["applied"] is False
    assert draft["provider"]["profile_id"] == "orch-test"
    assert draft["provider"]["status"] == "ready"
    assert seen == ["orch-test"]
    assert len(calls) == 1
    text = r.get_data(as_text=True)
    assert "sk-FAKE-pf06-orchestrator" not in text

    # no eligible orchestrator profile -> safe 400 provider_unavailable (no old direct fallback).
    miss = client.post("/api/feedback-tuning/draft", json={
        "min_n": 1, "max_n": 2, "profile_id": "no-such-orch",
    })
    assert miss.status_code == 400
    assert miss.get_json()["error_code"] == "feedback_tuning_provider_unavailable"
    assert len(calls) == 1


def test_pf03_settings_save_writes_encrypted_key_from_first_disk_write(tmp_path, monkeypatch):
    from secret_store_r896 import looks_like_protected_secret, unprotect_secret
    import llm as llm_mod

    # Make the legacy read-time plaintext→cipher migration a no-op.  This makes the test
    # fail on the old server (which persisted plaintext and only converted it on the next
    # GET); it must pass because the save path itself encrypts before the first disk write.
    monkeypatch.setattr(llm_mod, "_migrate_plaintext_llm_config_key", lambda *a, **k: None)

    project = _make_project(tmp_path)
    client = create_app(project).test_client()
    secret = "sk-FAKE-pf03-marker-0123456789"
    r = client.post("/api/settings", json={
        "provider": "custom", "base_url": "https://example.invalid/v1", "model": "pf03-model",
        "api_key": secret, "image_format": "data_uri", "override_env": False,
    })
    assert r.status_code == 200, r.get_data(as_text=True)
    cfg_path = project / "configs" / "llm_config.json"
    raw_text = cfg_path.read_text(encoding="utf-8")
    assert secret not in raw_text
    doc = json.loads(raw_text)
    assert doc["api_key"] and doc["api_key"] != secret
    assert looks_like_protected_secret(doc["api_key"])
    assert unprotect_secret(doc["api_key"], account="llm_config") == secret
    tmp = cfg_path.with_suffix(".json.tmp")
    assert not tmp.exists() or secret not in tmp.read_text(encoding="utf-8")
    view = client.get("/api/settings").get_json()["settings"]
    assert view["has_api_key"] is True and view["has_saved_key"] is True
    assert secret not in json.dumps(view) and view["api_key"] == "********"


def test_ui2_09_clear_saved_api_key_post_delete_safe_idempotent_and_reconfigurable(tmp_path, monkeypatch):
    project = _make_project(tmp_path)
    client = create_app(project).test_client()
    key1 = "sk-FAKE-clear-marker-111111"
    body = {"provider": "custom", "base_url": "https://example.invalid/v1", "model": "clear-model",
            "api_key": key1, "image_format": "data_uri", "override_env": False}
    r = client.post("/api/settings", json=body)
    assert r.status_code == 200, r.get_data(as_text=True)
    assert client.get("/api/settings").get_json()["settings"]["has_saved_key"] is True

    cleared = client.post("/api/settings/clear_api_key")
    assert cleared.status_code == 200, cleared.get_data(as_text=True)
    cd = cleared.get_json()
    assert cd["ok"] is True and cd["cleared"] is True and cd["had_saved_key"] is True
    assert key1 not in cleared.get_data(as_text=True)
    view = client.get("/api/settings").get_json()["settings"]
    assert view["has_saved_key"] is False and view["has_api_key"] is False and view["api_key"] == ""
    disk = json.loads((project / "configs" / "llm_config.json").read_text(encoding="utf-8"))
    assert disk["api_key"] == "" and disk["model"] == "clear-model" and disk["base_url"] == body["base_url"]

    # env key is separate: clearing saved config key must not unset the environment or be reported as saved.
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "env-keep-marker")
    view = client.get("/api/settings").get_json()["settings"]
    assert view["has_saved_key"] is False and view["has_api_key"] is True and view["key_source"] == "env"
    assert "env-keep-marker" not in json.dumps(view)
    again = client.post("/api/settings/clear_api_key")
    assert again.status_code == 200 and again.get_json()["cleared"] is False
    monkeypatch.delenv("SAFETY_LLM_API_KEY", raising=False)

    # still reconfigurable: save a new key, then use the DELETE alias.
    key2 = "sk-FAKE-clear-marker-222222"
    r2 = client.post("/api/settings", json={**body, "api_key": key2})
    assert r2.status_code == 200, r2.get_data(as_text=True)
    assert client.get("/api/settings").get_json()["settings"]["has_saved_key"] is True
    d = client.delete("/api/settings/api_key")
    assert d.status_code == 200 and d.get_json()["cleared"] is True
    assert key2 not in d.get_data(as_text=True)
    assert client.get("/api/settings").get_json()["settings"]["has_saved_key"] is False
    # not a destructive generic data endpoint; only credential file key is emptied.
    assert json.loads((project / "configs" / "llm_config.json").read_text(encoding="utf-8"))["model"] == "clear-model"

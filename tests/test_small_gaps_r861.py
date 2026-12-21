"""Regression tests for r861 small gaps: check_env .env support + configurable strict_v2 root."""
from __future__ import annotations

import importlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

_LLM_ENV = ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT")


def _load_check_env():
    spec = importlib.util.spec_from_file_location("check_env_r861", SCRIPTS / "check_env.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def test_check_env_helpers_follow_src_llm_precedence(monkeypatch, tmp_path):
    for name in _LLM_ENV:
        monkeypatch.delenv(name, raising=False)
    mod = _load_check_env()

    env_file = tmp_path / ".env"
    env_file.write_text(
        "SAFETY_LLM_API_KEY=fake-key-for-r861-test-only\n"
        "SAFETY_LLM_BASE_URL=https://example.invalid/v4\n"
        "SAFETY_LLM_MODEL=dotenv-model\n",
        encoding="utf-8",
    )
    # 已存在的环境变量优先，不被 .env 覆盖（与 src.llm.load_env_file 一致）
    monkeypatch.setenv("SAFETY_LLM_MODEL", "env-wins-model")
    assert mod.load_env_file(env_file) == 2

    settings = mod.resolve_settings({
        "api_key": "", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "override_env": False,
    })
    assert settings["api_key"] == "fake-key-for-r861-test-only"
    assert settings["base_url"] == "https://example.invalid/v4"
    assert settings["model"] == "env-wins-model"
    assert mod.key_source(settings, {"api_key": "", "override_env": False}) == ".env / 环境变量"

    # override_env=True 时，保存的 config 优先
    saved = {"api_key": "config-key-for-r861-test-only",
             "base_url": "https://config.invalid/v1", "model": "config-model", "override_env": True}
    settings2 = mod.resolve_settings(saved)
    assert settings2["api_key"] == "config-key-for-r861-test-only"
    assert settings2["model"] == "config-model"
    assert mod.key_source(settings2, saved) == "configs/llm_config.json"


def test_check_env_script_reads_dotenv_without_printing_value(tmp_path):
    """Reproduce the QA contradiction: empty llm_config.json + key only in .env."""
    project = tmp_path / "proj"
    (project / "scripts").mkdir(parents=True)
    (project / "configs").mkdir()
    shutil.copyfile(SCRIPTS / "check_env.py", project / "scripts" / "check_env.py")
    (project / "configs" / "llm_config.json").write_text(json.dumps({
        "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini",
        "api_key": "", "override_env": False,
    }), encoding="utf-8")
    fake_key = "fake-key-r861-do-not-print-0123456789"
    (project / ".env").write_text(
        f"SAFETY_LLM_API_KEY={fake_key}\n"
        "SAFETY_LLM_BASE_URL=https://example.invalid/v4\n"
        "SAFETY_LLM_MODEL=dotenv-model\n",
        encoding="utf-8",
    )

    env = {k: v for k, v in os.environ.items() if not k.startswith("SAFETY_LLM_")}
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, str(project / "scripts" / "check_env.py")],
        cwd=project, env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120,
    )
    out = proc.stdout
    assert proc.returncode == 0, proc.stderr
    assert "[OK] API Key 已配置" in out
    assert "API Key 为空" not in out
    assert fake_key not in out
    assert "dotenv-model" in out
    assert "来源：.env / 环境变量" in out


def test_strict_v2_root_is_configurable(monkeypatch, tmp_path):
    guard = importlib.import_module("prelabel_guard")
    monkeypatch.delenv("SAFETY_STRICT_V2_ROOT", raising=False)
    assert guard.resolve_strict_v2_root() == guard.DEFAULT_STRICT_V2_ROOT

    from_env = tmp_path / "strict_from_env"
    monkeypatch.setenv("SAFETY_STRICT_V2_ROOT", str(from_env))
    assert guard.resolve_strict_v2_root() == from_env

    explicit = tmp_path / "strict_explicit"
    assert guard.resolve_strict_v2_root(explicit) == explicit


def test_example_configs_are_redacted_and_loadable():
    for name in ("fusion_sources.example.json", "model_registry.example.json"):
        text = (ROOT / "configs" / name).read_text(encoding="utf-8")
        data = json.loads(text)
        assert data["schema_version"] == 1
        assert "notes" in data
        assert "XHHinfo" not in text
        assert "D:/XHHinfo" not in text and "D:\\XHHinfo" not in text

    fusion = json.loads((ROOT / "configs" / "fusion_sources.example.json").read_text(encoding="utf-8"))
    for source in fusion["sources"]:
        for weight in source.get("weights_paths", []):
            assert not Path(weight).is_absolute(), weight
    registry = json.loads((ROOT / "configs" / "model_registry.example.json").read_text(encoding="utf-8"))
    for model in registry["models"]:
        for weight in model.get("weights_paths", []):
            assert not Path(weight).is_absolute(), weight

"""r896 审计修复回归：LLM-01/02/03/04 + PT-01。

先写为红灯测试，再在 src/llm.py / src/dispatcher_llm_r884.py / src/prompt_templates.py 做最小修复。
所有模型调用均为假后端/假 client，不联网。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import llm as llm_mod  # noqa: E402
import dispatcher_llm_r884 as dl  # noqa: E402
import model_dispatcher_r880 as md  # noqa: E402
import prompt_templates as pt  # noqa: E402


_SETTINGS = {
    "provider": "openai", "base_url": "https://cloud.invalid/v1",
    "model": "cloud-v1", "api_key": "fake-key", "image_format": "data_uri",
}


def _img(tmp_path: Path, name: str = "a.jpg") -> Path:
    p = tmp_path / name
    p.write_bytes(b"fake-image")
    return p


def _scripted(name: str, *, model: str, script: list[dict], kind: str = "api"):
    return md._ScriptedBackend(name, model=model, kind=kind, script=script)


# --------------------------------------------------------------------------- LLM-01

def test_routing_summary_is_per_run_and_resets_sticky_fallback(tmp_path):
    """同一 DispatcherLLM 连续两次 analyze：每次 routing_summary 只含本轮，并清空窗口。"""
    primary = _scripted("primary", model="m-primary", script=[
        {"ok": False, "error_kind": "rate_limit", "error": "HTTP 429"},
        {"ok": True, "data": {"ok": "primary"}, "usage": {"prompt_tokens": 10, "completion_tokens": 5}},
    ])
    backup = _scripted("backup", model="m-backup", script=[
        {"ok": True, "data": {"ok": "backup"}, "usage": {"prompt_tokens": 30, "completion_tokens": 7}},
        {"ok": True, "data": {"ok": "backup-again"}, "usage": {"prompt_tokens": 99, "completion_tokens": 99}},
    ])
    # 本测试验证的是「按轮汇总」；把 r896 的健康冷却设为 0，避免 primary 首次 429 后在第二次
    # 调用被熔断（那是 MD-06 的独立行为，不是本轮 routing_summary 的范围）。
    llm = dl.DispatcherLLM(
        settings=_SETTINGS, policy="api_only", max_attempts=2,
        dispatcher=md.Dispatcher([primary, backup], policy="api_only", max_attempts=2,
                                 failure_cooldown_s=0),
    )
    img = _img(tmp_path)

    assert llm.analyze_images("p", [img], task="perception") == {"ok": "backup"}
    first = llm.routing_summary()
    assert first["calls"] == 1 and first["attempts_total"] == 2
    assert first["fallback_used"] is True and first["model_used"] == "m-backup"
    assert len(first["usage_log"]) == 1 and first["usage"]["total_tokens"] == 37
    assert len(first["routing_log"]) == 1
    # 读后窗口清空，下一轮从零开始（总调用计数 calls 保留为累计值）
    assert llm.routing_logs == [] and llm.usage_log == []
    assert llm._usage_totals == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    assert llm.calls == 1

    # 本测试只验证 routing 窗口；把 MD-06 的健康冷却结果归零，第二轮重新由 primary 开始。
    primary.health = backup.health = "unknown"
    assert llm.analyze_images("p", [img], task="perception") == {"ok": "primary"}
    second = llm.routing_summary()
    assert second["calls"] == 1 and second["attempts_total"] == 1
    assert second["fallback_used"] is False and second["fallback_calls"] == 0
    assert second["failed_calls"] == 0 and second["ok"] is True
    assert second["model_used"] == "m-primary"
    assert len(second["usage_log"]) == 1 and second["usage"]["total_tokens"] == 15
    assert len(second["routing_log"]) == 1
    assert llm.calls == 2  # calls 仍是对象生命周期累计值


def test_routing_summary_without_new_call_is_empty(tmp_path):
    one = _scripted("one", model="m1", script=[
        {"ok": True, "data": {"ok": True}, "usage": {"prompt_tokens": 3, "completion_tokens": 2}},
    ])
    llm = dl.DispatcherLLM(settings=_SETTINGS, policy="api_only", backends=[one])
    llm.analyze_images("p", [_img(tmp_path)], task="perception")
    assert llm.routing_summary()["calls"] == 1
    empty = llm.routing_summary()
    assert empty["calls"] == 0 and empty["attempts_total"] == 0
    assert empty["usage_log"] == [] and empty["usage"]["total_tokens"] == 0
    assert empty["ok"] is True and empty["model_used"] is None


# --------------------------------------------------------------------------- LLM-02

def test_extract_json_prefers_last_fenced_block():
    text = (
        "先给一个示例（不是答案）：\n```json\n{\"example\": 1}\n```\n"
        "最终答案：\n```json\n{\"findings\": [{\"risk_type\": \"spill_or_obstruction\"}]}\n```\n"
        "以上。"
    )
    data = llm_mod.extract_json(text)
    assert "findings" in data and data["findings"][0]["risk_type"] == "spill_or_obstruction"
    assert "example" not in data


# --------------------------------------------------------------------------- LLM-03

class _MultiClient:
    def __init__(self):
        self.calls: list[tuple[str, int, str]] = []

    def analyze_images(self, prompt, paths, task="perception"):
        self.calls.append((prompt, len(paths), task))
        return {"scene_description": "fake multi", "findings": []}


class _MultiBackend(md.VisionBackend):
    """有实际 multi-image client 的假后端；make_client 记录是否被策略选中。"""

    def __init__(self, name: str, model: str, *, kind: str = "api", base_url: str | None = None):
        if kind == "local" and base_url is None:
            base_url = "http://127.0.0.1:11434/v1"
        super().__init__(name, model, base_url=base_url)
        self.kind = kind
        self.client = _MultiClient()
        self.make_client_calls = 0

    def make_client(self):
        self.make_client_calls += 1
        return self.client


def test_multi_image_local_only_uses_allowed_local_backend(tmp_path, monkeypatch):
    cloud = _MultiBackend("cloud", "cloud-m", kind="api")
    local = _MultiBackend("local", "local-m", kind="local")
    llm = dl.DispatcherLLM(settings=_SETTINGS, policy="local_only", backends=[cloud, local])

    calls: list[dict] = []

    def _forbidden_cloud_client(*args, **kwargs):
        calls.append(kwargs)
        raise AssertionError("local_only 不应构造 settings/云端客户端")

    # 旧实现的 _build_direct_client 走全局 OpenAICompatibleVisionLLM(settings=cloud)；
    # 把它替换成断言，红灯时不会真的发出网络请求。
    monkeypatch.setattr(dl, "OpenAICompatibleVisionLLM", _forbidden_cloud_client)
    monkeypatch.setattr(llm_mod, "OpenAICompatibleVisionLLM", _forbidden_cloud_client)

    out = llm.analyze_images("look", [_img(tmp_path, "a.jpg"), _img(tmp_path, "b.jpg")], task="perception")
    assert out["scene_description"] == "fake multi"
    assert calls == []
    assert cloud.make_client_calls == 0 and local.make_client_calls == 1
    assert local.client.calls == [("look", 2, "perception")]
    summary = llm.routing_summary()
    assert summary["routing_log"][0]["mode"] == "direct_multi_image"
    assert summary["routing_log"][0]["chosen"] == "local"
    assert summary["model_used"] == "local-m"


def test_multi_image_local_only_without_local_candidate_fails_closed(tmp_path, monkeypatch):
    cloud = _MultiBackend("cloud", "cloud-m", kind="api")
    llm = dl.DispatcherLLM(settings=_SETTINGS, policy="local_only", backends=[cloud])
    constructed: list[dict] = []

    class _CloudClient:
        def analyze_images(self, prompt, paths, task="perception"):
            return {"should_not": "happen"}

    def _fake_cloud_ctor(*args, **kwargs):
        constructed.append(kwargs)
        return _CloudClient()

    monkeypatch.setattr(dl, "OpenAICompatibleVisionLLM", _fake_cloud_ctor)
    monkeypatch.setattr(llm_mod, "OpenAICompatibleVisionLLM", _fake_cloud_ctor)

    with pytest.raises(dl.LLMCallError) as err:
        llm.analyze_images("look", [_img(tmp_path, "a.jpg"), _img(tmp_path, "b.jpg")], task="perception")
    assert "human_review" in str(err.value)
    assert constructed == []  # 犯错：即使用 settings 云端也不得构造
    assert cloud.make_client_calls == 0


# --------------------------------------------------------------------------- LLM-04

@pytest.mark.parametrize("bad", ["local-only", "local_olny", "cloud-first", "local"])
def test_invalid_policy_raises_instead_of_falling_back_to_auto(bad):
    with pytest.raises(ValueError, match="支持"):
        dl.normalize_policy(bad)
    with pytest.raises(ValueError, match="支持"):
        dl.DispatcherLLM(settings=_SETTINGS, policy=bad, backends=[])


@pytest.mark.parametrize("blank", [None, "", "   "])
def test_policy_defaults_only_when_blank_or_missing(blank):
    assert dl.normalize_policy(blank) == "auto"


def test_invalid_policy_env_fails_closed(monkeypatch):
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH_POLICY", "local-only")
    with pytest.raises(ValueError, match="支持"):
        dl.DispatcherLLM(settings=_SETTINGS, backends=[])


# --------------------------------------------------------------------------- PT-01

def test_new_same_name_template_is_rejected_without_overwriting(tmp_path):
    store = tmp_path / "prompt_templates.json"
    first = pt.save_user_template("Mine", "risk", "ORIGINAL", path=store)
    before = store.read_bytes()

    with pytest.raises(pt.PromptTemplateError) as err:
        pt.save_user_template("  mine  ", "bbox", "REPLACEMENT", path=store)

    assert "同名" in str(err.value)
    assert store.read_bytes() == before, "冲突失败不得改盘/不写 .bak"
    assert pt.get_template(first["id"], path=store)["text"] == "ORIGINAL"
    assert len(pt.load_store(path=store)["user_templates"]) == 1


def test_explicit_template_id_still_updates_same_name_self(tmp_path):
    store = tmp_path / "prompt_templates.json"
    first = pt.save_user_template("Mine", "risk", "ORIGINAL", path=store)
    updated = pt.save_user_template(
        "mine", "bbox", "REPLACEMENT", template_id=first["id"], path=store,
    )
    assert updated["id"] == first["id"] and updated["created"] is False
    assert updated["text"] == "REPLACEMENT"
    assert len(pt.load_store(path=store)["user_templates"]) == 1


def test_explicit_copy_name_conflict_does_not_overwrite(tmp_path):
    store = tmp_path / "prompt_templates.json"
    shutil.copyfile(ROOT / "configs" / "prompt_templates.json", store)
    first = pt.copy_builtin_to_user("bbox_gemini_norm", name="Gemini 小样本", path=store)
    original = pt.get_template(first["id"], path=store)["text"]
    before = store.read_bytes()

    with pytest.raises(pt.PromptTemplateError) as err:
        pt.copy_builtin_to_user("risk_v31_default", name=" gemini  小样本 ", path=store)

    assert "同名" in str(err.value)
    assert store.read_bytes() == before
    assert pt.get_template(first["id"], path=store)["text"] == original
    assert len(pt.load_store(path=store)["user_templates"]) == 1

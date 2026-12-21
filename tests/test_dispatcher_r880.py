"""r880：统一模型调度器（``src/model_dispatcher_r880.py``）单测。

全部用假后端（脚本化回放），**不发任何网络请求、不烧 token**。真实链路证据见
``reports/fusion/qa/dispatcher_r880_smoke.json``（本机 Ollama + 云端 API 各真调一次）。

覆盖：
1. 后端统一接口（OpenAI 兼容 / Anthropic / Ollama 端点）的请求构造、错误分类、防 key 回显；
2. 调度：首试成功、429 后降级成功、全失败转人审、候选预算、单候选、空后端、策略过滤与排序；
3. 留痕：routing_log 字段、哈希链台账追加/复算/防篡改；
4. 单模型场景演算（``demo_single_model_mode``）——「只配 1 个 API 也能调度」的算据。
"""

from __future__ import annotations

import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src",):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import model_dispatcher_r880 as md  # noqa: E402

SECRET = "sk-r880-should-never-appear"


# ---------------------------------------------------------------------------
# 假后端 / 假 client
# ---------------------------------------------------------------------------


def scripted(name: str = "fake_api", kind: str = "api", **kwargs):
    """脚本化后端：按顺序回放 call_vision 结果。"""
    return md._ScriptedBackend(name, kind=kind, **kwargs)


def ok_backend(name: str = "a", **kwargs):
    if kwargs.get("kind") == "local":
        # r896 MD-01：kind=local 必须同时给出真正 loopback 的 base_url 才算本机候选。
        kwargs.setdefault("base_url", "http://127.0.0.1:11434/v1")
    return scripted(name, script=[{"ok": True, "text": "画面未见明显隐患", "latency_s": 0.12}], **kwargs)


def fail_backend(name: str = "b", error_kind: str = "rate_limit", **kwargs):
    return scripted(
        name,
        script=[{"ok": False, "error_kind": error_kind, "error": f"HTTP 429: too many requests ({name})"}],
        **kwargs,
    )


class FakeOpenAIClient:
    """冒充 ``OpenAICompatibleVisionLLM`` 的实例（只用到 _post / _content / 属性）。"""

    def __init__(self, text: str = "模型正文", usage: dict | None = None, raise_exc: BaseException | None = None):
        self.image_format = "data_uri"
        self.max_tokens = 0
        self.reasoning_effort = ""
        self.text = text
        self.usage = usage or {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}
        self.raise_exc = raise_exc
        self.calls: list[dict] = []

    def _post(self, messages, response_format=True, temperature=None):
        if self.raise_exc:
            raise self.raise_exc
        self.calls.append(
            {"messages": messages, "response_format": response_format, "temperature": temperature,
             "max_tokens": self.max_tokens, "reasoning_effort": self.reasoning_effort}
        )
        return {"choices": [{"message": {"content": self.text}}], "usage": self.usage}

    @staticmethod
    def _content(data):
        return data["choices"][0]["message"]["content"] or ""


class FakeAnthropicClient(FakeOpenAIClient):
    """冒充 ``AnthropicVisionLLM``：响应是 content block 数组。"""

    def _post(self, messages, system=None, temperature=None):
        if self.raise_exc:
            raise self.raise_exc
        self.calls.append({"messages": messages, "system": system, "max_tokens": self.max_tokens})
        return {"content": [{"type": "text", "text": self.text}], "usage": self.usage}


class BoomBackend(md.VisionBackend):
    """call_vision 直接抛异常的后端：验证调度器边界不外泄异常。"""

    def __init__(self, name: str = "boom") -> None:
        super().__init__(name, "boom-model")

    def call_vision(self, image, prompt, max_tokens=None, expect_json=False):
        raise RuntimeError("HTTP 503: upstream exploded")


def image_file(tmp_path: Path, name: str = "frame.jpg") -> Path:
    path = tmp_path / name
    path.write_bytes(b"\xff\xd8\xff\xe0 fake-jpeg-bytes")
    return path


# ---------------------------------------------------------------------------
# 1. 后端统一接口
# ---------------------------------------------------------------------------


def test_describe_policy_every_policy_and_unknown():
    for policy in md.POLICIES:
        hint = md.describe_policy(policy)
        assert isinstance(hint, str) and len(hint) > 10
    assert "未知调度策略" in md.describe_policy("nope")
    assert [p["policy"] for p in md.available_policies()] == list(md.POLICIES)


def test_openai_compat_backend_missing_key_is_config_error(tmp_path, monkeypatch):
    monkeypatch.delenv("R880_UNSET_KEY", raising=False)
    backend = md.OpenAICompatBackend(
        "zhipu_like", "glm-4v-flash", base_url="https://example.invalid/v1", api_key_env="R880_UNSET_KEY",
    )
    result = backend.call_vision(image_file(tmp_path), "看图说话")
    assert result["ok"] is False
    assert result["error_kind"] == "config"
    assert "R880_UNSET_KEY" in result["error"]
    assert backend.key_configured() is False


def test_openai_compat_backend_builds_request_and_reads_usage(tmp_path, monkeypatch):
    backend = md.OpenAICompatBackend(
        "cc", "deepseek/deepseek-v4.1-flash", base_url="https://api.example/v1",
        api_key=SECRET, reasoning_effort="none", timeout=30,
    )
    fake = FakeOpenAIClient(text='{"risk_type": "none"}')
    monkeypatch.setattr(backend, "make_client", lambda: fake)

    result = backend.call_vision(image_file(tmp_path), "只输出 JSON", max_tokens=512, expect_json=True)

    assert result["ok"] is True
    assert result["text"] == '{"risk_type": "none"}'
    assert result["data"] == {"risk_type": "none"}
    assert result["usage"]["total_tokens"] == 120
    assert result["latency_s"] >= 0
    assert result["error_kind"] is None
    # 请求形状：一段文本 + 一张 data_uri 图；不强制 response_format；max_tokens/reasoning 已透传
    call = fake.calls[0]
    content = call["messages"][0]["content"]
    assert content[0] == {"type": "text", "text": "只输出 JSON"}
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert call["response_format"] is False
    assert call["max_tokens"] == 512
    assert call["reasoning_effort"] == "none"


def test_openai_compat_backend_base64_image_format(tmp_path, monkeypatch):
    backend = md.OpenAICompatBackend(
        "zhipu", "glm-4v-flash", base_url="https://api.example/v1", api_key=SECRET,
        image_format="base64",
    )
    fake = FakeOpenAIClient()
    monkeypatch.setattr(backend, "make_client", lambda: fake)
    backend.call_vision(image_file(tmp_path), "看图")
    url = fake.calls[0]["messages"][0]["content"][1]["image_url"]["url"]
    assert not url.startswith("data:") and len(url) > 8


def test_openai_compat_backend_rejects_anthropic_endpoint(tmp_path):
    """base_url 是 Anthropic 协议时，OpenAI 后端必须明确报 config，而不是 TypeError。"""
    backend = md.OpenAICompatBackend(
        "claude_via_openai_class", "claude-3-7-sonnet", base_url="https://api.anthropic.com/v1",
        api_key=SECRET,
    )
    result = backend.call_vision(image_file(tmp_path), "看图")
    assert result["ok"] is False
    assert result["error_kind"] == "config"
    assert "AnthropicBackend" in result["error"]


def test_anthropic_backend_injects_image_block_and_max_tokens(tmp_path, monkeypatch):
    backend = md.AnthropicBackend("claude", "claude-3-7-sonnet", api_key=SECRET, timeout=30)
    fake = FakeAnthropicClient(text="claude 的正文")
    monkeypatch.setattr(backend, "make_client", lambda: fake)

    result = backend.call_vision(image_file(tmp_path), "看图", max_tokens=777)

    assert result["ok"] is True
    assert result["text"] == "claude 的正文"
    call = fake.calls[0]
    assert call["max_tokens"] == 777  # Anthropic 要求 max_tokens 必填
    blocks = call["messages"][0]["content"]
    assert blocks[0]["type"] == "text"
    assert blocks[1]["type"] == "image"
    assert blocks[1]["source"]["type"] == "base64"
    assert blocks[1]["source"]["media_type"] == "image/jpeg"


def test_call_vision_classifies_http_and_timeout_errors(tmp_path, monkeypatch):
    for exc, expected in (
        (RuntimeError("调用模型失败（已重试 1 次）：HTTP 429: slow down"), "rate_limit"),
        (RuntimeError("调用模型失败（已重试 1 次）：HTTP 502: bad gateway"), "http"),
        (TimeoutError("read timed out"), "timeout"),
        (RuntimeError("API 鉴权失败（401），请在 GUI「模型设置」检查 API Key。"), "auth"),
        (RuntimeError("HTTP 403: forbidden"), "auth"),
    ):
        backend = md.OpenAICompatBackend("x", "m", base_url="https://api.example/v1", api_key=SECRET)
        monkeypatch.setattr(backend, "make_client", lambda e=exc: FakeOpenAIClient(raise_exc=e))
        result = backend.call_vision(image_file(tmp_path, "f.jpg"), "看图")
        assert result["ok"] is False
        assert result["error_kind"] == expected, (exc, result)
        assert result["error_kind_zh"]


def test_call_vision_empty_text_is_error(tmp_path, monkeypatch):
    backend = md.OpenAICompatBackend("x", "m", base_url="https://api.example/v1", api_key=SECRET)
    monkeypatch.setattr(backend, "make_client", lambda: FakeOpenAIClient(text="   "))
    result = backend.call_vision(image_file(tmp_path), "看图")
    assert result["ok"] is False and result["error_kind"] == "empty"


def test_call_vision_missing_image_is_config_error(tmp_path):
    backend = md.OpenAICompatBackend("x", "m", base_url="https://api.example/v1", api_key=SECRET)
    result = backend.call_vision(tmp_path / "nope.jpg", "看图")
    assert result["ok"] is False and result["error_kind"] == "config"


def test_bytes_image_is_accepted(tmp_path, monkeypatch):
    backend = md.OpenAICompatBackend("x", "m", base_url="https://api.example/v1", api_key=SECRET)
    fake = FakeOpenAIClient()
    monkeypatch.setattr(backend, "make_client", lambda: fake)
    result = backend.call_vision(b"\xff\xd8\xff\xe0 bytes-jpeg", "看图")
    assert result["ok"] is True
    url = fake.calls[0]["messages"][0]["content"][1]["image_url"]["url"]
    assert url.startswith("data:image/jpeg;base64,")


def test_local_backend_defaults():
    backend = md.LocalBackend("ollama_qwen25vl", "qwen2.5vl:3b")
    assert backend.kind == "local"
    assert backend.base_url == "http://127.0.0.1:11434/v1"
    assert backend.cost_tier == "free_local"
    assert backend.image_format == "data_uri"  # Ollama 只吃 data URI
    assert backend.key_configured() is True  # 默认 "ollama" 占位 key
    assert backend.describe()["kind"] == "local"


def test_local_backend_forces_data_uri_even_if_client_defaults_to_base64(tmp_path, monkeypatch):
    """回归：.env 的 SAFETY_LLM_IMAGE_FORMAT=base64（给智谱）不能让 Ollama 走裸 base64。"""
    backend = md.LocalBackend("ollama_qwen25vl", "qwen2.5vl:3b")
    fake = FakeOpenAIClient()
    fake.image_format = "base64"  # 模拟 load_llm_settings 读到的 .env 值
    monkeypatch.setattr(backend, "make_client", lambda: fake)
    result = backend.call_vision(image_file(tmp_path), "看图")
    assert result["ok"] is True
    url = fake.calls[0]["messages"][0]["content"][1]["image_url"]["url"]
    assert url.startswith("data:image/jpeg;base64,")


def test_classify_error_table():
    assert md.classify_error(None) == "unknown"
    assert md.classify_error(RuntimeError("HTTP 429: quota")) == "rate_limit"
    assert md.classify_error(RuntimeError("HTTP 503: oops")) == "http"
    assert md.classify_error(RuntimeError("HTTP 400: invalid image input")) == "http"
    assert md.classify_error(TimeoutError()) == "timeout"
    assert md.classify_error(ValueError("无法从模型返回中解析 JSON：xxx")) == "parse"
    assert md.classify_error(ValueError("模型返回为空")) == "empty"
    assert md.classify_error(RuntimeError("缺少 API Key：...")) == "config"
    assert md.classify_error(RuntimeError("weird thing")) == "unknown"


def test_classify_error_ignores_llm_append_hint_and_detects_timeout_and_refused():
    """回归：llm.py 在异常末尾追加「若是 429，说明…」，不能被当成 rate_limit。"""
    timeout_msg = (
        "调用模型失败（已重试 2 次）：timed out\n"
        "若是 429，说明触发了免费模型的并发/频率限制，可稍等几分钟再跑，"
        "或把批量脚本的 --sleep 调大。"
    )
    assert md.classify_error(RuntimeError(timeout_msg)) == "timeout"

    refused_msg = (
        "调用模型失败（已重试 1 次）：<urlopen error [WinError 10061] 由于目标计算机积极拒绝，无法连接。>\n"
        "若是 429，说明触发了免费模型的并发/频率限制，可稍等几分钟再跑。"
    )
    assert md.classify_error(RuntimeError(refused_msg)) == "network"


def test_openai_compat_backend_honors_timeout_and_single_attempt(tmp_path):
    """回归：SAFETY_LLM_TIMEOUT=90 不能覆盖后端 timeout；max_retries=0 时客户端也只发 1 次。"""
    backend = md.OpenAICompatBackend(
        "dead", "m", base_url="http://127.0.0.1:9/v1", api_key=SECRET, timeout=7,
    )
    client = backend.make_client()
    assert client.timeout == 7  # 不被 .env 的 SAFETY_LLM_TIMEOUT=90 覆盖
    assert client.rate_limit_retries == -1  # llm.py 下限是 2 次，-1 后实际只发 1 次
    result = backend.call_vision(image_file(tmp_path), "看图")
    assert result["ok"] is False
    assert result["error_kind"] == "network"
    assert "已重试 1 次" in result["error"]  # 只尝试了 1 次，没有原地再等一个 timeout
    assert "已重试 2 次" not in result["error"]


def test_backend_result_never_reveals_key(tmp_path, monkeypatch):
    backend = md.OpenAICompatBackend("x", "m", base_url="https://api.example/v1", api_key=SECRET)
    fake = FakeOpenAIClient(raise_exc=RuntimeError("HTTP 500: boom"))
    monkeypatch.setattr(backend, "make_client", lambda: fake)
    dumped = json.dumps(backend.call_vision(image_file(tmp_path), "看图"), ensure_ascii=False)
    assert SECRET not in dumped
    assert SECRET not in json.dumps(backend.describe(), ensure_ascii=False)


def test_error_text_and_ledger_scrub_echoed_key(tmp_path, monkeypatch):
    """r883：上游把 key 回显在错误里时，返回的 error、routing_log、台账都不能带明文。"""
    ledger = tmp_path / "ledger.jsonl"
    backend = md.OpenAICompatBackend("x", "m", base_url="https://api.example/v1", api_key=SECRET)
    fake = FakeOpenAIClient(raise_exc=RuntimeError(f"HTTP 401: invalid api key {SECRET}"))
    monkeypatch.setattr(backend, "make_client", lambda: fake)
    dispatcher = md.Dispatcher([backend], policy="api_only", ledger_path=ledger)
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")

    assert result["ok"] is False and result["fallback"] == "human_review"
    assert result["attempts"][0]["error_kind"] == "auth"
    assert "***" in result["attempts"][0]["error"]
    assert SECRET not in json.dumps(result, ensure_ascii=False)
    assert SECRET not in ledger.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. 调度行为
# ---------------------------------------------------------------------------


def test_dispatch_success_first_attempt(tmp_path):
    a = ok_backend("api_a")
    b = ok_backend("api_b")
    dispatcher = md.Dispatcher([a, b], policy="api_only", max_attempts=2)
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")

    assert result["ok"] is True
    assert result["model_used"] == "api_a"
    assert result["backend_kind_used"] == "api"
    assert result["fallback_used"] is False
    assert result["fallback"] is None
    assert len(result["attempts"]) == 1
    assert result["reason"] == "首个候选即成功"
    assert result["routing_log"]["tried"] == ["api_a"]
    assert result["routing_log"]["chosen"] == "api_a"


def test_dispatch_429_then_second_succeeds(tmp_path):
    a = fail_backend("api_a", "rate_limit")
    b = ok_backend("api_b")
    dispatcher = md.Dispatcher([a, b], policy="api_only", max_attempts=2)
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")

    assert result["ok"] is True
    assert result["model_used"] == "api_b"
    assert result["fallback_used"] is True
    assert result["fallback"] is None
    assert [x["error_kind"] for x in result["attempts"]] == ["rate_limit", None]
    assert result["routing_log"]["error_kinds"] == ["rate_limit", "ok"]
    assert "降级" in result["reason"]


def test_dispatch_all_fail_returns_human_review(tmp_path):
    dispatcher = md.Dispatcher(
        [fail_backend("api_a", "rate_limit"), fail_backend("api_b", "timeout")],
        policy="api_only", max_attempts=2,
    )
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")

    assert result["ok"] is False
    assert result["fallback"] == "human_review"
    assert result["text"] == ""
    assert result["model_used"] is None
    assert len(result["attempts"]) == 2
    assert result["routing_log"]["error_kinds"] == ["rate_limit", "timeout"]
    assert "转人工复核" in result["reason"]
    assert result["routing_log"]["fallback"] == "human_review"


def test_dispatch_respects_attempt_budget(tmp_path):
    """max_attempts=1 时只试第一个候选，剩下的一律不碰（避免烧钱）。"""
    a = fail_backend("api_a", "http")
    b = ok_backend("api_b")
    c = ok_backend("api_c")
    dispatcher = md.Dispatcher([a, b, c], policy="api_only", max_attempts=1)
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")

    assert result["ok"] is False and result["fallback"] == "human_review"
    assert result["routing_log"]["tried"] == ["api_a"]
    assert b.calls == 0 and c.calls == 0
    assert result["routing_log"]["attempt_budget"] == 1


def test_dispatch_single_candidate_success_and_failure(tmp_path):
    """单候选：成功即用；失败带 error_kind 转人审（不抛、不静默丢）。"""
    ok = md.Dispatcher([ok_backend("only")], policy="api_only", max_attempts=2)
    good = ok.dispatch_vision("vision", image_file(tmp_path), "看图")
    assert good["ok"] is True and good["model_used"] == "only" and good["fallback_used"] is False

    bad_dispatcher = md.Dispatcher([fail_backend("only", "timeout")], policy="api_only")
    bad = bad_dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")
    assert bad["ok"] is False and bad["fallback"] == "human_review"
    assert bad["attempts"][0]["error_kind"] == "timeout"
    assert bad["attempts"][0]["error_kind_zh"] == "超时"


def test_dispatch_with_no_backends_is_human_review(tmp_path):
    result = md.Dispatcher([], policy="auto").dispatch_vision("vision", image_file(tmp_path), "看图")
    assert result["ok"] is False and result["fallback"] == "human_review"
    assert "未配置任何后端" in result["reason"]
    assert result["attempts"] == []


def test_dispatch_does_not_propagate_backend_exception(tmp_path):
    result = md.Dispatcher([BoomBackend()], policy="api_only").dispatch_vision(
        "vision", image_file(tmp_path), "看图",
    )
    assert result["ok"] is False and result["fallback"] == "human_review"
    assert result["attempts"][0]["error_kind"] == "http"
    assert "exploded" in result["attempts"][0]["error"]


def test_dispatch_missing_image_still_returns_dict(tmp_path):
    backend = md.OpenAICompatBackend("x", "m", base_url="http://127.0.0.1:9/v1", api_key=SECRET)
    dispatcher = md.Dispatcher([backend], policy="auto")
    result = dispatcher.dispatch_vision("vision", tmp_path / "missing.jpg", "看图")
    assert result["ok"] is False and result["fallback"] == "human_review"
    assert result["attempts"][0]["error_kind"] == "config"


# ---------------------------------------------------------------------------
# 3. 策略：过滤 + 排序
# ---------------------------------------------------------------------------


def test_policy_local_only_excludes_api(tmp_path):
    api = ok_backend("cloud_api")
    local = ok_backend("local_vl", kind="local")
    dispatcher = md.Dispatcher([api, local], policy="local_only")
    plan = dispatcher.candidates()

    assert [b.name for b in plan["selected"]] == ["local_vl"]
    assert plan["excluded"][0]["backend"] == "cloud_api"
    assert "不外发" in " ".join(plan["excluded"][0]["reasons"])

    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")
    assert result["model_used"] == "local_vl"
    assert api.calls == 0


def test_policy_api_only_excludes_local(tmp_path):
    api = ok_backend("cloud_api")
    local = ok_backend("local_vl", kind="local")
    dispatcher = md.Dispatcher([local, api], policy="api_only")
    plan = dispatcher.candidates()
    assert [b.name for b in plan["selected"]] == ["cloud_api"]
    assert plan["excluded"][0]["backend"] == "local_vl"
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")
    assert result["model_used"] == "cloud_api"


def test_policy_auto_orders_api_before_local():
    plan = md.Dispatcher(
        [ok_backend("local_vl", kind="local"), ok_backend("cloud_api")], policy="auto",
    ).candidates()
    assert [b.name for b in plan["selected"]] == ["cloud_api", "local_vl"]


def test_policy_local_first_orders_local_before_api():
    plan = md.Dispatcher(
        [ok_backend("cloud_api"), ok_backend("local_vl", kind="local")], policy="local_first",
    ).candidates()
    assert [b.name for b in plan["selected"]] == ["local_vl", "cloud_api"]


def test_unhealthy_backend_is_excluded_with_reason(tmp_path):
    broken = ok_backend("down_api")
    broken.health = "down"
    dispatcher = md.Dispatcher([broken, ok_backend("good_api")], policy="api_only")
    plan = dispatcher.candidates()
    assert [b.name for b in plan["selected"]] == ["good_api"]
    assert plan["excluded"][0]["backend"] == "down_api"
    assert "健康状态 down" in plan["excluded"][0]["reasons"][0]


def test_healthy_backend_ranks_before_unknown():
    unknown = ok_backend("unknown_api")
    known = ok_backend("known_api")
    known.health = "ok"
    plan = md.Dispatcher([unknown, known], policy="api_only").candidates()
    assert [b.name for b in plan["selected"]] == ["known_api", "unknown_api"]


def test_policy_tier_beats_health_probe():
    """策略是用户显式主路：auto 下刚探活成功的本机模型不能抢在云端 API 前面。"""
    local = ok_backend("local_vl", kind="local")
    local.health = "ok"
    api = ok_backend("cloud_api")  # health 仍是 unknown
    auto = md.Dispatcher([local, api], policy="auto").candidates()
    assert [b.name for b in auto["selected"]] == ["cloud_api", "local_vl"]
    local_first = md.Dispatcher([api, local], policy="local_first").candidates()
    assert [b.name for b in local_first["selected"]] == ["local_vl", "cloud_api"]


def test_unknown_policy_raises():
    with pytest.raises(ValueError):
        md.Dispatcher([], policy="fastest")


def test_dispatcher_describe_shape():
    dispatcher = md.Dispatcher([ok_backend("a"), ok_backend("b")], policy="auto", max_attempts=2)
    described = dispatcher.describe()
    assert described["policy"] == "auto"
    assert described["order"] == ["a", "b"]
    assert described["budget"] == 2
    assert len(described["backends"]) == 2
    assert described["backends"][0]["name"] == "a"
    assert "云端" in described["policy_hint"]


# ---------------------------------------------------------------------------
# 4. routing_log + 哈希链台账
# ---------------------------------------------------------------------------


def test_routing_log_has_every_required_field(tmp_path):
    a = fail_backend("api_a", "rate_limit")
    b = ok_backend("api_b")
    result = md.Dispatcher([a, b], policy="api_only", max_attempts=2).dispatch_vision(
        "risk", image_file(tmp_path), "看图判定风险",
    )
    log = result["routing_log"]
    for key in ("schema", "ts", "task", "policy", "policy_hint", "candidates", "excluded",
                "attempt_budget", "attempts", "tried", "error_kinds", "chosen", "reason",
                "fallback_used", "fallback", "total_latency_s", "text_chars"):
        assert key in log, key
    assert log["task"] == "risk"
    assert log["candidates"] == ["api_a", "api_b"]
    assert log["chosen"] == "api_b"
    first = log["attempts"][0]
    assert set(first) >= {"backend", "kind", "model", "ok", "latency_s", "error_kind", "error"}
    assert log["ts"].endswith("+08:00")


def test_ledger_appends_hash_chain_and_verifies(tmp_path):
    ledger = tmp_path / "dispatcher_ledger.jsonl"
    dispatcher = md.Dispatcher([ok_backend("a")], policy="api_only", ledger_path=ledger)
    r1 = dispatcher.dispatch_vision("vision", image_file(tmp_path, "f1.jpg"), "看图")
    r2 = dispatcher.dispatch_vision("vision", image_file(tmp_path, "f2.jpg"), "看图")

    assert r1["routing_log"]["ledger"]["ok"] is True
    assert r2["routing_log"]["ledger"]["prev_hash"] == r1["routing_log"]["ledger"]["hash"]

    records = md.read_ledger(ledger)
    assert len(records) == 2
    assert records[0]["prev_hash"] == "0" * 64
    assert records[1]["prev_hash"] == records[0]["hash"]
    assert md.verify_ledger(ledger) == {"ok": True, "entries": 2, "broken_at": None, "reason": ""}

    # 台账只存调度过程 + 正文摘要，不存整段正文/图片/base64
    body = json.dumps(records, ensure_ascii=False)
    assert "base64" not in body and "/9j/" not in body
    assert records[0]["kind"] == "dispatch" and records[0]["chosen"] == "a"


def test_ledger_detects_tampering(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    dispatcher = md.Dispatcher([fail_backend("a", "rate_limit")], policy="api_only", ledger_path=ledger)
    dispatcher.dispatch_vision("vision", image_file(tmp_path, "f1.jpg"), "看图")
    dispatcher.dispatch_vision("vision", image_file(tmp_path, "f2.jpg"), "看图")

    lines = ledger.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[0])
    record["reason"] = "被人改过的理由"
    lines[0] = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")

    verdict = md.verify_ledger(ledger)
    assert verdict["ok"] is False
    assert verdict["broken_at"] == 0


def test_ledger_write_failure_does_not_break_dispatch(tmp_path):
    target = tmp_path / "as_dir.jsonl"
    target.mkdir()  # 用目录占位，让 append 必然失败
    dispatcher = md.Dispatcher([ok_backend("a")], policy="api_only", ledger_path=target)
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")
    assert result["ok"] is True
    assert result["routing_log"]["ledger"]["ok"] is False
    assert result["routing_log"]["ledger"]["error"]


def test_ledger_never_contains_api_key(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    backend = md.OpenAICompatBackend(
        # 127.0.0.1:9 = discard 端口，连接被拒（毫秒级失败），不依赖外网
        "zhipu", "glm-4v", base_url="http://127.0.0.1:9/v1", api_key=SECRET, api_key_env="R880_X",
    )
    # 真调用会因无网失败（error_kind=network/unknown），但台账里不许出现 key
    dispatcher = md.Dispatcher([backend], policy="api_only", max_attempts=1, ledger_path=ledger,
                               ledger_meta={"ui": "test"})
    result = dispatcher.dispatch_vision("vision", image_file(tmp_path), "看图")
    assert result["ok"] is False
    assert SECRET not in ledger.read_text(encoding="utf-8")
    assert SECRET not in json.dumps(result, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 5. expect_json 语义
# ---------------------------------------------------------------------------


def test_expect_json_parse_failure_falls_to_next_candidate(tmp_path):
    prose = scripted("prose_api", script=[{"ok": True, "text": "这是一段自然语言，没有 JSON"}])
    good = scripted("json_api", script=[{"ok": True, "text": '{"risk_type": "ppe_missing"}',
                                        "data": {"risk_type": "ppe_missing"}}])
    result = md.Dispatcher([prose, good], policy="api_only", max_attempts=2).dispatch_vision(
        "risk", image_file(tmp_path), "只输出 JSON", expect_json=True,
    )
    assert result["ok"] is True
    assert result["model_used"] == "json_api"
    assert result["attempts"][0]["error_kind"] == "parse"
    assert result["attempts"][0]["error_kind_zh"] == "返回内容无法解析为 JSON"


def test_plain_text_mode_accepts_prose(tmp_path):
    prose = scripted("prose_api", script=[{"ok": True, "text": "实验台上有未盖盖子的试剂瓶"}])
    result = md.Dispatcher([prose], policy="api_only").dispatch_vision(
        "vision", image_file(tmp_path), "描述画面",
    )
    assert result["ok"] is True
    assert "试剂瓶" in result["text"]


# ---------------------------------------------------------------------------
# 6. 注册表构建（下一步接 server 的入口）
# ---------------------------------------------------------------------------


def _minimal_registry(entries):
    return {"schema_version": 1, "models": entries}


def test_build_backends_from_registry_skips_missing_key():
    registry = _minimal_registry([
        {"id": "ds", "kind": "api", "baseURL": "https://api.commandcode.ai/provider/v1",
         "apiKeyEnv": "R880_CC_KEY", "model": "deepseek/deepseek-v4.1-flash",
         "capabilities": ["vision", "risk"], "enabled": True},
        {"id": "yolo", "kind": "local_weights", "model": "yolo26l", "apiKeyEnv": None,
         "capabilities": ["vision", "bbox"], "enabled": True},
        {"id": "off", "kind": "api", "baseURL": "https://x/v1", "apiKeyEnv": None,
         "model": "m", "capabilities": ["vision"], "enabled": False},
    ])
    backends, notes = md.build_backends_from_registry(registry, env={})
    assert backends == []
    reasons = {item["id"]: item["reason"] for item in notes["skipped"]}
    assert "R880_CC_KEY" in reasons["ds"]
    assert "本地权重" in reasons["yolo"]
    assert "enabled=false" in reasons["off"]

    backends, notes = md.build_backends_from_registry(registry, env={"R880_CC_KEY": SECRET})
    assert [b.name for b in backends] == ["ds"]
    assert isinstance(backends[0], md.OpenAICompatBackend)
    assert backends[0].key_configured() is True
    assert SECRET not in json.dumps(notes, ensure_ascii=False)


def test_build_backends_picks_anthropic_and_local():
    registry = _minimal_registry([
        {"id": "claude", "kind": "api", "baseURL": "https://api.anthropic.com/v1", "apiKeyEnv": "K",
         "model": "claude-3-7-sonnet", "capabilities": ["vision"], "enabled": True},
        {"id": "ollama", "kind": "local_endpoint", "baseURL": "http://127.0.0.1:11434/v1",
         "apiKeyEnv": None, "model": "qwen2.5vl:3b", "capabilities": ["vision"], "enabled": True},
    ])
    backends, _ = md.build_backends_from_registry(registry, env={"K": SECRET})
    kinds = {b.name: (type(b).__name__, b.kind) for b in backends}
    assert kinds["claude"] == ("AnthropicBackend", "api")
    assert kinds["ollama"] == ("LocalBackend", "local")
    plan = md.Dispatcher(backends, policy="auto").candidates()
    assert [b.name for b in plan["selected"]] == ["claude", "ollama"]


def test_build_backends_from_real_registry_does_not_raise():
    """真实 configs/model_registry.json：没配 key 时应当全部跳过，而不是抛 not-found。"""
    backends, notes = md.build_backends_from_registry(env={})
    assert isinstance(backends, list)
    assert notes["registry_models"] >= 1
    assert all(isinstance(item, dict) for item in notes["skipped"])


def test_backend_from_llm_settings_covers_three_protocols():
    zhipu = md.backend_from_llm_settings({
        "provider": "openai", "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4v-flash", "image_format": "base64", "api_key": SECRET,
    })
    assert isinstance(zhipu, md.OpenAICompatBackend) and zhipu.kind == "api"
    assert zhipu.image_format == "base64" and zhipu.key_configured() is True
    assert SECRET not in json.dumps(zhipu.describe(), ensure_ascii=False)

    claude = md.backend_from_llm_settings({
        "provider": "anthropic", "base_url": "https://api.anthropic.com/v1",
        "model": "claude-3-7-sonnet", "image_format": "data_uri", "api_key": SECRET,
    })
    assert isinstance(claude, md.AnthropicBackend) and claude.kind == "api"

    ollama = md.backend_from_llm_settings({
        "provider": "openai", "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5vl:3b", "image_format": "base64", "api_key": "",
    })
    assert isinstance(ollama, md.LocalBackend) and ollama.kind == "local"
    assert ollama.image_format == "data_uri"  # 本机端点强制 data URI

    assert md.backend_from_llm_settings({"model": "", "base_url": "https://x/v1"}) is None


def test_build_backends_include_llm_settings_prepends_and_dedupes():
    registry = _minimal_registry([
        {"id": "ds", "kind": "api", "baseURL": "https://api.commandcode.ai/provider/v1",
         "apiKeyEnv": "R880_CC_KEY", "model": "deepseek/deepseek-v4.1-flash",
         "capabilities": ["vision"], "enabled": True},
        # 与 settings 同一个 base_url+model → 应去重
        {"id": "glm_dup", "kind": "api", "baseURL": "https://open.bigmodel.cn/api/paas/v4",
         "apiKeyEnv": "R880_CC_KEY", "model": "glm-4v-flash",
         "capabilities": ["vision"], "enabled": True},
    ])
    settings = {"provider": "openai", "base_url": "https://open.bigmodel.cn/api/paas/v4",
                "model": "glm-4v-flash", "image_format": "base64", "api_key": SECRET}
    backends, notes = md.build_backends_from_registry(
        registry, env={"R880_CC_KEY": "another-key"}, include_llm_settings=True, llm_settings=settings,
    )
    assert [b.name for b in backends] == ["settings_llm", "ds"]
    assert notes["built"][0]["source"] == "llm_settings"
    assert any(item["id"] == "glm_dup" and "重复" in item["reason"] for item in notes["skipped"])
    assert SECRET not in json.dumps(notes, ensure_ascii=False)
    plan = md.Dispatcher(backends, policy="api_only").candidates()
    assert [b.name for b in plan["selected"]] == ["settings_llm", "ds"]


# ---------------------------------------------------------------------------
# 7. 单模型场景演算
# ---------------------------------------------------------------------------


def test_demo_single_model_mode_passes():
    demo = md.demo_single_model_mode()
    assert demo["passed"] is True
    assert demo["scenario_ok"] is True
    assert demo["scenario_fail"] is True
    assert demo["single_backend_success"]["ok"] is True
    assert demo["single_backend_success"]["attempts"] == 1
    assert demo["single_backend_429"]["fallback"] == "human_review"
    assert demo["single_backend_429"]["error_kind"] == "rate_limit"
    assert "单模型" in demo["conclusion"]


# ---------------------------------------------------------------------------
# 8. r889 / AUDIT_CODE_r883 P2-11 台账并发追加不断链
# ---------------------------------------------------------------------------
def test_ledger_concurrent_appends_keep_hash_chain(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    threads_n, per_thread = 8, 25
    barrier = threading.Barrier(threads_n)
    errors: list[BaseException] = []

    def worker(t: int) -> None:
        try:
            barrier.wait(timeout=5)
            for i in range(per_thread):
                md.append_ledger({"kind": "dispatch", "worker": t, "i": i}, ledger)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(t,)) for t in range(threads_n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)
        assert not t.is_alive()
    assert not errors, errors

    records = md.read_ledger(ledger)
    assert len(records) == threads_n * per_thread
    verdict = md.verify_ledger(ledger)
    assert verdict["ok"] is True, verdict
    assert verdict["entries"] == threads_n * per_thread
    # 每个 (worker, i) 恰好出现一次：没有因为并发丢行或覆盖
    seen = {(r["worker"], r["i"]) for r in records}
    assert len(seen) == threads_n * per_thread

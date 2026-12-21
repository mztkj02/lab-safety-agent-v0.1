"""Anthropic Messages 协议支持（r873）的单元测试。

没有真实 Key 也要把协议钉死，否则「支持 Anthropic」只是句口号。覆盖四类：
1. 纯函数：端点规范化、协议判定、请求体拼装、响应解析（不需要网络）；
2. 客户端：`x-api-key` / `anthropic-version` 头、image block、max_tokens、system 顶层；
3. 错误处理：401 立刻失败、429/529 退避重试、400 不重试、404 给出端点提示；
4. 接线：`OpenAICompatibleVisionLLM` 按 provider/base_url 透明切换，
   GUI「测试连接」对 Anthropic 也走 /v1/messages，原有 OpenAI 路径不受影响。
"""

import base64
import io
import json
import shutil
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from llm import (  # noqa: E402
    ANTHROPIC_DEFAULT_MAX_TOKENS,
    ANTHROPIC_VERSION,
    AnthropicVisionLLM,
    OpenAICompatibleVisionLLM,
    anthropic_messages_url,
    anthropic_response_text,
    build_anthropic_payload,
    build_vision_llm,
    is_anthropic_endpoint,
    load_llm_settings,
    public_llm_settings,
)

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)
ANTHROPIC_SETTINGS = {
    "provider": "anthropic",
    "base_url": "https://api.anthropic.com/v1",
    "model": "claude-sonnet-4-5",
    "image_format": "data_uri",
    "api_key": "sk-ant-test",
}


class _FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _http_error(code: int, body: bytes = b'{"error":"x"}') -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://api.anthropic.com/v1/messages", code, f"err {code}", {}, io.BytesIO(body))


def _capture(monkeypatch, responses):
    """替换 llm._open_url，记录每次请求的 url/headers/body；responses 依次返回或抛错。"""
    calls = []

    def fake_urlopen(req, timeout=None):
        headers = {str(k).lower(): v for k, v in (req.headers or {}).items()}
        calls.append({
            "url": req.full_url,
            "timeout": timeout,
            "headers": headers,
            "body": json.loads(req.data.decode("utf-8")) if req.data else None,
        })
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return _FakeResponse(item)

    class _FakeOpener:
        def add_handler(self, handler):
            return None

        def open(self, req, timeout=None):
            return fake_urlopen(req, timeout=timeout)

    monkeypatch.setattr("llm._open_url", fake_urlopen)
    # /api/settings/test 走 llm._no_proxy_opener(...).open（server owner 的路径）；同一 fake 也接住它。
    monkeypatch.setattr("llm._no_proxy_opener", lambda url: _FakeOpener())
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    return calls


def _client(**overrides) -> AnthropicVisionLLM:
    kwargs = {"api_key": "sk-ant-test", "base_url": "https://api.anthropic.com/v1",
              "model": "claude-sonnet-4-5"}
    kwargs.update(overrides)
    client = AnthropicVisionLLM(**kwargs)
    client.calls = 0
    return client


def _ok_body(text: str = '{"ok": true}') -> bytes:
    return json.dumps({"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}).encode()


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("SAFETY_LLM_MAX_TOKENS", "SAFETY_LLM_TEMPERATURE", "SAFETY_LLM_TIMEOUT",
                "SAFETY_LLM_RATE_LIMIT_RETRIES", "SAFETY_LLM_PROVIDER"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr("llm.time.sleep", lambda _s: None)


# ---------------------------------------------------------------- 纯函数


def test_is_anthropic_endpoint_by_provider_and_host():
    assert is_anthropic_endpoint("anthropic", None)
    assert is_anthropic_endpoint("Claude", "https://proxy.example/v1")
    assert is_anthropic_endpoint(None, "https://api.anthropic.com/v1")
    assert is_anthropic_endpoint("openai", "https://api.anthropic.com")
    # 其余情况必须保持原 OpenAI 兼容路径，避免影响既有客户端
    assert not is_anthropic_endpoint("openai", "https://api.openai.com/v1")
    assert not is_anthropic_endpoint("custom", "https://api.anthropic.com.evil.example/v1")
    assert not is_anthropic_endpoint(None, None)
    assert not is_anthropic_endpoint(None, "")


def test_anthropic_messages_url_normalizes_base_url():
    # 官方 base 只给 host 时自动补 /v1/messages
    assert anthropic_messages_url("https://api.anthropic.com") == "https://api.anthropic.com/v1/messages"
    assert anthropic_messages_url("https://api.anthropic.com/v1") == "https://api.anthropic.com/v1/messages"
    assert anthropic_messages_url("https://api.anthropic.com/v1/") == "https://api.anthropic.com/v1/messages"
    # 自建 Anthropic 兼容代理：保留它自己的路径前缀
    assert anthropic_messages_url("https://proxy.example/anthropic/v1") == "https://proxy.example/anthropic/v1/messages"
    # 已经写了完整端点时保持幂等
    assert anthropic_messages_url("https://proxy.example/v1/messages") == "https://proxy.example/v1/messages"
    with pytest.raises(ValueError):
        anthropic_messages_url("")


def test_build_payload_lifts_system_and_enforces_max_tokens():
    payload = build_anthropic_payload(
        "claude-sonnet-4-5",
        [
            {"role": "system", "content": "你是安全审查员"},
            {"role": "user", "content": "看图"},
        ],
        system="顶层系统提示",
        max_tokens=512,
        temperature=0.2,
    )
    assert payload["model"] == "claude-sonnet-4-5"
    assert payload["max_tokens"] == 512
    # system 必须是顶层字符串，且把 messages 里的 system 合并进去
    assert payload["system"] == "顶层系统提示\n\n你是安全审查员"
    assert [m["role"] for m in payload["messages"]] == ["user"]
    assert payload["messages"][0]["content"] == [{"type": "text", "text": "看图"}]
    # temperature 夹到 Anthropic 的 0~1 合法区间
    assert build_anthropic_payload("m", [{"role": "user", "content": "x"}], temperature=1.7)["temperature"] == 1.0
    assert build_anthropic_payload("m", [{"role": "user", "content": "x"}], temperature=-1)["temperature"] == 0.0


def test_build_payload_requires_max_tokens_and_user_message():
    payload = build_anthropic_payload("m", [{"role": "user", "content": "x"}], max_tokens=0)
    assert payload["max_tokens"] == ANTHROPIC_DEFAULT_MAX_TOKENS
    assert "system" not in payload
    with pytest.raises(ValueError):
        build_anthropic_payload("m", [])
    with pytest.raises(ValueError):
        build_anthropic_payload("m", [{"role": "tool", "content": "x"}])


def test_anthropic_response_text_parses_blocks():
    assert anthropic_response_text({"content": [{"type": "text", "text": "a"},
                                                {"type": "thinking", "thinking": "…"},
                                                {"type": "text", "text": "b"}]}) == "a\nb"
    with pytest.raises(RuntimeError, match="content"):
        anthropic_response_text({"choices": []})
    with pytest.raises(RuntimeError, match="max_tokens"):
        anthropic_response_text({"content": [], "stop_reason": "max_tokens"})


# ---------------------------------------------------------------- 客户端请求


def test_analyze_images_sends_anthropic_headers_and_image_block(monkeypatch, tmp_path):
    image = tmp_path / "sample.png"
    image.write_bytes(PNG_1PX)
    calls = _capture(monkeypatch, [_ok_body('{"findings": []}')])
    result = _client().analyze_images("描述这张图", [image])

    assert result == {"findings": []}
    call = calls[0]
    assert call["url"] == "https://api.anthropic.com/v1/messages"
    assert call["headers"]["x-api-key"] == "sk-ant-test"
    assert call["headers"]["anthropic-version"] == ANTHROPIC_VERSION
    assert call["headers"]["content-type"] == "application/json"
    assert "authorization" not in call["headers"], "Anthropic 不用 Bearer"
    body = call["body"]
    assert body["model"] == "claude-sonnet-4-5"
    assert body["max_tokens"] == ANTHROPIC_DEFAULT_MAX_TOKENS
    assert body["messages"][0]["role"] == "user"
    blocks = body["messages"][0]["content"]
    assert blocks[0] == {"type": "text", "text": "描述这张图"}
    assert blocks[1]["type"] == "image"
    assert blocks[1]["source"]["type"] == "base64"
    assert blocks[1]["source"]["media_type"] == "image/png"
    assert base64.b64decode(blocks[1]["source"]["data"]) == PNG_1PX


def test_bmp_image_is_converted_to_jpeg(monkeypatch, tmp_path):
    pytest.importorskip("PIL")
    from PIL import Image

    image = tmp_path / "sample.bmp"
    Image.new("RGB", (4, 4), (200, 10, 10)).save(image)
    calls = _capture(monkeypatch, [_ok_body()])
    _client().analyze_images("看", [image])
    block = calls[0]["body"]["messages"][0]["content"][1]
    # Anthropic 只收 jpeg/png/gif/webp，BMP 必须本地转码
    assert block["source"]["media_type"] == "image/jpeg"
    assert block["source"]["data"]


def test_complete_json_puts_system_at_top_level(monkeypatch):
    calls = _capture(monkeypatch, [_ok_body('{"results": []}')])
    result = _client().complete_json("系统提示", "用户问题")
    assert result == {"results": []}
    body = calls[0]["body"]
    assert body["system"] == "系统提示"
    assert body["messages"] == [{"role": "user", "content": [{"type": "text", "text": "用户问题"}]}]


def test_max_tokens_env_override(monkeypatch):
    monkeypatch.setenv("SAFETY_LLM_MAX_TOKENS", "4096")
    calls = _capture(monkeypatch, [_ok_body()])
    _client().complete_json("s", "u")
    assert calls[0]["body"]["max_tokens"] == 4096


def test_missing_key_raises_with_actionable_message(monkeypatch):
    monkeypatch.setattr("llm.load_llm_settings", lambda *a, **k: dict(ANTHROPIC_SETTINGS, api_key=""))
    with pytest.raises(ValueError, match="x-api-key"):
        AnthropicVisionLLM(base_url="https://api.anthropic.com/v1", model="m")


# ---------------------------------------------------------------- 错误处理


def test_auth_error_fails_fast(monkeypatch):
    calls = _capture(monkeypatch, [_http_error(401)])
    with pytest.raises(RuntimeError, match="鉴权失败"):
        _client().complete_json("s", "u")
    assert len(calls) == 1, "401 重试没有意义"


def test_429_and_529_retry_then_succeed(monkeypatch):
    calls = _capture(monkeypatch, [_http_error(429), _http_error(529), _ok_body('{"a": 1}')])
    assert _client().complete_json("s", "u") == {"a": 1}
    assert len(calls) == 3
    assert calls[0]["body"] == calls[1]["body"] == calls[2]["body"], "重试要重发同一份请求体"


def test_non_retryable_400_does_not_retry(monkeypatch):
    calls = _capture(monkeypatch, [_http_error(400, b'{"error":{"message":"invalid model"}}')])
    with pytest.raises(RuntimeError, match="不可重试"):
        _client().complete_json("s", "u")
    assert len(calls) == 1


def test_404_mentions_expected_endpoint(monkeypatch):
    _capture(monkeypatch, [_http_error(404)])
    with pytest.raises(RuntimeError, match="/v1/messages"):
        _client().complete_json("s", "u")


def test_calls_are_counted_only_on_success(monkeypatch):
    client = _client()
    _capture(monkeypatch, [_http_error(429), _ok_body()])
    client.complete_json("s", "u")
    assert client.calls == 1


# ---------------------------------------------------------------- 接线


def test_openai_client_transparently_switches_to_anthropic(monkeypatch, tmp_path):
    image = tmp_path / "a.png"
    image.write_bytes(PNG_1PX)
    forwarded = OpenAICompatibleVisionLLM(
        api_key="sk-ant-test", base_url="https://proxy.example/anthropic", model="claude-sonnet-4-5",
        provider="anthropic",
    )
    assert isinstance(forwarded, AnthropicVisionLLM)
    assert forwarded.messages_url == "https://proxy.example/anthropic/v1/messages"

    calls = _capture(monkeypatch, [_ok_body()])
    forwarded.analyze_images("看", [image])
    assert calls[0]["url"] == "https://proxy.example/anthropic/v1/messages"

    # 非 Anthropic 端点必须仍是原来的 OpenAI 兼容客户端
    plain = OpenAICompatibleVisionLLM(
        api_key="k", base_url="https://example.invalid/v1", model="glm-4v-flash", provider="openai",
    )
    assert not isinstance(plain, AnthropicVisionLLM)


def test_build_vision_llm_routes_by_settings(monkeypatch):
    anthropic_client = build_vision_llm(
        {"provider": "anthropic", "base_url": "https://api.anthropic.com/v1", "model": "claude-sonnet-4-5"},
        api_key="sk-ant-test",
    )
    assert isinstance(anthropic_client, AnthropicVisionLLM)

    openai_client = build_vision_llm(
        {"provider": "openai", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
        api_key="sk-test",
    )
    assert isinstance(openai_client, OpenAICompatibleVisionLLM)
    assert not isinstance(openai_client, AnthropicVisionLLM)


def test_provider_env_variable_and_public_protocol_field(tmp_path, monkeypatch):
    monkeypatch.setenv("SAFETY_LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("SAFETY_LLM_API_KEY", "sk-env")
    monkeypatch.setenv("SAFETY_LLM_BASE_URL", "https://proxy.example/anthropic/v1")
    monkeypatch.setenv("SAFETY_LLM_MODEL", "claude-sonnet-4-5")
    settings = load_llm_settings(tmp_path)
    assert settings["provider"] == "anthropic"
    public = public_llm_settings(settings)
    assert public["protocol"] == "anthropic"
    assert public["api_key"] == "********"


# ---------------------------------------------------------------- GUI 测试连接


@pytest.fixture()
def gui_project(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT",
                "SAFETY_LLM_PROVIDER"):
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "gui"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root


def test_settings_test_uses_messages_endpoint_for_anthropic(gui_project, monkeypatch):
    pytest.importorskip("flask")
    from server import create_app

    calls = _capture(monkeypatch, [_ok_body("OK")])
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings/test", json={
        "provider": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-sonnet-4-5",
        "api_key": "sk-ant-gui-key",
    })
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True and payload["protocol"] == "anthropic"
    call = calls[0]
    assert call["url"] == "https://api.anthropic.com/v1/messages"
    assert call["headers"]["x-api-key"] == "sk-ant-gui-key"
    assert call["headers"]["anthropic-version"] == ANTHROPIC_VERSION
    assert call["body"]["max_tokens"] == 1
    assert call["body"]["model"] == "claude-sonnet-4-5"
    body_text = response.get_data(as_text=True)
    assert "sk-ant-gui-key" not in body_text, "Key 绝不能回显"


def test_settings_test_still_uses_chat_completions_for_openai(gui_project, monkeypatch):
    pytest.importorskip("flask")
    from server import create_app

    calls = _capture(monkeypatch, [b'{"choices": [{"message": {"content": "OK"}}]}'])
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings/test", json={
        "provider": "custom",
        "base_url": "https://example.invalid/v1",
        "model": "demo-model",
        "api_key": "secret-key",
    })
    assert response.status_code == 200
    assert calls[0]["url"] == "https://example.invalid/v1/chat/completions"
    assert calls[0]["headers"]["authorization"] == "Bearer secret-key"
    assert response.get_json()["protocol"] == "openai"


def test_settings_test_rejects_non_messages_response_for_anthropic(gui_project, monkeypatch):
    pytest.importorskip("flask")
    from server import create_app

    _capture(monkeypatch, [b'{"choices": [{"message": {"content": "OK"}}]}'])
    client = create_app(gui_project).test_client()
    response = client.post("/api/settings/test", json={
        "provider": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-sonnet-4-5",
        "api_key": "sk-ant-gui-key",
    })
    assert response.status_code == 400
    assert "content" in response.get_json()["error"]

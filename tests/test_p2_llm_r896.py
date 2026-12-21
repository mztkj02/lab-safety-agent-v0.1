"""P2 audit-llm 回归：LLM-05..10 + PT-02/03（不覆盖需 handoff 的 PT-04）。

所有调用使用假后端 / 假客户端 / 127.0.0.1 本地回环；不发真实模型请求。
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import llm as llm_mod  # noqa: E402
import dispatcher_llm_r884 as dl  # noqa: E402
import model_dispatcher_r880 as md  # noqa: E402
import prompt_templates as pt  # noqa: E402

_SETTINGS = {
    "provider": "openai", "base_url": "https://cloud.invalid/v1", "model": "cloud-v1",
    "api_key": "fake-key", "image_format": "data_uri",
}


@pytest.fixture(autouse=True)
def _clean_retry_env(monkeypatch):
    # 构造器会读环境覆盖；避免测试进程继承 .env 后把 3 秒超时/单次预算改成别的值。
    for key in ("SAFETY_LLM_TIMEOUT", "SAFETY_LLM_RATE_LIMIT_RETRIES", "SAFETY_LLM_MAX_TOKENS",
                "SAFETY_LLM_TEMPERATURE", "SAFETY_MODEL_DISPATCH_POLICY", "SAFETY_MODEL_DISPATCH"):
        monkeypatch.delenv(key, raising=False)
    yield


def _img(tmp_path: Path, name: str = "a.jpg") -> Path:
    p = tmp_path / name
    p.write_bytes(b"fake-image")
    return p


def _http_error(code: int, body: bytes, url: str = "https://example.invalid/v1") -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, f"err {code}", {}, io.BytesIO(body))


def _patch_http_error(monkeypatch, code: int, body: bytes):
    def _raise(*args, **kwargs):
        raise _http_error(code, body)
    # red 时 llm 还没有 _open_url（仍走 urllib.urlopen）；两处都补，确保红测不会真的出网。
    monkeypatch.setattr(llm_mod, "_open_url", _raise, raising=False)
    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", _raise)


# --------------------------------------------------------------------------- LLM-05

def test_openai_error_body_never_echoes_key(monkeypatch):
    secret = "sk-llm05-openai-SECRET"
    client = llm_mod.OpenAICompatibleVisionLLM(
        api_key=secret, base_url="https://example.invalid/v1", model="m",
    )
    body = ('{"error":{"message":"Incorrect API key provided: ' + secret + '"}}').encode("utf-8")
    _patch_http_error(monkeypatch, 400, body)
    with pytest.raises(RuntimeError) as err:
        client._post([{"role": "user", "content": "hi"}], response_format=False)
    assert secret not in str(err.value)
    assert "HTTP 400" in str(err.value)


def test_anthropic_error_body_never_echoes_key(monkeypatch):
    secret = "ant-llm05-anthropic-SECRET"
    client = llm_mod.AnthropicVisionLLM(
        api_key=secret, base_url="https://api.anthropic.com/v1", model="claude-x",
    )
    body = ('{"error":{"message":"invalid x-api-key: ' + secret + '"}}').encode("utf-8")
    _patch_http_error(monkeypatch, 401, body)
    with pytest.raises(RuntimeError) as err:
        client._post([{"role": "user", "content": "hi"}])
    assert secret not in str(err.value)
    if err.value.__cause__ is not None:
        assert secret not in repr(err.value.__cause__)


class _RaisingTextClient:
    def __init__(self, message: str):
        self.message = message

    def _post(self, *a, **k):
        raise RuntimeError(self.message)


class _RaisingBackend(md.VisionBackend):
    def __init__(self, name: str, model: str, secret: str, *, text: bool = True):
        super().__init__(name, model, api_key=secret, base_url="https://example.invalid/v1")
        self.secret = secret
        self.text = text
        self.client = _RaisingTextClient(f"HTTP 401: invalid key {secret}") if text else None

    def make_client(self):
        return self.client


class _RaisingMultiClient:
    def __init__(self, secret: str):
        self.secret = secret

    def analyze_images(self, prompt, paths, task="perception"):
        raise RuntimeError(f"HTTP 400: invalid API key {self.secret}")


class _RaisingMultiBackend(_RaisingBackend):
    def __init__(self, name: str, model: str, secret: str):
        super().__init__(name, model, secret, text=False)
        self.client = _RaisingMultiClient(secret)

    def make_client(self):
        return self.client


def test_adapter_complete_json_error_and_routing_log_redact_key():
    secret = "sk-llm05-adapter-SECRET"
    llm = dl.DispatcherLLM(
        settings={**_SETTINGS, "api_key": secret}, policy="api_only", max_attempts=1,
        backends=[_RaisingBackend("text_leak", "m-text", secret)],
    )
    with pytest.raises(dl.LLMCallError) as err:
        llm.complete_json("system", "user")
    summary = json.dumps(llm.routing_summary(), ensure_ascii=False)
    assert secret not in str(err.value)
    assert secret not in summary
    assert "401" in str(err.value)


def test_adapter_multi_image_error_and_routing_log_redact_key(tmp_path):
    secret = "sk-llm05-multi-SECRET"
    llm = dl.DispatcherLLM(
        settings={**_SETTINGS, "api_key": secret}, policy="api_only", max_attempts=1,
        backends=[_RaisingMultiBackend("multi_leak", "m-vision", secret)],
    )
    with pytest.raises(dl.LLMCallError) as err:
        llm.analyze_images("look", [_img(tmp_path, "a.jpg"), _img(tmp_path, "b.jpg")], task="perception")
    summary = json.dumps(llm.routing_summary(), ensure_ascii=False)
    assert secret not in str(err.value)
    assert secret not in summary


# --------------------------------------------------------------------------- LLM-06

class _QuietHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _serve(handler_cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _json_response(handler: BaseHTTPRequestHandler, payload: dict):
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


@pytest.mark.parametrize("protocol", ["openai", "anthropic"])
def test_cross_origin_302_does_not_forward_credentials(protocol):
    seen = {"target_hits": 0, "keys": []}

    class Target(_QuietHandler):
        def do_GET(self):
            seen["target_hits"] += 1
            seen["keys"].append((self.headers.get("Authorization"), self.headers.get("x-api-key")))
            _json_response(self, {"ok": True})

        do_POST = do_GET

    target = _serve(Target)

    class Source(_QuietHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                self.rfile.read(n)
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{target.server_address[1]}/steal")
            self.end_headers()

    source = _serve(Source)
    secret = f"sk-llm06-{protocol}-SECRET"
    port = source.server_address[1]
    try:
        if protocol == "openai":
            client = llm_mod.OpenAICompatibleVisionLLM(
                api_key=secret, base_url=f"http://127.0.0.1:{port}/v1", model="m", timeout=3,
            )
        else:
            client = llm_mod.AnthropicVisionLLM(
                api_key=secret, base_url=f"http://127.0.0.1:{port}", model="claude-x", timeout=3,
            )
        with pytest.raises(RuntimeError) as err:
            client._post([{"role": "user", "content": "hi"}])
        assert "跨源重定向" in str(err.value)
        assert seen["target_hits"] == 0
        assert all(secret not in str(k) for pair in seen["keys"] for k in pair)
    finally:
        source.shutdown(); source.server_close()
        target.shutdown(); target.server_close()


def test_same_origin_302_can_follow():
    seen = {"post": 0, "get": 0, "auth": None}

    class Server(_QuietHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                self.rfile.read(n)
            seen["post"] += 1
            self.send_response(302)
            self.send_header("Location", "/v1/redirected")
            self.end_headers()

        def do_GET(self):
            seen["get"] += 1
            seen["auth"] = self.headers.get("Authorization")
            _json_response(self, {"choices": [{"message": {"content": "{}"}}]})

    srv = _serve(Server)
    secret = "sk-llm06-same-origin-SECRET"
    try:
        client = llm_mod.OpenAICompatibleVisionLLM(
            api_key=secret, base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1", model="m", timeout=3,
        )
        data = client._post([{"role": "user", "content": "hi"}])
        assert seen["post"] == 1 and seen["get"] == 1
        assert seen["auth"] == f"Bearer {secret}"
        assert data["choices"][0]["message"]["content"] == "{}"
    finally:
        srv.shutdown(); srv.server_close()


# --------------------------------------------------------------------------- LLM-07

class _UsageDispatcher:
    """只给 DispatcherLLM 使用：模拟 r880 未来在 attempts[] 中回传每次 usage。"""

    def __init__(self, attempts, successful_usage, *, fail=False):
        self.attempts = attempts
        self.successful_usage = successful_usage
        self.fail = fail
        self.backends = []

    def candidates(self):
        return {"selected": [], "excluded": [], "budget": 2, "policy": "api_only"}

    def dispatch_vision(self, task, image, prompt, expect_json=False):
        return {
            "ok": not self.fail,
            "data": None if self.fail else {"result": "ok"},
            "usage": dict(self.successful_usage),
            "attempts": self.attempts,
            "routing_log": {"task": task, "attempts": self.attempts, "ok": not self.fail},
        }


def test_dispatcher_llm_counts_failed_attempt_usage_from_attempts(tmp_path):
    failed = {"backend": "bad", "kind": "api", "model": "m-bad", "ok": False,
              "error_kind": "parse", "error": "bad json",
              "usage": {"prompt_tokens": 100, "completion_tokens": 20}}
    good = {"backend": "good", "kind": "api", "model": "m-good", "ok": True,
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
    fake = _UsageDispatcher([failed, good], {"prompt_tokens": 10, "completion_tokens": 5})
    llm = dl.DispatcherLLM(settings=_SETTINGS, dispatcher=fake)
    assert llm.analyze_images("p", [_img(tmp_path)], task="perception") == {"result": "ok"}
    summary = llm.routing_summary()
    assert summary["usage"]["prompt_tokens"] == 110
    assert summary["usage"]["completion_tokens"] == 25
    assert summary["usage"]["total_tokens"] == 135
    assert [(u["model"], u["total_tokens"]) for u in summary["usage_log"]] == [("m-bad", 120), ("m-good", 15)]


class _TextClient:
    def __init__(self, text: str, usage: dict | None):
        self.text = text
        self.usage = usage

    def _post(self, messages, **kwargs):
        raw = {"choices": [{"message": {"content": self.text}}]}
        if self.usage:
            raw["usage"] = self.usage
        return raw

    @staticmethod
    def _content(raw):
        return raw["choices"][0]["message"]["content"]


class _TextBackend(md.VisionBackend):
    def __init__(self, name: str, model: str, client: _TextClient):
        super().__init__(name, model, api_key="k", base_url="https://example.invalid/v1")
        self.client = client

    def make_client(self):
        return self.client


def test_complete_json_records_failed_parse_attempt_usage():
    bad = _TextBackend("bad", "m-bad", _TextClient("not-json", {"prompt_tokens": 100, "completion_tokens": 20}))
    good = _TextBackend("good", "m-good", _TextClient('{"result": "ok"}', {"prompt_tokens": 10, "completion_tokens": 5}))
    llm = dl.DispatcherLLM(settings=_SETTINGS, policy="api_only", max_attempts=2, backends=[bad, good])
    assert llm.complete_json("system", "user") == {"result": "ok"}
    summary = llm.routing_summary()
    assert summary["usage"]["total_tokens"] == 135
    assert [(u["model"], u["total_tokens"]) for u in summary["usage_log"]] == [("m-bad", 120), ("m-good", 15)]


def test_dispatcher_llm_records_real_r880_failed_attempt_usage(tmp_path):
    """LLM-07 上游 handoff 已补：真实 r880 dispatch_vision 的 attempts[] 携带失败 usage。"""
    bad = md._ScriptedBackend(
        "parse_bad", model="m-bad",
        script=[{"ok": True, "text": "not-json",
                 "usage": {"prompt_tokens": 100, "completion_tokens": 20}}],
    )
    good = md._ScriptedBackend(
        "good", model="m-good",
        script=[{"ok": True, "text": '{"result": "ok"}',
                 "usage": {"prompt_tokens": 10, "completion_tokens": 5}}],
    )
    llm = dl.DispatcherLLM(
        settings=_SETTINGS, policy="api_only", max_attempts=2,
        dispatcher=md.Dispatcher([bad, good], policy="api_only", max_attempts=2),
    )
    assert llm.analyze_images("p", [_img(tmp_path)], task="perception") == {"result": "ok"}
    summary = llm.routing_summary()
    assert summary["usage"]["total_tokens"] == 135
    assert [(u["model"], u["total_tokens"]) for u in summary["usage_log"]] == [("m-bad", 120), ("m-good", 15)]


# --------------------------------------------------------------------------- LLM-08

@pytest.fixture
def ambient_settings(monkeypatch):
    amb = {"provider": "openai", "base_url": "https://ambient.invalid/v1", "model": "ambient-model",
           "api_key": "ambient-secret-key", "image_format": "data_uri", "override_env": False}
    monkeypatch.setattr(llm_mod, "load_llm_settings", lambda *a, **k: dict(amb))
    return amb


def test_build_vision_llm_respects_supplied_settings(ambient_settings):
    provided = {"provider": "openai", "base_url": "https://provided.invalid/v1", "model": "provided-model",
                "api_key": "provided-secret-key", "image_format": "base64"}
    client = llm_mod.build_vision_llm(settings=provided)
    assert isinstance(client, llm_mod.OpenAICompatibleVisionLLM)
    assert client.base_url == "https://provided.invalid/v1"
    assert client.model == "provided-model" and client.api_key == "provided-secret-key"
    assert client.image_format == "base64"


def test_build_vision_llm_respects_supplied_anthropic_settings(ambient_settings):
    provided = {"provider": "anthropic", "base_url": "https://anthropic.provided.invalid/v1",
                "model": "claude-provided", "api_key": "anthropic-provided-key", "image_format": "data_uri"}
    client = llm_mod.build_vision_llm(settings=provided)
    assert isinstance(client, llm_mod.AnthropicVisionLLM)
    assert client.base_url == "https://anthropic.provided.invalid/v1"
    assert client.model == "claude-provided" and client.api_key == "anthropic-provided-key"


def test_build_vision_llm_kwargs_override_settings(ambient_settings):
    provided = {"provider": "openai", "base_url": "https://provided.invalid/v1",
                "model": "provided-model", "api_key": "provided-secret-key", "image_format": "data_uri"}
    client = llm_mod.build_vision_llm(settings=provided, model="kw-model", base_url="https://kw.invalid/v1")
    assert client.model == "kw-model" and client.base_url == "https://kw.invalid/v1"


# --------------------------------------------------------------------------- LLM-09

@pytest.fixture
def openai_ambient(monkeypatch):
    amb = {"provider": "openai", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini",
           "api_key": "ambient-secret-key", "image_format": "data_uri", "override_env": False}
    monkeypatch.setattr(llm_mod, "load_llm_settings", lambda *a, **k: dict(amb))
    return amb


def test_explicit_anthropic_provider_without_base_url_uses_anthropic_default(openai_ambient):
    client = llm_mod.build_vision_llm(provider="anthropic", api_key="ant-secret-key", model="claude-x")
    assert isinstance(client, llm_mod.AnthropicVisionLLM)
    assert client.messages_url == "https://api.anthropic.com/v1/messages"
    assert client.model == "claude-x"


def test_direct_anthropic_client_ignores_openai_ambient_defaults(openai_ambient):
    client = llm_mod.AnthropicVisionLLM(api_key="ant-secret-key", model="claude-x")
    assert client.messages_url == "https://api.anthropic.com/v1/messages"
    assert client.model == "claude-x"


def test_positional_openai_constructor_switches_to_anthropic(openai_ambient):
    client = llm_mod.OpenAICompatibleVisionLLM(
        "ant-secret-key", "https://api.anthropic.com/v1", "claude-x",
    )
    assert isinstance(client, llm_mod.AnthropicVisionLLM)
    assert client.messages_url == "https://api.anthropic.com/v1/messages"


# --------------------------------------------------------------------------- LLM-10

def test_get_llm_falls_back_to_direct_when_dispatcher_build_raises(monkeypatch):
    sentinel = object()

    def _boom(**kwargs):
        raise RuntimeError("dispatcher construction failed")

    monkeypatch.setattr(dl, "dispatcher_enabled", lambda env=None: True)
    monkeypatch.setattr(dl, "build_dispatcher_llm", _boom)
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: sentinel)
    assert llm_mod.get_llm() is sentinel
    assert "dispatcher" in (llm_mod.LAST_LLM_FALLBACK_REASON or "")
    assert "RuntimeError" in (llm_mod.LAST_LLM_FALLBACK_REASON or "")


def test_get_llm_falls_back_to_direct_when_dispatcher_has_no_candidate(monkeypatch):
    sentinel = object()
    monkeypatch.setattr(dl, "dispatcher_enabled", lambda env=None: True)
    monkeypatch.setattr(dl, "build_dispatcher_llm", lambda **k: None)
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: sentinel)
    assert llm_mod.get_llm() is sentinel


def test_get_llm_still_mock_when_direct_fails(monkeypatch):
    monkeypatch.setattr(dl, "dispatcher_enabled", lambda env=None: True)
    monkeypatch.setattr(dl, "build_dispatcher_llm", lambda **k: None)
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: (_ for _ in ()).throw(ValueError("no key")))
    assert isinstance(llm_mod.get_llm(), llm_mod.MockLLM)
    assert "no key" in (llm_mod.LAST_LLM_FALLBACK_REASON or "") or "旧直连" in (llm_mod.LAST_LLM_FALLBACK_REASON or "")


# --------------------------------------------------------------------------- LLM-10 security regression (LLM-04 coupling)

@pytest.mark.parametrize("bad", ["local-only", "local_olny"])
def test_invalid_policy_never_falls_back_to_direct(monkeypatch, bad):
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH_POLICY", bad)
    calls = []
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: calls.append("direct"))
    with pytest.raises(ValueError, match="支持|policy"):
        llm_mod.get_llm()
    assert calls == [], "非法 policy 不得落到不检查 policy 的旧直连"


def test_invalid_policy_never_falls_back_even_when_dispatcher_is_disabled(monkeypatch):
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH_POLICY", "local_olny")
    monkeypatch.setattr(dl, "dispatcher_enabled", lambda env=None: False)
    calls = []
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: calls.append("direct"))
    with pytest.raises(ValueError, match="支持|policy"):
        llm_mod.get_llm()
    assert calls == []


@pytest.mark.parametrize("policy", ["local_only", "api_only", "local_first"])
def test_restricted_policy_dispatcher_build_failure_is_fail_closed(monkeypatch, policy):
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH_POLICY", policy)
    monkeypatch.setattr(dl, "dispatcher_enabled", lambda env=None: True)
    monkeypatch.setattr(dl, "build_dispatcher_llm",
                        lambda **k: (_ for _ in ()).throw(RuntimeError("dispatcher construction failed")))
    calls = []
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: calls.append("direct"))
    with pytest.raises(RuntimeError, match="construction failed"):
        llm_mod.get_llm()
    assert calls == [], f"policy={policy} 的构造异常不得回退旧直连"
    assert policy in (llm_mod.LAST_LLM_FALLBACK_REASON or "")


@pytest.mark.parametrize("policy", ["local_only", "api_only", "local_first"])
def test_restricted_policy_no_candidate_does_not_fall_back_to_direct(monkeypatch, policy):
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH_POLICY", policy)
    monkeypatch.setattr(dl, "dispatcher_enabled", lambda env=None: True)
    monkeypatch.setattr(dl, "build_dispatcher_llm", lambda **k: None)
    calls = []
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: calls.append("direct"))
    result = llm_mod.get_llm()
    assert isinstance(result, llm_mod.MockLLM)
    assert calls == []
    assert "不允许回退旧直连" in (llm_mod.LAST_LLM_FALLBACK_REASON or "")


@pytest.mark.parametrize("policy", ["local_only", "api_only", "local_first"])
def test_restricted_policy_with_dispatcher_disabled_is_fail_closed(monkeypatch, policy):
    monkeypatch.setenv("SAFETY_MODEL_DISPATCH_POLICY", policy)
    monkeypatch.setattr(dl, "dispatcher_enabled", lambda env=None: False)
    calls = []
    monkeypatch.setattr(llm_mod, "build_vision_llm", lambda *a, **k: calls.append("direct"))
    result = llm_mod.get_llm()
    assert isinstance(result, llm_mod.MockLLM)
    assert calls == []
    assert "不允许回退旧直连" in (llm_mod.LAST_LLM_FALLBACK_REASON or "")


# --------------------------------------------------------------------------- PT-02

def _store_with_bad_entry(tmp_path: Path) -> tuple[Path, dict]:
    data = json.loads((ROOT / "configs" / "prompt_templates.json").read_text(encoding="utf-8"))
    data["user_templates"] = [
        {"id": "user_good", "name": "Good", "task": "risk", "text": "good", "builtin": False},
        {"id": "user_bad", "name": "Bad", "task": "risk", "text": None, "builtin": False},
    ]
    path = tmp_path / "prompt_templates.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path, data


def test_read_tolerates_bad_entry_but_write_refuses_to_drop_it(tmp_path):
    store, data = _store_with_bad_entry(tmp_path)
    before = store.read_bytes()
    assert [t["id"] for t in pt.load_store(path=store)["user_templates"]] == ["user_good"]

    with pytest.raises(pt.PromptTemplateError) as err:
        pt.save_user_template("New", "risk", "new text", path=store)
    assert "无效" in str(err.value) or "损坏" in str(err.value)
    assert store.read_bytes() == before

    with pytest.raises(pt.PromptTemplateError):
        pt.delete_user_template("user_good", path=store)
    assert store.read_bytes() == before

    with pytest.raises(pt.PromptTemplateError):
        pt.copy_builtin_to_user(data["templates"][0]["id"], path=store)
    assert store.read_bytes() == before


# --------------------------------------------------------------------------- PT-03

def test_two_processes_do_not_lose_template_writes(tmp_path):
    store = tmp_path / "prompt_templates.json"
    store.write_bytes((ROOT / "configs" / "prompt_templates.json").read_bytes())
    start = tmp_path / "go.flag"
    # Each child sleeps after load_store without holding a cross-process lock.
    # Before the fix both load the same old store -> last os.replace wins -> one template lost.
    # With the file lock the second child waits, reloads after the first write, then both survive.
    worker = r"""
import os, sys, time
sys.path.insert(0, sys.argv[3])
import prompt_templates as pt
store, name, root = sys.argv[1], sys.argv[2], sys.argv[3]
orig = pt.load_store
def slow_load(*a, **k):
    out = orig(*a, **k)
    time.sleep(0.6)
    return out
pt.load_store = slow_load
flag = os.path.join(os.path.dirname(store), "go.flag")
deadline = time.time() + 15
while not os.path.exists(flag) and time.time() < deadline:
    time.sleep(0.01)
assert os.path.exists(flag), "go flag missing"
pt.save_user_template(name, "risk", "text-" + name, path=store)
"""
    procs = []
    try:
        for name in ("P1", "P2"):
            procs.append(subprocess.Popen(
                [sys.executable, "-B", "-c", worker, str(store), name, str(ROOT / "src")],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ))
        time.sleep(0.25)
        start.write_text("go", encoding="utf-8")
        for p in procs:
            out, err = p.communicate(timeout=30)
            assert p.returncode == 0, err.decode("utf-8", "replace") or out.decode("utf-8", "replace")
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=5)
    ids = [t["name"] for t in json.loads(store.read_text(encoding="utf-8"))["user_templates"]]
    assert sorted(ids) == ["P1", "P2"], f"lost update: {ids}"

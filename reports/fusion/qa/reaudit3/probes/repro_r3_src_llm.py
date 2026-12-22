"""R3 src-llm 独立复现探针（只读；只写系统临时目录/内存，不改 src/ 配置）。

运行：.venv\\Scripts\\python.exe reports\\fusion\\qa\\reaudit3\\probes\\repro_r3_src_llm.py
"""
from __future__ import annotations

import io
import json
import sys
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import llm as llm_mod  # noqa: E402
import dispatcher_llm_r884 as dl  # noqa: E402
import model_dispatcher_r880 as md  # noqa: E402


class _Resp:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _http400(url: str) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url, 400, "Bad Request", {}, io.BytesIO(b'{"error":"response_format not supported"}')
    )


def probe_p1_complete_json_400_downgrade():
    """P1: DispatcherLLM.complete_json 的 client 被 _tune_client 压到 max_attempts=1，
    因此 llm._post 的 400 -> 去 response_format 重试分支被跳过。"""
    seen = []
    orig = llm_mod._open_url

    def fake_open(req, timeout=None):
        payload = json.loads(req.data.decode("utf-8"))
        has_rf = "response_format" in payload
        seen.append(has_rf)
        if has_rf:
            raise _http400(req.full_url)
        return _Resp(b'{"choices":[{"message":{"content":"{\\"ok\\": true}"}}]}')

    llm_mod._open_url = fake_open
    try:
        backend = md.OpenAICompatBackend(
            "b1", "m", base_url="https://example.invalid/v1", api_key="test-key",
        )
        disp = md.Dispatcher([backend], policy="api_only", max_attempts=2)
        dllm = dl.DispatcherLLM(
            settings={"model": "m", "api_key": "test-key", "base_url": "https://example.invalid/v1"},
            dispatcher=disp,
        )
        err = None
        try:
            dllm.complete_json("system", "user")
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {exc}"
        dispatcher_calls = list(seen)

        # 对照：未经过 _tune_client 的同一个客户端类
        seen.clear()
        ctl = llm_mod.OpenAICompatibleVisionLLM(
            api_key="test-key", base_url="https://example.invalid/v1", model="m",
        )
        ctl._post([{"role": "user", "content": "hi"}], response_format=True)
        control_calls = list(seen)
    finally:
        llm_mod._open_url = orig

    print("P1 complete_json 400 downgrade")
    print("  dispatcher_complete_json_calls(response_format present per HTTP):", dispatcher_calls)
    print("  dispatcher_complete_json_error:", (err or "")[:160])
    print("  control_untuned_calls:", control_calls)
    print("  dispatcher_succeeded:", err is None)


def probe_p2_capture_client_usage_wrapper_stack():
    """P2: _capture_client_usage 每次调用都在 client._post 上再套一层，层数无界。"""
    class _Client:
        def _post(self, *a, **k):
            return {"usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3}}

    c = _Client()
    depth_hit = None
    err = None
    for i in range(1, 4000):
        dl._capture_client_usage(c, {})
        try:
            c._post()
        except RecursionError:
            depth_hit = i
            err = "RecursionError"
            break
    print("P2 _capture_client_usage wrapper stack")
    print("  wraps_before_failure:", depth_hit, "error:", err)


def probe_p3_total_only_usage():
    """P3: usage 只有 total_tokens 时 _norm_usage/_attempt_usage 丢掉整笔 usage。"""
    print("P3 total-tokens-only usage")
    print("  _norm_usage({total_tokens: 100}):", dl._norm_usage({"total_tokens": 100}))
    print("  _attempt_usage({usage:{total_tokens:100}}):",
          dl._attempt_usage({"usage": {"total_tokens": 100}}))

    backend = md._ScriptedBackend(
        "b", kind="api", model="m",
        script=[{"ok": True, "text": '{"x": 1}', "data": {"x": 1},
                 "usage": {"total_tokens": 100}}],
    )
    dllm = dl.DispatcherLLM(
        settings={"model": "m", "api_key": "k", "base_url": "https://x.invalid/v1"},
        dispatcher=md.Dispatcher([backend], policy="api_only", max_attempts=2),
    )
    out = dllm.analyze_images("p", [Path("frame.jpg")], task="perception")
    s = dllm.routing_summary()
    print("  analyze returned:", out)
    print("  routing usage:", s.get("usage"), "usage_log:", s.get("usage_log"))


def probe_p4_intranet_ipv6():
    """P3: _is_intranet_host 不认 ::1 / 0.0.0.0 / localhost. → 本机 IPv6 端点走系统代理。"""
    print("P4 _is_intranet_host loopback coverage")
    for h in ("127.0.0.1", "localhost", "::1", "0.0.0.0", "localhost."):
        print(f"  {h!r}: {llm_mod._is_intranet_host(h)}")


def probe_p5_remote_http_role_base_url():
    """P2 候选: model_roles 允许远程 http base_url（其它模块拒绝）。"""
    import model_roles as mr

    entry = {
        "role": "review.secondary", "enabled": True,
        "provider": "openai", "base_url": "http://api.review.example.com/v1",
        "model": "m", "model_family": "fam", "credential_ref": "MY_ROLE_KEY",
        "timeout_s": 10, "max_calls": 1, "max_tokens": 100,
        "budget": {"max_calls": 1, "max_tokens": 100},
        "independence_group": "g",
    }
    reg = mr.load_role_config({"version": "t", "agents": {"roles": [entry]}},
                              credential_resolver=lambda ref: True)
    cfg = reg["review.secondary"]
    print("P5 model_roles remote http base_url")
    print("  enabled:", cfg.enabled, "errors:", [e["code"] for e in cfg.errors])
    print("  base_url accepted:", cfg.base_url)
    rt = dl.SecondaryReviewRuntime(reg, env={"MY_ROLE_KEY": "sk-test-role-key-123456"})
    backend = rt._get_backend()
    print("  runtime backend:", type(backend).__name__, "base_url:", backend.base_url,
          "key_configured:", backend.key_configured())


def probe_p9_override_env_string():
    """P3: override_env 用 bool()，字符串 'false' 被当 True（覆盖环境变量）。"""
    s = llm_mod.validate_llm_settings({"override_env": "false", "api_key": "k"})
    print("P9 override_env string-bool")
    print("  override_env='false' ->", s["override_env"])


def probe_p6_pick_image_fallback():
    """P3: _pick_image 在 source_image 不匹配时静默取第一帧。"""
    class _F:
        def __init__(self, name):
            self.source_image = name
            self.risk_type = "x"

    rt = object.__new__(dl.SecondaryReviewRuntime)
    picked = rt._pick_image([_F("missing_frame.jpg")], [Path("a.jpg"), Path("b.jpg")])
    print("P6 _pick_image fallback")
    print("  picked:", picked, "for source_image=missing_frame.jpg among a.jpg,b.jpg")


def probe_p7_llm_config_non_dict_json():
    """P3: llm_config.json 是合法 JSON 但不是对象（[]/null/字符串）时 load_llm_settings 抛 AttributeError。"""
    import tempfile

    print("P7 llm_config.json valid-JSON non-object")
    for text in ("[]", "null", '"abc"'):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "configs" / "llm_config.json"
            p.parent.mkdir(parents=True)
            p.write_text(text, encoding="utf-8")
            try:
                s = llm_mod.load_llm_settings(Path(d))
                print(f"  {text!r}: loaded, model={s.get('model')}")
            except Exception as exc:  # noqa: BLE001
                print(f"  {text!r}: RAISED {type(exc).__name__}: {exc}")


def probe_p8_local_first_cheap():
    """P2/P3: model_policy=cheap 让 local_first 先选云端（健康 ok 的 api 排在 unknown 的本机前）。"""
    local = md._ScriptedBackend("local", kind="local", model="local-m",
                                base_url="http://127.0.0.1:11434/v1",
                                script=[{"ok": True, "text": "{}"}])
    local.health = "unknown"
    cloud = md._ScriptedBackend("cloud", kind="api", model="cloud-m",
                                script=[{"ok": True, "text": "{}"}])
    cloud.health = "ok"
    d = md.Dispatcher([local, cloud], policy="local_first", model_policy="cheap")
    plan = d.candidates()
    print("P8 local_first + model_policy=cheap")
    print("  selected order:", [b.name for b in plan["selected"]])
    print("  local.health:", local.health, "cloud.health:", cloud.health)
    d2 = md.Dispatcher([local, cloud], policy="local_first", model_policy="auto")
    print("  auto-preference order:", [b.name for b in d2.candidates()["selected"]])


def probe_p10_remote_http_llm_settings():
    """P2: validate_llm_settings（及 server.validate_llm_base_url）接受远程 http 端点。"""
    s = llm_mod.validate_llm_settings({"base_url": "http://api.example.com/v1", "api_key": "k"})
    print("P10 llm settings remote http")
    print("  validate_llm_settings base_url accepted:", s["base_url"])
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from app.server import validate_llm_base_url
        print("  server.validate_llm_base_url accepted:", validate_llm_base_url("http://api.example.com/v1"))
    except Exception as exc:  # noqa: BLE001
        print("  server import/validate failed:", type(exc).__name__, exc)


def probe_p11_registry_remote_http():
    """P2: build_backends_from_registry 的 kind=api 远程 http 不拒 → auto/api_only 直接发 key/图片。"""
    reg = {"schema_version": 1, "models": [{
        "id": "httpapi", "kind": "api", "baseURL": "http://api.example.com/v1",
        "apiKeyEnv": "R3KEY", "model": "m", "capabilities": ["vision"], "enabled": True,
    }]}
    bs, notes = md.build_backends_from_registry(reg, env={"R3KEY": "sk-test-key-123456"})
    print("P11 dispatcher registry remote http")
    print("  built:", [(b.name, type(b).__name__, b.base_url, b.key_configured()) for b in bs])
    print("  skipped:", notes["skipped"])
    print("  candidates auto:", [b.name for b in md.Dispatcher(bs, policy="auto").candidates()["selected"]])


def main():
    probe_p1_complete_json_400_downgrade()
    probe_p2_capture_client_usage_wrapper_stack()
    probe_p3_total_only_usage()
    probe_p4_intranet_ipv6()
    probe_p5_remote_http_role_base_url()
    probe_p6_pick_image_fallback()
    probe_p7_llm_config_non_dict_json()
    probe_p8_local_first_cheap()
    probe_p9_override_env_string()
    probe_p10_remote_http_llm_settings()
    probe_p11_registry_remote_http()


if __name__ == "__main__":
    main()

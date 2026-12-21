"""tests/test_model_gateway_r816.py — 模型能力网关（r816）单测。

覆盖：注册表读写 / 健康检查（ok、needs_key、unreachable、missing_weights、401）/
本地端点发现（命名启发式、端口没开不报错）/ add_user_model 自动 fusion_source /
route 排序、fallback、policy、require_vision / 无 key 泄漏 / 探针脚本 JSON 模式。

全部用 127.0.0.1 上的临时 mock HTTP server，不访问外网、不调用聊天 API。
"""

from __future__ import annotations

import copy
import json
import re
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import model_gateway as gw  # noqa: E402

SECRET = "sk-test-SECRET-do-not-leak-9f3a"
DISCOVER_MODELS = [
    "qwen2.5-vl:7b",
    "qwen2.5vl:3b",
    "llava:13b",
    "minicpm-v",
    "gemma3:4b",
    "llama3.2-vision:11b",
    "qwen2.5-coder:7b",
    "qwen3:8b",
    "llama3.2:3b",
    "nomic-embed-text",
    "civil-model",
]


# ---------------------------------------------------------------------------
# mock HTTP server（只实现 GET /models）
# ---------------------------------------------------------------------------


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        srv = self.server
        srv.requests.append({"path": self.path, "auth": self.headers.get("Authorization")})
        delay = getattr(srv, "delay", 0.0)
        if delay:
            time.sleep(delay)
        route = srv.routes.get(self.path)
        if route is None:
            body = b'{"error":"not found"}'
            self.send_response(404)
        else:
            status, payload = route
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
            self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *args):  # 静音测试输出
        pass


@pytest.fixture()
def mock_http():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    srv.daemon_threads = True
    srv.requests = []
    srv.delay = 0.0
    srv.routes = {
        "/v1/models": (200, {"object": "list", "data": [{"id": m} for m in DISCOVER_MODELS]}),
        "/ok/v1/models": (200, {"object": "list", "data": [{"id": "deepseek/deepseek-v4.1-flash"}]}),
        "/auth/v1/models": (401, {"error": {"message": "invalid api key"}}),
        "/boom/v1/models": (500, {"error": "internal"}),
    }
    port = srv.server_address[1]
    thread = threading.Thread(
        target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
    )
    thread.start()
    try:
        yield srv, f"http://127.0.0.1:{port}", port
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=2.0)


def _free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _model(
    mid: str,
    kind: str = "local_weights",
    caps=("bbox", "vision"),
    *,
    health: str = "ok",
    weight: float = 0.3,
    tested: bool = False,
    ap50: float | None = None,
    enabled: bool = True,
    base_url: str | None = None,
    api_key_env: str | None = None,
    weights_paths=None,
) -> dict:
    ref: dict = {"tested": bool(tested)}
    if ap50 is not None:
        ref["pilot15_container_ap50"] = ap50
    return {
        "id": mid,
        "display_name": mid,
        "family": "test",
        "kind": kind,
        "baseURL": base_url,
        "apiKeyEnv": api_key_env,
        "model": mid,
        "weights_paths": list(weights_paths or []),
        "capabilities": list(caps),
        "cost_tier": "paid_api" if kind == "api" else "free_local",
        "latency_tier": "medium",
        "enabled": enabled,
        "fusion_source": bool({"vision", "bbox"} & set(caps)),
        "weight_for_fusion": weight,
        "tested": tested,
        "tested_accuracy_ref": ref,
        "last_health": {
            "status": health,
            "at": "2026-12-21T01:00:00+08:00" if health != "unknown" else None,
            "latency_ms": 1.0 if health != "unknown" else None,
        },
        "source": "builtin",
        "user_added": False,
        "origin": "builtin",
        "notes": "",
    }


@pytest.fixture()
def route_registry(tmp_path):
    dummy = tmp_path / "dummy.pt"
    dummy.write_bytes(b"x")
    w = [str(dummy)]
    models = [
        _model("api_main", "api", ("vision", "risk", "bbox"), weight=0.35, tested=True,
               ap50=0.6923, base_url="https://api.example.com/v1", api_key_env="GW_ROUTE_KEY"),
        _model("api_unhealthy", "api", ("vision", "risk", "bbox"), health="unreachable",
               weight=0.35, tested=True, ap50=0.99,
               base_url="https://api.example.com/v1", api_key_env="GW_ROUTE_KEY"),
        _model("api_needs_key", "api", ("vision", "risk"), health="needs_key", weight=0.3,
               base_url="https://api.example.com/v1", api_key_env="GW_ROUTE_KEY"),
        _model("api_risk_no_vision", "api", ("risk",), weight=0.2,
               base_url="https://api.example.com/v1", api_key_env="GW_ROUTE_KEY"),
        _model("local_ens", "local_weights", ("bbox", "vision"), weight=0.30,
               tested=True, ap50=0.5665, weights_paths=w),
        _model("local_gdino", "local_weights", ("bbox", "vision"), weight=0.08,
               tested=True, ap50=0.5334, weights_paths=w),
        _model("local_owl", "local_weights", ("bbox", "vision"), weight=0.08,
               tested=True, ap50=0.4761, weights_paths=w),
        _model("disabled_local", "local_weights", ("bbox", "vision"), weight=0.3,
               tested=True, ap50=0.99, enabled=False, weights_paths=w),
        _model("user_endpoint_vl", "local_endpoint", ("vision", "risk"), health="unknown",
               weight=0.3, base_url="http://127.0.0.1:11434/v1"),
        _model("user_endpoint_bbox", "local_endpoint", ("vision", "bbox"), health="unknown",
               weight=0.3, base_url="http://127.0.0.1:11434/v1"),
        _model("user_endpoint_text", "local_endpoint", ("text",), weight=0.3,
               base_url="http://127.0.0.1:11434/v1"),
        _model("user_api_text", "api", ("text",), weight=0.3,
               base_url="https://api.example.com/v1", api_key_env="GW_ROUTE_KEY"),
    ]
    return {"schema_version": 1, "updated_at": None, "models": models}


# ---------------------------------------------------------------------------
# 1. 注册表 load / save / 内置契约
# ---------------------------------------------------------------------------


def test_load_registry_missing_returns_empty(tmp_path):
    reg = gw.load_registry(tmp_path / "does_not_exist.json")
    assert reg["models"] == []
    assert not (tmp_path / "does_not_exist.json").exists()


def test_save_and_load_roundtrip_atomic(tmp_path):
    path = tmp_path / "nested" / "registry.json"
    reg = {"schema_version": 1, "models": [_model("a", base_url=None, weights_paths=["x.pt"])]}
    written = gw.save_registry(reg, path)
    assert written == path and path.exists()
    assert not path.with_name(path.name + ".tmp").exists()
    loaded = gw.load_registry(path)
    assert loaded["models"][0]["id"] == "a"
    assert loaded["updated_at"]
    # 输入不应被改 updated_at
    assert "updated_at" not in reg or reg.get("updated_at") != loaded["updated_at"]


def test_load_registry_tolerates_list_and_id_map():
    as_list = gw.normalize_registry([_model("a")])
    assert [m["id"] for m in as_list["models"]] == ["a"]
    as_map = gw.normalize_registry({"a": _model("a"), "b": _model("b")})
    assert sorted(m["id"] for m in as_map["models"]) == ["a", "b"]


def test_load_registry_invalid_json_raises_value_error(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        gw.load_registry(bad)


def test_builtin_registry_contract_and_no_secret():
    path = gw.REGISTRY_PATH
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    reg = gw.load_registry(path)
    models = reg["models"]
    assert [m["id"] for m in models] == [
        "deepseek_vlm",
        "coco_yolo_ens",
        "yolo_world",
        "grounding_dino",
        "owlv2",
        "ctg2_yolo11s",
    ]
    required = {
        "id", "display_name", "family", "kind", "baseURL", "apiKeyEnv", "weights_paths",
        "capabilities", "cost_tier", "latency_tier", "enabled", "weight_for_fusion",
        "tested_accuracy_ref", "last_health", "fusion_source", "tested",
    }
    # 与 configs/fusion_sources.json 对齐的内置启停/权重（2026-12-21 01:50 版）
    expected_enabled_weight = {
        "deepseek_vlm": (True, 1.0),
        "coco_yolo_ens": (True, 0.4),
        "yolo_world": (False, 0.15),
        "grounding_dino": (True, 0.5),
        "owlv2": (True, 0.7),
        "ctg2_yolo11s": (False, 0.3),
    }
    for entry in models:
        assert required <= set(entry), f"{entry.get('id')} 缺字段: {required - set(entry)}"
        assert entry["kind"] in gw.VALID_KINDS
        assert set(entry["capabilities"]) <= set(gw.VALID_CAPABILITIES)
        want_enabled, want_weight = expected_enabled_weight[entry["id"]]
        assert entry["enabled"] is want_enabled
        assert isinstance(entry["weight_for_fusion"], (int, float))
        assert entry["weight_for_fusion"] == pytest.approx(want_weight)
        assert 0.0 <= entry["weight_for_fusion"] <= 1.0
        assert entry["tested_accuracy_ref"].get("tested") is True
        assert "ref" in entry["tested_accuracy_ref"]
        assert entry["last_health"].get("status") in ("ok", "unknown", "needs_key", "unreachable", "missing_weights")
        if entry.get("preds_path"):
            assert (ROOT / entry["preds_path"]).exists(), entry["preds_path"]
        # 不能出现明文 key 字段 / key 字样值
        for forbidden in ("api_key", "apiKey", "key", "secret", "token", "password"):
            assert forbidden not in entry, f"{entry['id']} 不应含字段 {forbidden}"

    api = models[0]
    assert api["family"] == "deepseek" and api["kind"] == "api"
    assert api["baseURL"] == "https://api.commandcode.ai/provider/v1"
    assert api["model"] == "deepseek/deepseek-v4.1-flash"
    assert {"vision", "risk", "bbox"} <= set(api["capabilities"])
    assert api["apiKeyEnv"] == "COMMANDCODE_API_KEY"
    assert re.fullmatch(r"[A-Z][A-Z0-9_]*", api["apiKeyEnv"])
    assert api["weights_paths"] == []
    assert api["fusion_source"] is True

    for entry in models[1:]:
        assert entry["kind"] == "local_weights"
        assert entry["family"] in ("local_yolo", "openvocab")
        assert {"bbox", "vision"} <= set(entry["capabilities"])
        assert entry["cost_tier"] == "free_local"
        assert entry["weights_paths"], f"{entry['id']} 缺 weights_paths"
        assert entry["fusion_source"] is True
        # 至少一个权重路径在本机存在；仓库内相对路径必须存在
        assert any(gw.resolve_weights_path(p).exists() for p in entry["weights_paths"])
        for rel in entry["weights_paths"]:
            if not Path(rel).is_absolute():
                assert gw.resolve_weights_path(rel).exists(), rel

    # 无明文 key / Authorization 头
    assert "sk-" not in text
    assert "Bearer " not in text
    assert "Authorization" not in text
    # 声明的测试引用文件确实存在
    for entry in models:
        ref = entry["tested_accuracy_ref"].get("ref")
        if ref:
            assert (ROOT / ref).exists(), ref


# ---------------------------------------------------------------------------
# 2. check_health
# ---------------------------------------------------------------------------


def test_check_health_api_ok_with_key_and_no_key_leak(mock_http, monkeypatch):
    srv, base, _ = mock_http
    monkeypatch.setenv("GW_TEST_API_KEY", SECRET)
    entry = {"id": "u", "kind": "api", "baseURL": f"{base}/ok/v1", "apiKeyEnv": "GW_TEST_API_KEY"}
    res = gw.check_health(entry, timeout=2.0)

    assert res["status"] == "ok"
    assert res["http_status"] == 200
    assert res["latency_ms"] >= 0
    assert res["key_configured"] is True
    assert res["key_env"] == "GW_TEST_API_KEY"
    assert entry["last_health"]["status"] == "ok"
    assert entry["last_health"]["latency_ms"] == res["latency_ms"]
    assert srv.requests[-1]["path"] == "/ok/v1/models"
    assert srv.requests[-1]["auth"] == f"Bearer {SECRET}"
    # 返回结果和 last_health 都不能回显 key（正常路径也不打码，完全不出现）
    blob = json.dumps(res, ensure_ascii=False) + json.dumps(entry["last_health"], ensure_ascii=False)
    assert SECRET not in blob
    assert "***" not in blob


def test_check_health_api_without_key_needs_key_and_sends_no_request(mock_http, monkeypatch):
    srv, base, _ = mock_http
    monkeypatch.delenv("GW_TEST_API_KEY", raising=False)
    entry = {"id": "u", "kind": "api", "baseURL": f"{base}/ok/v1", "apiKeyEnv": "GW_TEST_API_KEY"}
    before = len(srv.requests)
    res = gw.check_health(entry, timeout=2.0)

    assert res["status"] == "needs_key"
    assert res["http_status"] is None
    assert res["key_configured"] is False
    assert "GW_TEST_API_KEY" in res["detail"]  # 只报 env 名
    assert len(srv.requests) == before  # 没发任何请求
    assert entry["last_health"]["status"] == "needs_key"
    assert SECRET not in json.dumps(res, ensure_ascii=False)


def test_check_health_api_missing_api_key_env_field_needs_key(mock_http):
    _, base, _ = mock_http
    entry = {"id": "u", "kind": "api", "baseURL": f"{base}/ok/v1"}
    res = gw.check_health(entry, timeout=2.0, env={})
    assert res["status"] == "needs_key"
    assert res["key_configured"] is False


def test_check_health_api_401_with_key_is_needs_key_and_no_leak(mock_http):
    srv, base, _ = mock_http
    entry = {"id": "u", "kind": "api", "baseURL": f"{base}/auth/v1", "apiKeyEnv": "GW_TEST_API_KEY"}
    res = gw.check_health(entry, timeout=2.0, env={"GW_TEST_API_KEY": SECRET})
    assert res["status"] == "needs_key"
    assert res["http_status"] == 401
    assert "401" in res["detail"]
    assert srv.requests[-1]["auth"] == f"Bearer {SECRET}"
    assert SECRET not in json.dumps(res, ensure_ascii=False)
    assert SECRET not in json.dumps(entry, ensure_ascii=False)


def test_check_health_api_500_is_unreachable(mock_http):
    _, base, _ = mock_http
    entry = {"id": "u", "kind": "api", "baseURL": f"{base}/boom/v1", "apiKeyEnv": "K"}
    res = gw.check_health(entry, timeout=2.0, env={"K": SECRET})
    assert res["status"] == "unreachable"
    assert res["http_status"] == 500
    assert SECRET not in json.dumps(res, ensure_ascii=False)


def test_check_health_api_unreachable_closed_port():
    port = _free_port()
    entry = {"id": "u", "kind": "api", "baseURL": f"http://127.0.0.1:{port}/v1", "apiKeyEnv": "K"}
    res = gw.check_health(entry, timeout=1.0, env={"K": SECRET})
    assert res["status"] == "unreachable"
    assert res["http_status"] is None
    assert res["latency_ms"] >= 0
    assert "无法连接" in res["detail"]
    assert SECRET not in json.dumps(res, ensure_ascii=False)
    assert entry["last_health"]["status"] == "unreachable"


def test_check_health_local_endpoint_ok_no_auth_needed(mock_http):
    srv, base, _ = mock_http
    entry = {"id": "e", "kind": "local_endpoint", "baseURL": base, "apiKeyEnv": None}
    res = gw.check_health(entry, timeout=2.0, env={})
    assert res["status"] == "ok"
    assert res["http_status"] == 200
    assert srv.requests[-1]["path"] == "/v1/models"
    assert srv.requests[-1]["auth"] is None
    assert "qwen2.5vl:3b" in res["endpoint_models"]
    assert entry["last_health"]["status"] == "ok"


def test_check_health_local_weights_ok_and_missing(tmp_path):
    w = tmp_path / "w.pt"
    w.write_bytes(b"weights")
    missing = tmp_path / "gone.pt"
    entry = {"id": "lw", "kind": "local_weights", "weights_paths": [str(w)]}
    res = gw.check_health(entry)
    assert res["status"] == "ok"
    assert res["latency_ms"] >= 0
    assert entry["last_health"]["status"] == "ok"

    bad = {"id": "lw2", "kind": "local_weights", "weights_paths": [str(w), str(missing)]}
    res2 = gw.check_health(bad)
    assert res2["status"] == "missing_weights"
    assert res2["missing_paths"] == [str(missing)]
    assert bad["last_health"]["status"] == "missing_weights"

    empty = {"id": "lw3", "kind": "local_weights", "weights_paths": []}
    assert gw.check_health(empty)["status"] == "missing_weights"


# ---------------------------------------------------------------------------
# 3. 本地端点发现
# ---------------------------------------------------------------------------


def test_default_probe_list_matches_blueprint():
    assert gw.LOCAL_ENDPOINT_PROBES == (
        ("ollama", 11434),
        ("lm_studio", 1234),
        ("vllm", 8000),
        ("llama_cpp", 8080),
    )
    assert gw.DEFAULT_DISCOVERY_TIMEOUT == 1.0


def test_probe_and_discover_local_endpoints_vision_heuristic(mock_http):
    _, _, port = mock_http
    closed = _free_port()
    probes = [("ollama", port), ("lm_studio", closed)]

    records = gw.probe_local_endpoints(timeout=0.3, probes=probes)
    assert [r["status"] for r in records] == ["ok", "unreachable"]
    assert records[0]["provider"] == "ollama"
    assert records[0]["port"] == port
    assert records[0]["model_count"] == len(DISCOVER_MODELS)
    assert records[0]["url"] == f"http://127.0.0.1:{port}/v1/models"
    assert records[1]["status"] == "unreachable" and records[1]["model_count"] == 0

    models = gw.discover_local_endpoints(timeout=0.3, probes=probes)
    by_name = {m["name"]: m for m in models}
    assert set(by_name) == set(DISCOVER_MODELS)
    assert len(models) == len(DISCOVER_MODELS)

    for name in ("qwen2.5-vl:7b", "qwen2.5vl:3b", "llava:13b", "minicpm-v", "gemma3:4b", "llama3.2-vision:11b"):
        assert by_name[name]["vision"] is True, name
        assert by_name[name]["capabilities"] == ["vision", "risk"], name
    for name in ("qwen2.5-coder:7b", "qwen3:8b", "llama3.2:3b", "nomic-embed-text", "civil-model"):
        assert by_name[name]["vision"] is False, name
        assert by_name[name]["capabilities"] == ["text"], name

    for m in models:
        assert m["kind"] == "local_endpoint"
        assert m["baseURL"] == f"http://127.0.0.1:{port}/v1"
        assert m["provider"] == "ollama"
        assert m["port"] == port
        assert m["source"] == "discovered"
        assert m["id"].startswith("ollama_")
    assert by_name["qwen2.5vl:3b"]["id"] == "ollama_qwen2_5vl_3b"


def test_discover_closed_port_returns_empty_without_raising():
    closed = _free_port()
    started = time.perf_counter()
    out = gw.discover_local_endpoints(timeout=0.2, probes=[("closed", closed)])
    elapsed = time.perf_counter() - started
    assert out == []
    assert elapsed < 3.0


# ---------------------------------------------------------------------------
# 4. add_user_model
# ---------------------------------------------------------------------------


def test_add_user_model_api_vision_auto_fusion_and_saved_without_secret(tmp_path, monkeypatch):
    path = tmp_path / "model_registry.json"
    monkeypatch.setenv("MY_VLM_KEY", SECRET)
    entry = gw.add_user_model(
        "my_vlm",
        kind="api",
        base_url="https://api.example.com/v1",
        api_key_env="MY_VLM_KEY",
        model="my-vl-model",
        capabilities=["vision"],
        display_name="我的 VLM",
        registry_path=path,
    )
    assert entry["id"] == "my_vlm"
    assert entry["display_name"] == "我的 VLM"
    assert entry["enabled"] is True
    assert entry["weight_for_fusion"] == 0.3
    assert entry["tested"] is False
    assert entry["tested_accuracy_ref"]["tested"] is False
    assert entry["fusion_source"] is True  # vision -> 自动入多路
    assert entry["source"] == "user" and entry["user_added"] is True
    assert entry["origin"] == "user_api"
    assert entry["cost_tier"] == "paid_api"
    assert entry["apiKeyEnv"] == "MY_VLM_KEY"

    raw = path.read_text(encoding="utf-8")
    assert SECRET not in raw
    reg = gw.load_registry(path)
    assert [m["id"] for m in reg["models"]] == ["my_vlm"]

    sources = gw.fusion_sources_from_registry(reg)
    assert [s["id"] for s in sources] == ["my_vlm"]
    assert sources[0]["tested"] is False
    assert sources[0]["weight"] == 0.3
    assert sources[0]["note"] == "未实测·仅供参考"
    assert sources[0]["supports_bbox"] is False
    assert sources[0]["user_added"] is True


def test_add_user_model_local_weights_bbox_and_local_endpoint_text(tmp_path):
    path = tmp_path / "model_registry.json"
    w = tmp_path / "my_det.pt"
    w.write_bytes(b"weights")

    det = gw.add_user_model(
        "my_det",
        kind="local_weights",
        weights_paths=[str(w)],
        capabilities=["bbox", "vision"],
        registry_path=path,
    )
    assert det["fusion_source"] is True
    assert det["cost_tier"] == "free_local"
    assert det["origin"] == "user_weights"
    assert det["weights_paths"] == [str(w)]
    assert det["baseURL"] is None
    assert det["enabled"] is True and det["weight_for_fusion"] == 0.3 and det["tested"] is False

    llm = gw.add_user_model(
        "my_llm",
        kind="local_endpoint",
        base_url="http://127.0.0.1:11434/v1",
        model="qwen3:8b",
        capabilities=["text"],
        registry_path=path,
    )
    assert llm["fusion_source"] is False  # 纯文本不进多路
    assert llm["cost_tier"] == "free_local"
    assert llm["origin"] == "user_endpoint"
    assert llm["baseURL"] == "http://127.0.0.1:11434/v1"

    # 缺省 capabilities -> 仅 text，不进多路
    plain = gw.add_user_model(
        "plain_api", kind="api", base_url="https://api.example.com/v1",
        api_key_env="SOME_KEY", registry_path=path,
    )
    assert plain["capabilities"] == ["text"]
    assert plain["fusion_source"] is False

    sources = gw.fusion_sources_from_registry(gw.load_registry(path))
    assert [s["id"] for s in sources] == ["my_det"]
    assert sources[0]["supports_bbox"] is True
    assert sources[0]["tested"] is False


def test_add_user_model_duplicate_and_replace(tmp_path):
    path = tmp_path / "model_registry.json"
    first = gw.add_user_model("dup", kind="api", base_url="https://api.example.com/v1",
                              api_key_env="K", capabilities=["text"], registry_path=path)
    with pytest.raises(ValueError):
        gw.add_user_model("dup", kind="api", base_url="https://api.example.com/v1",
                          api_key_env="K", capabilities=["text"], registry_path=path)
    second = gw.add_user_model("dup", kind="api", base_url="https://api.example.com/v2",
                               api_key_env="K", capabilities=["text"], registry_path=path,
                               replace=True)
    assert second["baseURL"] == "https://api.example.com/v2"
    reg = gw.load_registry(path)
    assert [m["id"] for m in reg["models"]] == ["dup"]
    assert reg["models"][0]["baseURL"] == "https://api.example.com/v2"
    assert first["baseURL"] == "https://api.example.com/v1"


def test_add_user_model_in_registry_in_place_when_passed(tmp_path):
    reg = {"schema_version": 1, "models": []}
    entry = gw.add_user_model("mem_only", kind="local_weights", weights_paths=[str(tmp_path / "w.pt")],
                              capabilities=["bbox"], registry=reg, save=False)
    assert reg["models"] == [entry]
    assert not gw.REGISTRY_PATH.read_text(encoding="utf-8").count('"mem_only"')


def test_add_user_model_validation_and_raw_key_never_echoed(tmp_path):
    path = tmp_path / "model_registry.json"
    with pytest.raises(ValueError):
        gw.add_user_model("", kind="api", base_url="https://x.example/v1", api_key_env="K",
                          registry_path=path)
    with pytest.raises(ValueError):
        gw.add_user_model("x", kind="weird", registry_path=path)
    with pytest.raises(ValueError):  # api 缺 base_url
        gw.add_user_model("x", kind="api", api_key_env="K", registry_path=path)
    with pytest.raises(ValueError):  # api 缺 env 名
        gw.add_user_model("x", kind="api", base_url="https://x.example/v1", registry_path=path)
    with pytest.raises(ValueError):  # local_weights 缺权重
        gw.add_user_model("x", kind="local_weights", capabilities=["bbox"], registry_path=path)
    with pytest.raises(ValueError):  # 未知 capability
        gw.add_user_model("x", kind="api", base_url="https://x.example/v1", api_key_env="K",
                          capabilities=["vision", "nope"], registry_path=path)
    with pytest.raises(ValueError):  # 权重越界
        gw.add_user_model("x", kind="api", base_url="https://x.example/v1", api_key_env="K",
                          weight_for_fusion=1.5, registry_path=path)

    # 把明文 key 误填进 api_key_env 必须被拒绝，且错误信息/文件都不能出现该值
    with pytest.raises(ValueError) as excinfo:
        gw.add_user_model("x", kind="api", base_url="https://x.example/v1",
                          api_key_env=SECRET, capabilities=["vision"], registry_path=path)
    assert SECRET not in str(excinfo.value)
    assert not path.exists() or SECRET not in path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 5. route
# ---------------------------------------------------------------------------


def test_route_auto_bbox_order_reasons_chain_and_excluded(route_registry, monkeypatch):
    before = copy.deepcopy(route_registry)

    # route 绝不能触发健康检查/网络调用
    def _bomb(*args, **kwargs):
        raise AssertionError("route 不应调用 check_health / 网络")

    monkeypatch.setattr(gw, "check_health", _bomb)
    monkeypatch.setattr(gw, "_get_models", _bomb)

    result = gw.route("bbox", policy="auto", registry=route_registry)
    ids = [c["id"] for c in result["candidates"]]
    assert ids == ["api_main", "local_ens", "local_gdino", "local_owl", "user_endpoint_bbox"]
    assert result["primary"] == "api_main"
    assert result["fallback_chain"] == ids + ["rules", "human_review"]
    assert result["task"] == "bbox" and result["policy"] == "auto"

    first = result["candidates"][0]
    assert first["rank"] == 1
    assert first["kind"] == "api" and first["health_status"] == "ok"
    assert first["tested"] is True and first["accuracy"] == pytest.approx(0.6923)
    assert first["reasons"] and first["reason"] == "；".join(first["reasons"])
    assert any("能力匹配" in r for r in first["reasons"])
    assert any("API 视觉主路" in r for r in first["reasons"])
    assert any("实测参考" in r for r in first["reasons"])

    # 本地权重按实测 AP50 降序；未实测本地端点排最后
    assert [c["accuracy"] for c in result["candidates"][1:4]] == pytest.approx([0.5665, 0.5334, 0.4761])
    assert result["candidates"][4]["health_status"] == "unknown"
    assert "未实测" in result["candidates"][4]["reason"]
    assert any("unknown" in r for r in result["candidates"][4]["reasons"])

    excluded = {e["id"]: e for e in result["excluded"]}
    assert set(excluded) == {
        "api_unhealthy", "api_needs_key", "api_risk_no_vision", "disabled_local",
        "user_endpoint_vl", "user_endpoint_text", "user_api_text",
    }
    assert any("unreachable" in r for r in excluded["api_unhealthy"]["reasons"])
    assert any("needs_key" in r for r in excluded["api_needs_key"]["reasons"])
    assert any("enabled=false" in r for r in excluded["disabled_local"]["reasons"])
    assert any("能力不匹配" in r for r in excluded["user_endpoint_text"]["reasons"])

    assert result["terminal_notes"]["rules"] and result["terminal_notes"]["human_review"]
    assert route_registry == before  # 只读

    # list 形状的 registry 也接受
    as_list = gw.route("bbox", policy="auto", registry=route_registry["models"])
    assert [c["id"] for c in as_list["candidates"]] == ids


def test_route_auto_risk_tested_first_then_untested_api(route_registry):
    result = gw.route("risk", policy="auto", registry=route_registry)
    ids = [c["id"] for c in result["candidates"]]
    assert ids == ["api_main", "api_risk_no_vision", "user_endpoint_vl"]
    # risk 的 fallback 按蓝图：API 不可用 -> 本地 bbox 多路融合 -> rules -> human_review
    assert result["fallback_chain"] == ids + ["local_bbox_fusion", "rules", "human_review"]
    # 已实测优先于同层级的未实测 API
    assert result["candidates"][0]["tested"] is True
    assert result["candidates"][1]["tested"] is False
    # local_bbox_fusion 阶段只列本地 bbox 源（不含 API / 纯文本 / 停用源），按实测/精度排序
    fusion_ids = [s["id"] for s in result["local_fusion_sources"]]
    assert fusion_ids == ["local_ens", "local_gdino", "local_owl", "user_endpoint_bbox"]
    assert all("bbox" in s["capabilities"] for s in result["local_fusion_sources"])
    assert result["terminal_notes"]["local_bbox_fusion"]


def test_route_risk_without_api_key_still_offers_local_fusion_fallback():
    """真实默认注册表的当前状态：API 无 key -> risk 没有直接候选，但本地融合兜底仍在链上。"""
    reg = gw.load_registry()
    result = gw.route("risk", policy="auto", registry=reg)
    assert result["candidates"] == []  # 本地 bbox 源不做风险判定，不冒充直接候选
    assert result["primary"] is None
    assert result["fallback_chain"][:1] == ["local_bbox_fusion"]
    assert result["fallback_chain"][-2:] == ["rules", "human_review"]
    assert [s["id"] for s in result["local_fusion_sources"]] == [
        "coco_yolo_ens", "grounding_dino", "owlv2",
    ]
    # review_second_opinion 同理：本地 bbox 权重不做第二意见，只走融合兜底阶段
    review = gw.route("review_second_opinion", policy="auto", registry=reg)
    assert review["candidates"] == []
    assert review["fallback_chain"] == ["local_bbox_fusion", "rules", "human_review"]


def test_route_review_second_opinion_uses_vlm_not_bbox_weights(route_registry):
    result = gw.route("review_second_opinion", policy="auto", registry=route_registry)
    ids = [c["id"] for c in result["candidates"]]
    # 本地端点（VLM）可以做第二意见；只有 local_weights 的 bbox 权重不行
    assert ids == ["api_main", "api_risk_no_vision", "user_endpoint_vl", "user_endpoint_bbox"]
    assert not any(i.startswith(("local_", "disabled_")) for i in ids)
    assert result["fallback_chain"] == ids + ["local_bbox_fusion", "rules", "human_review"]
    excluded = {e["id"]: e for e in result["excluded"]}
    assert any("local_weights" in r for r in excluded["local_ens"]["reasons"])


def test_route_require_vision_filters(route_registry):
    result = gw.route("risk", require_vision=True, policy="auto", registry=route_registry)
    assert [c["id"] for c in result["candidates"]] == ["api_main", "user_endpoint_vl"]
    excluded = {e["id"]: e for e in result["excluded"]}
    assert any("require_vision" in r for r in excluded["api_risk_no_vision"]["reasons"])
    assert result["require_vision"] is True
    # bbox 候选都有 vision；text-only 模型即使有 vision 也不匹配 bbox
    bbox_result = gw.route("bbox", require_vision=True, policy="auto", registry=route_registry)
    assert "user_api_text" not in [c["id"] for c in bbox_result["candidates"]]


def test_route_local_only_never_returns_api(route_registry):
    result = gw.route("bbox", policy="local_only", registry=route_registry)
    ids = [c["id"] for c in result["candidates"]]
    assert ids == ["local_ens", "local_gdino", "local_owl", "user_endpoint_bbox"]
    assert all(c["kind"] != "api" for c in result["candidates"])
    assert result["fallback_chain"] == ids + ["rules", "human_review"]
    excluded = {e["id"]: e for e in result["excluded"]}
    assert any("local_only" in r for r in excluded["api_main"]["reasons"])
    assert "api_main" not in result["fallback_chain"]
    assert "local_only" in " ".join(result["notes"])


def test_route_api_only_only_api_and_no_local_terminal(route_registry):
    result = gw.route("risk", policy="api_only", registry=route_registry)
    ids = [c["id"] for c in result["candidates"]]
    assert ids == ["api_main", "api_risk_no_vision"]
    assert all(c["kind"] == "api" for c in result["candidates"])
    assert result["fallback_chain"] == ids + ["human_review"]
    assert "rules" not in result["fallback_chain"]
    assert "local_bbox_fusion" not in result["fallback_chain"]
    assert result["local_fusion_sources"] == []
    excluded = {e["id"]: e for e in result["excluded"]}
    assert any("api_only" in r for r in excluded["local_ens"]["reasons"])
    assert "local_ens" not in result["fallback_chain"]

    bbox = gw.route("bbox", policy="api_only", registry=route_registry)
    assert [c["id"] for c in bbox["candidates"]] == ["api_main"]
    assert bbox["fallback_chain"] == ["api_main", "human_review"]


def test_route_text_task_and_terminal(route_registry):
    result = gw.route("text", policy="auto", registry=route_registry)
    ids = [c["id"] for c in result["candidates"]]
    assert ids == ["user_api_text", "user_endpoint_text"]
    assert result["fallback_chain"] == ids + ["human_review"]  # 纯文本不接 rules
    assert "rules" not in result["fallback_chain"]


def test_route_health_ordering_unknown_last_and_weight_tiebreak(tmp_path):
    reg = {"models": [
        _model("unknown_high", "local_endpoint", ("vision", "risk"), health="unknown", weight=0.9,
               base_url="http://127.0.0.1:1/v1"),
        _model("ok_low", "local_endpoint", ("vision", "risk"), health="ok", weight=0.1,
               base_url="http://127.0.0.1:1/v1"),
        _model("ok_high", "local_endpoint", ("vision", "risk"), health="ok", weight=0.4,
               base_url="http://127.0.0.1:1/v1"),
        _model("missing_key", "api", ("vision", "risk"), health="needs_key", weight=0.5,
               base_url="https://api.example.com/v1", api_key_env="K"),
    ]}
    result = gw.route("risk", policy="auto", registry=reg)
    assert [c["id"] for c in result["candidates"]] == ["ok_high", "ok_low", "unknown_high"]
    assert result["candidates"][2]["health_status"] == "unknown"
    assert [e["id"] for e in result["excluded"]] == ["missing_key"]


def test_route_with_only_unhealthy_candidates_falls_back_to_terminals(tmp_path):
    reg = {"models": [
        _model("dead_api", "api", ("vision", "risk", "bbox"), health="unreachable",
               base_url="https://api.example.com/v1", api_key_env="K"),
        _model("no_weights", "local_weights", ("bbox", "vision"), health="missing_weights"),
    ]}
    result = gw.route("bbox", policy="auto", registry=reg)
    assert result["candidates"] == []
    assert result["primary"] is None
    assert result["fallback_chain"] == ["rules", "human_review"]
    assert result["local_fusion_sources"] == []
    assert {e["id"] for e in result["excluded"]} == {"dead_api", "no_weights"}

    api_only = gw.route("bbox", policy="api_only", registry=reg)
    assert api_only["candidates"] == []
    assert api_only["fallback_chain"] == ["human_review"]


def test_route_rejects_unknown_task_and_policy(route_registry):
    with pytest.raises(ValueError):
        gw.route("summarize_everything", registry=route_registry)
    with pytest.raises(ValueError):
        gw.route("bbox", policy="fastest", registry=route_registry)


# ---------------------------------------------------------------------------
# 6. fusion_sources_from_registry
# ---------------------------------------------------------------------------


def test_fusion_sources_filter_and_fields(tmp_path):
    w = tmp_path / "w.pt"
    w.write_bytes(b"x")
    reg = {"models": [
        _model("v_ok", "local_weights", ("bbox", "vision"), weight=0.4, tested=True, ap50=0.7,
               weights_paths=[str(w)]),
        _model("v_untested", "local_endpoint", ("vision",), weight=0.3, tested=False,
               base_url="http://127.0.0.1:11434/v1"),
        _model("txt", "local_endpoint", ("text",), weight=0.3,
               base_url="http://127.0.0.1:11434/v1"),
        _model("off", "local_weights", ("bbox",), enabled=False, weights_paths=[str(w)]),
        {**_model("no_fs", "local_weights", ("bbox", "vision"), weights_paths=[str(w)]),
         "fusion_source": False},
        {**_model("legacy_bbox", "local_weights", ("bbox", "vision"), weights_paths=[str(w)]),
         "fusion_source": None},
        _model("risk_only", "api", ("risk",), base_url="https://x.example/v1", api_key_env="K"),
    ]}
    # 清理 legacy_bbox 的 fusion_source，模拟旧条目缺字段
    reg["models"][5].pop("fusion_source", None)

    sources = gw.fusion_sources_from_registry(reg)
    assert [s["id"] for s in sources] == ["v_ok", "v_untested", "legacy_bbox"]

    ok = sources[0]
    assert ok["weight"] == 0.4 and ok["weight_for_fusion"] == 0.4
    assert ok["tested"] is True and ok["accuracy"] == pytest.approx(0.7)
    assert ok["supports_bbox"] is True and ok["note"] == ""
    assert ok["tested_accuracy_ref"]["pilot15_container_ap50"] == 0.7

    untested = sources[1]
    assert untested["tested"] is False and untested["accuracy"] is None
    assert untested["note"] == "未实测·仅供参考"
    assert untested["supports_bbox"] is False

    legacy = sources[2]
    assert legacy["supports_bbox"] is True and legacy["weight"] == 0.3


def test_fusion_sources_from_real_registry_are_enabled_builtins():
    sources = gw.fusion_sources_from_registry()
    assert [s["id"] for s in sources] == [
        "deepseek_vlm", "coco_yolo_ens", "grounding_dino", "owlv2",
    ]
    assert all(s["supports_bbox"] for s in sources)
    assert all(s["weight"] == s["weight_for_fusion"] for s in sources)
    assert [s["weight"] for s in sources] == pytest.approx([1.0, 0.4, 0.5, 0.7])
    assert all(s["tested"] is True for s in sources)
    # 停用的 yolo_world / ctg2_yolo11s 仍在 registry 登记，但不进多路
    all_ids = [m["id"] for m in gw.load_registry()["models"]]
    assert "yolo_world" in all_ids and "ctg2_yolo11s" in all_ids


# ---------------------------------------------------------------------------
# 7. 探针脚本（--json；不探测真实端口 -> --no-discover）
# ---------------------------------------------------------------------------


def test_probe_script_json_mode_with_local_weights_registry(tmp_path, capsys):
    import model_gateway_probe as probe  # conftest 已把 scripts/ 加入 sys.path

    w = tmp_path / "w.pt"
    w.write_bytes(b"weights")
    reg = {"schema_version": 1, "models": [
        _model("local_x", "local_weights", ("bbox", "vision"), weights_paths=[str(w)], tested=False),
    ]}
    reg_path = tmp_path / "reg.json"
    reg_path.write_text(json.dumps(reg), encoding="utf-8")

    rc = probe.main(["--json", "--no-discover", "--registry", str(reg_path)])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["health"][0]["id"] == "local_x"
    assert payload["health"][0]["status"] == "ok"
    assert payload["wrote_last_health"] is True
    assert payload["discovered_models"] == []
    assert payload["routes"]["bbox/auto"]["primary"] == "local_x"
    saved = gw.load_registry(reg_path)
    assert saved["models"][0]["last_health"]["status"] == "ok"

    # --no-write 不应改动 last_health
    rc2 = probe.main(["--json", "--no-discover", "--no-write", "--registry", str(reg_path)])
    assert rc2 == 0
    payload2 = json.loads(capsys.readouterr().out)
    assert payload2["wrote_last_health"] is False

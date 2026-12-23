"""r825：模型能力网关 / 本地模型发现接进 server + GUI。

覆盖：
- GET /api/gateway_status：注册表条目（id/display_name/kind/capabilities/enabled/health）、
  discovered_local、route_preview（bbox/risk × auto/local_only）、fusion 摘要、summary/cache；
- 健康检查只调用 model_gateway.check_health（GET /models，不调用聊天），超时 1.5s；
- 30–60s 缓存生效（重复请求不重复探测）、refresh=1 强制刷新、注册表变更自动失效；
- 失败/超时降级（条目 status=timeout/error、顶层 degraded、缺失/损坏注册表 200 + error、
  整个快照异常兜底），绝不 500 / 不挂起；
- 绝不返回 key 值 / 本机绝对路径（detail 中意外出现 key 也会被打码）；
- Windows 用户环境变量兜底（HKCU\\Environment；进程环境优先）；
- GUI 静态接线：「模型网关 / 本地模型发现」入口、区块、刷新按钮与手机 390 不溢出样式；
- 不破坏既有 AI 透明 / 模型准确率 / 融合来源接线（role=tab 仍为 9 个，既有入口 handler 不变）。
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
import types
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

pytest.importorskip("flask")
from server import create_app  # noqa: E402
import model_gateway as gw  # noqa: E402

SECRET = "sk-r825-super-secret-value-never-shown"
USER_SECRET = "sk-r825-windows-user-env-secret-never-shown"
LLM_ENV_KEYS = (
    "SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL", "SAFETY_LLM_IMAGE_FORMAT",
)

#: 与 model_gateway._discovered_entry 同形的本机发现结果（qwen2.5vl 走视觉启发式）。
DISCOVERED_LOCAL = [
    {
        "id": "ollama_qwen2_5vl_3b", "name": "qwen2.5vl:3b", "model": "qwen2.5vl:3b",
        "display_name": "qwen2.5vl:3b @ ollama:11434", "provider": "ollama", "port": 11434,
        "kind": "local_endpoint", "capabilities": ["vision", "risk"], "vision": True,
        "baseURL": "http://127.0.0.1:11434/v1", "source": "discovered",
    },
    {
        "id": "ollama_qwen3_8b", "name": "qwen3:8b", "model": "qwen3:8b",
        "display_name": "qwen3:8b @ ollama:11434", "provider": "ollama", "port": 11434,
        "kind": "local_endpoint", "capabilities": ["text"], "vision": False,
        "baseURL": "http://127.0.0.1:11434/v1", "source": "discovered",
    },
]


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    """临时项目根：只复制策略配置与 UI，不碰真实 configs/model_registry.json。"""
    for key in LLM_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    for key in ("GW_R825_API_KEY", "GW_R825_MISSING_KEY", "GW_R825_LIVE_KEY",
                "GW_R825_LIVE_MISSING", "GW_R825_USER_ENV_KEY"):
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "proj"
    (root / "ui").mkdir(parents=True)
    shutil.copy(ROOT / "ui" / "index.html", root / "ui")
    (root / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    return root


def _write_registry(root: Path, models: list, **extra) -> Path:
    payload = {
        "schema_version": 1,
        "updated_at": "2026-12-21T03:00:00+08:00",
        "models": models,
    }
    payload.update(extra)
    path = root / "configs" / "model_registry.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _get(client, path: str):
    response = client.get(path)
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json(), response


def _health_map(data: dict) -> dict:
    return {entry["id"]: entry["health"] for entry in data["entries"]}


def _route_ids(data: dict, policy: str, task: str) -> list:
    return [c["id"] for c in data["route_preview"][policy][task]["candidates"]]


# ---------------------------------------------------------------- 结构 / 路由 / 脱敏


def test_gateway_status_contract_health_route_discovery_and_fusion(proj, monkeypatch):
    monkeypatch.setenv("GW_R825_API_KEY", SECRET)

    weight_file = proj / "weights" / "r825-local-ok.pt"
    weight_file.parent.mkdir(parents=True)
    weight_file.write_bytes(b"fake-weights")

    registry = [
        {
            "id": "api_ok", "display_name": "测试 API 视觉模型", "family": "test", "kind": "api",
            "baseURL": "https://api.example.invalid/v1", "apiKeyEnv": "GW_R825_API_KEY",
            "model": "mock-vlm", "weights_paths": [],
            "capabilities": ["vision", "risk", "bbox"], "cost_tier": "paid_api",
            "enabled": True, "fusion_source": True, "weight_for_fusion": 1.0, "tested": False,
            # 故意放一个过期的 last_health：端点必须用新检查结果，不能拿旧值冒充。
            "last_health": {"status": "unreachable", "latency_ms": 999.0},
        },
        {
            "id": "needs_key_model", "display_name": "缺 Key 的 API 模型", "family": "test",
            "kind": "api", "baseURL": "https://api.example.invalid/v1",
            "apiKeyEnv": "GW_R825_MISSING_KEY", "capabilities": ["vision", "risk"],
            "enabled": True, "weight_for_fusion": 0.5,
        },
        {
            "id": "unreachable_model", "display_name": "不可达本地端点", "family": "test",
            "kind": "local_endpoint", "baseURL": "http://127.0.0.1:9/v1",
            "capabilities": ["vision", "risk"], "enabled": True,
        },
        {
            "id": "weights_missing_model", "display_name": "缺权重本地模型", "family": "test",
            "kind": "local_weights", "weights_paths": ["weights/r825-absent.pt"],
            "capabilities": ["bbox"], "enabled": False, "weight_for_fusion": 0.3,
        },
        {
            "id": "local_ok_model", "display_name": "本地权重可用模型", "family": "test",
            "kind": "local_weights", "weights_paths": [str(weight_file)],
            "capabilities": ["bbox", "vision"], "enabled": True,
            "fusion_source": True, "weight_for_fusion": 0.4, "tested": True,
            "tested_accuracy_ref": {"tested": True, "pilot15_container_ap50": 0.5665},
        },
    ]
    _write_registry(proj, registry)

    health_calls = []
    health_by_id = {
        "api_ok": {
            "status": "ok", "latency_ms": 12.5, "http_status": 200,
            "detail": "HTTP 200，2 个模型；body-leak=" + SECRET,
            "key_env": "GW_R825_API_KEY", "key_configured": True,
            "endpoint_models": ["mock-vlm", "mock-vlm-2"],
        },
        "needs_key_model": {
            "status": "needs_key", "latency_ms": 0.02,
            "detail": "未配置环境变量 GW_R825_MISSING_KEY，未发送请求",
            "key_env": "GW_R825_MISSING_KEY", "key_configured": False,
        },
        "unreachable_model": {
            "status": "unreachable", "latency_ms": 1.25,
            "detail": "无法连接 local_endpoint 端点：请求失败（ConnectionRefusedError）",
        },
        "weights_missing_model": {
            "status": "missing_weights", "latency_ms": 0.05,
            "detail": "缺失 1/1 个权重路径",
            "missing_paths": [str(proj / "weights" / "r825-absent.pt")],
        },
        "local_ok_model": {
            "status": "ok", "latency_ms": 0.1, "detail": "1/1 个权重路径存在",
            "endpoint_models": None,
        },
    }

    def fake_check_health(entry, timeout=3.0, env=None):
        health_calls.append({"id": entry.get("id"), "timeout": timeout, "env": dict(env or {})})
        result = dict(health_by_id[entry["id"]])
        if result.get("endpoint_models") is None:
            result.pop("endpoint_models", None)
        return result

    discover_calls = []

    def fake_discover(timeout=1.0, probes=None, host="127.0.0.1"):
        discover_calls.append(timeout)
        odd = {
            "id": "remote_odd", "name": "odd", "model": "odd", "provider": "custom", "port": 9999,
            "baseURL": "http://10.0.0.5:9999/v1", "capabilities": [], "vision": False,
        }
        return [dict(item) for item in DISCOVERED_LOCAL] + [odd]

    monkeypatch.setattr(gw, "check_health", fake_check_health)
    monkeypatch.setattr(gw, "discover_local_endpoints", fake_discover)

    client = create_app(proj).test_client()
    data, response = _get(client, "/api/gateway_status")
    raw = response.get_data(as_text=True)

    assert response.headers.get("Cache-Control") == "no-store"
    assert data["ok"] is True and data["status"] == "ok"
    assert data["warnings"] == []
    assert data["generated_at"]
    assert client.post("/api/gateway_status", json={}).status_code == 405

    # ---- entries：字段白名单 + health 归一 + 不回传 key / 本机绝对路径
    assert [e["id"] for e in data["entries"]] == [
        "api_ok", "needs_key_model", "unreachable_model", "weights_missing_model", "local_ok_model",
    ]
    for entry in data["entries"]:
        for key in ("id", "display_name", "kind", "capabilities", "enabled", "health"):
            assert key in entry, f"entry 缺少 {key}"
        assert set(entry["health"]) >= {"status", "latency_ms", "at"}
        assert isinstance(entry["health"]["latency_ms"], (int, float))
    for entry in data["entries"]:
        for hidden in ("apiKeyEnv", "baseURL", "weights_paths", "last_health", "preds_path"):
            assert hidden not in entry, f"不应回传注册表原始字段 {hidden}"

    health = _health_map(data)
    assert health["api_ok"]["status"] == "ok"
    assert health["api_ok"]["latency_ms"] == pytest.approx(12.5)
    assert health["api_ok"]["http_status"] == 200
    assert health["api_ok"]["endpoint_models"] == ["mock-vlm", "mock-vlm-2"]
    assert health["api_ok"]["key_configured"] is True
    # detail 中意外带出的 key 值必须被打码；真实 key 绝不出现在响应体里。
    assert SECRET not in raw
    assert "***" in health["api_ok"]["detail"]
    assert health["needs_key_model"]["status"] == "needs_key"
    assert health["needs_key_model"]["key_configured"] is False
    assert health["unreachable_model"]["status"] == "unreachable"
    assert health["weights_missing_model"]["status"] == "missing_weights"
    assert health["weights_missing_model"]["missing_count"] == 1
    assert health["local_ok_model"]["status"] == "ok"
    # 过期 last_health 不得覆盖新检查结果（api_ok 新结果是 ok）。
    assert health["api_ok"]["status"] != "unreachable"
    # 不暴露本机绝对路径（权重缺失明细只给数量）。
    assert str(proj) not in raw and str(ROOT) not in raw
    assert "r825-absent" not in raw and "r825-local-ok" not in raw

    # ---- 健康检查：每个条目一次、timeout 1.5s、env 里能拿到 key（只传给 check_health）
    assert sorted(call["id"] for call in health_calls) == sorted(e["id"] for e in registry)
    assert len(health_calls) == 5
    assert all(call["timeout"] == pytest.approx(1.5) for call in health_calls)
    assert all(call["env"].get("GW_R825_API_KEY") == SECRET for call in health_calls)
    assert discover_calls == [1.0]

    # ---- discovered_local：来自 discover_local_endpoints，非 127.0.0.1 的 baseURL 被清空
    assert [m["id"] for m in data["discovered_local"]] == [
        "ollama_qwen2_5vl_3b", "ollama_qwen3_8b", "remote_odd",
    ]
    by_disc = {m["id"]: m for m in data["discovered_local"]}
    assert by_disc["ollama_qwen2_5vl_3b"]["provider"] == "ollama"
    assert by_disc["ollama_qwen2_5vl_3b"]["port"] == 11434
    assert by_disc["ollama_qwen2_5vl_3b"]["vision"] is True
    assert "vision" in by_disc["ollama_qwen2_5vl_3b"]["capabilities"]
    assert by_disc["ollama_qwen3_8b"]["vision"] is False
    assert by_disc["remote_odd"]["baseURL"] == ""
    assert data["discovery"]["status"] == "ok"
    assert {p["provider"] for p in data["discovery"]["probes"]} == {
        "ollama", "lm_studio", "vllm", "llama_cpp",
    }
    assert data["summary"]["discovered_local"] == 3

    # ---- route_preview：bbox/risk × auto/local_only，候选顺序与 fallback 链
    rp = data["route_preview"]
    assert rp["tasks"] == ["bbox", "risk"] and rp["policies"] == ["auto", "local_only"]
    for policy in ("auto", "local_only"):
        for task in ("bbox", "risk"):
            node = rp[policy][task]
            assert node["policy"] == policy and node["task"] == task
            for key in ("primary", "candidates", "fallback_chain", "excluded", "local_fusion_sources"):
                assert key in node
    assert rp["auto"]["bbox"]["primary"] == "api_ok"
    assert _route_ids(data, "auto", "bbox") == ["api_ok", "local_ok_model"]
    assert rp["auto"]["bbox"]["fallback_chain"] == [
        "api_ok", "local_ok_model", "rules", "human_review",
    ]
    assert _route_ids(data, "auto", "risk") == ["api_ok"]
    assert [s["id"] for s in rp["auto"]["risk"]["local_fusion_sources"]] == ["local_ok_model"]
    assert rp["auto"]["risk"]["fallback_chain"] == [
        "api_ok", "local_bbox_fusion", "rules", "human_review",
    ]
    # local_only：API 被排除，只剩本地权重；risk 无直接候选时走本地 bbox 融合 → 规则 → 人审。
    assert _route_ids(data, "local_only", "bbox") == ["local_ok_model"]
    assert rp["local_only"]["bbox"]["fallback_chain"] == ["local_ok_model", "rules", "human_review"]
    assert _route_ids(data, "local_only", "risk") == []
    assert rp["local_only"]["risk"]["primary"] is None
    assert rp["local_only"]["risk"]["fallback_chain"] == [
        "local_bbox_fusion", "rules", "human_review",
    ]
    assert [s["id"] for s in rp["local_only"]["risk"]["local_fusion_sources"]] == ["local_ok_model"]
    assert "api_ok" not in rp["local_only"]["bbox"]["fallback_chain"]
    # 不可用健康状态一律不进候选（needs_key / unreachable / missing_weights）。
    auto_bbox_excluded = {e["id"] for e in rp["auto"]["bbox"]["excluded"]}
    assert {"needs_key_model", "unreachable_model", "weights_missing_model"} <= auto_bbox_excluded
    for policy in ("auto", "local_only"):
        for task in ("bbox", "risk"):
            cand_ids = set(_route_ids(data, policy, task))
            assert not ({"needs_key_model", "unreachable_model", "weights_missing_model"} & cand_ids)
    assert {"rules", "human_review", "local_bbox_fusion"} <= set(rp["terminal_notes"])

    # ---- fusion 摘要：复用 /api/fusion_sources 的只读逻辑（临时项目无配置 -> 静态兜底）
    fusion = data["fusion"]
    assert fusion["config_source"] == "static-fallback"
    assert fusion["method"] == "wbf"
    assert [s["name"] for s in fusion["enabled_sources"]] == [
        "deepseek_vlm", "owlv2", "vlm_v3", "kimi_vlm",
    ]
    enabled_names = {s["name"] for s in fusion["sources"] if s["enabled"]}
    assert enabled_names == {s["name"] for s in fusion["enabled_sources"]}
    assert fusion["enabled_weight_sum"] == pytest.approx(4.10)
    assert len(fusion["sources"]) == 8
    assert fusion["counts"]["enabled"] == 4

    # ---- summary / cache
    assert data["summary"] == {
        "total": 5, "enabled": 4, "ok": 2, "needs_key": 1, "unreachable": 1,
        "missing_weights": 1, "timeout": 0, "error": 0,
        "discovered_local": 3, "fusion_enabled": 4, "fusion_total": 8,
    }
    assert data["cache"]["hit"] is False
    assert data["cache"]["forced"] is False
    assert data["cache"]["ttl_s"] == pytest.approx(45.0)
    assert data["cache"]["health_checked_at"] and data["cache"]["discovery_checked_at"]
    assert data["registry"]["present"] is True and data["registry"]["error"] is None
    assert data["registry"]["path"] == "configs/model_registry.json"
    assert data["registry"]["count"] == 5
    assert data["registry"]["updated_at"] == "2026-12-21T03:00:00+08:00"


# ---------------------------------------------------------------- 缓存 / 强制刷新 / 变更失效


def test_gateway_status_cache_force_refresh_and_registry_change(proj, monkeypatch):
    def model(model_id, kind="api", **extra):
        entry = {
            "id": model_id, "display_name": model_id, "family": "test", "kind": kind,
            "capabilities": ["vision", "risk"] if kind == "api" else ["bbox"],
            "enabled": True, "weight_for_fusion": 0.5,
        }
        if kind == "api":
            entry.update({"baseURL": "https://api.example.invalid/v1", "apiKeyEnv": "GW_R825_API_KEY"})
        else:
            entry.update({"weights_paths": []})
        entry.update(extra)
        return entry

    _write_registry(proj, [model("m1"), model("m2", kind="local_weights")])

    calls = {"health": [], "discover": []}

    def fake_health(entry, timeout=3.0, env=None):
        calls["health"].append(entry["id"])
        return {"status": "ok", "latency_ms": 0.05, "detail": "ok"}

    def fake_discover(timeout=1.0, probes=None, host="127.0.0.1"):
        calls["discover"].append(timeout)
        return [dict(item) for item in DISCOVERED_LOCAL]

    monkeypatch.setattr(gw, "check_health", fake_health)
    monkeypatch.setattr(gw, "discover_local_endpoints", fake_discover)

    app = create_app(proj)
    client = app.test_client()

    first, _ = _get(client, "/api/gateway_status")
    assert first["cache"]["hit"] is False
    assert len(calls["health"]) == 2 and len(calls["discover"]) == 1

    # 第二次：TTL 内命中缓存，不再探测。
    second, _ = _get(client, "/api/gateway_status")
    assert second["cache"]["hit"] is True
    assert second["cache"]["health_hit"] is True
    assert second["cache"]["discovery_hit"] is True
    assert len(calls["health"]) == 2 and len(calls["discover"]) == 1
    assert second["entries"] == first["entries"]
    assert second["route_preview"]["auto"]["bbox"]["candidates"] == first["route_preview"]["auto"]["bbox"]["candidates"]

    # refresh=1：强制重新探测 health + discovery。
    third, _ = _get(client, "/api/gateway_status?refresh=1")
    assert third["cache"]["forced"] is True and third["cache"]["hit"] is False
    assert len(calls["health"]) == 4 and len(calls["discover"]) == 2

    # TTL 过期后自动重新探测。
    app.config["GATEWAY_STATUS_CACHE_TTL"] = 0.05
    time.sleep(0.09)
    fourth, _ = _get(client, "/api/gateway_status")
    assert fourth["cache"]["hit"] is False
    assert fourth["cache"]["ttl_s"] == pytest.approx(0.05)
    assert len(calls["health"]) == 6 and len(calls["discover"]) == 3

    # 注册表内容变化（mtime/size 变）→ 立即失效 health；discovery 独立缓存不受影响。
    app.config["GATEWAY_STATUS_CACHE_TTL"] = 45.0
    _write_registry(proj, [model("m1"), model("m2", kind="local_weights"), model("m3")])
    fifth, _ = _get(client, "/api/gateway_status")
    assert fifth["cache"]["health_hit"] is False
    assert fifth["cache"]["discovery_hit"] is True
    assert fifth["cache"]["hit"] is False
    assert [e["id"] for e in fifth["entries"]] == ["m1", "m2", "m3"]
    assert len(calls["health"]) == 9 and len(calls["discover"]) == 3

    # 再请求一次恢复命中。
    sixth, _ = _get(client, "/api/gateway_status")
    assert sixth["cache"]["hit"] is True
    assert len(calls["health"]) == 9 and len(calls["discover"]) == 3


# ---------------------------------------------------------------- 真实 check_health 集成（仅 GET /models）


def test_gateway_status_uses_real_check_health_and_only_gets_models(proj, monkeypatch):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            seen.append({
                "method": "GET", "path": self.path,
                "auth": self.headers.get("Authorization", ""),
            })
            if self.path == "/v1/models":
                body = json.dumps({"object": "list", "data": [{"id": "mock-vlm"}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

        def do_POST(self):  # noqa: N802
            seen.append({"method": "POST", "path": self.path})
            self.send_response(405)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        base_url = f"http://127.0.0.1:{httpd.server_address[1]}/v1"
        monkeypatch.setenv("GW_R825_LIVE_KEY", SECRET)
        weight_file = proj / "weights" / "real-check.pt"
        weight_file.parent.mkdir(parents=True)
        weight_file.write_bytes(b"w")

        _write_registry(proj, [
            {
                "id": "api_live", "display_name": "本地假 API（有 key）", "kind": "api",
                "baseURL": base_url, "apiKeyEnv": "GW_R825_LIVE_KEY",
                "capabilities": ["vision", "risk", "bbox"], "enabled": True,
            },
            {
                "id": "api_no_key", "display_name": "本地假 API（无 key）", "kind": "api",
                "baseURL": base_url, "apiKeyEnv": "GW_R825_LIVE_MISSING",
                "capabilities": ["vision"], "enabled": True,
            },
            {
                "id": "weights_ok", "display_name": "权重存在", "kind": "local_weights",
                "weights_paths": [str(weight_file)], "capabilities": ["bbox"], "enabled": True,
            },
            {
                "id": "weights_missing", "display_name": "权重缺失", "kind": "local_weights",
                "weights_paths": [str(proj / "weights" / "absent-r825.pt")],
                "capabilities": ["bbox"], "enabled": True,
            },
        ])
        monkeypatch.setattr(gw, "discover_local_endpoints", lambda **kwargs: [])

        # 记录传给 check_health 的 timeout（包一层，仍调用真实 check_health）。
        original = gw.check_health
        timeouts = []

        def wrapped(entry, timeout=3.0, env=None):
            timeouts.append(timeout)
            return original(entry, timeout=timeout, env=env)

        monkeypatch.setattr(gw, "check_health", wrapped)

        client = create_app(proj).test_client()
        data, response = _get(client, "/api/gateway_status")
        raw = response.get_data(as_text=True)
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)

    health = _health_map(data)
    assert health["api_live"]["status"] == "ok", health["api_live"]
    assert health["api_live"]["endpoint_models"] == ["mock-vlm"]
    assert health["api_live"]["http_status"] == 200
    assert health["api_live"]["key_configured"] is True
    assert health["api_no_key"]["status"] == "needs_key"
    assert health["weights_ok"]["status"] == "ok"
    assert health["weights_missing"]["status"] == "missing_weights"
    assert health["weights_missing"].get("missing_count") == 1

    # 只发了 GET /models（有 key 的条目一次）；没有聊天/completions 请求。
    assert seen == [{"method": "GET", "path": "/v1/models", "auth": "Bearer " + SECRET}]
    assert "chat/completions" not in raw and "completions" not in json.dumps(
        [s["path"] for s in seen]
    )
    assert SECRET not in raw
    # 所有健康检查都用了 1–2s 的超时（默认 1.5s）。
    assert timeouts and all(0.5 <= t <= 2.0 for t in timeouts)
    assert all(t == pytest.approx(1.5) for t in timeouts)
    # 本机绝对路径不进响应。
    assert str(proj) not in raw and "real-check.pt" not in raw
    # 有 key 的 api 进入 auto bbox 候选；缺 key / 缺权重的被排除。
    assert _route_ids(data, "auto", "bbox") == ["api_live", "weights_ok"]
    assert data["status"] == "ok"


# ---------------------------------------------------------------- 失败 / 超时降级


def test_gateway_status_health_timeout_and_exception_degrade_without_500(proj, monkeypatch):
    def entry(model_id):
        return {
            "id": model_id, "display_name": model_id, "kind": "api",
            "baseURL": "https://api.example.invalid/v1", "apiKeyEnv": "GW_R825_API_KEY",
            "capabilities": ["vision", "risk", "bbox"], "enabled": True,
        }

    _write_registry(proj, [
        entry("slow_model"), entry("broken_model"), entry("unreachable_timeout_model"),
        {
            "id": "ok_model", "display_name": "正常本地模型", "kind": "local_weights",
            "weights_paths": [], "capabilities": ["bbox"], "enabled": True,
        },
    ])

    def fake_health(entry, timeout=3.0, env=None):
        model_id = entry["id"]
        if model_id == "slow_model":
            raise TimeoutError("timed out after 1.5s")
        if model_id == "broken_model":
            raise RuntimeError("kaboom-r825-do-not-echo")
        if model_id == "unreachable_timeout_model":
            return {
                "status": "unreachable", "latency_ms": 1500.0,
                "detail": "无法连接 api 端点：请求失败（TimeoutError）",
            }
        return {"status": "ok", "latency_ms": 0.5, "detail": "ok"}

    def fake_discover(timeout=1.0, probes=None, host="127.0.0.1"):
        raise TimeoutError("discovery timed out")

    monkeypatch.setattr(gw, "check_health", fake_health)
    monkeypatch.setattr(gw, "discover_local_endpoints", fake_discover)

    client = create_app(proj).test_client()
    started = time.monotonic()
    data, response = _get(client, "/api/gateway_status")
    elapsed = time.monotonic() - started
    raw = response.get_data(as_text=True)

    assert elapsed < 5.0, f"超时/失败条目不应让端点挂起（{elapsed:.2f}s）"
    assert data["ok"] is True
    assert data["status"] == "degraded"
    health = _health_map(data)
    assert health["slow_model"]["status"] == "timeout"
    assert health["slow_model"]["error_kind"] == "timeout"
    assert health["broken_model"]["status"] == "error"
    assert health["broken_model"]["error_kind"] == "error"
    assert health["unreachable_timeout_model"]["status"] == "timeout"
    assert health["ok_model"]["status"] == "ok"
    # 异常文本（可能含敏感信息）不回显，只给异常类型。
    assert "kaboom-r825-do-not-echo" not in raw
    assert "RuntimeError" in health["broken_model"]["detail"]
    assert data["summary"]["timeout"] == 2
    assert data["summary"]["error"] == 1
    assert data["summary"]["ok"] == 1
    assert data["discovery"]["status"] == "timeout"
    assert "超时" in data["discovery"]["error"]
    assert data["discovered_local"] == []
    assert data["warnings"], "degraded 快照必须带 warnings"
    warning_text = "；".join(data["warnings"])
    assert "健康检查超时/失败 3 个" in warning_text
    assert "本地端点发现超时" in warning_text

    # timeout / error 的条目被排除出候选；route 仍可用（ok_model 只有 bbox，可做 bbox 候选/风险本地融合源）。
    assert _route_ids(data, "auto", "bbox") == ["ok_model"]
    assert _route_ids(data, "local_only", "bbox") == ["ok_model"]
    assert _route_ids(data, "auto", "risk") == []
    assert _route_ids(data, "local_only", "risk") == []
    assert [s["id"] for s in data["route_preview"]["auto"]["risk"]["local_fusion_sources"]] == ["ok_model"]
    excluded = {e["id"] for e in data["route_preview"]["auto"]["bbox"]["excluded"]}
    assert {"slow_model", "broken_model", "unreachable_timeout_model"} <= excluded
    assert data["route_preview"]["auto"]["bbox"]["fallback_chain"] == [
        "ok_model", "rules", "human_review",
    ]


def test_gateway_status_missing_or_corrupt_registry_degrades_gracefully(proj, monkeypatch):
    monkeypatch.setattr(gw, "discover_local_endpoints", lambda **kwargs: [dict(DISCOVERED_LOCAL[0])])

    def fake_health(entry, timeout=3.0, env=None):
        raise AssertionError("注册表缺失/损坏时不应调用 check_health")

    monkeypatch.setattr(gw, "check_health", fake_health)

    # ---- A. 注册表不存在：200 + degraded，结构完整，发现与融合仍可用
    client = create_app(proj).test_client()
    missing, _ = _get(client, "/api/gateway_status")
    assert missing["ok"] is True
    assert missing["status"] == "degraded"
    assert missing["registry"]["present"] is False
    assert missing["registry"]["error"] is None
    assert missing["entries"] == []
    assert missing["warnings"] and "不存在" in missing["warnings"][0]
    assert [m["id"] for m in missing["discovered_local"]] == ["ollama_qwen2_5vl_3b"]
    assert missing["fusion"]["config_source"] == "static-fallback"
    assert missing["summary"]["total"] == 0
    rp = missing["route_preview"]
    for policy in ("auto", "local_only"):
        for task in ("bbox", "risk"):
            assert rp[policy][task]["candidates"] == []
            assert rp[policy][task]["primary"] is None
            assert "human_review" in rp[policy][task]["fallback_chain"]
    assert client.post("/api/gateway_status", json={}).status_code == 405

    # ---- B. 注册表损坏：200 + status=error，不 500，不泄路径，其余区块仍返回
    registry_path = proj / "configs" / "model_registry.json"
    registry_path.write_text("{not valid json", encoding="utf-8")
    broken, broken_resp = _get(client, "/api/gateway_status")
    broken_raw = broken_resp.get_data(as_text=True)
    assert broken["ok"] is True
    assert broken["status"] == "error"
    assert broken["registry"]["present"] is True
    assert broken["registry"]["error"] and "失败" in broken["registry"]["error"]
    assert broken["entries"] == []
    assert broken["warnings"] and "失败" in "；".join(broken["warnings"])
    assert broken["fusion"]["config_source"] == "static-fallback"
    assert broken["discovered_local"], "注册表坏了也不应影响本地发现"
    for policy in ("auto", "local_only"):
        for task in ("bbox", "risk"):
            assert broken["route_preview"][policy][task]["candidates"] == []
    assert str(proj) not in broken_raw and str(ROOT) not in broken_raw
    assert SECRET not in broken_raw

    # ---- C. 容忍顶层为 list 的注册表
    local_weights = proj / "weights" / "list-shape.pt"
    local_weights.parent.mkdir(parents=True, exist_ok=True)
    local_weights.write_bytes(b"w")
    registry_path.write_text(json.dumps([{
        "id": "list_shape_model", "display_name": "list 形状注册表", "kind": "local_weights",
        "weights_paths": [str(local_weights)], "capabilities": ["bbox"], "enabled": True,
    }], ensure_ascii=False), encoding="utf-8")

    def ok_health(entry, timeout=3.0, env=None):
        return {"status": "ok", "latency_ms": 0.1, "detail": "1/1 个权重路径存在"}

    monkeypatch.setattr(gw, "check_health", ok_health)
    list_shape, _ = _get(client, "/api/gateway_status")
    assert list_shape["status"] == "ok"
    assert [e["id"] for e in list_shape["entries"]] == ["list_shape_model"]
    assert list_shape["entries"][0]["health"]["status"] == "ok"


# ---------------------------------------------------------------- Windows 用户环境变量兜底


@pytest.mark.skipif(os.name != "nt", reason="Windows 用户环境变量（HKCU\\Environment）兜底仅在 Windows 生效")
def test_gateway_status_windows_user_env_fallback_and_process_env_precedence(proj, monkeypatch):
    key_name = "GW_R825_USER_ENV_KEY"
    _write_registry(proj, [{
        "id": "user_env_api", "display_name": "用户环境变量里的 API 模型", "kind": "api",
        "baseURL": "https://api.example.invalid/v1", "apiKeyEnv": key_name,
        "capabilities": ["vision", "risk"], "enabled": True,
    }])
    monkeypatch.setattr(gw, "discover_local_endpoints", lambda **kwargs: [])

    captured = []

    def fake_health(entry, timeout=3.0, env=None):
        captured.append(dict(env or {}))
        return {"status": "ok", "latency_ms": 1.0, "detail": "ok",
                "key_env": key_name, "key_configured": bool((env or {}).get(key_name))}

    monkeypatch.setattr(gw, "check_health", fake_health)

    # 模拟 HKCU\Environment 里存在该用户环境变量（不修改真实注册表）。
    class _Key:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    fake_winreg = types.ModuleType("winreg")
    fake_winreg.HKEY_CURRENT_USER = object()
    fake_winreg.OpenKey = lambda hive, sub: _Key()
    fake_winreg.EnumValue = lambda key, index: (key_name, USER_SECRET, 1)
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    client = create_app(proj).test_client()
    data, response = _get(client, "/api/gateway_status")
    raw = response.get_data(as_text=True)
    assert captured and captured[0].get(key_name) == USER_SECRET, "进程环境取不到时应兜底读 Windows 用户环境"
    assert data["entries"][0]["health"]["status"] == "ok"
    assert data["entries"][0]["health"]["key_configured"] is True
    assert USER_SECRET not in raw, "用户环境变量里的 key 值也不能出现在响应里"

    # 进程环境变量优先于用户环境变量（refresh=1 绕过缓存）。
    monkeypatch.setenv(key_name, "process-env-value-r825")
    data2, response2 = _get(client, "/api/gateway_status?refresh=1")
    raw2 = response2.get_data(as_text=True)
    assert captured[-1].get(key_name) == "process-env-value-r825"
    assert "process-env-value-r825" not in raw2
    assert USER_SECRET not in raw2


# ---------------------------------------------------------------- 真实注册表形状（复制到临时项目）


def test_gateway_status_accepts_real_repo_registry_entries(proj, monkeypatch):
    real_registry = json.loads((ROOT / "configs" / "model_registry.json").read_text(encoding="utf-8"))
    expected_ids = [m["id"] for m in real_registry["models"]]
    assert len(expected_ids) >= 6

    (proj / "configs" / "model_registry.json").write_text(
        json.dumps(real_registry, ensure_ascii=False), encoding="utf-8",
    )

    def fake_health(entry, timeout=3.0, env=None):
        return {"status": "ok", "latency_ms": 0.2, "detail": "mock ok"}

    monkeypatch.setattr(gw, "check_health", fake_health)
    monkeypatch.setattr(gw, "discover_local_endpoints", lambda **kwargs: [])

    client = create_app(proj).test_client()
    data, _ = _get(client, "/api/gateway_status")
    assert [e["id"] for e in data["entries"]] == expected_ids
    for entry, raw in zip(data["entries"], real_registry["models"]):
        assert entry["display_name"] == raw["display_name"]
        assert entry["kind"] == raw["kind"]
        assert entry["capabilities"] == raw["capabilities"]
        assert entry["enabled"] == raw["enabled"]
        assert entry["health"]["status"] == "ok"
    assert data["registry"]["updated_at"] == real_registry.get("updated_at")
    # 真实注册表的 enabled 源进入 fusion 摘要（权重来自 fusion_sources 配置/兜底，而非本表）。
    assert data["fusion"]["enabled_sources"]
    assert all(isinstance(s["weight"], (int, float)) for s in data["fusion"]["enabled_sources"])


# ---------------------------------------------------------------- GUI 静态接线


def test_gui_has_gateway_card_entries_refresh_and_mobile_safe_styles():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")

    # 入口：AI 透明总览 + 模型设置各一个；卡片落在既有 modelRef 弹窗里（不新增侧栏 tab）。
    assert html.count('id="settingsOpenGateway"') == 1
    assert html.count('id="aiOverviewGateway"') == 1
    assert html.count('role="tab"') == 13, "r892 第二波共 12 个侧栏 tab；r906 新增「操作日志」后应为 13 个"
    assert 'id="gatewaySection"' in html and 'id="gatewayTitle"' in html
    assert "模型网关 / 本地模型发现" in html
    assert 'aria-labelledby="gatewayTitle"' in html

    # 前端接线：端点、渲染函数、刷新、四组路由预览、健康徽标文案。
    for needle in (
        "/api/gateway_status", "function renderGatewaySection", "function loadGatewayStatus",
        "gatewayStatus", "gatewayError", "gatewayLoading", "data-gateway-refresh",
        "refresh=1", "discovered_local", "route_preview", "local_only", "fallback_chain",
        "enabled_sources", "enabled_weight_sum", "health.key_env",
        "needs_key", "missing_weights", "unreachable", "timeout",
        "openModelRef('gatewaySection')",
        "settingsOpenGateway", "aiOverviewGateway",
    ):
        assert needle in html, f"GUI 缺少模型网关接线：{needle}"

    # 既有 AI 透明 / 模型准确率 / 融合来源接线保持原样（回归保护）。
    for anchored in (
        "$('settingsOpenModelRef').addEventListener('click', openModelRef)",
        "$('aiOverviewModelRef').addEventListener('click', () => { closeAiOverview(); openModelRef(); })",
        "$('aiGuideModelRef').addEventListener('click', () => { closeAiGuide(); openModelRef(); })",
        "loadAiOverview();\n      loadModelRef();",
        "离线演示模式无法读取 /api/model_accuracy 与 /api/fusion_sources",
    ):
        assert anchored in html, f"既有接线被破坏：{anchored}"

    # 手机 390 不溢出：网格 auto-fit + min-width:0 + 长字符串可断行，链路可换行。
    gateway_css = html[html.index(".gw-grid{"):html.index(".gw-foot{") + 40]
    assert "repeat(auto-fit,minmax(220px,1fr))" in gateway_css
    assert "min-width:0" in gateway_css
    assert "overflow-wrap:anywhere" in gateway_css
    assert "flex-wrap:wrap" in gateway_css
    # 不使用固定最小宽度 > 300px 的网格（否则 390 视口会横向溢出）。
    assert "minmax(320px" not in gateway_css and "minmax(360px" not in gateway_css
    # 离线时明确提示，不伪造数据。
    assert "离线演示模式无法读取 /api/gateway_status" in html
    # 健康检查边界与“不回显 key”在界面文案里说清楚。
    for phrase in ("只 GET /models", "不调用聊天", "不回显", "不代表已实际调用"):
        assert phrase in html, f"GUI 缺少模型网关边界文案：{phrase}"


def test_gui_model_ref_does_not_break_offline_guard():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    # 离线早退时仍渲染网关占位（gatewaySection 始终存在，便于入口滚动定位）。
    assert "function renderGatewaySection" in html
    assert "gatewaySection" in html
    # 既有 modelRef 刷新按钮仍调用 loadModelRef；网关刷新另行触发。
    assert "$('modelRefRefresh').addEventListener('click'" in html
    assert "loadGatewayStatus(true)" in html

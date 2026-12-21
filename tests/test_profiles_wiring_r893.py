"""r893 接线测试：评测按 profile（base_url/model/key）+ 用途校验、评测下拉、在线 usage→花费。

全部本机/离线：
- 评测真实链路用本机 127.0.0.1 的假 OpenAI 兼容端点（不联网、不花钱），验证
  ``POST /api/benchmark/run`` 的 ``profile_id`` 走的是该档案的 base_url / model / key；
- 其它 benchmark 用 mock 自检（真实 r878/r887 引擎）；
- 在线 analyze 用假 PIPELINE_POOL 返回带 ``config.dispatch.usage_log`` 的报告，验证
  ``/api/analyze`` 记账 + ``est_cost_usd``。
"""

from __future__ import annotations

import io
import json
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from server import create_app, make_benchmark_llm_call  # noqa: E402
import dispatcher_llm_r884 as dl  # noqa: E402
import model_profiles_r888 as mp  # noqa: E402

UI = ROOT / "ui" / "index.html"
HTML = UI.read_text(encoding="utf-8")

SECRET = "sk-r893-SECRET-bench-abcdef123456"


# --------------------------------------------------------------------------- fixtures / helpers
def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text(HTML, encoding="utf-8")
    for rel in ("configs/strategy_current.json", "rules/lab_safety_rules.json",
                "configs/ux_preferences.json", "configs/model_prices_r885.json",
                "configs/ux_copy_r875.json"):
        shutil.copy(ROOT / rel, root / rel)
    (root / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "openai", "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini", "api_key": "",
    }), encoding="utf-8")
    (root / "versions" / "rules_v0.1.json").write_text(
        json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    return root


@pytest.fixture()
def project(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED",
                "SAFETY_ALERT_DEBOUNCE_FRAMES", "SAFETY_LLM_TIMEOUT"):
        monkeypatch.delenv(key, raising=False)
    return _make_project(tmp_path)


@pytest.fixture()
def app(project):
    application = create_app(project)
    application.config["TESTING"] = True
    application.config["BENCHMARK_DATA_ROOT"] = str(ROOT)
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def _wait_job(client, url: str, timeout: float = 45.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        resp = client.get(url)
        assert resp.status_code == 200, resp.get_data(as_text=True)
        job = resp.get_json().get("job") or {}
        last = job
        if job.get("status") in ("done", "error", "stopped"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"任务超时未结束：{url} last={last!r}")


def _add_profile(client, *, name, model, base_url, api_key, tasks, provider="custom"):
    r = client.post("/api/profiles", json={
        "name": name, "provider": provider, "base_url": base_url, "model": model,
        "api_key": api_key, "protocol": "openai", "tasks": tasks,
    })
    assert r.status_code == 201, r.get_data(as_text=True)
    return r.get_json()["profile"]


def _opts(datasets, dataset):
    return datasets["model_options"][dataset]


# =========================================================================== 1) 评测下拉选项
def test_benchmark_model_options_name_task_usable_and_reasons(client):
    first = client.get("/api/benchmark/datasets")
    assert first.status_code == 200
    d0 = first.get_json()
    assert set(d0["model_options"]) == {"bbox56", "risk71"}
    cur0 = _opts(d0, "bbox56")[0]
    assert cur0["value"] == "" and cur0["source"] == "current_settings"
    assert cur0["name"] and cur0["model"] == "gpt-4o-mini"
    # fixture 无 Key：usable=False，但「当前模型」仍可选（否则无 Key 时连 mock 自检都点不了）
    assert cur0["usable"] is False and cur0["selectable"] is True
    assert cur0["task_match"] is True and "API Key" in cur0["hint"]
    assert "mock" in cur0["hint"] and "不可用" in cur0["label"]

    both = _add_profile(client, name="双用途VL", model="both-vl",
                        base_url="https://both.invalid/v1", api_key=SECRET,
                        tasks={"recognition": True, "risk": True, "orchestrator": False})
    rec = _add_profile(client, name="仅识别VL", model="rec-vl",
                       base_url="https://rec.invalid/v1", api_key=SECRET,
                       tasks={"recognition": True, "risk": False, "orchestrator": False})
    risk = _add_profile(client, name="仅风险VL", model="risk-vl",
                        base_url="https://risk.invalid/v1", api_key=SECRET,
                        tasks={"recognition": False, "risk": True, "orchestrator": False})
    nokey = _add_profile(client, name="无KeyVL", model="nokey-vl",
                         base_url="https://nokey.invalid/v1", api_key="",
                         tasks={"recognition": True, "risk": True, "orchestrator": False})
    disabled = _add_profile(client, name="停用VL", model="disabled-vl",
                            base_url="https://disabled.invalid/v1", api_key=SECRET,
                            tasks={"recognition": False, "risk": False, "orchestrator": False})

    r = client.get("/api/benchmark/datasets")
    assert r.status_code == 200
    raw = r.get_data(as_text=True)
    assert SECRET not in raw, "评测下拉选项绝不能回显 API Key"
    d = r.get_json()
    bbox = {o["profile_id"]: o for o in _opts(d, "bbox56") if o.get("profile_id")}
    risk_o = {o["profile_id"]: o for o in _opts(d, "risk71") if o.get("profile_id")}

    # 两项都勾 + 有 Key → 两个基准都能选
    for by in (bbox, risk_o):
        o = by[both["id"]]
        assert o["selectable"] is True and o["usable"] is True and o["task_match"] is True
        assert o["name"] == "双用途VL" and o["model"] == "both-vl"
        assert "双用途VL" in o["label"] and "both-vl" in o["label"]
        assert o["hint"] and "可用" in o["hint"]
        assert o["tasks"] == {"recognition": True, "risk": True, "orchestrator": False}

    # bbox56 → recognition：仅风险档案置灰，原因写明「识别」；仅识别档案可选
    assert bbox[rec["id"]]["selectable"] is True
    assert bbox[risk["id"]]["selectable"] is False
    assert bbox[risk["id"]]["task_match"] is False
    assert "识别" in bbox[risk["id"]]["disabled_reason"]
    assert "不可用" in bbox[risk["id"]]["label"]

    # risk71 → risk：仅识别档案置灰，原因写明「风险分析」；仅风险档案可选
    assert risk_o[risk["id"]]["selectable"] is True
    assert risk_o[rec["id"]]["selectable"] is False
    assert "风险分析" in risk_o[rec["id"]]["disabled_reason"]

    # 启用但没 Key → 不可用，原因写明 API Key；停用档案不进下拉
    for by in (bbox, risk_o):
        assert by[nokey["id"]]["usable"] is False
        assert by[nokey["id"]]["selectable"] is False
        assert "API Key" in by[nokey["id"]]["disabled_reason"]
    assert disabled["id"] not in bbox and disabled["id"] not in risk_o

    # 每个选项都带名字/用途/可用提示
    for ds in ("bbox56", "risk71"):
        for o in _opts(d, ds):
            assert isinstance(o.get("name"), str) and o["name"]
            assert isinstance(o.get("task_label"), str) and o["task_label"]
            assert isinstance(o.get("hint"), str) and o["hint"]
            assert "selectable" in o and "usable" in o


# =========================================================================== 2) plan / run 按用途校验
def test_benchmark_plan_and_mock_run_profile_task_validation(client):
    both = _add_profile(client, name="双用途VL", model="both-vl",
                        base_url="https://both.invalid/v1", api_key=SECRET,
                        tasks={"recognition": True, "risk": True, "orchestrator": False})
    rec = _add_profile(client, name="仅识别VL", model="rec-vl",
                       base_url="https://rec.invalid/v1", api_key=SECRET,
                       tasks={"recognition": True, "risk": False, "orchestrator": False})

    # plan：按档案的 model + 用途
    p = client.get(f"/api/benchmark/plan?dataset=bbox56&n=8&workers=2&profile_id={both['id']}")
    assert p.status_code == 200, p.get_data(as_text=True)
    pj = p.get_json()
    assert pj["model"] == "both-vl" and pj["source"] == f"profile:{both['id']}"
    assert pj["profile_id"] == both["id"] and pj["profile_name"] == "双用途VL"
    assert pj["task"] == "recognition" and pj["model_configured"] is True

    p2 = client.get(f"/api/benchmark/plan?dataset=risk71&n=8&workers=2&profile_id={both['id']}")
    assert p2.status_code == 200 and p2.get_json()["task"] == "risk"
    assert p2.get_json()["model"] == "both-vl"

    # 用途不匹配 → 400，错误信息说清原因（plan 与 run 同口径）
    bad = client.get(f"/api/benchmark/plan?dataset=risk71&n=8&workers=2&profile_id={rec['id']}")
    assert bad.status_code == 400
    assert "风险分析" in bad.get_json()["error"] and "用途" in bad.get_json()["error"]

    # mock 只跳过真实调用，不跳过 profile 用途校验
    r_bad = client.post("/api/benchmark/run", json={
        "dataset": "risk71", "n": 2, "workers": 1, "confirm": True, "mock": True,
        "profile_id": rec["id"]})
    assert r_bad.status_code == 400
    assert "风险分析" in r_bad.get_json()["error"]

    r_missing = client.post("/api/benchmark/run", json={
        "dataset": "bbox56", "n": 2, "workers": 1, "confirm": True, "mock": True,
        "profile_id": "p_does_not_exist"})
    assert r_missing.status_code == 400
    assert "未找到" in r_missing.get_json()["error"]

    # mock + 匹配档案 → 202，响应/job/result 都带 profile_id，模型仍是 mock-selfcheck
    r = client.post("/api/benchmark/run", json={
        "dataset": "bbox56", "n": 2, "workers": 1, "confirm": True, "mock": True,
        "profile_id": rec["id"]})
    assert r.status_code == 202, r.get_data(as_text=True)
    rj = r.get_json()
    assert rj["profile_id"] == rec["id"] and rj["profile_name"] == "仅识别VL"
    assert rj["model"] == "mock-selfcheck" and rj["source"] == "mock"
    job = _wait_job(client, f"/api/benchmark/jobs/{rj['job_id']}")
    assert job["status"] == "done", job.get("error")
    assert job["profile_id"] == rec["id"] and job["profile_name"] == "仅识别VL"
    res = job["result"]
    assert res["profile_id"] == rec["id"] and res["source"] == "mock"
    assert res["task"] == "recognition" and res["mock_selfcheck"] is True
    # mock 不计费、不写台账
    cost = client.get("/api/cost/summary").get_json()
    assert cost["all"]["calls"] == 0

    # risk71 + 双用途档案 → 结果 task=risk，profile 仍保留
    r2 = client.post("/api/benchmark/run", json={
        "dataset": "risk71", "n": 2, "workers": 1, "confirm": True, "mock": True,
        "profile_id": both["id"]})
    assert r2.status_code == 202
    j2 = _wait_job(client, f"/api/benchmark/jobs/{r2.get_json()['job_id']}")
    assert j2["status"] == "done", j2.get("error")
    assert j2["result"]["profile_id"] == both["id"] and j2["result"]["task"] == "risk"


# =========================================================================== 3) 非 mock：真按 profile 的 base_url/model/key 跑
class _FakeOpenAIHandler(BaseHTTPRequestHandler):
    requests: list = []

    def log_message(self, *args, **kwargs):  # noqa: D401 - 静默
        return

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        type(self).requests.append({
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "body": json.loads(raw) if raw else None,
        })
        payload = {
            "choices": [{"message": {"content": '{"boxes": []}'}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 10},
        }
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def test_benchmark_nonmock_profile_uses_profile_endpoint_model_key(client):
    """本地假 OpenAI 兼容端点：断言请求真的发到档案的 base_url，带档案 model 与 Key。"""
    _FakeOpenAIHandler.requests = []
    # r896 CT-01 final：server 现在在发请求前按价格表 reserve；未知价会 preflight 拒绝。
    # 本例测的是假端点的实际请求，先给假模型配置一个已知价（不代表真实报价）。
    price_path = Path(client.application.config["PROJECT_ROOT"]) / "configs" / "model_prices_r885.json"
    price_doc = json.loads(price_path.read_text(encoding="utf-8"))
    price_doc.setdefault("models", {})["fake-vl-r893"] = {
        "input_usd_per_1m": 0.2, "output_usd_per_1m": 0.8,
        "confidence": "low", "source": "test_fixture", "note": "CT-01 reservation test price",
    }
    price_path.write_text(json.dumps(price_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOpenAIHandler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base_url = f"http://127.0.0.1:{port}/v1"
        prof = _add_profile(client, name="本机假VL", model="fake-vl-r893", base_url=base_url,
                            api_key=SECRET,
                            tasks={"recognition": True, "risk": False, "orchestrator": False})
        r = client.post("/api/benchmark/run", json={
            "dataset": "bbox56", "n": 1, "workers": 1, "confirm": True,
            "profile_id": prof["id"]})
        assert r.status_code == 202, r.get_data(as_text=True)
        rj = r.get_json()
        assert rj["model"] == "fake-vl-r893" and rj["source"] == f"profile:{prof['id']}"
        assert rj["profile_id"] == prof["id"] and rj["profile_name"] == "本机假VL"
        job = _wait_job(client, f"/api/benchmark/jobs/{rj['job_id']}")
        assert job["status"] == "done", job.get("error")
        res = job["result"]
        assert res["profile_id"] == prof["id"] and res["source"] == f"profile:{prof['id']}"
        assert res["task"] == "recognition" and res["mock_selfcheck"] is False
        assert res["model"] == "fake-vl-r893"

        # 真的按档案的 base_url / model / key 发请求（没有回落到 settings 的 api.openai.com）
        assert len(_FakeOpenAIHandler.requests) == 1, _FakeOpenAIHandler.requests
        req = _FakeOpenAIHandler.requests[0]
        assert req["path"] == "/v1/chat/completions"
        assert req["auth"] == f"Bearer {SECRET}"
        assert req["body"]["model"] == "fake-vl-r893"
        assert any(isinstance(m.get("content"), list) for m in req["body"]["messages"])

        # 非 mock 评测的 token 记入台账（模型未回传 usage 时按引擎估算 token 记账）
        ledger = (Path(client.application.config["PROJECT_ROOT"]) / "reports"
                  / "cost_ledger_r885.jsonl")
        assert ledger.is_file()
        rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert rows and any(x.get("model") == "fake-vl-r893" for x in rows)
        assert job.get("cost_recorded") is True
    finally:
        srv.shutdown()
        srv.server_close()
        th.join(timeout=3)


# =========================================================================== 4) 在线 usage → 花费台账 / est_cost_usd
class _UsageReport:
    def __init__(self, dispatch):
        self.dispatch = dispatch

    def to_dict(self):
        return {
            "sample_id": "cost_demo_r893", "scenario": "chemistry_lab", "mode": "api",
            "analysis_mode": "multi_agent", "strategy_version": "v0.9-rules-fast",
            "frame_count": 1, "duration_ms": 12, "model_calls": 1, "tool_calls": 0,
            "config": {"model": "deepseek/deepseek-v4.1-flash", "dispatch": self.dispatch},
            "findings": [], "summary": {"total": 0, "effective": 0, "by_status": {},
                                        "by_severity": {}, "high_risk": 0,
                                        "needs_human_review": 0},
            "conflicts": [], "traces": [], "analysis_errors": [],
            "lab_items": [], "process_states": [], "sensor_fusion": {}, "incompatibility": [],
            "inventory_hits": {}, "risk_forecast": None,
        }


class _UsagePool:
    def __init__(self, dispatch):
        self.dispatch = dispatch

    def analyze(self, *a, **k):
        out = k.get("output_dir")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
        return _UsageReport(self.dispatch)


def _analyze_with_dispatch(client, dispatch):
    client.application.config["PIPELINE_POOL"] = _UsagePool(dispatch)
    return client.post("/api/analyze", data={
        "file": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32), "cost_demo_r893.png"),
        "scenario": "chemistry_lab",
    }, content_type="multipart/form-data")


def test_online_analyze_usage_recorded_to_cost_ledger(client, project):
    model = "deepseek/deepseek-v4.1-flash"
    dispatch = {
        "schema": "model-dispatcher-r880-v1", "enabled": True, "calls": 2,
        "model_used": model,
        "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 500_000,
                  "total_tokens": 1_500_000, "calls_with_usage": 2, "calls": 2},
        "usage_log": [
            {"ts": "2026-12-21T20:00:00+08:00", "task": "risk", "model": model,
             "prompt_tokens": 600_000, "completion_tokens": 300_000, "total_tokens": 900_000},
            {"ts": "2026-12-21T20:00:01+08:00", "task": "perception", "model": model,
             "prompt_tokens": 400_000, "completion_tokens": 200_000, "total_tokens": 600_000},
        ],
        "routing_log": [], "candidate_sources": [], "notes": {},
    }
    res = _analyze_with_dispatch(client, dispatch)
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()
    # 1M*$0.2/1M + 0.5M*$0.8/1M = 0.6 USD（model_prices_r885.json；est. 不是账单）
    assert data["est_cost_usd"] == pytest.approx(0.6, abs=1e-9), data.get("cost")
    assert data["usage"]["prompt_tokens"] == 1_000_000
    assert data["usage"]["completion_tokens"] == 500_000
    assert data["usage"]["total_tokens"] == 1_500_000
    assert data["usage"]["calls_with_usage"] == 2 and data["usage"]["calls"] == 2
    cost = data["cost"]
    assert cost["recorded"] is True and cost["ledger_written"] is True
    assert cost["execution_id"] and len(cost["records"]) == 2
    assert cost["cost_complete"] is True and cost["unknown_price_calls"] == 0
    assert cost["est_cost_usd"] == pytest.approx(0.6, abs=1e-9)

    ledger = project / "reports" / "cost_ledger_r885.jsonl"
    rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 2
    assert all(x["model"] == model for x in rows)

    summary = client.get("/api/cost/summary").get_json()
    assert summary["all"]["calls"] == 2
    assert summary["all"]["est_cost_usd"] == pytest.approx(0.6, abs=1e-9)
    assert summary["execution"]["calls"] == 2


def test_online_analyze_without_usage_reports_null_not_zero(client, project):
    dispatch = {"schema": "model-dispatcher-r880-v1", "enabled": True, "calls": 1,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
                          "calls_with_usage": 0, "calls": 1},
                "usage_log": [], "routing_log": [], "candidate_sources": [], "notes": {}}
    res = _analyze_with_dispatch(client, dispatch)
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()
    assert data["est_cost_usd"] is None and data["usage"] is None
    assert data["cost"]["recorded"] is False
    assert data["cost"]["calls_without_usage"] == 1
    assert "不是 0" in data["cost"]["note"]
    ledger = project / "reports" / "cost_ledger_r885.jsonl"
    assert not ledger.is_file() or not ledger.read_text(encoding="utf-8").strip()
    assert client.get("/api/cost/summary").get_json()["all"]["calls"] == 0


# =========================================================================== 5) DispatcherLLM usage 汇总 + profiles 候选
class _FakeDispatcher:
    """只实现 DispatcherLLM 用到的方法：dispatch_vision / candidates。"""

    def __init__(self, usage, *, ok=True):
        self.usage = usage
        self.ok = ok
        self.backends = []
        self.calls = []

    def candidates(self):
        return {"selected": [], "excluded": [], "budget": 1, "policy": "auto"}

    def dispatch_vision(self, task, image, prompt, expect_json=False):
        self.calls.append({"task": task, "image": image, "prompt": prompt})
        if not self.ok:
            return {"ok": False, "attempts": [{"ok": False, "model": "glm-4v-flash",
                                               "backend": "settings_llm", "error": "boom",
                                               "error_kind": "unknown"}],
                    "routing_log": {"attempts": [], "ok": False}}
        return {
            "ok": True, "data": {"risk_types": [], "status": "no"},
            "attempts": [{"ok": True, "model": "glm-4v-flash", "backend": "settings_llm"}],
            "usage": dict(self.usage),
            "routing_log": {"task": task, "chosen": "settings_llm",
                            "attempts": [{"backend": "settings_llm", "ok": True}]},
        }


class _FakeDirectClient:
    """多图直连路径：_capture_client_usage 包装 ``_post`` 抓 usage。"""

    def __init__(self):
        self._post = lambda *a, **k: {"usage": {"input_tokens": 30, "output_tokens": 7}}

    def analyze_images(self, prompt, paths, task="perception"):
        self._post()
        return {"risk_types": [], "status": "no", "evidence": "fake"}


def test_norm_usage_handles_openai_anthropic_and_empty():
    assert dl._norm_usage({"prompt_tokens": 10, "completion_tokens": 5}) == {
        "prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    assert dl._norm_usage({"input_tokens": 12, "output_tokens": 3}) == {
        "prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15}
    assert dl._norm_usage({"prompt_tokens": 0, "completion_tokens": 0}) == {}
    assert dl._norm_usage(None) == {}
    assert dl._norm_usage({"foo": 1}) == {}


def test_dispatcher_llm_collects_usage_single_and_multi_image():
    settings = {"model": "glm-4v-flash", "base_url": "https://example.invalid/v4",
                "api_key": "sk-x", "provider": "zhipu"}
    fake = _FakeDispatcher({"prompt_tokens": 120, "completion_tokens": 30})
    llm = dl.DispatcherLLM(settings=settings, backends=[], dispatcher=fake)
    data = llm.analyze_image("prompt", Path("fake.png"), task="risk")
    assert data["status"] == "no"
    assert llm.usage_log and llm.usage_log[0]["model"] == "glm-4v-flash"
    assert llm.usage_log[0]["task"] == "risk"
    assert llm.usage_log[0]["prompt_tokens"] == 120 and llm.usage_log[0]["completion_tokens"] == 30
    summ = llm.routing_summary()
    assert summ["usage"]["prompt_tokens"] == 120
    assert summ["usage"]["completion_tokens"] == 30
    assert summ["usage"]["total_tokens"] == 150
    assert summ["usage"]["calls_with_usage"] == 1 and summ["usage"]["calls"] == 1
    assert len(summ["usage_log"]) == 1
    assert summ["routing_log"][0]["usage"]["total_tokens"] == 150

    # 多图直连：包装客户端 _post 抓原始 usage，并同样记入 usage_log
    llm2 = dl.DispatcherLLM(settings=settings, backends=[])
    llm2._build_direct_client = lambda: _FakeDirectClient()  # type: ignore[method-assign]
    out = llm2.analyze_images("p", [Path("a.png"), Path("b.png")], task="perception")
    assert out["status"] == "no"
    assert llm2.usage_log and llm2.usage_log[0]["prompt_tokens"] == 30
    assert llm2.usage_log[0]["completion_tokens"] == 7
    assert llm2.routing_summary()["usage"]["total_tokens"] == 37


def _profile_dir(tmp_path: Path) -> Path:
    root = tmp_path / "p"
    (root / "configs").mkdir(parents=True, exist_ok=True)
    (root / "configs" / "llm_config.json").write_text(json.dumps({
        "provider": "openai", "base_url": "https://settings.invalid/v1",
        "model": "settings-model", "api_key": "",
    }), encoding="utf-8")
    return root


def test_build_candidate_backends_profiles_order_dedupe_and_notes(tmp_path, monkeypatch):
    root = _profile_dir(tmp_path)
    ppath = root / "configs" / "llm_profiles.json"
    cpath = root / "configs" / "llm_config.json"
    a = mp.add_profile("风险档案A", "custom", "https://a.invalid/v1", "risk-vl-a",
                       "sk-a-SECRET", tasks={"recognition": False, "risk": True},
                       path=ppath, config_path=cpath)
    # 同 base_url+model 的第二份档案 → 去重（保留 A）
    b = mp.add_profile("风险档案A重复", "custom", "https://a.invalid/v1", "risk-vl-a",
                       "sk-b-SECRET", tasks={"recognition": False, "risk": True},
                       path=ppath, config_path=cpath)
    # 与 settings 同 base_url+model → 去重（保留 settings）
    c = mp.add_profile("与settings重复", "custom", "https://settings.invalid/v1", "settings-model",
                       "sk-c-SECRET", tasks={"recognition": False, "risk": True},
                       path=ppath, config_path=cpath)
    # 启用了 risk 但无 Key → 不作为候选
    d = mp.add_profile("无Key风险", "custom", "https://d.invalid/v1", "risk-vl-d",
                       "", tasks={"recognition": False, "risk": True},
                       path=ppath, config_path=cpath)
    # 只勾 recognition → 不进 risk 候选
    e = mp.add_profile("只识别", "custom", "https://e.invalid/v1", "rec-vl-e",
                       "sk-e-SECRET", tasks={"recognition": True, "risk": False},
                       path=ppath, config_path=cpath)

    settings = {"model": "settings-model", "base_url": "https://settings.invalid/v1",
                "api_key": "sk-settings-SECRET", "provider": "openai"}
    backends, notes = dl.build_candidate_backends(
        settings=settings, profiles_path=ppath, profiles_config_path=cpath, env={})
    names = [b.name for b in backends]
    assert names[0] == "settings_llm"
    assert len(names) == 2, names  # settings + A（B/C 去重，D 无 Key，E 用途不符）
    assert "risk-vl-a" in [b.model for b in backends]

    srcs = notes["candidate_sources"]
    assert [s["source"] for s in srcs] == ["llm_settings", "llm_profile"]
    assert srcs[0]["model"] == "settings-model"
    assert srcs[1]["profile_id"] == a["id"] and srcs[1]["model"] == "risk-vl-a"
    assert srcs[1]["base_url"] == "https://a.invalid/v1"
    assert notes["candidate_count"] == 2 and notes["candidate_order"] == names
    built_ids = [x["id"] for x in notes["profiles"]["built"]]
    assert built_ids == [a["id"]]
    # 不把 key 写进 notes
    blob = json.dumps(notes, ensure_ascii=False)
    for secret in ("sk-a-SECRET", "sk-b-SECRET", "sk-c-SECRET", "sk-e-SECRET", "sk-settings-SECRET"):
        assert secret not in blob
    # D/E 未出现
    assert d["id"] not in json.dumps(notes["profiles"]["built"])
    assert e["id"] not in json.dumps(notes["candidate_sources"])

    # settings 无 Key → settings 被跳过；原先与 settings 重复的档案 C 这时成为有效候选
    # （去重只针对「前面已保留的候选」），来源从 llm_profile 开始。
    # （key_configured() 读的是 os.environ；app fixture 建过服务后可能被 .env 重新填回，先清掉）
    monkeypatch.delenv("SAFETY_LLM_API_KEY", raising=False)
    settings2 = dict(settings, api_key="")
    backends2, notes2 = dl.build_candidate_backends(
        settings=settings2, profiles_path=ppath, profiles_config_path=cpath, env={})
    assert [b.model for b in backends2] == ["risk-vl-a", "settings-model"]
    assert [s["profile_id"] for s in notes2["candidate_sources"]] == [a["id"], c["id"]]
    assert all(s["source"] == "llm_profile" for s in notes2["candidate_sources"])
    assert notes2["profiles"]["enabled"] is True and notes2["profiles"]["task"] == "risk"


def test_make_benchmark_llm_call_uses_profile(monkeypatch, project):
    """server.make_benchmark_llm_call(profile_id=…) 走 model_profiles.build_llm_callable(profile_id)。"""
    import server as server_mod

    seen = {}

    class _FakeClient:
        model = "fake-profile-model"

        def analyze_image(self, prompt, path, task="benchmark"):
            return {"boxes": []}

    def fake_build(profile_id, **kwargs):
        seen["profile_id"] = profile_id
        seen["kwargs"] = kwargs
        return _FakeClient()

    monkeypatch.setattr(mp, "build_llm_callable", fake_build)
    call, model, source = server_mod.make_benchmark_llm_call(
        settings={"model": "settings-model", "api_key": "sk-settings"},
        profile_id="p_demo", profiles_path=project / "configs/llm_profiles.json",
        config_path=project / "configs/llm_config.json")
    assert seen["profile_id"] == "p_demo"
    assert seen["kwargs"]["path"] == project / "configs/llm_profiles.json"
    assert model == "fake-profile-model" and source == "profile:p_demo"
    assert call.model == "fake-profile-model"
    out = call("x.png", "prompt")
    assert out["model"] == "fake-profile-model" and out["error"] is None


# =========================================================================== 6) UI 静态接线
def test_ui_wires_benchmark_model_dropdown_and_profile_id():
    for needle in (
        'id="benchModel"', "用哪个模型评测", "benchModelHint", "benchModelOptions",
        "renderBenchModels", "renderBenchModelHint", "benchSelectedModel",
        "onBenchModelChange", "model_options", "profile_id", "selectable",
        "disabled_reason", "不可用", "用途", "benchModel', 'change'",
        "if (profileId) body.profile_id = profileId",
        "profile_id=${encodeURIComponent(profileId)}",  # plan 带上 profile_id
        "r892.bench.modelOptions = data.model_options || {}",
        "result.profile_id || job.profile_id",
    ):
        assert needle in HTML, f"r893 UI 接线缺少：{needle}"
    # 评测下拉在评测面板里，且在“开始评测”按钮之前
    panel = HTML.split('id="panel-benchmark"', 1)[1].split('id="panel-settings"', 1)[0]
    assert 'id="benchModel"' in panel and 'id="benchStart"' in panel
    assert panel.index('id="benchModel"') < panel.index('id="benchStart"')
    # 在线 analyze 成功后刷新 #costPill（后端已把 usage 记入台账）
    run_body = HTML.split("async function runAnalysis()", 1)[1].split("async function", 1)[0]
    assert "loadCostSummary()" in run_body, "runAnalysis 成功后应刷新 #costPill"

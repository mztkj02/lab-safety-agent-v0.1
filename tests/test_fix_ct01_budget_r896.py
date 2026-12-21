# -*- coding: utf-8 -*-
"""CT-01 回归：per-execution 预算门真的在模型请求前生效（r896 fix）。

红线用例（修复前应用本文件）：
  * CostTracker.check_budget 没有 can_proceed/blocked_reason 的预算门判断；
  * r878 / r887 runner 不支持 budget_guard，预算耗尽仍会跑完全部 item；
  * /api/analyze、/api/benchmark/run 不消费 max_cost_usd_per_execution，budget=0 仍会调模型；
  * analyze 的第 2 次 LLM 请求不会在第一次已经超限时被拦下。

全部离线：假 llm / 假 pipeline / Flask test_client；只在 tmp_path 建项目。
"""
from __future__ import annotations

import io
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")

import cost_tracker_r885 as ct  # noqa: E402
import model_benchmark_r878 as mb  # noqa: E402
import risk_benchmark_r887 as rb  # noqa: E402


# --------------------------------------------------------------------------- helpers
def _project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions",
                "reports/uploads", "data", "tmp"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text((ROOT / "ui" / "index.html").read_text(encoding="utf-8"), encoding="utf-8")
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


def _set_budget(root: Path, value: float) -> None:
    path = root / "configs" / "ux_preferences.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["max_cost_usd_per_execution"] = value
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _client(app):
    application = app
    application.config["TESTING"] = True
    application.config["BENCHMARK_DATA_ROOT"] = str(ROOT)
    return application, application.test_client()


class _UsagePool:
    """不调用任何真实模型的最小 pipeline pool 替身（只测边界预算门）。"""

    def __init__(self):
        self.calls = 0

    def analyze(self, *a, **k):
        self.calls += 1
        out = k.get("output_dir")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
        return _FakeReport({})


class _FakeReport:
    def __init__(self, dispatch):
        self.dispatch = dispatch

    def to_dict(self):
        return {
            "sample_id": "ct01_demo", "scenario": "chemistry_lab", "mode": "api",
            "analysis_mode": "multi_agent", "strategy_version": "v0.1",
            "frame_count": 1, "duration_ms": 1, "model_calls": 0, "tool_calls": 0,
            "config": {"model": "deepseek/deepseek-v4.1-flash", "dispatch": self.dispatch},
            "findings": [], "summary": {"total": 0, "effective": 0, "by_status": {},
                                        "by_severity": {}, "high_risk": 0,
                                        "needs_human_review": 0},
            "conflicts": [], "traces": [], "analysis_errors": [], "lab_items": [],
            "process_states": [], "sensor_fusion": {}, "incompatibility": [],
            "inventory_hits": {}, "risk_forecast": None,
        }


def _png():
    return io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32)


# --------------------------------------------------------------------------- cost_tracker gate fields
def test_check_budget_can_proceed_false_at_zero_budget():
    t = ct.CostTracker(persist=False)
    out = t.check_budget({"max_cost_usd_per_execution": 0})
    assert out["exceeded"] is True
    assert out["can_proceed"] is False
    assert out["blocked_reason"] == "exceeded"


def test_check_budget_can_proceed_false_after_unknown_price_call():
    t = ct.CostTracker(persist=False)
    assert t.check_budget({"max_cost_usd_per_execution": 100.0})["can_proceed"] is True
    t.record({"prompt_tokens": 100, "completion_tokens": 20}, "mystery/not-in-price-table")
    out = t.check_budget({"max_cost_usd_per_execution": 100.0})
    assert out["exceeded"] is False and out["unknown_cost_calls"] == 1
    assert out["can_proceed"] is False
    assert out["blocked_reason"] == "unknown_price"


# --------------------------------------------------------------------------- runner wiring
def _imgs(n=4):
    return [{"sample_id": f"s{i}", "image": f"x{i}.jpg", "width": 100, "height": 100,
             "gt_container": []} for i in range(n)]


def test_model_benchmark_budget_guard_stops_before_remaining_calls():
    calls = []
    seen = {"n": 0}

    def llm(path, prompt):
        calls.append(path)
        return {"text": '{"boxes": []}', "usage": {"prompt_tokens": 10, "completion_tokens": 2},
                "latency_s": 0.01, "error": None}

    def guard():
        seen["n"] += 1
        return "budget_exhausted: 单次上限已到" if seen["n"] > 1 else None

    res = mb.run_model_benchmark(llm, images=_imgs(4), n_images=4, workers=1, budget_guard=guard)
    assert len(calls) == 1
    assert res["budget_exhausted"] is True
    assert res["budget_blocked_calls"] == 3
    assert sum(1 for r in res["items"] if str(r.get("error") or "").find("budget_exhausted") >= 0) == 3


def test_risk_benchmark_budget_guard_stops_before_remaining_calls():
    calls = []
    seen = {"n": 0}
    items = [{"sample_id": f"s{i}", "gold_status": "no", "gold_risk_types": []} for i in range(4)]

    def llm(path, prompt):
        calls.append(path)
        return {"text": '{"predicted_risk_types": [], "prediction_status": "no"}',
                "usage": {"prompt_tokens": 10, "completion_tokens": 2},
                "latency_s": 0.01, "error": None}

    def guard():
        seen["n"] += 1
        return "budget_exhausted: 单次上限已到" if seen["n"] > 1 else None

    res = rb.run_risk_benchmark(llm, items=items, workers=1, budget_guard=guard)
    assert len(calls) == 1
    assert res["budget_exhausted"] is True
    assert res["budget_blocked_calls"] == 3


# --------------------------------------------------------------------------- server budget=0 no model call
def test_analyze_budget_zero_returns_402_and_never_calls_pipeline(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    import server as server_mod

    root = _project(tmp_path)
    _set_budget(root, 0)
    app = server_mod.create_app(root)
    pool = _UsagePool()
    app.config["PIPELINE_POOL"] = pool
    _app, client = _client(app)
    res = client.post("/api/analyze", data={"file": (_png(), "ct01_zero.png"),
                                             "scenario": "chemistry_lab"},
                      content_type="multipart/form-data")
    assert res.status_code == 402, res.get_data(as_text=True)
    data = res.get_json()
    assert data["error_code"] == "budget_exhausted"
    assert "预算" in data["error"] or "上限" in data["error"]
    assert pool.calls == 0


def test_benchmark_zero_budget_returns_402_and_never_calls_model(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    import server as server_mod

    calls = []

    def fake_call(path, prompt):
        calls.append(path)
        return {"text": '{"boxes": []}', "usage": {"prompt_tokens": 1, "completion_tokens": 1},
                "latency_s": 0.01, "error": None}

    monkeypatch.setattr(server_mod, "make_benchmark_llm_call",
                        lambda *a, **k: (fake_call, "deepseek/deepseek-v4.1-flash", "current_settings"))
    root = _project(tmp_path)
    _set_budget(root, 0)
    app = server_mod.create_app(root)
    _app, client = _client(app)
    res = client.post("/api/benchmark/run", json={
        "dataset": "bbox56", "n": 4, "workers": 1, "confirm": True, "mock": False})
    assert res.status_code == 402, res.get_data(as_text=True)
    assert res.get_json()["error_code"] == "budget_exhausted"
    assert calls == []


def test_benchmark_plan_estimate_over_budget_is_rejected_before_thread(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    import server as server_mod

    calls = []

    def fake_call(path, prompt):
        calls.append(path)
        return {"text": '{"boxes": []}', "usage": {"prompt_tokens": 1, "completion_tokens": 1},
                "latency_s": 0.01, "error": None}

    monkeypatch.setattr(server_mod, "make_benchmark_llm_call",
                        lambda *a, **k: (fake_call, "deepseek/deepseek-v4.1-flash", "current_settings"))
    root = _project(tmp_path)
    _set_budget(root, 0.0001)  # 8 张 deepseek 的每图经验估算明显超过它
    app = server_mod.create_app(root)
    _app, client = _client(app)
    res = client.post("/api/benchmark/run", json={
        "dataset": "bbox56", "n": 8, "workers": 1, "confirm": True, "mock": False})
    assert res.status_code == 402, res.get_data(as_text=True)
    assert res.get_json()["error_code"] == "budget_exhausted"
    assert calls == []


# --------------------------------------------------------------------------- per-model-request guard (analyze)
def _fake_pipeline(monkeypatch, model="deepseek/deepseek-v4.1-flash"):
    """Fake SafetyAnalysisPipeline whose .llm records usage_log like DispatcherLLM."""
    import server as server_mod

    made = []

    class FakeLLM:
        mode = "api"

        def __init__(self):
            self.model = model
            self.calls = 0
            self.usage_log = []

        def _use(self):
            self.calls += 1
            self.usage_log.append({
                "ts": "2026-12-21T00:00:00+08:00", "task": "perception", "model": self.model,
                "prompt_tokens": 1_000_000, "completion_tokens": 0, "total_tokens": 1_000_000,
            })

        def analyze_images(self, prompt, image_paths, task="perception"):
            self._use()
            return {"ok": True}

        def analyze_image(self, prompt, image_path, task="perception"):
            return self.analyze_images(prompt, [image_path], task=task)

        def complete_json(self, system, user):
            self._use()
            return {"ok": True}

    class FakePipeline:
        def __init__(self, *a, **k):
            self.llm = FakeLLM()
            made.append(self)

        def analyze(self, *a, **k):
            out = k.get("output_dir") or (a[2] if len(a) > 2 else None)
            if out:
                Path(out).mkdir(parents=True, exist_ok=True)
            # 两次模型请求；第 2 次是否到达取决于第 1 次之后的预算门。
            self.llm.analyze_images("p", ["x"], task="perception")
            self.llm.analyze_images("p", ["x"], task="perception")
            log = self.llm.usage_log
            dispatch = {
                "schema": "model-dispatcher-r880-v1", "enabled": True,
                "calls": len(log), "model_used": model,
                "usage": {"prompt_tokens": sum(e["prompt_tokens"] for e in log),
                          "completion_tokens": 0,
                          "total_tokens": sum(e["prompt_tokens"] for e in log),
                          "calls_with_usage": len(log), "calls": len(log)},
                "usage_log": [dict(e) for e in log], "routing_log": [],
                "candidate_sources": [], "notes": {},
            }
            return _FakeReport(dispatch)

    monkeypatch.setattr(server_mod, "SafetyAnalysisPipeline", FakePipeline)
    return made


def test_analyze_stops_second_request_when_first_exceeds_budget(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    import server as server_mod

    made = _fake_pipeline(monkeypatch)
    root = _project(tmp_path)
    _set_budget(root, 0.1)  # fake usage 1M prompt = $0.2（deepseek .2/M）；第 1 次后已经超
    app = server_mod.create_app(root)
    _app, client = _client(app)
    res = client.post("/api/analyze", data={"file": (_png(), "ct01_mid.png"),
                                             "scenario": "chemistry_lab"},
                      content_type="multipart/form-data")
    # 假 pipeline 不吞异常 → 顶层按 budget_exhausted 返回；模型只应被调 1 次。
    assert res.status_code == 402, res.get_data(as_text=True)
    assert res.get_json()["error_code"] == "budget_exhausted"
    assert made and made[-1].llm.calls == 1


def test_analyze_per_request_records_are_not_double_counted(tmp_path, monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    import server as server_mod

    made = _fake_pipeline(monkeypatch)
    root = _project(tmp_path)
    _set_budget(root, 10.0)
    app = server_mod.create_app(root)
    _app, client = _client(app)
    res = client.post("/api/analyze", data={"file": (_png(), "ct01_ok.png"),
                                             "scenario": "chemistry_lab"},
                      content_type="multipart/form-data")
    assert res.status_code == 200, res.get_data(as_text=True)
    data = res.get_json()
    assert made and made[-1].llm.calls == 2
    cost = data.get("cost") or {}
    assert cost.get("records") and len(cost["records"]) == 2, cost
    assert cost.get("est_cost_usd") == pytest.approx(0.4, abs=1e-9)
    # 台账也是正好 2 行（不是 wrapper 记 2 次 + attach 再记 2 次）
    ledger = root / "reports" / "cost_ledger_r885.jsonl"
    rows = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 2
    # 本次 summary 只这一轮的 2 次
    summ = client.get("/api/cost/summary").get_json()
    assert summ["execution"]["calls"] == 2
    assert summ["budget"].get("can_proceed") is True

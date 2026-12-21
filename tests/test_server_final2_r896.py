"""r896 server final-2: CT-01 reserve/settle + evidence alert trust."""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src"), str(ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import server as server_mod  # noqa: E402
import cost_tracker_r885 as ct  # noqa: E402
import test_fix_ct01_budget_r896 as ctb  # noqa: E402

_EVIDENCE_DIR = ROOT / "reports" / "fusion" / "resident_optimizer" / "evidence_audit"
if str(_EVIDENCE_DIR) not in sys.path:
    sys.path.insert(0, str(_EVIDENCE_DIR))
import test_evidence_gap_r900 as ev  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("SAFETY_LLM_API_KEY", "SAFETY_LLM_BASE_URL", "SAFETY_LLM_MODEL",
                "SAFETY_MODEL_DISPATCH", "SAFETY_HUMAN_REVIEW_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    yield


def _post_analyze(client, name="ct01_final2.png"):
    return client.post("/api/analyze", data={
        "file": (ctb._png(), name), "scenario": "chemistry_lab",
    }, content_type="multipart/form-data")


def _wait_job(client, url, timeout=20.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        r = client.get(url)
        assert r.status_code == 200, r.get_data(as_text=True)
        last = r.get_json().get("job") or {}
        if last.get("status") in ("done", "error", "stopped"):
            return last
        time.sleep(0.02)
    raise AssertionError(f"job timeout: {url} last={last!r}")


# --------------------------------------------------------------------------- CT-01 analyze
def test_ct01_analyze_unknown_price_is_rejected_before_first_model_call(tmp_path, monkeypatch):
    made = ctb._fake_pipeline(monkeypatch, model="mystery/no-price-model-final2")
    root = ctb._project(tmp_path)
    ctb._set_budget(root, 10.0)
    app = server_mod.create_app(root)
    _app, client = ctb._client(app)

    res = _post_analyze(client)
    assert res.status_code == 402, res.get_data(as_text=True)
    body = res.get_json()
    assert body["error_code"] == "budget_exhausted"
    assert ("未知" in body["error"] or "单价" in body["error"]), body["error"]
    assert made and made[-1].llm.calls == 0, "unknown price must not send the first request"
    assert made[-1].llm.usage_log == []
    ledger = root / "reports" / "cost_ledger_r885.jsonl"
    assert not ledger.exists() or not ledger.read_text(encoding="utf-8").strip()


def test_ct01_analyze_exception_releases_reservation_before_next_call(tmp_path, monkeypatch):
    """First call throws without usage -> hold released; second call fits the tight budget."""
    class FlakyLLM:
        mode = "api"
        model = "deepseek/deepseek-v4.1-flash"

        def __init__(self):
            self.calls = 0
            self.usage_log = []

        def analyze_images(self, prompt, image_paths, task="perception"):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("network died before usage")
            self.usage_log.append({
                "ts": "2026-12-22T00:00:00+08:00", "task": task,
                "model": self.model, "prompt_tokens": 100, "completion_tokens": 20,
                "total_tokens": 120,
            })
            return {"ok": True}

        def analyze_image(self, prompt, image_path, task="perception"):
            return self.analyze_images(prompt, [image_path], task=task)

        def complete_json(self, system, user):
            return self.analyze_images(system, [], task="text")

    class FlakyPipeline:
        def __init__(self, *a, **k):
            self.llm = FlakyLLM()

        def analyze(self, *a, **k):
            out = k.get("output_dir") or (a[2] if len(a) > 2 else None)
            if out:
                Path(out).mkdir(parents=True, exist_ok=True)
            try:
                self.llm.analyze_images("p", ["x"], task="perception")
            except Exception:
                pass
            self.llm.analyze_images("p", ["x"], task="perception")
            log = self.llm.usage_log
            return ctb._FakeReport({
                "schema": "model-dispatcher-r880-v1", "enabled": True,
                "calls": len(log), "model_used": self.llm.model,
                "usage": {"prompt_tokens": sum(e["prompt_tokens"] for e in log),
                          "completion_tokens": sum(e["completion_tokens"] for e in log),
                          "total_tokens": sum(e["total_tokens"] for e in log),
                          "calls_with_usage": len(log), "calls": len(log)},
                "usage_log": [dict(e) for e in log], "routing_log": [],
                "candidate_sources": [], "notes": {},
            })

    monkeypatch.setattr(server_mod, "SafetyAnalysisPipeline", FlakyPipeline)
    root = ctb._project(tmp_path)
    # Reservation bound for prompt "p": (1024+1+8192)*0.2/M + 4096*0.8/M ≈ $0.00512.
    # $0.006 fits ONE hold; if the failed first hold leaked, the second would be rejected.
    ctb._set_budget(root, 0.006)
    app = server_mod.create_app(root)
    _app, client = ctb._client(app)

    res = _post_analyze(client, name="ct01_release.png")
    assert res.status_code == 200, res.get_data(as_text=True)
    body = res.get_json()
    assert body["ok"] is True
    cost = body.get("cost") or {}
    assert len(cost.get("records") or []) == 1, cost
    ledger = root / "reports" / "cost_ledger_r885.jsonl"
    rows = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1, "failed call must never create a fake ledger row"
    summ = client.get("/api/cost/summary").get_json()
    assert summ["execution"]["calls"] == 1
    assert summ["budget"].get("active_reservations") == 0
    assert summ["budget"].get("reserved_usd") == 0


# --------------------------------------------------------------------------- CT-01 benchmark concurrency
def test_ct01_benchmark_concurrent_workers_never_overshoot_reserved_budget(tmp_path, monkeypatch):
    root = ctb._project(tmp_path)
    model = "deepseek/deepseek-v4.1-flash"
    calls = []
    active = {"now": 0, "max": 0}
    lock = threading.Lock()
    caps = []
    reservations = []

    def fake_call(path, prompt):
        with lock:
            calls.append(path)
            active["now"] += 1
            active["max"] = max(active["max"], active["now"])
            prompt_tokens, completion_tokens, _bound = caps[0]
        try:
            time.sleep(0.18)  # hold the in-flight reservation while other workers try to reserve
            return {"text": '{"boxes": []}', "latency_s": 0.01, "error": None,
                    "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}}
        finally:
            with lock:
                active["now"] -= 1

    monkeypatch.setattr(server_mod, "make_benchmark_llm_call",
                        lambda *a, **k: (fake_call, model, "current_settings"))

    orig_reserve = ct.CostTracker.reserve_call

    def spy_reserve(self, prefs=None, model="", **kwargs):
        local_prefs = dict(prefs) if isinstance(prefs, dict) else prefs
        if isinstance(local_prefs, dict) and not caps:
            p = int(kwargs.get("max_prompt_tokens") or 0)
            c = int(kwargs.get("max_completion_tokens") or 0)
            price = self.price_for(model)
            bound = ct._compute_cost(p, c, price)
            if bound is not None:
                caps.append((p, c, float(bound)))
        if isinstance(local_prefs, dict) and caps:
            # Tight budget: exactly two in-flight calls fit, a third must be denied.
            local_prefs["max_cost_usd_per_execution"] = caps[0][2] * 2.5
        out = orig_reserve(self, local_prefs, model, **kwargs)
        reservations.append({"allowed": bool(out.get("allowed")),
                             "reserved_usd": out.get("reserved_usd")})
        return out

    monkeypatch.setattr(ct.CostTracker, "reserve_call", spy_reserve)
    app = server_mod.create_app(root)
    _app, client = ctb._client(app)
    r = client.post("/api/benchmark/run", json={
        "dataset": "bbox56", "n": 8, "workers": 4, "confirm": True, "mock": False,
    })
    assert r.status_code == 202, r.get_data(as_text=True)
    job = _wait_job(client, f"/api/benchmark/jobs/{r.get_json()['job_id']}")
    assert job["status"] == "done", job.get("error")
    result = job["result"]
    assert caps and caps[0][2] > 0
    budget = caps[0][2] * 2.5
    # At most two calls may be sent; reserved budget is not overshot.
    assert len(calls) == 2, f"calls={len(calls)}, reservations={reservations}"
    assert active["max"] <= 2
    assert sum(1 for x in reservations if x["allowed"]) == 2
    assert any(not x["allowed"] for x in reservations)
    assert result.get("budget_exhausted") is True
    summ = client.get("/api/cost/summary").get_json()
    assert summ["execution"]["calls"] == 2
    assert summ["execution"]["est_cost_usd"] <= budget + 1e-9
    assert summ["budget"].get("active_reservations") == 0


# --------------------------------------------------------------------------- r921 evidence /api/alerts
def test_r921_healthy_alerts_are_verified_and_keep_original_status(tmp_path):
    _proj, _app, client = ev._online(tmp_path)
    ev._two_auto(client)
    served = client.get("/api/alerts").get_json()
    assert served["ok"] is True and served["count"] == 1
    assert served["evidence_ok"] is True
    assert served["alert_bindings"]["ok"] is True
    assert served["alert_bindings"]["checked"] >= 1
    row = served["alerts"][0]
    assert row["verified"] is True and row["trusted"] is True
    assert row["status"] == "pending_human_confirmation"
    assert row["confirmed"] is False


def test_r921_tampered_alert_row_is_not_confirmed_by_alerts_api(tmp_path):
    proj, _app, client = ev._online(tmp_path)
    ev._two_auto(client)
    alerts_path = proj / "reports" / "alerts_r884" / "alerts.jsonl"
    row = json.loads(alerts_path.read_text(encoding="utf-8").splitlines()[0])
    row["risk_types"] = ["forged_risk"]
    row["status"] = "confirmed_by_tamper"
    row["confirmed"] = True
    row["auto_confirm"] = True
    alerts_path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")

    served = client.get("/api/alerts").get_json()
    assert served["ok"] is True and served["count"] == 1, "row stays visible for diagnosis"
    assert served["evidence_ok"] is False
    assert served["alert_bindings"]["ok"] is False
    errs = {e["error"] for e in served["alert_bindings"]["errors"]}
    assert "alert_digest_mismatch" in errs
    bad = served["alerts"][0]
    assert bad["confirmed"] is False and bad["auto_confirm"] is False
    assert bad["verified"] is False and bad["evidence_verified"] is False
    assert bad["trusted"] is False and bad["not_trusted"] is True and bad["invalid"] is True
    assert bad["status"] == "invalid_evidence"
    assert "confirmed_by_tamper" not in json.dumps(served, ensure_ascii=False)
    assert client.get("/api/evidence/verify").get_json()["ok"] is False

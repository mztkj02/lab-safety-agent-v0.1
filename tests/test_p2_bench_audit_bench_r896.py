# -*- coding: utf-8 -*-
"""r896 P2 清零 — audit-bench 的 17 条回归（只覆盖本线 3 个源文件，无网络）。

CT-02 已在 CT-01 修复里覆盖（见 tests/test_fix_ct01_budget_r896.py）；
其余 16 条在这里各有一条失败→通过的最小回归。
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT / "app")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from src import accuracy_estimator_r890 as ae  # noqa: E402
from src import cost_tracker_r885 as ct  # noqa: E402
from src import model_benchmark_r878 as mb  # noqa: E402
from src import risk_benchmark_r887 as rb  # noqa: E402


def _imgs(n=1):
    return [{"sample_id": f"s{i}", "image": f"x{i}.jpg", "width": 100, "height": 100,
             "gt_container": []} for i in range(n)]


def _ok_llm(latency=0.01, usage=(1000, 600), **extra):
    def call(path, prompt):
        r = {"text": '{"boxes": []}', "usage": None, "latency_s": latency, "error": None}
        if usage:
            r["usage"] = {"prompt_tokens": usage[0], "completion_tokens": usage[1]}
        r.update(extra)
        return r
    return call


# --------------------------------------------------------------------------- MB-01
def test_mb01_pixel_band_not_misread_as_norm_1000():
    assert mb.detect_coordinate_scale([950, 100, 990, 200], 1920, 1080) == "pixel"
    out = mb.parse_boxes(json.dumps({"boxes": [{"xyxy": [950, 100, 990, 200]}]}), 1920, 1080)
    assert out["scale"] == "pixel"
    assert out["boxes"][0]["xyxy"] == [950.0, 100.0, 990.0, 200.0]
    # 两轴都贴满 0–1000 的归一化框仍要识别为 norm_0_1000（不能一刀切回 pixel）
    assert mb.detect_coordinate_scale([0, 0, 1000, 1000], 1920, 1080) == "norm_0_1000"


# --------------------------------------------------------------------------- MB-02
def test_mb02_empty_boxes_is_valid_parse():
    res = mb.run_model_benchmark(_ok_llm(), images=_imgs(2), n_images=2, workers=1,
                                 model_name="mock")
    assert res["accuracy"]["parse_ok"] == 2
    assert res["accuracy"]["parse_rate"] == 1.0
    assert res["items"][0]["parse_ok"] is True
    assert res["items"][0]["parse_error"] is None


# --------------------------------------------------------------------------- MB-03
def test_mb03_cross_origin_redirect_is_blocked():
    handler = mb._SameOriginRedirectHandler()
    req = urllib.request.Request("http://127.0.0.1:1111/v1/chat/completions")
    with pytest.raises(urllib.error.HTTPError):
        handler.redirect_request(req, None, 302, "Found", {}, "http://evil.invalid/steal")
    # 同源 redirect 仍允许（相对路径解析后）
    same = handler.redirect_request(req, None, 302, "Found", {}, "http://127.0.0.1:1111/next")
    assert same is not None and "127.0.0.1:1111" in same.full_url


# --------------------------------------------------------------------------- MB-04
def test_mb04_error_response_usage_is_counted():
    def call(path, prompt):
        return {"text": "", "usage": {"prompt_tokens": 500, "completion_tokens": 20},
                "latency_s": 0.1, "error": "HTTP 500"}

    res = mb.run_model_benchmark(call, images=_imgs(1), n_images=1, workers=1, model_name="m")
    assert res["tokens"]["prompt_tokens"] == 500
    assert res["tokens"]["completion_tokens"] == 20
    assert res["tokens"]["n_with_usage"] == 1

    items = [{"sample_id": "s0", "gold_status": "no", "gold_risk_types": []}]
    res2 = rb.run_risk_benchmark(call, items=items, workers=1)
    assert res2["tokens"]["prompt_tokens"] == 500
    assert res2["tokens"]["n_with_usage"] == 1


# --------------------------------------------------------------------------- MB-05
def test_mb05_pilot_response_is_reused_not_charged_twice():
    calls = []

    def call(path, prompt):
        calls.append(path)
        return {"text": '{"boxes": []}', "usage": {"prompt_tokens": 1000, "completion_tokens": 600},
                "latency_s": 0.01, "error": None}

    res = mb.run_with_pilot(call, n_images=5, pilot_images=1, workers=2, model_name="mock")
    assert len(calls) == 5, "pilot 已花过钱的第 1 张不应在全量再调一次"
    assert res["n_images"] == 5
    assert res["pilot"]["n"] == 1
    assert res["tokens"]["n_with_usage"] == 5


# --------------------------------------------------------------------------- MB-06
def test_mb06_last_json_object_wins():
    text = ('示例 {"boxes": []} '
            '最终 {"boxes": [{"xyxy": [10, 10, 50, 50], "confidence": 0.9}]}')
    out = mb.parse_boxes(text, 100, 100)
    assert len(out["boxes"]) == 1
    risk = ('示例 {"predicted_risk_types": [], "prediction_status": "no"} '
            '最终 {"predicted_risk_types": ["spill_or_obstruction"], "prediction_status": "yes"}')
    pr = rb.parse_risk_prediction(risk)
    assert pr["types"] == ["spill_or_obstruction"]
    assert pr["parse_ok"] is True


# --------------------------------------------------------------------------- MB-07
def test_mb07_measured_tokens_and_ledger_use_same_price():
    model = "deepseek/deepseek-v4.1-flash"
    bench = mb.estimate_cost(n_images=1, model=model, workers=1, avg_latency_s=1.0,
                             in_tokens_per_image=2000, out_tokens_range=(1000, 1000),
                             tokens_measured=True)
    ledger = ct.estimate_cost({"prompt_tokens": 2000, "completion_tokens": 1000}, model)
    assert bench["cost"]["usd_mid"] == pytest.approx(ledger["est_cost_usd"], abs=1e-9)
    assert ledger["est_cost_usd"] == pytest.approx(0.0012, abs=1e-9)
    # 没有实测 token 的 plan 预估算仍走原每图经验价（旧行为兼容）
    plan = mb.estimate_cost(n_images=1, model=model, workers=1)
    assert plan["cost"]["usd_mid"] == pytest.approx(0.00045, abs=1e-9)


# --------------------------------------------------------------------------- MB-08
def test_mb08_capacity_advice_includes_failed_attempts():
    seen = {"n": 0}

    def call(path, prompt):
        seen["n"] += 1
        if seen["n"] == 1:
            return {"text": '{"boxes": []}', "usage": None, "latency_s": 0.1, "error": None}
        return {"text": "", "usage": None, "latency_s": 5.0, "error": "HTTP 500"}

    res = mb.run_model_benchmark(call, images=_imgs(2), n_images=2, workers=1, model_name="m")
    assert res["capacity_latency_source"] == "all_attempts"
    expected = mb.recommend_concurrency([0.1, 5.0], target_fps=1.0, safety=1.5)["recommended_workers"]
    assert res["recommended_workers"] == expected
    assert res["capacity_advice"]["failed_requests"] == 1
    assert res["capacity_advice"]["warning"]


# --------------------------------------------------------------------------- MB-09
def test_mb09_before_full_callback_can_stop_after_pilot():
    calls = []
    seen = {}

    def call(path, prompt):
        calls.append(path)
        return {"text": '{"boxes": []}', "usage": {"prompt_tokens": 1000, "completion_tokens": 600},
                "latency_s": 0.01, "error": None}

    def confirm(est):
        seen["est"] = est
        seen["calls_at_confirm"] = len(calls)
        return False

    res = mb.run_with_pilot(call, n_images=5, pilot_images=1, workers=2, model_name="mock",
                            before_full=confirm)
    assert len(calls) == 1
    assert seen["calls_at_confirm"] == 1
    assert res.get("stopped_before_full") is True
    assert res.get("pre_run_estimate")
    assert "cost" in res["pre_run_estimate"]


# --------------------------------------------------------------------------- MB-10
def test_mb10_non_numeric_latency_does_not_crash():
    res = mb.run_model_benchmark(_ok_llm(latency="oops"), images=_imgs(1), n_images=1,
                                 workers=1, model_name="m")
    assert res["n_images"] == 1
    assert res["items"][0]["error"] is None
    assert isinstance(res["items"][0]["latency_s"], (int, float))
    assert res["accuracy"]["failed_requests"] == 0


# --------------------------------------------------------------------------- MB-11
def test_mb11_gt_length_mismatch_raises_before_any_call():
    called = []

    def call(path, prompt):
        called.append(path)
        return {"text": '{"boxes": []}', "usage": None, "latency_s": 0.01, "error": None}

    with pytest.raises(ValueError):
        mb.run_model_benchmark(call, images=_imgs(2), gt=[{"gt_container": []}],
                               n_images=2, workers=1, model_name="m")
    assert called == []


# --------------------------------------------------------------------------- AE-01
def test_ae01_disabled_marker_never_returned_while_optin_on(tmp_path):
    path = tmp_path / "estimate.json"
    path.write_text(json.dumps(ae.disabled_status(), ensure_ascii=False), encoding="utf-8")
    assert ae.load_estimate({"accuracy_optin": True}, path=path) is None
    # 旧的简单 optin=true 结果（没有 schema/status）为了兼容仍可读
    path.write_text(json.dumps({"optin": True, "n_reviewed": 3}), encoding="utf-8")
    got = ae.load_estimate({"accuracy_optin": True}, path=path)
    assert got is not None and got["n_reviewed"] == 3


# --------------------------------------------------------------------------- AE-02
def test_ae02_sqlite_error_returns_error_not_partial_numbers(tmp_path, monkeypatch):
    def fake_load(*a, **k):
        return ([{"risk_type": "reagent_management", "outcome": "confirmed"}],
                {"error": "OperationalError: database is locked"})

    monkeypatch.setattr(ae, "load_reviewed_records", fake_load)
    out = tmp_path / "estimate.json"
    res = ae.estimate_accuracy({"accuracy_optin": True}, db_path=tmp_path / "x.sqlite3",
                               output_path=out, write=True, inspect_other=False)
    assert res is not None
    assert res["status"] == "error"
    assert res["n_reviewed"] == 0
    assert res["error"] and "locked" in res["error"]
    assert not out.exists(), "出错时不能把部分结果写成正式估算"
    text = ae.describe_result(res)
    assert "读取失败" in text or "读取复核库失败" in text
    assert "暂时无法估算" not in text


# --------------------------------------------------------------------------- AE-03
def test_ae03_ci_label_uses_actual_level():
    records = [{"risk_type": "reagent_management", "outcome": "confirmed"}] * 12
    res = ae.compute_estimate(records, level=0.90)
    text = ae.describe_result(res)
    assert "90% CI" in text
    assert "95% CI" not in text


# --------------------------------------------------------------------------- CT-03
def test_ct03_bad_token_types_in_ledger_do_not_crash_summary_all(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    good = {"model": "m", "prompt_tokens": 10, "completion_tokens": 5, "est_cost_usd": 0.01}
    bad = {"model": "m", "prompt_tokens": "abc", "completion_tokens": 0, "est_cost_usd": 0.01}
    neg = {"model": "m", "prompt_tokens": -1, "completion_tokens": 0, "est_cost_usd": 0.01}
    ledger.write_text("\n".join(json.dumps(x) for x in (good, bad, neg)) + "\n", encoding="utf-8")
    t = ct.CostTracker(ledger_path=ledger, persist=False)
    out = t.summary("all")
    assert out["calls"] == 1
    assert out["prompt_tokens"] == 10 and out["completion_tokens"] == 5
    assert out["invalid_records"] == 2
    assert out["by_model"]["m"]["calls"] == 1


# --------------------------------------------------------------------------- CT-04
def test_ct04_explicit_empty_prices_means_unknown_not_disk_table():
    out = ct.estimate_cost({"prompt_tokens": 1_000_000, "completion_tokens": 0},
                           "glm-4v-flash", prices={})
    assert out["price_known"] is False
    assert out["est_cost_usd"] is None

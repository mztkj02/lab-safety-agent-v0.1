# -*- coding: utf-8 -*-
"""CT-01 收尾：成本跟踪器层的原子预算预留 + 未知价前向拒绝。

范围只覆盖 src/cost_tracker_r885.py。server 尚未使用 reserve_call（本轮明确不改
server）；这些测试证明的是：调用方一旦按这个 API 在“发请求前 reserve、响应后
settle/release”，并发与未知价都不会在跟踪器预算上超支。改 server 接线后即可
端到端生效。
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cost_tracker_r885 as ct  # noqa: E402

DS_MODEL = "deepseek/deepseek-v4.1-flash"  # table: .2 / .8 USD per 1M tokens
BUDGET = 0.0012
# 1000 prompt + 500 completion = .0002 + .0004 = exactly .0006
CAP = {"max_prompt_tokens": 1000, "max_completion_tokens": 500}


def test_unknown_price_reserve_denies_before_any_model_call():
    """没有价格也没有显式上界：发请求前 reserve 就拒绝，模型调用数为 0、不记未知账。"""
    t = ct.CostTracker(persist=False)
    called = []
    r = t.reserve_call({"max_cost_usd_per_execution": 1.0}, "mystery/no-price-model", **CAP)
    if r.get("allowed"):
        called.append("would-call-model")
    assert r["allowed"] is False
    assert r["reason"] == "unknown_price"
    assert r.get("reservation_id") is None
    assert called == []
    s = t.summary("execution")
    assert s["calls"] == 0 and s["unknown_cost_calls"] == 0
    assert t.check_budget({"max_cost_usd_per_execution": 1.0})["unknown_cost_calls"] == 0


def test_unknown_price_explicit_cap_is_required_and_forward_fail_closed():
    """未知价可被调用方的保守 per-call 上界先占；但实际 usage 仍未知后下一次立即拒绝。"""
    t = ct.CostTracker(persist=False)
    prefs = {"max_cost_usd_per_execution": 0.01}
    # 零上界不能把“未知价”变成免费：必须拒绝。
    zero = t.reserve_call(prefs, "mystery/model", max_cost_usd=0)
    assert zero["allowed"] is False and zero["reason"] == "unknown_price"

    r = t.reserve_call(prefs, "mystery/model", max_cost_usd=0.004)
    assert r["allowed"] is True
    assert r["reserved_usd"] == pytest.approx(0.004)
    # 一个显式上界 0.004 已占；预算 0.01 还能占一个，但之后必须拒绝（绝不超 0.01）。
    r2 = t.reserve_call(prefs, "mystery/model", max_cost_usd=0.004)
    assert r2["allowed"] is True
    r3 = t.reserve_call(prefs, "mystery/model", max_cost_usd=0.004)
    assert r3["allowed"] is False and r3["reason"] == "exceeded"

    settled = t.settle_reservation(r["reservation_id"], {"prompt_tokens": 50, "completion_tokens": 5})
    assert settled["settled"] is True
    assert settled["price_known"] is False and settled["est_cost_usd"] is None
    # 出现过未知价实际 usage 后，任何后续 reserve 都必须未知价 fail-closed，不再花钱。
    after = t.reserve_call(prefs, "mystery/model", max_cost_usd=0.001)
    assert after["allowed"] is False and after["reason"] == "unknown_price"
    assert t.check_budget(prefs)["blocked_reason"] == "unknown_price"
    # 已经占的第二笔仍可正常释放（不是泄漏）
    released = t.release_reservation(r2["reservation_id"])
    assert released["released"] is True
    assert t.check_budget(prefs)["active_reservations"] == 0


def test_concurrent_reserve_at_budget_boundary_never_overshoots():
    """8 个 worker 同时抢预算，只有能放得下的 2 个拿到预留；总承诺 <= 0.0012。"""
    t = ct.CostTracker(persist=False)
    prefs = {"max_cost_usd_per_execution": BUDGET}
    n_workers = 8
    barrier = threading.Barrier(n_workers, timeout=10)
    results = []
    called = []
    mu = threading.Lock()

    def worker(i):
        barrier.wait()
        r = t.reserve_call(prefs, DS_MODEL, **CAP)
        with mu:
            results.append(r)
            if r["allowed"]:
                called.append(i)
        if not r["allowed"]:
            return
        # 模拟响应回来：实际 usage 正好等于预留上界。实测也必须不超 budget。
        t.settle_reservation(
            r["reservation_id"], {"prompt_tokens": 1000, "completion_tokens": 500})

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n_workers)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(15)

    allowed = [r for r in results if r["allowed"]]
    assert len(allowed) == 2, f"budget 0.0012 / cap 0.0006 -> exactly 2; got {len(allowed)}"
    assert len(called) == 2
    assert sum(r["reserved_usd"] for r in allowed) == pytest.approx(BUDGET)
    snap = t.check_budget(prefs)
    assert snap["active_reservations"] == 0
    assert snap["spent_usd"] == pytest.approx(BUDGET, abs=1e-9)
    assert t.summary("execution")["est_cost_usd"] <= BUDGET + 1e-9
    assert snap["exceeded"] is True and snap["can_proceed"] is False
    assert snap["spent_exceeded"] is True


def test_reservation_reserves_capacity_in_check_budget_and_release_frees_it():
    t = ct.CostTracker(persist=False)
    prefs = {"max_cost_usd_per_execution": BUDGET}
    r = t.reserve_call(prefs, DS_MODEL, **CAP)
    assert r["allowed"] is True
    assert r["reserved_usd"] == pytest.approx(0.0006)
    snap = t.check_budget(prefs)
    assert snap["reserved_usd"] == pytest.approx(0.0006)
    assert snap["committed_usd"] == pytest.approx(0.0006)
    assert snap["available_usd"] == pytest.approx(0.0006)
    assert snap["can_proceed"] is True
    assert snap["active_reservations"] == 1

    r2 = t.reserve_call(prefs, DS_MODEL, **CAP)
    assert r2["allowed"] is True
    snap = t.check_budget(prefs)
    assert snap["active_reservations"] == 2
    assert snap["available_usd"] == pytest.approx(0.0)
    # 预留把额度占满（即使实际 spent 仍为 0），必须按“不能继续”报给 gate。
    assert snap["exceeded"] is True and snap["can_proceed"] is False
    assert snap["blocked_reason"] == "exceeded"

    # 取消一笔在途（如请求异常/超时）后额度应立刻可用
    rel = t.release_reservation(r2["reservation_id"])
    assert rel["released"] is True
    snap = t.check_budget(prefs)
    assert snap["reserved_usd"] == pytest.approx(0.0006)
    assert snap["active_reservations"] == 1
    assert snap["can_proceed"] is True
    # 第二次释放不得二次扣减
    assert t.release_reservation(r2["reservation_id"])["released"] is False


def test_settle_below_reserved_releases_difference_and_overrun_is_visible():
    t = ct.CostTracker(persist=False)
    prefs = {"max_cost_usd_per_execution": BUDGET}
    r = t.reserve_call(prefs, DS_MODEL, **CAP)
    # 实际小于预留：按实际入账，释放差价 -> 剩余可再预留
    rec = t.settle_reservation(r["reservation_id"],
                               {"prompt_tokens": 100, "completion_tokens": 0})
    assert rec["settled"] is True and rec["over_reserved_usd"] == 0.0
    assert rec["est_cost_usd"] == pytest.approx(0.00002)
    snap = t.check_budget(prefs)
    assert snap["active_reservations"] == 0
    assert snap["spent_usd"] == pytest.approx(0.00002)
    assert t.reserve_call(prefs, DS_MODEL, **CAP)["allowed"] is True

    # 超出预先声明的上界时不能默默吞；记录 over_reserved。
    t2 = ct.CostTracker(persist=False)
    prefs2 = {"max_cost_usd_per_execution": 1.0}
    r2 = t2.reserve_call(prefs2, DS_MODEL, max_cost_usd=0.0001)  # 调用方报的廉价上界（错）
    assert r2["allowed"] is True and r2["reserved_usd"] == pytest.approx(0.0001)
    rec2 = t2.settle_reservation(
        r2["reservation_id"], {"prompt_tokens": 1000, "completion_tokens": 500})
    assert rec2["est_cost_usd"] == pytest.approx(0.0006)
    assert rec2["over_reserved_usd"] == pytest.approx(0.0005)
    assert t2.check_budget(prefs2)["spent_usd"] == pytest.approx(0.0006)


def test_unknown_reservation_id_and_settle_without_usage_are_safe():
    t = ct.CostTracker(persist=False)
    prefs = {"max_cost_usd_per_execution": 1.0}
    r = t.reserve_call(prefs, DS_MODEL, **CAP)
    out = t.settle_reservation(r["reservation_id"], None)
    assert out["released"] is True and out["settled"] is False
    assert t.check_budget(prefs)["active_reservations"] == 0
    assert t.summary("execution")["calls"] == 0
    assert t.settle_reservation("resv-does-not-exist", {"prompt_tokens": 1})["settled"] is False


def test_start_execution_clears_stale_reservations_of_old_run():
    t = ct.CostTracker(persist=False)
    prefs = {"max_cost_usd_per_execution": BUDGET}
    old = t.reserve_call(prefs, DS_MODEL, **CAP)
    assert old["allowed"] is True
    t.start_execution()
    snap = t.check_budget(prefs)
    assert snap["active_reservations"] == 0
    assert snap["reserved_usd"] == 0.0
    assert snap["available_usd"] == pytest.approx(BUDGET)
    assert t.settle_reservation(old["reservation_id"], {"prompt_tokens": 1})["settled"] is False

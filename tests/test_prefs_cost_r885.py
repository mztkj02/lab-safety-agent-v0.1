"""r885 单测：用户偏好设置 / 花费估算与预算 / webhook 通知 / 按偏好清理。

全部本地：偏好写临时目录，HTTP 用 127.0.0.1 的 ThreadingHTTPServer mock，
清理只在 tmp_path 里造旧文件（不碰仓库真实 reports/，不联网、不调模型）。
"""

from __future__ import annotations

import contextlib
import copy
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

import cleanup_by_prefs_r885 as cleanup_wrapper
import cost_tracker_r885 as ct
import notifier_r885 as nt
import preferences_r885 as prefs_mod

REPO_ROOT = Path(__file__).resolve().parents[1]
SHIPPED_PREFS = REPO_ROOT / "configs" / "ux_preferences.json"
SHIPPED_PRICES = REPO_ROOT / "configs" / "model_prices_r885.json"
DS_MODEL = "deepseek/deepseek-v4.1-flash"


# =========================================================================== preferences
def test_shipped_config_matches_defaults_and_has_notes():
    doc = json.loads(SHIPPED_PREFS.read_text(encoding="utf-8"))
    for key in prefs_mod.PREF_KEYS:
        assert doc[key] == prefs_mod.DEFAULTS[key], key
    assert set(prefs_mod.DEFAULTS) == {
        "human_review_enabled", "alert_debounce_frames", "high_risk_immediate",
        "workers_default", "max_cost_usd_per_execution", "retention_days", "retention_auto",
        "notify_webhook", "notify_enabled", "model_policy", "accuracy_optin",
        "feedback_tuning_optin",
    }
    assert set(doc["_notes"]) == set(prefs_mod.PREF_KEYS)
    prefs = prefs_mod.load(SHIPPED_PREFS, strict=True)
    assert prefs == prefs_mod.DEFAULTS
    assert prefs["human_review_enabled"] is True
    assert prefs["notify_enabled"] is False
    assert prefs["alert_debounce_frames"] == 2
    assert prefs["workers_default"] == 8
    assert prefs["max_cost_usd_per_execution"] == 0.5
    assert prefs["retention_days"] == 1
    assert prefs["retention_auto"] is False
    assert prefs["accuracy_optin"] is False
    assert prefs["feedback_tuning_optin"] is False
    assert "无遥测" in doc["_disclaimer"] and "本地优先" in doc["_disclaimer"]
    assert "不上传" in doc["_notes"]["accuracy_optin"]


def test_load_missing_file_defaults_and_strict_raises(tmp_path):
    missing = tmp_path / "nope.json"
    assert prefs_mod.load(missing) == prefs_mod.DEFAULTS
    prefs, warnings = prefs_mod.load_with_warnings(missing)
    assert prefs == prefs_mod.DEFAULTS and warnings
    with pytest.raises(prefs_mod.PreferenceError):
        prefs_mod.load(missing, strict=True)


@pytest.mark.parametrize("key,value", [
    ("alert_debounce_frames", 1), ("alert_debounce_frames", 10),
    ("workers_default", 1), ("workers_default", 32),
    ("max_cost_usd_per_execution", 0), ("max_cost_usd_per_execution", 100),
    ("retention_days", 1), ("retention_days", 365),
    ("human_review_enabled", False), ("high_risk_immediate", True),
    ("notify_enabled", True), ("accuracy_optin", True), ("accuracy_optin", False),
    ("notify_webhook", ""),
    ("notify_webhook", "https://example.com/hook?token=abc"),
    ("model_policy", "auto"),
])
def test_validate_accepts_boundaries_and_valid_values(key, value):
    out = prefs_mod.validate({key: value})
    assert out[key] == value or out[key] == float(value)


@pytest.mark.parametrize("key,bad", [
    ("alert_debounce_frames", 0), ("alert_debounce_frames", 11),
    ("alert_debounce_frames", 1.5), ("alert_debounce_frames", True),
    ("alert_debounce_frames", "two"),
    ("workers_default", 0), ("workers_default", 33), ("workers_default", True),
    ("max_cost_usd_per_execution", -0.01), ("max_cost_usd_per_execution", 100.01),
    ("max_cost_usd_per_execution", float("nan")), ("max_cost_usd_per_execution", True),
    ("retention_days", 0), ("retention_days", 366), ("retention_days", "1.5"),
    ("human_review_enabled", "maybe"), ("human_review_enabled", 2),
    ("accuracy_optin", "maybe"), ("accuracy_optin", 2),
    ("notify_enabled", None),
    ("notify_webhook", "ftp://example.com/hook"),
    ("notify_webhook", "javascript:alert(1)"),
    ("notify_webhook", "https://example.com/a b"),
    ("notify_webhook", "https://example.com/hook\nX: y"),
    ("notify_webhook", 123),
    ("model_policy", ""), ("model_policy", "a b"), ("model_policy", "x" * 65),
    ("model_policy", 5),
])
def test_validate_rejects_out_of_range_and_bad_types(key, bad):
    with pytest.raises(prefs_mod.PreferenceError):
        prefs_mod.validate({key: bad})


def test_validate_coerces_ui_friendly_strings_partial_and_ignores_unknown():
    got = prefs_mod.validate({
        "alert_debounce_frames": "4",
        "workers_default": 8.0,
        "max_cost_usd_per_execution": "0.25",
        "human_review_enabled": "false",
        "high_risk_immediate": 1,
        "notify_enabled": "true",
        "notify_webhook": None,
        "totally_unknown": "ignored",
    })
    assert got["alert_debounce_frames"] == 4
    assert got["workers_default"] == 8
    assert got["max_cost_usd_per_execution"] == 0.25
    assert got["human_review_enabled"] is False
    assert got["high_risk_immediate"] is True
    assert got["notify_enabled"] is True
    assert got["notify_webhook"] == ""
    assert got["retention_days"] == 1  # filled from defaults
    only = prefs_mod.validate({"workers_default": 3, "junk": 1}, partial=True)
    assert only == {"workers_default": 3}
    with pytest.raises(prefs_mod.PreferenceError):
        prefs_mod.validate(["not", "a", "dict"])  # type: ignore[arg-type]


def test_save_is_atomic_creates_bak_and_preserves_notes(tmp_path):
    target = tmp_path / "ux_preferences.json"
    target.write_text(SHIPPED_PREFS.read_text(encoding="utf-8"), encoding="utf-8")
    original_text = target.read_text(encoding="utf-8")

    prefs = prefs_mod.load(target)
    prefs["workers_default"] = 4
    prefs["max_cost_usd_per_execution"] = 1.25
    saved = prefs_mod.save(prefs, target)
    assert saved["workers_default"] == 4
    doc = json.loads(target.read_text(encoding="utf-8"))
    assert doc["workers_default"] == 4
    assert doc["max_cost_usd_per_execution"] == 1.25
    assert doc["_notes"] == json.loads(original_text)["_notes"]  # metadata kept
    assert doc["schema_version"] == 1 and "updated_at" in doc
    bak = target.with_name(target.name + ".bak")
    assert bak.read_text(encoding="utf-8") == original_text
    assert not list(tmp_path.glob("*.tmp"))  # atomic temp cleaned up
    assert prefs_mod.load(target, strict=True)["workers_default"] == 4


def test_get_set_update_reset_defaults(tmp_path):
    target = tmp_path / "prefs.json"
    created = prefs_mod.set("workers_default", 6, target)
    assert created["workers_default"] == 6
    assert prefs_mod.get("workers_default", path=target) == 6
    assert prefs_mod.get("retention_days", path=target) == 1
    updated = prefs_mod.update({"notify_enabled": True, "retention_days": 7}, target)
    assert updated["notify_enabled"] is True and updated["retention_days"] == 7
    assert (target.with_name(target.name + ".bak")).exists()
    for bad_call in (
        lambda: prefs_mod.get("nope", path=target),
        lambda: prefs_mod.set("nope", 1, target),
        lambda: prefs_mod.update({"nope": 1}, target),
    ):
        with pytest.raises(KeyError):
            bad_call()
    with pytest.raises(prefs_mod.PreferenceError):
        prefs_mod.update({"workers_default": 999}, target)
    assert prefs_mod.get("workers_default", path=target) == 6  # failed update did not persist
    reset = prefs_mod.reset_defaults(target)
    assert reset == prefs_mod.DEFAULTS
    assert prefs_mod.load(target, strict=True) == prefs_mod.DEFAULTS


def test_load_non_strict_repairs_bad_fields_and_strict_reports(tmp_path):
    target = tmp_path / "prefs.json"
    target.write_text(json.dumps({
        "workers_default": 99, "retention_days": 3, "alert_debounce_frames": "x",
        "notify_webhook": "not-a-url", "human_review_enabled": False,
    }), encoding="utf-8")
    prefs, warnings = prefs_mod.load_with_warnings(target)
    assert prefs["workers_default"] == 8
    assert prefs["alert_debounce_frames"] == 2
    assert prefs["notify_webhook"] == ""
    assert prefs["retention_days"] == 3
    assert prefs["human_review_enabled"] is False
    assert len(warnings) >= 4
    assert prefs_mod.load(target) == prefs
    with pytest.raises(prefs_mod.PreferenceError):
        prefs_mod.load(target, strict=True)
    target.write_text("{not json", encoding="utf-8")
    assert prefs_mod.load(target) == prefs_mod.DEFAULTS
    with pytest.raises(prefs_mod.PreferenceError):
        prefs_mod.load(target, strict=True)


def test_effective_debounce_frames_high_risk_rule():
    assert prefs_mod.effective_debounce_frames() == 2
    assert prefs_mod.effective_debounce_frames({"alert_debounce_frames": 3}) == 3
    assert prefs_mod.effective_debounce_frames(
        {"alert_debounce_frames": 3, "high_risk_immediate": False}, high_risk=True) == 3
    assert prefs_mod.effective_debounce_frames(
        {"alert_debounce_frames": 3, "high_risk_immediate": True}, high_risk=True) == 1
    assert prefs_mod.effective_debounce_frames(
        {"alert_debounce_frames": 3, "high_risk_immediate": True}, high_risk=False) == 3
    assert prefs_mod.effective_debounce_frames({"alert_debounce_frames": 99}) == 2
    assert prefs_mod.effective_debounce_frames("bad") == 2


def _human_decision():
    return {
        "frame_decision": "human_review_required",
        "decision": "human_review_required",
        "human_review_required": True,
        "human_review_enqueued": True,
        "human_review_queue_id": "mpq-0007",
        "alert_candidate": {"status": "pending_human_confirmation", "risk_types": ["ppe_missing"]},
        "alert_candidate_after_debounce": True,
        "alert_triggered_this_frame": True,
        "reasons": ["frame_route:human_review_required"],
        "candidates": [{"risk_type": "ppe_missing", "status": "partial", "decision": "human_review_required"}],
        "frame_id": "f-7",
    }


def test_gate_enabled_leaves_decision_unchanged_and_does_not_mutate():
    decision = _human_decision()
    snapshot = copy.deepcopy(decision)
    out = prefs_mod.apply_human_review_gate(decision, {"human_review_enabled": True})
    assert decision == snapshot  # input untouched
    for key in snapshot:
        assert out[key] == snapshot[key]
    assert out["frame_decision"] == "human_review_required"
    assert out["human_review_gate"]["enabled"] is True
    assert out["human_review_gate"]["applied"] is False
    assert out["human_review_gate"]["effective_decision"] == "human_review_required"
    assert out["human_review_gate"]["rule"] == "human_review_enabled_unchanged"
    # missing / malformed prefs are fail-safe: review stays ON
    for prefs in (None, {}, {"human_review_enabled": "false"}, {"human_review_enabled": 0}, "bad"):
        kept = prefs_mod.apply_human_review_gate(decision, prefs)
        assert kept["frame_decision"] == "human_review_required"
        assert kept["human_review_gate"]["enabled"] is True
    with pytest.raises(TypeError):
        prefs_mod.apply_human_review_gate("not-a-dict", {"human_review_enabled": False})  # type: ignore[arg-type]


def test_gate_disabled_maps_human_required_to_record_only_not_auto_candidate():
    decision = _human_decision()
    snapshot = copy.deepcopy(decision)
    out = prefs_mod.apply_human_review_gate(decision, {"human_review_enabled": False})
    assert decision == snapshot  # no mutation
    assert out["frame_decision"] == "record_only"
    assert out["decision"] == "record_only"
    assert out["record_only"] is True
    assert out["human_review_required"] is False
    assert out["human_review_enqueued"] is False
    assert out["human_review_queue_id"] is None
    assert out["alert_candidate"] is None
    assert out["alert_candidate_after_debounce"] is False
    assert out["alert_triggered_this_frame"] is False
    assert "human_review_disabled:record_only" in out["reasons"]
    assert out["reasons"][:-1] == snapshot["reasons"]
    # candidate detail is preserved for audit; never promoted
    assert out["candidates"] == snapshot["candidates"]
    gate = out["human_review_gate"]
    assert gate["enabled"] is False and gate["applied"] is True
    assert gate["original_decision"] == "human_review_required"
    assert gate["effective_decision"] == "record_only"
    assert gate["promoted_to_auto_candidate"] is False
    assert gate["original_alert_candidate"] == snapshot["alert_candidate"]
    assert out["frame_id"] == "f-7"


def test_gate_disabled_leaves_non_human_routes_untouched():
    prefs = {"human_review_enabled": False}
    for route in ("auto_candidate", "no_candidate", "no_candidate_with_abstention", "record_only"):
        decision = {"frame_decision": route, "decision": route, "human_review_required": False,
                    "alert_candidate": {"status": "x"}, "reasons": []}
        out = prefs_mod.apply_human_review_gate(decision, prefs)
        assert out["frame_decision"] == route and out["decision"] == route
        assert out["alert_candidate"] == {"status": "x"}
        assert out["human_review_gate"]["applied"] is False
        assert out["human_review_gate"]["enabled"] is False
        assert out["human_review_gate"]["rule"] == "not_human_review_required_unchanged"
        assert "record_only" not in out


def test_gate_disabled_handles_flag_without_route_and_record_shapes():
    prefs = {"human_review_enabled": False}
    out = prefs_mod.apply_human_review_gate({"frame_decision": "human_review_required"}, prefs)
    assert out["frame_decision"] == "record_only"
    assert out["human_review_gate"]["applied"] is True
    assert "decision" not in out  # don't invent keys
    assert "alert_candidate" not in out  # don't add alert fields that weren't there
    out2 = prefs_mod.apply_human_review_gate({"human_review_required": True, "alert_candidate": None}, prefs)
    assert out2["frame_decision"] == "record_only"
    assert out2["human_review_required"] is False
    assert out2["human_review_gate"]["applied"] is True
    assert out2["reasons"] == ["human_review_disabled:record_only"]
    # reasons as string stays a string and gets the marker once
    out3 = prefs_mod.apply_human_review_gate(
        {"frame_decision": "human_review_required", "reasons": "already_there"}, prefs)
    assert out3["reasons"] == "already_there;human_review_disabled:record_only"


# =========================================================================== cost estimator
def test_shipped_price_table_marks_assumption_and_has_no_fake_precision():
    table = ct.load_price_table(SHIPPED_PRICES, strict=True)
    row = table[DS_MODEL]
    assert row["input_usd_per_1m"] == 0.2 and row["output_usd_per_1m"] == 0.8
    assert row["confidence"] == "low" and row["source"] == "assumption"
    assert "est" in json.loads(SHIPPED_PRICES.read_text(encoding="utf-8"))["disclaimer"].lower()
    assert table["glm-4v-flash"]["input_usd_per_1m"] == 0.0
    assert ct.load_price_table(REPO_ROOT / "does-not-exist.json") == {}
    with pytest.raises(ValueError):
        ct.load_price_table(REPO_ROOT / "does-not-exist.json", strict=True)


def test_price_table_bad_unit_and_missing_file_are_explicit(tmp_path):
    bad = tmp_path / "prices.json"
    bad.write_text(json.dumps({"unit": "usd_per_1k_tokens", "models": {}}), encoding="utf-8")
    with pytest.raises(ValueError):
        ct.load_price_table(bad)
    bad.write_text(json.dumps({"unit": "usd_per_1m_tokens", "models": {
        "x": {"input_usd_per_1m": -1, "output_usd_per_1m": "nope"},
        "ok": {"in": 1.0, "out": 2.0},
    }}), encoding="utf-8")
    table = ct.load_price_table(bad, strict=True)
    assert table["x"]["input_usd_per_1m"] is None
    assert table["ok"]["input_usd_per_1m"] == 1.0 and table["ok"]["output_usd_per_1m"] == 2.0


def test_estimate_cost_known_model_math_and_est_label():
    est = ct.estimate_cost({"prompt_tokens": 1_000_000, "completion_tokens": 500_000}, DS_MODEL)
    assert est["est_cost_usd"] == pytest.approx(0.6)
    assert est["price_known"] is True and est["cost_label"] == "est." and est["currency"] == "USD"
    small = ct.estimate_cost({"prompt_tokens": 1000, "completion_tokens": 500}, DS_MODEL)
    assert small["est_cost_usd"] == pytest.approx(0.0006)
    assert small["total_tokens"] == 1500
    # provider-prefixed and alias forms still hit the table
    assert ct.estimate_cost({"prompt_tokens": 1_000_000}, "commandcode/deepseek/deepseek-v4.1-flash")["est_cost_usd"] == pytest.approx(0.2)
    assert ct.estimate_cost({"completion_tokens": 1_000_000}, "zhipu:glm-4v-flash")["est_cost_usd"] == 0.0


def test_estimate_cost_unknown_model_says_unknown_and_counts_tokens():
    est = ct.estimate_cost({"prompt_tokens": 1000, "completion_tokens": 200}, "mystery/unknown-model")
    assert est["est_cost_usd"] is None
    assert est["price_known"] is False
    assert est["prompt_tokens"] == 1000 and est["completion_tokens"] == 200
    assert est["price"]["source"] == "unknown"
    # a zero-usage call costs 0.0 even for an unknown model (no tokens -> no money)
    zero = ct.estimate_cost({}, "mystery/unknown-model")
    assert zero["est_cost_usd"] == 0.0 and zero["price_known"] is True


def test_estimate_cost_price_hints_override_forms():
    table = ct.load_price_table()
    flat = ct.estimate_cost({"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000},
                            "custom/model", {"in": 1.0, "out": 2.0})
    assert flat["est_cost_usd"] == pytest.approx(3.0)
    assert flat["price"]["source"] == "price_hints"
    tup = ct.estimate_cost({"prompt_tokens": 1_000_000}, "custom/model", (0.5, 9.0))
    assert tup["est_cost_usd"] == pytest.approx(0.5)
    keyed = ct.estimate_cost({"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000},
                             "custom/model", {"custom/model": {"usd_per_mtok_in": 2.0, "usd_per_mtok_out": 4.0}})
    assert keyed["est_cost_usd"] == pytest.approx(6.0)
    # hints override one side of a table row, keep the other side
    partial = ct.estimate_cost({"prompt_tokens": 1_000_000}, DS_MODEL, {"input_usd_per_1m": 1.0})
    assert partial["est_cost_usd"] == pytest.approx(1.0)
    # explicit None hint = unknown, never fall back to a made-up value
    unknown = ct.estimate_cost({"prompt_tokens": 10}, DS_MODEL, {"in": None, "out": None})
    assert unknown["est_cost_usd"] is None and unknown["price_known"] is False
    assert table[DS_MODEL]["input_usd_per_1m"] == 0.2  # table itself untouched


def test_normalize_usage_aliases_nested_and_invalid():
    assert ct.normalize_usage({"prompt_tokens": 10, "completion_tokens": 3}) == (10, 3)
    assert ct.normalize_usage({"input_tokens": 7, "output_tokens": 2}) == (7, 2)
    assert ct.normalize_usage({"usage": {"prompt_tokens": "5", "completion_tokens": 1.0}}) == (5, 1)
    assert ct.normalize_usage({"prompt_tokens": 0}) == (0, 0)
    with pytest.raises(TypeError):
        ct.normalize_usage(None)
    with pytest.raises(ValueError):
        ct.normalize_usage({"prompt_tokens": -1})
    with pytest.raises(ValueError):
        ct.normalize_usage({"prompt_tokens": True})
    with pytest.raises(ValueError):
        ct.normalize_usage({"completion_tokens": "many"})


def test_record_appends_ledger_and_summary_shape(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    tracker = ct.CostTracker(ledger_path=ledger, prices_path=SHIPPED_PRICES, execution_id="exec-test",
                             clock=lambda: 1_800_000_000.0)
    r1 = tracker.record({"prompt_tokens": 1000, "completion_tokens": 500}, DS_MODEL)
    assert r1["est_cost_usd"] == pytest.approx(0.0006)
    assert r1["cost_label"] == "est." and r1["execution_id"] == "exec-test"
    assert r1["ledger_written"] is True and r1["price_known"] is True
    r2 = tracker.record({"prompt_tokens": 2000, "completion_tokens": 200}, "free/local-model")
    assert r2["est_cost_usd"] is None and r2["price_known"] is False
    r3 = tracker.record({"input_tokens": 500, "output_tokens": 100}, "glm-4v-flash")
    assert r3["est_cost_usd"] == 0.0 and r3["price_known"] is True

    lines = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 3 and lines[0]["model"] == DS_MODEL
    assert lines[0]["est_cost_usd"] == pytest.approx(0.0006)
    assert lines[1]["est_cost_usd"] is None and lines[1]["price_known"] is False
    assert [item["schema"] for item in lines] == [ct.SCHEMA] * 3

    summary = tracker.summary()
    for key in ("calls", "prompt_tokens", "completion_tokens", "est_cost_usd", "by_model"):
        assert key in summary
    assert summary["calls"] == 3
    assert summary["prompt_tokens"] == 3500
    assert summary["completion_tokens"] == 800
    assert summary["total_tokens"] == 4300
    assert summary["est_cost_usd"] == pytest.approx(0.0006)
    assert summary["unknown_cost_calls"] == 1
    assert summary["cost_complete"] is False
    assert summary["cost_label"] == "est." and summary["scope"] == "execution"
    assert summary["by_model"][DS_MODEL]["calls"] == 1
    assert summary["by_model"][DS_MODEL]["est_cost_usd"] == pytest.approx(0.0006)
    assert summary["by_model"]["free/local-model"]["unknown_cost_calls"] == 1
    assert summary["by_model"]["glm-4v-flash"]["est_cost_usd"] == 0.0


def test_summary_all_and_start_execution_keeps_ledger(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    tracker = ct.CostTracker(ledger_path=ledger, prices_path=SHIPPED_PRICES, execution_id="exec-a")
    tracker.record({"prompt_tokens": 1000, "completion_tokens": 500}, DS_MODEL)
    tracker.record({"prompt_tokens": 1000, "completion_tokens": 500}, DS_MODEL)
    first = tracker.summary()
    assert first["calls"] == 2 and first["est_cost_usd"] == pytest.approx(0.0012)
    new_id = tracker.start_execution("exec-b")
    assert new_id == "exec-b" and tracker.execution_id == "exec-b"
    empty = tracker.summary()
    assert empty["calls"] == 0 and empty["est_cost_usd"] == 0.0 and empty["by_model"] == {}
    assert empty["execution_id"] == "exec-b" and empty["cost_complete"] is True
    tracker.record({"prompt_tokens": 1000000, "completion_tokens": 0}, DS_MODEL)
    assert tracker.summary()["calls"] == 1
    assert tracker.summary()["est_cost_usd"] == pytest.approx(0.2)
    whole = tracker.summary("all")
    assert whole["scope"] == "all" and whole["calls"] == 3
    assert whole["est_cost_usd"] == pytest.approx(0.2012)
    assert whole["by_model"][DS_MODEL]["calls"] == 3
    with pytest.raises(ValueError):
        tracker.summary("bogus")
    # reading the ledger directly returns the same rows (survives a fresh tracker)
    fresh = ct.CostTracker(ledger_path=ledger, prices_path=SHIPPED_PRICES, execution_id="exec-c")
    assert fresh.summary("all")["calls"] == 3


def test_check_budget_ok_exceeded_zero_and_unknown(tmp_path):
    tracker = ct.CostTracker(ledger_path=tmp_path / "ledger.jsonl", prices_path=SHIPPED_PRICES)
    prefs = {"max_cost_usd_per_execution": 0.5}
    b0 = tracker.check_budget(prefs)
    assert b0["exceeded"] is False and b0["budget_status"] == "ok"
    assert b0["remaining_usd"] == pytest.approx(0.5) and b0["spent_usd"] == 0.0
    tracker.record({"prompt_tokens": 1_000_000, "completion_tokens": 250_000}, DS_MODEL)  # 0.2 + 0.2 = 0.4
    b1 = tracker.check_budget(prefs)
    assert b1["exceeded"] is False and b1["remaining_usd"] == pytest.approx(0.1)
    assert b1["utilization"] == pytest.approx(0.8)
    tracker.record({"prompt_tokens": 1_000_000}, DS_MODEL)  # +0.2 -> 0.6
    b2 = tracker.check_budget(prefs)
    assert b2["exceeded"] is True and b2["budget_status"] == "exceeded"
    assert b2["remaining_usd"] == 0.0 and b2["spent_usd"] == pytest.approx(0.6)
    assert "est." in b2["message"]
    # a bare number works too; reaching the budget exactly counts as exhausted
    exact = ct.CostTracker(ledger_path=tmp_path / "ledger2.jsonl", prices_path=SHIPPED_PRICES)
    exact.record({"prompt_tokens": 1_000_000, "completion_tokens": 0}, DS_MODEL)  # 0.2
    assert exact.check_budget(0.2)["exceeded"] is True
    # zero budget: no spend allowed -> exhausted from the start
    zero = ct.CostTracker(ledger_path=tmp_path / "ledger3.jsonl", prices_path=SHIPPED_PRICES)
    bz = zero.check_budget({"max_cost_usd_per_execution": 0})
    assert bz["exceeded"] is True and bz["budget_status"] == "exceeded" and bz["utilization"] is None
    # unknown-cost call: spent only includes known costs; status "unknown", at_risk True
    unk = ct.CostTracker(ledger_path=tmp_path / "ledger4.jsonl", prices_path=SHIPPED_PRICES)
    unk.record({"prompt_tokens": 1000, "completion_tokens": 1000}, "mystery/model")
    bu = unk.check_budget(prefs)
    assert bu["exceeded"] is False and bu["budget_status"] == "unknown"
    assert bu["at_risk"] is True and bu["cost_complete"] is False
    assert bu["unknown_cost_calls"] == 1 and bu["spent_usd"] == 0.0
    for bad in (-1, float("nan"), "abc", True):
        with pytest.raises(ValueError):
            unk.check_budget(bad)


def test_record_without_persist_and_ledger_write_failure_is_swallowed(tmp_path):
    tracker = ct.CostTracker(ledger_path=tmp_path / "unused.jsonl", prices_path=SHIPPED_PRICES, persist=False)
    rec = tracker.record({"prompt_tokens": 10, "completion_tokens": 5}, DS_MODEL)
    assert rec["ledger_written"] is False and not (tmp_path / "unused.jsonl").exists()
    assert tracker.summary()["calls"] == 1

    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    broken = ct.CostTracker(ledger_path=blocker / "ledger.jsonl", prices_path=SHIPPED_PRICES)
    rec2 = broken.record({"prompt_tokens": 1000, "completion_tokens": 500}, DS_MODEL)
    assert rec2["ledger_written"] is False and rec2["ledger_error"]
    assert rec2["est_cost_usd"] == pytest.approx(0.0006)  # in-memory tally still works
    assert broken.summary()["calls"] == 1 and broken.summary()["est_cost_usd"] == pytest.approx(0.0006)


def test_read_ledger_skips_malformed_and_tracker_reload_prices(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text('{"model":"m","prompt_tokens":1,"completion_tokens":2,"est_cost_usd":0.1}\n'
                      'not json\n\n[1,2,3]\n'
                      '{"model":"m2","prompt_tokens":2,"completion_tokens":1,"est_cost_usd":null}\n',
                      encoding="utf-8")
    items = ct.read_ledger(ledger)
    assert len(items) == 2 and items[0]["model"] == "m"
    assert ct.read_ledger(tmp_path / "missing.jsonl") == []

    prices = tmp_path / "prices.json"
    prices.write_text(json.dumps({"models": {"special/model": {"in": 1.0, "out": 2.0}}}), encoding="utf-8")
    tracker = ct.CostTracker(ledger_path=tmp_path / "l.jsonl", prices_path=prices)
    r1 = tracker.record({"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}, "special/model")
    assert r1["est_cost_usd"] == pytest.approx(3.0)
    prices.write_text(json.dumps({"models": {"special/model": {"in": 2.0, "out": 4.0}}}), encoding="utf-8")
    assert tracker.record({"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}, "special/model")["est_cost_usd"] == pytest.approx(3.0)
    tracker.reload_prices()
    assert tracker.price_for("special/model")["input_usd_per_1m"] == 2.0
    assert tracker.record({"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}, "special/model")["est_cost_usd"] == pytest.approx(6.0)


def test_tracker_bad_price_unit_falls_back_to_unknown_instead_of_crashing(tmp_path):
    bad_prices = tmp_path / "prices.json"
    bad_prices.write_text(json.dumps({"unit": "usd_per_1k_tokens", "models": {
        "m": {"input_usd_per_1m": 999.0, "output_usd_per_1m": 999.0}}}), encoding="utf-8")
    tracker = ct.CostTracker(ledger_path=tmp_path / "ledger.jsonl", prices_path=bad_prices)
    rec = tracker.record({"prompt_tokens": 1000, "completion_tokens": 500}, "m")
    assert rec["est_cost_usd"] is None and rec["price_known"] is False  # no 1000x mis-scaled cost
    assert tracker.summary()["calls"] == 1 and tracker.summary()["unknown_cost_calls"] == 1
    assert tracker.price_for("m")["source"] == "unknown"


def test_tracker_price_hints_and_zero_unknown_usage(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    tracker = ct.CostTracker(ledger_path=ledger, prices_path=SHIPPED_PRICES,
                             price_hints={"mystery/model": {"in": 1.0, "out": 2.0}})
    r = tracker.record({"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}, "mystery/model")
    assert r["est_cost_usd"] == pytest.approx(3.0)
    assert r["price"]["source"] == "price_hints"
    # per-call hints win over tracker-level hints
    r2 = tracker.record({"prompt_tokens": 1_000_000}, "mystery/model", {"in": 0.5, "out": 0.0})
    assert r2["est_cost_usd"] == pytest.approx(0.5)
    # zero usage with unknown price -> known 0.0 (no tokens means no cost)
    r3 = tracker.record({}, "mystery/unknown")
    assert r3["est_cost_usd"] == 0.0 and r3["price_known"] is True
    s = tracker.summary()
    assert s["unknown_cost_calls"] == 0 and s["cost_complete"] is True
    assert s["calls"] == 3 and s["est_cost_usd"] == pytest.approx(3.5)


# =========================================================================== notifier mock webhook
class _HookHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 - stdlib name
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        server = self.server
        server.requests.append({
            "path": self.path, "headers": dict(self.headers), "body": body,
        })
        mode = getattr(server, "mode", "ok")
        if mode == "redirect":
            self.send_response(302)
            self.send_header("Location", server.redirect_to)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if mode == "slow":
            time.sleep(0.8)
        if mode == "500":
            status, payload = 500, {"errcode": 40001, "errmsg": "bad key"}
        elif mode == "errcode":
            status, payload = 200, {"errcode": 93000, "errmsg": "invalid webhook url"}
        elif mode == "code200":
            status, payload = 200, {"code": 200, "msg": "success"}
        else:
            status, payload = 200, {"errcode": 0, "errmsg": "ok"}
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):  # silence test output
        return


@contextlib.contextmanager
def _mock_webhook(mode="ok", redirect_to=None):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _HookHandler)
    server.daemon_threads = True
    server.mode = mode
    server.redirect_to = redirect_to
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/hook"
    try:
        yield server, url
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _enabled_prefs(url):
    return {"notify_enabled": True, "notify_webhook": url}


def test_notify_disabled_or_missing_webhook_is_skipped():
    with _mock_webhook() as (server, url):
        r = nt.notify({"title": "t", "message": "m"}, {"notify_enabled": False, "notify_webhook": url})
        assert r["status"] == "skipped" and r["skipped"] is True and r["ok"] is False
        assert r["reason"] == "notify_disabled" and r["attempted"] is False
        r2 = nt.notify({"title": "t"}, {"notify_enabled": True, "notify_webhook": ""})
        assert r2["status"] == "skipped" and r2["reason"] == "webhook_missing"
        r3 = nt.notify({"title": "t"}, {"notify_enabled": "true", "notify_webhook": url})
        assert r3["status"] == "skipped"  # only explicit boolean True enables sending
        assert server.requests == []


def test_notify_posts_generic_json_without_leaking_token():
    with _mock_webhook("ok") as (server, base):
        url = base + "?token=SECRET-TOKEN-123"
        event = {"title": "PPE 缺失", "message": "检测到未戴护目镜", "risk_types": ["ppe_missing"], "camera": "cam-0"}
        r = nt.notify(event, _enabled_prefs(url))
        assert r["ok"] is True and r["status"] == "sent" and r["http_status"] == 200
        assert r["attempted"] is True and r["format"] == "generic"
        assert r["host"].startswith("127.0.0.1:") and "SECRET" not in json.dumps(r, ensure_ascii=False)
        assert r["error"] is None and r["provider_errcode"] is None  # generic: HTTP 2xx = sent
        assert len(server.requests) == 1
        req = server.requests[0]
        assert parse_qs(urlparse(req["path"]).query) == {"token": ["SECRET-TOKEN-123"]}
        assert req["headers"].get("Content-Type", "").startswith("application/json")
        assert "Authorization" not in req["headers"]
        body = json.loads(req["body"].decode("utf-8"))
        assert body["schema"] == "notify-r885-v1" and body["source"] == "labscope"
        assert body["title"] == "PPE 缺失" and "护目镜" in body["text"]
        assert body["event"]["risk_types"] == ["ppe_missing"]
        assert "sent_at" in body


def test_notify_generic_accepts_string_and_non_ascii():
    with _mock_webhook("ok") as (server, url):
        r = nt.notify("实验台面有泄漏，请尽快处理", _enabled_prefs(url))
        assert r["status"] == "sent"
        body = json.loads(server.requests[0]["body"].decode("utf-8"))
        assert body["title"] == "LabScope 告警"
        assert "泄漏" in body["text"]
        assert "泄漏".encode("utf-8") in server.requests[0]["body"]  # ensure_ascii=False


def test_notify_wecom_and_dingtalk_payload_shapes_via_override():
    with _mock_webhook("ok") as (server, url):
        r = nt.notify({"title": "未戴手套", "message": "连续 2 帧"}, _enabled_prefs(url), format="wecom")
        assert r["status"] == "sent" and r["format"] == "wecom"
        body = json.loads(server.requests[0]["body"].decode("utf-8"))
        assert body["msgtype"] == "text"
        assert "LabScope" in body["text"]["content"] and "未戴手套" in body["text"]["content"]
        assert len(body["text"]["content"].encode("utf-8")) <= 2000
        r2 = nt.notify({"title": "告警", "message": "msg"}, _enabled_prefs(url), format="dingtalk")
        assert r2["status"] == "sent" and r2["format"] == "dingtalk"
        body2 = json.loads(server.requests[1]["body"].decode("utf-8"))
        assert body2["msgtype"] == "text" and body2["text"]["content"].startswith("LabScope")


def test_notifier_auto_detects_wecom_dingtalk_and_generic_hosts():
    assert nt._detect_format("https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=x") == "wecom"
    assert nt._detect_format("https://oapi.dingtalk.com/robot/send?access_token=x") == "dingtalk"
    assert nt._detect_format("https://api.dingtalk.com/v1.0/robot/oToMessages/batchSend") == "dingtalk"
    assert nt._detect_format("http://127.0.0.1:9999/hook") == "generic"
    assert nt._detect_format("https://mail-gw.example.com/hook", "generic") == "generic"
    _, payload = nt.build_payload({"title": "测试", "message": "正文"},
                                  "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=x", now=0)
    assert payload == {"msgtype": "text", "text": {"content": "LabScope 测试\n正文"}}
    _, generic = nt.build_payload({"title": "测试"}, "https://example.com/hook", now=0)
    assert generic["schema"] == "notify-r885-v1" and "event" in generic


def test_notify_wecom_text_is_truncated_by_utf8_bytes():
    with _mock_webhook("ok") as (server, url):
        r = nt.notify({"title": "超长", "message": "警" * 3000}, _enabled_prefs(url), format="wecom")
        assert r["status"] == "sent"
        content = json.loads(server.requests[0]["body"].decode("utf-8"))["text"]["content"]
        assert len(content.encode("utf-8")) <= 2000
        assert content.endswith("…")


def test_notify_http_error_is_swallowed_and_token_redacted():
    with _mock_webhook("500") as (server, base):
        url = base + "?token=SECRET-TOKEN-123"
        r = nt.notify({"title": "t", "message": "m"}, _enabled_prefs(url))
        assert r["ok"] is False and r["status"] == "error" and r["attempted"] is True
        assert r["http_status"] == 500 and r["reason"] == "http_error"
        assert "500" in r["error"] and "SECRET" not in json.dumps(r, ensure_ascii=False)
        assert r["provider_errcode"] == 40001 and "bad key" in (r["provider_errmsg"] or "")
        assert r["host"].startswith("127.0.0.1:") and "?" not in r["host"]


def test_notify_provider_errcode_on_http_200_is_error():
    with _mock_webhook("errcode") as (server, url):
        r = nt.notify({"title": "t"}, _enabled_prefs(url), format="wecom")
        assert r["ok"] is False and r["status"] == "error"
        assert r["reason"] == "provider_errcode" and r["http_status"] == 200
        assert r["provider_errcode"] == 93000 and "93000" in r["error"]


def test_notify_generic_gateway_with_code_200_is_success():
    with _mock_webhook("code200") as (server, url):
        r = nt.notify({"title": "t"}, _enabled_prefs(url))
        assert r["ok"] is True and r["status"] == "sent" and r["http_status"] == 200
        assert r["provider_errcode"] is None  # generic gateways aren't parsed as WeCom errcode


def test_notify_redirect_is_blocked_not_forwarded():
    with _mock_webhook("ok") as (target, target_url), _mock_webhook("redirect", redirect_to=target_url) as (redirector, red_url):
        r = nt.notify({"title": "t", "message": "secret alert"}, _enabled_prefs(red_url))
        assert r["status"] == "error" and r["reason"] == "redirect_blocked"
        assert r["http_status"] == 302 and "302" in r["error"]
        assert len(redirector.requests) == 1
        assert target.requests == []  # POST was NOT replayed to the redirect target


def test_notify_timeout_and_connection_refused_are_swallowed():
    with _mock_webhook("slow") as (server, url):
        started = time.monotonic()
        r = nt.notify({"title": "t"}, _enabled_prefs(url), timeout=0.2)
        elapsed = time.monotonic() - started
        assert r["status"] == "error" and r["reason"] == "timeout" and r["ok"] is False
        assert r["error"] and elapsed < 2.0

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    dead_port = sock.getsockname()[1]
    sock.close()
    r2 = nt.notify({"title": "t"}, _enabled_prefs(f"http://127.0.0.1:{dead_port}/hook"), timeout=1.0)
    assert r2["status"] == "error" and r2["reason"] in ("network_error", "timeout")
    assert r2["ok"] is False and r2["error"]


def test_notify_bad_inputs_return_error_instead_of_raising():
    for prefs, reason in (
        ({"notify_enabled": True, "notify_webhook": "ftp://example.com/x"}, "invalid_webhook_url"),
        ({"notify_enabled": True, "notify_webhook": "not a url"}, "invalid_webhook_url"),
        (["not", "a", "dict"], "invalid_prefs"),
    ):
        r = nt.notify({"title": "t"}, prefs)  # type: ignore[arg-type]
        assert r["status"] == "error" and r["ok"] is False and r["reason"] == reason
    r = nt.notify({"title": "t"}, {"notify_enabled": True, "notify_webhook": "http://127.0.0.1:1/x"},
                  format="carrier-pigeon")
    assert r["status"] == "error" and r["reason"] == "invalid_notify_format"


# =========================================================================== cleanup by prefs
def _make_cleanup_fixture(root: Path):
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    old = reports / "old_report_r885.md"
    old.write_text("old", encoding="utf-8")
    fresh = reports / "fresh_report_r885.md"
    fresh.write_text("fresh", encoding="utf-8")
    ten_days_ago = time.time() - 10 * 86400
    os.utime(old, (ten_days_ago, ten_days_ago))
    log_dir = reports / "logs"
    log_dir.mkdir(exist_ok=True)
    old_log = log_dir / "old_gui.log"
    old_log.write_text("log", encoding="utf-8")
    os.utime(old_log, (ten_days_ago, ten_days_ago))
    return old, fresh, old_log


def test_cleanup_by_prefs_dry_run_then_apply(tmp_path):
    root = tmp_path / "proj"
    old, fresh, old_log = _make_cleanup_fixture(root)
    prefs_path = tmp_path / "prefs.json"
    prefs_mod.save({**prefs_mod.DEFAULTS, "retention_days": 1}, prefs_path)

    dry = cleanup_wrapper.run(root, prefs_path, apply=False)
    assert dry["apply"] is False and dry["days"] == 1
    assert dry["retention_source"]["retention_days"] == 1
    paths = {item["path"] for item in dry["items"]}
    assert "reports/old_report_r885.md" in paths
    assert "reports/fresh_report_r885.md" not in paths
    assert "reports/logs/old_gui.log" not in paths  # logs are never deleted
    assert old.exists() and fresh.exists() and old_log.exists()  # dry-run deletes nothing

    applied = cleanup_wrapper.run(root, prefs_path, apply=True)
    assert applied["apply"] is True and applied["deleted_items"] >= 1
    assert not old.exists() and fresh.exists() and old_log.exists()
    assert "reports/old_report_r885.md" in {item["path"] for item in applied["items"] if item.get("deleted")}


def test_cleanup_wrapper_follows_retention_days_from_prefs(tmp_path):
    root = tmp_path / "proj"
    old, fresh, _ = _make_cleanup_fixture(root)
    prefs_path = tmp_path / "prefs.json"
    prefs_mod.save({**prefs_mod.DEFAULTS, "retention_days": 30}, prefs_path)
    report = cleanup_wrapper.run(root, prefs_path, apply=False)
    assert report["days"] == 30
    assert "reports/old_report_r885.md" not in {item["path"] for item in report["items"]}
    assert old.exists()
    prefs_mod.save({**prefs_mod.DEFAULTS, "retention_days": 7}, prefs_path)
    report2 = cleanup_wrapper.run(root, prefs_path, apply=False)
    assert report2["days"] == 7
    assert "reports/old_report_r885.md" in {item["path"] for item in report2["items"]}
    assert old.exists() and fresh.exists()


def test_cleanup_wrapper_cli_is_dry_run_by_default_and_json(tmp_path, capsys):
    root = tmp_path / "proj"
    old, fresh, old_log = _make_cleanup_fixture(root)
    prefs_path = tmp_path / "prefs.json"
    prefs_mod.save({**prefs_mod.DEFAULTS, "retention_days": 2}, prefs_path)

    rc = cleanup_wrapper.main(["--root", str(root), "--prefs", str(prefs_path), "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["apply"] is False and data["days"] == 2
    assert data["retention_source"]["retention_days"] == 2
    assert old.exists() and fresh.exists() and old_log.exists()

    rc = cleanup_wrapper.main(["--root", str(root), "--prefs", str(prefs_path), "--json", "--apply"])
    assert rc == 0
    data2 = json.loads(capsys.readouterr().out)
    assert data2["apply"] is True and data2["deleted_items"] >= 1
    assert not old.exists() and fresh.exists() and old_log.exists()


def test_cleanup_wrapper_cli_errors_and_text_mode(tmp_path, capsys):
    assert cleanup_wrapper.main(["--root", str(tmp_path / "missing"), "--json"]) == 2
    assert "目录不存在" in capsys.readouterr().err
    assert cleanup_wrapper.main(["--root", str(tmp_path), "--prefs", str(tmp_path / "missing.json")]) == 2
    assert "偏好文件不存在" in capsys.readouterr().err

    root = tmp_path / "proj"
    old, fresh, _ = _make_cleanup_fixture(root)
    prefs_path = tmp_path / "prefs.json"
    prefs_mod.save({**prefs_mod.DEFAULTS, "retention_days": 1}, prefs_path)
    rc = cleanup_wrapper.main(["--root", str(root), "--prefs", str(prefs_path)])
    out = capsys.readouterr().out
    assert rc == 0 and "dry-run" in out and "retention_days=1" in out
    assert old.exists()

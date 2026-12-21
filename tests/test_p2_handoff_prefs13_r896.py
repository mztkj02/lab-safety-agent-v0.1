# -*- coding: utf-8 -*-
"""PREFS-13 handoff 回归：mainpath_wiring 必须调用 preferences_r885 的纯函数。

修前红：
- judge_and_annotate / AlertDebouncer 不调用 preferences.apply_human_review_gate /
  effective_debounce_frames（monkeypatch spy 收不到调用）；
- frames=11 等超出 prefs 校验范围时 mainpath 仍返回 11，prefs 合法值应为 2（两套口径漂移）。
修后：
- 同一输入下 mainpath 输出的 decision / human_review_gate / required_frames 与 prefs 函数一致；
- 生产路径确实经过 prefs 函数（spy 命中）。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import mainpath_wiring_r884 as mw  # noqa: E402
import preferences_r885 as pref  # noqa: E402

UNCERTAIN = {
    "risk_type": "flammable_near_heat", "severity": "uncertain", "status": "uncertain",
    "auto_decision_allowed": True, "needs_human_review": False, "confidence": 0.4,
    "evidence": "paper near hot plate",
}
AUTO_FINDING = {
    "risk_type": "reagent_management", "severity": "high", "status": "confirmed",
    "auto_decision_allowed": True, "needs_human_review": False, "confidence": 0.9,
    "evidence": "unlabeled bottle", "rule_id": "R-REAGENT-01",
    "rule_facts": {"vessel_type": "reagent_bottle", "label_state": "missing",
                   "storage_context": True},
}


# ---------------------------------------------------------------------------
# human_review gate 契约：mainpath 与 prefs 同一输入 → 同 decision / gate
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("enabled", [True, False])
def test_judge_gate_contract_matches_preferences(enabled):
    expected = pref.apply_human_review_gate(
        {"frame_decision": "human_review_required", "decision": "human_review_required",
         "reasons": [], "human_review_required": True},
        {"human_review_enabled": enabled},
    )
    res = mw.judge_and_annotate([copy.deepcopy(UNCERTAIN)], mode="api",
                                human_review_enabled=enabled)
    assert res["decision"] == expected["frame_decision"]
    assert res["human_review_gate"] == expected["human_review_gate"]
    f = res["findings"][0]
    if enabled:
        assert f["frame_decision"] == "human_review_required" and f.get("record_only") is None
    else:
        assert f["frame_decision"] == "record_only" and f["record_only"] is True
        assert f["decision_reasons"][-1] == "human_review_disabled:record_only"
        assert "frame_route:record_only" in res["decision_reasons"]


@pytest.mark.parametrize("enabled", [True, False])
def test_judge_mock_gate_contract_matches_preferences(enabled):
    expected = pref.apply_human_review_gate(
        {"frame_decision": "human_review_required", "decision": "human_review_required",
         "reasons": ["mock_simulated_output_not_confirmable"], "human_review_required": True},
        {"human_review_enabled": enabled},
    )
    res = mw.judge_and_annotate([copy.deepcopy(UNCERTAIN)], mode="mock",
                                human_review_enabled=enabled)
    assert res["decision"] == expected["frame_decision"]
    assert res["human_review_gate"] == expected["human_review_gate"]
    assert res["findings"][0]["frame_decision"] == expected["frame_decision"]


def test_judge_really_calls_preferences_gate(monkeypatch):
    calls = []
    real = pref.apply_human_review_gate

    def spy(decision, prefs=None):
        calls.append((copy.deepcopy(decision), copy.deepcopy(prefs)))
        return real(decision, prefs)

    monkeypatch.setattr(pref, "apply_human_review_gate", spy)
    res = mw.judge_and_annotate([copy.deepcopy(UNCERTAIN)], mode="api", human_review_enabled=False)
    assert res["decision"] == "record_only"
    assert calls, "judge_and_annotate 必须调用 preferences.apply_human_review_gate，而不是自写一份"
    assert calls[0][1] == {"human_review_enabled": False}

    # 未关人审（enabled=True, HUMAN）也要走同一函数
    res2 = mw.judge_and_annotate([copy.deepcopy(UNCERTAIN)], mode="api", human_review_enabled=True)
    assert len(calls) >= 2 and res2["human_review_gate"]["applied"] is False


def test_judge_auto_decision_is_not_gated_by_prefs(monkeypatch):
    """auto_candidate 不能被 human_review gate 改写（prefs 的 not_human_review_required_unchanged）。"""
    calls = []
    real = pref.apply_human_review_gate

    def spy(decision, prefs=None):
        calls.append(decision)
        return real(decision, prefs)

    monkeypatch.setattr(pref, "apply_human_review_gate", spy)
    res = mw.judge_and_annotate([copy.deepcopy(AUTO_FINDING)], mode="api", human_review_enabled=False)
    assert res["decision"] == mw.AUTO
    assert res["findings"][0]["frame_decision"] == mw.AUTO
    assert not calls, "自动候选帧不应进入 human_review gate"


# ---------------------------------------------------------------------------
# required frames 契约：AlertDebouncer.observe 与 prefs.effective_debounce_frames 一致
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("frames", [1, 2, 3, 5, 10, 11])
@pytest.mark.parametrize("immediate", [False, True])
@pytest.mark.parametrize("high_risk", [False, True])
def test_observe_required_frames_matches_preferences(tmp_path, frames, immediate, high_risk):
    base = max(1, int(frames))
    expected = pref.effective_debounce_frames(
        {"alert_debounce_frames": base, "high_risk_immediate": immediate},
        high_risk=high_risk,
    )
    d = mw.AlertDebouncer(tmp_path / "alerts", debounce_frames=frames)
    r = d.observe(
        camera_id="contract-cam", report_id=f"r-{frames}-{immediate}-{high_risk}",
        decision=mw.AUTO, risk_types=["reagent_management"], high_risk=high_risk,
        debounce_frames=frames, high_risk_immediate=immediate,
        content_hash=f"h-{frames}-{immediate}-{high_risk}",
    )
    assert r["required_frames"] == expected


def test_observe_really_calls_preferences_effective_debounce_frames(tmp_path, monkeypatch):
    calls = []
    real = pref.effective_debounce_frames

    def spy(prefs=None, *, high_risk=False):
        calls.append((copy.deepcopy(prefs), high_risk))
        return real(prefs, high_risk=high_risk)

    monkeypatch.setattr(pref, "effective_debounce_frames", spy)
    d = mw.AlertDebouncer(tmp_path / "alerts", debounce_frames=3)
    r = d.observe(
        camera_id="contract-cam", report_id="r-spy", decision=mw.AUTO,
        risk_types=["reagent_management"], high_risk=True, debounce_frames=3,
        high_risk_immediate=True, content_hash="h-spy",
    )
    assert calls, "AlertDebouncer.observe 必须调用 preferences.effective_debounce_frames"
    assert calls[0][1] is True
    assert r["required_frames"] == 1
    assert r["alert_triggered"] is True

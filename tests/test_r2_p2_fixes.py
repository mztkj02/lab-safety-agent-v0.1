"""R2 P2 回归：judge label/abstain 判定、orchestrator 防抖、CLAIM 未解析、SM local_only/env 引用。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import claim_disagreement as cd  # noqa: E402
import mainpath_orchestrator_r788 as orch_mod  # noqa: E402
import mainpath_wiring_r884 as mw  # noqa: E402
import model_gateway as gw  # noqa: E402
import model_profiles_r888 as mp  # noqa: E402
import risk_judge_mainpath as rj  # noqa: E402
from mainpath_orchestrator_r788 import AUTO, MainpathOrchestrator  # noqa: E402


# --------------------------------------------------------------------------- MP-03/04/05
def test_r2_mp_03_unknown_label_state_is_not_suppressed():
    base = {"risk_type": "reagent_management", "prediction_status": "yes",
            "auto_decision_allowed": True, "vessel_type": "reagent_bottle",
            "storage_context": True}
    out = rj.judge_risks({**base, "label_state": "detached"})
    assert out["claim_outcomes"][0]["decision"] == "auto_candidate"
    for state in ("back_facing", "unknown", "unclear"):
        o = rj.judge_risks({**base, "label_state": state})
        assert o["claim_outcomes"][0]["decision"] == "human_review", state


def test_r2_mp_04_per_type_abstain_is_not_auto():
    out = rj.judge_risks({
        "risk_type": "reagent_management", "prediction_status": "yes",
        "auto_decision_allowed": True,
        "per_type_status": {"reagent_management": "abstain"},
        "vessel_type": "reagent_bottle", "label_state": "missing", "storage_context": True,
    })
    assert out["claim_outcomes"][0]["decision"] == "abstain"
    assert out["decision"] != "auto_candidate"


def test_r2_mp_05_forced_abstain_mixed_with_auto_requires_human():
    auto = {"risk_type": "spill_or_obstruction", "prediction_status": "yes",
            "auto_decision_allowed": True, "confidence": 0.9,
            "evidence": "visible liquid spill"}
    out = rj.judge_risks({"predictions": [auto, {
        "prediction_status": "abstain", "auto_decision_allowed": False,
    }]})
    assert out["decision"] == "human_review"


# --------------------------------------------------------------------------- MP-06
def test_r2_mp_06_alert_state_write_error_does_not_crash_wire(monkeypatch):
    payload = {
        "report_id": "rid-mp06", "mode": "api",
        "findings": [{
            "risk_type": "spill_or_obstruction", "status": "confirmed", "severity": "high",
            "confidence": 0.9, "evidence": "台面可见有边界的液体滩", "location": "实验台",
            "auto_decision_allowed": True, "needs_human_review": False,
            "rule_id": "RR-SPILL-LIQUID-001",
            "rule_facts": {"liquid_visible": True, "bounded": True, "reflection_only": False},
        }],
    }

    def boom(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(mw.AlertDebouncer, "observe", boom)
    res = mw.wire_analysis(payload, has_api_key=True, camera_id="cam-mp06",
                           alerts_dir=str(Path.cwd() / "unused-alert-dir"))
    assert res["decision"] == AUTO
    assert res["alert"].get("error", "").startswith("OSError")


# --------------------------------------------------------------------------- ORCH-01/02/03
def _auto(risk="ppe_missing"):
    return {"risk_type": risk, "source": "detector", "status": "yes", "confidence": 0.95,
            "auto_decision_allowed": True, "evidence": {"bbox": [1, 2, 3, 4]}}


def _frame(ts, *, fid=None, track="t1", camera="cam1", reused=None):
    f = {"timestamp_s": ts, "frame_id": fid or f"f{ts:g}", "camera_id": camera,
         "track_id": track, "candidates": [_auto()]}
    if reused is not None:
        f["evidence_reused"] = reused
    return f


def test_r2_orch_01_string_false_evidence_reused_still_counts():
    orch = MainpathOrchestrator(debounce_frames=2)
    out = orch.process_frames([_frame(0, reused="false"), _frame(1, reused="false")])
    assert [o["debounce"]["evidence_reused"] for o in out] == [False, False]
    assert out[1]["debounce"]["consecutive_auto_frames"] == 2
    assert out[1]["alert_triggered_this_frame"] is True


def test_r2_orch_02_replayed_same_frame_is_not_a_new_streak_frame():
    orch = MainpathOrchestrator(debounce_frames=2)
    f = _frame(0, fid="same-frame")
    o1 = orch.process_frame(f)
    o2 = orch.process_frame(f)
    assert o1["debounce"]["consecutive_auto_frames"] == 1
    assert o2["debounce"]["consecutive_auto_frames"] == 1
    assert o2["alert_triggered_this_frame"] is False


def test_r2_orch_03_camera_track_key_collision_does_not_share_streak():
    orch = MainpathOrchestrator(debounce_frames=2)
    orch.process_frame(_frame(0, track="c", camera="a::b"))
    orch.process_frame(_frame(1, track="b::c", camera="a"))
    assert len(orch._tracks) == 2
    assert all(v["streak"] == 1 for v in orch._tracks.values())


# --------------------------------------------------------------------------- CLAIM-01
def test_r2_claim_01_duplicate_slot_requires_human_review():
    a = [{"slot": "x", "value": 1}, {"slot": "x", "value": 1}]
    b = [{"slot": "x", "value": 1}]
    out = cd.compare_claims(a, b)
    assert out["summary"]["unparsed_count"] >= 1
    assert out["needs_human_review"] is True


# --------------------------------------------------------------------------- SM-01/11
def test_r2_sm_01_remote_local_endpoint_excluded_from_local_only():
    reg = {"models": [{"id": "remote_ep", "kind": "local_endpoint",
                       "baseURL": "https://api.example.com/v1",
                       "capabilities": ["vision", "risk", "bbox"], "enabled": True,
                       "last_health": {"status": "ok"}, "cost_tier": "free_local"}]}
    r = gw.route("risk", policy="local_only", registry=reg)
    assert [c["id"] for c in r["candidates"]] == []
    assert [x["id"] for x in r.get("local_fusion_sources", [])] == []
    with pytest.raises(ValueError):
        gw.add_user_model("remote_ep2", kind="local_endpoint",
                          base_url="https://api.example.com/v1",
                          registry={"models": []}, save=False)


def test_r2_sm_11_enabled_string_false_is_false():
    entry = gw.add_user_model("local_ep_str", kind="local_endpoint",
                              base_url="http://127.0.0.1:11434", registry={"models": []},
                              save=False, enabled="false")
    assert entry.get("enabled") is False


# --------------------------------------------------------------------------- SM-02
def test_r2_sm_02_env_reference_stays_a_reference_after_save(tmp_path):
    path = tmp_path / "llm_profiles.json"
    mp.add_profile("envref", "openai", "https://api.openai.com/v1", "m",
                   api_key="env:v1:R2_TEST_ENV_NAME", path=path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["profiles"][0]["api_key"] == "env:v1:R2_TEST_ENV_NAME"
    # 再保存一次（新增第二条档案触发整表写盘），引用仍不能被 DPAPI 密文替换
    mp.add_profile("other", "openai", "https://api.openai.com/v1", "m",
                   api_key="", path=path)
    raw2 = json.loads(path.read_text(encoding="utf-8"))
    vals = [p["api_key"] for p in raw2["profiles"]]
    assert "env:v1:R2_TEST_ENV_NAME" in vals

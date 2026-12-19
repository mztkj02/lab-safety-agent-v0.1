"""Tests for temporal active-heat / 15s residual-heat state machine (user 3B)."""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from heat_activity_state import HeatActivityState, process_sequence  # noqa: E402
from risk_policy_profile import load_policy, set_param  # noqa: E402
from risk_policy_gate import evaluate_candidate  # noqa: E402

POLICY = load_policy()


def run(obs, policy=None, window_s=None):
    return process_sequence(obs, policy=policy, window_s=window_s)


def test_visible_heat_true_is_active():
    r = run([{"timestamp_s": 0.0, "heat_observed": True, "frame_id": 1}])[-1]
    assert r["active_state"] == "active"
    assert r["residual_heat"] is False
    assert r["age_since_last_heat_s"] == 0.0
    assert "visible_active_heat" in r["reason"]


def test_explicit_negative_before_any_heat_is_inactive():
    r = run([{"timestamp_s": 0.0, "heat_observed": False}])[-1]
    assert r["active_state"] == "inactive"
    assert r["residual_heat"] is False


def test_missing_signal_is_unclear_fail_closed():
    r = run([{"timestamp_s": 0.0}])[-1]
    assert r["active_state"] == "unclear"
    assert r["confirmed_findings"] == 0


def test_extinguished_10s_ago_is_residual_active():
    states = run([{"timestamp_s": 0.0, "heat_observed": True},
                  {"timestamp_s": 10.0, "heat_observed": False}])
    r = states[-1]
    assert r["active_state"] == "active"
    assert r["residual_heat"] is True
    assert r["age_since_last_heat_s"] == 10.0
    assert "residual_heat_within_15s" in r["reason"]


def test_residual_window_boundary_15s_is_active():
    r = run([{"timestamp_s": 0.0, "heat_observed": True},
             {"timestamp_s": 15.0, "heat_observed": False}])[-1]
    assert r["active_state"] == "active"
    assert r["residual_heat"] is True
    assert r["age_since_last_heat_s"] == 15.0


def test_residual_window_15_1s_is_inactive():
    r = run([{"timestamp_s": 0.0, "heat_observed": True},
             {"timestamp_s": 15.1, "heat_observed": False}])[-1]
    assert r["active_state"] == "inactive"
    assert r["residual_heat"] is False
    assert "expired" in r["reason"]


def test_reactivation_resets_timer():
    states = run([
        {"timestamp_s": 0.0, "heat_observed": True},
        {"timestamp_s": 5.0, "heat_observed": False},   # residual age5 active
        {"timestamp_s": 12.0, "heat_observed": True},   # new active indication resets last seen
        {"timestamp_s": 20.0, "heat_observed": False},  # residual age8 active
        {"timestamp_s": 40.0, "heat_observed": False},  # age28 > 15 inactive
    ])
    assert states[1]["active_state"] == "active" and states[1]["age_since_last_heat_s"] == 5.0
    assert states[3]["active_state"] == "active" and states[3]["age_since_last_heat_s"] == 8.0
    assert states[4]["active_state"] == "inactive"


def test_unknown_signal_after_heat_is_unclear_not_cleared():
    states = run([{"timestamp_s": 0.0, "heat_observed": True},
                  {"timestamp_s": 5.0, "heat_observed": None}])
    r = states[-1]
    assert r["active_state"] == "unclear"
    assert r["age_since_last_heat_s"] == 5.0


def test_missing_timestamp_is_unclear():
    r = run([{"heat_observed": True, "frame_id": 1}])[-1]
    assert r["active_state"] == "unclear"
    assert r["error"] == "missing_timestamp"


def test_malformed_observation_is_unclear():
    assert run([None])[-1]["active_state"] == "unclear"
    assert run([42])[-1]["active_state"] == "unclear"
    r = run([{"timestamp_s": "not-a-number", "heat_observed": True}])[-1]
    assert r["active_state"] == "unclear"
    r2 = run([{"timestamp_s": 0.0, "heat_observed": "yes"}])[-1]
    assert r2["active_state"] == "unclear"


def test_timestamp_regression_fail_closed_without_corrupting_state():
    sm = HeatActivityState(POLICY)
    a = sm.update({"timestamp_s": 10.0, "heat_observed": True})
    assert a["active_state"] == "active"
    b = sm.update({"timestamp_s": 5.0, "heat_observed": False})
    assert b["active_state"] == "unclear" and b["error"] == "timestamp_regression"
    c = sm.update({"timestamp_s": 20.0, "heat_observed": False})
    assert c["active_state"] == "active" and c["age_since_last_heat_s"] == 10.0


def test_ts_ms_supported():
    states = run([{"ts_ms": 0, "heat_observed": True},
                  {"ts_ms": 10000, "heat_observed": False},
                  {"ts_ms": 16000, "heat_observed": False}])
    assert states[1]["active_state"] == "active" and states[1]["age_since_last_heat_s"] == 10.0
    assert states[2]["active_state"] == "inactive"


def test_policy_window_override_15_to_30_changes_state_and_policy_not_mutated():
    obs = [{"timestamp_s": 0.0, "heat_observed": True}, {"timestamp_s": 20.0, "heat_observed": False}]
    default = run(obs, policy=POLICY)[-1]
    p2 = set_param(POLICY, "flammable_near_heat", "residual_heat_active_window_s", 30)
    over30 = run(obs, policy=p2)[-1]
    assert default["active_state"] == "inactive"
    assert over30["active_state"] == "active" and over30["residual_heat"] is True
    assert over30["window_s"] == 30.0 and over30["window_source"] == "policy"
    assert POLICY["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 15


def test_explicit_window_arg_overrides_policy_and_validates_range():
    r = run([{"timestamp_s": 0.0, "heat_observed": True}, {"timestamp_s": 20.0, "heat_observed": False}], window_s=25)
    assert r[-1]["active_state"] == "active" and r[-1]["window_s"] == 25.0
    try:
        HeatActivityState(POLICY, window_s=500)
        raise AssertionError("window range must be validated")
    except ValueError:
        pass


def test_to_gate_fields_for_active_residual_inactive_unclear():
    sm = HeatActivityState(POLICY)
    sm.update({"timestamp_s": 0.0, "heat_observed": True})
    f_active = sm.to_gate_fields()
    assert f_active["heat_active"] is True and f_active["residual_heat"] is False
    sm.update({"timestamp_s": 10.0, "heat_observed": False})
    f_res = sm.to_gate_fields()
    assert f_res["heat_active"] is False and f_res["residual_heat"] is True and f_res["last_heat_off_age_s"] == 10.0
    sm.update({"timestamp_s": 30.0, "heat_observed": False})
    f_inact = sm.to_gate_fields()
    assert f_inact["heat_active"] is False and f_inact["residual_heat"] is False
    sm2 = HeatActivityState(POLICY)
    sm2.update({"timestamp_s": 0.0})
    f_un = sm2.to_gate_fields()
    assert f_un["heat_active"] is None and f_un["residual_heat"] is None


def test_integration_with_policy_gate_active_residual_risk_expired_suppressed_unclear_human():
    base = {"risk_type": "flammable_near_heat", "distinct_flammable": True,
            "same_bench": True, "distance_cm": 20.0, "no_barrier": True}
    sm = HeatActivityState(POLICY)
    sm.update({"timestamp_s": 0.0, "heat_observed": True})
    r1 = evaluate_candidate(POLICY, {**base, **sm.to_gate_fields()})
    assert r1["decision"] == "risk_candidate"
    sm.update({"timestamp_s": 10.0, "heat_observed": False})
    r2 = evaluate_candidate(POLICY, {**base, **sm.to_gate_fields()})
    assert r2["decision"] == "risk_candidate" and any("residual_heat_within_15s" in x for x in r2["reasons"])
    sm.update({"timestamp_s": 26.0, "heat_observed": False})
    r3 = evaluate_candidate(POLICY, {**base, **sm.to_gate_fields()})
    assert r3["decision"] == "suppressed"
    sm2 = HeatActivityState(POLICY)
    sm2.update({"timestamp_s": 0.0, "heat_observed": None})
    r4 = evaluate_candidate(POLICY, {**base, **sm2.to_gate_fields()})
    assert r4["decision"] == "human_review"


def test_inputs_not_mutated_and_deterministic():
    obs = [{"timestamp_s": 0.0, "heat_observed": True, "evidence": "flame"},
           {"timestamp_s": 9.0, "heat_observed": False, "evidence": "off"}]
    before = copy.deepcopy(obs)
    pol_before = copy.deepcopy(POLICY)
    a = run(obs, policy=POLICY)
    b = run(obs, policy=POLICY)
    assert obs == before
    assert POLICY == pol_before
    assert a == b
    assert all(x["confirmed_findings"] == 0 and x["shadow_only"] is True for x in a)

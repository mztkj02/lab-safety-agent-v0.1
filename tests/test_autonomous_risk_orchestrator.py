"""Synthetic tests for the SHADOW end-to-end risk orchestrator v2 (r750 / task-110).

No real images/videos, no API calls, no default pipeline / blind / old-data changes.
Records below are hand-written structured candidate frames; they prove wiring and
fail-closed semantics only, NOT real-video detection accuracy or acceptance.
"""
from __future__ import annotations

import ast
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import autonomous_risk_orchestrator as oro  # noqa: E402
from autonomous_risk_orchestrator import (  # noqa: E402
    ALERT_AFTER_DEBOUNCE,
    ALERT_STATUS_PENDING,
    FRAME_DECISIONS,
    FRAME_HUMAN,
    FRAME_NO_CANDIDATE,
    FRAME_RISK,
    FRAME_SUPPRESSED,
    GENESIS_HASH,
    EvidenceLedger,
    ShadowRiskOrchestrator,
    canonical_json,
    compute_record_hash,
    orchestrate,
    sha256_hex,
    verify_ledger,
)
from risk_policy_profile import effective_policy_hash, load_policy, set_param  # noqa: E402

RISK = "risk_candidate"
HUMAN = "human_review"
SUPPRESSED = "suppressed"
NONE = "no_candidate"
FLAM = "flammable_near_heat"


# --------------------------------------------------------------------------- #
# synthetic frame builders
# --------------------------------------------------------------------------- #
def frame(ts, candidates=None, *, fid=None, track="t1", cam="cam-a", heat=None, use_ms=False):
    rec = {
        "frame_id": fid if fid is not None else f"f-{ts:g}",
        "track_id": track,
        "camera_id": cam,
    }
    if use_ms:
        rec["ts_ms"] = int(round(ts * 1000))
    else:
        rec["timestamp_s"] = ts
    if candidates is not None:
        rec["candidates"] = candidates
    if heat is not None:
        rec["heat_observation"] = heat
    return rec


def flammable(**over):
    c = {
        "risk_type": FLAM,
        "distinct_flammable": True,
        "same_bench": True,
        "no_barrier": True,
        "distance_cm": 20.0,
        "evidence": {
            "source": "synthetic_heat_proximity",
            "note": "identifiable flammable bottle ~20cm from heat source on same bench",
            "bbox": [10, 20, 30, 40],
        },
    }
    c.update(over)
    return c


def ppe_risk():
    return {
        "risk_type": "ppe_missing",
        "hands_on_at_bench": True,
        "present_ppe": ["lab_coat", "goggles"],
        "evidence": {"source": "synthetic_ppe", "missing": ["gloves"], "bbox": [1, 2, 3, 4]},
    }


def ppe_suppressed():
    return {
        "risk_type": "ppe_missing",
        "hands_on_at_bench": True,
        "present_ppe": ["lab_coat", "goggles", "gloves"],
        "evidence": {"source": "synthetic_ppe", "all_required_present": True},
    }


def run(records, **kwargs):
    orch = ShadowRiskOrchestrator(**kwargs)
    return orch, [orch.process_frame(r) for r in records]


# --------------------------------------------------------------------------- #
# 1. basics: no candidate / PPE risk / flags
# --------------------------------------------------------------------------- #
def test_no_candidate_frame_is_no_candidate_and_shadow_only():
    orch, out = run([frame(0.0, []), frame(1.0), frame(2.0, [], heat={"heat_observed": False})])
    assert [r["frame_decision"] for r in out] == [NONE, NONE, NONE]
    assert all(r["decision"] == NONE for r in out)
    for r in out:
        assert r["n_candidates"] == 0 and r["candidate_results"] == []
        assert r["confirmed_findings"] == 0
        assert r["auto_confirm_allowed"] is False and r["auto_confirm"] is False
        assert r["shadow_only"] is True and r["confirmed"] is False
        assert r["alert_candidate_after_debounce"] is False
        assert r["human_review_enqueued"] is False
    assert orch.human_review_queue == []
    assert len(orch.ledger) == 3
    v = orch.verify_ledger()
    assert v["ok"] is True and v["n_records"] == 3
    assert [r["ledger_index"] for r in out] == [0, 1, 2]


def test_ppe_risk_candidate_debounce_alerts_after_two_consecutive_frames():
    records = [frame(float(i), [ppe_risk()], fid=f"f-{i}") for i in range(3)]
    orch, out = run(records)
    assert [r["frame_decision"] for r in out] == [RISK, RISK, RISK]
    assert [r["alert_candidate_after_debounce"] for r in out] == [False, True, True]
    assert [r["alert_triggered_this_frame"] for r in out] == [False, True, False]
    assert [r["debounce"]["consecutive_risk_frames"] for r in out] == [1, 2, 3]
    assert [r["debounce"]["debounce_state"] for r in out] == [
        "accumulating",
        ALERT_AFTER_DEBOUNCE,
        ALERT_AFTER_DEBOUNCE,
    ]
    assert out[0]["alert_status"] is None
    assert out[1]["alert_status"] == ALERT_STATUS_PENDING
    assert out[2]["alert_status"] == ALERT_STATUS_PENDING

    c0 = out[0]["candidate_results"][0]
    assert c0["risk_type"] == "ppe_missing" and c0["decision"] == RISK
    assert "gloves" in " ".join(c0["reasons"])
    assert c0["input_evidence_summary"] == ppe_risk()["evidence"]
    assert c0["input_evidence_sha256"] == sha256_hex(canonical_json(ppe_risk()["evidence"]))
    assert c0["policy_hash"] == orch.policy_hash
    for r in out:
        assert r["confirmed_findings"] == 0
        assert r["auto_confirm"] is False and r["auto_confirm_allowed"] is False
        assert r["confirmed"] is False and r["shadow_only"] is True
    # debounce alert is only a pending alert candidate: no human queue entry, no confirmation
    assert orch.human_review_queue == []
    assert orch.verify_ledger()["ok"] is True


# --------------------------------------------------------------------------- #
# 2. heat state wiring: visible active / residual / expiry / reactivation
# --------------------------------------------------------------------------- #
def test_heat_visible_active_with_distinct_flammable_is_risk():
    orch, out = run([frame(0.0, [flammable()], heat={"heat_observed": True}, fid="on")])
    r = out[0]
    assert r["frame_decision"] == RISK and r["alert_candidate_after_debounce"] is False
    c = r["candidate_results"][0]
    assert c["decision"] == RISK and c["heat"]["source"] == "state_merged"
    assert c["heat"]["applicable"] is True and c["heat"]["state_active"] is True
    assert c["heat"]["gate_heat_fields"]["heat_active"] is True
    assert "heat_active_true" in c["reasons"]
    assert r["heat_state"]["active_state"] == "active"
    assert r["heat_state"]["residual_heat"] is False


@pytest.mark.parametrize("off_age, expected", [(10.0, RISK), (15.0, RISK), (15.1, SUPPRESSED)])
def test_heat_off_residual_within_15s_is_risk_and_beyond_is_suppressed(off_age, expected):
    orch = ShadowRiskOrchestrator()
    r0 = orch.process_frame(frame(0.0, [flammable()], heat={"heat_observed": True}, fid="on"))
    assert r0["frame_decision"] == RISK
    r1 = orch.process_frame(
        frame(off_age, [flammable()], heat={"heat_observed": False}, fid="off", track="t1")
    )
    assert r1["frame_decision"] == expected
    c = r1["candidate_results"][0]
    assert c["decision"] == expected
    assert c["heat"]["source"] == "state_merged"
    assert c["heat"]["gate_heat_fields"]["residual_heat"] is (off_age <= 15.0)
    assert c["heat"]["gate_heat_fields"]["last_heat_off_age_s"] == pytest.approx(off_age)
    if expected == RISK:
        assert any("residual_heat_within_15s" in x for x in c["reasons"])
        assert r1["heat_state"]["active_state"] == "active"
        assert r1["heat_state"]["residual_heat"] is True
    else:
        assert r1["heat_state"]["active_state"] == "inactive"
        assert c["heat"]["gate_heat_fields"]["heat_active"] is False
        assert r1["alert_candidate_after_debounce"] is False


def test_projection_without_observation_expires_residual_and_fails_closed_when_stale_visible():
    orch = ShadowRiskOrchestrator()
    orch.process_frame(frame(0.0, [], heat={"heat_observed": True}, fid="on"))
    off = orch.process_frame(frame(10.0, [flammable()], heat={"heat_observed": False}, fid="off"))
    assert off["frame_decision"] == RISK
    # candidate frames below omit heat_observation: state is projected to frame ts
    r12 = orch.process_frame(frame(12.0, [flammable()], fid="cand-12"))
    assert r12["frame_decision"] == RISK
    c12 = r12["candidate_results"][0]
    assert c12["heat"]["gate_heat_fields"]["residual_heat"] is True
    assert c12["heat"]["gate_heat_fields"]["last_heat_off_age_s"] == pytest.approx(12.0)
    assert r12["heat_state"]["timestamp_s"] == 10.0  # state not advanced without observation
    r20 = orch.process_frame(frame(20.0, [flammable()], fid="cand-20"))
    assert r20["frame_decision"] == SUPPRESSED
    c20 = r20["candidate_results"][0]
    assert c20["heat"]["gate_heat_fields"]["residual_heat"] is False
    assert c20["heat"]["gate_heat_fields"]["last_heat_off_age_s"] == pytest.approx(20.0)
    assert "projected_residual_heat_expired_after_15s" in c20["heat"]["projected_heat_fields"]["evidence"]

    # visible active at t=30 on track t2; no newer observation -> at t=50 (>15s) stale/unclear -> human
    orch.process_frame(frame(30.0, [], heat={"heat_observed": True}, track="t2", fid="t2-on"))
    stale = orch.process_frame(frame(50.0, [flammable()], track="t2", fid="t2-stale"))
    assert stale["frame_decision"] == HUMAN
    cs = stale["candidate_results"][0]
    assert cs["heat"]["gate_heat_fields"]["heat_active"] is None
    assert cs["heat"]["gate_heat_fields"]["residual_heat"] is None
    assert "stale_visible_heat_beyond_window_without_observation" in cs["heat"]["projected_heat_fields"]["evidence"]
    assert any("heat_activity_unknown" in x for x in cs["reasons"])

    # same visible-active state within window is projected as residual-active
    orch2 = ShadowRiskOrchestrator()
    orch2.process_frame(frame(30.0, [], heat={"heat_observed": True}, fid="on30"))
    r35 = orch2.process_frame(frame(35.0, [flammable()], fid="cand35"))
    assert r35["frame_decision"] == RISK
    c35 = r35["candidate_results"][0]
    assert c35["heat"]["gate_heat_fields"]["residual_heat"] is True
    assert c35["heat"]["gate_heat_fields"]["last_heat_off_age_s"] == pytest.approx(5.0)
    assert "projected_residual_heat_within_15s" in c35["heat"]["projected_heat_fields"]["evidence"]


def test_unknown_heat_routes_to_human_review_and_queues():
    orch, out = run(
        [
            frame(0.0, [flammable()], fid="f-nostate"),
            frame(1.0, [flammable()], heat={"heat_observed": None}, fid="f-unknown-obs"),
            frame(
                2.0,
                [flammable(heat_active=True, residual_heat=False)],
                heat={"heat_observed": None},
                fid="f-conflict-unclear",
            ),
            frame(3.0, [flammable()], heat={"heat_observed": False}, fid="f-after-off"),
        ]
    )
    assert [r["frame_decision"] for r in out] == [HUMAN, HUMAN, HUMAN, SUPPRESSED]

    c0 = out[0]["candidate_results"][0]
    assert c0["decision"] == HUMAN and c0["gate_decision"] == HUMAN
    assert c0["heat"]["source"] == "state_unavailable"
    assert any("heat_activity_unknown" in x for x in c0["reasons"])
    assert out[0]["heat_state"] is None

    assert out[1]["heat_state"]["active_state"] == "unclear"
    assert out[1]["candidate_results"][0]["decision"] == HUMAN
    assert "heat_signal_unknown_or_malformed" in out[1]["heat_state"]["reason"]

    # candidate asserts its own heat status while tracked state is unclear -> conflict -> human
    c2 = out[2]["candidate_results"][0]
    assert c2["decision"] == HUMAN and c2["gate_decision"] == RISK
    assert c2["heat_conflict"] is True
    assert any("heat_state_candidate_conflict:state=unclear,candidate_explicit_heat" in x for x in c2["reasons"])
    assert any("heat_conflict_conservative_human_review" in x for x in c2["reasons"])

    # explicit off with no heat ever seen -> inactive -> suppressed
    c3 = out[3]["candidate_results"][0]
    assert c3["decision"] == SUPPRESSED and out[3]["heat_state"]["active_state"] == "inactive"
    assert out[3]["heat_state"]["reason"] == "no_heat_observed_yet"
    assert any("no_active_heat" in x for x in c3["reasons"])

    q = orch.human_review_queue
    assert [e["frame_id"] for e in q] == ["f-nostate", "f-unknown-obs", "f-conflict-unclear"]
    assert all(e["status"] == "pending_human_review" for e in q)


def test_heat_reactivation_resets_residual_window():
    orch = ShadowRiskOrchestrator()
    seq = [
        (0.0, {"heat_observed": True}),
        (10.0, {"heat_observed": False}),
        (30.0, {"heat_observed": False}),
        (31.0, {"heat_observed": True}),
        (36.0, {"heat_observed": False}),
    ]
    out = [orch.process_frame(frame(ts, [flammable()], heat=obs, fid=f"f{ts:g}")) for ts, obs in seq]
    assert [r["frame_decision"] for r in out] == [RISK, RISK, SUPPRESSED, RISK, RISK]
    assert out[2]["heat_state"]["active_state"] == "inactive"
    assert out[3]["heat_state"]["active_state"] == "active"
    assert out[3]["heat_state"]["last_heat_seen_ts"] == 31.0
    assert out[4]["heat_state"]["residual_heat"] is True
    assert out[4]["heat_state"]["age_since_last_heat_s"] == pytest.approx(5.0)
    assert out[4]["candidate_results"][0]["decision"] == RISK
    assert [r["alert_candidate_after_debounce"] for r in out] == [False, True, False, False, True]


# --------------------------------------------------------------------------- #
# 3. frames with multiple candidates / multiple tracks
# --------------------------------------------------------------------------- #
def test_multi_candidate_frame_priority_and_summary():
    orch, out = run(
        [
            frame(0.0, [ppe_risk(), ppe_suppressed()], fid="f-risk-suppressed", track="a"),
            frame(
                1.0,
                [ppe_risk(), {"risk_type": "not_a_known_type", "evidence": {"x": 1}}],
                fid="f-risk-human",
                track="b",
            ),
            frame(2.0, [ppe_suppressed(), ppe_suppressed()], fid="f-all-suppressed", track="c"),
        ]
    )
    a, b, c = out
    assert a["frame_decision"] == RISK and a["n_candidates"] == 2
    assert [x["decision"] for x in a["candidate_results"]] == [RISK, SUPPRESSED]
    assert "candidate_counts:risk_candidate=1,human_review=0,suppressed=1" in a["reasons"]
    assert a["confirmed_findings"] == 0

    assert b["frame_decision"] == HUMAN and b["n_candidates"] == 2
    assert [x["decision"] for x in b["candidate_results"]] == [RISK, HUMAN]
    assert any(
        "unknown_or_missing_risk_type_fail_closed" in x
        for x in b["candidate_results"][1]["reasons"]
    )
    assert "candidate_counts:risk_candidate=1,human_review=1,suppressed=0" in b["reasons"]
    assert b["human_review_enqueued"] is True and len(b["human_review_queue"]) == 1
    assert b["alert_candidate_after_debounce"] is False

    assert c["frame_decision"] == SUPPRESSED
    assert [x["decision"] for x in c["candidate_results"]] == [SUPPRESSED, SUPPRESSED]
    assert "candidate_counts:risk_candidate=0,human_review=0,suppressed=2" in c["reasons"]
    assert c["alert_candidate_after_debounce"] is False
    assert all(r["confirmed_findings"] == 0 for r in out)
    assert orch.verify_ledger()["ok"] is True


def test_multi_track_and_camera_state_is_independent():
    orch = ShadowRiskOrchestrator()
    r0 = orch.process_frame(frame(0.0, [flammable()], heat={"heat_observed": True}, track="ta", cam="cam-a", fid="a0"))
    r1 = orch.process_frame(frame(0.5, [flammable()], track="tb", cam="cam-a", fid="b0"))
    r2 = orch.process_frame(frame(1.0, [flammable()], heat={"heat_observed": True}, track="ta", cam="cam-a", fid="a1"))
    r3 = orch.process_frame(frame(1.5, [ppe_risk()], track="tb", cam="cam-a", fid="b1"))
    r4 = orch.process_frame(frame(2.0, [flammable()], track="ta", cam="cam-b", fid="a1-othercam"))

    assert r0["frame_decision"] == RISK and r0["alert_candidate_after_debounce"] is False
    assert r1["frame_decision"] == HUMAN  # tb has no heat observation/signal at all
    assert r2["frame_decision"] == RISK and r2["alert_candidate_after_debounce"] is True
    assert r3["frame_decision"] == RISK and r3["debounce"]["consecutive_risk_frames"] == 1
    assert r4["frame_decision"] == HUMAN  # same track_id on another camera has its own state

    st = orch.track_states
    assert set(st) == {"cam-a::ta", "cam-a::tb", "cam-b::ta"}
    assert st["cam-a::ta"]["consecutive_risk_frames"] == 2
    assert st["cam-a::ta"]["alert_candidate_after_debounce"] is True
    assert st["cam-a::tb"]["consecutive_risk_frames"] == 1
    assert st["cam-a::tb"]["debounce_state"] == "accumulating"
    assert st["cam-b::ta"]["consecutive_risk_frames"] == 0
    assert st["cam-b::ta"]["debounce_state"] == "human_review"
    assert st["cam-a::ta"]["heat_state"]["last_heat_seen_ts"] == 1.0
    assert st["cam-b::ta"]["heat_state"] is None  # no heat observation ever seen on cam-b track
    assert len(orch.human_review_queue) == 2
    assert orch.verify_ledger()["ok"] is True


# --------------------------------------------------------------------------- #
# 4. debounce state machine
# --------------------------------------------------------------------------- #
def test_debounce_reset_on_risk_disappearance_and_non_risk_interruptions():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    seq = [
        frame(0.0, [ppe_risk()], fid="0"),
        frame(1.0, [ppe_risk()], fid="1"),
        frame(2.0, [], fid="2"),
        frame(3.0, [ppe_risk()], fid="3"),
        frame(4.0, [ppe_suppressed()], fid="4"),
        frame(5.0, [ppe_risk()], fid="5"),
        frame(6.0, [{"risk_type": "not_a_known_type"}], fid="6"),
        frame(7.0, [ppe_risk()], fid="7"),
        frame(8.0, [ppe_risk()], fid="8"),
        frame(9.0, [], fid="9"),
    ]
    out = [orch.process_frame(fr) for fr in seq]
    states = [
        (
            r["debounce"]["consecutive_risk_frames"],
            r["debounce"]["alert_candidate_after_debounce"],
            r["debounce"]["debounce_state"],
        )
        for r in out
    ]
    assert states == [
        (1, False, "accumulating"),
        (2, True, ALERT_AFTER_DEBOUNCE),
        (0, False, "reset"),
        (1, False, "accumulating"),
        (0, False, "reset"),
        (1, False, "accumulating"),
        (0, False, "human_review"),
        (1, False, "accumulating"),
        (2, True, ALERT_AFTER_DEBOUNCE),
        (0, False, "reset"),
    ]
    assert [r["frame_decision"] for r in out] == [
        RISK,
        RISK,
        NONE,
        RISK,
        SUPPRESSED,
        RISK,
        HUMAN,
        RISK,
        RISK,
        NONE,
    ]
    assert [r["alert_candidate_after_debounce"] for r in out] == [
        False,
        True,
        False,
        False,
        False,
        False,
        False,
        False,
        True,
        False,
    ]
    assert out[1]["alert_triggered_this_frame"] is True
    assert out[8]["alert_triggered_this_frame"] is True
    assert out[9]["alert_triggered_this_frame"] is False
    assert all(r["confirmed_findings"] == 0 for r in out)
    assert orch.verify_ledger()["ok"] is True


@pytest.mark.parametrize(
    "n, expected_flags",
    [(1, [True]), (2, [False, True]), (3, [False, False, True])],
)
def test_debounce_frame_threshold(n, expected_flags):
    orch = ShadowRiskOrchestrator(debounce_frames=n)
    out = [orch.process_frame(frame(float(i), [ppe_risk()], fid=f"f{i}")) for i in range(n)]
    assert [r["alert_candidate_after_debounce"] for r in out] == expected_flags
    assert out[-1]["alert_candidate_after_debounce"] is True
    assert out[-1]["alert_status"] == ALERT_STATUS_PENDING
    assert out[-1]["debounce"]["debounce_frames_required"] == n
    assert all(r["confirmed_findings"] == 0 and r["auto_confirm"] is False for r in out)


@pytest.mark.parametrize("bad", [0, -1, 1.5, True, "2", None])
def test_invalid_debounce_frames_rejected(bad):
    with pytest.raises(ValueError):
        ShadowRiskOrchestrator(debounce_frames=bad)


# --------------------------------------------------------------------------- #
# 5. human-review queue
# --------------------------------------------------------------------------- #
def test_human_review_queue_pending_entries_and_snapshot_isolation():
    orch = ShadowRiskOrchestrator()
    r_risk = orch.process_frame(frame(0.0, [ppe_risk()], fid="risk"))
    r_h1 = orch.process_frame(frame(1.0, [flammable()], fid="h1", track="a"))
    r_h2 = orch.process_frame(
        frame(
            2.0,
            [{"risk_type": "reagent_management", "label_state": "missing", "label_visibility": "distant"}],
            fid="h2",
            track="b",
        )
    )
    r_none = orch.process_frame(frame(3.0, [], fid="none"))
    r_h3 = orch.process_frame(
        frame(
            4.0,
            [flammable(heat_active=True, residual_heat=False)],
            heat={"heat_observed": False},
            fid="h3",
            track="c",
        )
    )

    assert r_risk["human_review_enqueued"] is False and r_risk["human_review_queue"] == []
    assert r_h1["human_review_enqueued"] is True and r_h1["frame_decision"] == HUMAN
    assert r_h2["frame_decision"] == HUMAN
    assert r_none["frame_decision"] == NONE
    assert r_h3["frame_decision"] == HUMAN

    q = orch.human_review_queue
    assert len(q) == 3
    assert [e["queue_id"] for e in q] == ["hrq-0001", "hrq-0002", "hrq-0003"]
    assert [e["frame_id"] for e in q] == ["h1", "h2", "h3"]
    assert [e["ledger_index"] for e in q] == [r_h1["ledger_index"], r_h2["ledger_index"], r_h3["ledger_index"]]
    assert q[0]["record_hash"] == r_h1["record_hash"] and q[1]["record_hash"] == r_h2["record_hash"]
    assert q[0]["reasons"] == r_h1["reasons"]
    for e in q:
        assert e["status"] == "pending_human_review"
        assert e["shadow_only"] is True
        assert e["confirmed"] is False
        assert e["confirmed_findings"] == 0
        assert e["auto_confirm"] is False
    assert q[0]["candidate_summaries"][0]["risk_type"] == FLAM
    assert q[0]["candidate_summaries"][0]["decision"] == HUMAN
    assert q[1]["candidate_summaries"][0]["risk_type"] == "reagent_management"
    assert q[2]["candidate_summaries"][0]["heat_conflict"] is True
    # queue persists across a no-candidate frame (risk disappearance does not drop human work)
    assert len(r_none["human_review_queue"]) == 2
    assert len(r_h3["human_review_queue"]) == 3

    # returned snapshots are copies; external mutation must not touch internal queue
    snap = orch.human_review_queue
    snap[0]["status"] = "tampered"
    snap[0]["reasons"].append("x")
    r_h3["human_review_queue"][1]["status"] = "tampered"
    assert orch.human_review_queue[0]["status"] == "pending_human_review"
    assert "x" not in orch.human_review_queue[0]["reasons"]
    assert orch.human_review_queue[1]["status"] == "pending_human_review"
    assert orch.verify_ledger()["ok"] is True


# --------------------------------------------------------------------------- #
# 6. malformed input fail-closed / timestamp regression
# --------------------------------------------------------------------------- #
def test_malformed_and_negative_timestamp_fail_closed_without_crash():
    cases = [
        ({"timestamp_s": -1.0, "frame_id": "neg", "track_id": "t1", "camera_id": "c", "candidates": [ppe_risk()]}, "negative_timestamp", HUMAN, True),
        ({"ts_ms": -5, "frame_id": "negms", "track_id": "t1", "candidates": [ppe_risk()]}, "negative_timestamp", HUMAN, True),
        ({"frame_id": "nots", "track_id": "t1", "candidates": [ppe_risk()]}, "missing_timestamp", HUMAN, True),
        ({"timestamp_s": "12.0", "frame_id": "strts", "track_id": "t1", "candidates": [ppe_risk()]}, "invalid_timestamp_type", HUMAN, True),
        ({"timestamp_s": float("nan"), "frame_id": "nan", "track_id": "t1", "candidates": [ppe_risk()]}, "non_finite_timestamp", HUMAN, True),
        ({"timestamp_s": float("inf"), "frame_id": "inf", "track_id": "t1", "candidates": [ppe_risk()]}, "non_finite_timestamp", HUMAN, True),
        ({"timestamp_s": True, "frame_id": "boolts", "track_id": "t1", "candidates": [ppe_risk()]}, "invalid_timestamp_type", HUMAN, True),
        (None, "record_not_mapping", HUMAN, True),
        (["not", "a", "mapping"], "record_not_mapping", HUMAN, True),
        ({"timestamp_s": 1.0, "frame_id": "badcands", "track_id": "t1", "candidates": "oops"}, "candidates_not_list", HUMAN, True),
        ({"timestamp_s": 1.0, "frame_id": "badcand", "track_id": "t1", "candidates": [ppe_risk(), "oops"]}, "candidate_not_mapping", HUMAN, True),
        ({"timestamp_s": 1.0, "frame_id": "badheat", "track_id": "t1", "candidates": [flammable()], "heat_observation": [1, 2]}, "invalid_heat_observation", HUMAN, True),
        ({"timestamp_s": -1.0, "frame_id": "neg-no-cand", "track_id": "t1", "candidates": []}, "negative_timestamp", NONE, False),
        ({"timestamp_s": -1.0, "frame_id": "neg-no-cands-key", "track_id": "t1"}, "negative_timestamp", NONE, False),
    ]
    for rec, err, expected_decision, queued in cases:
        orch = ShadowRiskOrchestrator()
        res = orch.process_frame(rec)  # must not raise
        assert res["frame_decision"] == expected_decision, (rec, err, res["frame_decision"])
        assert res["error"] == err, (rec, err, res.get("error"))
        assert res["fail_closed"] is True
        assert res["confirmed_findings"] == 0 and res["auto_confirm"] is False
        assert res["alert_candidate_after_debounce"] is False
        assert res["debounce"]["consecutive_risk_frames"] == 0
        if expected_decision == HUMAN and isinstance(rec, dict) and isinstance(rec.get("candidates"), list):
            assert res["candidate_results"] and all(
                c["decision"] == HUMAN and c["gate_decision"] is None for c in res["candidate_results"]
            )
            assert res["human_review_enqueued"] is True
        assert len(orch.human_review_queue) == (1 if queued else 0)
        v = orch.verify_ledger()
        assert v["ok"] is True and v["n_records"] == 1
        entry = orch.ledger.entries[0]
        assert entry["record"]["fail_closed"] is True and entry["record"]["error"] == err
        assert entry["record"]["confirmed_findings"] == 0


def test_timestamp_regression_per_track_fails_closed_and_resets_streak():
    orch = ShadowRiskOrchestrator()
    r10 = orch.process_frame(frame(10.0, [ppe_risk()], fid="t10"))
    assert r10["frame_decision"] == RISK and r10["debounce"]["consecutive_risk_frames"] == 1
    r5 = orch.process_frame(frame(5.0, [ppe_risk()], fid="t5"))
    assert r5["frame_decision"] == HUMAN
    assert r5["error"] == "timestamp_regression" and r5["fail_closed"] is True
    assert r5["alert_candidate_after_debounce"] is False
    assert r5["debounce"]["consecutive_risk_frames"] == 0
    assert r5["debounce"]["debounce_state"] == "human_review"
    assert r5["timestamp_s"] == 5.0
    assert r5["human_review_enqueued"] is True
    assert r5["candidate_results"][0]["decision"] == HUMAN
    assert r5["candidate_results"][0]["gate_decision"] is None
    r11 = orch.process_frame(frame(11.0, [ppe_risk()], fid="t11"))
    assert r11["frame_decision"] == RISK
    assert r11["debounce"]["consecutive_risk_frames"] == 1  # fail-closed frame broke the streak
    assert orch.verify_ledger()["ok"] is True and len(orch.ledger) == 3


def test_fail_closed_frame_does_not_advance_heat_state_or_emit_risk():
    orch = ShadowRiskOrchestrator()
    r0 = orch.process_frame(frame(0.0, [], heat={"heat_observed": True}, fid="on"))
    assert r0["heat_state"]["active_state"] == "active"
    r_bad = orch.process_frame(frame(-1.0, [flammable()], heat={"heat_observed": False}, fid="neg"))
    assert r_bad["frame_decision"] == HUMAN and r_bad["error"] == "negative_timestamp"
    assert r_bad["heat_state"] == r0["heat_state"]  # unchanged, heat state not advanced
    assert r_bad["candidate_results"][0]["decision"] == HUMAN
    assert r_bad["candidate_results"][0]["gate_decision"] is None
    r_next = orch.process_frame(frame(1.0, [flammable()], heat={"heat_observed": False}, fid="off1"))
    assert r_next["frame_decision"] == RISK
    assert r_next["heat_state"]["age_since_last_heat_s"] == pytest.approx(1.0)
    assert orch.verify_ledger()["ok"] is True and len(orch.ledger) == 3


# --------------------------------------------------------------------------- #
# 7. hash-chained ledger + tamper detection + rollback
# --------------------------------------------------------------------------- #
def test_ledger_hash_chain_verify_and_tamper_detection():
    orch = ShadowRiskOrchestrator(debounce_frames=1)
    records = [
        frame(0.0, [ppe_risk()], fid="f0"),
        frame(1.0, [flammable()], heat={"heat_observed": True}, fid="f1"),
        frame(20.0, [flammable()], fid="f2"),  # stale visible heat -> human_review
        frame(21.0, [], fid="f3"),
    ]
    out = [orch.process_frame(x) for x in records]
    assert [r["frame_decision"] for r in out] == [RISK, RISK, HUMAN, NONE]

    ledger = orch.ledger
    v = ledger.verify()
    assert v["ok"] is True and v["n_records"] == 4 and v["errors"] == [] and v["first_bad_index"] is None
    assert v["head_hash"] == out[-1]["record_hash"] == ledger.head_hash

    entries = ledger.snapshot()
    assert entries[0]["prev_hash"] == GENESIS_HASH
    for i, entry in enumerate(entries):
        assert entry["index"] == i and entry["record"]["seq"] == i
        assert entry["record_hash"] == sha256_hex(entry["prev_hash"] + canonical_json(entry["record"]))
        assert entry["record_hash"] == compute_record_hash(entry["prev_hash"], entry["record"])
        if i:
            assert entry["prev_hash"] == entries[i - 1]["record_hash"]

    rec0 = entries[0]["record"]
    assert rec0["schema"] == oro.LEDGER_RECORD_SCHEMA
    assert rec0["policy_hash"] == orch.policy_hash
    assert rec0["window_s"] == 15.0 and rec0["window_source"] == "policy"
    assert rec0["frame_decision"] == RISK and rec0["confirmed_findings"] == 0
    assert rec0["debounce"]["alert_candidate_after_debounce"] is True
    assert rec0["alert_status"] == ALERT_STATUS_PENDING
    c0 = rec0["candidates"][0]
    assert c0["input_evidence_summary"] == ppe_risk()["evidence"]
    assert c0["input_evidence_sha256"] == sha256_hex(canonical_json(ppe_risk()["evidence"]))
    assert c0["decision"] == RISK and c0["reasons"] and c0["policy_hash"] == orch.policy_hash
    assert rec0["heat_state"] is None

    rec1 = entries[1]["record"]
    assert rec1["heat_state"]["active_state"] == "active"
    assert rec1["candidates"][0]["heat"]["gate_heat_fields"]["heat_active"] is True
    assert rec1["candidates"][0]["input_evidence_summary"]["source"] == "synthetic_heat_proximity"

    rec2 = entries[2]["record"]
    assert rec2["frame_decision"] == HUMAN
    assert rec2["human_review_enqueued"] is True
    assert rec2["human_review_queue_id"] == "hrq-0001"
    assert rec2["candidates"][0]["decision"] == HUMAN
    assert rec2["candidates"][0]["heat"]["source"] == "state_merged"
    assert rec2["candidates"][0]["heat"]["projected_heat_fields"]["heat_active"] is None
    assert rec2["heat_state"]["active_state"] == "active"  # state itself not advanced without observation

    # JSON round-trip / persisted ledger verification
    text = ledger.to_json()
    loaded = json.loads(text)
    assert verify_ledger(loaded)["ok"] is True
    assert EvidenceLedger.from_json(text).verify()["ok"] is True
    assert verify_ledger("not a list")["ok"] is False

    # tamper on deep copies: every mutation must be detected at the right index
    def fresh():
        return copy.deepcopy(entries)

    tamper_cases = []
    t = fresh(); t[1]["record"]["frame_decision"] = "suppressed"; tamper_cases.append(("edit-record", t, 1))
    t = fresh(); t[2]["record"]["candidates"][0]["input_evidence_summary"]["source"] = "tampered"; tamper_cases.append(("edit-evidence", t, 2))
    t = fresh(); t[0]["record_hash"] = "f" * 64; tamper_cases.append(("edit-record-hash", t, 0))
    t = fresh(); t[1]["prev_hash"] = "a" * 64; tamper_cases.append(("edit-prev-hash", t, 1))
    t = fresh(); del t[1]; tamper_cases.append(("delete-middle", t, 1))
    t = fresh(); t[0], t[1] = t[1], t[0]; tamper_cases.append(("swap", t, 0))
    t = fresh(); t[2]["record"]["seq"] = 7; tamper_cases.append(("edit-seq", t, 2))
    t = fresh(); t.append(dict(t[-1], index=4, record_hash="b" * 64)); tamper_cases.append(("append-forged", t, 4))
    for name, tampered, bad_index in tamper_cases:
        res = verify_ledger(tampered)
        assert res["ok"] is False, name
        assert res["first_bad_index"] == bad_index, (name, res)
        assert res["errors"], name

    # live tamper simulation (then restore)
    backup = copy.deepcopy(ledger.entries)
    ledger.entries[2]["record"]["frame_decision"] = "suppressed"
    live = ledger.verify()
    assert live["ok"] is False and live["first_bad_index"] == 2
    assert any(e["error"] == "record_hash_mismatch" for e in live["errors"])
    ledger.entries[:] = backup
    assert ledger.verify()["ok"] is True


def test_ledger_rollback_to_prefix_and_reappend():
    orch = ShadowRiskOrchestrator()
    out = [
        orch.process_frame(frame(float(i), [ppe_risk()] if i != 2 else [], fid=f"f{i}"))
        for i in range(3)
    ]
    assert len(orch.ledger) == 3
    res = orch.rollback_to(1)
    assert res["ok"] is True and res["kept"] == 2 and res["removed"] == 1
    assert res["runtime_state_rewound"] is False
    assert len(orch.ledger) == 2 and orch.verify_ledger()["ok"] is True
    assert orch.ledger.head_hash == out[1]["record_hash"]
    with pytest.raises(ValueError):
        orch.rollback_to(5)
    with pytest.raises(ValueError):
        orch.rollback_to(-1)
    with pytest.raises(TypeError):
        orch.rollback_to("1")  # type: ignore[arg-type]
    r_new = orch.process_frame(frame(10.0, [ppe_risk()], fid="new"))
    assert r_new["ledger_index"] == 2 and r_new["prev_hash"] == out[1]["record_hash"]
    v = orch.verify_ledger()
    assert v["ok"] is True and v["n_records"] == 3 and v["head_hash"] == r_new["record_hash"]
    # tampered prefix -> rollback refused
    backup = copy.deepcopy(orch.ledger.entries)
    orch.ledger.entries[0]["record"]["frame_decision"] = "suppressed"
    with pytest.raises(ValueError):
        orch.ledger.rollback_to(1)
    orch.ledger.entries[:] = backup
    assert orch.ledger.verify()["ok"] is True


# --------------------------------------------------------------------------- #
# 8. policy override / immutability / determinism
# --------------------------------------------------------------------------- #
def test_policy_override_window_15_to_30_changes_residual_decision():
    base = load_policy()
    base_copy = copy.deepcopy(base)
    default_o = ShadowRiskOrchestrator(policy=base)
    assert default_o.window_s == 15.0 and default_o.window_source == "policy"
    assert default_o.policy_hash == effective_policy_hash(base)
    p15 = [
        frame(0.0, [flammable()], heat={"heat_observed": True}, fid="on"),
        frame(20.0, [flammable()], heat={"heat_observed": False}, fid="off20"),
    ]
    out15 = default_o.process_frames(copy.deepcopy(p15))
    assert [r["frame_decision"] for r in out15] == [RISK, SUPPRESSED]
    assert out15[1]["candidate_results"][0]["heat"]["gate_heat_fields"]["residual_heat"] is False
    assert out15[1]["heat_state"]["active_state"] == "inactive"

    policy30 = set_param(base, "flammable_near_heat", "residual_heat_active_window_s", 30, now="2026-12-20T00:00:00Z")
    assert policy30["rules"]["flammable_near_heat"]["params"]["residual_heat_active_window_s"] == 30
    assert base == base_copy  # set_param returns a new profile; original untouched
    o30 = ShadowRiskOrchestrator(policy=policy30)
    assert o30.window_s == 30.0 and o30.window_source == "policy"
    out30 = o30.process_frames(copy.deepcopy(p15))
    assert [r["frame_decision"] for r in out30] == [RISK, RISK]
    c = out30[1]["candidate_results"][0]
    assert c["heat"]["gate_heat_fields"]["residual_heat"] is True
    assert c["heat"]["gate_heat_fields"]["last_heat_off_age_s"] == pytest.approx(20.0)
    assert any("residual_heat_within_30s" in x for x in c["reasons"])
    assert out30[1]["heat_state"]["window_s"] == 30.0
    assert o30.policy_hash != default_o.policy_hash
    assert o30.policy_hash == effective_policy_hash(policy30)
    assert base == base_copy  # orchestrators did not mutate the caller's policy

    # explicit window_s=30 on the default profile: internal copy drives BOTH heat state and gate
    o_explicit = ShadowRiskOrchestrator(window_s=30)
    assert o_explicit.window_s == 30.0 and o_explicit.window_source == "explicit_override"
    assert o_explicit.policy_hash != default_o.policy_hash
    assert o_explicit.policy_hash == effective_policy_hash(policy30)
    out_exp = o_explicit.process_frames(copy.deepcopy(p15))
    assert [r["frame_decision"] for r in out_exp] == [RISK, RISK]
    assert any("residual_heat_within_30s" in x for x in out_exp[1]["candidate_results"][0]["reasons"])
    assert out_exp[1]["window_source"] == "explicit_override"
    assert base == base_copy

    # explicit tighter window 5s: off at 6s -> expired -> suppressed
    o5 = ShadowRiskOrchestrator(window_s=5)
    out5 = o5.process_frames(
        [
            frame(0.0, [flammable()], heat={"heat_observed": True}, fid="on"),
            frame(6.0, [flammable()], heat={"heat_observed": False}, fid="off6"),
        ]
    )
    assert [r["frame_decision"] for r in out5] == [RISK, SUPPRESSED]
    assert base == base_copy


@pytest.mark.parametrize("bad", [-1, 300.1, float("nan"), float("inf"), "15", True])
def test_invalid_window_override_rejected(bad):
    with pytest.raises(ValueError):
        ShadowRiskOrchestrator(window_s=bad)


def test_inputs_policy_and_evidence_are_not_mutated_and_outputs_are_isolated():
    policy = load_policy()
    policy_before = copy.deepcopy(policy)
    raw_candidates = [
        {
            "risk_type": FLAM,
            "distinct_flammable": True,
            "same_bench": True,
            "no_barrier": True,
            "distance_cm": 20.0,
            "evidence": {"bbox": [1, 2, 3, 4], "tags": ["a", "b"], "nested": {"x": 1}},
        }
    ]
    records = [
        frame(0.0, copy.deepcopy(raw_candidates), heat={"heat_observed": True, "frame_id": "ignored"}, fid="f0"),
        {
            "timestamp_s": 1.0,
            "frame_id": "f1",
            "track_id": "t1",
            "camera_id": "cam-a",
            "candidates": copy.deepcopy(raw_candidates),
            "heat_observation": {"heat_observed": False},
        },
    ]
    records_before = copy.deepcopy(records)
    orch = ShadowRiskOrchestrator(policy=policy)
    out = orch.process_frames(records)
    assert records == records_before
    assert policy == policy_before
    assert "heat_active" not in raw_candidates[0]
    assert out[0]["frame_decision"] == RISK and out[1]["frame_decision"] == RISK
    assert orch.track_states["cam-a::t1"]["heat_state"]["timestamp_s"] == 1.0

    # mutations of returned results must not reach inputs, policy, ledger or orchestrator state
    out[0]["candidate_results"][0]["input_evidence_summary"]["nested"]["x"] = 999
    out[0]["heat_state"]["window_s"] = -123
    out[1]["candidate_results"][0]["evidence_used"]["distinct_flammable"] = "tampered"
    assert raw_candidates[0]["evidence"]["nested"]["x"] == 1
    assert records == records_before
    assert policy == policy_before
    assert orch.track_states["cam-a::t1"]["heat_state"]["window_s"] == 15.0
    assert orch.verify_ledger()["ok"] is True
    snap = orch.ledger.snapshot()
    snap[0]["record"]["frame_decision"] = "suppressed"
    assert orch.verify_ledger()["ok"] is True


def test_confirmed_findings_zero_and_no_auto_confirm_across_mixed_run():
    frames = [
        frame(0.0, [ppe_risk()], fid="f0"),
        frame(1.0, [ppe_risk()], fid="f1"),
        frame(2.0, [flammable()], fid="f2"),  # no heat state -> human
        frame(3.0, [], fid="f3"),
        frame(-4.0, [ppe_risk()], fid="f4-neg"),  # malformed -> fail-closed human
        frame(5.0, [flammable()], heat={"heat_observed": True}, fid="f5"),
        frame(6.0, [flammable()], heat={"heat_observed": False}, fid="f6"),
    ]
    bundle = orchestrate(frames, debounce_frames=1)
    assert bundle["confirmed_findings"] == 0
    assert bundle["auto_confirm_allowed"] is False and bundle["auto_confirm"] is False
    assert bundle["shadow_only"] is True and bundle["wired_into_default_pipeline"] is False
    assert bundle["ledger_verify"]["ok"] is True
    assert bundle["n_frames"] == len(frames) == len(bundle["frames"]) == len(bundle["ledger"])
    assert [f["frame_decision"] for f in bundle["frames"]] == [
        RISK,
        RISK,
        HUMAN,
        NONE,
        HUMAN,
        RISK,
        RISK,
    ]

    def walk(node, path):
        if isinstance(node, dict):
            if "confirmed_findings" in node:
                assert node["confirmed_findings"] == 0, path
            if "auto_confirm_allowed" in node:
                assert node["auto_confirm_allowed"] is False, path
            if "auto_confirm" in node:
                assert node["auto_confirm"] is False, path
            if "shadow_only" in node:
                assert node["shadow_only"] is True, path
            if "confirmed" in node:
                assert node["confirmed"] is False, path
            for k, v in node.items():
                walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    walk(bundle, "bundle")
    alerts = [f for f in bundle["frames"] if f["alert_candidate_after_debounce"]]
    assert len(alerts) == 4
    assert all(f["alert_status"] == "pending_human_confirmation" for f in alerts)
    assert all(f["frame_decision"] == RISK for f in alerts)
    # fail-closed frame carries an error and is queued
    neg = bundle["frames"][4]
    assert neg["error"] == "negative_timestamp" and neg["fail_closed"] is True
    assert neg["human_review_enqueued"] is True
    assert [e["frame_id"] for e in bundle["human_review_queue"]] == ["f2", "f4-neg"]


def test_deterministic_replay_produces_identical_results_and_hashes():
    def make():
        return [
            frame(0.0, [ppe_risk()], fid="f0"),
            frame(1.0, [flammable()], heat={"heat_observed": True}, fid="f1"),
            frame(2.0, [flammable()], heat={"heat_observed": False}, fid="f2"),
            frame(3.0, [flammable(), ppe_risk()], fid="f3"),
            frame(4.0, [{"risk_type": "unknown_thing"}], fid="f4", track="t2"),
            frame(5.0, [], fid="f5"),
        ]

    a = orchestrate(make())
    b = orchestrate(make())
    assert a == b
    assert json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)
    assert [f["record_hash"] for f in a["frames"]] == [e["record_hash"] for e in a["ledger"]]
    o1, o2 = ShadowRiskOrchestrator(), ShadowRiskOrchestrator()
    r1 = [o1.process_frame(x) for x in make()]
    r2 = [o2.process_frame(x) for x in make()]
    assert r1 == r2
    assert o1.ledger.snapshot() == o2.ledger.snapshot()
    assert o1.human_review_queue == o2.human_review_queue


def test_ts_ms_and_timestamp_s_are_equivalent_for_same_timeline():
    ms_frames = [
        frame(0.0, [flammable()], heat={"heat_observed": True}, fid="f0", use_ms=True),
        frame(10.0, [flammable()], heat={"heat_observed": False}, fid="f1", use_ms=True),
    ]
    ts_frames = [
        frame(0.0, [flammable()], heat={"heat_observed": True}, fid="f0"),
        frame(10.0, [flammable()], heat={"heat_observed": False}, fid="f1"),
    ]
    assert ms_frames[1]["ts_ms"] == 10000 and "timestamp_s" not in ms_frames[1]
    a = orchestrate(ms_frames)
    b = orchestrate(ts_frames)
    assert a == b
    assert [f["frame_decision"] for f in a["frames"]] == [RISK, RISK]
    assert [f["timestamp_s"] for f in a["frames"]] == [0.0, 10.0]


# --------------------------------------------------------------------------- #
# 9. candidate heat fields: conflicts, partial fill, explicit-only
# --------------------------------------------------------------------------- #
def test_candidate_heat_fields_conflict_with_state_forces_human_review():
    orch = ShadowRiskOrchestrator()
    orch.process_frame(frame(0.0, [], heat={"heat_observed": True}, fid="on"))
    orch.process_frame(frame(20.0, [], heat={"heat_observed": False}, fid="off20"))
    r = orch.process_frame(
        frame(21.0, [flammable(heat_active=True, residual_heat=False)], heat={"heat_observed": False}, fid="conflict-active")
    )
    assert r["frame_decision"] == HUMAN
    c = r["candidate_results"][0]
    assert c["decision"] == HUMAN and c["gate_decision"] == RISK and c["heat_conflict"] is True
    assert any("heat_state_candidate_conflict:state=inactive,candidate_explicit_active" in x for x in c["reasons"])
    assert any("heat_conflict_conservative_human_review" in x for x in c["reasons"])
    assert r["human_review_enqueued"] is True and len(orch.human_review_queue) == 1

    # reverse direction: tracked state active, candidate explicitly says no heat -> gate would suppress
    orch2 = ShadowRiskOrchestrator()
    r2 = orch2.process_frame(
        frame(0.0, [flammable(heat_active=False, residual_heat=False)], heat={"heat_observed": True}, fid="conflict-inactive")
    )
    c2 = r2["candidate_results"][0]
    assert r2["frame_decision"] == HUMAN
    assert c2["decision"] == HUMAN and c2["gate_decision"] == SUPPRESSED and c2["heat_conflict"] is True
    assert any("heat_state_candidate_conflict:state=active,candidate_explicit_inactive" in x for x in c2["reasons"])
    # original gate result retained for audit
    assert "no_active_heat" in c2["reasons"] or "heat_state_candidate_conflict" in " ".join(c2["reasons"])
    assert orch2.verify_ledger()["ok"] is True


def test_partial_candidate_heat_fields_are_filled_from_track_state():
    orch = ShadowRiskOrchestrator()
    orch.process_frame(frame(0.0, [], heat={"heat_observed": True}, fid="on"))
    r = orch.process_frame(frame(5.0, [flammable(residual_heat=True)], heat={"heat_observed": False}, fid="partial"))
    assert r["frame_decision"] == RISK
    c = r["candidate_results"][0]
    assert c["decision"] == RISK and c["heat_conflict"] is False
    assert c["heat"]["source"] == "candidate_explicit"
    assert c["heat"]["candidate_explicit_heat"] is True
    assert set(c["heat"]["merged_fields_filled_from_state"]) >= {"heat_active", "last_heat_off_age_s"}
    assert c["heat"]["gate_heat_fields"]["heat_active"] is False
    assert c["heat"]["gate_heat_fields"]["residual_heat"] is True
    assert c["heat"]["gate_heat_fields"]["last_heat_off_age_s"] == pytest.approx(5.0)
    assert any("residual_heat_within_15s" in x for x in c["reasons"])


def test_candidate_explicit_heat_without_track_state_is_evaluated_without_conflict():
    orch = ShadowRiskOrchestrator()
    r = orch.process_frame(frame(3.0, [flammable(heat_active=True, residual_heat=False)], fid="explicit"))
    assert r["frame_decision"] == RISK and r["alert_candidate_after_debounce"] is False
    c = r["candidate_results"][0]
    assert c["decision"] == RISK and c["heat_conflict"] is False
    assert c["heat"]["source"] == "candidate_explicit" and c["heat"]["state_active"] is None
    assert c["heat"]["gate_heat_fields"]["heat_active"] is True
    assert r["heat_state"] is None


def test_heat_fields_only_merged_for_flammable_near_heat():
    orch = ShadowRiskOrchestrator()
    orch.process_frame(frame(0.0, [], heat={"heat_observed": True}, fid="on"))
    r = orch.process_frame(
        frame(1.0, [{"risk_type": "container_bulging", "obvious_bulge": False, "slight_dent": True}], fid="bulge")
    )
    c = r["candidate_results"][0]
    assert r["frame_decision"] == SUPPRESSED
    assert c["heat"]["applicable"] is False
    assert "heat_active" not in c["evidence_used"]
    r2 = orch.process_frame(
        frame(2.0, [{"risk_type": "reagent_management", "label_state": "missing", "label_visibility": "distant"}], fid="reagent")
    )
    c2 = r2["candidate_results"][0]
    assert r2["frame_decision"] == HUMAN
    assert any("label_not_close_or_unclear:distant" in x for x in c2["reasons"])
    assert orch.verify_ledger()["ok"] is True


# --------------------------------------------------------------------------- #
# 10. wiring / scope guard
# --------------------------------------------------------------------------- #
def test_convenience_aliases_accept_ledger_and_ingest_frame():
    orch = ShadowRiskOrchestrator()
    r = orch.ingest_frame(frame(0.0, [ppe_risk()], fid="alias"))
    assert r["frame_decision"] == RISK
    assert r["candidates"] == r["candidate_results"]
    assert verify_ledger(orch.ledger)["ok"] is True
    assert orch.verify()["ok"] is True
    assert orch.ledger[0]["index"] == 0
    assert len(list(orch.ledger)) == 1


def test_module_imports_only_shadow_components_and_stdlib():
    src = Path(oro.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mods.add(node.module.split(".")[-1])
    allowed = {
        "__future__",
        "copy",
        "hashlib",
        "json",
        "math",
        "typing",
        "heat_activity_state",
        "risk_policy_gate",
        "risk_policy_profile",
    }
    assert mods <= allowed, mods - allowed
    assert '"wired_into_default_pipeline": True' not in src
    assert "write_text" not in src and "open(" not in src
    assert set(FRAME_DECISIONS) == {FRAME_NO_CANDIDATE, FRAME_RISK, FRAME_HUMAN, FRAME_SUPPRESSED}
    assert ShadowRiskOrchestrator().policy_hash == effective_policy_hash(load_policy())

"""r895 cacheguard: a reused AUTO/RISK verdict is not independent evidence."""
from __future__ import annotations

from autonomous_risk_orchestrator import (
    FRAME_HUMAN,
    FRAME_NO_CANDIDATE,
    FRAME_RISK,
    ShadowRiskOrchestrator,
)
from mainpath_orchestrator_r788 import AUTO, HUMAN, NONE, MainpathOrchestrator


def _auto_candidate():
    return {
        "risk_type": "ppe_missing",
        "source": "r895-test",
        "status": "yes",
        "confidence": 0.95,
        "auto_decision_allowed": True,
        "evidence": {"bbox": [1, 2, 3, 4]},
    }


def _main_frame(ts, candidates, reused=None):
    frame = {
        "timestamp_s": float(ts),
        "frame_id": f"main-{ts}",
        "camera_id": "cam1",
        "track_id": "t1",
        "candidates": candidates,
    }
    if reused is not None:
        frame["evidence_reused"] = reused
    return frame


def _main_run(reused_flags, candidates_at=None):
    candidates_at = candidates_at or {}
    orch = MainpathOrchestrator(debounce_frames=2)
    outs = []
    for i, reused in enumerate(reused_flags):
        cands = candidates_at.get(i, [_auto_candidate()])
        outs.append(orch.process_frame(_main_frame(i, cands, reused)))
    return orch, outs


def test_reused_auto_neither_extends_nor_resets_streak():
    orch, outs = _main_run([False, True, True, False, True, True, False])
    assert [o["frame_decision"] for o in outs] == [AUTO] * 7
    assert [o["debounce"]["consecutive_auto_frames"] for o in outs] == [1, 1, 1, 2, 2, 2, 3]
    assert [o["alert_triggered_this_frame"] for o in outs] == [False, False, False, True, False, False, False]
    assert [o["debounce"]["streak_credit"] for o in outs] == [
        "counted", "not_counted_evidence_reused", "not_counted_evidence_reused",
        "counted", "not_counted_evidence_reused", "not_counted_evidence_reused", "counted",
    ]
    assert [o["debounce"]["evidence_reused"] for o in outs] == [False, True, True, False, True, True, False]
    # the 2nd *independent* auto frame triggers once; reused frames never add an alert
    assert len(orch.alert_manager.alerts) == 1
    assert outs[3]["alert_candidate"]["alert_id"] == "ALERT-0001"
    assert outs[3]["alert_candidate_after_debounce"] is True
    assert all(o["alert_candidate_after_debounce"] is False for o in outs[:3])
    assert orch.verify()["ok"] is True


def test_reused_flag_does_not_stop_human_or_no_candidate_resets():
    orch, outs = _main_run(
        [False, True, True, True, False, True, False, False],
        candidates_at={
            2: [{"risk_type": "reagent_management", "source": "r895-test",
                 "status": "partial", "auto_decision_allowed": True}],
            5: [],
        },
    )
    assert [o["frame_decision"] for o in outs] == [AUTO, AUTO, HUMAN, AUTO, AUTO, NONE, AUTO, AUTO]
    assert [o["debounce"]["consecutive_auto_frames"] for o in outs] == [1, 1, 0, 0, 1, 0, 1, 2]
    assert [o["alert_triggered_this_frame"] for o in outs] == [False, False, False, False, False, False, False, True]
    assert outs[2]["debounce"]["evidence_reused"] is True
    assert outs[2]["debounce"]["streak_credit"] == "counted"
    assert outs[3]["debounce"]["evidence_reused"] is True
    assert outs[3]["debounce"]["streak_credit"] == "not_counted_evidence_reused"
    assert outs[5]["debounce"]["evidence_reused"] is True
    assert outs[5]["debounce"]["streak_credit"] == "counted"
    assert len(orch.alert_manager.alerts) == 1
    assert orch.verify()["ok"] is True


def test_default_or_explicit_false_keeps_legacy_counting():
    legacy_orch = MainpathOrchestrator(debounce_frames=2)
    legacy = [legacy_orch.process_frame(_main_frame(i, [_auto_candidate()])) for i in range(3)]
    false_orch, false_outs = _main_run([False, False, False])
    assert [o["debounce"]["consecutive_auto_frames"] for o in legacy] == [1, 2, 3]
    assert [o["alert_triggered_this_frame"] for o in legacy] == [False, True, False]
    assert [o["record_hash"] for o in false_outs] == [o["record_hash"] for o in legacy]
    for out in false_outs:
        assert out["debounce"]["evidence_reused"] is False
        assert out["debounce"]["streak_credit"] == "counted"
    assert len(false_orch.alert_manager.alerts) == 1
    assert len(legacy_orch.alert_manager.alerts) == 1


def _risk_candidate():
    return {
        "risk_type": "ppe_missing",
        "hands_on_at_bench": True,
        "present_ppe": ["lab_coat", "goggles"],
        "evidence": {"source": "synthetic_ppe", "missing": ["gloves"], "bbox": [1, 2, 3, 4]},
    }


def _shadow_frame(ts, candidates, reused=None):
    frame = {
        "timestamp_s": float(ts),
        "frame_id": f"shadow-{ts}",
        "camera_id": "cam-a",
        "track_id": "t1",
        "candidates": candidates,
    }
    if reused is not None:
        frame["evidence_reused"] = reused
    return frame


def test_shadow_reused_risk_is_neutral_and_two_independent_risk_frames_trigger():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    outs = [orch.process_frame(_shadow_frame(i, [_risk_candidate()], reused))
            for i, reused in enumerate([False, True, True, False, True])]
    assert [o["frame_decision"] for o in outs] == [FRAME_RISK] * 5
    assert [o["debounce"]["consecutive_risk_frames"] for o in outs] == [1, 1, 1, 2, 2]
    assert [o["alert_candidate_after_debounce"] for o in outs] == [False, False, False, True, True]
    assert [o["alert_triggered_this_frame"] for o in outs] == [False, False, False, True, False]
    assert [o["debounce"]["streak_credit"] for o in outs] == [
        "counted", "not_counted_evidence_reused", "not_counted_evidence_reused", "counted",
        "not_counted_evidence_reused",
    ]
    assert [o["debounce"]["evidence_reused"] for o in outs] == [False, True, True, False, True]
    assert orch.verify_ledger()["ok"] is True


def test_shadow_reused_flag_does_not_stop_human_or_no_candidate_resets():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    seq = [
        (0, [_risk_candidate()], False),
        (1, [_risk_candidate()], True),
        (2, [{"risk_type": "not_a_known_type"}], True),  # HUMAN, still resets
        (3, [_risk_candidate()], True),                 # reused at streak 0 stays 0
        (4, [_risk_candidate()], False),
        (5, [], True),                                  # NONE, still resets
        (6, [_risk_candidate()], False),
        (7, [_risk_candidate()], True),
        (8, [_risk_candidate()], False),
    ]
    outs = [orch.process_frame(_shadow_frame(ts, cands, reused)) for ts, cands, reused in seq]
    assert [o["frame_decision"] for o in outs] == [
        FRAME_RISK, FRAME_RISK, FRAME_HUMAN, FRAME_RISK, FRAME_RISK,
        FRAME_NO_CANDIDATE, FRAME_RISK, FRAME_RISK, FRAME_RISK,
    ]
    assert [o["debounce"]["consecutive_risk_frames"] for o in outs] == [1, 1, 0, 0, 1, 0, 1, 1, 2]
    assert [o["alert_triggered_this_frame"] for o in outs] == [
        False, False, False, False, False, False, False, False, True,
    ]
    assert outs[2]["debounce"]["evidence_reused"] is True
    assert outs[2]["debounce"]["streak_credit"] == "counted"
    assert outs[3]["debounce"]["evidence_reused"] is True
    assert outs[3]["debounce"]["streak_credit"] == "not_counted_evidence_reused"
    assert outs[5]["debounce"]["evidence_reused"] is True
    assert outs[5]["debounce"]["streak_credit"] == "counted"
    assert outs[8]["alert_candidate_after_debounce"] is True
    assert orch.verify_ledger()["ok"] is True


def test_shadow_default_or_explicit_false_keeps_legacy_counting():
    legacy_orch = ShadowRiskOrchestrator(debounce_frames=2)
    legacy = [legacy_orch.process_frame(_shadow_frame(i, [_risk_candidate()])) for i in range(3)]
    false_orch = ShadowRiskOrchestrator(debounce_frames=2)
    false_outs = [false_orch.process_frame(_shadow_frame(i, [_risk_candidate()], False)) for i in range(3)]
    assert [o["debounce"]["consecutive_risk_frames"] for o in legacy] == [1, 2, 3]
    assert [o["alert_triggered_this_frame"] for o in legacy] == [False, True, False]
    assert [o["record_hash"] for o in false_outs] == [o["record_hash"] for o in legacy]
    for out in false_outs:
        assert out["debounce"]["evidence_reused"] is False
        assert out["debounce"]["streak_credit"] == "counted"
    assert legacy_orch.verify_ledger()["ok"] is True

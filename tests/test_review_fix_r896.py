"""r896 fix regressions: ORCH-01 rollback state, SO-01 status downgrade, ORCH-02 reused flag."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from autonomous_risk_orchestrator import ShadowRiskOrchestrator  # noqa: E402
from models import RiskFinding  # noqa: E402
from second_opinion_review import evaluate_second_opinion  # noqa: E402


def _risk_frame(ts: float, fid: str, *, track: str = "t1", cam: str = "cam-a") -> dict:
    return {
        "timestamp_s": ts,
        "frame_id": fid,
        "camera_id": cam,
        "track_id": track,
        "heat_observation": {"heat_observed": True},
        "candidates": [{
            "risk_type": "flammable_near_heat",
            "heat_active": True,
            "distinct_flammable": True,
            "same_bench": True,
            "no_barrier": True,
            "distance_cm": 20,
        }],
    }


def _bad_candidate_frame(ts: float, fid: str) -> dict:
    return {"timestamp_s": ts, "frame_id": fid, "camera_id": "cam-a", "track_id": "t1",
            "candidates": [123]}  # non-mapping candidate -> fail_closed human_review + queue


def test_orch01_rollback_restores_debounce_heat_and_queue():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    r0 = orch.process_frame(_bad_candidate_frame(1, "f0"))
    assert r0["frame_decision"] == "human_review" and r0["human_review_enqueued"] is True
    r1 = orch.process_frame(_risk_frame(2, "f1"))
    r2 = orch.process_frame(_risk_frame(3, "f2"))
    assert r1["debounce"]["consecutive_risk_frames"] == 1
    assert r2["debounce"]["consecutive_risk_frames"] == 2
    assert r2["alert_candidate_after_debounce"] is True
    assert len(orch.human_review_queue) == 1

    res = orch.rollback_to(0)
    assert res["ok"] is True and res["kept"] == 1 and res["removed"] == 2
    assert res["runtime_state_rewound"] is True
    st = orch.track_states["cam-a::t1"]
    assert st["consecutive_risk_frames"] == 0
    assert st["alert_candidate_after_debounce"] is False
    assert st["debounce_state"] == "human_review"
    assert st["heat_state"] is None
    assert len(orch.human_review_queue) == 1
    assert orch.human_review_queue[0]["ledger_index"] == 0
    assert orch.ledger.verify()["ok"] is True
    assert orch.ledger.head_hash == r0["record_hash"]

    # The next fresh risk frame must count from zero again, not from the removed streak.
    r_new = orch.process_frame(_risk_frame(4, "f4"))
    assert r_new["ledger_index"] == 1
    assert r_new["prev_hash"] == r0["record_hash"]
    assert r_new["debounce"]["consecutive_risk_frames"] == 1
    assert r_new["debounce"]["debounce_state"] == "accumulating"
    assert r_new["alert_candidate_after_debounce"] is False
    assert orch.verify_ledger()["ok"] is True


def test_orch01_rollback_drops_queue_from_removed_records():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    orch.process_frame(_risk_frame(1, "f0"))
    orch.process_frame(_risk_frame(2, "f1"))
    r2 = orch.process_frame(_bad_candidate_frame(3, "f2"))
    assert r2["ledger_index"] == 2 and r2["human_review_enqueued"] is True
    assert [q["ledger_index"] for q in orch.human_review_queue] == [2]

    res = orch.rollback_to(1)
    assert res["runtime_state_rewound"] is True
    assert orch.human_review_queue == []
    new = orch.process_frame(_risk_frame(4, "f4"))
    assert new["ledger_index"] == 2
    # old queue anchor must not survive and silently point at the new frame's record
    assert orch.human_review_queue == []
    assert orch.verify_ledger()["ok"] is True


@pytest.mark.parametrize("bad", ["false", "0", 1, [], {}])
def test_orch02_evidence_reused_must_be_strict_bool(bad):
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    outs = [orch.process_frame({**_risk_frame(ts, f"f{ts}"), "evidence_reused": bad})
            for ts in (1, 2)]
    # Non-bool flags are malformed input: fail closed instead of silently acting as cache reuse.
    assert all(o["fail_closed"] is True for o in outs)
    assert all(o["error"] == "invalid_evidence_reused" for o in outs)
    assert all(o["debounce"]["evidence_reused"] is False for o in outs)
    assert not any(o["alert_candidate_after_debounce"] for o in outs)


def _confirmed():
    return RiskFinding(
        risk_type="flammable_near_heat", status="confirmed", severity="high", confidence=0.9,
        evidence="x", rule_id="R1", rule_ids=["R1"], rule_status="confirmed",
        review_verdict="confirmed", needs_human_review=False,
    )


@pytest.mark.parametrize("verdict", ["downgrade", "uncertain"])
def test_so01_rejected_cannot_be_upgraded_to_uncertain_by_verdict(verdict):
    original = RiskFinding(
        risk_type="flammable_near_heat", status="rejected", severity="uncertain", confidence=0.15,
        evidence="x", rule_id="R1", rule_ids=["R1"], rule_status="uncertain",
        review_verdict="rejected", needs_human_review=False,
    )
    res = evaluate_second_opinion(
        [original], {"R1": {"verdict": verdict, "reason": "same evidence"}},
        independence={"independent": True, "reasons": ["x"]},
    )
    out = res["findings"][0]
    assert res["counts"]["applied"] == 0
    assert res["counts"]["upgrade_blocked"] == 1
    assert (out.status, out.severity, out.confidence) == ("rejected", "uncertain", 0.15)
    assert out.review_verdict == "upgrade_blocked"
    assert out.needs_human_review is True
    assert any("status_upgrade:rejected->uncertain" in str(x)
               for x in out.arbitration["second_opinion"]["blocked_reasons"])


def test_so01_rejected_cannot_be_upgraded_by_facts_only_candidate():
    original = RiskFinding(
        risk_type="flammable_near_heat", status="rejected", severity="uncertain", confidence=0.15,
        evidence="x", rule_id="R1", rule_ids=["R1"], rule_status="uncertain",
        review_verdict="rejected", needs_human_review=False,
    )

    def evaluator(_finding, _facts):
        return {"status": "uncertain", "severity": "uncertain", "confidence": 0.1,
                "evidence": "reentry"}

    res = evaluate_second_opinion(
        [original], {"R1": {"facts": {"x": 1}}}, independence={"independent": True, "reasons": ["x"]},
        facts_evaluator=evaluator,
    )
    out = res["findings"][0]
    assert res["counts"]["applied"] == 0 and res["counts"]["upgrade_blocked"] == 1
    assert out.status == "rejected" and out.severity == "uncertain" and out.confidence == 0.15
    assert out.review_verdict == "upgrade_blocked"


def test_so01_weaker_transitions_still_apply():
    # Guard against an over-broad status fix: confirmed -> uncertain and uncertain -> rejected stay valid.
    normal = _confirmed()
    down = evaluate_second_opinion([normal], {"R1": {"verdict": "downgrade"}},
                                   independence={"independent": True, "reasons": ["x"]})
    assert down["counts"]["applied"] == 1 and down["findings"][0].status == "uncertain"

    uncertain = RiskFinding(risk_type="flammable_near_heat", status="uncertain", severity="uncertain",
                            confidence=0.4, evidence="x", rule_id="R1", rule_ids=["R1"],
                            rule_status="uncertain", review_verdict="uncertain")
    rej = evaluate_second_opinion([uncertain], {"R1": {"verdict": "reject"}},
                                  independence={"independent": True, "reasons": ["x"]})
    assert rej["counts"]["applied"] == 1 and rej["findings"][0].status == "rejected"

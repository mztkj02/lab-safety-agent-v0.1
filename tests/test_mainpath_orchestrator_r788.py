"""r788 mainpath adapter: synthetic wiring plus real r785 prediction-table replay."""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path

import pytest

from alert_escalation import RecordingNotifier
from mainpath_orchestrator_r788 import (
    ABSTAIN, AUTO, HUMAN, NONE, MainpathOrchestrator, holdout_r785_frames, replay_holdout_r785,
)
from shadow_evidence_store import ShadowEvidenceStore


def auto_candidate(risk="ppe_missing"):
    return {"risk_type": risk, "source": "detector", "status": "yes", "confidence": 0.95,
            "auto_decision_allowed": True, "evidence": {"bbox": [1, 2, 3, 4]}}


def frame(ts, candidates, *, track="t1", fid=None):
    return {"timestamp_s": ts, "frame_id": fid or f"f{ts:g}", "camera_id": "cam1",
            "track_id": track, "candidates": candidates}


def test_auto_debounce_alert_candidate_trace_and_audits():
    notifier = RecordingNotifier()
    orch = MainpathOrchestrator(debounce_frames=2, notifier=notifier)
    original = [frame(0, [auto_candidate()]), frame(1, [auto_candidate()]), frame(2, [auto_candidate()])]
    before = copy.deepcopy(original)
    out = orch.process_frames(original)
    assert original == before
    assert [x["frame_decision"] for x in out] == [AUTO, AUTO, AUTO]
    assert [x["alert_triggered_this_frame"] for x in out] == [False, True, False]
    assert out[1]["alert_candidate"]["alert_id"] == "ALERT-0001"
    assert out[2]["alert_candidate"]["delivery"]["deduplicated"] is True
    assert len(orch.alert_manager.alerts) == 1
    alert = orch.alert_manager.alerts[0]
    assert alert["source_record_hash"] == out[1]["record_hash"]
    assert alert["status"] == "pending_ack"
    assert notifier.sent == []  # creation is a candidate, not a delivered confirmation
    assert orch.verify()["ok"] is True
    for result in out:
        steps = [x["step"] for x in result["trace"]]
        assert steps == ["receive", "normalize", "route_candidates", "resolve_priority",
                         "debounce", "human_review", "alert_candidate", "evidence_commit"]
        assert result["latency"]["estimated_ms"] == pytest.approx(
            sum(x["estimated_ms"] for x in result["trace"]))
        assert result["confirmed_findings"] == 0 and result["auto_confirm"] is False


def test_priority_human_then_abstain_and_both_enqueue():
    orch = MainpathOrchestrator(debounce_frames=1)
    human = orch.process_frame(frame(0, [auto_candidate(), {
        "risk_type": "reagent_management", "status": "partial", "auto_decision_allowed": True,
    }]))
    abstain = orch.process_frame(frame(1, [auto_candidate(), {
        "risk_type": "", "status": "abstain", "auto_decision_allowed": False,
    }], track="t2"))
    clean = orch.process_frame(frame(2, [], track="t3"))
    assert human["frame_decision"] == HUMAN and human["human_review_enqueued"]
    assert abstain["frame_decision"] == ABSTAIN and abstain["human_review_enqueued"]
    assert not abstain["alert_candidate_after_debounce"]
    assert clean["frame_decision"] == NONE and not clean["human_review_enqueued"]
    assert len(orch.snapshot()["human_review_queue"]) == 2


@pytest.mark.parametrize("bad", [None, {"candidates": []},
                                {"timestamp_s": float("nan"), "candidates": []},
                                {"timestamp_s": 0, "candidates": "bad"}])
def test_malformed_frames_fail_closed_and_remain_chained(bad):
    orch = MainpathOrchestrator()
    result = orch.process_frame(bad)
    assert result["frame_decision"] == HUMAN and result["fail_closed"]
    assert result["human_review_enqueued"] and result["confirmed_findings"] == 0
    assert orch.verify()["ok"]


def test_gap_types_and_unknown_types_never_auto_candidate():
    orch = MainpathOrchestrator(debounce_frames=1)
    for index, risk in enumerate(("food_or_drink", "container_bulging", "not_a_rule")):
        result = orch.process_frame(frame(index, [auto_candidate(risk)], track=f"t{index}"))
        assert result["frame_decision"] == HUMAN
        assert not result["alert_candidate_after_debounce"]


def test_rollback_restores_debounce_queue_alerts_and_replay_determinism():
    orch = MainpathOrchestrator(debounce_frames=2)
    first = orch.process_frame(frame(0, [auto_candidate()]))
    orch.process_frame(frame(1, [auto_candidate()]))
    assert len(orch.alert_manager.alerts) == 1
    rollback = orch.rollback_to(0)
    assert rollback["runtime_state_rewound"] is True and rollback["kept"] == 1
    assert orch.alert_manager.alerts == [] and orch.verify()["ok"]
    replayed = orch.process_frame(frame(1, [auto_candidate()]))
    assert replayed["alert_triggered_this_frame"] is True
    assert replayed["alert_candidate"]["alert_id"] == "ALERT-0001"
    assert replayed["record_hash"] != first["record_hash"]
    assert len(orch.ledger) == 2 and orch.verify()["ok"]


def test_rollback_refuses_tampered_prefix_without_state_change():
    orch = MainpathOrchestrator()
    orch.process_frames([frame(0, [auto_candidate()]), frame(1, [auto_candidate()])])
    before = orch.snapshot()
    orch.ledger.entries[0]["record"]["frame_decision"] = NONE
    with pytest.raises(ValueError, match="rollback refused"):
        orch.rollback_to(0)
    assert len(orch._frames) == len(before["frames"])  # state was not rewound


def test_existing_store_accepts_adapter_run_and_reload_verifies(tmp_path):
    orch = MainpathOrchestrator(debounce_frames=1)
    orch.process_frames([frame(0, [auto_candidate()]),
                         frame(1, [{"risk_type": "reagent_management", "status": "partial"}])])
    run = orch.snapshot()
    store = ShadowEvidenceStore(tmp_path / "store")
    assert store.append_run(run)["ok"]
    assert store.append_run(run)["ok"]  # idempotent replay
    reloaded = ShadowEvidenceStore(tmp_path / "store")
    assert reloaded.verify_ledger()["ok"] and reloaded.verify_audit()["ok"]
    assert len(reloaded.export_human_review_queue()) == 1


def test_real_holdout_r785_replay_is_deterministic_zero_alert_and_zero_api():
    frames = holdout_r785_frames()
    assert len(frames) == 71
    assert len({f["track_id"] for f in frames}) == 71  # no false temporal repetition
    first = replay_holdout_r785()
    second = replay_holdout_r785()
    assert first["n_frames"] == 71 and first["audit"]["ok"]
    assert first["summary"]["route_counts"] == second["summary"]["route_counts"]
    assert [f["record_hash"] for f in first["frames"]] == [f["record_hash"] for f in second["frames"]]
    assert first["summary"]["alert_candidates"] == 0
    assert first["replay"]["api_calls"] == 0 and first["replay"]["measured_fps"] is None
    assert sum(first["summary"]["route_counts"].values()) == 71
    assert first["summary"]["estimated_mean_frame_ms"] > 0
    assert first["confirmed_findings"] == 0 and first["auto_confirm_allowed"] is False


def test_module_has_no_network_or_model_client_imports():
    source = (Path(__file__).resolve().parents[1] / "src/mainpath_orchestrator_r788.py").read_text(encoding="utf-8")
    tree = ast.parse(source, filename="mainpath_orchestrator_r788.py")
    assert tree is not None
    forbidden = ("requests", "urllib", "socket", "openai", "anthropic", "wechat")
    assert not any(f"import {name}" in source or f"from {name}" in source for name in forbidden)
    json.dumps(replay_holdout_r785()["summary"], allow_nan=False)

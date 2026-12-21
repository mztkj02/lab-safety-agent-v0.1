"""r896 P2 regressions for audit-review: ORCH-03/04/05, SO-02, HR-01/02, R883-P3-11."""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from autonomous_risk_orchestrator import EvidenceLedger, ShadowRiskOrchestrator  # noqa: E402
from events import EventStore  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402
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


def _finding_for_review(fid: str, qid: str) -> dict:
    return {
        "finding_id": fid, "risk_type": "reagent_management", "status": "uncertain",
        "severity": "high", "confidence": 0.4, "evidence": "x", "needs_human_review": True,
        "mainpath": {"queue_id": qid, "ledger_index": 0, "record_hash": "abc"},
    }


def _make_review_loop(tmp_path: Path, *, two: bool = False):
    store = EventStore(tmp_path / "events.sqlite3")
    findings = [_finding_for_review("f1", "q1")]
    if two:
        findings.append(_finding_for_review("f2", "q2"))
    store.import_report(
        {"sample_id": "s1", "generated_at": "2026-12-21T09:00:00+08:00", "findings": findings},
        report_id="r1",
    )
    loop = HumanReviewLoop(store, project_root=tmp_path, auto_evolve=False, auto_dataset=False)
    for qid in (["q1", "q2"] if two else ["q1"]):
        loop.evidence_store.append_queue_entry(
            {"queue_id": qid, "status": "pending", "frame_id": "f-" + qid}
        )
    events = {e["finding"].get("finding_id"): e["event_id"] for e in store.list_events()}
    return loop, events


# --------------------------------------------------------------------------- ORCH
def test_orch03_same_frame_replay_is_ignored():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    fr = _risk_frame(1, "same")
    first = orch.process_frame(fr)
    second = orch.process_frame(fr)
    assert first["debounce"]["consecutive_risk_frames"] == 1
    assert first["alert_candidate_after_debounce"] is False
    assert second.get("duplicate_ignored") is True
    assert second["debounce"]["consecutive_risk_frames"] == 1
    assert second["alert_candidate_after_debounce"] is False
    assert second["ledger_index"] == first["ledger_index"]
    assert len(orch.ledger) == 1
    assert orch.verify_ledger()["ok"] is True
    # a fresh frame must still be able to complete the debounce (duplicate did not reset it)
    third = orch.process_frame(_risk_frame(2, "fresh"))
    assert third["debounce"]["consecutive_risk_frames"] == 2
    assert third["alert_candidate_after_debounce"] is True
    assert len(orch.ledger) == 2


def test_orch03_replay_after_other_frame_is_still_ignored():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    a = orch.process_frame(_risk_frame(1, "a"))
    orch.process_frame(_risk_frame(2, "b"))
    a2 = orch.process_frame(_risk_frame(1, "a"))
    assert a2.get("duplicate_ignored") is True
    assert a2["ledger_index"] == a["ledger_index"]
    assert len(orch.ledger) == 2


def test_orch04_corrupt_head_does_not_look_like_genesis():
    ledger = EvidenceLedger()
    ledger.append({"frame_id": "f1"})
    assert ledger.head_hash == ledger.entries[-1]["record_hash"]
    ledger.entries[-1]["record_hash"] = None
    v = ledger.verify()
    assert v["ok"] is False and v["head_hash"] is None
    assert ledger.head_hash is None
    assert EvidenceLedger().head_hash == "0" * 64


def test_orch05_camera_track_key_collision_is_escaped():
    orch = ShadowRiskOrchestrator(debounce_frames=2)
    a = orch.process_frame(_risk_frame(1, "fa", cam="a::b", track="c"))
    b = orch.process_frame(_risk_frame(2, "fb", cam="a", track="b::c"))
    assert a["track_key"] != b["track_key"]
    assert len(orch.track_states) == 2
    assert a["debounce"]["consecutive_risk_frames"] == 1
    assert b["debounce"]["consecutive_risk_frames"] == 1
    assert b["alert_candidate_after_debounce"] is False
    # ordinary IDs keep the previous readable key shape (existing tests depend on it)
    c = orch.process_frame(_risk_frame(3, "fc", cam="cam-a", track="ta"))
    assert c["track_key"] == "cam-a::ta"


# --------------------------------------------------------------------------- SO
def test_so02_bare_true_and_missing_reasons_are_not_independent():
    base = RiskFinding(
        risk_type="flammable_near_heat", status="confirmed", severity="high", confidence=0.9,
        evidence="x", rule_id="R1", rule_ids=["R1"], rule_status="confirmed",
        review_verdict="confirmed", needs_human_review=False,
    )
    answer = {"R1": {"verdict": "confirm", "reason": "ok"}}
    for independence in (True, {"independent": True}):
        res = evaluate_second_opinion([base], answer, independence=independence)
        ev = res["evaluations"][0]
        assert ev["independent"] is False, independence
        assert ev["source"] == "second_opinion:non_independent"
        assert res["counts"]["upgrade_blocked"] == 1
        assert res["findings"][0].status == "confirmed"
    ok = evaluate_second_opinion(
        [base], answer, independence={"independent": True, "reasons": ["different provider"]}
    )
    assert ok["evaluations"][0]["independent"] is True
    assert ok["evaluations"][0]["outcome"] == "confirm_maintained"


# --------------------------------------------------------------------------- HR
def test_hr01_undo_allow_previous_effective_review_after_undo(tmp_path):
    loop, events = _make_review_loop(tmp_path)
    ev = events["f1"]
    r1 = loop.submit(ev, "confirm", "alice", "first")
    r2 = loop.submit(ev, "change-types", "alice", "change", risk_type="reagent_management")
    u1 = loop.undo(ev, "bob", "undo change", r2["review_id"])
    assert u1["undone_review_id"] == r2["review_id"]
    assert u1["event"]["status"] == "confirmed"
    # r1 is still effective; the undo row must not make it un-undoable forever.
    u2 = loop.undo(ev, "bob", "undo confirm", r1["review_id"])
    assert u2["undone_review_id"] == r1["review_id"]
    assert u2["event"]["status"] == "uncertain"
    assert loop.verify_evidence()["ok"] is True


def test_hr02_autoevolve_off_undo_restores_shadow_queue(tmp_path):
    loop, events = _make_review_loop(tmp_path)
    ev = events["f1"]
    r = loop.submit(ev, "confirm", "alice", "confirmed")
    assert r["shadow_queue"].get("after_status") == "closed"
    assert [i["status"] for i in loop.evidence_store.export_human_review_queue()] == ["closed"]
    u = loop.undo(ev, "bob", "undo confirm", r["review_id"])
    assert u["shadow_queue"].get("ok") is True
    assert u["shadow_queue"].get("skipped") is not True
    assert [i["status"] for i in loop.evidence_store.export_human_review_queue()] == ["pending"]
    assert u["event"]["status"] == "uncertain"


# ---------------------------------------------------------------- R883-P3-11
def test_p3_11_concurrent_review_queue_anchors_match_mirror_indexes(tmp_path):
    loop, events = _make_review_loop(tmp_path, two=True)
    original_next = loop._next_ledger_index
    entered = threading.Event()
    release = threading.Event()

    def synchronized_next():
        idx = original_next()
        entered.set()
        release.wait(2.0)
        return idx

    loop._next_ledger_index = synchronized_next
    results: list[tuple[str, dict]] = []
    errors: list[BaseException] = []

    def call(ev: str) -> None:
        try:
            results.append((ev, loop.submit(ev, "confirm", "alice", "ok")))
        except BaseException as exc:  # noqa: BLE001 - surface thread failures in the test
            errors.append(exc)

    t1 = threading.Thread(target=call, args=(events["f1"],))
    t1.start()
    assert entered.wait(2.0), "first submit did not reach _next_ledger_index"
    t2 = threading.Thread(target=call, args=(events["f2"],))
    t2.start()
    time.sleep(0.25)  # give the second submit time to reach the predicted-index window
    release.set()
    t1.join(6.0)
    t2.join(6.0)
    assert not t1.is_alive() and not t2.is_alive()
    assert not errors
    assert len(results) == 2

    entries, _ = loop.evidence_store.load_ledger(recover_tail=False)
    anchors = {e.get("queue_id"): e.get("_ledger_head_index")
               for e in loop.evidence_store._queue_events()}
    for _ev, r in results:
        rid = r["review_id"]
        qid = r["shadow_queue"]["queue_id"]
        mirror = next(e for e in entries
                      if e["record"].get("review_id") == rid
                      and e["record"].get("record_type") == "review_action_mirror_r841")
        assert anchors[qid] == mirror["index"], (qid, anchors, mirror["index"])
    assert loop.verify_evidence()["ok"] is True

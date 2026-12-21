"""r870 acceptance tests for the PROPOSED EA-06/07 patch.

r911: the gaps were closed in the mainline (EA-06 via verify_review_bindings auditing
the store_audit hash chain; EA-07 earlier via rollback read-before-write). Both tests
now assert the live mainline behaviour and are ordinary passing tests (no xfail).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from test_evidence_gap_r852 import _confirm, _lines, _write_lines


def test_forged_audit_waiver_rejected_after_proposed_patch(tmp_path):
    root, client, loop, event_id, confirmed = _confirm(tmp_path)
    store = loop.evidence_store
    review_id = confirmed["review_id"]
    _write_lines(store.ledger_path, _lines(store.ledger_path)[:-1])
    forged = {
        "kind": "ledger_rolled_back",
        "time": 0,
        "data": {"removed_review_ids": [review_id]},
        "prev_hash": "0" * 64,
        "record_hash": "f" * 64,
    }
    with store.audit_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(forged, ensure_ascii=False) + "\n")
    assert store.verify_audit()["ok"] is False
    verified = loop.verify_evidence()
    assert verified["ok"] is False
    # r911 mainline surfaces the invalid audit chain from review_bindings (rather than
    # the r870 proposal's top-level audit block); semantically the same fail-closed result.
    assert any(e.get("error") == "audit_hash_mismatch"
               for e in verified.get("review_bindings", {}).get("errors", []))
    assert client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"] is False


def test_queue_read_failure_is_noop_after_proposed_patch(tmp_path):
    from mainpath_orchestrator_r788 import MainpathOrchestrator
    from shadow_evidence_store import ShadowEvidenceStore

    orch = MainpathOrchestrator(debounce_frames=2)

    def frame(ts):
        return {
            "timestamp_s": float(ts),
            "frame_id": f"f{ts}",
            "camera_id": "cam",
            "track_id": "t",
            "candidates": [{"risk_type": "reagent_management", "status": "partial"}],
        }

    orch.process_frames([frame(0), frame(1), frame(2)])
    store = ShadowEvidenceStore(tmp_path / "store")
    assert store.append_run(orch.snapshot())["ok"] is True
    qid = store.export_human_review_queue()[1]["queue_id"]
    assert store.mark_human_review_status(qid, "in_review", "u", "probe", now_s=10)["ok"] is True
    queue_lines = _lines(store.queue_path)
    queue_lines[0] = "NOT JSON"
    _write_lines(store.queue_path, queue_lines)
    ledger_before = store.ledger_path.read_bytes()
    events_before = store.queue_events_path.read_bytes()
    refused = store.rollback_to(0)
    assert refused["ok"] is False and refused["error"].startswith("queue_read_failed:")
    assert store.ledger_path.read_bytes() == ledger_before
    assert store.queue_events_path.read_bytes() == events_before
    assert not (store.backup_dir.exists() and any(store.backup_dir.iterdir()))

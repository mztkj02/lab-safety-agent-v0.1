"""Integration tests for the shadow end-to-end replay loop (synthetic repeated candidate; mock only)."""
import copy, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import shadow_e2e_loop_r759 as e2e  # noqa: E402


def test_e2e_replay_full_loop(tmp_path):
    o = e2e.run_e2e(tmp_path / "store")
    assert o["checks"]["ok"] is True
    assert o["checks"]["mock_only"] is True and o["checks"]["no_auto_confirm"] is True
    assert [d["frame_decision"] for d in o["orchestrator"]["frames"]] == ["risk_candidate", "risk_candidate", "risk_candidate", "human_review"]
    assert [d["alert_triggered_this_frame"] for d in o["orchestrator"]["frames"]] == [False, True, False, False]
    assert o["alert"]["alert_id"] == "ALERT-0001"
    assert o["alert"]["alert_before_ack"]["status"] == "escalated"
    kinds = [x["kind"] for x in o["alert"]["notifications"]]
    assert kinds.count("reminder") == 2 and kinds.count("escalation") == 1
    assert o["alert"]["notifications_sent"] == 3 and all(x.get("mock_only") for x in o["alert"]["notifications"])
    assert o["alert"]["ack"]["ok"] and o["alert"]["resolve"]["ok"]
    assert o["alert"]["tick_after_resolve"]["events"] == []
    assert o["alert"]["summary"]["confirmed_findings"] == 0 and o["alert"]["summary"]["auto_confirm"] is False


def test_persistence_reload_verify_queue_and_rollback(tmp_path):
    o = e2e.run_e2e(tmp_path / "store")
    p = o["persistence"]
    assert p["first_append"]["ok"] and p["reload_verify"]["ok"] and p["reload_audit_verify"]["ok"]
    q = p["queue_after"]; assert len(q) == 1 and q[0]["queue_id"] == "hrq-0001" and q[0]["status"] == "closed"
    assert q[0]["confirmed"] is False and q[0]["confirmed_findings"] == 0 and q[0]["auto_confirm"] is False
    assert p["rollback"]["ok"] and p["rollback"]["kept"] == 2 and Path(p["rollback"]["backup"]).exists()
    assert p["verify_after_rollback"]["ok"] and p["ledger_entries_after_rollback"] == 2


def test_deterministic_and_no_side_effect_on_src(tmp_path):
    o1 = e2e.run_e2e(tmp_path / "a"); o2 = e2e.run_e2e(tmp_path / "b")
    keys = ("frame_decision", "alert_triggered_this_frame")
    a = [[d[k] for k in keys] for d in o1["orchestrator"]["frames"]]
    b = [[d[k] for k in keys] for d in o2["orchestrator"]["frames"]]
    assert a == b
    assert [x["kind"] for x in o1["alert"]["notifications"]] == [x["kind"] for x in o2["alert"]["notifications"]]
    assert o1["orchestrator"]["policy_hash"] == o2["orchestrator"]["policy_hash"]
    # no module mutates a "confirmed" state anywhere in returned replay
    assert o1["checks"]["no_auto_confirm"] and o1["alert"]["summary"]["confirmed_findings"] == 0


def test_human_review_events_append_only_and_reload(tmp_path):
    d = tmp_path / "store"; o = e2e.run_e2e(d)
    from shadow_evidence_store import ShadowEvidenceStore
    s = ShadowEvidenceStore(d)
    # r841: rollback_to(1) now rewinds the shadow queue/flags together with the ledger.
    # The only queue item belongs to the human_review frame at ledger index 3 (beyond the
    # cut), and its in_review/closed marks were anchored to the old head, so both the
    # queue entry and its status events are dropped -> consistent with the kept ledger.
    q = s.export_human_review_queue(); assert q == []
    ev = s._queue_events(); assert ev == []
    assert s.verify_ledger()["ok"] and s.verify_audit()["ok"]
    v = s.verify_ledger(); assert v["n_records"] == 2  # after rollback to prefix 1

"""Tests for local shadow evidence + human-review-queue JSONL store (prototype)."""
import copy, json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from autonomous_risk_orchestrator import orchestrate  # noqa: E402
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402


def rec(ts, fid):
    return {"timestamp_s": ts, "frame_id": fid, "camera_id": "cam", "track_id": "t1",
            "candidates": [{"risk_type": "reagent_management"}]}  # missing fields -> human_review


def run3():
    return orchestrate([rec(0.0, "f0"), rec(1.0, "f1"), rec(2.0, "f2")])


def test_append_run_roundtrip(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); run = run3()
    r = s.append_run(run)
    assert r["ok"] and r["ledger"]["added"] == 3 and r["queue"]["added"] == 3
    led, info = s.load_ledger(); assert len(led) == 3 and not info["torn_tail_recovered"]
    v = s.verify_ledger(); assert v["ok"] and v["n_records"] == 3
    q = s.export_human_review_queue(); assert len(q) == 3 and all(x["status"] == "pending" for x in q)


def test_append_run_idempotent(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); run = run3()
    s.append_run(run); r2 = s.append_run(run)
    assert r2["ok"] and r2["ledger"]["added"] == 0 and r2["ledger"]["idempotent"] == 3
    assert r2["queue"]["added"] == 0 and r2["queue"]["idempotent"] == 3
    assert len(s.load_ledger()[0]) == 3 and len(s.export_human_review_queue()) == 3


def test_append_ledger_entry_rejects_bad_hash_or_prev(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); run = run3(); e = run["ledger"][0]
    bad = copy.deepcopy(e); bad["record"]["frame_decision"] = "suppressed"
    r = s.append_ledger_entry(bad); assert r["ok"] is False and r["error"] == "record_hash_mismatch"
    bad2 = copy.deepcopy(e); bad2["prev_hash"] = "f" * 64
    r2 = s.append_ledger_entry(bad2); assert r2["ok"] is False and "prev_hash" in r2["error"]


def test_tamper_field_detected(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); s.append_run(run3())
    lines = s.ledger_path.read_text(encoding="utf-8").splitlines()
    obj = json.loads(lines[1]); obj["record"]["frame_decision"] = "suppressed"; lines[1] = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    s.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    v = s.verify_ledger(); assert v["ok"] is False and v["first_bad_index"] == 1


def test_reorder_or_delete_detected(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); s.append_run(run3())
    lines = s.ledger_path.read_text(encoding="utf-8").splitlines()
    s.ledger_path.write_text("\n".join([lines[1], lines[0], lines[2]]) + "\n", encoding="utf-8")
    assert s.verify_ledger()["ok"] is False
    s2 = ShadowEvidenceStore(tmp_path / "store2"); s2.append_run(run3())
    l2 = s2.ledger_path.read_text(encoding="utf-8").splitlines(); s2.ledger_path.write_text("\n".join([l2[0], l2[2]]) + "\n", encoding="utf-8")
    assert s2.verify_ledger()["ok"] is False


def test_torn_tail_quarantined_and_verified(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); s.append_run(run3())
    with s.ledger_path.open("a", encoding="utf-8") as fh:
        fh.write('{"index":3,"prev_hash":"abc","record":{"trunc')
    led, info = s.load_ledger(recover_tail=True)
    assert len(led) == 3 and info["torn_tail_recovered"] and Path(info["quarantine_file"]).exists()
    assert s.verify_ledger()["ok"] is True
    assert s.ledger_path.read_text(encoding="utf-8").count("\n") == 3


def test_rollback_to_prefix_with_backup_and_audit(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); s.append_run(run3())
    r = s.rollback_to(0)
    assert r["ok"] and r["kept"] == 1 and Path(r["backup"]).exists() and r["verify"]["ok"]
    led, _ = s.load_ledger(); assert len(led) == 1 and led[0]["index"] == 0
    # backup preserves original 3 lines
    assert len(Path(r["backup"]).read_text(encoding="utf-8").splitlines()) == 3
    assert s.verify_audit()["ok"] is True
    assert s.rollback_to(99)["ok"] is False and s.rollback_to(-2)["ok"] is False


def test_human_review_status_events_append_only(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); s.append_run(run3())
    qid = s.export_human_review_queue()[0]["queue_id"]
    assert s.mark_human_review_status(qid, "in_review", "human-A", "checking", now_s=10)["ok"]
    assert s.mark_human_review_status(qid, "closed", "human-A", "false alarm", now_s=20)["ok"]
    q = s.export_human_review_queue()[0]
    assert q["status"] == "closed" and q["reviewer"] == "human-A" and q["review_note"] == "false alarm"
    assert q["confirmed"] is False and q["confirmed_findings"] == 0 and q["auto_confirm"] is False
    events = s._queue_events(); assert [e["status"] for e in events] == ["in_review", "closed"]


def test_human_review_status_invalid_inputs(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); s.append_run(run3()); qid = s.export_human_review_queue()[0]["queue_id"]
    assert s.mark_human_review_status(qid, "confirmed", "u")["ok"] is False
    assert s.mark_human_review_status("nope", "closed", "u")["ok"] is False
    assert s.mark_human_review_status(qid, "closed", "")["ok"] is False


def test_append_frame_result_convenience(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); run = run3(); fr = run["frames"][0]
    r = s.append_frame_result(fr); assert r["ok"] and not r.get("noop")
    r2 = s.append_frame_result(fr); assert r2["ok"] and r2["idempotent"]
    assert len(s.export_human_review_queue()) == 1
    # non human-review frame noop
    fr2 = copy.deepcopy(fr); fr2["human_review_enqueued"] = False
    assert s.append_frame_result(fr2).get("noop") is True


def test_inputs_not_mutated_and_no_autoconfirm(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); run = run3(); before = copy.deepcopy(run)
    s.append_run(run); assert run == before
    q = s.export_human_review_queue(); led, _ = s.load_ledger()
    assert all(x["confirmed"] is False and x["confirmed_findings"] == 0 and x["auto_confirm"] is False for x in q)
    assert all(e["record"]["confirmed_findings"] == 0 and e["record"]["auto_confirm"] is False for e in led)
    sm = s.summary(); assert sm["confirmed_findings"] == 0 and sm["auto_confirm"] is False and sm["shadow_only"] is True
    assert sm["human_review_items"] == 3


def test_audit_tamper_detected(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store"); s.append_run(run3())
    assert s.verify_audit()["ok"] is True
    lines = s.audit_path.read_text(encoding="utf-8").splitlines()
    o = json.loads(lines[0]); o["data"]["index"] = 999; lines[0] = json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    s.audit_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert s.verify_audit()["ok"] is False


def test_malformed_inputs_fail_closed(tmp_path):
    s = ShadowEvidenceStore(tmp_path / "store")
    assert s.append_run(None)["ok"] is False
    assert s.append_ledger_entry("bad")["ok"] is False
    assert s.append_queue_entry({})["ok"] is False
    assert s.append_frame_result(None)["ok"] is False
    # corrupt middle line -> verify fails closed (no silent recovery of non-tail)
    s.append_run(run3())
    lines = s.ledger_path.read_text(encoding="utf-8").splitlines()
    s.ledger_path.write_text(lines[0] + "\nNOT JSON\n" + lines[2] + "\n", encoding="utf-8")
    assert s.verify_ledger()["ok"] is False

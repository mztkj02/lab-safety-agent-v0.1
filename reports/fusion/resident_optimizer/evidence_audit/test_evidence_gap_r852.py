"""r852 evidence-audit: independent follow-up on r841 mirror bindings + EA-01/02 fixes.

Disposable tmp project roots only; no live server/HTTP calls. EA-05 (DB anchor
against double-tail truncation) and EA-06 (audit-chain-verified rollback waiver)
were fixed in r911; EA-07 already passes after the r896 P2 store fix (r920).
No strict xfails remain in this file.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
for _path in (str(ROOT / "src"), str(ROOT / "app")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from autonomous_risk_orchestrator import GENESIS_HASH, compute_record_hash  # noqa: E402
from mainpath_orchestrator_r788 import MainpathOrchestrator  # noqa: E402
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402

pytest.importorskip("flask")
from server import create_app  # noqa: E402


def _finding():
    return {
        "finding_id": "stable",
        "risk_type": "reagent_management",
        "status": "uncertain",
        "severity": "high",
        "confidence": 0.4,
        "evidence": "台面试剂未归位，标签不清",
        "recommendation": "现场核对并归位",
    }


def _make_project(tmp_path):
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text("ok", encoding="utf-8")
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    session = root / "reports" / "sessions" / "s1"
    session.mkdir(parents=True, exist_ok=True)
    report = {
        "sample_id": "s1",
        "generated_at": "2026-12-21T09:00:00+08:00",
        "findings": [_finding()],
    }
    (session / "s1_report.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return root


def _confirm(tmp_path):
    root = _make_project(tmp_path)
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    queue = client.get("/api/events/review-queue?limit=100").get_json()
    event_id = queue["events"][0]["event_id"]
    response = client.post(
        f"/api/events/{event_id}/confirm", json={"reviewer": "张三", "review_note": "确认"}
    )
    assert response.status_code == 200
    return root, client, loop, event_id, response.get_json()


def _lines(path):
    return path.read_text(encoding="utf-8").splitlines()


def _write_lines(path, lines):
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def test_r841_positive_mirror_hash_chain_and_live_row_binding(tmp_path):
    root, client, loop, event_id, confirmed = _confirm(tmp_path)
    store = loop.evidence_store
    entries = store.load_ledger()[0]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["index"] == 0 and entry["record"]["seq"] == 0
    assert entry["prev_hash"] == GENESIS_HASH
    assert entry["record_hash"] == compute_record_hash(GENESIS_HASH, entry["record"])
    assert entry["record"]["record_type"] == "review_action_mirror_r841"
    assert entry["record"]["review_id"] == confirmed["review_id"]
    assert entry["record"]["event_id"] == event_id
    verified = loop.verify_evidence()
    assert verified["ok"] is True, verified.get("errors")
    rb = verified["review_bindings"]
    assert rb["ok"] is True and rb["review_mirrors"] == 1 and rb["events_covered"] == 1
    assert rb["coverage"]["actions_covered"] == 1 and rb["coverage"]["missing_mirrors"] == []
    assert client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"] is True
    assert store.verify_audit()["ok"] is True

    # A modified mirror record must not pass the plain hash-chain verifier.
    bad_lines = _lines(store.ledger_path)
    bad_record = json.loads(bad_lines[0])
    bad_record["record"]["after_status"] = "spoofed"
    bad_lines[0] = json.dumps(bad_record, ensure_ascii=False, separators=(",", ":"))
    _write_lines(store.ledger_path, bad_lines)
    bad = loop.verify_evidence()
    assert bad["ok"] is False and bad["first_bad_index"] == 0
    assert any(e["error"] == "record_hash_mismatch" for e in bad.get("errors", []))


def test_r831_ea01_fix_refuses_tampered_ledger_without_mutation_or_backup(tmp_path):
    orch = MainpathOrchestrator(debounce_frames=2)

    def frame(ts, status="partial"):
        return {
            "timestamp_s": float(ts),
            "frame_id": f"f{ts}",
            "camera_id": "cam",
            "track_id": "t",
            "candidates": [
                {
                    "risk_type": "reagent_management",
                    "source": "r852-guard",
                    "status": status,
                    "auto_decision_allowed": False,
                    "evidence": {"probe": ts},
                }
            ],
        }

    orch.process_frames([frame(0), frame(1), frame(2)])
    store = ShadowEvidenceStore(tmp_path / "store")
    assert store.append_run(orch.snapshot())["ok"] is True
    queue_before = store.queue_path.read_bytes()
    events_before = store.queue_events_path.read_bytes()
    lines = _lines(store.ledger_path)
    entry = json.loads(lines[1])
    entry["record"]["frame_decision"] = "no_candidate"
    lines[1] = json.dumps(entry, ensure_ascii=False, separators=(",", ":"))
    _write_lines(store.ledger_path, lines)
    ledger_before = store.ledger_path.read_bytes()
    bad = store.verify_ledger()
    assert bad["ok"] is False and bad["first_bad_index"] == 1

    refused = store.rollback_to(1)
    assert refused["ok"] is False and refused["error"] == "ledger_verify_failed"
    assert refused["verify"]["ok"] is False and refused["verify"]["first_bad_index"] == 1
    assert store.ledger_path.read_bytes() == ledger_before
    assert store.queue_path.read_bytes() == queue_before
    assert store.queue_events_path.read_bytes() == events_before
    assert not (store.backup_dir.exists() and any(store.backup_dir.iterdir()))
    assert store.verify_audit()["ok"] is True


def test_r831_ea02_fix_successive_same_millisecond_backups_stay_distinct(tmp_path, monkeypatch):
    import shadow_evidence_store as store_module

    orch = MainpathOrchestrator(debounce_frames=2)
    human_frame = {
        "timestamp_s": 0.0,
        "frame_id": "f0",
        "camera_id": "cam",
        "track_id": "t",
        "candidates": [{"risk_type": "reagent_management", "status": "partial"}],
    }
    orch.process_frames([human_frame, {**human_frame, "timestamp_s": 1.0, "frame_id": "f1"},
                         {**human_frame, "timestamp_s": 2.0, "frame_id": "f2"}])
    store = ShadowEvidenceStore(tmp_path / "store")
    assert store.append_run(orch.snapshot())["ok"] is True
    monkeypatch.setattr(store_module.time, "time", lambda: 1700000000.123)

    first = store.rollback_to(2)
    assert first["ok"] is True and first["kept"] == 3
    first_path = Path(first["backup"])
    first_bytes = first_path.read_bytes()
    assert len(first_bytes.splitlines()) == 3
    second = store.rollback_to(1)
    assert second["ok"] is True and second["kept"] == 2
    second_path = Path(second["backup"])
    second_bytes = second_path.read_bytes()
    third = store.rollback_to(0)
    assert third["ok"] is True and third["kept"] == 1
    third_path = Path(third["backup"])
    assert len({first_path, second_path, third_path}) == 3
    assert first_path.read_bytes() == first_bytes and len(first_bytes.splitlines()) == 3
    # Every backup captures the full ledger as it was immediately before that call.
    assert second_path.read_bytes() == second_bytes and len(second_bytes.splitlines()) == 3
    assert len(third_path.read_bytes().splitlines()) == 2
    assert store.verify_ledger()["ok"] is True and store.verify_audit()["ok"] is True


# r911: EA-05 fixed — the live events DB carries an evidence_review_anchors row, so
# truncating both local tails still leaves the missing mirror detectable.
def test_g2_detects_tail_truncation_of_ledger_and_audit_together(tmp_path):
    root, client, loop, event_id, confirmed = _confirm(tmp_path)
    store = loop.evidence_store
    assert loop.verify_evidence()["ok"] is True
    ledger_lines = _lines(store.ledger_path)
    audit_rows = [json.loads(line) for line in _lines(store.audit_path)]
    mirror_at = next(i for i, row in enumerate(audit_rows) if row["kind"] == "review_mirror_appended")
    _write_lines(store.ledger_path, ledger_lines[:-1])  # remove mirror, remaining prefix still valid
    _write_lines(
        store.audit_path,
        [json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in audit_rows[:mirror_at]],
    )
    # A truncated prefix can still be internally hash-valid; the DB-side anchor is what
    # makes the disappeared confirmed-review mirror visible to both verifier entry points.
    assert store.verify_audit()["ok"] is True
    assert client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"] is False
    assert loop.verify_evidence()["ok"] is False, (
        "confirmed review remains effective in events.sqlite3 but its mirror disappeared; "
        "DB anchor must make verify_evidence report the missing mirror"
    )


# r911: EA-06 fixed — verify_evidence validates the audit chain before honoring waivers.
def test_g2_verify_evidence_rejects_forged_audit_rollback_waiver(tmp_path):
    root, client, loop, event_id, confirmed = _confirm(tmp_path)
    store = loop.evidence_store
    review_id = confirmed["review_id"]
    _write_lines(store.ledger_path, _lines(store.ledger_path)[:-1])  # valid truncated chain, no mirror
    forged = {
        "kind": "ledger_rolled_back",
        "time": 0,
        "data": {"removed_review_ids": [review_id]},
        "prev_hash": "0" * 64,
        "record_hash": "f" * 64,
    }
    with store.audit_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(forged, ensure_ascii=False) + "\n")
    assert store.verify_audit()["ok"] is False  # the forged row is detectable here...
    verified = loop.verify_evidence()
    assert verified.get("review_bindings", {}).get("coverage", {}).get("rolled_back_by_store") == 1
    assert any(e.get("error") == "audit_hash_mismatch"
               for e in verified.get("review_bindings", {}).get("errors", []))
    assert client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"] is False
    assert verified["ok"] is False, (
        "verify_evidence reported ok=True without checking the audit chain that grants the waiver"
    )


# r920: EA-07 fixed in the working tree (r896 P2 W3-SH-02; shadow_evidence_store.py 01:52).
# Was a strict xfail in r852; the assertions below are unchanged.
def test_shadow_rollback_queue_read_failure_leaves_ledger_unchanged(tmp_path):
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
    assert store.ledger_path.read_bytes() == ledger_before, (
        "rollback returned ok=False but had already truncated the ledger from 3 entries to 1"
    )
    assert store.queue_events_path.read_bytes() == events_before
    assert not (store.backup_dir.exists() and any(store.backup_dir.iterdir()))

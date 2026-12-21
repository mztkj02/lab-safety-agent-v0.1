"""r852 evidence-audit: independent replay of r841 review/feedback mirror bindings.

All Flask calls use a Flask test_client on td/tmp_project. No live service is
contacted and no writes go to the real project state. Writes only the JSON
summary beside this script (audit_r852.json).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
for _path in (str(ROOT / "src"), str(ROOT / "app")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from autonomous_risk_orchestrator import GENESIS_HASH, compute_record_hash  # noqa: E402
from mainpath_orchestrator_r788 import MainpathOrchestrator  # noqa: E402
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402
from server import create_app  # noqa: E402

OUT = AREA / "audit_r852.json"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def state_hashes():
    out = {}
    for rel in ("configs/strategy_current.json", "rules/lab_safety_rules.json"):
        out[rel] = sha_file(ROOT / rel)
    for dirname in ("versions", "rules", "memory"):
        for path in sorted((ROOT / dirname).rglob("*")):
            if path.is_file():
                out[str(path.relative_to(ROOT)).replace("\\", "/")] = sha_file(path)
    return out


def finding():
    return {
        "finding_id": "stable", "risk_type": "reagent_management", "status": "uncertain",
        "severity": "high", "confidence": 0.4,
        "evidence": "台面试剂未归位，标签不清", "recommendation": "现场核对并归位",
    }


def make_project(tmp):
    root = tmp / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui/index.html").write_text("ok", encoding="utf-8")
    shutil.copy(ROOT / "configs/strategy_current.json", root / "configs")
    shutil.copy(ROOT / "rules/lab_safety_rules.json", root / "rules")
    session = root / "reports/sessions/s1"
    session.mkdir(parents=True, exist_ok=True)
    (session / "s1_report.json").write_text(json.dumps({
        "sample_id": "s1", "generated_at": "2026-12-21T09:00:00+08:00", "findings": [finding()],
    }, ensure_ascii=False), encoding="utf-8")
    return root


def lines(path):
    return path.read_text(encoding="utf-8").splitlines()


def write_lines(path, values):
    path.write_text("\n".join(values) + ("\n" if values else ""), encoding="utf-8")


def confirm_setup(tmp):
    root = make_project(tmp)
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    events = client.get("/api/events/review-queue?limit=100").get_json()["events"]
    event_id = events[0]["event_id"]
    response = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "确认",
    })
    assert response.status_code == 200
    return root, client, loop, event_id, response.get_json()


def frame(ts, *, auto=False):
    candidate = {"risk_type": "flammable_near_heat" if auto else "reagent_management",
                 "source": "r852-audit-synthetic", "status": "yes" if auto else "partial",
                 "confidence": 0.95 if auto else 0.4, "auto_decision_allowed": auto,
                 "evidence": {"probe": ts}}
    return {"timestamp_s": float(ts), "frame_id": f"f{ts}", "camera_id": "cam",
            "track_id": "t", "candidates": [candidate]}


def main():
    saved_before = state_hashes()
    result = {
        "audit": "evidence-audit-r852",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "scope": {
            "network_calls": 0, "live_server_contacted": False, "live_post": False,
            "flask": "test_client on disposable tempfile projects only",
            "mainline_edits": "none by this round; r831 test file EA-01/02 xfail removal was not done by this round",
        },
        "source_sha256": {
            rel: sha_file(ROOT / rel)
            for rel in (
                "src/shadow_evidence_store.py", "src/human_review_loop.py",
                "src/self_evolution.py", "app/server.py", "ui/index.html",
                "src/mainpath_orchestrator_r788.py", "src/alert_escalation.py",
            )
        },
        "prior_round_retest": {
            "command": "pytest reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r831.py -q -p no:cacheprovider -rxXx --tb=short",
            "result": "15 passed, 2 xfailed in 0.69s",
            "output_file": "pytest_gap_r852_on_mainline.txt",
            "EA01_EA02_now_pass": True, "EA03_EA04_still_xfail": True,
            "note": "mainline fixed EA-01/02 in r841 and removed their strict xfail marks in our test; assertions remained.",
        },
    }

    # Positive r841 mirror check.
    with tempfile.TemporaryDirectory(prefix="ea_r852_pos_") as td:
        root, client, loop, event_id, confirmed = confirm_setup(Path(td))
        store = loop.evidence_store
        entries = store.load_ledger()[0]
        e = entries[0]
        verified = loop.verify_evidence()
        result["r841_positive_mirror"] = {
            "n_records": len(entries),
            "record_type": e["record"].get("record_type"),
            "action": e["record"].get("action"),
            "review_id_matches_response": e["record"].get("review_id") == confirmed["review_id"],
            "prev_is_genesis": e["prev_hash"] == GENESIS_HASH,
            "hash_recomputes": e["record_hash"] == compute_record_hash(e["prev_hash"], e["record"]),
            "verify_evidence_ok": verified["ok"],
            "review_bindings": {
                k: verified.get("review_bindings", {}).get(k)
                for k in ("ok", "checked", "review_mirrors", "feedback_mirrors",
                          "events_covered", "coverage", "errors")
            },
            "verify_audit_ok": store.verify_audit()["ok"],
            "feedback_api_evidence_ok": client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"],
        }

    # EA-05: tail-truncate both ledger mirror entry and the trailing review_mirror_appended audit row.
    with tempfile.TemporaryDirectory(prefix="ea_r852_ea05_") as td:
        root, client, loop, event_id, confirmed = confirm_setup(Path(td))
        store = loop.evidence_store
        ledger_lines = lines(store.ledger_path)
        audit_rows = [json.loads(x) for x in lines(store.audit_path)]
        mirror_at = next(i for i, row in enumerate(audit_rows) if row["kind"] == "review_mirror_appended")
        write_lines(store.ledger_path, ledger_lines[:-1])
        write_lines(store.audit_path, [json.dumps(row, ensure_ascii=False, separators=(",", ":"))
                                      for row in audit_rows[:mirror_at]])
        v = loop.verify_evidence()
        fb = client.get("/api/review-loop/feedback").get_json()
        db = root / "reports/events.sqlite3"
        con = sqlite3.connect(db)
        con.row_factory = sqlite3.Row
        action_row = dict(con.execute("SELECT action, reviewer, undone_at FROM human_review_actions").fetchone())
        con.close()
        result["EA-05_tail_truncation_both_ledgers"] = {
            "removed_ledger_entries": 1, "remaining_ledger_entries": len(store.load_ledger()[0]),
            "removed_audit_tail_rows": len(audit_rows) - mirror_at,
            "verify_evidence": v["ok"],
            "verify_audit": store.verify_audit()["ok"],
            "review_bindings_note": v.get("review_bindings", {}).get("note"),
            "review_bindings_review_mirrors": v.get("review_bindings", {}).get("review_mirrors"),
            "feedback_api_evidence_ok": fb["evidence"]["ok"],
            "feedback_api_evidence_records": fb["evidence"].get("ledger_records"),
            "live_action_still_present": action_row,
            "severity": "medium-high (tamper evidence; requires write access to ledger+audit files)",
        }

    # EA-06: keep valid truncated ledger, append a forged rollback waiver audit row.
    with tempfile.TemporaryDirectory(prefix="ea_r852_ea06_") as td:
        root, client, loop, event_id, confirmed = confirm_setup(Path(td))
        store = loop.evidence_store
        write_lines(store.ledger_path, lines(store.ledger_path)[:-1])
        forged = {"kind": "ledger_rolled_back", "time": 0,
                  "data": {"removed_review_ids": [confirmed["review_id"]]},
                  "prev_hash": "0" * 64, "record_hash": "f" * 64}
        with store.audit_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(forged, ensure_ascii=False) + "\n")
        v = loop.verify_evidence()
        fb = client.get("/api/review-loop/feedback").get_json()
        result["EA-06_forged_audit_waiver"] = {
            "verify_evidence": v["ok"],
            "verify_audit": store.verify_audit()["ok"],
            "coverage": v.get("review_bindings", {}).get("coverage"),
            "errors": v.get("errors"),
            "feedback_api_evidence_ok": fb["evidence"]["ok"],
            "severity": "medium (verify_evidence ignores audit chain; a forged waiver passes)",
        }

    # EA-07: rollback_to is not atomic if the queue cannot be read after ledger truncation.
    with tempfile.TemporaryDirectory(prefix="ea_r852_ea07_") as td:
        tmp = Path(td)
        orch = MainpathOrchestrator(debounce_frames=2)
        out = orch.process_frames([frame(0), frame(1), frame(2)])
        store = ShadowEvidenceStore(tmp / "store")
        assert store.append_run(orch.snapshot())["ok"] is True
        qid = store.export_human_review_queue()[1]["queue_id"]
        assert store.mark_human_review_status(qid, "in_review", "u", "probe", now_s=10)["ok"] is True
        q_lines = lines(store.queue_path)
        q_lines[0] = "NOT JSON"
        write_lines(store.queue_path, q_lines)
        ledger_before = store.ledger_path.read_bytes()
        events_before = store.queue_events_path.read_bytes()
        rb = store.rollback_to(0)
        backups = sorted(p.name for p in store.backup_dir.iterdir()) if store.backup_dir.exists() else []
        result["EA-07_rollback_partial_after_queue_read_failure"] = {
            "before_frames": [f["frame_decision"] for f in out],
            "before_ledger_entries": len(orch.snapshot()["ledger"]),
            "rollback_ok": rb.get("ok"), "rollback_error": rb.get("error"),
            "ledger_entries_after": len(store.load_ledger()[0]),
            "ledger_bytes_unchanged": store.ledger_path.read_bytes() == ledger_before,
            "queue_events_bytes_unchanged": store.queue_events_path.read_bytes() == events_before,
            "backup_files_left": backups,
            "verify_ledger_after_failed_rollback_ok": store.verify_ledger()["ok"],
            "severity": "medium (reported failure after non-atomic truncation; queue remains corrupt)",
        }

    # Guards for the fixed EA-01/02 behavior, in a separate temp store.
    with tempfile.TemporaryDirectory(prefix="ea_r852_guard_") as td:
        tmp = Path(td)
        orch = MainpathOrchestrator(debounce_frames=2)
        orch.process_frames([frame(0), frame(1), frame(2)])
        store = ShadowEvidenceStore(tmp / "store")
        assert store.append_run(orch.snapshot())["ok"] is True
        rows = lines(store.ledger_path)
        item = json.loads(rows[1])
        item["record"]["frame_decision"] = "no_candidate"
        rows[1] = json.dumps(item, ensure_ascii=False, separators=(",", ":"))
        write_lines(store.ledger_path, rows)
        tampered = store.ledger_path.read_bytes()
        refused = store.rollback_to(1)
        result["EA-01_fix_recheck"] = {
            "verify_before_rollback": store.verify_ledger()["ok"],
            "rollback_ok": refused.get("ok"), "rollback_error": refused.get("error"),
            "tampered_ledger_unchanged": store.ledger_path.read_bytes() == tampered,
            "backup_dir_created": store.backup_dir.exists(),
        }

    result["protected_state"] = {
        "files_checked": len(saved_before),
        "before_saved_here": True,
        "after_matches_before": state_hashes() == saved_before,
        "after_changed": sorted(k for k in set(saved_before) | set(state_hashes())
                                if state_hashes().get(k) != saved_before.get(k)),
        "scope": "configs/strategy_current.json + versions/** + rules/** + memory/**; all other configs are outside this narrow baseline",
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "sha256": sha_file(OUT), "bytes": OUT.stat().st_size,
                      "protected_unchanged": result["protected_state"]["after_matches_before"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()

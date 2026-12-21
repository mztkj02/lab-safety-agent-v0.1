"""r920: verify late r896 P2 fixes (EA-07/EA-10 now pass) and re-check open ones.

All app/store tests use TemporaryDirectory; no model/network/live service.
Reuses the stable helper functions from audit_r910.py in this directory.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
if str(AREA) not in sys.path:
    sys.path.insert(0, str(AREA))
import audit_r910 as a910  # noqa: E402
from mainpath_orchestrator_r788 import MainpathOrchestrator  # noqa: E402
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402

OUT = AREA / "audit_r920.json"


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    guarded = (
        "src/shadow_evidence_store.py", "src/human_review_loop.py",
        "src/mainpath_wiring_r884.py", "src/mainpath_orchestrator_r788.py",
        "src/alert_escalation.py", "app/server.py", "ui/index.html",
        "configs/strategy_current.json", "rules/lab_safety_rules.json",
    )
    h0 = {r: sha_file(ROOT / r) for r in guarded}
    result = {
        "audit": "evidence-audit-r920",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "scope": {"network_calls": 0, "live_server_contacted": False,
                  "method": "temp projects/store only; fake pipeline pool; distinct frame bytes"},
        "source_sha256": h0,
        "git_head": __import__("subprocess").check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True, encoding="utf-8"
        ).strip(),
        "note": "HEAD fc97d37; verification is against the current working tree incl. late r896 P2 edits",
    }

    # EA-07 (was r852 xfail) -> check pre-read failure is zero-mutation now.
    with tempfile.TemporaryDirectory(prefix="ea_r920_ea07_") as td:
        tmp = Path(td)
        orch = MainpathOrchestrator(debounce_frames=2)

        def frame(ts):
            return {"timestamp_s": float(ts), "frame_id": f"f{ts}", "camera_id": "cam",
                    "track_id": "t",
                    "candidates": [{"risk_type": "reagent_management", "status": "partial"}]}

        orch.process_frames([frame(0), frame(1), frame(2)])
        store = ShadowEvidenceStore(tmp / "store")
        assert store.append_run(orch.snapshot())["ok"] is True
        qid = store.export_human_review_queue()[1]["queue_id"]
        assert store.mark_human_review_status(qid, "in_review", "u", "probe", now_s=10)["ok"] is True
        qlines = store.queue_path.read_text(encoding="utf-8").splitlines()
        qlines[0] = "NOT JSON"
        store.queue_path.write_text("\n".join(qlines) + "\n", encoding="utf-8")
        before_ledger = store.ledger_path.read_bytes()
        before_ev = store.queue_events_path.read_bytes()
        before_q = store.queue_path.read_bytes()
        refused = store.rollback_to(0)
        result["EA07_fixed"] = {
            "rollback_ok": refused.get("ok"), "rollback_error": refused.get("error"),
            "ledger_bytes_unchanged": store.ledger_path.read_bytes() == before_ledger,
            "ledger_lines": len(store.ledger_path.read_text(encoding="utf-8").splitlines()),
            "queue_events_unchanged": store.queue_events_path.read_bytes() == before_ev,
            "corrupt_queue_left_untouched": store.queue_path.read_bytes() == before_q,
            "backup_dir_exists": store.backup_dir.exists(),
            "backup_files": sorted(p.name for p in store.backup_dir.iterdir()) if store.backup_dir.exists() else [],
            "verify_ledger_after": store.verify_ledger(verify_bindings=False).get("ok"),
        }

    # EA-10 (was r900 xfail) -> verify must fail read-only on corrupt tail.
    with tempfile.TemporaryDirectory(prefix="ea_r920_ea10_") as td:
        proj, app, client = a910.online(Path(td))
        a910.two_auto(client)
        lp = proj / "reports/review_ledger/ledger.jsonl"
        lines = lp.read_text(encoding="utf-8").splitlines()
        lp.write_text("\n".join(lines[:-1] + [lines[-1][: len(lines[-1]) // 2]]) + "\n", encoding="utf-8")
        before = lp.read_bytes()
        resp = client.get("/api/evidence/verify")
        j = resp.get_json()
        after = lp.read_bytes()
        qdir = proj / "reports/review_ledger/quarantine"
        result["EA10_fixed"] = {
            "http_status": resp.status_code, "verify_ok": j.get("ok"),
            "verify_error": j.get("error"), "verify_n_records": j.get("n_records"),
            "verify_read_only": j.get("read_only"),
            "ledger_bytes_unchanged": after == before, "bytes_before_after": [len(before), len(after)],
            "ledger_lines_after": len(after.splitlines()),
            "quarantine_created_files": sorted(p.name for p in qdir.iterdir()) if qdir.exists() else [],
            "second_get_ok": client.get("/api/evidence/verify").get_json().get("ok"),
        }

    # EA-08 still open on current tree.
    with tempfile.TemporaryDirectory(prefix="ea_r920_ea08_") as td:
        tmp = Path(td)
        proj, app, client = a910.online(tmp / "tamper")
        a910.two_auto(client)
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        original = json.loads(ap.read_text(encoding="utf-8").splitlines()[0])
        row = copy.deepcopy(original)
        row.update({"risk_types": ["forged_risk"], "status": "confirmed_by_tamper", "confirmed": True})
        ap.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        served = client.get("/api/alerts").get_json()
        vt = client.get("/api/evidence/verify").get_json()
        proj2, app2, client2 = a910.online(tmp / "delete")
        a910.two_auto(client2)
        (proj2 / "reports/alerts_r884/alerts.jsonl").write_text("", encoding="utf-8")
        vd = client2.get("/api/evidence/verify").get_json()
        entries, _ = app.config["REVIEW_LOOP"].evidence_store.load_ledger()
        result["EA08_still_open"] = {
            "tampered_served": {k: served["alerts"][0].get(k) for k in ("alert_id", "risk_types", "status", "confirmed", "auto_confirm", "shadow_only")},
            "verify_after_tamper": {"ok": vt.get("ok"), "n_records": vt.get("n_records"), "errors": vt.get("errors")},
            "ledger_alert": entries[-1]["record"].get("alert"),
            "deleted_alert_row": {"alerts_count": client2.get("/api/alerts").get_json().get("count"), "verify_ok": vd.get("ok"), "n_records": vd.get("n_records")},
        }

    # EA-09 still open on current tree.
    with tempfile.TemporaryDirectory(prefix="ea_r920_ea09_") as td:
        proj, app, client = a910.online(Path(td))
        _d1, d2 = a910.two_auto(client)
        store = app.config["REVIEW_LOOP"].evidence_store
        old_id = d2["mainpath"]["alert"]["alert_id"]
        rb = store.rollback_to(0)
        vr = client.get("/api/evidence/verify").get_json()
        state = json.loads((proj / "reports/alerts_r884/state.json").read_text(encoding="utf-8"))
        d3 = a910.frame_post(client, "frame-3-after-rollback-distinct").get_json()
        v3 = client.get("/api/evidence/verify").get_json()
        result["EA09_still_open"] = {
            "trigger_alert_id": old_id, "rollback": {k: rb.get(k) for k in ("ok", "kept")},
            "verify_after_rollback": {"ok": vr.get("ok"), "n_records": vr.get("n_records")},
            "alerts_after_rollback": client.get("/api/alerts").get_json().get("count"),
            "state_cam_x_after_rollback": (state.get("cameras") or {}).get("cam-x"),
            "new_frame_alert": {k: d3["mainpath"]["alert"].get(k) for k in ("alert_active", "alert_triggered", "alert_id", "consecutive_auto_frames")},
            "verify_after_new_frame": {"ok": v3.get("ok"), "n_records": v3.get("n_records")},
        }

    h1 = {r: sha_file(ROOT / r) for r in guarded}
    result["protected_state"] = {"files": list(guarded), "unchanged_during_script": h0 == h1,
                                 "changed": [r for r in guarded if h0[r] != h1[r]]}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "sha256": sha_file(OUT), "bytes": OUT.stat().st_size,
                      "unchanged_during_script": result["protected_state"]["unchanged_during_script"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

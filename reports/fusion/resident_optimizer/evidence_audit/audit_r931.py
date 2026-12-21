"""r931: re-run r930 evidence audit after EA-11 bidirectional alert binding fix.

EA-11: verify_alert_bindings only walks ledger-referenced alert ids. A newly
appended/pre-seeded forged alert row is never checked and /api/alerts marks it
verified/trusted/evidence_verified=True. All temp projects; fake pipeline pool.
"""
from __future__ import annotations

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

OUT = AREA / "audit_r931.json"


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def forged(alert_id, **extra):
    row = {
        "alert_id": alert_id, "schema": "alert-candidate-r884-v1", "camera_id": "forged-cam",
        "report_id": "forged-report", "risk_types": ["forged_risk"], "status": "confirmed",
        "confirmed": True, "confirmed_findings": 1, "auto_confirm": False, "shadow_only": False,
        "created_at": "2026-12-22T04:00:00+08:00", "consecutive_auto_frames": 99,
        "required_frames": 2, "high_risk_immediate": True,
    }
    row.update(extra)
    return row


def main():
    guarded = (
        "src/shadow_evidence_store.py", "src/human_review_loop.py",
        "src/mainpath_wiring_r884.py", "app/server.py", "ui/index.html",
        "configs/strategy_current.json", "rules/lab_safety_rules.json",
    )
    h0 = {r: sha_file(ROOT / r) for r in guarded}
    result = {
        "audit": "evidence-audit-r930",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "scope": {"network_calls": 0, "live_server_contacted": False,
                  "method": "temp projects + fake pipeline pool + Flask test_client"},
        "git_head": __import__("subprocess").check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True, encoding="utf-8"
        ).strip(),
        "source_sha256": h0,
        "r921_baseline": "all prior gap tests pass: 31 passed (r831/r852/r900/r870 test files) on committed HEAD",
    }

    # Case A: valid alert exists; append a brand-new forged alert id.
    with tempfile.TemporaryDirectory(prefix="ea_r930_append_", ignore_cleanup_errors=True) as td:
        proj, app, client = a910.online(Path(td))
        d1, d2 = a910.two_auto(client)
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        before = client.get("/api/alerts?limit=50").get_json()
        valid_id = d2["mainpath"]["alert"]["alert_id"]
        bad_id = "ALERT-forged-unreferenced-930"
        with ap.open("a", encoding="utf-8") as f:
            f.write(json.dumps(forged(bad_id), ensure_ascii=False, sort_keys=True) + "\n")
        listed = client.get("/api/alerts?limit=50").get_json()
        row = next(x for x in listed["alerts"] if x.get("alert_id") == bad_id)
        valid_row = next(x for x in listed["alerts"] if x.get("alert_id") == valid_id)
        verified = client.get("/api/evidence/verify").get_json()
        fb = client.get("/api/review-loop/feedback").get_json()
        direct = app.config["REVIEW_LOOP"].evidence_store.verify_alert_bindings(alerts_path=ap)
        result["EA-11_append_unreferenced"] = {
            "before": {"count": before.get("count"), "evidence_ok": before.get("evidence_ok"),
                       "alert_bindings": before.get("alert_bindings")},
            "after_count": listed.get("count"), "after_evidence_ok": listed.get("evidence_ok"),
            "after_alert_bindings": listed.get("alert_bindings"),
            "forged_served": {k: row.get(k) for k in (
                "alert_id", "risk_types", "status", "confirmed", "confirmed_findings",
                "shadow_only", "verified", "trusted", "evidence_verified", "invalid", "not_trusted",
            )},
            "valid_row_trusted": valid_row.get("trusted"),
            "verify_endpoint": {"ok": verified.get("ok"), "n_records": verified.get("n_records"),
                                "errors": verified.get("errors"), "alert_bindings": verified.get("alert_bindings")},
            "feedback_evidence_ok": fb["evidence"]["ok"],
            "store_verify_alert_bindings": direct,
        }

    # Case B: no ledger refs at all; pre-seed only forged alerts.jsonl.
    with tempfile.TemporaryDirectory(prefix="ea_r930_preseed_", ignore_cleanup_errors=True) as td:
        proj, app, client = a910.online(Path(td))
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        ap.parent.mkdir(parents=True, exist_ok=True)
        bad_id = "ALERT-preseeded-unreferenced-930"
        ap.write_text(json.dumps(forged(bad_id), ensure_ascii=False) + "\n", encoding="utf-8")
        listed = client.get("/api/alerts?limit=50").get_json()
        row = next(x for x in listed["alerts"] if x.get("alert_id") == bad_id)
        verified = client.get("/api/evidence/verify").get_json()
        result["EA-11_preseeded_no_refs"] = {
            "count": listed.get("count"), "evidence_ok": listed.get("evidence_ok"),
            "alert_bindings": listed.get("alert_bindings"),
            "forged_served": {k: row.get(k) for k in (
                "alert_id", "risk_types", "status", "confirmed", "verified", "trusted",
                "evidence_verified", "invalid", "not_trusted",
            )},
            "verify_endpoint": {"ok": verified.get("ok"), "n_records": verified.get("n_records"),
                                "errors": verified.get("errors")},
        }

    # Case C (closeout sanity): r921 referenced-alert tamper is rejected & untrusted now.
    with tempfile.TemporaryDirectory(prefix="ea_r930_refcheck_", ignore_cleanup_errors=True) as td:
        proj, app, client = a910.online(Path(td))
        d1, d2 = a910.two_auto(client)
        aid = d2["mainpath"]["alert"]["alert_id"]
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        rows = [json.loads(x) for x in ap.read_text(encoding="utf-8").splitlines() if x.strip()]
        rows[0].update({"risk_types": ["forged_risk"], "status": "confirmed_by_tamper", "confirmed": True})
        ap.write_text("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n", encoding="utf-8")
        listed = client.get("/api/alerts?limit=50").get_json()
        row = listed["alerts"][0]
        v = client.get("/api/evidence/verify").get_json()
        result["r921_referenced_tamper_now_rejected"] = {
            "alert_id": aid, "evidence_ok": listed.get("evidence_ok"),
            "alert_bindings": listed.get("alert_bindings"),
            "row": {k: row.get(k) for k in ("status", "confirmed", "verified", "trusted", "evidence_verified", "invalid")},
            "verify_ok": v.get("ok"), "verify_errors": v.get("errors"),
        }

    h1 = {r: sha_file(ROOT / r) for r in guarded}
    result["protected_state"] = {"files": list(guarded), "unchanged_during_script": h0 == h1,
                                 "changed": [r for r in guarded if h0[r] != h1[r]]}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "sha256": sha_file(OUT), "bytes": OUT.stat().st_size,
                      "unchanged_during_script": result["protected_state"]["unchanged_during_script"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

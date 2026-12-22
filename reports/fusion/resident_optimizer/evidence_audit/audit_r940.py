"""r940 evidence-audit closeout: verify r931's EA-11 bidirectional binding on HEAD f6064d8.

All projects in temp dirs + fake pipeline pool; no model/network/live service.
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

OUT = AREA / "audit_r940.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def forged(alert_id: str):
    return {
        "alert_id": alert_id, "schema": "alert-candidate-r884-v1", "camera_id": "forged-cam",
        "report_id": "forged-report", "risk_types": ["forged_risk"], "status": "confirmed",
        "confirmed": True, "confirmed_findings": 1, "auto_confirm": False, "shadow_only": False,
        "created_at": "2026-12-22T04:00:00+08:00", "consecutive_auto_frames": 99,
        "required_frames": 2, "high_risk_immediate": True,
    }


def rowview(row):
    return {k: row.get(k) for k in (
        "alert_id", "status", "confirmed", "risk_types", "verified", "trusted",
        "evidence_verified", "invalid", "not_trusted",
    )}


def main():
    guarded = (
        "src/shadow_evidence_store.py", "src/human_review_loop.py",
        "src/mainpath_wiring_r884.py", "app/server.py", "ui/index.html",
        "configs/strategy_current.json", "rules/lab_safety_rules.json",
    )
    h0 = {r: sha(ROOT / r) for r in guarded}
    result = {
        "audit": "evidence-audit-r940",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "scope": {"network_calls": 0, "live_server_contacted": False,
                  "method": "temp projects + fake pipeline pool + Flask test_client"},
        "git_head": __import__("subprocess").check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True, encoding="utf-8"
        ).strip(),
        "source_sha256": h0,
    }
    # A) valid two-frame alert; then append brand-new forged alert id.
    with tempfile.TemporaryDirectory(prefix="ea_r940_append_", ignore_cleanup_errors=True) as td:
        proj, app, client = a910.online(Path(td))
        d1, d2 = a910.two_auto(client)
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        base = client.get("/api/alerts?limit=50").get_json()
        valid_id = d2["mainpath"]["alert"]["alert_id"]
        with ap.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(forged("ALERT-forged-unreferenced-940"), ensure_ascii=False, sort_keys=True) + "\n")
        listed = client.get("/api/alerts?limit=50").get_json()
        by_id = {r.get("alert_id"): r for r in listed.get("alerts") or []}
        ver = client.get("/api/evidence/verify").get_json()
        direct = app.config["REVIEW_LOOP"].evidence_store.verify_alert_bindings(alerts_path=ap)
        result["A_append_forged_after_valid_alert"] = {
            "valid_trigger_alert_id": valid_id,
            "baseline_alerts": {"count": base.get("count"), "evidence_ok": base.get("evidence_ok"),
                                "valid_row": rowview(by_id.get(valid_id, {}))},
            "after_count": listed.get("count"), "after_evidence_ok": listed.get("evidence_ok"),
            "after_bindings": listed.get("alert_bindings"),
            "forged_row": rowview(by_id.get("ALERT-forged-unreferenced-940", {})),
            "valid_row_still_trusted": by_id.get(valid_id, {}).get("trusted"),
            "verify_endpoint": {"ok": ver.get("ok"), "n_records": ver.get("n_records"), "errors": ver.get("errors")},
            "store_verify_alert_bindings": direct,
        }
    # B) preseeded forged alert with no ledger refs.
    with tempfile.TemporaryDirectory(prefix="ea_r940_preseed_", ignore_cleanup_errors=True) as td:
        proj, app, client = a910.online(Path(td))
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        ap.parent.mkdir(parents=True, exist_ok=True)
        ap.write_text(json.dumps(forged("ALERT-preseeded-unreferenced-940"), ensure_ascii=False) + "\n", encoding="utf-8")
        listed = client.get("/api/alerts?limit=50").get_json()
        ver = client.get("/api/evidence/verify").get_json()
        row = (listed.get("alerts") or [{}])[0]
        result["B_preseeded_forged_no_refs"] = {
            "count": listed.get("count"), "evidence_ok": listed.get("evidence_ok"),
            "bindings": listed.get("alert_bindings"), "forged_row": rowview(row),
            "verify_endpoint": {"ok": ver.get("ok"), "n_records": ver.get("n_records"), "errors": ver.get("errors")},
        }
    # C) referenced-row tamper remains rejected.
    with tempfile.TemporaryDirectory(prefix="ea_r940_ref_", ignore_cleanup_errors=True) as td:
        proj, app, client = a910.online(Path(td))
        _d1, d2 = a910.two_auto(client)
        aid = d2["mainpath"]["alert"]["alert_id"]
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        rows = [json.loads(x) for x in ap.read_text(encoding="utf-8").splitlines() if x.strip()]
        rows[0].update({"risk_types": ["forged_risk"], "status": "confirmed_by_tamper", "confirmed": True})
        ap.write_text("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n", encoding="utf-8")
        listed = client.get("/api/alerts?limit=50").get_json()
        ver = client.get("/api/evidence/verify").get_json()
        result["C_referenced_tamper"] = {
            "alert_id": aid, "evidence_ok": listed.get("evidence_ok"),
            "bindings": listed.get("alert_bindings"),
            "row": rowview((listed.get("alerts") or [{}])[0]),
            "verify_ok": ver.get("ok"),
        }
    h1 = {r: sha(ROOT / r) for r in guarded}
    result["protected_state"] = {"files": list(guarded), "unchanged_during_script": h0 == h1,
                                 "changed": [r for r in guarded if h0[r] != h1[r]]}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "sha256": sha(OUT), "bytes": OUT.stat().st_size,
                      "unchanged_during_script": result["protected_state"]["unchanged_during_script"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""r900 evidence-audit: online r884+ alert evidence integrity, rollback and verify.

Uses create_app(temp_root) + a fake pipeline payload. No model/network calls;
all writes are under TemporaryDirectory; only audit_r900.json is written here.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
for _p in (str(ROOT), str(ROOT / "src"), str(ROOT / "app")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from autonomous_risk_orchestrator import GENESIS_HASH, compute_record_hash  # noqa: E402
from server import create_app  # noqa: E402


def _load_helpers():
    spec = importlib.util.spec_from_file_location(
        "_r900_r884_helpers", ROOT / "tests" / "test_wiring_mainpath_r884.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rr = _load_helpers()
OUT = AREA / "audit_r900.json"


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def online(tmp: Path):
    proj = rr._project(tmp)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = rr._FakePool(
        rr._api_payload([copy.deepcopy(rr.REAGENT_AUTO)])
    )
    return proj, app, app.test_client()


def two_auto(client):
    d1 = rr._post(client, camera_id="cam-x").get_json()
    d2 = rr._post(client, camera_id="cam-x").get_json()
    return d1, d2


def main():
    guarded_rels = (
        "src/mainpath_wiring_r884.py", "app/server.py", "ui/index.html",
        "src/shadow_evidence_store.py", "src/human_review_loop.py", "src/self_evolution.py",
        "configs/strategy_current.json", "rules/lab_safety_rules.json",
    )
    hash_before = {rel: sha_file(ROOT / rel) for rel in guarded_rels}
    result = {
        "audit": "evidence-audit-r900",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "scope": {
            "network_calls": 0, "live_server_contacted": False, "live_post": False,
            "flask": "create_app() on TemporaryDirectory + test_client + fake pipeline pool",
            "note": "new online r884+ AlertDebouncer / run-level review ledger audit; not acceptance",
        },
        "source_sha256": hash_before,
        "inputs": {
            "preferences_cam_default": "uses server default /api/analyze path without explicit camera in some probes; here camera_id=cam-x explicitly",
        },
    }

    # P: positive online chain.
    with tempfile.TemporaryDirectory(prefix="ea_r900_pos_") as td:
        proj, app, client = online(Path(td))
        d1, d2 = two_auto(client)
        entries, _ = app.config["REVIEW_LOOP"].evidence_store.load_ledger()
        prev = GENESIS_HASH
        link_check = []
        for e in entries:
            ok_hash = e["record_hash"] == compute_record_hash(prev, e["record"])
            link_check.append({
                "index": e["index"], "record_type": e["record"].get("record_type"),
                "prev_hash": e["prev_hash"], "record_hash": e["record_hash"],
                "prev_matches": e["prev_hash"] == prev, "hash_recomputes": ok_hash,
                "report_id": e["record"].get("report_id"), "decision": e["record"].get("decision"),
                "alert": e["record"].get("alert"),
            })
            prev = e["record_hash"]
        alert_rows = [json.loads(x) for x in (proj / "reports/alerts_r884/alerts.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        verified = client.get("/api/evidence/verify").get_json()
        result["positive_online_chain"] = {
            "frame1": {"ok": d1.get("ok"), "decision": d1.get("decision"), "alert": d1["mainpath"]["alert"], "ledger": d1.get("evidence_ledger")},
            "frame2": {"ok": d2.get("ok"), "decision": d2.get("decision"), "alert": d2["mainpath"]["alert"], "ledger": d2.get("evidence_ledger")},
            "ledger_links": link_check,
            "verify_endpoint": {k: verified.get(k) for k in ("ok", "n_records", "head_hash", "first_bad_index", "read_only", "store_recovery", "errors")},
            "alerts": alert_rows,
            "alerts_count_endpoint": client.get("/api/alerts").get_json().get("count"),
            "ledger_alert_id_equals_alert_store_id": bool(alert_rows) and alert_rows[0]["alert_id"] == (entries[-1]["record"].get("alert") or {}).get("alert_id"),
            "ledger_alert_brief_keys": sorted((entries[-1]["record"].get("alert") or {}).keys()),
            "alert_row_keys": sorted(alert_rows[0].keys()) if alert_rows else [],
            "linked_record_hash_in_alert_row": any(k in alert_rows[0] for k in ("record_hash", "ledger_index", "prev_hash")) if alert_rows else None,
        }

    # EA-08: tamper/delete alerts.jsonl — verify stays ok.
    with tempfile.TemporaryDirectory(prefix="ea_r900_alert_") as td:
        tmp = Path(td)
        proj, app, client = online(tmp / "tamper")
        two_auto(client)
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        row = json.loads(ap.read_text(encoding="utf-8").splitlines()[0])
        original = {k: row.get(k) for k in ("alert_id", "risk_types", "status", "confirmed", "auto_confirm", "shadow_only")}
        row.update({"risk_types": ["forged_risk"], "status": "confirmed_by_tamper", "confirmed": True})
        ap.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        served = client.get("/api/alerts").get_json()
        verified_after_tamper = client.get("/api/evidence/verify").get_json()
        entries, _ = app.config["REVIEW_LOOP"].evidence_store.load_ledger()
        trigger_rec = entries[-1]["record"]

        # Fresh project for delete-row variant.
        proj2, app2, client2 = online(tmp / "delete")
        two_auto(client2)
        (proj2 / "reports/alerts_r884/alerts.jsonl").write_text("", encoding="utf-8")
        alerts_after_delete = client2.get("/api/alerts").get_json()
        verified_after_delete = client2.get("/api/evidence/verify").get_json()
        result["EA-08_alert_evidence_outside_hash_chain"] = {
            "original_alert_row_fields": original,
            "after_tamper_served_first_row_fields": {k: served["alerts"][0].get(k) for k in ("alert_id", "risk_types", "status", "confirmed", "auto_confirm", "shadow_only")},
            "verify_after_tamper": {"ok": verified_after_tamper.get("ok"), "n_records": verified_after_tamper.get("n_records"), "errors": verified_after_tamper.get("errors")},
            "ledger_trigger_alert": trigger_rec.get("alert"),
            "ledger_trigger_report_id": trigger_rec.get("report_id"),
            "ledger_record_hash": entries[-1]["record_hash"],
            "after_delete": {"alerts_count": alerts_after_delete.get("count"), "verify_ok": verified_after_delete.get("ok"), "verify_n_records": verified_after_delete.get("n_records")},
            "severity": "medium-high (file-write tamper can forge pending_human_confirmation -> confirmed/forged risk or erase alert while verify/API reports success)",
        }

    # EA-09: rollback ledger but alert state persists.
    with tempfile.TemporaryDirectory(prefix="ea_r900_rb_") as td:
        proj, app, client = online(Path(td))
        d1, d2 = two_auto(client)
        store = app.config["REVIEW_LOOP"].evidence_store
        old_alert_id = d2["mainpath"]["alert"]["alert_id"]
        rb = store.rollback_to(0)
        verify_after_rb = client.get("/api/evidence/verify").get_json()
        alerts_after_rb = client.get("/api/alerts").get_json()
        state_after_rb = json.loads((proj / "reports/alerts_r884/state.json").read_text(encoding="utf-8"))
        d3 = rr._post(client, camera_id="cam-x").get_json()
        entries, _ = store.load_ledger()
        verify_after_d3 = client.get("/api/evidence/verify").get_json()
        result["EA-09_rollback_leaves_alert_state_stale"] = {
            "trigger_alert_id": old_alert_id,
            "rollback": {k: rb.get(k) for k in ("ok", "kept", "removed", "runtime_state_rewound")},
            "verify_after_rollback": {"ok": verify_after_rb.get("ok"), "n_records": verify_after_rb.get("n_records")},
            "alerts_count_after_rollback": alerts_after_rb.get("count"),
            "state_cam_x_after_rollback": (state_after_rb.get("cameras") or {}).get("cam-x"),
            "next_new_report": {
                "ok": d3.get("ok"), "report_id": d3.get("report_id"), "ledger_index": d3.get("evidence_ledger", {}).get("index"),
                "alert": {k: d3["mainpath"]["alert"].get(k) for k in ("alert_triggered", "alert_triggered_this_frame", "alert_active", "alert_id", "consecutive_auto_frames")},
            },
            "ledger_after_new_report": [
                {"index": e["index"], "report_id": e["record"].get("report_id"), "alert": e["record"].get("alert")}
                for e in entries
            ],
            "verify_after_new_report": {"ok": verify_after_d3.get("ok"), "n_records": verify_after_d3.get("n_records")},
            "alerts_count_after_new_report": client.get("/api/alerts").get_json().get("count"),
            "severity": "medium-high (rollback incomplete across evidence ledger and online alert state; stale alert active)",
        }

    # EA-10: malformed ledger tail is silently recovered/quarantined by a GET verify.
    with tempfile.TemporaryDirectory(prefix="ea_r900_tail_") as td:
        proj, app, client = online(Path(td))
        two_auto(client)
        lp = proj / "reports/review_ledger/ledger.jsonl"
        lines = lp.read_text(encoding="utf-8").splitlines()
        corrupted = "\n".join(lines[:-1] + [lines[-1][: len(lines[-1]) // 2]]) + "\n"
        lp.write_text(corrupted, encoding="utf-8")
        before = lp.read_bytes()
        resp = client.get("/api/evidence/verify")
        j = resp.get_json()
        after = lp.read_bytes()
        qdir = proj / "reports/review_ledger/quarantine"
        quarantined = sorted(p.name for p in qdir.iterdir()) if qdir.exists() else []
        j2 = client.get("/api/evidence/verify").get_json()
        result["EA-10_verify_recovers_corrupt_tail"] = {
            "http_status": resp.status_code, "verify_ok": j.get("ok"), "n_records": j.get("n_records"),
            "first_bad_index": j.get("first_bad_index"), "errors": j.get("errors"),
            "read_only_flag": j.get("read_only"),
            "store_recovery": j.get("store_recovery"),
            "ledger_bytes_before_after": [len(before), len(after)],
            "ledger_sha_before_after": [hashlib.sha256(before).hexdigest(), hashlib.sha256(after).hexdigest()],
            "ledger_lines_before_after": [len(lines), len(after.splitlines())],
            "get_mutated_ledger": before != after,
            "quarantine_files": quarantined,
            "quarantine_bytes": [qdir.joinpath(n).stat().st_size for n in quarantined],
            "second_get": {"ok": j2.get("ok"), "n_records": j2.get("n_records"), "store_recovery": j2.get("store_recovery")},
            "severity": "medium-high (verify returns ok=True after malformed tail; read_only GET rewrites ledger/quarantine)",
        }

    # O-02 (observation, not a new xfail): append on a tampered prefix still returns ok=True.
    with tempfile.TemporaryDirectory(prefix="ea_r900_obs_") as td:
        proj, app, client = online(Path(td))
        rr._post(client, camera_id="a")
        lp = proj / "reports/review_ledger/ledger.jsonl"
        lines = lp.read_text(encoding="utf-8").splitlines()
        obj = json.loads(lines[0])
        obj["record"]["decision"] = "tampered"
        lines[0] = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        lp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        d2 = rr._post(client, camera_id="b").get_json()
        v2 = client.get("/api/evidence/verify").get_json()
        result["observation_append_on_tampered_prefix"] = {
            "response_ok": d2.get("ok"), "evidence_ledger": d2.get("evidence_ledger"),
            "verify_ok": v2.get("ok"), "verify_first_bad_index": v2.get("first_bad_index"),
            "note": "evidence_ledger.ok means append succeeded, not full-chain freshness; verify endpoint reports false; UI grep shows no evidence verify consumer",
        }

    hash_after = {rel: sha_file(ROOT / rel) for rel in guarded_rels}
    result["protected_state"] = {
        "files": guarded_rels, "unchanged": hash_before == hash_after, "changed": [r for r in guarded_rels if hash_before[r] != hash_after[r]],
    }
    result["git"] = {"head": __import__("subprocess").check_output(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True, encoding="utf-8").strip()}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "sha256": sha_file(OUT), "bytes": OUT.stat().st_size, "protected_unchanged": result["protected_state"]["unchanged"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

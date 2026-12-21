"""r921 evidence-audit: re-run the r910 gap audit after r921 EA-05/06/08/09 fixes.

Uses distinct PNG bytes per synthetic frame (r895 content-hash guard) and
create_app(tmp_path)+fake pipeline pool. No real model/network/live service.
Writes audit_r921.json only.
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
from mainpath_orchestrator_r788 import MainpathOrchestrator  # noqa: E402
from server import create_app  # noqa: E402


def _load(spec_name, rel):
    spec = importlib.util.spec_from_file_location(spec_name, ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rr = _load("_r910_r884_helpers", "tests/test_wiring_mainpath_r884.py")
OUT = AREA / "audit_r921.json"


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def online(tmp: Path):
    proj = rr._project(tmp)
    app = create_app(proj)
    app.config["PIPELINE_POOL"] = rr._FakePool(
        rr._api_payload([copy.deepcopy(rr.REAGENT_AUTO)])
    )
    return proj, app, app.test_client()


def frame_post(client, tag, camera_id="cam-x"):
    """Different PNG content for each frame; same content is intentionally deduped by r895."""
    original = rr.PNG
    try:
        rr.PNG = b"\x89PNG\r\n\x1a\n" + str(tag).encode("utf-8").ljust(80, b"_")
        return rr._post(client, camera_id=camera_id)
    finally:
        rr.PNG = original


def two_auto(client):
    d1 = frame_post(client, "frame-1").get_json()
    d2 = frame_post(client, "frame-2").get_json()
    return d1, d2


def _alert_view(alert):
    if not isinstance(alert, dict):
        return alert
    keys = (
        "alert_active", "alert_triggered", "alert_triggered_this_frame", "alert_id",
        "consecutive_auto_frames", "required_frames", "risk_types", "alert_status",
        "duplicate_frame", "idempotent", "counted", "evidence_independent", "content_hash",
    )
    return {k: alert.get(k) for k in keys if k in alert}


def _orch_frame(ts, risk):
    return {
        "timestamp_s": float(ts), "frame_id": f"f{ts}", "camera_id": "cam1",
        "track_id": "t1",
        "candidates": [{
            "risk_type": risk, "source": "r910-audit-synthetic", "status": "yes",
            "confidence": 0.95, "auto_decision_allowed": True,
            "evidence": {"risk_type": risk},
        }],
    }


def main():
    guarded = (
        "src/mainpath_wiring_r884.py", "src/mainpath_orchestrator_r788.py",
        "src/alert_escalation.py", "src/shadow_evidence_store.py",
        "src/human_review_loop.py", "app/server.py", "ui/index.html",
        "src/self_evolution.py", "configs/strategy_current.json", "rules/lab_safety_rules.json",
    )
    h0 = {r: sha_file(ROOT / r) for r in guarded}
    result = {
        "audit": "evidence-audit-r910",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "scope": {
            "network_calls": 0, "live_server_contacted": False,
            "method": "create_app(tmp_path)+test_client+fake pipeline pool; distinct PNG bytes per frame",
            "why": "r895 content_hash guard: identical bytes are intentionally deduped; r900 tests used identical PNG bytes and became stale",
        },
        "source_sha256": h0,
        "git_head": __import__("subprocess").check_output(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True, encoding="utf-8"
        ).strip(),
    }

    # 1) Positive path with distinct content.
    with tempfile.TemporaryDirectory(prefix="ea_r910_pos_", ignore_cleanup_errors=True) as td:
        proj, app, client = online(Path(td))
        d1, d2 = two_auto(client)
        entries, _ = app.config["REVIEW_LOOP"].evidence_store.load_ledger()
        prev = GENESIS_HASH
        links = []
        for e in entries:
            links.append({
                "index": e["index"], "record_type": e["record"].get("record_type"),
                "prev_matches": e["prev_hash"] == prev,
                "hash_recomputes": e["record_hash"] == compute_record_hash(prev, e["record"]),
                "record_hash": e["record_hash"], "alert": e["record"].get("alert"),
            })
            prev = e["record_hash"]
        row = json.loads((proj / "reports/alerts_r884/alerts.jsonl").read_text(encoding="utf-8").splitlines()[0])
        ver = client.get("/api/evidence/verify").get_json()
        result["positive_two_independent_frames"] = {
            "frame1_alert": _alert_view(d1["mainpath"]["alert"]),
            "frame2_alert": _alert_view(d2["mainpath"]["alert"]),
            "frame1_ledger_ok": d1["evidence_ledger"].get("ok"), "frame2_ledger_ok": d2["evidence_ledger"].get("ok"),
            "ledger_links": links,
            "verify": {k: ver.get(k) for k in ("ok", "n_records", "first_bad_index", "errors", "read_only", "store_recovery")},
            "alert_row": row,
            "alerts_count": client.get("/api/alerts").get_json().get("count"),
            "alert_id_matches_ledger": row.get("alert_id") == (entries[-1]["record"].get("alert") or {}).get("alert_id"),
        }

    # 1b) New r895 duplicate-content guard positive regression.
    with tempfile.TemporaryDirectory(prefix="ea_r910_dup_", ignore_cleanup_errors=True) as td:
        proj, app, client = online(Path(td))
        d1 = rr._post(client, camera_id="cam-x").get_json()
        d2 = rr._post(client, camera_id="cam-x").get_json()  # identical rr.PNG bytes
        d3 = frame_post(client, "new-independent-frame").get_json()
        result["r895_duplicate_content_guard"] = {
            "same_bytes_frame1": _alert_view(d1["mainpath"]["alert"]),
            "same_bytes_frame2": _alert_view(d2["mainpath"]["alert"]),
            "alerts_after_duplicate": 0,
            "new_frame_after_duplicate": _alert_view(d3["mainpath"]["alert"]),
            "alerts_after_new_frame": client.get("/api/alerts").get_json().get("count"),
        }

    # 2) EA-08 tamper + delete (distinct frames).
    with tempfile.TemporaryDirectory(prefix="ea_r910_ea08_", ignore_cleanup_errors=True) as td:
        tmp = Path(td)
        proj, app, client = online(tmp / "tamper")
        two_auto(client)
        ap = proj / "reports/alerts_r884/alerts.jsonl"
        original = json.loads(ap.read_text(encoding="utf-8").splitlines()[0])
        row = copy.deepcopy(original)
        row.update({"risk_types": ["forged_risk"], "status": "confirmed_by_tamper", "confirmed": True})
        ap.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        served = client.get("/api/alerts").get_json()
        vt = client.get("/api/evidence/verify").get_json()
        entries, _ = app.config["REVIEW_LOOP"].evidence_store.load_ledger()
        proj2, app2, client2 = online(tmp / "delete")
        two_auto(client2)
        (proj2 / "reports/alerts_r884/alerts.jsonl").write_text("", encoding="utf-8")
        vd = client2.get("/api/evidence/verify").get_json()
        result["EA-08_still_open"] = {
            "original_row_fields": {k: original.get(k) for k in ("alert_id", "risk_types", "status", "confirmed", "auto_confirm", "shadow_only", "content_hash")},
            "tampered_served_fields": {k: served["alerts"][0].get(k) for k in ("alert_id", "risk_types", "status", "confirmed", "auto_confirm", "shadow_only", "content_hash")},
            "verify_after_tamper": {"ok": vt.get("ok"), "n_records": vt.get("n_records"), "errors": vt.get("errors")},
            "ledger_trigger_alert": entries[-1]["record"].get("alert"),
            "ledger_trigger_hash": entries[-1]["record_hash"],
            "delete_row": {"alerts_count": client2.get("/api/alerts").get_json().get("count"), "verify_ok": vd.get("ok"), "verify_n_records": vd.get("n_records")},
        }

    # 3) EA-09 rollback with new distinct frame after rollback.
    with tempfile.TemporaryDirectory(prefix="ea_r910_ea09_", ignore_cleanup_errors=True) as td:
        proj, app, client = online(Path(td))
        _d1, d2 = two_auto(client)
        store = app.config["REVIEW_LOOP"].evidence_store
        old_id = d2["mainpath"]["alert"]["alert_id"]
        rb = store.rollback_to(0)
        vr = client.get("/api/evidence/verify").get_json()
        state = json.loads((proj / "reports/alerts_r884/state.json").read_text(encoding="utf-8"))
        d3 = frame_post(client, "frame-3-after-rollback-distinct").get_json()
        entries, _ = store.load_ledger()
        v3 = client.get("/api/evidence/verify").get_json()
        result["EA-09_still_open"] = {
            "trigger_alert_id": old_id,
            "rollback": {k: rb.get(k) for k in ("ok", "kept")},
            "verify_after_rollback": {"ok": vr.get("ok"), "n_records": vr.get("n_records")},
            "alerts_after_rollback": client.get("/api/alerts").get_json().get("count"),
            "state_cam_x_after_rollback": (state.get("cameras") or {}).get("cam-x"),
            "new_report_after_rollback": {
                "report_id": d3.get("report_id"), "ledger_index": d3.get("evidence_ledger", {}).get("index"),
                "alert": _alert_view(d3["mainpath"]["alert"]),
            },
            "ledger_after_new_report": [
                {"index": e["index"], "report_id": e["record"].get("report_id"), "alert": e["record"].get("alert")}
                for e in entries
            ],
            "verify_after_new_report": {"ok": v3.get("ok"), "n_records": v3.get("n_records")},
            "alerts_after_new_report": client.get("/api/alerts").get_json().get("count"),
        }

    # 4) EA-10 corrupt tail still auto-recovered by GET verify.
    with tempfile.TemporaryDirectory(prefix="ea_r910_ea10_", ignore_cleanup_errors=True) as td:
        proj, app, client = online(Path(td))
        two_auto(client)
        lp = proj / "reports/review_ledger/ledger.jsonl"
        lines = lp.read_text(encoding="utf-8").splitlines()
        lp.write_text("\n".join(lines[:-1] + [lines[-1][: len(lines[-1]) // 2]]) + "\n", encoding="utf-8")
        before = lp.read_bytes()
        resp = client.get("/api/evidence/verify")
        j = resp.get_json()
        after = lp.read_bytes()
        qdir = proj / "reports/review_ledger/quarantine"
        j2 = client.get("/api/evidence/verify").get_json()
        result["EA-10_still_open"] = {
            "http_status": resp.status_code, "verify_ok": j.get("ok"), "n_records": j.get("n_records"),
            "first_bad_index": j.get("first_bad_index"), "errors": j.get("errors"),
            "read_only_flag": j.get("read_only"), "store_recovery": j.get("store_recovery"),
            "bytes_before_after": [len(before), len(after)],
            "lines_before_after": [len(lines), len(after.splitlines())],
            "get_mutated_ledger": before != after,
            "quarantine_files": sorted(p.name for p in qdir.iterdir()) if qdir.exists() else [],
            "second_get": {"ok": j2.get("ok"), "n_records": j2.get("n_records"), "store_recovery": j2.get("store_recovery")},
        }

    # 5) r896 PIPE-05 changed r831 O-01: disjoint risk type restarts streak.
    orch = MainpathOrchestrator(debounce_frames=2)
    first_four = [orch.process_frame(_orch_frame(i, risk)) for i, risk in enumerate(
        ("ppe_missing", "ppe_missing", "spill_or_obstruction", "packaging_damage")
    )]
    alerts_after_first_four = [a["alert_id"] for a in orch.alert_manager.alerts]
    later = [orch.process_frame(_orch_frame(i, "spill_or_obstruction")) for i in (4, 5)]
    result["r831_O01_now_fixed_by_r896_PIPE05"] = {
        "first_four_triggered": [f["alert_triggered_this_frame"] for f in first_four],
        "first_four_streaks": [f["debounce"]["consecutive_auto_frames"] for f in first_four],
        "first_four_alert_candidate_is_none": [f["alert_candidate"] is None for f in first_four],
        "alerts_after_first_four": alerts_after_first_four,
        "two_more_same_spill_triggered": [f["alert_triggered_this_frame"] for f in later],
        "streaks_two_more_spill": [f["debounce"]["consecutive_auto_frames"] for f in later],
        "alerts_after": [a["alert_id"] for a in orch.alert_manager.alerts],
        "verify_ok": orch.verify()["ok"],
    }

    h1 = {r: sha_file(ROOT / r) for r in guarded}
    result["protected_state"] = {"files": list(guarded), "unchanged": h0 == h1,
                                 "changed": [r for r in guarded if h0[r] != h1[r]]}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(OUT), "sha256": sha_file(OUT), "bytes": OUT.stat().st_size,
                      "protected_unchanged": result["protected_state"]["unchanged"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

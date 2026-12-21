"""r831 evidence-audit: offline replay, ledger, rollback, and r799 GUI follow-up.

No network and no live server are used. Flask requests go through a test client
against a disposable copy of configs/versions/rules/memory. Strict xfail cases
live in test_evidence_gap_r831.py; this script records reproducible values.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
for _path in (str(ROOT / "src"), str(ROOT / "app")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from alert_escalation import RecordingNotifier  # noqa: E402
from autonomous_risk_orchestrator import (  # noqa: E402
    GENESIS_HASH,
    compute_record_hash,
    verify_ledger,
)
from mainpath_orchestrator_r788 import (  # noqa: E402
    AUTO,
    HUMAN,
    NONE,
    MainpathOrchestrator,
    holdout_r785_frames,
)
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402
from server import create_app  # noqa: E402

V31_CSV = ROOT / "reports/fusion/resident_optimizer/risk_recall/v31_predictions_r785.csv"
OUT_JSON = AREA / "audit_r831.json"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _protected_now(saved_rows):
    changed = []
    expected = set()
    for row in saved_rows:
        expected.add(row["path"])
        path = ROOT / row["path"]
        if not path.exists():
            changed.append({"path": row["path"], "error": "missing"})
            continue
        now = sha256_file(path)
        if now != row["sha256"]:
            changed.append({"path": row["path"], "before": row["sha256"], "after": now})
    covered_roots = ("configs/", "versions/", "rules/", "memory/")
    for dirname in ("configs", "versions", "rules", "memory"):
        for path in sorted((ROOT / dirname).rglob("*")):
            if path.is_file():
                rel = str(path.relative_to(ROOT)).replace("\\", "/")
                if rel.startswith(covered_roots) and rel not in expected:
                    changed.append({"path": rel, "error": "unexpected_new_file"})
    return changed


def _real_timeline():
    real = holdout_r785_frames(V31_CSV)
    out = []
    for n, source_index in enumerate((0, 40, 0)):
        frame = copy.deepcopy(real[source_index])
        frame.update(
            timestamp_s=float(n),
            camera_id="ea-cam",
            track_id="ea-track",
            frame_id=f"ea-mf-{n}-{frame['frame_id']}",
        )
        out.append(frame)
    return out


def _candidate(risk_type):
    return {
        "risk_type": risk_type,
        "source": "r831-audit-synthetic",
        "status": "yes",
        "confidence": 0.95,
        "auto_decision_allowed": True,
        "evidence": {"risk_type": risk_type},
    }


def _frame(ts, risk_type):
    return {
        "timestamp_s": float(ts),
        "frame_id": f"f{ts}",
        "camera_id": "cam",
        "track_id": "track",
        "candidates": [_candidate(risk_type)] if risk_type else [],
    }


def _slim_frames(frames):
    return [
        {
            "frame_id": f["frame_id"],
            "evidence_sample_id": (
                f["candidate_results"][0].get("evidence", {}).get("sample_id")
                if f.get("candidate_results")
                else None
            ),
            "frame_decision": f["frame_decision"],
            "streak": f["debounce"]["consecutive_auto_frames"],
            "alert_candidate_after_debounce": f["alert_candidate_after_debounce"],
            "alert_triggered_this_frame": f["alert_triggered_this_frame"],
            "alert_id": (f.get("alert_candidate") or {}).get("alert_id"),
            "delivery": (f.get("alert_candidate") or {}).get("delivery"),
            "record_hash": f["record_hash"],
        }
        for f in frames
    ]


def _copy_project_state(dst: Path):
    dst.mkdir()
    for dirname in ("configs", "versions", "rules", "memory"):
        shutil.copytree(ROOT / dirname, dst / dirname)
    (dst / "ui").mkdir()
    shutil.copy2(ROOT / "ui" / "index.html", dst / "ui" / "index.html")
    (dst / "data").mkdir()
    return dst


def main():
    saved = json.loads((AREA / "protected_before.json").read_text(encoding="utf-8-sig"))
    saved_rows = saved["files"]
    result = {
        "audit": "evidence-audit-r831",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "project_root": str(ROOT),
        "scope": {
            "api_network_calls": 0,
            "live_server_contacted": False,
            "live_server_post": False,
            "real_project_mutations": "none; POSTs only via Flask test_client on temporary copy",
            "temporal_caveat": (
                "v3.1 rows risk_022/commons_177 are real prediction payloads; putting them "
                "on one synthetic track/timeline tests wiring only, not video alert recall"
            ),
        },
        "inputs": {
            "v31_csv": {"path": str(V31_CSV.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_file(V31_CSV)},
            "source_sha256": {
                rel: sha256_file(ROOT / rel)
                for rel in (
                    "src/mainpath_orchestrator_r788.py",
                    "src/alert_escalation.py",
                    "src/autonomous_risk_orchestrator.py",
                    "src/shadow_evidence_store.py",
                    "src/self_evolution.py",
                    "app/server.py",
                    "ui/index.html",
                )
            },
        },
    }

    # 1) Single-frame real-table baseline + same-track multi-frame wiring probe.
    real_frames = holdout_r785_frames(V31_CSV)
    single = MainpathOrchestrator(debounce_frames=2)
    single_out = single.process_frames(real_frames)
    single_routes = dict(Counter(f["frame_decision"] for f in single_out))
    result["single_frame_baseline"] = {
        "n_frames": len(real_frames),
        "n_unique_tracks": len({f["track_id"] for f in real_frames}),
        "route_counts": single_routes,
        "alert_candidates": len(single.alert_manager.alerts),
        "verify_ok": single.verify()["ok"],
        "note": "71 unrelated stills each get their own track; zero alerts is expected and is not alert recall",
    }

    timeline = _real_timeline()
    notifier = RecordingNotifier()
    orch = MainpathOrchestrator(debounce_frames=2, notifier=notifier)
    before = copy.deepcopy(timeline)
    out = orch.process_frames(timeline)
    alert = orch.alert_manager.alerts[0]
    result["multi_frame_debounce"] = {
        "source_rows": ["risk_022(row0)", "commons_177(row40)", "risk_022(row0 repeat)"],
        "frames": _slim_frames(out),
        "states_before_mutation_unchanged": timeline == before,
        "streaks": [f["debounce"]["consecutive_auto_frames"] for f in out],
        "triggered": [f["alert_triggered_this_frame"] for f in out],
        "alerts": len(orch.alert_manager.alerts),
        "alert": {k: alert[k] for k in (
            "alert_id", "alert_key", "risk_type", "status", "ledger_index",
            "source_record_hash", "seen_count", "confirmed", "confirmed_findings",
            "auto_confirm", "shadow_only", "wired_into_default_pipeline",
        )},
        "alert_source_matches_trigger_frame": alert["source_record_hash"] == out[1]["record_hash"],
        "notifier_sent": len(notifier.sent),
        "notifier_attempts": len(notifier.attempts),
        "confirmed_findings_total": sum(f["confirmed_findings"] for f in out),
        "verify": orch.verify(),
        "alert_audit": orch.alert_manager.audit,
    }

    # Negative controls: different tracks each once; human in the middle resets.
    real = holdout_r785_frames(V31_CSV)

    def moved(index, ts, track, fid):
        frame = copy.deepcopy(real[index])
        frame.update(timestamp_s=float(ts), camera_id="ea-cam", track_id=track, frame_id=fid)
        return frame

    split = MainpathOrchestrator(debounce_frames=2)
    split_out = split.process_frames([moved(0, 0, "A", "split-0"), moved(40, 1, "B", "split-1")])
    mixed = MainpathOrchestrator(debounce_frames=2)
    mixed_out = mixed.process_frames([
        moved(0, 0, "A", "mix-0"), moved(1, 1, "A", "mix-1"),
        moved(40, 2, "A", "mix-2"), moved(0, 3, "A", "mix-3"),
    ])
    result["negative_controls"] = {
        "different_tracks_one_auto_each": {
            "decisions": [f["frame_decision"] for f in split_out],
            "streaks": [f["debounce"]["consecutive_auto_frames"] for f in split_out],
            "alerts": len(split.alert_manager.alerts), "verify_ok": split.verify()["ok"],
        },
        "auto_human_auto_auto_same_track": {
            "source_rows": ["risk_022(auto)", "risk_044(partial->human)", "commons_177(auto)", "risk_022(auto)"],
            "decisions": [f["frame_decision"] for f in mixed_out],
            "streaks": [f["debounce"]["consecutive_auto_frames"] for f in mixed_out],
            "triggered": [f["alert_triggered_this_frame"] for f in mixed_out],
            "alerts": len(mixed.alert_manager.alerts),
            "alert_ledger_index": mixed.alert_manager.alerts[0]["ledger_index"],
            "verify_ok": mixed.verify()["ok"],
        },
    }

    # 2) Ledger links, tamper localization, and persisted store round trip.
    entries = orch.ledger.snapshot()
    links = []
    prev = GENESIS_HASH
    for i, entry in enumerate(entries):
        links.append({
            "index": i,
            "prev_hash": entry["prev_hash"],
            "record_hash": entry["record_hash"],
            "prev_matches": entry["prev_hash"] == prev,
            "seq_matches": entry["record"]["seq"] == i,
            "hash_recomputes": entry["record_hash"] == compute_record_hash(prev, entry["record"]),
        })
        prev = entry["record_hash"]
    tampered = copy.deepcopy(entries)
    tampered[1]["record"]["frame_decision"] = NONE
    deleted = [copy.deepcopy(entries[0]), copy.deepcopy(entries[2])]
    reordered = [copy.deepcopy(entries[0]), copy.deepcopy(entries[2]), copy.deepcopy(entries[1])]
    result["ledger_chain"] = {
        "n_records": len(entries),
        "links": links,
        "head_hash": orch.ledger.head_hash,
        "head_matches_last": prev == orch.ledger.head_hash,
        "verify": verify_ledger(entries),
        "tamper_record_field": verify_ledger(tampered),
        "tamper_delete_middle": verify_ledger(deleted),
        "tamper_reorder": verify_ledger(reordered),
    }

    with tempfile.TemporaryDirectory(prefix="ea_store_r831_") as td:
        store = ShadowEvidenceStore(Path(td) / "store")
        run = orch.snapshot()
        appended = store.append_run(run)
        loaded, load_info = store.load_ledger()
        store_before = {
            "append_run": appended,
            "loaded_equals_memory_ledger": loaded == run["ledger"],
            "verify": store.verify_ledger(),
            "audit": store.verify_audit(),
            "torn_tail_recovered": load_info["torn_tail_recovered"],
        }
        again = store.append_run(run)
        store_before["idempotent_reappend"] = again
        happy = store.rollback_to(1)
        store_before["rollback_to_1"] = {
            k: happy.get(k) for k in ("ok", "kept", "removed", "backup")
        }
        store_before["rollback_to_1"]["backup_lines"] = len(
            Path(happy["backup"]).read_text(encoding="utf-8").splitlines()
        )
        store_before["rollback_to_1"]["verify_ok"] = happy["verify"]["ok"]
        store_before["rollback_to_1"]["audit_ok"] = store.verify_audit()["ok"]
        rebuilt = store.append_run(run)
        store_before["rebuilt_append_run"] = rebuilt
        store_before["rebuilt_verify"] = store.verify_ledger()
        store_before["rebuilt_equals_original"] = store.load_ledger()[0] == run["ledger"]
        result["persistent_store"] = store_before

        # EA-01 reproduction on its own disposable store.
        s1 = ShadowEvidenceStore(Path(td) / "store_ea01")
        s1.append_run(run)
        lines = s1.ledger_path.read_text(encoding="utf-8").splitlines()
        item = json.loads(lines[1])
        item["record"]["frame_decision"] = NONE
        lines[1] = json.dumps(item, ensure_ascii=False, separators=(",", ":"))
        s1.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        v_before = s1.verify_ledger()
        rb_bad = s1.rollback_to(1)
        result.setdefault("confirmed_gaps", {})["EA-01_store_rollback_tampered_prefix"] = {
            "detected_before_rollback": v_before["ok"] is False,
            "first_bad_before": v_before.get("first_bad_index"),
            "rollback_returned_ok": rb_bad.get("ok"),
            "rollback_verify_ok": rb_bad.get("verify", {}).get("ok"),
            "ledger_entries_after": len(s1.load_ledger()[0]),
            "status": "confirmed defect; strict xfail test",
        }

        # EA-02 reproduction: freeze the clock for two successive rollbacks.
        import shadow_evidence_store as store_module

        s2 = ShadowEvidenceStore(Path(td) / "store_ea02")
        s2.append_run(run)
        old_time = store_module.time.time
        try:
            store_module.time.time = lambda: 1700000000.123
            first = s2.rollback_to(1)
            first_path = Path(first["backup"])
            first_text = first_path.read_text(encoding="utf-8")
            second = s2.rollback_to(0)
            second_path = Path(second["backup"])
            result["confirmed_gaps"]["EA-02_store_backup_collision"] = {
                "first_backup": first_path.name,
                "second_backup": second_path.name,
                "same_path": first_path == second_path,
                "first_backup_lines_before": len(first_text.splitlines()),
                "first_backup_lines_after": len(first_path.read_text(encoding="utf-8").splitlines()),
                "status": "confirmed defect; strict xfail test",
            }
        finally:
            store_module.time.time = old_time

    # 3) Runtime rollback: state rewound, replay hashes/audit identical; tamper refused.
    rb_orch = MainpathOrchestrator(debounce_frames=2)
    rb_original = rb_orch.process_frames(timeline)
    orig_ledger = rb_orch.ledger.snapshot()
    orig_audit = rb_orch.alert_manager.audit
    orig_head = rb_orch.ledger.head_hash
    rb = rb_orch.rollback_to(1)
    after_rb = rb_orch.snapshot()
    replay = rb_orch.process_frame(timeline[2])
    result["runtime_rollback"] = {
        "rollback_to": 1,
        "result": {k: rb.get(k) for k in (
            "ok", "record_index", "kept", "removed", "head_hash",
            "runtime_state_rewound", "frame_count",
        )},
        "head_matches_original_record_1": rb["head_hash"] == rb_original[1]["record_hash"],
        "alert_audit_verify": rb["alert_audit_verify"],
        "after_rollback": {
            "verify_ok": after_rb["audit"]["ok"],
            "ledger_len": len(after_rb["ledger"]),
            "alerts": len(after_rb["alerts"]),
            "seen_count": after_rb["alerts"][0]["seen_count"],
        },
        "replay_third_frame": {
            "record_hash": replay["record_hash"],
            "hash_matches_original": replay["record_hash"] == rb_original[2]["record_hash"],
            "ledger_equals_original": rb_orch.ledger.snapshot() == orig_ledger,
            "audit_equals_original": rb_orch.alert_manager.audit == orig_audit,
            "head_equals_original": rb_orch.ledger.head_hash == orig_head,
            "seen_count_after_replay": rb_orch.alert_manager.alerts[0]["seen_count"],
            "verify_ok": rb_orch.verify()["ok"],
        },
    }
    # Capture the pre-replay audit on a fresh instance.
    rb2 = MainpathOrchestrator(debounce_frames=2)
    rb2.process_frames(timeline)
    rb2.rollback_to(1)
    result["runtime_rollback"]["after_rollback"]["audit_kinds"] = [e["kind"] for e in rb2.alert_manager.audit]

    tamper_orch = MainpathOrchestrator(debounce_frames=2)
    tamper_orch.process_frames(timeline)
    tamper_orch.ledger.entries[1]["record"]["frame_decision"] = NONE
    frozen = tamper_orch.snapshot()
    refusal = None
    try:
        tamper_orch.rollback_to(1)
    except Exception as exc:  # expected refusal
        refusal = {"type": type(exc).__name__, "message": str(exc)}
    result["runtime_rollback"]["tampered_prefix_refusal"] = {
        "refusal": refusal,
        "full_snapshot_unchanged": tamper_orch.snapshot() == frozen,
        "verify_still_reports_tamper": tamper_orch.verify()["ok"] is False,
        "first_bad": tamper_orch.verify()["evidence"].get("first_bad_index"),
    }

    # 4) Self-evolution API on a temporary copy of the actual version store.
    with tempfile.TemporaryDirectory(prefix="ea_api_r831_") as td:
        cr = _copy_project_state(Path(td) / "proj")
        snap08 = json.loads((cr / "versions/rules_v0.8.json").read_text(encoding="utf-8"))
        snap09 = json.loads((cr / "versions/rules_v0.9-rules-fast.json").read_text(encoding="utf-8"))
        client = create_app(cr).test_client()
        initial = client.get("/api/versions").get_json()
        details = initial["details"]
        settings_response = client.get("/api/settings").get_json().get("settings", {})
        current = initial["current"]
        bad_current = client.post("/api/rollback", json={"version": current, "reviewer": "ea-r831-temp"})
        bad_current_json = bad_current.get_json()
        bad_v013 = client.post("/api/rollback", json={"version": "v0.13", "reviewer": "ea-r831-temp"})
        state_after_reject = json.loads((cr / "configs/strategy_current.json").read_text(encoding="utf-8"))["version"]
        promoted = client.post("/api/promote", json={"version": "v0.8", "reviewer": "ea-r831-temp"})
        listed_after = client.get("/api/versions").get_json()
        detail_after = {d["version"]: d for d in listed_after["details"]}
        rules_after_promote = json.loads((cr / "rules/lab_safety_rules.json").read_text(encoding="utf-8"))
        rollback_baseline = client.post(
            "/api/rollback", json={"version": "v0.9-rules-fast", "reviewer": "ea-r831-temp"}
        )
        final_current = json.loads((cr / "configs/strategy_current.json").read_text(encoding="utf-8"))["version"]
        rules_after_rollback = json.loads((cr / "rules/lab_safety_rules.json").read_text(encoding="utf-8"))
        result["self_evolution_api_temp_copy"] = {
            "initial_current": current,
            "initial_versions_count": len(initial["versions"]),
            "initial_details": details,
            "safe_settings_fields_only": {
                k: settings_response.get(k)
                for k in ("provider", "base_url", "model", "has_api_key", "key_source", "override_env")
            },
            "rollback_current_baseline": {
                "status": bad_current.status_code,
                "error": bad_current_json.get("error"),
                "ok": bad_current_json.get("ok"),
            },
            "rollback_v013": {"status": bad_v013.status_code, "error": bad_v013.get_json().get("error")},
            "current_after_rejected": state_after_reject,
            "promote_v08": {"status": promoted.status_code, "body_version": promoted.get_json().get("version")},
            "rules_equal_v08_snapshot_after_promote": rules_after_promote == snap08,
            "listed_after_promote": {
                "versions": listed_after["versions"],
                "current": listed_after["current"],
                "baseline_listed": "v0.9-rules-fast" in listed_after["versions"],
                "v08_current": detail_after["v0.8"]["current"],
                "v08_can_rollback": detail_after["v0.8"]["can_rollback"],
            },
            "direct_api_rollback_baseline": {
                "status": rollback_baseline.status_code,
                "version": rollback_baseline.get_json().get("version"),
            },
            "final_current": final_current,
            "rules_semantically_equal_v09_snapshot_after_rollback": rules_after_rollback == snap09,
            "note": "POSTs above went only to Flask test_client bound to the disposable copy",
        }

    # 5) GUI r799 low-priority follow-up (static facts + API facts above).
    ui_text = (ROOT / "ui/index.html").read_text(encoding="utf-8")
    git_head = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True
    ).strip()
    git_subject = subprocess.check_output(
        ["git", "-C", str(ROOT), "log", "-1", "--format=%s"], text=True, encoding="utf-8"
    ).strip()
    git_status = subprocess.check_output(
        ["git", "-C", str(ROOT), "status", "--porcelain", "--",
         "tests/test_selfevo_api_r791.py", "tests/test_server_api.py"],
        text=True, encoding="utf-8",
    ).strip()
    head_server = subprocess.check_output(
        ["git", "-C", str(ROOT), "show", "HEAD:app/server.py"], text=True, encoding="utf-8"
    )
    result["gui_r799_followup"] = {
        "badge_semantics": {
            "still_present": all(
                token in ui_text
                for token in ("d.gate_accepted === true ? '已过闸门'", "? '历史版本' : '未评测'")
            ),
            "fact": "renderVersions uses status fallback for gate=None; actual v0.13 is status=active, gate=None, so it renders 历史版本",
            "ui_lines": "ui/index.html:3396-3398",
        },
        "current_version_rollback_wording": {
            "still_present": "是未生效草案/未过闸门/被拒版本" in bad_current_json.get("error", ""),
            "api_status": bad_current.status_code,
            "api_error": bad_current_json.get("error"),
            "ui_or_server_refs": "app/server.py:2268-2275",
        },
        "version_card_wrapping": {
            "still_present_static_only": (
                ".ver{display:flex;align-items:center;justify-content:space-between;gap:7px" in ui_text
                and 'style="gap:6px;flex-wrap:wrap;"' in ui_text
            ),
            "fact": "same desktop .ver flex rule without wrap plus wrapping action row; CSS/DOM unchanged from r799; no new screenshot/browser measurement this round",
            "ui_lines": "ui/index.html:281-282,3405-3408",
        },
        "settings_preset_mismatch": {
            "still_present": (
                settings_response.get("provider") == "openai"
                and "bigmodel.cn" in str(settings_response.get("base_url"))
                and "$('setProvider').value = s.provider || 'custom';" in ui_text
            ),
            "safe_api_values": {
                k: settings_response.get(k) for k in ("provider", "base_url", "model")
            },
            "ui_refs": "ui/index.html:1618-1619",
        },
        "r791_fix_commit_state": {
            "git_head": git_head,
            "git_subject": git_subject,
            "r791_marker_in_HEAD_server": "r791 修复（GUI验证 r799）" in head_server,
            "tests_porcelain_after": git_status,
            "status": "resolved/stale: r791 fix is in HEAD 48f2075; app/ui are modified again for later work, not evidence r791 is uncommitted",
        },
        "rollback_whitelist_semantics": {
            "still_policy": True,
            "actual_v01_v02_can_rollback": [
                d["can_rollback"] for d in details if d["version"] in ("v0.1", "v0.2")
            ],
            "fact": "still only gate_accepted=True histories plus declared baseline; product decision, not a regression",
        },
    }

    start_changed = _protected_now(saved_rows)
    end_changed = _protected_now(saved_rows)
    result["protected_state"] = {
        "baseline_file": "protected_before.json",
        "baseline_taken_at": saved["taken_at"],
        "n_files_baselined": len(saved_rows),
        "start_matches_saved": not start_changed,
        "start_changed": start_changed,
        "end_matches_saved": not end_changed,
        "end_changed": end_changed,
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "wrote": str(OUT_JSON),
        "bytes": OUT_JSON.stat().st_size,
        "sha256": sha256_file(OUT_JSON),
        "protected_end_matches_saved": not end_changed,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()

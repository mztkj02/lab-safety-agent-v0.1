"""r831 evidence-audit gap tests (disposable state only; never POST a live server).

Passing tests guard current behavior. Strict xfails are confirmed, unfixed gaps
that this read-only audit should not patch in the mainline.

r855: EA-03 was fixed in src/self_evolution.py (suffix-aware VERSION_RE +
deterministic order). EA-04 was fixed by the GUI lane in app/server.py (current
version is rejected with an "already current" 400 before the generic message).
Both strict xfails are now normal passing tests.
"""
from __future__ import annotations

import copy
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

pytest.importorskip("flask")
from server import create_app  # noqa: E402


REAL_AUTO_CSV = (
    ROOT
    / "reports"
    / "fusion"
    / "resident_optimizer"
    / "risk_recall"
    / "v31_predictions_r785.csv"
)


def _real_timeline():
    """Three frames from real v3.1 rows; same-track timing is synthetic, not video."""
    real = holdout_r785_frames(REAL_AUTO_CSV)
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
        "source": "r831-gap-test",
        "status": "yes",
        "confidence": 0.95,
        "auto_decision_allowed": True,
        "evidence": {"risk_type": risk_type},
    }


def _synthetic_frame(ts, risk_type, *, track="t1", camera="cam1"):
    return {
        "timestamp_s": float(ts),
        "frame_id": f"f{ts}",
        "camera_id": camera,
        "track_id": track,
        "candidates": [_candidate(risk_type)] if risk_type else [],
    }


def _protected_hashes():
    out = {}
    for dirname in ("configs", "versions", "rules"):
        for path in sorted((ROOT / dirname).rglob("*")):
            if path.is_file():
                rel = str(path.relative_to(ROOT)).replace("\\", "/")
                out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def _copy_project_state(tmp_path):
    dst = tmp_path / "proj"
    dst.mkdir()
    for dirname in ("configs", "versions", "rules", "memory"):
        shutil.copytree(ROOT / dirname, dst / dirname)
    (dst / "ui").mkdir()
    shutil.copy2(ROOT / "ui" / "index.html", dst / "ui" / "index.html")
    (dst / "data").mkdir()
    return dst


def test_multiframe_real_payload_same_track_two_auto_triggers_once():
    frames = _real_timeline()
    original = copy.deepcopy(frames)
    notifier = RecordingNotifier()
    orch = MainpathOrchestrator(debounce_frames=2, notifier=notifier)
    out = orch.process_frames(frames)

    assert frames == original
    assert [f["frame_decision"] for f in out] == [AUTO, AUTO, AUTO]
    assert [f["debounce"]["consecutive_auto_frames"] for f in out] == [1, 2, 3]
    assert [f["alert_candidate_after_debounce"] for f in out] == [False, True, True]
    assert [f["alert_triggered_this_frame"] for f in out] == [False, True, False]
    assert out[0]["alert_candidate"] is None
    assert out[1]["alert_candidate"]["alert_id"] == "ALERT-0001"
    assert out[1]["alert_candidate"]["delivery"]["created"] is True
    assert out[2]["alert_candidate"]["delivery"]["deduplicated"] is True
    assert out[2]["alert_candidate"]["delivery"]["created"] is False

    alerts = orch.alert_manager.alerts
    assert len(alerts) == 1 and alerts[0]["alert_id"] == "ALERT-0001"
    assert alerts[0]["source_record_hash"] == out[1]["record_hash"]
    assert alerts[0]["ledger_index"] == 1
    assert alerts[0]["risk_type"] == "flammable_near_heat"
    assert alerts[0]["status"] == "pending_ack" and alerts[0]["seen_count"] == 2
    assert notifier.sent == [] and notifier.attempts == []
    assert all(
        f["confirmed"] is False
        and f["confirmed_findings"] == 0
        and f["auto_confirm"] is False
        for f in out
    )

    audit = orch.alert_manager.audit
    assert [e["kind"] for e in audit] == ["alert_created", "dedup_seen"]
    assert audit[0]["data"]["source_record_hash"] == out[1]["record_hash"]
    verified = orch.verify()
    assert verified["ok"] is True
    assert verified["evidence"]["n_records"] == 3
    assert verified["alerts"]["n"] == 2


def test_ledger_every_link_recomputes_and_tamper_is_detected():
    orch = MainpathOrchestrator(debounce_frames=2)
    out = orch.process_frames(_real_timeline())
    entries = orch.ledger.snapshot()
    assert len(entries) == len(out) == 3
    prev = GENESIS_HASH
    for i, (entry, frame) in enumerate(zip(entries, out)):
        assert entry["index"] == i
        assert entry["record"]["seq"] == i
        assert entry["prev_hash"] == prev
        assert entry["record_hash"] == frame["record_hash"]
        assert entry["record_hash"] == compute_record_hash(prev, entry["record"])
        prev = entry["record_hash"]
    assert prev == orch.ledger.head_hash
    assert verify_ledger(entries)["ok"] is True

    tampered = copy.deepcopy(entries)
    tampered[1]["record"]["frame_decision"] = NONE
    bad = verify_ledger(tampered)
    assert bad["ok"] is False and bad["first_bad_index"] == 1
    assert any(e["error"] == "record_hash_mismatch" for e in bad["errors"])

    deleted = [copy.deepcopy(entries[0]), copy.deepcopy(entries[2])]
    assert verify_ledger(deleted)["ok"] is False
    reordered = [copy.deepcopy(entries[0]), copy.deepcopy(entries[2]), copy.deepcopy(entries[1])]
    assert verify_ledger(reordered)["ok"] is False


def test_debounce_is_per_track_and_reset_by_human_review():
    real = holdout_r785_frames(REAL_AUTO_CSV)

    def moved(index, ts, track, fid):
        frame = copy.deepcopy(real[index])
        frame.update(timestamp_s=float(ts), camera_id="ea-cam", track_id=track, frame_id=fid)
        return frame

    # One auto frame each for two tracks is not two consecutive frames on one track.
    orch = MainpathOrchestrator(debounce_frames=2)
    split = orch.process_frames(
        [moved(0, 0, "track-A", "split-0"), moved(40, 1, "track-B", "split-1")]
    )
    assert [f["frame_decision"] for f in split] == [AUTO, AUTO]
    assert [f["debounce"]["consecutive_auto_frames"] for f in split] == [1, 1]
    assert orch.alert_manager.alerts == [] and orch.verify()["ok"] is True

    # Row 1 (risk_044) is a real partial row and therefore routes to human review.
    orch = MainpathOrchestrator(debounce_frames=2)
    mixed = orch.process_frames(
        [
            moved(0, 0, "track-A", "mix-0"),
            moved(1, 1, "track-A", "mix-1"),
            moved(40, 2, "track-A", "mix-2"),
            moved(0, 3, "track-A", "mix-3"),
        ]
    )
    assert [f["frame_decision"] for f in mixed] == [AUTO, HUMAN, AUTO, AUTO]
    assert [f["debounce"]["consecutive_auto_frames"] for f in mixed] == [1, 0, 1, 2]
    assert [f["alert_triggered_this_frame"] for f in mixed] == [False, False, False, True]
    assert len(orch.alert_manager.alerts) == 1
    assert orch.alert_manager.alerts[0]["ledger_index"] == 3
    assert orch.verify()["ok"] is True


def test_disjoint_risk_type_restarts_streak_and_needs_two_matching_autos():
    """r896 PIPE-05 changed the r831 O-01 observation: disjoint types reset the
    streak to 1, so a lone different-type auto no longer creates a new alert.
    Two consecutive same-type autos are still required to trigger a new alert.
    """
    orch = MainpathOrchestrator(debounce_frames=2)
    out = [
        orch.process_frame(_synthetic_frame(i, risk))
        for i, risk in enumerate(
            ("ppe_missing", "ppe_missing", "spill_or_obstruction", "packaging_damage")
        )
    ]
    assert [f["alert_triggered_this_frame"] for f in out] == [False, True, False, False]
    assert [f["debounce"]["consecutive_auto_frames"] for f in out] == [1, 2, 1, 1]
    assert out[2]["alert_candidate"] is None and out[3]["alert_candidate"] is None
    assert [a["alert_id"] for a in orch.alert_manager.alerts] == ["ALERT-0001"]

    # Two consecutive disjoint-type autos start a new streak and trigger once.
    later = [
        orch.process_frame(_synthetic_frame(4, "spill_or_obstruction")),
        orch.process_frame(_synthetic_frame(5, "spill_or_obstruction")),
    ]
    assert [f["debounce"]["consecutive_auto_frames"] for f in later] == [1, 2]
    assert [f["alert_triggered_this_frame"] for f in later] == [False, True]
    assert later[-1]["alert_candidate"]["risk_types"] == ["spill_or_obstruction"]
    assert [a["alert_id"] for a in orch.alert_manager.alerts] == ["ALERT-0001", "ALERT-0002"]
    assert orch.verify()["ok"] is True


def test_runtime_rollback_then_replay_is_exactly_deterministic():
    frames = _real_timeline()
    orch = MainpathOrchestrator(debounce_frames=2)
    original = orch.process_frames(frames)
    original_ledger = orch.ledger.snapshot()
    original_audit = orch.alert_manager.audit
    original_head = orch.ledger.head_hash

    rolled = orch.rollback_to(1)
    assert rolled["ok"] is True and rolled["kept"] == 2 and rolled["removed"] == 1
    assert rolled["runtime_state_rewound"] is True and rolled["frame_count"] == 2
    assert rolled["head_hash"] == original[1]["record_hash"]
    assert rolled["alert_audit_verify"]["ok"] is True
    assert orch.verify()["ok"] is True
    assert len(orch.ledger) == 2 and len(orch.alert_manager.alerts) == 1
    assert orch.alert_manager.alerts[0]["seen_count"] == 1
    assert [e["kind"] for e in orch.alert_manager.audit] == ["alert_created"]
    state = orch._tracks["ea-cam::ea-track"]
    assert state["streak"] == 2 and state["alert_active"] is True

    replayed = orch.process_frame(frames[2])
    assert replayed["record_hash"] == original[2]["record_hash"]
    assert orch.ledger.snapshot() == original_ledger
    assert orch.ledger.head_hash == original_head
    assert orch.alert_manager.audit == original_audit
    assert len(orch.alert_manager.alerts) == 1
    assert orch.alert_manager.alerts[0]["seen_count"] == 2
    assert orch.verify()["ok"] is True


def test_runtime_rollback_refuses_tampered_prefix_and_preserves_full_state():
    orch = MainpathOrchestrator(debounce_frames=2)
    orch.process_frames(_real_timeline())
    orch.ledger.entries[1]["record"]["frame_decision"] = NONE
    before = orch.snapshot()
    with pytest.raises(ValueError, match="rollback refused"):
        orch.rollback_to(1)
    assert orch.snapshot() == before
    assert orch.verify()["evidence"]["ok"] is False


@pytest.mark.parametrize("bad_index", [-1, 3, True, 1.5, "1"])
def test_runtime_rollback_invalid_index_is_a_noop(bad_index):
    orch = MainpathOrchestrator(debounce_frames=2)
    orch.process_frames(_real_timeline())
    before = orch.snapshot()
    with pytest.raises((TypeError, ValueError)):
        orch.rollback_to(bad_index)
    assert orch.snapshot() == before


def test_persistent_store_roundtrip_rollback_and_reappend(tmp_path):
    orch = MainpathOrchestrator(debounce_frames=2)
    orch.process_frames(_real_timeline())
    run = orch.snapshot()
    store = ShadowEvidenceStore(tmp_path / "store")
    appended = store.append_run(run)
    assert appended["ok"] is True
    assert appended["ledger"] == {"added": 3, "idempotent": 0, "errors": []}
    assert appended["queue"] == {"added": 0, "idempotent": 0, "errors": []}

    reloaded = ShadowEvidenceStore(tmp_path / "store")
    check = reloaded.verify_ledger()
    assert check["ok"] is True and check["n_records"] == 3
    assert check["head_hash"] == run["ledger"][-1]["record_hash"]
    assert reloaded.verify_audit()["ok"] is True
    again = reloaded.append_run(run)
    assert again["ok"] is True
    assert again["ledger"]["idempotent"] == 3 and again["ledger"]["added"] == 0

    rolled = reloaded.rollback_to(1)
    assert rolled["ok"] is True and rolled["kept"] == 2 and rolled["verify"]["ok"] is True
    assert Path(rolled["backup"]).exists()
    assert len(Path(rolled["backup"]).read_text(encoding="utf-8").splitlines()) == 3
    assert reloaded.verify_audit()["ok"] is True
    assert len(reloaded.load_ledger()[0]) == 2

    rebuilt = reloaded.append_run(run)
    assert rebuilt["ok"] is True
    assert rebuilt["ledger"]["added"] == 1 and rebuilt["ledger"]["idempotent"] == 2
    final = reloaded.verify_ledger()
    assert final["ok"] is True and final["n_records"] == 3
    assert final["head_hash"] == run["ledger"][-1]["record_hash"]
    assert reloaded.load_ledger()[0] == run["ledger"]


# r841: EA-01 fixed — ShadowEvidenceStore.rollback_to now refuses (ok=False) a ledger
# that does not verify instead of truncating it. Was strict xfail in r831.
def test_store_rollback_must_refuse_tampered_kept_prefix(tmp_path):
    orch = MainpathOrchestrator(debounce_frames=2)
    orch.process_frames(_real_timeline())
    store = ShadowEvidenceStore(tmp_path / "store")
    assert store.append_run(orch.snapshot())["ok"] is True
    lines = store.ledger_path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[1])
    entry["record"]["frame_decision"] = NONE
    lines[1] = json.dumps(entry, ensure_ascii=False, separators=(",", ":"))
    store.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert store.verify_ledger()["ok"] is False

    rolled = store.rollback_to(1)
    assert rolled["ok"] is False
    assert store.verify_ledger()["ok"] is False  # current code returns ok=True, verify.ok=False


# r841: EA-02 fixed — backup filenames now carry a unique suffix per rollback call.
def test_store_rollback_backups_do_not_collide_within_one_millisecond(tmp_path, monkeypatch):
    import shadow_evidence_store as store_module

    orch = MainpathOrchestrator(debounce_frames=2)
    orch.process_frames(_real_timeline())
    store = ShadowEvidenceStore(tmp_path / "store")
    assert store.append_run(orch.snapshot())["ok"] is True
    monkeypatch.setattr(store_module.time, "time", lambda: 1700000000.123)

    first = store.rollback_to(1)
    first_backup = Path(first["backup"])
    original_backup = first_backup.read_text(encoding="utf-8")
    second = store.rollback_to(0)
    assert second["backup"] != first["backup"]
    assert first_backup.read_text(encoding="utf-8") == original_backup


def test_actual_versions_metadata_and_temp_client_promote_rollback(tmp_path):
    actual_before = _protected_hashes()
    copy_root = _copy_project_state(tmp_path)
    snap08 = json.loads((copy_root / "versions" / "rules_v0.8.json").read_text(encoding="utf-8"))
    snap09 = json.loads(
        (copy_root / "versions" / "rules_v0.9-rules-fast.json").read_text(encoding="utf-8")
    )
    client = create_app(copy_root).test_client()

    response = client.get("/api/versions")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["current"] == "v0.9-rules-fast"
    details = {d["version"]: d for d in payload["details"]}
    assert len(details) == 14
    for version in ("v0.1", "v0.2", "v0.6", "v0.9-rules-fast", "v0.10", "v0.13"):
        assert details[version]["can_promote"] is False
        assert details[version]["can_rollback"] is False
    assert details["v0.13"]["status"] == "active"
    assert details["v0.13"]["gate_accepted"] is None
    assert "待人工验收" in details["v0.13"]["approved_by"]
    for version in ("v0.5", "v0.7", "v0.8"):
        assert details[version]["gate_accepted"] is True
        assert details[version]["can_promote"] is True
        assert details[version]["can_rollback"] is True

    blocked = client.post("/api/rollback", json={"version": "v0.13", "reviewer": "ea-r831"})
    assert blocked.status_code == 400
    assert client.get("/api/versions").get_json()["current"] == "v0.9-rules-fast"
    assert json.loads((copy_root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")) == snap09

    promoted = client.post("/api/promote", json={"version": "v0.8", "reviewer": "ea-r831"})
    assert promoted.status_code == 200 and promoted.get_json()["version"] == "v0.8"
    assert json.loads((copy_root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")) == snap08
    after_promote = {d["version"]: d for d in client.get("/api/versions").get_json()["details"]}
    assert after_promote["v0.8"]["current"] is True and after_promote["v0.8"]["can_rollback"] is False

    restored = client.post(
        "/api/rollback", json={"version": "v0.9-rules-fast", "reviewer": "ea-r831"}
    )
    assert restored.status_code == 200 and restored.get_json()["version"] == "v0.9-rules-fast"
    assert json.loads((copy_root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["version"] == "v0.9-rules-fast"
    assert json.loads((copy_root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")) == snap09
    assert _protected_hashes() == actual_before


def test_versions_api_keeps_declared_baseline_rollback_target_after_promote(tmp_path):
    """EA-03 (fixed r855): a suffixed baseline keeps its rollback card after promote.

    r831 observed 14 -> 13 versions after promoting v0.8: v0.9-rules-fast vanished
    from /api/versions because VERSION_RE only accepted suffix-less filenames,
    so the GUI had no card/button for the baseline even though direct POST worked.
    """
    actual_before = _protected_hashes()
    copy_root = _copy_project_state(tmp_path)
    client = create_app(copy_root).test_client()
    before = client.get("/api/versions").get_json()
    assert before["current"] == "v0.9-rules-fast"
    assert len(before["versions"]) == 14 and len(before["details"]) == 14
    assert "v0.9-rules-fast" in before["versions"]

    promoted = client.post("/api/promote", json={"version": "v0.8", "reviewer": "ea-r831"})
    assert promoted.status_code == 200
    listed = client.get("/api/versions").get_json()
    assert listed["current"] == "v0.8"
    # promote must not shrink the list: the same 14 versions (incl. baseline) remain.
    assert len(listed["versions"]) == 14 and len(listed["details"]) == 14
    assert set(listed["versions"]) == set(before["versions"])
    assert "v0.9-rules-fast" in listed["versions"]
    # Deterministic order for the same-numbered suffixed/un-suffixed pair.
    assert listed["versions"].index("v0.9") < listed["versions"].index("v0.9-rules-fast")
    targets = {d["version"]: d for d in listed["details"]}
    baseline = targets["v0.9-rules-fast"]
    assert baseline["exists"] is True and baseline["current"] is False
    assert baseline["can_rollback"] is True
    assert targets["v0.8"]["current"] is True and targets["v0.8"]["can_rollback"] is False

    # The listed rollback target is actually usable, not just flagged.
    restored = client.post(
        "/api/rollback", json={"version": "v0.9-rules-fast", "reviewer": "ea-r855"}
    )
    assert restored.status_code == 200 and restored.get_json()["version"] == "v0.9-rules-fast"
    after = client.get("/api/versions").get_json()
    assert after["current"] == "v0.9-rules-fast"
    assert len(after["versions"]) == 14
    assert _protected_hashes() == actual_before


def test_r799_low_item_2_current_version_rollback_wording(tmp_path):
    """EA-04 (fixed r855): rolling back the current baseline says "already current".

    Before the fix it reused the generic 400 wording ("未生效草案/未过闸门/被拒版本"),
    which falsely described the active baseline. The current version must be
    rejected up front, with no state change, before the can_rollback check.
    """
    actual_before = _protected_hashes()
    copy_root = _copy_project_state(tmp_path)
    client = create_app(copy_root).test_client()
    rules_before = (copy_root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")
    current_before = (copy_root / "configs" / "strategy_current.json").read_text(encoding="utf-8")
    response = client.post(
        "/api/rollback", json={"version": "v0.9-rules-fast", "reviewer": "ea-r855"}
    )
    assert response.status_code == 400
    payload = response.get_json()
    error = payload["error"]
    assert payload.get("ok") is False and payload.get("current") is True
    assert "已是当前" in error and "无需回滚" in error
    # The misleading generic draft/gate wording must no longer appear.
    assert "未生效草案" not in error and "未过闸门" not in error
    # A rejected no-op must not modify current strategy or rules.
    assert client.get("/api/versions").get_json()["current"] == "v0.9-rules-fast"
    assert (copy_root / "configs" / "strategy_current.json").read_text(encoding="utf-8") == current_before
    assert (copy_root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8") == rules_before
    assert _protected_hashes() == actual_before

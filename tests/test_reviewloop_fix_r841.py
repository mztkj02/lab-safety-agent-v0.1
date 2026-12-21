"""r841 reviewloop-fix tests: G1 auto self-evolution, G2 hash-ledger binding, G3 undo/rollback cascade.

Disposable tmp project roots + Flask test_client; never touches the live events.sqlite3.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from events import EventStore  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402
from mainpath_orchestrator_r788 import HUMAN, MainpathOrchestrator  # noqa: E402
from self_evolution import analyze_cases  # noqa: E402
from server import create_app  # noqa: E402
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402


# --------------------------------------------------------------------------- helpers
def _finding(risk_type="reagent_management", finding_id="stable", **extra):
    return {
        "finding_id": finding_id, "risk_type": risk_type, "status": "uncertain",
        "severity": "high", "confidence": 0.4,
        "evidence": "台面试剂未归位，标签不清", "recommendation": "现场核对并归位",
        **extra,
    }


def _report(findings, sample_id="s1"):
    return {"sample_id": sample_id, "generated_at": "2026-12-21T09:00:00+08:00",
            "findings": findings}


def _make_project(tmp_path, findings=None, sample_id="s1"):
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    (root / "ui" / "index.html").write_text("ok", encoding="utf-8")
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    if findings is not None:
        session = root / "reports" / "sessions" / sample_id
        session.mkdir(parents=True, exist_ok=True)
        (session / f"{sample_id}_report.json").write_text(
            json.dumps(_report(findings, sample_id), ensure_ascii=False), encoding="utf-8"
        )
    return root


def _human_run():
    """One partial frame -> HUMAN route, queue item mpq-0001 on ledger index 0."""
    orch = MainpathOrchestrator(debounce_frames=2)
    frame = {
        "timestamp_s": 0.0, "frame_id": "f-1", "camera_id": "cam", "track_id": "t1",
        "candidates": [{
            "risk_type": "reagent_management", "source": "r841-test", "status": "partial",
            "confidence": 0.4, "auto_decision_allowed": False,
            "evidence": {"risk_type": "reagent_management"},
        }],
    }
    out = orch.process_frame(frame)
    assert out["frame_decision"] == HUMAN and out["human_review_queue_id"] == "mpq-0001"
    assert out["ledger_index"] == 0
    return orch.snapshot(), out


def _finding_with_mainpath(out, risk_type="reagent_management"):
    return _finding(
        risk_type, finding_id="stable", needs_human_review=True,
        human_review_reason="upstream_partial",
        mainpath={
            "route_origin": "human_review_required",
            "ledger_index": out["ledger_index"],
            "record_hash": out["record_hash"], "prev_hash": out["prev_hash"],
            "queue_id": out["human_review_queue_id"],
        },
    )


def _queue(client):
    payload = client.get("/api/events/review-queue?limit=100").get_json() or {}
    assert payload.get("ok") is True
    return payload


def _cases(root):
    return json.loads((root / "memory" / "cases.json").read_text(encoding="utf-8"))


def _strategy_files(root):
    return sorted(p.name for p in (root / "versions").glob("strategy_v*.json"))


def _local_loop(root):
    return HumanReviewLoop(EventStore(root / "reports" / "events.sqlite3"))


# --------------------------------------------------------------------------- G1
def test_g1_change_types_auto_writes_case_and_draft_with_review_and_event_id(tmp_path):
    root = _make_project(tmp_path, [_finding()])
    client = create_app(root).test_client()
    queue = _queue(client)
    event_id = queue["events"][0]["event_id"]

    resp = client.post(f"/api/events/{event_id}/change-type", json={
        "reviewer": "张三", "correct_risk_type": "food_or_drink", "review_note": "现场核实为食品饮料",
    })
    assert resp.status_code == 200
    data = resp.get_json()
    review_id = data["review_id"]
    bridge = data["self_evolution"]
    assert bridge["ok"] is True and bridge["skipped"] is False
    assert bridge["created_case"] is True and bridge["created_draft"] is True
    assert bridge["case_id"] and bridge["draft_version"]
    assert data["evidence"]["ok"] is True and data["evidence"]["ledger_index"] is not None

    # No manual /api/feedback call: case + draft were produced by the review itself.
    cases = _cases(root)
    assert len(cases) == 1
    case = cases[0]
    assert case["case_id"] == bridge["case_id"]
    assert case["review_id"] == review_id and case["event_id"] == event_id
    assert case["review_action"] == "change-types"
    assert case["original_risk_type"] == "reagent_management"
    assert case["correct_risk_type"] == "food_or_drink"
    assert case["correct_risk_types"] == ["food_or_drink"]
    assert case["reviewer"] == "张三" and "现场核实为食品饮料" in case["note"]
    assert case["origin"] == "review_auto_feedback_r841"
    assert case["withdrawn"] is False

    draft_name = f"strategy_{bridge['draft_version']}.json"
    assert draft_name in _strategy_files(root)
    draft = json.loads((root / "versions" / draft_name).read_text(encoding="utf-8"))
    entry = draft["change_log"][-1]
    assert entry["to"] == bridge["draft_version"] == draft["version"]
    assert entry["review_id"] == review_id and entry["event_id"] == event_id
    assert entry["case_ids"] == [case["case_id"]]
    assert entry["origin"] == "review_auto_feedback_r841"
    assert entry["status"] == "pending_human_confirmation"
    assert case["case_id"] in json.dumps(draft, ensure_ascii=False)
    assert review_id in json.dumps(draft, ensure_ascii=False)

    # Self-evolution aggregate sees the new case.
    analysis = analyze_cases(root)
    assert analysis["total_cases"] == 1
    assert any(p["original"] == "reagent_management" and p["corrected"] == "food_or_drink"
               for p in analysis["confusion_pairs"])


def test_g1_confirm_and_reject_also_auto_feedback(tmp_path):
    root = _make_project(tmp_path, [
        _finding("reagent_management", finding_id="a"),
        _finding("ppe_missing", finding_id="b"),
    ])
    client = create_app(root).test_client()
    queue = _queue(client)
    by_type = {e["risk_type"]: e for e in queue["events"]}
    assert set(by_type) == {"reagent_management", "ppe_missing"}

    confirm = client.post(f"/api/events/{by_type['reagent_management']['event_id']}/confirm", json={
        "reviewer": "李四", "review_note": "图片核实成立",
    }).get_json()
    assert confirm["self_evolution"]["ok"] is True
    reject = client.post(f"/api/events/{by_type['ppe_missing']['event_id']}/reject", json={
        "reviewer": "王五", "review_note": "现场确认为误报",
    }).get_json()
    assert reject["self_evolution"]["ok"] is True

    cases = _cases(root)
    assert len(cases) == 2
    by_action = {c["review_action"]: c for c in cases}
    assert by_action["confirm"]["correct_risk_type"] == "reagent_management"
    assert by_action["confirm"]["review_id"] == confirm["review_id"]
    assert by_action["confirm"]["event_id"] == by_type["reagent_management"]["event_id"]
    assert by_action["reject"]["correct_risk_type"] == "normal"
    assert by_action["reject"]["review_id"] == reject["review_id"]
    assert by_action["reject"]["event_id"] == by_type["ppe_missing"]["event_id"]
    assert len(_strategy_files(root)) == 2
    for r in (confirm, reject):
        assert r["self_evolution"]["draft_version"] in {"v0.10", "v0.11"}
    assert analyze_cases(root)["false_positive_count"] == 1


def test_g1_ensure_review_feedback_is_idempotent_per_review(tmp_path):
    root = _make_project(tmp_path, [_finding()])
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    event_id = _queue(client)["events"][0]["event_id"]
    review = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "复核确认",
    }).get_json()
    assert review["self_evolution"]["created_case"] is True
    cases_before = _cases(root)
    versions_before = _strategy_files(root)
    assert len(cases_before) == 1 and len(versions_before) == 1

    # Re-running the auto bridge for the SAME review must not add a case or a draft.
    again1 = loop.ensure_review_feedback(review["review_id"])
    again2 = loop.ensure_review_feedback(review["review_id"])
    for again in (again1, again2):
        assert again["ok"] is True
        assert again["created_case"] is False and again["created_draft"] is False
        assert again["case_id"] == review["self_evolution"]["case_id"]
        assert again["draft_version"] == review["self_evolution"]["draft_version"]
    assert len(_cases(root)) == 1
    assert _strategy_files(root) == versions_before

    # A duplicate HTTP confirm is a NEW review record, but the idempotent retry of
    # its own feedback still leaves exactly one case per review (no extra on retry).
    dup = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "复核确认",
    }).get_json()
    assert dup["review_id"] != review["review_id"]
    _ = loop.ensure_review_feedback(dup["review_id"])
    assert len(_cases(root)) == 2  # one case per review_id, retry did not add a third


# --------------------------------------------------------------------------- G2
def test_g2_review_mirror_is_hash_chained_and_tamper_of_reviewed_row_fails_verify(tmp_path):
    root = _make_project(tmp_path, [_finding()])
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    event_id = _queue(client)["events"][0]["event_id"]
    resp = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "确认成立",
    })
    assert resp.status_code == 200
    review_id = resp.get_json()["review_id"]

    entries, _ = loop.evidence_store.load_ledger()
    mirrors = [e for e in entries if e["record"].get("record_type") == "review_action_mirror_r841"]
    assert len(mirrors) == 1
    rec = mirrors[0]["record"]
    assert rec["review_id"] == review_id and rec["event_id"] == event_id
    assert rec["action"] == "confirm"
    assert rec["feedback"]["ok"] is True and rec["feedback"]["case_id"]

    # hash chain reaches the mirror and verify covers the live EventStore row
    v = loop.verify_evidence()
    assert v["ok"] is True, v.get("errors")
    assert v["review_bindings"]["ok"] is True and v["review_bindings"]["review_mirrors"] == 1
    assert v["review_bindings"]["events_covered"] == 1
    assert v["review_bindings"]["coverage"]["actions_covered"] == 1
    assert v["review_bindings"]["coverage"]["missing_mirrors"] == []
    assert loop.feedback()["evidence"]["ok"] is True
    assert client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"] is True

    # --- tamper the already-reviewed row in events.sqlite3 (status + risk_type) ---
    db = root / "reports" / "events.sqlite3"
    con = sqlite3.connect(db)
    con.execute("UPDATE events SET status='pending', reviewer='', reviewed_at='', risk_type='spoofed_type' WHERE event_id=?",
                (event_id,))
    con.commit()
    con.close()
    bad = loop.verify_evidence()
    assert bad["ok"] is False
    codes = [e["error"] for e in bad["review_bindings"]["errors"]]
    assert "live_event_digest_mismatch" in codes
    assert loop.feedback()["evidence"]["ok"] is False
    assert client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"] is False


def test_g2_tamper_of_case_or_ledger_mirror_is_detected(tmp_path):
    # (a) tampering the auto-created case content breaks the binding
    root = _make_project(tmp_path / "a", [_finding()])
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    event_id = _queue(client)["events"][0]["event_id"]
    review = client.post(f"/api/events/{event_id}/reject", json={
        "reviewer": "张三", "review_note": "误报",
    }).get_json()
    case_id = review["self_evolution"]["case_id"]
    assert loop.verify_evidence()["ok"] is True
    cases = _cases(root)
    for c in cases:
        if c["case_id"] == case_id:
            c["correct_risk_type"] = "normal"
            c["note"] = "TAMPERED NOTE"
    (root / "memory" / "cases.json").write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    tampered_case = loop.verify_evidence()
    assert tampered_case["ok"] is False
    assert "feedback_case_digest_mismatch" in [e["error"] for e in tampered_case["review_bindings"]["errors"]]

    # (b) editing a mirror record in ledger.jsonl breaks the hash chain
    root_b = _make_project(tmp_path / "b", [_finding()])
    app_b = create_app(root_b)
    client_b = app_b.test_client()
    loop_b = app_b.config["REVIEW_LOOP"]
    ev_b = _queue(client_b)["events"][0]["event_id"]
    client_b.post(f"/api/events/{ev_b}/confirm", json={"reviewer": "张三"})
    lines = loop_b.evidence_store.ledger_path.read_text(encoding="utf-8").splitlines()
    obj = json.loads(lines[-1])
    obj["record"]["after_status"] = "spoofed"
    lines[-1] = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    loop_b.evidence_store.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    broken = loop_b.verify_evidence()
    assert broken["ok"] is False and broken["first_bad_index"] == len(lines) - 1

    # (c) removing the tail mirror without an audited rollback -> coverage error
    root_c = _make_project(tmp_path / "c", [_finding()])
    app_c = create_app(root_c)
    client_c = app_c.test_client()
    loop_c = app_c.config["REVIEW_LOOP"]
    ev_c = _queue(client_c)["events"][0]["event_id"]
    client_c.post(f"/api/events/{ev_c}/confirm", json={"reviewer": "张三"})
    keep = loop_c.evidence_store.ledger_path.read_text(encoding="utf-8").splitlines()[:-1]
    loop_c.evidence_store.ledger_path.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="utf-8")
    lost = loop_c.verify_evidence()
    assert lost["ok"] is False
    codes = [e["error"] for e in lost["review_bindings"]["errors"]]
    assert "action_mirror_missing" in codes


def test_g2_manual_feedback_enters_ledger_and_review_id_is_idempotent(tmp_path):
    root = _make_project(tmp_path, [_finding()])
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    payload = {
        "sample_id": "s1", "original_risk_type": "reagent_management",
        "correct_risk_type": "normal", "note": "台面整洁无风险", "reviewer": "张三",
        "review_id": "rev_manual_r841",
    }
    first = client.post("/api/feedback", json=payload)
    assert first.status_code == 200
    data = first.get_json()
    assert data["ok"] is True and data["ledger"]["ok"] is True
    assert data["feedback_id"].startswith("fb_") and data["case_id"].startswith("case_fb_")
    assert len(_cases(root)) == 1 and len(_strategy_files(root)) == 1

    entries, _ = loop.evidence_store.load_ledger()
    fbm = [e["record"] for e in entries if e["record"].get("record_type") == "feedback_mirror_r841"]
    assert len(fbm) == 1
    assert fbm[0]["feedback_id"] == data["feedback_id"]
    assert fbm[0]["case_id"] == data["case_id"]
    assert fbm[0]["draft_version"] == data["version"]
    v = loop.verify_evidence()
    assert v["ok"] is True
    assert v["review_bindings"]["feedback_mirrors"] == 1
    assert loop.feedback()["evidence"]["ok"] is True

    # same review_id again -> 200 idempotent, no second case/draft/mirror
    second = client.post("/api/feedback", json=payload)
    assert second.status_code == 200
    again = second.get_json()
    assert again["ok"] is True and again.get("idempotent") is True
    assert again["case_id"] == data["case_id"] and again["version"] == data["version"]
    assert len(_cases(root)) == 1 and len(_strategy_files(root)) == 1
    entries2, _ = loop.evidence_store.load_ledger()
    assert len(entries2) == len(entries)
    assert loop.verify_evidence()["ok"] is True


def test_g2_resolve_is_mirrored_and_verified_like_other_reviews(tmp_path):
    root = _make_project(tmp_path, [_finding()])
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    event_id = _queue(client)["events"][0]["event_id"]
    assert client.post(f"/api/events/{event_id}/confirm", json={"reviewer": "张三"}).status_code == 200
    resolved = client.post(f"/api/events/{event_id}/review", json={
        "action": "resolve", "reviewer": "李四", "resolution": "已通知负责人",
    })
    assert resolved.status_code == 200
    rj = resolved.get_json()
    assert rj["event"]["status"] == "resolved"
    assert rj["action"] == "resolve" and rj["evidence"]["ok"] is True
    entries, _ = loop.evidence_store.load_ledger()
    assert entries[-1]["record"]["action"] == "resolve"
    assert entries[-1]["record"]["review_id"] == rj["review_id"]
    v = loop.verify_evidence()
    assert v["ok"] is True, v.get("errors")
    assert v["review_bindings"]["coverage"]["actions_covered"] == 2
    assert client.get("/api/review-loop/feedback").get_json()["evidence"]["ok"] is True
    # resolve joins the unified undo path; undoing it restores the confirmed row and verifies
    undone = client.post(f"/api/events/{event_id}/review/undo", json={
        "reviewer": "王五", "review_note": "撤销处置",
    }).get_json()
    assert undone["event"]["status"] == "confirmed"
    assert loop.verify_evidence()["ok"] is True


# --------------------------------------------------------------------------- G3
def test_g3_undo_cascades_case_draft_shadow_queue_and_appends_undo_mirror(tmp_path):
    snapshot, out = _human_run()
    root = _make_project(tmp_path, [_finding_with_mainpath(out)])
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]

    # seed the review ledger store with the same frame run (frame ledger + shadow queue item)
    appended = loop.evidence_store.append_run(snapshot)
    assert appended["ok"] is True and appended["ledger"]["added"] == 1
    assert appended["queue"]["added"] == 1
    queue_item = loop.evidence_store.export_human_review_queue()[0]
    assert queue_item["queue_id"] == "mpq-0001" and queue_item["status"] == "pending"
    assert len(loop.evidence_store.load_ledger()[0]) == 1

    event_id = _queue(client)["events"][0]["event_id"]
    confirmed = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "确认风险成立",
    }).get_json()
    review_id = confirmed["review_id"]
    assert confirmed["shadow_queue"]["ok"] is True
    assert confirmed["shadow_queue"]["before_status"] == "pending"
    assert confirmed["shadow_queue"]["after_status"] == "closed"
    assert loop.evidence_store.export_human_review_queue()[0]["status"] == "closed"
    assert len(loop.evidence_store.load_ledger()[0]) == 2  # frame + review mirror
    case_id = confirmed["self_evolution"]["case_id"]
    draft_version = confirmed["self_evolution"]["draft_version"]
    assert _cases(root)[0]["review_id"] == review_id
    assert loop.verify_evidence()["ok"] is True

    # ---- undo: event + case + draft + shadow queue + ledger all rewound ----
    undone = client.post(f"/api/events/{event_id}/review/undo", json={
        "reviewer": "李四", "review_note": "误操作撤销", "review_id": review_id,
    })
    assert undone.status_code == 200
    uj = undone.get_json()
    assert uj["event"]["status"] == "uncertain" and uj["event"]["risk_type"] == "reagent_management"
    cascade = uj["cascade"]
    assert cascade["error"] == ""
    assert [c["case_id"] for c in cascade["cases"]] == [case_id]
    assert [d["version"] for d in cascade["drafts"]] == [draft_version]
    assert uj["shadow_queue"]["ok"] is True and uj["shadow_queue"]["restored_status"] == "pending"
    assert uj["evidence"]["ok"] is True

    # case is a withdrawn tombstone, not an active correction
    case = _cases(root)[0]
    assert case["withdrawn"] is True and case["undo_review_id"] == uj["review_id"]
    assert analyze_cases(root)["total_cases"] == 0
    assert analyze_cases(root)["withdrawn_cases"] == 1
    # draft kept with change_log addendum
    draft_path = root / "versions" / f"strategy_{draft_version}.json"
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    assert draft["withdrawn"] is True and draft.get("undo_review_id") == uj["review_id"]
    entry = draft["change_log"][-1]
    assert entry["status"] == "withdrawn" and entry["withdrawn_by"] == "李四"
    assert entry["undo_review_id"] == uj["review_id"]
    assert entry["previous_status"] == "pending_human_confirmation"
    # target config untouched
    assert json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["version"] == "v0.9-rules-fast"
    # shadow queue restored
    assert loop.evidence_store.export_human_review_queue()[0]["status"] == "pending"
    # queue still has one item (= event reappears in event review queue)
    assert _queue(client)["count"] == 1
    # ledger has frame + review + undo mirror; everything verifies
    entries, _ = loop.evidence_store.load_ledger()
    assert len(entries) == 3
    rec = entries[-1]["record"]
    assert rec["record_type"] == "review_action_mirror_r841" and rec["action"] == "undo"
    assert rec["undone_review_id"] == review_id
    assert rec["withdrawn_cases"][0]["case_id"] == case_id
    assert rec["withdrawn_drafts"][0]["version"] == draft_version
    assert rec["shadow_queue"]["restored_status"] == "pending"
    v = loop.verify_evidence()
    assert v["ok"] is True, v.get("errors")
    assert v["review_bindings"]["review_mirrors"] == 2

    # ---- resubmit after undo: new case/draft, but no duplicate ACTIVE case ----
    again = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "再次确认",
    }).get_json()
    assert again["review_id"] != review_id
    assert again["self_evolution"]["created_case"] is True
    assert again["self_evolution"]["case_id"] != case_id
    active = [c for c in _cases(root) if not c.get("withdrawn")]
    assert len(active) == 1 and active[0]["review_id"] == again["review_id"]
    assert len(_cases(root)) == 2 and analyze_cases(root)["total_cases"] == 1
    assert len(_strategy_files(root)) == 2  # old withdrawn + new pending draft
    assert loop.evidence_store.export_human_review_queue()[0]["status"] == "closed"
    v2 = loop.verify_evidence()
    assert v2["ok"] is True, v2.get("errors")


def test_g3_api_rollback_withdraws_feedback_draft_instead_of_400(tmp_path):
    root = _make_project(tmp_path, [_finding()])
    # an ordinary ungated draft (no feedback origin) must still be rejected with 400
    strategy = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    strategy["version"] = "v0.20"
    strategy["change_log"] = [{"from": "v0.9-rules-fast", "to": "v0.20", "status": "pending_human_confirmation", "changes": ["manual"]}]
    (root / "versions" / "strategy_v0.20.json").write_text(json.dumps(strategy, ensure_ascii=False), encoding="utf-8")

    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    event_id = _queue(client)["events"][0]["event_id"]
    confirmed = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "确认",
    }).get_json()
    version = confirmed["self_evolution"]["draft_version"]
    assert version != "v0.20"
    assert client.post("/api/rollback", json={"version": "v0.20", "reviewer": "张三"}).status_code == 400

    rolled = client.post("/api/rollback", json={"version": version, "reviewer": "张三"})
    assert rolled.status_code == 200
    rj = rolled.get_json()
    assert rj["ok"] is True and rj["withdrawn"] is True and rj["status"] == "withdrawn"
    assert rj["current"] == str(root / "configs" / "strategy_current.json")
    assert rj["withdraw_evidence"]["ok"] is True
    assert json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["version"] == "v0.9-rules-fast"
    draft = json.loads((root / "versions" / f"strategy_{version}.json").read_text(encoding="utf-8"))
    assert draft["change_log"][-1]["status"] == "withdrawn"
    assert analyze_cases(root)["total_cases"] == 0 and analyze_cases(root)["withdrawn_cases"] == 1
    assert _cases(root)[0]["withdrawn"] is True
    entries, _ = loop.evidence_store.load_ledger()
    withdraw_mirror = entries[-1]["record"]
    assert withdraw_mirror["action"] == "withdraw" and withdraw_mirror["draft_version"] == version
    assert withdraw_mirror["withdrawn_review_id"] == confirmed["review_id"]
    assert withdraw_mirror["reviewer"] == "张三"
    assert loop.verify_evidence()["ok"] is True
    # idempotent second call: already withdrawn -> still 200, no error
    rolled2 = client.post("/api/rollback", json={"version": version, "reviewer": "张三"})
    assert rolled2.status_code == 200 and rolled2.get_json()["withdrawn"] is True
    assert len(loop.evidence_store.load_ledger()[0]) == len(entries)  # no duplicate withdraw mirror
    # draft was never promoted; current version and rules unchanged
    assert json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["version"] == "v0.9-rules-fast"
    assert loop.verify_evidence()["ok"] is True


# --------------------------------------------------------------------------- ShadowEvidenceStore.rollback_to
def _rec(ts, fid):
    return {"timestamp_s": ts, "frame_id": fid, "camera_id": "cam", "track_id": "t1",
            "candidates": [{"risk_type": "reagent_management"}]}  # missing fields -> human_review


def test_shadow_rollback_rewinds_queue_statuses_and_flags_with_ledger(tmp_path):
    from autonomous_risk_orchestrator import orchestrate

    store = ShadowEvidenceStore(tmp_path / "store")
    run = orchestrate([_rec(0.0, "f0"), _rec(1.0, "f1"), _rec(2.0, "f2")])
    assert store.append_run(run)["ok"] is True
    assert len(store.export_human_review_queue()) == 3
    qids = [q["queue_id"] for q in store.export_human_review_queue()]
    assert store.mark_human_review_status(qids[0], "closed", "u", "checked", now_s=10)["ok"]
    assert store.mark_human_review_status(qids[1], "in_review", "u", "checking", now_s=11)["ok"]
    assert [q["status"] for q in store.export_human_review_queue()] == ["closed", "in_review", "pending"]

    # rollback to ledger index 1: frame/queue entry at index 2 and BOTH status marks (anchored at head 2) are dropped
    rolled = store.rollback_to(1)
    assert rolled["ok"] is True and rolled["kept"] == 2
    assert rolled["queue"] == {"before": 3, "kept": 2, "dropped": 1}
    assert rolled["queue_events"] == {"before": 2, "kept": 0, "dropped": 2}
    q = store.export_human_review_queue()
    assert [x["queue_id"] for x in q] == qids[:2]
    assert [x["status"] for x in q] == ["pending", "pending"]
    assert len(store._queue_events()) == 0
    assert all(x["confirmed"] is False and x["auto_confirm"] is False and x["confirmed_findings"] == 0 for x in q)
    assert store.verify_ledger()["ok"] is True and store.verify_audit()["ok"] is True
    assert Path(rolled["backup"]).exists() and Path(rolled["queue_backup"]).exists()

    # replaying the same run restores ledger + queue exactly (all pending again)
    again = store.append_run(run)
    assert again["ledger"]["added"] == 1 and again["queue"]["added"] == 1
    assert [x["status"] for x in store.export_human_review_queue()] == ["pending", "pending", "pending"]
    assert store.verify_ledger()["ok"] is True


def test_shadow_rollback_refuses_tampered_ledger_and_backups_do_not_collide(tmp_path, monkeypatch):
    from autonomous_risk_orchestrator import orchestrate

    store = ShadowEvidenceStore(tmp_path / "store")
    run = orchestrate([_rec(0.0, "f0"), _rec(1.0, "f1"), _rec(2.0, "f2")])
    assert store.append_run(run)["ok"] is True

    # EA-01: a tampered current ledger must be refused, not silently truncated
    lines = store.ledger_path.read_text(encoding="utf-8").splitlines()
    obj = json.loads(lines[1])
    obj["record"]["frame_decision"] = "suppressed"
    lines[1] = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    store.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    before_bytes = store.ledger_path.read_bytes()
    bad = store.rollback_to(1)
    assert bad["ok"] is False and bad["error"] == "ledger_verify_failed"
    assert store.ledger_path.read_bytes() == before_bytes
    assert store.verify_ledger()["ok"] is False

    # fresh store for EA-02 (backup filenames must be unique within the same millisecond)
    store2 = ShadowEvidenceStore(tmp_path / "store2")
    assert store2.append_run(run)["ok"] is True
    import shadow_evidence_store as store_module
    monkeypatch.setattr(store_module.time, "time", lambda: 1700000000.123)
    first = store2.rollback_to(1)
    first_backup = Path(first["backup"])
    original = first_backup.read_text(encoding="utf-8")
    second = store2.rollback_to(0)
    assert second["ok"] is True
    assert second["backup"] != first["backup"]
    assert first_backup.read_text(encoding="utf-8") == original
    assert store2.verify_ledger()["ok"] is True


def test_shadow_rollback_over_review_mirrors_keeps_verify_honest_and_replay_reviews(tmp_path):
    snapshot, out = _human_run()
    root = _make_project(tmp_path, [_finding_with_mainpath(out)])
    app = create_app(root)
    client = app.test_client()
    loop = app.config["REVIEW_LOOP"]
    store = loop.evidence_store
    assert store.append_run(snapshot)["ok"] is True
    event_id = _queue(client)["events"][0]["event_id"]
    first = client.post(f"/api/events/{event_id}/confirm", json={
        "reviewer": "张三", "review_note": "确认",
    }).get_json()
    assert len(store.load_ledger()[0]) == 2
    assert store.verify_ledger()["ok"] is True

    # roll the ledger back to the frame entry: the review mirror + queue mark go away,
    # the EventStore review row remains -> verify tolerates it only because the rollback is audited.
    rolled = store.rollback_to(0)
    assert rolled["ok"] is True and rolled["kept"] == 1
    assert rolled["removed_review_ids"] == [first["review_id"]]
    assert rolled["queue_events"]["dropped"] == 1
    assert store.export_human_review_queue()[0]["status"] == "pending"
    ver = store.verify_ledger()
    assert ver["ok"] is True, ver.get("errors")
    assert ver["review_bindings"]["coverage"]["rolled_back_by_store"] == 1

    # replay the frame run, then review again: new mirror appended at index 1; old action stays tolerated
    assert store.append_run(snapshot)["ok"] is True
    again = client.post(f"/api/events/{event_id}/change-type", json={
        "reviewer": "李四", "correct_risk_type": "food_or_drink", "review_note": "改类",
    }).get_json()
    assert again["evidence"]["ok"] is True
    entries, _ = store.load_ledger()
    assert len(entries) == 2 and entries[-1]["record"]["review_id"] == again["review_id"]
    v = store.verify_ledger()
    assert v["ok"] is True, v.get("errors")
    assert v["review_bindings"]["coverage"]["actions_covered"] == 1
    assert v["review_bindings"]["coverage"]["rolled_back_by_store"] == 1

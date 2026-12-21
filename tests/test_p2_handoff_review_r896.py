"""r896 P2 handoff regressions: PIPE-08 record_only, PREFS-08 resolved guard, P3-11 cross-instance lock."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import human_review_loop as hrl  # noqa: E402
from events import EventStore  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402


def _finding(fid: str, **extra) -> dict:
    row = {
        "finding_id": fid, "risk_type": "reagent_management", "status": "uncertain",
        "severity": "high", "confidence": 0.4, "evidence": "x", "needs_human_review": True,
    }
    row.update(extra)
    return row


def _seed(tmp_path: Path, findings: list[dict], *, qids: tuple[str, ...] = ()) -> tuple[EventStore, str]:
    db = tmp_path / "events.sqlite3"
    store = EventStore(db)
    store.import_report(
        {"sample_id": "s1", "generated_at": "2026-12-21T09:00:00+08:00", "findings": findings},
        report_id="r1",
    )
    loop = HumanReviewLoop(store, project_root=tmp_path, auto_evolve=False, auto_dataset=False)
    for qid in qids:
        loop.evidence_store.append_queue_entry({"queue_id": qid, "status": "pending", "frame_id": "f"})
    return store, loop


def test_pipe08_record_only_is_not_pending(tmp_path):
    ro = _finding("ro", record_only=True, needs_human_review=False, status="uncertain", confidence=0.2)
    normal = _finding("normal", confidence=0.2)
    store, loop = _seed(tmp_path, [ro, normal])
    events = {e["finding"].get("finding_id"): e for e in store.list_events()}
    assert loop._reasons(events["ro"])[0] == []
    pending = loop.list_pending()
    assert [p["finding"].get("finding_id") for p in pending] == ["normal"]
    # Re-enabling human review (the global pref is outside this class) must not resurrect
    # record_only rows: they are filtered from both _reasons and list_pending itself.
    assert all("error" not in p for p in pending)


def test_prefs08_resolved_rejects_verdict_actions_but_undo_still_works(tmp_path):
    store, loop = _seed(tmp_path, [_finding("f1")])
    ev = store.list_events()[0]["event_id"]
    first = loop.submit(ev, "confirm", "alice")
    resolved = loop.resolve(ev, "bob", "done", "已通知负责人")
    assert resolved["event"]["status"] == "resolved"
    before = store.get_event(ev)
    entries_before = len(loop.evidence_store.load_ledger(recover_tail=False)[0])
    for action, kw in (("confirm", {}), ("reject", {}),
                       ("change-types", {"risk_type": "reagent_management"})):
        with pytest.raises(ValueError, match="resolved|已处置|撤销"):
            loop.submit(ev, action, "carol", "should reject", **kw)
    assert store.get_event(ev)["status"] == "resolved"
    assert len(loop.evidence_store.load_ledger(recover_tail=False)[0]) == entries_before
    # The disposition must remain undoable; after undo the event can be reviewed again.
    u = loop.undo(ev, "dave", "撤销处置", resolved["review_id"])
    assert u["event"]["status"] == "confirmed"
    again = loop.submit(ev, "reject", "carol", "re-review after undo")
    assert again["event"]["status"] == "rejected"
    assert loop.verify_evidence()["ok"] is True


def test_p3_11_evidence_critical_uses_shared_store_lock(tmp_path, monkeypatch):
    store, loop = _seed(tmp_path, [_finding("f1")], qids=("q1",))
    ev = store.list_events()[0]["event_id"]
    called: list[str] = []
    real = hrl._exclusive_store_lock

    def spy(root):
        called.append(str(root))
        return real(root)

    monkeypatch.setattr(hrl, "_exclusive_store_lock", spy, raising=False)
    loop.submit(ev, "confirm", "alice")
    assert called and called[0] == str(loop.evidence_store.root)


def test_p3_11_two_loop_instances_keep_queue_anchors_correct(tmp_path):
    f1 = _finding("f1", mainpath={"queue_id": "q1", "ledger_index": 0, "record_hash": "a"})
    f2 = _finding("f2", mainpath={"queue_id": "q2", "ledger_index": 1, "record_hash": "b"})
    store, seed_loop = _seed(tmp_path, [f1, f2], qids=("q1", "q2"))
    events = {e["finding"].get("finding_id"): e["event_id"] for e in store.list_events()}
    db = tmp_path / "events.sqlite3"
    loop1 = HumanReviewLoop(EventStore(db), project_root=tmp_path, auto_evolve=False, auto_dataset=False)
    loop2 = HumanReviewLoop(EventStore(db), project_root=tmp_path, auto_evolve=False, auto_dataset=False)
    assert loop1.evidence_store is not loop2.evidence_store
    entered = threading.Event()
    release = threading.Event()

    def wrap(orig):
        def synchronized():
            idx = orig()
            entered.set()
            release.wait(2.0)
            return idx
        return synchronized

    loop1._next_ledger_index = wrap(loop1._next_ledger_index)
    loop2._next_ledger_index = wrap(loop2._next_ledger_index)
    results = []
    errors = []

    def call(loop, ev):
        try:
            results.append(loop.submit(ev, "confirm", "alice"))
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = threading.Thread(target=call, args=(loop1, events["f1"]))
    t1.start()
    assert entered.wait(2.0)
    t2 = threading.Thread(target=call, args=(loop2, events["f2"]))
    t2.start()
    time.sleep(0.25)
    release.set()
    t1.join(6.0)
    t2.join(6.0)
    assert not t1.is_alive() and not t2.is_alive() and not errors and len(results) == 2
    entries, _ = loop1.evidence_store.load_ledger(recover_tail=False)
    anchors = {e.get("queue_id"): e.get("_ledger_head_index")
               for e in loop1.evidence_store._queue_events()}
    for r in results:
        rid = r["review_id"]
        qid = r["shadow_queue"]["queue_id"]
        mirror = next(e for e in entries
                      if e["record"].get("review_id") == rid
                      and e["record"].get("record_type") == "review_action_mirror_r841")
        assert anchors[qid] == mirror["index"]
    assert loop1.verify_evidence()["ok"] is True

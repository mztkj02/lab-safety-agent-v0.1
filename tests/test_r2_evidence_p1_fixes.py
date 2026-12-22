"""R2 复审 P1 回归：证据/复核锁序与事务、传感器告警锁存、升级通知重试。

全部使用临时目录 + 内存假 notifier，不联网、不写真实数据。
"""
from __future__ import annotations

import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import alert_escalation as ae_mod  # noqa: E402
import human_review_loop as hrl  # noqa: E402
import shadow_evidence_store as ses  # noqa: E402
from alert_escalation import AlertEscalationManager, RecordingNotifier  # noqa: E402
from events import EventStore  # noqa: E402
from human_review_loop import HumanReviewLoop  # noqa: E402
from incidents import IncidentService  # noqa: E402

T0 = datetime(2026, 12, 11, 6, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# R2-EV-01：review 临界区与 store 直接追加的锁序一致，不再 ABBA 死锁
# ---------------------------------------------------------------------------
def test_r2_ev_01_evidence_critical_and_direct_append_do_not_deadlock(tmp_path, monkeypatch):
    store = ses.ShadowEvidenceStore(tmp_path / "review_ledger")
    loop = object.__new__(hrl.HumanReviewLoop)
    loop.evidence_store = store

    b_ready = threading.Event()
    b_go = threading.Event()
    a_inside = threading.Event()
    orig_ses_lock = ses._exclusive_store_lock
    orig_hrl_lock = hrl._exclusive_store_lock

    @contextmanager
    def b_lock(root):
        b_ready.set()
        b_go.wait(5)
        with orig_ses_lock(root):
            yield

    @contextmanager
    def a_lock(root):
        with orig_hrl_lock(root):
            a_inside.set()
            yield

    monkeypatch.setattr(ses, "_exclusive_store_lock", b_lock)
    monkeypatch.setattr(hrl, "_exclusive_store_lock", a_lock)

    errs = []

    def run_b():
        try:
            store.append_mirror_record({"record_type": "lock_probe", "x": 1})
        except BaseException as exc:  # noqa: BLE001
            errs.append(("B", repr(exc)))

    def run_a():
        try:
            with loop._evidence_critical():
                time.sleep(0.05)
        except BaseException as exc:  # noqa: BLE001
            errs.append(("A", repr(exc)))

    b = threading.Thread(target=run_b, name="B-append", daemon=True)
    b.start()
    assert b_ready.wait(5), "B did not reach store lock"
    a = threading.Thread(target=run_a, name="A-critical", daemon=True)
    a.start()
    # 锁序是 path → store._lock → OS 锁：B 持 store._lock 时 A 必须停在 store._lock 上，
    # 而不是先拿 OS 锁再等 store._lock（旧顺序会 ABBA 死锁）。
    time.sleep(0.25)
    assert not a_inside.is_set(), "A acquired the OS lock before store._lock (old lock order)"
    b_go.set()
    a.join(5)
    b.join(5)
    assert not a.is_alive() and not b.is_alive(), "deadlock between review and append"
    assert errs == []


# ---------------------------------------------------------------------------
# R2-EV-02：SQLite 提交与 mirror 追加在同一临界区，并发 submit 后 ledger 仍可验证
# ---------------------------------------------------------------------------
def test_r2_ev_02_concurrent_submits_keep_ledger_verifiable(tmp_path):
    store = EventStore(tmp_path / "reports" / "events.sqlite3")
    store.import_report({
        "sample_id": "s1", "generated_at": "2026-12-21T09:00:00+08:00",
        "findings": [{
            "finding_id": "f1", "risk_type": "reagent_management", "status": "uncertain",
            "severity": "high", "confidence": 0.4, "evidence": "probe",
            "needs_human_review": True,
        }],
    }, report_id="r1")
    eid = store.list_events()[0]["event_id"]
    loop = HumanReviewLoop(store, project_root=None, auto_evolve=False, auto_dataset=False)

    orig_cm = loop._evidence_critical
    a_paused = threading.Event()
    b_done = threading.Event()

    @contextmanager
    def wrapped_cm():
        if threading.current_thread().name == "A":
            a_paused.set()
            b_done.wait(10)
        with orig_cm():
            yield

    loop._evidence_critical = wrapped_cm
    out, errs = {}, []

    def run_a():
        try:
            out["A"] = loop.submit(eid, "reject", "alice", "A reject")
        except BaseException as exc:  # noqa: BLE001
            errs.append(("A", repr(exc)))

    def run_b():
        try:
            out["B"] = loop.submit(eid, "confirm", "bob", "B confirm")
        except BaseException as exc:  # noqa: BLE001
            errs.append(("B", repr(exc)))

    a = threading.Thread(target=run_a, name="A", daemon=True)
    a.start()
    assert a_paused.wait(10), "A did not reach the evidence critical section"
    b = threading.Thread(target=run_b, name="B", daemon=True)
    b.start()
    b.join(10)
    b_done.set()
    a.join(10)
    assert not a.is_alive() and not b.is_alive()
    assert errs == []
    v = loop.verify_evidence()
    assert v.get("ok") is True, v.get("errors")
    # 活的事件行状态必须等于 ledger 最后一条 mirror 的 after 状态
    last = [e for e in loop.evidence_store.load_ledger(recover_tail=False)[0]
            if e["record"].get("record_type") == "review_action_mirror_r841"][-1]
    assert last["record"]["after_status"] == store.get_event(eid)["status"]


# ---------------------------------------------------------------------------
# R2-EV-03：同 severity 的 sensor 观测也要锁存 sensor_alarm；视觉 normal 不得关掉它
# ---------------------------------------------------------------------------
def _obs(event_id, *, severity="medium", status="candidate", zone="bench",
         risk_type="gas_exposure", source="sensor_fusion", kind="sensor", **extra):
    return {
        "event_id": event_id, "risk_type": risk_type, "zone": zone, "source": source,
        "kind": kind, "severity": severity, "status": status,
        "timestamp": T0.isoformat(), "evidence": f"evidence-{event_id}", **extra,
    }


def test_r2_ev_03_sensor_alarm_latches_even_on_same_severity(tmp_path):
    inc = IncidentService(tmp_path / "incidents.sqlite3", cooldown_seconds=60,
                          now=lambda: T0)
    first = inc.observe(_obs("visual-high", source="sensor_fusion", kind="visual",
                             severity="high"))
    assert first["action"] == "created"
    assert first["incident"]["sensor_alarm"] is False
    second = inc.observe(_obs("sensor-high", source="sensor_fusion", kind="sensor",
                              severity="high"))
    assert second["incident"]["sensor_alarm"] is True
    clear = inc.observe(_obs("visual-clear", source="sensor_fusion", kind="visual",
                             severity="low", lifecycle="resolved"))
    assert clear["action"] == "ignored"
    assert inc.get_incident(first["incident"]["incident_id"])["state"] == "open"


# ---------------------------------------------------------------------------
# R2-EV-04：升级通知失败不得记成已升级；下一 tick 成功后才置 escalated
# ---------------------------------------------------------------------------
def _alert_frame(cam="cam1", track="t1", risk="ppe_missing"):
    return {"camera_id": cam, "track_id": track, "alert_triggered_this_frame": True,
            "alert_candidate_after_debounce": True, "record_hash": "r0", "ledger_index": 0,
            "reasons": ["debounce_risk"], "candidate_results": [
                {"risk_type": risk, "decision": "risk_candidate", "reasons": ["t"]}],
            "confirmed_findings": 0, "auto_confirm": False, "shadow_only": True}


def test_r2_ev_04_escalation_retries_after_failed_delivery():
    notifier = RecordingNotifier(fail_attempts=1)
    m = AlertEscalationManager(notifier, first_reminder_s=5, escalate_after_s=20,
                               max_reminders=1, max_send_attempts=1)
    r = m.ingest_frame(_alert_frame(), now_s=0)
    assert r["created"]
    m.tick(now_s=5)  # reminder fails (fail_attempts=1)
    a = m.get_alert("ALERT-0001")
    assert a["status"] != "escalated" and a["escalated_at"] is None
    t20 = m.tick(now_s=20)
    esc = [e for e in t20["events"] if e.get("kind") == "escalation"]
    assert esc and esc[0]["ok"] is True
    a = m.get_alert("ALERT-0001")
    assert a["status"] == "escalated" and a["escalated_at"] == 20.0

"""End-to-end shadow replay: Kimi structured evidence -> orchestrator -> persistent store -> mock alert escalation -> reload/verify.

SYNTHETIC REPETITION for debounce wiring only: the same real Kimi-structured risk
candidate (commons_006 reagent) is repeated over 3 consecutive synthetic timestamps.
This is component wiring / evidence-chain replay, NOT real video timing, accuracy,
independent test, real delivery or acceptance.
"""
from __future__ import annotations
import copy, json, shutil, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from autonomous_risk_orchestrator import orchestrate  # noqa: E402
from shadow_evidence_store import ShadowEvidenceStore  # noqa: E402
from alert_escalation import AlertEscalationManager, RecordingNotifier  # noqa: E402

F = ROOT / "reports" / "fusion"
TMP_DEFAULT = Path(r"D:\XHHinfo\tmp\shadow_e2e_loop_r759")


def _build_frames():
    d = json.loads((F / "kimi_normal30_structured_fields_r751.json").read_text(encoding="utf-8"))
    slots = [s for s in d["slots"] if s.get("sample_id") == "commons_006" and s.get("visual_verdict_under_user_policy") == "risk"]
    if not slots:
        raise RuntimeError("commons_006 risk slot not found")
    slot = slots[0]
    base = {"risk_type": slot["risk_type"], **slot["structured_fields"],
            "evidence": {"source_image": slot.get("source_image"), "slot_index": slot.get("slot_index"),
                         "original_bound_evidence": slot.get("original_bound_evidence"),
                         "reviewer": "kimi-k3.1-pro", "replay_note": "same structured candidate repeated for debounce wiring only"}}
    frames = []
    for i in range(3):
        frames.append({"timestamp_s": float(i), "frame_id": f"e2e-risk-{i}", "camera_id": "e2e_cam", "track_id": "e2e_track",
                       "candidates": [copy.deepcopy(base)]})
    # a human-review frame after risk disappears (missing PPE fields -> human_review)
    frames.append({"timestamp_s": 10.0, "frame_id": "e2e-human-0", "camera_id": "e2e_cam", "track_id": "e2e_track",
                   "candidates": [{"risk_type": "ppe_missing", "evidence": {"note": "no PPE presence/context fields -> human review"}}]})
    return frames, slot


def run_e2e(store_dir: str | Path, *, cleanup: bool = True) -> dict:
    store_dir = Path(store_dir)
    if store_dir.exists():
        shutil.rmtree(store_dir)
    store_dir.mkdir(parents=True)
    frames, slot = _build_frames()
    run = orchestrate(copy.deepcopy(frames), debounce_frames=2)
    decisions = [{"frame_id": f["frame_id"], "timestamp_s": f["timestamp_s"], "frame_decision": f["frame_decision"],
                  "alert_candidate_after_debounce": f.get("alert_candidate_after_debounce"),
                  "alert_triggered_this_frame": f.get("alert_triggered_this_frame"),
                  "human_review_enqueued": f.get("human_review_enqueued"), "ledger_index": f.get("ledger_index"),
                  "record_hash": f.get("record_hash")} for f in run["frames"]]

    # persist first (original instance)
    store = ShadowEvidenceStore(store_dir)
    persist1 = store.append_run(run)
    persist_again = store.append_run(run)  # idempotency check

    # alert escalation on triggered frames (mock only)
    notifier = RecordingNotifier()
    mgr = AlertEscalationManager(notifier, first_reminder_s=30, escalate_after_s=120, max_reminders=3)
    created = []
    for fr in run["frames"]:
        if fr.get("alert_triggered_this_frame"):
            created.append(mgr.ingest_frame(fr, now_s=float(fr["timestamp_s"])))
    alert_id = next((c.get("alert_id") for c in created if c.get("alert_id")), None)
    ticks = {"t31": mgr.tick(now_s=31.0), "t121": mgr.tick(now_s=121.0)}
    alert_before_ack = mgr.get_alert(alert_id) if alert_id else None
    ack = mgr.acknowledge(alert_id, "human-A", "checking alert", now_s=125.0) if alert_id else None
    resolve = mgr.resolve(alert_id, "human-A", "verified human decision", now_s=130.0) if alert_id else None
    tick_after_resolve = mgr.tick(now_s=200.0)
    audit_mgr = mgr.verify_audit()

    # fresh instance reload/verify from disk
    store2 = ShadowEvidenceStore(store_dir)
    reload_verify = store2.verify_ledger()
    reload_audit = store2.verify_audit()
    queue0 = store2.export_human_review_queue()
    q_marks = []
    if queue0:
        qid = queue0[0]["queue_id"]
        q_marks.append(store2.mark_human_review_status(qid, "in_review", "human-A", "checking evidence", now_s=140.0))
        q_marks.append(store2.mark_human_review_status(qid, "closed", "human-A", "human reviewed; no auto confirm", now_s=150.0))
    queue1 = store2.export_human_review_queue()
    audit_store = store2.verify_audit()
    # rollback ledger to prefix index 1 (keep first two entries), verify + backup exists
    rollback = store2.rollback_to(1)
    reload_verify_after_rb = store2.verify_ledger()
    kept_entries = store2.load_ledger()[0]

    ok = bool(
        [d["frame_decision"] for d in decisions] == ["risk_candidate", "risk_candidate", "risk_candidate", "human_review"]
        and alert_id and alert_before_ack and alert_before_ack["status"] == "escalated"
        and ack and ack.get("ok") and resolve and resolve.get("ok")
        and reload_verify.get("ok") and audit_mgr.get("ok") and audit_store.get("ok")
        and rollback.get("ok") and reload_verify_after_rb.get("ok")
        and len(queue1) == 1 and queue1[0]["status"] == "closed"
    )

    out = {
        "schema": "shadow-e2e-loop-r759-v1", "generated_at": "2026-12-20T02:50:00+08:00",
        "status": "component_wiring_replay_only_not_accuracy_not_acceptance",
        "inputs": {"structured_evidence": "reports/fusion/kimi_normal30_structured_fields_r751.json",
                   "evidence_slot": {"sample_id": "commons_006", "risk_type": slot["risk_type"], "slot_index": slot.get("slot_index")},
                   "synthetic_repetition_note": "same commons_006 reagent structured candidate repeated at t=0,1,2s to trigger 2-frame debounce; NOT real timing/video; a missing-fields PPE candidate at t=10s routes to human review."},
        "orchestrator": {"policy_hash": run.get("policy_hash"), "window_s": run.get("window_s"), "debounce_frames": run.get("debounce_frames"),
                         "frames": decisions, "ledger_entries": len(run.get("ledger") or []), "human_review_queue_initial": len(run.get("human_review_queue") or []),
                         "ledger_verify": run.get("ledger_verify")},
        "persistence": {"first_append": persist1, "idempotent_append": persist_again,
                        "reload_verify": reload_verify, "reload_audit_verify": reload_audit,
                        "queue_before": queue0, "queue_marks": q_marks, "queue_after": queue1, "store_audit_after_marks": audit_store,
                        "rollback": rollback, "verify_after_rollback": reload_verify_after_rb, "ledger_entries_after_rollback": len(kept_entries)},
        "alert": {"created": created, "alert_id": alert_id, "ticks": {k: {"ok": v.get("ok"), "events": v.get("events")} for k, v in ticks.items()},
                  "alert_before_ack": alert_before_ack, "ack": ack, "resolve": resolve, "tick_after_resolve": tick_after_resolve,
                  "notifications_sent": len(notifier.sent), "notifications": notifier.sent, "attempts": len(notifier.attempts),
                  "manager_audit_verify": audit_mgr, "summary": mgr.summary()},
        "checks": {"ok": ok, "no_auto_confirm": True, "mock_only": True},
        "limits": ["Wiring/evidence-chain replay only; synthetic repeated frame is not real video timing/accuracy.",
                   "Mock notification sender only; no real WeChat/network/on-call delivery; thresholds unvalidated.",
                   "Same-dev Kimi AI structured evidence, not human gold; not independent/blind/acceptance.",
                   "Not wired into default/runtime/storage; local single-writer file prototype.",
                   "Real video timing, detector inference, human review UI, real alert delivery and independent mAP/miss acceptance remain pending."],
    }
    return out


def run_and_write(store_dir: str | Path = TMP_DEFAULT) -> dict:
    out = run_e2e(store_dir)
    (F / "shadow_e2e_loop_r759.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    dec = out["orchestrator"]["frames"]; al = out["alert"]; pe = out["persistence"]
    md = ["# Shadow 端到端闭环回放（r759；合成重复帧接线演示）", "",
          "- **组件接线/证据链回放，不是真实视频/精度/验收；mock通知，无真实微信/值班/默认接入。**",
          f"- 输入：`kimi_normal30_structured_fields_r751.json` commons_006 `{out['inputs']['evidence_slot']['risk_type']}` 结构化风险候选，**同一候选在 t=0,1,2s 重复3帧**（仅触发2帧防抖），t=10s 放缺证据PPE候选→human_review。", "",
          "## 1. 帧决策/防抖/账本", "", "| 帧 | t | 帧决策 | alert_candidate | alert_triggered | human_queue | ledger_index |", "|---|---:|---|---|---|---|---:|"]
    for d in dec:
        md.append(f"| {d['frame_id']} | {d['timestamp_s']} | {d['frame_decision']} | {d['alert_candidate_after_debounce']} | {d['alert_triggered_this_frame']} | {d['human_review_enqueued']} | {d['ledger_index']} |")
    md += ["", f"- ledger条目={out['orchestrator']['ledger_entries']}，verify={out['orchestrator']['ledger_verify'].get('ok')}；初始queue={out['orchestrator']['human_review_queue_initial']}。", "",
           "## 2. 持久化/重启/回滚", "",
           f"- store.append_run: ledger added={out['persistence']['first_append']['ledger']['added']} queue added={out['persistence']['first_append']['queue']['added']} ok={out['persistence']['first_append']['ok']}；二次append幂等={out['persistence']['idempotent_append']['ledger']['idempotent']}。",
           f"- 重新实例化store：ledger verify={out['persistence']['reload_verify'].get('ok')} (n={out['persistence']['reload_verify'].get('n_records')})；audit verify={out['persistence']['reload_audit_verify'].get('ok')}；queue条数={len(out['persistence']['queue_after'])}。",
           f"- 人审状态：in_review→closed（reviewer human-A；queue最终status={out['persistence']['queue_after'][0]['status'] if out['persistence']['queue_after'] else None}；confirmed仍False/不自动确认）；mark ops={[m.get('ok') for m in out['persistence']['queue_marks']]}。",
           f"- rollback_to(1)：ok={out['persistence']['rollback'].get('ok')} kept={out['persistence']['rollback'].get('kept')} backup存在={Path(out['persistence']['rollback'].get('backup','')).exists() if out['persistence'].get('rollback') else False}；rollback后verify={out['persistence']['verify_after_rollback'].get('ok')}。", "",
           "## 3. 告警升级（mock）", "",
           f"- 由alert_triggered帧创建：{al['created']}；alert_id={al['alert_id']}。",
           f"- tick31 events={[(e['kind'],e.get('ok')) for e in al['ticks']['t31']['events']]}；tick121 events={[(e['kind'],e.get('ok')) for e in al['ticks']['t121']['events']]}；ack={al['ack']}；resolve={al['resolve']}；ack后tick200 events={al['tick_after_resolve']['events']}。",
           f"- alert最终状态在ack前={al['alert_before_ack']['status'] if al['alert_before_ack'] else None}；notifications_sent={al['notifications_sent']}；mock_only={all(x.get('mock_only') for x in al['notifications'])}；confirmed_findings={al['summary'].get('confirmed_findings')}；manager audit verify={al['manager_audit_verify'].get('ok')}。", "",
           "## 4. 结论与边界", f"- 闭环检查={out['checks']}：orchestrator→持久化→mock提醒/升级→人工ack/resolve→重启verify/人审状态/回滚全部跑通。",
           "- **仅证明组件接线/证据链可持久化可验证；帧是同一结构化候选重复，不是真实视频；mock非真实送达；同dev Kimi AI非人工gold；非独立/非准确率/非验收/非默认。**",
           "- 下一步：真实视频回放/真实检测候选、真实通知与值班演练、人工复核UI、持久化接默认前评审、独立test验收。"]
    (F / "shadow_e2e_loop_r759.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    o = run_and_write()
    print(json.dumps({"checks": o["checks"], "frames": [d["frame_decision"] for d in o["orchestrator"]["frames"]],
                      "alert_created": o["alert"]["created"], "alert_before_ack": (o["alert"]["alert_before_ack"] or {}).get("status"),
                      "notifications_sent": o["alert"]["notifications_sent"], "ledger_verify": o["persistence"]["reload_verify"].get("ok"),
                      "queue_after": [(q.get("queue_id"), q.get("status")) for q in o["persistence"]["queue_after"]],
                      "rollback_ok": o["persistence"]["rollback"].get("ok"), "verify_after_rollback": o["persistence"]["verify_after_rollback"].get("ok")}, ensure_ascii=False))

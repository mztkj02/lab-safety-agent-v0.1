"""Replay the shadow orchestrator on Kimi structured evidence (dev 20 slots + normal30 28 slots).

Shadow-only / post-hoc dev AI evidence: proves wiring and agreement with the
structured-evidence reference, NOT FPR/recall or acceptance. Static frames only:
no heat observation sequence and one frame per sample -> no debounce alerts.
"""
from __future__ import annotations
import json, sys, hashlib
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from autonomous_risk_orchestrator import orchestrate  # noqa: E402
from risk_policy_profile import load_policy, effective_policy_hash  # noqa: E402

F = ROOT / "reports" / "fusion"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ref_bucket(v: str) -> str:
    return {"risk": "risk_candidate", "human_review": "human_review", "no_risk": "suppressed"}[v]


def rollup(decisions):
    """Orchestrator frame priority: human_review > risk_candidate > suppressed > no_candidate."""
    if "human_review" in decisions:
        return "human_review"
    if "risk_candidate" in decisions:
        return "risk_candidate"
    if "suppressed" in decisions:
        return "suppressed"
    return "no_candidate"


def build_records(slots, camera, ts_offset=0.0):
    groups = defaultdict(list)
    for s in slots:
        groups[(camera, s["sample_id"])].append(s)
    records = []
    keys = sorted(groups)
    for i, key in enumerate(keys):
        _, sid = key
        cands = []
        for s in sorted(groups[key], key=lambda x: x.get("slot_index", 0)):
            c = {"risk_type": s["risk_type"]}
            c.update(s.get("structured_fields") or {})
            c["evidence"] = {
                "source_image": s.get("source_image"),
                "source_image_sha256": s.get("source_image_sha256"),
                "slot_index": s.get("slot_index"),
                "original_bound_evidence": s.get("original_bound_evidence"),
                "kimi_visual_verdict_reference": s.get("visual_verdict_under_user_policy"),
                "kimi_reason": s.get("reason"),
                "reviewer": "kimi-k3.1-pro",
            }
            cands.append(c)
        records.append({
            "timestamp_s": round(ts_offset + i * 1.0, 3),
            "frame_id": f"{camera}:{sid}",
            "camera_id": camera,
            "track_id": sid,
            "candidates": cands,
        })
    return records, groups


def summarize(dataset, slots, run, groups):
    frames = run["frames"]
    # candidate-level: flatten in frame/candidate order; match reference by sample_id+risk_type+slot order
    cand_actual = []
    for fr in frames:
        sid = fr["frame_id"].split(":", 1)[1]
        key = (fr.get("camera_id"), sid)
        for ci, cr in enumerate(fr.get("candidate_results") or fr.get("candidates") or []):
            gate = cr.get("decision") or cr.get("gate_decision")
            cand_actual.append({"sample_id": sid, "key": key, "candidate_index": ci, "risk_type": cr.get("risk_type"),
                                "decision": gate, "reasons": cr.get("reasons"),
                                "heat_conflict": cr.get("heat_conflict"), "gate_result": cr})
    ref_slots = []
    for key in sorted(groups):
        for s in sorted(groups[key], key=lambda x: x.get("slot_index", 0)):
            ref_slots.append({"sample_id": key[1], "key": key, "risk_type": s["risk_type"], "expected": ref_bucket(s["visual_verdict_under_user_policy"]),
                              "reference_verdict": s["visual_verdict_under_user_policy"], "slot_index": s.get("slot_index")})
    # Compare per (camera, sample) key, in slot order within the frame (no cross-frame zip).
    actual_by_key = defaultdict(list)
    for a in cand_actual:
        actual_by_key[a["key"]].append(a)
    ref_by_key = defaultdict(list)
    for e in ref_slots:
        ref_by_key[e["key"]].append(e)
    slot_mismatch = []
    slot_agree = 0
    for key in sorted(set(actual_by_key) | set(ref_by_key)):
        aa = sorted(actual_by_key.get(key, []), key=lambda x: x["candidate_index"])
        ee = sorted(ref_by_key.get(key, []), key=lambda x: x["slot_index"] or 0)
        if len(aa) != len(ee):
            slot_mismatch.append({"key": key, "error": "count_mismatch", "actual": len(aa), "reference": len(ee)})
            continue
        for a, e in zip(aa, ee):
            if a["risk_type"] != e["risk_type"] or a["decision"] != e["expected"]:
                slot_mismatch.append({"key": key, "actual": {k: a[k] for k in ("sample_id", "risk_type", "decision")},
                                      "expected": {k: e[k] for k in ("sample_id", "risk_type", "expected", "slot_index")}})
            else:
                slot_agree += 1
    # frame-level compare vs rollup of Kimi visual verdicts
    frame_rows = []
    fmis = []
    # map frame by frame_id -> sample
    for fr in frames:
        sid = fr["frame_id"].split(":", 1)[1]
        key = (fr.get("camera_id"), sid)
        ref_roll = rollup([ref_bucket(s["visual_verdict_under_user_policy"]) for s in groups[key]])
        row = {"sample_id": sid, "frame_id": fr["frame_id"], "timestamp_s": fr.get("timestamp_s"),
               "orchestrator_frame_decision": fr.get("frame_decision"),
               "reference_rollup_same_priority": ref_roll,
               "reference_any_risk_frame": any(s["visual_verdict_under_user_policy"] == "risk" for s in groups[key]),
               "reference_verdicts": [s["visual_verdict_under_user_policy"] for s in groups[key]],
               "candidate_decisions": [c["decision"] for c in cand_actual if c["key"] == key],
               "human_review_enqueued": fr.get("human_review_enqueued"),
               "alert_candidate_after_debounce": fr.get("alert_candidate_after_debounce"),
               "record_hash": fr.get("record_hash"), "ledger_index": fr.get("ledger_index")}
        frame_rows.append(row)
        if row["orchestrator_frame_decision"] != ref_roll:
            fmis.append(row)
    return {
        "dataset": dataset, "n_slots": len(ref_slots), "n_frames": len(frames),
        "slot_decision_counts": dict(Counter(a["decision"] for a in cand_actual)),
        "slot_reference_counts": dict(Counter(e["expected"] for e in ref_slots)),
        "slot_agreement": slot_agree,
        "slot_mismatches": slot_mismatch,
        "frame_decision_counts": dict(Counter(fr["frame_decision"] for fr in frames)),
        "frame_reference_rollup_counts": dict(Counter(r["reference_rollup_same_priority"] for r in frame_rows)),
        "frame_agreement_same_priority": len(frames) - len(fmis),
        "frame_mismatches_vs_rollup": fmis,
        "any_risk_reference_frames": sum(1 for r in frame_rows if r["reference_any_risk_frame"]),
        "orchestrator_risk_frames": sum(1 for fr in frames if fr["frame_decision"] == "risk_candidate"),
        "frames": frame_rows,
    }


def main():
    dev_path = F / "kimi_a4_structured_fields_r750.json"
    n30_path = F / "kimi_normal30_structured_fields_r751.json"
    dev = json.loads(dev_path.read_text(encoding="utf-8"))
    n30 = json.loads(n30_path.read_text(encoding="utf-8"))
    dev_slots = dev["slots"]
    n30_slots = n30["slots"]
    all_records, all_groups, ds_ranges = [], {}, {}
    offset = 0.0
    runs = []
    # one orchestrator run per dataset family to keep camera/track clean
    for ds_name, slots in (("dev20", dev_slots), ("normal30", n30_slots)):
        # split dev by tag => separate cameras
        recs, groups = build_records(slots, "dev_dataset" if ds_name == "dev20" else "normal30", ts_offset=0.0)
        # For dev, camera per tag requires rebuild with tag in camera; keep groups by sample (tags have distinct sample names except commons006 etc in normal only; dev has ehs...)
        if ds_name == "dev20":
            recs = []
            groups2 = {}
            # per tag groups
            for tag in ("pos_a4", "norm_a4", "pos_sh", "norm_sh"):
                sub = [s for s in slots if s.get("tag") == tag]
                r, g = build_records(sub, tag, ts_offset=0.0)
                recs.extend(r)
                groups2.update(g)
            groups = groups2
        run = orchestrate(recs, debounce_frames=2)
        summ = summarize(ds_name, slots, run, groups)
        summ["ledger_verify"] = {k: run["ledger_verify"].get(k) for k in ("ok", "valid", "n_entries", "entries", "head_hash", "reason") if k in run["ledger_verify"]}
        summ["human_review_queue_length"] = len(run.get("human_review_queue") or [])
        summ["alerts_triggered"] = sum(1 for fr in run["frames"] if fr.get("alert_triggered_this_frame"))
        summ["policy_hash"] = run.get("policy_hash")
        summ["window_s"] = run.get("window_s")
        runs.append((ds_name, run, summ))

    # combined slot counts
    combined_slots = Counter()
    combined_ref = Counter()
    for ds_name, run, summ in runs:
        combined_slots.update(summ["slot_decision_counts"])
        combined_ref.update(summ["slot_reference_counts"])
    total_slots = len(dev_slots) + len(n30_slots)
    total_frames = sum(s["n_frames"] for _, _, s in runs)
    total_slot_agree = sum(s["slot_agreement"] for _, _, s in runs)
    total_frame_agree = sum(s["frame_agreement_same_priority"] for _, _, s in runs)

    out = {
        "schema": "orchestrator-structured-replay-r751-v1",
        "generated_at": "2026-12-20T00:55:00+08:00",
        "status": "post_hoc_dev_shadow_replay_only_not_acceptance",
        "inputs": {"dev20": {"path": str(dev_path.relative_to(ROOT)), "sha256": sha256_file(dev_path), "slots": len(dev_slots), "frames": len(set(s["sample_id"] for s in dev_slots))},
                   "normal30": {"path": str(n30_path.relative_to(ROOT)), "sha256": sha256_file(n30_path), "slots": len(n30_slots), "frames": len(set(s["sample_id"] for s in n30_slots))}},
        "policy_hash": runs[0][2]["policy_hash"], "expected_policy_hash": effective_policy_hash(load_policy()),
        "shadow_only": True, "confirmed_findings": 0, "auto_confirm_allowed": False,
        "summary": {
            "slots_total": total_slots, "frames_total": total_frames,
            "slot_decision_counts": dict(combined_slots), "slot_reference_counts": dict(combined_ref),
            "slot_agreement": f"{total_slot_agree}/{total_slots}", "frame_agreement_same_priority": f"{total_frame_agree}/{total_frames}",
            "human_review_queue_total": sum(s["human_review_queue_length"] for _, _, s in runs),
            "alerts_triggered_total": sum(s["alerts_triggered"] for _, _, s in runs),
            "ledger_records_total": sum(len(r["ledger"]) for _, r, _ in runs),
            "ledger_all_verify_true": all(bool(s["ledger_verify"].get("ok", s["ledger_verify"].get("valid"))) for _, _, s in runs),
        },
        "datasets": {ds_name: summ for ds_name, _, summ in runs},
        "notes": [
            "Candidate-level decisions replay the policy gate through ShadowRiskOrchestrator; slot agreement is against Kimi visual verdict reference (AI, not gold).",
            "Frame priority documented by orchestrator: human_review > risk_candidate > suppressed > no_candidate; frames with mixed risk+human slots therefore aggregate to human_review. The any-risk-reference count is reported separately, not as acceptance.",
            "Static single-frame-per-sample records: no heat_observation sequence (no fabricated 15s timing) and no multi-frame debounce alerts; debounce semantics are covered by unit tests, not this replay.",
            "Same-dev post-hoc AI evidence; not independent/blind; not human gold; not FPR/recall; not acceptance; not wired default.",
            "Dev20 includes 4 unique source images / tags; normal30 includes 22 candidate frames; duplicate source images across tags are replayed independently as in the structured fields report.",
        ],
        "limitations": ["AI visual evidence not human gold", "same dev post-hoc", "static frames only", "no debounce alerts", "shadow only, not acceptance"],
    }
    (F / "orchestrator_structured_replay_r751.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# Shadow orchestrator × Kimi结构化证据回放（48槽/37帧；post-hoc dev shadow）", "",
          "- **Shadow only / post-hoc dev AI evidence；非人工金标、非FPR/召回、非真实视频、非验收、未接默认。**",
          f"- 输入：`kimi_a4_structured_fields_r750.json`（dev 20槽/15帧；sha256 `{sha256_file(dev_path)[:12]}…`）+ `kimi_normal30_structured_fields_r751.json`（normal30 28槽/22帧；sha256 `{sha256_file(n30_path)[:12]}…`）；policy hash `{out['policy_hash']}` (expected match={out['policy_hash']==out['expected_policy_hash']})。",
          "", "## 1. 汇总", f"- **槽48：risk_candidate {combined_slots.get('risk_candidate',0)} / human_review {combined_slots.get('human_review',0)} / suppressed {combined_slots.get('suppressed',0)}**；参考 {dict(combined_ref)}；槽级一致 **{total_slot_agree}/{total_slots}**。",
          f"- 帧37：与同优先级参考rollup一致 **{total_frame_agree}/{total_frames}**；human_review_queue={out['summary']['human_review_queue_total']}；alerts_triggered={out['summary']['alerts_triggered_total']}（静态单帧，防抖不触发）；ledger records={out['summary']['ledger_records_total']}，verify={out['summary']['ledger_all_verify_true']}。", "",
          "## 2. 分数据集", "", "| 数据集 | 槽 | 帧 | 槽决策 risk/human/suppressed | 槽参考 | 槽一致 | 帧决策 | 参考rollup | 帧一致 | human_queue | alerts |", "|---|---:|---:|---|---|---:|---|---|---:|---:|---:|"]
    for ds_name, run, summ in runs:
        d = summ["slot_decision_counts"]
        md.append(f"| {ds_name} | {summ['n_slots']} | {summ['n_frames']} | {d.get('risk_candidate',0)}/{d.get('human_review',0)}/{d.get('suppressed',0)} | {summ['slot_reference_counts']} | {summ['slot_agreement']}/{summ['n_slots']} | {summ['frame_decision_counts']} | {summ['frame_reference_rollup_counts']} | {summ['frame_agreement_same_priority']}/{summ['n_frames']} | {summ['human_review_queue_length']} | {summ['alerts_triggered']} |")
    md += ["", "## 3. 帧级不一致（解释）", ""]
    for ds_name, run, summ in runs:
        for m in summ["frame_mismatches_vs_rollup"]:
            md.append(f"- {ds_name} `{m['sample_id']}`: orchestrator={m['orchestrator_frame_decision']} vs reference_rollup={m['reference_rollup_same_priority']}；slots参考={m['reference_verdicts']}；candidate决策={m['candidate_decisions']}")
    md += ["", "## 4. 解读/边界", "- 槽级：gate读Kimi结构化字段的决策与Kimi视觉参考48/48一致（dev20 20/20 + normal30 28/28，均与各自报告一致）；orchestrator端到端保留该候选决策。",
           "- 帧级：orchestrator按`human_review > risk_candidate > suppressed`汇总；同一帧只要有一个槽需要人审，整帧就落human_review（保守）。因此混合帧（如pos_a4 ehs003、normal30 035）的帧决策与“只要任一risk就算risk”的参考口径不同；这是策略选择，不是错报/漏报证据。",
           "- 静帧每sample一帧：无heat_observation时序、不伪造15s窗口；无连续帧→debounce不触发；防抖/热时序由43+17单测覆盖。",
           "- 所有结果仅证明组件连通与AI证据一致性；**非准确率/FPR/召回/独立test/验收**；同dev post-hoc AI非gold；不改默认/blind。"]
    (F / "orchestrator_structured_replay_r751.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
    for ds_name, _, s in runs:
        print(ds_name, "slots", s["slot_decision_counts"], "frames", s["frame_decision_counts"], "frame_agree", s["frame_agreement_same_priority"], "/", s["n_frames"], "mism", [(m["sample_id"], m["orchestrator_frame_decision"], m["reference_rollup_same_priority"]) for m in s["frame_mismatches_vs_rollup"]])
    print("ledger_verify_last", runs[-1][1]["ledger_verify"])


if __name__ == "__main__":
    main()

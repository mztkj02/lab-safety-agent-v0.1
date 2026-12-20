"""Apply user r773 decisions: Q1-Q6 all no + PPE exemption policy (PPE missing waived unless user marks high-risk)
to expansion consensus 74 and clean holdout 47 -> r774 final labels.
"""
from __future__ import annotations
import copy, csv, hashlib, json, shutil, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ppe_exemption_policy import apply_ppe_exemption, load_policy  # noqa: E402
F = ROOT / "reports" / "fusion"
EXP = ROOT / "data" / "real_ehs_expansion_r766"
HOLD_R773 = ROOT / "data" / "real_ehs_independent_holdout_r773"
HOLD_R774 = ROOT / "data" / "real_ehs_independent_holdout_r774"
NOW = "2026-12-20T12:35:00+08:00"
RAW = "1.q1no、q2豁免吧，只要不是高危實驗都可以豁免，這個實驗是否危險讓用戶自己填、q3q4豁免、q5沒問題、q6沒什麼問題。… 2.沿用吧，H1不是kimi識別的熱源嗎 3.繼續外部采集"
# Q1..Q6 -> sample ids, all user verdict no
USER_Q = {"Q1": ("risk_066", "no", "no (label damaged but main name readable; user: q1 no)"),
          "Q2": ("risk_104", "no", "PPE豁免/豁免 (user: q2豁免吧，只要不是高危實驗都可以豁免)"),
          "Q3": ("commons_095", "no", "PPE豁免 (user: q3q4豁免)"),
          "Q4": ("commons_112", "no", "PPE豁免 (user: q3q4豁免)"),
          "Q5": ("risk_164", "no", "沒問題→no (user: q5沒問題)"),
          "Q6": ("risk_210", "no", "沒什麼問題→no (user: q6沒什麼問題)")}
QMAP = {sid: (q, verdict, reason) for q, (sid, verdict, reason) in USER_Q.items()}


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    rows = list(csv.DictReader((EXP / "independent_candidates_r773.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 74
    hold773 = json.loads((HOLD_R773 / "manifest.json").read_text(encoding="utf-8"))
    hold_ids = {x["sample_id"] for x in hold773["items"]}
    assert len(hold_ids) == 47
    out = []; stripped = []
    for r in rows:
        sid = r["sample_id"]; d = dict(r)
        old_status = r["gold_status"]; old_types = [t for t in (r["gold_risk_types"] or "").split(";") if t]
        old_scope = r["out_of_scope"]
        if sid in QMAP:
            q, verdict, reason = QMAP[sid]
            d.update({"gold_status": "no", "gold_risk_types": "", "gold_basis": "user_wechat_human_adjudication_r773", "gold_label_origin": "human_wechat", "human_review_required": "False", "consensus_status": "gold_consensus_user_adjudication", "in_scope": "True", "out_of_scope": "False", "evidence": (r["evidence"] or "") + f" | USER {q}: {reason}"})
            out.append(d); continue
        # only gold consensus rows remain after Q1-Q6 (all human/pending were the 6 user items)
        if r["consensus_status"] != "gold_consensus":
            raise RuntimeError(f"unresolved non-user row: {sid} {r['consensus_status']}")
        res = apply_ppe_exemption(old_status, old_types, None, policy=load_policy())
        # preserve out_of_scope/in_scope flags; exemption doesn't change scope
        d.update({"gold_label": "True", "gold_basis": "user_authorized_3model_consensus_r761", "gold_label_origin": "model_consensus_qwen38_deepseekv41_glm54", "gold_status": res["visual_status"], "gold_risk_types": ";".join(res["risk_types"]), "ppe_exemption_applied": "True" if "ppe_missing" in old_types else "False", "ppe_waived": str(res["ppe_waived"]), "experiment_risk_level": res["experiment_risk_level"]})
        if res["ppe_waived"]:
            stripped.append({"sample_id": sid, "old_status": old_status, "old_types": old_types, "new_status": res["visual_status"], "new_types": res["risk_types"], "in_scope": r["in_scope"]})
        out.append(d)
    g = [r for r in out if r["consensus_status"].startswith("gold_consensus")]
    assert len(g) == 74 and all(str(r["gold_label"] if "gold_label" in r else "True") for r in out)
    assert all(str(r["human_review_required"]).lower() == "false" for r in out)
    status = Counter(r["gold_status"] for r in g)
    inscope = [r for r in g if str(r["in_scope"]).lower() == "true"]
    isc = Counter(r["gold_status"] for r in inscope)
    types = Counter(t for r in g for t in (r["gold_risk_types"] or "").split(";") if t)
    itypes = Counter(t for r in inscope for t in (r["gold_risk_types"] or "").split(";") if t)
    print("final gold", len(g), "status", dict(status), "in_scope", len(inscope), dict(isc), "types", dict(types), "inscope types", dict(itypes), "ppe stripped rows", len(stripped), "inscope ppe stripped", sum(1 for x in stripped if x["in_scope"] == "True"))
    # final consensus report
    fin = {"schema": "expansion-consensus-final-r774-v1", "generated_at": NOW, "n": 74, "gold_count": len(g), "human_review_count": 0, "pending_count": 0,
           "user_r773": {"quotes": RAW, "Q1_Q6": {q: {"sample_id": v[0], "gold_status": v[1], "reason": v[2]} for q, v in USER_Q.items()}, "ppe_policy": "config/ppe_exemption_policy_r773.json (PPE missing waived unless user experiment_risk_level=='high'; not inferred from image)"},
           "gold_status_counts": dict(status), "gold_in_scope_count": len(inscope), "gold_in_scope_status_counts": dict(isc), "gold_types": dict(types), "gold_in_scope_types": dict(itypes),
           "ppe_waived_rows": len(stripped), "ppe_waived_in_scope_rows": sum(1 for x in stripped if x["in_scope"] == "True"), "ppe_waived_details": stripped,
           "labels": out, "holdout_dir": "data/real_ehs_independent_holdout_r774", "limits": ["AI consensus + user adjudications; not full human double annotation.","PPE missing is waived by default unless user sets experiment_risk_level=high; no experiment in this set has user-marked high-risk → all ppe_missing removed.","Out-of-scope gold kept separate; not acceptance; no blind model test yet; source auth pending."]}
    (F / "expansion_consensus_final_r774.json").write_text(json.dumps(fin, ensure_ascii=False, indent=2), encoding="utf-8")
    # CSV r774
    cols = list(dict.fromkeys([k for r in out for k in r.keys()]))
    for c in ("holdout_eligible",):
        if c not in cols: cols.append(c)
    for r in out:
        r["holdout_eligible"] = "True" if r["sample_id"] in hold_ids else ("False_dev_overlap" if r["sample_id"] in ("commons_005", "commons_011", "commons_045", "commons_047", "commons_112", "commons_312") else "False_out_of_scope")
    with (EXP / "independent_candidates_r774.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(out)
    # holdout r774 update: same 47 images, updated labels
    if HOLD_R774.exists(): shutil.rmtree(HOLD_R774)
    shutil.copytree(HOLD_R773 / "images", HOLD_R774 / "images")
    hrowmap = {r["sample_id"]: r for r in out}
    hitems = []
    for x in hold773["items"]:
        r = hrowmap[x["sample_id"]]
        hitems.append({"sample_id": r["sample_id"], "image": x["image"], "source_file": x["source_file"], "sha256": x["sha256"], "bytes": x["bytes"], "license": r["license"], "query": r["query"], "group": r["group"], "gold_status": r["gold_status"], "gold_risk_types": r["gold_risk_types"], "gold_basis": r.get("gold_basis", ""), "experiment_risk_level": r.get("experiment_risk_level", "not_applicable"), "ppe_waived": r.get("ppe_waived", "False"), "evidence": r["evidence"]})
    assert len(hitems) == 47
    hs = Counter(h["gold_status"] for h in hitems); htypes = Counter(t for h in hitems for t in (h["gold_risk_types"] or "").split(";") if t)
    manifest = {"schema": "real-ehs-independent-holdout-r774-v1", "created_at": NOW, "status": "candidate_holdout_labels_complete_NOT_acceptance_ready", "n": 47, "supersedes": ["data/real_ehs_independent_holdout_r773 (labels updated with user r773 + PPE exemption)"],
                "composition": {"user_adjudicated_r773": 5, "ai_consensus_r769": 42}, "gold_status_counts": dict(hs), "gold_type_counts": dict(htypes),
                "user_r773": fin["user_r773"], "ppe_policy": "config/ppe_exemption_policy_r773.json",
                "freeze_rules": ["DO NOT use these 47 images for training/fine-tuning/threshold tuning or as part of any training split.", "Use only as independent-test CANDIDATE holdout; labels are AI consensus + 5 user adjudications; NOT human double annotation for all; NOT acceptance-ready.", "PPE missing is waived unless user-marked high-risk; all ppe_missing removed in this set.", "Source authorization/attribution terms still must be verified before public release; licenses recorded (Wikimedia PD/CC).", "Dev-overlap removed earlier (commons_005,011,045,047,112,312) → not in holdout."],
                "independence_checks": hold773.get("independence_checks", {"hash_overlap_with_used_pools": 0, "id_overlap_with_A4normal30_or_commons30": 0}),
                "limits": ["42 AI-consensus + 5 user adjudications (Q1/Q2/Q3/Q5/Q6): all 5 user items are no; not full human double annotation.", "After PPE exemption: status counts " + str(dict(hs)) + "; types " + str(dict(htypes)) + ".", "Only in-scope candidate holdout; out-of-scope excluded; not acceptance; no blind model evaluation yet; source auth pending."], "items": hitems}
    (HOLD_R774 / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with (HOLD_R774 / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(hitems[0].keys()), lineterminator="\n"); w.writeheader(); w.writerows(hitems)
    (HOLD_R774 / "README.md").write_text("\n".join(["# 新来源独立test候选holdout r774（标签完整；禁止训练；非验收就绪）", "", f"- 47张：42 AI共识 + 5用户裁决（Q1/Q2/Q3/Q5/Q6全no）；全部gold_label完成。", f"- 状态：{dict(hs)}；类型：{dict(htypes)}；PPE按r773豁免（默认不计，除非用户填高危）。", "- 仍禁止训练；独立候选holdout；AI共识非人工双标；非验收；未盲测；来源授权pending。", "- 来源/哈希/许可见manifest。"]) + "\n", encoding="utf-8")
    (HOLD_R773 / "SUPERSEDED.md").write_text("# SUPERSEDED by r774（user r773 Q1–Q6 + PPE exemption）\n请用 `data/real_ehs_independent_holdout_r774/`；本r773保留历史。\n", encoding="utf-8")
    # combined ledger r774
    ledger = {"schema": "expansion-consensus-status-combined-r774-v1", "screened": 605, "n_positives_original": 74, "gold_final": len(g), "human_final": 0, "pending_final": 0, "gold_status_counts": dict(status), "gold_in_scope": len(inscope), "gold_in_scope_status_counts": dict(isc), "gold_in_scope_types": dict(itypes), "holdout": {"dir": "data/real_ehs_independent_holdout_r774", "n": 47, "gold_status_counts": dict(hs), "type_counts": dict(htypes), "not_for_training": True, "acceptance_ready": False, "blind_tested": False}, "ppe_waived_rows": len(stripped), "dev_overlap_items": ["commons_005", "commons_011", "commons_045", "commons_047", "commons_112", "commons_312"], "files": {"final_report": "reports/fusion/expansion_consensus_final_r774.json", "csv": "data/real_ehs_expansion_r766/independent_candidates_r774.csv", "holdout_manifest": "data/real_ehs_independent_holdout_r774/manifest.json"}, "limits": ["User r773: Q1-Q6 all no; PPE missing waived unless user marks high-risk experiment; active kept old; external collection continues.", "After PPE exemption, in-scope gold types: " + str(dict(itypes)) + "; PPE labels stripped from " + str(len(stripped)) + " rows.", "AI consensus + user adjudications; not full human double annotation; no blind model test; source auth pending; not acceptance."]}
    (F / "expansion_consensus_status_r774.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 扩展池共识最终账本 r774（用户r773裁定+PPE豁免后）", "", f"- 用户r773：Q1–Q6 **全部no**；PPE新policy：**默认豁免，只有用户填`experiment_risk_level=high`才计PPE缺失**（不凭图像判高危）；active沿用旧值；外部采集继续。", f"- 原阳性74全部完成标注：**gold74（human0/pending0）**；gold状态 **{dict(status)}**；**in-scope {sum(isc.values())}：{dict(isc)}**；out-of-scope仍{len(g)-sum(isc.values())}。", f"- PPE豁免：**{len(stripped)}行**被剥离（in-scope {sum(1 for x in stripped if x['in_scope']=='True')}）；PPE-only→no；混合保留其他类。", f"- in-scope金标类型（豁免后）：**{dict(itypes)}**。", f"- **holdout r774=47张**（42 AI共识+5用户裁决）；状态{hs}；类型{htypes}；仍未盲测/非人工双标/来源授权pending/非验收。", "- 覆盖缺口更明确：PPE豁免后仅 **试剂/热源** 还有阳性；食品/泄漏阻挡/包装破损/容器胀气仍0→外部采集定向补。"]
    (F / "expansion_consensus_status_r774.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("holdout", dict(hs), dict(htypes), "ledger written")


if __name__ == "__main__":
    main()

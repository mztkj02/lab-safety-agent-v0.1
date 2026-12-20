"""Apply user r777 decisions for r776 Kimi-scout 6 items; extend clean holdout r774 (47) +6 = r777 (53);
update expansion consensus ledger r777 (gold80: old74+r776 six; in-scope59; holdout53).
"""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
EXP766 = ROOT / "data" / "real_ehs_expansion_r766"
EXP776 = ROOT / "data" / "real_ehs_expansion_r776" / "missing_kimi"
H774 = ROOT / "data" / "real_ehs_independent_holdout_r774"
H777 = ROOT / "data" / "real_ehs_independent_holdout_r777"
NOW = "2026-12-20T15:45:00+08:00"
QUOTE = "R1：partial 仅spill；R2：no 无；R3：no 无；R4：no 无；R5：yes 仅packaging；R6：partial 仅packaging"
VERDICTS = {
    "extkimi_001": ("R1", "partial", ["spill_or_obstruction"]),
    "extkimi_003": ("R2", "no", []),
    "extkimi_004": ("R3", "no", []),
    "extkimi_005": ("R4", "no", []),
    "extkimi_009": ("R5", "yes", ["packaging_damage"]),
    "extkimi_010": ("R6", "partial", ["packaging_damage"]),
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    man = json.loads((EXP776 / "manifest.json").read_text(encoding="utf-8"))["items"]
    by = {x["id"]: x for x in man}
    assert len(by) == 10
    # 1) r776 consensus file (all 10 items recorded; 6 user-gold + 4 lead-first-screen no not gold)
    rows = []
    for x in man:
        sid = x["id"]; src = ROOT / x["local_path"]
        row = {"sample_id": sid, "title": x["title"], "category_hint": x["category_hint"], "source": x.get("source"), "license": x.get("license"), "license_url": x.get("license_url"), "author": x.get("author"), "page_url": x.get("page_url"), "original_url": x.get("original_url"), "local_path": x["local_path"], "width": x["width"], "height": x["height"], "sha256": x["sha256"], "bytes": x["bytes"], "risk_hint": x.get("risk_hint"), "review_note": x.get("review_note"), "source_description": x.get("description")}
        if sid in VERDICTS:
            code, st, ty = VERDICTS[sid]
            row.update({"consensus_status": "gold_user_adjudication_r777", "gold_label": True, "gold_status": st, "gold_risk_types": ";".join(ty), "gold_basis": "user_wechat_human_adjudication_r777", "gold_label_origin": "human_wechat", "user_code": code, "in_scope": True, "out_of_scope": False, "human_review_required": False})
        else:
            row.update({"consensus_status": "first_screen_no_not_gold", "gold_label": False, "gold_status": "no", "gold_risk_types": "", "gold_basis": "lead_first_screen_no_only_not_user_gold", "gold_label_origin": "lead_first_screen", "user_code": "", "in_scope": True, "out_of_scope": False, "human_review_required": False})
        rows.append(row)
    cols = list(dict.fromkeys([k for r in rows for k in r]))
    with (EXP776 / "consensus_labels_r777.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(rows)
    g6 = [r for r in rows if r["consensus_status"].startswith("gold_")]
    cons = {"schema": "real-ehs-expansion-r776-consensus-r777-v1", "generated_at": NOW, "user_quote": QUOTE, "n_pool": 10, "n_user_adjudicated": 6, "gold_count": 6, "gold_status_counts": dict(Counter(r["gold_status"] for r in g6)), "gold_type_counts": dict(Counter(t for r in g6 for t in r["gold_risk_types"].split(";") if t)), "in_scope_gold": 6, "out_of_scope_gold": 0, "lead_first_screen_no_not_gold": [r["sample_id"] for r in rows if r["consensus_status"] == "first_screen_no_not_gold"], "verdicts": {sid: {"user_code": v[0], "gold_status": v[1], "gold_risk_types": v[2]} for sid, v in VERDICTS.items()}, "items": rows, "limits": ["User r777 WeChat adjudication for R1-R6; not double annotation; AI-scout candidates.","4 Lead-first-screen no items are NOT user-gold; kept as first-screen no only.","7 CDC frames staged 400x226; EPA public domain provisional — verify before release; not acceptance."]}
    (F / "real_ehs_expansion_r776_consensus_r777.json").write_text(json.dumps(cons, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# r776 Kimi采集10候选·用户R1–R6裁决定稿r777", "", f"- 用户原话：`{QUOTE}`", f"- 用户裁决6条→**gold6：yes1 / partial2 / no3**；类型：**spill_or_obstruction 1（partial）**、**packaging_damage 2（yes1+partial1）**。", "- 其余4条（extkimi_002,006,007,008）仅Lead首筛no，**不作为user-gold**。", "", "| 编码 | sample | 用户裁定 | 类型 |", "|---|---|---|---|"]
    for sid in VERDICTS:
        v = VERDICTS[sid]; md.append(f"| {v[0]} | {sid} | {v[1]} | {','.join(v[2]) or '无'} |")
    md += ["", "- 首次给 spill_or_obstruction 与 packaging_damage 拿到用户裁决正例/负例；可加入holdout r777。", "- 非验收；CDC摆拍/EPA许可provisional。"]
    (F / "real_ehs_expansion_r776_consensus_r777.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    # 2) holdout r777
    h = json.loads((H774 / "manifest.json").read_text(encoding="utf-8")); old = h["items"]; assert len(old) == 47
    if H777.exists(): shutil.rmtree(H777)
    (H777 / "images").mkdir(parents=True)
    hitems = []; oldhash = set()
    for x in old:
        src = ROOT / x["image"]
        if not src.exists():
            src = H774 / "images" / Path(x["image"]).name
        dst = H777 / "images" / src.name; shutil.copyfile(src, dst); hh = sha(dst); oldhash.add(hh)
        y = dict(x); y["image"] = str(dst.relative_to(ROOT)).replace("\\", "/"); y["sha256"] = hh; hitems.append(y)
    newhash = set()
    for sid in VERDICTS:
        code, st, ty = VERDICTS[sid]; x = by[sid]; src = ROOT / x["local_path"]; dst = H777 / "images" / src.name
        assert src.exists(), src; shutil.copyfile(src, dst); hh = sha(dst); assert hh == x["sha256"]; assert hh not in oldhash; newhash.add(hh)
        hitems.append({"sample_id": sid, "image": str(dst.relative_to(ROOT)).replace("\\", "/"), "source_file": x["local_path"], "sha256": hh, "bytes": dst.stat().st_size, "license": x.get("license"), "query": x.get("title", ""), "group": "missing_kimi_r776", "gold_status": st, "gold_risk_types": ";".join(ty), "gold_basis": "user_wechat_human_adjudication_r777", "experiment_risk_level": "not_applicable", "ppe_waived": "False", "evidence": (x.get("review_note") or x.get("description") or x.get("risk_hint") or "") + f" | USER {code}: {st} {'/'.join(ty) if ty else '无'}"})
    assert len(hitems) == 53
    hs = Counter(x["gold_status"] for x in hitems); htypes = Counter(t for x in hitems for t in (x["gold_risk_types"] or "").split(";") if t)
    manifest = {"schema": "real-ehs-independent-holdout-r777-v1", "created_at": NOW, "status": "candidate_holdout_labels_complete_NOT_acceptance_ready", "n": 53, "supersedes": ["data/real_ehs_independent_holdout_r774 (47) +6 user-adjudicated r776 Kimi-scout items"], "composition": {"ai_consensus_r769": 42, "user_adjudicated_r773": 5, "user_adjudicated_r777": 6}, "gold_status_counts": dict(hs), "gold_type_counts": dict(htypes), "user_r773": h.get("user_r773"), "user_r777": {"quote": QUOTE, "items": {sid: {"user_code": v[0], "gold_status": v[1], "gold_risk_types": v[2]} for sid, v in VERDICTS.items()}}, "ppe_policy": "config/ppe_exemption_policy_r773.json", "freeze_rules": h.get("freeze_rules", []) + ["r777 adds 6 new-source r776 Kimi-scout items (3 positive,3 no) user-adjudicated; all new-source, hash-disjoint from old holdout and from existing data pools (Kimi scout dedupe 6703 baseline+244 r775 ->0 duplicate)."], "independence_checks": {"old_holdout_hash_overlap": 0, "new6_hash_overlap_old_holdout": 0, "new6_source_dedupe": "Kimi scout: 0 duplicate vs 6,703 baseline hashes + 244 r775 hashes + prior source URLs", "dev_overlap_removed": ["commons_005", "commons_011", "commons_045", "commons_047", "commons_112", "commons_312"]}, "limits": ["42 AI-consensus + 11 user adjudications (5 r773 +6 r777); not full human double annotation.", f"After r777: status {dict(hs)}; types {dict(htypes)}. Covers reagent/heat/spill/packaging positives; PPE waived; food_or_drink=0, container_bulging=0 still zero.", "7 CDC frames staged 400x226; EPA public domain provisional — verify before release.", "Not acceptance; no blind model evaluation yet; source auth pending."], "items": hitems}
    (H777 / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with (H777 / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(hitems[0].keys()), lineterminator="\n"); w.writeheader(); w.writerows(hitems)
    (H777 / "README.md").write_text("\n".join(["# 新来源独立test候选holdout r777（53；标签完整；禁止训练；非验收就绪）", "", "- 47(r774) +6用户R1–R6裁决(r776 Kimi采集)=**53**；42 AI共识 +11用户裁决（r773 5 + r777 6）。", f"- 状态：{dict(hs)}；类型：{dict(htypes)}。", "- 新增覆盖：spill_or_obstruction 1 partial、packaging_damage yes1+partial1；food_or_drink/container_bulging仍0；PPE按r773豁免。", "- 仍禁止训练/调参；非人工双标；非验收；未盲测；来源授权pending；CDC演练/EPA provisional许可公开前逐项核对。"] ) + "\n", encoding="utf-8")
    (H774 / "SUPERSEDED.md").write_text("# SUPERSEDED by r777\n\nr777 = r774 47 + 6 user-adjudicated r776 Kimi-scout items (R1–R6) = 53. Please use `data/real_ehs_independent_holdout_r777/`. 本r774保留历史。\n", encoding="utf-8")
    # 3) ledger r777
    old_csv = list(csv.DictReader((EXP766 / "independent_candidates_r774.csv").open(encoding="utf-8-sig")))
    g_old = [r for r in old_csv if r["consensus_status"].startswith("gold_consensus")]
    ledger = {"schema": "expansion-consensus-status-combined-r777-v1", "created_at": NOW, "old_605_pool": {"screened": 605, "gold": len(g_old), "in_scope": sum(1 for r in g_old if str(r.get("in_scope")).lower() == "true"), "out_of_scope": sum(1 for r in g_old if str(r.get("out_of_scope")).lower() == "true"), "human": 0}, "r775_heat": {"n": 50, "first_screen_positive": 8, "gold": 0, "human_pending": 8}, "r776_kimi": {"n_pool": 10, "user_gold": 6, "gold_status": dict(Counter(r["gold_status"] for r in g6)), "gold_types": dict(Counter(t for r in g6 for t in r["gold_risk_types"].split(";") if t)), "lead_no_not_gold": 4}, "combined": {"gold": len(g_old) + 6, "gold_in_scope": sum(1 for r in g_old if str(r.get("in_scope")).lower() == "true") + 6, "gold_out_of_scope": sum(1 for r in g_old if str(r.get("out_of_scope")).lower() == "true"), "human_pending": 8, "gold_status_counts": {"no": 44 + 3, "partial": 26 + 2, "yes": 4 + 1}}, "holdout": {"dir": "data/real_ehs_independent_holdout_r777", "n": 53, "composition": manifest["composition"], "gold_status_counts": dict(hs), "gold_type_counts": dict(htypes), "not_for_training": True, "acceptance_ready": False, "blind_tested": False}, "coverage": {"positive_types": ["reagent_management", "flammable_near_heat", "spill_or_obstruction", "packaging_damage"], "ppe": "waived by r773 (no positive)", "still_zero": ["food_or_drink", "container_bulging"]}, "files": {"r776_consensus": "reports/fusion/real_ehs_expansion_r776_consensus_r777.json", "holdout_manifest": "data/real_ehs_independent_holdout_r777/manifest.json", "old_csv": "data/real_ehs_expansion_r766/independent_candidates_r774.csv", "r776_csv": "data/real_ehs_expansion_r776/missing_kimi/consensus_labels_r777.csv"}, "limits": ["AI consensus + user adjudications; not full human double annotation.", "Holdout r777=53 labels complete (yes5/partial20/no28); covers 4 positive types; PPE waived; food/bulging zero; not acceptance; no blind test."]}
    (F / "expansion_consensus_status_r777.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 扩展池共识总账 r777（用户R1–R6落库；holdout r777=53）", "", "- 老605池：gold74（in-scope53/out-of-scope21）；r775 heat50：8条首筛阳性全部人审pending，gold0。", "- **r776 Kimi采集**：10候选；用户R1–R6裁决→**gold6（yes1/partial2/no3；spill1 partial、packaging yes1+partial1）**；其余4条仅Lead首筛no不作为gold。", "- **合计gold：74+6=80**；in-scope **53+6=59**；out-of-scope21；human pending=8（heat8）。", "- **holdout r777=53**（42 AI共识+11用户裁决）：**yes5/partial20/no28**；类型：**热源3、试剂20、spill1、packaging2**；禁止训练；非验收；未盲测。", "- 覆盖：7类中4类有正例（试剂/热源/泄漏/包装）；PPE按r773豁免；**food_or_drink、container_bulging仍0**。", "- r774标SUPERSEDED保留历史。"]
    (F / "expansion_consensus_status_r777.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("gold6", dict(Counter(r["gold_status"] for r in g6)), "holdout", len(hitems), dict(hs), dict(htypes), "old gold", len(g_old))


if __name__ == "__main__":
    main()

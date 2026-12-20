"""Apply user r781 decisions:
- E1-E8 (r775 heat8) all no -> heat8 pending cleared; add 8 user-adjudicated no to holdout.
- Labware label policy r781: unlabeled in-experiment glassware normal -> not reagent risk.
  Holdout r777 reagent20 audit: risk_052, risk_068 exempt -> no; 8 review_needed (gold unchanged); 10 storage kept.
- New holdout r781 = r777 (53, with 2 reclassified) + 8 heat8 no = 61.
- Ledger r781: total gold 88 (in-scope 67, out-of-scope 21), human pending 0.
"""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
H777 = ROOT / "data" / "real_ehs_independent_holdout_r777"
H781 = ROOT / "data" / "real_ehs_independent_holdout_r781"
HEAT = ROOT / "data" / "real_ehs_expansion_r775" / "heat"
NOW = "2026-12-20T18:45:00+08:00"
Q781 = "1234，我觉得没什么问题，好吧。那个没有标签的话也不算吧，因为它是在实验中，你的试管上没贴标签是很正常的。你有时候在进行这些裁决的时候，你可以加入一些人道的想法，就是其实很多实验中，像锥形瓶、那种烧杯，它上面是不会贴标签，这是很正常的 / 5678也没有什么问题，Kimi的判断挺正确的"
E_CODES = {"E1": "extheat_004", "E2": "extheat_007", "E3": "extheat_013", "E4": "extheat_015", "E5": "extheat_016", "E6": "extheat_017", "E7": "extheat_029", "E8": "extheat_034"}
EXEMPT = {"risk_052": ("vial", "small clear glass vial, uncapped, dark blue liquid; unlabeled in-experiment vial"), "risk_068": ("vial", "uncapped clear vial with yellow liquid in front of labeled Sodium ethoxide container; in-experiment vial")}
REVIEW = {"risk_044": ("stoppered_bottle", "clear stoppered bottle near sink; apparatus context; could be in-experiment"), "risk_049": ("reagent_reservoir", "large clear reagent reservoirs with tubing beside bioTek dispenser; in-use reservoirs"), "commons_092": ("test_tube+shelf_bottles", "person holds up test tube (exempt) but shelf bottles labels too distant; mixed"), "commons_323": ("beakers+reagent_bottles", "uncovered beakers (exempt) but large reagent bottles have hazard panels/fine text unreadable; mixed"), "commons_345": ("instrument_bottle", "FPLC clear blue-capped bottles on/around instrument; in-use instrument bottles"), "commons_357": ("instrument_bottle", "chromatograph small bottles in front; one no label visible; in-use instrument bottles"), "commons_317": ("amber_reagent_bottle", "amber reagent bottle unreadable on crowded bench near powered apparatus; in-use vs stock unclear"), "commons_321": ("wash_bottle", "fume hood crowded glassware, wash bottles, large amber bottle; labels cannot be assessed")}
STORAGE = {"risk_057": ("reagent_cabinet_stock", "open reagent cabinet many bottles, labels too distant/small"), "commons_245": ("shelf_bottle", "shelves densely filled bottles/jars many labels; two larger containers markings not readable"), "commons_108": ("amber_reagent_bottle", "row of amber reagent bottles on shelf behind instrument, pale/blank/unreadable labels"), "commons_311": ("amber_reagent_bottle", "amber/clear reagent bottles stored stock in fume hood; front labels blank/obscured/not legible"), "commons_326": ("amber_reagent_bottle", "large amber reagent bottles standing as stock inside hood; labels too distant/obscured"), "commons_324": ("reagent_bottle", "hazardous-waste accumulation hood; amber bottle behind sash; label details not readable"), "commons_335": ("shelf_bottle", "bottles in lower cabinet under hood; labels too small/turned away"), "commons_141": ("shelf_bottle", "empty lab bottles too distant to determine labels"), "commons_353": ("shelf_bottle", "HPLC room bottles on shelf/in wall cabinet; labels too distant/obscured"), "commons_293": ("reagent_cabinet_stock", "glass-front cabinet aging reagent bottles; labels small/discolored/not legible")}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    h = json.loads((H777 / "manifest.json").read_text(encoding="utf-8")); old = h["items"]; assert len(old) == 53
    hm = {x["id"]: x for x in json.loads((HEAT / "manifest.json").read_text(encoding="utf-8"))["items"]}
    hs = {x["sample_id"]: x for x in json.loads((F / "real_ehs_expansion_r775_heat_screen.json").read_text(encoding="utf-8"))["per_image"]}
    if H781.exists(): shutil.rmtree(H781)
    (H781 / "images").mkdir(parents=True)
    audit = []; hitems = []
    for x in old:
        y = dict(x); src = ROOT / x["image"]; dst = H781 / "images" / src.name; shutil.copyfile(src, dst); y["image"] = str(dst.relative_to(ROOT)).replace("\\", "/"); y["sha256"] = sha(dst)
        if x["sample_id"] in EXEMPT:
            vt, why = EXEMPT[x["sample_id"]]
            oldst, oldty = y["gold_status"], y["gold_risk_types"]
            y["gold_status"] = "no"; y["gold_risk_types"] = ""; y["gold_basis"] = "lead_policy_reclass_r781_labware_exempt_under_user_rule"
            y["labware_label_policy_r781"] = "exempt_applied_no"
            y["evidence"] = (y.get("evidence") or "") + f" | r781 POLICY EXEMPT (user humanistic rule: unlabeled in-experiment glassware normal): vessel={vt}; {why}; old {oldst}/{oldty} -> no"
            audit.append({"sample_id": x["sample_id"], "gold_status_before": oldst, "gold_types_before": oldty, "gold_status_after": "no", "gold_types_after": "", "group": "exempt_applied", "vessel": vt, "reason": why})
        elif x["sample_id"] in REVIEW:
            vt, why = REVIEW[x["sample_id"]]; y["labware_label_policy_r781"] = "review_needed_humanistic"
            audit.append({"sample_id": x["sample_id"], "gold_status_before": y["gold_status"], "gold_types_before": y["gold_risk_types"], "gold_status_after": y["gold_status"], "gold_types_after": y["gold_risk_types"], "group": "review_needed", "vessel": vt, "reason": why})
        elif x["sample_id"] in STORAGE:
            vt, why = STORAGE[x["sample_id"]]; y["labware_label_policy_r781"] = "storage_label_risk_kept"
            audit.append({"sample_id": x["sample_id"], "gold_status_before": y["gold_status"], "gold_types_before": y["gold_risk_types"], "gold_status_after": y["gold_status"], "gold_types_after": y["gold_risk_types"], "group": "storage_kept", "vessel": vt, "reason": why})
        hitems.append(y)
    # audit coverage check: all reagent rows classified
    reagent_ids = {x["sample_id"] for x in old if "reagent_management" in (x.get("gold_risk_types") or "")}
    assert reagent_ids == set(EXEMPT) | set(REVIEW) | set(STORAGE), (reagent_ids - (set(EXEMPT) | set(REVIEW) | set(STORAGE)))
    # add E1-E8 heat8 all no (user r781)
    for code, sid in E_CODES.items():
        r = hm[sid]; src = ROOT / r["local_path"]; dst = H781 / "images" / src.name; shutil.copyfile(src, dst); hh = sha(dst)
        assert hh == r["sha256"], sid
        ev = f"USER r781 ({code}): 没什么问题→no. Scene: {hs[sid]['evidence']}"
        hitems.append({"sample_id": sid, "image": str(dst.relative_to(ROOT)).replace("\\", "/"), "source_file": r["local_path"], "sha256": hh, "bytes": dst.stat().st_size, "license": r["license"], "query": r["title"], "group": "heat_r775", "gold_status": "no", "gold_risk_types": "", "gold_basis": "user_wechat_human_adjudication_r781", "experiment_risk_level": "not_applicable", "ppe_waived": "False", "evidence": ev})
    assert len(hitems) == 61
    hs_ct = Counter(x["gold_status"] for x in hitems); hty = Counter(t for x in hitems for t in (x["gold_risk_types"] or "").split(";") if t)
    manifest = {"schema": "real-ehs-independent-holdout-r781-v1", "created_at": NOW, "status": "candidate_holdout_labels_complete_NOT_acceptance_ready", "n": 61, "supersedes": ["data/real_ehs_independent_holdout_r777 (53) + r781: 2 labware-exempt reagent reclass + 8 heat8 user-no = 61"], "composition": {"ai_consensus_r769": 42, "user_r773": 5, "user_r777": 6, "user_r781_heat8": 8}, "gold_status_counts": dict(hs_ct), "gold_type_counts": dict(hty), "user_r781": {"quote": Q781, "heat8": {c: {"sample_id": s, "gold_status": "no"} for c, s in E_CODES.items()}, "note": "E1-E8 all no; E8 Kimi had flagged flammable_near_heat (wood board) but user said 没什么问题 -> recorded no; user may correct."}, "labware_label_policy": "config/labware_label_policy_r781.json", "labware_policy_audit": {"reagent_before": 20, "exempt_applied": ["risk_052", "risk_068"], "review_needed_gold_unchanged": sorted(REVIEW), "storage_kept": sorted(STORAGE), "reagent_after": 18}, "freeze_rules": h.get("freeze_rules", []) + ["r781: E1-E8 added as user-adjudicated no; risk_052/risk_068 reclassified no under labware-label policy; 8 mixed/in-use reagent items flagged review_needed (gold unchanged pending review)."], "independence_checks": {"old47_plus_r776_6_hash_disjoint": True, "heat8_source": "r775 heat pool (new-source Commons); first-screened but never used in training", "dev_overlap_removed": ["commons_005", "commons_011", "commons_045", "commons_047", "commons_112", "commons_312"]}, "limits": ["42 AI consensus +19 user adjudications (r773 5 + r777 6 + r781 8); not full human double annotation.", f"After r781: status {dict(hs_ct)}; types {dict(hty)}.", "Labware policy r781: unlabeled in-experiment glassware normal; 2 reagent labels exempted->no; 8 review-needed gold unchanged; 10 storage labels kept.", "8 heat8 (E1-E8) user no; no heat positives added; heat support remains 3.", "CDC/EPA new6 federal-PD presumption only; not public release ready; no blind model test; NOT acceptance."], "items": hitems}
    (H781 / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with (H781 / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys([k for x in hitems for k in x])), lineterminator="\n")
        w.writeheader(); w.writerows(hitems)
    (H781 / "README.md").write_text("\n".join(["# 新来源独立test候选holdout r781（61；标签完整；禁止训练；非验收就绪）", "", "- r777 53 +8 heat8用户no；其中risk_052/risk_068按r781实验器皿无标签policy改no；=61。", f"- 状态：{dict(hs_ct)}；类型：{dict(hty)}。", "- 组成：42 AI共识+19用户裁决（r773 5+r777 6+r781 8）。", "- 覆盖：试剂18、热源3、spill1、packaging2；PPE豁免；food/bulging abstain。", "- 8条混合/在用reagent标`review_needed_humanistic`（gold未改）；10条storage保留；详见labware audit。", "- 仍禁止训练/非人工双标/非验收/未盲测；CDC/EPA许可PD推定仅内部。"]) + "\n", encoding="utf-8")
    (H777 / "SUPERSEDED.md").write_text("# SUPERSEDED by r781\n\nr781 = r777 53 with risk_052/risk_068 reclassified no (labware label policy r781) + 8 heat8 user-no =61. Use `data/real_ehs_independent_holdout_r781/`. 本r777保留历史。\n", encoding="utf-8")
    (F / "reagent_labware_label_audit_r781.json").write_text(json.dumps({"schema": "reagent-labware-label-audit-r781-v1", "created_at": NOW, "policy": "config/labware_label_policy_r781.json", "holdout_before": "r777", "reagent_rows": 20, "groups": {"exempt_applied": sorted(EXEMPT), "review_needed": sorted(REVIEW), "storage_kept": sorted(STORAGE)}, "counts": {"exempt_applied": len(EXEMPT), "review_needed": len(REVIEW), "storage_kept": len(STORAGE)}, "reagent_after": 18, "rows": audit, "blind_v2_note": "blind_v2 gold reagent labels not re-audited yet under r781; unchanged; flagged for future audit.", "limits": ["Lead classification from Kimi/first-screen evidence; review_needed gold unchanged; not independent/not acceptance."]}, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# r781 reagent金标×实验器皿无标签豁免审计（holdout r777的20条）", "", "- 用户口径：实验中锥形瓶/烧杯/试管等无标签正常→不算reagent_management；只有试剂储存瓶/柜存缺标才可能算；分不清→人审。", "", "| 组 | 数量 | sample | 处理 |", "|---|---:|---|---|", f"| 明确豁免→no | 2 | risk_052, risk_068 | 金标改no（原partial/yes） |", f"| 待重审（gold不变） | 8 | {', '.join(sorted(REVIEW))} | 标`review_needed_humanistic` |", f"| 储存瓶/柜存缺标保留 | 10 | {', '.join(sorted(STORAGE))} | 继续reagent risk |", "", "- 影响：holdout reagent 20→18（yes3→2：risk_068→no；partial17→16：risk_052→no）；holdout r781=61；blind_v2 reagent暂未改、待审。", "- 仅Lead按证据分类；review_needed需人审/后续规则；非独立/非验收。"]
    (F / "reagent_labware_label_audit_r781.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    # ledger r781
    ledger = {"schema": "expansion-consensus-status-combined-r781-v1", "created_at": NOW, "old_605_pool": {"gold": 74, "in_scope": 53, "out_of_scope": 21}, "r776_kimi": {"user_gold": 6}, "r775_heat": {"n": 50, "first_screen_positive": 8, "user_no_r781": 8, "gold_positive": 0, "human_pending": 0}, "reclass_r781": {"risk_052": "partial->no", "risk_068": "yes->no", "basis": "labware label policy r781 (unlabeled in-experiment vials normal)"}, "combined": {"gold_total": 88, "in_scope": 67, "out_of_scope": 21, "gold_status_counts": {"yes": 4, "partial": 27, "no": 57}, "in_scope_status_counts": {"yes": 4, "partial": 21, "no": 42}, "human_pending": 0}, "holdout": {"dir": "data/real_ehs_independent_holdout_r781", "n": 61, "composition": manifest["composition"], "gold_status_counts": dict(hs_ct), "gold_type_counts": dict(hty), "not_for_training": True, "acceptance_ready": False, "blind_tested": False}, "coverage": {"positive_types": ["reagent_management", "flammable_near_heat", "spill_or_obstruction", "packaging_damage"], "ppe": "waived r773", "still_zero": ["food_or_drink", "container_bulging"]}, "files": {"holdout_manifest": "data/real_ehs_independent_holdout_r781/manifest.json", "reagent_audit": "reports/fusion/reagent_labware_label_audit_r781.json", "user_decisions": "reports/fusion/user_decisions_r781.md"}, "limits": ["42 AI consensus +19 user adjudications; not human double annotation.", "r781 reclassifies 2 reagent labels to no and adds 8 user-no heat items; 8 mixed reagent items flagged review_needed (gold unchanged).", "NOT acceptance; no blind model test; mAP untestable (no independent bbox); CDC/EPA license provisional."]}
    (F / "expansion_consensus_status_r781.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    (F / "expansion_consensus_status_r781.md").write_text("\n".join(["# 扩展共识总账 r781（E1–E8全no + 器皿无标签人道口径）", "", "- r775 heat8：用户E1–E8全no→pending清零；8条作user-no加入holdout；热源正例仍3。", "- r781器皿无标签policy：risk_052/risk_068→no；8条review_needed（gold不变）；10条storage保留；reagent holdout 20→18。", "- **holdout r781=61**：42 AI共识+19用户裁决（r773 5+r777 6+r781 8）；**yes4/partial19/no38**；类型：**热源3、试剂18、spill1、packaging2**；禁止训练；非验收；未盲测。", "- 扩展合计gold88（in-scope67/out-of-scope21）；human pending0；food/bulging abstain。"] ) + "\n", encoding="utf-8")
    # heat8 user adjudication report
    (F / "heat8_user_adjudication_r781.json").write_text(json.dumps({"schema": "heat8-user-adjudication-r781-v1", "created_at": NOW, "quote": Q781, "verdicts": {c: {"sample_id": s, "gold_status": "no", "risk_types": []} for c, s in E_CODES.items()}, "note": "E1-E4 没问题→no; E5-E8 也没什么问题→no; Kimi judged E8 flammable_near_heat (wood board) but user said no problem -> recorded no; user may correct.", "gold_positive_created": 0, "pending": 0}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("holdout", len(hitems), dict(hs_ct), dict(hty), "reagent_after", len([x for x in hitems if 'reagent_management' in (x['gold_risk_types'] or '')]), "audit", Counter(r['group'] for r in audit))


if __name__ == "__main__":
    main()

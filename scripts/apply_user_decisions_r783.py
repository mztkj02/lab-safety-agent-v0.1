"""Apply user r783 decisions:
- bbox pilot r782 user-confirmed ("bbox可以") -> independent bbox GT pilot r785 (15 imgs, 94 boxes).
- r783 priority10 verdicts: F1/F2 no; S1-S5 partial spill; P1-P3 partial packaging.
- holdout r785 = r781 61 + 10 user-adjudicated r783 = 71; ledger r785.
"""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports" / "fusion"
H781 = ROOT / "data" / "real_ehs_independent_holdout_r781"; H785 = ROOT / "data" / "real_ehs_independent_holdout_r785"
B782 = ROOT / "data" / "real_ehs_independent_bbox_pilot_r785"; PILOT = F / "independent_bbox_pilot_r782"
EXP783 = ROOT / "data" / "real_ehs_expansion_r783"; NOW = "2026-12-20T21:05:00+08:00"
QUOTE = "bbox可以，F1：no 无；F2：no 无；S1：partial 仅spill；S2：partial 仅spill；S3：partial 仅spill；S4：partial 仅spill；S5：partial 仅spill；P1：partial 仅packaging；P2：partial 仅packaging；P3：partial 仅packaging"
VERDICTS = {
 "epa_chemicals_above_utensils": ("F1", "no", []),
 "epa_mercury_jars_above_sink": ("F2", "no", []),
 "labshield_164_head": ("S1", "partial", ["spill_or_obstruction"]),
 "epaextra_004": ("S2", "partial", ["spill_or_obstruction"]),
 "epaextra_007": ("S3", "partial", ["spill_or_obstruction"]),
 "epaextra_011": ("S4", "partial", ["spill_or_obstruction"]),
 "epa_big_piney_mercury_spill": ("S5", "partial", ["spill_or_obstruction"]),
 "labshield_082_head": ("P1", "partial", ["packaging_damage"]),
 "epaextra_002": ("P2", "partial", ["packaging_damage"]),
 "labshield_055_head": ("P3", "partial", ["packaging_damage"]),
}
PENDING = {"epa_mercury_lab_bead": ("partial", ["spill_or_obstruction"]), "epa_mercury_puddle_bag": ("partial", ["spill_or_obstruction"]), "epaextra_001": ("partial", ["packaging_damage"]), "epaextra_006": ("partial", ["spill_or_obstruction"])}
LEAD_NO = {"epaextra_003", "epaextra_005", "epaextra_008", "epaextra_009", "epaextra_010", "epaextra_012", "epaextra_013", "epaextra_014", "epaextra_015"}


def sha(p: Path) -> str: return hashlib.sha256(p.read_bytes()).hexdigest()


def load_items():
    out = {}
    for fp in (EXP783 / "datasets/manifest.json", EXP783 / "epa_extra/manifest.json"):
        d = json.loads(fp.read_text(encoding="utf-8")); d = d.get("items") if isinstance(d, dict) else d
        for x in d:
            x = dict(x); x.setdefault("source", "EPA" if x["id"].startswith("epa") else "LabShield"); out[x["id"]] = x
    assert len(out) == 23, len(out)
    return out


def main():
    items = load_items()
    assert set(VERDICTS) | set(PENDING) | LEAD_NO == set(items), (set(items) - (set(VERDICTS) | set(PENDING) | LEAD_NO))
    # r783 consensus csv all 23
    rows = []
    for sid, x in items.items():
        if sid in VERDICTS:
            code, st, ty = VERDICTS[sid]
            rows.append({"sample_id": sid, "code": code, "consensus_status": "gold_user_adjudication_r783", "gold_label": True, "gold_status": st, "gold_risk_types": ";".join(ty), "gold_basis": "user_wechat_human_adjudication_r783", "gold_label_origin": "human_wechat", "in_scope": True, "out_of_scope": False, "human_review_required": False})
        elif sid in PENDING:
            st, ty = PENDING[sid]
            rows.append({"sample_id": sid, "code": "", "consensus_status": "first_screen_partial_pending_not_gold", "gold_label": False, "gold_status": st, "gold_risk_types": ";".join(ty), "gold_basis": "lead_first_screen_partial_pending", "gold_label_origin": "lead_first_screen", "in_scope": True, "out_of_scope": False, "human_review_required": True})
        else:
            rows.append({"sample_id": sid, "code": "", "consensus_status": "first_screen_no_not_gold", "gold_label": False, "gold_status": "no", "gold_risk_types": "", "gold_basis": "lead_first_screen_no_only", "gold_label_origin": "lead_first_screen", "in_scope": True, "out_of_scope": False, "human_review_required": False})
    with (EXP783 / "consensus_labels_r783.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    g10 = [r for r in rows if r["consensus_status"] == "gold_user_adjudication_r783"]
    cons = {"schema": "real-ehs-expansion-r783-consensus-v1", "generated_at": NOW, "user_quote": QUOTE, "n_pool": 23, "user_adjudicated": 10, "gold_count": 10, "gold_status_counts": dict(Counter(r["gold_status"] for r in g10)), "gold_type_counts": dict(Counter(t for r in g10 for t in r["gold_risk_types"].split(";") if t)), "verdicts": {sid: {"code": v[0], "gold_status": v[1], "gold_risk_types": v[2]} for sid, v in VERDICTS.items()}, "pending_partial_not_gold": sorted(PENDING), "lead_no_not_gold": sorted(LEAD_NO), "food_note": "F1/F2 user no -> no food_or_drink positives; food remains zero coverage.", "items": rows, "limits": ["User r783 adjudication for priority10; 4 remaining partial pending; 9 Lead-no not gold.", "AI-scout/EPA provisional; LabShield staged; not double annotation; not acceptance."]}
    (F / "real_ehs_expansion_r783_consensus_r785.json").write_text(json.dumps(cons, ensure_ascii=False, indent=2), encoding="utf-8")
    (F / "real_ehs_expansion_r783_consensus_r785.md").write_text("\n".join(["# r783用户裁决定稿 r785", "", f"- 用户原话：`{QUOTE}`", "- 优先级10条→**gold10：yes0/partial8/no2**；类型：**spill_or_obstruction 5（S1–S5 partial）、packaging_damage 3（P1–P3 partial）**；F1/F2=no（餐具杯盘不算food_or_drink）。", "- 剩4条partial（epa_mercury_lab_bead、epa_mercury_puddle_bag、epaextra_001、epaextra_006）pending未gold；9条Lead-no未gold。", "- **food_or_drink仍0正例**；container_bulging 0。", "- r783 gold10加入holdout r785；非验收。"]) + "\n", encoding="utf-8")
    # holdout r785
    h = json.loads((H781 / "manifest.json").read_text(encoding="utf-8")); old = h["items"]; assert len(old) == 61
    if H785.exists(): shutil.rmtree(H785)
    (H785 / "images").mkdir(parents=True); hitems = []
    for x in old:
        y = dict(x); src = ROOT / x["image"]
        if not src.exists(): src = H781 / "images" / Path(x["image"]).name
        dst = H785 / "images" / src.name; shutil.copyfile(src, dst); y["image"] = str(dst.relative_to(ROOT)).replace("\\", "/"); y["sha256"] = sha(dst); hitems.append(y)
    for sid, (code, st, ty) in VERDICTS.items():
        x = items[sid]; src = ROOT / x["local_path"]; dst = H785 / "images" / src.name
        assert not dst.exists(), dst; shutil.copyfile(src, dst)
        ev = (x.get("annotation_evidence") or x.get("evidence") or x.get("risk_hint") or "") + f" | USER r783 ({code}): {st} {'/'.join(ty) if ty else '无'}"
        hitems.append({"sample_id": sid, "image": str(dst.relative_to(ROOT)).replace("\\", "/"), "source_file": x["local_path"], "sha256": sha(dst), "bytes": dst.stat().st_size, "license": x.get("license"), "query": x.get("title"), "group": "r783_new_lab", "gold_status": st, "gold_risk_types": ";".join(ty), "gold_basis": "user_wechat_human_adjudication_r783", "experiment_risk_level": "not_applicable", "ppe_waived": "False", "evidence": ev})
    assert len(hitems) == 71
    hs = Counter(x["gold_status"] for x in hitems); hty = Counter(t for x in hitems for t in (x["gold_risk_types"] or "").split(";") if t)
    manifest = {"schema": "real-ehs-independent-holdout-r785-v1", "created_at": NOW, "status": "candidate_holdout_labels_complete_NOT_acceptance_ready", "n": 71, "supersedes": ["data/real_ehs_independent_holdout_r781 (61) + r783 user-adjudicated 10 (8 partial positives +2 no) =71"], "composition": {"ai_consensus_r769": 42, "user_r773": 5, "user_r777": 6, "user_r781": 8, "user_r783": 10}, "gold_status_counts": dict(hs), "gold_type_counts": dict(hty), "user_r783": {"quote": QUOTE, "verdicts": {sid: {"code": v[0], "gold_status": v[1], "gold_risk_types": v[2]} for sid, v in VERDICTS.items()}, "pending_not_in_holdout": sorted(PENDING), "lead_no_not_in_holdout": sorted(LEAD_NO)}, "bbox_pilot": "data/real_ehs_independent_bbox_pilot_r785 (15 images from this holdout, 94 user-confirmed boxes; pilot only)", "ppe_policy": "config/ppe_exemption_policy_r773.json", "freeze_rules": h.get("freeze_rules", []) + ["r785 adds 10 r783 user-adjudicated items (8 partial positives: spill5, packaging3; 2 no) to r781; 4 remaining r783 partial pending excluded; 9 Lead-no excluded."], "independence_checks": h.get("independence_checks", {}), "limits": ["42 AI consensus +29 user adjudications (r773 5+r777 6+r781 8+r783 10); not human double annotation for all.", f"After r785: status {dict(hs)}; types {dict(hty)}.", "food_or_drink=0 (F1/F2 user no), container_bulging=0 -> abstain/human per coverage policy.", "r783 new: EPA PD provisional; LabShield staged Apache-2.0; verify before release.", "NOT acceptance; no model blind test; independent bbox pilot only 15 images; mAP far below .90 in exploratory eval."], "items": hitems}
    (H785 / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with (H785 / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys([k for x in hitems for k in x])), lineterminator="\n"); w.writeheader(); w.writerows(hitems)
    (H785 / "README.md").write_text("\n".join(["# 新来源独立test候选holdout r785（71；标签完整；禁止训练；非验收就绪）", "", "- r781 61 + r783用户裁决10 =71。", f"- 状态：{dict(hs)}；类型：{dict(hty)}。", "- 组成：42 AI共识 +29用户裁决（r773 5+r777 6+r781 8+r783 10）。", "- 正例类型：试剂18、热源3、spill6、packaging5；food_or_drink0、container_bulging0→abstain；PPE按r773豁免。", "- r783剩余4条partial pending、9条Lead-no未入。", "- 仍禁止训练/非人工双标/非验收/未盲测；EPA PD provisional、LabShield staged。"]) + "\n", encoding="utf-8")
    (H781 / "SUPERSEDED.md").write_text("# SUPERSEDED by r785\n\nr785 = r781 61 + 10 r783 user-adjudicated =71. Use `data/real_ehs_independent_holdout_r785/`. 本r781保留历史。\n", encoding="utf-8")
    # bbox GT pilot r785 (user-confirmed)
    merged = json.loads((PILOT / "merged_boxes_r782.json").read_text(encoding="utf-8"))
    if B782.exists(): shutil.rmtree(B782)
    (B782 / "images").mkdir(parents=True); bitems = []
    for m in merged["items"]:
        src = ROOT / m["image"]; dst = B782 / "images" / src.name; shutil.copyfile(src, dst)
        boxes = []
        for b in m["boxes"]:
            boxes.append({"box_id": b.get("box_id"), "label": b["label"], "xyxy": [float(v) for v in b["xyxy"]], "type": b.get("type"), "desc": b.get("desc"), "confidence": b.get("confidence"), "bbox_origin": "kimi_ai_preannotation_user_confirmed_r783"})
        bitems.append({"sample_id": m["sample_id"], "image": str(dst.relative_to(ROOT)).replace("\\", "/"), "width": m["width"], "height": m["height"], "boxes": boxes, "uncertain": m.get("uncertain", []), "notes": m.get("notes", "")})
    bgt = {"schema": "independent-bbox-gt-pilot-r785-v1", "created_at": NOW, "status": "user_confirmed_bbox_pilot_NOT_full_independent_test", "confirmed_by_user": True, "user_quote": "bbox可以", "n_images": 15, "n_boxes": sum(len(x["boxes"]) for x in bitems), "counts_by_label": dict(Counter(b["label"] for x in bitems for b in x["boxes"])), "uncertain_total": sum(len(x["uncertain"]) for x in bitems), "provenance": "Kimi K3.1 Pro (Kimi Code) pre-annotation (3 parts; B cross-checked two sessions 19/20 IoU>=0.5) + Lead overlay review + user WeChat confirmation 'bbox可以' r783", "classes": {"container": "independent standalone vessel (bottle/flask/beaker/test tube/vial/jar/reservoir etc; not instrument body/condenser/funnel/petri dish/tubing/racks/consumables)", "heat_source": "heating device body (Bunsen/hot plate/heating mantle/alcohol lamp etc; one device=one box)"}, "limits": ["USER-CONFIRMED on overlays, but boxes were AI-proposed (not human-drawn); 14 uncertain items not included.", "Pilot only: 15 images / 94 boxes, all from holdout r781 (new-source); NOT a full independent test set; NOT acceptance.", "Freeze: do not train on these 15 images; do not tune on them; use only for independent-style pilot evaluation.", "heat_source has no model yet; container model v6 exploratory AP50 0.1873 on Kimi GT; recompute on user-confirmed GT (same boxes)."], "items": bitems}
    (B782 / "bbox_gt.json").write_text(json.dumps(bgt, ensure_ascii=False, indent=2), encoding="utf-8")
    with (B782 / "bbox_gt.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(["sample_id", "box_id", "label", "x1", "y1", "x2", "y2", "type", "confidence"])
        for x in bitems:
            for b in x["boxes"]: w.writerow([x["sample_id"], b["box_id"], b["label"], *b["xyxy"], b["type"], b["confidence"]])
    (B782 / "README.md").write_text("# 独立bbox GT pilot r785（15图/94框；用户r783确认；“bbox可以”）\n\n- 来源：holdout r781 15张（heat8+7容器密集）；Kimi Code预标注94框（71容器+23热源，14 uncertain未计入）+ Lead叠图核对 + **用户确认**。\n- **pilot only，非完整独立test/非验收**；仍禁止训练/调参。\n- 用户确认的是overlay上的框；框非人画。heat_source暂无模型可评。\n", encoding="utf-8")
    # ledger r785
    ledger = {"schema": "expansion-consensus-status-combined-r785-v1", "created_at": NOW, "old_605_pool": {"gold": 74, "in_scope": 53, "out_of_scope": 21}, "r776_kimi": {"gold": 6}, "r775_heat": {"user_no_r781": 8}, "r783_new": {"user_gold": 10, "gold_status": dict(Counter(r["gold_status"] for r in g10)), "gold_types": dict(Counter(t for r in g10 for t in r["gold_risk_types"].split(";") if t)), "pending_partial": sorted(PENDING), "lead_no": sorted(LEAD_NO)}, "reclass_r781": {"risk_052": "partial->no", "risk_068": "yes->no"}, "combined": {"gold_total": 98, "in_scope": 77, "out_of_scope": 21, "gold_status_counts": {"yes": 4, "partial": 35, "no": 59}, "in_scope_status_counts": {"yes": 4, "partial": 29, "no": 44}, "human_pending": 28, "human_pending_breakdown": {"r783_remaining_partial": 4, "r784_labshield_partial": 24}}, "holdout": {"dir": "data/real_ehs_independent_holdout_r785", "n": 71, "composition": manifest["composition"], "gold_status_counts": dict(hs), "gold_type_counts": dict(hty), "not_for_training": True, "acceptance_ready": False, "blind_tested": False}, "bbox_pilot": {"dir": "data/real_ehs_independent_bbox_pilot_r785", "n_images": 15, "n_boxes": bgt["n_boxes"], "counts_by_label": bgt["counts_by_label"], "confirmed_by_user": True, "pilot_only": True}, "coverage": {"positive_types": {"reagent_management": 18, "flammable_near_heat": 3, "spill_or_obstruction": 6, "packaging_damage": 5}, "ppe": "waived r773", "still_zero": ["food_or_drink", "container_bulging"]}, "files": {"holdout_manifest": "data/real_ehs_independent_holdout_r785/manifest.json", "bbox_gt": "data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json", "r783_consensus": "reports/fusion/real_ehs_expansion_r783_consensus_r785.json"}, "limits": ["User r783: F1/F2 no; S1-S5 partial spill; P1-P3 partial packaging; bbox可以 -> bbox pilot GT user-confirmed.", "food remains 0 positive; bulging0; abstain per coverage policy.", "Not acceptance; no model blind eval on r785; bbox pilot exploratory AP50 far below .90."]}
    (F / "expansion_consensus_status_r785.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    (F / "expansion_consensus_status_r785.md").write_text("\n".join(["# 扩展共识总账 r785（用户r783裁定+bbox确认后）", "", "- r783用户裁决10：**gold10（partial8+no2）**：spill5（S1–S5 partial）、packaging3（P1–P3 partial）；F1/F2 no（餐具不算food）。", "- 剩余：r783 4条partial pending、9条Lead-no未gold；r784 LabShield24 partial pending。", "- **gold总98（in-scope77/out-of-scope21）**；状态 yes4/partial35/no59；human pending28。", "- **holdout r785=71**：42 AI+29用户；**yes4/partial27/no40**；类型 **热源3、试剂18、spill6、packaging5**；food0/bulging0→abstain；PPE豁免。", "- **独立bbox GT pilot r785=15图/94框（71容器+23热源）用户确认**；pilot only非完整test/非验收；v6在其上AP50待重算（同框，应.1873）。"] ) + "\n", encoding="utf-8")
    (F / "user_decisions_r783.md").write_text(f"# 用户回复 r783（2026-12-20 ~20:55，微信）\n\n原话：\n```\n{QUOTE}\n```\n执行：\n- bbox pilot r782 → 用户确认“bbox可以” → 15图94框转为用户确认的独立bbox GT pilot r785（AI预标注+用户确认；非人画；pilot only）。\n- r783 priority10：F1/F2 no；S1–S5 partial spill；P1–P3 partial packaging。→r783 gold10；food_or_drink仍0正例（F1/F2餐具不算food）。\n- holdout r785=71（r781 61+10）；扩展gold98（in-scope77）；剩余pending28（r783 4 partial+r784 LabShield24）。\n", encoding="utf-8")
    print("holdout", len(hitems), dict(hs), dict(hty), "bbox", bgt["n_boxes"], bgt["counts_by_label"], "gold10", cons["gold_status_counts"], cons["gold_type_counts"])


if __name__ == "__main__":
    main()

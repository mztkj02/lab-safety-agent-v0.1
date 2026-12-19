"""Apply user r766/r767 rulings: Batch B (15 keep / 7 remove) -> object GT v5 (70 all-confirmed, A3 GT 228);
heat T1-T10 all heat, T9+T10 merged -> heat GT v2 (9 heat sources, #43 2). Old CSV backed up; old v4/GT235 kept.
"""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
CSV = F / "a3_labeling_filled.csv"
BACKUP = F / "a3_labeling_filled_r765_backup.csv"
V4 = F / "a3_object_gt_v4.json"
B_SHEET = F / "missing_remaining22_review_sheet_r765.json"
HEAT_KI = F / "kimi_heat_bboxes_r746.json"
RAW_B = "1.3.4.5.7.8.9.10.11.12.13.15.18.19.22这几个是独立容器"
RAW_HEAT = "这十个全部都是热源，但是9和10是同一个仪器被拆开了，他两个合并一下"
RAW_H1 = "H1中应该是partial，因为这个应该是实验中配置完的临时锥形瓶和烧杯，所以没有标签"
RAW_H2 = "H2no，不知桶内是什么，仅仅作为警告，不算风险"
NOW = "2026-12-20T05:10:00+08:00"
KEEP_B = {1, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15, 18, 19, 22}
REJECT_B = set(range(1, 23)) - KEEP_B


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    v4 = json.loads(V4.read_text(encoding="utf-8"))
    sheet = json.loads(B_SHEET.read_text(encoding="utf-8"))
    heatki = json.loads(HEAT_KI.read_text(encoding="utf-8"))
    assert sum(int(r["container_count_gt"]) for r in rows if r["container_count_gt"].strip().isdigit()) == 235
    assert sum(int(r["heat_source_count_gt"]) for r in rows if r["heat_source_count_gt"].strip().isdigit()) == 10
    # backup exact current CSV (235)
    if not BACKUP.exists():
        shutil.copyfile(CSV, BACKUP)
    old_rows = list(csv.DictReader(BACKUP.open(encoding="utf-8-sig", newline="")))
    fields = list(old_rows[0].keys())
    assert fields == list(rows[0].keys())

    # ---- B mapping by code ----
    bcode = {it["code"]: it for it in sheet["items"]}
    assert set(bcode) == {f"B{i}" for i in range(1, 23)}
    keep = {bcode[f"B{i}"]["contact_index"] + "|" + bcode[f"B{i}"]["box_id"]: f"B{i}" for i in KEEP_B}
    reject = {bcode[f"B{i}"]["contact_index"] + "|" + bcode[f"B{i}"]["box_id"]: f"B{i}" for i in REJECT_B}
    # ---- object GT v5 ----
    per_image = []; all_keep = []; all_reject = []
    for x in v4["per_image"]:
        ci = x["contact_index"]
        hc = list(x["human_confirmed_ai_boxes"]); rem = list(x["remaining_ai_missing_boxes"]); rej = list(x.get("rejected_after_human_review_boxes", []))
        new_rem = []
        for b in rem:
            key = ci + "|" + b["box_id"]
            if key in keep:
                code = keep[key]
                nb = dict(b); nb["decision"] = "human_confirmed_ai_bbox_independent_container"
                nb["quality_tier"] = "human_wechat_confirmed_ai_bbox"
                nb["needs_human_or_independent_review"] = False
                nb["human_confirmation"] = {"review_code": code, "batch": "B", "confirmed_by": "user_wechat", "confirmed_at": NOW, "user_quote": RAW_B, "confirmed_independent_container": True, "bbox_origin": "kimi_ai_estimated_not_human_drawn", "note": "Batch B user confirmed independent container; bbox remains Kimi AI estimate, not human-drawn"}
                hc.append(nb); all_keep.append({"review_code": code, "contact_index": ci, "box_id": b["box_id"], "xyxy": b["xyxy"]})
            elif key in reject:
                code = reject[key]
                nb = dict(b); nb["human_confirmation"] = {"review_code": code, "batch": "B", "confirmed_by": "user_wechat", "confirmed_at": NOW, "user_quote": RAW_B, "confirmed_independent_container": False, "verdict": "remove_not_independent_container_or_part_of_larger", "bbox_origin": "kimi_ai_estimate"}
                rej.append(nb); all_reject.append({"review_code": code, "contact_index": ci, "box_id": b["box_id"], "xyxy": b["xyxy"]})
            else:
                new_rem.append(b)
        confirmed = list(x["confirmed_boxes"])
        new_expected = len(confirmed) + len(hc) + len(new_rem)
        assert new_expected == x["expected_gt"] - sum(1 for r in rej if r.get("human_confirmation", {}).get("batch") == "B"), ci
        ni = {"contact_index": ci, "image": x["image"], "image_path": x["image_path"], "provenance_group": x.get("provenance_group"), "width": x.get("width"), "height": x.get("height"),
              "confirmed_count": len(confirmed), "human_confirmed_ai_count": len(hc), "remaining_ai_missing_count": len(new_rem), "rejected_count": len(rej),
              "expected_gt": new_expected, "all_boxes_count": new_expected, "old_expected_gt_v4": x["expected_gt"], "old_expected_gt_v3": x.get("old_expected_gt_v3"),
              "count_matches_expected": True, "missing_route": x.get("missing_route"), "missing_reported": x.get("missing_reported"), "missing_after_human_review": len(hc) + len(new_rem),
              "confirmed_boxes": confirmed, "human_confirmed_ai_boxes": hc, "remaining_ai_missing_boxes": new_rem, "rejected_after_human_review_boxes": rej,
              "all_boxes": sorted(confirmed + hc + new_rem, key=lambda b: (b["xyxy"][0], b["xyxy"][1])),
              "box_origin_breakdown": {"confirmed_original": len(confirmed), "human_confirmed_ai_bbox": len(hc), "remaining_ai_estimated": len(new_rem)},
              "notes": (x.get("notes") or "") + f" | r766 Batch B: keep {sum(1 for h in hc if h.get('human_confirmation',{}).get('batch')=='B')}, reject {sum(1 for r in rej if r.get('human_confirmation',{}).get('batch')=='B')}."}
        per_image.append(ni)
    n_conf = sum(x["confirmed_count"] for x in per_image); n_hc = sum(x["human_confirmed_ai_count"] for x in per_image); n_rem = sum(x["remaining_ai_missing_count"] for x in per_image); n_rej = sum(x["rejected_count"] for x in per_image); n_gt = sum(x["expected_gt"] for x in per_image)
    assert (n_conf, n_hc, n_rem, n_rej, n_gt) == (53, 17, 0, 15, 70), (n_conf, n_hc, n_rem, n_rej, n_gt)
    assert len(all_keep) == 15 and len(all_reject) == 7
    # original bbox coordinates unchanged (all kept/rejected from v4 remaining)
    old_rem = {(x["contact_index"], b["box_id"]): b["xyxy"] for x in v4["per_image"] for b in x["remaining_ai_missing_boxes"]}
    for b in all_keep + all_reject:
        assert old_rem[(b["contact_index"], b["box_id"])] == b["xyxy"]
    v5 = {"schema": "a3-object-gt-v5-all-confirmed-r766-v1", "round": "r766/r767", "generated_at": NOW, "status": "all_independent_containers_human_confirmed_no_ai_unreviewed",
          "title": "A3对象GT v5：Batch B 15留7删；70个独立容器全部人工确认（未复核AI=0）",
          "protection": {"immutable_history": ["a3_object_gt_v2.json", "a3_object_gt_v3_ai_boxes.json", "a3_object_gt_v4.json", "a3_labeling_filled_r763_backup.csv", "a3_labeling_filled_r765_backup.csv"], "old_object_gt": 77, "old_gt235": 235, "old_v4_kept": True},
          "user_quotes": {"batch_B": RAW_B, "H1": RAW_H1, "H2": RAW_H2, "heat": RAW_HEAT}, "user_confirmed_at": NOW,
          "summary": {"images": len(per_image), "confirmed_original_proposals": n_conf, "human_confirmed_ai_boxes": n_hc, "confirmed_independent_total": n_conf + n_hc, "remaining_ai_missing_boxes": n_rem, "rejected_total": n_rej,
                      "rejected_from_A1_A10": 8, "rejected_from_BatchB": 7, "gt_object_total": n_gt, "gt_container_count_csv": 228, "old_v4_total": 77, "delta_from_v4": -7,
                      "confirmed_by_origin": {"human_drawn_proposals": 36, "kimi_ai_reviewed_proposals": 17, "human_confirmed_ai_bbox": n_hc},
                      "composition": {"human_drawn": 36, "kimi_reviewed": 17, "user_confirmed_ai_bbox": n_hc}, "needs_review_remaining": 0},
          "accepted_B_boxes": all_keep, "rejected_B_boxes": all_reject, "summary_by_image": [{"contact_index": x["contact_index"], "old_v4_gt": x["old_expected_gt_v4"], "new_gt": x["expected_gt"], "confirmed_original": x["confirmed_count"], "human_confirmed_ai": x["human_confirmed_ai_count"], "remaining_ai": x["remaining_ai_missing_count"], "rejected": x["rejected_count"]} for x in per_image],
          "use_guidance": ["All 70 independent containers are human-confirmed in independence: 36 human-drawn boxes + 17 Kimi-reviewed boxes + 17 user-confirmed AI-bbox (A3,A6 +15 Batch B).", "Box coordinates for the 34 non-human-drawn boxes (17 Kimi-reviewed +17 user-confirmed AI) remain AI estimates; only independence is human-confirmed.", "No unreviewed AI missing boxes remain; 15 proposals rejected by user (8 A1-A10 +7 Batch B).", "Still post-hoc dev 17-image object GT; no independent test/mAP; not acceptance."],
          "caveats": ["70 = human-confirmed independent containers; bbox provenance mixed (36 human-drawn, 17 Kimi reviewed, 17 user-confirmed AI).", "Old GT85/77/243/235 kept in history; old reports historical; no independent test."],
          "per_image": per_image}
    (F / "a3_object_gt_v5.json").write_text(json.dumps(v5, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- heat GT v2 ----
    codes = [f"T{i}" for i in range(1, 11)]; idx = 0; heat_by = {}
    for im in heatki["per_image"]:
        arr = []
        for hs in im["heat_sources"]:
            arr.append({"code": codes[idx], "xyxy": [float(v) for v in hs["bbox_xyxy"]], "type": hs.get("type"), "description": hs.get("description"), "kimi_active": hs.get("active"), "confidence": hs.get("confidence"), "bbox_xyxy_estimated": hs.get("bbox_xyxy_estimated", True)}); idx += 1
        heat_by[im["contact_index"]] = {"image": im["image"], "width": im.get("width"), "height": im.get("height"), "items": arr}
    assert idx == 10 and len(heat_by) == 8
    active_old = {r["contact_index"]: r["active_heat_visible"] for r in old_rows}
    heat_imgs = []
    for ci, hb in heat_by.items():
        its = hb["items"]
        if ci == "#43":
            t8 = next(x for x in its if x["code"] == "T8"); t9 = next(x for x in its if x["code"] == "T9"); t10 = next(x for x in its if x["code"] == "T10")
            union = [min(t9["xyxy"][0], t10["xyxy"][0]), min(t9["xyxy"][1], t10["xyxy"][1]), max(t9["xyxy"][2], t10["xyxy"][2]), max(t9["xyxy"][3], t10["xyxy"][3])]
            objs = [{"obj_code": "T8", "source_codes": ["T8"], "xyxy": t8["xyxy"], "type": t8.get("type"), "description": t8.get("description"), "bbox_origin": "kimi_ai_estimate_human_confirmed", "human_confirmed_heat": True, "kimi_active_box": t8.get("kimi_active")},
                    {"obj_code": "T9+T10", "source_codes": ["T9", "T10"], "xyxy": union, "source_bboxes": {"T9": t9["xyxy"], "T10": t10["xyxy"]}, "type": "same instrument disassembled (T9+T10 merged)", "description": "T9 and T10 are one instrument split into two parts; merged per user r766", "bbox_origin": "kimi_ai_estimate_union_human_confirmed", "human_confirmed_heat": True, "merge_note": "user: 9和10是同一个仪器被拆开了，他两个合并一下", "kimi_active_box": {"T9": t9.get("kimi_active"), "T10": t10.get("kimi_active")}}]
        else:
            assert len(its) == 1
            o = its[0]; objs = [{"obj_code": o["code"], "source_codes": [o["code"]], "xyxy": o["xyxy"], "type": o.get("type"), "description": o.get("description"), "bbox_origin": "kimi_ai_estimate_human_confirmed", "human_confirmed_heat": True, "kimi_active_box": o.get("kimi_active")}]
        active = active_old[ci].strip().lower() == "true"
        heat_imgs.append({"contact_index": ci, "image": hb["image"], "heat_count_gt_v2": len(objs), "old_heat_count": len(its), "heat_objects": objs, "active_inherited_from_csv": active, "active_user_confirmed": False, "active_note": "user r766 said all are heat sources; active yes/no not answered -> inherited from CSV old active (only #08,#43 true); ask user to confirm"})
    assert sum(x["heat_count_gt_v2"] for x in heat_imgs) == 9 and len(heat_imgs) == 8
    heatv2 = {"schema": "a3-heat-gt-v2-human-r766-v1", "generated_at": NOW, "status": "human_heat_boxes_confirmed_merge_T9_T10; active_inherited_unconfirmed",
              "user_quote": RAW_HEAT, "summary": {"images": 8, "heat_objects_total": 9, "old_heat_total": 10, "delta": -1, "t1_t8_confirmed": 8, "T9_T10_merged_into_one": True, "per_image_heat_counts": {x["contact_index"]: x["heat_count_gt_v2"] for x in heat_imgs}, "active_true_inherited": [x["contact_index"] for x in heat_imgs if x["active_inherited_from_csv"]], "active_user_confirmed": False, "bbox_origin": "Kimi AI estimates; human confirmed all as heat sources; T9+T10 union"},
              "active_caveat": "User r766: '这十个全部都是热源...' but did not answer active yes/no; active kept from old CSV (only #08,#43 true; rest false). Flag active_user_confirmed=false; ask user.",
              "caveats": ["Human confirmed heat-object boxes/merge; bbox coordinates remain Kimi AI estimates.", "T9+T10 merged into one object with union bbox; source boxes preserved; #43 3->2.", "Active labels inherited, not re-confirmed; not acceptance."], "per_image": heat_imgs}
    (F / "a3_heat_gt_v2_human_r766.json").write_text(json.dumps(heatv2, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- CSV update ----
    new_rows = [dict(r) for r in old_rows]
    cont_new = {x["contact_index"]: x["expected_gt"] for x in per_image}
    changed = []
    for r in new_rows:
        ci = r["contact_index"]; oldc = r["container_count_gt"]; oldh = r["heat_source_count_gt"]; olds = r["annotation_status"]
        if ci in ("#37", "#22", "#01", "#39", "#17"):
            assert int(oldc) == v4["per_image"][next(i for i, x in enumerate(v4["per_image"]) if x["contact_index"] == ci)]["expected_gt"]
            r["container_count_gt"] = str(cont_new[ci]); r["annotation_status"] = "human_wechat_r766_lowconf_review"
            changed.append({"contact_index": ci, "old_container_count": int(oldc), "new_container_count": cont_new[ci], "old_status": olds, "new_status": r["annotation_status"]})
        if ci == "#43":
            r["heat_source_count_gt"] = "2"; changed.append({"contact_index": "#43", "old_heat_count": int(oldh), "new_heat_count": 2, "old_status": olds, "new_status": olds})
    # apply heat counts for other images? unchanged (1 each)
    tmp = CSV.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\r\n"); w.writeheader(); w.writerows(new_rows)
    tmp.replace(CSV)
    new2 = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    assert len(new2) == 45 and len(fields) == 14
    assert sum(int(r["container_count_gt"]) for r in new2 if r["container_count_gt"].strip().isdigit()) == 228
    assert sum(int(r["heat_source_count_gt"]) for r in new2 if r["heat_source_count_gt"].strip().isdigit()) == 9
    diff_rows = [i for i, (a, b) in enumerate(zip(old_rows, new2)) if a != b]
    assert len(diff_rows) == 6, len(diff_rows)
    for i in diff_rows:
        ch = [k for k in fields if old_rows[i][k] != new2[i][k]]
        assert set(ch) <= {"container_count_gt", "annotation_status", "heat_source_count_gt"}, ch
    # B confirmation record
    bconf = {"schema": "a3-lowconf-human-confirmation-r767-batchB-v1", "generated_at": NOW, "user_quote": RAW_B, "batch": "B", "n_reviewed": 22, "keep": 15, "remove": 7, "items": []}
    for i in range(1, 23):
        it = bcode[f"B{i}"]; bconf["items"].append({"code": f"B{i}", "contact_index": it["contact_index"], "box_id": it["box_id"], "xyxy": it["xyxy"], "confidence": it["confidence"], "container_certainty": it["container_certainty"], "description": it.get("description"), "user_verdict": "keep" if i in KEEP_B else "remove", "applied": True})
    (F / "a3_lowconf_human_confirmation_r767.json").write_text(json.dumps(bconf, ensure_ascii=False, indent=2), encoding="utf-8")
    hconf = {"schema": "a3-heat-human-confirmation-r766-v1", "generated_at": NOW, "user_quote": RAW_HEAT, "n_boxes_confirmed": 10, "merged": [{"codes": ["T9", "T10"], "merge_into": "T9+T10", "contact_index": "#43", "source_bboxes": {"T9": [324.0, 190.0, 375.0, 338.0], "T10": [369.0, 190.0, 415.0, 338.0]}, "union_xyxy": [324.0, 190.0, 415.0, 338.0], "reason": "user: 9和10是同一个仪器被拆开了，他两个合并一下"}], "active_user_confirmed": False, "active_inherited_from_csv": True, "per_image_heat_counts": {x["contact_index"]: x["heat_count_gt_v2"] for x in heat_imgs}}
    (F / "a3_heat_human_confirmation_r766.json").write_text(json.dumps(hconf, ensure_ascii=False, indent=2), encoding="utf-8")
    # md reports
    md = ["# 对象GT v5 + A3容器GT 228 + 热源GT v2（用户r766/r767）", "", f"- 用户原话：`{RAW_B}`；`{RAW_HEAT}`。", f"- **A3容器GT 235→228**（#37 3→2、#22 9→8、#01 7→6、#39 11→9、#17 8→6；#36 5不变；其余不变）；37数值行sum228。", f"- **对象GT v5=70**：原确认53（人画36+Kimi复核17）+用户确认AI框17（A3,A6+B15个）；未复核AI=0；累计否决15（A1–A10中8+B中7）；bbox未改。", "- 逐图：", "| 图 | v4 GT | v5 GT | 原确认 | 人工确认AI | 余AI | 否决 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for x in v5["summary_by_image"]:
        md.append(f"| {x['contact_index']} | {x['old_v4_gt']} | {x['new_gt']} | {x['confirmed_original']} | {x['human_confirmed_ai']} | {x['remaining_ai']} | {x['rejected']} |")
    md += ["", "- **热源GT v2=9**（8图）：T1–T8确认；**T9+T10合并为1个**（#43 3→2；bbox union [324,190,415,338]）；旧热源10保留历史；Kimi bbox原坐标保留。", "- **active**：用户未明确回答→保留旧CSV（仅#08/#43=true），flag active_user_confirmed=false；待用户确认。", "- 旧CSV备份`a3_labeling_filled_r765_backup.csv`（235/heat10）；旧v4/GT235保留；非验收/无独立test。"]
    (F / "a3_object_gt_v5.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    hm = ["# 热源GT v2（用户r766确认；T9+T10合并）", "", f"- 用户原话：`{RAW_HEAT}`。", "- 8图/9热源：T1–T8各1；#43=T8 + merged(T9,T10)共2；总热源10→9。", "- T9 [324,190,375,338] + T10 [369,190,415,338] → union [324,190,415,338]；原两框保留。", "- bbox仍Kimi AI估计（人工确认热源身份/合并，不是人画框）；active未答→沿用旧CSV（#08/#43 true）；非验收。", "", "| 图 | 热源数v2 | 旧 | active(旧,未再确认) |", "|---|---:|---:|---|"]
    for x in heat_imgs:
        hm.append(f"| {x['contact_index']} | {x['heat_count_gt_v2']} | {x['old_heat_count']} | {x['active_inherited_from_csv']} |")
    (F / "a3_heat_gt_v2_human_r766.md").write_text("\n".join(hm) + "\n", encoding="utf-8")
    print(json.dumps({"csv": {"container_old": 235, "container_new": 228, "heat_old": 10, "heat_new": 9, "changed": changed}, "object_gt": v5["summary"], "heat": {"per_image": heatv2["summary"]["per_image_heat_counts"], "total": 9}, "backup": BACKUP.name}, ensure_ascii=False))


if __name__ == "__main__":
    main()

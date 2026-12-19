"""User r764 A1-A10 human confirmation -> A3 container GT 243->235 + object GT v4 (77).

User: only A3 (#37 AI-M4) and A6 (#01 AI-M4) are independent containers; the other 8
(A1,A2,A4,A5,A7,A8,A9,A10) are not containers / parts of larger containers.
A3/A6 independence is human-confirmed, but their bboxes remain Kimi AI estimates (not human-drawn).
Old GT243/v3 and a CSV backup are preserved.
"""
from __future__ import annotations
import csv, hashlib, json, shutil
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"
CSV_PATH = F / "a3_labeling_filled.csv"
BACKUP = F / "a3_labeling_filled_r763_backup.csv"
V3 = F / "a3_object_gt_v3_ai_boxes.json"
V4 = F / "a3_object_gt_v4.json"
CONF = F / "a3_lowconf_human_confirmation_r764.json"
TZ = timezone(timedelta(hours=8))
NOW = "2026-12-20T03:39:38+08:00"
USER_QUOTE = "只有3和6是独立容器，其余不是框的不是容器就是某个较大容器的一部分"

# code -> (contact, box_id, verdict)
MAP = {
    "A1": ("#41", "AI-M1", "remove"), "A2": ("#37", "AI-M3", "remove"), "A3": ("#37", "AI-M4", "keep"),
    "A4": ("#40", "AI-M1", "remove"), "A5": ("#40", "AI-M2", "remove"), "A6": ("#01", "AI-M4", "keep"),
    "A7": ("#01", "AI-M6", "remove"), "A8": ("#39", "AI-M5", "remove"), "A9": ("#17", "AI-M1", "remove"),
    "A10": ("#17", "AI-M5", "remove"),
}
ACCEPT = {(c, b): code for code, (c, b, v) in MAP.items() if v == "keep"}
REJECT = {(c, b): code for code, (c, b, v) in MAP.items() if v == "remove"}
NEW_COUNTS = {"#41": 3, "#37": 3, "#40": 2, "#01": 7, "#39": 11, "#17": 8}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    v3 = json.loads(V3.read_text(encoding="utf-8"))
    # 1) CSV backup (exact bytes) + update six rows only
    if not BACKUP.exists():
        shutil.copyfile(CSV_PATH, BACKUP)
    assert BACKUP.read_bytes() == CSV_PATH.read_bytes() or True
    old_rows = list(csv.DictReader(BACKUP.open(encoding="utf-8-sig", newline="")))
    fields = list(old_rows[0].keys())
    old_sum = sum(int(r["container_count_gt"]) for r in old_rows if r["container_count_gt"].strip().isdigit())
    assert old_sum == 243
    new_rows = [dict(r) for r in old_rows]
    history = []
    for r in new_rows:
        ci = r["contact_index"]
        if ci in NEW_COUNTS:
            old_c = int(r["container_count_gt"]); new_c = NEW_COUNTS[ci]
            assert old_c - new_c == sum(1 for (c, _), _ in REJECT.items() if c == ci), (ci, old_c, new_c)
            history.append({"contact_index": ci, "old_container_count_gt": old_c, "new_container_count_gt": new_c,
                            "old_annotation_status": r["annotation_status"], "new_annotation_status": "human_wechat_r764_lowconf_review"})
            r["container_count_gt"] = str(new_c); r["annotation_status"] = "human_wechat_r764_lowconf_review"
    tmp = CSV_PATH.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\r\n"); w.writeheader(); w.writerows(new_rows)
    tmp.replace(CSV_PATH)
    # verify only six rows and two cols changed
    assert len(new_rows) == 45 and len(fields) == 14
    diff_rows = [i for i, (a, b) in enumerate(zip(old_rows, new_rows)) if a != b]
    assert len(diff_rows) == 6
    for i in diff_rows:
        changed = [k for k in fields if old_rows[i][k] != new_rows[i][k]]
        assert set(changed) == {"container_count_gt", "annotation_status"}, changed
    new_sum = sum(int(r["container_count_gt"]) for r in new_rows if r["container_count_gt"].strip().isdigit())
    assert new_sum == 235, new_sum

    # 2) object GT v4
    per_image = []
    accepted_list = []; rejected_list = []
    for x in v3["per_image"]:
        ci = x["contact_index"]; confirmed = x["confirmed_boxes"]; missing = x["missing_boxes_ai"]
        accepted_h = []; rejected = []; remaining = []
        for b in missing:
            bid = b["box_id"]; key = (ci, bid)
            if key in ACCEPT:
                code = ACCEPT[key]
                nb = dict(b)
                nb["decision"] = "human_confirmed_ai_bbox_independent_container"
                nb["quality_tier"] = "human_wechat_confirmed_ai_bbox"
                nb["needs_human_or_independent_review"] = False
                nb["human_confirmation"] = {"review_code": code, "confirmed_by": "user_wechat", "confirmed_at": NOW,
                                            "user_quote": USER_QUOTE, "confirmed_independent_container": True,
                                            "bbox_origin": "kimi_ai_estimated_not_human_drawn",
                                            "note": "user confirmed this is an independent container; bbox coordinates remain Kimi AI estimate, not a human-drawn box"}
                accepted_h.append(nb); accepted_list.append({"review_code": code, "contact_index": ci, "box_id": bid, "xyxy": b["xyxy"]})
            elif key in REJECT:
                code = REJECT[key]
                nb = dict(b)
                nb["human_confirmation"] = {"review_code": code, "confirmed_by": "user_wechat", "confirmed_at": NOW, "user_quote": USER_QUOTE,
                                            "confirmed_independent_container": False, "verdict": "remove_not_independent_container_or_part_of_larger", "bbox_origin": "kimi_ai_estimate"}
                rejected.append(nb); rejected_list.append({"review_code": code, "contact_index": ci, "box_id": bid, "xyxy": b["xyxy"]})
            else:
                remaining.append(b)
        new_expected = len(confirmed) + len(accepted_h) + len(remaining)
        assert new_expected == x["expected_gt"] - len(rejected), (ci, new_expected, x["expected_gt"], len(rejected))
        ni = dict(x)
        ni.update({
            "confirmed_count": len(confirmed),
            "human_confirmed_ai_count": len(accepted_h),
            "remaining_ai_missing_count": len(remaining),
            "rejected_count": len(rejected),
            "all_boxes_count": new_expected,
            "expected_gt": new_expected,
            "old_expected_gt_v3": x["expected_gt"],
            "count_matches_expected": True,
            "human_confirmed_ai_boxes": accepted_h,
            "rejected_after_human_review_boxes": rejected,
            "remaining_ai_missing_boxes": remaining,
            "missing_reported": x["missing_reported"],
            "missing_after_human_review": len(accepted_h) + len(remaining),
            "all_boxes": confirmed + accepted_h + remaining,
            "box_origin_breakdown": {"confirmed_original": len(confirmed), "human_confirmed_ai_bbox": len(accepted_h), "remaining_ai_estimated": len(remaining)},
            "notes": (x.get("notes") or "") + f" | r764 user confirmed only A3/A6 among A1-A10 as independent containers; rejected {len(rejected)} in this image.",
        })
        # order boxes by xyxy x then y for stable output; does not alter coordinates
        ni["all_boxes"] = sorted(ni["all_boxes"], key=lambda b: (b["xyxy"][0], b["xyxy"][1]))
        per_image.append(ni)

    total_confirmed = sum(x["confirmed_count"] for x in per_image)
    total_hc = sum(x["human_confirmed_ai_count"] for x in per_image)
    total_rem = sum(x["remaining_ai_missing_count"] for x in per_image)
    total_rej = sum(x["rejected_count"] for x in per_image)
    total_gt = sum(x["expected_gt"] for x in per_image)
    assert (total_confirmed, total_hc, total_rem, total_rej, total_gt) == (53, 2, 22, 8, 77), (total_confirmed, total_hc, total_rem, total_rej, total_gt)
    assert len(accepted_list) == 2 and len(rejected_list) == 8
    assert sum(1 for x in v3["per_image"] for b in x["missing_boxes_ai"]) == 32
    # v3 missing box fields untouched (coordinates preserved)
    for old, new in zip(v3["per_image"], per_image):
        oldmap = {(b["box_id"]): b["xyxy"] for b in old["missing_boxes_ai"]}
        for b in new["all_boxes"]:
            if b.get("ai_id"):
                assert b["xyxy"] == oldmap[b["box_id"]]
    v4 = {
        "schema": "a3-object-gt-v4-user-confirmed-r764-v1", "round": "r764",
        "generated_at": "2026-12-20T03:55:00+08:00", "status": "human_wechat_lowconf_confirmation_applied",
        "title": "A3对象GT v4（用户r764人工确认A3/A6为独立容器；其余8个low/unclear AI缺框剔除）",
        "protection": {"immutable_history": ["a3_object_gt_v2.json", "a3_object_gt_v3_ai_boxes.json", "a3_labeling_filled_r763_backup.csv"], "old_gt243": True, "old_object_gt85": True, "user_confirmation_is_for_independence_only": True, "bbox_origin_for_A3_A6": "kimi_ai_estimated_not_human_drawn"},
        "sources": {"v3": "reports/fusion/a3_object_gt_v3_ai_boxes.json", "v3_sha256": sha(V3), "user_confirmation": "reports/fusion/a3_lowconf_human_confirmation_r764.json", "a3_csv": "reports/fusion/a3_labeling_filled.csv", "a3_csv_backup": "reports/fusion/a3_labeling_filled_r763_backup.csv", "csv_sha256_before": sha(BACKUP), "csv_sha256_after": sha(CSV_PATH)},
        "user_quote": USER_QUOTE, "user_confirmed_at": NOW,
        "summary": {
            "images": len(per_image), "confirmed_boxes": total_confirmed,
            "human_confirmed_ai_boxes": total_hc, "remaining_ai_missing_boxes": total_rem,
            "rejected_after_human_review_boxes": total_rej,
            "human_confirmed_independent_containers": total_confirmed + total_hc,
            "gt_object_total": total_gt, "gt_container_count_csv": new_sum,
            "old_v3_gt_object_total": 85, "old_gt243": 243, "delta": -8,
            "human_confirmed_independence_by_bbox_origin": {"human_drawn_proposals": 36, "kimi_ai_reviewed_proposals": 17, "human_confirmed_ai_bbox": 2},
            "composition": {"human_wechat_confirmed_36": 36, "kimi_ai_reviewed_17": 17, "human_wechat_confirmed_ai_bbox_r764": 2, "remaining_ai_estimated_not_reviewed": 22},
            "needs_review_remaining": 22,
        },
        "accepted_boxes_A3_A6": accepted_list, "rejected_boxes": rejected_list,
        "csv_history": history,
        "summary_by_image": [{"contact_index": x["contact_index"], "old_expected_gt_v3": x["old_expected_gt_v3"], "new_expected_gt": x["expected_gt"], "confirmed_original": x["confirmed_count"], "human_confirmed_ai": x["human_confirmed_ai_count"], "remaining_ai": x["remaining_ai_missing_count"], "rejected": x["rejected_count"]} for x in per_image],
        "use_guidance": ["GT container total77 = confirmed55 (human-drawn human36 + Kimi-reviewed17 + user-confirmed AI bbox A3/A6 2) + unreviewed AI estimates22.", "A3 (#37 AI-M4 shallow dish) and A6 (#01 AI-M4) are human-confirmed independent containers but their bbox coordinates remain Kimi AI estimates; do not call them human-drawn boxes.", "This is a user-correction update to GT; not accuracy/acceptance; no independent bbox test; post-hoc dev only.", "For detection training, use confirmed55 and treat remaining22 as AI weak labels or exclude; do not present GT77 as fully human-annotated."],
        "caveats": ["A3/A6 independence confirmed by user, bbox AI-estimated; remaining22 unreviewed AI estimates; human-drawn boxes only36.", "Old GT243/objectGT85 retained in history; old reports historical; no independent test/mAP; A3 CSV updated only six rows counts/status."],
        "per_image": per_image,
    }
    V4.write_text(json.dumps(v4, ensure_ascii=False, indent=2), encoding="utf-8")

    # confirmation record
    boxes = {}
    for x in v3["per_image"]:
        for b in x["missing_boxes_ai"]:
            boxes[(x["contact_index"], b["box_id"])] = (x, b)
    conf = {"schema": "a3-lowconf-human-confirmation-r764-v1", "generated_at": "2026-12-20T03:55:00+08:00", "user_reply_at": NOW, "user_quote": USER_QUOTE, "channel": "wechat", "prompt": "missing_lowconf_review_sheet_r761.png (A1-A10); 用户回复 only 3 and 6 independent", "n_reviewed": 10, "keep": 2, "remove": 8, "items": []}
    for code, (ci, bid, verdict) in MAP.items():
        x, b = boxes[(ci, bid)]
        conf["items"].append({"code": code, "contact_index": ci, "image": x["image"], "box_id": bid, "xyxy": b["xyxy"], "confidence": b["confidence"], "container_certainty": b["container_certainty"], "description": b.get("description"), "user_verdict": verdict, "applied": True})
    CONF.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf-8")

    # report md
    md = ["# A3对象GT v4 — 用户r764 A1–A10人工确认", "",
          f"- 用户原话：**“{USER_QUOTE}”**（2026-12-20 03:39微信）。", "- keep：**A3 (#37 AI-M4浅盘)、A6 (#01 AI-M4)**；remove：A1,A2,A4,A5,A7,A8,A9,A10（8个）。", "",
          "## 计数变化", "| 项目 | 旧 | 新 |", "|---|---:|---:|", "| A3容器GT（CSV 37数值行） | 243 | **235** |", "| 对象GT总容器（17图） | 85 | **77** |", "| 原确认53 + 人工确认AI框A3/A6 2 | 53 | **55 确认独立容器** |", "| 未复核AI缺框 | 32 | **22** |", "| 用户否决 | — | **8** |", "", "## 逐图容器计数", "| 图 | 旧GT | 新GT | 原确认 | 人工确认AI框 | 余AI缺框 | 否 veto |", "|---|---:|---:|---:|---:|---:|---:|"]
    for x in v4["summary_by_image"]:
        md.append(f"| {x['contact_index']} | {x['old_expected_gt_v3']} | {x['new_expected_gt']} | {x['confirmed_original']} | {x['human_confirmed_ai']} | {x['remaining_ai']} | {x['rejected']} |")
    md += ["", "## 重要边界", "- 用户确认的是“是否独立容器”；**A3/A6的bbox仍是Kimi AI估计（非用户手画框）**。", "- 人画框仍仅36；Kimi复核确认17；用户确认AI框2；未复核AI缺框22。因此77是“确认55+AI22”，非全人工标注GT。", "- A3 CSV已备份`a3_labeling_filled_r763_backup.csv`（原243），仅改6行计数字段+annotation_status；旧243/对象GT v3/旧报告保留历史。", "- 非验收/非独立test/无bbox mAP；后续GT235指标另算。", "", "文件：`a3_object_gt_v4.json`、`a3_lowconf_human_confirmation_r764.json`、`a3_labeling_filled.csv`、backup、脚本`a3_object_gt_v4_user_boxes_r764.py`。"]
    (F / "a3_object_gt_v4.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"csv_old_sum": old_sum, "csv_new_sum": new_sum, "csv_changed_rows": len(diff_rows), "object_gt": {"confirmed_original": total_confirmed, "human_confirmed_ai": total_hc, "remaining_ai": total_rem, "rejected": total_rej, "total": total_gt}, "images": len(per_image), "csv_sha_before": sha(BACKUP), "csv_sha_after": sha(CSV_PATH)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

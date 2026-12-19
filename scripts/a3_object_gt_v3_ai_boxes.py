"""Build object-GT v3 AI-weak-box edition (17 images, 85 boxes = 53 confirmed + 32 AI-estimated missing).

AI WEAK LABELS ONLY: the 32 missing boxes are Kimi visual estimates, not human-drawn or
human-confirmed GT. Never use this file for independent-test / mAP / acceptance claims.
Reads only existing v2/Kimi reports; writes only its own JSON/MD; never mutates inputs.
"""
from __future__ import annotations
import json, math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports" / "fusion"


def iou(a, b):
    ax1, ay1, ax2, ay2 = map(float, a)
    bx1, by1, bx2, by2 = map(float, b)
    ix1, iy1, ix2, iy2 = max(ax1, bx1), max(ay1, by1), min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    ua = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1) + max(0.0, bx2 - bx1) * max(0.0, by2 - by1) - inter
    return inter / ua if ua > 0 else 0.0


def main():
    v2 = json.loads((F / "a3_object_gt_v2.json").read_text(encoding="utf-8"))
    h12 = json.loads((F / "kimi_missing_bboxes_human12_r749.json").read_text(encoding="utf-8"))
    k5 = json.loads((F / "kimi_missing_bboxes_kimi5_r749.json").read_text(encoding="utf-8"))
    ai_by_ci = {}
    for route, d in (("human12", h12), ("kimi5", k5)):
        for it in d["per_image"]:
            ai_by_ci[it["contact_index"]] = (route, it)

    per_image = []
    all_boxes = []
    for im in v2["per_image"]:
        ci = im["contact_index"]
        confirmed = []
        for b in im.get("confirmed_boxes", []):
            prov = b.get("provenance") or im.get("provenance") or ""
            confirmed.append({
                "box_id": b.get("box_id"), "xyxy": b.get("xyxy"), "source": "confirmed",
                "origin": "confirmed_human_or_kimi_ai_reviewed", "provenance": prov,
                "decision": b.get("decision", "confirmed"), "conf": b.get("conf"), "cls": b.get("cls"),
                "sources": b.get("sources"), "v2_box_ids": b.get("v2_box_ids"),
                "user_object_type": b.get("user_object_type"), "ai_update": b.get("ai_update"),
            })
        route, ai_item = ai_by_ci.get(ci, (None, {"missing_objects": [], "width": None, "height": None, "notes": ""}))
        missing_ai = []
        for m in ai_item.get("missing_objects", []):
            x1, y1, x2, y2 = map(float, m["bbox_xyxy"])
            missing_ai.append({
                "box_id": f"AI-{m['id']}", "ai_id": m["id"], "xyxy": [x1, y1, x2, y2],
                "source": "ai_estimated_missing", "origin": "ai_estimated_not_human_gt",
                "source_route": route, "provenance": "kimi_k3.1_pro_ai_estimate_not_human_gt",
                "decision": "ai_estimated_missing", "confidence": m.get("confidence"),
                "container_certainty": m.get("container_certainty"),
                "description": m.get("description"), "type": m.get("type"), "evidence": m.get("evidence"),
            })
        boxes = confirmed + missing_ai
        # overlap diagnostics (do not drop anything)
        overlaps = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                v = iou(boxes[i]["xyxy"], boxes[j]["xyxy"])
                if v > 0.05:
                    overlaps.append({"a": boxes[i]["box_id"], "b": boxes[j]["box_id"], "iou": round(v, 4),
                                     "kind": "+".join(sorted([boxes[i]["source"], boxes[j]["source"]]))})
        overlaps.sort(key=lambda x: -x["iou"])
        # quality tiers
        for b in boxes:
            if b["source"] == "confirmed":
                b["quality_tier"] = "confirmed"
            elif b.get("confidence") == "high" and b.get("container_certainty") == "yes":
                b["quality_tier"] = "ai_high_yes"
            elif b.get("confidence") == "med" and b.get("container_certainty") == "yes":
                b["quality_tier"] = "ai_med_yes"
            elif b.get("container_certainty") == "unclear" or b.get("confidence") == "low":
                b["quality_tier"] = "ai_needs_human_review"
            else:
                b["quality_tier"] = "ai_other"
            b["needs_human_or_independent_review"] = b["source"] == "ai_estimated_missing" and b["quality_tier"] == "ai_needs_human_review"
            all_boxes.append(b)
        per_image.append({
            "contact_index": ci, "image": im.get("image"), "image_path": im.get("image_path"),
            "provenance_group": "human_only_12" if im.get("review_group") == "human_only_12" else "kimi_reviewed_5",
            "confirmed_count": len(confirmed), "missing_reported": im.get("missing_reported"),
            "ai_estimated_missing_count": len(missing_ai),
            "all_boxes_count": len(boxes), "expected_gt": im.get("implied_container_count") or im.get("new_gt"),
            "count_matches_expected": len(boxes) == (im.get("implied_container_count") or im.get("new_gt")),
            "missing_route": route, "width": ai_item.get("width"), "height": ai_item.get("height"),
            "confirmed_boxes": confirmed, "missing_boxes_ai": missing_ai,
            "overlaps_iou_gt_0.05": overlaps,
            "notes": im.get("notes"), "ai_missing_notes": ai_item.get("notes"),
        })

    confirmed_all = [b for b in all_boxes if b["source"] == "confirmed"]
    ai_all = [b for b in all_boxes if b["source"] == "ai_estimated_missing"]
    by_prov = Counter(b["provenance"] for b in confirmed_all)
    by_route = Counter(b["source_route"] for b in ai_all)
    conf_ai = Counter(b.get("confidence") for b in ai_all)
    cert_ai = Counter(b.get("container_certainty") for b in ai_all)
    tiers = Counter(b["quality_tier"] for b in all_boxes)
    needs_review = [b for b in all_boxes if b.get("needs_human_or_independent_review")]
    overlap_pairs = [{"contact_index": im["contact_index"], **o} for im in per_image for o in im["overlaps_iou_gt_0.05"]]
    count_mismatch = [im["contact_index"] for im in per_image if not im["count_matches_expected"]]

    summary = {
        "images": len(per_image), "confirmed_boxes": len(confirmed_all), "ai_estimated_missing_boxes": len(ai_all),
        "total_boxes_all": len(all_boxes), "gt_object_total": sum((im.get("expected_gt") or 0) for im in per_image),
        "composition": {"human_wechat_confirmed": by_prov.get("human_wechat", 0), "other_confirmed_provenance": {k: v for k, v in by_prov.items() if k != "human_wechat"},
                        "ai_estimated_human12_route": by_route.get("human12", 0), "ai_estimated_kimi5_route": by_route.get("kimi5", 0)},
        "ai_estimated_confidence": dict(conf_ai), "ai_container_certainty": dict(cert_ai),
        "quality_tiers": dict(tiers), "needs_human_or_independent_review_count": len(needs_review),
        "needs_review_ids": [{"contact_index": im["contact_index"], "box_id": b["box_id"], "confidence": b.get("confidence"), "container_certainty": b.get("container_certainty")}
                             for im in per_image for b in im["missing_boxes_ai"] if b["quality_tier"] == "ai_needs_human_review"],
        "count_matches_expected_all": len(count_mismatch) == 0, "count_mismatch_images": count_mismatch,
        "overlap_pairs_iou_gt_0.05": overlap_pairs,
        "confirmed_only": {"images": len(per_image), "boxes": len(confirmed_all), "note": "53 confirmed (36 human_wechat + 17 Kimi-AI-reviewed); still not a clean independent test; V2-proposal acceptance circular"},
        "ai_box_complete": {"images": len(per_image), "boxes": len(all_boxes), "note": "85 boxes = 53 confirmed + 32 Kimi AI estimates; weak labels only; NOT human GT, NOT acceptance/test"},
        "not_human_gt": True, "ai_weak_labels": True, "not_acceptance": True, "evaluation_ready": False,
    }
    payload = {
        "schema": "a3-object-gt-v3-ai-weak-boxes-v1", "round": "r750", "generated_at": "2026-12-20T00:30:00+08:00",
        "status": "ai_weak_label_annotation_candidate_only", "title": "对象GT v3 AI弱标注版：53确认框 + 32 AI估计missing框 = 85框/17图",
        "protection": "AI weak labels, not human GT; do not use for independent test/mAP/acceptance; do not overwrite v2/CSV/gold.",
        "sources": ["a3_object_gt_v2.json", "kimi_missing_bboxes_human12_r749.json", "kimi_missing_bboxes_kimi5_r749.json"],
        "summary": summary,
        "use_guidance": {
            "confirmed_only": "17 imgs / 53 boxes (36 human-confirmed +17 Kimi-AI-reviewed). Still small, non-random, V2-proposal circular; dev-only.",
            "ai_box_complete": "17 imgs / 85 boxes including 32 Kimi-estimated missing boxes; weak pretraining/candidate generation only; not independent test/mAP/acceptance.",
            "must_review": "All AI-estimated missing boxes require human or independent visual confirmation; especially low/unclear tier.",
            "forbidden": "Do not describe 85 boxes as human GT; do not use for independent mAP>=90%/miss<10% acceptance; do not write into gold/blind.",
        },
        "caveats": [
            "32 missing boxes are Kimi K3.1 Pro AI estimates (not human-drawn/confirmed); some are low confidence or container-certainty unclear.",
            "Kimi-visual-review missing counts themselves are uncertain (#41 missing1 unconfirmed; #37 M3/M4 taxonomy; #40 two low/unclear; #01 M4/M6; #39 M5; #17 M1/M5).",
            "Confirmed 53 includes 17 Kimi-AI-reviewed accepted V2 proposals; V2-proposal acceptance circular for V2 evaluation; not a random sample.",
            "Overlap diagnostics are informational only; overlapping boxes are not auto-merged/dropped.",
            "No independent-test/mAP/acceptance; object GT v2 and A3 CSV untouched.",
        ],
        "summary_by_image": [{"contact_index": im["contact_index"], "image": im["image"], "confirmed": im["confirmed_count"], "missing_ai": im["ai_estimated_missing_count"], "total": im["all_boxes_count"], "expected_gt": im["expected_gt"]} for im in per_image],
        "needs_human_review_boxes": needs_review,
        "per_image": per_image,
    }
    (F / "a3_object_gt_v3_ai_boxes.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# 对象GT v3（AI弱标注版）：53确认框 + 32 AI估计missing框 = 85框/17图（r750）", "",
          "- **AI弱标签，非人工GT、非bbox验收、非独立test/mAP证据；不覆盖v2/CSV/gold。**",
          f"- 来源：`a3_object_gt_v2.json`（17图确认框） + `kimi_missing_bboxes_human12_r749.json`（13） + `kimi_missing_bboxes_kimi5_r749.json`（19）。",
          f"- 汇总：**17图；确认53框（human-WeChat 36 + Kimi AI-reviewed确认17）+ AI估计missing 32框 = 85框**；GT对象总数仍85；缺失数一致={summary['count_matches_expected_all']}。", "",
          "## 1. 构成与质量分层", "", "| 来源 | 数量 | 性质 |", "|---|---:|---|",
          f"| human-WeChat确认 | {summary['composition']['human_wechat_confirmed']} | 人工确认（#36终局有Kimi AI更新：7→5） |",
          f"| Kimi AI-reviewed确认 | {by_prov.get('kimi_ai_reviewed', by_prov.get('kimi_k3.1_pro', '?'))} | AI复核接受（V2提案；非人工） |",
          f"| Kimi AI估计missing-human12路 | {summary['composition']['ai_estimated_human12_route']} | **AI弱框**（8 high/4 med/1 low；3 unclear） |",
          f"| Kimi AI估计missing-kimi5路 | {summary['composition']['ai_estimated_kimi5_route']} | **AI弱框**（5 high/7 med/7 low；7 unclear） |",
          f"| **合计** | **{len(all_boxes)}** | 53确认 + 32 AI弱框 |", "",
          f"- 质量层：{dict(tiers)}；**需人工/独立复核的AI框 {len(needs_review)}个**（low 或 container_certainty=unclear）。",
          f"- AI估计置信：{dict(conf_ai)}；容器确定性：{dict(cert_ai)}；重叠(IoU>0.05)诊断对：{len(overlap_pairs)}（仅信息，不自动合并/删除）。", "",
          "## 2. 逐图计数", "", "| 图 | 原图 | 确认框 | AI缺失框 | 合计 | 期望GT | 一致 |", "|---|---|---:|---:|---:|---:|---|"]
    for im in per_image:
        md.append(f"| {im['contact_index']} | {im['image']} | {im['confirmed_count']} | {im['ai_estimated_missing_count']} | {im['all_boxes_count']} | {im['expected_gt']} | {im['count_matches_expected']} |")
    md += ["", "## 3. 需人工/独立复核的AI框（low 或 uncertain）", "", "| 图 | ID | 置信 | 容器确定性 | 说明 |", "|---|---|---|---|---|"]
    for im in per_image:
        for b in im["missing_boxes_ai"]:
            if b["quality_tier"] == "ai_needs_human_review":
                md.append(f"| {im['contact_index']} | {b['box_id']} | {b.get('confidence')} | {b.get('container_certainty')} | {(b.get('description') or '')[:90]} |")
    md += ["", "## 4. 使用边界", "",
           "- `confirmed_only`：17图/53框（人工36+Kimi确认17）；仍小、非随机、V2提案接受循环，只能dev研究。",
           "- `ai_box_complete`：17图/85框（+32 AI弱框）仅可作**弱预训练/候选生成/补标候选**；**禁止**称人工GT、禁止用于独立test mAP≥90%/漏报<10%验收。",
           "- 32个AI框需人工或独立视觉复核；尤其low/unclear：见上表及 `needs_review_ids`。",
           "- 重叠诊断仅提示可能重复/遮挡，不自动删除；AI估算边界可能不准。",
           "- v2/CSV/GT243未改；本文件不改gold/blind/source auth；非验收。"]
    (F / "a3_object_gt_v3_ai_boxes.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"images": summary["images"], "confirmed": summary["confirmed_boxes"], "ai_missing": summary["ai_estimated_missing_boxes"], "total": summary["total_boxes_all"], "tiers": dict(tiers), "needs_review": len(needs_review), "overlaps": len(overlap_pairs), "by_prov": dict(by_prov), "count_mismatch": count_mismatch}, ensure_ascii=False))


if __name__ == "__main__":
    main()

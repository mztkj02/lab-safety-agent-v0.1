#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A3 human-confirmed object-level (container box) GT v1.

Inputs (read-only):
  reports/fusion/a3_bbox_human_confirmations.json
  reports/fusion/a3_bbox_proposals_v2.json
  reports/fusion/a3_labeled_lanes_43.json
  reports/fusion/a3_labeling_filled.csv

Outputs (only these two + this script):
  reports/fusion/a3_object_gt_v1.json
  reports/fusion/a3_object_gt_v1.md

Scope: 12 human-reviewed images (first8: #14,#19,#28,#42,#18,#34,#41,#45;
sheet04: #25,#37,#36,#22). Each proposal box from V2 is human-confirmed or
human-rejected; missing_reported is a human count of containers with no
proposal box. This is an object-level (box-identity) GT on a selected,
non-random post-hoc dev subset -- NOT blind, NOT bbox IoU/mAP, NOT acceptance.
No API, no model inference, no training, no edits to inputs/CSV/blind/default.
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
OUT_JSON = FUSION / "a3_object_gt_v1.json"
OUT_MD = FUSION / "a3_object_gt_v1.md"

SCHEMA = "a3-object-gt-v1-r743"
ROUND = "r743"
VERSION = "a3-object-gt-v1"

FIRST8 = ["#14", "#19", "#28", "#42", "#18", "#34", "#41", "#45"]
SHEET04 = ["#25", "#37", "#36", "#22"]
ORDER = FIRST8 + SHEET04

INPUT_FILES = (
    "a3_bbox_human_confirmations.json",
    "a3_bbox_proposals_v2.json",
    "a3_labeled_lanes_43.json",
    "a3_labeling_filled.csv",
)

REJECTION_NOTES = {
    "#14": {3: "用户：3号是袋子，不算容器（1、2、4 是保温杯，算容器）"},
    "#19": {1: "用户最终确认：1号不算容器（唯一塑料罐=2号）"},
    "#41": {3: "用户：3号是窗户，不算容器"},
    "#37": {1: "用户：#37 1不是（漏4）"},
}


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r4(x: float | None) -> float | None:
    return None if x is None else round(float(x), 4)


def ratio(num: int, den: int) -> float | None:
    return None if not den else num / den


def pct(x: float | None) -> float | None:
    return None if x is None else round(x * 100, 2)


def build() -> tuple[dict[str, Any], str]:
    conf = load_json(FUSION / "a3_bbox_human_confirmations.json")
    v2 = load_json(FUSION / "a3_bbox_proposals_v2.json")
    lanes = load_json(FUSION / "a3_labeled_lanes_43.json")
    records = conf["records"]
    rows_by_ci = {row["contact_index"]: row for row in v2["per_image"]}
    lanes_by_ci = {s["contact_index"]: s for s in lanes["images_selected"]}

    assert set(ORDER) == set(records), (set(ORDER), set(records))
    assert len(ORDER) == 12

    with (FUSION / "a3_labeling_filled.csv").open("r", encoding="utf-8-sig", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    csv_by_ci = {row["contact_index"]: row for row in csv_rows}

    images: list[dict[str, Any]] = []
    for ci in ORDER:
        rec = records[ci]
        row = rows_by_ci[ci]
        lane = lanes_by_ci[ci]
        assert row["image"] == rec["image"], ci
        assert lane["name"] == rec["image"], ci
        assert int(row["gtC"]) == int(rec["gt_container_previous"]), ci
        assert float(lane["container_gt"]).is_integer(), ci
        assert int(lane["container_gt"]) == int(rec["gt_container_previous"]), ci
        old_gt = int(rec["gt_container_previous"])

        proposals = row["proposals"]
        assert len(proposals) == int(row["n_after_nms"]) == len(rec["proposal_ids"]), ci
        p_by_id = {int(p["box_id"]): p for p in proposals}
        assert len(p_by_id) == len(proposals), ci
        assert set(p_by_id) == set(int(x) for x in rec["proposal_ids"]), ci

        confirmed_ids = [int(x) for x in rec["confirmed_ids"]]
        rejected_ids = [int(x) for x in rec["rejected_ids"]]
        unclear_ids = [int(x) for x in rec.get("unclear_ids", [])]
        unspecified_ids = [int(x) for x in rec.get("unspecified_ids", [])]
        parts = [set(confirmed_ids), set(rejected_ids), set(unclear_ids), set(unspecified_ids)]
        assert sum(len(s) for s in parts) == len(set().union(*parts)), f"{ci}: decision lists overlap"
        assert set().union(*parts) == set(p_by_id), f"{ci}: decision lists do not partition proposals"

        object_types = {str(k): v for k, v in (rec.get("object_types") or {}).items()}
        rej_notes = {int(k): v for k, v in REJECTION_NOTES.get(ci, {}).items()}

        def make_box(box_id: int, decision: str) -> dict[str, Any]:
            p = p_by_id[box_id]
            out: dict[str, Any] = {
                "box_id": box_id,
                "xyxy": [round(float(v), 1) for v in p["xyxy"]],
                "cls": p["cls"],
                "sources": list(p.get("sources", [])),
                "conf": float(p["conf"]),
                "user_decision": decision,
            }
            if str(box_id) in object_types:
                out["user_object_type"] = object_types[str(box_id)]
            if decision == "rejected" and box_id in rej_notes:
                out["rejection_note"] = rej_notes[box_id]
            return out

        confirmed_boxes = [make_box(i, "confirmed") for i in confirmed_ids]
        rejected_boxes = [make_box(i, "rejected") for i in rejected_ids]
        unclear_boxes = [make_box(i, "unclear") for i in unclear_ids]
        unspecified_boxes = [make_box(i, "unspecified") for i in unspecified_ids]

        missing_raw = rec.get("missing_reported")
        missing_n = 0 if missing_raw is None else int(missing_raw)
        assert missing_n >= 0, ci
        status = rec["status"]
        implied_gt = int(rec["implied_container_count"])
        accounted = len(confirmed_ids) + missing_n

        assert "gt_container_updated" in rec, f"{ci}: unresolved image (no gt_container_updated)"
        new_gt = int(rec["gt_container_updated"])
        assert new_gt == implied_gt, f"{ci}: updated {new_gt} != implied {implied_gt}"
        assert new_gt == accounted, (
            f"{ci}: updated GT {new_gt} != confirmed {len(confirmed_ids)} + missing {missing_n}"
        )
        new_gt_status = status
        precision = ratio(len(confirmed_ids), len(proposals))
        recall = ratio(len(confirmed_ids), new_gt)

        img = {
            "contact_index": ci,
            "image": rec["image"],
            "sheet": "first8" if ci in FIRST8 else "sheet04",
            "reviewer": rec.get("reviewer"),
            "reviewed_at": rec.get("reviewed_at"),
            "reply_batch": rec.get("reply_batch"),
            "source_reply": rec.get("source"),
            "confirmation_status": status,
            "old_gt": old_gt,
            "new_gt": new_gt,
            "delta_gt": new_gt - old_gt,
            "pending": False,
            "resolved": True,
            "resolved_with_missing6": ci == "#36",
            "new_gt_status": new_gt_status,
            "implied_container_count": implied_gt,
            "proposal_boxes": len(proposals),
            "confirmed_ids": confirmed_ids,
            "rejected_ids": rejected_ids,
            "unclear_ids": unclear_ids,
            "unspecified_ids": unspecified_ids,
            "confirmed": len(confirmed_ids),
            "rejected": len(rejected_ids),
            "unclear": len(unclear_ids),
            "unspecified": len(unspecified_ids),
            "missing_reported_raw": missing_raw,
            "missing_reported": missing_n,
            "confirmed_plus_missing": accounted,
            "gt_gap": new_gt - accounted,
            "precision": r4(precision),
            "precision_pct": pct(precision),
            "recall": r4(recall),
            "recall_pct": pct(recall),
            "confirmed_boxes": confirmed_boxes,
            "rejected_boxes": rejected_boxes,
            "unclear_boxes": unclear_boxes,
            "unspecified_boxes": unspecified_boxes,
            "user_object_types": object_types,
            "assumption": rec.get("assumption"),
            "notes": rec.get("notes"),
            "raw_reply_segment": rec.get("raw_reply_segment"),
        }
        images.append(img)

    assert len(images) == 12

    def sheet_summary(sel: list[dict[str, Any]]) -> dict[str, Any]:
        prop = sum(x["proposal_boxes"] for x in sel)
        conf_n = sum(x["confirmed"] for x in sel)
        rej = sum(x["rejected"] for x in sel)
        unc = sum(x["unclear"] for x in sel)
        uns = sum(x["unspecified"] for x in sel)
        miss = sum(x["missing_reported"] for x in sel)
        old = sum(x["old_gt"] for x in sel)
        new = sum(x["new_gt"] for x in sel)
        accounted = conf_n + miss
        p = ratio(conf_n, prop)
        rc = ratio(conf_n, new)
        return {
            "images": len(sel),
            "proposal_boxes": prop,
            "confirmed_boxes": conf_n,
            "rejected_boxes": rej,
            "unclear_boxes": unc,
            "unspecified_boxes": uns,
            "missing_reported_total": miss,
            "confirmed_plus_missing": accounted,
            "precision_confirmed_over_proposed": r4(p),
            "precision_pct": pct(p),
            "old_gt_total": old,
            "new_gt_total": new,
            "new_gt_total_primary": new,
            "delta_gt": new - old,
            "delta_gt_primary": new - old,
            "recall_confirmed_over_gt": r4(rc),
            "recall_primary_confirmed_over_gt": r4(rc),
            "recall_pct": pct(rc),
            "recall_pct_primary": pct(rc),
            "unexplained_gap": new - accounted,
            "unexplained_gap_primary": new - accounted,
        }

    first8_sel = [x for x in images if x["sheet"] == "first8"]
    sheet04_sel = [x for x in images if x["sheet"] == "sheet04"]
    by_sheet = {"first8": sheet_summary(first8_sel), "sheet04": sheet_summary(sheet04_sel)}
    total = sheet_summary(images)
    total["pending_images"] = []
    total["resolved_images"] = 12
    total["resolved_with_missing6_images"] = ["#36"]
    total["confirmed_plus_missing"] = total["confirmed_boxes"] + total["missing_reported_total"]
    assert total["confirmed_plus_missing"] == total["new_gt_total_primary"] == 51
    assert total["unexplained_gap"] == 0
    total["gt_coverage_confirmed_plus_missing_over_gt"] = 1.0
    total["gt_coverage_pct"] = 100.0

    # -------- independent GT245 set-level cross-checks --------
    all_numeric = [s for s in lanes["images_selected"] if s.get("container_gt") is not None]
    assert len(all_numeric) == 37
    old_total_all = int(sum(float(s["container_gt"]) for s in all_numeric))
    assert old_total_all == 241
    inside = set(ORDER)
    outer = [s for s in all_numeric if s["contact_index"] not in inside]
    outer_old = int(sum(float(s["container_gt"]) for s in outer))
    assert len(outer) == 25
    assert outer_old == 194, outer_old
    # CSV final: #25=7, #37=4, #36=7 (confirmed1+missing6), #22=9 -> 12-image sum 51; total 245.
    csv_vals: dict[str, int] = {}
    for row in csv_rows:
        raw = (row.get("container_count_gt") or "").strip()
        try:
            csv_vals[row["contact_index"]] = int(float(raw))
        except ValueError:
            continue
    assert len(csv_vals) == 37
    csv_sum = sum(csv_vals.values())
    assert csv_sum == 245, csv_sum
    for img in images:
        assert csv_vals[img["contact_index"]] == img["new_gt"], (
            img["contact_index"], csv_vals.get(img["contact_index"]), img["new_gt"]
        )
    assert csv_sum - total["new_gt_total_primary"] == outer_old == 194
    assert old_total_all == total["old_gt_total"] + outer_old
    assert old_total_all + (total["new_gt_total_primary"] - total["old_gt_total"]) == 245

    pending_list = []
    assert all(not img["pending"] for img in images)
    img36 = next(x for x in images if x["contact_index"] == "#36")
    resolved_36 = {
        "contact_index": "#36",
        "image": img36["image"],
        "final_user_answer": "漏6个",
        "status": img36["confirmation_status"],
        "old_gt": img36["old_gt"],
        "new_gt": img36["new_gt"],
        "delta_gt": img36["delta_gt"],
        "confirmed_ids": img36["confirmed_ids"],
        "rejected_ids": img36["rejected_ids"],
        "missing_reported": img36["missing_reported"],
        "confirmed_plus_missing": img36["confirmed_plus_missing"],
        "implied_container_count": img36["implied_container_count"],
        "recall_confirmed_over_gt": img36["recall"],
        "note": "用户最终确认漏6 → #36 confirmed1 + missing_reported6 = GT7（与旧GT7一致）；不再 pending；CSV/GT245 均保持 7。",
        "rejected_alternative_if_gt1_had_been_confirmed": {
            "assumption": "historical counterfactual only: if #36 had been 漏0 -> GT=1",
            "gt": 1,
            "note": "NOT adopted. Earlier sheet04 reply 「1是；漏0」 implied GT=1; final user answer 「漏6个」 resolves #36 to confirmed1+missing6=GT7. GT239 is not used.",
        },
    }

    consistency_checks = [
        "12 images = confirmations.records keys exactly (first8 8 + sheet04 4).",
        "V2 proposals for each image: len(proposals)==n_after_nms==len(proposal_ids); box_id set equals proposal_ids.",
        "confirmed/rejected/unclear/unspecified ids are disjoint and exactly partition each image's proposal boxes.",
        "old_gt == confirmation gt_container_previous == V2 gtC == a3_labeled_lanes_43.json container_gt for all 12.",
        "For every image (12/12): new_gt == gt_container_updated == implied_container_count == confirmed + missing_reported.",
        "#36 final (resolved_with_missing6): confirmed 1 + missing_reported 6 = GT7 = old GT7 = CSV value; no pending. Earlier 「漏0」 implied GT=1 is a rejected counterfactual only.",
        "missing_reported total = 15 (#41 1, #37 4, #36 6, #22 4); confirmed 36 + missing 15 = GT 51 = new_gt_total; zero unexplained gap.",
        "CSV numeric rows: 37, sum 245; all 37 numeric values equal GT245 (GT240 + #25 2→7); 12-image CSV sum 51.",
        "GT241 check: old GT241 sum 241 = 12-image old 47 + other 25 images 194; other 25 unchanged in GT245 (194); 245 = 51 + 194.",
        "Proposal boxes: first8 26 + sheet04 14 = 40; decisions: confirmed 36 + rejected 4 + unclear 0 + unspecified 0 = 40.",
        "Precision = 36/40 = 0.9000 (90.00%); rejection rate 4/40 = 10.00%; unclear rate 0/40.",
        "Recall = confirmed 36 / GT 51 = 0.7059 (70.59%); missing units 15 have no boxes and are counted as FN at count level (not bbox IoU).",
    ]

    inputs = []
    for fname in INPUT_FILES:
        p = FUSION / fname
        inputs.append({
            "file": f"reports/fusion/{fname}",
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        })

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "round": ROUND,
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": "A3 对象级人工 GT v1：12 张人工确认图（40 个提案框 → 36 确认 / 4 拒绝 / 0 unclear；missing 15；#36 终局漏6已解决）",
        "protection": {
            "cloud_api_called": False,
            "model_inference_called": False,
            "training_or_finetune_called": False,
            "existing_inputs_modified": False,
            "csv_modified": False,
            "blind_v1_v2_touched": False,
            "default_changed": False,
            "git_commit_or_push": False,
            "only_outputs": [
                "scripts/a3_object_gt_r743.py",
                "reports/fusion/a3_object_gt_v1.json",
                "reports/fusion/a3_object_gt_v1.md",
            ],
        },
        "scope": {
            "gt_version": "a3-object-gt-v1",
            "images": 12,
            "selection": "human-reviewed mini-pilot: first8 (#14,#19,#28,#42,#18,#34,#41,#45) + sheet04 (#25,#37,#36,#22); selected/non-random, post-hoc dev only",
            "object_unit": "container proposal box (V2 box id) + human-reported missing count",
            "image_gt_old_source": "GT241 old container counts (a3_labeled_lanes_43.json; confirmations gt_container_previous; V2 gtC)",
            "image_gt_new_source": "final user WeChat confirmations (a3_bbox_human_confirmations.json) — all 12 resolved by gt_container_updated; #36 final resolved_with_missing6: confirmed1 + missing_reported6 = GT7 (same as old GT7; CSV unchanged)",
            "gt245_context": "A3 final container GT245 = GT240 + #25 2→7 (+5); #36 confirmed1 + missing6 = GT7. These 12 images sum to 51; other 25 numeric images unchanged at 194 (51+194=245).",
            "not": "NOT blind; NOT Go validity acceptance; NOT bbox IoU/mAP; NOT mAP; NOT whole-45/37-image object GT; no per-box tightness/IoU scoring done; selected subset only.",
            "confirmed_meaning": "human accepted the proposal box as a container instance (box identity); not an independent IoU/tightness measurement",
            "missing_meaning": "human-reported containers without a proposal box; count only, no bbox coordinates, cannot be matched to predictions",
        },
        "summary": total,
        "by_sheet": by_sheet,
        "pending": [],
        "resolved_36": resolved_36,
        "images": images,
        "definitions": {
            "proposal_boxes": "V2 proposal count (per_image[].proposals; == n_after_nms; == proposal_ids)",
            "confirmed_boxes": "sum of confirmed_ids across the 12 images; includes #36 box1 (confirmed; #36 final confirmed1 + missing_reported6 = GT7)",
            "rejected_boxes": "sum of rejected_ids",
            "unclear_boxes": "sum of unclear_ids (0 on all images)",
            "precision": "confirmed_boxes / proposal_boxes = 36 / 40 = 0.9000 (90.00%); object-proposal precision on this selected subset; #36 box1 is confirmed; excluding #36: 35/39 = 89.74%",
            "recall": "confirmed_boxes / GT_total = 36 / 51 = 0.7059 (70.59%); missing_reported units (15) have no boxes and are counted as FN at count level (not bbox IoU)",
            "explained_gt_units": "confirmed_boxes + missing_reported_total = 36 + 15 = 51 = GT_total; coverage 51/51 = 100%; unexplained gap 0",
            "missing_total": "missing_reported total = 15: #41 1, #37 4, #36 6, #22 4; other images 0",
            "final_36": "#36 FINAL: confirmed_ids [1], rejected [], missing_reported 6, implied_container_count 7, gt_container_updated 7, status resolved_with_missing6; old GT/CSV 7; confirmed1 + missing6 = GT7; no pending. Earlier 「1是；漏0」 reply implied GT=1 is a rejected counterfactual only (would have made 12-image GT45 and A3 GT239, −6); NOT used.",
            "recall_interpretation": "36 confirmed proposal boxes / 51 human-count GT = 70.59%; 15 missing objects have no proposal boxes, contributing to the 51−36 gap (count-level FN); this is not bbox IoU recall/mAP.",
        },
        "consistency_checks": consistency_checks,
        "inputs": inputs,
        "limitations": [
            "post-hoc dev；非盲；未接触 blind_v1/v2；不能作为 Go/验收证据。",
            "非随机小样本：12/37 数值 GT 图（first8 + sheet04）；不是全体 real-EHS 对象级 GT。",
            "确认仅针对 V2 提案框的容器身份（是/不是容器）；未做独立 bbox 紧致度/IoU 标注，不产出 bbox IoU/mAP。",
            "missing_reported 只有计数、无坐标（#41 1、#37 4、#36 6、#22 4；合计 15）；计数指标中只进入 GT 的分母（对应 FN），不能与预测框匹配，也不产生 bbox IoU/mAP。",
            "precision 36/40 是这 12 张选定图上的对象提案精确率（含 #36 box1 的确认）；不外推到 37/43/45 图，也不是整体 validity 验收。",
            "recall 以人工计数 GT 为分母：confirmed 36 / GT 51 = 70.59%；missing 15 个无框容器计为 FN（计数级），不是框匹配 recall。",
            "#36 已终局（非 pending）：用户最终确认「漏6」→ confirmed1 + missing_reported6 = GT7，与旧 GT7/CSV 一致；A3 总 GT245 不变、missing 9→15。此前若 GT=1 的反事实（GT239）已被排除，不采用。",
            "首轮回复（first pass）中 #14/#28/#42/#19 的待澄清假设已被最终确认取代；本 GT v1 只采用最终状态。",
        ],
        "reproduce": {
            "command": ".venv\\Scripts\\python.exe scripts\\a3_object_gt_r743.py",
            "outputs": ["reports/fusion/a3_object_gt_v1.json", "reports/fusion/a3_object_gt_v1.md"],
            "runtime": "pure local JSON/CSV processing; no torch, no model, no network",
        },
    }

    md = render_markdown(report)
    return report, md


def render_markdown(report: dict[str, Any]) -> str:
    md: list[str] = []
    A = md.append
    S = report["summary"]
    sheets = report["by_sheet"]

    A("# A3 对象级人工 GT v1（r743；12 图人工确认：40 提案框 → 36 确认 / 4 拒绝 / 0 unclear；missing 15；#36 终局漏6已解决）")
    A("")
    A(f"- 生成时间（UTC）：{report['generated_at']}；round：`{report['round']}`；schema：`{report['schema']}`。")
    A("- **零 API、零推理、零训练、零数据修改**：只读取既有确认记录 / V2 提案框 / 旧 GT lane / CSV，产出对象级人工 GT v1 与计数。")
    A("- **范围**：12 张人工审阅图 = first8（`#14,#19,#28,#42,#18,#34,#41,#45`）+ sheet04（`#25,#37,#36,#22`）；选定的 post-hoc dev 小样本，非随机、非盲、非验收。")
    A("- **对象单位**：V2 提案框的容器身份（是/不是容器）+ 人工报告的漏计容器数（无框）。**不是 bbox IoU/mAP**；未做框紧致度标注。")
    A("")
    A("## 0. 关键数字（TL;DR）")
    A("")
    A(f"- **提案框**：**{S['proposal_boxes']}** 个（first8 26 + sheet04 14）→ **确认 {S['confirmed_boxes']}** / **拒绝 {S['rejected_boxes']}** / **unclear {S['unclear_boxes']}** / unspecified {S['unspecified_boxes']}。")
    A(f"- **对象提案精确率（precision）**：**{S['confirmed_boxes']}/{S['proposal_boxes']} = {S['precision_confirmed_over_proposed']:.4f}（{S['precision_pct']:.2f}%）**；拒绝率 {S['rejected_boxes']}/{S['proposal_boxes']} = 10.00%；unclear 0。（#36 box1 已确认；剔除 #36 则 35/39=89.74%。）")
    A(f"- **人工漏报（missing_reported）**：**{S['missing_reported_total']}**（#41 1、#37 4、#36 6、#22 4；其余 0）。confirmed + missing = **{S['confirmed_plus_missing']}**。")
    A(f"- **旧 GT（GT241 旧值）**：12 图合计 **{S['old_gt_total']}**；**最终新 GT（GT245 终局，CSV 一致）**：**{S['new_gt_total']}**（Δ={S['delta_gt']:+d}）。")
    A(f"- **confirmed recall（终局唯一口径）**：**{S['confirmed_boxes']}/{S['new_gt_total']} = {S['recall_confirmed_over_gt']:.4f}（{S['recall_pct']:.2f}%）**；51 个 GT 单位 = 确认 36 + missing 15，全部解释、未解释差 0；15 个无框 missing 计为 FN（计数级，不是 bbox IoU）。")
    A(f"- **#36 已终局（非 pending）**：用户最终确认「**漏6个**」→ confirmed1 + missing_reported6 = GT7（与旧 GT7 一致）；CSV 仍为 7，A3 GT245 不变；missing 9→15。此前「漏0」隐含 GT=1 的反事实（GT239）已被排除、不采用。")
    A("")
    A("## 1. 口径定义（必须与数字一起读）")
    A("")
    A("- **precision** = 确认框数 / 提案框总数 = 36/40 = 90.00%；分母为 V2 的 40 个提案框。")
    A("- **recall** = 确认框数 / 新 GT 合计 = 36/51 = 70.59%。分子是确认提案框，分母是人工容器计数 GT（含 missing）；15 个 missing 无框→计为 FN（计数级）。")
    A("- **已解释 GT 单位** = 确认框 36 + 人工漏报 15 = 51 = GT 合计；覆盖率 51/51=100%，未解释差 0。")
    A("- **missing_reported** 为无框计数：只进入 GT 分母，不能与任何预测框匹配；#41=1、#37=4、#36=6、#22=4（合计 15）。")
    A("- **confirmed** 表示用户认可该 V2 提案框为容器实例（框身份），不是独立 bbox 紧致度/IoU 标注；**不产出 bbox IoU/mAP**。")
    A("- **#36 box1** 已确认（storage bottle，`yw_l`）；#36 终局 confirmed1+missing6=GT7；precision 分子含它，recall 分母含 GT7。")
    A("")
    A("## 2. 逐图汇总")
    A("")
    A("| contact | 图像 | 旧GT | 新GT | 提案 | 确认 ids | 拒绝 ids | missing | precision | recall | 状态 |")
    A("|---|---|---:|---:|---:|---|---|---:|---:|---:|---|")
    for x in report["images"]:
        rec = f"{x['recall']:.4f}" if x["recall"] is not None else "—"
        A(
            f"| {x['contact_index']} | `{x['image']}` | {x['old_gt']} | {x['new_gt']} | "
            f"{x['proposal_boxes']} | {','.join(map(str, x['confirmed_ids'])) or '—'} | "
            f"{','.join(map(str, x['rejected_ids'])) or '—'} | {x['missing_reported']} | "
            f"{x['precision']:.4f} | {rec} | {x['confirmation_status']} |"
        )
    A("")
    A(f"- 合计：提案 **{S['proposal_boxes']}**，确认 **{S['confirmed_boxes']}**，拒绝 **{S['rejected_boxes']}**，unclear **{S['unclear_boxes']}**，missing **{S['missing_reported_total']}**；")
    A(f"- 旧 GT **{S['old_gt_total']}** → 最终新 GT **{S['new_gt_total']}**（Δ{S['delta_gt']:+d}）；confirmed 36 + missing 15 = 51，未解释差 0。")
    A("")
    A("### 2.1 按批次")
    A("")
    A("| 批次 | 图 | 提案 | 确认 | 拒绝 | unclear | missing | 旧GT | 新GT | precision | recall |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for key, lab in (("first8", "first8（8图）"), ("sheet04", "sheet04（4图）")):
        b = sheets[key]
        A(
            f"| {lab} | {b['images']} | {b['proposal_boxes']} | {b['confirmed_boxes']} | {b['rejected_boxes']} | "
            f"{b['unclear_boxes']} | {b['missing_reported_total']} | {b['old_gt_total']} | {b['new_gt_total']} | "
            f"{b['precision_confirmed_over_proposed']:.4f} | {b['recall_confirmed_over_gt']:.4f} |"
        )
    A("")
    A("- first8：确认 23/26（88.46%），missing 1（#41），GT 25→24，recall 23/24=95.83%。")
    A("- sheet04：确认 13/14（92.86%），missing 14（#37 4、#36 6、#22 4），GT 22→27，recall 13/27=48.15%；confirmed 13 + missing 14 = 27，未解释差 0。")
    A("")

    # ---- confirmed boxes detail ----
    A("## 3. 确认框明细（box id / xyxy / class / source；来自 `a3_bbox_proposals_v2.json`）")
    A("")
    A("| contact | box_id | class | sources | conf | xyxy (x1,y1,x2,y2) | 用户物体类型 |")
    A("|---|---:|---|---|---:|---|---|")
    for x in report["images"]:
        for b in x["confirmed_boxes"]:
            A(
                f"| {x['contact_index']} | {b['box_id']} | {b['cls']} | {', '.join(b['sources'])} | {b['conf']:.4f} | "
                f"{b['xyxy']} | {b.get('user_object_type', '—')} |"
            )
    A("")
    A("## 4. 拒绝框明细（4 个）")
    A("")
    A("| contact | box_id | class | sources | conf | xyxy | 用户理由 |")
    A("|---|---:|---|---|---:|---|---|")
    for x in report["images"]:
        for b in x["rejected_boxes"]:
            A(
                f"| {x['contact_index']} | {b['box_id']} | {b['cls']} | {', '.join(b['sources'])} | {b['conf']:.4f} | "
                f"{b['xyxy']} | {b.get('rejection_note', '—')} |"
            )
    A("")
    A("- unclear = 0；unspecified = 0。所有 40 个提案框均有人工是/否决定。")
    A("")

    # ---- #36 final resolution (no pending) ----
    A("## 5. #36 终局（已解决，非 pending）：用户确认漏6 → confirmed1 + missing6 = GT7")
    A("")
    p36 = report["resolved_36"]
    A(f"- 图：`{p36['image']}`；用户终局回复：**「漏6个」**（此前 sheet04 曾回「1是；漏0」，已被终局取代）。box1 **确认**（storage bottle，`yw_l`，conf 0.3203，xyxy [573.5,105.7,631.4,282.6]）；**missing_reported=6**。")
    A(f"- 终局 GT：confirmed **1** + missing_reported **6** = **{p36['confirmed_plus_missing']}** = implied **{p36['implied_container_count']}** = gt_container_updated **{p36['new_gt']}** = 旧 GT/CSV **{p36['old_gt']}**；状态 `{p36['status']}`；不再 pending。")
    A(f"- 12 图 GT：旧 GT241 合计 **47** → GT245 合计 **51**（Δ+4）；其中 confirmed 36 + missing 15 = 51（#41 1、#37 4、#36 6、#22 4）；recall = 36/51 = **70.59%**；15 个无框 missing 计为 FN（计数级）。")
    A("- **被排除的反事实（不采用）**：若按早先「漏0」推断 GT=1，则 #36 GT 7→1，12 图 GT=45（Δ−2）、A3 总 GT 239；用户最终选择「漏6」→ GT7，故 GT245/GT51 不变，GT239 不作当前值（仅留档说明）。")
    A("- **与 GT245 报表一致**：A3 总 GT245 = GT240 + #25 2→7（+5）不变；missing 合计 9→15；CSV #36 仍为 7，与终局 confirmed1+missing6=GT7 自洽（未改 CSV）。")
    A("")

    # ---- cross-checks ----
    A("## 6. 校验与与 GT245 的衔接")
    A("")
    for c in report["consistency_checks"]:
        A(f"- {c}")
    A("")
    A("- **与 GT245 衔接**：A3 容器最终 GT245 = GT240 + #25 2→7（+5）。这 12 图：旧 GT241 合计 47 → GT245 合计 51；其余 25 张数值 GT 图合计 194 不变；47+194=241，51+194=245。missing 合计 15；#36 终局漏6已解决；GT239 反事实不采用。")
    A("- **与 GT240 的关系**：GT240 时这 12 图合计 46（#25 仍为旧 2）；GT245 只把 #25 2→7，故本表只改 #25 一行。")
    A("")

    A("## 7. 限制（不得越界解读）")
    A("")
    for lim in report["limitations"]:
        A(f"- {lim}")
    A("")
    A("## 8. 输入与复现")
    A("")
    for inp in report["inputs"]:
        A(f"- `{inp['file']}` — {inp['bytes']} bytes, sha256 `{inp['sha256']}`")
    A("")
    A(f"- 复现：`{report['reproduce']['command']}`（纯本地 JSON/CSV；无 torch/模型/网络）。")
    A("- 输出：`scripts/a3_object_gt_r743.py`、`reports/fusion/a3_object_gt_v1.json`、`reports/fusion/a3_object_gt_v1.md`。")
    A("")
    return "\n".join(md) + "\n"


def main() -> None:
    report, md = build()
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(md, encoding="utf-8")
    S = report["summary"]
    print("WROTE", OUT_JSON.relative_to(ROOT), OUT_JSON.stat().st_size, "bytes;", OUT_MD.relative_to(ROOT), OUT_MD.stat().st_size, "bytes")
    print("images", S["images"], "| proposals", S["proposal_boxes"], "confirmed", S["confirmed_boxes"], "rejected", S["rejected_boxes"], "unclear", S["unclear_boxes"], "missing", S["missing_reported_total"])
    print("precision", S["precision_confirmed_over_proposed"], "| old GT", S["old_gt_total"], "new GT final", S["new_gt_total"], "| missing", S["missing_reported_total"], "| confirmed+missing", S["confirmed_plus_missing"])
    print("recall final", S["recall_confirmed_over_gt"], "| coverage", S["gt_coverage_confirmed_plus_missing_over_gt"], "| gap", S["unexplained_gap"])
    print("pending", [p["contact_index"] for p in report["pending"]], "| resolved_36", report["resolved_36"]["status"], report["resolved_36"]["missing_reported"], report["resolved_36"]["new_gt"])


if __name__ == "__main__":
    main()

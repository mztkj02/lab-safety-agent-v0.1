#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A3 container scene-count evaluation under the latest human GT (GT245, r743).

GT lineage over the 37 numeric-GT real-EHS dev images:
  * GT241: pre-bbox-confirmation old labels (historical).
  * GT240: r741 after first8 bbox/voice clarifications
           (#14 4->3, #18 3->2, #19 2->1, #28 3->2, #41 3->4, #42 5->4, #45 2->5;
            #34 stays 3, #41 missing1 counted in GT=4).
  * GT245: final after sheet04 user replies: #25 2->7 (+5), #37 stays 4, #22 stays 9,
           #36 RESOLVED: confirmed 1 + missing_reported 6 = GT7 (same as old GT7).
           GT240 + 5 = 245. No pending clarifications remain.
  * GT239: rejected historical alternative only -- if #36 had been GT=1 (漏0), then
           total would be 239. The user finally confirmed 漏6, so GT239 is NOT used;
           it is retained only as an explicitly rejected sensitivity reference.

This script is deliberately offline and read-only for inputs:
  * NO model inference, NO API calls, NO edits to existing JSON/CSV/MD/blind/default.
  * It reads existing per-image predictions/boxes from reports/fusion/*.json.
  * For probes that only stored aggregate old metrics for unions/ensembles
    (COCO-s tiled unions, COCO-s multiscale unions, lightweight ensembles), the
    per-image pred counts are re-derived from the SAVED per-image boxes with the
    same greedy cross-class NMS@0.5 merge. The old GT241 probe aggregates are
    reproduced exactly against the stored probe metrics; the GT240 r741 baseline
    is cross-checked exactly against a3_reconciled_eval_r741.json (methods[].new);
    then GT245 is computed.
  * Scene-count metric only: TP=min(gt,pred), FP=max(0,pred-gt), FN=max(0,gt-pred)
    per image. This is a count-level ceiling, NOT bbox matching/mAP and NOT acceptance.

It writes only:
  reports/fusion/a3_reconciled_eval_gt245_r743.json
  reports/fusion/a3_reconciled_eval_gt245_r743.md
Run:  .venv\\Scripts\\python.exe scripts\\a3_reconciled_eval_gt245_r743.py
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
OUT_JSON = FUSION / "a3_reconciled_eval_gt245_r743.json"
OUT_MD = FUSION / "a3_reconciled_eval_gt245_r743.md"
R741_JSON = FUSION / "a3_reconciled_eval_r741.json"

SCHEMA = "a3-reconciled-eval-gt245-r743-v1"
ROUND = "r743"
GT241_SUM = 241          # historical pre-bbox-confirmation GT
OLD_GT_SUM = 240         # r741 reconciled baseline (GT240)
NEW_GT_SUM = 245         # current RHS (GT245; #36 final confirmed1+missing6=7)
GT239_SUM = 239          # rejected historical alternative only (#36 would be GT=1 if 漏0; NOT used)
NUMERIC_ROWS = 37
POSITIVE_IMAGES = 26
ZERO_GT_IMAGES = 11
NMS_IOU = 0.5

# (label, low, high) -- high is inclusive; >10 starts at 11 (same as V2's "11-+" label).
BUCKETS = (("0", 0, 0), ("1-3", 1, 3), ("4-10", 4, 10), (">10", 11, 10**9))
TRACKED_BUCKETS = ("1-3", "4-10", ">10")

# Final user bbox/voice clarifications (hard-coded expected map; independently
# asserted against a3_bbox_human_confirmations.json and a3_labeling_filled.csv).
GT_UPDATES = {
    "#14": 3,
    "#18": 2,
    "#19": 1,
    "#28": 2,
    "#41": 4,
    "#42": 4,
    "#45": 5,
}
GT_CONFIRMED_UNCHANGED = {"#34": 3}
GT_UPDATE_NOTES = {
    "#14": "1,2,4 保温杯算容器；3 是袋子不算 -> GT 4→3",
    "#18": "两框均为容器 -> GT 3→2（旧 GT 3 中未另计漏项）",
    "#19": "只算 1 个塑料罐 -> GT 2→1；框号不参与计数指标（确认记录 plastic_jar_box_id=2），无影响",
    "#28": "两个罐子均确认 -> GT 3→2",
    "#41": "1,2,4 确认容器（3 是窗户不算）+ 漏计 1 个 -> GT 3→4（missing1 计入 GT；无预测框对应项）",
    "#42": "4 个提案框均确认正确 -> GT 5→4",
    "#45": "5 个框全部确认正确 -> GT 2→5",
}

# sheet04 human replies (2026-12-19 18:04 +08:00; #36 final clarified 18:24 +08:00); GT240 -> GT245.
# #36 FINAL: confirmed 1 + missing_reported 6 = implied 7 = old GT7; no pending.
SHEET04_EXPECTED = {
    "#25": {
        "old_gt": 2, "resolved_gt": 7, "status": "resolved_gt_updated",
        "confirmed_ids": [1, 2, 3, 4, 5, 6, 7], "rejected_ids": [], "missing": 0,
        "pending": False, "implied": 7,
        "note": "用户：#25 1-7 全是容器，漏0 -> GT 2→7（+5）",
    },
    "#37": {
        "old_gt": 4, "resolved_gt": 4, "status": "resolved_matches_gt",
        "confirmed_ids": [], "rejected_ids": [1], "missing": 4,
        "pending": False, "implied": 4,
        "note": "用户：#37 1不是，漏4 -> 0确认+漏4=GT4，GT 不变",
    },
    "#36": {
        "old_gt": 7, "resolved_gt": 7, "status": "resolved_with_missing6",
        "confirmed_ids": [1], "rejected_ids": [], "missing": 6,
        "pending": False, "implied": 7,
        "note": "用户终局：漏6 -> #36 确认1 + 漏6 = GT7（与旧GT7一致）；不再 pending，GT 不变",
    },
    "#22": {
        "old_gt": 9, "resolved_gt": 9, "status": "resolved_matches_gt",
        "confirmed_ids": [1, 2, 3, 4, 5], "rejected_ids": [], "missing": 4,
        "pending": False, "implied": 9,
        "note": "用户：#22 1-5 是容器，漏4 -> 5+4=GT9，GT 不变",
    },
}
SHEET04_ORDER = ("#25", "#37", "#36", "#22")
RESOLVED36_CI = "#36"

INPUT_FILES = (
    "a3_labeled_lanes_43.json",
    "a3_coco_s_imgsz_probe.json",
    "a3_bbox_proposals_v2.json",
    "a3_coco_s_tiled_probe.json",
    "a3_coco_s_multiscale_union_probe.json",
    "a3_lightweight_ensemble_probe.json",
    "a3_bbox_human_confirmations.json",
    "a3_labeled_scene_eval_45.json",
    "a3_labeling_filled.csv",
    "a3_reconciled_eval_r741.json",
)

OLD_GT_DOCS_SUPERSEDED = [
    "reports/fusion/a3_labeled_scene_eval_45.md/.json",
    "reports/fusion/a3_coco_s_imgsz_probe.md/.json",
    "reports/fusion/a3_bbox_proposals_v2.md/.json",
    "reports/fusion/a3_coco_s_tiled_probe.md/.json",
    "reports/fusion/a3_coco_s_multiscale_union_probe.md/.json",
    "reports/fusion/a3_lightweight_ensemble_probe.md/.json",
    "reports/fusion/a3_reconciled_eval_r741.md/.json",
]


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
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


def rate_triplet(tp: int, pred: int, fn: int) -> tuple[float | None, float | None, float | None]:
    """Raw (unrounded) precision, recall, F1 as used by the old probes."""
    gt = tp + fn
    fp = pred - tp
    p = (tp / pred) if pred else None
    r = (tp / gt) if gt else None
    f1 = (2 * tp / (2 * tp + fp + fn)) if tp else None
    return p, r, f1


def raw_rates(m: dict[str, Any]) -> tuple[float | None, float | None, float | None]:
    return rate_triplet(m["tp"], m["pred"], m["fn"])


def bucket_of(gt: int) -> str:
    if gt == 0:
        return "0"
    if gt <= 3:
        return "1-3"
    if gt <= 10:
        return "4-10"
    return ">10"


def box_iou(a: list[float], b: list[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def greedy_nms(boxes: Iterable[dict[str, Any]], thr: float = NMS_IOU) -> list[dict[str, Any]]:
    """Greedy cross-class NMS: conf descending, suppress IoU > thr.

    Replicates the saved-box merge documented by the old probes. It operates
    only on already-saved boxes (no inference). Stable insertion order breaks ties.
    """
    kept: list[dict[str, Any]] = []
    for b in sorted(list(boxes), key=lambda x: -float(x["conf"])):
        if all(box_iou(b["xyxy"], k["xyxy"]) <= thr for k in kept):
            kept.append(b)
    return kept


# ---------------------------------------------------------------------------
# GT reconciliation
# ---------------------------------------------------------------------------
def build_gt() -> dict[str, Any]:
    lanes = load_json(FUSION / "a3_labeled_lanes_43.json")
    img = load_json(FUSION / "a3_coco_s_imgsz_probe.json")
    v2 = load_json(FUSION / "a3_bbox_proposals_v2.json")
    tiled = load_json(FUSION / "a3_coco_s_tiled_probe.json")
    ms = load_json(FUSION / "a3_coco_s_multiscale_union_probe.json")
    light = load_json(FUSION / "a3_lightweight_ensemble_probe.json")
    conf = load_json(FUSION / "a3_bbox_human_confirmations.json")
    scene = load_json(FUSION / "a3_labeled_scene_eval_45.json")
    r741 = load_json(R741_JSON)

    selected = lanes["images_selected"]
    assert len(selected) == 43, f"expected 43 selected images, got {len(selected)}"
    by_ci = {s["contact_index"]: s for s in selected}
    assert len(by_ci) == len(selected), "duplicate contact_index in images_selected"
    numeric_rows = [s for s in selected if s.get("container_gt") is not None]
    assert len(numeric_rows) == NUMERIC_ROWS, f"numeric rows {len(numeric_rows)} != {NUMERIC_ROWS}"

    names: list[str] = []
    gt241: dict[str, int] = {}
    for s in numeric_rows:
        v = s["container_gt"]
        assert float(v).is_integer(), f"non-integer container GT in lanes: {s['contact_index']}={v}"
        if s["name"] in gt241:
            raise AssertionError("duplicate image name in numeric rows")
        names.append(s["name"])
        gt241[s["name"]] = int(v)

    assert len(gt241) == NUMERIC_ROWS
    assert sum(gt241.values()) == GT241_SUM, f"GT241 sum {sum(gt241.values())} != {GT241_SUM}"
    pos241 = sum(1 for v in gt241.values() if v > 0)
    zero241 = sum(1 for v in gt241.values() if v == 0)
    assert pos241 == POSITIVE_IMAGES and zero241 == ZERO_GT_IMAGES, (pos241, zero241)
    numeric_cis = {s["contact_index"] for s in numeric_rows}

    # ---- GT241 -> GT240: r741 first8 bbox/voice clarifications ----
    records = conf["records"]
    gt240 = dict(gt241)
    for ci, new_value in GT_UPDATES.items():
        assert ci in by_ci, f"update contact_index {ci} not in images_selected"
        name = by_ci[ci]["name"]
        old_value = gt241[name]
        rec = records[ci]
        assert int(rec["gt_container_previous"]) == old_value, (
            f"{ci}: confirmation previous {rec['gt_container_previous']} != lane old GT {old_value}"
        )
        assert int(rec["gt_container_updated"]) == new_value, (
            f"{ci}: confirmation updated {rec['gt_container_updated']} != expected {new_value}"
        )
        gt240[name] = int(new_value)
    for ci, expected in GT_CONFIRMED_UNCHANGED.items():
        name = by_ci[ci]["name"]
        assert gt241[name] == expected, f"{ci}: old GT {gt241[name]} != confirmed unchanged {expected}"
        assert int(records[ci]["gt_container_updated"]) == expected
        assert gt240[name] == expected

    changed_241_240 = {
        ci for ci in numeric_cis
        if gt241[by_ci[ci]["name"]] != gt240[by_ci[ci]["name"]]
    }
    assert changed_241_240 == set(GT_UPDATES), (changed_241_240, set(GT_UPDATES))
    assert sum(gt240.values()) == OLD_GT_SUM, f"GT240 sum {sum(gt240.values())} != {OLD_GT_SUM}"
    assert len(gt240) == NUMERIC_ROWS
    pos240 = sum(1 for v in gt240.values() if v > 0)
    zero240 = sum(1 for v in gt240.values() if v == 0)
    assert pos240 == POSITIVE_IMAGES and zero240 == ZERO_GT_IMAGES, (pos240, zero240)
    assert {n for n in gt241 if gt241[n] > 0} == {n for n in gt240 if gt240[n] > 0}, (
        "positive-image set changed -- anyhit/zeroGT deltas would not be zero"
    )
    assert all(v >= 1 for n, v in gt240.items() if gt241[n] > 0)

    # ---- GT240 -> GT245: sheet04 confirmations (all resolved; #36 missing6 -> GT7) ----
    gt245 = dict(gt240)
    sheet04_rows: list[dict[str, Any]] = []
    for ci in SHEET04_ORDER:
        exp = SHEET04_EXPECTED[ci]
        assert ci in by_ci, f"sheet04 contact_index {ci} not in images_selected"
        name = by_ci[ci]["name"]
        rec = records[ci]
        assert int(rec["gt_container_previous"]) == exp["old_gt"] == gt241[name] == gt240[name], (
            f"{ci}: previous {rec['gt_container_previous']} / gt241 {gt241[name]} / gt240 {gt240[name]} "
            f"!= expected old {exp['old_gt']}"
        )
        assert rec["status"] == exp["status"], f"{ci}: status {rec['status']} != {exp['status']}"
        assert [int(x) for x in rec["confirmed_ids"]] == exp["confirmed_ids"], ci
        assert [int(x) for x in rec["rejected_ids"]] == exp["rejected_ids"], ci
        assert int(rec.get("missing_reported") or 0) == exp["missing"], ci
        assert int(rec["implied_container_count"]) == exp["implied"], ci
        assert exp["pending"] is False, f"{ci}: unresolved pending entry not allowed in final report"
        assert int(rec["gt_container_updated"]) == exp["resolved_gt"], ci
        assert exp["resolved_gt"] == exp["implied"] == len(exp["confirmed_ids"]) + exp["missing"], (
            f"{ci}: resolved GT {exp['resolved_gt']} != implied {exp['implied']} "
            f"!= confirmed {len(exp['confirmed_ids'])} + missing {exp['missing']}"
        )
        gt245[name] = int(exp["resolved_gt"])
        info = {
            "contact_index": ci,
            "image": name,
            "old_gt": gt240[name],
            "new_gt": gt245[name],
            "delta": gt245[name] - gt240[name],
            "resolved": True,
            "pending": False,
            "status": rec["status"],
            "confirmed_ids": exp["confirmed_ids"],
            "rejected_ids": exp["rejected_ids"],
            "missing_reported": exp["missing"],
            "implied_container_count": exp["implied"],
            "confirmed_plus_missing": len(exp["confirmed_ids"]) + exp["missing"],
            "raw_reply_segment": rec.get("raw_reply_segment"),
            "note": exp["note"],
        }
        sheet04_rows.append(info)

    changed_240_245 = {
        ci for ci in numeric_cis
        if gt240[by_ci[ci]["name"]] != gt245[by_ci[ci]["name"]]
    }
    assert changed_240_245 == {"#25"}, (changed_240_245, {"#25"})
    assert sum(gt245.values()) == NEW_GT_SUM, f"GT245 sum {sum(gt245.values())} != {NEW_GT_SUM}"
    assert len(gt245) == NUMERIC_ROWS
    pos245 = sum(1 for v in gt245.values() if v > 0)
    zero245 = sum(1 for v in gt245.values() if v == 0)
    assert pos245 == POSITIVE_IMAGES and zero245 == ZERO_GT_IMAGES, (pos245, zero245)
    assert {n for n in gt240 if gt240[n] > 0} == {n for n in gt245 if gt245[n] > 0}, (
        "positive-image set changed between GT240 and GT245"
    )

    # ---- GT239 rejected historical alternative only: if #36 had been GT=1 (漏0) ----
    # Final user answer is 漏6 -> GT7, so GT239 is NOT the current or pending value.
    name36 = by_ci[RESOLVED36_CI]["name"]
    gt239 = dict(gt245)
    gt239[name36] = 1
    assert sum(gt239.values()) == GT239_SUM, f"GT239 sum {sum(gt239.values())} != {GT239_SUM}"
    changed_245_239 = {
        ci for ci in numeric_cis
        if gt245[by_ci[ci]["name"]] != gt239[by_ci[ci]["name"]]
    }
    assert changed_245_239 == {RESOLVED36_CI}, changed_245_239
    assert all(gt245[n] == gt239[n] for n in names if n != name36)

    # ---- independent CSV cross-check (updated a3_labeling_filled.csv) ----
    csv_path = FUSION / "a3_labeling_filled.csv"
    csv_num: dict[str, int] = {}
    csv_status: dict[str, str] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            csv_status[row["contact_index"]] = row.get("annotation_status", "")
            raw = (row.get("container_count_gt") or "").strip()
            try:
                csv_num[row["contact_index"]] = int(float(raw))
            except ValueError:
                continue
    assert len(csv_num) == NUMERIC_ROWS, f"CSV numeric rows {len(csv_num)} != {NUMERIC_ROWS}"
    assert sum(csv_num.values()) == NEW_GT_SUM, f"CSV numeric container sum {sum(csv_num.values())} != 245"
    for ci, name in ((s["contact_index"], s["name"]) for s in numeric_rows):
        assert csv_num.get(ci) == gt245[name], (
            f"CSV/GT245 mismatch at {ci}: csv={csv_num.get(ci)} gt245={gt245[name]}"
        )
    csv_diff_vs_gt240 = sorted(
        (ci for ci in csv_num if csv_num[ci] != gt240[by_ci[ci]["name"]]), key=lambda c: int(c[1:])
    )
    assert csv_diff_vs_gt240 == ["#25"], csv_diff_vs_gt240
    assert csv_num["#36"] == 7 and csv_num["#25"] == 7, (csv_num.get("#36"), csv_num.get("#25"))
    assert csv_num["#36"] == gt245[name36] == 7, "#36 final GT is 7 (confirmed1+missing6)"
    approx_rows = sorted(
        (ci for ci in csv_num if csv_status.get(ci) != "user_wechat_confirmed" and "approx" in csv_status.get(ci, "")),
        key=lambda c: int(c[1:]),
    )
    # Prefer explicit approx_* statuses; also expose all non-single-confirmed statuses for audit.
    non_exact_status: dict[str, str] = {
        ci: csv_status.get(ci, "") for ci in csv_num
        if csv_status.get(ci, "") not in ("user_wechat_confirmed", "single_user_wechat", "bbox_reconciled_user_wechat")
    }

    # ---- per-image GT rows ----
    gt_rows: list[dict[str, Any]] = []
    for s in numeric_rows:
        ci = s["contact_index"]
        name = s["name"]
        v241 = gt241[name]
        v240 = gt240[name]
        v245 = gt245[name]
        rec = records.get(ci)
        note = ""
        if ci in SHEET04_EXPECTED:
            note = SHEET04_EXPECTED[ci]["note"]
        elif ci in GT_UPDATE_NOTES:
            note = GT_UPDATE_NOTES[ci]
        elif ci in GT_CONFIRMED_UNCHANGED:
            note = "确认 1,2,3 都是容器，与旧 GT=3 一致；GT 不变"
        gt_rows.append({
            "contact_index": ci,
            "image": name,
            "gt241_historical": v241,
            "gt240_baseline": v240,
            "gt245_current": v245,
            "old_gt": v240,
            "new_gt": v245,
            "delta": v245 - v240,
            "changed": v240 != v245,
            "pending": False,
            "resolved_with_missing6": ci == RESOLVED36_CI,
            "delta_gt241_to_gt245": v245 - v241,
            "bucket_gt241": bucket_of(v241),
            "bucket_gt240": bucket_of(v240),
            "bucket_gt245": bucket_of(v245),
            "note": note,
            "confirmation_status": rec.get("status") if rec else None,
            "csv_annotation_status": csv_status.get(ci),
            "csv_container_count_gt": csv_num.get(ci),
        })

    # ---- changed rows detail: GT241 -> GT240 (historical r741) ----
    updates_241_240: list[dict[str, Any]] = []
    for ci in sorted(GT_UPDATES, key=lambda c: int(c[1:])):
        name = by_ci[ci]["name"]
        o = gt241[name]
        n = gt240[name]
        rec = records.get(ci, {})
        item: dict[str, Any] = {
            "contact_index": ci,
            "image": name,
            "old_gt": o,
            "new_gt": n,
            "delta": n - o,
            "bucket_old": bucket_of(o),
            "bucket_new": bucket_of(n),
            "note": GT_UPDATE_NOTES[ci],
            "confirmation_status": rec.get("status"),
            "confirmed_ids": rec.get("confirmed_ids"),
            "rejected_ids": rec.get("rejected_ids"),
            "missing_reported": rec.get("missing_reported"),
            "raw_reply_segment": rec.get("raw_reply_segment"),
        }
        if "plastic_jar_box_id" in rec:
            item["plastic_jar_box_id"] = rec.get("plastic_jar_box_id")
        updates_241_240.append(item)

    ci34 = "#34"
    name34 = by_ci[ci34]["name"]
    confirmed_unchanged_241_240 = {
        "contact_index": ci34,
        "image": name34,
        "old_gt": gt241[name34],
        "new_gt": gt240[name34],
        "note": "用户确认 1,2,3 都是容器，与旧 GT=3 一致；CSV annotation_status 仍为 approx_user_wechat（值不变）",
        "confirmation_status": records.get(ci34, {}).get("status"),
        "csv_annotation_status": csv_status.get(ci34),
    }

    # ---- changed rows detail: GT240 -> GT245 (current) ----
    updates_240_245: list[dict[str, Any]] = []
    for ci in ("#25",):
        name = by_ci[ci]["name"]
        rec = records.get(ci, {})
        updates_240_245.append({
            "contact_index": ci,
            "image": name,
            "old_gt": gt240[name],
            "new_gt": gt245[name],
            "delta": gt245[name] - gt240[name],
            "bucket_old": bucket_of(gt240[name]),
            "bucket_new": bucket_of(gt245[name]),
            "note": SHEET04_EXPECTED[ci]["note"],
            "confirmation_status": rec.get("status"),
            "confirmed_ids": rec.get("confirmed_ids"),
            "rejected_ids": rec.get("rejected_ids"),
            "missing_reported": rec.get("missing_reported"),
            "implied_container_count": rec.get("implied_container_count"),
            "raw_reply_segment": rec.get("raw_reply_segment"),
        })

    resolved_36_missing6 = {
        "contact_index": RESOLVED36_CI,
        "image": name36,
        "status": records[RESOLVED36_CI]["status"],
        "final_user_answer": "漏6个",
        "note": "用户终局确认漏6：confirmed 1 + missing_reported 6 = implied 7 = GT7（与旧GT7一致）；不再 pending，GT245 不变。",
        "raw_reply_segment": records[RESOLVED36_CI].get("raw_reply_segment"),
        "notes": records[RESOLVED36_CI].get("notes"),
        "gt241_old": gt241[name36],
        "gt240_baseline": gt240[name36],
        "gt245_current": gt245[name36],
        "csv_value_now": csv_num[RESOLVED36_CI],
        "confirmed_ids": [int(x) for x in records[RESOLVED36_CI]["confirmed_ids"]],
        "rejected_ids": [int(x) for x in records[RESOLVED36_CI]["rejected_ids"]],
        "missing_reported": int(records[RESOLVED36_CI].get("missing_reported") or 0),
        "confirmed_plus_missing": len(records[RESOLVED36_CI]["confirmed_ids"]) + int(records[RESOLVED36_CI].get("missing_reported") or 0),
        "implied_container_count": int(records[RESOLVED36_CI]["implied_container_count"]),
        "unexplained_gap": gt245[name36] - int(records[RESOLVED36_CI]["implied_container_count"]),
        "missing_total_final": 1 + 4 + 6 + 4,
        "rejected_alternative_if_gt1_had_been_confirmed": {
            "assumption": "historical sensitivity only: if #36 had been 漏0 -> GT=1",
            "image_gt": 1, "gt_total": GT239_SUM, "delta_vs_current": GT239_SUM - NEW_GT_SUM,
            "note": "NOT adopted. User finally confirmed 漏6, so #36 confirmed1 + missing6 = GT7; GT245 stands and GT239 is only retained in the explicitly rejected sensitivity fields.",
        },
    }

    def bucket_summary(gt: dict[str, int]) -> list[dict[str, Any]]:
        out = []
        for key, lo, hi in BUCKETS:
            ns = [n for n in names if lo <= gt[n] <= hi]
            out.append({"bucket": key, "images": len(ns), "gt": int(sum(gt[n] for n in ns))})
        return out

    return {
        "lanes": lanes,
        "img_probe": img,
        "v2": v2,
        "tiled": tiled,
        "ms_probe": ms,
        "light": light,
        "confirmations": conf,
        "scene_eval": scene,
        "r741": r741,
        "names": names,
        "by_ci": by_ci,
        "gt241": gt241,
        "gt240": gt240,
        "gt245": gt245,
        "gt239": gt239,
        "old_gt": gt240,
        "new_gt": gt245,
        "numeric_rows": numeric_rows,
        "gt_rows": gt_rows,
        "updates_241_240": updates_241_240,
        "confirmed_unchanged_241_240": confirmed_unchanged_241_240,
        "updates_240_245": updates_240_245,
        "sheet04_rows": sheet04_rows,
        "resolved_36_missing6": resolved_36_missing6,
        "changed_cis": ["#25"],
        "changed_cis_241_240": sorted(GT_UPDATES, key=lambda c: int(c[1:])),
        "changed_cis_245_239": [RESOLVED36_CI],
        "bucket_summary_gt241": bucket_summary(gt241),
        "bucket_summary_gt240": bucket_summary(gt240),
        "bucket_summary_gt245": bucket_summary(gt245),
        "bucket_summary_gt239": bucket_summary(gt239),
        "bucket_summary_old": bucket_summary(gt240),
        "bucket_summary_new": bucket_summary(gt245),
        "csv_num": csv_num,
        "csv_diff_vs_gt240": csv_diff_vs_gt240,
        "approx_rows": approx_rows,
        "non_exact_status": non_exact_status,
    }


# ---------------------------------------------------------------------------
# metric core
# ---------------------------------------------------------------------------
def compute_metrics(pred: dict[str, int], gt: dict[str, int]) -> dict[str, Any]:
    names = list(gt)
    if set(pred) != set(names):
        raise AssertionError(f"pred keys mismatch: missing={set(names)-set(pred)} extra={set(pred)-set(names)}")
    for n in names:
        if not isinstance(pred[n], int) or isinstance(pred[n], bool) or pred[n] < 0:
            raise AssertionError(f"bad pred count {n}: {pred[n]!r}")
    g = int(sum(gt.values()))
    p_total = int(sum(pred.values()))
    tp = int(sum(min(gt[n], pred[n]) for n in names))
    fp = int(sum(max(0, pred[n] - gt[n]) for n in names))
    fn = int(sum(max(0, gt[n] - pred[n]) for n in names))
    assert tp + fp == p_total, (tp, fp, p_total)
    assert tp + fn == g, (tp, fn, g)
    prec, rec, f1 = rate_triplet(tp, p_total, fn)

    buckets: list[dict[str, Any]] = []
    for key, lo, hi in BUCKETS:
        ns = [n for n in names if lo <= gt[n] <= hi]
        bg = int(sum(gt[n] for n in ns))
        bp = int(sum(pred[n] for n in ns))
        bt = int(sum(min(gt[n], pred[n]) for n in ns))
        bfp = int(sum(max(0, pred[n] - gt[n]) for n in ns))
        bfn = int(sum(max(0, gt[n] - pred[n]) for n in ns))
        assert bt + bfp == bp and bt + bfn == bg, (key, bt, bfp, bp, bfn, bg)
        buckets.append({
            "bucket": key,
            "images": len(ns),
            "gt": bg,
            "pred": bp,
            "tp": bt,
            "fp": bfp,
            "fn": bfn,
            "recall": round(bt / bg, 4) if bg else None,
        })
    anyhit = sum(1 for n in names if gt[n] > 0 and pred[n] > 0)
    positive_images = sum(1 for n in names if gt[n] > 0)
    zfp_img = sum(1 for n in names if gt[n] == 0 and pred[n] > 0)
    zfp_box = int(sum(pred[n] for n in names if gt[n] == 0))
    return {
        "images": len(names),
        "gt": g,
        "pred": p_total,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": r4(prec),
        "recall": r4(rec),
        "f1": r4(f1),
        "anyhit": anyhit,
        "anyhit_pos_images": anyhit,
        "positive_images": positive_images,
        "zfp_img": zfp_img,
        "zfp_box": zfp_box,
        "zero_gt_fp_images": zfp_img,
        "zero_gt_fp_count": zfp_box,
        "bucket_recall": {b["bucket"]: b["recall"] for b in buckets},
        "buckets": buckets,
    }


def metric_delta(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    op, or_, of = raw_rates(old)
    np_, nr, nf = raw_rates(new)
    out: dict[str, Any] = {
        "tp": new["tp"] - old["tp"],
        "fp": new["fp"] - old["fp"],
        "fn": new["fn"] - old["fn"],
        "anyhit": new["anyhit"] - old["anyhit"],
        "zfp_img": new["zfp_img"] - old["zfp_img"],
        "zfp_box": new["zfp_box"] - old["zfp_box"],
        "bucket_recall_pp": {},
        "bucket_gt": {},
    }
    for key, a, b in (("precision", op, np_), ("recall", or_, nr), ("f1", of, nf)):
        out[key] = None if (a is None or b is None) else round(b - a, 4)
        out[key + "_pp"] = None if (a is None or b is None) else round((b - a) * 100, 2)
    for bkey in TRACKED_BUCKETS:
        ob = next(b for b in old["buckets"] if b["bucket"] == bkey)
        nb = next(b for b in new["buckets"] if b["bucket"] == bkey)
        a = (ob["tp"] / ob["gt"]) if ob["gt"] else None
        b = (nb["tp"] / nb["gt"]) if nb["gt"] else None
        old["bucket_recall"][bkey], new["bucket_recall"][bkey]  # touch for clarity
        out["bucket_recall_pp"][bkey] = None if (a is None or b is None) else round((b - a) * 100, 2)
        out["bucket_gt"][bkey] = nb["gt"] - ob["gt"]
    return out


def container_checks(m: dict[str, Any]) -> dict[str, bool]:
    b410 = m["bucket_recall"]["4-10"]
    c1 = bool(m["recall"] is not None and m["recall"] >= 0.60)
    c2 = bool(b410 is not None and b410 >= 0.50)
    c3 = bool(m["zero_gt_fp_count"] <= 1)
    return {
        "container_R>=0.60": c1,
        "bucket_4_10_recall>=0.50": c2,
        "zero_gt_FP_boxes<=1": c3,
        "all_container_checks_passed": bool(c1 and c2 and c3),
    }


# ---------------------------------------------------------------------------
# stored old-metric validation (GT241)
# ---------------------------------------------------------------------------
def check_compact(old_m: dict[str, Any], stored: dict[str, Any]) -> list[str]:
    mism: list[str] = []
    for k in ("tp", "fp", "fn", "pred", "precision", "recall", "f1"):
        if k in stored and stored[k] != old_m[k]:
            mism.append(f"{k}: stored={stored[k]!r} recomputed={old_m[k]!r}")
    if "anyhit" in stored and stored["anyhit"] != old_m["anyhit_pos_images"]:
        mism.append(f"anyhit: stored={stored['anyhit']} recomputed={old_m['anyhit_pos_images']}")
    for k in ("zfp_img", "zfp_box"):
        if k in stored and stored[k] != old_m[k]:
            mism.append(f"{k}: stored={stored[k]} recomputed={old_m[k]}")
    if "buckets" in stored:
        sb = stored["buckets"]
        if not (isinstance(sb, list) and len(sb) == 4 and sb[0] is None):
            mism.append(f"buckets shape unexpected: {sb!r}")
        else:
            for i, key in enumerate(TRACKED_BUCKETS, start=1):
                if sb[i] != old_m["bucket_recall"][key]:
                    mism.append(f"bucket {key}: stored={sb[i]} recomputed={old_m['bucket_recall'][key]}")
    return mism


def check_v2(old_m: dict[str, Any], container: dict[str, Any], buckets: list[dict[str, Any]]) -> list[str]:
    mism: list[str] = []
    for k in ("images", "gt", "pred", "tp", "fp", "fn", "precision", "recall", "f1"):
        if container.get(k) != old_m[k]:
            mism.append(f"{k}: stored={container.get(k)!r} recomputed={old_m[k]!r}")
    for k_stored, k_ours in (
        ("anyhit_pos_images", "anyhit_pos_images"),
        ("positive_images", "positive_images"),
        ("zero_gt_fp_images", "zero_gt_fp_images"),
        ("zero_gt_fp_count", "zero_gt_fp_count"),
    ):
        if container.get(k_stored) != old_m[k_ours]:
            mism.append(f"{k_stored}: stored={container.get(k_stored)} recomputed={old_m[k_ours]}")
    if len(buckets) != len(old_m["buckets"]):
        mism.append(f"bucket count stored={len(buckets)} recomputed={len(old_m['buckets'])}")
    else:
        for sb, rb in zip(buckets, old_m["buckets"]):
            for k in ("images", "gt", "pred", "tp", "recall"):
                if sb.get(k) != rb.get(k):
                    mism.append(f"bucket {rb['bucket']} {k}: stored={sb.get(k)} recomputed={rb.get(k)}")
    return mism


def check_lane(old_m: dict[str, Any], stored: dict[str, Any], gt_old: dict[str, int]) -> list[str]:
    mism: list[str] = []
    if stored.get("images_evaluated") != old_m["images"]:
        mism.append(f"images: stored={stored.get('images_evaluated')} recomputed={old_m['images']}")
    for k in ("tp", "fp", "fn", "precision", "recall", "f1"):
        if stored.get(k) != old_m[k]:
            mism.append(f"{k}: stored={stored.get(k)!r} recomputed={old_m[k]!r}")
    per = {row["image"]: row for row in stored.get("per_image", [])}
    if len(per) != old_m["images"]:
        mism.append(f"stored per_image count={len(per)} recomputed={old_m['images']}")
    return mism


def check_lane_per_image(old_pred: dict[str, int], stored: dict[str, Any], gt_old: dict[str, int]) -> list[str]:
    mism: list[str] = []
    per = {row["image"]: row for row in stored.get("per_image", [])}
    if set(per) != set(old_pred):
        mism.append(f"per_image image set mismatch ({len(per)} vs {len(old_pred)})")
        return mism
    for n, row in per.items():
        p = old_pred[n]
        g = gt_old[n]
        exp = {
            "gt": g,
            "pred": p,
            "tp": min(g, p),
            "fp": max(0, p - g),
            "fn": max(0, g - p),
        }
        for k, v in exp.items():
            if row.get(k) != v:
                mism.append(f"per_image[{n}].{k}: stored={row.get(k)!r} recomputed={v!r}")
    return mism


# ---------------------------------------------------------------------------
# build all methods
# ---------------------------------------------------------------------------
def build_methods(data: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, dict[str, int]]]:
    names: list[str] = data["names"]
    gt241: dict[str, int] = data["gt241"]
    old_gt: dict[str, int] = data["old_gt"]      # GT240 baseline (r741 reconciled)
    new_gt: dict[str, int] = data["new_gt"]      # GT245 current (#36 final confirmed1+missing6=7)
    gt239: dict[str, int] = data["gt239"]        # rejected historical alternative (#36 GT=1 if 漏0)
    by_ci: dict[str, dict[str, Any]] = data["by_ci"]
    changed_cis: list[str] = data["changed_cis"]
    lanes, img, v2, tiled, ms_probe, light, scene = (
        data["lanes"], data["img_probe"], data["v2"], data["tiled"], data["ms_probe"], data["light"], data["scene_eval"]
    )

    methods: list[dict[str, Any]] = []
    pred_counts: dict[str, dict[str, int]] = {}

    def add(
        method_id: str,
        family: str,
        family_label: str,
        name: str,
        pred: dict[str, int],
        source_file: str,
        pred_basis: str,
        old_stored: dict[str, Any] | None = None,
        stored_kind: str = "compact",
        stored_reference: str = "",
        stored_buckets: list[dict[str, Any]] | None = None,
        duplicate_of: str | None = None,
        note: str = "",
        reconstruction: dict[str, Any] | None = None,
        per_image_check: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        assert set(pred) == set(names), f"{method_id}: pred names mismatch"
        m241 = compute_metrics(pred, gt241)
        old_m = compute_metrics(pred, old_gt)
        new_m = compute_metrics(pred, new_gt)
        m239 = compute_metrics(pred, gt239)
        assert m241["gt"] == GT241_SUM and old_m["gt"] == OLD_GT_SUM and new_m["gt"] == NEW_GT_SUM
        assert m239["gt"] == GT239_SUM
        delta = metric_delta(old_m, new_m)
        mism: list[str] = []
        if old_stored is not None:
            # Stored probe aggregates are under the historical GT241 labels.
            if stored_kind == "compact":
                mism = check_compact(m241, old_stored)
            elif stored_kind == "v2":
                assert stored_buckets is not None
                mism = check_v2(m241, old_stored, stored_buckets)
            elif stored_kind == "lanes":
                mism = check_lane(m241, old_stored, gt241)
            else:
                raise AssertionError(f"unknown stored_kind {stored_kind}")
        if per_image_check is not None:
            mism += per_image_check
        if mism:
            raise AssertionError(f"{method_id}: old stored metrics mismatch: {mism[:8]}")
        effects = changed_image_effects(pred, old_gt, new_gt, by_ci, changed_cis)
        historical_241 = {
            k: m241[k] for k in (
                "images", "gt", "pred", "tp", "fp", "fn", "precision", "recall", "f1",
                "anyhit", "positive_images", "zfp_img", "zfp_box",
                "zero_gt_fp_images", "zero_gt_fp_count",
            )
        }
        historical_241["bucket_recall"] = dict(m241["bucket_recall"])
        rec: dict[str, Any] = {
            "id": method_id,
            "family": family,
            "family_label": family_label,
            "name": name,
            "source_file": source_file,
            "pred_basis": pred_basis,
            "note": note,
            "duplicate_of": duplicate_of,
            "old": old_m,
            "new": new_m,
            "delta": delta,
            "gt241_historical": historical_241,
            "delta_gt241_to_gt245": metric_delta(m241, new_m),
            "rejected_alt_gt239_sensitivity": {
                "assumption": "#36 hypothetical GT=1 (漏0, implied1) -- REJECTED alternative; user finally confirmed 漏6 => GT7. Not current.",
                "metrics": m239,
                "delta_vs_gt245": metric_delta(new_m, m239),
            },
            "changed_image_effects": effects,
            "container_checks_old": container_checks(old_m),
            "container_checks_new": container_checks(new_m),
            "container_checks_gt241_historical": container_checks(m241),
            "old_stored_reference": stored_reference if old_stored is not None else None,
            "old_stored_match": (not mism) if old_stored is not None else None,
            "old_stored_mismatches": mism,
            "reconstruction": reconstruction,
        }
        methods.append(rec)
        pred_counts[method_id] = {n: int(pred[n]) for n in names}
        return rec

    # ---------------- (a) labeled lanes: lab_items_yolo + yolo11n COCO proxy ----------------
    lab_by_name = {im["name"]: im for im in lanes["lanes"]["lab_items_yolo"]["images"]}
    co_by_name = {im["name"]: im for im in lanes["lanes"]["yolo11n_coco_proxy"]["images"]}
    assert set(lab_by_name) >= set(names) and set(co_by_name) >= set(names)
    lab_pred = {n: int(lab_by_name[n]["groups"].get("container", 0)) for n in names}
    # groups container == number of dets tagged group=container (consistency)
    for n in names:
        dets = lab_by_name[n].get("dets", [])
        assert sum(1 for d in dets if d.get("group") == "container") == lab_pred[n]
    nano_pred = {n: int(co_by_name[n]["groups"].get("proxy_container", 0)) for n in names}
    for n in names:
        dets = co_by_name[n].get("dets", [])
        assert sum(1 for d in dets if d.get("group") == "proxy_container") == nano_pred[n]

    scene_m = scene["metrics"]
    scene_lab = scene_m["lab_items_yolo_container"]
    scene_co = scene_m["coco_proxy_container"]
    lab_pi_mism = check_lane_per_image(lab_pred, scene_lab, gt241)
    co_pi_mism = check_lane_per_image(nano_pred, scene_co, gt241)
    if lab_pi_mism or co_pi_mism:
        raise AssertionError(f"lane per-image mismatch: lab={lab_pi_mism[:3]} coco={co_pi_mism[:3]}")

    add(
        "lanes.lab_items_yolo_container", "labeled_lanes", "标注 lane（43图）", "lab_items_yolo（container 组）",
        lab_pred, "a3_labeled_lanes_43.json", "groups.container（容器组计数）",
        old_stored=scene_lab, stored_kind="lanes",
        stored_reference="a3_labeled_scene_eval_45.json#metrics.lab_items_yolo_container (old GT241; old per_image preds also matched)",
        per_image_check=lab_pi_mism,
        note="自训90+类实验室物品模型；默认conf，post-hoc dev对照。",
    )
    add(
        "lanes.yolo11n_coco_proxy_container", "labeled_lanes", "标注 lane（43图）", "yolo11n COCO proxy（bottle/cup/wine glass）",
        nano_pred, "a3_labeled_lanes_43.json", "groups.proxy_container（COCO nano proxy 容器计数）",
        old_stored=scene_co, stored_kind="lanes",
        stored_reference="a3_labeled_scene_eval_45.json#metrics.coco_proxy_container (old GT241; old per_image preds also matched)",
        per_image_check=co_pi_mism,
        note="COCO nano proxy（非 lab_items 自训模型）；GT241旧:TP86/FP1；GT240:TP87/FP0；GT245:TP87/FP0（GT245仅#25 FN+5）。",
    )

    # ---------------- (b) COCO-s imgsz 640/960/1280 ----------------
    img_results = img["results"]
    for tag in ("640", "960", "1280"):
        res = img_results[tag]
        boxes = res["per_image_boxes"]
        assert set(boxes) == set(old_gt)
        pred = {n: len(boxes[n]) for n in names}
        assert all(pred[n] == int(res["per_image_pred"][n]) for n in names), f"imgsz {tag}: boxes/pred mismatch"
        add(
            f"coco_s.imgsz.{tag}", "coco_s_imgsz", "COCO-s imgsz 敏感性", f"COCO-s @{tag}（单模型单尺度）",
            pred, "a3_coco_s_imgsz_probe.json", "len(per_image_boxes)==per_image_pred；跨类NMS0.5；conf0.25 640/960/1280",
            old_stored=res["metrics"], stored_kind="compact",
            stored_reference=f"a3_coco_s_imgsz_probe.json#results.{tag}.metrics (old GT241)",
            note="COCO proxy bottle/cup/wine glass；无新推理。",
        )
    coco_s_640 = {n: len(img_results["640"]["per_image_boxes"][n]) for n in names}
    coco_s_960 = {n: len(img_results["960"]["per_image_boxes"][n]) for n in names}
    coco_s_1280 = {n: len(img_results["1280"]["per_image_boxes"][n]) for n in names}

    # ---------------- (c) V2 bbox proposals: n_after_nms on 37 numeric GT rows ----------------
    v2_pred: dict[str, int] = {}
    for row in v2["per_image"]:
        if row.get("gtC") is None:
            continue
        assert int(row["gtC"]) == gt241[row["image"]], (
            f"V2 gtC mismatch {row['contact_index']}: {row['gtC']} vs GT241 {gt241[row['image']]}"
        )
        assert len(row["proposals"]) == int(row["n_after_nms"]), f"V2 proposals/n_after_nms mismatch {row['contact_index']}"
        v2_pred[row["image"]] = int(row["n_after_nms"])
    assert len(v2_pred) == NUMERIC_ROWS and set(v2_pred) == set(old_gt)
    add(
        "v2.bbox_proposals", "bbox_proposals_v2", "V2 框池", "V2 bbox proposals（n_after_nms）",
        v2_pred, "a3_bbox_proposals_v2.json", "per_image[].n_after_nms；跨源跨类NMS0.5；37个数值GT行（8个GT-null行排除）",
        old_stored=v2["metrics"]["container"], stored_kind="v2", stored_buckets=v2["metrics"]["buckets"],
        stored_reference="a3_bbox_proposals_v2.json#metrics.container + metrics.buckets (old GT241)",
        note="COCO n/s/m/l + YW-l/m 的V2框池；GT241旧数TP151/FP19；GT240 153/17；GT245见 new 字段；anyhit=23/26。",
    )

    # ---------------- (d) COCO-s tiled: full / tiles2x2 / tiles3x3 + unions ----------------
    tiled_cfg = tiled["summary"]["configs"]
    tiled_single_pred: dict[str, dict[str, int]] = {}
    for key, label in (("full", "tiled full"), ("tiles2x2", "tiled tiles2x2"), ("tiles3x3", "tiled tiles3x3")):
        cfg = tiled_cfg[key]
        boxes = cfg["per_image_boxes"]
        assert set(boxes) == set(old_gt)
        pred = {n: len(boxes[n]) for n in names}
        tiled_single_pred[key] = pred
        dup = "coco_s.imgsz.640" if key == "full" else None
        add(
            f"tiled.{key}", "coco_s_tiled", "COCO-s 重叠切块", label,
            pred, "a3_coco_s_tiled_probe.json", "len(per_image_boxes)；切块overlap10%回映 + 跨类NMS0.5（conf0.25/imgsz640）",
            old_stored=cfg["metrics"], stored_kind="compact",
            stored_reference=f"a3_coco_s_tiled_probe.json#summary.configs.{key}.metrics (old GT241)",
            duplicate_of=dup,
            note="tiled full 与 COCO-s@640 逐图预测相同（重复项，用于原探针校验，不另计独立方法）。" if dup else "",
        )
    # union per-image counts: merge saved per_image_boxes from both configs with greedy NMS0.5
    for a, b in (("full", "tiles2x2"), ("full", "tiles3x3"), ("tiles2x2", "tiles3x3")):
        ukey = f"{a}+{b}"
        A = tiled_cfg[a]["per_image_boxes"]
        B = tiled_cfg[b]["per_image_boxes"]
        pred: dict[str, int] = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw = list(A[n]) + list(B[n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        stored = tiled_cfg["unions"][ukey]["metrics"]
        add(
            f"tiled.union.{ukey}", "coco_s_tiled", "COCO-s 重叠切块", f"tiled union {a}+{b}",
            pred, "a3_coco_s_tiled_probe.json", "从两 config 的 per_image_boxes 拼接后重新贪心跨类NMS0.5（原探针同法；无推理）",
            old_stored=stored, stored_kind="compact",
            stored_reference=f"a3_coco_s_tiled_probe.json#summary.configs.unions.{ukey}.metrics (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "greedy cross-class NMS IoU0.5, conf desc, suppress IoU>0.5",
                "components": [a, b],
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
            },
            note="原探针只存 union 旧聚合；逐图pred由保存的两config逐图框NMS重建。",
        )

    # ---------------- (e1) COCO-s multiscale union probe (7 entries) ----------------
    ms_results = ms_probe["results"]
    assert set(ms_results) == {"640", "960", "1280", "640+960", "640+1280", "960+1280", "640+960+1280"}
    single_box_maps = {
        "640": img_results["640"]["per_image_boxes"],
        "960": img_results["960"]["per_image_boxes"],
        "1280": img_results["1280"]["per_image_boxes"],
    }
    dup_ms = {"640": "coco_s.imgsz.640", "960": "coco_s.imgsz.960", "1280": "coco_s.imgsz.1280"}
    for tag in ("640", "960", "1280"):
        pred = {n: len(single_box_maps[tag][n]) for n in names}
        add(
            f"ms.{tag}", "coco_s_multiscale_union", "COCO-s 多尺度并集", f"ms {tag}（单尺度）",
            pred, "a3_coco_s_multiscale_union_probe.json", "复用 a3_coco_s_imgsz_probe per_image_boxes（原union探针的640/960/1280条目）",
            old_stored=ms_results[tag], stored_kind="compact",
            stored_reference=f"a3_coco_s_multiscale_union_probe.json#results.{tag} (old GT241)",
            duplicate_of=dup_ms[tag],
            note="与对应 COCO-s imgsz 单尺度重复（用于原union探针校验）。",
        )
    for combo in ("640+960", "640+1280", "960+1280", "640+960+1280"):
        scales = combo.split("+")
        pred: dict[str, int] = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw: list[dict[str, Any]] = []
            for s in scales:
                raw += list(single_box_maps[s][n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        add(
            f"ms.{combo}", "coco_s_multiscale_union", "COCO-s 多尺度并集", f"ms union {combo}",
            pred, "a3_coco_s_multiscale_union_probe.json", "从 imgsz 逐图框按尺度拼接后重新贪心跨类NMS0.5（原探针同法；无推理）",
            old_stored=ms_results[combo], stored_kind="compact",
            stored_reference=f"a3_coco_s_multiscale_union_probe.json#results.{combo} (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "greedy cross-class NMS IoU0.5, conf desc, suppress IoU>0.5",
                "components": scales,
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
            },
            note="原探针只存 union 旧聚合；逐图pred由保存的 imgsz 逐图框NMS重建。",
        )

    # ---------------- (e2) lightweight ensemble probe (7 entries) ----------------
    light_summary = light["summary"]
    light_per_image_boxes = light["per_image_boxes"]
    assert set(light_per_image_boxes) == {"yw_s_lab_terms", "yw_s_broad_bottle"}
    yw_raw: dict[str, dict[str, list[dict[str, Any]]]] = {}
    yw_final: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for key in ("yw_s_lab_terms", "yw_s_broad_bottle"):
        assert set(light_per_image_boxes[key]) == set(old_gt)
        yw_raw[key] = {n: [dict(b) for b in light_per_image_boxes[key][n]] for n in names}
        yw_final[key] = {n: greedy_nms(yw_raw[key][n], NMS_IOU) for n in names}
    lab_raw_total = sum(len(v) for v in yw_raw["yw_s_lab_terms"].values())
    lab_kept_total = sum(len(v) for v in yw_final["yw_s_lab_terms"].values())
    broad_raw_total = sum(len(v) for v in yw_raw["yw_s_broad_bottle"].values())
    broad_kept_total = sum(len(v) for v in yw_final["yw_s_broad_bottle"].values())
    assert lab_raw_total == 83 and lab_kept_total == 68, (lab_raw_total, lab_kept_total)
    assert broad_raw_total == 62 and broad_kept_total == 62, (broad_raw_total, broad_kept_total)

    for key, prompt, stored_key, raw_total, kept_total in (
        ("yw_s_lab_terms", "lab_terms", "lab_terms", lab_raw_total, lab_kept_total),
        ("yw_s_broad_bottle", "broad_bottle", "broad_bottle", broad_raw_total, broad_kept_total),
    ):
        pred = {n: len(yw_final[key][n]) for n in names}
        add(
            f"light.{key}", "lightweight_ensemble", "轻量 ensemble（COCO-s + YW-s）", f"YW-s @640 {prompt}（单模型）",
            pred, "a3_lightweight_ensemble_probe.json", "保存的 per-image YW-s 原始框先做 per-source 贪心NMS0.5，再计预测框数",
            old_stored=light_summary["single_yw_s"][stored_key], stored_kind="compact",
            stored_reference=f"a3_lightweight_ensemble_probe.json#summary.single_yw_s.{stored_key} (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "per-source greedy cross-class NMS IoU0.5, conf desc",
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
            },
            note=f"保存的原始框 {raw_total} -> per-source NMS {kept_total} 框；old summary pred={light_summary['single_yw_s'][stored_key]['pred']} 被精确复现。",
        )
    # coco_n boxes: V2 raw_boxes source=="coco" are the COCO nano (yolo11n) boxes; verify counts == lane proxy counts
    v2_rows_all = {row["image"]: row for row in v2["per_image"]}
    coco_n_boxes: dict[str, list[dict[str, Any]]] = {}
    for n in names:
        row = v2_rows_all[n]
        bxs = [
            {"xyxy": b["xyxy"], "conf": b["conf"], "cls": b["cls"]}
            for b in row["raw_boxes"] if b.get("source") == "coco"
        ]
        coco_n_boxes[n] = bxs
        assert len(bxs) == nano_pred[n], f"coco_n raw boxes {len(bxs)} != lane nano pred {nano_pred[n]} for {n}"
    assert sum(len(v) for v in coco_n_boxes.values()) == sum(nano_pred.values()) == 87
    coco_nNMS_total = sum(len(greedy_nms(coco_n_boxes[n], NMS_IOU)) for n in names)
    # COCO-n alone has no stored old aggregate in the lightweight summary; no standalone method is added for it.

    coco_s_boxes = {n: [dict(b) for b in img_results["640"]["per_image_boxes"][n]] for n in names}
    yw_lab_boxes = yw_final["yw_s_lab_terms"]
    yw_broad_boxes = yw_final["yw_s_broad_bottle"]

    source_boxes: dict[str, dict[str, list[dict[str, Any]]]] = {
        "coco_n": coco_n_boxes,
        "coco_s": coco_s_boxes,
        "yw_s_lab_terms": yw_lab_boxes,
        "yw_s_broad_bottle": yw_broad_boxes,
    }

    def ensemble_pred(srcs: list[str]) -> tuple[dict[str, int], int, int]:
        pred: dict[str, int] = {}
        raw_total = 0
        kept_total = 0
        for n in names:
            raw: list[dict[str, Any]] = []
            for s in srcs:
                raw += list(source_boxes[s][n])
            kept = greedy_nms(raw, NMS_IOU)
            raw_total += len(raw)
            kept_total += len(kept)
            pred[n] = len(kept)
        return pred, raw_total, kept_total

    # coco_s single (duplicate of COCO-s@640; matches light summary coco_s)
    add(
        "light.coco_s", "lightweight_ensemble", "轻量 ensemble（COCO-s + YW-s）", "ensemble coco_s（=COCO-s@640）",
        coco_s_640, "a3_lightweight_ensemble_probe.json", "同 COCO-s@640 per_image_boxes",
        old_stored=light_summary["ensembles"]["coco_s"], stored_kind="compact",
        stored_reference="a3_lightweight_ensemble_probe.json#summary.ensembles.coco_s (old GT241)",
        duplicate_of="coco_s.imgsz.640",
        note="lightweight summary 的 coco_s 与 COCO-s@640 相同。",
    )

    ensemble_specs = [
        ("coco_s+yw_s_lab", "ensemble coco_s+yw_s_lab", ["coco_s", "yw_s_lab_terms"]),
        ("coco_s+yw_s_both", "ensemble coco_s+yw_s_both", ["coco_s", "yw_s_lab_terms", "yw_s_broad_bottle"]),
        ("coco_n+s", "ensemble coco_n+s", ["coco_n", "coco_s"]),
        ("coco_n+s+yw_s_lab", "ensemble coco_n+s+yw_s_lab", ["coco_n", "coco_s", "yw_s_lab_terms"]),
    ]
    for key, label, srcs in ensemble_specs:
        pred, raw_total, kept_total = ensemble_pred(srcs)
        add(
            f"light.{key}", "lightweight_ensemble", "轻量 ensemble（COCO-s + YW-s）", label,
            pred, "a3_lightweight_ensemble_probe.json", "保存逐图框按源拼接后贪心跨源/跨类NMS0.5（原探针同法；无推理）",
            old_stored=light_summary["ensembles"][key], stored_kind="compact",
            stored_reference=f"a3_lightweight_ensemble_probe.json#summary.ensembles.{key} (old GT241)",
            reconstruction={
                "type": "recomputed_per_image_from_saved_boxes",
                "nms": "greedy cross-source/cross-class NMS IoU0.5, conf desc, suppress IoU>0.5",
                "components": srcs,
                "raw_box_total": raw_total,
                "kept_box_total": kept_total,
                "old_aggregate_exact_match": True,
                "coco_n_source": "a3_bbox_proposals_v2.json per_image[].raw_boxes where source=='coco' (87 boxes on 37 images; per-image counts == nano lane proxy_container)",
                "yw_s_source": "a3_lightweight_ensemble_probe.json per_image_boxes, after per-source NMS0.5",
            },
            note="原 light summary 只存ensemble旧聚合；逐图pred由保存的源框NMS重建，旧聚合(TP/FP/FN/P/R/F1/anyhit/零GT/buckets)全部精确复现。",
        )

    return methods, pred_counts


def changed_image_effects(
    pred: dict[str, int],
    old_gt: dict[str, int],
    new_gt: dict[str, int],
    by_ci: dict[str, dict[str, Any]],
    changed_cis: list[str],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for ci in changed_cis:
        n = by_ci[ci]["name"]
        g0 = old_gt[n]
        g1 = new_gt[n]
        p = int(pred[n])
        o = {"tp": min(g0, p), "fp": max(0, p - g0), "fn": max(0, g0 - p)}
        nw = {"tp": min(g1, p), "fp": max(0, p - g1), "fn": max(0, g1 - p)}
        out.append({
            "contact_index": ci,
            "image": n,
            "pred": p,
            "gt_old": g0,
            "gt_new": g1,
            "old": o,
            "new": nw,
            "delta": {k: nw[k] - o[k] for k in ("tp", "fp", "fn")},
        })
    return out


# ---------------------------------------------------------------------------
# rankings / headlines
# ---------------------------------------------------------------------------
def build_rankings(methods: list[dict[str, Any]]) -> dict[str, Any]:
    unique = [m for m in methods if not m["duplicate_of"]]

    def entry(m: dict[str, Any]) -> dict[str, Any]:
        n = m["new"]
        return {
            "id": m["id"],
            "name": m["name"],
            "family": m["family"],
            "tp": n["tp"], "fp": n["fp"], "fn": n["fn"], "pred": n["pred"],
            "precision": n["precision"],
            "recall": n["recall"],
            "f1": n["f1"],
            "anyhit": n["anyhit"],
            "positive_images": n["positive_images"],
            "zero_gt_fp_images": n["zero_gt_fp_images"],
            "zero_gt_fp_count": n["zero_gt_fp_count"],
            "bucket_4_10_recall": n["bucket_recall"]["4-10"],
            "container_checks_new": m["container_checks_new"],
        }

    def sorted_by(idx: int) -> list[dict[str, Any]]:
        ordered = sorted(unique, key=lambda m: (-(_raw_f1_key(m, idx)), m["id"]))
        return [entry(m) for m in ordered]

    return {
        "unique_method_ids": [m["id"] for m in unique],
        "duplicate_method_ids": {m["id"]: m["duplicate_of"] for m in methods if m["duplicate_of"]},
        "by_f1": sorted_by(2),
        "by_recall": sorted_by(1),
        "by_precision": sorted_by(0),
    }


def _raw_f1_key(m: dict[str, Any], idx: int) -> float:
    p, r, f = raw_rates(m["new"])
    val = (p, r, f)[idx]
    return float(val) if val is not None else -1.0


def build_container_gates(methods: list[dict[str, Any]], rankings: dict[str, Any]) -> dict[str, Any]:
    unique_ids = set(rankings["unique_method_ids"])
    unique = [m for m in methods if m["id"] in unique_ids]
    passing_gt241 = [m["id"] for m in unique if m["container_checks_gt241_historical"]["all_container_checks_passed"]]
    passing_gt240 = [m["id"] for m in unique if m["container_checks_old"]["all_container_checks_passed"]]
    passing_gt245 = [m["id"] for m in unique if m["container_checks_new"]["all_container_checks_passed"]]
    passing_gt239 = [
        m["id"] for m in unique
        if container_checks(m["rejected_alt_gt239_sensitivity"]["metrics"])["all_container_checks_passed"]
    ]
    all_checks = {}
    for m in methods:
        m239 = m["rejected_alt_gt239_sensitivity"]["metrics"]
        all_checks[m["id"]] = {
            "gt241_historical": m["container_checks_gt241_historical"],
            "gt240_baseline": m["container_checks_old"],
            "gt245_current": m["container_checks_new"],
            "gt239_rejected_alt_not_adopted": container_checks(m239),
            "unchanged_gt240_to_gt245": m["container_checks_old"] == m["container_checks_new"],
        }
    return {
        "definition": "post-hoc container-only checks inherited from old probes: recall>=0.60 AND bucket_4_10 recall>=0.50 AND zero-GT FP boxes<=1. Heat hit / sampled-box validity / bbox GT are NOT assessed here and these checks are NOT acceptance.",
        "passing_gt241_historical": passing_gt241,
        "passing_gt240_baseline": passing_gt240,
        "passing_gt245_current": passing_gt245,
        "passing_gt239_rejected_alt_not_adopted": passing_gt239,
        "membership_unchanged_gt241_to_gt245": set(passing_gt241) == set(passing_gt245),
        "membership_unchanged_gt240_to_gt245": set(passing_gt240) == set(passing_gt245),
        "by_method": all_checks,
    }


# ---------------------------------------------------------------------------
# Markdown helpers
# ---------------------------------------------------------------------------
def f4(x: float | None) -> str:
    return "—" if x is None else f"{x:.4f}"


def fpct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.2f}%"


def fpp(x: float | None) -> str:
    return "—" if x is None else f"{x:+.2f}"


def f_arrow(old: float | None, new: float | None, kind: str = "f4") -> str:
    fmt = {"f4": f4, "pct": fpct}[kind]
    return f"{fmt(old)} → {fmt(new)}"


def bucket_arrow(old: float | None, new: float | None, dpp: float | None) -> str:
    if old is None or new is None:
        return "—"
    return f"{old:.4f} → {new:.4f} ({fpp(dpp)}pp)"


def delta_cell(e: dict[str, Any]) -> str:
    parts = []
    for k, lab in (("tp", "TP"), ("fp", "FP"), ("fn", "FN")):
        v = e["delta"][k]
        if v:
            parts.append(f"{lab}{v:+d}")
    return "/".join(parts) if parts else "—"


# ---------------------------------------------------------------------------
# main report builder
# ---------------------------------------------------------------------------
def _legacy_build_report_r741() -> tuple[dict[str, Any], str]:
    data = build_gt()
    old_gt, new_gt = data["old_gt"], data["new_gt"]
    names = data["names"]
    changed_cis = data["changed_cis"]
    by_ci = data["by_ci"]
    methods, pred_counts = build_methods(data)
    by_id = {m["id"]: m for m in methods}
    assert len(methods) == 26, len(methods)
    assert len(by_id) == 26

    # duplicate consistency: duplicate methods must have identical per-image pred counts as canonical
    for m in methods:
        if m["duplicate_of"]:
            canonical = m["duplicate_of"]
            assert canonical in pred_counts, (m["id"], canonical)
            assert pred_counts[m["id"]] == pred_counts[canonical], (
                f"duplicate {m['id']} pred counts differ from {canonical}"
            )

    # fundamental post-conditions
    for m in methods:
        o, n, d = m["old"], m["new"], m["delta"]
        assert o["gt"] == 241 and n["gt"] == 240
        assert o["images"] == n["images"] == 37
        assert o["pred"] == n["pred"]
        assert o["anyhit"] == n["anyhit"] and d["anyhit"] == 0
        assert o["zfp_img"] == n["zfp_img"] and o["zfp_box"] == n["zfp_box"]
        assert d["zfp_img"] == 0 and d["zfp_box"] == 0
        assert m["old_stored_match"] is True, m["id"]
        assert sum(b["gt"] for b in n["buckets"]) == 240
        assert sum(b["images"] for b in n["buckets"]) == 37
        assert n["buckets"][0]["gt"] == 0 and n["buckets"][0]["tp"] == 0

    rankings = build_rankings(methods)
    gates = build_container_gates(methods, rankings)

    # ---- headlines ----
    f1_rank = rankings["by_f1"]
    rec_rank = rankings["by_recall"]
    prec_rank = rankings["by_precision"]
    unique = [m for m in methods if not m["duplicate_of"]]
    # rankings entries already carry id/name/tp/fp/fn/precision/recall/f1/zero_gt_fp_count
    zero_new = [e for e in f1_rank if e["zero_gt_fp_count"] == 0]  # f1_rank is F1-desc
    zero_rec = sorted(
        [e for e in rec_rank if e["zero_gt_fp_count"] == 0],
        key=lambda e: (-(e["recall"] if e["recall"] is not None else -1.0), e["id"]),
    )
    f1_down = []
    for m in methods:
        op, or_, of = raw_rates(m["old"])
        np_, nr, nf = raw_rates(m["new"])
        if of is not None and nf is not None and nf < of:
            f1_down.append(m["id"])
    rec_down = []
    for m in methods:
        op, or_, of = raw_rates(m["old"])
        np_, nr, nf = raw_rates(m["new"])
        if or_ is not None and nr is not None and nr < or_:
            rec_down.append(m["id"])

    headlines = {
        "best_f1": f1_rank[0],
        "best_recall": rec_rank[0],
        "best_precision": prec_rank[0],
        "best_f1_among_zero_gt_fp_zero": {
            "id": zero_new[0]["id"], "f1": zero_new[0]["f1"], "recall": zero_new[0]["recall"],
            "precision": zero_new[0]["precision"], "tp": zero_new[0]["tp"], "fp": zero_new[0]["fp"], "fn": zero_new[0]["fn"],
        },
        "best_recall_among_zero_gt_fp_zero": {
            "id": zero_rec[0]["id"], "recall": zero_rec[0]["recall"], "f1": zero_rec[0]["f1"],
            "precision": zero_rec[0]["precision"],
        },
        "f1_decreased_methods": f1_down,
        "recall_decreased_methods": rec_down,
        "anyhit_unchanged_all": True,
        "zero_gt_fp_unchanged_all": True,
        "positive_images": 26,
        "zero_gt_images": 11,
        "old_gt_sum": 241,
        "new_gt_sum": 240,
        "gt_delta": -1,
    }

    inputs = []
    for fname in INPUT_FILES:
        p = FUSION / fname
        inputs.append({"file": f"reports/fusion/{fname}", "bytes": p.stat().st_size, "sha256": sha256_file(p)})

    gt_recon = {
        "old_gt_sum": OLD_GT_SUM,
        "new_gt_sum": NEW_GT_SUM,
        "delta_sum": NEW_GT_SUM - OLD_GT_SUM,
        "numeric_rows": NUMERIC_ROWS,
        "positive_images": POSITIVE_IMAGES,
        "zero_gt_images": ZERO_GT_IMAGES,
        "changed_rows": data["updates"],
        "confirmed_unchanged": data["confirmed_unchanged"],
        "bucket_summary_old": data["bucket_summary_old"],
        "bucket_summary_new": data["bucket_summary_new"],
        "approx_rows_note": {
            "csv_annotation_status_approx": data["approx_rows"],
            "other_non_standard_statuses": data["non_exact_status"],
            "note": "7 approx_user_wechat rows still included in both old/new sums as before (#17,#23,#26,#33,#34,#35,#39). #34 confirmed=3 unchanged; CSV status still approx_user_wechat. All other 30 numeric rows are user/single/bbox-reconciled confirmed.",
        },
        "provenance": {
            "old_gt_source": "reports/fusion/a3_labeled_lanes_43.json#images_selected[].container_gt (old labels; sum 241)",
            "new_gt_source": "expected map from final WeChat bbox/voice clarifications; cross-checked against a3_bbox_human_confirmations.json#records[*].gt_container_updated AND updated a3_labeling_filled.csv (numeric sum 240; 37 rows; all 37 values equal new_gt)",
            "confirmations_updated_at": data["confirmations"].get("updated_at"),
            "csv_check": {
                "numeric_rows": len(data["csv_num"]),
                "sum": sum(data["csv_num"].values()),
                "matches_new_gt_all_rows": True,
            },
            "notes": {
                "#19": "GT=1 final (plastic jar). Box ID (1 or 2) never enters these count-only metrics; confirmation record plastic_jar_box_id=2. No effect either way.",
                "#41": "GT=4 = confirmed containers 1,2,4 + 1 reported missed container; 3 windows is not a container. missing1 enters GT only (no predicted box needed).",
                "#18": "Resolved: two boxes both containers -> GT2 (was3).",
                "#45": "Resolved: five boxes all containers -> GT5 (was2).",
                "#34": "Confirmed 1,2,3 all containers; GT stays 3 (old/new same).",
            },
        },
    }

    evaluation = {
        "scope": "37 A3 numeric-GT real-EHS dev images (same 37 as old; 26 positive/11 zero); scene count-level only",
        "metric_definition": {
            "per_image": "tp=min(gt,pred); fp=max(0,pred-gt); fn=max(0,gt-pred); pred=sum(pred); gt=sum(gt)=240",
            "precision": "micro TP / total predicted boxes (count-level)",
            "recall": "micro TP / total GT=240",
            "f1": "2*TP/(2*TP+FP+FN)",
            "anyhit": "images with gt>0 AND pred>0 (out of 26 positive images)",
            "zero_gt_fp": "images with gt==0 and pred>0 (out of 11 zero-GT images) / sum(max(0,pred-gt)) over gt==0 images = boxes",
            "buckets": "by GT count: 0 | 1-3 | 4-10 | >10 (>=11); recall = sum(min(gt,pred))/sum(gt) in bucket; bucket 0 has gt=0 so recall n/a and pred=FP boxes",
            "important": "count-level ceiling (TP=min per image), NOT bbox matching/IoU/mAP; no object/bbox GT for real-EHS; post-hoc dev; not blind; not acceptance",
        },
        "old_gt": 241,
        "new_gt": 240,
        "positive_images": 26,
        "zero_gt_images": 11,
        "n_method_records": 26,
        "n_unique_methods": 21,
        "duplicate_rule": "tiled.full, ms.640/960/1280, light.coco_s repeat COCO-s imgsz 640/960/1280 same per-image predictions; kept for original-probe verification only, not counted as independent methods",
        "reconstruction": {
            "no_model_inference_no_api": True,
            "union_and_ensemble_per_image_counts": "recomputed from SAVED per-image boxes only, with greedy cross-class/cross-source NMS IoU0.5 (conf desc; suppress IoU>0.5); old GT241 aggregate metrics reproduced exactly for every such record before applying GT240.",
            "yw_s_lab_terms": "saved per-image boxes 83 raw -> per-source NMS0.5 -> 68 final (matches old summary pred=68)",
            "yw_s_broad_bottle": "saved per-image boxes 62 raw -> per-source NMS0.5 -> 62 final",
            "coco_n_boxes_for_light_ensembles": "a3_bbox_proposals_v2.json per_image[].raw_boxes where source=='coco' (87 boxes on 37 images; per-image counts equal yolo11n lane proxy_container counts)",
            "coco_s_boxes_for_light_ensembles": "a3_coco_s_imgsz_probe.json results.640.per_image_boxes (119 boxes; equals COCO-s@640)",
        },
    }

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "round": ROUND,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": "A3 reconciled container scene-count evaluation under r741 human bbox clarification (GT 241 -> 240)",
        "protection": {
            "cloud_api_called": False,
            "model_inference_called": False,
            "existing_inputs_modified": False,
            "blind_v1_v2_touched": False,
            "default_changed": False,
            "git_commit_or_push": False,
            "only_outputs": [
                "scripts/a3_reconciled_eval_r741.py",
                "reports/fusion/a3_reconciled_eval_r741.json",
                "reports/fusion/a3_reconciled_eval_r741.md",
            ],
        },
        "inputs": inputs,
        "headlines": headlines,
        "gt_reconciliation": gt_recon,
        "gt_rows": data["gt_rows"],
        "evaluation": evaluation,
        "rankings": rankings,
        "container_gates": gates,
        "methods": methods,
        "per_image_pred_counts": pred_counts,
        "supersedes": {
            "statement": "旧 GT241 口径的全部 A3 容器场景计数旧数字作废；所有仍引用 GT241 的旧表/旧摘要/旧状态均被本表 GT240 重算结果取代。旧报告文件保留仅为历史/诊断记录，不再作为当前口径。",
            "old_gt_docs": OLD_GT_DOCS_SUPERSEDED,
            "scope_note": "本表覆盖任务指定的线上容器方法族（标注 lane×2 + COCO-s imgsz×3 + V2框池×1 + tiled×6 + 多尺度并集×7 + 轻量ensemble×7 = 26条/21独立方法）。未在本次列表内的旧方法若仍引用GT241，其旧值同样不得作为当前口径引用。",
        },
        "limitations": [
            "post-hoc dev；非盲测；non-blind；未接触blind_v1/v2。",
            "场景计数粗评：每图 TP=min(gt,pred) 是计数级上限，不是 bbox 匹配/IoU/mAP；real-EHS 无 object/bbox GT。",
            "新GT仍含旧口径的7个近似行（CSV annotation_status=approx_user_wechat: #17,#23,#26,#33,#34,#35,#39）；#34确认3不变但CSV状态仍approx。",
            "#19 GT=1；框号(1/2)不进入任何计数指标，无影响（确认记录 plastic_jar_box_id=2）。#41 GT4含漏计1；missing1只抬高GT，不需要预测框即可计入FN减少。",
            "union/ensemble 的逐图pred由保存框离线NMS重建（原探针同法；旧GT241聚合逐项精确复现）；非新推理，但也非独立测量的新预测。",
            "#41 missing1 无预测框可对应，因此所有方法的 TP 都不可能因该漏项直接增加；它只使GT+1。",
            "任何旧GT241数字（P/R/F1/TP/FP/FN/桶/anyhit/零GT）不得与GT240新表混用。",
        ],
        "reproduce": {
            "command": ".venv\\Scripts\\python.exe scripts\\a3_reconciled_eval_r741.py",
            "outputs": ["reports/fusion/a3_reconciled_eval_r741.json", "reports/fusion/a3_reconciled_eval_r741.md"],
            "runtime": "pure local JSON/CSV processing; no torch, no model, no network",
        },
    }

    md = render_markdown(report, data)
    return report, md


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------
FEATURED = [
    ("tiled.union.full+tiles3x3", "最高 F1；容器三项门槛通过；零GT 1图/1框"),
    ("tiled.union.tiles2x2+tiles3x3", "最高 R；容器三项门槛通过；零GT 1图/1框"),
    ("ms.640+960+1280", "零GT FP=0 中最高 F1；但 4-10桶 <50%"),
    ("v2.bbox_proposals", "V2 框池；容器三项门槛通过；anyhit 23/26"),
    ("tiled.union.full+tiles2x2", "容器三项门槛通过；零GT 0/0"),
    ("ms.960+1280", "多尺度两尺度并集；R 61.67%"),
    ("coco_s.imgsz.960", "单模型单尺度最佳 F1"),
    ("coco_s.imgsz.640", "流式操作点；P 99.16%；零GT 0/0"),
    ("light.coco_n+s+yw_s_lab", "轻量 ensemble 最佳 F1/R；zeroGT 1图/1框"),
    ("lanes.yolo11n_coco_proxy_container", "COCO nano proxy；新 GT 下 P=100%"),
    ("lanes.lab_items_yolo_container", "lab_items 对照；低召回 R 5.00%；零GT 2图/2框"),
]


def _legacy_render_markdown_r741(report: dict[str, Any], data: dict[str, Any]) -> str:
    md: list[str] = []
    A = md.append
    head = report["headlines"]
    gr = report["gt_reconciliation"]
    by_id = {m["id"]: m for m in report["methods"]}
    names = data["names"]
    changed_cis = data["changed_cis"]
    old_gt, new_gt = data["old_gt"], data["new_gt"]

    A("# A3 容器场景计数重算（r741；人工 bbox 复核后 GT 241→240）")
    A("")
    A(f"- 生成时间（UTC）：{report['generated_at']}；round：`{report['round']}`；schema：`{report['schema']}`。")
    A("- **零 API、零模型推理、无新预测**：只读取既有逐图框/预测（`reports/fusion/a3_*.json` + 已更新 GT CSV），重算所有指定线上容器方法族。")
    A("- **范围**：37 张 A3 数值 GT 图（同旧口径）：**26 正图 / 11 零 GT 图**；容器 GT 旧 241 → 新 **240**（Δ=-1）。")
    A("- **口径**：场景计数粗评、post-hoc dev、非盲、无 bbox/object GT、非 mAP、非验收；TP=min(gt,pred) 是计数级上限，不代表框对得上。")
    A("")
    A("## 0. 必读结论（TL;DR）")
    A("")
    A("- **新容器 GT=240，旧 GT=241 → 全部旧 GT241 容器数字作废，以本表 GT240 为准**（旧报告只留作历史；见 §8 取代声明）。")
    A("- GT 变更 7 图：`#14 4→3, #18 3→2, #19 2→1, #28 3→2, #41 3→4, #42 5→4, #45 2→5`；`#34=3` 不变；**#41 确认 1,2,4 + 漏计 1 计入 GT4**；**#19 GT=1，框号不影响计数指标**；#18/#41/#45 均已最终确认。")
    A("- 37 数值行、26 正图、11 零 GT 图均不变；所以 **anyhit 与零 GT FP 对所有方法旧=新（Δ=0）**：anyhit 只取决于正图集合，零 GT FP 只取决于零 GT 图集合。")
    bf_new = by_id[head["best_f1"]["id"]]["new"]
    bf_b = bf_new["bucket_recall"]
    A(f"- **最高 F1**：`{head['best_f1']['name']}` — TP/FP/FN **{head['best_f1']['tp']}/{head['best_f1']['fp']}/{head['best_f1']['fn']}**，P **{head['best_f1']['precision']:.4f}**，R **{fpct(head['best_f1']['recall'])}**，F1 **{head['best_f1']['f1']:.4f}**；anyhit {head['best_f1']['anyhit']}/26；零GT {head['best_f1']['zero_gt_fp_images']}图/{head['best_f1']['zero_gt_fp_count']}框；桶 1-3/4-10/>10 = {bf_b['1-3']:.4f} / {bf_b['4-10']:.4f} / {bf_b['>10']:.4f}。")
    A(f"- **最高 R**：`{head['best_recall']['name']}` — R **{fpct(head['best_recall']['recall'])}**，P {head['best_recall']['precision']:.4f}，F1 {head['best_recall']['f1']:.4f}；TP/FP/FN {head['best_recall']['tp']}/{head['best_recall']['fp']}/{head['best_recall']['fn']}。")
    A(f"- **最高 P（独立方法）**：`{head['best_precision']['name']}` — P **{fpct(head['best_precision']['precision'])}**，R {fpct(head['best_precision']['recall'])}，F1 {head['best_precision']['f1']:.4f}；零GT 0/0。")
    zf = head["best_f1_among_zero_gt_fp_zero"]
    zr = head["best_recall_among_zero_gt_fp_zero"]
    A(f"- **零 GT FP=0 中最高 F1**：`{zf['id']}` — P {zf['precision']:.4f} / R {fpct(zf['recall'])} / F1 **{zf['f1']:.4f}**，TP/FP/FN {zf['tp']}/{zf['fp']}/{zf['fn']}；零GT 0/0，但 4–10 桶仅 {by_id[zf['id']]['new']['bucket_recall']['4-10']:.4f}（<0.50）。")
    A(f"- **零 GT FP=0 中最高 R**：`{zr['id']}` — R {fpct(zr['recall'])} / P {zr['precision']:.4f} / F1 {zr['f1']:.4f}（容器三项门槛通过）。")
    A(f"- **唯一 F1 下降的方法**：`{'`, `'.join(head['f1_decreased_methods']) if head['f1_decreased_methods'] else '无'}`（tiles3x3：旧 161/33/80 → 新 160/34/80；主因 #18 GT3→2 时 pred4 从 TP3+FP1 变 TP2+FP2 → TP−1/FP+1）。其余方法 F1 持平或上升。")
    A(f"- 容器-only 门槛（沿用旧探针：R≥60% 且 4–10桶≥50% 且 零GT框≤1）新 GT 通过者：`{'`, `'.join(report['container_gates']['passing_new_GT240'])}`；**旧/新通过集合相同**，但 heat/validity 未评估→非验收（见 §7）。")
    A("")
    A("### 0.1 关键方法速查（新 GT240；全量 26 条见 §3）")
    A("")
    A("| 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 / 4-10 / >10 | 备注 |")
    A("|---|---:|---:|---:|---:|---|---|---|---|")
    for mid, note in FEATURED:
        m = by_id[mid]
        n = m["new"]
        b = n["bucket_recall"]
        dag = "†" if m["duplicate_of"] else ""
        A(f"| {m['name']}{dag} | {n['tp']}/{n['fp']}/{n['fn']} | {n['precision']:.4f} | {fpct(n['recall'])} | {n['f1']:.4f} | {n['anyhit']}/26 | {n['zfp_img']}/{n['zfp_box']} | {b['1-3']:.4f} / {b['4-10']:.4f} / {b['>10']:.4f} | {note} |")
    A("")
    A("> † 重复项：与对应 COCO-s imgsz 单尺度逐图预测完全相同，仅用于校验原探针，不另计独立方法。")
    A("")

    # ---- §1 GT ----
    A("## 1. GT 变更与校验")
    A("")
    A("| contact | 图像 | 旧 GT | 新 GT | Δ | 桶 旧→新 | 用户确认依据 | 确认状态 |")
    A("|---|---|---:|---:|---:|---|---|---|")
    for u in gr["changed_rows"]:
        A(f"| {u['contact_index']} | `{u['image']}` | {u['old_gt']} | {u['new_gt']} | {u['delta']:+d} | {u['bucket_old']}→{u['bucket_new']} | {u['note']} | {u['confirmation_status']} |")
    cu = gr["confirmed_unchanged"]
    A(f"| {cu['contact_index']} | `{cu['image']}` | {cu['old_gt']} | {cu['new_gt']} | 0 | {bucket_of(cu['old_gt'])}→{bucket_of(cu['new_gt'])} | {cu['note']} | {cu['confirmation_status']} |")
    A("")
    A(f"- **校验**：37 数值行；old ΣGT=**{gr['old_gt_sum']}**，new ΣGT=**{gr['new_gt_sum']}**（Δ={gr['delta_sum']:+d}），正图 26 / 零图 11 不变；实际改变的 contact 集合 = 指定 7 图；`a3_bbox_human_confirmations.json` 的 previous/updated 值与 `a3_labeling_filled.csv` 的 37 个数值全部一致（CSV 数值合计 {gr['provenance']['csv_check']['sum']}）。")
    A(f"- **#19**：新 GT=1（塑料罐）；确认记录 `plastic_jar_box_id`={gr['changed_rows'][2].get('plastic_jar_box_id', '—')}，但框号不参与任何计数指标→对全部指标无影响。")
    A("- **#41**：GT=4 = 确认容器 1,2,4 + 漏计 1（3 号是窗户不算）；missing1 只计入 GT（使 FN 减少），不产生预测框，也不会直接增加任何方法 TP。")
    A("- **#18 / #41 / #45**：均已最终确认并落入新 GT；`#34=3` 确认不变（CSV annotation_status 仍为 `approx_user_wechat`，值不变）。")
    A(f"- **近似行 caveat**：CSV 仍标 `approx_user_wechat` 的 7 行为 `{'`, `'.join(gr['approx_rows_note']['csv_annotation_status_approx'])}`（旧口径已含≈行；本次只改用户明确确认的数值，未重新估计其余近似行）。")
    A("")
    A("### 1.1 桶的 GT/图数（旧→新）")
    A("")
    A("| 桶 | 旧 GT241：图 / GT | 新 GT240：图 / GT | 变化 |")
    A("|---|---:|---:|---|")
    bo = {b["bucket"]: b for b in gr["bucket_summary_old"]}
    bn = {b["bucket"]: b for b in gr["bucket_summary_new"]}
    for key in ("0", "1-3", "4-10", ">10"):
        o, n = bo[key], bn[key]
        A(f"| {key} | {o['images']} / {o['gt']} | {n['images']} / {n['gt']} | 图 {n['images']-o['images']:+d}，GT {n['gt']-o['gt']:+d} |")
    A(f"| **合计** | **37 / 241** | **37 / 240** | **图 0，GT −1** |")
    A("")
    A("- 桶定义：按 GT 计数 `0`、`1-3`、`4-10`、`>10`（≥11）；桶 0 的 GT=0，无 recall；其 pred 框数即零 GT FP 框数。")
    A("- 桶成员迁移：#14 4→3（4-10→1-3）、#41 3→4（1-3→4-10）、#45 2→5（1-3→4-10）；#42 5→4 留 4-10；#18/#19/#28 留 1-3。")
    A("")

    # ---- §2 methods ----
    A("## 2. 口径与逐图重建方法（零模型推理）")
    A("")
    A("- **每图计数指标**：`tp=min(gt,pred)`、`fp=max(0,pred-gt)`、`fn=max(0,gt-pred)`；`pred=Σpred`；`P=TP/pred`、`R=TP/240`、`F1=2TP/(2TP+FP+FN)`。")
    A("- **anyhit**：GT>0 且 pred>0 的正图数（分母 26）；**零GT FP**：GT=0 且 pred>0 的图数 / 这些零 GT 图上的 pred 框总数（分母 11 图）。")
    A("- **(a) 标注 lane**：`a3_labeled_lanes_43.json` 的 `groups.container`（lab_items_yolo）/ `groups.proxy_container`（yolo11n COCO nano proxy）；与 `a3_labeled_scene_eval_45.json` 的旧逐图 pred 完全一致。")
    A("- **(b) COCO-s imgsz**：`a3_coco_s_imgsz_probe.json` results `640/960/1280` 的 `per_image_boxes` 框数（= `per_image_pred`）；单模型单尺度；conf0.25、跨类NMS0.5。")
    A("- **(c) V2 框池**：`a3_bbox_proposals_v2.json` `per_image[].n_after_nms`（37 个数值 GT 行；8 个 GT-null 行排除；V2 old gtC 与旧 GT 逐图核对相同）。")
    A("- **(d) COCO-s tiled**：`full/tiles2x2/tiles3x3` 直接用各 config 的 `per_image_boxes` 框数；3 个 union 原文件只存旧聚合，逐图 pred 由两个 config 的 `per_image_boxes` 拼接后**重新贪心跨类 NMS IoU0.5**（conf 降序；IoU>0.5 抑制）得到（原探针文档同法：`从各config per_image_boxes重新NMS0.5合并`）。")
    A("- **(e1) 多尺度并集**：`640/960/1280` 单尺度复用 imgsz 逐图框（与 ms 探针旧单尺度聚合一致）；`640+960 / 640+1280 / 960+1280 / 640+960+1280` 由保存的 imgsz 逐图框按尺度拼接后同法 NMS0.5 得到逐图 pred。")
    A("- **(e2) 轻量 ensemble**：单 YW-s 用 `a3_lightweight_ensemble_probe.json` 保存的逐图原始框先做 per-source NMS0.5（lab_terms 83→68 框；broad_bottle 62→62 框）；coco_s=COCO-s@640 的 119 框；coco_n=V2 `per_image[].raw_boxes` 中 `source=='coco'` 的 87 框（逐图数与 nano lane 的 `groups.proxy_container` 相同）；ensemble 逐图 pred = 源框拼接后跨源/跨类贪心 NMS0.5。")
    A("- **关键校验**：所有 26 条方法的**旧 GT241 聚合指标**均与旧文件存储值逐项精确一致（TP/FP/FN/pred/P/R/F1、anyhit、零GT图/框、桶 recall；lanes 另逐图匹配旧 per_image）。union/ensemble 的逐图重建也逐一复现旧聚合（含桶），故不是新推理，只是既有框的确定性重算。")
    A("")

    # ---- §3 new results ----
    A("## 3. 新 GT240 全量结果（主表，按方法族排列；†=重复项）")
    A("")
    A("| 族 | 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 | 桶 4-10 | 桶 >10 |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for m in report["methods"]:
        n = m["new"]
        b = n["bucket_recall"]
        dag = "†" if m["duplicate_of"] else ""
        A(f"| {m['family_label']} | {m['name']}{dag} | {n['tp']}/{n['fp']}/{n['fn']} | {n['precision']:.4f} | {fpct(n['recall'])} | {n['f1']:.4f} | {n['anyhit']}/26 | {n['zfp_img']}/{n['zfp_box']} | {b['1-3']:.4f} | {b['4-10']:.4f} | {b['>10']:.4f} |")
    A("")
    A("> † `tiled.full`、`ms.640`、`ms.960`、`ms.1280`、`light.coco_s` 与对应 `coco_s.imgsz.*` 的逐图预测完全相同（重复项，不另计独立方法）。独立方法 21 个。")
    A("> 零 GT 桶（0 桶，11 图 / GT=0）的 pred 框数=上表零GT框列；旧=新，Δ=0。")
    A("")

    # ---- §4 old -> new ----
    A("## 4. 旧 GT241 → 新 GT240 对照与 Δ")
    A("")
    A("| 族 | 方法 | TP/FP/FN 旧→新 | P 旧→新 (Δpp) | R 旧→新 (Δpp) | F1 旧→新 (Δpp) | anyhit 旧→新 | 零GT 图/框 旧→新 |")
    A("|---|---|---|---|---|---|---|---|")
    for m in report["methods"]:
        o, n, d = m["old"], m["new"], m["delta"]
        dag = "†" if m["duplicate_of"] else ""
        A(
            f"| {m['family_label']} | {m['name']}{dag} | {o['tp']}/{o['fp']}/{o['fn']} → {n['tp']}/{n['fp']}/{n['fn']} | "
            f"{o['precision']:.4f} → {n['precision']:.4f} ({fpp(d['precision_pp'])}pp) | "
            f"{fpct(o['recall'])} → {fpct(n['recall'])} ({fpp(d['recall_pp'])}pp) | "
            f"{o['f1']:.4f} → {n['f1']:.4f} ({fpp(d['f1_pp'])}pp) | "
            f"{o['anyhit']} → {n['anyhit']} | {o['zfp_img']}/{o['zfp_box']} → {n['zfp_img']}/{n['zfp_box']} |"
        )
    A("")
    A("- Δ 由旧 GT241 / 新 GT240 分别重算后相减；P/R/F1 的 pp 为百分点（new−old）。全部方法 Δanyhit=0、Δ零GT图/框=0。")
    A("- 注：R 的分母由 241 变 240，因此即使 TP 不变，R 也可能小幅变化（如 tiles2x2）；F1 也随 FP/FN 变动。")
    A("")

    # ---- §5 buckets ----
    A("## 5. 桶重算明细（0 / 1-3 / 4-10 / >10；旧→新）")
    A("")
    A("| 方法 | 0 桶（11图/GT0）旧→新：零GT图/框 | 1-3 桶 recall 旧→新 (Δpp) | 4-10 桶 recall 旧→新 (Δpp) | >10 桶 recall 旧→新 (Δpp) |")
    A("|---|---|---|---|---|")
    for m in report["methods"]:
        o, n, d = m["old"], m["new"], m["delta"]
        dag = "†" if m["duplicate_of"] else ""
        cells = []
        for key in TRACKED_BUCKETS:
            cells.append(bucket_arrow(o["bucket_recall"][key], n["bucket_recall"][key], d["bucket_recall_pp"][key]))
        A(f"| {m['name']}{dag} | {o['zfp_img']}/{o['zfp_box']} → {n['zfp_img']}/{n['zfp_box']}（不变） | {cells[0]} | {cells[1]} | {cells[2]} |")
    A("")
    A("- 0 桶：11 张零 GT 图，GT=0，桶 recall 无定义（n/a）；桶 pred 框数=零GT框数（与旧 GT 相同）。表中零GT图/框旧→新均为不改变。")
    A("- 每方法的桶内 `images / gt / pred / tp / fp / fn / recall` 完整值（旧、新）见 JSON `methods[].old.buckets` / `methods[].new.buckets`。")
    A("")

    # ---- §6 contribution matrix ----
    A("## 6. 按变更图的 TP/FP/FN 贡献（旧→新，仅列发生变化的项）")
    A("")
    hdr = " | ".join(f"{ci}（{old_gt[data['by_ci'][ci]['name']]}→{new_gt[data['by_ci'][ci]['name']]}）" for ci in changed_cis)
    A(f"| 方法 | pred@七图 [{','.join(changed_cis)}] | {hdr} |")
    A("|---|---|" + "---|" * len(changed_cis))
    for m in report["methods"]:
        dag = "†" if m["duplicate_of"] else ""
        preds = ",".join(str(m["changed_image_effects"][i]["pred"]) for i in range(len(changed_cis)))
        cells = []
        for ci in changed_cis:
            e = next(x for x in m["changed_image_effects"] if x["contact_index"] == ci)
            cells.append(delta_cell(e))
        A(f"| {m['name']}{dag} | {preds} | " + " | ".join(cells) + " |")
    A("")
    A("- 例：`coco_s.imgsz.640` 在 #45 旧 GT2、pred4 → 旧 TP2/FP2；新 GT5、pred4 → 新 TP4/FP0（TP+2/FP−2/FN+1），故总 TP 116→118、FP 3→1、FN 125→122。")
    A("- `tiled.tiles3x3` 是唯一 F1 下降：旧 161/33/80 → 新 160/34/80；#18 pred4 从旧 GT3「TP3+FP1」变新 GT2「TP2+FP2」→ TP−1/FP+1。")
    A("- `tiles2x2` 的 TP 不变但 FN 93→92（#19 GT2→1 时 pred1：旧 TP1/FN1，新 TP1/FN0），R/F1 略升。")
    A("- 各方法完整 37 图预测框数见 JSON `per_image_pred_counts`；每方法七图贡献见 `methods[].changed_image_effects`。")
    A("")

    # ---- §7 gates ----
    A("## 7. 容器-only 门槛复核（沿用旧探针阈值；post-hoc，不是验收）")
    A("")
    A("- 阈值（旧探针容器检查）：`container R>=0.60` 且 `bucket 4-10 recall>=0.50` 且 `zero-GT FP boxes<=1`。")
    A(f"- **旧 GT241 通过**：`{'`, `'.join(report['container_gates']['passing_old_GT241'])}`。")
    A(f"- **新 GT240 通过**：`{'`, `'.join(report['container_gates']['passing_new_GT240'])}`。")
    A(f"- 通过集合旧→新是否不变：**{report['container_gates']['membership_unchanged']}**。")
    A("")
    A("| 通过方法（新 GT240） | R | 4-10 桶 | 零GT 框 | R≥60% | 4-10≥50% | 零GT≤1 |")
    A("|---|---:|---:|---:|---|---|---|")
    for mid in report["container_gates"]["passing_new_GT240"]:
        m = by_id[mid]
        n = m["new"]
        c = m["container_checks_new"]
        A(f"| {m['name']} | {fpct(n['recall'])} | {n['bucket_recall']['4-10']:.4f} | {n['zfp_box']} | {'✅' if c['container_R>=0.60'] else '❌'} | {'✅' if c['bucket_4_10_recall>=0.50'] else '❌'} | {'✅' if c['zero_gt_FP_boxes<=1'] else '❌'} |")
    A("")
    A("- **重要限制**：旧探针的 `heat_hits>=5/10` 与 `sampled_box_validity>=0.80` 在 real-EHS 无 object/bbox GT 下**未评估（fail-closed not assessed）**；上表仅容器三项。无 bbox GT、post-hoc dev、非盲 → **不是验收，不得宣称可上线/全链可用**。")
    A("- 高 F1 方法中 `ms.640+960+1280`、`ms.960+1280` 因 4–10 桶 <0.50 未通过；`V2 bbox proposals`、`tiled union full+tiles2x2`、`tiled union full+tiles3x3`、`tiled union tiles2x2+tiles3x3` 容器三项通过。所有旧/新通过集合相同，GT240 只改善数值，不改变容器门槛结论。")
    A("")

    # ---- §8 validation, supersedes, limits ----
    A("## 8. 验证、取代声明与复现")
    A("")
    A("### 8.1 已执行的校验")
    A("")
    A(f"- GT：旧 Σ=241，新 Σ=240；37 数值行；正图 26、零图 11；改变集合=指定7图；`a3_bbox_human_confirmations.json` 与 `a3_labeling_filled.csv` 交叉核对全部通过（CSV 37 数值行之和=240）。")
    A("- 旧 GT241 聚合复现：**26/26** 条方法旧指标与旧文件存储值精确一致（lanes 的旧 per-image pred/TP/FP/FN 也逐图一致）。")
    A("- 重建一致性：tiled unions（3）、ms unions（4）、light 单 YW-s（2）与 ensembles（4）的逐图 pred 均由保存框 NMS0.5 重建；其旧 GT241 聚合（含 anyhit、零 GT、桶）全部精确复现。")
    A("- 重复项一致性：`tiled.full`=`ms.640`=`light.coco_s`=`coco_s.imgsz.640`；`ms.960`/`ms.1280` 与对应 imgsz 单尺度逐图 pred 一致。")
    A("- 新 GT240 不变量（脚本断言，26/26）：`tp+fp=pred`、`tp+fn=240`；桶 GT 合计 240、桶图数合计 37、0 桶 GT=0；Δanyhit=0、Δ零GT图/框=0。")
    A("- 无模型推理/无 API/无权重/无 blind/default 修改；仅写指定 3 个新文件。")
    A("")
    A("### 8.2 旧数字作废声明（重要）")
    A("")
    A("> **凡引用旧 GT241 的 A3 容器场景计数数字（TP/FP/FN/P/R/F1/anyhit/零GT/桶）一律作废，全部以本表 GT240 重算为准。**旧报告（包括但不限于下列文件）只在历史/诊断意义上保留，不得再作为当前口径引用；任何把旧 GT241 数字与新 GT240 数字混用的表格都无效。")
    A("")
    for doc in OLD_GT_DOCS_SUPERSEDED:
        A(f"- 旧 GT241 文档：`{doc}`")
    A("- 其他仍引用 GT241 的旧表/摘要/夜间状态等同理作废；本表覆盖指定的 26 条线上容器方法记录（21 独立方法）。未在本次重算列表内的旧方法，其 GT241 数字也不得继续引用为当前值。")
    A("")
    A("### 8.3 局限（不得越界解读）")
    A("")
    for lim in report["limitations"]:
        A(f"- {lim}")
    A("")
    A("### 8.4 输入与复现")
    A("")
    A(f"- 复现命令：`{report['reproduce']['command']}`（纯本地 JSON/CSV 处理；无 torch/模型/网络）。")
    A("- 输入文件（SHA256/字节数在 JSON `inputs`）：")
    for inp in report["inputs"]:
        A(f"  - `{inp['file']}` — {inp['bytes']} bytes, sha256 `{inp['sha256'][:16]}…`")
    A("- 输出：`scripts/a3_reconciled_eval_r741.py`（本脚本，可重跑）、`reports/fusion/a3_reconciled_eval_r741.json`（完整机器可读结果：26 方法 old/new/delta/桶/逐图预测/贡献/门槛）、`reports/fusion/a3_reconciled_eval_r741.md`（本报告）。")
    A("")
    return "\n".join(md) + "\n"


def _legacy_main_r741() -> None:
    report, md = build_report()
    # write only the two report outputs; the script itself is the third allowed file.
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(md, encoding="utf-8")

    # compact stdout verification
    gr = report["gt_reconciliation"]
    print("WROTE", OUT_JSON.relative_to(ROOT), OUT_JSON.stat().st_size, "bytes")
    print("WROTE", OUT_MD.relative_to(ROOT), OUT_MD.stat().st_size, "bytes")
    print("GT old/new:", gr["old_gt_sum"], "->", gr["new_gt_sum"], "| numeric rows:", gr["numeric_rows"],
          "| positive:", gr["positive_images"], "| zero:", gr["zero_gt_images"])
    print("changed:", [(u["contact_index"], u["old_gt"], u["new_gt"]) for u in gr["changed_rows"]])
    print("methods:", len(report["methods"]), "unique:", len(report["rankings"]["unique_method_ids"]),
          "| old stored matched:", sum(1 for m in report["methods"] if m["old_stored_match"]), "/", len(report["methods"]))
    print("old/new bucket:", [(b["bucket"], b["images"], b["gt"]) for b in gr["bucket_summary_old"]], "->",
          [(b["bucket"], b["images"], b["gt"]) for b in gr["bucket_summary_new"]])
    h = report["headlines"]
    print("best_f1:", h["best_f1"]["id"], h["best_f1"]["precision"], h["best_f1"]["recall"], h["best_f1"]["f1"])
    print("best_recall:", h["best_recall"]["id"], h["best_recall"]["precision"], h["best_recall"]["recall"], h["best_recall"]["f1"])
    print("best_precision:", h["best_precision"]["id"], h["best_precision"]["precision"], h["best_precision"]["recall"], h["best_precision"]["f1"])
    print("f1_decreased:", h["f1_decreased_methods"])
    print("container_gates passing new:", report["container_gates"]["passing_new_GT240"],
          "| unchanged:", report["container_gates"]["membership_unchanged"])
    print("checks: sum240=", sum(m["new"]["gt"] for m in report["methods"]) // len(report["methods"]),
          "| all bucket sums 240=", all(sum(b["gt"] for b in m["new"]["buckets"]) == 240 for m in report["methods"]))


# (legacy r741 report renderer ended; GT245 report renderer is below)


# ===========================================================================
# GT245 report builder / renderer (r743)
# ===========================================================================
KEY_METHOD_IDS = [
    "coco_s.imgsz.640",
    "coco_s.imgsz.960",
    "coco_s.imgsz.1280",
    "v2.bbox_proposals",
    "tiled.union.full+tiles2x2",
    "tiled.union.full+tiles3x3",
    "tiled.union.tiles2x2+tiles3x3",
    "ms.640+960+1280",
    "lanes.lab_items_yolo_container",
    "lanes.yolo11n_coco_proxy_container",
    "tiled.full",
    "tiled.tiles2x2",
    "tiled.tiles3x3",
    "ms.640+960",
    "ms.640+1280",
    "ms.960+1280",
]


def _compact_entry(m: dict[str, Any], metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": m["id"],
        "name": m["name"],
        "family": m["family"],
        "tp": metrics["tp"],
        "fp": metrics["fp"],
        "fn": metrics["fn"],
        "pred": metrics["pred"],
        "precision": metrics["precision"],
        "recall": metrics["recall"],
        "f1": metrics["f1"],
        "anyhit": metrics["anyhit"],
        "positive_images": metrics["positive_images"],
        "zero_gt_fp_images": metrics["zero_gt_fp_images"],
        "zero_gt_fp_count": metrics["zero_gt_fp_count"],
        "bucket_4_10_recall": metrics["bucket_recall"]["4-10"],
    }


def _bucket_delta(old_b: list[dict[str, Any]], new_b: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        o["bucket"]: {
            "images": n["images"] - o["images"],
            "gt": n["gt"] - o["gt"],
        }
        for o, n in zip(old_b, new_b)
    }


def build_report_gt245() -> tuple[dict[str, Any], str]:
    data = build_gt()
    old_gt, new_gt = data["old_gt"], data["new_gt"]          # GT240 -> GT245
    gt241, gt239 = data["gt241"], data["gt239"]
    names = data["names"]
    by_ci = data["by_ci"]
    name36 = by_ci[RESOLVED36_CI]["name"]
    methods, pred_counts = build_methods(data)
    by_id = {m["id"]: m for m in methods}
    assert len(methods) == 26 and len(by_id) == 26

    # duplicate consistency: duplicate methods must have identical per-image pred counts as canonical
    for m in methods:
        if m["duplicate_of"]:
            canonical = m["duplicate_of"]
            assert canonical in pred_counts, (m["id"], canonical)
            assert pred_counts[m["id"]] == pred_counts[canonical], (
                f"duplicate {m['id']} pred counts differ from {canonical}"
            )

    metric_keys = (
        "images", "gt", "pred", "tp", "fp", "fn", "precision", "recall", "f1",
        "anyhit", "positive_images", "zfp_img", "zfp_box",
        "zero_gt_fp_images", "zero_gt_fp_count", "bucket_recall", "buckets",
    )

    # fundamental post-conditions (GT240 old, GT245 new, GT241/GT239 side views)
    for m in methods:
        o, n, d = m["old"], m["new"], m["delta"]
        h241 = m["gt241_historical"]
        m239 = m["rejected_alt_gt239_sensitivity"]["metrics"]
        assert o["gt"] == OLD_GT_SUM and n["gt"] == NEW_GT_SUM
        assert h241["gt"] == GT241_SUM and m239["gt"] == GT239_SUM
        assert o["images"] == n["images"] == 37
        assert o["pred"] == n["pred"]
        assert o["anyhit"] == n["anyhit"] and d["anyhit"] == 0
        assert o["zfp_img"] == n["zfp_img"] and o["zfp_box"] == n["zfp_box"]
        assert d["zfp_img"] == 0 and d["zfp_box"] == 0
        assert m["old_stored_match"] is True, m["id"]
        assert sum(b["gt"] for b in n["buckets"]) == NEW_GT_SUM, m["id"]
        assert sum(b["images"] for b in n["buckets"]) == 37, m["id"]
        assert n["buckets"][0]["gt"] == 0 and n["buckets"][0]["tp"] == 0, m["id"]

    # exact cross-check: r741 methods[].new == our GT240 baseline; r741 old == our GT241 historical
    r741 = data["r741"]
    r741_by = {m["id"]: m for m in r741["methods"]}
    assert set(r741_by) == set(by_id), "r741 method id set differs"
    assert r741["gt_reconciliation"]["old_gt_sum"] == 241
    assert r741["gt_reconciliation"]["new_gt_sum"] == 240
    baseline_match_log: list[str] = []
    for m in methods:
        r = r741_by[m["id"]]
        assert r["new"]["gt"] == 240 and r["old"]["gt"] == 241
        assert m["old"]["gt"] == 240 and m["gt241_historical"]["gt"] == 241
        for k in metric_keys:
            assert r["new"][k] == m["old"][k], (m["id"], "GT240 vs r741 new mismatch", k)
        for k in m["gt241_historical"]:
            assert r["old"][k] == m["gt241_historical"][k], (m["id"], "GT241 vs r741 old mismatch", k)
        baseline_match_log.append(m["id"])
    assert data["r741"]["per_image_pred_counts"] == pred_counts, "per-image pred counts differ from r741"
    assert data["r741"]["rankings"]["unique_method_ids"] == [
        m["id"] for m in methods if not m["duplicate_of"]
    ]

    rankings = build_rankings(methods)
    gates = build_container_gates(methods, rankings)

    f1_rank = rankings["by_f1"]
    rec_rank = rankings["by_recall"]
    prec_rank = rankings["by_precision"]
    unique = [m for m in methods if not m["duplicate_of"]]
    zero_new = [e for e in f1_rank if e["zero_gt_fp_count"] == 0]
    zero_rec = sorted(
        [e for e in rec_rank if e["zero_gt_fp_count"] == 0],
        key=lambda e: (-(e["recall"] if e["recall"] is not None else -1.0), e["id"]),
    )

    f1_down, rec_down, f1_up, rec_up, f1_same, rec_same = [], [], [], [], [], []
    for m in methods:
        op, or_, of = raw_rates(m["old"])
        np_, nr, nf = raw_rates(m["new"])
        if of is not None and nf is not None:
            if nf < of - 1e-12:
                f1_down.append(m["id"])
            elif nf > of + 1e-12:
                f1_up.append(m["id"])
            else:
                f1_same.append(m["id"])
        if or_ is not None and nr is not None:
            if nr < or_ - 1e-12:
                rec_down.append(m["id"])
            elif nr > or_ + 1e-12:
                rec_up.append(m["id"])
            else:
                rec_same.append(m["id"])

    # GT239 REJECTED-alternative rankings (all unique methods, hypothetical #36 GT=1/漏0; NOT adopted)
    def m239_of(m: dict[str, Any]) -> dict[str, Any]:
        return m["rejected_alt_gt239_sensitivity"]["metrics"]

    sorted239_f1 = sorted(unique, key=lambda m: (-(raw_rates(m239_of(m))[2] or -1.0), m["id"]))
    sorted239_rec = sorted(unique, key=lambda m: (-(raw_rates(m239_of(m))[1] or -1.0), m["id"]))
    sorted239_prec = sorted(unique, key=lambda m: (-(raw_rates(m239_of(m))[0] or -1.0), m["id"]))

    headlines = {
        "best_f1": f1_rank[0],
        "best_recall": rec_rank[0],
        "best_precision": prec_rank[0],
        "best_f1_among_zero_gt_fp_zero": {
            "id": zero_new[0]["id"], "f1": zero_new[0]["f1"], "recall": zero_new[0]["recall"],
            "precision": zero_new[0]["precision"], "tp": zero_new[0]["tp"], "fp": zero_new[0]["fp"],
            "fn": zero_new[0]["fn"],
        } if zero_new else None,
        "best_recall_among_zero_gt_fp_zero": {
            "id": zero_rec[0]["id"], "recall": zero_rec[0]["recall"], "f1": zero_rec[0]["f1"],
            "precision": zero_rec[0]["precision"],
        } if zero_rec else None,
        "f1_decreased_methods": f1_down,
        "f1_increased_methods": f1_up,
        "f1_unchanged_methods": f1_same,
        "recall_decreased_methods": rec_down,
        "recall_increased_methods": rec_up,
        "recall_unchanged_methods": rec_same,
        "anyhit_unchanged_all": True,
        "zero_gt_fp_unchanged_all": True,
        "positive_images": POSITIVE_IMAGES,
        "zero_gt_images": ZERO_GT_IMAGES,
        "gt241_historical_sum": GT241_SUM,
        "gt240_baseline_sum": OLD_GT_SUM,
        "gt245_current_sum": NEW_GT_SUM,
        "gt239_rejected_alt_sum": GT239_SUM,
        "gt_delta_240_to_245": NEW_GT_SUM - OLD_GT_SUM,
        "gt_delta_241_to_245": NEW_GT_SUM - GT241_SUM,
        "best_f1_if_36_gt1_rejected_alt": _compact_entry(sorted239_f1[0], m239_of(sorted239_f1[0])),
        "best_recall_if_36_gt1_rejected_alt": _compact_entry(sorted239_rec[0], m239_of(sorted239_rec[0])),
        "best_precision_if_36_gt1_rejected_alt": _compact_entry(sorted239_prec[0], m239_of(sorted239_prec[0])),
    }

    # methods that would change under the rejected GT=1 alternative (not current)
    pending_changed: list[dict[str, Any]] = []
    for m in methods:
        n245 = m["new"]
        n239 = m239_of(m)
        d239 = m["rejected_alt_gt239_sensitivity"]["delta_vs_gt245"]
        if (
            n245["tp"] != n239["tp"] or n245["fp"] != n239["fp"] or n245["fn"] != n239["fn"]
        ):
            pending_changed.append({
                "id": m["id"],
                "name": m["name"],
                "pred_at_36": pred_counts[m["id"]][name36],
                "gt245": {
                    "tp": n245["tp"], "fp": n245["fp"], "fn": n245["fn"],
                    "precision": n245["precision"], "recall": n245["recall"], "f1": n245["f1"],
                },
                "gt239_rejected_alt_not_adopted": {
                    "tp": n239["tp"], "fp": n239["fp"], "fn": n239["fn"],
                    "precision": n239["precision"], "recall": n239["recall"], "f1": n239["f1"],
                },
                "delta_vs_gt245": {
                    "tp": d239["tp"], "fp": d239["fp"], "fn": d239["fn"],
                    "precision_pp": d239["precision_pp"], "recall_pp": d239["recall_pp"],
                    "f1_pp": d239["f1_pp"],
                },
            })

    pending_sensitivity = {
        "assumption": "REJECTED ALTERNATIVE ONLY: hypothetical #36 GT=1 (confirmed1 + missing0, implied1). Final user answer is 漏6 -> confirmed1 + missing6 = GT7; GT245 is final.",
        "affected_image": RESOLVED36_CI,
        "image": name36,
        "gt_total_if_36_gt1_rejected_alt": GT239_SUM,
        "delta_vs_gt245": GT239_SUM - NEW_GT_SUM,
        "note": "NOT ADOPTED. User finally confirmed 漏6: #36 confirmed1 + missing6 = GT7 = old GT7; missing total 9->15; GT245 stays final. These GT239 numbers are retained only as an explicitly rejected counterfactual (had #36 been GT=1/漏0, A3 GT would be 239, -6). Do not cite as current.",
        "n_methods_with_tp_fp_fn_changed": len(pending_changed),
        "methods_changed": pending_changed,
        "best_f1_if_gt239_rejected_alt": _compact_entry(sorted239_f1[0], m239_of(sorted239_f1[0])),
        "best_recall_if_gt239_rejected_alt": _compact_entry(sorted239_rec[0], m239_of(sorted239_rec[0])),
        "best_precision_if_gt239_rejected_alt": _compact_entry(sorted239_prec[0], m239_of(sorted239_prec[0])),
        "top5_by_f1_if_gt239_rejected_alt": [_compact_entry(m, m239_of(m)) for m in sorted239_f1[:5]],
        "container_gates_passing_if_gt239_rejected_alt": gates["passing_gt239_rejected_alt_not_adopted"],
    }

    gt_recon = {
        "gt241_historical_sum": GT241_SUM,
        "gt240_baseline_sum": OLD_GT_SUM,
        "gt245_current_sum": NEW_GT_SUM,
        "gt239_rejected_alt_sum": GT239_SUM,
        "delta_gt240_to_gt245": NEW_GT_SUM - OLD_GT_SUM,
        "delta_gt241_to_gt245": NEW_GT_SUM - GT241_SUM,
        "numeric_rows": NUMERIC_ROWS,
        "positive_images": POSITIVE_IMAGES,
        "zero_gt_images": ZERO_GT_IMAGES,
        "changed_rows_240_245": data["updates_240_245"],
        "changed_rows_241_240_historical": data["updates_241_240"],
        "confirmed_unchanged_241_240_historical": data["confirmed_unchanged_241_240"],
        "sheet04_confirmations": data["sheet04_rows"],
        "resolved_36_missing6": data["resolved_36_missing6"],
        "bucket_summary_gt241_historical": data["bucket_summary_gt241"],
        "bucket_summary_gt240_baseline": data["bucket_summary_gt240"],
        "bucket_summary_gt245_current": data["bucket_summary_gt245"],
        "bucket_summary_gt239_rejected_alt": data["bucket_summary_gt239"],
        "bucket_migration_gt240_to_gt245": _bucket_delta(
            data["bucket_summary_gt240"], data["bucket_summary_gt245"]
        ),
        "bucket_migration_gt245_to_gt239": _bucket_delta(
            data["bucket_summary_gt245"], data["bucket_summary_gt239"]
        ),
        "approx_rows_note": {
            "csv_annotation_status_approx": data["approx_rows"],
            "other_non_standard_statuses": data["non_exact_status"],
            "note": "7 approx_user_wechat rows still included as before (#17,#23,#26,#33,#34,#35,#39); #34 confirmed=3 unchanged, CSV status still approx. GT245 only updates #25 2->7 on top of GT240.",
        },
        "provenance": {
            "gt241_source": "reports/fusion/a3_labeled_lanes_43.json#images_selected[].container_gt (old labels; sum 241)",
            "gt240_source": "r741 reconciled: first8 clarifications (GT241 -> GT240; sum 240), cross-checked exactly against reports/fusion/a3_reconciled_eval_r741.json methods[].new",
            "gt245_source": "GT240 + sheet04 final: #25 2->7 (+5); #37 stays 4; #22 stays 9; #36 final resolved_with_missing6: confirmed1 + missing_reported6 = GT7 (same as old GT7; not pending). Cross-checked against a3_bbox_human_confirmations.json#records gt_container_previous/gt_container_updated/missing_reported/implied_container_count AND a3_labeling_filled.csv (numeric sum 245; 37 rows; all equal GT245; only #25 differs from GT240).",
            "confirmations_updated_at": data["confirmations"].get("updated_at"),
            "csv_check": {
                "numeric_rows": len(data["csv_num"]),
                "sum": sum(data["csv_num"].values()),
                "matches_gt245_all_rows": True,
                "diff_vs_gt240": data["csv_diff_vs_gt240"],
                "csv_value_36_final": data["csv_num"].get(RESOLVED36_CI),
            },
            "r741_baseline_crosscheck": {
                "source": "reports/fusion/a3_reconciled_eval_r741.json",
                "methods_matched": len(baseline_match_log),
                "all_gt240_metrics_exact": True,
                "all_gt241_historical_metrics_exact": True,
                "per_image_pred_counts_exact": True,
            },
        },
    }

    evaluation = {
        "scope": "37 A3 numeric-GT real-EHS dev images (26 positive / 11 zero-GT); scene count-level only; final GT245 (#36 resolved with missing6 -> confirmed1+missing6=7)",
        "metric_definition": {
            "per_image": "tp=min(gt,pred); fp=max(0,pred-gt); fn=max(0,gt-pred); pred=sum(pred); gt=sum(gt)=245",
            "precision": "micro TP / total predicted boxes (count-level)",
            "recall": "micro TP / total GT=245",
            "f1": "2*TP/(2*TP+FP+FN)",
            "anyhit": "images with gt>0 AND pred>0 (out of 26 positive images)",
            "zero_gt_fp": "images with gt==0 and pred>0 (out of 11 zero-GT images) / sum pred over gt==0 images = boxes",
            "buckets": "by GT count: 0 | 1-3 | 4-10 | >10 (>=11); recall = sum(min(gt,pred))/sum(gt) in bucket; bucket 0 has gt=0 so recall n/a and pred=FP boxes",
            "important": "count-level ceiling (TP=min per image), NOT bbox matching/IoU/mAP; no object/bbox GT for real-EHS; post-hoc dev; not blind; not acceptance",
        },
        "old_gt_baseline": OLD_GT_SUM,
        "new_gt_current": NEW_GT_SUM,
        "historical_old_gt": GT241_SUM,
        "rejected_alt_gt239_not_adopted": GT239_SUM,
        "positive_images": POSITIVE_IMAGES,
        "zero_gt_images": ZERO_GT_IMAGES,
        "n_method_records": 26,
        "n_unique_methods": len(unique),
        "duplicate_rule": "tiled.full, ms.640/960/1280, light.coco_s repeat COCO-s imgsz 640/960/1280 same per-image predictions; kept for original-probe verification only, not counted as independent methods",
        "reconstruction": {
            "no_model_inference_no_api": True,
            "union_and_ensemble_per_image_counts": "recomputed from SAVED per-image boxes only, with greedy cross-class/cross-source NMS IoU0.5 (conf desc; suppress IoU>0.5); old GT241 probe aggregates and GT240 r741 baseline metrics reproduced exactly before applying GT245.",
            "yw_s_lab_terms": "saved per-image boxes 83 raw -> per-source NMS0.5 -> 68 final (matches old summary pred=68)",
            "yw_s_broad_bottle": "saved per-image boxes 62 raw -> per-source NMS0.5 -> 62 final",
            "coco_n_boxes_for_light_ensembles": "a3_bbox_proposals_v2.json per_image[].raw_boxes where source=='coco' (87 boxes on 37 images; per-image counts equal yolo11n lane proxy_container counts)",
            "coco_s_boxes_for_light_ensembles": "a3_coco_s_imgsz_probe.json results.640.per_image_boxes (119 boxes; equals COCO-s@640)",
        },
    }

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
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": "A3 container scene-count evaluation under final human GT245 (GT240→GT245: #25 2→7 only; #36 resolved missing6 → confirmed1+missing6=GT7)",
        "protection": {
            "cloud_api_called": False,
            "model_inference_called": False,
            "existing_inputs_modified": False,
            "blind_v1_v2_touched": False,
            "default_changed": False,
            "git_commit_or_push": False,
            "only_outputs": [
                "scripts/a3_reconciled_eval_gt245_r743.py",
                "reports/fusion/a3_reconciled_eval_gt245_r743.json",
                "reports/fusion/a3_reconciled_eval_gt245_r743.md",
            ],
        },
        "inputs": inputs,
        "headlines": headlines,
        "gt_reconciliation": gt_recon,
        "gt_rows": data["gt_rows"],
        "evaluation": evaluation,
        "rankings": rankings,
        "container_gates": gates,
        "rejected_alt_gt239_sensitivity": pending_sensitivity,
        "methods": methods,
        "per_image_pred_counts": pred_counts,
        "supersedes": {
            "statement": "GT241 与 GT240 的 A3 容器场景计数数字对当前口径而言仅历史/诊断；当前以本表最终 GT245 为准（#36 已终局：confirmed1+missing6=GT7）。r741 报告是 GT240 基线，供追溯与精确复现校验；任何把 GT241/GT240 数字与 GT245 混用的表格都无效。JSON rejected_alt_gt239_sensitivity 的 GT239 只是被排除的反事实备选（若漏0则GT=1），不得作为当前值引用。",
            "old_gt_docs": OLD_GT_DOCS_SUPERSEDED,
            "scope_note": "本表覆盖 26 条容器方法记录（21 个独立方法）：标注 lane×2 + COCO-s imgsz×3 + V2框池×1 + tiled×6 + 多尺度并集×7 + 轻量ensemble×7。未在列表内的旧方法若仍引用 GT241/GT240，其旧值同样不得作为当前口径引用。",
        },
        "limitations": [
            "post-hoc dev；非盲测；non-blind；未接触blind_v1/v2。",
            "场景计数粗评：每图 TP=min(gt,pred) 是计数级上限，不是 bbox 匹配/IoU/mAP；real-EHS 无 object/bbox GT。",
            "GT245 = GT240 + #25 2→7 (+5)；#25 是唯一改变图。GT241 旧口径 241 → GT240 240 → GT245 245；旧 GT241/GT240 数字仅历史/诊断，不得与 GT245 混用。",
            "#36 已终局（非 pending）：用户最终确认「漏6」→ confirmed1 + missing_reported6 = GT7（与旧GT7一致）；CSV 仍 7，GT245 不变；A3 missing_reported 由 9→15（#41 1、#37 4、#36 6、#22 4）。此前 reply「1是；漏0」曾隐含 GT=1/GT239 的备选已被终局「漏6」排除，JSON 中 rejected_alt_gt239_sensitivity 仅为被排除的反事实参考，不得作为当前值。",
            "新 GT245 仍含旧口径的 7 个近似行（CSV annotation_status=approx_user_wechat: #17,#23,#26,#33,#34,#35,#39）；#34 确认 3 不变但 CSV 状态仍 approx。",
            "#19 GT=1；框号(1/2)不进入任何计数指标，无影响（确认记录 plastic_jar_box_id=2）。#41 GT=4 含漏计1；missing1 只抬高 GT，不需要预测框即可计入 FN 减少。",
            "union/ensemble 的逐图 pred 由保存框离线 NMS 重建（原探针同法；旧 GT241 聚合与 r741 GT240 基线均逐项精确复现）；非新推理，但也非独立测量的新预测。",
            "#41 missing1 无预测框可对应，因此所有方法的 TP 都不可能因该漏项直接增加；它只使 GT+1。",
            "任何旧 GT241/GT240 数字（P/R/F1/TP/FP/FN/桶/anyhit/零GT）不得与 GT245 新表混用。",
        ],
        "reproduce": {
            "command": ".venv\\Scripts\\python.exe scripts\\a3_reconciled_eval_gt245_r743.py",
            "outputs": [
                "reports/fusion/a3_reconciled_eval_gt245_r743.json",
                "reports/fusion/a3_reconciled_eval_gt245_r743.md",
            ],
            "runtime": "pure local JSON/CSV processing; no torch, no model, no network",
        },
    }

    md = render_markdown_gt245(report, data)
    return report, md


def _m_row(n: dict[str, Any]) -> str:
    """TP/FP/FN cell."""
    return f"{n['tp']}/{n['fp']}/{n['fn']}"


def _b(n: dict[str, Any], key: str) -> str:
    v = n["bucket_recall"].get(key)
    return "—" if v is None else f"{v:.4f}"


def render_markdown_gt245(report: dict[str, Any], data: dict[str, Any]) -> str:
    md: list[str] = []
    A = md.append
    head = report["headlines"]
    gr = report["gt_reconciliation"]
    by_id = {m["id"]: m for m in report["methods"]}
    names = data["names"]
    old_gt, new_gt = data["old_gt"], data["new_gt"]          # GT240 -> GT245
    gt241, gt239 = data["gt241"], data["gt239"]
    by_ci = data["by_ci"]
    name36 = by_ci[RESOLVED36_CI]["name"]

    A("# A3 容器场景计数重算（r743；最终人工 GT245：GT240→GT245 仅 #25 2→7；#36 终局漏6已解决）")
    A("")
    A(f"- 生成时间（UTC）：{report['generated_at']}；round：`{report['round']}`；schema：`{report['schema']}`。")
    A("- **零 API、零模型推理、无新预测**：只读取既有逐图框/预测（`reports/fusion/a3_*.json` + GT CSV + r741 GT240 基线），重算全部指定容器方法族。")
    A("- **范围**：37 张 A3 数值 GT 图：**26 正图 / 11 零 GT 图**；容器 GT：历史 GT241 → 基线 **GT240** → 当前 **GT245**（Δ GT240→GT245 = **+5**；Δ GT241→GT245 = **+4**）。")
    A("- **口径**：场景计数粗评、post-hoc dev、非盲、无 bbox/object GT、非 mAP、非验收；TP=min(gt,pred) 是计数级上限，不代表框对得上。")
    A("")
    A("## 0. 必读结论（TL;DR）")
    A("")
    A("- **最终容器 GT = 245** = r741 GT240 + **#25 2→7（+5）**；`#37` 仍 4、`#22` 仍 9；**`#36` 已终局：用户确认「漏6」→ confirmed1 + missing_reported6 = GT7（与旧GT7一致），不再 pending；CSV 仍 7**。")
    A("- **GT240→GT245 唯一改变图 = #25**（1-3 桶 → 4-10 桶）；26 正图/11 零 GT 图不变 → **anyhit 与零 GT FP 对所有方法 old=新（Δ=0）**。")
    bf = head["best_f1"]
    bfb = by_id[bf["id"]]["new"]["bucket_recall"]
    zb = head["best_f1_among_zero_gt_fp_zero"]
    zr = head["best_recall_among_zero_gt_fp_zero"]
    A(f"- **GT245 最高 F1**：`{bf['name']}` — TP/FP/FN **{bf['tp']}/{bf['fp']}/{bf['fn']}**，P **{bf['precision']:.4f}**，R **{fpct(bf['recall'])}**，F1 **{bf['f1']:.4f}**；anyhit {bf['anyhit']}/26；零GT {bf['zero_gt_fp_images']}图/{bf['zero_gt_fp_count']}框；桶 1-3/4-10/>10 = {_b(by_id[bf['id']]['new'], '1-3')} / {_b(by_id[bf['id']]['new'], '4-10')} / {_b(by_id[bf['id']]['new'], '>10')}。")
    A(f"- **GT245 最高 R**：`{head['best_recall']['name']}` — R **{fpct(head['best_recall']['recall'])}**，P {head['best_recall']['precision']:.4f}，F1 {head['best_recall']['f1']:.4f}；TP/FP/FN {head['best_recall']['tp']}/{head['best_recall']['fp']}/{head['best_recall']['fn']}。")
    A(f"- **GT245 最高 P（独立方法）**：`{head['best_precision']['name']}` — P **{fpct(head['best_precision']['precision'])}**，R {fpct(head['best_precision']['recall'])}，F1 {head['best_precision']['f1']:.4f}；零GT {head['best_precision']['zero_gt_fp_images']}/{head['best_precision']['zero_gt_fp_count']}。")
    if zb:
        A(f"- **零 GT FP=0 中最高 F1**：`{zb['id']}` — P {zb['precision']:.4f} / R {fpct(zb['recall'])} / F1 **{zb['f1']:.4f}**，TP/FP/FN {zb['tp']}/{zb['fp']}/{zb['fn']}；零GT 0/0，4–10 桶 {_b(by_id[zb['id']]['new'], '4-10')}。")
    if zr:
        A(f"- **零 GT FP=0 中最高 R**：`{zr['id']}` — R {fpct(zr['recall'])} / P {zr['precision']:.4f} / F1 {zr['f1']:.4f}。")
    A(f"- **Δ GT240→GT245（F1 下降 / 上升 / 持平）**：下降 {len(head['f1_decreased_methods'])} 条：`{'`, `'.join(head['f1_decreased_methods']) or '无'}`；上升 {len(head['f1_increased_methods'])} 条：`{'`, `'.join(head['f1_increased_methods']) or '无'}`；持平 {len(head['f1_unchanged_methods'])} 条。")
    A(f"- **容器-only 门槛（R≥60% 且 4–10 桶≥50% 且 零GT框≤1）**：GT245 通过者 `{'`, `'.join(report['container_gates']['passing_gt245_current']) or '无'}`；GT240 通过者 `{'`, `'.join(report['container_gates']['passing_gt240_baseline']) or '无'}`；通过集合 GT240→GT245 是否不变：**{report['container_gates']['membership_unchanged_gt240_to_gt245']}**。**heat/validity 未评估 → 非验收。**")
    A(f"- **#36 终局澄清**：此前回复「1是；漏0」曾隐含 GT=1，但用户最终确认 **「漏6个」** → #36 confirmed1 + missing6 = GT7，GT245 不变；全 A3 missing_reported 9→**15**（#41 1、#37 4、#36 6、#22 4）。被排除的 GT=1 反事实（GT239）仅存 JSON `rejected_alt_gt239_sensitivity`，**不采用**（详见 §8）。")
    A("")
    A("### 0.1 指定关键方法速查（GT245；Δ 相对 GT240）")
    A("")
    A("| 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 / 4-10 / >10 | Δ TP/FP/FN | ΔF1(pp) |")
    A("|---|---:|---:|---:|---:|---|---|---|---:|---:|")
    for mid in KEY_METHOD_IDS:
        m = by_id[mid]
        n, d = m["new"], m["delta"]
        dag = "†" if m["duplicate_of"] else ""
        A(f"| {m['name']}{dag} | {_m_row(n)} | {n['precision']:.4f} | {fpct(n['recall'])} | {n['f1']:.4f} | {n['anyhit']}/26 | {n['zfp_img']}/{n['zfp_box']} | {_b(n, '1-3')} / {_b(n, '4-10')} / {_b(n, '>10')} | {d['tp']:+d}/{d['fp']:+d}/{d['fn']:+d} | {fpp(d['f1_pp'])} |")
    A("")
    A("> † 重复项：与对应 COCO-s imgsz 单尺度逐图预测完全相同，仅用于校验原探针，不另计独立方法。关键方法全部列出；全量 26 条见 §3。")
    A("")

    # ---- §1 GT ----
    A("## 1. GT 变更与校验（GT241 → GT240 → 最终 GT245；#36 已解决：漏6）")
    A("")
    A("### 1.1 GT240 → GT245 改变行（唯一：#25）")
    A("")
    A("| contact | 图像 | GT240 | GT245 | Δ | 桶 旧→新 | 用户确认依据 | 确认状态 |")
    A("|---|---|---:|---:|---:|---|---|---|")
    for u in gr["changed_rows_240_245"]:
        A(f"| {u['contact_index']} | `{u['image']}` | {u['old_gt']} | {u['new_gt']} | {u['delta']:+d} | {u['bucket_old']}→{u['bucket_new']} | {u['note']} | {u['confirmation_status']} |")
    A("")
    A("### 1.2 sheet04 四张确认（#25/#37/#36/#22；GT240→GT245）")
    A("")
    A("| contact | 旧GT(GT240) | 新GT(GT245) | Δ | 终局状态 | 确认 ids | 拒绝 ids | missing | implied | 用户回复摘录 |")
    A("|---|---:|---:|---:|---|---|---|---:|---:|---|")
    for s in gr["sheet04_confirmations"]:
        A(f"| {s['contact_index']} | {s['old_gt']} | {s['new_gt']} | {s['delta']:+d} | {s['status']} | {','.join(map(str, s['confirmed_ids'])) or '—'} | {','.join(map(str, s['rejected_ids'])) or '—'} | {s['missing_reported']} | {s['implied_container_count']} | {s.get('raw_reply_segment') or ''} |")
    A("")
    A("- **#25**：1-7 全是容器、漏0 → GT 2→7（+5）。**#37**：1 不是、漏4 → 0+4=GT4（不变）。**#22**：1-5 是容器、漏4 → 5+4=GT9（不变）。**#36 终局**：用户确认「漏6」→ confirmed1 + missing6 = GT7（与旧GT7一致；箱1确认）；不再 pending。")
    A("")
    A("### 1.3 历史：GT241 → GT240（r741 first8，已被 GT245 替代但保留追溯）")
    A("")
    A("| contact | 图像 | GT241 | GT240 | Δ | 确认依据 | 状态 |")
    A("|---|---|---:|---:|---:|---|---|")
    for u in gr["changed_rows_241_240_historical"]:
        A(f"| {u['contact_index']} | `{u['image']}` | {u['old_gt']} | {u['new_gt']} | {u['delta']:+d} | {u['note']} | {u['confirmation_status']} |")
    cu = gr["confirmed_unchanged_241_240_historical"]
    A(f"| {cu['contact_index']} | `{cu['image']}` | {cu['old_gt']} | {cu['new_gt']} | 0 | #34 确认 1,2,3 都是容器；GT 不变 | {cu['confirmation_status']} |")
    A("")
    A(f"- **GT 合计**：GT241 **241** → GT240 **240** → GT245 **245**；数值行 37、正图 26、零 GT 图 11 均不变。")
    A(f"- **CSV 当前**：37 数值行合计 **{gr['provenance']['csv_check']['sum']}**；全部等于 GT245；与 GT240 的差异仅 `{gr['provenance']['csv_check']['diff_vs_gt240']}`（#25 2→7）；#36 CSV 为 {gr['provenance']['csv_check']['csv_value_36_final']}（confirmed1+missing6=GT7，终局一致）。")
    A("")
    A("### 1.4 桶的图数 / GT（GT241 / GT240 / GT245 终局 / GT239 被排除反事实）")
    A("")
    A("| 桶 | GT241 历史：图 / GT | GT240 基线：图 / GT | GT245 终局：图 / GT | GT239 被排除反事实：图 / GT | GT240→GT245 变化（图 / GT） |")
    A("|---|---:|---:|---:|---:|---|")
    s241 = {b["bucket"]: b for b in gr["bucket_summary_gt241_historical"]}
    s240 = {b["bucket"]: b for b in gr["bucket_summary_gt240_baseline"]}
    s245 = {b["bucket"]: b for b in gr["bucket_summary_gt245_current"]}
    s239 = {b["bucket"]: b for b in gr["bucket_summary_gt239_rejected_alt"]}
    for key in ("0", "1-3", "4-10", ">10"):
        a, b, c, d = s241[key], s240[key], s245[key], s239[key]
        A(f"| {key} | {a['images']} / {a['gt']} | {b['images']} / {b['gt']} | {c['images']} / {c['gt']} | {d['images']} / {d['gt']} | 图 {c['images']-b['images']:+d}，GT {c['gt']-b['gt']:+d} |")
    A("| **合计** | **37 / 241** | **37 / 240** | **37 / 245** | **37 / 239** | **图 0，GT +5** |")
    A("")
    A("- GT240→GT245：仅 #25 从 1-3 桶（GT2）迁到 4-10 桶（GT7）；1-3 桶图 9→8、GT 21→19；4-10 桶图 10→11、GT 60→67；>10 与 0 桶不变。")
    A("- GT239 被排除反事实（非当前；仅当 #36 曾按漏0/GT=1）：#36 从 4-10 桶迁到 1-3 桶；只影响 #36 一图。用户终局确认漏6 → GT7 → **不采用 GT239**。")
    A("")

    # ---- §2 definitions ----
    A("## 2. 口径与逐图重建方法（零模型推理）")
    A("")
    A("- **每图计数指标**：`tp=min(gt,pred)`、`fp=max(0,pred-gt)`、`fn=max(0,gt-pred)`；`pred=Σpred`；`P=TP/pred`、`R=TP/245`、`F1=2TP/(2TP+FP+FN)`。")
    A("- **anyhit**：GT>0 且 pred>0 的正图数（分母 26）；**零GT FP**：GT=0 且 pred>0 的图数 / 这些零 GT 图上的 pred 框总数（分母 11 图）。")
    A("- **(a) 标注 lane**：`a3_labeled_lanes_43.json` 的 `groups.container`（lab_items_yolo）/ `groups.proxy_container`（yolo11n COCO nano proxy）；与 `a3_labeled_scene_eval_45.json` 的旧逐图 pred 完全一致。")
    A("- **(b) COCO-s imgsz**：`a3_coco_s_imgsz_probe.json` results `640/960/1280` 的 `per_image_boxes` 框数（= `per_image_pred`）；单模型单尺度；conf0.25、跨类NMS0.5。")
    A("- **(c) V2 框池**：`a3_bbox_proposals_v2.json` `per_image[].n_after_nms`（37 个数值 GT 行；8 个 GT-null 行排除；V2 old gtC 与旧 GT241 逐图核对相同）。")
    A("- **(d) COCO-s tiled**：`full/tiles2x2/tiles3x3` 直接用各 config 的 `per_image_boxes` 框数；3 个 union 逐图 pred 由两个 config 的 `per_image_boxes` 拼接后**重新贪心跨类 NMS IoU0.5**（conf 降序；IoU>0.5 抑制）得到。")
    A("- **(e1) 多尺度并集**：`640/960/1280` 单尺度复用 imgsz 逐图框；`640+960 / 640+1280 / 960+1280 / 640+960+1280` 由保存的 imgsz 逐图框按尺度拼接后同法 NMS0.5 得到逐图 pred。")
    A("- **(e2) 轻量 ensemble**：单 YW-s 用 `a3_lightweight_ensemble_probe.json` 保存的逐图原始框先做 per-source NMS0.5（lab_terms 83→68 框；broad_bottle 62→62 框）；coco_s=COCO-s@640 的 119 框；coco_n=V2 `per_image[].raw_boxes` 中 `source=='coco'` 的 87 框（逐图数与 nano lane 的 `groups.proxy_container` 相同）；ensemble 逐图 pred = 源框拼接后跨源/跨类贪心 NMS0.5。")
    A("- **关键校验**：26/26 方法 GT241 旧探针聚合逐项精确复现（旧存储）；GT240 基线与 `a3_reconciled_eval_r741.json` 的 26/26 methods[].new 逐项精确一致；逐图 pred 与 r741 完全一致；然后才计算 GT245。")
    A("")

    # ---- §3 full results ----
    A("## 3. 新 GT245 全量结果（主表，按方法族排列；†=重复项）")
    A("")
    A("| 族 | 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT 图/框 | 桶 1-3 | 桶 4-10 | 桶 >10 |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for m in report["methods"]:
        n = m["new"]
        dag = "†" if m["duplicate_of"] else ""
        A(f"| {m['family_label']} | {m['name']}{dag} | {_m_row(n)} | {n['precision']:.4f} | {fpct(n['recall'])} | {n['f1']:.4f} | {n['anyhit']}/26 | {n['zfp_img']}/{n['zfp_box']} | {_b(n, '1-3')} | {_b(n, '4-10')} | {_b(n, '>10')} |")
    A("")
    A("> † `tiled.full`、`ms.640`、`ms.960`、`ms.1280`、`light.coco_s` 与对应 `coco_s.imgsz.*` 的逐图预测完全相同（重复项，不另计独立方法）。独立方法 21 个。")
    A("> 零 GT 桶（11 图 / GT=0）的 pred 框数=上表零GT框列；GT240→GT245 Δ=0。")
    A("")

    # ---- §4 delta ----
    A("## 4. GT240 基线 → GT245 当前 对照与 Δ")
    A("")
    A("| 族 | 方法 | TP/FP/FN 旧→新 | P 旧→新 (Δpp) | R 旧→新 (Δpp) | F1 旧→新 (Δpp) | anyhit 旧→新 | 零GT 图/框 旧→新 |")
    A("|---|---|---|---|---|---|---|---|")
    for m in report["methods"]:
        o, n, d = m["old"], m["new"], m["delta"]
        dag = "†" if m["duplicate_of"] else ""
        A(
            f"| {m['family_label']} | {m['name']}{dag} | {_m_row(o)} → {_m_row(n)} | "
            f"{o['precision']:.4f} → {n['precision']:.4f} ({fpp(d['precision_pp'])}pp) | "
            f"{fpct(o['recall'])} → {fpct(n['recall'])} ({fpp(d['recall_pp'])}pp) | "
            f"{o['f1']:.4f} → {n['f1']:.4f} ({fpp(d['f1_pp'])}pp) | "
            f"{o['anyhit']} → {n['anyhit']} | {o['zfp_img']}/{o['zfp_box']} → {n['zfp_img']}/{n['zfp_box']} |"
        )
    A("")
    A("- Δ = GT245 重算 − GT240 基线；P/R/F1 的 pp 为百分点。全部方法 Δanyhit=0、Δ零GT图/框=0（正图集合/零GT图集合不变）。")
    A("- #25 的预测框数 p 决定 Δ：GT 2→7 后，p≤2 者 TP 不变、FN+5；2<p≤7 者 TP+(p−2)、FP−(p−2)、FN+(7−p)；p>7 者 TP+5、FP−5。")
    A("")

    # ---- §5 contribution ----
    A("## 5. 唯一改变图 #25 的 TP/FP/FN 贡献（GT 2→7；pred 为各方法在 #25 的预测框数）")
    A("")
    A("| 方法 | pred@#25 | TP/FP/FN 旧(GT2) | TP/FP/FN 新(GT7) | Δ |")
    A("|---|---:|---|---|---|")
    for m in report["methods"]:
        e = m["changed_image_effects"][0]
        assert e["contact_index"] == "#25"
        dag = "†" if m["duplicate_of"] else ""
        A(f"| {m['name']}{dag} | {e['pred']} | {e['old']['tp']}/{e['old']['fp']}/{e['old']['fn']} | {e['new']['tp']}/{e['new']['fp']}/{e['new']['fn']} | {delta_cell(e)} |")
    A("")
    A("- 例：`v2.bbox_proposals` 在 #25 pred=7 → GT2 时 TP2/FP5/FN0，GT7 时 TP7/FP0/FN0 → TP+5/FP−5；`ms.640+960+1280` pred=4 → TP+2/FP−2/FN+3；`coco_s.imgsz.640` pred=2 → TP 不变/FN+5；`lanes.lab_items_yolo_container` pred=0 → FN+5。")
    A("- 所有 Δ 之和与 §4 一致（脚本断言）；逐图 pred 见 JSON `per_image_pred_counts`。")
    A("")

    # ---- §6 buckets ----
    A("## 6. 桶重算明细（0 / 1-3 / 4-10 / >10；GT240→GT245）")
    A("")
    A("| 方法 | 0 桶（11图/GT0）零GT 图/框 旧→新 | 1-3 桶 recall 旧→新 (Δpp) | 4-10 桶 recall 旧→新 (Δpp) | >10 桶 recall 旧→新 (Δpp) |")
    A("|---|---|---|---|---|")
    for m in report["methods"]:
        o, n, d = m["old"], m["new"], m["delta"]
        dag = "†" if m["duplicate_of"] else ""
        cells = []
        for key in TRACKED_BUCKETS:
            cells.append(bucket_arrow(o["bucket_recall"][key], n["bucket_recall"][key], d["bucket_recall_pp"][key]))
        A(f"| {m['name']}{dag} | {o['zfp_img']}/{o['zfp_box']} → {n['zfp_img']}/{n['zfp_box']}（不变） | {cells[0]} | {cells[1]} | {cells[2]} |")
    A("")
    A("- 0 桶：11 张零 GT 图，GT=0，桶 recall 无定义；桶 pred 框数=零GT框数（GT240→GT245 不变）。")
    A("- 每方法桶内 `images/gt/pred/tp/fp/fn/recall` 完整值见 JSON `methods[].old.buckets`（GT240）/ `methods[].new.buckets`（GT245）/ `methods[].rejected_alt_gt239_sensitivity.metrics.buckets`（被排除反事实）。")
    A("")

    # ---- §7 gates ----
    A("## 7. 容器-only 门槛复核（沿用旧探针阈值；post-hoc，不是验收）")
    A("")
    A("- 阈值：`container R>=0.60` 且 `bucket 4-10 recall>=0.50` 且 `zero-GT FP boxes<=1`。")
    A(f"- **GT245 终局通过**：`{'`, `'.join(report['container_gates']['passing_gt245_current']) or '无'}`。")
    A(f"- **GT240 基线通过**：`{'`, `'.join(report['container_gates']['passing_gt240_baseline']) or '无'}`。")
    A(f"- **GT241 历史通过**：`{'`, `'.join(report['container_gates']['passing_gt241_historical']) or '无'}`。")
    A(f"- **GT239 被排除反事实通过（不采用）**：`{'`, `'.join(report['container_gates']['passing_gt239_rejected_alt_not_adopted']) or '无'}`。")
    A(f"- 通过集合 GT240→GT245 不变：**{report['container_gates']['membership_unchanged_gt240_to_gt245']}**；GT241→GT245 不变：**{report['container_gates']['membership_unchanged_gt241_to_gt245']}**。")
    A("")
    if report["container_gates"]["passing_gt245_current"]:
        A("| GT245 通过方法 | R | 4-10 桶 | 零GT 框 | R≥60% | 4-10≥50% | 零GT≤1 |")
        A("|---|---:|---:|---:|---|---|---|")
        for mid in report["container_gates"]["passing_gt245_current"]:
            m = by_id[mid]
            n = m["new"]
            c = m["container_checks_new"]
            A(f"| {m['name']} | {fpct(n['recall'])} | {_b(n, '4-10')} | {n['zfp_box']} | {'✅' if c['container_R>=0.60'] else '❌'} | {'✅' if c['bucket_4_10_recall>=0.50'] else '❌'} | {'✅' if c['zero_gt_FP_boxes<=1'] else '❌'} |")
        A("")
    A("- **重要限制**：旧探针 `heat_hits>=5/10` 与 `sampled_box_validity>=0.80` 在 real-EHS 无 object/bbox GT 下**未评估（fail-closed not assessed）**；上表仅容器三项。无 bbox GT、post-hoc dev、非盲 → **不是验收，不得宣称可上线/全链可用**。")
    A("- 高 F1 方法若 4–10 桶 <0.50 即使 F1 高也未通过（见上）；GT245 相对 GT240 的通过集合变化以脚本布尔为准。")
    A("")

    # ---- §8 rejected historical alternative (NOT adopted) ----
    ps = report["rejected_alt_gt239_sensitivity"]
    A("## 8. 被排除的历史反事实备选（若 #36 曾按漏0→GT1 则总 GT239；不采用，非当前值）")
    A("")
    A(f"- **终局结论**：`#36`（`{ps['image']}`）用户最终确认「**漏6个**」→ confirmed1 + missing_reported6 = GT7（与旧GT7一致），A3 总 GT **245 不变**，missing 合计 9→**15**。此前 sheet04 回复「1是；漏0」曾隐含 GT=1，已由终局「漏6」排除。")
    A(f"- 本节 GT239 仅作**被排除的反事实**留档（若当初按 GT=1 则 A3 总 GT 239，−6）；**不是当前值、不是 pending 口径、不得引用**。受影响方法数（TP/FP/FN 任一变化）：**{ps['n_methods_with_tp_fp_fn_changed']} / 26**。")
    A(f"- 反事实（不采用）下若 GT=239：最高 F1 `{ps['best_f1_if_gt239_rejected_alt']['id']}`（F1 {ps['best_f1_if_gt239_rejected_alt']['f1']:.4f}，P {ps['best_f1_if_gt239_rejected_alt']['precision']:.4f}，R {fpct(ps['best_f1_if_gt239_rejected_alt']['recall'])}，TP/FP/FN {ps['best_f1_if_gt239_rejected_alt']['tp']}/{ps['best_f1_if_gt239_rejected_alt']['fp']}/{ps['best_f1_if_gt239_rejected_alt']['fn']}）；最高 R `{ps['best_recall_if_gt239_rejected_alt']['id']}`（R {fpct(ps['best_recall_if_gt239_rejected_alt']['recall'])}）；最高 P `{ps['best_precision_if_gt239_rejected_alt']['id']}`（P {ps['best_precision_if_gt239_rejected_alt']['precision']:.4f}）。")
    A(f"- 容器门槛（GT239 反事实，不采用）通过：`{'`, `'.join(ps['container_gates_passing_if_gt239_rejected_alt']) or '无'}`。")
    A("")
    A("| 方法 | pred@#36 | GT245 终局 TP/FP/FN | GT239 反事实 TP/FP/FN | ΔTP/ΔFP/ΔFN | GT245 F1 | GT239 反事实 F1 | ΔF1(pp) |")
    A("|---|---:|---|---|---|---:|---:|---:|")
    for e in ps["methods_changed"]:
        a, b = e["gt245"], e["gt239_rejected_alt_not_adopted"]
        d = e["delta_vs_gt245"]
        A(f"| {e['id']} | {e['pred_at_36']} | {a['tp']}/{a['fp']}/{a['fn']} | {b['tp']}/{b['fp']}/{b['fn']} | {d['tp']:+d}/{d['fp']:+d}/{d['fn']:+d} | {a['f1']:.4f} | {b['f1']:.4f} | {fpp(d['f1_pp'])} |")
    A("")
    A("- 终局当前口径始终是 §3/§4/§7 的 **GT245**；CSV #36=7 与终局 confirmed1+missing6 自洽；未改 CSV 数值。")
    A("")

    # ---- §9 validation/limits ----
    A("## 9. 验证、历史声明与复现")
    A("")
    A("### 9.1 已执行的校验")
    A("")
    A("- GT：GT241 Σ=241，GT240 Σ=240，最终 GT245 Σ=245（Δ240→245=+5，仅 #25 2→7）；GT239 仅为被排除的反事实 Σ=239（仅 #36 假设 7→1）；37 数值行；正图 26、零图 11 不变；CSV 37 数值行合计 245、全部等于 GT245（与 GT240 仅 #25 不同；#36=7 = confirmed1+missing6）。")
    A("- 旧探针复现：26/26 方法 GT241 聚合与原始 probe 存储值精确一致（含 lanes 旧 per-image pred/TP/FP/FN 逐图一致）。")
    A("- r741 基线复现：26/26 方法 GT240 指标与 `a3_reconciled_eval_r741.json#methods[].new` 逐项精确一致；GT241 历史指标与 `methods[].old` 逐项一致；`per_image_pred_counts` 完全一致。")
    A("- 重建一致性：tiled unions（3）、ms unions（4）、light 单 YW-s（2）与 ensembles（4）逐图 pred 均由保存框 NMS0.5 重建；旧 GT241 聚合（含 anyhit、零 GT、桶）全部精确复现。")
    A("- 重复项一致性：`tiled.full`=`ms.640`=`light.coco_s`=`coco_s.imgsz.640`；`ms.960`/`ms.1280` 与对应 imgsz 单尺度逐图 pred 一致。")
    A("- GT245 不变量（脚本断言，26/26）：`tp+fp=pred`、`tp+fn=245`；桶 GT 合计 245、桶图数合计 37、0 桶 GT=0；Δanyhit=0、Δ零GT图/框=0。")
    A("- 无模型推理/无 API/无权重/无 blind/default 修改；仅写指定 3 个新文件。")
    A("")
    A("### 9.2 历史/取代声明（重要）")
    A("")
    A("> **GT241 与 GT240 的 A3 容器场景计数数字对当前口径仅历史/诊断；当前以本表最终 GT245 为准（#36 已终局：confirmed1+missing6=GT7）。** r741 报告是 GT240 基线，供追溯与精确复现校验；旧探针只保留历史校验意义。任何把 GT241/GT240 数字与 GT245 混用的表格都无效。§8 的 GT239 仅为被终局「漏6」排除的反事实，**不得作为当前值引用**。")
    A("")
    for doc in OLD_GT_DOCS_SUPERSEDED:
        A(f"- 旧口径文档（历史）：`{doc}`")
    A("")
    A("### 9.3 局限（不得越界解读）")
    A("")
    for lim in report["limitations"]:
        A(f"- {lim}")
    A("")
    A("### 9.4 输入与复现")
    A("")
    A(f"- 复现命令：`{report['reproduce']['command']}`（纯本地 JSON/CSV 处理；无 torch/模型/网络）。")
    A("- 输入文件（SHA256/字节数在 JSON `inputs`）：")
    for inp in report["inputs"]:
        A(f"  - `{inp['file']}` — {inp['bytes']} bytes, sha256 `{inp['sha256'][:16]}…`")
    A("- 输出：`scripts/a3_reconciled_eval_gt245_r743.py`、`reports/fusion/a3_reconciled_eval_gt245_r743.json`（26 方法 GT240/GT245/GT241/Δ/桶/贡献/门槛/逐图预测；GT239 仅作被排除反事实留档）、`reports/fusion/a3_reconciled_eval_gt245_r743.md`（本报告）。")
    A("")
    return "\n".join(md) + "\n"


def main_gt245() -> None:
    report, md = build_report_gt245()
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(md, encoding="utf-8")
    gr = report["gt_reconciliation"]
    print("WROTE", OUT_JSON.relative_to(ROOT), OUT_JSON.stat().st_size, "bytes")
    print("WROTE", OUT_MD.relative_to(ROOT), OUT_MD.stat().st_size, "bytes")
    print("GT 241 -> 240 -> 245:", gr["gt241_historical_sum"], "->", gr["gt240_baseline_sum"], "->", gr["gt245_current_sum"],
          "| numeric rows:", gr["numeric_rows"], "| positive:", gr["positive_images"], "| zero:", gr["zero_gt_images"])
    print("changed 240->245:", [(u["contact_index"], u["old_gt"], u["new_gt"]) for u in gr["changed_rows_240_245"]])
    print("methods:", len(report["methods"]), "unique:", len(report["rankings"]["unique_method_ids"]),
          "| stored GT241 matched:", sum(1 for m in report["methods"] if m["old_stored_match"]), "/", len(report["methods"]))
    print("buckets 240:", [(b["bucket"], b["images"], b["gt"]) for b in gr["bucket_summary_gt240_baseline"]], "-> 245:",
          [(b["bucket"], b["images"], b["gt"]) for b in gr["bucket_summary_gt245_current"]])
    h = report["headlines"]
    print("best_f1:", h["best_f1"]["id"], h["best_f1"]["tp"], h["best_f1"]["fp"], h["best_f1"]["fn"], h["best_f1"]["precision"], h["best_f1"]["recall"], h["best_f1"]["f1"])
    print("best_recall:", h["best_recall"]["id"], h["best_recall"]["precision"], h["best_recall"]["recall"], h["best_recall"]["f1"])
    print("best_precision:", h["best_precision"]["id"], h["best_precision"]["precision"], h["best_precision"]["recall"], h["best_precision"]["f1"])
    print("f1 decreased:", h["f1_decreased_methods"])
    print("f1 increased:", h["f1_increased_methods"])
    print("gates passing GT240:", report["container_gates"]["passing_gt240_baseline"])
    print("gates passing GT245:", report["container_gates"]["passing_gt245_current"])
    print("gates passing GT239 (rejected alt, not adopted):", report["container_gates"]["passing_gt239_rejected_alt_not_adopted"])
    print("rejected-alt GT239 (not adopted): GT", report["rejected_alt_gt239_sensitivity"]["gt_total_if_36_gt1_rejected_alt"],
          "methods changed", report["rejected_alt_gt239_sensitivity"]["n_methods_with_tp_fp_fn_changed"],
          "best_f1_if_gt239_rejected_alt", report["rejected_alt_gt239_sensitivity"]["best_f1_if_gt239_rejected_alt"]["id"], report["rejected_alt_gt239_sensitivity"]["best_f1_if_gt239_rejected_alt"]["f1"])
    print("checks: sum245=", sum(m["new"]["gt"] for m in report["methods"]) // len(report["methods"]),
          "| all bucket sums 245=", all(sum(b["gt"] for b in m["new"]["buckets"]) == 245 for m in report["methods"]))


if __name__ == "__main__":
    main_gt245()

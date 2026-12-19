#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A3 object-level GT v2 (r748): 17 confirmed images (12 human_wechat + 5 kimi_ai_reviewed).

Scope / boundaries
------------------
* ZERO API, ZERO model inference, ZERO training, ZERO edits to existing data/CSV/
  default/blind files, no git commit/push.
* Reads only existing: a3_bbox_human_confirmations.json, a3_bbox_proposals_v2.json,
  a3_coco_s_tiled_probe.json (saved 2x2 tile boxes for #40), a3_labeling_filled.csv,
  and a3_object_gt_v1.json (validation reference only).
* Object unit = candidate-box identity accepted as a container by the reviewer
  (human WeChat confirmation, or user-delegated Kimi K3.1 Pro vision review) plus
  the reviewer-reported number of unboxed containers (missing). It is NOT a bbox
  tightness / IoU / mAP annotation.
* The 5 Kimi images are AI-reviewed, NOT human gold; they were selected non-randomly
  from a high-recall union proposal pool (V2+tiled), so their acceptance/precision
  is a proposal-acceptance rate under that selection, not an independent detector
  precision. V2/union proposal boxes were reviewed/confirmed: a V2-box acceptance
  loop is acknowledged.

Writes only:
  reports/fusion/a3_object_gt_v2.json
  reports/fusion/a3_object_gt_v2.md
Run:  python scripts/a3_object_gt_v2_r748.py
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
OUT_JSON = FUSION / "a3_object_gt_v2.json"
OUT_MD = FUSION / "a3_object_gt_v2.md"

SCHEMA = "a3-object-gt-v2-r748"
VERSION = "a3-object-gt-v2"
ROUND = "r748"

# 12 human WeChat confirmations. #36 is human-origin (box1 confirmed, user said
# missing6 -> GT7) and its final GT was then updated by the user-delegated Kimi
# review (confidence 0.96: GT7->5, missing6->4). It remains in the human-only 12
# group per task definition, with the AI update explicitly flagged.
HUMAN_ONLY = ["#14", "#19", "#28", "#42", "#18", "#34", "#41", "#45", "#25", "#37", "#22", "#36"]
# 5 newly adopted Kimi AI-reviewed confirmations.
KIMI_ONLY = ["#32", "#40", "#01", "#39", "#17"]
ADOPTED = HUMAN_ONLY + KIMI_ONLY
# Notes records that were intentionally NOT adopted (low confidence / ambiguous).
NOT_ADOPTED = ["#05", "#06", "#12", "#26", "#16", "#24", "#03"]

# Candidate pool as reviewed on each contact sheet.
#   sheet05 (#32,#40,#01,#39): merged V2 + tiled full + tiled tiles2x2, greedy NMS IoU0.5
#   sheet06 (#17,#05,#06,#12): V2-only candidates
#   human 12 images: V2 proposals only (identical pool to a3_object_gt_v1)
KIMI_UNION_SHEET05 = {"#32", "#40", "#01", "#39"}

REJECTION_NOTES = {
    "#14": {3: "用户语音：3号是袋子，不算容器（1、2、4 保温杯算容器）"},
    "#19": {1: "用户最终确认：唯一塑料罐=2号（容器）；1号不算"},
    "#41": {3: "用户语音：3号是窗户，被误识别成容器；不算"},
    "#37": {1: "用户：1不是；漏4（0确认+漏4=GT4）"},
}

NMS_IOU = 0.5

INPUT_FILES = [
    ("a3_bbox_human_confirmations.json", "adopted 17 + excluded 7 records; final confirmation state"),
    ("a3_bbox_proposals_v2.json", "V2 proposals: human 12 images + Kimi #32/#17 candidates; merged sheet05 base for #01/#39"),
    ("a3_coco_s_tiled_probe.json", "saved tiles2x2 boxes for #40 (V2 had 0 boxes on #40); tiled full/tiles2x2 members for sheet05 candidates"),
    ("a3_labeling_filled.csv", "image paths / CSV container GT cross-check (read-only; not modified)"),
    ("a3_object_gt_v1.json", "previous 12-image object GT v1 (validation / superseded lineage only)"),
]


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


def iou(a: list[float], b: list[float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _v2_candidates(v2_row: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for p in v2_row["proposals"]:
        bid = int(p["box_id"])
        out.append({
            "box_id": bid,
            "xyxy": [float(v) for v in p["xyxy"]],
            "conf": float(p["conf"]),
            "cls": p["cls"],
            "sources": list(p["sources"]),
            "v2_box_ids": [bid],
            "v2_sources": list(p["sources"]),
            "tiled_sources": [],
            "rep_ref": f"V2#{bid}",
            "members": [f"V2#{bid}"],
            "n_members": 1,
        })
    return out


def _sheet05_candidates(ci: str, v2_row: dict[str, Any], tiled_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Replicate make_bbox_sheet05_r743.py build_merged exactly (saved boxes only).

    Union V2 + tiled full + tiled tiles2x2, conf-desc greedy class-agnostic NMS0.5;
    ties V2 < full < 2x2. Candidate ids are the green numbers shown to Kimi on sheet05.
    """
    img = v2_row["image"]
    items: list[dict[str, Any]] = []
    for p in v2_row["proposals"]:
        items.append({
            "xyxy": [float(v) for v in p["xyxy"]], "conf": float(p["conf"]), "cls": p["cls"],
            "origin": "V2", "ref": f"V2#{int(p['box_id'])}",
            "v2_tags": ["V2:" + s for s in p["sources"]], "prio": 0,
        })
    for i, b in enumerate(tiled_cfg["full"]["per_image_boxes"][img], 1):
        items.append({
            "xyxy": [float(v) for v in b["xyxy"]], "conf": float(b["conf"]), "cls": b["cls"],
            "origin": "tiled:full", "ref": f"full#{i}", "v2_tags": [], "prio": 1,
        })
    for i, b in enumerate(tiled_cfg["tiles2x2"]["per_image_boxes"][img], 1):
        items.append({
            "xyxy": [float(v) for v in b["xyxy"]], "conf": float(b["conf"]), "cls": b["cls"],
            "origin": "tiled:tiles2x2", "ref": f"2x2#{i}", "v2_tags": [], "prio": 2,
        })
    items.sort(key=lambda it: (-it["conf"], it["prio"], it["ref"]))
    kept: list[dict[str, Any]] = []
    for it in items:
        hits = [(iou(it["xyxy"], k["xyxy"]), j) for j, k in enumerate(kept)]
        hit = [(v, j) for v, j in hits if v >= NMS_IOU - 1e-12]
        if hit:
            _, j = max(hit)
            kept[j]["members"].append(it)
        else:
            k = dict(it)
            k["members"] = [it]
            kept.append(k)
    out = []
    for idx, k in enumerate(kept, 1):
        mem = k["members"]
        v2_members = [m for m in mem if m["origin"] == "V2"]
        v2_sources: list[str] = []
        for m in v2_members:
            for tag in m["v2_tags"]:
                s = tag[len("V2:"):]
                if s not in v2_sources:
                    v2_sources.append(s)
        tiled_sources = []
        if any(m["origin"] == "tiled:full" for m in mem):
            tiled_sources.append("tiled:full")
        if any(m["origin"] == "tiled:tiles2x2" for m in mem):
            tiled_sources.append("tiled:tiles2x2")
        out.append({
            "box_id": idx,
            "xyxy": [round(v, 2) for v in k["xyxy"]],
            "conf": round(k["conf"], 4),
            "cls": k["cls"],
            "sources": v2_sources + tiled_sources,
            "v2_box_ids": [int(m["ref"].split("#")[1]) for m in v2_members],
            "v2_sources": v2_sources,
            "tiled_sources": tiled_sources,
            "rep_ref": k["ref"],
            "members": [m["ref"] for m in mem],
            "n_members": len(mem),
        })
    return out


def build_candidates(ci: str, v2_by_ci: dict[str, dict[str, Any]], tiled_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    v2_row = v2_by_ci[ci]
    if ci in KIMI_UNION_SHEET05:
        cands = _sheet05_candidates(ci, v2_row, tiled_cfg)
    else:
        cands = _v2_candidates(v2_row)
    assert [c["box_id"] for c in cands] == list(range(1, len(cands) + 1)), (ci, [c["box_id"] for c in cands])
    return cands


def build_gt() -> dict[str, Any]:
    conf = load_json(FUSION / "a3_bbox_human_confirmations.json")
    v2 = load_json(FUSION / "a3_bbox_proposals_v2.json")
    tiled = load_json(FUSION / "a3_coco_s_tiled_probe.json")
    v1 = load_json(FUSION / "a3_object_gt_v1.json")
    records: dict[str, dict[str, Any]] = conf["records"]
    v2_by_ci = {row["contact_index"]: row for row in v2["per_image"]}
    tiled_cfg = tiled["summary"]["configs"]

    csv_rows: dict[str, dict[str, str]] = {}
    with (FUSION / "a3_labeling_filled.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            csv_rows[row["contact_index"].strip()] = row

    assert len(records) == 24, f"expected 24 confirmation records, got {len(records)}"
    assert set(ADOPTED) | set(NOT_ADOPTED) == set(records), "adopted + not_adopted != all 24 records"
    assert not (set(ADOPTED) & set(NOT_ADOPTED))

    per_image: list[dict[str, Any]] = []
    for ci in ADOPTED:
        rec = records[ci]
        prov = "human_wechat" if ci in HUMAN_ONLY else "kimi_ai_reviewed"
        group = "human_only_12" if ci in HUMAN_ONLY else "kimi_only_5"
        cands = build_candidates(ci, v2_by_ci, tiled_cfg)
        by_id = {c["box_id"]: c for c in cands}
        cand_ids = [c["box_id"] for c in cands]
        confirmed_ids = [int(x) for x in rec["confirmed_ids"]]
        rejected_ids = [int(x) for x in rec.get("rejected_ids") or []]
        duplicate_ids = [int(x) for x in rec.get("duplicate_box_ids") or []]
        unclear_ids = [int(x) for x in rec.get("unclear_ids") or []]
        unspecified_ids = [int(x) for x in rec.get("unspecified_ids") or []]
        parts = [confirmed_ids, rejected_ids, duplicate_ids, unclear_ids, unspecified_ids]
        flat = [x for part in parts for x in part]
        assert sorted(flat) == cand_ids, f"{ci}: decisions do not partition candidates: {sorted(flat)} vs {cand_ids}"
        assert len(flat) == len(set(flat)), f"{ci}: duplicate decision ids"
        assert not unclear_ids and not unspecified_ids, f"{ci}: unexpected unclear/unspecified ids"

        record_proposal_ids = [int(x) for x in rec.get("proposal_ids") or []]
        if ci == "#40":
            # V2 produced 0 proposals for #40; sheet05 showed 2 tiles2x2 candidates (box 1,2)
            # which Kimi confirmed. The confirmation record's proposal_ids was left empty;
            # candidate count 2 comes from the sheet05 candidate pool saved in tiled probe.
            assert record_proposal_ids == [], "#40 record proposal_ids unexpectedly non-empty"
            assert cand_ids == [1, 2] and confirmed_ids == [1, 2]
            candidate_pool = "sheet05 union pool: V2(0) + tiled full(0) + tiled tiles2x2(2) -> 2 candidates"
        else:
            assert record_proposal_ids == cand_ids, f"{ci}: record proposal_ids {record_proposal_ids} != candidates {cand_ids}"
            candidate_pool = (
                "sheet05 union pool: V2 + tiled full + tiled tiles2x2, greedy NMS IoU0.5"
                if ci in KIMI_UNION_SHEET05
                else ("V2 proposals only (sheet06)" if ci == "#17" else "V2 proposals only (human sheets)")
            )

        missing = int(rec.get("missing_reported") or 0)
        new_gt = int(rec["gt_container_updated"])
        old_gt = int(rec["gt_container_previous"])
        implied = int(rec["implied_container_count"])
        assert new_gt == implied == len(confirmed_ids) + missing, f"{ci}: GT != confirmed+missing"
        csv_gt_raw = (csv_rows[ci]["container_count_gt"] or "").strip()
        csv_gt = int(float(csv_gt_raw))
        assert csv_gt == new_gt, f"{ci}: CSV container count {csv_gt} != confirmation GT {new_gt}"

        duplicate_groups = rec.get("duplicate_groups") or []
        dup_reason: dict[int, dict[str, Any]] = {}
        for grp in duplicate_groups:
            ids = [int(x) for x in grp["ids"]]
            for did in ids:
                others = [x for x in ids if x != did]
                dup_reason[did] = {"duplicate_of": others, "reason": grp.get("reason", "")}

        def enrich(c: dict[str, Any], decision: str) -> dict[str, Any]:
            b = dict(c)
            b["provenance"] = prov
            b["decision"] = decision
            return b

        confirmed_boxes = []
        for bid in confirmed_ids:
            b = enrich(by_id[bid], "confirmed")
            ut = (rec.get("object_types") or {}).get(str(bid))
            if ut:
                b["user_object_type"] = ut
            if prov == "kimi_ai_reviewed":
                b["ai_verdict"] = "yes"
            confirmed_boxes.append(b)
        rejected_boxes = []
        for bid in rejected_ids:
            b = enrich(by_id[bid], "rejected")
            ut = (rec.get("object_types") or {}).get(str(bid))
            if ut:
                b["user_object_type"] = ut
            note = REJECTION_NOTES.get(ci, {}).get(bid)
            if note:
                b["rejection_note"] = note
            rejected_boxes.append(b)
        duplicate_boxes = []
        for bid in duplicate_ids:
            b = enrich(by_id[bid], "duplicate")
            b["duplicate_of"] = dup_reason.get(bid, {}).get("duplicate_of", [])
            b["duplicate_reason"] = dup_reason.get(bid, {}).get("reason", "")
            b["ai_verdict"] = "yes_but_duplicate"
            duplicate_boxes.append(b)

        accepted = len(confirmed_ids)
        rej = len(rejected_ids)
        dup = len(duplicate_ids)
        denom_excl = accepted + rej
        precision_excl = (accepted / denom_excl) if denom_excl else None
        precision_incl = accepted / len(cands) if cands else None
        recall = accepted / new_gt if new_gt else None
        f1_excl = (2 * accepted / (2 * accepted + rej + missing)) if accepted else None
        f1_incl = (2 * accepted / (2 * accepted + rej + dup + missing)) if accepted else None

        entry: dict[str, Any] = {
            "contact_index": ci,
            "image": rec["image"],
            "image_path": csv_rows[ci]["image_path"],
            "provenance": prov,
            "review_group": group,
            "candidate_pool": candidate_pool,
            "confirmation_status": rec.get("status"),
            "reviewer": rec.get("reviewer"),
            "reviewed_at": rec.get("reviewed_at"),
            "reply_batch": rec.get("reply_batch"),
            "sheet": "05" if ci in KIMI_UNION_SHEET05 else ("06" if ci == "#17" else ("first8" if ci in HUMAN_ONLY[:8] else "sheet04")),
            "old_gt": old_gt,
            "new_gt": new_gt,
            "delta_gt": new_gt - old_gt,
            "implied_container_count": implied,
            "candidate_boxes": len(cands),
            "proposals": len(cands),
            "record_proposal_ids": record_proposal_ids,
            "accepted_unique_boxes": accepted,
            "rejected_boxes_count": rej,
            "duplicate_boxes_count": dup,
            "unclear_boxes_count": len(unclear_ids),
            "unspecified_boxes_count": len(unspecified_ids),
            "confirmed_ids": confirmed_ids,
            "rejected_ids": rejected_ids,
            "duplicate_box_ids": duplicate_ids,
            "unclear_ids": unclear_ids,
            "unspecified_ids": unspecified_ids,
            "missing_reported": missing,
            "confirmed_plus_missing": accepted + missing,
            "unexplained_gap": new_gt - (accepted + missing),
            "precision_excl_duplicate": r4(precision_excl),
            "precision_excl_duplicate_pct": None if precision_excl is None else round(precision_excl * 100, 2),
            "precision_incl_duplicate": r4(precision_incl),
            "precision_incl_duplicate_pct": None if precision_incl is None else round(precision_incl * 100, 2),
            "recall": r4(recall),
            "recall_pct": None if recall is None else round(recall * 100, 2),
            "f1_excl_duplicate": r4(f1_excl),
            "f1_incl_duplicate": r4(f1_incl),
            "csv_container_count_gt": csv_gt,
            "csv_annotation_status": csv_rows[ci].get("annotation_status"),
            "confirmed_boxes": confirmed_boxes,
            "rejected_boxes": rejected_boxes,
            "duplicate_boxes": duplicate_boxes,
            "notes": rec.get("notes"),
        }
        if rec.get("raw_reply_segment") is not None:
            entry["raw_reply_segment"] = rec.get("raw_reply_segment")
        if rec.get("assumption"):
            entry["assumption"] = rec.get("assumption")
        if ci in ("#41", "#37", "#22"):
            entry["human_prior_ai_review_note"] = "Kimi low-confidence cross-check only; not adopted as GT change (GT kept from human / other evidence)"
        if ci == "#36":
            entry["provenance_detail"] = (
                "human_wechat origin: user confirmed box1 and reported missing6 -> GT7; "
                "then user-delegated Kimi K3.1 Pro review (confidence 0.96) saw 5 large plastic jugs "
                "-> GT7->5, missing6->4. Final GT/missing are AI-updated; AI review is not human gold."
            )
            entry["historical_before_kimi"] = rec.get("history_before_kimi")
            entry["ai_review"] = rec.get("ai_review")
            entry["ai_update"] = {
                "by": "kimi-k3.1-pro",
                "authorized_by": "user-delegated (AI vision review; reliable results need no user review)",
                "confidence": (rec.get("ai_review") or {}).get("confidence"),
                "gt_before": 7, "gt_after": 5, "missing_before": 6, "missing_after": 4,
                "verified_visible_containers": 5,
                "note": "Final GT/missing of #36 are AI-updated on a human-origin record; AI review is NOT human gold. Old human 漏6/GT7 retained in historical_before_kimi.",
            }
        elif prov == "kimi_ai_reviewed":
            entry["provenance_detail"] = (
                "kimi_ai_reviewed: user-delegated Kimi K3.1 Pro bbox review of sheet05/06; "
                "AI review is not human gold; adopted only where confidence med/high and count matched."
            )
            entry["ai_review"] = rec.get("ai_review")
        else:
            entry["provenance_detail"] = "human_wechat bbox confirmation (user WeChat/voice)"
            if rec.get("ai_review") and (rec["ai_review"].get("confidence") is not None):
                entry["ai_review_note_only"] = "Kimi cross-check was reference only; human confirmation governs"
        if ci == "#39":
            entry["candidate_id_mapping_note"] = (
                "sheet05 candidate ids follow merged-pool confidence order, not V2 ids: "
                "candidate 1 = V2 box 2; candidate 2 = V2 box 1; candidates 3-7 = V2 boxes 3-7. "
                "All 7 accepted, so the accepted set is identical either way; per-box v2_box_ids record the mapping."
            )
        if ci == "#40":
            entry["candidate_id_mapping_note"] = (
                "V2 had zero proposals on #40; the two reviewed/confirmed candidates are the sheet05 "
                "tiles2x2 boxes (V2 box ids absent). confirmation record proposal_ids is [] while confirmed_ids=[1,2]."
            )
        per_image.append(entry)

    # ---------------- aggregate ----------------
    def agg(entries: list[dict[str, Any]]) -> dict[str, Any]:
        proposals = sum(e["proposals"] for e in entries)
        accepted = sum(e["accepted_unique_boxes"] for e in entries)
        rejected = sum(e["rejected_boxes_count"] for e in entries)
        duplicate = sum(e["duplicate_boxes_count"] for e in entries)
        unclear = sum(e["unclear_boxes_count"] for e in entries)
        unspecified = sum(e["unspecified_boxes_count"] for e in entries)
        missing = sum(e["missing_reported"] for e in entries)
        gt = sum(e["new_gt"] for e in entries)
        old_gt = sum(e["old_gt"] for e in entries)
        assert accepted + rejected + duplicate + unclear + unspecified == proposals, "proposal partition failed"
        assert accepted + missing == gt, "accepted + missing != GT"
        assert accepted + rejected == proposals - duplicate
        p_excl = accepted / (accepted + rejected) if (accepted + rejected) else None
        p_incl = accepted / proposals if proposals else None
        recall = accepted / gt if gt else None
        f1_excl = 2 * accepted / (2 * accepted + rejected + missing) if accepted else None
        f1_incl = 2 * accepted / (2 * accepted + rejected + duplicate + missing) if accepted else None
        return {
            "images": len(entries),
            "contact_indices": [e["contact_index"] for e in entries],
            "proposals": proposals,
            "accepted_unique": accepted,
            "rejected": rejected,
            "duplicate": duplicate,
            "unclear": unclear,
            "unspecified": unspecified,
            "missing_reported": missing,
            "gt_total": gt,
            "old_gt_total": old_gt,
            "delta_gt": gt - old_gt,
            "accepted_plus_missing": accepted + missing,
            "unexplained_gap": gt - (accepted + missing),
            "precision_excl_duplicate": r4(p_excl),
            "precision_excl_duplicate_pct": None if p_excl is None else round(p_excl * 100, 2),
            "precision_excl_duplicate_fraction": f"{accepted}/{accepted + rejected}",
            "precision_incl_duplicate": r4(p_incl),
            "precision_incl_duplicate_pct": None if p_incl is None else round(p_incl * 100, 2),
            "precision_incl_duplicate_fraction": f"{accepted}/{proposals}",
            "recall": r4(recall),
            "recall_pct": None if recall is None else round(recall * 100, 2),
            "recall_fraction": f"{accepted}/{gt}",
            "f1_excl_duplicate": r4(f1_excl),
            "f1_excl_duplicate_fraction": f"2*{accepted}/(2*{accepted}+{rejected}+{missing})",
            "f1_incl_duplicate": r4(f1_incl),
            "f1_incl_duplicate_fraction": f"2*{accepted}/(2*{accepted}+{rejected}+{duplicate}+{missing})",
            "precision_definition": "exclude-duplicate: accepted / (accepted + rejected); include-duplicate: accepted / all candidate proposals (duplicate counts non-TP)",
            "recall_definition": "accepted unique boxes / GT units (accepted + missing unboxed); missing = FN at count level",
        }

    human_entries = [e for e in per_image if e["provenance"] == "human_wechat"]
    kimi_entries = [e for e in per_image if e["provenance"] == "kimi_ai_reviewed"]
    assert len(human_entries) == 12 and len(kimi_entries) == 5
    agg_all = agg(per_image)
    agg_human = agg(human_entries)
    agg_kimi = agg(kimi_entries)

    # Expected hard checks (computed, not assumed blindly).
    assert agg_all["images"] == 17 and agg_all["proposals"] == 58 and agg_all["accepted_unique"] == 53
    assert agg_all["rejected"] == 4 and agg_all["duplicate"] == 1 and agg_all["missing_reported"] == 32
    assert agg_all["gt_total"] == 85 and agg_all["old_gt_total"] == 83
    assert agg_human["proposals"] == 40 and agg_human["accepted_unique"] == 36 and agg_human["rejected"] == 4
    assert agg_human["duplicate"] == 0 and agg_human["missing_reported"] == 13 and agg_human["gt_total"] == 49
    assert agg_human["old_gt_total"] == 47
    assert agg_kimi["proposals"] == 18 and agg_kimi["accepted_unique"] == 17 and agg_kimi["rejected"] == 0
    assert agg_kimi["duplicate"] == 1 and agg_kimi["missing_reported"] == 19 and agg_kimi["gt_total"] == 36
    assert agg_kimi["old_gt_total"] == 36
    assert per_image[[e["contact_index"] for e in per_image].index("#17")]["duplicate_box_ids"] == [6]
    assert per_image[[e["contact_index"] for e in per_image].index("#36")]["new_gt"] == 5
    assert per_image[[e["contact_index"] for e in per_image].index("#36")]["missing_reported"] == 4

    # CSV cross-check: 17-image sum == 85, numeric 37 rows sum == 243.
    csv_gt_17 = sum(int(float(csv_rows[ci]["container_count_gt"])) for ci in ADOPTED)
    numeric_rows = [r for r in csv_rows.values() if (r["container_count_gt"] or "").strip().lower() not in ("", "unknown")]
    csv_gt_numeric_37 = sum(int(float(r["container_count_gt"])) for r in numeric_rows)
    assert csv_gt_17 == 85 and len(numeric_rows) == 37 and csv_gt_numeric_37 == 243

    # Previous object GT v1 reference: 12 images, 40 proposals, 36 accepted, 4 rejected, missing15, GT51.
    assert v1["summary"]["images"] == 12 and v1["summary"]["proposal_boxes"] == 40
    assert v1["summary"]["confirmed_boxes"] == 36 and v1["summary"]["rejected_boxes"] == 4
    assert v1["summary"]["missing_reported_total"] == 15 and v1["summary"]["new_gt_total"] == 51
    v1_ci = [im["contact_index"] for im in v1["images"]]
    assert set(v1_ci) == set(HUMAN_ONLY) and len(v1_ci) == 12, (v1_ci, HUMAN_ONLY)
    # old v1 confirmed/rejected ids must equal current for the human-origin 12
    for e in human_entries:
        v1im = next(im for im in v1["images"] if im["contact_index"] == e["contact_index"])
        assert e["confirmed_ids"] == [int(x) for x in v1im["confirmed_ids"]], e["contact_index"]
        assert e["rejected_ids"] == [int(x) for x in v1im["rejected_ids"]], e["contact_index"]
        for b in e["confirmed_boxes"]:
            vb = next((x for x in v1im["confirmed_boxes"] if int(x["box_id"]) == b["box_id"]), None)
            assert vb is not None and [float(v) for v in vb["xyxy"]] == b["xyxy"], (e["contact_index"], b["box_id"])

    # Not-adopted records (excluded; only noted, never in GT).
    excluded = []
    for ci in NOT_ADOPTED:
        rec = records[ci]
        ar = rec.get("ai_review") or {}
        excluded.append({
            "contact_index": ci,
            "image": rec.get("image"),
            "status": rec.get("status"),
            "adopted": False,
            "proposal_ids": rec.get("proposal_ids"),
            "confirmed_ids": rec.get("confirmed_ids"),
            "missing_reported": rec.get("missing_reported"),
            "ai_confidence": ar.get("confidence"),
            "ai_suggested_total": ar.get("suggested_total"),
            "reason_not_adopted": "low confidence and/or ambiguous container definition; notes record only, no GT change (excluded from GT v2)",
            "notes": rec.get("notes"),
        })

    consistency_checks = [
        f"17 adopted images = 12 human_wechat + 5 kimi_ai_reviewed; 24 confirmation records = 17 adopted + 7 excluded notes records.",
        "Adopted candidate ids per image are contiguous 1..n and partition exactly into confirmed / rejected / duplicate / unclear / unspecified (unclear=unspecified=0 on all 17).",
        "Proposals: 58 = human-only 40 + Kimi-only 18 (#32 1, #40 2, #01 2, #39 7, #17 6).",
        "Accepted unique: 53 = human-only 36 + Kimi-only 17 (#32 1, #40 2, #01 2, #39 7, #17 5).",
        "Rejected: 4 (all human-only: #14 box3, #19 box1, #41 box3, #37 box1); Kimi-only rejected 0.",
        "Duplicate: 1 (#17 box6 = same bottle as box1; duplicate group [1,6]); counted as proposal but neither accepted-unique nor rejected.",
        "Proposal partition: 53 accepted unique + 4 rejected + 1 duplicate = 58 proposals.",
        "Missing unboxed reported: 32 = human-only 13 (#41 1, #37 4, #36 4, #22 4) + Kimi-only 19 (#32 1, #40 2, #01 6, #39 5, #17 5).",
        "GT units: 85 = human-only 49 + Kimi-only 36 = accepted 53 + missing 32; unexplained gap 0.",
        "Old GT (before bbox confirmations, gt_container_previous): 83 = human-only 47 + Kimi-only 36; delta +2 (human #25 2->7 +5, #36 7->5 -2, first8 net -1? -> total +2).",
        "CSV cross-check: 17 adopted images sum to 85; all 37 numeric CSV rows sum to 243; #36 CSV=5, #25 CSV=7.",
        "#36: box1 confirmed; human history before Kimi missing6/GT7; final Kimi .96 update missing4/GT5; implies 1+4=5; CSV 5.",
        "#25: boxes1-7 all confirmed, missing0 -> GT7 (CSV 7); old GT2.",
        "#40: record proposal_ids=[] because V2 had 0 boxes; sheet05 showed 2 tiles2x2 candidates, both confirmed; candidate count 2 from saved tiled probe boxes.",
        "#39: sheet05 candidate ids 1/2 map to V2 boxes 2/1 (confidence order); cands 3-7 map to V2 3-7; all 7 accepted.",
        "Human-origin 12: confirmed ids, rejected ids, and confirmed xyxy exactly match a3_object_gt_v1.json (only #36 GT/missing and #25 GT changed).",
        "Object GT v1 (12 images, GT51) superseded: current 12 human-origin images sum to 49 (#36 7->5) and +5 Kimi images (36) -> GT85.",
        "Provenance is image/box level: human_wechat vs kimi_ai_reviewed; #36 is human-origin with explicit kimi_ai_reviewed update flagged.",
    ]

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "round": ROUND,
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": "A3 object-level GT v2 (r748): 17 images = 12 human WeChat + 5 Kimi AI-reviewed; 53 accepted unique boxes, 32 missing, GT85",
        "protection": {
            "cloud_api_called": False,
            "model_inference_called": False,
            "training_or_finetune_called": False,
            "existing_inputs_modified": False,
            "csv_modified": False,
            "blind_v1_v2_touched": False,
            "default_changed": False,
            "git_commit_or_push": False,
            "only_outputs": [str(OUT_JSON.relative_to(ROOT)).replace("\\", "/"), str(OUT_MD.relative_to(ROOT)).replace("\\", "/")],
        },
        "scope": {
            "object_unit": "candidate-box container identity accepted by the reviewer + unboxed missing count; NOT bbox tightness/IoU/mAP",
            "images": 17,
            "human_only_12": HUMAN_ONLY,
            "kimi_only_5": KIMI_ONLY,
            "excluded_not_adopted_7": NOT_ADOPTED,
            "selection": "post-hoc dev; non-random; human 12 selected earlier; Kimi 5 = 4 from sheet05 high-recall union (V2+full+tiled2x2) + #17 from sheet06 V2-only; NOT acceptance",
            "human_gt_labels": "human WeChat/voice confirmations (AI review reference only where flagged)",
            "kimi_review": "Kimi K3.1 Pro vision bbox review, user-delegated; AI review NOT human gold; adopted only med/high confidence with count match",
            "loop_note": "V2/union proposal boxes were reviewed and confirmed by human/Kimi -> proposal acceptance loop; 'precision' is acceptance rate of candidate proposals, not independent detector precision",
            "not": ["no bbox tightness IoU/mAP", "no acceptance", "no blind/test", "no default change", "no change to A3 container counts (GT243 unchanged by this object report)"],
        },
        "summary": agg_all,
        "by_provenance": {
            "human_only_12": agg_human,
            "kimi_only_5": agg_kimi,
            "all_17": agg_all,
        },
        "definitions": {
            "proposal_candidates": "candidate boxes shown to the reviewer (V2 proposals for human 12 and #17; sheet05 merged V2+full+2x2 for #01/#39; #40 = 2 tiles2x2 boxes because V2 had none).",
            "accepted_unique": "candidate boxes confirmed as independent containers; duplicates excluded.",
            "rejected": "candidate boxes confirmed NOT containers.",
            "duplicate": "#17 box6 is the same physical bottle as box1; counted once via box1; proposal but not accepted-unique nor rejected.",
            "missing_reported": "unboxed container count reported by the reviewer; adds to GT denominator as FN at count level; no box to match.",
            "GT": "accepted_unique + missing_reported = 53 + 32 = 85 over 17 images.",
            "precision_excl_duplicate": "accepted_unique / (accepted_unique + rejected) = 53/(53+4)=53/57=92.98%; duplicate excluded from denominator.",
            "precision_incl_duplicate": "accepted_unique / all proposals = 53/58=91.38%; duplicate treated as non-TP in denominator.",
            "recall": "accepted_unique / GT = 53/85=62.35%; missing unboxed units are count-level FN (not bbox IoU).",
            "f1": "count-level harmonic mean: 2*accepted/(2*accepted+rejected+missing); incl-duplicate variant adds duplicate to the non-TP term.",
            "human_only_12": "human_wechat provenance; includes #36 whose final GT/missing were updated by Kimi .96 (flagged).",
            "kimi_only_5": "kimi_ai_reviewed provenance; AI review not human gold; selected non-randomly from high-recall pool.",
        },
        "changed_vs_object_gt_v1": {
            "v1": {"images": 12, "gt_total": 51, "accepted": 36, "rejected": 4, "missing": 15},
            "v2_human_only_12": {"images": 12, "gt_total": 49, "accepted": 36, "rejected": 4, "missing": 13},
            "v2_kimi_only_5": {"images": 5, "gt_total": 36, "accepted": 17, "rejected": 0, "duplicate": 1, "missing": 19},
            "v2_all_17": {"images": 17, "gt_total": 85, "accepted": 53, "rejected": 4, "duplicate": 1, "missing": 32},
            "notes": "v1 12-image GT51 = human-only GT with #36=7/missing6; after Kimi .96 update #36=5/missing4 the same 12 images sum to 49; adding Kimi 5 images (GT36) gives GT85. Old GT245-era object GT v1 is superseded.",
        },
        "per_image": per_image,
        "excluded_not_adopted": excluded,
        "not_adopted_note": "7 notes/pending records excluded from GT v2 (no confirmed boxes adopted; A3 container counts unchanged). #05/#06/#12 low/ambiguous; #26/#16/#24/#03 count mismatch/definition ambiguity per a3_bbox_user_replies.md.",
        "consistency_checks": consistency_checks,
        "inputs": [
            {"file": f"reports/fusion/{name}", "sha256": sha256_file(FUSION / name), "use": use}
            for name, use in INPUT_FILES
        ],
        "limitations": [
            "Kimi 5 images are AI-reviewed, NOT human gold; conclusions about those images must carry AI provenance.",
            "Non-random, post-hoc dev selection; not acceptance, not blind/test evidence.",
            "Kimi 5 came from a high-recall union pool (V2+tiled) / V2-only sheet06 -> proposal precision is acceptance rate and inflated by selection; not independent detector precision.",
            "V2/union boxes were confirmed, so object GT is a proposal-acceptance loop (design choice); 53 is accepted unique candidate count, not total visible containers.",
            "Missing unboxed units are count-level FN only; no bbox for them -> no IoU/mAP from this GT.",
            "Confirmed boxes are identity acceptance, not tightness/IoU annotations; box coordinates are saved model proposal coordinates (rounded to 2dp for sheet05 merged candidates).",
            "#36 final GT/missing were AI-updated (.96) on a human-origin record; old human missing6/GT7 history retained in historical_before_kimi.",
            "#40 candidate boxes come from saved tiles2x2 (V2 had 0 proposals); confirmation record proposal_ids=[] while confirmed_ids=[1,2]. Candidate count 2 is derived from sheet05 candidate pool.",
            "#39 sheet05 candidate ids are in confidence order (1=V2 box2, 2=V2 box1); box identity sets match, per-box v2_box_ids give the mapping.",
            "No independent re-annotation of all visible containers in the 17 images; GT85 is only accepted+missing under the reviewer's count, not a full golden inventory.",
            "A3 container scene-count GT is 243 (37 numeric images); object GT v2 covers 17 images and does not change GT243.",
        ],
        "reproduce": {
            "command": "python scripts/a3_object_gt_v2_r748.py",
            "outputs": ["reports/fusion/a3_object_gt_v2.json", "reports/fusion/a3_object_gt_v2.md"],
            "runtime": "local Python stdlib only; zero API; seconds",
        },
    }
    return report


def f4(x: float | None) -> str:
    return "—" if x is None else f"{x:.4f}"


def fpct(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}%"


def render_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    h = report["by_provenance"]["human_only_12"]
    k = report["by_provenance"]["kimi_only_5"]
    L: list[str] = []
    a = L.append
    a("# A3 对象级 GT v2（r748）：17 图 = 12 人工微信 + 5 Kimi AI 复核；53 唯一确认框 / 32 漏报 / GT85")
    a("")
    a(f"- 生成时间（UTC）：{report['generated_at']}；round：`{report['round']}`；schema：`{report['schema']}`。")
    a("- **零 API、零推理、零训练、零旧数据修改**：只读既有确认记录 / V2 提案框 / 已保存 tiles2x2 框 / CSV / 旧 GT v1；仅写本报告两个输出文件。")
    a("- **范围**：17 张已确认图 = 12 张人工微信确认（`#14,#19,#28,#42,#18,#34,#41,#45,#25,#37,#22,#36`，其中 #36 终局由 Kimi .96 更新）+ 5 张 Kimi AI 复核新增（`#32,#40,#01,#39,#17`）。7 条未采纳 notes 记录（#05/#06/#12/#26/#16/#24/#03）**排除**。")
    a("- **对象单位**：候选框的容器身份（是/不是/重复）+ 复核者报告的漏计无框容器数。**不是 bbox 紧致度/IoU/mAP 标注**；不改变 A3 容器计数 GT243。")
    a("- **重要边界**：Kimi 5 图是 **AI 复核，不是人工金标**；5 图非随机选自高召回 V2+切块并集候选（#17 为 V2-only）；V2/并集框被复核确认形成 **提案接受循环**；本报告只是 post-hoc dev 对象级计数，**非验收**。")
    a("")
    a("## 0. 关键数字（全部从确认 JSON + 已保存框实算）")
    a("")
    a(f"- **17 图提案候选框**：**{s['proposals']}** = human-only 40 + Kimi-only 18（#32 1、#40 2、#01 2、#39 7、#17 6）。")
    a(f"- **唯一接受（accepted unique）**：**{s['accepted_unique']}**；**拒绝 {s['rejected']}**；**重复 {s['duplicate']}**（#17 box6 = box1 同瓶）；unclear/unspecified 0。")
    a(f"- **漏报（missing_reported，无框）**：**{s['missing_reported']}** = human-only 13（#41 1、#37 4、#36 4、#22 4）+ Kimi-only 19（#32 1、#40 2、#01 6、#39 5、#17 5）。")
    a(f"- **对象 GT v2**：**{s['gt_total']}** = 唯一接受 {s['accepted_unique']} + missing {s['missing_reported']}（human-only 49 + Kimi-only 36）；未解释差 {s['unexplained_gap']}。旧 GT（bbox 确认前）83 → 85（Δ {s['delta_gt']:+d}）。")
    a(f"- **precision（剔除重复）**：**{s['accepted_unique']}/({s['accepted_unique']}+{s['rejected']}) = {s['precision_excl_duplicate_fraction']} = {s['precision_excl_duplicate_pct']:.2f}%**；**含重复口径**：{s['accepted_unique']}/{s['proposals']} = **{s['precision_incl_duplicate_pct']:.2f}%**（重复计非 TP）。")
    a(f"- **recall**：**{s['accepted_unique']}/{s['gt_total']} = {s['recall_pct']:.2f}%**（missing 32 个无框 → 计数级 FN；不是 bbox IoU）。")
    a(f"- **F1（计数级，剔除重复口径）**：**{s['f1_excl_duplicate']:.4f}**；含重复口径 {s['f1_incl_duplicate']:.4f}。")
    a("")
    a("### 0.1 分来源（human-only 12 vs Kimi-only 5）")
    a("")
    a("| 来源 | 图 | 提案 | 接受唯一 | 拒绝 | 重复 | missing | GT | P（剔重） | P（含重） | Recall | F1（剔重） |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, x in (("human_wechat（12 图）", h), ("kimi_ai_reviewed（5 图）", k), ("**合计 17 图**", s)):
        a(f"| {label} | {x['images']} | {x['proposals']} | {x['accepted_unique']} | {x['rejected']} | {x['duplicate']} | {x['missing_reported']} | {x['gt_total']} | {x['precision_excl_duplicate_pct']:.2f}% | {x['precision_incl_duplicate_pct']:.2f}% | {x['recall_pct']:.2f}% | {x['f1_excl_duplicate']:.4f} |")
    a("")
    a("- **human-only 12**：P = 36/40 = **90.00%**；R = 36/49 = **73.47%**；F1 = 0.8090。旧 GT47 → 49（#25 2→7 +5、#36 7→5 −2，first8 净 −1 → 合计 +2）。")
    a("- **Kimi-only 5**：候选 18 = 接受唯一 17 + 拒绝 0 + 重复 1；P（剔重）= 17/17 = **100.00%**，P（含重）= 17/18 = **94.44%**；R = 17/36 = **47.22%**；F1 = 0.6415。**这是 AI 复核在高召回候选池上的接受率，不是人工金标/独立检测器精度。**")
    a("- **#36 口径**：计入 human-only 12（人工来源），但终局 GT/missing 由 Kimi .96 更新（GT 7→5、missing 6→4）；`provenance=human_wechat`，`ai_update` 明确标记；旧人工「漏6/GT7」保留在 `historical_before_kimi`。")
    a("")
    a("## 1. 口径定义")
    a("")
    a("- **候选提案框**：展示给复核者的候选框。human 12 图与 #17 为 V2 proposals；sheet05 的 #32/#40/#01/#39 为 `V2 + tiled full + tiled tiles2x2` 合并（贪心跨类 NMS IoU0.5，复刻 `make_bbox_sheet05_r743.py`）；**#40 的 V2 提案数为 0**，其 2 个候选框来自已保存的 tiles2x2（sheet05 上编号 1/2）。")
    a("- **accepted unique**：复核确认的独立容器实例数（重复只计一次）。")
    a("- **rejected**：明确不是容器的候选框。**duplicate**：#17 box6 与 box1 为同一瓶（duplicate_groups [[1,6]]），计入提案但不计入 accepted/rejected。")
    a("- **missing_reported**：复核者报告的未框容器数量；只进入 GT 分母并计 FN，无框可匹配。")
    a("- **GT** = accepted unique + missing_reported：17 图 = 53 + 32 = 85；逐图 49/36。")
    a("- **precision（剔除重复，主口径）** = accepted / (accepted + rejected) = 53/57 = 92.98%；重复不进分母。")
    a("- **precision（含重复）** = accepted / 全部 proposals = 53/58 = 91.38%；重复作为非 TP 进分母。")
    a("- **recall** = accepted / GT = 53/85 = 62.35%；32 个 missing 无框 → 计数级 FN。")
    a("- **F1** = 2·accepted / (2·accepted + rejected + missing) = 106/(106+4+32) = 0.7465（剔重）；含重 = 106/(106+5+32) = 0.7413。")
    a("- **不是 bbox IoU/mAP**：未标框紧致度；确认的是提案框身份，坐标为已保存模型候选框坐标（合并候选保留 2 位小数）。")
    a("")
    a("## 2. 逐图汇总")
    a("")
    a("| contact | 来源 | 状态 | 旧GT | 新GT | 候选 | 接受 ids | 拒绝 ids | 重复 ids | missing | GT | P剔重 | R |")
    a("|---|---|---|---:|---:|---:|---|---|---|---:|---:|---:|---:|")
    for e in report["per_image"]:
        p = "human" if e["provenance"] == "human_wechat" else "Kimi-AI"
        st = e["confirmation_status"]
        if e["contact_index"] == "#36":
            st += " (Kimi .96 更新)"
        a(f"| {e['contact_index']} | {p} | {st} | {e['old_gt']} | {e['new_gt']} | {e['proposals']} | {','.join(map(str, e['confirmed_ids']))} | {','.join(map(str, e['rejected_ids'])) or '—'} | {','.join(map(str, e['duplicate_box_ids'])) or '—'} | {e['missing_reported']} | {e['new_gt']} | {e['precision_excl_duplicate_pct']:.2f}% | {e['recall_pct']:.2f}% |")
    a("")
    a("## 3. 已知确认框清单（53 个 accepted unique；ids / xyxy / class / sources / provenance）")
    a("")
    a("坐标为原图像素 `[x1,y1,x2,y2]`；`v2_box_ids` 为对应 V2 原始 box_id（#39 的 sheet 候选号与 V2 号不同，见 §4；#40 无 V2 框）。完整字段见 JSON `per_image[].confirmed_boxes`。")
    a("")
    a("| contact | sheet box | v2 box | class | conf | sources | xyxy | provenance |")
    a("|---|---:|---|---|---:|---|---|---|")
    for e in report["per_image"]:
        for b in e["confirmed_boxes"]:
            v2ids = ",".join(map(str, b["v2_box_ids"])) or "—"
            a(f"| {e['contact_index']} | {b['box_id']} | {v2ids} | {b['cls']} | {b['conf']:.4f} | {', '.join(b['sources'])} | {b['xyxy']} | {b['provenance']} |")
    a("")
    a("### 3.1 被拒绝的 4 个候选框")
    a("")
    a("| contact | box | class | sources | xyxy | 原因 |")
    a("|---|---:|---|---|---|---|")
    for e in report["per_image"]:
        for b in e["rejected_boxes"]:
            a(f"| {e['contact_index']} | {b['box_id']} | {b['cls']} | {', '.join(b['sources'])} | {b['xyxy']} | {b.get('rejection_note', '')} |")
    a("")
    a("### 3.2 重复框 1 个")
    a("")
    for e in report["per_image"]:
        for b in e["duplicate_boxes"]:
            a(f"- {e['contact_index']} box {b['box_id']}（{b['cls']}，{b['sources']}，xyxy {b['xyxy']}）：与 box {b['duplicate_of']} 为同一物理容器；{b['duplicate_reason']} → 不计入 accepted unique / rejected，仅计入 proposals。")
    a("")
    a("## 4. 关键变更与特殊说明")
    a("")
    a("- **v1 → v2**：v1 仅 12 张人工图（40 框→36 确认/4 拒绝，missing 15，#36=7，GT51）；v2 保留 12 图并加入 5 张 Kimi 图（36 GT）；#36 终局 7→5、missing 6→4 → 12 图 GT 49；合计 GT **85**。v1 的 GT51/GT245 对象数字已作废。")
    a("- **#36**：人工原确认 box1、漏6 → GT7；Kimi K3.1 Pro 置信 **0.96** 复核见 5 只大塑料壶 → GT 7→5、missing 6→4；CSV 5；1+4=5。旧人工记录保留在 `historical_before_kimi`。")
    a("- **#25**：1-7 框全确认、漏0 → GT 7（旧 GT2）；CSV 7；全部 7 个 V2 框被接受（P=100%）。")
    a("- **#40**：V2 提案 0；确认记录 `proposal_ids=[]` 而 `confirmed_ids=[1,2]`（补建时只写确认）；sheet05 展示的 2 个 tiles2x2 框（`[392.2,164.5,439.2,258.8]`、`[433.4,164.5,493.6,251.7]`，conf 0.5975/0.3652）均被 Kimi med 确认；missing 2 → GT4。候选数 2 取自 sheet05 候选池/已保存 tiled probe。")
    a("- **#39**：sheet05 合并候选 1..7 全确认；候选号按合并池 conf 顺序：候选 1 = V2 box2（`[186.2,190.6,226.2,290.7]`），候选 2 = V2 box1（`[126.6,242.3,155.9,297.6]`）；候选 3-7 = V2 box3-7。接受集合与 V2 等价，`v2_box_ids` 记录映射。")
    a("- **#17**：6 个 V2 候选；box1-5 接受、box6 为 box1 同瓶上半部重复（duplicate）；missing 5 → GT10；P 剔重 5/5=100%，含重 5/6=83.33%。")
    a("- **not adopted 7 条**：#05/#06/#12/#26/#16/#24/#03 仅作 notes 记录，不进入 GT v2；A3 容器计数不变（GT243）。原因与 AI 置信见 JSON `excluded_not_adopted`。")
    a("")
    a("## 5. 一致性校验")
    a("")
    for c in report["consistency_checks"]:
        a(f"- {c}")
    a("")
    a("## 6. 局限（必须与数字同读）")
    a("")
    for lim in report["limitations"]:
        a(f"- {lim}")
    a("")
    a("## 7. 输入与复现")
    a("")
    a("| 文件 | sha256（前 16） | 用途 |")
    a("|---|---|---|")
    for x in report["inputs"]:
        a(f"| `{x['file']}` | `{x['sha256'][:16]}` | {x['use']} |")
    a("")
    a(f"- 复现：`{report['reproduce']['command']}`（本机 Python 标准库；零 API；秒级）。")
    a(f"- 输出：`reports/fusion/a3_object_gt_v2.json`、`reports/fusion/a3_object_gt_v2.md`；保护标志：{json.dumps(report['protection'], ensure_ascii=False)}")
    a("")
    return "\n".join(L)


def main() -> None:
    report = build_gt()
    md = render_markdown(report)
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(md, encoding="utf-8")
    s = report["summary"]
    print(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)")
    print(f"wrote {OUT_MD} ({OUT_MD.stat().st_size} bytes)")
    print(f"17 images: proposals={s['proposals']} accepted={s['accepted_unique']} rejected={s['rejected']} duplicate={s['duplicate']} missing={s['missing_reported']} GT={s['gt_total']}")
    print(f"precision_excl_dup={s['precision_excl_duplicate_pct']}% precision_incl_dup={s['precision_incl_duplicate_pct']}% recall={s['recall_pct']}% f1={s['f1_excl_duplicate']}")
    for k, v in report["by_provenance"].items():
        print(k, "proposals", v["proposals"], "accepted", v["accepted_unique"], "rejected", v["rejected"], "dup", v["duplicate"], "missing", v["missing_reported"], "GT", v["gt_total"], "P_excl", v["precision_excl_duplicate_pct"], "P_incl", v["precision_incl_duplicate_pct"], "R", v["recall_pct"], "F1", v["f1_excl_duplicate"])


if __name__ == "__main__":
    main()

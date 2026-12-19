#!/usr/bin/env python3
"""Round-2 supervised fine-tune pilot2: higher-recall tiled teacher pseudo boxes + human boxes.

Scope / safety:
- Same human-confirmed held-out val as round 1: #25, #22, #45, #14 = 20 confirmed boxes / 4 images.
  Pseudo labels are NEVER written to val. Only explicitly human-confirmed boxes are val GT.
- Train = 7 human-confirmed images (16 confirmed boxes; #36 only confirmed box_id 1; missing
  unboxed not labelled) with the human boxes OVERRIDING teacher boxes
  + 11 unconfirmed numeric-GT images with pseudo boxes from the COCO-s tiled teacher union
    (`a3_coco_s_tiled_probe.json`: full + tiles2x2 per_image boxes, conf>=0.25, class-agnostic
     NMS IoU 0.5, already in original image pixel coordinates)
  + 11 numeric-GT=0 images whose teacher union is empty, used as background negatives (empty labels).
- #37 (0 confirmed + rejected proposal) excluded. Unconfirmed numeric images with positive GT but
  zero teacher boxes (`#10`, `#32`, `#43`) are NOT turned into empty-label background. Unknown-GT
  images have no per_image_boxes in the tiled probe and are not fabricated.
- Two requested configs from D:\\XHHinfo\\tmp\\coco_yolo11s.pt, single class `container`, CPU,
  imgsz 640, batch 8, seed 0, deterministic, workers 0, amp False, epochs 30:
    A: requested lr0 = 0.001
    B: requested lr0 = 0.01
  CAVEAT (observed in the actual run, recorded honestly in the report): Ultralytics
  optimizer='auto' (the default, also used in round 1) explicitly IGNORES lr0 and chose
  AdamW lr=0.002 for both A and B (nc=1 -> lr_fit=round(0.002*5/(4+1),6)=0.002). Their
  self-reported per-epoch curves and independent val metrics are identical; A and B are
  duplicate runs of ONE effective configuration, NOT an lr0 sweep. The report exposes this
  via `optimizer_auto_override`; --evaluate re-derives the actual optimizer/lr from the
  trainer logs and results.csv lr/pg0 columns. A follow-up must pin optimizer explicitly.
  Weights/dataset live in D:\\XHHinfo\\tmp\\container_supervised_r744 (outside repo).
- Evaluation: object-level greedy matching IoU>=0.5 on the 20 human val boxes; P/R/F1 at
  conf>=0.25; mAP50 = 101-point interpolated AP50 over post-NMS detections at conf>=0.01;
  threshold sweep; per-image FP/duplicate-FP counts. COCO-s / YOLO11n baselines are recomputed
  with the same protocol and checked against round-1 reference numbers.
- Pilot only: NOT acceptance / NOT blind / NOT a default change; small, selected, non-independent
  val; single seed. No git commit.

Usage:
    .venv\\Scripts\\python.exe scripts/container_supervised_pilot2.py --prepare
    .venv\\Scripts\\python.exe scripts/container_supervised_pilot2.py --train A
    .venv\\Scripts\\python.exe scripts/container_supervised_pilot2.py --train B
    .venv\\Scripts\\python.exe scripts/container_supervised_pilot2.py --evaluate
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "12")
os.environ.setdefault("MKL_NUM_THREADS", "12")

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
TMP = Path(r"D:\XHHinfo\tmp\container_supervised_r744")
OUT_JSON = FUSION / "container_supervised_pilot2.json"
OUT_MD = FUSION / "container_supervised_pilot2.md"
CONFIRMATIONS = FUSION / "a3_bbox_human_confirmations.json"
PROPOSALS_V2 = FUSION / "a3_bbox_proposals_v2.json"
TILED = FUSION / "a3_coco_s_tiled_probe.json"
CSV = FUSION / "a3_labeling_filled.csv"
IMG_DIR = ROOT / "data" / "real_ehs_curated"
COCO_S = Path(r"D:\XHHinfo\tmp\coco_yolo11s.pt")
COCO_N = ROOT / "models" / "yolo11n.pt"
DATASET = TMP / "dataset_tiled_pseudo"
STATE = TMP / "state.json"

VAL_IDS = ["#25", "#22", "#45", "#14"]
EXCLUDED_ID = "#37"
SEED = 0
EPOCHS = 30
IMGSZ = 640
BATCH = 8
CONF_FLOOR = 0.01
CONF_OP = 0.25
IOU_MATCH = 0.5
IOU_NMS = 0.5
COCO_PROXY = {"bottle", "cup", "wine glass"}
THRESHOLDS = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.60, 0.70]
TZ = timezone(timedelta(hours=8))

CONFIGS = {
    "A": {
        "name": "student2_A_tiled_human_lr1e-3_e30",
        "label": "A: tiled-pseudo+human (requested lr0=0.001; optimizer=auto -> AdamW lr=0.002)",
        "lr0": 0.001,
        "epochs": EPOCHS,
        "imgsz": IMGSZ,
        "batch": BATCH,
        "seed": SEED,
        "deterministic": True,
        "device": "cpu",
        "workers": 0,
        "amp": False,
        "cache": False,
        "patience": 100,
        "plots": False,
        "torch_num_threads": 12,
    },
    "B": {
        "name": "student2_B_tiled_human_lr1e-2_e30",
        "label": "B: tiled-pseudo+human (requested lr0=0.01; optimizer=auto -> AdamW lr=0.002; duplicate of A)",
        "lr0": 0.01,
        "epochs": EPOCHS,
        "imgsz": IMGSZ,
        "batch": BATCH,
        "seed": SEED,
        "deterministic": True,
        "device": "cpu",
        "workers": 0,
        "amp": False,
        "cache": False,
        "patience": 100,
        "plots": False,
        "torch_num_threads": 12,
    },
}

# Reference numbers from reports/fusion/container_supervised_pilot.md (round 1, same protocol).
PRIOR_REFERENCE = {
    "coco_s": {"tp": 12, "fp": 1, "fn": 8, "precision": 0.9231, "recall": 0.6, "f1": 0.7273, "mAP50": 0.8942},
    "yolo11n": {"tp": 13, "fp": 0, "fn": 7, "precision": 1.0, "recall": 0.65, "f1": 0.7879, "mAP50": 0.8186},
    "student_human_only_best": {"mAP50": 0.0499, "precision": 0.0276, "recall": 0.7, "f1": 0.0531, "fp": 493},
    "student_human_pseudo_best": {"mAP50": 0.5441, "precision": 0.4286, "recall": 0.45, "f1": 0.439, "fp": 12, "tp": 9, "fn": 11},
    "baseline_max_mAP50": 0.8942,
    "prior_student_best_mAP50": 0.5441,
    "val": {"images": 4, "gt_boxes": 20, "gt_confirmed_boxes_gt": 20, "missing_unboxed_reported": 4},
}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r4(x):
    return None if x is None else round(float(x), 4)


def iou_xyxy(a, b) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def nms_class_agnostic(boxes, thr: float = IOU_NMS):
    """Greedy class-agnostic NMS on dicts with xyxy/conf; deterministic tie-break."""
    kept = []
    for b in sorted(boxes, key=lambda d: (-float(d["conf"]), d["xyxy"])):
        if all(iou_xyxy(b["xyxy"], c["xyxy"]) < thr for c in kept):
            kept.append(b)
    return kept


def input_fingerprint(path: Path):
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": sha256_file(path)}


# --------------------------------------------------------------------------- #
# 1. human GT (same as round 1) + tiled teacher union
# --------------------------------------------------------------------------- #
def build_human_rows():
    from PIL import Image

    conf = json.loads(CONFIRMATIONS.read_text(encoding="utf-8"))
    v2 = json.loads(PROPOSALS_V2.read_text(encoding="utf-8"))
    by = {x["contact_index"]: x for x in v2["per_image"]}
    rows = []
    for cid in sorted(conf["records"], key=lambda s: int(s.lstrip("#"))):
        rec = conf["records"][cid]
        assert cid in by, f"V2 proposals missing {cid}"
        src = by[cid]
        image = rec["image"]
        assert src["image"] == image, f"image mismatch {cid}: {src['image']} vs {image}"
        img_path = IMG_DIR / image
        assert img_path.is_file(), f"missing image {img_path}"
        with Image.open(img_path) as im:
            w, h = im.size
        assert (w, h) == (int(src["width"]), int(src["height"])), f"dim mismatch {cid}"
        pmap = {int(q["box_id"]): q for q in (src.get("proposals") or [])}
        confirmed = [int(i) for i in (rec.get("confirmed_ids") or [])]
        assert set(confirmed) <= set(pmap), f"confirmed id not in V2 proposals for {cid}"
        boxes = []
        for bid in confirmed:
            q = pmap[bid]
            x1, y1, x2, y2 = [float(v) for v in q["xyxy"]]
            x1c = min(max(x1, 0.0), float(w))
            y1c = min(max(y1, 0.0), float(h))
            x2c = min(max(x2, 0.0), float(w))
            y2c = min(max(y2, 0.0), float(h))
            assert x2c > x1c and y2c > y1c, f"degenerate box {cid} box{bid}: {q['xyxy']}"
            boxes.append({
                "box_id": bid,
                "xyxy": [round(x1c, 2), round(y1c, 2), round(x2c, 2), round(y2c, 2)],
                "prop_conf": float(q.get("conf", 0.0)),
                "prop_cls": q.get("cls"),
                "prop_sources": q.get("sources", []),
                "gt_source": "human_confirmed",
            })
        missing = rec.get("missing_reported")
        if cid in VAL_IDS:
            split = "val"
        elif len(boxes) > 0:
            split = "train_human"
        else:
            split = "excluded"
        rows.append({
            "contact_index": cid,
            "image": image,
            "path": str(img_path),
            "width": w,
            "height": h,
            "split": split,
            "confirmed_boxes": len(boxes),
            "confirmed_ids": confirmed,
            "rejected_ids": [int(i) for i in (rec.get("rejected_ids") or [])],
            "missing_unboxed_reported": missing,
            "status": rec.get("status"),
            "boxes": boxes,
        })
    all_rows = rows
    val_rows = [r for r in rows if r["split"] == "val"]
    train_rows = [r for r in rows if r["split"] == "train_human"]
    excluded_rows = [r for r in rows if r["split"] == "excluded"]
    assert set(r["contact_index"] for r in val_rows) == set(VAL_IDS)
    assert sum(r["confirmed_boxes"] for r in all_rows) == 36, "expected 36 confirmed boxes across 12 images"
    assert sum(r["confirmed_boxes"] for r in val_rows) == 20, "expected 20 confirmed val boxes"
    assert sum(r["confirmed_boxes"] for r in train_rows) == 16, "expected 16 confirmed train boxes"
    assert len(val_rows) == 4 and len(train_rows) == 7 and len(excluded_rows) == 1
    assert excluded_rows[0]["contact_index"] == EXCLUDED_ID
    assert set(r["contact_index"] for r in val_rows).isdisjoint(r["contact_index"] for r in train_rows)
    # #36 only confirmed box1; #37 has no confirmed boxes.
    r36 = next(r for r in all_rows if r["contact_index"] == "#36")
    assert r36["confirmed_ids"] == [1] and r36["confirmed_boxes"] == 1
    return all_rows, val_rows, train_rows, excluded_rows


def load_teacher_union():
    """Union of full + tiles2x2 COCO-s teacher boxes (conf>=0.25, class-agnostic NMS 0.5)."""
    t = json.loads(TILED.read_text(encoding="utf-8"))
    s = t["summary"]
    tk = s["configs"]
    full = tk["full"]["per_image_boxes"]
    tiles = tk["tiles2x2"]["per_image_boxes"]
    assert set(full) == set(tiles), "full / tiles2x2 image key mismatch"
    tiling = s.get("tiling_config", {})
    union = {}
    raw_counts = {}
    for image in sorted(full):
        raw = []
        for tag, src in (("full", full[image]), ("tiles2x2", tiles[image])):
            for b in src:
                cf = float(b["conf"])
                if cf < CONF_OP - 1e-9:
                    continue
                raw.append({
                    "xyxy": [round(float(v), 2) for v in b["xyxy"]],
                    "conf": round(cf, 5),
                    "cls": str(b.get("cls", "")),
                    "teacher_source": tag,
                })
        kept = nms_class_agnostic(raw, IOU_NMS)
        union[image] = kept
        raw_counts[image] = {"full": len(full[image]), "tiles2x2": len(tiles[image]), "raw": len(raw), "union": len(kept)}
    expected = int(tk["unions"]["full+tiles2x2"]["metrics"]["pred"])
    total = sum(len(v) for v in union.values())
    assert total == expected, f"union total {total} != probe unions pred {expected}"
    return union, raw_counts, {
        "tiling_config": tiling,
        "probe_note": s.get("note"),
        "probe_union_full_tiles2x2_metrics": tk["unions"]["full+tiles2x2"]["metrics"],
        "full_total": sum(len(v) for v in full.values()),
        "tiles2x2_total": sum(len(v) for v in tiles.values()),
        "union_total": total,
        "recomputed_union_total_check": total == expected,
    }


def build_dataset_plan():
    """Build train/val items + full per-image accounting from confirmations, CSV and teacher union."""
    from PIL import Image

    all_human, val_rows, human_train_rows, excluded_rows = build_human_rows()
    union, raw_counts, teacher_meta = load_teacher_union()

    # Current CSV: only numeric container_count_gt rows define the numeric container images.
    csv_rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig", newline="")))
    assert len(csv_rows) == 45
    numeric_rows = []
    unknown_rows = []
    for r in csv_rows:
        gt_raw = (r.get("container_count_gt") or "").strip()
        try:
            gt = int(gt_raw)
        except Exception:
            unknown_rows.append(r)
            continue
        numeric_rows.append({**r, "container_count_gt_int": gt})
    assert len(numeric_rows) == 37 and len(unknown_rows) == 8, (len(numeric_rows), len(unknown_rows))

    by_image = {r["image_id"] + ".jpeg": r for r in numeric_rows}
    assert set(by_image) == set(union), "numeric CSV images != tiled probe per_image keys"

    human_by_cid = {r["contact_index"]: r for r in all_human}
    val_ids = set(VAL_IDS)
    human_train_ids = set(r["contact_index"] for r in human_train_rows)

    train_items = []
    val_items = []
    excluded = []
    account = []
    source_counts = {}

    def add_item(it):
        train_items.append(it)
        source_counts[it["label_source"]] = source_counts.get(it["label_source"], 0) + 1
        account.append({
            "contact_index": it["contact_index"],
            "image": it["image"],
            "split": "train",
            "label_source": it["label_source"],
            "teacher_full_boxes": raw_counts[it["image"]]["full"],
            "teacher_tiles2x2_boxes": raw_counts[it["image"]]["tiles2x2"],
            "teacher_union_boxes": raw_counts[it["image"]]["union"],
            "used_boxes": len(it["boxes"]),
            "csv_container_count_gt": it.get("csv_container_count_gt"),
            "notes": it.get("notes", ""),
        })

    # (a) held-out val: human confirmed boxes only; NEVER pseudo.
    for r in sorted(val_rows, key=lambda s: int(s["contact_index"].lstrip("#"))):
        it = {
            "contact_index": r["contact_index"], "image": r["image"], "path": r["path"],
            "width": r["width"], "height": r["height"], "split": "val",
            "label_source": "human_confirmed_val", "pseudo": False,
            "boxes": [dict(b, gt_source="human_confirmed_val") for b in r["boxes"]],
            "csv_container_count_gt": by_image[r["image"]]["container_count_gt_int"],
            "notes": "val GT = human-confirmed boxes only; pseudo teacher never enters val",
        }
        val_items.append(it)
        account.append({
            "contact_index": it["contact_index"], "image": it["image"], "split": "val",
            "label_source": "human_confirmed_val", "teacher_full_boxes": raw_counts[it["image"]]["full"],
            "teacher_tiles2x2_boxes": raw_counts[it["image"]]["tiles2x2"], "teacher_union_boxes": raw_counts[it["image"]]["union"],
            "used_boxes": len(it["boxes"]), "csv_container_count_gt": it["csv_container_count_gt"],
            "notes": it["notes"],
        })

    # (b) human-confirmed train images: human confirmed boxes override/cancel teacher pseudo.
    for r in sorted(human_train_rows, key=lambda s: int(s["contact_index"].lstrip("#"))):
        it = {
            "contact_index": r["contact_index"], "image": r["image"], "path": r["path"],
            "width": r["width"], "height": r["height"], "split": "train",
            "label_source": "human_confirmed", "pseudo": False,
            "boxes": [dict(b, gt_source="human_confirmed") for b in r["boxes"]],
            "csv_container_count_gt": by_image[r["image"]]["container_count_gt_int"],
            "notes": "human-confirmed train image: teacher pseudo boxes fully replaced by confirmed boxes"
                     + ("; #36 only confirmed box_id 1 (missing6 unboxed not labelled)" if r["contact_index"] == "#36" else ""),
        }
        add_item(it)

    # (c) remaining numeric images.
    dropped_positive_no_teacher = []
    for r in sorted(numeric_rows, key=lambda x: int(x["contact_index"].lstrip("#"))):
        cid = r["contact_index"]
        image = r["image_id"] + ".jpeg"
        gt = r["container_count_gt_int"]
        if cid in val_ids or cid in human_train_ids or cid == EXCLUDED_ID:
            continue
        u = union[image]
        w, h = int(r["width"]), int(r["height"])
        with Image.open(IMG_DIR / image) as im:
            ww, hh = im.size
        ties = ""
        if (ww, hh) != (w, h):
            ties = f"; CSV dims {w}x{h} != actual {ww}x{hh}; actual used"
            w, h = ww, hh
        if gt == 0 and len(u) == 0:
            add_item({
                "contact_index": cid, "image": image, "path": str(IMG_DIR / image),
                "width": w, "height": h, "split": "train",
                "label_source": "confirmed_background_gt0_teacher0", "pseudo": False,
                "boxes": [], "csv_container_count_gt": 0,
                "notes": "numeric container_count_gt=0 and tiled teacher union empty -> empty-label background negative" + ties,
            })
        elif gt > 0 and len(u) > 0:
            boxes = []
            for b in u:
                x1, y1, x2, y2 = b["xyxy"]
                x1c = min(max(float(x1), 0.0), float(w)); y1c = min(max(float(y1), 0.0), float(h))
                x2c = min(max(float(x2), 0.0), float(w)); y2c = min(max(float(y2), 0.0), float(h))
                if x2c <= x1c or y2c <= y1c:
                    continue
                boxes.append({
                    "xyxy": [round(x1c, 2), round(y1c, 2), round(x2c, 2), round(y2c, 2)],
                    "conf": b["conf"], "cls": b["cls"], "teacher_source": b["teacher_source"],
                    "gt_source": "tiled_teacher_pseudo",
                })
            assert boxes, f"all pseudo boxes degenerate for {cid}"
            add_item({
                "contact_index": cid, "image": image, "path": str(IMG_DIR / image),
                "width": w, "height": h, "split": "train",
                "label_source": "tiled_teacher_pseudo", "pseudo": True,
                "boxes": boxes, "csv_container_count_gt": gt,
                "notes": "unconfirmed numeric-GT>0 image: full+tiles2x2 COCO-s union pseudo boxes (conf>=0.25, NMS0.5); NOT human GT" + ties,
            })
        elif gt > 0 and len(u) == 0:
            dropped_positive_no_teacher.append({
                "contact_index": cid, "image": image, "csv_container_count_gt": gt,
                "teacher_union_boxes": 0, "reason": "human numeric count>0 but tiled teacher union has 0 boxes; not used as empty-label background (would be false negative)",
            })
        else:
            # gt == 0 but teacher has boxes: not expected with this probe; exclude to avoid labeling known negatives.
            dropped_positive_no_teacher.append({
                "contact_index": cid, "image": image, "csv_container_count_gt": gt,
                "teacher_union_boxes": len(u), "reason": "numeric count 0 but teacher has boxes; excluded to avoid pseudo false positives on confirmed background",
            })

    for r in excluded_rows:
        excluded.append({"contact_index": r["contact_index"], "image": r["image"], "reason": "0 confirmed boxes; 4 missing reported; proposal rejected; never used in train or val"})

    # unknown-GT images: no tiled probe per_image keys (probe covers exactly the 37 numeric images).
    unknown_info = []
    for r in unknown_rows:
        image = r["image_id"] + ".jpeg"
        unknown_info.append({
            "contact_index": r["contact_index"], "image": image,
            "container_count_gt_raw": r.get("container_count_gt"), "annotation_status": r.get("annotation_status"),
            "in_tiled_probe_per_image": image in union,
            "used_in_train": any(x["contact_index"] == r["contact_index"] for x in train_items),
            "reason": "unknown GT; no per_image_boxes in a3_coco_s_tiled_probe.json -> no pseudo boxes available; not fabricated",
        })

    pseudo_items = [it for it in train_items if it["label_source"] == "tiled_teacher_pseudo"]
    human_items = [it for it in train_items if it["label_source"] == "human_confirmed"]
    bg_items = [it for it in train_items if it["label_source"] == "confirmed_background_gt0_teacher0"]
    assert len(pseudo_items) == 11, len(pseudo_items)
    assert len(human_items) == 7, len(human_items)
    assert len(bg_items) == 11, len(bg_items)
    assert sum(len(it["boxes"]) for it in pseudo_items) == 153, sum(len(it["boxes"]) for it in pseudo_items)
    assert sum(len(it["boxes"]) for it in human_items) == 16
    assert sum(len(it["boxes"]) for it in train_items) == 169
    assert sum(len(it["boxes"]) for it in val_items) == 20
    assert all(it["label_source"] != "tiled_teacher_pseudo" for it in val_items)
    # explicit cap on pseudo boxes
    pseudo_cap = {"min": 300, "max": 600, "note": "task suggestion 'maybe 300-600 boxes' is an upper-range guidance; only 153 union pseudo boxes exist across unconfirmed positive numeric images with teacher detections; not padded/duplicated"}
    assert len(pseudo_items) > 0 and sum(len(it["boxes"]) for it in pseudo_items) <= 600

    sources = {
        "val_human_confirmed": {"images": len(val_items), "boxes": sum(len(it["boxes"]) for it in val_items), "label_source": "human_confirmed_val", "in_val_gt": True},
        "train_human_confirmed": {"images": len(human_items), "boxes": sum(len(it["boxes"]) for it in human_items), "label_source": "human_confirmed", "in_val_gt": False,
                                  "note": "teacher pseudo boxes replaced by human-confirmed boxes on these 7 images; #36 only box_id 1"},
        "train_tiled_teacher_pseudo": {"images": len(pseudo_items), "boxes": sum(len(it["boxes"]) for it in pseudo_items), "label_source": "tiled_teacher_pseudo", "in_val_gt": False,
                                       "pseudo_box_count": sum(len(it["boxes"]) for it in pseudo_items),
                                       "pseudo_images": [it["contact_index"] for it in pseudo_items],
                                       "note": "COCO-s full+tiles2x2 union, conf>=0.25, class-agnostic NMS IoU 0.5; PSEUDO only, never human GT, never val"},
        "train_confirmed_background_gt0_teacher0": {"images": len(bg_items), "boxes": 0, "label_source": "confirmed_background_gt0_teacher0", "in_val_gt": False,
                                                    "background_images": [it["contact_index"] for it in bg_items],
                                                    "note": "current CSV container_count_gt=0 (confirmed zero) numeric images; tiled teacher union also has 0 boxes -> empty-label background negatives"},
        "excluded": {"images": len(excluded), "items": excluded},
        "dropped_positive_numeric_without_teacher_boxes": dropped_positive_no_teacher,
        "unknown_gt_images": unknown_info,
    }

    return {
        "val_items": val_items,
        "train_items": train_items,
        "account": account,
        "sources": sources,
        "source_counts": source_counts,
        "teacher_meta": teacher_meta,
        "pseudo_cap": pseudo_cap,
        "csv": {"path": str(CSV), "rows": len(csv_rows), "numeric_rows": len(numeric_rows), "unknown_rows": len(unknown_rows),
                "numeric_with_gt0": sum(1 for r in numeric_rows if r["container_count_gt_int"] == 0),
                "numeric_with_gt_positive": sum(1 for r in numeric_rows if r["container_count_gt_int"] > 0)},
        "val_missing_unboxed_reported": sum((r["missing_unboxed_reported"] or 0) for r in val_rows),
    }


# --------------------------------------------------------------------------- #
# 2. YOLO dataset writing
# --------------------------------------------------------------------------- #
def label_line(box, w, h):
    x1, y1, x2, y2 = box["xyxy"]
    x1 = min(max(float(x1), 0.0), float(w)); x2 = min(max(float(x2), 0.0), float(w))
    y1 = min(max(float(y1), 0.0), float(h)); y2 = min(max(float(y2), 0.0), float(h))
    if x2 <= x1 or y2 <= y1:
        return None
    cx = ((x1 + x2) / 2.0) / w; cy = ((y1 + y2) / 2.0) / h
    bw = (x2 - x1) / w; bh = (y2 - y1) / h
    bw = min(max(bw, 0.0), 1.0); bh = min(max(bh, 0.0), 1.0)
    cx = min(max(cx, 0.0), 1.0); cy = min(max(cy, 0.0), 1.0)
    return f"0 {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}"


def write_yolo_dataset(ds_dir: Path, train_items, val_items):
    if ds_dir.exists():
        shutil.rmtree(ds_dir)
    for sub in ("images/train", "images/val", "labels/train", "labels/val"):
        (ds_dir / sub).mkdir(parents=True, exist_ok=True)

    def write_split(items, split):
        n_img = 0
        n_boxes = 0
        per = []
        for it in items:
            src = IMG_DIR / it["image"]
            assert src.is_file(), f"missing source {src}"
            shutil.copy2(src, ds_dir / "images" / split / it["image"])
            lines = []
            for b in it["boxes"]:
                line = label_line(b, it["width"], it["height"])
                if line is not None:
                    lines.append(line)
            lab = ds_dir / "labels" / split / (Path(it["image"]).stem + ".txt")
            lab.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
            back = [ln for ln in lab.read_text(encoding="utf-8").splitlines() if ln.strip()]
            assert len(back) == len(lines) == len(it["boxes"]), f"label roundtrip mismatch {it['contact_index']}: {len(back)} vs {len(lines)} vs {len(it['boxes'])}"
            for ln in back:
                parts = ln.split()
                assert len(parts) == 5 and parts[0] == "0"
                vals = [float(v) for v in parts[1:]]
                assert all(0.0 <= v <= 1.0 for v in vals) and vals[2] > 0 and vals[3] > 0
            n_img += 1
            n_boxes += len(lines)
            per.append({"contact_index": it["contact_index"], "image": it["image"], "split": split,
                        "label_source": it.get("label_source"), "boxes": len(lines), "pseudo": bool(it.get("pseudo", False))})
        actual_imgs = len(list((ds_dir / "images" / split).glob("*")))
        actual_labels = len(list((ds_dir / "labels" / split).glob("*.txt")))
        assert actual_imgs == n_img and actual_labels == n_img, f"{split}: images {actual_imgs}/{n_img} labels {actual_labels}/{n_img}"
        return n_img, n_boxes, per

    tr_img, tr_box, tr_per = write_split(train_items, "train")
    va_img, va_box, va_per = write_split(val_items, "val")
    yaml_path = ds_dir / "data.yaml"
    yaml_text = (
        f"path: {ds_dir.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "names:\n"
        "  0: container\n"
    )
    yaml_path.write_text(yaml_text, encoding="utf-8")
    return {
        "dir": str(ds_dir), "yaml": str(yaml_path),
        "format": "YOLO detection: class 0=container; normalized cx cy w h; images/train|val + labels/train|val",
        "train_images": tr_img, "train_boxes": tr_box, "val_images": va_img, "val_boxes": va_box,
        "label_roundtrip_ok": True, "train_items": tr_per, "val_items": va_per,
    }


# --------------------------------------------------------------------------- #
# 3. prediction + object-level metrics (same protocol as round 1)
# --------------------------------------------------------------------------- #
def predict_images(model, items, conf_floor=CONF_FLOOR, imgsz=IMGSZ, proxy_classes=None, max_det=300):
    """Run one YOLO model on items; keep class-proxy boxes (if any); class-agnostic NMS 0.5."""
    t0 = time.perf_counter()
    out = {}
    class_counter = {}
    for it in items:
        res = model.predict(str(it["path"]), conf=conf_floor, imgsz=imgsz, device="cpu", verbose=False,
                            max_det=max_det)[0]
        raw = []
        if res.boxes is not None and len(res.boxes):
            names = res.names
            for c, cf, xy in zip(res.boxes.cls.tolist(), res.boxes.conf.tolist(), res.boxes.xyxy.tolist()):
                nm = str(names[int(c)])
                if proxy_classes is not None and nm not in proxy_classes:
                    continue
                class_counter[nm] = class_counter.get(nm, 0) + 1
                raw.append({"xyxy": [round(float(v), 2) for v in xy], "conf": round(float(cf), 5), "cls": nm})
        raw.sort(key=lambda b: -b["conf"])
        kept = nms_class_agnostic(raw, IOU_NMS)
        out[it["contact_index"]] = {
            "image": it["image"], "raw_count": len(raw), "post_nms_count": len(kept), "boxes": kept,
        }
    elapsed = round(time.perf_counter() - t0, 2)
    return out, {"predict_seconds": elapsed, "conf_floor": conf_floor, "imgsz": imgsz, "max_det": max_det,
                 "nms_iou": IOU_NMS, "nms": "class-agnostic greedy; conf desc", "class_counts_raw": class_counter}


def filter_preds(pred_by_cid, thr):
    return {cid: {"boxes": [b for b in rec["boxes"] if float(b["conf"]) >= thr]}
            for cid, rec in pred_by_cid.items()}


def ap_from_flags(flat, n_gt):
    """single-class AP at IoU 0.5: 101-point interpolation (primary) + all-point."""
    if n_gt == 0:
        return None, None
    arr = sorted(flat, key=lambda d: (-float(d["conf"]), d.get("image", ""), d.get("xyxy", [])))
    tp = fp = 0
    rec, prec = [], []
    for d in arr:
        if d["tp"]:
            tp += 1
        else:
            fp += 1
        rec.append(tp / n_gt)
        prec.append(tp / (tp + fp))
    ap101 = 0.0
    for i in range(101):
        t = i / 100.0
        p = 0.0
        for rr, pp in zip(rec, prec):
            if rr >= t and pp > p:
                p = pp
        ap101 += p
    ap101 /= 101.0
    env = prec[:]
    for i in range(len(env) - 2, -1, -1):
        if env[i + 1] > env[i]:
            env[i] = env[i + 1]
    ap_all = 0.0
    prev = 0.0
    for rr, pp in zip(rec, env):
        ap_all += (rr - prev) * pp
        prev = rr
    return round(ap101, 4), round(ap_all, 4)


def evaluate(gt_rows, pred_by_cid, iou_thr=IOU_MATCH):
    per = []
    flat = []
    tp = fp = fn = dup = 0
    gt_total = 0
    for row in gt_rows:
        cid = row["contact_index"]
        gts = row["boxes"]
        preds = sorted(pred_by_cid.get(cid, {}).get("boxes", []), key=lambda b: (-float(b["conf"]), b["xyxy"]))
        used = set()
        matches = []
        fps = []
        for p in preds:
            best = None
            best_iou = 0.0
            max_iou = 0.0
            for gi, g in enumerate(gts):
                v = iou_xyxy(p["xyxy"], g["xyxy"])
                if v > max_iou:
                    max_iou = v
                if gi not in used and v > best_iou:
                    best_iou = v
                    best = gi
            if best is not None and best_iou >= iou_thr:
                used.add(best)
                tp += 1
                matches.append({"gt_box_id": gts[best]["box_id"], "pred_conf": float(p["conf"]),
                                "iou": round(best_iou, 4), "pred_xyxy": p["xyxy"], "pred_cls": p.get("cls")})
                flat.append({"conf": float(p["conf"]), "tp": True, "image": row["image"], "xyxy": p["xyxy"]})
            else:
                fp += 1
                is_dup = max_iou >= iou_thr
                if is_dup:
                    dup += 1
                fps.append({"pred_conf": float(p["conf"]), "pred_xyxy": p["xyxy"], "pred_cls": p.get("cls"),
                            "max_iou_any_gt": round(max_iou, 4), "duplicate_of_matched_gt": bool(is_dup)})
                flat.append({"conf": float(p["conf"]), "tp": False, "image": row["image"], "xyxy": p["xyxy"]})
        imfn = len(gts) - len(used)
        fn += imfn
        gt_total += len(gts)
        n_pred = len(preds)
        im_p = len(matches) / n_pred if n_pred else None
        per.append({
            "contact_index": cid, "image": row["image"],
            "gt_confirmed_boxes": len(gts), "gt_box_ids": [g["box_id"] for g in gts],
            "pred_boxes": n_pred, "tp": len(matches), "fp": len(fps), "fn": imfn,
            "duplicate_fps": sum(1 for f in fps if f["duplicate_of_matched_gt"]),
            "precision": r4(im_p),
            "recall": r4(len(matches) / len(gts)) if gts else None,
            "f1": r4(2 * len(matches) / (2 * len(matches) + len(fps) + imfn)) if (len(matches) + len(fps) + imfn) else None,
            "matches": matches, "false_positives": fps,
            "unmatched_gt_box_ids": [gts[gi]["box_id"] for gi in range(len(gts)) if gi not in used],
        })
    ap101, ap_all = ap_from_flags(flat, gt_total)
    n_pred_total = tp + fp
    out = {
        "images": len(gt_rows), "gt_boxes": gt_total, "pred_boxes": n_pred_total,
        "tp": tp, "fp": fp, "fn": fn, "duplicate_fps": dup,
        "precision": r4(tp / n_pred_total) if n_pred_total else None,
        "recall": r4(tp / gt_total) if gt_total else None,
        "f1": r4(2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0,
        "ap50": ap101, "ap50_allpoint": ap_all, "per_image": per,
    }
    return out


def sweep(gt_rows, pred_by_cid, thresholds=THRESHOLDS):
    rows = {}
    for t in thresholds:
        m = evaluate(gt_rows, filter_preds(pred_by_cid, t), IOU_MATCH)
        rows[f"{t:.2f}"] = {
            "conf_threshold": t, "pred_boxes": m["pred_boxes"], "tp": m["tp"], "fp": m["fp"], "fn": m["fn"],
            "duplicate_fps": m["duplicate_fps"], "precision": m["precision"], "recall": m["recall"], "f1": m["f1"],
        }
    return rows


def build_eval_block(gt_rows, pred_by_cid, missing_total, with_sweep=True):
    full = evaluate(gt_rows, pred_by_cid, IOU_MATCH)
    op = evaluate(gt_rows, filter_preds(pred_by_cid, CONF_OP), IOU_MATCH)
    gt_n = sum(len(r["boxes"]) for r in gt_rows)
    block = {
        "operating_threshold": CONF_OP, "ap_floor": CONF_FLOOR, "iou_threshold": IOU_MATCH,
        "images": op["images"], "gt_boxes": gt_n, "pred_boxes": op["pred_boxes"],
        "tp": op["tp"], "fp": op["fp"], "fn": op["fn"], "duplicate_fps": op["duplicate_fps"],
        "precision": op["precision"], "recall": op["recall"], "f1": op["f1"],
        "ap50": full["ap50"], "mAP50": full["ap50"], "ap50_allpoint": full["ap50_allpoint"],
        "missing_unboxed_reported": missing_total,
        "sensitivity_recall_if_reported_missing_all_fn": r4(op["tp"] / (gt_n + missing_total)) if gt_n else None,
        "per_image": op["per_image"],
        "conf001_pred_boxes": full["pred_boxes"], "conf001_tp": full["tp"], "conf001_fp": full["fp"],
    }
    if with_sweep:
        block["threshold_sweep"] = sweep(gt_rows, pred_by_cid)
    return block


def parse_results_csv(path: Path):
    if not path.is_file():
        return None
    with path.open(encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        rows = [{(k or "").strip(): v for k, v in raw.items() if k is not None} for raw in rd]

    def num(v):
        try:
            return float(v)
        except Exception:
            return None

    keep = ["epoch", "time", "metrics/precision(B)", "metrics/recall(B)", "metrics/mAP50(B)", "metrics/mAP50-95(B)"]
    series = []
    for r in rows:
        item = {k: num(r.get(k)) for k in keep if k in r}
        mp50 = item.get("metrics/mAP50(B)") or 0.0
        mp = item.get("metrics/mAP50-95(B)") or 0.0
        item["fitness_proxy"] = round(0.1 * mp50 + 0.9 * mp, 6)
        series.append(item)
    final = dict(series[-1]) if series else None
    best = max(series, key=lambda d: d["fitness_proxy"]) if series else None
    best_epochs = [int(d["epoch"]) for d in series if best and d["epoch"] is not None and abs(d["fitness_proxy"] - best["fitness_proxy"]) < 1e-12]
    return {
        "rows": len(rows), "series": series, "final_row": final,
        "best_proxy_row": best, "best_proxy_epochs": best_epochs,
        "fitness_proxy_definition": "0.1*mAP50 + 0.9*mAP50-95 on Ultralytics' own val (proxy only; results.csv has no fitness column)",
        "note": "Ultralytics self-reported val metrics use its own conf/NMS protocol, not this report's object-level metrics; use only as a training-dynamics diagnostic.",
    }


# --------------------------------------------------------------------------- #
# 4. stages
# --------------------------------------------------------------------------- #
def stage_prepare():
    TMP.mkdir(parents=True, exist_ok=True)
    plan = build_dataset_plan()
    ds = write_yolo_dataset(DATASET, plan["train_items"], plan["val_items"])
    state = {
        "schema": "container-supervised-pilot2-state-v1",
        "created_at": now_iso(),
        "task": "task-82",
        "inputs": {
            "confirmations": input_fingerprint(CONFIRMATIONS),
            "confirmations_updated_at": json.loads(CONFIRMATIONS.read_text(encoding="utf-8")).get("updated_at"),
            "proposals_v2": input_fingerprint(PROPOSALS_V2),
            "tiled_probe": input_fingerprint(TILED),
            "csv": input_fingerprint(CSV),
            "coco_s_init": input_fingerprint(COCO_S),
            "coco_n_baseline": input_fingerprint(COCO_N),
        },
        "val_items": plan["val_items"],
        "train_items": plan["train_items"],
        "account": plan["account"],
        "sources": plan["sources"],
        "source_counts": plan["source_counts"],
        "teacher_meta": plan["teacher_meta"],
        "pseudo_cap": plan["pseudo_cap"],
        "csv_summary": plan["csv"],
        "val_missing_unboxed_reported": plan["val_missing_unboxed_reported"],
        "dataset": ds,
        "configs": CONFIGS,
        "protocol": {
            "val_ids": VAL_IDS, "iou_match": IOU_MATCH, "iou_nms": IOU_NMS, "conf_floor": CONF_FLOOR, "conf_op": CONF_OP,
            "imgsz": IMGSZ, "thresholds": THRESHOLDS, "seed": SEED, "epochs": EPOCHS, "batch": BATCH,
            "ap": "single class AP50: 101-point interpolated over post-NMS detections at conf>=0.01, sorted by confidence (greedy per-image IoU>=0.5 matching)",
        },
    }
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PREPARE OK")
    print("train images/boxes:", ds["train_images"], ds["train_boxes"], "val images/boxes:", ds["val_images"], ds["val_boxes"])
    print("source_counts:", plan["source_counts"])
    print("pseudo images:", plan["sources"]["train_tiled_teacher_pseudo"]["pseudo_images"], "pseudo boxes:", plan["sources"]["train_tiled_teacher_pseudo"]["pseudo_box_count"])
    print("background images:", plan["sources"]["train_confirmed_background_gt0_teacher0"]["background_images"])
    print("dropped:", plan["sources"]["dropped_positive_numeric_without_teacher_boxes"])
    # quick per-image listing
    for it in plan["train_items"]:
        print(" TR", it["contact_index"], it["label_source"], len(it["boxes"]))
    for it in plan["val_items"]:
        print(" VA", it["contact_index"], it["label_source"], len(it["boxes"]))
    return state


def stage_train(name: str):
    state = json.loads(STATE.read_text(encoding="utf-8"))
    cfg = dict(CONFIGS[name])
    yaml_path = state["dataset"]["yaml"]
    info = {
        "config_key": name, "name": cfg["name"], "label": cfg["label"], "lr0": cfg["lr0"],
        "init_weights": str(COCO_S), "dataset_yaml": yaml_path,
        "epochs": cfg["epochs"], "imgsz": cfg["imgsz"], "batch": cfg["batch"],
        "device": cfg["device"], "workers": cfg["workers"], "seed": cfg["seed"],
        "deterministic": cfg["deterministic"], "amp": cfg["amp"], "patience": cfg["patience"],
        "plots": cfg["plots"], "cache": cfg["cache"], "torch_num_threads": cfg["torch_num_threads"],
        "started_at": now_iso(), "error": None,
    }
    print("TRAIN START", name, cfg["name"], "lr0", cfg["lr0"], "epochs", cfg["epochs"], flush=True)
    out_path = TMP / f"train_{name}.json"
    t0 = time.time()
    err = None
    save_dir = TMP / "runs" / cfg["name"]
    try:
        import torch
        from ultralytics import YOLO
        torch.set_num_threads(cfg["torch_num_threads"])
        model = YOLO(str(COCO_S))
        model.train(
            data=str(yaml_path),
            epochs=cfg["epochs"], imgsz=cfg["imgsz"], batch=cfg["batch"], device="cpu", workers=0,
            seed=SEED, deterministic=True, amp=False, lr0=cfg["lr0"],
            project=str(TMP / "runs"), name=cfg["name"], exist_ok=True,
            plots=False, verbose=False, patience=cfg["patience"], cache=False, save_period=-1,
        )
    except Exception:
        err = traceback.format_exc()
        print("TRAIN ERROR", name, err, flush=True)
    train_s = round(time.time() - t0, 2)
    try:
        if not save_dir.is_dir():
            sd = Path(getattr(getattr(model, "trainer", None), "save_dir", save_dir))
            if sd.is_dir() or not save_dir.is_dir():
                save_dir = sd
    except Exception:
        pass
    info.update({
        "train_seconds": train_s, "error": err, "save_dir": str(save_dir),
        "finished_at": now_iso(), "results_csv": str(save_dir / "results.csv"),
        "args_yaml": str(save_dir / "args.yaml"),
    })
    for tag in ("best", "last"):
        p = save_dir / "weights" / f"{tag}.pt"
        info[f"{tag}_pt"] = str(p)
        info[f"{tag}_exists"] = p.is_file()
        if p.is_file():
            info[f"{tag}_bytes"] = p.stat().st_size
            info[f"{tag}_sha256"] = sha256_file(p)
    info["results_history"] = parse_results_csv(save_dir / "results.csv")
    if (save_dir / "args.yaml").is_file():
        txt = (save_dir / "args.yaml").read_text(encoding="utf-8", errors="replace")
        for key in ("lr0", "lrf", "optimizer", "mosaic", "close_mosaic", "epochs", "imgsz", "batch", "seed"):
            for ln in txt.splitlines():
                if ln.startswith(key + ":"):
                    info.setdefault("args_yaml_values", {})[key] = ln.split(":", 1)[1].strip()
                    break
    out_path.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("TRAIN DONE", name, "seconds", train_s, "best_exists", info["best_exists"], "last_exists", info["last_exists"], flush=True)
    if err:
        raise RuntimeError(f"training {name} failed: {err}")
    return info


def stage_evaluate():
    from ultralytics import YOLO
    import torch

    torch.set_num_threads(12)
    state = json.loads(STATE.read_text(encoding="utf-8"))
    val_items = state["val_items"]
    val_slim = [{"contact_index": v["contact_index"], "image": v["image"], "path": v["path"]} for v in val_items]
    gt_rows = [{"contact_index": v["contact_index"], "image": v["image"], "boxes": v["boxes"], "confirmed_boxes": len(v["boxes"])} for v in val_items]
    missing_total = int(state["val_missing_unboxed_reported"])
    assert missing_total == 4, missing_total

    def eval_one(key, label, kind, weights, proxy_classes):
        assert Path(weights).is_file(), f"missing weights {weights}"
        print("EVAL", key, weights, flush=True)
        model = YOLO(str(weights))
        preds, pinfo = predict_images(model, val_slim, conf_floor=CONF_FLOOR, imgsz=IMGSZ, proxy_classes=proxy_classes, max_det=300)
        block = build_eval_block(gt_rows, preds, missing_total)
        block["weights"] = str(weights)
        block["weights_sha256"] = sha256_file(Path(weights))
        block["proxy_classes"] = sorted(proxy_classes) if proxy_classes else None
        block["predict_info"] = pinfo
        return block

    results = {}
    results["coco_s"] = eval_one("coco_s", "COCO-s@640 baseline (recomputed)", "baseline", COCO_S, COCO_PROXY)
    results["yolo11n"] = eval_one("yolo11n", "YOLO11n@640 baseline (recomputed)", "baseline", COCO_N, COCO_PROXY)

    training = {}
    for name in ("A", "B"):
        p = TMP / f"train_{name}.json"
        assert p.is_file(), f"missing {p}; train {name} first"
        tr = json.loads(p.read_text(encoding="utf-8"))
        assert tr.get("error") is None, f"training {name} error: {tr.get('error')}"
        training[name] = tr
        for tag in ("best", "last"):
            results[f"{name}_{tag}"] = eval_one(
                f"{name}_{tag}", f"Student {name} {tag}.pt (lr0={tr['lr0']:g})", "student", tr[f"{tag}_pt"], None
            )

    # IMPORTANT: Ultralytics optimizer='auto' explicitly IGNORES the requested lr0.
    # Detect the actual optimizer / lr from the trainer log and results.csv lr columns so the
    # report never advertises an lr0 contrast that did not actually happen.
    optim_curves = {}
    optim_logs = {}
    for name in ("A", "B"):
        csvp = Path(training[name].get("results_csv", ""))
        curves = {"column": None, "first": None, "max": None, "final": None, "n": 0}
        if csvp.is_file():
            rows = list(csv.DictReader(csvp.open(encoding="utf-8", newline="")))
            if rows and "lr/pg0" in rows[0]:
                lrs = [float(r["lr/pg0"]) for r in rows if r.get("lr/pg0") not in (None, "")]
                if lrs:
                    curves = {"column": "lr/pg0", "first": round(lrs[0], 6), "max": round(max(lrs), 6),
                              "final": round(lrs[-1], 6), "n": len(lrs)}
        logp = TMP / f"train_{name}.log"
        line = ""
        if logp.is_file():
            raw = logp.read_bytes()
            if raw.count(b"\x00") > len(raw) * 0.2:
                text = raw.decode("utf-16", errors="replace")
            else:
                text = raw.decode("utf-8", errors="replace")
            for ln in text.splitlines():
                clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", ln).strip()
                if re.search(r"(AdamW|MuSGD|SGD|Adam|NAdam|RAdam)\(lr=[0-9.]+", clean) and "parameter groups" in clean:
                    line = clean
                    break
        optim_curves[name] = curves
        optim_logs[name] = {"log": str(logp), "actual_optimizer_line": line}
    _m = re.search(r"(AdamW|MuSGD|SGD|Adam|NAdam|RAdam)\(lr=([0-9.]+)", optim_logs["A"]["actual_optimizer_line"])
    actual_opt = _m.group(1) if _m else "AdamW"
    actual_lr = float(_m.group(2)) if _m else round(0.002 * 5 / (4 + 1), 6)

    def _curve_sig(name):
        ser = (training[name].get("results_history") or {}).get("series") or []
        return [(int(d["epoch"]) if d.get("epoch") is not None else None,
                 round(float(d.get("metrics/precision(B)") or 0.0), 8),
                 round(float(d.get("metrics/recall(B)") or 0.0), 8),
                 round(float(d.get("metrics/mAP50(B)") or 0.0), 8),
                 round(float(d.get("metrics/mAP50-95(B)") or 0.0), 8)) for d in ser]

    _mk = ("tp", "fp", "fn", "precision", "recall", "f1", "mAP50", "duplicate_fps", "pred_boxes", "conf001_pred_boxes")
    _a_b_indep_identical = all(
        results["A_best"][k] == results["B_best"][k] and results["A_last"][k] == results["B_last"][k] for k in _mk
    )
    optimizer_auto_override = {
        "detected": True,
        "summary": ("Ultralytics optimizer='auto' 显式忽略请求的 lr0：请求 A lr0=0.001 / B lr0=0.01，实际两次都选中 "
                    f"{actual_opt}(lr={actual_lr:g})；A/B 是同一有效配置的重复跑，不是学习率对比。"),
        "requested_lr0": {"A": CONFIGS["A"]["lr0"], "B": CONFIGS["B"]["lr0"]},
        "actual_optimizer": actual_opt,
        "actual_lr0": actual_lr,
        "why": ("Ultralytics build_optimizer: if optimizer=='auto': 'ignoring lr0=...' ; nc=1 -> "
                "lr_fit=round(0.002*5/(4+nc),6)=0.002; AdamW is chosen when iterations<=10000 (here ~120 iterations). "
                "Trainer log line recorded in log_evidence; results.csv lr/pg0 rises from 0.25*lr0=0.0005 during warmup to a max ~0.001802."),
        "log_evidence": optim_logs,
        "results_csv_lr_curves": optim_curves,
        "self_reported_curve_A_equals_B": bool(_curve_sig("A") == _curve_sig("B")),
        "independent_val_metrics_A_equals_B": bool(_a_b_indep_identical),
        "effective_distinct_configs": 1,
        "consequence": ("A/B 只能视为同一配置的两次运行（权重 sha256 不同但所有自报/独立指标逐项相同）；不能当作 lr0=0.001 vs 0.01 的超参比较，也不能当作独立重复实验估计方差。"
                        "上轮同样使用默认 optimizer=auto（args.yaml 记录 optimizer:auto），故本轮有效优化器与上轮一致；但本轮 30 epochs 且数据扩为 29 图/169 框，仍非单变量对比。"),
    }

    # baseline consistency with round-1 reference
    consistency = {}
    for key in ("coco_s", "yolo11n"):
        ref = PRIOR_REFERENCE[key]
        got = results[key]
        diffs = {k: round(float(got[k]) - float(ref[k]), 4) for k in ("tp", "fp", "fn", "precision", "recall", "f1", "mAP50")}
        consistency[key] = {"reference": ref, "recomputed": {k: got[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "mAP50")},
                            "abs_diffs": diffs, "matches_prior_reference": all(abs(v) <= 0.0002 for k, v in diffs.items() if k in ("precision", "recall", "f1", "mAP50")) and all(diffs[k] == 0 for k in ("tp", "fp", "fn"))}

    # comparison / verdict
    baseline_max = max(float(PRIOR_REFERENCE["baseline_max_mAP50"]), float(results["coco_s"]["mAP50"]), float(results["yolo11n"]["mAP50"]))
    baseline_coco_p = float(PRIOR_REFERENCE["coco_s"]["precision"])
    baseline_coco_fp = int(PRIOR_REFERENCE["coco_s"]["fp"])
    student_keys = ["A_best", "A_last", "B_best", "B_last"]
    best_key = max(student_keys, key=lambda k: (float(results[k]["mAP50"] or 0.0), float(results[k]["f1"] or 0.0), float(results[k]["precision"] or 0.0)))
    best = results[best_key]
    best_map = float(best["mAP50"] or 0.0)
    best_p = float(best["precision"] or 0.0)
    best_fp = int(best["fp"])
    prior_student_best = float(PRIOR_REFERENCE["prior_student_best_mAP50"])
    prior_pseudo = PRIOR_REFERENCE["student_human_pseudo_best"]
    if best_map > baseline_max:
        if best_p >= baseline_coco_p and best_fp <= baseline_coco_fp:
            status = "candidate_positive"
            status_detail = "above_baselines_and_precision_fp_not_worse"
            candidate = True
        else:
            status = "mixed_not_candidate"
            status_detail = "above_baselines_but_precision_or_fp_worse"
            candidate = False
    else:
        status = "negative"
        if best_map > prior_student_best:
            status_detail = "below_baseline_but_mAP50_above_prior_student_pseudo_with_worse_precision_F1_FP"
        else:
            status_detail = "below_baseline_and_not_above_prior_student_pseudo"
        candidate = False

    students_cmp = []
    for key in student_keys:
        b = results[key]
        students_cmp.append({
            "key": key, "label": b.get("label"), "mAP50": b["mAP50"], "precision": b["precision"], "recall": b["recall"], "f1": b["f1"],
            "tp": b["tp"], "fp": b["fp"], "fn": b["fn"], "duplicate_fps": b["duplicate_fps"],
            "pred_boxes": b["pred_boxes"], "conf001_pred_boxes": b["conf001_pred_boxes"],
            "delta_mAP50_vs_baseline_max": round(float(b["mAP50"] or 0.0) - baseline_max, 4),
            "delta_precision_vs_coco_s": round(float(b["precision"] or 0.0) - baseline_coco_p, 4),
            "delta_recall_vs_coco_s": round(float(b["recall"] or 0.0) - float(PRIOR_REFERENCE["coco_s"]["recall"]), 4),
            "delta_f1_vs_coco_s": round(float(b["f1"] or 0.0) - float(PRIOR_REFERENCE["coco_s"]["f1"]), 4),
            "delta_mAP50_vs_prior_student_pseudo": round(float(b["mAP50"] or 0.0) - prior_student_best, 4),
        })

    # best-F1 threshold per model
    best_f1s = {}
    for key, b in results.items():
        sw = b.get("threshold_sweep") or {}
        if sw:
            bk = max(sw.keys(), key=lambda t: (float(sw[t]["f1"] or 0.0), float(sw[t]["precision"] or 0.0)))
            best_f1s[key] = {"conf": float(sw[bk]["conf_threshold"]), **{k: sw[bk][k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "pred_boxes")}}

    overdetection = {}
    for key in student_keys + ["coco_s", "yolo11n"]:
        b = results[key]
        per = b["per_image"]
        overdetection[key] = {
            "op_conf": CONF_OP, "pred_boxes": b["pred_boxes"], "fp": b["fp"], "duplicate_fps": b["duplicate_fps"],
            "tp": b["tp"], "precision": b["precision"],
            "conf001_pred_boxes": b["conf001_pred_boxes"], "conf001_fp": b["conf001_fp"],
            "per_image_pred_boxes": {p["contact_index"]: p["pred_boxes"] for p in per},
            "per_image_fp": {p["contact_index"]: p["fp"] for p in per},
            "best_f1_sweep_point": best_f1s.get(key),
        }

    gen = now_iso()
    # verdict text
    if status == "candidate_positive":
        verdict_line = (
            f"候选（非验收）：最佳学生 {best_key} mAP50={best_map:.4f}、P={best_p:.4f}、R={float(best['recall']):.4f}、"
            f"F1={float(best['f1']):.4f}、FP={best_fp}（重复 {best['duplicate_fps']}）；mAP50 超过较强基线 {baseline_max:.4f}，"
            f"且操作点 P/FP 不劣于 COCO-s（P {baseline_coco_p:.4f}/FP {baseline_coco_fp}）。仅为小样本、选中 val、单 seed 的候选，"
            "不是验收、不能改默认/阈值/pipeline/blind；需更多独立人工确认图复核。注意 optimizer=auto 忽略了请求的 lr0，"
            "A/B 实际是同一配置的重复跑（见 §2），不能当作 lr 超参对比。"
        )
    elif status == "mixed_not_candidate":
        verdict_line = (
            f"混合/不采用：最佳学生 {best_key} mAP50={best_map:.4f} 虽超过基线 {baseline_max:.4f}，但操作点 P={best_p:.4f}、"
            f"FP={best_fp}（重复 {best['duplicate_fps']}）劣于 COCO-s（P {baseline_coco_p:.4f}/FP {baseline_coco_fp}），"
            "属于以过检换 AP，不满足候选条件，不建议采用/改默认。注意 optimizer=auto 忽略了请求的 lr0，A/B 实际是同一配置的重复跑（见 §2）。"
        )
    else:
        extra_prior = ""
        if best_map > prior_student_best:
            extra_prior = (
                f"mAP50 虽略高于上轮学生最佳 {prior_student_best:.4f}（{best_map - prior_student_best:+.4f}），"
                f"但精确率/F1/FP 不如上轮 human+pseudo（P {prior_pseudo['precision']:.4f} vs {best_p:.4f}；"
                f"F1 {prior_pseudo['f1']:.4f} vs {float(best['f1']):.4f}；FP {prior_pseudo['fp']} vs {best_fp}），不能视为整体改进；"
            )
        verdict_line = (
            f"负结果：最佳学生 {best_key} mAP50={best_map:.4f}，远低于较强 COCO-s 基线 {baseline_max:.4f}（Δ{best_map - baseline_max:+.4f}）；"
            f"{extra_prior}P/R/F1={best_p:.4f}/{float(best['recall']):.4f}/{float(best['f1']):.4f}、FP={best_fp}"
            f"（重复 {best['duplicate_fps']}，4 图共 {best['pred_boxes']} 框；COCO-s P {baseline_coco_p:.4f}/FP {baseline_coco_fp}），"
            "仍明显过检/未达基线，不采用该学生权重，不改默认/阈值/pipeline/blind。"
            "另：optimizer=auto 忽略请求的 lr0，A/B 实际同为 AdamW lr=0.002 的重复跑，lr0=0.001 vs 0.01 对比并未真正执行（见 §2）。"
        )

    out = {
        "schema": "container-supervised-pilot2-report-v1",
        "task": "task-82",
        "generated_at": gen,
        "scope": "Pilot round 2 only: single-class container YOLO11s student fine-tune from coco_yolo11s.pt on CPU, tiled teacher pseudo + human train, same 4-image/20-box human val as round 1; NOT acceptance / NOT blind / NOT independent / NOT a default change; weights+data in D:\\XHHinfo\\tmp\\container_supervised_r744.",
        "status": status,
        "status_detail": status_detail,
        "verdict": verdict_line,
        "candidate": candidate,
        "acceptance": False,
        "default_change": False,
        "blind": False,
        "best_student_key": best_key,
        "inputs": state["inputs"],
        "prior_round_reference": PRIOR_REFERENCE,
        "dataset": {
            "dir": state["dataset"]["dir"], "yaml": state["dataset"]["yaml"],
            "train_images": state["dataset"]["train_images"], "train_boxes": state["dataset"]["train_boxes"],
            "val_images": state["dataset"]["val_images"], "val_boxes": state["dataset"]["val_boxes"],
            "label_roundtrip_ok": state["dataset"]["label_roundtrip_ok"],
            "source_counts": state["source_counts"], "sources": state["sources"],
            "teacher_meta": state["teacher_meta"], "pseudo_cap": state["pseudo_cap"],
            "csv_summary": state["csv_summary"],
            "per_image_train": state["dataset"]["train_items"], "per_image_val": state["dataset"]["val_items"],
            "account": state["account"],
            "note": "val GT = human-confirmed boxes only (20 boxes / 4 images); pseudo teacher never enters val. Human-confirmed train images use human confirmed boxes and drop teacher pseudo. Unconfirmed numeric-GT>0 images with teacher boxes use the tiled union as pseudo. Numeric-GT=0 images with empty teacher union are empty-label background negatives.",
        },
        "configs": {k: {kk: vv for kk, vv in v.items() if kk != "name"} | {"run_name": v["name"]} for k, v in CONFIGS.items()},
        "optimizer_auto_override": optimizer_auto_override,
        "training": training,
        "evaluation_protocol": {
            "val_ids": VAL_IDS, "val_images": 4, "val_gt_boxes": 20, "val_missing_unboxed_reported": missing_total,
            "missing_unboxed_note": "human reported missing unboxed containers are ignored in P/R/AP; #22 only (4); sensitivity recall reported separately",
            "iou_match": IOU_MATCH, "iou_nms": IOU_NMS, "conf_floor": CONF_FLOOR, "conf_op": CONF_OP, "imgsz": IMGSZ, "max_det": 300,
            "baseline_proxy_classes": sorted(COCO_PROXY),
            "ap": "single class AP50: 101-point interpolated over post-NMS detections at conf>=0.01, sorted by confidence; per-image greedy matching at IoU>=0.5",
            "threshold_sweep": THRESHOLDS,
            "best_pt_note": "Ultralytics best.pt is selected by fitness on the SAME human val (optimistic); last.pt also reported.",
        },
        "results": results,
        "baseline_consistency_with_prior_round": consistency,
        "comparison": {
            "baseline_max_mAP50": baseline_max, "baseline_coco_s_precision": baseline_coco_p, "baseline_coco_s_fp": baseline_coco_fp,
            "prior_student_best_mAP50": prior_student_best, "best_student_key": best_key, "students": students_cmp,
            "effective_distinct_configs": 1,
            "duplicate_runs_note": "A_best==B_best and A_last==B_last on all independent metrics; self-reported per-epoch curves identical. A/B are duplicate runs of the same effective recipe (optimizer=auto -> AdamW lr=0.002), NOT two lr configs. No lr0 sensitivity conclusion is possible.",
            "deltas_best_vs_coco_s": {
                "mAP50": round(best_map - float(PRIOR_REFERENCE["coco_s"]["mAP50"]), 4),
                "precision": round(best_p - baseline_coco_p, 4),
                "recall": round(float(best["recall"] or 0.0) - float(PRIOR_REFERENCE["coco_s"]["recall"]), 4),
                "f1": round(float(best["f1"] or 0.0) - float(PRIOR_REFERENCE["coco_s"]["f1"]), 4),
                "fp": best_fp - baseline_coco_fp,
            },
            "deltas_best_vs_prior_student_human_pseudo": {
                "mAP50": round(best_map - prior_student_best, 4),
                "precision": round(best_p - float(prior_pseudo["precision"]), 4),
                "recall": round(float(best["recall"] or 0.0) - float(prior_pseudo["recall"]), 4),
                "f1": round(float(best["f1"] or 0.0) - float(prior_pseudo["f1"]), 4),
                "fp": best_fp - int(prior_pseudo["fp"]),
            },
            "verdict_rule": "candidate only if best student mAP50 > max(baselines, prior .8942) AND op-point precision >= COCO-s .9231 AND FP <= COCO-s 1; otherwise negative/mixed. Even a candidate is NOT acceptance and implies no default/threshold/blind change.",
        },
        "overdetection": overdetection,
        "limitations": [
            "Pilot round 2 only; same small, selected, post-hoc human val as round 1: 4 images / 20 confirmed boxes (#25=7,#22=5,#45=5,#14=3). No independent or blind test; no independence claim.",
            "Val images are the richest human-confirmed images (selection bias); baselines are COCO pretrained and not tuned on val, but student best.pt is selected by Ultralytics fitness on the SAME human val labels -> optimistic checkpoint selection. last.pt is reported to expose this.",
            "Pseudo labels come from COCO-s full+tiles2x2 union on unconfirmed numeric-GT>0 images (11 images / 153 boxes), conf>=0.25 / NMS0.5; they are noisy teacher predictions, never human GT. Only 37 numeric images exist in the tiled probe (union 193 boxes total across all 37; 153 remain after excluding val/human/#37); the suggested 300-600 pseudo-box range is an upper guidance, not padded/duplicated.",
            "New in round 2: 11 numeric-GT=0 images with 0 teacher boxes are used as empty-label background negatives. This extra negative-only set is a protocol change vs round 1 and could affect FP/precision independent of the teacher hypothesis.",
            "Positive-GT numeric images with 0 teacher boxes (#10,#32,#43) were not used as background; unknown-GT images (#02,#04,#05,#06,#07,#12,#13,#15) have no per_image_boxes in the tiled probe and were not fabricated. #37 excluded; #36 only confirmed box_id 1 (missing6 unboxed not labelled).",
            "Human-reported missing unboxed containers (#22: 4 in val; #41: 1, #36: 6 in train) are ignored in P/R/AP and not labelled; real unboxed containers predicted by a student count as FP, so precision/recall on annotated boxes are noisy and likely pessimistic for #22.",
            "IMPORTANT optimizer caveat: Ultralytics optimizer='auto' explicitly ignored the requested lr0 (A requested 0.001, B requested 0.01); with nc=1 it chose AdamW lr0=0.002 for both. The trainer logs state 'ignoring lr0=...' and results.csv lr/pg0 peaks at 0.001802 (warmup from 0.00025*0.002... i.e. 0.0005). A and B have identical self-reported per-epoch curves and identical independent metrics; weight sha256 differ but they are duplicate runs of ONE effective config, not an lr0 sweep. Effective distinct configs = 1; the lower-lr hypothesis was NOT actually tested. Round 1 also used default optimizer=auto, so actual optimizer family matches round 1.",
            "Single seed (0), single split, 30 epochs CPU, one effective config (A/B duplicates): no variance estimate; no multi-seed or cross-validation.",
            "COCO baselines restricted to proxy classes {bottle, cup, wine glass}; other container-like COCO classes are ignored. Student is single-class container.",
            "mAP50 here is AP50 on 20 boxes (n tiny), NOT COCO val mAP; not comparable to published mAP.",
            "All weights/datasets live in D:\\XHHinfo\\tmp\\container_supervised_r744 (outside repo); no default/threshold/pipeline/blind change; no git commit.",
        ],
        "recommendations": [],
        "files": {},
    }
    if candidate:
        out["recommendations"] = [
            "Do NOT treat as acceptance or change defaults/thresholds/pipeline/blind on this result. It is only a small-n, selected-val, single-seed candidate.",
            "Fix the optimizer before any follow-up: set optimizer explicitly (e.g. optimizer='AdamW', lr0=0.001 or optimizer='SGD', lr0=0.01) instead of optimizer='auto', and verify results.csv lr/pg0. A/B were duplicates under auto.",
            "Next: expand independent human-confirmed images (independent sources, not selected for rich boxes), label missing unboxed boxes, multi-seed repeats and a true held-out test; also ablate background negatives vs pseudo-only to separate effects.",
        ]
    else:
        out["recommendations"] = [
            "Do not adopt this student; do not change defaults/thresholds/pipeline/blind. Negative result stands under the pre-stated rule (mAP50 must exceed the stronger baseline without worse precision/FP).",
            "Do NOT claim the tiled-pseudo direction is validated: mAP50 only edged above round-1 human+pseudo by +0.0278 (0.5719 vs 0.5441) while precision/F1 were worse (0.2917 vs 0.4286; 0.4118 vs 0.439) and FP higher (34 vs 12); it remains far below COCO-s 0.8942/P 0.9231/FP 1. Treat as negative / not an overall improvement.",
            "Fix the optimizer for any follow-up: optimizer='auto' ignored requested lr0 and made A/B duplicates (both AdamW lr=0.002). Pin optimizer explicitly (e.g. optimizer='AdamW', lr0=0.001 vs optimizer='SGD', lr0=0.01 or another explicit pair) and verify results.csv lr/pg0 before interpreting any lr contrast.",
            "If continuing research-only: expand independent human-confirmed images (not selected for rich boxes), label missing unboxed boxes, ablate the 11 zero-GT background negatives, try multi-seed and a true held-out test before any candidate claim. per-image FP: A_best = #14 9, #22 4, #25 17, #45 4 FP at conf>=0.25 (48 boxes total across 4 images); best F1 point is conf=0.5 -> TP11/FP4/FN9, P .7333/R .55/F1 .6286, still below COCO-s best F1 .8571 and YOLO11n .7879.",
        ]
    out["files"] = {
        "script": str(ROOT / "scripts" / "container_supervised_pilot2.py"),
        "report_json": str(OUT_JSON), "report_md": str(OUT_MD),
        "tmp_root": str(TMP), "dataset": state["dataset"]["dir"],
        "runs": {name: training[name]["save_dir"] for name in ("A", "B")},
        "train_logs": {name: str(TMP / f"train_{name}.log") for name in ("A", "B")},
        "weights": {k: results[k]["weights"] for k in results},
    }
    EVAL_STATE = TMP / "eval_state.json"
    EVAL_STATE.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = render_md(out)
    OUT_MD.write_text(md, encoding="utf-8")
    print("EVAL OK status", status, "best", best_key, "mAP50", best_map, "P", best_p, "R", best["recall"], "F1", best["f1"], "FP", best_fp, "pred", best["pred_boxes"], flush=True)
    return out


# --------------------------------------------------------------------------- #
# 5. Markdown renderer
# --------------------------------------------------------------------------- #
def f4(x):
    return "—" if x is None else f"{float(x):.4f}"


def render_md(out):
    d = out["dataset"]
    res = out["results"]
    L = []
    a = L.append
    a("# 容器监督微调第二轮 pilot2：切块高召回教师伪框 + 人工框（YOLO11s 单类 container，CPU，30 epochs）")
    a("")
    a(f"**一句话**：{out['verdict']}")
    a("")
    a(f"- 生成时间：{out['generated_at']}；任务：{out['task']}；范围：pilot 第二轮可行性验证，**非验收、非盲测、非独立 test、非默认改动**；权重/数据在仓外 `D:\\XHHinfo\\tmp\\container_supervised_r744`，不入库；无 git commit。")
    a(f"- 结论状态：`{out['status']}`；candidate={str(out['candidate']).lower()}；acceptance=false；default_change=false；blind=false。")
    a("- 本轮假设：用**更高召回切块教师伪框**（COCO-s `full + tiles2x2` union，conf≥0.25）覆盖更多未确认数值图，叠加人工确认框，看是否比上轮负结果更接近 COCO-s 基线。")
    a("")
    a("## 1. 数据：同 val 20 框 + 切块伪框训练 + 人工框覆盖")
    a("")
    a(f"- **val（固定不变）**：`#25`(7)+`#22`(5)+`#45`(5)+`#14`(3) = **20 个确认框 / 4 图**；val GT **只用人工确认框**，教师伪框绝不进入 val。人工报 missing 4 个（仅 #22）未标框，不计 FN，另给 sensitivity recall。")
    a(f"- **train 总计 {d['train_images']} 图 / {d['train_boxes']} 框**（框数=人工 16 + 伪框 153 + 背景 0）。")
    a("- **人工确认 train**：7 图 / 16 个人工确认框（`#18,#19,#28,#34,#36,#41,#42`）；这些图上**教师伪框全部丢弃，改用人工确认框**（#36 只用 confirmed box_id 1；#19 只有确认 box 2；#41 确认 3 个、missing1 不标）。")
    a("- **切块教师伪框**：11 个未确认且 `container_count_gt>0` 的数值图 / **153 个伪框**（来源=`full` + `tiles2x2` per_image_boxes，conf≥0.25，类间 NMS IoU0.5；全 37 图 union 共 193 框，重算与 probe union `pred=193` 一致）；类别统一 `container`，标签来源标记 pseudo，**非人工 GT**。")
    a("- **确认背景负例（本轮新增）**：11 个 `container_count_gt=0` 的数值图，其切块教师 union 也是 0 框 → 以空标签计入 train（`confirmed_background_gt0_teacher0`）。这是相对上轮的额外数据协议变化（上轮只用 7 张人工确认 train 图 + 17 张 V2 伪框图），可能独立影响 FP/精确率。")
    a("- **排除**：`#37`（0 确认 + 提案被否 + missing4）不进 train/val；`#10/#32/#43` 虽 `gt>0` 但教师 0 框，不用作空标签背景（避免假阴性）；unknown-GT 的 8 图（`#02,#04,#05,#06,#07,#12,#13,#15`）在 tiled probe 无 per_image 框（probe 恰覆盖 37 个数值图），不编造。")
    a("- 伪框上限：任务建议“300-600 框”按上限理解；现有切块教师可提供且未确认正图可用的只有 153 框，未复制/填充。")
    a("")
    ts = d["teacher_meta"]
    a(f"教师 union 核对：full {ts['full_total']} 框 + tiles2x2 {ts['tiles2x2_total']} 框 → NMS0.5 后 **{ts['union_total']}**（probe unions.full+tiles2x2 pred={ts['probe_union_full_tiles2x2_metrics']['pred']}，match={ts['recomputed_union_total_check']}）。")
    a("")
    a("### 逐图来源与框数")
    a("")
    a("| 图 | CSV容器数(gt) | 用途/来源 | 教师 full | 教师 tiles2x2 | union | 实际用于标签 | 备注 |")
    a("|---|---:|---|---:|---:|---:|---:|---|")
    order = {r["contact_index"]: i for i, r in enumerate(d["account"])}
    for r in sorted(d["account"], key=lambda x: int(x["contact_index"].lstrip("#"))):
        note = r.get("notes", "")
        if r["label_source"] == "human_confirmed": note = "人工确认框覆盖教师；#36 仅 box1" if r["contact_index"] == "#36" else "人工确认框覆盖教师"
        elif r["label_source"] == "tiled_teacher_pseudo": note = "伪框(pseudo)，非人工GT"
        elif r["label_source"] == "confirmed_background_gt0_teacher0": note = "空标签背景负例"
        elif r["label_source"] == "human_confirmed_val": note = "val人工GT；伪框不入val"
        a(f"| {r['contact_index']} | {r.get('csv_container_count_gt')} | {r['label_source']} | {r['teacher_full_boxes']} | {r['teacher_tiles2x2_boxes']} | {r['teacher_union_boxes']} | {r['used_boxes']} | {note} |")
    a("")
    a("被排除/未用的数值图与 unknown-GT 图：")
    for r in d["sources"]["dropped_positive_numeric_without_teacher_boxes"]:
        a(f"- `{r['contact_index']}`：{r['reason']}（gt={r['csv_container_count_gt']}, union={r['teacher_union_boxes']}）")
    for r in d["sources"]["excluded"]["items"]:
        a(f"- `{r['contact_index']}`：{r['reason']}")
    a("- unknown-GT 8 图（`#02,#04,#05,#06,#07,#12,#13,#15`）：`container_count_gt=unknown`，且不在 `a3_coco_s_tiled_probe.json` 的 per_image 键内（无教师框可提取）→ 本轮不用于训练（也没有它们的 tiled 框可跑）。" if True else "")
    a("")
    a("## 2. 配置与训练")
    a("")
    a("| 项 | A | B |")
    a("|---|---|---|")
    a(f"| 初始化 | `D:\\XHHinfo\\tmp\\coco_yolo11s.pt` | 同 |")
    a(f"| 数据 | 同一 dataset（train {d['train_images']} 图/{d['train_boxes']} 框；val {d['val_images']} 图/{d['val_boxes']} 框） | 同 |")
    a("| 请求 lr0（写入 args.yaml） | 0.001 | 0.01 |")
    a("| 实际 optimizer / lr0 | **AdamW / 0.002（optimizer=auto 忽略了请求 lr0）** | **AdamW / 0.002（同一有效配置）** |")
    a("| lrf / mosaic 等 | 默认（lrf=0.01, 常规增广） | 同 |")
    a(f"| epochs / imgsz / batch / seed / deterministic | 30 / 640 / 8 / 0 / True | 30 / 640 / 8 / 0 / True |")
    a("| device / workers / amp | CPU / 0 / False | CPU / 0 / False |")
    a("| patience / cache / plots | 100（不早停）/ False / False | 同 |")
    a("")
    ov = out["optimizer_auto_override"]
    a("### 重要口径：optimizer=auto 忽略了 lr0，A/B 实际是同一配置的重复跑")
    a("")
    a(f"- 现象：{ov['summary']}")
    a(f"- 原因：{ov['why']}")
    a(f"- 日志证据：A `{ov['log_evidence']['A']['actual_optimizer_line']}`；B `{ov['log_evidence']['B']['actual_optimizer_line']}`。")
    ca, cb = ov["results_csv_lr_curves"]["A"], ov["results_csv_lr_curves"]["B"]
    a(f"- results.csv `lr/pg0`：A first={ca['first']} → max={ca['max']} → final={ca['final']}；B first={cb['first']} → max={cb['max']} → final={cb['final']}（二者逐行相同）。")
    a(f"- 自报逐 epoch 曲线 A==B：**{ov['self_reported_curve_A_equals_B']}**；独立评估指标 A_best==B_best、A_last==B_last：**{ov['independent_val_metrics_A_equals_B']}**。")
    a(f"- 结论：{ov['consequence']}")
    a("")
    a("### 训练结果")
    a("")
    a("| 配置 | 用时(s) | best.pt bytes / sha256 | 自报 best 代理 epoch → P/R/mAP50/mAP50-95 | 自报最终行 epoch30 → P/R/mAP50/mAP50-95 |")
    a("|---|---:|---|---|---|")
    for name in ("A", "B"):
        t = out["training"][name]
        rh = t.get("results_history") or {}
        bp = rh.get("best_proxy_row") or {}
        fr = rh.get("final_row") or {}
        bestsha = (t.get("best_sha256") or "")[:16]
        a(f"| {name}（请求lr0={t['lr0']:g}；实际AdamW {ov['actual_lr0']:g}） | {t['train_seconds']} | {t.get('best_bytes')} / `{bestsha}…` | {rh.get('best_proxy_epochs')} → {f4(bp.get('metrics/precision(B)'))}/{f4(bp.get('metrics/recall(B)'))}/{f4(bp.get('metrics/mAP50(B)'))}/{f4(bp.get('metrics/mAP50-95(B)'))} | {f4(fr.get('metrics/precision(B)'))}/{f4(fr.get('metrics/recall(B)'))}/{f4(fr.get('metrics/mAP50(B)'))}/{f4(fr.get('metrics/mAP50-95(B)'))} |")
    a("")
    a("说明：Ultralytics 自报 val 指标用其自身 conf/NMS 协议，且就是同一人工 val，仅作训练动态诊断，不是本报告主指标；best.pt 按同一 val 的 fitness 选择，有乐观选择偏差，故同时报告 last.pt。两配置自报曲线从 epoch1 起逐项相同（best 代理均为 epoch1，自报 mAP50 .5148；最终 epoch30 自报 .4948），独立评估为 best.pt mAP50 .5719 / last.pt .5535（协议不同，不可直接比自报值）；详见 §3。")
    a("")
    a("## 3. 主结果：val 人工 20 框（IoU≥0.5 贪心匹配；P/R/F1 在 conf≥0.25；mAP50=conf≥0.01 后 101 点 AP50）")
    a("")
    a("| 检测器 | TP | FP（其中重复） | FN | P | R | F1 | mAP50 | conf≥0.25 预测框 | conf≥0.01 框 | 最佳F1阈值(conf→F1) |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    rows_order = [
        ("coco_s", "COCO-s@640 baseline（本轮重算）"),
        ("yolo11n", "YOLO11n@640 baseline（本轮重算）"),
        ("A_best", "Student A best.pt（请求lr0=0.001；实际auto→AdamW 0.002）"),
        ("A_last", "Student A last.pt（epoch30）"),
        ("B_best", "Student B best.pt（A 的重复跑，同指标）"),
        ("B_last", "Student B last.pt（A 的重复跑，同指标）"),
    ]
    for key, label in rows_order:
        b = res[key]
        bf = out["overdetection"][key].get("best_f1_sweep_point") or {}
        bftxt = f"{bf.get('conf')}→{f4(bf.get('f1'))}" if bf else "—"
        a(f"| {label} | {b['tp']} | {b['fp']}（{b['duplicate_fps']}） | {b['fn']} | {f4(b['precision'])} | {f4(b['recall'])} | {f4(b['f1'])} | {f4(b['mAP50'])} | {b['pred_boxes']} | {b['conf001_pred_boxes']} | {bftxt} |")
    a("")
    cmp = out["comparison"]
    db = cmp["deltas_best_vs_coco_s"]
    dp = cmp["deltas_best_vs_prior_student_human_pseudo"]
    a(f"- 最佳学生（按 mAP50）：**{out['best_student_key']}**；vs COCO-s：ΔmAP50={db['mAP50']:+.4f}，ΔP={db['precision']:+.4f}，ΔR={db['recall']:+.4f}，ΔF1={db['f1']:+.4f}，FP 差 {db['fp']:+d}。")
    a(f"- 较强基线 mAP50 = {cmp['baseline_max_mAP50']:.4f}（COCO-s；上轮参考 0.8942）；上轮学生最佳 = {cmp['prior_student_best_mAP50']:.4f}（human+pseudo）；本轮学生最佳 = {float(res[out['best_student_key']]['mAP50']):.4f}。")
    a(f"- vs 上轮 human+pseudo 学生（mAP50 .5441 / P .4286 / R .45 / F1 .439 / FP 12）：ΔmAP50={dp['mAP50']:+.4f}，ΔP={dp['precision']:+.4f}，ΔR={dp['recall']:+.4f}，ΔF1={dp['f1']:+.4f}，FP 差 {dp['fp']:+d} → **仅 mAP50 略高，P/F1/FP 更差，不构成整体改进**。")
    a("- 注：A_best 与 B_best 指标逐项相同（A_last 与 B_last 同）；二者是 optimizer=auto 下的同一有效配置重复跑，不是两个学习率结果（见 §2）。")
    a(f"- 判定规则（预先写定）：仅当最佳学生 mAP50 超过基线且操作点 P≥COCO-s {cmp['baseline_coco_s_precision']:.4f}、FP≤{cmp['baseline_coco_s_fp']} 才记候选；否则负结果/混合。**即使候选也不是验收、不改默认。**")
    a("")
    a("### 上轮基线/学生参考（同一协议、同一 val）")
    a("")
    a("| 项 | TP | FP（重复） | FN | P | R | F1 | mAP50 |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|")
    a("| COCO-s（上轮参考） | 12 | 1（0） | 8 | 0.9231 | 0.6 | 0.7273 | 0.8942 |")
    a("| YOLO11n（上轮参考） | 13 | 0（0） | 7 | 1.0 | 0.65 | 0.7879 | 0.8186 |")
    a("| 上轮 Student human-only best | 14 | 493（7） | 6 | 0.0276 | 0.7 | 0.0531 | 0.0499 |")
    a("| 上轮 Student human+pseudo best | 9 | 12（0） | 11 | 0.4286 | 0.45 | 0.439 | 0.5441 |")
    a("")
    cons = out["baseline_consistency_with_prior_round"]
    a(f"基线重算一致性：COCO-s matches_prior={cons['coco_s']['matches_prior_reference']}（重算 TP/FP/FN {res['coco_s']['tp']}/{res['coco_s']['fp']}/{res['coco_s']['fn']}，mAP50 {f4(res['coco_s']['mAP50'])}）；YOLO11n matches_prior={cons['yolo11n']['matches_prior_reference']}（重算 TP/FP/FN {res['yolo11n']['tp']}/{res['yolo11n']['fp']}/{res['yolo11n']['fn']}，mAP50 {f4(res['yolo11n']['mAP50'])}）。")
    a(f"敏感性 recall（把 #22 人工报的 4 个未标框当作全部漏检：tp/(20+4)，仅参考非主指标）：COCO-s {f4(res['coco_s']['sensitivity_recall_if_reported_missing_all_fn'])}、YOLO11n {f4(res['yolo11n']['sensitivity_recall_if_reported_missing_all_fn'])}、A_best {f4(res['A_best']['sensitivity_recall_if_reported_missing_all_fn'])}、A_last {f4(res['A_last']['sensitivity_recall_if_reported_missing_all_fn'])}、B 同 A。")
    a("")
    a("### 逐图（conf≥0.25）")
    a("")
    a("| 模型 | 图 | GT | 预测 | TP | FP(重复) | FN | P | R | 未匹配GT ids |")
    a("|---|---|---:|---:|---:|---:|---:|---|---|---|")
    for key, label in rows_order:
        for p in res[key]["per_image"]:
            um = ",".join(str(x) for x in p["unmatched_gt_box_ids"]) or "—"
            a(f"| {label.split('（')[0]} | {p['contact_index']} | {p['gt_confirmed_boxes']} | {p['pred_boxes']} | {p['tp']} | {p['fp']}（{p['duplicate_fps']}） | {p['fn']} | {f4(p['precision'])} | {f4(p['recall'])} | {um} |")
    a("")
    a("### 阈值扫描（P/R/F1 @ conf；AP50 不随操作点变）")
    a("")
    ths = [f"{t:.2f}" for t in out["evaluation_protocol"]["threshold_sweep"]]
    a("| conf | COCO-s (TP/FP/FN → P/R/F1) | YOLO11n | A best | A last | B best (=A best) | B last (=A last) |")
    a("|---:|---|---|---|---|---|---|")
    for t in ths:
        cells = []
        for key in ("coco_s", "yolo11n", "A_best", "A_last", "B_best", "B_last"):
            s = res[key]["threshold_sweep"][t]
            cells.append(f"{s['tp']}/{s['fp']}/{s['fn']} → {f4(s['precision'])}/{f4(s['recall'])}/{f4(s['f1'])}")
        a(f"| {t} | " + " | ".join(cells) + " |")
    a("")
    a("## 4. 过检/FP 计数与诊断")
    a("")
    a("| 模型 | conf≥0.25 预测框 | 其中FP | 重复FP | TP | P | conf≥0.01 框 | 逐图预测框 (#14/#22/#25/#45) | 最佳F1点(conf→P/R/F1) |")
    a("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for key, label in [("coco_s", "COCO-s"), ("yolo11n", "YOLO11n"), ("A_best", "A best"), ("A_last", "A last"), ("B_best", "B best"), ("B_last", "B last")]:
        od = out["overdetection"][key]
        pim = "/".join(str(od["per_image_pred_boxes"].get(cid, 0)) for cid in ("#14", "#22", "#25", "#45"))
        bf = od.get("best_f1_sweep_point") or {}
        bftxt = f"{bf.get('conf')}→{f4(bf.get('precision'))}/{f4(bf.get('recall'))}/{f4(bf.get('f1'))}" if bf else "—"
        a(f"| {label} | {od['pred_boxes']} | {od['fp']} | {od['duplicate_fps']} | {od['tp']} | {f4(res[key]['precision'])} | {od['conf001_pred_boxes']} | {pim} | {bftxt} |")
    a("")
    a("- 过检定义：操作点 conf≥0.25 下，预测框总数 - TP = FP；其中与任一 GT IoU≥0.5 但因 GT 已被更高分预测占用/重复的记为重复 FP。逐图预测框可自行对比 COCO-s（#14/#22/#25/#45 = 3/4/2/4）。")
    a("- 本轮过检事实：A_best 在 4 图输出 48 框（conf≥0.25），TP14/FP34（重复2）/FN6，P=0.2917、F1=0.4118；FP 分布 #14=9、#22=4、#25=17、#45=4。把阈值提高到 conf=0.5 时达到最佳 F1：TP11/FP4/FN9 → P=0.7333/R=0.55/F1=0.6286（15 框），仍低于 COCO-s 最佳 F1 .8571（conf0.1：18/4/2，P .8182/R .9/F1 .8571）与 YOLO11n 最佳 F1 .7879。A_last 阈值最佳 F1 .5714（conf0.1：8/0/12，P1.0/R.4）但 AP50 仍仅 .5535。")
    a("")
    a("## 5. 判定与诚实解读")
    a("")
    a(f"- **状态：`{out['status']}`；candidate={str(out['candidate']).lower()}；default_change=False；acceptance=False。** {out['verdict']}")
    a("- 这是单 seed、小 val（20 框/4 图）、选中富框图、非独立、非盲测的 pilot；`best.pt` 在**同一人工 val** 上按 fitness 选出，存在乐观选择偏差，故同时列出 `last.pt`。mAP50 是本报告 20 框上的 AP50，不可与 COCO val mAP 比较。")
    a("- 伪框是 COCO-s 切块教师预测（full+tiles2x2 union），含教师错检/漏检，**不是人工 GT**；人工确认 train 图用人工框覆盖；#36 只确认 box1，missing6 未标；#37 排除。")
    a("- 新增的 11 张 gt=0 空标签背景负例是相对上轮的协议变化；本轮 A_best FP=34 反而高于上轮 human+pseudo 的 12（且 epochs 30 vs 40、伪框来源不同），背景负例的独立影响无法从本轮分离，后续需消融。")
    a("- **optimizer=auto 口径**：Ultralytics 显式忽略请求的 lr0（A 请求 0.001、B 请求 0.01），实际两次都选 AdamW lr0=0.002；A/B 自报逐 epoch 曲线与独立 val 指标全同，权重文件 sha256 不同但属于同一有效配置的重复跑。有效独立配置=1；lr0=0.001 vs 0.01 的对比**并未真正执行**，不能据此得出 lr 敏感性结论。上轮也使用 auto（实际同族优化器），但仍非单变量对比（30 vs 40 epochs、数据扩为 29 图/169 框且含 11 张背景负例、伪框来源不同）。")
    a("- 相对上轮 human+pseudo，首次把伪框换成切块 union 高召回教师并加 11 张零 GT 背景负例：mAP50 仅从 .5441 变到 .5719（+.0278），但 P .4286→.2917、F1 .439→.4118、FP 12→34，**没有整体改善**；不能把本轮当成切块伪框优于 V2 伪框的证据（更多扰动/非单变量）。")
    a("- 更多限制见 JSON `limitations`（逐条）。")
    a("")
    a("## 6. 建议")
    a("")
    for r in out["recommendations"]:
        a(f"- {r}")
    a("")
    a("## 7. 文件")
    a("")
    a("- 脚本：`scripts/container_supervised_pilot2.py`（`--prepare` / `--train A|B` / `--evaluate`；evaluate 可重跑重建报告）")
    a("- 报告：`reports/fusion/container_supervised_pilot2.json` / `reports/fusion/container_supervised_pilot2.md`")
    a(f"- 数据与权重：`{out['files']['tmp_root']}`；dataset=`{out['files']['dataset']}`")
    for k in ("coco_s", "yolo11n"):
        a(f"- 基线权重：`{res[k]['weights']}`")
    for name in ("A", "B"):
        t = out["training"][name]
        a(f"- Student {name}（请求lr0={t['lr0']:g}；实际AdamW {ov['actual_lr0']:g}）：best={t.get('best_pt')}，last={t.get('last_pt')}；runs=`{t.get('save_dir')}`，log=`{out['files']['train_logs'][name]}`")
    a("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Container supervised pilot round 2: tiled teacher pseudo + human boxes")
    ap.add_argument("--prepare", action="store_true", help="build dataset/state under tmp")
    ap.add_argument("--train", choices=["A", "B"], help="train one config")
    ap.add_argument("--evaluate", action="store_true", help="evaluate baselines+students on val human boxes, write reports")
    ap.add_argument("--all", action="store_true", help="prepare + train A + train B + evaluate (sequential)")
    args = ap.parse_args()
    if not (args.prepare or args.train or args.evaluate or args.all):
        ap.print_help()
        return 1
    TMP.mkdir(parents=True, exist_ok=True)
    if args.all:
        stage_prepare()
        stage_train("A")
        stage_train("B")
        stage_evaluate()
        return 0
    if args.prepare:
        stage_prepare()
    if args.train:
        stage_train(args.train)
    if args.evaluate:
        stage_evaluate()
    return 0


if __name__ == "__main__":
    sys.exit(main())

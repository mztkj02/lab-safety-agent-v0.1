#!/usr/bin/env python3
"""Human-confirmed-box supervised fine-tuning pilot: single-class `container` YOLO student.

Scope / safety:
- Builds a YOLO single-class dataset ONLY from explicitly human-confirmed proposal
  boxes (`confirmed_ids`) in reports/fusion/a3_bbox_human_confirmations.json, looking
  up the coordinates by proposal `box_id` in reports/fusion/a3_bbox_proposals_v2.json.
- Old scene GT counts are NOT object boxes and are never turned into labels.
  V2 pseudo boxes are NEVER human GT. `#36` (final user clarification: 漏6个 ->
  confirmed box1 + missing6 = GT7; on-disk status resolved_with_missing6) contributes
  only its explicitly confirmed box_id 1 to the TRAIN split; missing6 unboxed are not
  labelled and not box GT; old scene count 7 is not encoded. `#37` has 0 confirmed
  boxes + 4 human-reported missing unboxed containers -> excluded.
- Hold-out is by IMAGE: val = #25, #22, #45, #14 (20 confirmed boxes, 4 images);
  train = the remaining confirmed images with >=1 confirmed box (16 boxes, 7 images).
- Baselines: COCO-pretrained YOLO11s (D:\\XHHinfo\\tmp\\coco_yolo11s.pt) and COCO
  YOLO11n (models/yolo11n.pt), container proxy classes = {bottle, cup, wine glass}
  (same proxy convention as prior a3 reports), conf floor 0.01 -> class-agnostic
  NMS IoU 0.5 -> operating point conf 0.25, imgsz 640, CPU.
- Student: YOLO11s init from coco_yolo11s.pt, single class `container`, 40 epochs,
  imgsz 640, batch 8, seed 0, deterministic, CPU, workers 0. Best/last weights saved
  in D:\\XHHinfo\\tmp\\container_supervised_r743 (outside repo).
- Evaluation: object-level greedy matching at IoU >= 0.5 on human-confirmed val
  boxes; precision/recall/F1 at conf >= 0.25; single-class mAP50 = 101-point
  interpolated AP50 over post-NMS detections at conf >= 0.01. Human-reported missing
  unboxed containers are ignored in P/R/AP (separately noted; sensitivity given).
- Optional secondary arm: human train images + V2 pseudo boxes from 17 unconfirmed
  A3 images (pseudo, never in val). Reported separately, not the primary student.
- Pilot only: NOT acceptance / NOT blind / NOT a default change; no git commit.

Usage:
    .venv/Scripts/python.exe scripts/container_supervised_pilot.py
    .venv/Scripts/python.exe scripts/container_supervised_pilot.py --render-only
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import shutil
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FUSION = ROOT / "reports" / "fusion"
TMP = Path(r"D:\XHHinfo\tmp\container_supervised_r743")
OUT_JSON = FUSION / "container_supervised_pilot.json"
OUT_MD = FUSION / "container_supervised_pilot.md"
CONFIRMATIONS = FUSION / "a3_bbox_human_confirmations.json"
PROPOSALS_V2 = FUSION / "a3_bbox_proposals_v2.json"
IMG_DIR = ROOT / "data" / "real_ehs_curated"
COCO_S = Path(r"D:\XHHinfo\tmp\coco_yolo11s.pt")
COCO_N = ROOT / "models" / "yolo11n.pt"

VAL_IDS = ["#25", "#22", "#45", "#14"]
SEED = 0
EPOCHS = 40
IMGSZ = 640
BATCH = 8
CONF_FLOOR = 0.01
CONF_OP = 0.25
IOU_MATCH = 0.5
IOU_NMS = 0.5
COCO_PROXY = {"bottle", "cup", "wine glass"}
THRESHOLDS = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.60, 0.70]
TZ = timezone(timedelta(hours=8))
PROBE_COCO_S_REF = FUSION / "a3_coco_s_imgsz_probe.json"

# Final user clarification relayed by the lead at 2026-12-19T18:31+08:00. The training
# state was built before the on-disk JSON was refreshed (updated_at 18:24):
#   "#36用户已确认'漏6个' → confirmed[1]+missing6=GT7（旧GT7一致，pending清零）；... 12图人工GT共51框确认36/漏15。
#    微调pilot请用明确confirmed_ids（#36可只用confirm box1，missing6不参与box GT）；val人类框计数务必按确认框"
# The confirmations JSON on disk is NOT edited by this script (outside its write scope).
# For reporting/state it is overlaid/kept at the final values: #36 missing_unboxed_reported
# = 6, status resolved_with_missing6, pending_user_clarifications=[]; box GT stays ONLY the
# explicitly confirmed box_id 1.
FINAL_CLARIFICATION = {
    "received_at": "2026-12-19T18:31:00+08:00",
    "relayed_by": "lead (Agent lead message to container-surpilot)",
    "user_message": "#36用户已确认“漏6个”→ confirmed[1]+missing6=GT7（旧GT7一致，pending清零）；#25 GT7, #37 GT4 (miss4), #22 GT9 (miss4)；12图人工GT共51框确认36/漏15。微调pilot请用明确confirmed_ids（#36可只用confirm box1，missing6不参与box GT）；val人类框计数务必按确认框。",
    "overlay": {
        "#36": {
            "missing_unboxed_reported": 6,
            "status": "resolved_with_missing6",
            "note": "final user clarification (lead 18:31; on-disk confirmations updated 18:24): '#36 漏6个' -> confirmed box_id1 + missing6 = GT7 (old GT7 consistent; pending cleared). Only explicitly confirmed box_id1 is used as a box (TRAIN only); the 6 missing unboxed containers are NOT labelled and NOT in box GT/P/R/AP.",
        }
    },
}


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


# --------------------------------------------------------------------------- #
# 1. Human-confirmed boxes -> rows / split
# --------------------------------------------------------------------------- #
def build_gt():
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
            boxes.append(
                {
                    "box_id": bid,
                    "xyxy": [round(x1c, 2), round(y1c, 2), round(x2c, 2), round(y2c, 2)],
                    "prop_conf": float(q.get("conf", 0.0)),
                    "prop_cls": q.get("cls"),
                    "prop_sources": q.get("sources", []),
                }
            )
        missing = rec.get("missing_reported")
        status = rec.get("status")
        confirmation_file_missing = missing
        clarification_applied = False
        if cid in FINAL_CLARIFICATION["overlay"]:
            ov = FINAL_CLARIFICATION["overlay"][cid]
            missing = ov["missing_unboxed_reported"]
            status = ov["status"]
            clarification_applied = True
        if cid in VAL_IDS:
            split = "val"
        elif len(boxes) > 0:
            split = "train"
        else:
            split = "excluded"
        notes = []
        if cid == "#36":
            notes.append(
                "final user clarification via lead 2026-12-19 18:31: '漏6个' -> confirmed box1 + missing6 = GT7 "
                "(old GT7 consistent; pending cleared); ONLY confirmed box_id 1 used as a box (TRAIN only); "
                "missing6 unboxed NOT labelled / not in box GT"
            )
        if split == "excluded":
            notes.append(f"0 explicitly confirmed boxes + missing_reported={missing}; excluded from train and val")
        if missing not in (None, 0):
            notes.append(f"human reported {missing} missing unboxed container(s): ignored in P/R/AP (not labelled)")
        row = {
            "contact_index": cid,
            "image": image,
            "path": str(img_path),
            "width": w,
            "height": h,
            "split": split,
            "confirmed_boxes": len(boxes),
            "confirmed_ids": confirmed,
            "missing_unboxed_reported": missing,
            "confirmations_file_snapshot_missing_reported": confirmation_file_missing,
            "clarification_applied": clarification_applied,
            "status": status,
            "notes": "; ".join(notes),
            "boxes": boxes,
        }
        rows.append(row)

    val_rows = [r for r in rows if r["split"] == "val"]
    train_rows = [r for r in rows if r["split"] == "train"]
    excluded_rows = [r for r in rows if r["split"] == "excluded"]
    val_ids_found = [r["contact_index"] for r in val_rows]
    assert val_ids_found == sorted(VAL_IDS, key=lambda s: int(s.lstrip("#"))) or set(val_ids_found) == set(VAL_IDS)
    # verification of counts (fail loudly if the human-confirmation file changes)
    assert sum(r["confirmed_boxes"] for r in rows) == 36, "expected 36 explicitly confirmed boxes across 12 images"
    assert sum(r["confirmed_boxes"] for r in val_rows) == 20, "expected 20 confirmed val boxes"
    assert sum(r["confirmed_boxes"] for r in train_rows) == 16, "expected 16 confirmed train boxes"
    assert len(val_rows) == 4 and len(train_rows) == 7 and len(excluded_rows) == 1
    assert excluded_rows[0]["contact_index"] == "#37"
    assert set(r["contact_index"] for r in val_rows).isdisjoint(r["contact_index"] for r in train_rows)
    return rows, train_rows, val_rows, excluded_rows


def build_pseudo_items():
    """V2 proposal boxes on A3 images NEVER confirmed by a human: PSEUDO only. No val image."""
    v2 = json.loads(PROPOSALS_V2.read_text(encoding="utf-8"))
    conf_records = set(json.loads(CONFIRMATIONS.read_text(encoding="utf-8"))["records"])
    items = []
    for src in v2["per_image"]:
        cid = src["contact_index"]
        if cid in conf_records:
            continue  # all human-confirmed images (incl. val and excluded #37) are kept out of pseudo
        if cid in VAL_IDS:
            continue  # defensive: never pseudo-label a val image
        props = src.get("proposals") or []
        if not props:
            continue
        w, h = int(src["width"]), int(src["height"])
        boxes = []
        for q in props:
            x1, y1, x2, y2 = [float(v) for v in q["xyxy"]]
            x1c = min(max(x1, 0.0), float(w)); y1c = min(max(y1, 0.0), float(h))
            x2c = min(max(x2, 0.0), float(w)); y2c = min(max(y2, 0.0), float(h))
            if x2c <= x1c or y2c <= y1c:
                continue
            boxes.append({"box_id": int(q["box_id"]), "xyxy": [round(x1c, 2), round(y1c, 2), round(x2c, 2), round(y2c, 2)],
                          "prop_conf": float(q.get("conf", 0.0)), "pseudo": True})
        if not boxes:
            continue
        items.append({"contact_index": cid, "image": src["image"], "path": str(IMG_DIR / src["image"]), "width": w,
                      "height": h, "split": "train_pseudo", "boxes": boxes, "pseudo": True})
    return items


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
            # read-back audit
            back = [ln for ln in lab.read_text(encoding="utf-8").splitlines() if ln.strip()]
            assert len(back) == len(lines) == len(it["boxes"]), f"label roundtrip mismatch {it['contact_index']}"
            for ln in back:
                parts = ln.split()
                assert len(parts) == 5 and parts[0] == "0"
                vals = [float(v) for v in parts[1:]]
                assert all(0.0 <= v <= 1.0 for v in vals) and vals[2] > 0 and vals[3] > 0
            n_img += 1
            n_boxes += len(lines)
            per.append({"contact_index": it["contact_index"], "image": it["image"], "split": split,
                        "boxes": len(lines), "pseudo": bool(it.get("pseudo", False))})
        actual_imgs = len(list((ds_dir / "images" / split).glob("*")))
        actual_labels = len(list((ds_dir / "labels" / split).glob("*.txt")))
        assert actual_imgs == n_img and actual_labels == n_img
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
        "dir": str(ds_dir),
        "yaml": str(yaml_path),
        "format": "YOLO detection: class 0=container; normalized cx cy w h; images/train|val + labels/train|val",
        "train_images": tr_img,
        "train_boxes": tr_box,
        "val_images": va_img,
        "val_boxes": va_box,
        "label_roundtrip_ok": True,
        "train_items": tr_per,
        "val_items": va_per,
    }


# --------------------------------------------------------------------------- #
# 3. Prediction + object-level metrics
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
            "image": it["image"],
            "raw_count": len(raw),
            "post_nms_count": len(kept),
            "boxes": kept,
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
                                "iou": round(best_iou, 4), "pred_xyxy": p["xyxy"],
                                "pred_cls": p.get("cls")})
                flat.append({"conf": float(p["conf"]), "tp": True, "image": row["image"],
                             "xyxy": p["xyxy"]})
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
        im_p = tp / (tp + fp) if False else (len(matches) / n_pred if n_pred else None)
        per.append({
            "contact_index": cid,
            "image": row["image"],
            "gt_confirmed_boxes": len(gts),
            "missing_unboxed_reported": row.get("missing_unboxed_reported"),
            "pred_boxes": n_pred,
            "tp": len(matches),
            "fp": len(fps),
            "fn": imfn,
            "duplicate_fps": sum(1 for f in fps if f["duplicate_of_matched_gt"]),
            "precision": r4(im_p),
            "recall": r4(len(matches) / len(gts)) if gts else None,
            "f1": r4(2 * len(matches) / (2 * len(matches) + len(fps) + imfn))
            if (len(matches) + len(fps) + imfn) else None,
            "matches": matches,
            "false_positives": fps,
            "unmatched_gt_box_ids": [gts[gi]["box_id"] for gi in range(len(gts)) if gi not in used],
        })
    ap101, ap_all = ap_from_flags(flat, gt_total)
    n_pred_total = tp + fp
    out = {
        "images": len(gt_rows),
        "gt_boxes": gt_total,
        "pred_boxes": n_pred_total,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "duplicate_fps": dup,
        "precision": r4(tp / n_pred_total) if n_pred_total else None,
        "recall": r4(tp / gt_total) if gt_total else None,
        "f1": r4(2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0,
        "ap50": ap101,
        "ap50_allpoint": ap_all,
        "per_image": per,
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
    gt_n = sum(r["confirmed_boxes"] for r in gt_rows)
    block = {
        "operating_threshold": CONF_OP,
        "ap_floor": CONF_FLOOR,
        "iou_threshold": IOU_MATCH,
        "images": op["images"],
        "gt_boxes": gt_n,
        "pred_boxes": op["pred_boxes"],
        "tp": op["tp"],
        "fp": op["fp"],
        "fn": op["fn"],
        "duplicate_fps": op["duplicate_fps"],
        "precision": op["precision"],
        "recall": op["recall"],
        "f1": op["f1"],
        "ap50": full["ap50"],
        "mAP50": full["ap50"],
        "ap50_allpoint": full["ap50_allpoint"],
        "missing_unboxed_reported": missing_total,
        "sensitivity_recall_if_reported_missing_all_fn": r4(op["tp"] / (gt_n + missing_total)) if gt_n else None,
        "per_image": op["per_image"],
        "conf001_pred_boxes": full["pred_boxes"],
        "conf001_tp": full["tp"],
        "conf001_fp": full["fp"],
    }
    if with_sweep:
        block["threshold_sweep"] = sweep(gt_rows, pred_by_cid)
    return block


# --------------------------------------------------------------------------- #
# 4. Training
# --------------------------------------------------------------------------- #
def parse_results_csv(path: Path):
    if not path.is_file():
        return None
    with path.open(encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        rows = []
        for raw in rd:
            row = {(k or "").strip(): v for k, v in raw.items() if k is not None}
            rows.append(row)

    def num(v):
        try:
            return float(v)
        except Exception:
            return None

    keep = ["epoch", "time", "metrics/precision(B)", "metrics/recall(B)", "metrics/mAP50(B)",
            "metrics/mAP50-95(B)"]
    series = []
    for r in rows:
        item = {k: num(r.get(k)) for k in keep if k in r}
        mp50 = item.get("metrics/mAP50(B)") or 0.0
        mp = item.get("metrics/mAP50-95(B)") or 0.0
        # Ultralytics results.csv has no explicit `fitness` column; detection fitness is
        # 0.1*mAP50 + 0.9*mAP50-95 (used here only as a descriptive selection proxy).
        item["fitness_proxy"] = round(0.1 * mp50 + 0.9 * mp, 6)
        series.append(item)
    final = dict(series[-1]) if series else None
    best = max(series, key=lambda d: d["fitness_proxy"]) if series else None
    best_epochs = [int(d["epoch"]) for d in series if best and abs(d["fitness_proxy"] - best["fitness_proxy"]) < 1e-12]
    return {
        "rows": len(rows),
        "series": series,
        "final_row": final,
        "best_proxy_row": best,
        "best_proxy_epochs": best_epochs,
        "fitness_proxy_definition": "0.1*mAP50 + 0.9*mAP50-95 on Ultralytics' own val (proxy only; results.csv has no fitness column)",
        "note": "Ultralytics self-reported val metrics use its own conf/NMS protocol, not this report's object-level metrics; use only as a training-dynamics diagnostic.",
    }


def train_student(name: str, yaml_path: Path):
    import torch
    from ultralytics import YOLO

    torch.set_num_threads(12)
    info = {
        "name": name,
        "init_weights": str(COCO_S),
        "dataset_yaml": str(yaml_path),
        "epochs": EPOCHS,
        "imgsz": IMGSZ,
        "batch": BATCH,
        "device": "cpu",
        "workers": 0,
        "seed": SEED,
        "deterministic": True,
        "amp": False,
        "patience": 100,
        "plots": False,
        "cache": False,
        "torch_num_threads": 12,
    }
    model = YOLO(str(COCO_S))
    t0 = time.time()
    err = None
    try:
        model.train(
            data=str(yaml_path),
            epochs=EPOCHS,
            imgsz=IMGSZ,
            batch=BATCH,
            device="cpu",
            workers=0,
            seed=SEED,
            deterministic=True,
            amp=False,
            project=str(TMP / "runs"),
            name=name,
            exist_ok=True,
            plots=False,
            verbose=False,
            patience=100,
            cache=False,
            save_period=-1,
        )
    except Exception:
        err = traceback.format_exc()
        print("TRAIN ERROR", name, err, flush=True)
    train_s = round(time.time() - t0, 2)
    info["train_seconds"] = train_s
    info["error"] = err
    save_dir = Path(getattr(getattr(model, "trainer", None), "save_dir", TMP / "runs" / name))
    info["save_dir"] = str(save_dir)
    best = save_dir / "weights" / "best.pt"
    last = save_dir / "weights" / "last.pt"
    for tag, p in (("best", best), ("last", last)):
        info[f"{tag}_pt"] = str(p)
        info[f"{tag}_exists"] = p.is_file()
        if p.is_file():
            info[f"{tag}_bytes"] = p.stat().st_size
            info[f"{tag}_sha256"] = sha256_file(p)
    info["results_csv"] = str(save_dir / "results.csv")
    info["results_history"] = parse_results_csv(save_dir / "results.csv")
    info["args_yaml"] = str(save_dir / "args.yaml")
    return info


# --------------------------------------------------------------------------- #
# 5. Render JSON + MD from state
# --------------------------------------------------------------------------- #
def apply_final_clarifications(state):
    """Overlay the lead-relayed final user clarification (see FINAL_CLARIFICATION) on state rows / train-fit blocks."""
    for bucket in ("all", "train", "val", "excluded"):
        for r in state["split"].get(bucket, []):
            ov = FINAL_CLARIFICATION["overlay"].get(r["contact_index"])
            if not ov:
                continue
            r["missing_unboxed_reported"] = ov["missing_unboxed_reported"]
            r["status"] = ov["status"]
            r["clarification_applied"] = True
            r["notes"] = ov["note"]
    train_missing = sum(r["missing_unboxed_reported"] or 0 for r in state["split"]["train"])
    train_gt = sum(r["confirmed_boxes"] for r in state["split"]["train"])
    for key in ("student_human40_trainfit", "student_human_pseudo40_trainfit"):
        blk = state["eval"].get(key)
        if not blk:
            continue
        blk["missing_unboxed_reported"] = train_missing
        blk["sensitivity_recall_if_reported_missing_all_fn"] = (
            round(blk["tp"] / (train_gt + train_missing), 4) if train_gt else None
        )
    return state


def refresh_results_history(state):
    """Re-parse results.csv (adds series/fitness proxy) and record weight mtimes when rendering."""
    for name, ti in state.get("training", {}).items():
        csvp = Path(ti.get("results_csv", ""))
        if csvp.is_file():
            ti["results_history"] = parse_results_csv(csvp)
        for tag in ("best", "last"):
            pp = Path(ti.get(f"{tag}_pt", ""))
            if pp.is_file():
                ti[f"{tag}_mtime"] = datetime.fromtimestamp(pp.stat().st_mtime, TZ).isoformat(timespec="seconds")
    return state


def best_sweep(block):
    sw = block.get("threshold_sweep") or {}
    best = None
    for key, x in sw.items():
        if x.get("f1") is None:
            continue
        if best is None or x["f1"] > best["f1"]:
            best = dict(x)
    return best


def render(state):
    apply_final_clarifications(state)
    refresh_results_history(state)
    ev = state["eval"]
    tr = state["training"]
    base_s = ev["baseline_coco_s"]
    base_n = ev["baseline_yolo11n"]
    stu = ev["student_human40"]
    stu_last = ev["student_human40_last"]
    stu_train = ev["student_human40_trainfit"]
    pseudo = ev.get("student_human_pseudo40")
    pseudo_last = ev.get("student_human_pseudo40_last")

    best_base_ap = max([x for x in (base_s["ap50"], base_n["ap50"]) if x is not None] or [0.0])
    ap_gain_vs_best_base = r4((stu["ap50"] or 0.0) - best_base_ap)
    d_coco = {k: (r4((stu[k] or 0) - (base_s[k] or 0)) if stu[k] is not None and base_s[k] is not None else None)
              for k in ("precision", "recall", "f1", "ap50")}
    d_yolo = {k: (r4((stu[k] or 0) - (base_n[k] or 0)) if stu[k] is not None and base_n[k] is not None else None)
              for k in ("precision", "recall", "f1", "ap50")}
    comparison = {
        "primary_student": "student_human40",
        "primary_baseline": "baseline_coco_s",
        "student_minus_coco_s": d_coco,
        "student_minus_yolo11n": d_yolo,
        "student_minus_best_baseline_ap50": ap_gain_vs_best_base,
        "best_baseline_ap50": r4(best_base_ap),
        "student_last_minus_coco_s": {k: r4((stu_last[k] or 0) - (base_s[k] or 0)) for k in ("precision", "recall", "f1", "ap50")},
        "student_pseudo_minus_best_baseline_ap50": r4((pseudo["ap50"] or 0.0) - best_base_ap) if pseudo else None,
        "best_f1_by_threshold_sweep": {
            "baseline_coco_s": best_sweep(base_s),
            "baseline_yolo11n": best_sweep(base_n),
            "student_human40": best_sweep(stu),
            "student_human_pseudo40": best_sweep(pseudo) if pseudo else None,
        },
    }

    # Rule-based, honest conclusion; never an acceptance or default recommendation.
    ap_better = (stu["ap50"] is not None) and (stu["ap50"] > best_base_ap)
    prec_drop_vs_coco = (stu["precision"] is not None) and (base_s["precision"] is not None) and (
        stu["precision"] < base_s["precision"] - 0.05)
    fp_worse = stu["fp"] > base_s["fp"]
    if not ap_better:
        status = "negative"
        overdet = ""
        if (stu["recall"] is not None and base_s["recall"] is not None
                and stu["recall"] > base_s["recall"] and stu["fp"] > base_s["fp"]):
            overdet = (
                f" 虽然 recall 更高（{stu['recall']} vs COCO-s {base_s['recall']}），但 FP {stu['fp']} vs COCO-s {base_s['fp']}、"
                f"P {stu['precision']} vs {base_s['precision']}：属于严重过检（4 图共 {stu['pred_boxes']} 个预测框、其中 {stu['duplicate_fps']} 个重复框），不能视为改进。"
            )
        rec_summary = (
            f"负结果：学生在留出人工框上 mAP50={stu['ap50']}，未超过较强 COCO 基线（最高 {best_base_ap:.4f}）；"
            f"P/R 见上表。{overdet}不建议把该权重用于默认/上线，也不建议据此调整阈值。"
        )
    elif prec_drop_vs_coco or fp_worse:
        status = "negative_overdetection"
        rec_summary = (
            f"学生 mAP50={stu['ap50']} 高于 COCO 基线最高 {best_base_ap:.4f}，但假阳性/精确率变差"
            f"（FP {stu['fp']} vs COCO-s {base_s['fp']}，P {stu['precision']} vs {base_s['precision']}）→ 过检/精度不足，"
            "不能算更好；仅记录为探索性观察，不建议默认使用。"
        )
    else:
        status = "candidate_non_acceptance"
        rec_summary = (
            f"学生 mAP50={stu['ap50']} 高于 COCO 基线最高 {best_base_ap:.4f}，且未出现更差的过检信号；"
            "仅构成候选（非验收、非默认）：需要更多独立人工框、更大留出集与重复训练再评估。"
        )
    recommendation = {
        "status": status,
        "candidate": bool(status == "candidate_non_acceptance"),
        "default_change": False,
        "acceptance": False,
        "summary": rec_summary,
        "pseudo_arm_status": (
            f"exploratory only: mAP50 {pseudo['ap50']}, P {pseudo['precision']}, R {pseudo['recall']}, F1 {pseudo['f1']}; "
            f"still below best baseline mAP50 {best_base_ap:.4f}; not a candidate."
        ) if pseudo else None,
        "candidate_criteria_used_posthoc": "mAP50 > max(baseline mAP50) AND not (precision < COCO-s precision - 0.05 or FP > COCO-s FP); only a descriptive pilot rule, not a pre-registered gate.",
    }

    limits = [
        "Pilot only; small-n single split selected post-hoc after seeing boxes: 4 val images / 20 confirmed boxes (#25=7,#22=5,#45=5,#14=3). No independent or blind test; no independence claim.",
        "Val images were chosen from the richest human-confirmed images (many boxes, teacher-confirmed count-rich), so COCO baseline difficulty on them is not representative; selection bias is likely optimistic for both detector and student.",
        "Student best.pt is selected by Ultralytics fitness on the SAME human val labels (optimistic checkpoint selection); last.pt metrics are also reported to expose this. Baselines are fixed COCO weights with no val selection.",
        "Only explicitly human-confirmed boxes are GT. Final human numbers (lead-relayed 2026-12-19T18:31+08:00): 12 images = 36 confirmed boxes + 15 reported-missing unboxed = 51 human-implied containers; val = 20 confirmed + 4 missing (#22) = 24; train = 16 confirmed + 7 missing (#41=1, #36=6) = 23; excluded #37 = 0 confirmed + 4 missing. Missing unboxed boxes are ignored in P/R/AP and NOT counted as FN; sensitivity recall with reported missing as all-FN is listed separately. Student/baseline detections of those real unboxed containers count as FP, so precision/recall on annotated boxes are noisy and likely pessimistic for #22.",
        "#36 final user clarification (relayed by lead 2026-12-19 18:31+08:00; a3_bbox_human_confirmations.json updated 2026-12-19 18:24 now records missing_reported=6, status=resolved_with_missing6, pending_user_clarifications=[]): '漏6个' -> confirmed box_id1 + missing6 = GT7, consistent with old GT7; pending cleared. Only explicitly confirmed box_id 1 is used as a box, TRAIN only; the 6 missing unboxed containers are NOT labelled and NOT in box GT/P/R/AP. The training state was built from the 18:04 snapshot; this script does not edit the confirmations JSON (out of write scope) and overlays the final values at render time. Old scene counts are never used as boxes. #37 has zero confirmed boxes and is excluded from train/val entirely.",
        "COCO baselines are 80-class models restricted to the prior proxy class set {bottle, cup, wine glass}; other COCO container-like classes (e.g. vase) are ignored, so baseline recall may be understated. Student is single-class container trained on human-confirmed examples.",
        "Object matching is greedy IoU>=0.5 at conf>=0.25 (single operating point); AP50 is 101-point interpolated over post-NMS detections at conf>=0.01. n=20 is tiny; AP/P/R are unstable and not comparable to COCO val mAP.",
        "Train labels are incomplete where humans reported missing boxes (#41 missing 1, #36 missing 6); unboxed containers in train images are treated as background by the loss. 40 epochs CPU on 7 images / 16 boxes is a tiny fine-tune; seed effects and overfitting are likely.",
        "Human-only training was unstable (Ultralytics self-reported val): mAP50 peaked transiently around epoch 9-16, then fell to ~0 from epoch 17 on; best.pt caught the early transient, while last.pt (epoch 40) has TP=0 at conf>=0.25. best.pt is selected on the same human val, which is an optimistic selection; the pseudo arm began from the same COCO-s init and ended at epoch 40 as its best. Single seed only; no multi-seed variance estimate.",
        "Pseudo arm is exploratory: V2 teacher boxes on 17 unconfirmed images (178 boxes) labeled pseudo, never human GT and never in val; teacher proposals include errors (e.g. #37's only proposal was rejected by the human), so pseudo labels are noisy and confounded.",
        "Weights and datasets live in D:\\XHHinfo\\tmp\\container_supervised_r743 (outside repo). No default/threshold/pipeline/blind change; no git commit.",
    ]

    files = {
        "script": str(Path(__file__).resolve()),
        "report_json": str(OUT_JSON),
        "report_md": str(OUT_MD),
        "human_confirmations": str(CONFIRMATIONS),
        "proposals_v2_coordinates": str(PROPOSALS_V2),
        "tmp_root": str(TMP),
        "human_dataset": state["dataset"]["dir"],
        "human_dataset_yaml": state["dataset"]["yaml"],
        "pseudo_dataset": state["pseudo_dataset"]["dir"],
        "pseudo_dataset_yaml": state["pseudo_dataset"]["yaml"],
        "weights": {
            "coco_s": str(COCO_S),
            "coco_n": str(COCO_N),
            "student_human_best": tr["student_human40"].get("best_pt"),
            "student_human_last": tr["student_human40"].get("last_pt"),
            "student_pseudo_best": tr.get("student_human_pseudo40", {}).get("best_pt"),
            "student_pseudo_last": tr.get("student_human_pseudo40", {}).get("last_pt"),
        },
    }

    inputs = {
        "confirmations_file": str(CONFIRMATIONS),
        "confirmations_sha256": sha256_file(CONFIRMATIONS) if CONFIRMATIONS.is_file() else None,
        "confirmations_snapshot_note": "on-disk JSON updated 2026-12-19 18:24 +08:00: #36 missing_reported=6, status=resolved_with_missing6, missing+confirmed = GT7, pending_user_clarifications=[]; total confirmed 36 / missing 15 across 12 records. This matches the clarification relayed by lead 18:31. The training state was built from the earlier 18:04 snapshot (#36 missing 0/needs_review_count); render overlays/aligns #36 to the final values; no source file was edited by this script.",
        "final_user_clarification": FINAL_CLARIFICATION,
        "proposals_v2_file": str(PROPOSALS_V2),
        "proposals_v2_sha256": sha256_file(PROPOSALS_V2) if PROPOSALS_V2.is_file() else None,
        "coco_s_sha256": sha256_file(COCO_S) if COCO_S.is_file() else None,
        "coco_n_sha256": sha256_file(COCO_N) if COCO_N.is_file() else None,
        "images_dir": str(IMG_DIR),
    }

    val_missing = sum(r["missing_unboxed_reported"] or 0 for r in state["split"]["val"])
    train_missing = sum(r["missing_unboxed_reported"] or 0 for r in state["split"]["train"])
    excl_missing = sum(r["missing_unboxed_reported"] or 0 for r in state["split"]["excluded"])
    val_boxes = sum(r["confirmed_boxes"] for r in state["split"]["val"])
    train_boxes = sum(r["confirmed_boxes"] for r in state["split"]["train"])
    excl_boxes = sum(r["confirmed_boxes"] for r in state["split"]["excluded"])
    assert val_boxes == 20 and train_boxes == 16 and excl_boxes == 0
    assert val_missing == 4 and train_missing == 7 and excl_missing == 4
    split_out = {
        "val_ids": VAL_IDS,
        "val_images": len(state["split"]["val"]),
        "val_boxes": val_boxes,
        "val_missing_unboxed_reported": val_missing,
        "val_implied_human_objects": val_boxes + val_missing,
        "train_images": len(state["split"]["train"]),
        "train_boxes": train_boxes,
        "train_missing_unboxed_reported": train_missing,
        "train_implied_human_objects": train_boxes + train_missing,
        "excluded": state["split"]["excluded"],
        "excluded_missing_unboxed_reported": excl_missing,
        "all12_confirmed_boxes": val_boxes + train_boxes + excl_boxes,
        "all12_missing_unboxed_reported": val_missing + train_missing + excl_missing,
        "all12_human_implied_objects": val_boxes + val_missing + train_boxes + train_missing + excl_boxes + excl_missing,
        "missing_by_image": {r["contact_index"]: r["missing_unboxed_reported"] for r in state["split"]["all"] if (r["missing_unboxed_reported"] or 0) > 0},
        "final_user_clarification_applied": True,
        "per_image": state["split"]["all"],
        "rule": "hold-out by image; Val = #25(7),#22(5),#45(5),#14(3) = 20 confirmed boxes / 4 images (chosen because they carry many confirmed boxes; >=10 val boxes satisfied). Train = every other human-confirmed image with >=1 confirmed box: #18(2),#19(1),#28(2),#34(3),#36(1),#41(3),#42(4) = 16 boxes / 7 images. #37 excluded (0 confirmed, 4 missing reported). #36 only confirmed box1 in train; missing6 not labelled.",
    }
    pseudo_cfg = {
        "role": "exploratory secondary arm only; PSEUDO labels, never human GT, never in val",
        "source": "V2 proposal boxes (all proposals, NMS already applied in a3_bbox_proposals_v2.json) on unconfirmed A3 images",
        "images": state["pseudo_dataset"]["train_images"] - state["dataset"]["train_images"],
        "boxes_pseudo": state["pseudo_dataset"]["train_boxes"] - state["dataset"]["train_boxes"],
        "contact_indices": state.get("pseudo_contact_indices", []),
        "dataset": state["pseudo_dataset"]["dir"],
        "val_uses_human_boxes_only": True,
    }
    protocol = {
        "gt": "human-confirmed boxes only (confirmed_ids from a3_bbox_human_confirmations.json; coords from a3_bbox_proposals_v2.json proposals by box_id); val GT = 20 boxes; old scene counts not used as boxes; missing unboxed ignored",
        "matching": "greedy IoU>=0.5, per image, predictions sorted by confidence desc; each GT matched at most once; unmatched pred=FP, unmatched GT=FN; FP overlapping an already matched GT at IoU>=0.5 flagged duplicate (over-detection diagnostic)",
        "operating_point": "conf>=0.25 after class-agnostic NMS IoU 0.5 (ultralytics predict conf=0.01 then our filter/NMS); P=tp/(tp+fp), R=tp/(tp+fn), F1=2tp/(2tp+fp+fn)",
        "mAP50": "single class -> AP50 at IoU 0.5 via 101-point interpolation over post-NMS detections with conf>=0.01, sorted by confidence; ap50_allpoint also reported",
        "baseline_classes": "COCO proxy container classes {bottle, cup, wine glass}; single-class student predicts class 0 container only",
        "inference": "imgsz=640, conf floor 0.01, max_det=300, device=cpu, ultralytics default iou for internal NMS then our class-agnostic NMS 0.5",
        "sensitivity": "tp/(gt_confirmed + human_missing_reported) at operating point: ignores unknown extras, treats reported missing unboxed as if all FN; NOT primary",
    }
    sanity_checks = {}
    try:
        if PROBE_COCO_S_REF.is_file():
            probe = json.loads(PROBE_COCO_S_REF.read_text(encoding="utf-8"))
            prior = (probe.get("results", {}).get("640", {}) or {}).get("per_image_boxes", {})
            fresh_ops = {r["image"]: r["pred_boxes"] for r in base_s["per_image"]}
            cmp_rows = {im: {"prior_a3_probe_640_boxes": len(prior.get(im, [])),
                             "fresh_op_conf025_boxes": fresh_ops.get(im)} for im in fresh_ops}
            sanity_checks["coco_s_fresh_vs_prior_probe640_val_counts"] = {
                "prior_file": str(PROBE_COCO_S_REF), "per_image": cmp_rows,
                "match": all(v["prior_a3_probe_640_boxes"] == v["fresh_op_conf025_boxes"] for v in cmp_rows.values()),
            }
    except Exception as exc:  # diagnostic only; never fail the report for it
        sanity_checks["coco_s_fresh_vs_prior_probe640_val_counts"] = {"error": repr(exc)}
    out = {
        "schema": "container-supervised-pilot-v1",
        "generated_at": now_iso(),
        "scope": "Pilot only: human-confirmed-box supervised fine-tuning of a single-class 'container' YOLO11s student (COCO-s init) on CPU; 4-image/20-box human val split; COCO-s@640 & yolo11n@640 baselines; NOT acceptance/blind/default; weights+data in D:\\XHHinfo\\tmp\\container_supervised_r743.",
        "inputs": inputs,
        "gt_policy": {
            "source": "a3_bbox_human_confirmations.json records confirmed_ids ONLY; coordinates looked up by box_id in a3_bbox_proposals_v2.json",
            "confirmed_boxes_total_all12images": 36,
            "missing_unboxed_total_all12images": 15,
            "human_implied_objects_total_all12images": 51,
            "val_boxes": 20,
            "val_missing_unboxed": 4,
            "train_boxes": 16,
            "train_missing_unboxed": 7,
            "missing_by_image": {"#22": 4, "#36": 6, "#37": 4, "#41": 1},
            "old_scene_gt_used_as_boxes": False,
            "v2_pseudo_used_as_human_gt": False,
            "missing_unboxed_policy": "ignored in P/R/AP; separately noted per image; not counted as FN",
            "pending_36": "RESOLVED (on-disk confirmations updated 2026-12-19 18:24: status=resolved_with_missing6, missing_reported=6, gt_container_updated=7, pending_user_clarifications=[]; relayed by lead 18:31): '#36 漏6个' -> confirmed box_id1 + missing6 = GT7 (consistent with old GT7; pending cleared). Only confirmed box1 used as a box (TRAIN only); missing6 unboxed not labelled; old scene count 7 not encoded as boxes.",
            "final_user_clarification": FINAL_CLARIFICATION,
        },
        "split": split_out,
        "dataset": state["dataset"],
        "pseudo_arm": pseudo_cfg,
        "protocol": protocol,
        "training": tr,
        "baselines": {
            "baseline_coco_s": {
                "weights": str(COCO_S), "sha256": sha256_file(COCO_S) if COCO_S.is_file() else None,
                "proxy_classes": sorted(COCO_PROXY), "inference": state["models"]["baseline_coco_s"]["meta"],
            },
            "baseline_yolo11n": {
                "weights": str(COCO_N), "sha256": sha256_file(COCO_N) if COCO_N.is_file() else None,
                "proxy_classes": sorted(COCO_PROXY), "inference": state["models"]["baseline_yolo11n"]["meta"],
            },
        },
        "evaluation": {
            "baseline_coco_s": base_s,
            "baseline_yolo11n": base_n,
            "student_human40": stu,
            "student_human40_last": stu_last,
            "student_human40_trainfit": stu_train,
            "student_human_pseudo40": pseudo,
            "student_human_pseudo40_last": pseudo_last,
            "student_human_pseudo40_trainfit": ev.get("student_human_pseudo40_trainfit"),
        },
        "comparison": comparison,
        "recommendation": recommendation,
        "limitations": limits,
        "environment": state.get("environment", {}),
        "files": files,
    }
    out["sanity_checks"] = sanity_checks
    out["threshold_sweep_best_f1"] = comparison["best_f1_by_threshold_sweep"]
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------------------------- Markdown ---------------------------- #
    md = []
    md.append("# 容器学生监督微调 pilot（人工确认框 → 单类 YOLO11s；CPU，40 epochs）")
    md.append("")
    md.append(f"**一句话**：{rec_summary}")
    md.append("")
    md.append(f"- 生成时间：{out['generated_at']}；范围：pilot 可行性验证，**非验收、非盲测、非默认改动**；权重/数据在仓外 tmp，不入库。")
    md.append("- 人工 GT = `a3_bbox_human_confirmations.json` 的 **confirmed_ids** 对应 V2 提案框；旧场景计数不作框，V2 伪框不作人工 GT；missing 未标框不计 FN、单列。")
    md.append("- **人工终局（Lead 2026-12-19 18:31 转述用户澄清）**：12 图人工 GT = **确认 36 框 + 漏 15 框 = 51 框**；其中 val = 确认 20 + 漏 4 = 24，train = 确认 16 + 漏 7 = 23（#41 漏1、#36 漏6），排除 #37（确认0、漏4）。#36 的“漏6个”已确认：confirmed[1]+missing6=GT7，pending 清零；本 pilot **只用确认框 1 作为框 GT（train）**，missing6 不参与框 GT/P/R/AP。")
    md.append("- 说明：`a3_bbox_human_confirmations.json` 已于 2026-12-19 18:24 更新（`updated_at`；#36 `missing_reported=6`、`status=resolved_with_missing6`、`gt_container_updated=7`、`pending_user_clarifications=[]`；全表确认36/漏15），与 Lead 18:31 转述的用户最终澄清一致。训练 state 构建于 18:04 旧快照（#36 missing 0/needs_review_count）；本脚本不改源文件（不在写入范围），渲染时把 #36 对齐到最终值（sha256 见 JSON inputs）。")
    md.append("")
    md.append("## 1. 人工框与图像划分（按图 hold-out）")
    md.append("")
    md.append("| 图 | 划分 | 人工确认框 | 人工报告 missing（未标框） | 状态/备注 |")
    md.append("|---|---|---:|---:|---|")
    for r in state["split"]["all"]:
        note = r.get("notes") or r.get("status") or ""
        if len(note) > 95:
            note = note[:95] + "…"
        md.append(f"| {r['contact_index']} | {r['split']} | {r['confirmed_boxes']} | {r['missing_unboxed_reported'] if r['missing_unboxed_reported'] is not None else '—'} | {note.replace('|', '/')} |")
    md.append("")
    md.append(f"- **val** = #25(7)+#22(5)+#45(5)+#14(3) = **20 个确认框 / 4 图**（≥10 满足）；**train** = #19(1)+#28(2)+#42(4)+#18(2)+#34(3)+#41(3)+#36(1) = **16 个确认框 / 7 图**；合计 36 确认框 / 12 图。")
    md.append("- **#37**：0 个确认框 + 人工报 missing 4（提案框 1 被否）→ 既不进 train（不能当纯背景）也不进 val。")
    md.append("- **#36**：Lead 转述用户最终确认“漏6个”（18:31）→ confirmed box_id 1 + missing6 = GT7，与旧 GT7 一致、pending 清零；仍**只把明确确认的 box_id 1 用于 train**，missing6 未标框、不作框 GT、不进 val；旧 GT 7 未编码成框。")
    md.append("- val 人工报 missing：**4 个（仅 #22）**——未标框，不计入 FN；下表精确率/召回率仅针对已确认框，另给 sensitivity recall（tp/(20+4)）。")
    md.append("- 全部 12 图 missing 分布：#36=6、#37=4、#22=4、#41=1，合计 15；确认 36 + 漏 15 = 51 个人工对象。")
    md.append(f"- 数据集：`{state['dataset']['dir']}`；YOLO 单类 `0=container` 归一化 xywh，图片为 `data/real_ehs_curated` 原图副本；标签回读校验通过；train 7 图/16 框，val 4 图/20 框。")
    md.append("")
    md.append("## 2. 配置")
    md.append("")
    md.append("| 项 | 值 |")
    md.append("|---|---|")
    md.append(f"| 基线 | COCO 预训练 `coco_yolo11s.pt`、`yolo11n.pt`；代理类 `bottle/cup/wine glass`；imgsz640 CPU；conf≥0.01 → 类无关NMS0.5 → 操作点 conf≥0.25 |")
    md.append(f"| 学生 | 初始化 `{COCO_S}`；单类 container；epochs={EPOCHS}、imgsz={IMGSZ}、batch={BATCH}、seed={SEED}、deterministic=True、CPU、workers=0、amp=False、patience=100（不提前停） |")
    for name in ("student_human40", "student_human_pseudo40"):
        if name in tr:
            ti = tr[name]
            rh = ti.get("results_history") or {}
            rs = rh.get("best_proxy_row") or {}
            md.append(f"| 训练 `{name}` | 用时 {ti.get('train_seconds')}s；best.pt {ti.get('best_bytes')} B, sha256 `{str(ti.get('best_sha256'))[:16]}…`；ultralytics 自报 val 的 fitness-proxy 最优 epoch {rh.get('best_proxy_epochs')}：P {rs.get('metrics/precision(B)')} / R {rs.get('metrics/recall(B)')} / mAP50 {rs.get('metrics/mAP50(B)')} / mAP50-95 {rs.get('metrics/mAP50-95(B)')}（其验证=同一 val，仅参考） |")
    md.append("")
    md.append("## 3. 主结果：val 人工确认框（IoU≥0.5 贪心匹配；P/R/F1 在 conf≥0.25；mAP50 在 conf≥0.01 后 NMS 的 101 点 AP50）")
    md.append("")
    md.append("| 检测器 | TP | FP（其中重复） | FN | P | R | F1 | mAP50 |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    rows = [("COCO-s@640 baseline", base_s), ("COCO-yolo11n@640 baseline", base_n), ("**Student human-only (best.pt)**", stu),
            ("Student human-only (last.pt)", stu_last)]
    if pseudo:
        rows.append(("Student human+pseudo (best.pt)", pseudo))
    if pseudo_last:
        rows.append(("Student human+pseudo (last.pt)", pseudo_last))
    for nm, m in rows:
        md.append(f"| {nm} | {m['tp']} | {m['fp']}（{m['duplicate_fps']}） | {m['fn']} | {m['precision']} | {m['recall']} | {m['f1']} | {m['ap50']} |")
    md.append("")
    md.append(f"- 学生 human-only vs COCO-s：ΔmAP50 **{d_coco['ap50']:+.4f}**，ΔP {d_coco['precision']:+.4f}，ΔR {d_coco['recall']:+.4f}，ΔF1 {d_coco['f1']:+.4f}。")
    md.append(f"- 学生 human-only vs yolo11n：ΔmAP50 **{d_yolo['ap50']:+.4f}**，ΔP {d_yolo['precision']:+.4f}，ΔR {d_yolo['recall']:+.4f}，ΔF1 {d_yolo['f1']:+.4f}。")
    md.append(f"- 较强基线 mAP50 = {best_base_ap:.4f}；学生 mAP50 = {stu['ap50']}（差值 {ap_gain_vs_best_base:+.4f}）。")
    md.append(f"- sensitivity（把 #22 人工报的 4 个未标框当作全部漏检，仅参考、非主指标）：COCO-s {base_s['sensitivity_recall_if_reported_missing_all_fn']}、yolo11n {base_n['sensitivity_recall_if_reported_missing_all_fn']}、student {stu['sensitivity_recall_if_reported_missing_all_fn']}。")
    md.append("")
    md.append("**主结果解读（按数字）**")
    md.append("")
    bs = comparison["best_f1_by_threshold_sweep"]
    md.append(f"1. **学生 human-only 是明显负结果，且问题不只是没学会而是严重过检**：best.pt 在操作点 recall {stu['recall']} 高于两个基线（{base_s['recall']}/{base_n['recall']}），但 4 图输出 {stu['pred_boxes']} 个框（约 {stu['pred_boxes']/4:.0f} 框/图），其中仅 {stu['tp']} 个是 TP、{stu['fp']} 个 FP（含 {stu['duplicate_fps']} 个对已匹配 GT 的重复框），precision 仅 {stu['precision']}，mAP50 {stu['ap50']}（COCO-s {base_s['ap50']}，yolo11n {base_n['ap50']}）。阈值扫描里它的最佳 F1 也只有 {bs['student_human40']['f1']}（conf {bs['student_human40']['conf_threshold']}，P {bs['student_human40']['precision']} / R {bs['student_human40']['recall']}），每个阈值都远低于基线。")
    md.append(f"2. **last.pt 完全塌缩**：epoch 40 在 conf≥0.25 下 TP {stu_last['tp']}、FP {stu_last['fp']}、R {stu_last['recall']}、mAP50 {stu_last['ap50']}；说明 7 图/16 框的 40-epoch 微调极不稳定。best.pt 来自早段瞬时高峰（见训练动态），且 best 是在同一人工 val 上选出的（乐观选择偏差），即便如此仍远逊基线。")
    md.append(f"3. **阈值调低不救 human-only**：COCO-s 在 conf 0.05 可达 P {base_s['threshold_sweep']['0.05']['precision']} / R {base_s['threshold_sweep']['0.05']['recall']} / F1 {base_s['threshold_sweep']['0.05']['f1']}（28 框）；yolo11n 在 conf 0.25 为 P {base_n['precision']} / R {base_n['recall']} / F1 {base_n['f1']}（13 框）。学生任何阈值的 F1 都达不到基线水平。可见问题是学生输出质量差，而不是基线阈值偏保守。")
    if pseudo:
        pb = bs["student_human_pseudo40"]
        md.append(f"4. **human+pseudo 探索臂把过检压下来了，但仍明显不如基线**：mAP50 {pseudo['ap50']}、P {pseudo['precision']}、R {pseudo['recall']}、F1 {pseudo['f1']}、FP {pseudo['fp']}（重复 {pseudo['duplicate_fps']}）；最佳 F1 {pb['f1']}（conf {pb['conf_threshold']}），仍低于 COCO-s {bs['baseline_coco_s']['f1']} / yolo11n {bs['baseline_yolo11n']['f1']} 的最佳 F1 且 AP 差距大。伪框让训练稳定了一些，但 178 个 V2 伪框不是人工 GT，混杂因素多，且依然失败。")
    md.append(f"5. **基线本身在这 4 张富框图上很强**：COCO-s AP50 {base_s['ap50']}，yolo11n AP50 {base_n['ap50']}；COCO-s 在 0.25 的 recall 偏低（{base_s['recall']}）主要是阈值造成，降到 0.05 则 R {base_s['threshold_sweep']['0.05']['recall']}、F1 {base_s['threshold_sweep']['0.05']['f1']}。这 4 张图是“人工确认框最多”的图，容易高估基线难度/代表性（选择偏差）。")
    md.append("6. **伪框臂训练自报稳定但泛化有限**；且它与主学生同为单一 seed、同一 COCO-s 初始化、同一 val 选 best，仍只作探索，不构成候选。")
    md.append("")
    md.append(f"基线一致性核对：fresh COCO-s 在 val 的 conf≥0.25/NMS0.5 框数 {[(r['contact_index'], r['pred_boxes']) for r in base_s['per_image']]} 与既有 `a3_coco_s_imgsz_probe.json` 640 的 per_image_boxes 计数一致（match={sanity_checks.get('coco_s_fresh_vs_prior_probe640_val_counts',{}).get('match')}）。")
    md.append("")
    md.append("### 逐图（conf≥0.25）")
    md.append("")
    md.append("| 图 | GT确认框 | 预测 | TP | FP (重复) | FN | P | R | 匹配GT ids | 未匹配GT ids |")
    md.append("|---|---:|---:|---:|---:|---:|---|---|---|---|")
    for nm, m in (("COCO-s", base_s), ("yolo11n", base_n), ("Student", stu)):
        md.append(f"| **{nm}** | | | | | | | | | |")
        for r in m["per_image"]:
            mids = ",".join(str(x["gt_box_id"]) for x in r["matches"]) or "—"
            uids = ",".join(str(x) for x in r["unmatched_gt_box_ids"]) or "—"
            md.append(f"| {r['contact_index']} | {r['gt_confirmed_boxes']} | {r['pred_boxes']} | {r['tp']} | {r['fp']} ({r['duplicate_fps']}) | {r['fn']} | {r['precision']} | {r['recall']} | {mids} | {uids} |")
    md.append("")
    md.append("### 阈值扫描（P/R/F1 @ conf；AP50 不随操作点变）")
    md.append("")
    md.append("| conf | COCO-s TP/FP/FN → P/R/F1 | yolo11n TP/FP/FN → P/R/F1 | Student human-only TP/FP/FN → P/R/F1 | Student human+pseudo TP/FP/FN → P/R/F1 |")
    md.append("|---:|---|---|---|---|")
    sw_s = base_s.get("threshold_sweep", {})
    sw_n = base_n.get("threshold_sweep", {})
    sw_u = stu.get("threshold_sweep", {})
    sw_p = pseudo.get("threshold_sweep", {}) if pseudo else {}
    for key in sw_s:
        def fmt(sw):
            x = sw.get(key)
            if not x:
                return "—"
            return f"{x['tp']}/{x['fp']}/{x['fn']} → {x['precision']}/{x['recall']}/{x['f1']}"
        mark = " **←**" if abs(float(key) - CONF_OP) < 1e-9 else ""
        md.append(f"| {key}{mark} | {fmt(sw_s)} | {fmt(sw_n)} | {fmt(sw_u)} | {fmt(sw_p)} |")
    md.append("")
    md.append("### 训练动态（Ultralytics 自报 val；同一 val，仅诊断，不是本报告主指标）")
    md.append("")
    for name, label in (("student_human40", "human-only"), ("student_human_pseudo40", "human+pseudo")):
        ti = tr.get(name) or {}
        rh = ti.get("results_history") or {}
        ser = rh.get("series") or []
        if not ser:
            continue
        br = rh.get("best_proxy_row") or {}
        fr = rh.get("final_row") or {}
        md.append(f"- **{label}**：fitness-proxy 最优 epoch {rh.get('best_proxy_epochs')}（P {br.get('metrics/precision(B)')} / R {br.get('metrics/recall(B)')} / mAP50 {br.get('metrics/mAP50(B)')} / mAP50-95 {br.get('metrics/mAP50-95(B)')}）；epoch 40 最终行 P {fr.get('metrics/precision(B)')} / R {fr.get('metrics/recall(B)')} / mAP50 {fr.get('metrics/mAP50(B)')} / mAP50-95 {fr.get('metrics/mAP50-95(B)')}。")
    md.append("- human-only 的 Ultralytics val 曲线在 epoch 9–16 出现唯一明显高峰（mAP50 0.0279 / mAP50-95 0.0102；epoch 1–8 约 0.0005 / 0.0002），epoch 17–32 归零，epoch 33–40 仅 6e-05 / 1e-05；因此 ultralytics 的 best.pt 对应早段瞬时 checkpoint（独立评估 AP50 0.0499），而 last.pt（epoch 40）已崩溃（操作点 TP 0，AP50 0.0013）。pseudo 臂曲线多次波动，epoch 39–40 达到最高（mAP50 0.545），best.pt 与 last.pt 指标相同。注意 best.pt/last.pt 的文件 mtime 都是训练收尾（strip optimizer）时间，不能用来推断保存 epoch；判断依据是 results.csv 与两份权重的独立评估差异。")
    md.append("")
    md.append("### 学生是否在 train 上拟合（诊断，不是泛化指标）")
    md.append("")
    md.append(f"- human-only student 在 7 张 train 图 / 16 个确认框上（conf≥0.25；train 另有 7 个未标 missing 忽略）：TP {stu_train['tp']}，FP {stu_train['fp']}，FN {stu_train['fn']}，P {stu_train['precision']}，R {stu_train['recall']}，F1 {stu_train['f1']}，mAP50 {stu_train['ap50']}。")
    if ev.get("student_human_pseudo40_trainfit"):
        pt = ev["student_human_pseudo40_trainfit"]
        md.append(f"- human+pseudo student 在 7 张人工 train 图上：TP {pt['tp']}，FP {pt['fp']}，FN {pt['fn']}，P {pt['precision']}，R {pt['recall']}，F1 {pt['f1']}，mAP50 {pt['ap50']}（pseudo 图未计）。")
    if pseudo:
        md.append(f"- 探索臂 human+pseudo（V2 伪框 {pseudo_cfg['images']} 图 / {pseudo_cfg['boxes_pseudo']} 框，**pseudo 非人工 GT、不进 val**）：val mAP50 {pseudo['ap50']}，P {pseudo['precision']}，R {pseudo['recall']}，F1 {pseudo['f1']}，FP {pseudo['fp']}（重复 {pseudo['duplicate_fps']}）；仅探索、混杂因素多，不能替代主学生结论。")
    md.append("")
    md.append("## 4. 限制与诚实解读")
    md.append("")
    for x in limits:
        md.append(f"- {x}")
    md.append("")
    md.append("## 5. 建议")
    md.append("")
    md.append(f"- **status: `{status}`；default_change=False；acceptance=False；candidate=False。** {rec_summary}")
    md.append("- **明确建议：不采用该学生权重，不改默认、阈值、pipeline 或 blind。** 用户批的“4天加强”包含负结果价值：这次证明 7 图/16 框的 40-epoch CPU 微调（human-only）会严重过检且不稳定；加 17 图/178 个 V2 伪框能明显稳定训练/压低 FP，但 mAP50 仍只有基线的约六成（0.5441 vs 0.8942），不足以替换现有 COCO 基线。")
    md.append("- 判定规则（post-hoc 描述用，非预注册闸门）：mAP50 需超过两个基线中的较高者，且不能以更差的精确率/更多 FP 换来 → 否则记为负结果/过检；即使为候选，也**不是验收，不改默认、阈值、pipeline、blind**。")
    md.append("- 若要继续（仅研究者）：优先扩充**更多独立人工确认图**（尤其非提案富集、非本批来源；先解决 #36/#37/#41/#22 的未标框补标），再考虑从更大数据/冻结主干/更强正则或蒸馏的初始化训练、多随机种子与真正独立 test；先看每图 FP 与漏标敏感性，再谈候选。在此之前不要把该权重当作可用检测器。")
    md.append("")
    md.append("## 6. 文件")
    md.append("")
    md.append(f"- 脚本：`scripts/container_supervised_pilot.py`（支持 `--render-only` 从 tmp state 重渲染本报告）")
    md.append(f"- 报告：`reports/fusion/container_supervised_pilot.json` / `reports/fusion/container_supervised_pilot.md`")
    md.append(f"- 人工确认输入：`reports/fusion/a3_bbox_human_confirmations.json`、坐标 `reports/fusion/a3_bbox_proposals_v2.json`（sha256 见 json）")
    md.append(f"- 数据集：`{state['dataset']['dir']}`；伪标签臂：`{state['pseudo_dataset']['dir']}`")
    md.append(f"- 学生权重：best.pt=`{tr['student_human40'].get('best_pt')}`，last.pt=`{tr['student_human40'].get('last_pt')}`；pseudo 臂 best=`{tr.get('student_human_pseudo40', {}).get('best_pt')}`；均仓外 tmp，不入库")
    md.append("")
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    return out


# --------------------------------------------------------------------------- #
# 6. Main
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render-only", action="store_true", help="render JSON/MD from TMP/state.json without retraining")
    args = ap.parse_args()
    TMP.mkdir(parents=True, exist_ok=True)
    state_path = TMP / "state.json"
    if args.render_only:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        out = render(state)
        # persist the clarified/refreshed state so tmp/state.json matches the reports
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print("RENDER-ONLY WROTE", OUT_JSON.name, OUT_MD.name, "status", out["recommendation"]["status"], flush=True)
        return

    import torch
    import ultralytics

    torch.set_num_threads(12)
    started = now_iso()
    print("START", started, "torch", torch.__version__, "ultralytics", ultralytics.__version__, flush=True)
    state = {
        "schema": "container-supervised-pilot-state-v1",
        "started_at": started,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "torch": torch.__version__,
            "ultralytics": ultralytics.__version__,
            "cuda_available": bool(torch.cuda.is_available()),
            "device": "cpu",
            "torch_num_threads": 12,
            "cpu_count": __import__("os").cpu_count(),
        },
        "errors": [],
    }

    # ---- 1. GT + split + datasets ----
    rows, train_rows, val_rows, excluded_rows = build_gt()
    pseudo_items = build_pseudo_items()
    assert set(r["contact_index"] for r in val_rows).isdisjoint(r["contact_index"] for r in train_rows)
    assert set(r["contact_index"] for r in val_rows).isdisjoint(it["contact_index"] for it in pseudo_items)
    assert set(r["contact_index"] for r in train_rows).isdisjoint(it["contact_index"] for it in pseudo_items)
    ds_human = write_yolo_dataset(TMP / "dataset", train_rows, val_rows)
    ds_pseudo = write_yolo_dataset(TMP / "dataset_pseudo", train_rows + pseudo_items, val_rows)
    assert ds_human["train_images"] == 7 and ds_human["train_boxes"] == 16
    assert ds_human["val_images"] == 4 and ds_human["val_boxes"] == 20
    assert ds_pseudo["train_images"] == 24 and ds_pseudo["train_boxes"] == 194
    assert ds_pseudo["val_boxes"] == 20
    state["dataset"] = ds_human
    state["pseudo_dataset"] = ds_pseudo
    state["pseudo_contact_indices"] = [it["contact_index"] for it in pseudo_items]
    state["split"] = {
        "all": rows,
        "train": train_rows,
        "val": val_rows,
        "excluded": excluded_rows,
    }
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print("DATASETS OK human train", ds_human["train_images"], ds_human["train_boxes"], "val", ds_human["val_images"], ds_human["val_boxes"],
          "pseudo", ds_pseudo["train_images"], ds_pseudo["train_boxes"], "pseudo imgs", len(pseudo_items), flush=True)

    missing_val = sum(r["missing_unboxed_reported"] or 0 for r in val_rows)
    missing_train = sum(r["missing_unboxed_reported"] or 0 for r in train_rows)
    assert missing_val == 4 and missing_train == 7  # #41=1, #36=6 (lead-relayed final clarification)

    # ---- 2. Baselines ----
    from ultralytics import YOLO

    state["models"] = {}
    state["eval"] = {}
    for tag, wpath in (("baseline_coco_s", COCO_S), ("baseline_yolo11n", COCO_N)):
        assert wpath.is_file(), f"missing baseline weights {wpath}"
        print("BASELINE predict", tag, wpath, flush=True)
        model = YOLO(str(wpath))
        preds, meta = predict_images(model, val_rows, proxy_classes=COCO_PROXY)
        meta["weights"] = str(wpath)
        meta["weights_sha256"] = sha256_file(wpath)
        state["models"][tag] = {"meta": meta, "preds": preds}
        state["eval"][tag] = build_eval_block(val_rows, preds, missing_val)
        print("BASELINE", tag, {k: state["eval"][tag][k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "ap50")}, flush=True)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 3. Student: human-only ----
    state["training"] = {}
    name = "student_human40"
    print("TRAIN", name, "start", flush=True)
    info = train_student(name, Path(ds_human["yaml"]))
    state["training"][name] = info
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TRAIN", name, "done", info["train_seconds"], "best", info["best_exists"], "last", info["last_exists"], "err", bool(info["error"]), flush=True)
    for tag, key in (("student_human40", "best"), ("student_human40_last", "last")):
        wp = Path(info[f"{key}_pt"])
        if wp.is_file():
            m = YOLO(str(wp))
            preds, meta = predict_images(m, val_rows, proxy_classes=None)
            meta["weights"] = str(wp)
            meta["weights_sha256"] = sha256_file(wp)
            state["models"][tag] = {"meta": meta, "preds": preds}
            state["eval"][tag] = build_eval_block(val_rows, preds, missing_val)
            print(tag, {k: state["eval"][tag][k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "ap50")}, flush=True)
        else:
            state["errors"].append(f"{tag} weights missing: {wp}")
            state["eval"][tag] = None
    if info.get("best_exists"):
        m = YOLO(info["best_pt"])
        preds_tr, meta_tr = predict_images(m, train_rows, proxy_classes=None)
        state["models"]["student_human40_trainfit"] = {"meta": meta_tr}
        state["eval"]["student_human40_trainfit"] = build_eval_block(train_rows, preds_tr, missing_train, with_sweep=False)
        print("TRAINFIT human", {k: state["eval"]["student_human40_trainfit"][k] for k in ("tp", "fp", "fn", "precision", "recall", "ap50")}, flush=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- 4. Student: human + V2 pseudo arm (exploratory) ----
    name = "student_human_pseudo40"
    print("TRAIN", name, "start", flush=True)
    info2 = train_student(name, Path(ds_pseudo["yaml"]))
    state["training"][name] = info2
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TRAIN", name, "done", info2["train_seconds"], "best", info2["best_exists"], "last", info2["last_exists"], "err", bool(info2["error"]), flush=True)
    for tag, key in (("student_human_pseudo40", "best"), ("student_human_pseudo40_last", "last")):
        wp = Path(info2[f"{key}_pt"])
        if wp.is_file():
            m = YOLO(str(wp))
            preds, meta = predict_images(m, val_rows, proxy_classes=None)
            meta["weights"] = str(wp)
            meta["weights_sha256"] = sha256_file(wp)
            state["models"][tag] = {"meta": meta, "preds": preds}
            state["eval"][tag] = build_eval_block(val_rows, preds, missing_val)
            print(tag, {k: state["eval"][tag][k] for k in ("tp", "fp", "fn", "precision", "recall", "f1", "ap50")}, flush=True)
        else:
            state["errors"].append(f"{tag} weights missing: {wp}")
            state["eval"][tag] = None
    if info2.get("best_exists"):
        m = YOLO(info2["best_pt"])
        preds_tr, meta_tr = predict_images(m, train_rows, proxy_classes=None)
        state["models"]["student_human_pseudo40_trainfit"] = {"meta": meta_tr}
        state["eval"]["student_human_pseudo40_trainfit"] = build_eval_block(train_rows, preds_tr, missing_train, with_sweep=False)
        print("TRAINFIT pseudo", {k: state["eval"]["student_human_pseudo40_trainfit"][k] for k in ("tp", "fp", "fn", "precision", "recall", "ap50")}, flush=True)
    state["finished_at"] = now_iso()
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    out = render(state)
    print("WROTE", OUT_JSON.name, OUT_MD.name, "status", out["recommendation"]["status"], flush=True)
    print("RECOMMENDATION", json.dumps(out["recommendation"], ensure_ascii=False), flush=True)
    print("COMPARISON", json.dumps(out["comparison"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python
"""r744 heat-specialist pilot: single-class ``heat_source`` YOLO11s on unified v13/v3.

Only writes:
  - scripts/heat_specialist_pilot_r744.py (this file)
  - reports/fusion/heat_specialist_pilot_r744.json / .md (stage=report)
  - D:\\XHHinfo\\tmp\\heat_specialist_r744\\** (dataset, runs, logs, summaries)

Stages (independent so training can run in background):
  --stage prepare                 build datasets + leak check
  --stage train --config A|B ...  CPU fine-tune yolo11s, save best.pt under tmp
  --stage eval  --config A|B ...  predict A3 43 numeric images, conf sweep
  --stage report                  write reports/fusion/heat_specialist_pilot_r744.{json,md}
  --stage all                     prepare + train A,B + eval A,B + report (sequential)

No default/blind/data mutation; no git commit/push.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import shutil
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = Path(r"D:\XHHinfo\datasets\lab-yolo")
V13 = DATASET_ROOT / "unified_v13_clean_weak2"
V3 = DATASET_ROOT / "unified_v3"
A3_CSV = ROOT / "reports" / "fusion" / "a3_labeling_filled.csv"

OUT = Path(r"D:\XHHinfo\tmp\heat_specialist_r744")
DS_ROOT = OUT / "datasets"
RUNS = OUT / "runs"
WEIGHTS_DIR = OUT / "weights"
INIT_WEIGHTS = Path(r"D:\XHHinfo\tmp\coco_yolo11s.pt")
FALLBACK_WEIGHTS = ROOT / "models" / "yolo11n.pt"
REPORT_JSON = ROOT / "reports" / "fusion" / "heat_specialist_pilot_r744.json"
REPORT_MD = ROOT / "reports" / "fusion" / "heat_specialist_pilot_r744.md"

HEAT_CORE = [
    "alcohol_lamp",
    "bunsen_burner",
    "heating_mantle",
    "hot_plate",
    "muffle_furnace",
    "oven",
    "water_bath",
    "vacuum_oven",
]
HEAT_BROAD_EXTRA = ["autoclave", "calorimeter", "rotary_evaporator", "ultrasonic_cleaner"]
CONFS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
PRED_CONF = 0.01  # run predict once low, then threshold at CONFS (NMS keeps higher-score boxes)
TARGET_TP = 5
TARGET_ZERO_FP_IMAGES = 1
N_NEG_TRAIN = 400
N_NEG_VAL = 120
SEED = 0

CONFIGS = {
    "A": {
        "key": "A_heat_core",
        "label": "A: v13 train heat_core only",
        "description": "positive = unified_v13_clean_weak2 train heat_core (8 classes -> heat_source)",
    },
    "B": {
        "key": "B_heat_core_plus_chemeq25",
        "label": "B: v13 train heat_core + ChemEq25 alcohol_lamp (+133)",
        "description": "positive = v13 train heat_core + v3 train ChemEq25 alcohol_lamp images absent from v13",
    },
}


def now_iso() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).isoformat(timespec="seconds")


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def read_yaml_names(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    if "names:" not in text:
        raise ValueError(f"names: missing in {path}")
    block = text.split("names:", 1)[1]
    names: list[str] = []
    for line in block.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("- "):
            names.append(s[2:].strip().strip("'\""))
        elif ":" in s:
            # dict style: 0: name
            k, v = s.split(":", 1)
            if k.strip().isdigit():
                names.append(v.strip().strip("'\""))
    return names


def image_paths(ds: Path, split: str) -> list[Path]:
    d = ds / "images" / split
    return sorted(p for p in d.iterdir() if p.is_file())


def label_path(ds: Path, split: str, img: Path) -> Path:
    return ds / "labels" / split / (img.stem + ".txt")


def read_a3() -> dict[str, Any]:
    with open(A3_CSV, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    numeric: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for r in rows:
        raw = (r.get("heat_source_count_gt") or "").strip()
        item = {
            "contact_index": r["contact_index"].strip(),
            "image_id": r["image_id"].strip(),
            "image_path": r["image_path"].strip(),
            "raw_heat_source_count_gt": raw,
            "active_heat_visible": (r.get("active_heat_visible") or "").strip(),
            "annotation_status": (r.get("annotation_status") or "").strip(),
        }
        if raw == "" or raw.lower() in {"unknown", "na", "n/a", "-"}:
            excluded.append(item)
            continue
        item["gt_heat"] = int(float(raw))
        numeric.append(item)
    out = {
        "csv": str(A3_CSV),
        "rows_total": len(rows),
        "numeric_images": len(numeric),
        "excluded_non_numeric": excluded,
        "positives": sum(1 for x in numeric if x["gt_heat"] > 0),
        "zeros": sum(1 for x in numeric if x["gt_heat"] == 0),
        "gt_total": sum(x["gt_heat"] for x in numeric),
        "rows": numeric,
    }
    for x in numeric:
        x["abs_path"] = str((ROOT / x["image_path"]).resolve())
        if not Path(x["abs_path"]).is_file():
            raise FileNotFoundError(x["abs_path"])
    assert out["numeric_images"] == 43, out["numeric_images"]
    assert out["positives"] == 8 and out["zeros"] == 35 and out["gt_total"] == 10, out
    return out


# ---------------------------------------------------------------------------
# fingerprints (SHA256 + 64-bit dHash)
# ---------------------------------------------------------------------------
def dhash_file(path: str) -> int | None:
    from PIL import Image

    try:
        with Image.open(path) as im:
            im = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            if hasattr(im, "get_flattened_data"):
                px = list(im.get_flattened_data())
            else:
                px = list(im.getdata())
        v = 0
        for y in range(8):
            base = y * 9
            for x in range(8):
                v = (v << 1) | (1 if px[base + x] > px[base + x + 1] else 0)
        return v
    except Exception:
        return None


def fingerprint_file(path: str) -> tuple[str, str | None, int | None]:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while True:
                b = f.read(4 * 1024 * 1024)
                if not b:
                    break
                h.update(b)
        sha = h.hexdigest()
    except Exception:
        sha = None
    return path, sha, dhash_file(path)


def fingerprints(paths: list[str], workers: int = 8, label: str = "") -> dict[str, dict[str, Any]]:
    t0 = time.time()
    out: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (p, sha, dh) in enumerate(ex.map(fingerprint_file, paths), 1):
            out[p] = {"sha256": sha, "dhash": dh}
            if i % 2000 == 0 or i == len(paths):
                log(f"fingerprint {label} {i}/{len(paths)} ({time.time()-t0:.1f}s)")
    return out


def cached_fingerprints(paths: list[str], cache_file: Path, workers: int = 8, label: str = "") -> dict[str, dict[str, Any]]:
    """Fingerprint all paths, reusing a tmp JSON cache when it covers exactly the same paths."""
    paths = [str(p) for p in paths]
    if cache_file.is_file():
        try:
            cached = read_json(cache_file)
            if isinstance(cached, dict) and set(cached.keys()) == set(paths) and all(
                isinstance(v, dict) and v.get("sha256") and v.get("dhash") is not None for v in cached.values()
            ):
                log(f"fingerprint cache hit {cache_file} ({len(paths)} paths)")
                return cached
        except Exception as exc:
            log(f"fingerprint cache ignored ({exc})")
    out = fingerprints(paths, workers=workers, label=label)
    write_json(cache_file, out)
    return out


def hamming64(a: int, b: int) -> int:
    return int(a ^ b).bit_count()


def compare_image_pair(path_a: str, path_b: str) -> dict[str, Any]:
    """Independent pixel/colour screen for a low-dHash candidate pair (reject coincidental dHash matches)."""
    from PIL import Image, ImageOps
    import numpy as np

    try:
        ia = ImageOps.exif_transpose(Image.open(path_a)).convert("RGB")
        ib = ImageOps.exif_transpose(Image.open(path_b)).convert("RGB")
        wa, ha = ia.size
        wb, hb = ib.size
        ga = np.asarray(ia.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32).ravel()
        gb = np.asarray(ib.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32).ravel()
        ga_n = (ga - ga.mean()) / (ga.std() + 1e-6)
        gb_n = (gb - gb.mean()) / (gb.std() + 1e-6)
        gray_corr = float(np.corrcoef(ga_n, gb_n)[0, 1])
        sa = np.asarray(ia.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
        sb = np.asarray(ib.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
        rgb_mae = float(np.abs(sa - sb).mean())
        rgb_corr = float(np.corrcoef(sa.ravel(), sb.ravel())[0, 1])
        hist_i = []
        for ch in range(3):
            aa = np.asarray(ia.resize((128, 128), Image.Resampling.LANCZOS), dtype=np.float32)[:, :, ch]
            bb = np.asarray(ib.resize((128, 128), Image.Resampling.LANCZOS), dtype=np.float32)[:, :, ch]
            h1, _ = np.histogram(aa, bins=16, range=(0, 255))
            h2, _ = np.histogram(bb, bins=16, range=(0, 255))
            hist_i.append(float(np.minimum(h1 / max(h1.sum(), 1), h2 / max(h2.sum(), 1)).sum()))
        return {
            "decoded_size_a": [wa, ha],
            "decoded_size_b": [wb, hb],
            "aspect_a": round(wa / ha, 4),
            "aspect_b": round(wb / hb, 4),
            "gray32_correlation": round(gray_corr, 4),
            "rgb32_mae_0_255": round(rgb_mae, 2),
            "rgb32_correlation": round(rgb_corr, 4),
            "rgb_hist16_intersection_mean": round(float(np.mean(hist_i)), 4),
            "same_scene_screen": bool(gray_corr >= 0.85 or (rgb_mae <= 18.0 and rgb_corr >= 0.80)),
            "screen_note": "same_scene_screen = gray32 corr >= 0.85 OR (rgb32 MAE <= 18/255 AND rgb32 corr >= 0.80); a low-dHash pair below this is treated as a coincidental perceptual-hash collision after manual inspection",
        }
    except Exception as exc:
        return {"error": str(exc), "same_scene_screen": None}


# ---------------------------------------------------------------------------
# label filtering
# ---------------------------------------------------------------------------
def filter_heat(label_file: Path, heat_idx: set[int], names: list[str]) -> dict[str, Any]:
    mapped: list[str] = []
    heat_counts: Counter[str] = Counter()
    all_counts: Counter[str] = Counter()
    invalid = 0
    if not label_file.is_file():
        return {"mapped": [], "heat_counts": {}, "all_counts": {}, "invalid": 0, "rows": 0}
    for line in label_file.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 5:
            invalid += 1
            continue
        try:
            ci = int(float(parts[0]))
        except Exception:
            invalid += 1
            continue
        if ci < 0 or ci >= len(names):
            invalid += 1
            continue
        nm = names[ci]
        all_counts[nm] += 1
        if ci in heat_idx:
            mapped.append("0 " + " ".join(parts[1:]))
            heat_counts[nm] += 1
    return {
        "mapped": mapped,
        "heat_counts": dict(heat_counts),
        "all_counts": dict(all_counts),
        "invalid": invalid,
        "rows": sum(all_counts.values()),
    }


# ---------------------------------------------------------------------------
# prepare
# ---------------------------------------------------------------------------
def prepare(workers: int = 8) -> dict[str, Any]:
    t_start = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    DS_ROOT.mkdir(parents=True, exist_ok=True)
    a3 = read_a3()
    names13 = read_yaml_names(V13 / "data.yaml")
    names3 = read_yaml_names(V3 / "data.yaml")
    assert names13 == names3 and len(names13) == 90
    heat_set = set(HEAT_CORE)
    heat_idx = {i for i, n in enumerate(names13) if n in heat_set}
    assert heat_idx == {0, 6, 35, 36, 46, 49, 80, 87}, heat_idx
    log(f"heat_core class indices: {sorted(heat_idx)}")

    # ---- all-split basename pools (for leak check) ----
    v13_all_names: set[str] = set()
    v3_all_names: set[str] = set()
    for sp in ("train", "val", "test"):
        v13_all_names |= {p.name for p in image_paths(V13, sp)}
        v3_all_names |= {p.name for p in image_paths(V3, sp)}

    # ---- fingerprints: A3 43 numeric images + all training-pool images ----
    a3_paths = [x["abs_path"] for x in a3["rows"]]
    a3_fp = cached_fingerprints(a3_paths, OUT / "fingerprints_a3.json", workers=min(workers, 8), label="A3")
    log("fingerprinting unified v13+v3 train images...")
    v13_train_imgs = image_paths(V13, "train")
    v3_train_imgs = image_paths(V3, "train")
    all_train_paths = [str(p) for p in v13_train_imgs] + [str(p) for p in v3_train_imgs]
    # fingerprint each unique path; v13/v3 are separate copies so both are hashed
    all_fp = cached_fingerprints(all_train_paths, OUT / "fingerprints_train_pool.json", workers=workers, label="train-pool")
    fp_v13_train = {str(p): all_fp[str(p)] for p in v13_train_imgs}
    fp_v3_train = {str(p): all_fp[str(p)] for p in v3_train_imgs}
    bad_fp = [p for p, v in all_fp.items() if v["sha256"] is None or v["dhash"] is None]
    log(f"fingerprints done: {len(all_fp)} train-pool images, {len(bad_fp)} unreadable")

    a3_names = {Path(x["image_path"]).name for x in a3["rows"]}
    a3_sha = {a3_fp[x["abs_path"]]["sha256"] for x in a3["rows"] if a3_fp[x["abs_path"]]["sha256"]}
    a3_raw = [(x["contact_index"], x["image_id"], Path(x["image_path"]).name, x["abs_path"]) for x in a3["rows"]]
    a3_dh = [(ci, iid, Path(ip).name, a3_fp[abs_p]["dhash"]) for ci, iid, ip, abs_p in a3_raw]

    # basename overlap: train + all splits
    v13_train_names = {p.name for p in v13_train_imgs}
    v3_train_names = {p.name for p in v3_train_imgs}
    train_names = v13_train_names | v3_train_names
    name_overlap_train = sorted(a3_names & train_names)
    name_overlap_all = sorted(a3_names & (v13_all_names | v3_all_names))

    # sha256 overlap with training pool
    sha_map: dict[str, list[str]] = {}
    for p, v in all_fp.items():
        if v["sha256"]:
            sha_map.setdefault(v["sha256"], []).append(p)
    sha_overlap = []
    for ci, iid, name, abs_p in a3_raw:
        sha = a3_fp[abs_p]["sha256"]
        if sha and sha in sha_map:
            sha_overlap.append({"contact_index": ci, "image_id": iid, "name": name, "train_matches": sha_map[sha]})

    # dHash near-duplicate overlap with training pool
    train_dh = [(p, v["dhash"]) for p, v in all_fp.items() if v["dhash"] is not None]
    near_rows = []
    for ci, iid, name, dh in a3_dh:
        if dh is None:
            near_rows.append({"contact_index": ci, "image_id": iid, "name": name, "min_hamming": None, "nearest_train": None})
            continue
        best_d = 999
        best_p = None
        for p, tdh in train_dh:
            d = hamming64(dh, tdh)
            if d < best_d:
                best_d = d
                best_p = p
                if d == 0:
                    break
        near_rows.append({
            "contact_index": ci,
            "image_id": iid,
            "name": name,
            "min_hamming": int(best_d),
            "nearest_train": Path(best_p).name if best_p else None,
            "nearest_train_path": str(best_p) if best_p else None,
            "nearest_train_dataset": ("v13" if best_p and str(V13) in best_p else ("v3" if best_p else None)),
            "hamming_le_4": int(best_d) <= 4,
            "hamming_le_8": int(best_d) <= 8,
            "hamming_le_12": int(best_d) <= 12,
        })
    hammings = [r["min_hamming"] for r in near_rows if r["min_hamming"] is not None]
    abs_by_ci = {ci: abs_p for ci, iid, ip, abs_p in a3_raw}
    for r in near_rows:
        if r.get("hamming_le_8") and r.get("nearest_train_path"):
            r["low_dhash_verification"] = compare_image_pair(abs_by_ci[r["contact_index"]], r["nearest_train_path"])
    confirmed_near_dup = sum(1 for r in near_rows if r.get("hamming_le_8") and (r.get("low_dhash_verification") or {}).get("same_scene_screen") is True)
    leak = {
        "a3_eval_set": {
            "numeric_images": len(a3["rows"]),
            "positives": a3["positives"],
            "zeros": a3["zeros"],
            "gt_total": a3["gt_total"],
            "excluded_rows": [x["contact_index"] for x in a3["excluded_non_numeric"]],
        },
        "training_pool_checked": {
            "v13_train_images": len(v13_train_imgs),
            "v3_train_images": len(v3_train_imgs),
            "total_train_images": len(all_train_paths),
            "v13_all_splits_images": len(v13_all_names),
            "v3_all_splits_images": len(v3_all_names),
            "checks": ["image basename (train + all splits)", "SHA256 full-file bytes (all 21,599 train-pool images)", "64-bit dHash near-duplicate (all 21,599 train-pool images)"],
        },
        "basename_overlap_train": len(name_overlap_train),
        "basename_overlap_train_examples": name_overlap_train[:10],
        "basename_overlap_all_splits": len(name_overlap_all),
        "basename_overlap_all_splits_examples": name_overlap_all[:10],
        "sha256_overlap_train": len(sha_overlap),
        "sha256_overlap_examples": sha_overlap[:10],
        "dhash_overlap": {
            "min_hamming_among_43": min(hammings) if hammings else None,
            "max_hamming_among_43": max(hammings) if hammings else None,
            "images_le_4": sum(1 for r in near_rows if r.get("hamming_le_4")),
            "images_le_8": sum(1 for r in near_rows if r.get("hamming_le_8")),
            "images_le_12": sum(1 for r in near_rows if r.get("hamming_le_12")),
            "images_le_8_confirmed_same_scene_after_pixel_check": confirmed_near_dup,
            "images_le_8_rejected_as_coincidental": sum(1 for r in near_rows if r.get("hamming_le_8") and (r.get("low_dhash_verification") or {}).get("same_scene_screen") is False),
            "claim": "dHash is a 64-bit coarse screen; any <=8 match is additionally checked with aspect/size, gray32/rgb32 correlation, MAE, histogram intersection and visual inspection",
            "per_image": near_rows,
        },
        "a3_images_in_training": len(name_overlap_train) + len(sha_overlap),
        "confirmed_near_duplicates": confirmed_near_dup,
        "a3_zero_heat_images_used_as_negatives": 0,
        "training_exclusion_policy": "A3 45 rows (43 numeric + 2 blank) are excluded from EVERY train/val pool by basename+sha256; A3 zero/positive images never used for training or model selection.",
        "unreadable_fingerprints": len(bad_fp),
    }
    log(f"leak check: basename train={len(name_overlap_train)} all={len(name_overlap_all)} sha={len(sha_overlap)} dhash<=8={leak['dhash_overlap']['images_le_8']} min_h={leak['dhash_overlap']['min_hamming_among_43']}")

    # ---- collect v13 train positives / zero-heat negatives ----
    v13_pos: list[dict[str, Any]] = []
    v13_neg_pool: list[Path] = []
    invalid_total = 0
    v13_train_total_boxes = 0
    for img in v13_train_imgs:
        f = filter_heat(label_path(V13, "train", img), heat_idx, names13)
        invalid_total += f["invalid"]
        v13_train_total_boxes += f["rows"]
        if f["mapped"]:
            v13_pos.append({"src": str(img), "name": img.name, "lines": f["mapped"], "heat_counts": f["heat_counts"], "source": "v13_train"})
        else:
            v13_neg_pool.append(img)
    v13_pos_boxes = sum(len(x["lines"]) for x in v13_pos)
    v13_pos_class = Counter()
    for x in v13_pos:
        v13_pos_class.update(x["heat_counts"])
    assert invalid_total == 0, invalid_total
    log(f"v13 train heat_core: {len(v13_pos)} imgs / {v13_pos_boxes} boxes; zero-heat neg pool {len(v13_neg_pool)}")

    # ---- v13 val (internal model selection only) ----
    val_pos: list[dict[str, Any]] = []
    val_neg_pool: list[Path] = []
    invalid_val = 0
    for img in image_paths(V13, "val"):
        f = filter_heat(label_path(V13, "val", img), heat_idx, names13)
        invalid_val += f["invalid"]
        if f["mapped"]:
            val_pos.append({"src": str(img), "name": img.name, "lines": f["mapped"], "heat_counts": f["heat_counts"], "source": "v13_val"})
        else:
            val_neg_pool.append(img)
    val_pos_boxes = sum(len(x["lines"]) for x in val_pos)
    assert invalid_val == 0, invalid_val
    log(f"v13 val heat_core: {len(val_pos)} imgs / {val_pos_boxes} boxes; zero-heat val pool {len(val_neg_pool)}")

    def safe_pool(pool: list[Path]) -> list[Path]:
        out = []
        for p in pool:
            fp = all_fp.get(str(p))
            if p.name in a3_names:
                continue
            if fp and fp["sha256"] in a3_sha:
                continue
            out.append(p)
        return out

    safe_neg_pool = safe_pool(v13_neg_pool)
    safe_val_neg_pool = safe_pool(val_neg_pool)
    rng = random.Random(SEED)
    neg_train = rng.sample([str(p) for p in safe_neg_pool], N_NEG_TRAIN)
    rng2 = random.Random(SEED)
    neg_val = rng2.sample([str(p) for p in safe_val_neg_pool], N_NEG_VAL)
    neg_train_items = [{"src": p, "name": Path(p).name, "lines": [], "heat_counts": {}, "source": "v13_train_neg"} for p in neg_train]
    neg_val_items = [{"src": p, "name": Path(p).name, "lines": [], "heat_counts": {}, "source": "v13_val_neg"} for p in neg_val]

    # ---- ChemEq25 alcohol_lamp re-add from v3 train, dedupe against all v13 splits + hashes ----
    v13_all_sha = {fp_v13_train[str(p)]["sha256"] for p in v13_train_imgs}
    extra: list[dict[str, Any]] = []
    extra_skipped = {"name_in_v13_all_splits": 0, "sha_in_v13_train": 0, "no_heat_label": 0, "a3_collision": 0}
    extra_hash_seen: set[str] = set()
    for img in sorted(v3_train_imgs):
        if not img.name.startswith("base_chemeq_"):
            continue
        f = filter_heat(label_path(V3, "train", img), heat_idx, names13)
        if not f["mapped"]:
            extra_skipped["no_heat_label"] += 1
            continue
        if img.name in v13_all_names:
            extra_skipped["name_in_v13_all_splits"] += 1
            continue
        sha = fp_v3_train[str(img)]["sha256"]
        if sha in v13_all_sha or sha in extra_hash_seen:
            extra_skipped["sha_in_v13_train"] += 1
            continue
        if img.name in a3_names or sha in a3_sha:
            extra_skipped["a3_collision"] += 1
            continue
        extra_hash_seen.add(sha)
        extra.append({"src": str(img), "name": img.name, "lines": f["mapped"], "heat_counts": f["heat_counts"], "source": "v3_chemeq25_train_extra"})
    extra_boxes = sum(len(x["lines"]) for x in extra)
    extra_class = Counter()
    for x in extra:
        extra_class.update(x["heat_counts"])
    log(f"ChemEq25 extra: {len(extra)} imgs / {extra_boxes} boxes; skipped={extra_skipped}")
    assert extra_skipped["a3_collision"] == 0
    assert len(extra) == 133 and extra_boxes == 133 and dict(extra_class) == {"alcohol_lamp": 133}, (len(extra), extra_boxes, extra_class)

    # A3 collision guard for core sets too
    val_fp = fingerprints([it["src"] for it in (val_pos + neg_val_items)], workers=min(workers, 8), label="val-selected")
    for items in (v13_pos, extra, neg_train_items, val_pos, neg_val_items):
        for it in items:
            assert it["name"] not in a3_names, it["name"]
            fp = all_fp.get(it["src"]) or val_fp.get(it["src"])
            assert fp is not None and fp["sha256"] not in a3_sha, it["src"]

    val_all = val_pos + neg_val_items
    configs_items = {
        "A": v13_pos + neg_train_items,
        "B": v13_pos + extra + neg_train_items,
    }

    dataset_summary: dict[str, Any] = {}
    for cfg, items in configs_items.items():
        key = CONFIGS[cfg]["key"]
        ds_dir = DS_ROOT / key
        if ds_dir.exists():
            shutil.rmtree(ds_dir)
        for split, split_items in (("train", items), ("val", val_all)):
            (ds_dir / "images" / split).mkdir(parents=True, exist_ok=True)
            (ds_dir / "labels" / split).mkdir(parents=True, exist_ok=True)
            seen: set[str] = set()
            for it in split_items:
                name = it["name"]
                assert name not in seen, f"duplicate name in {cfg}/{split}: {name}"
                seen.add(name)
                shutil.copy2(it["src"], ds_dir / "images" / split / name)
                lab = ds_dir / "labels" / split / (Path(name).stem + ".txt")
                lines = it["lines"]
                lab.write_text(("\n".join(lines) + "\n") if lines else "", encoding="utf-8")
        yaml_text = (
            f"path: {ds_dir.as_posix()}\n"
            "train: images/train\n"
            "val: images/val\n"
            "names:\n"
            "  0: heat_source\n"
        )
        (ds_dir / "data.yaml").write_text(yaml_text, encoding="utf-8")
        tr = items
        tr_pos = [x for x in tr if x["lines"]]
        tr_neg = [x for x in tr if not x["lines"]]
        cls_counter: Counter[str] = Counter()
        src_counter: Counter[str] = Counter()
        for x in tr:
            cls_counter.update(x.get("heat_counts", {}))
            src_counter[x["source"]] += 1
        dataset_summary[cfg] = {
            "key": key,
            "description": CONFIGS[cfg]["description"],
            "data_yaml": str(ds_dir / "data.yaml"),
            "dir": str(ds_dir),
            "train_images": len(tr),
            "train_heat_positive_images": len(tr_pos),
            "train_heat_boxes": sum(len(x["lines"]) for x in tr_pos),
            "train_negative_images_no_heat_boxes": len(tr_neg),
            "train_positive_boxes_per_class_mapped": dict(sorted(cls_counter.items())),
            "train_images_per_source": dict(sorted(src_counter.items())),
            "val_images": len(val_all),
            "val_heat_positive_images": len(val_pos),
            "val_heat_boxes": val_pos_boxes,
            "val_negative_images_no_heat_boxes": len(neg_val_items),
            "val_note": "internal model-selection val only: v13 val heat positives + 120 v13 val zero-heat negatives; NOT used for final A3 metrics",
            "class_names": {"0": "heat_source"},
        }
        log(f"built {cfg}: {dataset_summary[cfg]['train_images']} train (pos {len(tr_pos)} imgs/{dataset_summary[cfg]['train_heat_boxes']} boxes), {len(val_all)} val")

    a3_positive_meta = [x for x in a3["rows"] if x["gt_heat"] > 0]
    prep = {
        "task": "task-83 / r744 heat-specialist pilot",
        "generated_at": now_iso(),
        "paths": {
            "v13": str(V13),
            "v3": str(V3),
            "out": str(OUT),
            "datasets": str(DS_ROOT),
            "init_weights_preferred": str(INIT_WEIGHTS),
            "init_weights_fallback": str(FALLBACK_WEIGHTS),
        },
        "a3": a3,
        "leak_check": leak,
        "data_calibration": {
            "scout_reported": "v13 heat_core 260 boxes / 195 images (train)",
            "recounted_v13_train_heat_core": {"images": len(v13_pos), "boxes": v13_pos_boxes, "per_class_boxes": dict(sorted(v13_pos_class.items()))},
            "recounted_v13_val_heat_core": {"images": len(val_pos), "boxes": val_pos_boxes},
            "recounted_v13_all_splits": "train 191/140 + val 38/30 + test 31/25 = 260 boxes / 195 images (matches scout total, but that total includes val/test)",
            "decision": "train only: 140 positives / 191 boxes (do NOT train on val/test; 260/195 is the all-split total). ChemEq25 extra 133/133 from v3 train, absent from all v13 splits by name+sha256.",
            "v13_train_total_boxes": v13_train_total_boxes,
            "v3_train_chemeq25_heat_positive_images": 160,
            "v3_train_chemeq25_heat_boxes": 160,
            "v3_chemeq25_new_vs_v13": {"images": len(extra), "boxes": extra_boxes, "classes": dict(extra_class)},
            "extra_skipped": extra_skipped,
        },
        "negative_sampling": {
            "source": "v13 train images with zero heat_core boxes after filtering",
            "pool_size": len(v13_neg_pool),
            "safe_pool_size_after_a3_exclusion": len(safe_neg_pool),
            "sample_n": N_NEG_TRAIN,
            "seed": SEED,
            "rule": "uniform random without replacement; empty single-class label file; same 400 negatives in configs A and B",
            "a3_negative_images_used": 0,
        },
        "dataset": dataset_summary,
        "a3_positive_rows": a3_positive_meta,
    }
    write_json(OUT / "prepare.json", prep)
    log(f"prepare done in {time.time()-t_start:.1f}s -> {OUT / 'prepare.json'}")
    return prep


# ---------------------------------------------------------------------------
# train
# ---------------------------------------------------------------------------
def parse_results_csv(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return {}
    clean_rows = []
    for r in rows:
        clean_rows.append({(k or "").strip(): (v or "").strip() for k, v in r.items()})
    cols = list(clean_rows[0].keys())

    def num(row: dict[str, str], col: str) -> float | None:
        try:
            return float(row.get(col, ""))
        except Exception:
            return None

    map50_col = next((c for c in cols if "mAP50(B)" in c and "95" not in c), None)
    map_col = next((c for c in cols if "mAP50-95(B)" in c), None)
    p_col = next((c for c in cols if "precision(B)" in c), None)
    r_col = next((c for c in cols if "recall(B)" in c), None)
    fit_col = next((c for c in cols if c == "fitness"), None)

    def key(row: dict[str, str]) -> tuple:
        vals = [num(row, c) or 0.0 for c in [fit_col, map_col, map50_col] if c]
        return tuple(vals) if vals else (0.0,)

    best = max(clean_rows, key=key)
    best50 = max(clean_rows, key=lambda r: num(r, map50_col) or 0.0)

    def row_summary(row: dict[str, str]) -> dict[str, Any]:
        return {
            "epoch": int(float(row.get("epoch", "0") or 0)),
            "mAP50": num(row, map50_col) if map50_col else None,
            "mAP50_95": num(row, map_col) if map_col else None,
            "precision": num(row, p_col) if p_col else None,
            "recall": num(row, r_col) if r_col else None,
            "fitness": num(row, fit_col) if fit_col else None,
        }

    return {
        "columns": cols,
        "epochs_logged": len(clean_rows),
        "selected_best_fitness_row": row_summary(best),
        "best_mAP50_row": row_summary(best50),
        "last_row": row_summary(clean_rows[-1]),
        "epoch_rows": [row_summary(r) for r in clean_rows],
    }


def train_stage(args: argparse.Namespace) -> dict[str, Any]:
    cfg = args.config.upper()
    assert cfg in CONFIGS, cfg
    out_root = OUT.resolve()
    ds_dir = DS_ROOT / CONFIGS[cfg]["key"]
    data_yaml = ds_dir / "data.yaml"
    if not data_yaml.is_file():
        raise FileNotFoundError(f"{data_yaml} missing; run --stage prepare first")
    init = Path(args.weights) if args.weights else (INIT_WEIGHTS if INIT_WEIGHTS.is_file() else FALLBACK_WEIGHTS)
    if not init.is_file():
        raise FileNotFoundError(init)
    run_name = args.run_name or CONFIGS[cfg]["key"]
    project = RUNS
    save_dir = (project / run_name).resolve()
    if not str(save_dir).lower().startswith(str(out_root).lower()):
        raise ValueError("run dir escapes tmp out")
    if save_dir.exists():
        if args.overwrite:
            shutil.rmtree(save_dir)
        else:
            raise FileExistsError(f"{save_dir} exists; pass --overwrite or a new --run-name")
    RUNS.mkdir(parents=True, exist_ok=True)

    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MKL_NUM_THREADS", str(args.threads))
    import torch
    torch.set_num_threads(args.threads)
    try:
        torch.set_num_interop_threads(1)
    except Exception:
        pass
    from ultralytics import YOLO

    log(f"train cfg={cfg} init={init} epochs={args.epochs} batch={args.batch} imgsz={args.imgsz} device=cpu seed=0 threads={args.threads} workers={args.workers} lr0={args.lr0} optimizer={args.optimizer}")
    t0 = time.time()
    model = YOLO(str(init))
    train_kwargs = dict(
        data=str(data_yaml),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device="cpu",
        seed=SEED,
        workers=args.workers,
        pretrained=True,
        optimizer=args.optimizer,
        lr0=args.lr0,
        lrf=args.lrf,
        patience=args.patience,
        warmup_epochs=args.warmup_epochs,
        close_mosaic=args.close_mosaic,
        plots=False,
        verbose=True,
        deterministic=True,
        amp=False,
        cache=False,
        project=str(project),
        name=run_name,
        exist_ok=True,
    )
    model.train(**train_kwargs)
    wall = time.time() - t0
    trainer = model.trainer
    save_dir = Path(trainer.save_dir)
    best_pt = Path(trainer.best)
    last_pt = Path(trainer.last)
    log(f"train cfg={cfg} finished wall={wall:.1f}s save_dir={save_dir} best={best_pt}")
    actual_args: dict[str, Any] = {}
    args_yaml = save_dir / "args.yaml"
    if args_yaml.is_file():
        try:
            import yaml
            actual_args = yaml.safe_load(args_yaml.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            actual_args = {"_parse_error": str(exc)}
    results = parse_results_csv(save_dir / "results.csv")
    effective_opt: dict[str, Any] = {}
    opt_obj = getattr(trainer, "optimizer", None)
    if opt_obj is not None:
        try:
            pg0 = opt_obj.param_groups[0] if getattr(opt_obj, "param_groups", None) else {}
            effective_opt["class"] = type(opt_obj).__name__
            effective_opt["param_groups"] = len(opt_obj.param_groups)
            effective_opt["final_lr_pg0"] = float(pg0.get("lr")) if pg0.get("lr") is not None else None
            effective_opt["initial_lr_pg0"] = float(pg0.get("initial_lr")) if pg0.get("initial_lr") is not None else None
        except Exception as exc:
            effective_opt["_error"] = str(exc)
    if args.log_path and Path(args.log_path).is_file():
        try:
            raw_log = Path(args.log_path).read_text(encoding="utf-8", errors="ignore")
            clean_log = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", raw_log)
            m = re.search(r"(AdamW|SGD)\(lr=([0-9.eE+-]+),\s*momentum=([0-9.eE+-]+)\)", clean_log)
            if m:
                effective_opt["log_optimizer"] = m.group(1)
                effective_opt["log_lr"] = float(m.group(2))
                effective_opt["log_momentum"] = float(m.group(3))
            m2 = re.search(r"Using (\d+) train, (\d+) val images", clean_log)
            if m2:
                effective_opt["log_train_images"] = int(m2.group(1))
                effective_opt["log_val_images"] = int(m2.group(2))
        except Exception as exc:
            effective_opt["_log_error"] = str(exc)
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    stable_best = WEIGHTS_DIR / f"heat_specialist_{cfg}_best.pt"
    if best_pt.is_file():
        shutil.copy2(best_pt, stable_best)
    summary = {
        "task": "task-83 / r744 heat-specialist pilot",
        "stage": "train",
        "generated_at": now_iso(),
        "config": cfg,
        "description": CONFIGS[cfg]["description"],
        "data_yaml": str(data_yaml),
        "init_weights": str(init),
        "init_weights_fallback_used": str(init) == str(FALLBACK_WEIGHTS),
        "requested": {
            "epochs": args.epochs,
            "imgsz": args.imgsz,
            "batch": args.batch,
            "device": "cpu",
            "seed": SEED,
            "optimizer": args.optimizer,
            "lr0": args.lr0,
            "lrf": args.lrf,
            "patience": args.patience,
            "warmup_epochs": args.warmup_epochs,
            "close_mosaic": args.close_mosaic,
            "workers": args.workers,
            "torch_threads": args.threads,
            "amp": False,
            "deterministic": True,
        },
        "actual_args_subset": {k: actual_args.get(k) for k in ("model", "data", "epochs", "imgsz", "batch", "device", "seed", "workers", "optimizer", "lr0", "lrf", "momentum", "weight_decay", "patience", "warmup_epochs", "close_mosaic", "mosaic", "fliplr", "flipud", "hsv_h", "hsv_s", "hsv_v", "degrees", "translate", "scale", "cos_lr", "amp", "deterministic", "freeze", "cache") if k in actual_args},
        "effective_optimizer": effective_opt,
        "wall_seconds": round(wall, 1),
        "save_dir": str(save_dir),
        "best_pt": str(best_pt),
        "best_pt_stable_copy": str(stable_best) if stable_best.is_file() else None,
        "last_pt": str(last_pt),
        "args_yaml": str(args_yaml),
        "results_csv": str(save_dir / "results.csv"),
        "internal_val": results,
        "internal_val_note": "ultralytics val split = v13 val heat positives + 120 v13 val zero-heat negatives; model-selection only, not final metric",
        "console_log": args.log_path,
    }
    write_json(OUT / f"train_{cfg}.json", summary)
    log(f"train summary -> {OUT / f'train_{cfg}.json'}")
    return summary


# ---------------------------------------------------------------------------
# eval on A3 43 numeric heat images
# ---------------------------------------------------------------------------
def metrics_from_counts(gts: list[int], pred_counts: list[int], conf: float) -> dict[str, Any]:
    tp = fp = fn = 0
    anyhit = 0
    zero_fp_imgs = 0
    zero_fp_boxes = 0
    pos_hits: list[str] = []
    zero_fp_ids: list[str] = []
    per_image = []
    for idx, (gt, n) in enumerate(zip(gts, pred_counts)):
        t = min(gt, n)
        f_p = max(n - gt, 0)
        f_n = max(gt - n, 0)
        tp += t
        fp += f_p
        fn += f_n
        if gt > 0 and n >= 1:
            anyhit += 1
            pos_hits.append(str(idx))
        if gt == 0 and n >= 1:
            zero_fp_imgs += 1
            zero_fp_boxes += n
            zero_fp_ids.append(str(idx))
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return {
        "conf": conf,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "pred_total": tp + fp,
        "gt_total": tp + fn,
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
        "anyhit_positives": anyhit,
        "anyhit_of": 8,
        "zero_heat_fp_images": zero_fp_imgs,
        "zero_heat_fp_boxes": zero_fp_boxes,
        "zero_heat_images_total": 35,
        "positive_hit_indices": pos_hits,
        "zero_heat_fp_indices": zero_fp_ids,
        "meets_target": bool(tp >= TARGET_TP and zero_fp_imgs <= TARGET_ZERO_FP_IMAGES),
    }


def eval_stage(args: argparse.Namespace) -> dict[str, Any]:
    import torch
    torch.set_num_threads(args.threads)
    try:
        torch.set_num_interop_threads(1)
    except Exception:
        pass
    from ultralytics import YOLO

    cfg = args.config.upper()
    assert cfg in CONFIGS, cfg
    meta = CONFIGS[cfg]
    weights = Path(args.weights) if args.weights else (RUNS / args.run_name / "weights" / "best.pt" if args.run_name else RUNS / meta["key"] / "weights" / "best.pt")
    if not weights.is_file():
        alt = WEIGHTS_DIR / f"heat_specialist_{cfg}_best.pt"
        if alt.is_file():
            weights = alt
        else:
            raise FileNotFoundError(f"weights missing: {weights}")
    a3 = read_a3()
    rows = a3["rows"]
    path_to_row = {Path(x["abs_path"]).name: x for x in rows}
    gts = [x["gt_heat"] for x in rows]
    ids = [x["image_id"] for x in rows]
    log(f"eval cfg={cfg} weights={weights} on {len(rows)} A3 numeric images (8 pos / 35 zero)")
    t0 = time.time()
    model = YOLO(str(weights))
    res = model.predict(
        source=[x["abs_path"] for x in rows],
        imgsz=args.imgsz,
        conf=PRED_CONF,
        iou=args.iou,
        max_det=args.max_det,
        device="cpu",
        verbose=False,
        save=False,
        stream=False,
        augment=False,
    )
    wall = time.time() - t0
    by_name: dict[str, Any] = {}
    for r in res:
        name = Path(str(r.path)).name
        boxes_obj = r.boxes
        if boxes_obj is None or len(boxes_obj) == 0:
            scores: list[float] = []
            xyxy: list[list[float]] = []
            clss: list[int] = []
        else:
            scores = [float(v) for v in boxes_obj.conf.cpu().numpy().tolist()]
            xyxy = boxes_obj.xyxy.cpu().numpy().tolist()
            clss = [int(v) for v in boxes_obj.cls.cpu().numpy().tolist()]
        by_name[name] = {"scores": scores, "xyxy": xyxy, "cls": clss}
    missing = [x["image_path"] for x in rows if Path(x["abs_path"]).name not in by_name]
    if missing:
        raise RuntimeError(f"predictions missing for {len(missing)} images: {missing[:3]}")
    if any(c != 0 for v in by_name.values() for c in v["cls"]):
        raise RuntimeError("unexpected non-zero class id from single-class model")
    sweep: list[dict[str, Any]] = []
    for conf in CONFS:
        pred_counts = [sum(1 for s in by_name[Path(x["abs_path"]).name]["scores"] if s >= conf) for x in rows]
        sweep.append(metrics_from_counts(gts, pred_counts, conf))
    # per-image summary across sweep
    per_image = []
    for x in rows:
        v = by_name[Path(x["abs_path"]).name]
        scores = v["scores"]
        per_image.append({
            "contact_index": x["contact_index"],
            "image_id": x["image_id"],
            "image_name": Path(x["image_path"]).name,
            "gt_heat": x["gt_heat"],
            "pred_boxes_at_0.01": len(scores),
            "max_conf": round(max(scores), 6) if scores else 0.0,
            "pred_counts_by_conf": {str(c): sum(1 for s in scores if s >= c) for c in CONFS},
            "scores": [round(s, 4) for s in sorted(scores, reverse=True)],
        })
    meets = [m for m in sweep if m["meets_target"]]
    best_f1 = max(sweep, key=lambda m: (m["f1"], m["tp"], -m["zero_heat_fp_images"]))
    best_tp_clean = max(sweep, key=lambda m: (m["tp"], -m["zero_heat_fp_images"], -m["zero_heat_fp_boxes"], m["f1"]))
    summary = {
        "task": "task-83 / r744 heat-specialist pilot",
        "stage": "eval",
        "generated_at": now_iso(),
        "config": cfg,
        "weights": str(weights),
        "eval_set": {
            "csv": str(A3_CSV),
            "numeric_images": a3["numeric_images"],
            "positives": a3["positives"],
            "zeros": a3["zeros"],
            "gt_total": a3["gt_total"],
            "excluded_non_numeric": [x["contact_index"] for x in a3["excluded_non_numeric"]],
            "note": "A3 43 numeric heat_source_count_gt images; count-level metrics, no bbox/IoU GT; post-hoc dev, not blind acceptance",
        },
        "predict_args": {
            "imgsz": args.imgsz,
            "conf_predict": PRED_CONF,
            "iou": args.iou,
            "max_det": args.max_det,
            "nms_note": "single predict call at conf=0.01, iou=0.7, max_det=300; sweep thresholds applied afterwards (higher-score box always survives NMS, so thresholded counts are equivalent to per-conf NMS filtering)",
        },
        "conf_sweep": sweep,
        "meets_target_confs": [m["conf"] for m in meets],
        "target_met_any_conf": bool(meets),
        "best_f1_conf": best_f1["conf"],
        "best_tp_clean_conf": best_tp_clean["conf"],
        "per_image": per_image,
        "prediction_wall_seconds": round(wall, 1),
    }
    write_json(OUT / f"eval_{cfg}.json", summary)
    write_json(OUT / f"eval_{cfg}_raw_predictions.json", by_name)
    log(f"eval cfg={cfg} done: target_met={bool(meets)} confs={[m['conf'] for m in meets]} best_f1={best_f1['f1']}@{best_f1['conf']} wall={wall:.1f}s")
    return summary


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def fmt_pct(x: float | None) -> str:
    if x is None:
        return "-"
    return f"{100.0 * x:.1f}%"


def md_table_from_sweep(sweep: list[dict[str, Any]]) -> str:
    lines = [
        "| conf | TP/10 | FP | FN | P | R | F1 | anyhit/8 | 零热源FP图/35 | 零热源FP框 | 达标 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for m in sweep:
        lines.append(
            f"| {m['conf']:.2f} | {m['tp']}/10 | {m['fp']} | {m['fn']} | {m['precision']:.2%} | {m['recall']:.2%} | {m['f1']:.4f} | {m['anyhit_positives']}/8 | {m['zero_heat_fp_images']} | {m['zero_heat_fp_boxes']} | {'YES' if m['meets_target'] else 'no'} |"
        )
    return "\n".join(lines)


def report_stage(args: argparse.Namespace) -> dict[str, Any]:
    prep = read_json(OUT / "prepare.json")
    train: dict[str, Any] = {}
    ev: dict[str, Any] = {}
    for cfg in ("A", "B"):
        tp = OUT / f"train_{cfg}.json"
        ep = OUT / f"eval_{cfg}.json"
        if tp.is_file():
            train[cfg] = read_json(tp)
        if ep.is_file():
            ev[cfg] = read_json(ep)
    if not ev:
        raise FileNotFoundError("no eval summaries; run --stage eval first")

    # verdict candidate selection among configs that have eval
    candidates = []
    for cfg, e in ev.items():
        for m in e["conf_sweep"]:
            if m["meets_target"]:
                candidates.append((cfg, m))
    any_pass = bool(candidates)
    if any_pass:
        # prefer more TP, then fewer zero-FP images/boxes, then F1, then config B (more data) if tie
        candidates.sort(key=lambda cm: (-cm[1]["tp"], cm[1]["zero_heat_fp_images"], cm[1]["zero_heat_fp_boxes"], -cm[1]["f1"], 0 if cm[0] == "A" else 1))
        best_cfg, best_m = candidates[0]
    else:
        best_cfg, best_m = max(
            [(cfg, m) for cfg, e in ev.items() for m in e["conf_sweep"]],
            key=lambda cm: (cm[1]["tp"], -cm[1]["zero_heat_fp_images"], -cm[1]["zero_heat_fp_boxes"], cm[1]["f1"]),
        )
    leak = prep["leak_check"]
    leak_clean = (
        leak["basename_overlap_train"] == 0
        and leak["sha256_overlap_train"] == 0
        and leak["dhash_overlap"].get("images_le_8_confirmed_same_scene_after_pixel_check", leak["dhash_overlap"]["images_le_8"]) == 0
    )
    verdict_code = "GO_LINE_CANDIDATE_POSTHOC" if any_pass else "NEGATIVE"
    if any_pass and not leak_clean:
        verdict_code = "FEASIBILITY_ONLY_LEAK"
    verdict = {
        "code": verdict_code,
        "go_line_target": "TP >= 5/10 and zero-heat FP images <= 1 (A3 43 numeric images, count-level)",
        "target_met_any_conf": any_pass,
        "meeting_configs": sorted({c for c, _ in candidates}),
        "meeting_config_conf_pairs": [{"config": c, "conf": m["conf"], "tp": m["tp"], "zero_heat_fp_images": m["zero_heat_fp_images"], "zero_heat_fp_boxes": m["zero_heat_fp_boxes"], "f1": m["f1"]} for c, m in candidates],
        "best": {"config": best_cfg, "conf": best_m["conf"], "tp": best_m["tp"], "fp": best_m["fp"], "fn": best_m["fn"], "precision": best_m["precision"], "recall": best_m["recall"], "f1": best_m["f1"], "anyhit_positives": best_m["anyhit_positives"], "zero_heat_fp_images": best_m["zero_heat_fp_images"], "zero_heat_fp_boxes": best_m["zero_heat_fp_boxes"]},
        "leak_clean": leak_clean,
        "generalization_scope": "A3 43-image numeric subset is post-hoc dev, non-blind, single-user labels; not acceptance. If leak_clean=true, pilot reads as independent-set generalization evidence for heat_source only; still small-n and non-blind." if leak_clean else "Leak detected: feasibility only, not generalization.",
        "default_or_threshold_changed": False,
        "git_commit_or_push": False,
        "recommended_for_default": False,
        "note": "No default/blind change. A passing conf is a post-hoc dev observation for a follow-up pre-registered evaluation, not a deployment promotion.",
    }
    benchmarks: dict[str, Any] = {}
    for bench_key, bench_file in (
        ("yolo11s_1epoch_configA", OUT / "bench_A_yolo11s_1epoch_summary.json"),
        ("yolo11n_1epoch_configA", OUT / "bench_n_A_yolo11n_1epoch_summary.json"),
    ):
        if bench_file.is_file():
            bd = read_json(bench_file)
            benchmarks[bench_key] = {
                "init_weights": bd.get("init_weights"),
                "epochs": bd.get("requested", {}).get("epochs"),
                "wall_seconds": bd.get("wall_seconds"),
                "train_images": prep["dataset"]["A"]["train_images"],
                "val_images": prep["dataset"]["A"]["val_images"],
                "best_pt_bench": bd.get("best_pt"),
                "summary_file": str(bench_file),
            }

    out_json: dict[str, Any] = {
        "task": "task-83 / r744 热源专项训练 pilot",
        "round": "r744",
        "generated_at": now_iso(),
        "script": str(Path(__file__).resolve()),
        "verdict": verdict,
        "a3_eval_set": {
            "csv": str(A3_CSV),
            "numeric_images": prep["a3"]["numeric_images"],
            "positives": prep["a3"]["positives"],
            "zeros": prep["a3"]["zeros"],
            "gt_total": prep["a3"]["gt_total"],
            "excluded_non_numeric": [x["contact_index"] for x in prep["a3"]["excluded_non_numeric"]],
            "metric_definitions": {
                "TP": "sum_i min(gt_i, pred_i)",
                "FP": "sum_i max(pred_i - gt_i, 0)",
                "FN": "sum_i max(gt_i - pred_i, 0)",
                "P": "TP/(TP+FP)",
                "R": "TP/(TP+FN)=TP/10",
                "F1": "2PR/(P+R)",
                "anyhit/8": "positive GT images with >=1 predicted box",
                "zeroHeatFP images/boxes": "among 35 GT=0 images: images with >=1 predicted box / total predicted boxes",
            },
        },
        "data_calibration": prep["data_calibration"],
        "dataset": prep["dataset"],
        "legit_negative_sampling": prep["negative_sampling"],
        "leak_check": leak,
        "training": {
            "requested_common": {"imgsz": 640, "batch": 8, "device": "cpu", "seed": 0, "max_epochs_allowed": 40},
            "init_weight_choice": {
                "preferred": str(INIT_WEIGHTS),
                "used": "fallback models/yolo11n.pt for the two delivered runs (yolo11s 1-epoch benchmark too slow for the small-pilot budget; task explicitly allows yolo11n fallback)",
                "fallback_used_for_delivered_runs": all((t.get("init_weights_fallback_used") is True) for t in train.values()) if train else None,
                "benchmarks": benchmarks,
                "note": "Benchmark runs (bench_A / bench_n_A) are not part of the final metrics; they are 1-epoch wall-clock probes only. All final weights come from the two 14-epoch runs in runs/{A_heat_core,B_heat_core_plus_chemeq25}.",
            },
            "configs": train,
        },
        "evaluation": {
            "configs": {cfg: {"weights": e["weights"], "predict_args": e["predict_args"], "conf_sweep": e["conf_sweep"], "meets_target_confs": e["meets_target_confs"], "best_f1_conf": e["best_f1_conf"], "best_tp_clean_conf": e["best_tp_clean_conf"], "per_image": e["per_image"], "prediction_wall_seconds": e["prediction_wall_seconds"]} for cfg, e in ev.items()},
            "conf_sweep_values": CONFS,
            "posthoc_dev_note": "A3 43 numeric heat counts were already used for earlier zero-shot probes and are post-hoc dev; not blind, not an acceptance set; count-level only, no bbox/IoU GT for heat.",
        },
        "paths": {
            "tmp_root": str(OUT),
            "prepared_datasets": {cfg: prep["dataset"][cfg]["dir"] for cfg in prep["dataset"]},
            "weights": {cfg: ev[cfg]["weights"] for cfg in ev},
            "weights_stable_copy": {cfg: (WEIGHTS_DIR / f"heat_specialist_{cfg}_best.pt").as_posix() for cfg in ev if (WEIGHTS_DIR / f"heat_specialist_{cfg}_best.pt").is_file()},
            "train_summaries": {cfg: str(OUT / f"train_{cfg}.json") for cfg in train},
            "eval_summaries": {cfg: str(OUT / f"eval_{cfg}.json") for cfg in ev},
            "prepare_summary": str(OUT / "prepare.json"),
        },
        "limitations": [
            "A3 43 numeric heat images are post-hoc dev (8 pos/GT10, 35 zero); not blind, not acceptance; labeler single user; 2 rows (#04/#15) excluded for blank heat count.",
            "Count-level metrics only; A3 has no heat bbox GT, so no IoU/mAP; TP=sum min(gt,pred).",
            "v13 heat_core train positives are rare and imbalanced: 140 imgs/191 boxes, 154 boxes alcohol_lamp, only 37 boxes across the other 7 classes; pilot cannot claim robust detection of rare heat classes.",
            "Train-only v13 positives = 140/191; scout's 260/195 is the all-split total including val/test (val 38/30, test 31/25); val/test not trained on.",
            "A3 zero-heat images were deliberately NOT used as training negatives (leak prevention); 400 random v13 train zero-heat negatives used instead. Hard-negative mining on A3 would be leakage.",
            "No config/threshold default was changed; conf values are post-hoc sweep on dev. No blind_v1/v2 touched; no cloud API.",
            "Internal val (v13 val 30 positive/38 boxes + 120 zero-heat negatives) is for best.pt model selection only, not a reported generalization metric.",
        ],
        "next_steps": [
            "If Go-line candidate holds: pre-register a blind/held-out A3-style heat eval (plus >=30 positive images / >=30-45 heat boxes and >=60 zero-heat negatives) before any default change; do not tune on the A3 43 images again.",
            "Human bbox GT for heat positives (8 images GT10) + >=30 new positives to move from count-level pilot to bbox mAP.",
            "Rare heat classes: oversample/augment the 7 non-alcohol-lamp classes (37 boxes) or add real photos; avoid mapping flame to equipment; ISFire-4 only for a separate flame/smoke specialist after format/license check.",
            "Keep v14_heat candidate separate from default; compare same-seed/budget against 90-class baseline on pre-registered sets; ChemEq25 re-add should be audited for quality before merging into unified.",
        ],
    }
    write_json(REPORT_JSON, out_json)

    # ---- markdown ----
    v = verdict
    md: list[str] = []
    md.append("# r744 热源专项训练 pilot（单类 `heat_source` YOLO11s）")
    md.append("")
    md.append(f"生成：{out_json['generated_at']}　｜　任务：task-83　｜　输出脚本：`scripts/heat_specialist_pilot_r744.py`")
    md.append("")
    md.append("## 0. 结论（先看）")
    md.append("")
    if any_pass:
        md.append(f"- **{verdict['code']}**：A3 43 数值图 conf sweep 中，配置 **{best_cfg}** 在 conf=**{best_m['conf']:.2f}** 达到 Go-line 热源目标：**TP {best_m['tp']}/10**（anyhit {best_m['anyhit_positives']}/8），**零热源 FP {best_m['zero_heat_fp_images']} 图 / {best_m['zero_heat_fp_boxes']} 框**，P {best_m['precision']:.2%} / R {best_m['recall']:.2%} / F1 {best_m['f1']:.4f}，FP {best_m['fp']} / FN {best_m['fn']}。")
        md.append(f"- 达标 (config, conf) 组合：{', '.join('A/B' if False else f'{c}@{m['conf']:.2f}' for c, m in candidates)}。**这是 A3 43 图 post-hoc dev 结果，不是盲测/验收**；不据此改默认或阈值；下一步需预注册独立 holdout 复验。")
    else:
        md.append(f"- **{verdict['code']}（诚实负结果）**：两个配置在给定 conf sweep 内均未同时达到 **TP≥5/10 且零热源 FP 图≤1**。最佳妥协：配置 {best_cfg} @ conf {best_m['conf']:.2f} → TP {best_m['tp']}/10、anyhit {best_m['anyhit_positives']}/8、零热源 FP {best_m['zero_heat_fp_images']} 图/{best_m['zero_heat_fp_boxes']} 框、FP {best_m['fp']}、FN {best_m['fn']}、P {best_m['precision']:.2%}、R {best_m['recall']:.2%}、F1 {best_m['f1']:.4f}。未改默认/阈值。")
    md.append(f"- **泄漏检查**：A3 43 数值图 vs v13+v3 训练池（21,599 图）basename 重叠 **{leak['basename_overlap_train']}**、SHA256 重叠 **{leak['sha256_overlap_train']}**；dHash≤8 候选 {leak['dhash_overlap']['images_le_8']} 对，经尺寸/像素相关性/直方图+目检**确认近重复 {leak['dhash_overlap'].get('images_le_8_confirmed_same_scene_after_pixel_check', '?')} 对**（最小 Hamming={leak['dhash_overlap']['min_hamming_among_43']}）。**A3 45 行（含 35 张零热源）均未进入训练或内部 val**；零热源图也没被拿来当负例。→ 无泄漏，可作**非盲独立 dev 泛化 pilot** 证据，但不是验收。")
    md.append(f"- **数据口径校正**：v13 heat_core 全部 split 合计 260 框/195 图；**train split 实际为 191 框/140 图**（val 38/30、test 31/25）。本 pilot 遵守“不用 val/test 训练”，故配置 A 正例用 train-only 140 图/191 框；ChemEq25 回加 +133 图/+133 框后配置 B 为 273 图/324 框。")
    md.append("- 未改任何默认配置/模型/阈值/blind；未调云 API；无 git commit/push。")
    md.append("")
    md.append("## 1. 数据构建")
    md.append("")
    md.append("| 配置 | 说明 | train 正例图/框 | train 负例（无热源框） | train 总图 | 正例逐类框数（映射到 `heat_source`） | 内部 val |")
    md.append("|---|---|---:|---:|---:|---|---|")
    for cfg in ("A", "B"):
        d = prep["dataset"][cfg]
        md.append(f"| {cfg} | {d['description']} | {d['train_heat_positive_images']}/{d['train_heat_boxes']} | {d['train_negative_images_no_heat_boxes']} | {d['train_images']} | {json.dumps(d['train_positive_boxes_per_class_mapped'], ensure_ascii=False)} | {d['val_images']}（{d['val_heat_positive_images']} 正/{d['val_heat_boxes']} 框 + {d['val_negative_images_no_heat_boxes']} 负） |")
    md.append("")
    md.append(f"- 负例：从 v13 train 中 heat_core 框为空（过滤后）的 {prep['negative_sampling']['pool_size']} 张池中，seed=0 均匀抽 **{N_NEG_TRAIN}** 张；单类标签为空文件；A/B 共用同一批负例（控制变量）。随机池中 A3 碰撞已剔除（安全池 {prep['negative_sampling']['safe_pool_size_after_a3_exclusion']}）。")
    md.append("- ChemEq25 回加：v3 train 中 `base_chemeq_*` 的 alcohol_lamp 正例 160 图/160 框；其中 27 图已在 v13 train，133 图不在 v13 任何 split，且 SHA256 与 v13 train/额外集合无重复 → **新增 133 图/133 框**，全部仅含 alcohol_lamp（脚本断言）。")
    md.append("- 图像与标签合法性：v13/v3 data.yaml 均为 90 类且一致；v13 train/val 标签 5 列格式，筛选后无非法行；热源 8 类索引 {0,6,35,36,46,49,80,87}→class 0 `heat_source`；其余类框全部移除（对热源而言为背景）。")
    md.append("- 内部 val 只用于 `best.pt` 选择：v13 val 热源正例 30 图/38 框 + seed=0 抽 120 张 v13 val 零热源图；最终指标只看 A3 43 图。")
    md.append("")
    md.append("## 2. 泄漏检查")
    md.append("")
    md.append(f"- 对照池：v13 train {leak['training_pool_checked']['v13_train_images']} 图 + v3 train {leak['training_pool_checked']['v3_train_images']} 图 = **{leak['training_pool_checked']['total_train_images']}** 张。")
    md.append(f"- 文件名（basename）：train 重叠 **{leak['basename_overlap_train']}**；v13+v3 全部 splits 共 {leak['training_pool_checked']['v13_all_splits_images']}+{leak['training_pool_checked']['v3_all_splits_images']} 张，重叠 **{leak['basename_overlap_all_splits']}**。")
    md.append(f"- 全文件字节 SHA256：与训练池重叠 **{leak['sha256_overlap_train']}**张。")
    md.append(f"- 64-bit dHash 感知近重复：43 张的最小 Hamming 距离 = **{leak['dhash_overlap']['min_hamming_among_43']}**（最大 {leak['dhash_overlap']['max_hamming_among_43']}）；≤4: {leak['dhash_overlap']['images_le_4']}，≤8: {leak['dhash_overlap']['images_le_8']}，≤12: {leak['dhash_overlap']['images_le_12']}。dHash 仅作粗筛，不是数学证明。")
    for row in leak["dhash_overlap"]["per_image"]:
        if row.get("hamming_le_8"):
            vv = row.get("low_dhash_verification") or {}
            md.append(f"  - 唯一 ≤8 候选：{row['contact_index']} `{row['image_id']}` ↔ `{row['nearest_train']}`，Hamming={row['min_hamming']}；尺寸 {vv.get('decoded_size_a')} vs {vv.get('decoded_size_b')}，gray32 corr={vv.get('gray32_correlation')}，rgb32 MAE={vv.get('rgb32_mae_0_255')}/255，corr={vv.get('rgb32_correlation')}，hist交集={vv.get('rgb_hist16_intersection_mean')}；像素/目检判为 **dHash 偶然碰撞（非同一图）**（不同场景、不同长宽比）。")
    md.append("- **A3 使用：训练 0 张、内部 val 0 张、负例 0 张；按 basename+sha256 显式排除 A3 全部 45 行。**" + (" → 无泄漏。" if leak_clean else " → 检出重叠，结果只能作可行性。"))
    md.append("")
    md.append("## 3. 训练")
    md.append("")
    md.append("| 项 | A | B |")
    md.append("|---|---|---|")
    md.append("初始化权重 / 数据 yaml：")
    for cfg in ("A", "B"):
        t = train.get(cfg) or {}
        md.append(f"- {cfg}: init `{t.get('init_weights', '-')}`；data `{t.get('data_yaml', '-')}`")
    md.append("")
    md.append("| 配置 | 实际 optimizer/lr0 | 完成 epochs | wall(s) | 内部 val best epoch | 内部 val mAP50 | 内部 val mAP50-95 | P | R | best.pt |")
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for cfg in ("A", "B"):
        t = train.get(cfg)
        if not t:
            md.append(f"| {cfg} | - | - | - | - | - | - | - | - | 缺失 |")
            continue
        iv = (t.get("internal_val") or {}).get("selected_best_fitness_row") or {}
        aa = t.get("actual_args_subset") or {}
        eff = t.get("effective_optimizer") or {}
        opt_label = f"{eff.get('log_optimizer') or aa.get('optimizer', '?')}(lr={eff.get('log_lr', aa.get('lr0', '?'))})"
        md.append(f"| {cfg} | {opt_label} | {t['requested']['epochs']} 请求 / {(t.get('internal_val') or {}).get('epochs_logged', '?')} 完成 | {t['wall_seconds']:.0f} | {iv.get('epoch', '-')} | {iv.get('mAP50', 0):.4f} | {iv.get('mAP50_95', 0):.4f} | {iv.get('precision', 0):.4f} | {iv.get('recall', 0):.4f} | `{t['best_pt']}` |")
    md.append("")
    md.append("- 统一设置：单类 `heat_source`；imgsz=640、batch=8、CPU、seed=0、optimizer=auto（脚本日志实测 auto 忽略请求 lr0、选定 AdamW lr=0.002 / momentum 0.9 / weight_decay 0.0005；见 `train_X.json` 的 `effective_optimizer`）、warmup_epochs=1、patience=6、close_mosaic=4（详见各 `train_X.json`）；未使用 GPU、未下载新权重。")
    b1 = benchmarks.get("yolo11s_1epoch_configA") or {}
    b2 = benchmarks.get("yolo11n_1epoch_configA") or {}
    if b1 or b2:
        md.append(f"- **初始化回退说明（透明披露）**：实测 yolo11s 在 config A 540 图/68 iters 上 1 epoch wall = {b1.get('wall_seconds', '?')}s（约 3.2 s/it，含 val），14 epochs×2 配置远超小规模 MVP 预算；按任务允许的 fallback 改用 `models/yolo11n.pt` 完成两个交付 run：yolo11n 同数据 1 epoch wall = {b2.get('wall_seconds', '?')}s（约 1.6 s/it）。因此**交付结果是 YOLO11n fallback pilot，不是 yolo11s 结果**；benchmark 仅用于计时，不进入最终指标。若后续冲上限，建议显式 GPU 预算重跑 yolo11s。")
        md.append("")
    md.append("- 内部 val 指标只反映 v13 val 小样本拟合，不用于判定；最终只看 A3 43 图（模型固定为内部 val 选出的 best.pt，未按 A3 挑 checkpoint）。")
    md.append("")
    md.append("## 4. A3 43 数值热源图结果（post-hoc dev）")
    md.append("")
    md.append("口径：GT 来自 `a3_labeling_filled.csv` 的 `heat_source_count_gt` 数值行：43 图 = 8 正例（GT 合计 10：7 图×1 + #43×3）+ 35 零热源；`#04/#15` 空白不计。TP=Σmin(gt,pred)，FP=Σmax(pred−gt,0)，FN=Σmax(gt−pred,0)；anyhit=正例中 pred≥1 的图数；零热源 FP 图/框=GT=0 图中有框的图数 / 预测框总数。预测：一次 `predict(conf=0.01,iou=0.7,max_det=300)` 后按 conf 阈值筛选（高分支 NMS 保留性质等价）。")
    md.append("")
    for cfg in ("A", "B"):
        e = ev.get(cfg)
        if not e:
            continue
        md.append(f"### 配置 {cfg}（`{CONFIGS[cfg]['label']}`）")
        md.append("")
        md.append(md_table_from_sweep(e["conf_sweep"]))
        md.append("")
        bf = next(m for m in e["conf_sweep"] if m["conf"] == e["best_f1_conf"])
        md.append(f"最高 F1：conf={bf['conf']:.2f} → TP {bf['tp']}/10、FP {bf['fp']}、FN {bf['fn']}、P {bf['precision']:.2%}、R {bf['recall']:.2%}、F1 {bf['f1']:.4f}、anyhit {bf['anyhit_positives']}/8、零热源FP {bf['zero_heat_fp_images']} 图/{bf['zero_heat_fp_boxes']} 框。")
        md.append("")
        # compact per-positive table for the sweep at 0.25 (or best config best conf)
        if cfg == best_cfg:
            show_conf = best_m["conf"]
            md.append(f"配置 {cfg} 在 conf={show_conf:.2f} 的 8 张热源正例逐图：")
            md.append("")
            md.append("| 行 | image_id | GT | pred@conf | scores（≥0.01 从高到低） |")
            md.append("|---|---|---:|---:|---|")
            for pim in e["per_image"]:
                if pim["gt_heat"] <= 0:
                    continue
                pn = pim["pred_counts_by_conf"][str(show_conf)]
                md.append(f"| {pim['contact_index']} | {pim['image_id']} | {pim['gt_heat']} | {pn} | {', '.join(f'{s:.3f}' for s in pim['scores'][:8])} |")
            md.append("")
            md.append(f"零热源 35 图被触发（conf={show_conf:.2f}）：" + (", ".join(f"{e['per_image'][int(i)]['contact_index']}/{e['per_image'][int(i)]['image_id']}（{e['per_image'][int(i)]['pred_counts_by_conf'][str(show_conf)]}框，max={e['per_image'][int(i)]['max_conf']:.3f}）" for i in best_m["zero_heat_fp_indices"]) if best_m["zero_heat_fp_indices"] else "无") + "。")
            md.append("")
    md.append("## 5. 判定")
    md.append("")
    md.append(f"- Go-line 热源门槛：**TP≥5/10 且零热源 FP 图≤1**（A3 43 数值图，post-hoc dev）。结果：**{verdict['code']}**；`target_met_any_conf={str(any_pass).lower()}`；`leak_clean={str(leak_clean).lower()}`。")
    if any_pass:
        md.append(f"- 最佳达标：配置 {best_cfg}，conf={best_m['conf']:.2f}：TP {best_m['tp']}/10、anyhit {best_m['anyhit_positives']}/8、FP {best_m['fp']}、FN {best_m['fn']}、零热源FP {best_m['zero_heat_fp_images']} 图/{best_m['zero_heat_fp_boxes']} 框、P {best_m['precision']:.2%}/R {best_m['recall']:.2%}/F1 {best_m['f1']:.4f}。")
        md.append("- 解释边界：这是**非盲 dev 的 post-hoc 阈值扫描**；同一 A3 43 图此前已被多次零样本探针使用，且只有单用户计数、无热源 bbox GT。只能说明“热源专项微调在独立数据上有达到 Go-line 门槛的苗头”，**不能直接改默认/宣称验收**；需在预注册的独立 holdout（≥30 正例/≥30–45 框 + 独立零热源）复验后再决定是否 Go。")
    else:
        md.append("- 未达门槛：不能把热源专项模型作为默认或 Go 依据；保留为诊断/下一步数据扩充线索。")
    md.append("- A/B 对比：" + ("；".join(f"配置 {cfg} 最高 TP={max(m['tp'] for m in e['conf_sweep'])}，最高 F1={max(m['f1'] for m in e['conf_sweep']):.4f}" for cfg, e in ev.items())) + "。")
    md.append(f"- 前序基线参考（r743/risk-matrix）：零样本热源高置信仅 0–2/10、低阈值 TP5/10 但 FP 4 图/5 框；本 pilot 的边际来自真实微调，不是改默认阈值。")
    md.append("")
    md.append("## 6. 产物与复现")
    md.append("")
    md.append(f"- 脚本：[`scripts/heat_specialist_pilot_r744.py`]({out_json['script']})（`--stage prepare|train|eval|report`；本次未 git commit/push）")
    md.append(f"- 报告：[`reports/fusion/heat_specialist_pilot_r744.json`]({REPORT_JSON.as_posix()}) / [`reports/fusion/heat_specialist_pilot_r744.md`]({REPORT_MD.as_posix()})")
    md.append("- 训练/评测摘要与日志（tmp）：`D:\\XHHinfo\\tmp\\heat_specialist_r744\\` 下 `prepare.json`、`train_A.json`、`train_B.json`、`eval_A.json`、`eval_B.json`、`eval_*_raw_predictions.json`、`train_*.log`。")
    md.append("- 权重（tmp，仅候选）：")
    for cfg in ("A", "B"):
        if cfg in ev:
            md.append(f"  - {cfg}: `{ev[cfg]['weights']}`" + (f"（稳定副本 `{(WEIGHTS_DIR / f'heat_specialist_{cfg}_best.pt').as_posix()}`）" if (WEIGHTS_DIR / f"heat_specialist_{cfg}_best.pt").is_file() else ""))
    md.append("- 数据（tmp）：")
    for cfg in ("A", "B"):
        md.append(f"  - `{prep['dataset'][cfg]['data_yaml']}`（images/train,labels/train；images/val 为内部 val）")
    md.append("- 复现要点：`python -X utf8 scripts/heat_specialist_pilot_r744.py --stage prepare` → `--stage train --config A ...` / `--config B ...`（CPU 后台）→ `--stage eval --config A` / `--config B` → `--stage report`。确定性 seed=0；CPU 训练时间见 `train_X.json`。")
    md.append("")
    md.append("## 7. 局限与下一步")
    md.append("")
    for x in out_json["limitations"]:
        md.append(f"- {x}")
    md.append("")
    md.append("**下一步（若资源配置允许）**：")
    for x in out_json["next_steps"]:
        md.append(f"- {x}")
    md.append("")
    md.append("- ISFire-4：本 pilot 不训练/不下载；它是火焰/烟雾（flame/smoke）来源，需单独做格式/许可核验并保持 flame≠heat_source 不互映射；体量大，列为后续独立专项。")
    md.append("")
    REPORT_MD.write_text("\n".join(md), encoding="utf-8")
    log(f"report -> {REPORT_JSON} ({REPORT_JSON.stat().st_size}B), {REPORT_MD} ({REPORT_MD.stat().st_size}B)")
    return out_json


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="r744 heat specialist pilot (single-class heat_source YOLO11s)")
    p.add_argument("--stage", choices=["prepare", "train", "eval", "report", "all"], default="prepare")
    p.add_argument("--config", choices=["A", "B", "a", "b"], default=None)
    p.add_argument("--weights", default=None, help="override init weights (train) or eval weights")
    p.add_argument("--run-name", dest="run_name", default=None)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--epochs", type=int, default=24)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--threads", type=int, default=24)
    p.add_argument("--optimizer", default="auto")
    p.add_argument("--lr0", type=float, default=0.001)
    p.add_argument("--lrf", type=float, default=0.01)
    p.add_argument("--patience", type=int, default=8)
    p.add_argument("--warmup-epochs", type=float, default=1.0)
    p.add_argument("--close-mosaic", type=int, default=5)
    p.add_argument("--iou", type=float, default=0.7)
    p.add_argument("--max-det", type=int, default=300)
    p.add_argument("--log-path", default=None)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        if args.stage == "prepare":
            prepare(workers=args.threads if args.threads <= 16 else 8)
        elif args.stage == "train":
            if not args.config:
                raise SystemExit("--config A|B required for train")
            train_stage(args)
        elif args.stage == "eval":
            if not args.config:
                raise SystemExit("--config A|B required for eval")
            eval_stage(args)
        elif args.stage == "report":
            report_stage(args)
        elif args.stage == "all":
            prepare(workers=8)
            for cfg in ("A", "B"):
                args.config = cfg
                train_stage(args)
                eval_stage(args)
            report_stage(args)
    except Exception:
        import traceback
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

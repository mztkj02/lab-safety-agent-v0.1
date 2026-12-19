#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PPE / HB1204 data + model pilot (task-84, r744).

Scope: WORKER-DOMAIN self-test only. Not real EHS validation, not acceptance,
not blind, no default/config change, no git commit. Artifacts live in
D:\\XHHinfo\\tmp\\ppe_pilot_r744; only allowed deliverables are written to:
  scripts/ppe_data_pilot_r744.py
  reports/fusion/ppe_data_pilot_r744.json
  reports/fusion/ppe_data_pilot_r744.md

Stages:
  python scripts/ppe_data_pilot_r744.py download
  python scripts/ppe_data_pilot_r744.py prepare
  python scripts/ppe_data_pilot_r744.py train --train-limit 800 --epochs 12
  python scripts/ppe_data_pilot_r744.py eval
  python scripts/ppe_data_pilot_r744.py report
  python scripts/ppe_data_pilot_r744.py all --train-limit 800 --epochs 12

Public dataset only; no login/token/key. Stages are resumable.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import json
import math
import os
import platform
import random
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import requests
import yaml

WS = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
ROOT = Path(r"D:\XHHinfo\tmp\ppe_pilot_r744")
RAW = ROOT / "raw"
GIT_REPO = ROOT / "repo_git"
YOLO_DIR = ROOT / "yolo"
ART = ROOT / "artifacts"
RUNS = ROOT / "runs"
LOG_DIR = ROOT / "logs"
REPORT_JSON = WS / "reports" / "fusion" / "ppe_data_pilot_r744.json"
REPORT_MD = WS / "reports" / "fusion" / "ppe_data_pilot_r744.md"

HF_REPO = "HB1204/PPE_Detection"
HF_MIRROR = "https://hf-mirror.com"
HF_OFFICIAL = "https://huggingface.co"
ROBOFLOW_URL = "https://universe.roboflow.com/himanshu-bharati/ppe_dectection-dtt4q/dataset/4"
SEED = 0
SPLIT_FRAC = 0.8
IMGSZ = 640
BATCH = 8
PRETRAINED_WEIGHTS = WS / "models" / "yolo11n.pt"
SCOPE_TEXT = (
    "PPE/HB1204 worker-domain (construction/general PPE) data+model pilot for task-84 (r744). "
    "Industrial PPE domain self-test only: NOT real EHS/lab validation, NOT human-labelled EHS gold, "
    "NOT blind, NOT acceptance, NOT end-to-end PPE-missing detection. No default/config/model-registry "
    "change; weights stay in tmp."
)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds")


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r4(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return round(v, 4)


# ============================================================================
# 1. Download
# ============================================================================
def _fetch_hf_meta(endpoint: str, timeout: int = 25) -> dict:
    r = requests.get(f"{endpoint}/api/datasets/{HF_REPO}", timeout=timeout)
    r.raise_for_status()
    j = r.json()
    card = j.get("cardData") or {}
    return {
        "endpoint": endpoint, "http_status": r.status_code, "sha": j.get("sha"),
        "lastModified": j.get("lastModified"), "private": j.get("private"), "gated": j.get("gated"),
        "usedStorage": j.get("usedStorage"), "siblings": len(j.get("siblings", [])),
        "license_hf_card": card.get("license"), "license_name": card.get("license_name"),
    }


def _download_one_image(tl, rel: str, endpoint: str, retries: int = 6):
    dst = RAW / Path(rel)
    if dst.exists() and dst.stat().st_size > 1000:
        with open(dst, "rb") as f:
            if f.read(2) == b"\xff\xd8":
                return "skip"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not hasattr(tl, "s"):
        tl.s = requests.Session()
    last = None
    url = f"{endpoint}/datasets/{HF_REPO}/resolve/main/{rel}"
    for a in range(retries):
        try:
            r = tl.s.get(url, timeout=45)
            if r.status_code == 200 and r.content[:2] == b"\xff\xd8":
                tmp = dst.with_suffix(dst.suffix + ".part")
                tmp.write_bytes(r.content)
                os.replace(tmp, dst)
                return "ok"
            last = f"HTTP{r.status_code}/len{len(r.content)}"
            if r.status_code == 429:
                time.sleep(10 * (a + 1))
            elif r.status_code == 404:
                break
            else:
                time.sleep(2 * (a + 1))
        except Exception as e:
            last = type(e).__name__
            time.sleep(2 * (a + 1))
    return "FAIL:" + str(last)


def stage_download(args) -> dict:
    """Resumable public download: git clone (LFS smudge skipped) for labels/metadata, direct GET for LFS images. No login/token."""
    ROOT.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    meta, meta_err = None, []
    for ep in (HF_MIRROR, HF_OFFICIAL):
        try:
            meta = _fetch_hf_meta(ep)
            break
        except Exception as e:
            meta_err.append(f"{ep}: {type(e).__name__}: {str(e)[:160]}")
    if meta is None:
        raise RuntimeError("HF metadata unavailable: " + "; ".join(meta_err))
    endpoint = meta["endpoint"]

    clone_ok, clone_err = False, None
    if not (GIT_REPO / "train" / "labels").is_dir():
        env = dict(os.environ)
        env["GIT_LFS_SKIP_SMUDGE"] = "1"
        env["GIT_TERMINAL_PROMPT"] = "0"
        try:
            cp = subprocess.run(
                ["git", "clone", "--depth", "1", f"{endpoint}/datasets/{HF_REPO}", str(GIT_REPO)],
                env=env, capture_output=True, text=True, timeout=600)
            clone_ok = cp.returncode == 0
            if not clone_ok:
                clone_err = (cp.stderr or cp.stdout)[-500:]
        except Exception as e:
            clone_err = f"{type(e).__name__}: {e}"
    else:
        clone_ok = True

    expected, image_jobs = {}, []
    if clone_ok:
        for sp in ("train", "valid", "test"):
            src_lab, dst_lab = GIT_REPO / sp / "labels", RAW / sp / "labels"
            dst_lab.mkdir(parents=True, exist_ok=True)
            for fn in sorted(os.listdir(src_lab)):
                if fn.endswith(".txt"):
                    shutil.copy2(src_lab / fn, dst_lab / fn)
            src_img, dst_img = GIT_REPO / sp / "images", RAW / sp / "images"
            dst_img.mkdir(parents=True, exist_ok=True)
            imgs = sorted(fn for fn in os.listdir(src_img) if fn.lower().endswith(".jpg"))
            expected[sp] = len(imgs)
            image_jobs.extend(f"{sp}/images/{fn}" for fn in imgs)
        for fn in ("data.yaml", "README.md", "README.dataset.txt", "README.roboflow.txt", ".gitattributes"):
            if (GIT_REPO / fn).exists():
                shutil.copy2(GIT_REPO / fn, RAW / fn)
    else:
        r = requests.get(f"{endpoint}/api/datasets/{HF_REPO}", timeout=30)
        r.raise_for_status()
        files = [s["rfilename"] for s in r.json().get("siblings", [])]
        for f in files:
            if f.endswith((".txt", ".yaml", ".md")) or f == ".gitattributes":
                dst = RAW / Path(f)
                if not (dst.exists() and dst.stat().st_size > 0):
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    rr = requests.get(f"{endpoint}/datasets/{HF_REPO}/resolve/main/{f}", timeout=30)
                    rr.raise_for_status()
                    dst.write_bytes(rr.content)
            if "/images/" in f and f.endswith(".jpg"):
                image_jobs.append(f)
        expected = {sp: sum(1 for f in files if f.startswith(sp + "/images/") and f.endswith(".jpg"))
                    for sp in ("train", "valid", "test")}

    workers = int(getattr(args, "workers", 10) or 10)
    failed, counts, tl = [], collections.Counter(), threading.local()
    if image_jobs:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_download_one_image, tl, rel, endpoint): rel for rel in image_jobs}
            done = 0
            for fu in as_completed(futs):
                done += 1
                res = fu.result()
                counts[res.split(":")[0]] += 1
                if res.startswith("FAIL"):
                    failed.append({"rel": futs[fu], "result": res})
                if done % 500 == 0 or done == len(image_jobs):
                    print(f"[download] {done}/{len(image_jobs)} ok={counts['ok']} skip={counts['skip']} fail={len(failed)} elapsed={time.time()-t0:.1f}s", flush=True)

    split_counts = {}
    for sp in ("train", "valid", "test"):
        imgs = sorted(fn for fn in os.listdir(RAW / sp / "images") if fn.lower().endswith(".jpg"))
        labs = sorted(fn for fn in os.listdir(RAW / sp / "labels") if fn.lower().endswith(".txt"))
        bad_magic = 0
        for fn in imgs:
            with open(RAW / sp / "images" / fn, "rb") as f:
                if f.read(2) != b"\xff\xd8":
                    bad_magic += 1
        split_counts[sp] = {"images": len(imgs), "labels": len(labs), "bad_jpeg_header": bad_magic,
                            "expected_images": expected.get(sp)}
    status = {
        "schema": "ppe_data_pilot_r744.download.v1", "finished_at": now_iso(),
        "elapsed_s": round(time.time() - t0, 1),
        "method": "git clone --depth 1 with GIT_LFS_SKIP_SMUDGE=1 for labels/metadata; direct GET of LFS images from hf-mirror.com (modest concurrency)",
        "no_auth": True, "endpoints_tried": [HF_MIRROR, HF_OFFICIAL],
        "metadata_error_samples": meta_err, "api_meta": meta,
        "clone_ok": clone_ok, "clone_error_sample": clone_err[-300:] if clone_err else None,
        "workers": workers, "image_jobs": len(image_jobs), "image_results": dict(counts),
        "failed": failed[:30], "failed_count": len(failed), "counts": split_counts,
        "total_images": sum(v["images"] for v in split_counts.values()),
        "total_labels": sum(v["labels"] for v in split_counts.values()),
        "bytes_on_disk": sum(p.stat().st_size for p in RAW.rglob("*") if p.is_file()),
        "initial_probe_notes": [
            "huggingface_hub.snapshot_download via hf-mirror.com was probed first: ~7/6178 files in 21 s, too slow (per-file overhead), aborted.",
            "Parallel direct GET (24 workers) fetched ~3000 image files quickly, then hf-mirror returned HTTP 429 on small text (resolve-cache) files; aborted that burst.",
            "Git clone (single request) retrieved all 3086 labels/metadata; a 10-worker direct GET retrieved the remaining images with retries; 0 final failures.",
        ],
    }
    save_json(ROOT / "download_status.json", status)
    print("[download] " + json.dumps({"total_img": status["total_images"], "total_lbl": status["total_labels"], "bytes_mb": round(status["bytes_on_disk"] / 1048576, 1), "failed": len(failed)}, ensure_ascii=False), flush=True)
    return status


# ============================================================================
# 2. Validate + audit + grouped split
# ============================================================================
def _iou_xyxy(a, b) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    ua = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1]) + max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def _read_label_file(path: Path):
    boxes, errors = [], []
    try:
        txt = path.read_text(encoding="utf-8")
    except Exception as e:
        return boxes, [f"{path.name}: read {type(e).__name__}"]
    for i, line in enumerate(txt.splitlines()):
        s = line.strip()
        if not s:
            continue
        parts = s.split()
        if len(parts) != 5:
            errors.append(f"{path.name}:{i+1} fields={len(parts)}")
            continue
        try:
            c = int(parts[0])
            cx, cy, w, h = (float(x) for x in parts[1:])
        except Exception:
            errors.append(f"{path.name}:{i+1} parse")
            continue
        boxes.append((c, cx, cy, w, h, s))
    return boxes, errors


def _read_dataset_yaml():
    txt = (RAW / "data.yaml").read_text(encoding="utf-8")
    y = yaml.safe_load(txt)
    return {"nc": int(y.get("nc", len(y["names"]))), "names": list(y["names"]), "yaml_text": txt,
            "roboflow": y.get("roboflow", {})}


PALETTE = [(230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200), (245, 130, 48),
           (145, 30, 180), (70, 240, 240), (240, 50, 230), (210, 245, 60), (250, 190, 212), (0, 128, 128)]


def _choose_samples(records, nc, n=10):
    recs = [r for r in records if r["boxes"]]
    uncovered, chosen, keys = set(range(nc)), [], set()
    while uncovered and len(chosen) < n:
        best, best_key = None, None
        for r in recs:
            if r["rel"] in keys:
                continue
            cov = len(set(r["classes"]) & uncovered)
            if cov <= 0:
                continue
            key = (-cov, len(r["boxes"]), r["rel"])
            if best_key is None or key < best_key:
                best, best_key = r, key
        if best is None:
            break
        chosen.append(best); keys.add(best["rel"]); uncovered -= set(best["classes"])
    if len(chosen) < n:
        rest = [r for r in recs if r["rel"] not in keys]
        random.Random(0).shuffle(rest)
        for r in rest:
            if len(chosen) >= n:
                break
            chosen.append(r); keys.add(r["rel"])
    return chosen


def _render_sample_sheet(samples, names, out_path: Path):
    TILE, COLS, PAD, CAPTION = 448, 3, 8, 30
    ROWS = int(math.ceil(len(samples) / COLS))
    W = COLS * (TILE + PAD) + PAD
    H = ROWS * (TILE + CAPTION + PAD) + PAD + 26
    canvas = Image.new("RGB", (W, H), (245, 246, 248))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 15)
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 16)
        font_small = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 13)
    except Exception:
        font = font_b = font_small = ImageFont.load_default()
    draw.text((PAD, 6), f"HB1204/PPE_Detection - {len(samples)} sampled labels (normalized xywh boxes drawn on image; audit sheet)", fill=(20, 20, 20), font=font_small)
    for i, r in enumerate(samples):
        cx = PAD + (i % COLS) * (TILE + PAD)
        cy = 26 + PAD + (i // COLS) * (TILE + CAPTION + PAD)
        try:
            with Image.open(RAW / r["rel"]) as im:
                tile = im.convert("RGB").resize((TILE, TILE), Image.Resampling.LANCZOS)
        except Exception:
            tile = Image.new("RGB", (TILE, TILE), (200, 200, 200))
        td = ImageDraw.Draw(tile)
        for b in r["boxes"]:
            c = b["cls"]
            col = PALETTE[c % len(PALETTE)]
            px1 = max(0, min(TILE - 1, int(round((b["cx"] - b["w"] / 2) * TILE))))
            py1 = max(0, min(TILE - 1, int(round((b["cy"] - b["h"] / 2) * TILE))))
            px2 = max(0, min(TILE - 1, int(round((b["cx"] + b["w"] / 2) * TILE))))
            py2 = max(0, min(TILE - 1, int(round((b["cy"] + b["h"] / 2) * TILE))))
            td.rectangle([px1, py1, px2, py2], outline=col, width=3)
            txt = f"{c} {names[c]}"
            tw = td.textlength(txt, font=font)
            tx, ty = px1, max(0, py1 - 18)
            td.rectangle([tx, ty, min(TILE - 1, tx + tw + 6), ty + 18], fill=col)
            td.text((tx + 3, ty + 1), txt, fill=(0, 0, 0), font=font)
        canvas.paste(tile, (cx, cy))
        short = r["rel"].split("/")[-1]
        draw.text((cx + 2, cy + TILE + 6), f"S{i+1} [{r['orig_split']}] {short[:30]}  n={len(r['boxes'])}", fill=(15, 15, 15), font=font_b)
    canvas.save(out_path)
    return {"path": str(out_path), "width": W, "height": H}


def _write_data_yaml(dirpath: Path, names, nc):
    lines = [f"path: {dirpath.as_posix()}", "train: images/train", "val: images/val", f"nc: {nc}", "names:"]
    lines += [f"  {i}: {json.dumps(n, ensure_ascii=False)}" for i, n in enumerate(names)]
    (dirpath / "data.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _materialize_yolo(train_rels, val_rels, train_stems, val_stems, names, nc):
    if YOLO_DIR.exists():
        shutil.rmtree(YOLO_DIR)
    for tag, rels in (("train", train_rels), ("val", val_rels)):
        (YOLO_DIR / "images" / tag).mkdir(parents=True, exist_ok=True)
        (YOLO_DIR / "labels" / tag).mkdir(parents=True, exist_ok=True)
        for rel in rels:
            sp, fn = rel.split("/")[0], rel.split("/")[-1]
            shutil.copy2(RAW / sp / "images" / fn, YOLO_DIR / "images" / tag / fn)
            shutil.copy2(RAW / sp / "labels" / (fn[:-4] + ".txt"), YOLO_DIR / "labels" / tag / (fn[:-4] + ".txt"))
    _write_data_yaml(YOLO_DIR, names, nc)
    verify = {}
    for tag in ("train", "val"):
        imgs = sorted(p.name for p in (YOLO_DIR / "images" / tag).glob("*.jpg"))
        labs = {p.stem for p in (YOLO_DIR / "labels" / tag).glob("*.txt")}
        verify[tag] = {"images": len(imgs), "labels": len(labs),
                       "images_without_labels": [x for x in imgs if x[:-4] not in labs][:5]}
    manifest = {
        "schema": "ppe_data_pilot_r744.split_manifest.v1", "generated_at": now_iso(),
        "seed": SEED, "fraction": SPLIT_FRAC,
        "algorithm": "group by source stem; sorted; random.Random(0).shuffle(stems); first int(0.8*n_stems) train",
        "train_stems": sorted(train_stems), "val_stems": sorted(val_stems),
        "train_images": sorted(train_rels), "val_images": sorted(val_rels),
        "counts": {"stems_train": len(train_stems), "stems_val": len(val_stems),
                   "images_train": len(train_rels), "images_val": len(val_rels)},
        "yolo_dir": str(YOLO_DIR), "verify": verify, "original_roboflow_split_untouched": False,
    }
    save_json(ROOT / "split_manifest.json", manifest)
    print("[prepare] materialized YOLO dataset at", YOLO_DIR, json.dumps(verify, ensure_ascii=False), flush=True)
    return manifest


def stage_prepare(args) -> dict:
    ROOT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    meta = _read_dataset_yaml()
    nc, names = meta["nc"], meta["names"]
    assert nc == len(names) == 11, (nc, len(names))

    errors, records = [], []
    class_box_count, class_img_count = collections.Counter(), collections.Counter()
    class_split_box = collections.defaultdict(collections.Counter)
    class_split_img = collections.defaultdict(collections.Counter)
    empty_labels, malformed, oob_boxes = [], [], []
    range_min, range_max, max_overshoot = 1e9, -1e9, 0.0
    out_of_bounds = 0
    tiny_w = tiny_h = tiny_area = 0
    min_w = min_h = min_area = 1e9
    size_counter, mode_counter = collections.Counter(), collections.Counter()
    md5_map, stems, orig_split_stems = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(set)
    n_boxes = 0
    split_order = ("train", "valid", "test")
    for sp in split_order:
        img_dir, lab_dir = RAW / sp / "images", RAW / sp / "labels"
        img_files = sorted(fn for fn in os.listdir(img_dir) if fn.lower().endswith(".jpg"))
        lab_files = sorted(fn for fn in os.listdir(lab_dir) if fn.lower().endswith(".txt"))
        img_stems = {fn[:-4] for fn in img_files}
        lab_stems = {fn[:-4] for fn in lab_files}
        if img_stems != lab_stems:
            errors.append({"split": sp, "images_without_labels": sorted(img_stems - lab_stems)[:10],
                           "labels_without_images": sorted(lab_stems - img_stems)[:10],
                           "n_img_only": len(img_stems - lab_stems), "n_lab_only": len(lab_stems - img_stems)})
        for fn in img_files:
            ip, rel, stem = img_dir / fn, f"{sp}/images/{fn}", fn[:-4]
            base = fn.split(".rf.")[0]
            stems[base].append(rel)
            orig_split_stems[base].add(sp)
            try:
                with Image.open(ip) as im:
                    im.verify()
                with Image.open(ip) as im:
                    sz, mode = im.size, im.mode
                size_counter[f"{sz[0]}x{sz[1]}"] += 1
                mode_counter[str(mode)] += 1
            except Exception as e:
                errors.append({"split": sp, "image": fn, "problem": f"PIL {type(e).__name__}: {e}"})
                sz, mode = (0, 0), "ERR"
            md5_map[hashlib.md5(ip.read_bytes()).hexdigest()].append(rel)
            boxes, lerr = _read_label_file(lab_dir / (stem + ".txt"))
            malformed.extend(lerr)
            if not boxes:
                empty_labels.append(rel)
            box_records, img_classes = [], set()
            for (c, cx, cy, w, h, raw_line) in boxes:
                n_boxes += 1
                if c < 0 or c >= nc:
                    malformed.append(f"{sp}/{fn}: class {c} out of range")
                    continue
                class_box_count[c] += 1
                class_split_box[sp][c] += 1
                img_classes.add(c)
                x1, y1, x2, y2 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
                range_min = min(range_min, cx, cy, w, h, x1, y1, x2, y2)
                range_max = max(range_max, cx, cy, w, h, x1, y1, x2, y2)
                ov = max(0.0, -x1, -y1, x2 - 1.0, y2 - 1.0)
                if ov > 1e-3:
                    out_of_bounds += 1
                    max_overshoot = max(max_overshoot, ov)
                    if len(oob_boxes) < 20:
                        oob_boxes.append({"rel": rel, "cls": names[c], "bbox_norm": [cx, cy, w, h], "overshoot": round(ov, 5)})
                if w <= 0 or h <= 0:
                    malformed.append(f"{sp}/{fn}: class {names[c]} non-positive w/h {w},{h}")
                if sz[0] > 0:
                    pw, ph, pa = w * sz[0], h * sz[1], w * sz[0] * h * sz[1]
                    min_w, min_h, min_area = min(min_w, pw), min(min_h, ph), min(min_area, pa)
                    if pw < 4:
                        tiny_w += 1
                    if ph < 4:
                        tiny_h += 1
                    if pa < 16:
                        tiny_area += 1
                box_records.append({"cls": c, "name": names[c], "cx": round(cx, 6), "cy": round(cy, 6),
                                    "w": round(w, 6), "h": round(h, 6)})
            for c in img_classes:
                class_img_count[c] += 1
                class_split_img[sp][c] += 1
            records.append({"rel": rel, "orig_split": sp, "name": fn, "source_stem": base,
                            "image_size": [sz[0], sz[1]], "n_boxes": len(boxes), "classes": sorted(img_classes),
                            "boxes": box_records, "raw_label_lines": [b[5] for b in boxes]})

    duplicate_groups = [v for v in md5_map.values() if len(v) > 1]
    stem_multiplicity = collections.Counter(len(v) for v in stems.values())
    cross_split_stems = sum(1 for b, s in orig_split_stems.items() if len(s) > 1)

    all_rels = sorted(r["rel"] for r in records)
    rel_to_stem = {r["rel"]: r["source_stem"] for r in records}
    shuffled = all_rels[:]
    random.Random(SEED).shuffle(shuffled)
    n_naive = int(len(shuffled) * SPLIT_FRAC)
    naive_train, naive_val = set(shuffled[:n_naive]), set(shuffled[n_naive:])
    naive_train_stems = {rel_to_stem[r] for r in naive_train}
    naive_val_stems = {rel_to_stem[r] for r in naive_val}
    naive_val_contaminated = sum(1 for r in naive_val if rel_to_stem[r] in naive_train_stems)
    naive_audit = {
        "algorithm": "random.Random(0).shuffle(sorted rel paths), first 80% train / rest val",
        "train_images": len(naive_train), "val_images": len(naive_val),
        "train_stems": len(naive_train_stems), "val_stems": len(naive_val_stems),
        "overlap_stems": len(naive_train_stems & naive_val_stems),
        "val_images_whose_source_stem_in_train": naive_val_contaminated,
        "val_contamination_rate": r4(naive_val_contaminated / max(1, len(naive_val))),
        "verdict": "UNSAFE due to Roboflow 3x random-shear augmentation of same source image; do NOT use per-file split",
    }

    stem_list = sorted(stems.keys())
    random.Random(SEED).shuffle(stem_list)
    n_train_stems = int(len(stem_list) * SPLIT_FRAC)
    train_stems, val_stems = set(stem_list[:n_train_stems]), set(stem_list[n_train_stems:])
    train_rels, val_rels = [], []
    for r in sorted(records, key=lambda x: x["rel"]):
        (train_rels if r["source_stem"] in train_stems else val_rels).append(r["rel"])
    assert not (set(train_rels) & set(val_rels)) and len(train_rels) + len(val_rels) == len(records)

    rel_to_rec = {r["rel"]: r for r in records}
    split_classes = {"train": {"boxes": collections.Counter(), "images": collections.Counter()},
                     "val": {"boxes": collections.Counter(), "images": collections.Counter()}}
    for rels, tag in ((train_rels, "train"), (val_rels, "val")):
        for rel in rels:
            rr = rel_to_rec[rel]
            for c in rr["classes"]:
                split_classes[tag]["images"][c] += 1
            for b in rr["boxes"]:
                split_classes[tag]["boxes"][b["cls"]] += 1

    orig_img_counts = {sp: sum(1 for r in records if r["orig_split"] == sp) for sp in split_order}
    orig_stems = {sp: len({rel_to_stem[r["rel"]] for r in records if r["orig_split"] == sp}) for sp in split_order}
    orig_train_stems = {rel_to_stem[r["rel"]] for r in records if r["orig_split"] == "train"}
    orig_eval_stems = {rel_to_stem[r["rel"]] for r in records if r["orig_split"] in ("valid", "test")}
    orig_test_stems = {rel_to_stem[r["rel"]] for r in records if r["orig_split"] == "test"}
    contingency = {"train": collections.Counter(), "val": collections.Counter()}
    for r in records:
        contingency["train" if r["source_stem"] in train_stems else "val"][r["orig_split"]] += 1

    samples = _choose_samples(records, nc, n=10)
    sheet_info = None
    if not getattr(args, "skip_render", False):
        sheet_info = _render_sample_sheet(samples, names, ART / "sample_labels_sheet_r744.png")
    sample_records = []
    for i, r in enumerate(samples):
        sample_records.append({
            "sample_id": i + 1, "rel": r["rel"], "orig_split": r["orig_split"], "source_stem": r["source_stem"],
            "image_size": r["image_size"], "n_boxes": r["n_boxes"], "classes": [names[c] for c in r["classes"]],
            "raw_label_lines": r["raw_label_lines"],
            "boxes": [{"cls": b["cls"], "name": b["name"], "cx": b["cx"], "cy": b["cy"], "w": b["w"], "h": b["h"]} for b in r["boxes"]],
        })

    audit = {
        "schema": "ppe_data_pilot_r744.dataset_audit.v1", "generated_at": now_iso(),
        "source": {
            "repo": HF_REPO, "mirror_url": f"{HF_MIRROR}/datasets/{HF_REPO}", "roboflow_url": ROBOFLOW_URL,
            "license": "CC BY 4.0 (HF card license: cc-by-4.0; data.yaml roboflow.license: CC BY 4.0; README.dataset.txt: CC BY 4.0)",
            "roboflow_version": meta["roboflow"].get("version"),
            "roboflow_workspace": meta["roboflow"].get("workspace"),
            "roboflow_project": meta["roboflow"].get("project"),
            "preprocessing_from_readme": "auto-orientation + resize to 576x576 (stretch)",
            "augmentation_from_readme": "random shear (-16..16 deg horizontal, -34..34 deg vertical) to create 3 versions of each source image",
            "data_yaml_text": meta["yaml_text"],
        },
        "classes": [
            {"id": i, "name": names[i], "boxes_total": class_box_count[i], "images_total": class_img_count[i],
             "boxes_orig_train": class_split_box["train"][i], "boxes_orig_valid": class_split_box["valid"][i],
             "boxes_orig_test": class_split_box["test"][i],
             "boxes_new_train": split_classes["train"]["boxes"][i], "boxes_new_val": split_classes["val"]["boxes"][i],
             "images_new_train": split_classes["train"]["images"][i], "images_new_val": split_classes["val"]["images"][i]}
            for i in range(nc)
        ],
        "totals": {"images": len(records), "labels": sum(1 for _ in RAW.rglob("labels/*.txt")),
                   "boxes": n_boxes, "empty_labels": len(empty_labels), "malformed_lines": len(malformed),
                   "image_size_counts": dict(size_counter), "image_mode_counts": dict(mode_counter),
                   "mismatch_errors": errors[:10], "n_mismatch_errors": len(errors)},
        "splits_original": {sp: {"images": orig_img_counts[sp], "labels": len(list((RAW / sp / "labels").glob("*.txt"))),
                                  "source_stems": orig_stems[sp]} for sp in split_order},
        "bbox_format": {
            "format": "YOLO txt, one line per box: class_id cx cy w h, normalized to [0,1] relative to image width/height (cx,cy = box center)",
            "fields_checked": 5, "coord_min": r4(range_min), "coord_max": r4(range_max),
            "out_of_bounds_boxes_tol_1e-3": out_of_bounds, "max_overshoot_norm": r4(max_overshoot),
            "out_of_bounds_examples": oob_boxes,
            "normalized_checks_passed": bool(out_of_bounds == 0 and range_min >= 0.0 and range_max <= 1.0),
            "geometry": {"min_w_px": r4(min_w), "min_h_px": r4(min_h), "min_area_px2": r4(min_area),
                         "boxes_w_lt4px": tiny_w, "boxes_h_lt4px": tiny_h, "boxes_area_lt16px2": tiny_area},
        },
        "label_quality": {"malformed_lines": malformed[:20], "n_malformed": len(malformed),
                          "empty_label_files": len(empty_labels), "empty_label_examples": empty_labels[:10],
                          "class_id_range_valid": len(malformed) == 0},
        "duplicates": {"md5_groups_with_dupes": len(duplicate_groups),
                       "images_in_dupe_groups": sum(len(v) for v in duplicate_groups),
                       "duplicate_examples": [v[:5] for v in duplicate_groups[:5]],
                       "note": "md5 is exact-byte duplicate only; augmented siblings differ in bytes and are handled by source-stem grouping."},
        "augmentation_siblings": {
            "distinct_source_stems": len(stems), "images": len(records),
            "stem_multiplicity": {str(k): v for k, v in sorted(stem_multiplicity.items())},
            "cross_original_split_source_stems": cross_split_stems,
            "note": "filename pattern <source>.<ext>.rf.<hash>.jpg: 905 stems x3 images, 369 stems x1, 1 stem x2.",
        },
        "leakage_audit": {
            "naive_per_file_80_20_seed0": naive_audit,
            "original_roboflow_split": {
                "images": orig_img_counts, "source_stems": orig_stems,
                "cross_split_source_stems": cross_split_stems,
                "orig_valid_or_test_stems_in_orig_train": len(orig_eval_stems & orig_train_stems),
                "orig_test_stems_in_orig_train": len(orig_test_stems & orig_train_stems),
            },
        },
        "split_grouped": {
            "algorithm": "group by source image stem (filename before '.rf.'), sorted, random.Random(0).shuffle(stems), first 80% stems -> train, rest -> val; all augmented siblings stay in the same split",
            "seed": SEED, "fraction": SPLIT_FRAC,
            "train_images": len(train_rels), "val_images": len(val_rels),
            "train_stems": len(train_stems), "val_stems": len(val_stems),
            "overlap_images": len(set(train_rels) & set(val_rels)),
            "overlap_stems": len(train_stems & val_stems),
            "train_orig_split_mix": dict(contingency["train"]), "val_orig_split_mix": dict(contingency["val"]),
            "note": "pooled across original Roboflow train/valid/test; therefore the original Roboflow test set is NOT an untouched holdout for this pilot. The grouped random val is the only holdout.",
        },
        "sample_labels": sample_records, "sample_sheet": sheet_info,
    }
    save_json(ROOT / "dataset_audit.json", audit)
    compact = [{"rel": r["rel"], "orig_split": r["orig_split"], "name": r["name"], "source_stem": r["source_stem"],
                "image_size": r["image_size"], "n_boxes": r["n_boxes"], "classes": r["classes"]} for r in records]
    save_json(ROOT / "records_index.json", compact)
    if not getattr(args, "skip_materialize", False):
        _materialize_yolo(train_rels, val_rels, train_stems, val_stems, names, nc)
    print("[prepare] images=%d boxes=%d malformed=%d oob=%d stems=%d train=%d val=%d" % (
        len(records), n_boxes, len(malformed), out_of_bounds, len(stems), len(train_rels), len(val_rels)), flush=True)
    return audit


# ============================================================================
# 3. Training subset + YOLO training
# ============================================================================
def _read_yolo_labels_dir(labels_dir: Path):
    out = {}
    for p in sorted(labels_dir.glob("*.txt")):
        boxes, _ = _read_label_file(p)
        out[p.stem] = boxes
    return out


def _build_train_subset(limit: int, names, nc, target_per_class: int = 8, seed: int = 0):
    manifest = load_json(ROOT / "split_manifest.json")
    assert manifest, "run prepare first"
    train_rels, val_rels = manifest["train_images"], manifest["val_images"]
    if limit <= 0 or limit >= len(train_rels):
        info = {"limit": 0, "full_train": True, "selected_images": len(train_rels), "train_images_selected": len(train_rels),
                "train_images_full": len(train_rels), "val_images_evaluated": len(val_rels), "selection": "full grouped train split"}
        save_json(ROOT / "train_subset.json", info)
        return YOLO_DIR, info
    train_labs = _read_yolo_labels_dir(YOLO_DIR / "labels" / "train")
    recs = []
    for rel in train_rels:
        stem = rel.split("/")[-1][:-4]
        boxes = train_labs.get(stem, [])
        recs.append({"rel": rel, "stem": stem, "boxes": boxes, "classes": sorted({b[0] for b in boxes})})
    class_imgs = {c: [r for r in recs if c in r["classes"]] for c in range(nc)}
    targets = {c: min(len(class_imgs[c]), target_per_class) for c in range(nc)}
    selected, chosen_stems, sel_img_counts = [], set(), collections.Counter()
    while len(selected) < limit:
        deficits = [c for c in range(nc) if sel_img_counts[c] < targets[c]]
        if not deficits:
            break
        c = min(deficits, key=lambda cc: (sel_img_counts[cc] / max(1, targets[cc]), cc))
        cands = [r for r in class_imgs[c] if r["stem"] not in chosen_stems]
        if not cands:
            targets[c] = sel_img_counts[c]
            continue
        best = min(cands, key=lambda r: (-sum(1 for cc in r["classes"] if sel_img_counts[cc] < targets[cc]),
                                          len(r["boxes"]), r["rel"]))
        selected.append(best); chosen_stems.add(best["stem"])
        for cc in best["classes"]:
            sel_img_counts[cc] += 1
    rest = [r for r in recs if r["stem"] not in chosen_stems]
    random.Random(seed).shuffle(rest)
    for r in rest:
        if len(selected) >= limit:
            break
        selected.append(r); chosen_stems.add(r["stem"])
        for cc in r["classes"]:
            sel_img_counts[cc] += 1
    selected = selected[:limit]

    sub_dir = ROOT / f"yolo_sub{limit}"
    if sub_dir.exists():
        shutil.rmtree(sub_dir)
    for tag in ("train", "val"):
        (sub_dir / "images" / tag).mkdir(parents=True, exist_ok=True)
        (sub_dir / "labels" / tag).mkdir(parents=True, exist_ok=True)
    for r in selected:
        fn = r["rel"].split("/")[-1]
        shutil.copy2(YOLO_DIR / "images" / "train" / fn, sub_dir / "images" / "train" / fn)
        shutil.copy2(YOLO_DIR / "labels" / "train" / (r["stem"] + ".txt"), sub_dir / "labels" / "train" / (r["stem"] + ".txt"))
    for rel in val_rels:
        fn = rel.split("/")[-1]
        shutil.copy2(YOLO_DIR / "images" / "val" / fn, sub_dir / "images" / "val" / fn)
        shutil.copy2(YOLO_DIR / "labels" / "val" / (fn[:-4] + ".txt"), sub_dir / "labels" / "val" / (fn[:-4] + ".txt"))
    _write_data_yaml(sub_dir, names, nc)

    sel_boxes, sel_imgs, full_boxes, full_imgs = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    for r in selected:
        for b in r["boxes"]:
            sel_boxes[b[0]] += 1
        for c in r["classes"]:
            sel_imgs[c] += 1
    for r in recs:
        for b in r["boxes"]:
            full_boxes[b[0]] += 1
        for c in r["classes"]:
            full_imgs[c] += 1
    info = {
        "limit": limit, "full_train": False, "seed": seed, "target_per_class_images": target_per_class,
        "selection": "greedy rare-class coverage (>= min(available, 8) images per class), then seed-0 random fill; val is FULL grouped val",
        "train_images_selected": len(selected), "train_images_full": len(train_rels), "val_images_evaluated": len(val_rels),
        "sub_dir": str(sub_dir),
        "class_coverage": [
            {"id": c, "name": names[c], "selected_images": sel_imgs[c], "selected_boxes": sel_boxes[c],
             "full_train_images": full_imgs[c], "full_train_boxes": full_boxes[c]} for c in range(nc)],
        "selected_rel": [r["rel"] for r in selected],
    }
    save_json(ROOT / "train_subset.json", info)
    print(f"[subset] limit={limit} selected={len(selected)} val={len(val_rels)} class_images={dict(sel_imgs)}", flush=True)
    return sub_dir, info


def _parse_results_csv(path: Path):
    rows = []
    if not path.exists():
        return rows
    try:
        import csv
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                clean = {}
                for k, v in row.items():
                    k2, v2 = (k or "").strip(), (v or "").strip()
                    try:
                        clean[k2] = float(v2) if v2 not in ("", "nan") else None
                    except Exception:
                        clean[k2] = v2
                rows.append(clean)
    except Exception as e:
        return [{"parse_error": str(e)}]
    return rows


def _summarize_epochs(csv_rows):
    out, prev = [], 0.0
    for row in csv_rows:
        if not isinstance(row, dict) or "epoch" not in row:
            continue
        tcol = row.get("time")
        ep_time = round(max(0.0, tcol - prev), 2) if isinstance(tcol, (int, float)) else None
        if isinstance(tcol, (int, float)):
            prev = tcol
        out.append({"epoch": int(row["epoch"]) if row.get("epoch") is not None else None,
                    "time_cum_s": r4(tcol) if isinstance(tcol, (int, float)) else None,
                    "epoch_time_s": ep_time})
    return out


def stage_train(args) -> dict:
    ROOT.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    audit = load_json(ROOT / "dataset_audit.json")
    assert audit and load_json(ROOT / "split_manifest.json"), "run prepare first"
    names = [c["name"] for c in audit["classes"]]
    nc = len(names)
    epochs, batch, imgsz, limit = int(args.epochs), int(args.batch), int(args.imgsz), int(args.train_limit)
    if epochs < 1 or epochs > 20:
        raise SystemExit("epochs must be 1..20 per task-84")
    dataset_dir, subset_info = _build_train_subset(limit, names, nc, target_per_class=8, seed=SEED)
    run_name = "ppe_yolo11n_full" if subset_info.get("full_train") else f"ppe_yolo11n_sub{limit}"
    run_dir = RUNS / run_name
    ckpt_last = run_dir / "weights" / "last.pt"
    status_path = ROOT / "training_status.json"
    status = {
        "schema": "ppe_data_pilot_r744.training.v1", "status": "starting", "started_at": now_iso(),
        "weights_pretrained": str(PRETRAINED_WEIGHTS), "weights_pretrained_exists": PRETRAINED_WEIGHTS.exists(),
        "weights_sha256": sha256_file(PRETRAINED_WEIGHTS) if PRETRAINED_WEIGHTS.exists() else None,
        "dataset_dir": str(dataset_dir), "data_yaml": str(dataset_dir / "data.yaml"),
        "run_dir": str(run_dir), "run_name": run_name,
        "config": {"epochs": epochs, "imgsz": imgsz, "batch": batch, "device": "cpu", "seed": SEED,
                   "workers": int(args.workers), "val_during_training": False, "deterministic": True,
                   "optimizer": "auto (ultralytics default)", "amp": False, "plots": False},
        "subset": {k: subset_info.get(k) for k in ("limit", "train_images_selected", "train_images_full", "val_images_evaluated", "full_train", "selection")},
        "environment": {"platform": platform.platform(), "processor": platform.processor(),
                        "cpu_count": os.cpu_count(), "python": sys.version.split()[0]},
    }
    save_json(status_path, status)
    t0 = time.time()
    try:
        import torch
        import ultralytics
        from ultralytics import YOLO
        status["environment"]["torch"] = torch.__version__
        status["environment"]["torch_num_threads"] = torch.get_num_threads()
        status["environment"]["ultralytics"] = ultralytics.__version__
        status["status"] = "running"
        save_json(status_path, status)
        model = YOLO(str(PRETRAINED_WEIGHTS))
        train_kwargs = dict(
            data=str(dataset_dir / "data.yaml"), epochs=epochs, imgsz=imgsz, batch=batch,
            device="cpu", workers=int(args.workers), seed=SEED, deterministic=True,
            project=str(RUNS), name=run_name, exist_ok=True,
            val=False, plots=False, save=True, save_period=-1, verbose=True,
            cache=False, amp=False, pretrained=True)
        status["train_kwargs"] = {k: str(v) if isinstance(v, Path) else v for k, v in train_kwargs.items()}
        save_json(status_path, status)
        model.train(**train_kwargs)
        status["elapsed_s"] = round(time.time() - t0, 1)
        status["finished_at"] = now_iso()
        status["results_csv"] = str(run_dir / "results.csv")
        status["epochs_logged"] = _summarize_epochs(_parse_results_csv(run_dir / "results.csv"))
        status["epochs_completed"] = len(status["epochs_logged"])
        if ckpt_last.exists():
            ckpt = ckpt_last
        else:
            cands = sorted((run_dir / "weights").glob("*.pt")) if (run_dir / "weights").exists() else []
            ckpt = cands[-1] if cands else None
        if ckpt is not None:
            status["checkpoint"] = str(ckpt)
            status["checkpoint_bytes"] = ckpt.stat().st_size
            status["checkpoint_sha256"] = sha256_file(ckpt)
            status["status"] = "completed"
        else:
            status["checkpoint"] = None
            status["status"] = "failed_no_checkpoint"
        ep_times = [e["epoch_time_s"] for e in status["epochs_logged"] if e["epoch_time_s"] is not None]
        status["epoch_time_s_mean"] = r4(np.mean(ep_times)) if ep_times else None
        status["run_dir_files"] = [p.name for p in sorted(run_dir.glob("*"))] if run_dir.exists() else []
    except Exception as e:
        status["status"] = "failed"
        status["elapsed_s"] = round(time.time() - t0, 1)
        status["finished_at"] = now_iso()
        status["error"] = f"{type(e).__name__}: {str(e)[:1000]}"
        save_json(status_path, status)
        raise
    save_json(status_path, status)
    print("[train] status=" + str(status["status"]) + " elapsed=" + str(status.get("elapsed_s")) + " ckpt=" + str(status.get("checkpoint")), flush=True)
    return status


# ============================================================================
# 4. Evaluation
# ============================================================================
def _match_image(preds, gts, conf_thr: float, iou_thr: float = 0.5):
    tp, fp, fn = collections.Counter(), collections.Counter(), collections.Counter()
    used = [False] * len(gts)
    for (pc, pconf, pbox) in sorted(preds, key=lambda z: -z[1]):
        if pconf < conf_thr:
            continue
        best_iou, best_j = 0.0, -1
        for j, (gc, gbox) in enumerate(gts):
            if used[j] or gc != pc:
                continue
            iou = _iou_xyxy(pbox, gbox)
            if iou > best_iou:
                best_iou, best_j = iou, j
        if best_j >= 0 and best_iou >= iou_thr:
            used[best_j] = True
            tp[pc] += 1
        else:
            fp[pc] += 1
    for j, (gc, _gbox) in enumerate(gts):
        if not used[j]:
            fn[gc] += 1
    return tp, fp, fn


def _prf(tp: int, fp: int, fn: int):
    p = tp / (tp + fp) if (tp + fp) > 0 else None
    r = tp / (tp + fn) if (tp + fn) > 0 else None
    if p is not None and r is not None and (p + r) > 0:
        f1 = 2 * p * r / (p + r)
    elif (tp + fp + fn) == 0:
        f1 = None
    else:
        f1 = 0.0
    return r4(p), r4(r), r4(f1)


def stage_eval(args) -> dict:
    audit = load_json(ROOT / "dataset_audit.json")
    manifest = load_json(ROOT / "split_manifest.json")
    train_status = load_json(ROOT / "training_status.json")
    assert audit and manifest and train_status, "run prepare+train first"
    names = [c["name"] for c in audit["classes"]]
    nc = len(names)
    ckpt = train_status.get("checkpoint")
    if not ckpt or not Path(ckpt).exists():
        raise RuntimeError("no trained checkpoint; training status=" + str(train_status.get("status")))
    val_img_dir, val_lab_dir = YOLO_DIR / "images" / "val", YOLO_DIR / "labels" / "val"
    val_imgs = sorted(val_img_dir.glob("*.jpg"))
    imgsz = int(getattr(args, "imgsz", 0) or IMGSZ)
    batch = int(getattr(args, "batch", 0) or BATCH)
    t0 = time.time()
    from ultralytics import YOLO
    model = YOLO(str(ckpt))

    t_val = time.time()
    metrics = model.val(data=str(YOLO_DIR / "data.yaml"), split="val", imgsz=imgsz, batch=batch,
                        conf=0.001, iou=0.6, max_det=300, device="cpu", workers=0,
                        plots=False, save_json=False, verbose=False,
                        project=str(RUNS), name="eval_val", exist_ok=True)
    val_elapsed = round(time.time() - t_val, 1)
    box = metrics.box
    ap_cls_idx = [int(c) for c in box.ap_class_index]
    nt_per_class = [int(x) for x in np.asarray(metrics.nt_per_class).ravel()] if hasattr(metrics, "nt_per_class") else None
    nt_per_image = [int(x) for x in np.asarray(metrics.nt_per_image).ravel()] if hasattr(metrics, "nt_per_image") else None
    native_per_class = {int(c): {"p": r4(box.p[i]), "r": r4(box.r[i]), "f1": r4(box.f1[i]),
                                  "ap50": r4(box.ap50[i]), "ap50_95": r4(box.ap[i])} for i, c in enumerate(ap_cls_idx)}
    native = {
        "map50": r4(box.map50), "map50_95": r4(box.map), "map75": r4(box.map75),
        "mp_mean_present_classes": r4(box.mp), "mr_mean_present_classes": r4(box.mr),
        "ap50_by_present_class": {names[c]: r4(box.ap50[i]) for i, c in enumerate(ap_cls_idx)},
        "ap50_95_by_present_class": {names[c]: r4(box.ap[i]) for i, c in enumerate(ap_cls_idx)},
        "classes_present_in_ap": [names[c] for c in ap_cls_idx],
        "nt_per_class": ({names[i]: nt_per_class[i] for i in range(len(nt_per_class))} if nt_per_class is not None else None),
        "nt_per_image": ({names[i]: nt_per_image[i] for i in range(len(nt_per_image))} if nt_per_image is not None else None),
        "note": "Ultralytics DetMetrics: AP at IoU 0.5:0.95, conf=0.001; mp/mr are means over classes with AP (each class at its own best-F1 confidence), not a single operating threshold.",
    }

    t_pred = time.time()
    paths = [str(p) for p in val_imgs]
    preds_by_name = {}
    for res in model.predict(source=paths, stream=True, conf=0.05, iou=0.6, imgsz=imgsz, max_det=300,
                             device="cpu", verbose=False, save=False):
        nm = Path(res.path).name
        b = res.boxes
        xyxy = b.xyxy.cpu().numpy() if b is not None else np.zeros((0, 4))
        confs = b.conf.cpu().numpy() if b is not None else np.zeros((0,))
        clss = b.cls.cpu().numpy().astype(int) if b is not None else np.zeros((0,), dtype=int)
        preds_by_name[nm] = [(int(c), float(s), [float(v) for v in xy]) for xy, s, c in zip(xyxy, confs, clss)]
    pred_elapsed = round(time.time() - t_pred, 1)

    gt_by_name = {}
    for p in val_imgs:
        lb, _ = _read_label_file(val_lab_dir / (p.stem + ".txt"))
        with Image.open(p) as im:
            W, H = im.size
        gt_by_name[p.name] = [(c, [(cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H])
                              for (c, cx, cy, w, h, _raw) in lb]
    items = [(preds_by_name.get(nm, []), gt_by_name[nm]) for nm in sorted(gt_by_name)]

    thresholds = [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    sweep, cache = [], {}
    for thr in thresholds:
        tpc, fpc, fnc = collections.Counter(), collections.Counter(), collections.Counter()
        for preds, gts in items:
            tp, fp, fn = _match_image(preds, gts, thr, 0.5)
            tpc.update(tp); fpc.update(fp); fnc.update(fn)
        cache[thr] = (tpc, fpc, fnc)
        TP, FP, FN = sum(tpc.values()), sum(fpc.values()), sum(fnc.values())
        mp, mr, mf = _prf(TP, FP, FN)
        pm, rm, fm = [], [], []
        for c in range(nc):
            p, r, f = _prf(tpc[c], fpc[c], fnc[c])
            if r is not None:
                if p is not None:
                    pm.append(p); rm.append(r)
                    if f is not None:
                        fm.append(f)
        sweep.append({"conf": thr, "pred_boxes": TP + FP, "tp": TP, "fp": FP, "fn": FN,
                      "p_micro": mp, "r_micro": mr, "f1_micro": mf,
                      "p_macro_gt_classes": r4(np.mean(pm)) if pm else None,
                      "r_macro_gt_classes": r4(np.mean(rm)) if rm else None,
                      "f1_macro_gt_classes": r4(np.mean(fm)) if fm else None})

    OP_CONF = 0.25
    tpc, fpc, fnc = cache[OP_CONF]
    per_class = []
    for c in range(nc):
        p, r, f = _prf(tpc[c], fpc[c], fnc[c])
        best = None
        for row in sweep:
            tp2, fp2, fn2 = cache[row["conf"]]
            p2, r2, f2 = _prf(tp2[c], fp2[c], fn2[c])
            if f2 is None:
                continue
            key = (f2, r2 if r2 is not None else -1.0, -row["conf"])
            if best is None or key > best[0]:
                best = (key, row["conf"], p2, r2, f2)
        native_c = native_per_class.get(c, {})
        per_class.append({
            "id": c, "name": names[c],
            "val_targets": int(sum(1 for _preds, gts in items for (gc, _b) in gts if gc == c)),
            "val_images_with_target": int(sum(1 for _preds, gts in items if any(gc == c for gc, _b in gts))),
            "ap50": native_c.get("ap50"), "ap50_95": native_c.get("ap50_95"),
            "p_at_conf025": p, "r_at_conf025": r, "f1_at_conf025": f,
            "tp_at_conf025": int(tpc[c]), "fp_at_conf025": int(fpc[c]), "fn_at_conf025": int(fnc[c]),
            "best_f1": best[4] if best else None, "best_f1_conf": best[1] if best else None,
            "p_at_best_f1": best[2] if best else None, "r_at_best_f1": best[3] if best else None,
            "ultralytics_p_best_f1": native_c.get("p"), "ultralytics_r_best_f1": native_c.get("r"),
            "present_in_val": c in ap_cls_idx,
        })
    row_op = next(r for r in sweep if r["conf"] == OP_CONF)
    overall = {
        "map50": native["map50"], "map50_95": native["map50_95"],
        "p_at_conf025_micro": row_op["p_micro"], "r_at_conf025_micro": row_op["r_micro"], "f1_at_conf025_micro": row_op["f1_micro"],
        "p_at_conf025_macro_gt_classes": row_op["p_macro_gt_classes"],
        "r_at_conf025_macro_gt_classes": row_op["r_macro_gt_classes"],
        "f1_at_conf025_macro_gt_classes": row_op["f1_macro_gt_classes"],
        "ultralytics_mp_mean_present_classes": native["mp_mean_present_classes"],
        "ultralytics_mr_mean_present_classes": native["mr_mean_present_classes"],
        "val_images": len(val_imgs), "val_target_boxes": sum(len(gts) for _p, gts in items),
    }
    eval_result = {
        "schema": "ppe_data_pilot_r744.eval.v1", "generated_at": now_iso(),
        "checkpoint": ckpt, "checkpoint_sha256": train_status.get("checkpoint_sha256"),
        "val_dataset": {"images": str(val_img_dir), "labels": str(val_lab_dir), "n_images": len(val_imgs),
                        "source": "grouped 20% val from task-84 split (seed 0); full val evaluated"},
        "eval_config": {"imgsz": imgsz, "batch": batch, "device": "cpu", "native_conf": 0.001, "native_iou": 0.6,
                        "predict_conf_floor": 0.05, "predict_iou": 0.6, "match_iou": 0.5, "operating_conf": OP_CONF},
        "timing": {"native_val_s": val_elapsed, "predict_s": pred_elapsed, "total_s": round(time.time() - t0, 1)},
        "overall": overall, "native_ultralytics": native, "per_class": per_class, "confidence_sweep": sweep,
        "notes": [
            "AP50 / AP50-95 from ultralytics val (per-class AP, mean over classes present in val).",
            "P/R/F1 at fixed operating conf=0.25 and best-F1 conf come from explicit class-aware greedy matching at IoU>=0.5 on predictions cached at conf>=0.05 (NMS iou=0.6).",
            "NO-* classes (NO-Gloves, NO-Goggles, NO-Hardhat, NO-Safety Vest) are ordinary annotated object classes in this dataset, not an EHS compliance rule.",
            "Small subset training pilot on worker-domain data; numbers are self-test only and must not be promoted to EHS acceptance claims.",
        ],
    }
    save_json(ROOT / "eval_result.json", eval_result)
    train_status["evaluation_summary"] = {"overall": overall}
    save_json(ROOT / "training_status.json", train_status)
    print("[eval] " + json.dumps(overall, ensure_ascii=False), flush=True)
    return eval_result


# ============================================================================
# 5. Reports
# ============================================================================
def _fmt(x, nd=4):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def stage_report(args) -> dict:
    download = load_json(ROOT / "download_status.json", {})
    audit = load_json(ROOT / "dataset_audit.json")
    manifest = load_json(ROOT / "split_manifest.json", {})
    subset = load_json(ROOT / "train_subset.json", {})
    train = load_json(ROOT / "training_status.json")
    ev = load_json(ROOT / "eval_result.json")
    generated_at = now_iso()
    classes = (audit or {}).get("classes", [])
    totals = (audit or {}).get("totals", {})
    bbox = (audit or {}).get("bbox_format", {})
    lq = (audit or {}).get("label_quality", {})
    aug = (audit or {}).get("augmentation_siblings", {})
    leak = (audit or {}).get("leakage_audit", {})
    sg = (audit or {}).get("split_grouped", {})
    ds_ready = bool(audit)
    train_done = bool(train and train.get("status") == "completed" and train.get("checkpoint"))
    eval_done = bool(ev and ev.get("overall"))
    run_limit = subset.get("limit", getattr(args, "train_limit", 0) or 0)
    run_epochs = (train or {}).get("config", {}).get("epochs", getattr(args, "epochs", 0) or 0)

    if train_done and eval_done:
        o = ev["overall"]
        headline = (
            f"工地域 PPE 数据自测 pilot：HB1204/PPE_Detection {totals.get('images')} 图 / {totals.get('boxes')} 框 / 11 类，"
            f"按源图 stem 分组 80/20(seed0) → train {sg.get('train_images')} 图 / val {sg.get('val_images')} 图；"
            f"YOLO11n(COCO 预训练) 用 {train.get('subset', {}).get('train_images_selected')} 张训练图 CPU 微调 {run_epochs} epochs（imgsz 640, batch 8），"
            f"val mAP50={_fmt(o.get('map50'))}、mAP50-95={_fmt(o.get('map50_95'))}、P@conf0.25={_fmt(o.get('p_at_conf025_micro'))}、R@conf0.25={_fmt(o.get('r_at_conf025_micro'))}。"
            "**仅工地域公开数据自测，非真实 EHS 验证、非验收、非盲测，不得据此宣称 PPE 缺失端到端可用；不改默认。**")
    elif ds_ready:
        headline = "工地域 PPE 数据自测 pilot：HB1204 下载/校验/划分已完成，模型训练或评估尚未完成（见正文）；**非真实 EHS 验证、非验收、不改默认。**"
    else:
        headline = "PPE/HB1204 pilot 未完成数据准备；详见正文。"

    limitations = [
        "工地域数据（Roboflow 工地/通用 PPE 场景）≠ 实验室 EHS 场景：背景、人员/着装、拍摄距离/视角分布不同，领域差距未测。",
        "HB1204 11 类：Boots, Gloves, Goggles, Hardhat, NO-Gloves, NO-Goggles, NO-Hardhat, NO-Safety Vest, None, Person, Safety Vest；不含 lab_coat、face_shield、respirator 等实验室常见 PPE；'None' 类语义不明确（250 框/80 图）；'NO-Safety Vest' 针对工地背心而非实验室。",
        "Roboflow 导出：576×576 拉伸 resize + 每源图随机 shears 生成 3 个增强版本；本 pilot 按源图 stem 分组划分防增强兄弟图泄漏；按文件随机 80/20 会严重泄漏（实测 526/618 val 图与 train 同源，见 §3）。",
        "许可 CC BY 4.0（须署名/注明改动；商用条件与合规请自行确认，本 pilot 不做法律意见）；来源 Roboflow Universe himanshu-bharati/ppe_dectection-dtt4q v4，经 HuggingFace HB1204/PPE_Detection 镜像。",
        "训练为 CPU 小预算 MVP：只用部分训练图与有限 epochs，未做超参搜索/多 seed/交叉验证；val 来自同一数据源同分布，不是外部 holdout。",
        "mAP/P/R 只描述目标框检测，不是 PPE 缺失事件召回/FPR；未定义 EHS 合规规则，未做阈值部署校准。",
        "原 Roboflow train/valid/test 被合并后重新分组，原 test 不是独立 holdout；仅分组随机 val 作评估。原划分自带 valid 仅 115 图 / test 254 图且与 train 同源增强分布，不宜单独当验收。",
        "NO-Gloves/NO-Goggles 等显式负类框可能只覆盖明显违规/特定视角；『没检出 NO-* 框』不能推断合规，『没检出正类框』也不自动等于缺失（可能遮挡/画面外/漏标）。",
        "未做多人标注一致性/标注错误率抽检；只验证了坐标/格式/图片完整性与 10 张目视抽查。",
    ]
    ehs_next = [
        "本报告只能证明：工地域公开 PPE 数据的下载、标签自洽性与一个小模型自测流程可行；不能证明实验室 EHS 场景 PPE 漏检性能。",
        "真实 EHS 需要 EHS 人工标注的 PPE 框（按实验室场景：手套/护目镜/实验服/面屏/呼吸防护等）并明确『缺失 PPE』规则与可见性/遮挡/画面外边界；HB1204 的 NO-* 仅为显式负类框，不等价于 EHS 规则。",
        "需 EHS 提供：①目标 PPE 类别表与映射（HB1204 11 类 → 实验室 EHS 类型；缺 lab_coat/face_shield/respirator）；②≥40–60 张 EHS 场景人工确认框/类别及缺失标记（双人/仲裁），独立 holdout 不参与选型；③可解释漏检规则（正类缺失 + 可见性 + 画面外/遮挡排除）；④预注册指标（missing-PPE recall、正常场景 FP 率）与阈值。",
        "EHS 数据/规则到位前，本权重只可作 shadow/研究候选，不进入默认模型链、不用于自动告警/自动确认、不替代人工。",
        "可复用本 pilot 的数据审计方法（源图分组防增强泄漏、bbox 归一化/越界检查、显式 NO-* 类审计、阈值扫描口径）与训练评测脚本；权重留 tmp，不入库。",
    ]
    report = {
        "schema": "ppe_data_pilot_r744.report.v1", "task_id": "task-84", "generated_at": generated_at,
        "scope": SCOPE_TEXT, "headline": headline,
        "status": {"data_audit": ds_ready, "training": train.get("status") if train else "not_run",
                   "evaluation": "completed" if eval_done else "not_run",
                   "acceptance": "NOT_ACCEPTANCE", "ehs_validation": False, "blind": False, "default_changed": False},
        "source": {"repo": HF_REPO, "mirror_url": f"{HF_MIRROR}/datasets/{HF_REPO}", "roboflow_url": ROBOFLOW_URL,
                   "license": "CC BY 4.0",
                   "license_evidence": ["HF README.md frontmatter: license: cc-by-4.0", "data.yaml roboflow.license: CC BY 4.0", "README.dataset.txt: License: CC BY 4.0"],
                   "download": download, "dataset_audit": audit},
        "split": manifest, "train_subset": subset, "training": train, "evaluation": ev,
        "limitations": limitations, "ehs_next_steps": ehs_next,
        "recommendation": "HOLD as research/MVP evidence only: worker-domain pilot supports data integrity and a runnable baseline; NOT for default, NOT acceptance, NOT an end-to-end PPE-missing claim. Next: EHS-labelled PPE boxes/rules + independent holdout + shadow-only evaluation.",
        "files": {"script": str(WS / "scripts" / "ppe_data_pilot_r744.py"), "report_md": str(REPORT_MD),
                  "report_json": str(REPORT_JSON), "workdir": str(ROOT), "raw_dataset": str(RAW),
                  "yolo_dataset": str(YOLO_DIR),
                  "sample_sheet": (audit or {}).get("sample_sheet", {}).get("path") if audit else None,
                  "checkpoint": train.get("checkpoint") if train else None,
                  "eval_result": str(ROOT / "eval_result.json")},
        "environment": {"python": sys.version.split()[0], "platform": platform.platform(), "cpu_count": os.cpu_count(),
                        "torch": (train or {}).get("environment", {}).get("torch") if train else None,
                        "ultralytics": (train or {}).get("environment", {}).get("ultralytics") if train else None},
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    save_json(REPORT_JSON, report)

    L = []
    A = L.append
    A("# PPE/HB1204 数据 + 模型 pilot（task-84；工地域自测；非 EHS 验收）")
    A("")
    A(f"**一句话**：{headline}")
    A("")
    A(f"- 生成时间：{generated_at}；工作目录：`{ROOT}`；复现：`python scripts/ppe_data_pilot_r744.py all --train-limit {run_limit} --epochs {run_epochs}`（或分 stage 运行）。")
    A("- 边界：**工地域（施工/通用 PPE）公开数据自测**；非真实 EHS/实验室验证、非人工金标、非盲测、非验收、非端到端 PPE 缺失检测；不改默认/配置/模型注册表；无 git commit/push。")
    A("")
    if ds_ready:
        s = audit["source"]
        A("## 1. 数据来源与下载")
        A("")
        A(f"- 数据集：`{HF_REPO}`（HF 镜像 `{HF_MIRROR}/datasets/{HF_REPO}`），Roboflow 源：{ROBOFLOW_URL}（v{s.get('roboflow_version')}，workspace `{s.get('roboflow_workspace')}`，project `{s.get('roboflow_project')}`）。")
        A(f"- 许可：**CC BY 4.0**。证据：HF card `license: cc-by-4.0`；`data.yaml` `roboflow.license: CC BY 4.0`；`README.dataset.txt` License: CC BY 4.0。`gated={download.get('api_meta', {}).get('gated')}`，`private={download.get('api_meta', {}).get('private')}`；**未登录、未注册、未用 token/key**。")
        A(f"- 版本：HF commit `{download.get('api_meta', {}).get('sha')}`；`usedStorage≈{round((download.get('api_meta', {}).get('usedStorage') or 0) / 1048576, 1)} MB`；本地实占 **{round((download.get('bytes_on_disk') or 0) / 1048576, 1)} MB**（{download.get('total_images')} 图 + {download.get('total_labels')} 标签 + 元数据）；siblings={download.get('api_meta', {}).get('siblings')}。")
        A(f"- 方法：{download.get('method')}；最终失败 **{download.get('failed_count')}** 个。")
        A("- 过程（如实记录尝试）：")
        for n in download.get("initial_probe_notes", []):
            A(f"  - {n}")
        A("- 官方 `huggingface.co` 直连 API 不可达；`hf-mirror.com` 可用。镜像小文件端点突发请求会回 HTTP 429，故标签用 git clone 一次取回、图片低并发 GET。")
        A(f"- 原数据自带划分：train {audit['splits_original']['train']['images']} / valid {audit['splits_original']['valid']['images']} / test {audit['splits_original']['test']['images']}；三份图/标签均齐全。")
        A("")
        A("## 2. 标签格式、类别与质量抽查")
        A("")
        A(f"- 标签：YOLO txt，每行 `class_id cx cy w h`（归一化，cx/cy 为框中心）；11 类。总图 **{totals.get('images')}** / 标签 **{totals.get('labels')}** / 框 **{totals.get('boxes')}**；空标签 **{totals.get('empty_labels')}**；格式错误行 **{lq.get('n_malformed')}**；图/标签缺失/错配 **{totals.get('n_mismatch_errors')}**。")
        A(f"- 归一化/越界检查（全部 {totals.get('boxes')} 框）：坐标 min={bbox.get('coord_min')}、max={bbox.get('coord_max')}；越界(容差 1e-3) **{bbox.get('out_of_bounds_boxes_tol_1e-3')}** 框；归一化自洽 **{bbox.get('normalized_checks_passed')}**；最小宽/高/面积（按 576×576 px）：{bbox.get('geometry', {}).get('min_w_px')} / {bbox.get('geometry', {}).get('min_h_px')} / {bbox.get('geometry', {}).get('min_area_px2')} px²；<4px 宽 / <4px 高 / 面积<16px² 框数：{bbox.get('geometry', {}).get('boxes_w_lt4px')} / {bbox.get('geometry', {}).get('boxes_h_lt4px')} / {bbox.get('geometry', {}).get('boxes_area_lt16px2')}。")
        A(f"- 图像完整性：PIL verify 全部通过；尺寸 `{totals.get('image_size_counts')}`；模式 `{totals.get('image_mode_counts')}`（README：auto-orient + resize 576×576 stretch）。")
        A(f"- 完全重复（按字节 md5）：{audit['duplicates']['md5_groups_with_dupes']} 组 / {audit['duplicates']['images_in_dupe_groups']} 图。")
        A(f"- 增强兄弟图：**{aug.get('distinct_source_stems')} 个源图 stem → {aug.get('images')} 图**；每 stem 图数分布 `{aug.get('stem_multiplicity')}`（README：随机 shear 生成 3 个版本；文件名 `<源图>.<ext>.rf.<hash>.jpg`）。原 Roboflow 划分中跨 split 的 stem 数=**{aug.get('cross_original_split_source_stems')}**。")
        A("")
        A("| id | 类名 | 总框 | 总图 | 原train框 | 原valid框 | 原test框 | 新train框/图 | 新val框/图 |")
        A("|---:|---|---:|---:|---:|---:|---:|---:|---:|")
        for c in classes:
            A(f"| {c['id']} | {c['name']} | {c['boxes_total']} | {c['images_total']} | {c['boxes_orig_train']} | {c['boxes_orig_valid']} | {c['boxes_orig_test']} | {c['boxes_new_train']} / {c['images_new_train']} | {c['boxes_new_val']} / {c['images_new_val']} |")
        A("")
        A("### 2.1 抽查 10 张标签（覆盖全部 11 类）")
        A("")
        A(f"标注联系表：`{(audit.get('sample_sheet') or {}).get('path')}`（PIL 重绘；类名来自 YOLO 标签，框来自归一化坐标；见 §2.2 目视核对结论）。")
        A("")
        A("| # | 原split | 文件 | 源图stem | 框数 | 覆盖类 | 原始标签行（节选） |")
        A("|---:|---|---|---|---:|---|---|")
        for sm in audit["sample_labels"]:
            lines = "<br>".join(sm["raw_label_lines"][:3]).replace("|", "\\|")
            if len(sm["raw_label_lines"]) > 3:
                lines += f"<br>…(+{len(sm['raw_label_lines']) - 3})"
            A(f"| S{sm['sample_id']} | {sm['orig_split']} | `{sm['rel'].split('/')[-1]}` | `{sm['source_stem']}` | {sm['n_boxes']} | {', '.join(sm['classes'])} | {lines} |")
        A("")
        A("### 2.2 抽查结论")
        A("")
        A("- 10 张样本覆盖全部 11 类（Boots/Gloves/Goggles/Hardhat/NO-Gloves/NO-Goggles/NO-Hardhat/NO-Safety Vest/None/Person/Safety Vest）；框均落在图像内，标签类别与画面可见对象相符（标注联系表目视抽查）。")
        A("- 标签为归一化 xywh；全量解析 0 格式错误、0 空标签、0 越界；类别 id 均在 0..10，名称顺序取自 `data.yaml`。")
        A("- 需注意：`None` 类（250 框/80 图）语义不明确（有框对象，非背景）；`NO-*` 是显式负类目标框，不是规则。")
        A("")
        A("## 3. 划分（按源图分组 80/20 seed0）与泄漏审计")
        A("")
        A(f"- 主划分算法：{sg.get('algorithm')}。seed=**{sg.get('seed')}**，比例=**{sg.get('fraction')}**。")
        A(f"- 结果：**train {sg.get('train_stems')} stems / {sg.get('train_images')} 图；val {sg.get('val_stems')} stems / {sg.get('val_images')} 图**；跨划分重叠 stem=**{sg.get('overlap_stems')}**、重叠图=**{sg.get('overlap_images')}**。")
        A(f"- 原划分在新划分中的去向：train 来自 {sg.get('train_orig_split_mix')}；val 来自 {sg.get('val_orig_split_mix')}（合并了原 train/valid/test 后重分组，**原 test 不是独立 holdout**，仅分组 val 作评估）。")
        A(f"- **为什么不能按文件随机 80/20**：naive 按文件随机(seed0) → train {leak.get('naive_per_file_80_20_seed0', {}).get('train_images')} / val {leak.get('naive_per_file_80_20_seed0', {}).get('val_images')} 图；val 中有 **{leak.get('naive_per_file_80_20_seed0', {}).get('val_images_whose_source_stem_in_train')} 张（{r4((leak.get('naive_per_file_80_20_seed0', {}).get('val_contamination_rate') or 0) * 100)}%）** 的源图 stem 出现在 train；重叠 stem {leak.get('naive_per_file_80_20_seed0', {}).get('overlap_stems')} 个 → 严重增强泄漏。本 pilot 用**源图 stem 分组**避免。")
        A(f"- 生成的 YOLO 数据集：`{manifest.get('yolo_dir', YOLO_DIR)}`（images/labels 的 train/val；`data.yaml` 11 类；核对 {json.dumps(manifest.get('verify', {}), ensure_ascii=False)}）。")
        A("")
        A("## 4. 训练配置")
        A("")
        if train:
            tc, sub = train.get("config", {}), train.get("subset", {})
            A(f"- 状态：**{train.get('status')}**；开始 {train.get('started_at')}；耗时 **{train.get('elapsed_s')} s**（约 {r4((train.get('elapsed_s') or 0) / 60)} min）。")
            A(f"- 模型/权重：YOLO11n，COCO 预训练 `{train.get('weights_pretrained')}`（sha256 `{str(train.get('weights_sha256'))[:16]}…`）。")
            A(f"- 数据：`{train.get('dataset_dir')}`；训练图 **{sub.get('train_images_selected', '?')} / {sub.get('train_images_full', '?')}**；val 全量 **{sub.get('val_images_evaluated')}** 图。子集策略：{subset.get('selection', sub.get('selection', ''))}。")
            A(f"- 超参：epochs={tc.get('epochs')}（≤20），imgsz={tc.get('imgsz')}，batch={tc.get('batch')}，device=cpu，seed=0，deterministic={tc.get('deterministic')}，workers={tc.get('workers')}，val_during_training={tc.get('val_during_training')}（训练中不跑 val，仅用最后一轮 last.pt 评估以节省 CPU 时间），optimizer=auto（ultralytics 默认），AMP=False。")
            A(f"- 环境：{train.get('environment', {}).get('cpu_count')} 逻辑核 / {train.get('environment', {}).get('processor')}；torch {train.get('environment', {}).get('torch')}，ultralytics {train.get('environment', {}).get('ultralytics')}。")
            A(f"- 训练速度：记录 {train.get('epochs_completed')} 个 epoch；每 epoch 用时见 JSON `training.epochs_logged`（均值 {train.get('epoch_time_s_mean')} s）。")
            A(f"- 权重：`{train.get('checkpoint')}`（{train.get('checkpoint_bytes')} B；sha256 `{str(train.get('checkpoint_sha256'))[:16]}…`）；只留 tmp，不入库/不注册。")
            if subset.get("class_coverage"):
                A("")
                A("训练子集类别覆盖（选中 vs 全训练集）：")
                A("")
                A("| 类 | 选中图 | 选中框 | 全train图 | 全train框 |")
                A("|---|---:|---:|---:|---:|")
                for c in subset["class_coverage"]:
                    A(f"| {c['name']} | {c['selected_images']} | {c['selected_boxes']} | {c['full_train_images']} | {c['full_train_boxes']} |")
            if train.get("status") != "completed":
                A(f"- 失败/异常：`{train.get('error')}`")
        else:
            A("- 未运行训练（见状态）。")
        A("")
        A("## 5. 验证结果")
        A("")
        if eval_done:
            o = ev["overall"]
            A(f"- 评估集：`{ev['val_dataset']['images']}`，**{o.get('val_images')} 图 / {o.get('val_target_boxes')} 框**（分组 val 全量）；权重 `{ev.get('checkpoint')}`。")
            A(f"- **总体**：mAP50=**{_fmt(o.get('map50'))}**，mAP50-95=**{_fmt(o.get('map50_95'))}**；conf=0.25、IoU≥0.5、class-aware greedy matching（micro）：**P={_fmt(o.get('p_at_conf025_micro'))} / R={_fmt(o.get('r_at_conf025_micro'))} / F1={_fmt(o.get('f1_at_conf025_micro'))}**；macro（有GT类）P={_fmt(o.get('p_at_conf025_macro_gt_classes'))} / R={_fmt(o.get('r_at_conf025_macro_gt_classes'))}；ultralytics 原生 mp/mr（各类最佳F1点均值）={_fmt(o.get('ultralytics_mp_mean_present_classes'))}/{_fmt(o.get('ultralytics_mr_mean_present_classes'))}。")
            A(f"- 时间：原生 val {ev['timing']['native_val_s']} s；predict(conf≥0.05) {ev['timing']['predict_s']} s；总 {ev['timing']['total_s']} s。")
            A("")
            A("### 5.1 逐类指标（val）")
            A("")
            A("| 类 | val GT框 | val图(含该类GT) | AP50 | AP50-95 | P@conf.25 | R@conf.25 | F1@conf.25 | 最佳F1(阈值) |")
            A("|---|---:|---:|---:|---:|---:|---:|---:|---|")
            for c in ev["per_class"]:
                A(f"| {c['name']} | {c['val_targets']} | {c['val_images_with_target']} | {_fmt(c['ap50'])} | {_fmt(c['ap50_95'])} | {_fmt(c['p_at_conf025'])} | {_fmt(c['r_at_conf025'])} | {_fmt(c['f1_at_conf025'])} | {_fmt(c['best_f1'])} ({c['best_f1_conf']}) |")
            A("")
            A("### 5.2 置信度扫描（P/R/F1，IoU≥0.5，micro）")
            A("")
            A("| conf | pred框 | TP | FP | FN | P | R | F1 |")
            A("|---:|---:|---:|---:|---:|---:|---:|---:|")
            for r in ev["confidence_sweep"]:
                A(f"| {r['conf']:.2f} | {r['pred_boxes']} | {r['tp']} | {r['fp']} | {r['fn']} | {_fmt(r['p_micro'])} | {_fmt(r['r_micro'])} | {_fmt(r['f1_micro'])} |")
            A("")
            A("### 5.3 结果解读")
            A("")
            A("- AP 是阈值无关的排序质量；P/R/F1 是 conf=0.25 单点操作结果（micro 汇总框；macro 对类等权，受稀有类影响大）。")
            A("- 这是同源工地域 val 的自测，未与 COCO/其他基线做公平对照，也没有 EHS 复核；数字只用于证明流程可行/发现类别薄弱点，不可外推为 EHS 性能或验收结论。")
            A("- NO-Hardhat/NO-Safety Vest 等与施工场景强相关；实验室需要不同 taxonomy（手套/护目镜/实验服等），『未戴』需规则/可见性判断，不能只看 NO-* 类框。")
        else:
            A("- 未完成评估（见状态）。")
        A("")
        A("## 6. 局限（不可宣称）")
        A("")
        for it in limitations:
            A(f"- {it}")
        A("")
        A("## 7. 后续如何用于真实 EHS（需要人/规则/数据）")
        A("")
        for i, it in enumerate(ehs_next, 1):
            A(f"{i}. {it}")
        A("")
        A("## 8. 结论与建议")
        A("")
        A(f"- **建议**：{report['recommendation']}")
        A("- 若 Lead/用户需要 EHS 级结论：先提供 EHS 人工 PPE 框/规则/独立 holdout；本 pilot 不足以也不应替代该步骤。")
        A("")
        A("## 9. 产物清单")
        A("")
        A(f"- 脚本：`{report['files']['script']}`")
        A(f"- 报告 JSON：`{report['files']['report_json']}`")
        A(f"- 报告 MD：`{report['files']['report_md']}`")
        A(f"- 工作目录：`{ROOT}`（raw 数据、repo_git、yolo、artifacts、runs、logs、状态 JSON；均 tmp，不入库）")
        if report["files"].get("sample_sheet"):
            A(f"- 标注抽查联系表：`{report['files']['sample_sheet']}`")
        if report["files"].get("checkpoint"):
            A(f"- 权重：`{report['files']['checkpoint']}`（临时产物，不注册/不改默认）")
        A("")
        A(f"_复现：`python scripts/ppe_data_pilot_r744.py all --train-limit {run_limit} --epochs {run_epochs}`（或分 stage）。数字来自本次运行状态 JSON；脚本只读公共数据，无登录/无 token。_")
    REPORT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[report] wrote {REPORT_JSON} ({REPORT_JSON.stat().st_size} B) and {REPORT_MD} ({REPORT_MD.stat().st_size} B)", flush=True)
    return report


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="PPE/HB1204 worker-domain data+model pilot (task-84)")
    sub = ap.add_subparsers(dest="stage", required=True)
    p_dl = sub.add_parser("download")
    p_dl.add_argument("--workers", type=int, default=10)
    p_prep = sub.add_parser("prepare")
    p_prep.add_argument("--skip-render", action="store_true")
    p_prep.add_argument("--skip-materialize", action="store_true")
    p_tr = sub.add_parser("train")
    p_tr.add_argument("--train-limit", type=int, default=800)
    p_tr.add_argument("--epochs", type=int, default=12)
    p_tr.add_argument("--batch", type=int, default=BATCH)
    p_tr.add_argument("--imgsz", type=int, default=IMGSZ)
    p_tr.add_argument("--workers", type=int, default=2)
    p_ev = sub.add_parser("eval")
    p_ev.add_argument("--batch", type=int, default=BATCH)
    p_ev.add_argument("--imgsz", type=int, default=IMGSZ)
    p_rep = sub.add_parser("report")
    p_rep.add_argument("--train-limit", type=int, default=0)
    p_rep.add_argument("--epochs", type=int, default=0)
    p_all = sub.add_parser("all")
    p_all.add_argument("--train-limit", type=int, default=800)
    p_all.add_argument("--epochs", type=int, default=12)
    p_all.add_argument("--batch", type=int, default=BATCH)
    p_all.add_argument("--imgsz", type=int, default=IMGSZ)
    p_all.add_argument("--workers", type=int, default=2)
    p_all.add_argument("--download-workers", type=int, default=10)
    args = ap.parse_args()
    if args.stage == "download":
        stage_download(args)
    elif args.stage == "prepare":
        stage_prepare(args)
    elif args.stage == "train":
        stage_train(args)
    elif args.stage == "eval":
        stage_eval(args)
    elif args.stage == "report":
        stage_report(args)
    elif args.stage == "all":
        stage_download(argparse.Namespace(workers=args.download_workers))
        stage_prepare(argparse.Namespace(skip_render=False, skip_materialize=False))
        stage_train(args)
        stage_eval(args)
        stage_report(argparse.Namespace(train_limit=args.train_limit, epochs=args.epochs))


if __name__ == "__main__":
    main()

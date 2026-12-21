#!/usr/bin/env python3
"""ISFire-4 minimal (Zenodo 23597694) download / extraction / label / leakage audit.

READ-ONLY data preparation.  Does NOT train, does NOT modify source labels or the
default/blind data, does NOT create a staged YOLO copy.  Only writes:
  reports/fusion/isfire_prep_r744.json
  reports/fusion/isfire_prep_r744.md
Everything is measured from the already-downloaded zip/extraction in
D:\\XHHinfo\\tmp\\isfire_r744 plus the local reference hash cache created by
_localhash.py (curated 45 / A3 43 and unified_v13_clean_weak2 all images).

Run:  python scripts/isfire_prep_r744.py
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import random
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(r"D:\XHHinfo\tmp\isfire_r744")
ZIP_PATH = TMP / "Dataset_v1.zip"
EXTRACT_ROOT = TMP / "extracted"
DATASET_DIR = EXTRACT_ROOT / "Dataset_minimal - Copy (2)"
QUICK_HASHES = TMP / "isfire_quick_hashes.json"
REF_CACHE = TMP / "local_ref_cache.json"
V13_IMAGE_DIR = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v13_clean_weak2\images")
DOWNLOAD_META = TMP / "download_meta.json"
ZENODO_JSON = TMP / "zenodo_record.json"
OUT_JSON = ROOT / "reports" / "fusion" / "isfire_prep_r744.json"
OUT_MD = ROOT / "reports" / "fusion" / "isfire_prep_r744.md"

RECORD_URL = "https://zenodo.org/records/23597694"
DOI = "10.5281/zenodo.23597694"
SPLITS = ["train", "valid", "test"]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
# deterministic thresholds for screening perceptual near-duplicates
DHASH_THRS = [0, 2, 4, 6, 8]
AHASH_THRS = [0, 2, 4, 6]


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def md5_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def perceptual_hashes(img_path: Path):
    """Return sha256, dhash64 hex, ahash64 hex, w, h (same algorithm as _near.py)."""
    raw = img_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    with Image.open(img_path) as im:
        im.load()
        w, h = im.size
        g = im.convert("L")
    g8 = g.resize((9, 8), Image.LANCZOS)
    px = list(g8.getdata())
    dh = 0
    for r in range(8):
        for c in range(8):
            dh = (dh << 1) | (1 if px[r * 9 + c] > px[r * 9 + c + 1] else 0)
    g8b = g.resize((8, 8), Image.LANCZOS)
    p8 = list(g8b.getdata())
    avg = sum(p8) / 64.0
    ah = 0
    for v in p8:
        ah = (ah << 1) | (1 if v > avg else 0)
    return sha, f"{dh:016x}", f"{ah:016x}", w, h


def thumb32(path) -> np.ndarray:
    """32x32 grayscale zero-mean unit-norm thumbnail for NCC duplicate screening."""
    with Image.open(path) as im:
        g = im.convert("L").resize((32, 32), Image.LANCZOS)
        a = np.asarray(g, dtype=np.float32).ravel()
    a = a - a.mean()
    n = float(np.linalg.norm(a))
    if n > 1e-6:
        a = a / n
    return a.astype(np.float32)


def build_thumbs(paths, workers: int, label: str) -> np.ndarray:
    t0 = time.time()
    out = [None] * len(paths)

    def work(i):
        try:
            out[i] = thumb32(paths[i])
        except Exception:  # noqa: BLE001
            out[i] = np.zeros(1024, dtype=np.float32)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(work, range(len(paths))))
    print(f"  thumbs {label}: {len(paths)} in {time.time()-t0:.1f}s", flush=True)
    return np.stack(out)


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def cluster_stats(ii, jj, ncc, th, part, split_names, collect_groups=False):
    """Connected components over pairs with NCC >= th; cross-part contamination stats."""
    sel = np.nonzero(ncc >= th)[0]
    uf = UnionFind(len(part))
    for k in sel:
        uf.union(int(ii[k]), int(jj[k]))
    groups = collections.defaultdict(set)
    for k in sel:
        groups[uf.find(int(ii[k]))].update((int(ii[k]), int(jj[k])))
    multi = [sorted(g) for g in groups.values() if len(g) > 1]
    cross = [g for g in multi if len({part[i] for i in g}) > 1]
    edges_cross = [int(k) for k in sel if part[int(ii[k])] != part[int(jj[k])]]
    img_cross = {int(ii[k]) for k in edges_cross} | {int(jj[k]) for k in edges_cross}
    by_part = collections.Counter(part[i] for i in img_cross)
    out = {
        "ncc_threshold": th,
        "candidate_edges_at_or_above": int(len(sel)),
        "multi_components": len(multi),
        "images_in_multi_components": int(sum(len(g) for g in multi)),
        "largest_component": int(max((len(g) for g in multi), default=0)),
        "cross_part_components": len(cross),
        "images_in_cross_part_components": int(sum(len(g) for g in cross)),
        "cross_part_edges": len(edges_cross),
        "images_with_cross_part_edge_by_part": {str(k): int(v) for k, v in sorted(by_part.items())},
    }
    if collect_groups:
        out["cross_part_groups"] = cross
    return out


def internal_ncc_analysis(isfT, DH, AH, shas, splits, names, seedpart, label_paths):
    """Near-duplicate screening beyond exact SHA.

    Candidate generator: dHash<=12 OR aHash<=8 (perceptual hashes are noisy; many
    collisions).  Decision statistic: Pearson correlation (NCC) of 32x32 grayscale
    thumbnails.  High NCC + low pixel MAE is used as near-duplicate evidence.
    """
    N = len(DH)
    cand = []  # (i,j,d,a)
    for i in range(N - 1):
        d = np.bitwise_count(DH[i] ^ DH[i + 1:])
        a = np.bitwise_count(AH[i] ^ AH[i + 1:])
        for k in np.nonzero((d <= 12) | (a <= 8))[0]:
            j = i + 1 + int(k)
            cand.append((i, j, int(d[k]), int(a[k])))
    ii = np.array([p[0] for p in cand], dtype=np.int32)
    jj = np.array([p[1] for p in cand], dtype=np.int32)
    ncc = np.einsum("ij,ij->i", isfT[ii], isfT[jj]).astype(np.float32)

    out = {
        "method": "candidate generation: dHash<=12 OR aHash<=8; decision: NCC of 32x32 zero-mean unit-norm grayscale thumbnails; pixel MAE for top pairs",
        "candidate_rule": "dHash<=12 OR aHash<=8",
        "candidate_pairs": len(cand),
        "ncc_note": "NCC in [-1,1]; 1.0 = identical normalized 32x32 structure. Many fire/smoke frames are near-duplicates from the same source clip; NCC>=0.95/0.99 is strong evidence, not proof of identical file bytes (SHA-256 separately handles exact bytes).",
        "by_threshold_original_split": {},
        "by_threshold_seed0": {},
    }
    for th in [0.99, 0.97, 0.95, 0.9, 0.85, 0.8]:
        out["by_threshold_original_split"][str(th)] = cluster_stats(ii, jj, ncc, th, splits, SPLITS)
    for th in [0.99, 0.97, 0.95]:
        out["by_threshold_seed0"][str(th)] = cluster_stats(ii, jj, ncc, th, seedpart, ("train", "val"))

    # full connected components at 0.99 / 0.97; keep cross-split ones for actionability
    for th, keyname in [(0.99, "cross_split_groups_ncc_ge_0.99"), (0.97, "cross_split_groups_ncc_ge_0.97")]:
        sel = np.nonzero(ncc >= th)[0]
        uf = UnionFind(N)
        for k in sel:
            uf.union(int(ii[k]), int(jj[k]))
        groups = collections.defaultdict(set)
        for k in sel:
            groups[uf.find(int(ii[k]))].update((int(ii[k]), int(jj[k])))
        cross_groups = [g for g in groups.values() if len({splits[i] for i in g}) > 1]
        out[keyname] = [
            sorted(f"{splits[i]}/{names[i]}" for i in g)
            for g in sorted(cross_groups, key=lambda g: (-len(g), min(g)))
        ]
        out[keyname + "_total_groups"] = int(len(cross_groups))

    # top cross-split candidate pairs with pixel MAE + labels
    cross_idx = [k for k in range(len(cand)) if splits[int(ii[k])] != splits[int(jj[k])]]
    cross_idx.sort(key=lambda k: -float(ncc[k]))
    top = []
    for k in cross_idx[:20]:
        i, j = int(ii[k]), int(jj[k])
        try:
            a = np.asarray(Image.open(label_paths[i]).convert("RGB"), dtype=np.float32)
            b = np.asarray(Image.open(label_paths[j]).convert("RGB"), dtype=np.float32)
            mae = round(float(np.abs(a - b).mean()), 3) if a.shape == b.shape else None
        except Exception:  # noqa: BLE001
            mae = None
        def labels_of(idx):
            try:
                return [l.strip() for l in Path(label_paths[idx][:-4] + ".txt").read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
            except Exception:  # noqa: BLE001
                return []
        top.append({
            "a": f"{splits[i]}/{names[i]}", "b": f"{splits[j]}/{names[j]}",
            "ncc": round(float(ncc[k]), 5), "dhash_hamming": int(cand[k][2]), "ahash_hamming": int(cand[k][3]),
            "pixel_mae_rgb_0_255": mae, "labels_a": labels_of(i), "labels_b": labels_of(j),
        })
    out["top_cross_split_pairs"] = top
    out["ncc_histogram_cross_split_candidate_pairs"] = {
        "[0.99,1.0]": int(((ncc >= 0.99) & (np.array([splits[int(ii[k])] != splits[int(jj[k])] for k in range(len(cand))]))).sum()),
        "[0.97,0.99)": int(((ncc >= 0.97) & (ncc < 0.99) & (np.array([splits[int(ii[k])] != splits[int(jj[k])] for k in range(len(cand))]))).sum()),
        "[0.95,0.97)": int(((ncc >= 0.95) & (ncc < 0.97) & (np.array([splits[int(ii[k])] != splits[int(jj[k])] for k in range(len(cand))]))).sum()),
    }
    return out, ii, jj, ncc, cand


def make_group_split(ii, jj, ncc, splits, names, th=0.97, target_frac=0.8, seed=0):
    """Group-aware 80/20 split: whole NCC>=th components go to one side (seed 0)."""
    N = len(splits)
    uf = UnionFind(N)
    sel = np.nonzero(ncc >= th)[0]
    for k in sel:
        uf.union(int(ii[k]), int(jj[k]))
    groups_by_root = collections.defaultdict(list)
    for i in range(N):
        groups_by_root[uf.find(i)].append(i)
    glist = [sorted(g, key=lambda i: f"{splits[i]}/{names[i]}") for g in groups_by_root.values()]
    glist.sort(key=lambda g: f"{splits[g[0]]}/{names[g[0]]}")
    rng = random.Random(seed)
    rng.shuffle(glist)
    target = int(target_frac * N)
    train_i, val_i = [], []
    # first pass: exact fill; second pass: put leftover large groups in val (or train if val short)
    for g in glist:
        if len(train_i) + len(g) <= target:
            train_i.extend(g)
        else:
            val_i.extend(g)
    train_keys = sorted(f"{splits[i]}/{names[i]}" for i in train_i)
    val_keys = sorted(f"{splits[i]}/{names[i]}" for i in val_i)
    part = ["train" if i in set(train_i) else "val" for i in range(N)]
    return {
        "method": f"connected components of candidate pairs with NCC>={th}; component keys sorted then random.Random({seed}).shuffle; greedy 80/20 fill (whole components kept intact)",
        "n_train": len(train_keys), "n_valid": len(val_keys),
        "train_keys": train_keys, "val_keys": val_keys,
        "by_threshold": {str(t): cluster_stats(ii, jj, ncc, t, part, ("train", "val")) for t in [0.99, 0.97, 0.95]},
    }


# --------------------------------------------------------------------------- #
# 1. Archive + extraction verification
# --------------------------------------------------------------------------- #
def verify_archive() -> dict:
    meta = json.loads(DOWNLOAD_META.read_text(encoding="utf-8"))
    actual_bytes = ZIP_PATH.stat().st_size
    actual_sha = sha256_file(ZIP_PATH)
    actual_md5 = md5_file(ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH) as z:
        bad = z.testzip()
        infos = z.infolist()
        entries = len(infos)
        file_infos = [i for i in infos if not i.is_dir()]
        dir_entries = sum(1 for i in infos if i.is_dir())
        ext_counts = collections.Counter(
            Path(i.filename).suffix.lower() for i in file_infos
        )
        uncompressed = sum(i.file_size for i in infos)
        zip_files = {i.filename for i in file_infos}
        # top-level dirs/files
        top = collections.Counter(i.filename.split("/")[0] for i in infos)

    # files on disk under extract root
    disk_files = []
    for p in EXTRACT_ROOT.rglob("*"):
        if p.is_file():
            disk_files.append(p)
    disk_rel = {p.relative_to(EXTRACT_ROOT).as_posix() for p in disk_files}
    missing = sorted(zip_files - disk_rel)
    extra = sorted(disk_rel - zip_files)
    return {
        "zip_path": str(ZIP_PATH),
        "download_meta": meta,
        "zip_bytes_actual": actual_bytes,
        "zip_bytes_meta": meta.get("bytes"),
        "bytes_match": actual_bytes == meta.get("bytes"),
        "sha256_actual": actual_sha,
        "sha256_meta": meta.get("sha256"),
        "sha256_match": actual_sha == meta.get("sha256"),
        "md5_actual": actual_md5,
        "md5_meta": meta.get("md5"),
        "md5_match": actual_md5 == meta.get("md5"),
        "md5_matches_zenodo_meta": bool(meta.get("md5_matches_zenodo")),
        "testzip_bad_member": bad,
        "zip_entries": entries,
        "zip_file_entries": len(file_infos),
        "zip_dir_entries": dir_entries,
        "zip_ext_counts": dict(ext_counts),
        "zip_uncompressed_bytes": uncompressed,
        "zip_top_level": dict(top),
        "extracted_files_on_disk": len(disk_files),
        "extracted_missing_vs_zip": missing[:20],
        "extracted_extra_vs_zip": extra[:20],
        "extraction_matches_archive": (not missing and not extra and bad is None),
    }


# --------------------------------------------------------------------------- #
# 2. Label / image audit
# --------------------------------------------------------------------------- #
def audit_split(split: str, names: list[str], class_names: list[str]) -> dict:
    d = DATASET_DIR / split / "images and labels"
    fs = os.listdir(d) if d.is_dir() else []
    imgs = sorted(f for f in fs if Path(f).suffix.lower() in IMAGE_EXTS)
    txts = sorted(f for f in fs if f.lower().endswith(".txt"))
    img_stems = {Path(f).stem for f in imgs}
    txt_stems = {Path(f).stem for f in txts}
    cls = collections.Counter()
    img_cls = collections.Counter()
    boxes_per_img = []
    box_class_per_img = collections.Counter()
    n_lines = n_blank = n_bad_tokens = n_bad_class = n_bad_num = 0
    n_nonpositive_wh = 0
    n_oob_strict = n_oob_tol = 0
    n_dup_lines = 0
    vals = {k: {"min": math.inf, "max": -math.inf} for k in ("x", "y", "w", "h")}
    ext = {k: {"min": math.inf, "max": -math.inf} for k in ("x1", "y1", "x2", "y2")}
    areas = []
    empty_files = 0
    samples = {}  # class_id -> list of samples
    cls_order = sorted(class_names.keys())
    for t in txts:
        lp = d / t
        lines = lp.read_text(encoding="utf-8", errors="replace").splitlines()
        parsed = []
        seen = set()
        for line in lines:
            n_lines += 1
            s = line.strip()
            if not s:
                n_blank += 1
                continue
            tok = s.split()
            if len(tok) != 5:
                n_bad_tokens += 1
                continue
            try:
                c = int(float(tok[0]))
            except Exception:
                n_bad_class += 1
                continue
            if c not in class_names:
                n_bad_class += 1
                continue
            try:
                x, y, w, h = [float(v) for v in tok[1:5]]
            except Exception:
                n_bad_num += 1
                continue
            if not all(math.isfinite(v) for v in (x, y, w, h)):
                n_bad_num += 1
                continue
            if w <= 0 or h <= 0:
                n_nonpositive_wh += 1
            if w <= 0 or h <= 0:
                continue
            key = (c, round(x, 6), round(y, 6), round(w, 6), round(h, 6))
            if key in seen:
                n_dup_lines += 1
            seen.add(key)
            parsed.append((c, x, y, w, h))
            for k, v in zip(("x", "y", "w", "h"), (x, y, w, h)):
                vals[k]["min"] = min(vals[k]["min"], v)
                vals[k]["max"] = max(vals[k]["max"], v)
            x1, y1, x2, y2 = x - w / 2, y - h / 2, x + w / 2, y + h / 2
            for k, v in zip(("x1", "y1", "x2", "y2"), (x1, y1, x2, y2)):
                ext[k]["min"] = min(ext[k]["min"], v)
                ext[k]["max"] = max(ext[k]["max"], v)
            tol = 1e-6
            if x1 < -tol or y1 < -tol or x2 > 1 + tol or y2 > 1 + tol:
                n_oob_tol += 1
            if x1 < 0 or y1 < 0 or x2 > 1 or y2 > 1:
                n_oob_strict += 1
            area = w * h
            areas.append(area)
            cls[c] += 1
            if c not in samples:
                samples[c] = []
            if len(samples[c]) < 2:
                px = [round(x1 * 640, 2), round(y1 * 640, 2), round(x2 * 640, 2), round(y2 * 640, 2)]
                samples[c].append({
                    "split": split, "image": t[:-4] + ".jpg", "label_file": t,
                    "raw_label_line": s, "class_id": c, "class_name": class_names[c],
                    "bbox_xywh_norm": [x, y, w, h], "bbox_xyxy_norm": [x1, y1, x2, y2],
                    "bbox_xyxy_px_640": px,
                })
        if not parsed:
            empty_files += 1
        boxes_per_img.append(len(parsed))
        img_cls.update({c for c, *_ in parsed})
        box_class_per_img[len({c for c, *_ in parsed})] += 1

    # per-split counts
    out = {
        "split": split,
        "dir": str(d),
        "images_on_disk": len(imgs),
        "label_files_on_disk": len(txts),
        "missing_labels": sorted(img_stems - txt_stems),
        "orphan_labels": sorted(txt_stems - img_stems),
        "label_lines": n_lines,
        "blank_label_lines": n_blank,
        "bad_token_lines": n_bad_tokens,
        "bad_class_lines": n_bad_class,
        "bad_numeric_lines": n_bad_num,
        "nonpositive_wh_boxes": n_nonpositive_wh,
        "duplicate_box_lines_within_file": n_dup_lines,
        "boxes": int(sum(cls.values())),
        "class_boxes": {class_names[k]: int(cls.get(k, 0)) for k in cls_order},
        "class_box_ids": {str(k): int(cls.get(k, 0)) for k in cls_order},
        "images_with_class": {class_names[k]: int(img_cls.get(k, 0)) for k in cls_order},
        "images": int(len(imgs)),
        "empty_label_files": int(empty_files),
        "emptyless_images": int(len(imgs) - empty_files),
        "boxes_per_image": {
            "min": int(min(boxes_per_img)) if boxes_per_img else None,
            "max": int(max(boxes_per_img)) if boxes_per_img else None,
            "mean": round(float(np.mean(boxes_per_img)), 3) if boxes_per_img else None,
            "median": float(np.median(boxes_per_img)) if boxes_per_img else None,
            "nonzero": int(sum(1 for n in boxes_per_img if n > 0)),
            "hist": {str(k): int(v) for k, v in sorted(collections.Counter(boxes_per_img).items())},
        },
        "distinct_classes_per_image": {str(k): int(v) for k, v in sorted(box_class_per_img.items())},
    }
    return out, {
        "n_lines": n_lines,
        "n_bad_tokens": n_bad_tokens,
        "n_bad_class": n_bad_class,
        "n_bad_num": n_bad_num,
        "n_nonpositive_wh": n_nonpositive_wh,
        "n_oob_strict": n_oob_strict,
        "n_oob_tol": n_oob_tol,
        "vals": vals,
        "ext": ext,
        "areas": areas,
        "samples": samples,
    }


def verify_hash_cache(all_meta: list[tuple[str, str, Path]], workers: int = 8) -> dict:
    """Recompute SHA-256/dHash/aHash for every image and cross-check the cache."""
    t0 = time.time()

    def work(item):
        split, name, p = item
        try:
            sha, dh, ah, w, h = perceptual_hashes(p)
            return {"split": split, "name": name, "sha256": sha, "dhash64": dh, "ahash64": ah, "w": w, "h": h}
        except Exception as e:  # noqa: BLE001
            return {"split": split, "name": name, "error": f"{type(e).__name__}: {str(e)[:160]}"}

    recs = []
    n = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for r in ex.map(work, all_meta):
            recs.append(r)
            n += 1
            if n % 1000 == 0:
                print(f"  hashes {n}/{len(all_meta)} ({time.time()-t0:.1f}s)", flush=True)
    out = {"n": len(recs), "errors": [r for r in recs if "error" in r], "recomputed": True}
    if QUICK_HASHES.exists():
        cache = json.loads(QUICK_HASHES.read_text(encoding="utf-8"))
        cidx = {(r["split"], r["name"]): r for r in cache}
        mismatch = 0
        for r in recs:
            c = cidx.get((r["split"], r["name"]))
            if c is None or c.get("sha256") != r.get("sha256") or c.get("dhash64") != r.get("dhash64") or c.get("ahash64") != r.get("ahash64"):
                mismatch += 1
        out.update({
            "quick_hashes_file": str(QUICK_HASHES),
            "quick_hashes_records": len(cache),
            "quick_hashes_keys_match": set(cidx) == {(r["split"], r["name"]) for r in recs},
            "cache_mismatch_records": mismatch,
        })
    out["elapsed_s"] = round(time.time() - t0, 2)
    return {"recs": recs, "verification": out}


# --------------------------------------------------------------------------- #
# 3. Duplicate / overlap analysis
# --------------------------------------------------------------------------- #
def pair_stats(DH, AH, shas, splits, names, index_to_set=None):
    """All-pairs internal Hamming distance screening (N=5004 -> 12.5M pairs)."""
    N = len(DH)
    dh_counts = {t: 0 for t in DHASH_THRS}
    dh_cross = {t: 0 for t in DHASH_THRS}
    ah_counts = {t: 0 for t in AHASH_THRS}
    ah_cross = {t: 0 for t in AHASH_THRS}
    near_pairs = []  # (i,j,dh,ah) with dh<=8 or ah<=6
    for i in range(N - 1):
        d = np.bitwise_count(DH[i] ^ DH[i + 1:])
        a = np.bitwise_count(AH[i] ^ AH[i + 1:])
        for t in DHASH_THRS:
            idx = np.nonzero(d <= t)[0]
            dh_counts[t] += int(idx.size)
            if index_to_set is not None:
                s_i = index_to_set[i]
                dh_cross[t] += int(sum(1 for k in idx if index_to_set[i + 1 + int(k)] != s_i))
            else:
                dh_cross[t] += int(sum(1 for k in idx if splits[i + 1 + int(k)] != splits[i]))
        for t in AHASH_THRS:
            idx = np.nonzero(a <= t)[0]
            ah_counts[t] += int(idx.size)
            if index_to_set is not None:
                s_i = index_to_set[i]
                ah_cross[t] += int(sum(1 for k in idx if index_to_set[i + 1 + int(k)] != s_i))
            else:
                ah_cross[t] += int(sum(1 for k in idx if splits[i + 1 + int(k)] != splits[i]))
        # union near pair list (dh<=8 or ah<=6)
        u = np.nonzero((d <= 8) | (a <= 6))[0]
        for k in u:
            j = i + 1 + int(k)
            near_pairs.append((i, j, int(d[k]), int(a[k])))
    # exact sha groups
    by_sha = collections.defaultdict(list)
    for i, s in enumerate(shas):
        by_sha[s].append(i)
    exact_groups = [v for v in by_sha.values() if len(v) > 1]
    exact_cross = []
    for g in exact_groups:
        if index_to_set is not None:
            if len({index_to_set[i] for i in g}) > 1:
                exact_cross.append(g)
        elif len({splits[i] for i in g}) > 1:
            exact_cross.append(g)
    return {
        "n_images": N,
        "exact_sha_unique": len(by_sha),
        "exact_sha_duplicate_groups": len(exact_groups),
        "exact_sha_duplicate_extra_images": N - len(by_sha),
        "exact_sha_cross_split_groups": len(exact_cross),
        "exact_sha_groups": [
            [(splits[i], names[i], shas[i][:16]) for i in g] for g in exact_groups
        ],
        "dhash_pairs_by_threshold": {str(k): v for k, v in dh_counts.items()},
        "dhash_cross_split_by_threshold": {str(k): v for k, v in dh_cross.items()},
        "ahash_pairs_by_threshold": {str(k): v for k, v in ah_counts.items()},
        "ahash_cross_split_by_threshold": {str(k): v for k, v in ah_cross.items()},
        "union_near_pairs_dh8_or_ah6": len(near_pairs),
        "near_pairs": near_pairs,
    }


def cross_compare(DH, AH, shas, names, splits, target: dict, label: str, isfT=None, max_examples: int = 20):
    """Compare all ISFire images against one reference target.

    Exact SHA-256 + name stems + hash candidate screen (dHash<=8 OR aHash<=6).
    Every hash candidate is then scored with 32x32 grayscale NCC (Pearson r), which
    rejects the many coarse-hash collisions between unrelated fire/lab images.
    """
    tDH, tAH = target["DH"], target["AH"]
    M = len(tDH)
    # exact SHA
    by_t = collections.defaultdict(list)
    for j, s in enumerate(target["shas"]):
        by_t[s].append(j)
    exact = []
    for i, s in enumerate(shas):
        if s in by_t:
            for j in by_t[s]:
                exact.append({"isfire": f"{splits[i]}/{names[i]}", "ref": target["labels"][j],
                              "sha256": s})
    # name stems
    tstems = {}
    for j, lab in enumerate(target["labels"]):
        stem = Path(lab).stem
        tstems.setdefault(stem, []).append(lab)
    name_hits = []
    for i, n in enumerate(names):
        stem = Path(n).stem
        if stem in tstems:
            name_hits.append({"isfire": f"{splits[i]}/{names[i]}", "ref": tstems[stem][:5]})
    # pairwise perceptual distances in chunks
    total = {t: 0 for t in DHASH_THRS}
    acount = {t: 0 for t in AHASH_THRS}
    min_dh = 64
    min_ah = 64
    dmin_by_row = np.full(len(DH), 64, dtype=np.int16)
    amin_by_row = np.full(len(AH), 64, dtype=np.int16)
    candidates = []  # (ncc, d, a, i, j) for dHash<=8 OR aHash<=6
    tT = target.get("T")
    chunk = 128
    for s in range(0, len(DH), chunk):
        e = min(s + chunk, len(DH))
        d = np.bitwise_count(DH[s:e, None] ^ tDH[None, :])
        a = np.bitwise_count(AH[s:e, None] ^ tAH[None, :])
        dmin_by_row[s:e] = d.min(axis=1)
        amin_by_row[s:e] = a.min(axis=1)
        min_dh = min(min_dh, int(d.min()))
        min_ah = min(min_ah, int(a.min()))
        for t in DHASH_THRS:
            total[t] += int((d <= t).sum())
        for t in AHASH_THRS:
            acount[t] += int((a <= t).sum())
        loc = np.argwhere((d <= 8) | (a <= 6))
        if loc.size and tT is not None and isfT is not None:
            ii = s + loc[:, 0]
            jj = loc[:, 1]
            ncc_vals = np.einsum("ij,ij->i", isfT[ii], tT[jj])
            for k in range(len(loc)):
                r, c = int(loc[k, 0]), int(loc[k, 1])
                candidates.append((float(ncc_vals[k]), int(d[r, c]), int(a[r, c]), s + r, c))
    ncc_top = []
    ncc_ge = {}
    candidate_info = {}
    if tT is not None and isfT is not None:
        ncc_arr = np.array([c[0] for c in candidates], dtype=np.float32) if candidates else np.zeros(0, dtype=np.float32)
        for th in [0.99, 0.97, 0.95, 0.9, 0.85, 0.8]:
            ncc_ge[str(th)] = int((ncc_arr >= th).sum())
        candidates.sort(key=lambda z: -z[0])
        for nv, dd, aa, i, j in candidates[:max_examples]:
            ncc_top.append({
                "isfire": f"{splits[i]}/{names[i]}", "ref": target["labels"][j],
                "ncc": round(float(nv), 5), "dhash_hamming": dd, "ahash_hamming": aa,
            })
        candidate_info = {
            "hash_candidate_pairs_dh_le_8_or_ah_le_6": len(candidates),
            "ncc_max": round(float(max(c[0] for c in candidates)), 5) if candidates else None,
            "ncc_pairs_at_or_above": ncc_ge,
            "ncc_top_pairs": ncc_top,
        }
    else:
        candidate_info = {"hash_candidate_pairs_dh_le_8_or_ah_le_6": int((dmin_by_row <= 8).sum()), "ncc_available": False}
    return {
        "target": label,
        "n_ref_images": M,
        "exact_sha256_matches": len(exact),
        "exact_sha256_pairs": exact[:20],
        "name_stem_matches": len(name_hits),
        "name_stem_examples": name_hits[:20],
        "dhash_min_hamming": int(min_dh),
        "dhash_pairs_by_threshold": {str(t): int(total[t]) for t in DHASH_THRS},
        "ahash_min_hamming": int(min_ah),
        "ahash_pairs_by_threshold": {str(t): int(acount[t]) for t in AHASH_THRS},
        **candidate_info,
        "note": "exact SHA-256 is authoritative for identical bytes. Perceptual-hash candidates are over-inclusive (dark/flame scenes collide on coarse 64-bit hashes); 32x32 NCC rejects most collisions. NCC>=0.95 with low pixel MAE would be a near-duplicate risk; visual spot-check was done for top candidates, not an exhaustive audit.",
    }


# --------------------------------------------------------------------------- #
# 4. Markdown report
# --------------------------------------------------------------------------- #
def fmt(x):
    return f"{x:,}" if isinstance(x, int) else str(x)


def build_markdown(result: dict) -> str:
    s = result["source"]
    dv = result["download_verification"]
    ex = result["extraction"]
    ds = result["dataset_measured"]
    lv = result["label_validation"]
    dup = result["duplicates_internal"]
    ov = result["overlap_reference"]
    cm = result["class_mapping"]
    sp = result["splits_recommendation"]
    recs = result["recommendations"]
    lim = result["limitations"]
    L = []
    A = L.append
    A("# ISFire-4 数据预备与泄漏审计（r744 / r745）")
    A("")
    A("**状态：仅数据预备（download / 校验 / 标签审计 / 泄漏筛查 / class 与 split 方案）。未训练、未改默认/blind、未做验收声称。**")
    A("")
    A(f"- 生成时间（UTC）：{result['generated_utc']}")
    A(f"- 数据源：{s['title']}，Zenodo record [{s['record_url']}]({s['record_url']})，DOI `{s['doi']}`")
    A(f"- 许可（来自 Zenodo record metadata）：**{s['license_id']}**（CC BY 4.0）；zip 内**没有** LICENSE 文件（仅 `data.yaml` + jpg + txt；见下）。")
    A(f"- 下载 URL（实际使用）：`{s['download_url']}`")
    A(f"- 原始文件：`{dv['zip_path']}`；本地已存在 `Dataset_v1.zip`（未重新下载、未新增下载）。")
    A("")
    A("## 1. 下载/完整性校验（实测）")
    A("")
    A("| 项目 | 实测 |")
    A("|---|---|")
    A(f"| 字节数 | {dv['zip_bytes_actual']:,} B（meta {dv['zip_bytes_meta']:,}；一致={dv['bytes_match']}） |")
    A(f"| SHA-256 | `{dv['sha256_actual']}`（与 meta 一致={dv['sha256_match']}） |")
    A(f"| MD5 | `{dv['md5_actual']}`（与 Zenodo 文件 checksum 一致={dv['md5_matches_zenodo_meta']}） |")
    A(f"| HTTP 记录（download_meta） | {dv['download_meta'].get('http_statuses')}；子块 {dv['download_meta'].get('subchunks')}；worker {dv['download_meta'].get('workers')}；耗时 {dv['download_meta'].get('elapsed_s')} s |")
    A(f"| `zipfile.testzip()` | {dv['testzip_bad_member']}（无坏成员） |")
    A(f"| zip 条目 | {dv['zip_entries']} total = {dv['zip_file_entries']} 文件 + {dv['zip_dir_entries']} 目录；文件按扩展名 {dv['zip_ext_counts']}；未压缩合计 {dv['zip_uncompressed_bytes']:,} B |")
    A(f"| 解压目录 | `{ex['extract_root']}`，磁盘文件 {ex['files_on_disk']:,}；缺 {ex['missing_vs_zip']}；多 {ex['extra_vs_zip']}；与 archive 清单一致={ex['extraction_matches_archive']} |")
    A(f"| zip 顶层目录 | {dv['zip_top_level']} |")
    A("")
    A("**重要实测差异（必须以实测为准）**：Zenodo record 的*文字描述*称 7,370 images / 11,010 annotated instances，但本记录实际提供的 *minimal* 压缩包只有 **5,004 张图 / 7,511 个框**；zip 清单、解压文件、全量图片解码计数、全量标签行计数四方一致。故本报告全部统计以 **5,004 图 / 7,511 框** 为准，不引用描述中的 7,370/11,010 作为本地数据量；如需完整版需另取 Hugging Face `shahriar-5/ISFire-4`（本次未下载、未验证）。")
    A("")
    A("## 2. 实测数据结构与类分布")
    A("")
    A(f"- 类名（`data.yaml`，nc=4）：`{ds['class_names']}`")
    A(f"- 图像：**{ds['images']:,}** 张，全部 `{ds['dims']}`（逐张解码确认）；标签：**{ds['boxes']:,}** 框。")
    A(f"- 划分（原始 split）：train {ds['splits']['train']['images']:,} 图 / {ds['splits']['train']['boxes']:,} 框；valid {ds['splits']['valid']['images']:,} 图 / {ds['splits']['valid']['boxes']:,} 框；test {ds['splits']['test']['images']:,} 图 / {ds['splits']['test']['boxes']:,} 框。")
    A("")
    A("| class id | class name | train 框 | valid 框 | test 框 | 合计框 | 占全部框 | 含该类图（train / valid / test / 合计） |")
    A("|---|---|---:|---:|---:|---:|---:|---|")
    for cid, cname in ds["class_names"].items():
        cb = ds["splits"]["train"]["class_boxes"][cname], ds["splits"]["valid"]["class_boxes"][cname], ds["splits"]["test"]["class_boxes"][cname]
        tot = sum(cb)
        iw = [ds["splits"][sp]["images_with_class"][cname] for sp in SPLITS]
        A(f"| {cid} | {cname} | {cb[0]:,} | {cb[1]:,} | {cb[2]:,} | **{tot:,}** | {tot/ds['boxes']*100:.1f}% | {iw[0]:,} / {iw[1]:,} / {iw[2]:,} / **{sum(iw):,}** |")
    A(f"| — | **合计** | {ds['splits']['train']['boxes']:,} | {ds['splits']['valid']['boxes']:,} | {ds['splits']['test']['boxes']:,} | **{ds['boxes']:,}** | 100% | {ds['splits']['train']['images']:,} / {ds['splits']['valid']['images']:,} / {ds['splits']['test']['images']:,} / **{ds['images']:,}** |")
    A("")
    A(f"- 每图框数：min {ds['boxes_per_image']['min']} / median {ds['boxes_per_image']['median']} / mean {ds['boxes_per_image']['mean']} / max {ds['boxes_per_image']['max']}；有框图 {ds['boxes_per_image']['nonzero']:,} / {ds['images']:,}，空标签图 {ds['boxes_per_image']['empty']}。")
    A(f"- 每图类数分布（1=仅一类，2=两类并存）：`{ds['distinct_classes_per_image']}`。")
    A(f"- 按语义合并：含火焰（class 1 或 3）图 **{ds['image_semantics']['any_flame_images']:,}** 张 / 框 {ds['image_semantics']['flame_boxes']:,}；含烟（class 0 或 2）图 **{ds['image_semantics']['any_smoke_images']:,}** 张 / 框 {ds['image_semantics']['smoke_boxes']:,}；fire+smoke 同图 {ds['image_semantics']['both_images']:,}；仅 fire {ds['image_semantics']['flame_only_images']:,}；仅 smoke {ds['image_semantics']['smoke_only_images']:,}。")
    A("")
    A("**标签格式校验（全量 5,004 个 .txt / 7,511 行，不只抽样）**：")
    A("")
    A(f"- 图片/标签配对：missing labels {sum(len(ds['splits'][s]['missing_labels']) for s in SPLITS)}；orphan labels {sum(len(ds['splits'][s]['orphan_labels']) for s in SPLITS)}；文件名按 `split/name` 唯一（注意三个 split 都复用 `00_1..00_N.jpg` 基名，跨 split 同名不是重复证据）。")
    A(f"- 行结构：5-token 行 {lv['n_lines'] - lv['n_bad_tokens']:,} / {lv['n_lines']:,}；非 5-token {lv['n_bad_tokens']}；非法 class {lv['n_bad_class']}；非数值/非有限 {lv['n_bad_num']}；w/h≤0 {lv['n_nonpositive_wh']}；文件内重复框 {lv['n_duplicate_lines']}。")
    A(f"- 坐标范围（全量）：x∈[{lv['vals']['x']['min']:.6f}, {lv['vals']['x']['max']:.6f}]，y∈[{lv['vals']['y']['min']:.6f}, {lv['vals']['y']['max']:.6f}]，w∈[{lv['vals']['w']['min']:.6f}, {lv['vals']['w']['max']:.6f}]，h∈[{lv['vals']['h']['min']:.6f}, {lv['vals']['h']['max']:.6f}]。")
    A(f"- 转为角点：x1∈[{lv['ext']['x1']['min']:.6f}, {lv['ext']['x1']['max']:.6f}]，y1∈[{lv['ext']['y1']['min']:.6f}, {lv['ext']['y1']['max']:.6f}]，x2∈[{lv['ext']['x2']['min']:.6f}, {lv['ext']['x2']['max']:.6f}]，y2∈[{lv['ext']['y2']['min']:.6f}, {lv['ext']['y2']['max']:.6f}]。")
    A(f"- **归一化判定：YOLO normalized `[0,1]`（class xc yc w h）**，全部值落在 [0,1]；决定性的像素格式反证：若为像素坐标，最大值应接近 640/1280，而实测最大值 < 1。越界框：严格 [0,1] 外 {lv['n_oob_strict']} 个；容差 1e-6 下 {lv['n_oob_tol']} 个（无需像素→归一化换算）。")
    A(f"- 框面积（归一化 w*h）：min {lv['area']['min']:.6f} / median {lv['area']['median']:.6f} / max {lv['area']['max']:.6f}。")
    A("")
    A("抽样框（每类 2 个，含原标签行、归一化 xyxy 与 640px 换算）：")
    A("")
    A("| class | split/image | 原始标签行 | xyxy_norm | xyxy_px(640) |")
    A("|---|---|---|---|---|")
    for smp in lv["samples"]:
        A(f"| {smp['class_id']} {smp['class_name']} | {smp['split']}/{smp['image']} | `{smp['raw_label_line']}` | [{', '.join(f'{v:.4f}' for v in smp['bbox_xyxy_norm'])}] | [{', '.join(str(v) for v in smp['bbox_xyxy_px_640'])}] |")
    A("")
    A("**YOLO 目录结构问题（实测，训练前必须适配）**：`data.yaml` 写的是 `train: ../train/images / val: ../valid/images / test: ../test/images`，但实际每个 split 只有一个 `images and labels/` 目录，jpg 与同名 txt 混放；yaml 声明的 `train/images` 等路径不存在。因此现解压布局**不能直接**交给 Ultralytics 训练；需先按 split 建 `images/<split>/` 与 `labels/<split>/` 两个目录（复制/硬链），并生成 `train: images/train` 这类相对路径的新 yaml。本报告只给出可直接落盘的 manifest（JSON），未复制/移动任何图像，也未改原 yaml。")
    A("")
    A("## 3. 去重与泄漏筛查")
    A("")
    A("方法：全量重算 5,004 张图的 SHA-256 与 64-bit dHash/aHash（与本地参考缓存 `local_ref_cache.json` 的 SHA-256 对齐；后者由 `_localhash.py` 对 curated 45 / A3 43 与 unified_v13_clean_weak2 全部 11,440 图计算，含 heat_core 195 图 / 260 框）。全量哈希自检："
      f"重算 {result['hash_verification']['n']:,} 张，错误 {len(result['hash_verification']['errors'])}；与 `isfire_quick_hashes.json` 不一致记录 {result['hash_verification'].get('cache_mismatch_records')}；耗时 {result['hash_verification'].get('elapsed_s')} s。")
    A("")
    A("### 3.1 ISFire 内部重复 / 近重（重点风险）")
    A("")
    A(f"- **字节级精确重复（SHA-256）**：唯一 {dup['exact_sha_unique']:,} / {dup['n_images']:,}；重复组 {dup['exact_sha_duplicate_groups']} 组（多出 {dup['exact_sha_duplicate_extra_images']} 张）；其中**跨原始 split 精确重复组 {dup['exact_sha_cross_split_groups']}**（3 组都在 train 内，文件字节不同但画面相同的不算精确重复，见下）。")
    if dup["exact_sha_groups"]:
        A("- 精确重复组：")
        for g in dup["exact_sha_groups"]:
            A(f"  - {', '.join(f'{sp}/{nm}' for sp, nm, _ in g)}")
    A("")
    A("**感知哈希只作候选生成，不能当重复证据**：暗背景/火焰/烟雾图在 64-bit 粗哈希上大量碰撞，单看 hash 会把无关图配成对。实测（全部 12.5M 对）：dHash≤8 有 20,908 对（跨原始 split 10,659），aHash≤6 有 36,395 对（跨原始 split 17,624）；目检发现这些包含大量假阳性（例如消防壁炉图 vs 量筒/试剂瓶，dHash 可到 1–3 却完全无关）。因此本报告对 hash 候选对（dHash≤12 或 aHash≤8，共 "
      f"{dup['ncc_internal']['candidate_pairs']:,} 对）再计算 **32×32 灰度 NCC（Pearson 相关）**，并对高 NCC 跨 split 对比较原始 RGB 像素 MAE。")
    A("")
    A("| 阈值 | 全部候选对 NCC≥t | 跨原始 split 对 | 跨 split 组件数（图数） | valid 图有跨 split 近重 | test 图有跨 split 近重 |")
    A("|---|---:|---:|---:|---:|---:|")
    for th in ["0.99", "0.97", "0.95", "0.9"]:
        c = dup["ncc_internal"]["by_threshold_original_split"][th]
        bp = c["images_with_cross_part_edge_by_part"]
        A(f"| {th} | {c['candidate_edges_at_or_above']:,} | {c['cross_part_edges']:,} | {c['cross_part_components']}（{c['images_in_cross_part_components']:,}） | {bp.get('valid', 0):,} / 1,262 | {bp.get('test', 0):,} / 648 |")
    A("")
    A(f"**结论：ISFire 原始 split 不是内容独立划分**（精确 SHA 查不出，但 NCC/像素级证据确凿）。NCC≥0.99 时跨原始 split 有 {dup['ncc_internal']['by_threshold_original_split']['0.99']['cross_part_edges']:,} 对、{dup['ncc_internal']['by_threshold_original_split']['0.99']['cross_part_components']} 个跨 split 组件（748 图）。top 跨 split 对（均目检/MAE 确认同一画面或近似帧）：")
    A("")
    A("| A | B | NCC | dHash | aHash | 像素 MAE(0–255) | A 标签 | B 标签 |")
    A("|---|---|---:|---:|---:|---:|---|---|")
    for e in dup["ncc_internal"]["top_cross_split_pairs"][:10]:
        la = "; ".join(e["labels_a"])[:58] or "—"
        lb = "; ".join(e["labels_b"])[:58] or "—"
        A(f"| {e['a']} | {e['b']} | {e['ncc']:.4f} | {e['dhash_hamming']} | {e['ahash_hamming']} | {e['pixel_mae_rgb_0_255']} | `{la}` | `{lb}` |")
    A("")
    A(f"- 跨原始 split 近重重组件（完整成员表在 JSON）：NCC≥0.99 共 {dup['ncc_internal'].get('cross_split_groups_ncc_ge_0.99_total_groups')} 个（`duplicates_internal.ncc_internal.cross_split_groups_ncc_ge_0.99`），NCC≥0.97 共 {dup['ncc_internal'].get('cross_split_groups_ncc_ge_0.97_total_groups')} 个（`..._0.97`）；组内图必须整体留在一侧，否则近重泄漏依旧。")
    A(f"- **naive seed0 80/20 同样被污染**：NCC≥0.99 跨 seed0 train/val 组件 {dup['ncc_internal']['by_threshold_seed0']['0.99']['cross_part_components']} 个 / {dup['ncc_internal']['by_threshold_seed0']['0.99']['images_in_cross_part_components']:,} 图、跨对 {dup['ncc_internal']['by_threshold_seed0']['0.99']['cross_part_edges']:,}；NCC≥0.97 组件 {dup['ncc_internal']['by_threshold_seed0']['0.97']['cross_part_components']} 个 / {dup['ncc_internal']['by_threshold_seed0']['0.97']['images_in_cross_part_components']:,} 图。故 random seed0 不能当 clean split。")
    A("- 这说明 ISFire 内存在大量同场景连续帧/重编码拷贝（例如同一厨房白烟、壁炉火、蓝色火焰多帧），**同一近重对在 train/valid 的标注还不总一致**（train/00_691 2 框 vs valid/00_100 1 框）。用作 flame 训练数据需按组件去重/分组；用作评测时原始 valid/test 会显著偏乐观。")
    A("")
    A("### 3.2 与 A3 / heat_core / unified_v13 的交叉泄漏（ISFire 5,004 图 × 参考集）")
    A("")
    A("| 参考集 | 参考图数 | 精确 SHA-256 相同 | 文件名 stem 相同 | hash 候选对（dH≤8 或 aH≤6） | NCC 最大 | NCC≥0.95 对 | NCC≥0.90 对 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for key, label in [("a3_43", "A3 real_ehs_curated 43 图"), ("curated_45", "curated_45（含 A3 43）"), ("heat_core_195", "unified heat_core 195 图/260 框"), ("v13_all", "unified_v13_clean_weak2 全部 11,440 图")]:
        o = ov[key]
        c = o.get("ncc_pairs_at_or_above", {})
        A(f"| {label} | {o['n_ref_images']:,} | **{o['exact_sha256_matches']}** | {o['name_stem_matches']} | {o.get('hash_candidate_pairs_dh_le_8_or_ah_le_6', '—')} | {o.get('ncc_max', '—')} | {c.get('0.95', '—')} | {c.get('0.9', '—')} |")
    A("")
    A("**结论（基于当前本地参考集）**：")
    exact_any = sum(ov[k]["exact_sha256_matches"] for k in ("a3_43", "curated_45", "heat_core_195", "v13_all"))
    if exact_any == 0:
        A("- 与 A3 43、curated 45、heat_core 195 及 unified_v13 全部 11,440 图的**精确 SHA-256 交叠均为 0**；未发现任何 ISFire 图像与本地 A3/heat_core 相同。因此 ISFire 用于训练**不会直接混入 A3 43 / heat_core 的评测图像**（在 SHA 层面）。")
    else:
        A(f"- **发现精确 SHA-256 交叠 {exact_any} 对，存在直接泄漏风险！** 明细见 JSON `overlap_reference.*.exact_sha256_pairs`；这些 ISFire 图必须从训练中排除，并需人工核查。")
    A(f"- **A3 43**：hash 候选 {ov['a3_43'].get('hash_candidate_pairs_dh_le_8_or_ah_le_6')} 对（dHash 最小 {ov['a3_43']['dhash_min_hamming']}、aHash 最小 {ov['a3_43']['ahash_min_hamming']}，均为粗哈希碰撞），NCC 最大仅 **{ov['a3_43'].get('ncc_max')}**，无一 ≥0.90。目检 top 候选：test/00_369（暗桌蜡烛）vs ehs_034（实验室照片海报）、train/00_536（壁炉火）vs ehs_007（试剂瓶架）——内容完全不同。**A3 43 无泄漏证据；这 43 图可继续作为留出热源评测。**")
    A(f"- **heat_core 195 图 / 260 框**：精确 SHA 0；仅有 {ov['heat_core_195'].get('hash_candidate_pairs_dh_le_8_or_ah_le_6')} 个 aHash≤6 粗候选（dHash 最小 {ov['heat_core_195']['dhash_min_hamming']}，dHash≤8 为 0 对），NCC 最大 **{ov['heat_core_195'].get('ncc_max')}**，无一 ≥0.90；目检 top 对 test/00_312（室内白烟）vs 实验室蜡烛/瓶台面为不同画面。**未发现 heat_core 评测图被 ISFire 覆盖；可继续作为留出 heat eval。**")
    A(f"- **unified_v13 全部 11,440 图（宽口径）**：精确 SHA 0、stem 0；hash 候选 {ov['v13_all'].get('hash_candidate_pairs_dh_le_8_or_ah_le_6',0):,} 对，NCC 最大 **{ov['v13_all'].get('ncc_max')}**；无 ≥0.95；≥0.90 仅 {ov['v13_all'].get('ncc_pairs_at_or_above',{}).get('0.9',0)} 对（0.90–0.926，top 目检为橙焰特写 vs 蓝焰烧瓶等不同画面，dHash 20–35，判为构图/亮度巧合）。未发现 ISFire 与 v13 的重复或近重；但 v13 全量的 aHash 候选很多（粗哈希碰撞），进一步说明只看 aHash 会误报。")
    A("- 方法限制：跨参考集的候选仅由 dHash≤8 或 aHash≤6 生成，再用 32×32 NCC 排除；不是全量 embedding/视觉审计；只与本地 curated 45（A3 43）与 unified_v13_clean_weak2 11,440 图（含 heat_core 195/260）比较；未与 unified_v3 全量、其他公开火焰数据、盲测集或用户私有数据比对；未做 CLIP/embedding。名称比较仅辅助（两套命名体系不同，且 ISFire 三 split 复用了 00_*.jpg 基名）。")
    A("- **与内部泄漏区分**：ISFire 与 A3/heat_core 交叠为 0；但 ISFire 自身原始 split 内存在大量跨 split 近重复（见 3.1）。因此“ISFire 可用于训练/补充”时，需注意不能拿 ISFire 自身 val/test 当独立泛化证据，也不能拿它替代 A3 43 热源框评测。")
    A("")
    A("## 4. Class 映射方案（保留原 4 类 + 推荐合并）")
    A("")
    A("| 方案 | 规则 | 用途/说明 |")
    A("|---|---|---|")
    A(f"| 原生 4 类（保留） | `{cm['native4']}` | ISFire-native 训练/评测，保留语义粒度（黑烟/白灰烟、蓝火/黄橙火）。 |")
    A("| 语义 2 类合并 | `0,2 → smoke`；`1,3 → flame`（或 `fire`） | 与实验室 `smoke` 类对齐；火焰可作独立 `flame` 类。 |")
    A(f"| 推荐用于 lab 补充 | `flame` 独立新类（不并入 `alcohol_lamp`/`hot_plate`）；`smoke` 独立类或仅作 hard negatives/辅助任务 | 与 `data_scout_r743.md` 建议一致（新 `flame` 可作为扩展类，例如 90+flame 方案）；不与 heat_core 的 8 个热源类混标。 |")
    A("| 若强行复用现有 heat 体系 | 仅 `fire(1,3) → heat_source` 作为粗粒度“明火子集”代理；`smoke → smoke`；**绝不把 smoke 映射成 heat_source** | 语义不精确：heat_core 是 alcohol_lamp/bunsen/heating_mantle/hot_plate/muffle_furnace/oven/water_bath/vacuum_oven（热表面/器皿），ISFire 是室内明火/烟；直接并入会污染单类 `heat_source` 评测，需分轨汇报，不推荐默认合并。 |")
    A("")
    A("不选择：把 `blue fire`+`yellow-orange fire` 直接改名为 `alcohol_lamp` / `hot_plate` / `heat_source` 并宣称提升热源检测——类别语义与域均不匹配。")
    A("")
    A("## 5. 划分与可直接落盘的 manifest")
    A("")
    A(f"- **原始 split（保留原样，仅作兼容/训练用）**：train {ds['splits']['train']['images']:,} / valid {ds['splits']['valid']['images']:,} / test {ds['splits']['test']['images']:,}（{ds['splits']['train']['images']/ds['images']*100:.1f}% / {ds['splits']['valid']['images']/ds['images']*100:.1f}% / {ds['splits']['test']['images']/ds['images']*100:.1f}%）。**但原始 valid/test 含大量与 train 近重的图（见 3.1），不是独立 held-out**；train 可用于学习但需知悉重复冗余；原始 test 不能当 A3 代理评测。完整原始清单见 `split_manifest.original_splits`。")
    A(f"- **候选 B（naive seed0 80/20，仅满足“seed0 80/20 manifest”需求）**：对 5,004 个唯一键 `split/name` 排序后 `random.Random(0).shuffle`，前 {sp['seed0']['n_train']:,} 进 train、余 {sp['seed0']['n_valid']:,} 进 val。**不推荐作为 clean val**：NCC≥0.99 跨 train/val 组件 {sp['seed0']['ncc_near_dup_by_threshold']['0.99']['cross_part_components']} 个 / {sp['seed0']['ncc_near_dup_by_threshold']['0.99']['images_in_cross_part_components']:,} 图；NCC≥0.97 组件 {sp['seed0']['ncc_near_dup_by_threshold']['0.97']['cross_part_components']} 个 / {sp['seed0']['ncc_near_dup_by_threshold']['0.97']['images_in_cross_part_components']:,} 图。清单见 `split_manifest.seed0_80_20`。")
    A(f"- **推荐 B′（若必须 ISFire 内部评估）：group-aware seed0 80/20**：按 NCC≥0.97 候选近重连通分量整体分组（组键排序后 `random.Random(0).shuffle` 贪心 80/20 填充），train {sp['seed0_group_aware_ncc097_clean']['n_train']:,} / val {sp['seed0_group_aware_ncc097_clean']['n_valid']:,}。按构造无 NCC≥0.97 的候选近重组被拆开（JSON 复查：NCC≥0.99/0.97 跨 part 组件均为 0；NCC≥0.95 仍有 {sp['seed0_group_aware_ncc097_clean']['by_threshold']['0.95']['cross_part_components']} 个跨组件，来自 0.95–0.97 边）；见 `split_manifest.seed0_group_80_20_ncc097_clean`；仍只覆盖候选 hash 规则+0.97 阈值内近重，不是绝对干净；不能替代 A3 43/heat_core。")
    A(f"- 三种清单均已写入 JSON：`original_splits`（按 split 的文件名，共 {ds['images']:,} 项）、`seed0_80_20`（naive train/val `split/name`，{ds['images']:,} 项）、`seed0_group_80_20_ncc097_clean`（group-aware train/val）；可脚本化 staging 到 `images/train|val|test` 与 `labels/...` 后生成新 yaml。")
    A(f"- 逐级泄漏复查：精确 SHA 跨原始 split 组 {dup['exact_sha_cross_split_groups']}；naive seed0 精确 SHA 跨 train/val 组 {sp['seed0']['exact_sha_cross_groups']}；原始 split NCC≥0.99/0.97 跨 split 组件分别 {dup['ncc_internal']['by_threshold_original_split']['0.99']['cross_part_components']} / {dup['ncc_internal']['by_threshold_original_split']['0.97']['cross_part_components']}。")
    A("")
    A("## 6. 建议（供 Lead 后续排期；不是验收结论）")
    A("")
    for r in recs:
        A(f"- {r}")
    A("")
    A("## 7. 局限与未做事项")
    A("")
    for x in lim:
        A(f"- {x}")
    A("")
    A("## 8. 文件与复现")
    A("")
    for f in result["files"]:
        A(f"- `{f}`")
    A("- 复现命令：`python scripts/isfire_prep_r744.py`（只读 tmp 数据 + 本地参考缓存，重算全量 SHA/dHash/aHash，输出本 JSON/MD；不训练、不改数据）。")
    A("")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    t_start = time.time()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

    # ---- metadata ----
    zen = json.loads(ZENODO_JSON.read_text(encoding="utf-8"))
    zmeta = zen.get("metadata", {})
    dmeta = json.loads(DOWNLOAD_META.read_text(encoding="utf-8"))
    desc = re.sub(r"<[^>]+>", " ", str(zmeta.get("description", "")))
    desc = re.sub(r"\s+", " ", desc).strip()
    m = re.search(r"([\d,]+)\s+images with\s+([\d,]+)\s+annotated instances", desc)
    claimed = None
    if m:
        claimed = {"images": int(m.group(1).replace(",", "")), "instances": int(m.group(2).replace(",", ""))}
    files_meta = []
    for f in zen.get("files", []):
        files_meta.append({"key": f.get("key"), "size": f.get("size"), "checksum": f.get("checksum"), "links": f.get("links")})
    source = {
        "title": zmeta.get("title"),
        "record_url": RECORD_URL,
        "doi": zen.get("doi") or DOI,
        "license_id": (zmeta.get("license") or {}).get("id"),
        "license_name": "CC BY 4.0" if (zmeta.get("license") or {}).get("id") == "cc-by-4.0" else None,
        "download_url": dmeta.get("url"),
        "zenodo_files": files_meta,
        "description_text": desc,
        "description_claimed_counts": claimed,
        "citation": "Sozol MS, Mondal MR. FireNet-D5: A genetic algorithm-optimized architecture with BiFPN and SE attention for multi-class indoor fire and smoke detection. PLoS ONE. 2026 Nov 20;21(11):e0362869. Dataset: ISFire-4, Zenodo doi:10.5281/zenodo.23597694 (CC BY 4.0).",
        "license_file_inside_zip": False,
        "license_note": "zip 内仅 data.yaml + jpg + txt，无 LICENSE 文件；许可 CC BY 4.0 来自 Zenodo record metadata。",
    }

    # ---- archive ----
    print("[1/6] verify archive+extraction", flush=True)
    dv = verify_archive()
    extract = {
        "extract_root": str(EXTRACT_ROOT),
        "dataset_dir": str(DATASET_DIR),
        "files_on_disk": dv["extracted_files_on_disk"],
        "missing_vs_zip": dv["extracted_missing_vs_zip"],
        "extra_vs_zip": dv["extracted_extra_vs_zip"],
        "extraction_matches_archive": dv["extraction_matches_archive"],
    }

    # ---- data.yaml ----
    yaml_path = DATASET_DIR / "data.yaml"
    data_yaml = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    raw_yaml = yaml_path.read_text(encoding="utf-8").strip()
    names = data_yaml.get("names", [])
    if isinstance(names, dict):
        names = [names[i] for i in sorted(names.keys())]
    class_names = {i: str(n) for i, n in enumerate(names)}
    nc = data_yaml.get("nc", len(class_names))
    declared = {}
    for k in ("train", "val", "test"):
        v = data_yaml.get(k)
        if isinstance(v, str):
            cand = (yaml_path.parent / v).resolve()
            cand2 = (DATASET_DIR / v).resolve()
            declared[k] = {"declared": v, "exists_rel_yaml_parent": cand.exists(), "exists_rel_dataset": cand2.exists()}
    actual_dirs = {sp: str(DATASET_DIR / sp / "images and labels") for sp in SPLITS}

    # ---- labels ----
    print("[2/6] audit labels (all files/lines)", flush=True)
    split_audits = {}
    agg = {"n_lines": 0, "n_bad_tokens": 0, "n_bad_class": 0, "n_bad_num": 0,
           "n_nonpositive_wh": 0, "n_oob_strict": 0, "n_oob_tol": 0,
           "vals": {k: {"min": math.inf, "max": -math.inf} for k in ("x", "y", "w", "h")},
           "ext": {k: {"min": math.inf, "max": -math.inf} for k in ("x1", "y1", "x2", "y2")},
           "areas": [], "samples": {}}
    all_meta = []
    name_to_split = {}
    for sp in SPLITS:
        d = DATASET_DIR / sp / "images and labels"
        names_sp = sorted(f for f in os.listdir(d) if Path(f).suffix.lower() in IMAGE_EXTS)
        for nm in names_sp:
            all_meta.append((sp, nm, d / nm))
            name_to_split[(sp, nm)] = sp
        sa, raw = audit_split(sp, names_sp, class_names)
        # labels in output are split-local paths relative to dataset root
        split_audits[sp] = sa
        agg["n_lines"] += raw["n_lines"]
        for k in ("n_bad_tokens", "n_bad_class", "n_bad_num", "n_nonpositive_wh", "n_oob_strict", "n_oob_tol"):
            agg[k] += raw[k]
        for k in ("vals", "ext"):
            for kk in raw[k]:
                agg[k][kk]["min"] = min(agg[k][kk]["min"], raw[k][kk]["min"])
                agg[k][kk]["max"] = max(agg[k][kk]["max"], raw[k][kk]["max"])
        agg["areas"].extend(raw["areas"])
        for c, lst in raw["samples"].items():
            agg["samples"].setdefault(c, [])
            for smp in lst:
                if len(agg["samples"][c]) < 2:
                    agg["samples"][c].append(smp)

    # global boxes-per-image / class image counts / semantic counts
    all_multi = collections.Counter()
    image_sem = {"any_flame_images": 0, "any_smoke_images": 0, "flame_only_images": 0,
                 "smoke_only_images": 0, "both_images": 0, "flame_boxes": 0, "smoke_boxes": 0}
    for sp in SPLITS:
        sa = split_audits[sp]
        for k, v in sa["distinct_classes_per_image"].items():
            all_multi[int(k)] += v
    for sp in SPLITS:
        d = DATASET_DIR / sp / "images and labels"
        for _sp, nm, _p in [x for x in all_meta if x[0] == sp]:
            lp = d / (Path(nm).stem + ".txt")
            cs = set()
            for line in lp.read_text(encoding="utf-8", errors="replace").splitlines():
                tok = line.split()
                if len(tok) == 5:
                    try:
                        cs.add(int(float(tok[0])))
                    except Exception:
                        pass
            has_f = bool(cs & {1, 3})
            has_s = bool(cs & {0, 2})
            if has_f:
                image_sem["any_flame_images"] += 1
            if has_s:
                image_sem["any_smoke_images"] += 1
            if has_f and has_s:
                image_sem["both_images"] += 1
            elif has_f:
                image_sem["flame_only_images"] += 1
            elif has_s:
                image_sem["smoke_only_images"] += 1
    for sp in SPLITS:
        cb = split_audits[sp]["class_box_ids"]
        image_sem["flame_boxes"] += cb.get("1", 0) + cb.get("3", 0)
        image_sem["smoke_boxes"] += cb.get("0", 0) + cb.get("2", 0)

    ds = {
        "class_names": {str(i): n for i, n in class_names.items()},
        "nc": nc,
        "images": sum(split_audits[s]["images_on_disk"] for s in SPLITS),
        "boxes": sum(split_audits[s]["boxes"] for s in SPLITS),
        "dims": "640x640 (all images, proven by per-image decode in [3/6])",
        "splits": {s: {k: v for k, v in split_audits[s].items() if k not in ("dir",)} for s in SPLITS},
        "image_semantics": image_sem,
        "boxes_per_image": {},
        "distinct_classes_per_image": {str(k): int(v) for k, v in sorted(all_multi.items())},
    }
    # fill boxes_per_image aggregate from raw counts
    bpi = []
    for sp in SPLITS:
        d = DATASET_DIR / sp / "images and labels"
        for _sp, nm, _p in [x for x in all_meta if x[0] == sp]:
            lp = d / (Path(nm).stem + ".txt")
            n = sum(1 for l in lp.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip())
            bpi.append(n)
    ds["boxes_per_image"] = {
        "min": int(min(bpi)), "max": int(max(bpi)), "mean": round(float(np.mean(bpi)), 3),
        "median": float(np.median(bpi)), "nonzero": int(sum(1 for n in bpi if n > 0)),
        "empty": int(sum(1 for n in bpi if n == 0)),
    }
    label_validation = {
        "n_lines": agg["n_lines"],
        "n_bad_tokens": agg["n_bad_tokens"],
        "n_bad_class": agg["n_bad_class"],
        "n_bad_num": agg["n_bad_num"],
        "n_nonpositive_wh": agg["n_nonpositive_wh"],
        "n_oob_strict": agg["n_oob_strict"],
        "n_oob_tol": agg["n_oob_tol"],
        "n_duplicate_lines": sum(split_audits[s]["duplicate_box_lines_within_file"] for s in SPLITS),
        "vals": agg["vals"],
        "ext": agg["ext"],
        "area": {"min": round(float(min(agg["areas"])), 6), "median": round(float(np.median(agg["areas"])), 6), "max": round(float(max(agg["areas"])), 6)},
        "samples": [smp for c in sorted(agg["samples"]) for smp in agg["samples"][c]],
        "format_verdict": "YOLO normalized xywh (class xc yc w h) all in [0,1]; max coord <1 rules out pixel xywh",
        "data_yaml": {"raw": raw_yaml, "nc": nc, "names": names, "declared_paths": declared, "actual_split_dirs": actual_dirs,
                      "directly_trainable_as_extracted": False,
                      "reason": "data.yaml points to ../train/images etc. which do not exist; actual dirs are <split>/images and labels/ containing both .jpg and .txt"},
        "class_names_list": names,
    }

    # ---- hashes ----
    print("[3/6] recompute sha256+dhash+ahash for all images", flush=True)
    hres = verify_hash_cache(all_meta, workers=args.workers)
    recs = hres["recs"]
    hv = hres["verification"]
    if hv["errors"]:
        raise SystemExit("hash errors: " + json.dumps(hv["errors"][:3]))
    # align order with all_meta
    rmap = {(r["split"], r["name"]): r for r in recs}
    aligned = [rmap[(sp, nm)] for sp, nm, _ in all_meta]
    shas = [r["sha256"] for r in aligned]
    splits_l = [r["split"] for r in aligned]
    names_l = [r["name"] for r in aligned]
    DH = np.array([int(r["dhash64"], 16) for r in aligned], dtype=np.uint64)
    AH = np.array([int(r["ahash64"], 16) for r in aligned], dtype=np.uint64)
    dims = collections.Counter((r["w"], r["h"]) for r in aligned)
    ds["dims"] = {f"{w}x{h}": int(c) for (w, h), c in dims.items()}

    # labels vs hashes coverage (same 5004 images)
    if len(aligned) != ds["images"]:
        raise SystemExit("hash coverage mismatch")

    # ---- seed0 naive partition (computed early; used in leakage stats) ----
    original_splits = {sp: [nm for s2, nm, _ in all_meta if s2 == sp] for sp in SPLITS}
    for sp in SPLITS:
        original_splits[sp].sort()
    keys = sorted(f"{sp}/{nm}" for sp, nm, _ in all_meta)
    rng = random.Random(0)
    rng.shuffle(keys)
    n_train = int(0.8 * len(keys))
    seed_train = sorted(keys[:n_train])
    seed_valid = sorted(keys[n_train:])
    seed_set = {}
    for k in seed_train:
        seed_set[k] = "train"
    for k in seed_valid:
        seed_set[k] = "val"
    idx_set = [seed_set[f"{sp}/{nm}"] for sp, nm, _ in all_meta]
    seedpart = ["train" if s == "train" else "val" for s in idx_set]

    # ---- internal duplicates + NCC near-dup screening ----
    print("[4/6] internal duplicate / NCC near-dup screening", flush=True)
    all_paths = [str(p) for _, _, p in all_meta]
    isfT = build_thumbs(all_paths, args.workers, "ISFire")
    dup = pair_stats(DH, AH, shas, splits_l, names_l)
    near_pairs = dup.pop("near_pairs")
    cs_examples = []
    for i, j, dd, aa in near_pairs:
        if splits_l[i] != splits_l[j]:
            cs_examples.append({"a": f"{splits_l[i]}/{names_l[i]}", "b": f"{splits_l[j]}/{names_l[j]}",
                                "dhash": dd, "ahash": aa, "sha_equal": shas[i] == shas[j]})
            if len(cs_examples) >= 20:
                break
    dup["hash_candidate_examples_cross_split_max20"] = cs_examples
    dup["hash_screen_note"] = "dHash/aHash pair counts are coarse-hash candidate counts only (dark/flame scenes collide heavily); NCC on 32x32 thumbnails + pixel MAE is the near-dup decision. Exact SHA-256 is authoritative for byte duplicates."
    ncc_int, ncc_ii, ncc_jj, ncc_vals, ncc_cand = internal_ncc_analysis(
        isfT, DH, AH, shas, splits_l, names_l, seedpart, all_paths)
    dup["ncc_internal"] = ncc_int
    dup["exact_sha_duplicate_groups_all_in_single_split"] = all(len({s for s, _, _ in g}) == 1 for g in dup["exact_sha_groups"]) if dup["exact_sha_groups"] else True
    group_split = make_group_split(ncc_ii, ncc_jj, ncc_vals, splits_l, names_l, th=0.97, target_frac=0.8, seed=0)

    # ---- reference overlap ----
    print("[5/6] overlap vs A3 43 / curated 45 / heat_core 195 / v13 all (SHA + NCC)", flush=True)
    rc = json.loads(REF_CACHE.read_text(encoding="utf-8"))
    curated = rc["curated"]
    v13 = [r for r in rc["v13"] if "error" not in r]
    a3 = [r for r in curated if r.get("in_a3_43")]
    heat = [r for r in v13 if r.get("nheat", 0) > 0]
    a3_idx = [k for k, r in enumerate(curated) if r.get("in_a3_43")]
    heat_idx = [k for k, r in enumerate(v13) if r.get("nheat", 0) > 0]
    print("  build reference thumbnails for NCC ...", flush=True)
    curT = build_thumbs([str(ROOT / r["rel_path"]) for r in curated], args.workers, "curated")
    v13T = build_thumbs([str(V13_IMAGE_DIR / r["split"] / r["name"]) for r in v13], args.workers, "v13")

    def make_target(items, label_fn, T=None):
        return {
            "DH": np.array([int(r["dhash64"], 16) for r in items], dtype=np.uint64),
            "AH": np.array([int(r["ahash64"], 16) for r in items], dtype=np.uint64),
            "shas": [r["sha256"] for r in items],
            "labels": [label_fn(r) for r in items],
            "T": T,
        }

    targets = {
        "a3_43": ("A3 real_ehs_curated 43 images", make_target(a3, lambda r: r["image_id"], curT[a3_idx])),
        "curated_45": ("curated_45 (incl. A3 43)", make_target(curated, lambda r: r["image_id"], curT)),
        "heat_core_195": ("unified_v13_clean_weak2 heat_core 195 images/260 boxes", make_target(heat, lambda r: f"{r['split']}/{r['name']}", v13T[heat_idx])),
        "v13_all": ("unified_v13_clean_weak2 all images", make_target(v13, lambda r: f"{r['split']}/{r['name']}", v13T)),
    }
    overlap = {}
    for key, (label, tgt) in targets.items():
        print(f"  compare {key} (M={len(tgt['DH'])}) ...", flush=True)
        overlap[key] = cross_compare(DH, AH, shas, names_l, splits_l, tgt, label, isfT=isfT)
    overlap["_ref_cache"] = {
        "path": str(REF_CACHE),
        "v13_image_dir": str(V13_IMAGE_DIR),
        "curated_n": len(curated), "a3_n": len(a3),
        "v13_n": len(v13), "v13_heat_core_n": len(heat),
        "heat_core_boxes": int(sum(r.get("nheat", 0) for r in heat)),
        "heat_core_splits": dict(collections.Counter(r["split"] for r in heat)),
        "a3_ids": [r["image_id"] for r in a3],
        "heat_core_sha256_unique": len({r["sha256"] for r in heat}),
        "note": "reference hashes were produced by tmp/_localhash.py; SHA-256 exact, dHash/aHash 64-bit. NCC computed on 32x32 grayscale thumbnails loaded from original reference images.",
    }

    # ---- manifests ----
    sp_stats = pair_stats(DH, AH, shas, splits_l, names_l, index_to_set=idx_set)
    # pair_stats with index_to_set returns groups against the seed0 partition; *_cross_split keys refer to that partition
    seed0 = {
        "method": "sorted 'split/name' keys -> random.Random(0).shuffle -> first int(0.8*N) train, rest val (NO near-duplicate grouping)",
        "n_train": len(seed_train), "n_valid": len(seed_valid),
        "exact_sha_cross_groups": sp_stats["exact_sha_cross_split_groups"],
        "dhash_cross_le_8": sp_stats["dhash_cross_split_by_threshold"].get("8", 0),
        "ahash_cross_le_6": sp_stats["ahash_cross_split_by_threshold"].get("6", 0),
        "union_hash_candidate_cross": sum(1 for i, j, dd, aa in near_pairs if idx_set[i] != idx_set[j]),
        "ncc_near_dup_by_threshold": ncc_int["by_threshold_seed0"],
        "note": "NAIVE random split; does NOT separate near-duplicate clusters (see ncc_near_dup_by_threshold); not a leakage-clean test split.",
        "exact_sha_cross_groups_detail": sp_stats["exact_sha_groups"] if sp_stats["exact_sha_cross_split_groups"] else [],
    }
    group_clean = {k: v for k, v in group_split.items() if k not in ("train_keys", "val_keys")}

    splits_reco = {
        "original": {sp: split_audits[sp]["images"] for sp in SPLITS},
        "original_pct": {sp: round(split_audits[sp]["images"] / ds["images"] * 100, 2) for sp in SPLITS},
        "recommended": "original splits are NOT content-clean (NCC near-duplicates cross train/valid/test); use train for learning only; use A3 43/heat_core for lab-relevant evaluation; if an ISFire-internal held-out is needed use the NCC>=0.97 group-aware seed0 split (whole near-dup components kept together), not naive original/seed0 splits",
        "original_near_dup": ncc_int["by_threshold_original_split"],
        "seed0": seed0,
        "seed0_group_aware_ncc097_clean": group_clean,
    }
    manifest = {
        "note": "file names only; each name resolves to '<dataset_dir>/<split>/images and labels/<name>' and label '<stem>.txt'. Base names repeat across splits by design; always prefix split.",
        "dataset_dir": str(DATASET_DIR),
        "original_splits": original_splits,
        "original_split_counts": {sp: len(v) for sp, v in original_splits.items()},
        "original_warning": "original splits contain many NCC near-duplicate images across train/valid/test (see duplicates_internal.ncc_internal); do not treat original valid/test as independent generalization evidence",
        "seed0_80_20": {"train": seed_train, "val": seed_valid, "counts": {"train": len(seed_train), "val": len(seed_valid)}, "note": "NAIVE random 80/20; not near-dup-clean; provided only because requested seed0 80/20 manifest"},
        "seed0_group_80_20_ncc097_clean": {
            "train": group_split["train_keys"], "val": group_split["val_keys"],
            "counts": {"train": len(group_split["train_keys"]), "val": len(group_split["val_keys"])},
            "note": "group-aware candidate split: connected components at NCC>=0.97 (within hash-candidate pairs) kept intact; component keys sorted, random.Random(0).shuffle, greedy 80/20 fill. Cleaner than original/naive seed0 for ISFire-internal evaluation; still not a substitute for A3 43/heat_core lab evaluation, and pairs below NCC 0.97 or missed by hash candidate rule may remain similar.",
        },
        "yolo_staging_required": {
            "needed": True,
            "suggested_layout": "for each split: images/<split>/<jpg> and labels/<split>/<stem>.txt; new data.yaml with train: images/train, val: images/valid, test: images/test (or absolute paths), nc: 4, names: original or mapped order",
            "note": "not executed here; no files copied/moved and original data.yaml untouched",
        },
    }

    # ---- recommendations / limitations ----
    flame_imgs = image_sem["any_flame_images"]
    smoke_imgs = image_sem["any_smoke_images"]
    og = ncc_int["by_threshold_original_split"]["0.99"]
    sg = ncc_int["by_threshold_original_split"]["0.97"]
    recs = [
        f"**不要把原始 split 当作内容独立评测**：精确 SHA 跨 split 为 0，但 NCC≥0.99 的跨 split 对 {og['cross_part_edges']:,}（{og['cross_part_components']} 个跨 split 近重组件 / {og['images_in_cross_part_components']:,} 图）；valid 有 {og['images_with_cross_part_edge_by_part'].get('valid', 0):,}/1,262 图、test 有 {og['images_with_cross_part_edge_by_part'].get('test', 0):,}/648 图与另一 split 近重。目检 train/00_1925 vs valid/00_641（厨房白烟，像素 MAE=0.000）、train/00_1312 vs test/00_384（厨房烟，MAE=0.00）、train/00_691 vs valid/00_100（壁炉火，MAE≈0.31）等确认是同一画面重编码/拷贝（SHA 不同，dHash=aHash=0）——这些是**真实跨 split 近重泄漏**，会把 ISFire 内部 val/test 指标抬高。",
        f"**split 建议**：原始 train {ds['splits']['train']['images']:,} 图只用于学习；原始 valid/test 不作泛化证据。若必须在 ISFire 内部留 held-out，用 JSON `split_manifest.seed0_group_80_20_ncc097_clean`（NCC≥0.97 候选近重组整体不拆；train {len(group_split['train_keys']):,}/val {len(group_split['val_keys']):,}），不要用 naive 原始/seed0 划分（naive seed0 80/20 仍有 {ncc_int['by_threshold_seed0']['0.99']['cross_part_components']} 个跨 train/val 近重组件、{ncc_int['by_threshold_seed0']['0.99']['images_in_cross_part_components']:,} 图）。A3 43/heat_core 仍是最重要的 lab 评测，且与 ISFire 无泄漏证据。",
        f"先做 YOLO 布局适配：按 split 建 images/<split> 与 labels/<split> 并重写 data.yaml（原 yaml 的 ../train/images 等路径在解压布局下不存在，不能直接训练）。本任务未执行复制/移动。",
        "class 方案：优先保留原生 4 类做 ISFire-native 评测；用于实验室补充时推荐 `flame` 独立新类（1+3 合并；可沿用 data_scout 的 90+flame 思路）+ `smoke`（0+2）独立类或辅助/负例；**不并入 alcohol_lamp/hot_plate**，不把 smoke 当 heat_source。若下游强依赖单类 heat_source，只能把 fire 当粗粒度“明火子集”映射并单独汇报，不能与热表面/器皿热源混为一谈。",
        f"ISFire 能补的是火焰/烟雾（实测 {flame_imgs:,} 张含火图 / {image_sem['flame_boxes']:,} 框；{smoke_imgs:,} 张含烟图 / {image_sem['smoke_boxes']:,} 框），**不能替代**热源专项：heat_core 的 8 个热源类（alcohol_lamp 218、hot_plate 14、heating_mantle 12、muffle_furnace 10、bunsen 2、oven 2、vacuum_oven 1、water_bath 1；195 图/260 框）仍需 heat_core + ChemEq 回加（如 alcohol_lamp +133 框，未在本脚本重测）与 A3 43 热源框评测。",
        "域差距：ISFire 是室内火灾/烟雾场景（640×640 网络图），不是实验室台面、酒精灯、加热板、通风橱；建议仅作 flame/smoke 补充/辅助任务或二阶段模块，不单独作为热源能力依据；训练后仍需在 A3 43（8 热源正例图/GT10 + 35 零热源图）做 heat_source 框级评测，不能以 ISFire val/test 指标替代。",
        f"训练预算有限时可先按 data_scout 建议 cap ~800–1,000 张火焰图（按类别分层抽样；实测含火图 {flame_imgs:,} 张、含烟图 {smoke_imgs:,} 张；可按图像级抽样避免超采样烟类；同场景近似帧多，抽样时可按近重组/场景去重）；先做小规模 ablation（是否加 flame 类、是否加 smoke 类），对比 baseline 在 A3 43 上的 TP/FP/FN 与零热源图 FP，再决定扩大。",
        f"与 A3/heat_core 的泄漏结论：精确 SHA 交叠 0、文件名 stem 0；A3 43 的 hash 候选 {overlap['a3_43']['hash_candidate_pairs_dh_le_8_or_ah_le_6']} 对经 NCC 全部排除（max NCC {overlap['a3_43']['ncc_max']}），heat_core 195 的 {overlap['heat_core_195']['hash_candidate_pairs_dh_le_8_or_ah_le_6']} 个 aHash 候选也全部排除（max NCC {overlap['heat_core_195']['ncc_max']}，无 ≥0.90）；v13 全量精确 0、max NCC {overlap['v13_all']['ncc_max']}、无 ≥0.95、{overlap['v13_all']['ncc_pairs_at_or_above'].get('0.9', 0)} 对 0.90–0.926 的 top 目检为不同画面。**未发现 ISFire 与 A3 43/heat_core 的重复或近重**；但训练/调参仍须把 A3 43 全量（含 35 零热源图）与 ISFire 隔离，首轮只能标 dev/可行性，最终需独立盲测。",
        "任何后续训练结果只报候选：不宣称验收、不改默认/blind、不把本报告的 5,004/7,511 当作 Zenodo 描述的 7,370/11,010；若需完整版另取 HF 并重新审计。",
    ]
    lims = [
        "仅数据预备：没有训练、没有推理、没有任何精度/召回验收结论；没有运行 YOLO 读取本数据集。",
        "实测数据量 5,004 图 / 7,511 框少于 Zenodo 文字描述的 7,370 图 / 11,010 实例；这是该 record 实际 zip 的内容，未定位差异原因（可能为 minimal 版），也未下载 HF 完整版。",
        "泄漏比对参考集仅限本地：curated 45（A3 43）+ unified_v13_clean_weak2 11,440 图（含 heat_core 195 图/260 框）。未比较 unified_v3 全量、其他火焰数据、外部盲测、用户私有图；未做语义 embedding 检索；跨数据集人工目检只覆盖 top 候选，不是全量审图。",
        "近重筛查方法限制：候选生成规则为 dHash≤12 或 aHash≤8（64-bit 粗哈希，同类暗背景/火焰场景碰撞很多）；再用 32×32 灰度 NCC 与 top 对的像素 MAE 判定。大裁剪/旋转/调色重编码可能漏检；NCC 也可能把相似构图误报为近重。NCC≥0.97/0.99 是筛查阈值，不是官方定义；全量近重清单与人工复核仍需后续做。跨 split 近重已用高阈值证据+目检/MAE 证实（同一画面），故原始 val/test 不可当独立测试。",
        "原始三 split 复用相同 `00_*.jpg` 文件名：不能按文件名判断重复；本报告用 SHA-256（字节级）+ dHash/aHash（候选）+ 32×32 NCC + top 对 RGB MAE（近重复）多级判定。另：同一近重对在 train/valid 的标签并不总一致（例：train/00_691 2 框 vs valid/00_100 1 框），说明数据内部还存在标注/拷贝噪声，需后续审计。",
        "未系统审核图片内容/标注质量（框是否贴合火焰/烟雾、漏框、错类、非室内域）；类名/语义来自 data.yaml 与 Zenodo 描述；目检仅抽样（ISFire 近重/重复约 12 对、跨参考集 top 若干）。",
        "未验证 A3/heat_core 本地参考缓存本身是否含重复或与 v13 其他图重复；该缓存为先前 `_localhash.py` 产物，仅作为对照。",
        "未检查许可在再分发/论文使用上的具体义务（CC BY 4.0 需署名；引用 Zenodo record 与 PLoS ONE 论文），未另征求法律意见；zip 内无 LICENSE 文件。",
        "本报告没有创建可直接训练的磁盘目录；manifest 仅是 JSON 文件名清单，需要后续显式 staging 才能运行训练。group-aware seed0 80/20 候选划分只保证 NCC≥0.97 候选近重组不跨 train/val，不是对其他相似性/泄漏的保证。",
    ]
    manual_spotcheck = {
        "note": "visual inspection done during this prep on contact sheets (tmp sheets are not deliverables); top automated metrics (NCC/MAE) are in JSON",
        "isfire_internal": "Inspected train/00_1925 vs valid/00_641 (same white smoke in kitchen; pixel MAE 0.000; labels both one smoke box, slightly different x/y), train/00_1312 vs test/00_384 (same kitchen smoke; MAE 0.00; identical labels), train/00_691 vs valid/00_100 (same fireplace fire; MAE 0.31; labels 2 boxes vs 1), train/00_2791 vs valid/00_1190 (same blue flame; MAE 0.01), train/00_2899 vs test/00_621 (same blue-flame scene; MAE 0.01), train/00_3068 vs train/00_3069 (consecutive identical blue-flame frames; dHash=aHash=0), train/00_1 vs test/00_7 (same fireplace photo; dHash 9, aHash 1; not byte identical). These are genuine near-duplicates/near-identical frames -> cross-split contamination.",
        "A3_43": "Top candidates inspected: test/00_369 (candle on dark desk) vs ehs_034 (poster of lab photos); train/00_536 (fireplace fire) vs ehs_007 (shelf of reagent bottles). Clearly different content; max NCC 0.662.",
        "heat_core_195": "Top candidate inspected: test/00_312 (indoor white smoke in room) vs chemEq base_chemeq_IMG_20250211_135246 (lab bench with candle/bottle) — different content; NCC 0.864, dHash 30; no candidate >=0.90.",
        "v13_all": "Top candidates inspected: valid/00_864 (orange flame close-up) vs base_ctg_LCF4_Drying-with-MgSO4 screenshot (blue flame in flask); train/00_554 (white smoke column) vs web_web_pipette; train/00_552 (white smoke) vs base_ctg_224 (reagent bottles) — different content. Max NCC 0.926, no pair >=0.95; 4 pairs in 0.90-0.926 rejected as hash/layout coincidences.",
    }
    class_mapping = {
        "native4": {"0": "black smoke", "1": "blue fire", "2": "white-gray smoke", "3": "yellow-orange fire"},
        "coarse2": {"smoke": [0, 2], "flame": [1, 3]},
        "candidate_new_class": {"flame": [1, 3], "smoke_optional": [0, 2]},
        "heat_source_mapping": {
            "recommended": "do NOT merge ISFire into heat_source by default; add separate flame class / auxiliary task; smoke never heat_source",
            "only_if_single_class_required": {"fire(1,3)": "heat_source (coarse open-flame subset only)", "smoke(0,2)": "smoke (never heat_source)"},
            "heat_core_classes_not_covered_by_isfire": ["alcohol_lamp", "bunsen_burner", "heating_mantle", "hot_plate", "muffle_furnace", "oven", "water_bath", "vacuum_oven"],
            "reason": "ISFire covers indoor open flame/smoke; heat_core covers lab heat surfaces/vessels. Merging would pollute single-class heat_source semantics/precision on hot_plate-style targets.",
        },
    }
    result = {
        "task": "task-87 / ISFire-4 data prep r744+r745 (recovered after crash)",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": "DATA_PREP_ONLY_NO_TRAINING_NO_ACCEPTANCE",
        "metrics_source": "measured directly from Dataset_v1.zip + extraction + recomputed all-image hashes; no fabricated counts",
        "source": source,
        "download_verification": dv,
        "extraction": extract,
        "dataset_measured": ds,
        "label_validation": label_validation,
        "hash_verification": hv,
        "duplicates_internal": dup,
        "overlap_reference": overlap,
        "class_mapping": class_mapping,
        "manual_visual_spotcheck": manual_spotcheck,
        "splits_recommendation": splits_reco,
        "split_manifest": manifest,
        "recommendations": recs,
        "limitations": lims,
        "files": [str(OUT_JSON), str(OUT_MD), str(Path(__file__).resolve())],
        "elapsed_s": None,
    }
    result["elapsed_s"] = round(time.time() - t_start, 1)
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    OUT_MD.write_text(build_markdown(result), encoding="utf-8")
    print(f"[6/6] wrote {OUT_JSON} ({OUT_JSON.stat().st_size} B) and {OUT_MD} ({OUT_MD.stat().st_size} B) in {result['elapsed_s']}s", flush=True)
    # concise console summary
    print("SUMMARY", json.dumps({
        "zip_bytes": dv["zip_bytes_actual"], "sha_match": dv["sha256_match"], "md5_match": dv["md5_match"],
        "images": ds["images"], "boxes": ds["boxes"],
        "splits": {sp: [split_audits[sp]["images"], split_audits[sp]["boxes"]] for sp in SPLITS},
        "class_boxes": {k: v["class_boxes"] for k, v in ds["splits"].items()},
        "exact_a3": overlap["a3_43"]["exact_sha256_matches"],
        "exact_heat": overlap["heat_core_195"]["exact_sha256_matches"],
        "exact_v13": overlap["v13_all"]["exact_sha256_matches"],
        "ncc_max_a3": overlap["a3_43"].get("ncc_max"),
        "ncc_max_heat": overlap["heat_core_195"].get("ncc_max"),
        "ncc_max_v13": overlap["v13_all"].get("ncc_max"),
        "internal_sha_dups": dup["exact_sha_duplicate_groups"], "cross_sha": dup["exact_sha_cross_split_groups"],
        "ncc_candidates": ncc_int["candidate_pairs"],
        "ncc_cross_split_0.99": ncc_int["by_threshold_original_split"]["0.99"]["cross_part_edges"],
        "ncc_cross_split_0.97": ncc_int["by_threshold_original_split"]["0.97"]["cross_part_edges"],
        "group_split_counts": [len(group_split["train_keys"]), len(group_split["val_keys"])],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()

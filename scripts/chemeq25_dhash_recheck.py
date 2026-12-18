#!/usr/bin/env python3
"""Read-only independent dHash near-duplicate recheck for ChemEq25 test split (same algorithm as tracked audit)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/chemeq25_v3_clean"
NODUP = ROOT / "data/chemeq25_v3_clean_test_nodup/images"
OLD = ROOT / "reports/chemeq25_v3/near_duplicate_audit.json"
OUT = ROOT / "reports/fusion/chemeq25_dhash_recheck.json"


def dhash(path: Path):
    im = Image.open(path).convert("L").resize((17, 16), Image.Resampling.LANCZOS)
    a = np.asarray(im, dtype=np.uint8)
    return (a[:, 1:] > a[:, :-1]).flatten()


def packed(rows):
    return np.packbits(np.stack([r[1] for r in rows]), axis=1)


def main():
    t0 = time.time()
    splits = {}
    for split in ["train", "valid", "test"]:
        rows = []
        for p in sorted((DATA / split / "images").glob("*.jpg")):
            rows.append((p, dhash(p)))
        splits[split] = rows
    train_val = packed(splits["train"] + splits["valid"])
    test = packed(splits["test"])
    lut = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)
    counts = {2: 0, 5: 0, 8: 0, 16: 0}
    min_dist = {}
    for i, (p, h) in enumerate(splits["test"]):
        dist = np.sum(lut[np.bitwise_xor(test[i:i + 1], train_val)], axis=1)
        md = int(dist.min())
        min_dist[p.name] = md
        for t in counts:
            if md <= t:
                counts[t] += 1
    keep = {n for n, md in min_dist.items() if md > 5}
    nodup_names = {p.name for p in NODUP.glob("*.jpg")}
    old = json.loads(OLD.read_text(encoding="utf-8")) if OLD.exists() else {}
    old_raw = old.get("near_duplicate_counts") if isinstance(old, dict) else None
    old_counts = {str(k): int(v) for k, v in old_raw.items()} if isinstance(old_raw, dict) else None
    out = {"schema": "chemeq25-dhash-recheck-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "algorithm": "PIL LANCZOS grayscale 17x16, horizontal gradient bits; Hamming to all train+valid; same as scripts/audit_chemeq25_near_duplicates.py",
           "split_counts": {k: len(v) for k, v in splits.items()}, "near_duplicate_counts": {str(k): v for k, v in counts.items()},
           "test_total": len(min_dist), "keep_gt5": len(keep), "nodup_dir_count": len(nodup_names),
           "nodup_equals_keep_gt5": keep == nodup_names, "keep_minus_nodup": sorted(keep - nodup_names)[:10], "nodup_minus_keep": sorted(nodup_names - keep)[:10],
           "old_counts": old_counts, "matches_old_counts": old_counts == {str(k): v for k, v in counts.items()},
           "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("split_counts", "near_duplicate_counts", "test_total", "keep_gt5", "nodup_dir_count", "nodup_equals_keep_gt5", "matches_old_counts", "elapsed_s")}, ensure_ascii=False))


if __name__ == "__main__":
    main()

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
OUT = ROOT / "reports" / "safety_test" / "candidate_pool.json"
SOURCES = [ROOT / "data" / "web_raw", ROOT / "data" / "synth", ROOT / "data" / "targeted_candidates" / "images"]
EXCLUDED_LABELS = [ROOT / "data" / "web_labels_test_v2.csv", ROOT / "data" / "web_labels_test_v4_candidate.csv"]
EXCLUDED_DATASETS = [
    STRICT,
    Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v7_clean_targeted"),
    Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v12_clean_lowap"),
    Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v13_clean_weak2"),
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dhash(image: Image.Image) -> int:
    pixels = np.asarray(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=np.uint8)
    value = 0
    for bit in (pixels[:, 1:] > pixels[:, :-1]).flat:
        value = (value << 1) | int(bit)
    return value


def main() -> int:
    import csv

    excluded_sha = set()
    excluded_hash = []
    for dataset in EXCLUDED_DATASETS:
        for split in ("train", "val", "test"):
            for path in (dataset / "images" / split).glob("*"):
                if path.is_file():
                    excluded_sha.add(sha(path))
                    excluded_hash.append(dhash(Image.open(path)))
    for label_path in EXCLUDED_LABELS:
        for row in csv.DictReader(label_path.open(encoding="utf-8-sig")):
            path = ROOT / row["file_path"]
            if path.is_file():
                excluded_sha.add(sha(path))
                excluded_hash.append(dhash(Image.open(path)))
    candidates = []
    seen_sha = set()
    for source in SOURCES:
        for path in sorted(source.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}:
                continue
            digest = sha(path)
            if digest in excluded_sha or digest in seen_sha:
                continue
            image = Image.open(path)
            value = dhash(image)
            distance = min((value ^ other).bit_count() for other in excluded_hash)
            if distance <= 4:
                continue
            seen_sha.add(digest)
            candidates.append({"file": str(path.relative_to(ROOT)), "sha256": digest, "width": image.width, "height": image.height, "nearest_excluded_dhash_distance": distance})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"candidate_count": len(candidates), "label_status": "unlabeled", "candidates": candidates}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"candidate_count": len(candidates), "out": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

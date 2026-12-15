from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
MANIFEST = ROOT / "data" / "targeted_candidates" / "manifest.json"
OUT = ROOT / "reports" / "targeted_data" / "candidate_duplicate_audit.json"


def dhash(image: Image.Image) -> int:
    pixels = np.asarray(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=np.uint8)
    value = 0
    for bit in (pixels[:, 1:] > pixels[:, :-1]).flat:
        value = (value << 1) | int(bit)
    return value


def main() -> None:
    strict = {}
    for split in ("train", "val", "test"):
        for path in (STRICT / "images" / split).glob("*.jpg"):
            strict[hashlib.sha256(path.read_bytes()).hexdigest()] = (split, path)
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))["images"]
    duplicates = []
    for item in items:
        path = ROOT / item["file"]
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if sha in strict:
            split, strict_path = strict[sha]
            duplicates.append({"candidate_id": item["id"], "file": item["file"], "split": split, "strict_path": str(strict_path), "sha256": sha})
    OUT.write_text(json.dumps({"duplicate_count": len(duplicates), "duplicates": duplicates}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"duplicate_count": len(duplicates), "by_split": {s: sum(d["split"] == s for d in duplicates) for s in ("train", "val", "test")}}, ensure_ascii=False))
    for row in duplicates:
        print(row["candidate_id"], row["split"], row["strict_path"])


if __name__ == "__main__":
    main()

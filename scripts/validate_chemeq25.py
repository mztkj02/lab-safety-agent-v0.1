import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from PIL import Image

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
DATA = ROOT / "data/chemeq25/extracted/ChemEq25 (Main paper Scientific Data journal, Titl/ChemEq25"
OUT = ROOT / "reports/chemeq25"
OUT.mkdir(parents=True, exist_ok=True)
splits = ["train", "valid", "test"]
seen = {}
duplicates = []
errors = []
counts = {}
class_counts = Counter()
for split in splits:
    image_dir = DATA / split / "images"
    label_dir = DATA / split / "labels"
    images = sorted(image_dir.glob("*.jpg"))
    counts[split] = len(images)
    for image in images:
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        if digest in seen and seen[digest][0] != split:
            duplicates.append({"image": str(image.relative_to(DATA)), "other": str(seen[digest][1]), "sha256": digest})
        seen[digest] = (split, image)
        label = label_dir / f"{image.stem}.txt"
        if not label.exists():
            errors.append({"image": str(image.relative_to(DATA)), "error": "missing label"})
            continue
        with Image.open(image) as im:
            width, height = im.size
        for line_no, line in enumerate(label.read_text(encoding="utf-8").splitlines(), 1):
            parts = line.split()
            if len(parts) != 5:
                errors.append({"image": str(image.relative_to(DATA)), "line": line_no, "error": "bad field count"})
                continue
            cls = int(parts[0]); x,y,w,h = map(float, parts[1:])
            class_counts[cls] += 1
            if not (0 <= cls < 25 and 0 < x < 1 and 0 < y < 1 and 0 < w <= 1 and 0 < h <= 1 and x+w/2 <= 1.0001 and y+h/2 <= 1.0001):
                errors.append({"image": str(image.relative_to(DATA)), "line": line_no, "error": "invalid class or bbox"})
report = {"dataset": "ChemEq25 v5", "source": "https://data.mendeley.com/datasets/zptphkynt6/5", "license": "CC BY 4.0", "counts": counts, "class_counts": dict(sorted(class_counts.items())), "cross_split_exact_duplicates": duplicates, "errors": errors}
(OUT / "integrity_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"counts": counts, "duplicates": len(duplicates), "errors": len(errors)}, ensure_ascii=False))

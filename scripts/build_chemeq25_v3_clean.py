import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
SRC = Path(r"D:\XHHinfo\tmp\cq3out\ChemEq25_A Novel Multiclass Dataset for Detecting Chemical Laboratory Apparatus Using Image Processing and Deep Learning Approach\ChemEq25_dataset")
OUT = ROOT / "data/chemeq25_v3_clean"
REPORT = ROOT / "reports/chemeq25_v3"
REPORT.mkdir(parents=True, exist_ok=True)
seen = {}
manifest = []
removed = []
errors = []
for split in ["train", "valid", "test"]:
    for image in sorted((SRC / split / "images").glob("*.jpg")):
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        if digest in seen:
            removed.append({"split": split, "image": image.name, "duplicate_of": str(seen[digest])})
            continue
        seen[digest] = image
        label = SRC / split / "labels" / f"{image.stem}.txt"
        if not label.exists():
            errors.append({"image": image.name, "error": "missing label"})
            continue
        source_lines = label.read_text(encoding="utf-8").splitlines()
        lines = []
        for line in source_lines:
            parts = line.split()
            if len(parts) == 5:
                cls = int(parts[0])
                x, y, w, h = map(float, parts[1:])
            elif len(parts) >= 7 and len(parts) % 2 == 1:
                cls = int(parts[0])
                coords = list(map(float, parts[1:]))
                xs = coords[0::2]; ys = coords[1::2]
                x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
                x, y, w, h = (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1
            else:
                errors.append({"image": image.name, "error": "bad polygon field count", "line": line})
                continue
            if not (0 <= cls < 25 and 0 < x < 1 and 0 < y < 1 and 0 < w <= 1 and 0 < h <= 1 and x+w/2 <= 1.0001 and y+h/2 <= 1.0001):
                errors.append({"image": image.name, "error": "invalid label", "line": line})
                continue
            lines.append(f"{cls} {x:.8f} {y:.8f} {w:.8f} {h:.8f}")
        dest_dir = OUT / split
        (dest_dir / "images").mkdir(parents=True, exist_ok=True)
        (dest_dir / "labels").mkdir(parents=True, exist_ok=True)
        shutil.copy2(image, dest_dir / "images" / image.name)
        (dest_dir / "labels" / label.name).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        manifest.append({"split": split, "image": image.name, "sha256": digest, "annotations": len(lines)})
yaml = """path: D:/XHHinfo/projects/lab-safety-agent-v0.1/data/chemeq25_v3_clean
train: train/images
val: valid/images
test: test/images
nc: 25
names: ['Beaker', 'Buchner_Funnel', 'Burette_Stands', 'Calorimeter', 'Conical_Flask', 'Funnel', 'Glass_Rod', 'Measuring_Cylinder', 'Mechanical_Balance_Scale', 'Nessler_Reagent_Bottle', 'Pipette', 'Porcelain_Mortar Pestle', 'Precision_Weight_Scale', 'Reagent_Bottle', 'Round_Bottom_Flask_Borosilicate_Glass_1_Neck', 'Round_Bottom_Flask_Borosilicate_Glass_2_Neck', 'Round_Bottom_Flask_Borosilicate_Glass_3_Neck', 'Separating_Funnel', 'Spirit_Lamp', 'TestTube_Holder', 'Test_Tube', 'Volumetric_Flask', 'Volumetric_Pipet', 'Wash_Bottle', 'Weighing_Bottle']
"""
(OUT / "data.yaml").write_text(yaml, encoding="utf-8")
(REPORT / "manifest.json").write_text(json.dumps({"source": "ChemEq25 v3", "images": manifest, "removed_duplicates": removed, "errors": errors}, ensure_ascii=False, indent=2), encoding="utf-8")
print({s: sum(1 for r in manifest if r["split"] == s) for s in ["train", "valid", "test"]}, "removed", len(removed), "errors", len(errors))

import csv
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
SRC = ROOT / "data/chemeq25/extracted/ChemEq25 (Main paper Scientific Data journal, Titl/ChemEq25"
OUT = ROOT / "data/chemeq25_clean"
REPORT = ROOT / "reports/chemeq25"
REPORT.mkdir(parents=True, exist_ok=True)
rows = list(csv.DictReader((SRC / "Metadata.csv").open(encoding="utf-8-sig")))
by_image = defaultdict(list)
for row in rows:
    by_image[(row["Set"], row["Image"])].append(row)
seen = {}
removed = []
manifest = []
for split in ["train", "valid", "test"]:
    for image in sorted((SRC / split / "images").glob("*.jpg")):
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        if digest in seen:
            removed.append({"split": split, "image": image.name, "duplicate_of": str(seen[digest])})
            continue
        seen[digest] = image
        dest_dir = OUT / split
        (dest_dir / "images").mkdir(parents=True, exist_ok=True)
        (dest_dir / "labels").mkdir(parents=True, exist_ok=True)
        dest = dest_dir / "images" / image.name
        shutil.copy2(image, dest)
        annotations = by_image.get((split, image.name), [])
        lines = []
        for row in annotations:
            cls = int(row["Class_ID"])
            x, y, w, h = (float(row[k]) for k in ["X", "Y", "Width", "Height"])
            if not (0 <= cls < 25 and 0 < x < 1 and 0 < y < 1 and 0 < w <= 1 and 0 < h <= 1):
                raise ValueError((split, image.name, row))
            lines.append(f"{cls} {x:.8f} {y:.8f} {w:.8f} {h:.8f}")
        (dest_dir / "labels" / f"{image.stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        manifest.append({"split": split, "image": image.name, "sha256": digest, "annotations": len(lines)})
yaml = """path: D:/XHHinfo/projects/lab-safety-agent-v0.1/data/chemeq25_clean
train: train/images
val: valid/images
test: test/images
nc: 25
names: ['Beaker', 'Buchner_Funnel', 'Burette_Stands', 'Calorimeter', 'Conical_Flask', 'Funnel', 'Glass_Rod', 'Measuring_Cylinder', 'Mechanical_Balance_Scale', 'Nessler_Reagent_Bottle', 'Pipette', 'Porcelain_Mortar Pestle', 'Precision_Weight_Scale', 'Reagent_Bottle', 'Round_Bottom_Flask_Borosilicate_Glass_1_Neck', 'Round_Bottom_Flask_Borosilicate_Glass_2_Neck', 'Round_Bottom_Flask_Borosilicate_Glass_3_Neck', 'Separating_Funnel', 'Spirit_Lamp', 'TestTube_Holder', 'Test_Tube', 'Volumetric_Flask', 'Volumetric_Pipet', 'Wash_Bottle', 'Weighing_Bottle']
"""
(OUT / "data.yaml").write_text(yaml, encoding="utf-8")
(REPORT / "clean_manifest.json").write_text(json.dumps({"source": "https://data.mendeley.com/datasets/zptphkynt6/5", "license": "CC BY 4.0", "images": manifest, "removed_duplicates": removed}, ensure_ascii=False, indent=2), encoding="utf-8")
print({s: sum(1 for r in manifest if r["split"] == s) for s in ["train", "valid", "test"]}, "removed", len(removed))

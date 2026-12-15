from __future__ import annotations

import hashlib
import io
import json
from collections import Counter
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ZIP = Path(r"D:\XHHinfo\datasets\lab-yolo\external\labpics\LabPicsMedical.zip")
STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
OUT = Path(r"D:\XHHinfo\datasets\lab-yolo\labpics_medical_yolo")
REPORT = ROOT / "reports" / "targeted_data" / "labpics_medical_manifest.json"
TYPE_MAP = {
    "Tube": "test_tube",
    "Pippete": "pipette",
    "Bottle": "reagent_bottle",
    "IVBottle": "reagent_bottle",
    "Beaker": "beaker",
    "Cylinder": "measuring_cylinder",
    "Erlenmeyer": "conical_flask",
    "Jar": "wide_mouth_bottle",
    "Vial": "narrow_mouth_bottle",
    "Dish": "crystallizing_dish",
}


def dhash(image: Image.Image) -> int:
    small = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = np.asarray(small, dtype=np.uint8)
    bits = pixels[:, 1:] > pixels[:, :-1]
    value = 0
    for bit in bits.flat:
        value = (value << 1) | int(bit)
    return value


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def main() -> None:
    if OUT.exists():
        raise SystemExit(f"target already exists: {OUT}")
    (OUT / "images" / "train").mkdir(parents=True)
    (OUT / "labels" / "train").mkdir(parents=True)
    names = yaml.safe_load((STRICT / "data.yaml").read_text(encoding="utf-8"))["names"]
    name_to_id = {name: idx for idx, name in enumerate(names)}
    excluded_hashes = set()
    excluded_dhashes = []
    for split in ("val", "test"):
        for path in (STRICT / "images" / split).glob("*.jpg"):
            image = Image.open(path).convert("RGB")
            excluded_hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
            excluded_dhashes.append(dhash(image))
    import zipfile

    selected = []
    skipped = Counter()
    class_counts = Counter()
    with zipfile.ZipFile(ZIP) as archive:
        data_names = [name for name in archive.namelist() if name.endswith("/Data.json") and "/Train/" in name]
        for index, data_name in enumerate(data_names, 1):
            sample_dir = data_name.rsplit("/", 1)[0]
            image_name = f"{sample_dir}/Image.jpg"
            if image_name not in archive.namelist():
                skipped["missing_image"] += 1
                continue
            image_bytes = archive.read(image_name)
            sha = hashlib.sha256(image_bytes).hexdigest()
            if sha in excluded_hashes:
                skipped["exact_duplicate"] += 1
                continue
            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            dh = dhash(image)
            if any(hamming(dh, old) <= 2 for old in excluded_dhashes):
                skipped["near_duplicate"] += 1
                continue
            data = json.loads(archive.read(data_name))
            width, height = image.size
            rows = []
            for vessel in data.get("Vessels", {}).values():
                target = next((TYPE_MAP[t] for t in vessel.get("VesselType_ClassNames", []) if t in TYPE_MAP), None)
                if target is None:
                    continue
                mask_name = sample_dir + "/" + str(vessel.get("MaskFilePath") or "").lstrip("/")
                if mask_name not in archive.namelist():
                    continue
                mask = Image.open(io.BytesIO(archive.read(mask_name))).convert("L")
                bbox = mask.getbbox()
                if bbox is None:
                    continue
                x1, y1, x2, y2 = bbox
                if x2 - x1 < 4 or y2 - y1 < 4:
                    continue
                cx = (x1 + x2) / 2 / width
                cy = (y1 + y2) / 2 / height
                bw = (x2 - x1) / width
                bh = (y2 - y1) / height
                rows.append(f"{name_to_id[target]} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
                class_counts[target] += 1
            if not rows:
                skipped["no_mapped_vessels"] += 1
                continue
            sample_id = f"labpics_{index:04d}"
            image_out = OUT / "images" / "train" / f"{sample_id}.jpg"
            label_out = OUT / "labels" / "train" / f"{sample_id}.txt"
            image_out.parent.mkdir(parents=True, exist_ok=True)
            label_out.parent.mkdir(parents=True, exist_ok=True)
            image.save(image_out, quality=95)
            label_out.write_text("\n".join(rows) + "\n", encoding="utf-8")
            selected.append({"sample_id": sample_id, "source": sample_dir, "sha256": sha, "boxes": len(rows)})
            if index % 200 == 0:
                print(index, len(selected), flush=True)
    cfg = yaml.safe_load((STRICT / "data.yaml").read_text(encoding="utf-8"))
    cfg["path"] = str(OUT)
    cfg["train"] = "images/train"
    cfg["val"] = str(STRICT / "images" / "val")
    cfg["test"] = str(STRICT / "images" / "test")
    (OUT / "data.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    REPORT.write_text(json.dumps({"selected": len(selected), "class_counts": dict(class_counts), "skipped": dict(skipped), "samples": selected, "test_evaluated": False}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"selected": len(selected), "class_counts": dict(class_counts), "skipped": dict(skipped)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

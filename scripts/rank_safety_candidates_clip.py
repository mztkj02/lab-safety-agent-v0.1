from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_clip_rerank import build_text_features, classify_crops, load_local_clip  # noqa: E402

POOL = ROOT / "reports" / "safety_test" / "candidate_pool.json"
OUT = ROOT / "reports" / "safety_test" / "candidate_pool_clip_ranked.json"
CSV_OUT = ROOT / "reports" / "safety_test" / "candidate_pool_clip_ranked.csv"
CLIP = Path(r"D:\XHHinfo\relate-sandbox\weights\clip\ViT-B-32.pt")
SAFETY = ["gloves", "goggles", "lab coat", "face shield", "respirator", "fire extinguisher", "fire blanket", "eyewash", "safety shower", "first aid kit", "fume hood", "sharps container"]


def main() -> int:
    pool = json.loads(POOL.read_text(encoding="utf-8"))["candidates"]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, preprocess = load_local_clip(CLIP, device)
    names = SAFETY + ["normal laboratory scene"]
    text = build_text_features(model, names, device)
    images = [Image.open(ROOT / row["file"]).convert("RGB") for row in pool]
    probs = classify_crops(model, preprocess, images, text, device, batch_size=16)
    rows = []
    for row, prob in zip(pool, probs):
        safety_probs = prob[: len(SAFETY)]
        idx = int(safety_probs.argmax())
        rows.append({**row, "clip_top_class": SAFETY[idx], "clip_top_probability": float(safety_probs[idx]), "clip_normal_probability": float(prob[-1]), "clip_safety_margin": float(safety_probs[idx] - prob[-1])})
    rows.sort(key=lambda row: -row["clip_safety_margin"])
    OUT.write_text(json.dumps({"candidate_count": len(rows), "label_status": "unlabeled", "candidates": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({"top_class_counts": {name: sum(row["clip_top_class"] == name for row in rows) for name in SAFETY}, "out": str(OUT)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

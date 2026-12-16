from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "safety_test"
STRICT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
OUT = ROOT / "reports" / "safety_test" / "kimi_suggestion_duplicate_audit.json"


def dhash(path: Path) -> int:
    pixels = np.asarray(Image.open(path).convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=np.uint8)
    value = 0
    for bit in (pixels[:, 1:] > pixels[:, :-1]).flat:
        value = (value << 1) | int(bit)
    return value


def clip_embeddings(paths: list[Path]) -> np.ndarray:
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from evaluate_clip_rerank import load_local_clip
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, preprocess = load_local_clip(Path(r"D:\XHHinfo\relate-sandbox\weights\clip\ViT-B-32.pt"), device)
    tensors = torch.stack([preprocess(Image.open(path).convert("RGB")) for path in paths]).to(device)
    with torch.inference_mode():
        features = model.encode_image(tensors).float()
        features = features / features.norm(dim=-1, keepdim=True)
    return features.cpu().numpy()


def main() -> int:
    suggestion_files = ["kimi_missing17_suggestions.json", "kimi_container26_suggestions.json"]
    suggestions = {}
    for filename in suggestion_files:
        rows = json.loads((REPORTS / filename).read_text(encoding="utf-8"))["results"]
        suggestions[filename] = rows
    labeled_rows = list(csv.DictReader((REPORTS / "human_labels_template.csv").open(encoding="utf-8-sig")))
    reference_paths = [ROOT / row["file"] for row in labeled_rows if (row.get("human_label") or "").strip()]
    for split in ("train", "val", "test"):
        reference_paths.extend(path for path in (STRICT / "images" / split).glob("*") if path.is_file())
    for row in csv.DictReader((ROOT / "data" / "web_labels_test_v4_candidate.csv").open(encoding="utf-8-sig")):
        path = ROOT / row["file_path"]
        if path.is_file():
            reference_paths.append(path)
    reference_paths = list(dict.fromkeys(reference_paths))
    ref_hashes = [(path, dhash(path)) for path in reference_paths]
    report = {"thresholds": [6, 8, 10, 12], "files": {}, "reference_images": len(reference_paths)}
    for filename, rows in suggestions.items():
        hashes = [(row["index"], row["file"], dhash(ROOT / row["file"]), row["answer"].get("label")) for row in rows]
        pair_count = 0
        min_distance = 64
        conflicts = {str(threshold): [] for threshold in report["thresholds"]}
        for i, (id1, file1, hash1, label1) in enumerate(hashes):
            for id2, file2, hash2, label2 in hashes[i + 1:]:
                pair_count += 1
                distance = (hash1 ^ hash2).bit_count()
                min_distance = min(min_distance, distance)
                if label1 != label2:
                    for threshold in report["thresholds"]:
                        if distance <= threshold:
                            conflicts[str(threshold)].append({"a": id1, "b": id2, "distance": distance, "labels": [label1, label2]})
        cross = []
        for index, file, value, label in hashes:
            nearest_path, nearest_hash = min(ref_hashes, key=lambda item: (value ^ item[1]).bit_count())
            distance = (value ^ nearest_hash).bit_count()
            if distance <= 10:
                cross.append({"index": index, "file": file, "nearest_reference": str(nearest_path), "distance": distance, "label": label})
        report["files"][filename] = {"images": len(rows), "pair_count": pair_count, "min_distance": min_distance, "conflicts": conflicts, "cross_reference_near_duplicates": cross}
    pair_paths = [ROOT / row["file"] for row in suggestions["kimi_missing17_suggestions.json"] if row["index"] in {"11", "12"}]
    if len(pair_paths) == 2:
        embeddings = clip_embeddings(pair_paths)
        report["semantic_pair_11_12"] = {"dhash_distance": (dhash(pair_paths[0]) ^ dhash(pair_paths[1])).bit_count(), "clip_cosine": float(np.dot(embeddings[0], embeddings[1]))}
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()

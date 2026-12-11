#!/usr/bin/env python3
"""Build the review-gated unified_v4_clean_aug236 YOLO dataset.

Only accepted, non-quarantined augmentation candidates are opened. Strict train is
retained, strict val/test are hardlinked without decoding their images, and all
outputs are verified before reports are written. This script never starts training.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from PIL import Image, ImageOps

PROJECT = Path(__file__).resolve().parents[1]
CLEAN = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
OUTPUT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_aug236")
CANDIDATE_ROOT = PROJECT / "data" / "augmentation_candidates"
REPORT_ROOT = PROJECT / "reports" / "augmentation_ab"
REVIEW = CANDIDATE_ROOT / "review.csv"
QUARANTINE = REPORT_ROOT / "quarantine.csv"
ACCEPTED_AFTER_QUARANTINE = REPORT_ROOT / "accepted_after_quarantine.csv"
SPLITS = ("train", "val", "test")
SPLIT_ORDER = {split: index for index, split in enumerate(SPLITS)}
TRANSFORMS = ("rotation", "brightness", "contrast", "blur", "scale", "occlusion", "perspective")
QUOTAS = {
    "sand_core_funnel": 72,
    "narrow_mouth_bottle": 48,
    "spatula": 60,
    "pear_shaped_separatory_funnel": 48,
    "centrifuge_tube": 30,
    "culture_dish": 36,
    "dropper": 18,
}
TOTAL_LIMIT = 312
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dhash(path: Path) -> int:
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB").convert("L")
        image = image.resize((9, 8), Image.Resampling.LANCZOS)
        pixels = image.tobytes()
    value = 0
    for row in range(8):
        start = row * 9
        for col in range(8):
            value = (value << 1) | int(pixels[start + col] > pixels[start + col + 1])
    return value


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def snapshot_tree(root: Path) -> dict[str, tuple[int, int]]:
    snapshot: dict[str, tuple[int, int]] = {}
    for path in root.rglob("*"):
        if path.is_file():
            stat = path.stat()
            snapshot[path.relative_to(root).as_posix()] = (stat.st_size, stat.st_mtime_ns)
    return snapshot


def parse_label_text(text: str, class_count: int, source: str) -> list[tuple[int, float, float, float, float]]:
    rows: list[tuple[int, float, float, float, float]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError(f"{source}:{line_number}: expected 5 columns")
        class_id = int(parts[0])
        values = tuple(float(value) for value in parts[1:])
        if not 0 <= class_id < class_count:
            raise ValueError(f"{source}:{line_number}: class id outside namespace")
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"{source}:{line_number}: non-finite coordinate")
        x, y, width, height = values
        if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < width <= 1 and 0 < height <= 1):
            raise ValueError(f"{source}:{line_number}: invalid YOLO box")
        if x - width / 2 < -0.002 or x + width / 2 > 1.002 or y - height / 2 < -0.002 or y + height / 2 > 1.002:
            raise ValueError(f"{source}:{line_number}: box extends outside image")
        rows.append((class_id, x, y, width, height))
    if not rows:
        raise ValueError(f"{source}: empty label")
    return rows


def load_inputs() -> dict[str, Any]:
    clean_config = yaml.safe_load((CLEAN / "data.yaml").read_text(encoding="utf-8"))
    names = clean_config["names"]
    if not isinstance(names, list) or len(names) != 90:
        raise ValueError("clean data.yaml must contain the ordered 90-class list")
    clean_manifest = json.loads((CLEAN / "manifest.json").read_text(encoding="utf-8"))
    with (CLEAN / "image_manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        clean_rows = list(csv.DictReader(handle))
    if len(clean_rows) != clean_manifest["total_images"]:
        raise ValueError("clean image manifest row count does not match clean manifest")
    clean_by_sha: dict[str, dict[str, str]] = {}
    for row in clean_rows:
        if row["sha256"] in clean_by_sha:
            raise ValueError(f"duplicate clean SHA256: {row['sha256']}")
        clean_by_sha[row["sha256"]] = row

    candidate_manifest = json.loads((CANDIDATE_ROOT / "manifest.json").read_text(encoding="utf-8"))
    candidate_by_id = {row["candidate_id"]: row for row in candidate_manifest["candidates"]}
    with REVIEW.open(encoding="utf-8-sig", newline="") as handle:
        review_rows = list(csv.DictReader(handle))
    review_by_id = {row["candidate_id"]: row for row in review_rows}
    if len(review_rows) != 520 or len(review_by_id) != 520:
        raise ValueError("review.csv must contain 520 unique candidates")
    if set(review_by_id) != set(candidate_by_id):
        raise ValueError("review.csv and candidate manifest IDs differ")
    decisions = Counter(row["review_decision"] for row in review_rows)
    if decisions != Counter({"accept": 356, "reject": 164}):
        raise ValueError(f"unexpected review decisions: {dict(decisions)}")

    with QUARANTINE.open(encoding="utf-8-sig", newline="") as handle:
        quarantine_rows = list(csv.DictReader(handle))
    with ACCEPTED_AFTER_QUARANTINE.open(encoding="utf-8-sig", newline="") as handle:
        accepted_rows = list(csv.DictReader(handle))
    quarantine_ids = {row["candidate_id"] for row in quarantine_rows}
    accepted_ids = {row["candidate_id"] for row in accepted_rows}
    original_accept_ids = {row["candidate_id"] for row in review_rows if row["review_decision"] == "accept"}
    if len(quarantine_rows) != 25 or len(quarantine_ids) != 25:
        raise ValueError("quarantine.csv must contain 25 unique candidates")
    if len(accepted_rows) != 331 or len(accepted_ids) != 331:
        raise ValueError("accepted_after_quarantine.csv must contain 331 unique candidates")
    if accepted_ids != original_accept_ids - quarantine_ids:
        raise ValueError("accepted_after_quarantine.csv is not original accept minus quarantine")
    if any(row["original_review_decision"] != "accept" for row in quarantine_rows):
        raise ValueError("quarantine.csv contains a non-accept row")
    quarantine_groups = {(row["source_image_sha256"], row["class"]) for row in quarantine_rows}
    for row in accepted_rows:
        candidate = candidate_by_id[row["candidate_id"]]
        if (candidate["source_image_sha256"], row["class"]) in quarantine_groups:
            raise ValueError(f"accepted_after_quarantine.csv still contains quarantined source/class group: {row['candidate_id']}")
        if row["review_decision"] != "accept" or row["quarantine_status"] != "clear":
            raise ValueError(f"accepted_after_quarantine.csv contains unclear row: {row['candidate_id']}")

    return {
        "clean_config": clean_config,
        "clean_manifest": clean_manifest,
        "clean_rows": clean_rows,
        "clean_by_sha": clean_by_sha,
        "candidate_manifest": candidate_manifest,
        "candidate_by_id": candidate_by_id,
        "review_rows": review_rows,
        "review_by_id": review_by_id,
        "quarantine_rows": quarantine_rows,
        "quarantine_groups": quarantine_groups,
        "accept_rows": accepted_rows,
        "names": names,
    }


def evaluate_accept(
    review: dict[str, str],
    candidate: dict[str, Any],
    inputs: dict[str, Any],
    val_test_sha: set[str],
    val_test_dhash: set[int],
    val_test_groups: set[str],
) -> tuple[dict[str, Any] | None, dict[str, str] | None]:
    candidate_id = review["candidate_id"]

    def reject(reason: str, detail: str = "") -> tuple[None, dict[str, str]]:
        return None, {"candidate_id": candidate_id, "class": review["class"], "reason": reason, "detail": detail}

    if review["class"] != candidate["class"] or review["primary_transform"] != candidate["primary_transform"]:
        return reject("review_manifest_mismatch")
    if (candidate["source_image_sha256"], review["class"]) in inputs["quarantine_groups"]:
        return reject("quarantine_source_class_group")
    if json.loads(review["transforms"]) != candidate["transforms"]:
        return reject("transform_mismatch")

    clean_row = inputs["clean_by_sha"].get(candidate["source_image_sha256"])
    if clean_row is None:
        return reject("source_not_in_clean")
    if clean_row["split"] != "train":
        return reject("source_not_clean_train", clean_row["split"])
    if clean_row["group_id"] in val_test_groups:
        return reject("source_group_in_val_test", clean_row["group_id"])

    try:
        source_image = Path(review["source_image"])
        source_label = Path(candidate["source_label"])
        if sha256(source_image) != candidate["source_image_sha256"]:
            return reject("source_image_hash_mismatch")
        if sha256(source_label) != candidate["source_label_sha256"]:
            return reject("source_label_hash_mismatch")

        candidate_image = (PROJECT / review["candidate_image"]).resolve()
        candidate_label = (PROJECT / review["label_file"]).resolve()
        candidate_image.relative_to(CANDIDATE_ROOT.resolve())
        candidate_label.relative_to(CANDIDATE_ROOT.resolve())
        image_sha = sha256(candidate_image)
        if image_sha in val_test_sha:
            return reject("exact_sha_in_val_test")
        image_dhash = dhash(candidate_image)
        if image_dhash in val_test_dhash:
            return reject("exact_dhash_in_val_test")

        label_sha = sha256(candidate_label)
        label_rows = parse_label_text(candidate_label.read_text(encoding="utf-8-sig"), len(inputs["names"]), str(candidate_label))
        class_id = inputs["names"].index(review["class"])
        target_instances = sum(row[0] == class_id for row in label_rows)
        if target_instances == 0:
            return reject("target_class_missing_from_label")
        with Image.open(candidate_image) as opened:
            size = list(opened.size)
        if size != candidate["candidate_size"]:
            return reject("candidate_size_mismatch", f"{size} != {candidate['candidate_size']}")
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        return reject("invalid_candidate", str(exc))

    return {
        **review,
        **candidate,
        "clean_row": clean_row,
        "candidate_image_path": candidate_image,
        "candidate_label_path": candidate_label,
        "image_sha256": image_sha,
        "label_sha256": label_sha,
        "dhash_value": image_dhash,
        "dhash64": f"{image_dhash:016x}",
        "class_id": class_id,
        "target_instances": target_instances,
        "candidate_width": size[0],
        "candidate_height": size[1],
    }, None


def select_for_class(pool: list[dict[str, Any]], quota: int) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {transform: [] for transform in TRANSFORMS}
    for candidate in pool:
        groups[candidate["primary_transform"]].append(candidate)
    selected: list[dict[str, Any]] = []
    source_usage: Counter[str] = Counter()
    round_index = 0
    while len(selected) < quota:
        progressed = False
        offset = round_index % len(TRANSFORMS)
        order = TRANSFORMS[offset:] + TRANSFORMS[:offset]
        for transform in order:
            choices = groups[transform]
            if not choices:
                continue
            index = min(
                range(len(choices)),
                key=lambda item: (
                    source_usage[choices[item]["source_image_sha256"]],
                    choices[item]["source_image_sha256"],
                    choices[item]["candidate_id"],
                ),
            )
            candidate = choices.pop(index)
            candidate["source_usage_before"] = source_usage[candidate["source_image_sha256"]]
            selected.append(candidate)
            source_usage[candidate["source_image_sha256"]] += 1
            progressed = True
            if len(selected) == quota:
                break
        if not progressed:
            raise ValueError(f"not enough eligible candidates for quota {quota}")
        round_index += 1
    return selected


def select_candidates(evaluated: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    available = Counter(row["class"] for row in evaluated)
    quotas = {class_name: min(quota, available[class_name]) for class_name, quota in QUOTAS.items()}
    selected: list[dict[str, Any]] = []
    for class_name, quota in quotas.items():
        pool = [candidate for candidate in evaluated if candidate["class"] == class_name]
        selected.extend(select_for_class(pool, quota))
    if len(selected) > TOTAL_LIMIT:
        raise ValueError(f"selected {len(selected)} exceeds limit {TOTAL_LIMIT}")
    if len({row["candidate_id"] for row in selected}) != len(selected):
        raise ValueError("duplicate selected candidate ID")
    if len({row["image_sha256"] for row in selected}) != len(selected):
        raise ValueError("duplicate selected candidate image SHA256")
    for rank, candidate in enumerate(selected, 1):
        candidate["selection_rank"] = rank
    selected_ids = {row["candidate_id"] for row in selected}
    unused = [
        {
            "candidate_id": row["candidate_id"],
            "class": row["class"],
            "primary_transform": row["primary_transform"],
            "source_image": row["source_image"],
            "reason": "class_quota_after_transform_and_source_diversity",
        }
        for row in evaluated
        if row["candidate_id"] not in selected_ids
    ]
    return selected, unused, quotas


def link_or_copy(source: Path, target: Path, require_hardlink: bool) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if os.path.samefile(source, target):
            return "hardlink"
        if require_hardlink:
            raise ValueError(f"existing target is not the required hardlink: {target}")
        shutil.copy2(source, target)
        return "copy"
    try:
        os.link(source, target)
        return "hardlink"
    except OSError:
        if require_hardlink:
            raise
        shutil.copy2(source, target)
        return "copy"


def copy_clean_row(row: dict[str, str]) -> dict[str, Any]:
    split = row["split"]
    source_image = CLEAN / row["image"]
    source_label = CLEAN / row["label"]
    target_image = OUTPUT / row["image"]
    target_label = OUTPUT / row["label"]
    storage = link_or_copy(source_image, target_image, require_hardlink=split in ("val", "test"))
    target_label.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_label, target_label)
    label_sha = sha256(target_label)
    if label_sha != row["label_sha256"]:
        raise ValueError(f"clean label hash mismatch: {row['label']}")
    image_sha = row["sha256"]
    if storage == "copy":
        image_sha = sha256(target_image)
        if image_sha != row["sha256"]:
            raise ValueError(f"clean image hash mismatch: {row['image']}")
    return {
        **row,
        "origin": "clean",
        "candidate_id": "",
        "class": "",
        "class_id": "",
        "primary_transform": "",
        "source_image": str(source_image),
        "source_clean_image": str(source_image),
        "source_group_id": row["group_id"],
        "sha256": image_sha,
        "label_sha256": label_sha,
        "storage": storage,
    }


def copy_aug_row(candidate: dict[str, Any]) -> dict[str, Any]:
    suffix = candidate["candidate_image_path"].suffix.lower()
    if suffix not in IMAGE_SUFFIXES:
        raise ValueError(f"unsupported candidate suffix: {suffix}")
    stem = f"aug236__{candidate['candidate_id']}"
    image_rel = Path("images") / "train" / f"{stem}{suffix}"
    label_rel = Path("labels") / "train" / f"{stem}.txt"
    target_image = OUTPUT / image_rel
    target_label = OUTPUT / label_rel
    target_image.parent.mkdir(parents=True, exist_ok=True)
    target_label.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(candidate["candidate_image_path"], target_image)
    shutil.copy2(candidate["candidate_label_path"], target_label)
    if sha256(target_image) != candidate["image_sha256"]:
        raise ValueError(f"augmentation image hash mismatch: {candidate['candidate_id']}")
    if sha256(target_label) != candidate["label_sha256"]:
        raise ValueError(f"augmentation label hash mismatch: {candidate['candidate_id']}")
    clean_row = candidate["clean_row"]
    return {
        "split": "train",
        "image": image_rel.as_posix(),
        "label": label_rel.as_posix(),
        "origin": "augmentation",
        "candidate_id": candidate["candidate_id"],
        "class": candidate["class"],
        "class_id": str(candidate["class_id"]),
        "primary_transform": candidate["primary_transform"],
        "source_image": candidate["source_image"],
        "source_clean_image": str(CLEAN / clean_row["image"]),
        "source_group_id": clean_row["group_id"],
        "sha256": candidate["image_sha256"],
        "label_sha256": candidate["label_sha256"],
        "dhash64": candidate["dhash64"],
        "bytes": str(target_image.stat().st_size),
        "storage": "copy",
    }


def write_selected_csv(selected: list[dict[str, Any]], aug_rows: list[dict[str, Any]], val_test_dhash: set[int]) -> None:
    aug_by_id = {row["candidate_id"]: row for row in aug_rows}
    rows = []
    for candidate in selected:
        output_row = aug_by_id[candidate["candidate_id"]]
        min_distance = min((candidate["dhash_value"] ^ value).bit_count() for value in val_test_dhash)
        rows.append({
            "selection_rank": candidate["selection_rank"],
            "candidate_id": candidate["candidate_id"],
            "class": candidate["class"],
            "class_id": candidate["class_id"],
            "primary_transform": candidate["primary_transform"],
            "transforms": json.dumps(candidate["transforms"], ensure_ascii=False, separators=(",", ":")),
            "source_image": candidate["source_image"],
            "source_clean_image": str(CLEAN / candidate["clean_row"]["image"]),
            "source_group_id": candidate["clean_row"]["group_id"],
            "source_image_sha256": candidate["source_image_sha256"],
            "candidate_image": candidate["candidate_image"],
            "candidate_label": candidate["label_file"],
            "output_image": output_row["image"],
            "output_label": output_row["label"],
            "image_sha256": candidate["image_sha256"],
            "label_sha256": candidate["label_sha256"],
            "dhash64": candidate["dhash64"],
            "image_width": candidate["candidate_width"],
            "image_height": candidate["candidate_height"],
            "target_instances": candidate["target_instances"],
            "min_val_test_dhash_hamming": min_distance,
            "source_usage_before": candidate["source_usage_before"],
        })
    write_csv(OUTPUT / "selected_augmentations.csv", rows, list(rows[0]))


def write_image_manifest(rows: list[dict[str, Any]]) -> None:
    rows = sorted(rows, key=lambda row: (SPLIT_ORDER[row["split"]], row["image"]))
    fields = [
        "split", "image", "label", "origin", "candidate_id", "class", "class_id",
        "primary_transform", "source_image", "source_clean_image", "source_group_id",
        "sha256", "label_sha256", "dhash64", "bytes", "storage",
    ]
    write_csv(OUTPUT / "image_manifest.csv", rows, fields)


def build_manifest(inputs: dict[str, Any], selected: list[dict[str, Any]], all_rows: list[dict[str, Any]], unused: list[dict[str, Any]], excluded: list[dict[str, str]], quotas: dict[str, int]) -> dict[str, Any]:
    counts = Counter(row["split"] for row in all_rows)
    by_class = Counter(row["class"] for row in selected)
    by_transform = Counter(row["primary_transform"] for row in selected)
    class_support = {}
    for class_name in quotas:
        clean_support = inputs["clean_manifest"]["class_support"][class_name]
        selected_instances = sum(row["target_instances"] for row in selected if row["class"] == class_name)
        class_support[class_name] = {
            "clean_train_images": clean_support["train_images"],
            "clean_train_instances": clean_support["train_instances"],
            "selected_images": by_class[class_name],
            "selected_target_instances": selected_instances,
            "augmented_train_images": clean_support["train_images"] + by_class[class_name],
            "augmented_train_instances": clean_support["train_instances"] + selected_instances,
        }
    payload = {
        "schema_version": "1.0",
        "dataset": "unified_v4_clean_aug236",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "path": str(OUTPUT),
        "source": {
            "clean_dataset": str(CLEAN),
            "clean_data_yaml_sha256": sha256(CLEAN / "data.yaml"),
            "clean_manifest_sha256": sha256(CLEAN / "manifest.json"),
            "clean_image_manifest_sha256": sha256(CLEAN / "image_manifest.csv"),
            "candidate_manifest_sha256": sha256(CANDIDATE_ROOT / "manifest.json"),
            "review_csv_sha256": sha256(REVIEW),
            "quarantine_csv_sha256": sha256(QUARANTINE),
            "accepted_after_quarantine_csv_sha256": sha256(ACCEPTED_AFTER_QUARANTINE),
        },
        "class_count": len(inputs["names"]),
        "class_names": inputs["names"],
        "counts": {split: counts[split] for split in SPLITS},
        "total_images": sum(counts.values()),
        "clean_counts": inputs["clean_manifest"]["counts"],
        "selection": {
            "limit": TOTAL_LIMIT,
            "selected": len(selected),
            "original_accepted": 356,
            "quarantined_accept": 25,
            "accepted_after_quarantine": 331,
            "rejected": 164,
            "eligible_accepted": len(selected) + len(unused),
            "unused_accept": len(unused),
            "excluded_accept": len(excluded),
            "filter_chain": [
                {"stage": "accepted_after_quarantine", "count": 331},
                {"stage": "source_hash_in_strict_train", "count": len(selected) + len(unused)},
                {"stage": "selected_after_preserved_quotas", "count": len(selected)},
            ],
            "base_quotas": QUOTAS,
            "quotas": quotas,
            "quota_policy": "preserve original per-class quotas; cap at eligible accept count; never reallocate to reach 312",
            "by_class": dict(by_class),
            "by_transform": dict(by_transform),
            "unique_source_images": len({row["source_image_sha256"] for row in selected}),
            "algorithm": "Per-class quota; round-robin primary transforms; within each transform prefer the least-used clean source hash, then stable candidate ID.",
        },
        "class_support": class_support,
        "files": {
            "data_yaml": "data.yaml",
            "image_manifest": "image_manifest.csv",
            "selected_augmentations": "selected_augmentations.csv",
            "sha256sums": "SHA256SUMS.txt",
            "data_yaml_sha256": sha256(OUTPUT / "data.yaml"),
            "image_manifest_sha256": sha256(OUTPUT / "image_manifest.csv"),
            "selected_augmentations_sha256": sha256(OUTPUT / "selected_augmentations.csv"),
        },
        "storage_policy": {
            "clean_images": "hardlink when possible; val/test hardlink required",
            "clean_labels": "independent copy",
            "augmentation_images_and_labels": "independent copy",
            "warning": "Do not edit hardlinked output images in place; that would also change the strict baseline inode.",
        },
        "safety": {
            "training_started": False,
            "test_images_decoded_or_visually_read": False,
            "test_image_bytes_hashed_during_build": False,
            "reject_candidates_opened_copied_or_modified": False,
            "quarantined_accept_candidates_opened_copied_or_modified": False,
            "quarantine_source_class_groups_excluded": len(inputs["quarantine_groups"]),
            "clean_file_content_or_size_mtime_modified": False,
        },
    }
    write_json(OUTPUT / "manifest.json", payload)
    return payload


def write_sha256sums() -> None:
    lines = []
    for name in ("data.yaml", "manifest.json", "image_manifest.csv", "selected_augmentations.csv"):
        lines.append(f"{sha256(OUTPUT / name)}  {name}")
    with (OUTPUT / "image_manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            lines.append(f"{row['sha256']}  {row['image']}")
            lines.append(f"{row['label_sha256']}  {row['label']}")
    (OUTPUT / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def leakage_report(all_rows: list[dict[str, Any]], clean_rows: list[dict[str, str]]) -> dict[str, Any]:
    clean_val_test = [row for row in all_rows if row["origin"] == "clean" and row["split"] in ("val", "test")]
    aug_rows = [row for row in all_rows if row["origin"] == "augmentation"]
    val_test_sha = {row["sha256"] for row in clean_val_test}
    val_test_dhash = {int(row["dhash64"], 16) for row in clean_val_test}
    val_test_groups = {row["source_group_id"] for row in clean_val_test}
    exact = [row["candidate_id"] for row in aug_rows if row["sha256"] in val_test_sha]
    exact_dhash = [row["candidate_id"] for row in aug_rows if int(row["dhash64"], 16) in val_test_dhash]
    group_overlap = [row["candidate_id"] for row in aug_rows if row["source_group_id"] in val_test_groups]
    distance_histogram: Counter[int] = Counter()
    near_examples = []
    for row in aug_rows:
        value = int(row["dhash64"], 16)
        distance = min((value ^ other).bit_count() for other in val_test_dhash)
        distance_histogram[distance] += 1
        if distance <= 3:
            near_examples.append({"candidate_id": row["candidate_id"], "min_hamming": distance})
    clean_val_test_by_split = {
        split: {row["image"] for row in clean_rows if row["split"] == split}
        for split in ("val", "test")
    }
    output_val_test_by_split = {
        split: {row["image"] for row in clean_val_test if row["split"] == split}
        for split in ("val", "test")
    }
    return {
        "status": "passed" if not exact and not exact_dhash and not group_overlap else "failed",
        "exact_sha256_aug_vs_val_test": exact,
        "exact_dhash_hamming0_aug_vs_val_test": exact_dhash,
        "source_group_overlap_aug_vs_val_test": group_overlap,
        "dhash_min_distance_histogram": {str(key): distance_histogram[key] for key in sorted(distance_histogram)},
        "dhash_hamming_le_3_examples": near_examples,
        "val_file_set_equals_clean": clean_val_test_by_split["val"] == output_val_test_by_split["val"],
        "test_file_set_equals_clean": clean_val_test_by_split["test"] == output_val_test_by_split["test"],
        "val_image_count": len(output_val_test_by_split["val"]),
        "test_image_count": len(output_val_test_by_split["test"]),
        "test_image_content_reads": 0,
        "notes": [
            "Strict val/test image hashes and dHashes are reused from the independently verified strict manifest; output images are hardlinks and checked with os.path.samefile.",
            "Hamming 0 is the hard leakage gate. Distances 1-3 are reported as sensitivity warnings, not automatic rejections.",
        ],
    }


def verify_output(inputs: dict[str, Any], source_before: dict[str, tuple[int, int]] | None = None) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []

    def check(name: str, condition: bool, detail: Any = None) -> None:
        checks.append({"name": name, "passed": bool(condition), "detail": detail})
        if not condition:
            failures.append({"name": name, "detail": detail})

    manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
    config = yaml.safe_load((OUTPUT / "data.yaml").read_text(encoding="utf-8"))
    with (OUTPUT / "image_manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    with (OUTPUT / "selected_augmentations.csv").open(encoding="utf-8-sig", newline="") as handle:
        selected = list(csv.DictReader(handle))
    clean_by_image = {row["image"]: row for row in inputs["clean_rows"]}
    accept_ids = {row["candidate_id"] for row in inputs["accept_rows"]}
    reject_ids = {row["candidate_id"] for row in inputs["review_rows"] if row["review_decision"] == "reject"}

    check("data_yaml_path", config.get("path") == str(OUTPUT), config.get("path"))
    check("data_yaml_names", config.get("names") == inputs["names"])
    check("data_yaml_splits", all(config.get(split) == f"images/{split}" for split in SPLITS))
    check("manifest_data_yaml_hash", manifest["files"]["data_yaml_sha256"] == sha256(OUTPUT / "data.yaml"))
    check("manifest_image_manifest_hash", manifest["files"]["image_manifest_sha256"] == sha256(OUTPUT / "image_manifest.csv"))
    check("manifest_selected_hash", manifest["files"]["selected_augmentations_sha256"] == sha256(OUTPUT / "selected_augmentations.csv"))
    check("selected_count", len(selected) == manifest["selection"]["selected"] and len(selected) <= 312, len(selected))
    check("selected_ids_unique", len({row["candidate_id"] for row in selected}) == len(selected))
    check("selected_accept_only", all(row["candidate_id"] in accept_ids for row in selected))
    check("selected_no_reject", not any(row["candidate_id"] in reject_ids for row in selected))
    check("selected_no_quarantine", not any((row["source_image_sha256"], row["class"]) in inputs["quarantine_groups"] for row in selected))
    strict_train_sha = {row["sha256"] for row in inputs["clean_rows"] if row["split"] == "train"}
    check("selected_sources_in_strict_train", all(row["source_image_sha256"] in strict_train_sha for row in selected))
    check("selected_quotas", Counter(row["class"] for row in selected) == Counter(manifest["selection"]["quotas"]))
    filter_chain = manifest["selection"]["filter_chain"]
    check("filter_chain_counts", [row["count"] for row in filter_chain] == [331, len(selected) + manifest["selection"]["unused_accept"], len(selected)], filter_chain)
    check("eligible_accept_count", manifest["selection"]["eligible_accepted"] == len(selected) + manifest["selection"]["unused_accept"])
    aug_rows = [row for row in rows if row["origin"] == "augmentation"]
    check("selected_matches_augmentation_rows", {row["candidate_id"] for row in selected} == {row["candidate_id"] for row in aug_rows})
    check("selected_output_paths_match", {row["output_image"] for row in selected} == {row["image"] for row in aug_rows})
    check("selected_output_labels_match", {row["output_label"] for row in selected} == {row["label"] for row in aug_rows})

    counts = Counter(row["split"] for row in rows)
    expected_counts = {
        "train": inputs["clean_manifest"]["counts"]["train"] + len(selected),
        "val": inputs["clean_manifest"]["counts"]["val"],
        "test": inputs["clean_manifest"]["counts"]["test"],
    }
    check("output_counts", dict(counts) == expected_counts, {"actual": dict(counts), "expected": expected_counts})
    check("manifest_counts", manifest["counts"] == dict(counts))
    expected_images = {row["image"] for row in rows}
    expected_labels = {row["label"] for row in rows}
    actual_images = {path.relative_to(OUTPUT).as_posix() for path in (OUTPUT / "images").rglob("*") if path.is_file()}
    actual_labels = {path.relative_to(OUTPUT).as_posix() for path in (OUTPUT / "labels").rglob("*") if path.is_file()}
    check("image_file_set", actual_images == expected_images, {"extra": sorted(actual_images - expected_images)[:10], "missing": sorted(expected_images - actual_images)[:10]})
    check("label_file_set", actual_labels == expected_labels, {"extra": sorted(actual_labels - expected_labels)[:10], "missing": sorted(expected_labels - actual_labels)[:10]})

    hardlinks_checked = 0
    copied_images_hashed = 0
    labels_hashed = 0
    for row in rows:
        image = OUTPUT / row["image"]
        label = OUTPUT / row["label"]
        if not image.is_file() or not label.is_file():
            failures.append({"name": "missing_output_file", "detail": row["image"]})
            continue
        if row["storage"] == "hardlink":
            source = CLEAN / row["image"]
            if not os.path.samefile(image, source):
                failures.append({"name": "hardlink_mismatch", "detail": row["image"]})
            hardlinks_checked += 1
        else:
            if sha256(image) != row["sha256"]:
                failures.append({"name": "image_hash_mismatch", "detail": row["image"]})
            copied_images_hashed += 1
        if sha256(label) != row["label_sha256"]:
            failures.append({"name": "label_hash_mismatch", "detail": row["label"]})
        labels_hashed += 1
        if row["origin"] == "clean":
            clean_row = clean_by_image.get(row["image"])
            if clean_row is None or row["sha256"] != clean_row["sha256"] or row["label_sha256"] != clean_row["label_sha256"]:
                failures.append({"name": "clean_row_mismatch", "detail": row["image"]})

    for split in ("val", "test"):
        clean_set = {row["image"] for row in inputs["clean_rows"] if row["split"] == split}
        output_set = {row["image"] for row in rows if row["split"] == split}
        check(f"{split}_equals_clean", output_set == clean_set, len(output_set))
        check(f"{split}_no_augmentation", all(row["origin"] == "clean" for row in rows if row["split"] == split))
    clean_train_set = {row["image"] for row in inputs["clean_rows"] if row["split"] == "train"}
    output_train_set = {row["image"] for row in rows if row["split"] == "train"}
    aug_train_set = {row["image"] for row in rows if row["origin"] == "augmentation"}
    check("train_equals_clean_plus_aug", output_train_set == clean_train_set | aug_train_set)

    leak = leakage_report(rows, inputs["clean_rows"])
    check("leakage_gate", leak["status"] == "passed", leak)
    check("val_test_hardlink_required", all(row["storage"] == "hardlink" for row in rows if row["split"] in ("val", "test")))
    if source_before is not None:
        source_after = snapshot_tree(CLEAN)
        changed = sorted(set(source_before) | set(source_after))
        differences = [name for name in changed if source_before.get(name) != source_after.get(name)]
        check("clean_size_mtime_unchanged", not differences, differences[:20])
    for relative, expected in manifest["source"].items():
        if relative == "clean_dataset":
            continue
        path = {
            "clean_data_yaml_sha256": CLEAN / "data.yaml",
            "clean_manifest_sha256": CLEAN / "manifest.json",
            "clean_image_manifest_sha256": CLEAN / "image_manifest.csv",
            "candidate_manifest_sha256": CANDIDATE_ROOT / "manifest.json",
            "review_csv_sha256": REVIEW,
            "quarantine_csv_sha256": QUARANTINE,
            "accepted_after_quarantine_csv_sha256": ACCEPTED_AFTER_QUARANTINE,
        }[relative]
        check(f"source_hash:{relative}", sha256(path) == expected)

    return {
        "status": "passed" if not failures else "failed",
        "checks_passed": sum(row["passed"] for row in checks),
        "checks_total": len(checks),
        "checks": checks,
        "failures": failures[:100],
        "counts": dict(counts),
        "hardlinks_checked": hardlinks_checked,
        "copied_images_hashed": copied_images_hashed,
        "labels_hashed": labels_hashed,
        "test_image_content_reads": 0,
        "training_started": False,
    }


def write_reports(inputs: dict[str, Any], selected: list[dict[str, Any]], unused: list[dict[str, Any]], excluded: list[dict[str, str]], manifest: dict[str, Any], validation: dict[str, Any], leak: dict[str, Any]) -> None:
    by_class_rows = []
    for class_name, quota in manifest["selection"]["quotas"].items():
        support = manifest["class_support"][class_name]
        by_class_rows.append({
            "class": class_name,
            "quota": quota,
            "accepted": sum(row["class"] == class_name for row in inputs["accept_rows"]),
            "eligible_accepted": sum(row["class"] == class_name for row in selected) + sum(row["class"] == class_name for row in unused),
            "selected": support["selected_images"],
            "unused_accept": sum(row["class"] == class_name for row in unused),
            "excluded_accept": sum(row["class"] == class_name for row in excluded),
            "clean_train_images": support["clean_train_images"],
            "clean_train_instances": support["clean_train_instances"],
            "selected_target_instances": support["selected_target_instances"],
            "augmented_train_images": support["augmented_train_images"],
            "augmented_train_instances": support["augmented_train_instances"],
        })
    write_csv(REPORT_ROOT / "selection_by_class.csv", by_class_rows, list(by_class_rows[0]))
    transform_counts = Counter(row["primary_transform"] for row in selected)
    transform_rows = [{"primary_transform": transform, "selected": transform_counts[transform], "share": transform_counts[transform] / len(selected)} for transform in TRANSFORMS]
    write_csv(REPORT_ROOT / "selection_by_transform.csv", transform_rows, list(transform_rows[0]))
    cross_rows = []
    for class_name in QUOTAS:
        for transform in TRANSFORMS:
            cross_rows.append({"class": class_name, "primary_transform": transform, "selected": sum(row["class"] == class_name and row["primary_transform"] == transform for row in selected)})
    write_csv(REPORT_ROOT / "selection_by_class_transform.csv", cross_rows, list(cross_rows[0]))
    write_csv(REPORT_ROOT / "unused_accept.csv", unused, ["candidate_id", "class", "primary_transform", "source_image", "reason"])
    if excluded:
        write_csv(REPORT_ROOT / "excluded_accept.csv", excluded, ["candidate_id", "class", "reason", "detail"])
    write_json(REPORT_ROOT / "leakage_report.json", leak)
    write_json(REPORT_ROOT / "validation.json", validation)
    summary = {
        "status": validation["status"],
        "dataset": str(OUTPUT),
        "counts": manifest["counts"],
        "total_images": manifest["total_images"],
        "selected": manifest["selection"],
        "class_support": manifest["class_support"],
        "validation": {key: value for key, value in validation.items() if key not in ("checks", "failures")},
        "leakage": {key: value for key, value in leak.items() if key not in ("dhash_hamming_le_3_examples",)},
        "sha256sums_sha256": sha256(OUTPUT / "SHA256SUMS.txt"),
        "training_started": False,
        "test_status": "not_read_not_evaluated",
    }
    write_json(REPORT_ROOT / "summary.json", summary)

    class_lines = ["| 类别 | 配额 | accept | 选中 | strict train 图 | 新增目标实例 |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for row in by_class_rows:
        class_lines.append(f"| {row['class']} | {row['quota']} | {row['accepted']} | {row['selected']} | {row['clean_train_images']} | {row['selected_target_instances']} |")
    transform_lines = ["| 变换 | 选中 |", "| --- | ---: |"]
    transform_lines.extend(f"| {row['primary_transform']} | {row['selected']} |" for row in transform_rows)
    report = f"""# unified_v4_clean_aug236 数据交付

- 数据集：`{OUTPUT}`
- 构建脚本：`scripts/build_augmented_split.py`
- 基础划分：`{CLEAN}`（strict_v2）
- 选中：**{len(selected)}/331 accept-after-quarantine**；原 accept 356，quarantine 25，reject 164（reject 与 quarantine 候选图像/标签均未打开、未复制、未修改）。
- 过滤链：331 accept-after-quarantine → {len(selected) + len(unused)} source hash 命中 strict train → {len(selected)} 按原配额选中；strict 缺失来源 {len(excluded)}，配额未用满 {len(unused)}。
- train：{manifest['counts']['train']}（strict {manifest['clean_counts']['train']} + {len(selected)}）；val：{manifest['counts']['val']}；test：{manifest['counts']['test']}。
- 配额策略：保留原七类配额，某类 eligible 不足时只减少该类，不重分配名额；因此本批最多 {len(selected)} 张。

## 类别配额

{chr(10).join(class_lines)}

## 变换多样性

{chr(10).join(transform_lines)}

## 验证结果

- 状态：**{validation['status']}**；{validation['checks_passed']}/{validation['checks_total']} 项检查通过。
- 输出图片/标签：{manifest['total_images']} / {manifest['total_images']}；硬链接核验：{validation['hardlinks_checked']}；复制图片 SHA256 核验：{validation['copied_images_hashed']}；标签 SHA256 核验：{validation['labels_hashed']}。
- val/test 文件集合与 strict 完全一致；val/test 图片全部为硬链接，未解码、未视觉读取、未单独重读字节。
- 新增图 vs val/test：SHA256 泄漏 {len(leak['exact_sha256_aug_vs_val_test'])}；dHash Hamming=0 泄漏 {len(leak['exact_dhash_hamming0_aug_vs_val_test'])}；来源组重叠 {len(leak['source_group_overlap_aug_vs_val_test'])}。
- strict 源文件 size/mtime 未变；未启动训练；未评估 test。

## 主要文件

- `data.yaml`：90 类顺序不变，path 指向新数据集。
- `selected_augmentations.csv`：{len(selected)} 条选择明细（类别、变换、来源、输出路径、SHA256、dHash）。
- `reports/augmentation_ab/selected_augmentations.csv`：同内容提交副本，SHA256 与数据集内文件一致。
- `image_manifest.csv`：{manifest['total_images']} 张图片及标签的完整 SHA256 清单。
- `SHA256SUMS.txt`：数据、清单、图片和标签的校验和。
- `manifest.json`：数量、配额、来源哈希、存储策略和安全边界。
- `reports/augmentation_ab/validation.json`：逐项验证结果。
- `reports/augmentation_ab/leakage_report.json`：泄漏复核。
- `reports/augmentation_ab/AB_PLAN.md`：A/B 训练与评测方案。

## 注意

strict 图片使用硬链接以节省空间并保证 val/test 字节一致；**不要原位编辑输出图片**，否则会同时改动 strict 基线 inode。标签和 {len(selected)} 张新增图片是独立副本。
"""
    (REPORT_ROOT / "REPORT.md").write_text(report, encoding="utf-8")


def build(inputs: dict[str, Any], resume: bool = False) -> dict[str, Any]:
    if OUTPUT.exists() and not resume:
        raise FileExistsError(f"output already exists: {OUTPUT}; use --verify-only or --resume")
    if resume and (OUTPUT / "manifest.json").exists():
        raise FileExistsError(f"completed output already exists: {OUTPUT}; use --verify-only")
    source_before = snapshot_tree(CLEAN)
    val_test_rows = [row for row in inputs["clean_rows"] if row["split"] in ("val", "test")]
    val_test_sha = {row["sha256"] for row in val_test_rows}
    val_test_dhash = {int(row["dhash64"], 16) for row in val_test_rows}
    val_test_groups = {row["group_id"] for row in val_test_rows}

    with ThreadPoolExecutor(max_workers=12) as executor:
        evaluated_pairs = list(executor.map(
            lambda review: evaluate_accept(
                review,
                inputs["candidate_by_id"][review["candidate_id"]],
                inputs,
                val_test_sha,
                val_test_dhash,
                val_test_groups,
            ),
            inputs["accept_rows"],
        ))
    evaluated = [pair[0] for pair in evaluated_pairs if pair[0] is not None]
    excluded = [pair[1] for pair in evaluated_pairs if pair[1] is not None]
    selected, unused, quotas = select_candidates(evaluated)

    config = dict(inputs["clean_config"])
    config["path"] = str(OUTPUT)
    OUTPUT.mkdir(parents=True, exist_ok=resume)
    for split in SPLITS:
        (OUTPUT / "images" / split).mkdir(parents=True, exist_ok=True)
        (OUTPUT / "labels" / split).mkdir(parents=True, exist_ok=True)
    (OUTPUT / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")

    with ThreadPoolExecutor(max_workers=12) as executor:
        clean_output_rows = list(executor.map(copy_clean_row, inputs["clean_rows"]))
        aug_output_rows = list(executor.map(copy_aug_row, selected))
    all_rows = clean_output_rows + aug_output_rows
    write_selected_csv(selected, aug_output_rows, val_test_dhash)
    write_image_manifest(all_rows)
    manifest = build_manifest(inputs, selected, all_rows, unused, excluded, quotas)
    write_sha256sums()

    validation = verify_output(inputs, source_before)
    leak = leakage_report(all_rows, inputs["clean_rows"])
    write_reports(inputs, selected, unused, excluded, manifest, validation, leak)
    if validation["status"] != "passed":
        raise RuntimeError(f"verification failed; see {REPORT_ROOT / 'validation.json'}")
    return summary_result(manifest, validation, leak)


def summary_result(manifest: dict[str, Any], validation: dict[str, Any], leak: dict[str, Any]) -> dict[str, Any]:
    return {
        "dataset": str(OUTPUT),
        "counts": manifest["counts"],
        "selected": manifest["selection"],
        "validation": validation["status"],
        "checks": f"{validation['checks_passed']}/{validation['checks_total']}",
        "leakage": {
            "exact_sha256": len(leak["exact_sha256_aug_vs_val_test"]),
            "exact_dhash": len(leak["exact_dhash_hamming0_aug_vs_val_test"]),
            "source_group_overlap": len(leak["source_group_overlap_aug_vs_val_test"]),
        },
        "training_started": False,
        "test_status": "not_read_not_evaluated",
    }


def run_self_test() -> None:
    assert parse_label_text("0 0.5 0.5 0.2 0.3\n", 90, "self-test") == [(0, 0.5, 0.5, 0.2, 0.3)]
    try:
        parse_label_text("0 0.5 0.5 0 0.3\n", 90, "self-test")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid label accepted")
    pool = []
    for transform in TRANSFORMS:
        for index in range(2):
            pool.append({
                "candidate_id": f"{transform}_{index}",
                "class": "sand_core_funnel",
                "primary_transform": transform,
                "source_image_sha256": f"source_{index}",
            })
    chosen = select_for_class(pool, 7)
    assert len(chosen) == 7
    assert {row["primary_transform"] for row in chosen} == set(TRANSFORMS)

    one = [{
        "candidate_id": "sand_core_funnel__test",
        "class": "sand_core_funnel",
        "primary_transform": "rotation",
        "source_image_sha256": "source_test",
        "image_sha256": "image_test",
    }]
    selected, unused, quotas = select_candidates(one)
    assert quotas["sand_core_funnel"] == 1 and len(selected) == 1 and not unused

    review = {"candidate_id": "q", "class": "sand_core_funnel", "primary_transform": "rotation"}
    candidate = {"class": "sand_core_funnel", "primary_transform": "rotation", "source_image_sha256": "bad_source"}
    result, reason = evaluate_accept(
        review,
        candidate,
        {"quarantine_groups": {("bad_source", "sand_core_funnel")}},
        set(),
        set(),
        set(),
    )
    assert result is None and reason is not None and reason["reason"] == "quarantine_source_class_group"
    print("self-test: label validation, quota cap, transform diversity, and quarantine gate OK")


def main() -> int:
    global CLEAN
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=False, help="approved strict baseline dataset; required for build and verify")
    parser.add_argument("--verify-only", action="store_true", help="verify the existing output without rebuilding")
    parser.add_argument("--resume", action="store_true", help="resume an incomplete output from the same approved base")
    parser.add_argument("--self-test", action="store_true", help="run small assert-based self-checks")
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return 0
    if args.base is None:
        parser.error("--base is required so a rejected strict manifest cannot be reused accidentally")
    CLEAN = args.base
    inputs = load_inputs()
    if args.verify_only:
        validation = verify_output(inputs)
        write_json(REPORT_ROOT / "validation.json", validation)
        print(json.dumps({key: value for key, value in validation.items() if key not in ("checks", "failures")}, ensure_ascii=False, indent=2))
        return 0 if validation["status"] == "passed" else 2
    result = build(inputs, resume=args.resume)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

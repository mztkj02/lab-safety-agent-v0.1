#!/usr/bin/env python3
"""Build a leakage-free YOLO dataset from unified_v3_balanced.

Only this script, reports/data_integrity/, and the requested output dataset are
written. The source dataset is opened read-only. Output images are hardlinked
when possible (copy fallback); labels are copied.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Iterable, Optional

import yaml
from PIL import Image, ImageOps

ROOT = Path(r"D:\XHHinfo\datasets\lab-yolo")
DEFAULT_SRC = ROOT / "unified_v3_balanced"
DEFAULT_OUT = ROOT / "unified_v4_clean"
DEFAULT_REPORTS = Path(__file__).resolve().parents[1] / "reports" / "data_integrity"
SPLITS = ("train", "val", "test")
SPLIT_PRIORITY = {"train": 0, "test": 1, "val": 2}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
SOURCE_NAMES = {
    "cald": "cald",
    "ctg": "ctg2",
    "hein": "heinsight4_vessel",
    "chemeq": "chemeq25_v3",
}
_TEMPORAL_PATTERN = re.compile(r"(?:IMG_)?(\d{8})[_-](\d{6})")


@dataclass(frozen=True)
class Record:
    path: Path
    label: Path
    split: str
    sha256: str
    dhash: int
    label_sha256: str
    rows: tuple[tuple[int, float, float, float, float], ...]
    source: str
    original: str
    kind: str
    size: int
    mtime_ns: int

    @property
    def dhash64(self) -> str:
        return f"{self.dhash:016x}"

    @property
    def origin_key(self) -> tuple[str, str]:
        return self.source, self.original


class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dhash_image(image: Image.Image) -> int:
    image = ImageOps.exif_transpose(image).convert("RGB").convert("L")
    image = image.resize((9, 8), Image.Resampling.LANCZOS)
    pixels = image.tobytes()
    value = 0
    for y in range(8):
        row = y * 9
        for x in range(8):
            value = (value << 1) | int(pixels[row + x] > pixels[row + x + 1])
    return value


def dhash_file(path: Path) -> int:
    with Image.open(path) as image:
        return dhash_image(image)


def infer_origin(stem: str) -> tuple[str, str]:
    """Infer source and original-image id from unified/balanced filenames."""
    for marker in ("base_", "web_"):
        index = stem.find(marker)
        if index >= 0:
            core = stem[index:]
            break
    else:
        return "unknown", stem

    if core.startswith("web_"):
        return "web_lab", core[4:]
    if core.startswith("base_"):
        rest = core[5:]
        source, separator, original = rest.partition("_")
        if not separator or not original:
            return "unknown", core
        return SOURCE_NAMES.get(source, source), original
    return "unknown", core


def classify_stem(stem: str) -> tuple[str, str, str]:
    if stem.startswith("borrow_"):
        kind = "borrowed_val_test"
    elif stem.startswith("bal_"):
        kind = "oversampled"
    else:
        kind = "original"
    source, original = infer_origin(stem)
    return kind, source, original


def validate_label_text(text: str, class_count: int, source: str) -> tuple[tuple[int, float, float, float, float], ...]:
    rows: list[tuple[int, float, float, float, float]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError(f"{source}:{line_number}: expected 5 columns, got {len(parts)}")
        try:
            class_id = int(parts[0])
            values = tuple(float(value) for value in parts[1:])
        except ValueError as exc:
            raise ValueError(f"{source}:{line_number}: non-numeric label") from exc
        if not 0 <= class_id < class_count:
            raise ValueError(f"{source}:{line_number}: class id {class_id} outside 0..{class_count - 1}")
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"{source}:{line_number}: non-finite coordinate")
        x, y, width, height = values
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and 0.0 < width <= 1.0 and 0.0 <= height <= 1.0):
            raise ValueError(f"{source}:{line_number}: invalid YOLO box")
        if height <= 0.0:
            raise ValueError(f"{source}:{line_number}: non-positive box height")
        if x - width / 2 < -0.002 or x + width / 2 > 1.002 or y - height / 2 < -0.002 or y + height / 2 > 1.002:
            raise ValueError(f"{source}:{line_number}: box extends outside image by more than 0.002")
        rows.append((class_id, x, y, width, height))
    if not rows:
        raise ValueError(f"{source}: empty label")
    return tuple(rows)


def scan_dataset(root: Path, names: list[str]) -> tuple[list[Record], Counter, list[str], dict[str, tuple[int, int]]]:
    records: list[Record] = []
    ignored: Counter = Counter()
    orphan_labels: list[str] = []
    stats: dict[str, tuple[int, int]] = {}

    for split in SPLITS:
        image_dir = root / "images" / split
        label_dir = root / "labels" / split
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise FileNotFoundError(f"missing split directory: {image_dir} or {label_dir}")

        label_map: dict[str, Path] = {}
        for label in sorted(label_dir.iterdir()):
            if not label.is_file():
                continue
            stat = label.stat()
            stats[str(label.resolve())] = (stat.st_size, stat.st_mtime_ns)
            if label.suffix.lower() != ".txt":
                ignored[f"label:{label.suffix.lower()}"] += 1
                continue
            if label.stem in label_map:
                raise ValueError(f"duplicate label stem in {split}: {label.stem}")
            label_map[label.stem] = label

        used_labels: set[str] = set()
        for image in sorted(image_dir.iterdir()):
            if not image.is_file():
                continue
            stat = image.stat()
            stats[str(image.resolve())] = (stat.st_size, stat.st_mtime_ns)
            suffix = image.suffix.lower()
            if suffix not in IMAGE_SUFFIXES:
                ignored[suffix] += 1
                continue
            label = label_map.get(image.stem)
            if label is None:
                raise ValueError(f"missing label for {image}")
            used_labels.add(image.stem)
            raw_label = label.read_bytes()
            rows = validate_label_text(raw_label.decode("utf-8-sig"), len(names), str(label))
            kind, source, original = classify_stem(image.stem)
            records.append(Record(
                path=image,
                label=label,
                split=split,
                sha256=sha256_file(image),
                dhash=dhash_file(image),
                label_sha256=hashlib.sha256(raw_label).hexdigest(),
                rows=rows,
                source=source,
                original=original,
                kind=kind,
                size=stat.st_size,
                mtime_ns=stat.st_mtime_ns,
            ))

        for stem in sorted(set(label_map) - used_labels):
            orphan_labels.append(str(label_map[stem]))

    for metadata in (root / "data.yaml", root / "balance_report.json", root / "manifest.json"):
        if metadata.is_file():
            stat = metadata.stat()
            stats[str(metadata.resolve())] = (stat.st_size, stat.st_mtime_ns)
    return records, ignored, orphan_labels, stats


def load_records_from_manifest(manifest_path: Path, names: list[str]) -> tuple[list[Record], dict[str, tuple[int, int]]]:
    """Load an existing clean manifest and revalidate every referenced file."""
    manifest_path = manifest_path.resolve()
    stats: dict[str, tuple[int, int]] = {}
    records: list[Record] = []
    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        image = Path(row["source_image"])
        label = Path(row["source_label"])
        image_stat = image.stat()
        label_stat = label.stat()
        raw_label = label.read_bytes()
        sha = sha256_file(image)
        dhash = dhash_file(image)
        label_sha = hashlib.sha256(raw_label).hexdigest()
        if sha != row["sha256"] or f"{dhash:016x}" != row["dhash64"]:
            raise ValueError(f"manifest hash mismatch: {image}")
        if label_sha != row["label_sha256"]:
            raise ValueError(f"manifest label hash mismatch: {label}")
        records.append(Record(
            path=image,
            label=label,
            split=row["split"],
            sha256=sha,
            dhash=dhash,
            label_sha256=label_sha,
            rows=validate_label_text(raw_label.decode("utf-8-sig"), len(names), str(label)),
            source=row["source"],
            original=row["original"],
            kind="original",
            size=image_stat.st_size,
            mtime_ns=image_stat.st_mtime_ns,
        ))
        stats[str(image.resolve())] = (image_stat.st_size, image_stat.st_mtime_ns)
        stats[str(label.resolve())] = (label_stat.st_size, label_stat.st_mtime_ns)
    return records, stats


def temporal_stamp(record: Record) -> Optional[int]:
    """Parse capture timestamps such as IMG_20250105_154448 from original ids."""
    match = _TEMPORAL_PATTERN.search(record.original)
    if not match:
        return None
    try:
        return int(datetime.strptime("_".join(match.groups()), "%Y%m%d_%H%M%S").replace(tzinfo=timezone.utc).timestamp())
    except ValueError:
        return None


def temporal_components(records: list[Record], max_gap_seconds: int) -> list[list[int]]:
    """Group same-source filename timestamps when consecutive frame gaps are bounded."""
    buckets: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for index, record in enumerate(records):
        stamp = temporal_stamp(record)
        if stamp is not None:
            buckets[record.source].append((stamp, index))
    components: list[list[int]] = []
    for source in sorted(buckets):
        items = sorted(buckets[source])
        current: list[int] = []
        previous: Optional[int] = None
        for stamp, index in items:
            if previous is None or stamp - previous <= max_gap_seconds:
                current.append(index)
            else:
                if len(current) > 1:
                    components.append(current)
                current = [index]
            previous = stamp
        if len(current) > 1:
            components.append(current)
    return components


def load_visual_groups(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return {row["source_image"]: row["visual_group_id"] for row in csv.DictReader(handle)}


def visual_group_components(records: list[Record], visual_group_by_path: dict[str, str]) -> list[list[int]]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for index, record in enumerate(records):
        group_id = visual_group_by_path.get(str(record.path.resolve()))
        if group_id:
            grouped[group_id].append(index)
    return [indices for indices in grouped.values() if len(indices) > 1]


def trusted_dhash_pairs(records: list[Record], pairs: Iterable[tuple[int, int]], same_source_only: bool) -> list[tuple[int, int]]:
    if not same_source_only:
        return list(pairs)
    by_hash: dict[int, set[str]] = defaultdict(set)
    for record in records:
        by_hash[record.dhash].add(record.source)
    return [(left, right) for left, right in pairs if by_hash[left] & by_hash[right]]


def near_hash_pairs(hashes: Iterable[int], threshold: int) -> list[tuple[int, int]]:
    """Return distinct 64-bit dHash pairs with 1 <= Hamming distance <= threshold.

    With threshold t, t+1 bands guarantee that any pair within distance t shares
    at least one band. This avoids an all-pairs scan.
    """
    values = sorted(set(hashes))
    if threshold == 0 or len(values) < 2:
        return []
    band_count = threshold + 1
    bounds = [round(index * 64 / band_count) for index in range(band_count + 1)]
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for value in values:
        for band in range(band_count):
            width = bounds[band + 1] - bounds[band]
            key = (value >> bounds[band]) & ((1 << width) - 1)
            buckets[(band, key)].append(value)

    pairs: set[tuple[int, int]] = set()
    for bucket in buckets.values():
        if len(bucket) < 2:
            continue
        for left, right in combinations(bucket, 2):
            distance = (left ^ right).bit_count()
            if distance <= threshold:
                pairs.add((left, right))
    return sorted(pairs)


def build_groups(
    records: list[Record],
    threshold: int,
    temporal_gap_seconds: Optional[int] = None,
    visual_group_by_path: Optional[dict[str, str]] = None,
    dhash_same_source_only: bool = False,
) -> tuple[list[list[Record]], list[tuple[int, int]], UnionFind]:
    """Cluster canonical originals by SHA256, origin, trusted dHash and visual/time groups."""
    union_find = UnionFind(len(records))
    canonical = [index for index, record in enumerate(records) if record.kind == "original"]

    by_sha: dict[str, list[int]] = defaultdict(list)
    by_origin: dict[tuple[str, str], list[int]] = defaultdict(list)
    by_dhash: dict[int, list[int]] = defaultdict(list)
    for index in canonical:
        record = records[index]
        by_sha[record.sha256].append(index)
        by_origin[record.origin_key].append(index)
        by_dhash[record.dhash].append(index)

    for indices in by_sha.values():
        for index in indices[1:]:
            union_find.union(indices[0], index)
    for indices in by_origin.values():
        for index in indices[1:]:
            union_find.union(indices[0], index)
    for indices in by_dhash.values():
        if dhash_same_source_only:
            by_source: dict[str, list[int]] = defaultdict(list)
            for index in indices:
                by_source[records[index].source].append(index)
            for source_indices in by_source.values():
                for index in source_indices[1:]:
                    union_find.union(source_indices[0], index)
        else:
            for index in indices[1:]:
                union_find.union(indices[0], index)

    dhash_pairs = near_hash_pairs(by_dhash.keys(), threshold)
    canonical_by_dhash = {value: indices for value, indices in by_dhash.items()}
    for left, right in dhash_pairs:
        left_indices = canonical_by_dhash.get(left, [])
        right_indices = canonical_by_dhash.get(right, [])
        if not left_indices or not right_indices:
            continue
        if dhash_same_source_only:
            left_by_source: dict[str, list[int]] = defaultdict(list)
            right_by_source: dict[str, list[int]] = defaultdict(list)
            for index in left_indices:
                left_by_source[records[index].source].append(index)
            for index in right_indices:
                right_by_source[records[index].source].append(index)
            for source in sorted(set(left_by_source) & set(right_by_source)):
                union_find.union(left_by_source[source][0], right_by_source[source][0])
        else:
            union_find.union(left_indices[0], right_indices[0])

    canonical_records = [records[index] for index in canonical]
    if temporal_gap_seconds is not None:
        for indices in temporal_components(canonical_records, temporal_gap_seconds):
            for index in indices[1:]:
                union_find.union(canonical[indices[0]], canonical[index])
    if visual_group_by_path:
        for indices in visual_group_components(canonical_records, visual_group_by_path):
            for index in indices[1:]:
                union_find.union(canonical[indices[0]], canonical[index])

    grouped: dict[int, list[Record]] = defaultdict(list)
    for index in canonical:
        grouped[union_find.find(index)].append(records[index])
    groups = sorted(grouped.values(), key=lambda group: min(record.path.as_posix() for record in group))
    return groups, dhash_pairs, union_find


def selection_key(record: Record, split_priority: Optional[dict[str, int]] = None) -> tuple[int, int, str]:
    # Prefer richer labels within the chosen split.
    priority = split_priority or SPLIT_PRIORITY
    return priority[record.split], -len(record.rows), record.path.as_posix()


def split_pair(left: str, right: str) -> tuple[str, str]:
    return tuple(sorted((left, right), key=SPLIT_PRIORITY.__getitem__))  # type: ignore[return-value]


def exact_cross_split_summary(records: list[Record]) -> tuple[dict[str, dict[str, int]], list[dict]]:
    by_sha: dict[str, list[Record]] = defaultdict(list)
    for record in records:
        by_sha[record.sha256].append(record)
    summary: dict[str, dict[str, int]] = {}
    rows: list[dict] = []
    for sha, group in sorted(by_sha.items()):
        by_split: dict[str, list[Record]] = defaultdict(list)
        for record in group:
            by_split[record.split].append(record)
        for left, right in combinations(SPLITS, 2):
            if not by_split[left] or not by_split[right]:
                continue
            count = len(by_split[left]) * len(by_split[right])
            key = f"{left}/{right}"
            totals = summary.setdefault(key, {"pairs": 0, "groups": 0})
            totals["pairs"] += count
            totals["groups"] += 1
            rows.append({
                "split_a": left,
                "split_b": right,
                "pair_count": count,
                "sha256_a": sha,
                "sha256_b": sha,
                "dhash64_a": by_split[left][0].dhash64,
                "dhash64_b": by_split[right][0].dhash64,
                "hamming_distance": 0,
                "representative_a": str(by_split[left][0].path),
                "representative_b": str(by_split[right][0].path),
                "members_a": len(by_split[left]),
                "members_b": len(by_split[right]),
            })
    return summary, rows


def near_cross_split_summary(records: list[Record], dhash_pairs: list[tuple[int, int]]) -> tuple[dict[str, dict[str, int]], list[dict], Counter]:
    by_dhash: dict[int, list[Record]] = defaultdict(list)
    for record in records:
        by_dhash[record.dhash].append(record)
    summary: dict[str, dict[str, int]] = {}
    rows: list[dict] = []
    histogram: Counter = Counter()

    def add_row(left_hash: int, right_hash: int, distance: int, left: str, right: str, count: int,
                representative_a: Record, representative_b: Record, members_a: int, members_b: int) -> None:
        key = f"{left}/{right}"
        totals = summary.setdefault(key, {"pairs": 0, "groups": 0})
        totals["pairs"] += count
        totals["groups"] += 1
        histogram[distance] += count
        rows.append({
            "split_a": left,
            "split_b": right,
            "pair_count": count,
            "sha256_a": "",
            "sha256_b": "",
            "dhash64_a": f"{left_hash:016x}",
            "dhash64_b": f"{right_hash:016x}",
            "hamming_distance": distance,
            "representative_a": str(representative_a.path),
            "representative_b": str(representative_b.path),
            "members_a": members_a,
            "members_b": members_b,
        })

    # Distance 0 with different SHA256 is still a perceptual duplicate.
    for dhash, group in sorted(by_dhash.items()):
        if len({record.sha256 for record in group}) < 2:
            continue
        by_split: dict[str, list[Record]] = defaultdict(list)
        for record in group:
            by_split[record.split].append(record)
        for left, right in combinations(SPLITS, 2):
            if not by_split[left] or not by_split[right]:
                continue
            exact_pairs = 0
            representative_a = representative_b = None
            left_by_sha: dict[str, list[Record]] = defaultdict(list)
            right_by_sha: dict[str, list[Record]] = defaultdict(list)
            for record in by_split[left]:
                left_by_sha[record.sha256].append(record)
            for record in by_split[right]:
                right_by_sha[record.sha256].append(record)
            for sha in set(left_by_sha) & set(right_by_sha):
                exact_pairs += len(left_by_sha[sha]) * len(right_by_sha[sha])
            for sha_a, records_a in left_by_sha.items():
                for sha_b, records_b in right_by_sha.items():
                    if sha_a != sha_b:
                        representative_a, representative_b = records_a[0], records_b[0]
                        break
                if representative_a is not None:
                    break
            count = len(by_split[left]) * len(by_split[right]) - exact_pairs
            if count and representative_a is not None and representative_b is not None:
                add_row(dhash, dhash, 0, left, right, count, representative_a, representative_b,
                        len(by_split[left]), len(by_split[right]))

    # Distinct dHash values at distance 1..threshold.
    for left_hash, right_hash in dhash_pairs:
        left_group = by_dhash.get(left_hash, [])
        right_group = by_dhash.get(right_hash, [])
        if not left_group or not right_group:
            continue
        left_by_split: dict[str, list[Record]] = defaultdict(list)
        right_by_split: dict[str, list[Record]] = defaultdict(list)
        for record in left_group:
            left_by_split[record.split].append(record)
        for record in right_group:
            right_by_split[record.split].append(record)
        distance = (left_hash ^ right_hash).bit_count()
        for left, right in combinations(SPLITS, 2):
            forward = len(left_by_split[left]) * len(right_by_split[right])
            reverse = len(left_by_split[right]) * len(right_by_split[left])
            count = forward + reverse
            if not count:
                continue
            if forward:
                representative_a, representative_b = left_by_split[left][0], right_by_split[right][0]
            else:
                representative_a, representative_b = left_by_split[right][0], right_by_split[left][0]
            add_row(left_hash, right_hash, distance, left, right, count, representative_a, representative_b,
                    len(left_by_split[left]) + len(left_by_split[right]),
                    len(right_by_split[left]) + len(right_by_split[right]))
    return summary, rows, histogram


def support_counts(records: list[Record], class_count: int) -> dict:
    instances = {split: Counter() for split in SPLITS}
    images = {split: Counter() for split in SPLITS}
    for record in records:
        for row in record.rows:
            instances[record.split][row[0]] += 1
        for class_id in {row[0] for row in record.rows}:
            images[record.split][class_id] += 1
    return {
        "instances": {split: [instances[split][index] for index in range(class_count)] for split in SPLITS},
        "images": {split: [images[split][index] for index in range(class_count)] for split in SPLITS},
    }


def relation_to_representative(record: Record, representative: Record, threshold: int) -> tuple[str, int]:
    distance = (record.dhash ^ representative.dhash).bit_count()
    if record.sha256 == representative.sha256:
        return "exact_sha256", distance
    if record.origin_key == representative.origin_key:
        return "same_source_original", distance
    if distance <= threshold:
        return "near_dhash", distance
    return "transitive_duplicate_group", distance


def write_csv(path: Path, fieldnames: list[str], rows: Iterable[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def json_write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def link_or_copy(source: Path, destination: Path) -> str:
    try:
        os.link(source, destination)
        return "hardlink"
    except OSError:
        shutil.copy2(source, destination)
        return "copy"


def verify_source_unchanged(before: dict[str, tuple[int, int]]) -> list[str]:
    changed = []
    for path, expected in before.items():
        current = Path(path)
        if not current.is_file():
            changed.append(f"missing: {path}")
            continue
        stat = current.stat()
        if (stat.st_size, stat.st_mtime_ns) != expected:
            changed.append(f"changed: {path}")
    return changed


def self_test() -> None:
    assert infer_origin("base_cald_beaker_1") == ("cald", "beaker_1")
    assert infer_origin("base_ctg_42_t01f.jpg") == ("ctg2", "42_t01f.jpg")
    assert infer_origin("web_web_goggles_abc") == ("web_lab", "web_goggles_abc")
    assert classify_stem("borrow_vacuum_pump_web_web_vacuum_pump_abc")[0] == "borrowed_val_test"
    assert classify_stem("bal_goggles_001_web_web_goggles_abc")[0] == "oversampled"

    increasing = Image.new("L", (9, 8))
    increasing.putdata([y * 9 + x for y in range(8) for x in range(9)])
    decreasing = Image.new("L", (9, 8))
    decreasing.putdata([255 - (y * 9 + x) for y in range(8) for x in range(9)])
    assert dhash_image(increasing) == 0
    assert dhash_image(decreasing) == (1 << 64) - 1
    assert (0, 1) in near_hash_pairs([0, 1], 1)
    assert near_hash_pairs([0, 1], 0) == []

    rows = validate_label_text("0 0.5 0.5 0.2 0.3\n1 0.1 0.1 0.1 0.1\n", 2, "self-test")
    assert len(rows) == 2
    try:
        validate_label_text("2 0.5 0.5 0.2 0.3\n", 2, "self-test")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid class id accepted")

    union_find = UnionFind(3)
    union_find.union(0, 1)
    union_find.union(1, 2)
    assert union_find.find(0) == union_find.find(2)

    def temporal_record(stamp: str, split: str) -> Record:
        return Record(
            path=Path(f"{stamp}.jpg"), label=Path(f"{stamp}.txt"), split=split,
            sha256=stamp, dhash=0, label_sha256=stamp, rows=((0, 0.5, 0.5, 0.2, 0.2),),
            source="chemeq25_v3", original=f"IMG_{stamp}_jpg.rf.test", kind="original",
            size=1, mtime_ns=1,
        )

    temporal = [temporal_record("20250105_154447", "val"), temporal_record("20250105_154448", "train")]
    assert len(temporal_components(temporal, 3)) == 1
    assert temporal_components(temporal, 0) == []
    print("self-test: passed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    parser.add_argument("--manifest", type=Path, default=None, help="optional existing image_manifest.csv to re-split")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS)
    parser.add_argument("--dhash-threshold", type=int, default=0, help="64-bit dHash Hamming threshold; 0 keeps only exact hash matches and is conservative")
    parser.add_argument("--temporal-gap-seconds", type=int, default=None, help="also group same-source filename timestamps into bursts no longer than this gap")
    parser.add_argument("--temporal-groups", type=Path, default=None, help="optional CSV with source_image,visual_group_id from visual review")
    parser.add_argument("--dhash-same-source-only", action="store_true", help="only trust dHash near-duplicates within the same inferred source")
    parser.add_argument("--split-priority", choices=("train-first", "eval-first"), default="train-first", help="which split keeps a cross-split duplicate group")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return
    if not 0 <= args.dhash_threshold <= 16:
        parser.error("--dhash-threshold must be between 0 and 16")
    if args.temporal_gap_seconds is not None and not 0 <= args.temporal_gap_seconds <= 60:
        parser.error("--temporal-gap-seconds must be between 0 and 60")

    source = (args.manifest.resolve().parent if args.manifest else args.src.resolve())
    output = args.out.resolve()
    reports = args.reports.resolve()
    if output == source or source in output.parents:
        parser.error("output must not be the source dataset or inside it")
    if output.exists():
        parser.error(f"output already exists: {output}")
    staging = output.with_name(output.name + ".staging")
    if staging.exists():
        parser.error(f"staging path already exists: {staging}")

    if args.manifest:
        source_manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
        names = source_manifest["class_names"]
        print(f"[1/6] revalidating manifest: {args.manifest.resolve()}", flush=True)
        records, source_stats = load_records_from_manifest(args.manifest, names)
        ignored: Counter = Counter()
        orphan_labels = []
    else:
        config = yaml.safe_load((source / "data.yaml").read_text(encoding="utf-8"))
        names = config["names"]
        print(f"[1/6] scanning source: {source}", flush=True)
        records, ignored, orphan_labels, source_stats = scan_dataset(source, names)
    if not isinstance(names, list) or len(names) != 90 or len(set(names)) != 90:
        raise ValueError("source data.yaml must contain 90 unique class names")
    canonical = [record for record in records if record.kind == "original"]
    synthetic = [record for record in records if record.kind != "original"]
    print(f"  images={len(records)} canonical={len(canonical)} synthetic={len(synthetic)} ignored={dict(ignored)}", flush=True)

    temporal_gap = args.temporal_gap_seconds
    visual_group_by_path = {}
    if args.temporal_groups:
        visual_group_by_path = {str(Path(path).resolve()): group_id for path, group_id in load_visual_groups(args.temporal_groups).items()}
    split_priority = SPLIT_PRIORITY if args.split_priority == "train-first" else {"test": 0, "val": 1, "train": 2}
    priority_order = [name for name, _ in sorted(split_priority.items(), key=lambda item: item[1])]
    print(f"[2/6] clustering with dHash Hamming <= {args.dhash_threshold}, same_source_only={args.dhash_same_source_only}, temporal gap={temporal_gap}, visual_groups={len(visual_group_by_path)}, priority={priority_order}", flush=True)
    groups, dhash_pairs, _ = build_groups(records, args.dhash_threshold, temporal_gap, visual_group_by_path, args.dhash_same_source_only)
    temporal_groups = visual_group_components(canonical, visual_group_by_path) if visual_group_by_path else (temporal_components(canonical, temporal_gap) if temporal_gap is not None else [])
    temporal_id_by_path: dict[str, str] = {}
    for temporal_id, indices in enumerate(temporal_groups, 1):
        group_id = f"TV{temporal_id:06d}"
        for index in indices:
            temporal_id_by_path[str(canonical[index].path.resolve())] = group_id
    group_id_by_path: dict[str, str] = {}
    selected: list[Record] = []
    removed: list[dict] = []
    group_sizes = Counter()
    largest_groups = []

    for group_index, group in enumerate(groups, 1):
        group_id = f"G{group_index:06d}"
        group_sizes[len(group)] += 1
        target_split = min({record.split for record in group}, key=split_priority.__getitem__)
        target_records = sorted((record for record in group if record.split == target_split), key=lambda record: selection_key(record, split_priority))
        kept_by_sha: dict[str, Record] = {}
        for record in target_records:
            kept_by_sha.setdefault(record.sha256, record)
        kept = list(kept_by_sha.values())
        kept_paths = {record.path.resolve() for record in kept}
        selected.extend(kept)
        for record in group:
            group_id_by_path[str(record.path.resolve())] = group_id
        largest_groups.append({
            "group_id": group_id,
            "size": len(group),
            "kept_split": target_split,
            "kept_count": len(kept),
            "removed_count": len(group) - len(kept),
            "members": [{
                "split": record.split,
                "image": str(record.path),
                "sha256": record.sha256,
                "dhash64": record.dhash64,
                "label_sha256": record.label_sha256,
            } for record in sorted(group, key=lambda item: item.path.as_posix())],
        })
        for record in group:
            if record.path.resolve() in kept_paths:
                continue
            if record.sha256 in kept_by_sha:
                reference = kept_by_sha[record.sha256]
                relation = "exact_sha256"
            else:
                same_origin = [candidate for candidate in kept if candidate.origin_key == record.origin_key]
                reference = min(same_origin or kept, key=lambda candidate: (
                    (candidate.dhash ^ record.dhash).bit_count(),
                    candidate.path.as_posix(),
                ))
                relation, _distance = relation_to_representative(record, reference, args.dhash_threshold)
                record_temporal = temporal_id_by_path.get(str(record.path.resolve()))
                reference_temporal = temporal_id_by_path.get(str(reference.path.resolve()))
                if record_temporal is not None and record_temporal == reference_temporal:
                    relation = "temporal_adjacent"
            distance = (record.dhash ^ reference.dhash).bit_count()
            removed.append({
                "source_split": record.split,
                "source_image": str(record.path),
                "source_label": str(record.label),
                "sha256": record.sha256,
                "label_sha256": record.label_sha256,
                "dhash64": record.dhash64,
                "inferred_source": record.source,
                "original": record.original,
                "kind": record.kind,
                "reason": relation,
                "group_id": group_id,
                "kept_split": target_split,
                "kept_image": str(reference.path),
                "kept_sha256": reference.sha256,
                "kept_dhash64": reference.dhash64,
                "relation_hamming": distance,
                "notes": "group assigned to one split; all SHA-unique images in that split are retained",
            })

    selected_by_sha = {record.sha256: record for record in selected}
    if len(selected_by_sha) != len(selected):
        raise AssertionError("exact SHA256 duplicates remain after group assignment")
    for record in synthetic:
        equivalent = selected_by_sha.get(record.sha256)
        if record.kind == "borrowed_val_test":
            reason = "borrowed_val_test_copy"
            notes = "removed from train; val/test originals were never moved or copied into train"
        else:
            reason = "oversampling_copy"
            notes = "exact/repeated training copy removed; no augmentation or re-balancing performed"
        removed.append({
            "source_split": record.split,
            "source_image": str(record.path),
            "source_label": str(record.label),
            "sha256": record.sha256,
            "label_sha256": record.label_sha256,
            "dhash64": record.dhash64,
            "inferred_source": record.source,
            "original": record.original,
            "kind": record.kind,
            "reason": reason,
            "group_id": group_id_by_path.get(str(record.path.resolve()), ""),
            "kept_split": equivalent.split if equivalent else "",
            "kept_image": str(equivalent.path) if equivalent else "",
            "kept_sha256": equivalent.sha256 if equivalent else "",
            "kept_dhash64": equivalent.dhash64 if equivalent else "",
            "relation_hamming": (record.dhash ^ equivalent.dhash).bit_count() if equivalent else "",
            "notes": notes,
        })

    selected.sort(key=lambda record: (split_priority[record.split], record.path.as_posix()))
    removed.sort(key=lambda row: (split_priority[row["source_split"]], row["source_image"]))
    before_support = support_counts(records, len(names))
    after_support = support_counts(selected, len(names))
    zero_train = [names[index] for index in range(len(names)) if after_support["instances"]["train"][index] == 0]

    print("[3/6] auditing source and clean split", flush=True)
    source_exact_all, source_exact_all_rows = exact_cross_split_summary(records)
    source_exact_canonical, source_exact_canonical_rows = exact_cross_split_summary(canonical)
    source_near_all, source_near_all_rows, source_near_all_histogram = near_cross_split_summary(records, dhash_pairs)
    source_near_canonical, source_near_canonical_rows, source_near_canonical_histogram = near_cross_split_summary(canonical, dhash_pairs)
    source_trusted_dhash_pairs = trusted_dhash_pairs(canonical, dhash_pairs, args.dhash_same_source_only)
    source_near_trusted, source_near_trusted_rows, source_near_trusted_histogram = near_cross_split_summary(canonical, source_trusted_dhash_pairs)
    source_temporal_cross_groups = sum(len({canonical[index].split for index in indices}) > 1 for indices in temporal_groups)
    source_temporal_cross_members = sum(len(indices) for indices in temporal_groups if len({canonical[index].split for index in indices}) > 1)

    exact_label_conflicts = []
    by_sha: dict[str, list[Record]] = defaultdict(list)
    for record in records:
        by_sha[record.sha256].append(record)
    for sha, group in sorted(by_sha.items()):
        label_hashes = {record.label_sha256 for record in group}
        if len(label_hashes) > 1:
            exact_label_conflicts.append({
                "sha256": sha,
                "label_hashes": sorted(label_hashes),
                "members": [{"split": record.split, "image": str(record.path), "label_sha256": record.label_sha256} for record in group],
            })

    reports.mkdir(parents=True, exist_ok=True)
    pair_rows = []
    for scope, rows in (("source_all", source_exact_all_rows), ("source_canonical", source_exact_canonical_rows)):
        for row in rows:
            pair_rows.append({"scope": scope, "match_type": "sha256", **row})
    for scope, rows in (("source_all", source_near_all_rows), ("source_canonical", source_near_canonical_rows)):
        for row in rows:
            pair_rows.append({"scope": scope, "match_type": "dhash", **row})
    pair_fields = ["scope", "match_type", "split_a", "split_b", "pair_count", "sha256_a", "sha256_b",
                   "dhash64_a", "dhash64_b", "hamming_distance", "representative_a", "representative_b",
                   "members_a", "members_b"]
    write_csv(reports / "duplicate_pairs.csv", pair_fields, pair_rows)
    write_csv(reports / "migrations.csv", ["source_image", "from_split", "to_split", "reason", "group_id"], [])
    removed_fields = ["source_split", "source_image", "source_label", "sha256", "label_sha256", "dhash64",
                      "inferred_source", "original", "kind", "reason", "group_id", "kept_split", "kept_image",
                      "kept_sha256", "kept_dhash64", "relation_hamming", "notes"]
    write_csv(reports / "removed_images.csv", removed_fields, removed)

    class_rows = []
    for class_id, name in enumerate(names):
        class_rows.append({
            "class_id": class_id,
            "class_name": name,
            "before_train_instances": before_support["instances"]["train"][class_id],
            "before_val_instances": before_support["instances"]["val"][class_id],
            "before_test_instances": before_support["instances"]["test"][class_id],
            "before_train_images": before_support["images"]["train"][class_id],
            "before_val_images": before_support["images"]["val"][class_id],
            "before_test_images": before_support["images"]["test"][class_id],
            "clean_train_instances": after_support["instances"]["train"][class_id],
            "clean_val_instances": after_support["instances"]["val"][class_id],
            "clean_test_instances": after_support["instances"]["test"][class_id],
            "clean_train_images": after_support["images"]["train"][class_id],
            "clean_val_images": after_support["images"]["val"][class_id],
            "clean_test_images": after_support["images"]["test"][class_id],
        })
    class_fields = ["class_id", "class_name", "before_train_instances", "before_val_instances", "before_test_instances",
                    "before_train_images", "before_val_images", "before_test_images", "clean_train_instances",
                    "clean_val_instances", "clean_test_instances", "clean_train_images", "clean_val_images", "clean_test_images"]
    write_csv(reports / "class_support.csv", class_fields, class_rows)

    print("[4/6] writing staged dataset", flush=True)
    staging.mkdir(parents=True)
    try:
        for split in SPLITS:
            (staging / "images" / split).mkdir(parents=True)
            (staging / "labels" / split).mkdir(parents=True)

        storage_counts: Counter = Counter()
        manifest_rows = []
        for record in selected:
            image_destination = staging / "images" / record.split / record.path.name
            label_destination = staging / "labels" / record.split / record.label.name
            storage = link_or_copy(record.path, image_destination)
            shutil.copy2(record.label, label_destination)
            storage_counts[storage] += 1
            manifest_rows.append({
                "split": record.split,
                "image": f"images/{record.split}/{record.path.name}",
                "label": f"labels/{record.split}/{record.label.name}",
                "source_image": str(record.path),
                "source_label": str(record.label),
                "sha256": record.sha256,
                "label_sha256": record.label_sha256,
                "dhash64": record.dhash64,
                "group_id": group_id_by_path[str(record.path.resolve())],
                "source": record.source,
                "original": record.original,
                "bytes": record.size,
                "storage": storage,
            })

        image_manifest = staging / "image_manifest.csv"
        manifest_fields = ["split", "image", "label", "source_image", "source_label", "sha256", "label_sha256",
                           "dhash64", "group_id", "source", "original", "bytes", "storage"]
        write_csv(image_manifest, manifest_fields, manifest_rows)

        output_config = {"path": str(output), "train": "images/train", "val": "images/val", "test": "images/test", "names": names}
        (staging / "data.yaml").write_text(yaml.safe_dump(output_config, allow_unicode=True, sort_keys=False), encoding="utf-8")

        print("[5/6] verifying staged output (rehash + redecode + leak checks)", flush=True)
        actual, actual_ignored, actual_orphans, _ = scan_dataset(staging, names)
        actual_by_path = {str(record.path.resolve()): record for record in actual}
        if len(actual) != len(selected):
            raise AssertionError(f"output image count mismatch: {len(actual)} != {len(selected)}")
        for expected in selected:
            key = str((staging / "images" / expected.split / expected.path.name).resolve())
            found = actual_by_path.get(key)
            if found is None:
                raise AssertionError(f"missing output image: {key}")
            if (found.sha256, found.label_sha256, found.dhash) != (expected.sha256, expected.label_sha256, expected.dhash):
                raise AssertionError(f"hash mismatch after linking/copying: {key}")
            if found.kind != "original":
                raise AssertionError(f"synthetic image leaked into output: {key}")
        if actual_orphans:
            raise AssertionError(f"orphan output labels: {actual_orphans[:3]}")
        clean_visual_group_by_path = {}
        if visual_group_by_path:
            for expected in selected:
                source_group = visual_group_by_path.get(str(expected.path.resolve()))
                if source_group:
                    destination = str((staging / "images" / expected.split / expected.path.name).resolve())
                    clean_visual_group_by_path[destination] = source_group
        clean_groups, clean_dhash_pairs, _ = build_groups(actual, args.dhash_threshold, temporal_gap, clean_visual_group_by_path, args.dhash_same_source_only)
        cross_split_groups = sum(len({record.split for record in group}) > 1 for group in clean_groups)
        if cross_split_groups:
            raise AssertionError(f"duplicate groups still span splits: {cross_split_groups}")
        exact_duplicate_sha256 = len(actual) - len({record.sha256 for record in actual})
        if exact_duplicate_sha256:
            raise AssertionError(f"exact SHA256 duplicates remain in output: {exact_duplicate_sha256}")
        clean_exact, clean_exact_rows = exact_cross_split_summary(actual)
        clean_near_global, clean_near_global_rows, clean_near_global_histogram = near_cross_split_summary(actual, clean_dhash_pairs)
        clean_trusted_dhash_pairs = trusted_dhash_pairs(actual, clean_dhash_pairs, args.dhash_same_source_only)
        clean_near, clean_near_rows, clean_near_histogram = near_cross_split_summary(actual, clean_trusted_dhash_pairs)
        untrusted_cross_source_dhash_pairs = sum(value["pairs"] for value in clean_near_global.values()) - sum(value["pairs"] for value in clean_near.values())
        clean_temporal_groups = visual_group_components(actual, clean_visual_group_by_path) if clean_visual_group_by_path else (temporal_components(actual, temporal_gap) if temporal_gap is not None else [])
        clean_temporal_cross_groups = sum(len({actual[index].split for index in indices}) > 1 for indices in clean_temporal_groups)
        if clean_temporal_cross_groups:
            raise AssertionError(f"temporal groups still span splits: {clean_temporal_cross_groups}")
        if clean_exact or clean_near or clean_exact_rows or clean_near_rows:
            raise AssertionError(f"cross-split leakage remains: exact={clean_exact}, near={clean_near}")
        if any(record.path.stem.startswith(("bal_", "borrow_")) for record in actual):
            raise AssertionError("synthetic filename prefix remains in output")
        source_changes = verify_source_unchanged(source_stats)
        if source_changes:
            raise AssertionError(f"source dataset changed: {source_changes[:3]}")

        clean_counts = {split: sum(record.split == split for record in actual) for split in SPLITS}
        before_counts = {split: sum(record.split == split for record in records) for split in SPLITS}
        removed_reasons = Counter(row["reason"] for row in removed)
        clean_check = {
            "exact_cross_split_pairs": sum(value["pairs"] for value in clean_exact.values()),
            "near_cross_split_pairs": sum(value["pairs"] for value in clean_near.values()),
            "untrusted_cross_source_dhash_pairs": untrusted_cross_source_dhash_pairs,
            "temporal_cross_split_groups": clean_temporal_cross_groups,
            "duplicate_groups": cross_split_groups,
            "exact_duplicate_sha256": exact_duplicate_sha256,
            "within_split_near_groups": sum(len(group) > 1 for group in clean_groups),
            "synthetic_images": sum(record.kind != "original" for record in actual),
            "orphan_labels": len(actual_orphans),
            "ignored_non_image_files": dict(actual_ignored),
            "source_stat_changes": source_changes,
            "class_order_preserved": yaml.safe_load((staging / "data.yaml").read_text(encoding="utf-8"))["names"] == names,
            "label_validation": "passed",
            "hash_revalidation": "passed",
        }
        checks_passed = (
            clean_check["exact_cross_split_pairs"] == 0
            and clean_check["near_cross_split_pairs"] == 0
            and clean_check["temporal_cross_split_groups"] == 0
            and clean_check["duplicate_groups"] == 0
            and clean_check["exact_duplicate_sha256"] == 0
            and clean_check["synthetic_images"] == 0
            and clean_check["orphan_labels"] == 0
            and clean_check["source_stat_changes"] == []
            and clean_check["class_order_preserved"]
        )
        if not checks_passed:
            raise AssertionError(f"integrity checks failed: {clean_check}")

        zero_train_detail = {}
        for name in zero_train:
            class_id = names.index(name)
            zero_train_detail[name] = {
                "clean_val_instances": after_support["instances"]["val"][class_id],
                "clean_test_instances": after_support["instances"]["test"][class_id],
                "clean_val_images": after_support["images"]["val"][class_id],
                "clean_test_images": after_support["images"]["test"][class_id],
                "policy": "kept out of train; no val/test image was borrowed or migrated",
            }

        source_metadata = {}
        for filename in ("data.yaml", "balance_report.json", "manifest.json"):
            path = source / filename
            if path.is_file():
                source_metadata[filename] = {"path": str(path), "sha256": sha256_file(path)}
        source_original_cross_split = 0
        origin_splits: dict[tuple[str, str], set[str]] = defaultdict(set)
        for record in canonical:
            origin_splits[record.origin_key].add(record.split)
        source_original_cross_split = sum(len(splits) > 1 for splits in origin_splits.values())

        leakage_report = {
            "algorithm": {
                "exact": "SHA256 over original file bytes",
                "near": "64-bit dHash: EXIF transpose, RGB -> grayscale, resize 9x8, compare adjacent pixels",
                "dhash_hamming_threshold": args.dhash_threshold,
                "dhash_same_source_only": args.dhash_same_source_only,
                "candidate_bands": args.dhash_threshold + 1,
                "grouping": "union-find over SHA256, inferred source+original id, trusted dHash Hamming <= threshold, and optional visual/time groups",
                "temporal_gap_seconds": temporal_gap,
                "visual_groups_path": str(args.temporal_groups.resolve()) if args.temporal_groups else None,
                "visual_groups_sha256": sha256_file(args.temporal_groups.resolve()) if args.temporal_groups else None,
                "exact_policy": "one image per SHA256 globally",
                "near_group_policy": "assign each group to one split; retain all SHA-unique images within that split",
                "split_priority": priority_order,
                "synthetic_policy": "drop all bal_* oversamples and borrow_* val/test copies before grouping",
                "label_boundary_tolerance": 0.002,
            },
            "source": {
                "dataset": str(source),
                "image_count": len(records),
                "canonical_original_count": len(canonical),
                "synthetic_count": len(synthetic),
                "synthetic_by_kind": dict(Counter(record.kind for record in synthetic)),
                "ignored_non_image_files": dict(ignored),
                "orphan_labels": orphan_labels,
                "metadata_hashes": source_metadata,
                "exact_cross_split_all_images": source_exact_all,
                "exact_cross_split_canonical_originals": source_exact_canonical,
                "near_cross_split_all_images": source_near_all,
                "near_cross_split_canonical_originals": source_near_canonical,
                "trusted_near_cross_split_canonical_originals": source_near_trusted,
                "near_distance_histogram_all_images": dict(sorted(source_near_all_histogram.items())),
                "near_distance_histogram_canonical_originals": dict(sorted(source_near_canonical_histogram.items())),
                "same_source_original_cross_split_groups": source_original_cross_split,
                "temporal_cross_split_groups": source_temporal_cross_groups,
                "temporal_cross_split_members": source_temporal_cross_members,
                "exact_label_conflict_groups": len(exact_label_conflicts),
            },
            "clean": {
                "dataset": str(output),
                "image_count": len(actual),
                "counts": clean_counts,
                "exact_cross_split_pairs": clean_check["exact_cross_split_pairs"],
                "near_cross_split_pairs": clean_check["near_cross_split_pairs"],
                "untrusted_cross_source_dhash_pairs": clean_check["untrusted_cross_source_dhash_pairs"],
                "temporal_cross_split_groups": clean_check["temporal_cross_split_groups"],
                "duplicate_groups": clean_check["duplicate_groups"],
                "exact_duplicate_sha256": clean_check["exact_duplicate_sha256"],
                "within_split_near_groups": clean_check["within_split_near_groups"],
                "synthetic_images": clean_check["synthetic_images"],
                "checks": clean_check,
            },
            "group_size_distribution": dict(sorted(group_sizes.items())),
            "largest_groups": sorted(largest_groups, key=lambda group: (-group["size"], group["group_id"]))[:20],
            "exact_label_conflicts": exact_label_conflicts,
            "zero_train_classes": zero_train_detail,
            "checks_passed": checks_passed,
        }
        json_write(reports / "leakage_report.json", leakage_report)

        risks = [
            "dHash only catches perceptual near-duplicates within the configured Hamming threshold; heavy crops, edits, or different views of one scene can evade it.",
            "Source/original grouping is inferred from unified filenames because per-image provenance metadata is absent; renamed files rely on SHA256/dHash instead.",
            "Temporal/visual grouping uses filename timestamps plus CLIP similarity; it can still over-merge or split difficult scenes and should be visually audited.",
            "When dhash_same_source_only is enabled, cross-source dHash collisions are reported as untrusted and are not treated as leakage by themselves.",
            "Exact-duplicate groups with conflicting labels keep one representative annotation set; complementary boxes in discarded labels are not merged.",
            "Output images are hardlinks to the read-only source when possible; do not edit output images in place. Labels are independent copies.",
            f"{len(zero_train)} class(es) have zero clean train support and cannot be learned until real train-source data is added.",
            "No model training or metric evaluation was performed; this report establishes dataset integrity only.",
        ]
        summary = {
            "status": "passed" if checks_passed else "failed",
            "can_retrain": checks_passed,
            "all_classes_have_train_support": not zero_train,
            "zero_train_classes": zero_train,
            "source": str(source),
            "output": str(output),
            "counts": {"before": before_counts, "clean": clean_counts, "removed": len(removed)},
            "instance_counts": {
                "before": {split: sum(before_support["instances"][split]) for split in SPLITS},
                "clean": {split: sum(after_support["instances"][split]) for split in SPLITS},
            },
            "removed_reasons": dict(sorted(removed_reasons.items())),
            "source_exact_cross_split_canonical": source_exact_canonical,
            "source_near_cross_split_canonical": source_near_canonical,
            "source_trusted_near_cross_split_canonical": source_near_trusted,
            "source_temporal_cross_split_groups": source_temporal_cross_groups,
            "source_temporal_cross_split_members": source_temporal_cross_members,
            "clean_leakage": {
                "exact_cross_split_pairs": clean_check["exact_cross_split_pairs"],
                "near_cross_split_pairs": clean_check["near_cross_split_pairs"],
                "untrusted_cross_source_dhash_pairs": clean_check["untrusted_cross_source_dhash_pairs"],
                "temporal_cross_split_groups": clean_check["temporal_cross_split_groups"],
                "duplicate_groups": clean_check["duplicate_groups"],
                "exact_duplicate_sha256": clean_check["exact_duplicate_sha256"],
                "within_split_near_groups": clean_check["within_split_near_groups"],
                "synthetic_images": clean_check["synthetic_images"],
            },
            "source_unchanged_size_mtime": not source_changes,
            "storage": dict(storage_counts),
            "risks": risks,
        }
        json_write(reports / "summary.json", summary)

        dhash_label = "64-bit 完全匹配（Hamming=0）" if args.dhash_threshold == 0 else f"Hamming ≤ {args.dhash_threshold}"
        report_lines = [
            "# YOLO 数据完整性报告",
            "",
            f"- 源数据：`{source}`",
            f"- 输出数据：`{output}`",
            f"- 生成时间：{datetime.now(timezone.utc).isoformat()}",
            f"- 结论：**{'通过，可重训' if checks_passed else '失败'}**；零训练类 {len(zero_train)} 个：{', '.join(zero_train) if zero_train else '无'}。",
            "",
            "## 前后对比",
            "",
            "| split | balanced 图片 | clean 图片 | 删除 |",
            "| --- | ---: | ---: | ---: |",
        ]
        for split in SPLITS:
            report_lines.append(f"| {split} | {before_counts[split]} | {clean_counts[split]} | {before_counts[split] - clean_counts[split]} |")
        report_lines.extend([
            f"| 合计 | {len(records)} | {len(actual)} | {len(removed)} |",
            "",
            "## 泄漏检查",
            "",
            "| 检查 | source（规范原图） | clean |",
            "| --- | ---: | ---: |",
        ])
        for key in ("train/val", "train/test", "val/test"):
            before_exact = source_exact_canonical.get(key, {}).get("pairs", 0)
            before_near = source_near_canonical.get(key, {}).get("pairs", 0)
            report_lines.append(f"| {key} SHA256 完全同字节 | {before_exact} | 0 |")
            report_lines.append(f"| {key} dHash 近重复（{dhash_label}） | {before_near} | 0 |")
        report_lines.extend([
            "",
            f"- 规范原图数：{len(canonical)}；过采样副本 {sum(record.kind == 'oversampled' for record in synthetic)}；借图训练副本 {sum(record.kind == 'borrowed_val_test' for record in synthetic)}。",
            f"- 同一来源/同一原图跨 split 组：{source_original_cross_split} → 0。",
            f"- 同来源视觉/时间相邻跨 split 组：{source_temporal_cross_groups} → 0（{'CLIP visual groups' if visual_group_by_path else f'gap={temporal_gap}s'}）。",
            f"- 跨来源不可信 dHash≤{args.dhash_threshold} 碰撞：{untrusted_cross_source_dhash_pairs} 对；不计作可信泄漏。",
            f"- 完全同字节但标签不同的组：{len(exact_label_conflicts)}；保留代表图标签，未合并互补框。",
            f"- 被忽略的非图片文件：{dict(ignored)}（不复制到 clean）。",
            "- 迁移图片：0；未把任何 val/test 图片移入 train。",
            "",
            "## 删除原因",
            "",
        ])
        for reason, count in sorted(removed_reasons.items()):
            report_lines.append(f"- `{reason}`: {count}")
        report_lines.extend(["", "## 零训练类", ""])
        if zero_train_detail:
            for name, detail in zero_train_detail.items():
                report_lines.append(
                    f"- `{name}`：clean train=0，val instances={detail['clean_val_instances']}，test instances={detail['clean_test_instances']}；仅保留在 val/test。"
                )
        else:
            report_lines.append("- 无。")
        report_lines.extend([
            "",
            "## 算法与边界",
            "",
            f"- SHA256 精确去重；64-bit dHash（9×8 灰度）{dhash_label}近重复聚类；dHash 同来源可信={args.dhash_same_source_only}；时间/视觉组={'CLIP visual groups' if visual_group_by_path else f'gap={temporal_gap}s'}。",
            f"- 组内优先级：{' > '.join(priority_order)}；目标 split 内保留所有 SHA256 不重复的图片，只删跨 split 成员。",
            "- 所有 `bal_*` 过采样副本与 `borrow_*` 借图副本在分组前删除；不做再平衡、不造增强图。",
            "- 输出前重新读取所有输出图片与标签，复核 SHA256、dHash、类别顺序、组不跨 split 及源文件 size/mtime 未变。",
            "",
            "## 剩余风险",
            "",
        ])
        report_lines.extend(f"- {risk}" for risk in risks)
        (reports / "integrity_report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

        manifest = {
            "schema_version": "1.0",
            "dataset": output.name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source": {
                "dataset": str(source),
                "data_yaml_sha256": source_metadata.get("data.yaml", {}).get("sha256"),
                "balance_report_sha256": source_metadata.get("balance_report.json", {}).get("sha256"),
                "source_manifest_sha256": source_metadata.get("manifest.json", {}).get("sha256"),
                "image_count": len(records),
                "canonical_original_count": len(canonical),
                "ignored_non_image_files": dict(ignored),
                "source_size_mtime_unchanged": not source_changes,
            },
            "algorithm": leakage_report["algorithm"],
            "class_count": len(names),
            "class_names": names,
            "class_names_sha256": hashlib.sha256(json.dumps(names, ensure_ascii=False).encode("utf-8")).hexdigest(),
            "counts": clean_counts,
            "total_images": len(actual),
            "class_support": {
                name: {
                    "train_instances": after_support["instances"]["train"][class_id],
                    "val_instances": after_support["instances"]["val"][class_id],
                    "test_instances": after_support["instances"]["test"][class_id],
                    "train_images": after_support["images"]["train"][class_id],
                    "val_images": after_support["images"]["val"][class_id],
                    "test_images": after_support["images"]["test"][class_id],
                } for class_id, name in enumerate(names)
            },
            "zero_train_classes": zero_train,
            "leakage_check": clean_check,
            "checks_passed": checks_passed,
            "storage": dict(storage_counts),
            "data_yaml_sha256": sha256_file(staging / "data.yaml"),
            "image_manifest": {
                "path": "image_manifest.csv",
                "sha256": sha256_file(image_manifest),
                "rows": len(manifest_rows),
            },
            "builder": {
                "path": str(Path(__file__).resolve()),
                "sha256": sha256_file(Path(__file__).resolve()),
            },
            "reports": {
                "summary": str(reports / "summary.json"),
                "leakage_report": str(reports / "leakage_report.json"),
                "class_support": str(reports / "class_support.csv"),
                "removed_images": str(reports / "removed_images.csv"),
                "migrations": str(reports / "migrations.csv"),
                "duplicate_pairs": str(reports / "duplicate_pairs.csv"),
                "human_report": str(reports / "integrity_report.md"),
            },
            "risks": risks,
        }
        json_write(staging / "manifest.json", manifest)

        os.replace(staging, output)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging)
        raise

    print("[6/6] complete", flush=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()

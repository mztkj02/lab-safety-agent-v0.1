"""Leakage guard + manifest helpers for the auto-prelabel dataset entry.

Design constraints (see reports/data_integrity and the 2026-12-18 audit):
- Never train on anything that is in the frozen dev/test sets.
- Never put the same (or near-duplicate) image into both train and val.
- The output of ``prelabel_dataset.py`` is an unverified *candidate* set,
  not human ground truth.

The module is dependency-light (Pillow only) so the guards can be tested
without loading any detector.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

from PIL import Image, ImageOps

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
ARTIFACT_KIND = "auto_prelabel_candidate"
ANNOTATION_STATUS = "candidate"

MANIFEST_FIELDS = [
    "sample_id",
    "split",
    "annotation_status",
    "is_ground_truth",
    "source",
    "source_path",
    "group_id",
    "sha256",
    "dhash64",
    "source_sha256",
    "source_dhash64",
    "image_path",
    "label_path",
    "label_sha256",
    "num_boxes",
    "width",
    "height",
]

# Source directories are ranked only to make representative selection stable.
SOURCE_PRIORITY = {"external": 0, "web_raw": 1, "synth": 2}

# Freeze defaults for the audit round. They are intentionally hard-coded:
# silently skipping an unavailable holdout would reopen the leak.
# 可覆盖：显式参数 strict_v2_root > 环境变量 SAFETY_STRICT_V2_ROOT > 默认路径；
# 找不到 strict_v2 manifest 时仍 fail-closed（不会静默跳过 holdout）。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STRICT_V2_ROOT = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2")
STRICT_V2_ROOT_ENV = "SAFETY_STRICT_V2_ROOT"


def resolve_strict_v2_root(strict_v2_root: os.PathLike[str] | str | None = None) -> Path:
    """解析 strict_v2 根目录：显式参数 > SAFETY_STRICT_V2_ROOT > DEFAULT_STRICT_V2_ROOT。"""
    if strict_v2_root is not None and str(strict_v2_root).strip():
        return Path(strict_v2_root)
    override = os.environ.get(STRICT_V2_ROOT_ENV, "").strip()
    if override:
        return Path(override)
    return DEFAULT_STRICT_V2_ROOT


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------

def sha256_file(path: os.PathLike[str] | str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dhash_image(image: Image.Image) -> int:
    """64-bit dHash identical to reports/data_integrity / strict_v2 manifest."""
    image = ImageOps.exif_transpose(image).convert("RGB").convert("L")
    image = image.resize((9, 8), Image.Resampling.LANCZOS)
    pixels = image.tobytes()
    value = 0
    for y in range(8):
        row = y * 9
        for x in range(8):
            value = (value << 1) | int(pixels[row + x] > pixels[row + x + 1])
    return value


def dhash_file(path: os.PathLike[str] | str) -> int:
    with Image.open(path) as image:
        return dhash_image(image)


def image_info(path: os.PathLike[str] | str) -> tuple[int, int, int]:
    """Return (width, height, dhash64) in one open."""
    with Image.open(path) as image:
        width, height = image.size
        value = dhash_image(image)
    return width, height, value


def dhash_hex(value: int) -> str:
    return f"{value:016x}"


def dhash_hamming(a: int, b: int) -> int:
    return (int(a) ^ int(b)).bit_count()


def normalize_path(path: os.PathLike[str] | str, root: os.PathLike[str] | str | None = None) -> str:
    p = Path(path)
    if not p.is_absolute() and root is not None:
        p = Path(root) / p
    try:
        p = p.resolve(strict=False)
    except OSError:
        p = p.absolute()
    return os.path.normcase(str(p))


# ---------------------------------------------------------------------------
# Holdout index
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class HoldoutMatch:
    kind: str          # "path" | "sha256" | "dhash64"
    source: str        # which holdout source matched
    detail: str = ""


@dataclass
class HoldoutIndex:
    """Set of paths / SHA256 / 64-bit dHash values that candidates must avoid."""

    max_distance: int = 2
    paths: dict[str, str] = field(default_factory=dict)
    sha256s: dict[str, str] = field(default_factory=dict)
    dhashes: dict[int, str] = field(default_factory=dict)
    missing_files: list[str] = field(default_factory=list)
    per_source: dict[str, int] = field(default_factory=dict)

    def _bump(self, source: str) -> None:
        self.per_source[source] = self.per_source.get(source, 0) + 1

    def add_path(self, path: os.PathLike[str] | str, source: str,
                 root: os.PathLike[str] | str | None = None) -> None:
        self.paths.setdefault(normalize_path(path, root), source)

    def add_sha256(self, value: str, source: str) -> None:
        if not value:
            return
        self.sha256s.setdefault(value.lower(), source)

    def add_dhash(self, value: int | str, source: str) -> None:
        if value is None or value == "":
            return
        integer = int(value, 16) if isinstance(value, str) else int(value)
        self.dhashes.setdefault(integer, source)

    def add_file(self, path: os.PathLike[str] | str, source: str,
                 root: os.PathLike[str] | str | None = None) -> bool:
        """Register a holdout file by path + bytes SHA256 + dHash.

        A path is still registered if the file is missing (fail closed); the
        missing entry is recorded so the caller can surface it in the manifest.
        """
        p = Path(path)
        if not p.is_absolute() and root is not None:
            p = Path(root) / p
        self.add_path(p, source)
        if not p.is_file():
            self.missing_files.append(f"{source}: {p}")
            return False
        self.add_sha256(sha256_file(p), source)
        self.add_dhash(dhash_file(p), source)
        self._bump(source)
        return True

    def check(self, path: os.PathLike[str] | str | None = None,
              sha256: str | None = None, dhash: int | None = None,
              root: os.PathLike[str] | str | None = None) -> HoldoutMatch | None:
        if path is not None:
            key = normalize_path(path, root)
            if key in self.paths:
                return HoldoutMatch("path", self.paths[key], key)
        if sha256 and sha256.lower() in self.sha256s:
            return HoldoutMatch("sha256", self.sha256s[sha256.lower()], sha256.lower())
        if dhash is not None:
            best: tuple[int, int, str] | None = None
            for known, source in self.dhashes.items():
                distance = (int(dhash) ^ known).bit_count()
                if distance <= self.max_distance and (best is None or distance < best[0]):
                    best = (distance, known, source)
            if best is not None:
                return HoldoutMatch(
                    "dhash64", best[2],
                    f"hamming={best[0]} matched={dhash_hex(best[1])}",
                )
        return None

    def summary(self) -> dict[str, Any]:
        return {
            "max_dhash_hamming": int(self.max_distance),
            "path_count": len(self.paths),
            "sha256_count": len(self.sha256s),
            "dhash_count": len(self.dhashes),
            "registrations_per_source": dict(sorted(self.per_source.items())),
            "missing_holdout_files": list(self.missing_files),
        }


def add_holdout_csv(index: HoldoutIndex, csv_path: os.PathLike[str] | str,
                    project_root: os.PathLike[str] | str, source: str) -> int:
    """Add every ``file_path`` row of a frozen label CSV to the index."""
    csv_path = Path(csv_path)
    if not csv_path.is_file():
        raise FileNotFoundError(f"holdout CSV is required but missing: {csv_path}")
    count = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        if "file_path" not in fields:
            raise ValueError(f"{csv_path} has no file_path column: {fields}")
        for row in reader:
            raw = (row.get("file_path") or "").strip()
            if not raw:
                continue
            p = Path(raw)
            if not p.is_absolute():
                p = Path(project_root) / p
            index.add_file(p, source)
            count += 1
    if count == 0:
        raise ValueError(f"holdout CSV has zero rows: {csv_path}")
    return count


def add_strict_manifest(index: HoldoutIndex, strict_root: os.PathLike[str] | str,
                        splits: Sequence[str] = ("val", "test"),
                        source: str = "strict_v2_val_test") -> int:
    """Add strict_v2 val/test paths, SHA256 and dHash from its manifest."""
    root = Path(strict_root)
    manifest = root / "image_manifest.csv"
    if not manifest.is_file():
        raise FileNotFoundError(f"strict_v2 manifest is required but missing: {manifest}")
    count = 0
    with manifest.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        for required in ("split", "image", "sha256", "dhash64"):
            if required not in fields:
                raise ValueError(f"{manifest} has no {required!r} column")
        for row in reader:
            if row.get("split") not in splits:
                continue
            p = root / row["image"]
            index.add_path(p, source)
            index.add_sha256(row["sha256"], source)
            index.add_dhash(row["dhash64"], source)
            index._bump(source)
            count += 1

    # Belt-and-braces: also pick up any image sitting in images/val|test that
    # the manifest forgot to list.
    for split in splits:
        folder = root / "images" / split
        if not folder.is_dir():
            index.missing_files.append(f"{source}: missing directory {folder}")
            continue
        for p in folder.iterdir():
            if p.suffix.lower() in IMAGE_SUFFIXES and normalize_path(p) not in index.paths:
                index.add_file(p, source)
                count += 1
    if count == 0:
        raise ValueError(f"strict_v2 holdout index is empty for splits {list(splits)}")
    return count


def add_report_input_paths(index: HoldoutIndex, project_root: os.PathLike[str] | str,
                           pattern: str = "reports/risk_parallel/clean_synthetic_dev*/multi/*_report.json",
                           source: str = "clean_synthetic_dev_eval_reports") -> int:
    """Also read ``input_path`` from clean_synthetic_dev* eval reports."""
    count = 0
    for report in sorted(Path(project_root).glob(pattern)):
        try:
            payload = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        raw = payload.get("input_path")
        if not raw:
            continue
        p = Path(raw)
        if not p.is_absolute():
            p = Path(project_root) / p
        index.add_file(p, source)
        count += 1
    return count


def build_default_holdout_index(project_root: os.PathLike[str] | str | None = None,
                                max_distance: int = 2,
                                strict_v2_root: os.PathLike[str] | str | None = None
                                ) -> HoldoutIndex:
    """Frozen dev/test exclusions for the prelabel entry.

    Sources:
    1. data/web_labels_test_v4_candidate.csv  (43 web/synth test rows)
    2. reports/risk_parallel/clean_synthetic_dev*.csv  (dev labels)
       + clean_synthetic_dev* eval report input_path values
    3. strict_v2 images/val + images/test (paths, SHA256, dHash)
    """
    root = Path(project_root) if project_root is not None else PROJECT_ROOT
    strict_root = resolve_strict_v2_root(strict_v2_root)
    if not strict_root.is_absolute():
        strict_root = root / strict_root
    index = HoldoutIndex(max_distance=int(max_distance))

    web_csv = root / "data" / "web_labels_test_v4_candidate.csv"
    add_holdout_csv(index, web_csv, root, "web_labels_test_v4_candidate")

    dev_csvs = sorted((root / "reports" / "risk_parallel").glob("clean_synthetic_dev*.csv"))
    if not dev_csvs:
        raise FileNotFoundError(
            "clean_synthetic_dev*.csv holdout is required but missing under "
            f"{root / 'reports' / 'risk_parallel'}"
        )
    for csv_path in dev_csvs:
        add_holdout_csv(index, csv_path, root, f"dev_labels:{csv_path.name}")

    add_strict_manifest(index, strict_root)
    add_report_input_paths(index, root)
    return index


# ---------------------------------------------------------------------------
# Candidate records, grouping and split
# ---------------------------------------------------------------------------

@dataclass
class CandidateRecord:
    path: Path
    source: str
    sha256: str
    dhash: int
    width: int = 0
    height: int = 0
    group_id: str = ""
    split: str = ""
    duplicate_of: str = ""

    @property
    def dhash64(self) -> str:
        return dhash_hex(self.dhash)


def make_record(path: os.PathLike[str] | str, source: str) -> CandidateRecord:
    path = Path(path)
    width, height, dhash = image_info(path)
    return CandidateRecord(path=path, source=source, sha256=sha256_file(path),
                           dhash=dhash, width=width, height=height)


def read_candidates(paths: Iterable[os.PathLike[str] | str], project_root: os.PathLike[str] | str,
                    limit: int | None = None) -> list[CandidateRecord]:
    root = Path(project_root)
    records: list[CandidateRecord] = []
    for raw in sorted(Path(p) for p in paths):
        try:
            rel = raw.resolve().relative_to(root.resolve())
            parts = rel.parts
            source = parts[1] if len(parts) >= 2 and parts[0] == "data" else (parts[0] if parts else "unknown")
        except ValueError:
            source = "external"
        records.append(make_record(raw, source))
        if limit and len(records) >= limit:
            break
    return records


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def assign_group_ids(records: Sequence[CandidateRecord], dup_distance: int = 2) -> dict[str, list[int]]:
    """Cluster exact and perceptually-near candidates.

    Same SHA256 OR dHash Hamming <= ``dup_distance`` joins the same group.
    A group is never allowed to span train and val.
    """
    n = len(records)
    uf = _UnionFind(n)
    by_sha: dict[str, int] = {}
    for i, rec in enumerate(records):
        if rec.sha256 in by_sha:
            uf.union(by_sha[rec.sha256], i)
        else:
            by_sha[rec.sha256] = i
    if dup_distance >= 0:
        for i in range(n):
            for j in range(i + 1, n):
                if (records[i].dhash ^ records[j].dhash).bit_count() <= dup_distance:
                    uf.union(i, j)

    clusters: dict[int, list[int]] = {}
    for i in range(n):
        clusters.setdefault(uf.find(i), []).append(i)
    out: dict[str, list[int]] = {}
    for members in clusters.values():
        key_src = "\n".join(sorted({records[i].sha256 for i in members}))
        group_id = "g_" + hashlib.sha256(key_src.encode("ascii")).hexdigest()[:16]
        for i in members:
            records[i].group_id = group_id
        out[group_id] = members
    return out


def dedupe_groups(records: Sequence[CandidateRecord], groups: dict[str, list[int]]
                  ) -> tuple[list[CandidateRecord], list[CandidateRecord]]:
    """Keep one deterministic representative per group; return (kept, dropped)."""
    kept: list[CandidateRecord] = []
    dropped: list[CandidateRecord] = []
    for group_id in sorted(groups):
        members = [records[i] for i in groups[group_id]]
        members.sort(key=lambda r: (SOURCE_PRIORITY.get(r.source, 99), str(r.path).lower(), r.sha256))
        rep = members[0]
        kept.append(rep)
        for other in members[1:]:
            other.duplicate_of = rep.sha256
            dropped.append(other)
    return kept, dropped


def assign_grouped_split(records: Sequence[CandidateRecord], seed: int = 20261204,
                         val_fraction: float = 0.15) -> dict[str, int]:
    """Assign whole groups (never single images) to disjoint train/val."""
    if not 0.0 < val_fraction < 1.0:
        raise ValueError(f"val_fraction must be in (0, 1), got {val_fraction}")
    group_ids = sorted({r.group_id for r in records})
    if len(group_ids) < 2:
        raise ValueError(
            "need at least 2 independent candidate groups for a disjoint train/val "
            f"split, got {len(group_ids)}"
        )
    rng = random.Random(int(seed))
    rng.shuffle(group_ids)
    n_val = max(1, min(len(group_ids) - 1, int(round(len(group_ids) * val_fraction))))
    val_ids = set(group_ids[:n_val])
    for rec in records:
        rec.split = "val" if rec.group_id in val_ids else "train"
    return {
        "train": sum(1 for r in records if r.split == "train"),
        "val": sum(1 for r in records if r.split == "val"),
    }


# ---------------------------------------------------------------------------
# Manifest writing helpers
# ---------------------------------------------------------------------------

def write_json(path: os.PathLike[str] | str, payload: Any) -> None:
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_candidate_manifest(out_dir: os.PathLike[str] | str, manifest: dict[str, Any],
                             rows: Sequence[dict[str, Any]]) -> None:
    """Write both manifest.json (rich) and manifest.csv (flat, deterministic)."""
    out = Path(out_dir)
    payload = dict(manifest)
    payload["images"] = [dict(r) for r in rows]
    write_json(out / "manifest.json", payload)
    with (out / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in MANIFEST_FIELDS})


def file_sha256(path: os.PathLike[str] | str) -> str:
    return sha256_file(path)

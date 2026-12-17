from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LABELS = ROOT / "reports" / "risk_parallel" / "clean_synthetic_dev_expanded_labels.csv"
BASE_LABELS = ROOT / "reports" / "risk_parallel" / "clean_synthetic_dev_labels.csv"
EXTRA_LABELS = ROOT / "reports" / "synthetic_risk_round2_labels.csv"
DEFAULT_OUT_DIR = ROOT / "reports" / "team_chat"
DHASH_THRESHOLD = 5
REQUIRED_COLUMNS = {"sample_id", "file_path", "split", "risk_type"}
CSV_COLUMNS = [
    "input_row",
    "sample_id",
    "file_path",
    "source",
    "risk_type",
    "split",
    "adjudication",
    "adjudication_notes",
    "sha256",
    "dhash64",
    "duplicate_group",
    "duplicate_match",
    "dedup_keep",
    "duplicate_of",
    "dhash_hamming_to_representative",
    "width",
    "height",
    "byte_size",
]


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


def resolve_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def infer_source(split: str) -> str:
    normalized = split.strip().lower()
    if normalized.startswith("synthetic"):
        return "synthetic"
    if normalized.startswith("clean_real"):
        return "real"
    raise ValueError(f"Unsupported split for source inference: {split!r}")


def infer_adjudication(row: dict[str, str]) -> tuple[str, str]:
    notes = (row.get("adjudication_notes") or row.get("notes") or "").strip()
    adjudication = (row.get("adjudication") or "").strip()
    if not adjudication:
        if "确认" in notes or "判定" in notes or row["split"].strip().lower() == "synthetic_confirmed":
            adjudication = "user_confirmed"
    if not adjudication:
        raise ValueError(f"{row['sample_id']}: missing adjudication")
    if adjudication.lower() in {"rejected", "pending", "abstain", "uncertain"}:
        raise ValueError(f"{row['sample_id']}: non-final adjudication {adjudication!r}")
    return adjudication, notes


def load_records(labels_path: Path) -> list[dict[str, object]]:
    with labels_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required columns: {sorted(missing)}")
        rows = list(reader)

    records: list[dict[str, object]] = []
    seen_sample_ids: set[str] = set()
    root_resolved = ROOT.resolve()
    for input_row, row in enumerate(rows, start=2):
        sample_id = (row.get("sample_id") or "").strip()
        if not sample_id:
            raise ValueError(f"Row {input_row}: empty sample_id")
        if sample_id in seen_sample_ids:
            raise ValueError(f"Row {input_row}: duplicate sample_id {sample_id!r}")
        seen_sample_ids.add(sample_id)

        raw_path = (row.get("file_path") or "").strip().replace("\\", "/")
        if not raw_path:
            raise ValueError(f"Row {input_row}: empty file_path")
        relative_path = Path(raw_path)
        if relative_path.is_absolute():
            raise ValueError(f"Row {input_row}: file_path must be relative: {raw_path!r}")
        image_path = (ROOT / relative_path).resolve()
        if not image_path.is_relative_to(root_resolved):
            raise ValueError(f"Row {input_row}: file_path escapes project root: {raw_path!r}")
        if not image_path.is_file():
            raise FileNotFoundError(f"Row {input_row}: image not found: {image_path}")

        split = (row.get("split") or "").strip()
        risk_type = (row.get("risk_type") or "").strip()
        if not split or not risk_type:
            raise ValueError(f"Row {input_row}: split and risk_type are required")
        source = infer_source(split)
        adjudication, adjudication_notes = infer_adjudication(row)

        with Image.open(image_path) as image:
            width, height = image.size
            dhash = dhash_image(image)

        records.append(
            {
                "input_row": input_row,
                "sample_id": sample_id,
                "file_path": relative_path.as_posix(),
                "source": source,
                "risk_type": risk_type,
                "split": split,
                "adjudication": adjudication,
                "adjudication_notes": adjudication_notes,
                "sha256": sha256_file(image_path),
                "dhash64": f"{dhash:016x}",
                "width": width,
                "height": height,
                "byte_size": image_path.stat().st_size,
            }
        )
    return records


def deduplicate(records: list[dict[str, object]], threshold: int) -> list[dict[str, object]]:
    parent = list(range(len(records)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    by_sha: dict[str, list[int]] = defaultdict(list)
    for index, record in enumerate(records):
        by_sha[str(record["sha256"])].append(index)
    for indices in by_sha.values():
        for index in indices[1:]:
            union(indices[0], index)

    for left in range(len(records)):
        left_hash = int(str(records[left]["dhash64"]), 16)
        for right in range(left + 1, len(records)):
            right_hash = int(str(records[right]["dhash64"]), 16)
            if (left_hash ^ right_hash).bit_count() <= threshold:
                union(left, right)

    grouped: dict[int, list[int]] = defaultdict(list)
    for index in range(len(records)):
        grouped[find(index)].append(index)
    groups = sorted(grouped.values(), key=min)

    duplicate_groups: list[dict[str, object]] = []
    duplicate_number = 0
    for indices in groups:
        representative = indices[0]
        if len(indices) == 1:
            records[representative].update(
                {
                    "duplicate_group": "",
                    "duplicate_match": "",
                    "dedup_keep": True,
                    "duplicate_of": "",
                    "dhash_hamming_to_representative": 0,
                }
            )
            continue

        duplicate_number += 1
        group_id = f"dup_{duplicate_number:03d}"
        sha_values = {str(records[index]["sha256"]) for index in indices}
        if len(sha_values) == 1:
            match_type = "sha256"
        elif len({str(records[index]["dhash64"]) for index in indices}) < len(indices):
            match_type = f"sha256+dhash<={threshold}"
        else:
            match_type = f"dhash<={threshold}"

        representative_hash = int(str(records[representative]["dhash64"]), 16)
        members = []
        for index in indices:
            record = records[index]
            distance = (int(str(record["dhash64"]), 16) ^ representative_hash).bit_count()
            record.update(
                {
                    "duplicate_group": group_id,
                    "duplicate_match": match_type,
                    "dedup_keep": index == representative,
                    "duplicate_of": "" if index == representative else records[representative]["sample_id"],
                    "dhash_hamming_to_representative": distance,
                }
            )
            members.append(
                {
                    key: record[key]
                    for key in (
                        "input_row",
                        "sample_id",
                        "file_path",
                        "source",
                        "risk_type",
                        "split",
                        "sha256",
                        "dhash64",
                        "dedup_keep",
                        "dhash_hamming_to_representative",
                    )
                })
        duplicate_groups.append(
            {
                "duplicate_group": group_id,
                "match_type": match_type,
                "representative_sample_id": records[representative]["sample_id"],
                "member_count": len(indices),
                "members": members,
            }
        )
    return duplicate_groups


def summarize(records: list[dict[str, object]], duplicate_groups: list[dict[str, object]], threshold: int) -> dict[str, object]:
    kept = [record for record in records if record["dedup_keep"]]

    def count(rows: list[dict[str, object]], source: str | None = None, positive: bool | None = None) -> int:
        total = 0
        for record in rows:
            if source is not None and record["source"] != source:
                continue
            is_positive = record["risk_type"] != "normal"
            if positive is not None and is_positive != positive:
                continue
            total += 1
        return total

    return {
        "input_rows": len(records),
        "unique_images": len(kept),
        "removed_duplicate_rows": len(records) - len(kept),
        "duplicate_group_count": len(duplicate_groups),
        "duplicate_row_count": sum(int(group["member_count"]) for group in duplicate_groups),
        "real_rows": count(records, "real"),
        "synthetic_rows": count(records, "synthetic"),
        "real_positive_rows": count(records, "real", True),
        "synthetic_positive_rows": count(records, "synthetic", True),
        "unique_real_images": count(kept, "real"),
        "unique_synthetic_images": count(kept, "synthetic"),
        "unique_real_positive_images": count(kept, "real", True),
        "unique_synthetic_positive_images": count(kept, "synthetic", True),
        "unique_normal_images": count(kept, positive=False),
        "risk_type_counts_rows": dict(sorted(Counter(str(record["risk_type"]) for record in records).items())),
        "risk_type_counts_unique": dict(sorted(Counter(str(record["risk_type"]) for record in kept).items())),
        "dhash_hamming_threshold": threshold,
    }


def write_text_atomic(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def write_csv_atomic(path: Path, records: list[dict[str, object]]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(records)
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def write_label_csv_atomic(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="raise")
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def build_expanded_labels(base_path: Path, extra_path: Path, output_path: Path) -> dict[str, object]:
    with base_path.open("r", encoding="utf-8-sig", newline="") as handle:
        base_reader = csv.DictReader(handle)
        base_rows = list(base_reader)
        base_fields = list(base_reader.fieldnames or [])
    with extra_path.open("r", encoding="utf-8-sig", newline="") as handle:
        extra_reader = csv.DictReader(handle)
        extra_rows = list(extra_reader)
        extra_fields = list(extra_reader.fieldnames or [])
    if not base_fields or base_fields != extra_fields:
        raise ValueError("Base and extra label CSVs must have identical columns")

    confirmed = [row for row in extra_rows if (row.get("split") or "").strip() == "synthetic_confirmed"]
    if len(base_rows) != 140 or len(confirmed) != 10:
        raise ValueError(f"Expected 140 base rows and 10 synthetic_confirmed rows, got {len(base_rows)} and {len(confirmed)}")
    expanded = base_rows + confirmed
    if len(expanded) != 150:
        raise ValueError(f"Expected 150 expanded rows, got {len(expanded)}")
    if len({row["sample_id"] for row in expanded}) != len(expanded):
        raise ValueError("Expanded labels contain duplicate sample_id values")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_label_csv_atomic(output_path, base_fields, expanded)
    return {
        "base_path": base_path.resolve().relative_to(ROOT.resolve()).as_posix(),
        "base_sha256": sha256_file(base_path),
        "base_rows": len(base_rows),
        "extra_path": extra_path.resolve().relative_to(ROOT.resolve()).as_posix(),
        "extra_sha256": sha256_file(extra_path),
        "extra_filter": "split == synthetic_confirmed",
        "extra_rows_added": len(confirmed),
        "output_path": output_path.resolve().relative_to(ROOT.resolve()).as_posix(),
        "output_rows": len(expanded),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Freeze the dev_v1 image manifest with SHA256/dHash deduplication.")
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--dhash-threshold", type=int, default=DHASH_THRESHOLD)
    parser.add_argument("--build-expanded", action="store_true", help="Build the 150-row expanded labels CSV before manifesting")
    args = parser.parse_args()
    if not 0 <= args.dhash_threshold <= 16:
        parser.error("--dhash-threshold must be between 0 and 16")

    labels_path = resolve_path(args.labels)
    out_dir = resolve_path(args.out_dir)
    expansion = None
    if args.build_expanded:
        expansion = build_expanded_labels(BASE_LABELS, EXTRA_LABELS, labels_path)
    if not labels_path.is_file():
        raise FileNotFoundError(f"Labels CSV not found: {labels_path}")

    records = load_records(labels_path)
    duplicate_groups = deduplicate(records, args.dhash_threshold)
    counts = summarize(records, duplicate_groups, args.dhash_threshold)

    input_path = labels_path.resolve()
    try:
        input_display = input_path.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        input_display = str(input_path)
    manifest = {
        "manifest": "dev_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "input": {
            "path": input_display,
            "sha256": sha256_file(input_path),
            "row_count": len(records),
        },
        "expansion": expansion,
        "dedup": {
            "sha256_exact": True,
            "dhash_algorithm": "64-bit dHash: EXIF transpose, RGB -> grayscale, resize 9x8 LANCZOS, compare adjacent pixels",
            "dhash_hamming_threshold": args.dhash_threshold,
            "grouping": f"union-find over SHA256 equality or dHash Hamming <= {args.dhash_threshold}",
            "representative_policy": "first row in input order",
        },
        "counts": counts,
        "duplicate_groups": duplicate_groups,
        "images": records,
    }

    assert len(records) == len({str(record["sample_id"]) for record in records})
    assert sum(bool(record["dedup_keep"]) for record in records) == counts["unique_images"]
    assert len(duplicate_groups) == counts["duplicate_group_count"]

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "dev_v1_manifest.json"
    csv_path = out_dir / "dev_v1_manifest.csv"
    write_text_atomic(json_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    write_csv_atomic(csv_path, records)

    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        csv_rows = list(csv.DictReader(handle))
    assert loaded["counts"]["unique_images"] == counts["unique_images"]
    assert len(csv_rows) == len(records)
    assert sum(row["dedup_keep"] == "True" for row in csv_rows) == counts["unique_images"]

    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "counts": counts}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

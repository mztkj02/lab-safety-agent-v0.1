"""Validate an auto-prelabel candidate directory + manifest (and self-test guards).

Usage:
  python scripts/validate_prelabel_manifest.py --dataset-dir data/prelabel_candidates/v1
  python scripts/validate_prelabel_manifest.py --self-test

Checks: manifest/CSV consistency, hashes and dHash of written outputs, label
hashes, group-pure train/val split, disjoint train/val directories, candidate
status (never "ground truth"), and rejection of path/SHA256/dHash overlaps with
the frozen dev/test holdouts.

Exit code 0 = clean, 1 = validation errors.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from prelabel_guard import (  # noqa: E402
    ANNOTATION_STATUS,
    ARTIFACT_KIND,
    IMAGE_SUFFIXES,
    MANIFEST_FIELDS,
    CandidateRecord,
    HoldoutIndex,
    add_holdout_csv,
    add_strict_manifest,
    assign_group_ids,
    assign_grouped_split,
    build_default_holdout_index,
    dedupe_groups,
    dhash_file,
    dhash_hex,
    dhash_hamming,
    dhash_image,
    make_record,
    normalize_path,
    sha256_file,
    write_candidate_manifest,
)
from PIL import Image, ImageDraw  # noqa: E402


# Only a human-confirmed manifest with these three fields (top-level AND rows)
# may be used for training. The auto-prelabel candidate defaults are rejected.
TRAIN_ANNOTATION_STATUS = "human_confirmed"
VALID_MODES = ("candidate", "train")


# ---------------------------------------------------------------------------
# Small fixture helpers (used by --self-test only)
# ---------------------------------------------------------------------------

def _make_image(path: Path, seed: int) -> None:
    """Produce a deterministic, textured image whose dHash is distinctive."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (96, 72), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    for i in range(12):
        a = (seed * 37 + i * 29) % 250
        b = (seed * 53 + i * 17) % 250
        c = (seed * 71 + i * 11) % 250
        draw.rectangle([(i * 8 + seed * 3) % 72, (i * 5 + seed) % 48,
                        (i * 8 + seed * 3) % 72 + 20, (i * 5 + seed) % 48 + 16],
                       fill=(a, b, c))
    image.save(path)


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["sample_id", "file_path", "split"])
        writer.writeheader()
        writer.writerows(rows)


def _make_fixture(root: Path) -> tuple[Path, HoldoutIndex]:
    """A tiny project-like tree with all three holdout flavours."""
    project = root / "project"
    strict = root / "strict_v2"

    # 1) web test CSV (path + sha + dHash)
    web = project / "data" / "web_raw" / "web_hold.jpg"
    _make_image(web, 11)
    _write_csv(project / "data" / "web_labels_test_v4_candidate.csv",
               [{"sample_id": "web_hold", "file_path": "data/web_raw/web_hold.jpg", "split": "test"}])

    # 2) clean_synthetic_dev CSV (path + sha + dHash)
    dev = project / "data" / "commons_lab_candidates" / "dev_hold.jpg"
    _make_image(dev, 12)
    _write_csv(project / "reports" / "risk_parallel" / "clean_synthetic_dev_labels.csv",
               [{"sample_id": "dev_hold", "file_path": "data/commons_lab_candidates/dev_hold.jpg",
                 "split": "clean_real_normal"}])
    # also an eval report input_path (clean_synthetic_dev* wildcard)
    report = project / "reports" / "risk_parallel" / "clean_synthetic_dev_eval_fixture" / "multi" / "x_report.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"input_path": str(dev)}), encoding="utf-8")

    # 3) strict_v2 val/test manifest + on-disk images (also a train image
    #    which must NOT become holdout).
    rows = []
    for split, seed in [("val", 13), ("test", 14), ("train", 15)]:
        img = strict / "images" / split / f"base_fixture_{split}.jpg"
        _make_image(img, seed)
        rows.append({
            "split": split,
            "image": f"images/{split}/base_fixture_{split}.jpg",
            "label": f"labels/{split}/base_fixture_{split}.txt",
            "sha256": sha256_file(img),
            "dhash64": dhash_hex(dhash_file(img)),
            "group_id": f"G_{split}",
        })
    for split in ("val", "test", "train"):
        (strict / "labels" / split).mkdir(parents=True, exist_ok=True)
    with (strict / "image_manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    index = build_default_holdout_index(project, max_distance=2, strict_v2_root=strict)
    return project, index


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _yaml_scalar(text: str, key: str) -> str | None:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(key + ":"):
            return stripped.split(":", 1)[1].strip()
    return None


def validate_dataset(out_dir: str | Path, holdout: HoldoutIndex | None = None,
                     check_holdout: bool = True, mode: str = "candidate"
                     ) -> tuple[list[str], dict]:
    """Validate a candidate dataset (default) or a human-confirmed GT dataset.

    ``mode="candidate"`` keeps the auto-prelabel guard semantics from 2026-12-18.
    ``mode="train"`` additionally requires human confirmation everywhere and is
    the only mode accepted by ``scripts/train_detector.py``.
    """
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {VALID_MODES}, got {mode!r}")
    training = mode == "train"
    expected_annotation = TRAIN_ANNOTATION_STATUS if training else ANNOTATION_STATUS
    expected_ground_truth = bool(training)
    expected_verified = bool(training)

    out = Path(out_dir).resolve()
    errors: list[str] = []
    counts: dict = {}

    def err(message: str) -> None:
        errors.append(message)

    manifest_path = out / "manifest.json"
    if not manifest_path.is_file():
        return [f"manifest.json missing: {manifest_path}"], counts
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"manifest.json invalid JSON: {exc}"], counts

    if not training and manifest.get("artifact_kind") != ARTIFACT_KIND:
        err(f"artifact_kind is not {ARTIFACT_KIND!r}")
    if manifest.get("annotation_status") != expected_annotation:
        err(f"top-level annotation_status is not {expected_annotation!r} "
            f"(mode={mode}, got {manifest.get('annotation_status')!r})")
    if manifest.get("is_ground_truth") is not expected_ground_truth:
        err(f"top-level is_ground_truth must be {expected_ground_truth} "
            f"(mode={mode}, got {manifest.get('is_ground_truth')!r})")
    if manifest.get("human_verified") is not expected_verified:
        err(f"top-level human_verified must be {expected_verified} "
            f"(mode={mode}, got {manifest.get('human_verified')!r})")

    # dataset.yaml: train and val must be two distinct existing directories.
    yaml_path = out / "dataset.yaml"
    yaml_train = yaml_val = None
    if not yaml_path.is_file():
        err("dataset.yaml missing")
    else:
        text = yaml_path.read_text(encoding="utf-8")
        yaml_path_value = _yaml_scalar(text, "path")
        yaml_train = _yaml_scalar(text, "train")
        yaml_val = _yaml_scalar(text, "val")
        if not yaml_train or not yaml_val:
            err("dataset.yaml must define train and val")
        else:
            tr = Path(yaml_train)
            va = Path(yaml_val)
            if not tr.is_absolute():
                tr = out / tr
            if not va.is_absolute():
                va = out / va
            if normalize_path(tr) == normalize_path(va):
                err(f"train and val point to the same directory: {tr}")
            if not tr.is_dir() or not va.is_dir():
                err("dataset.yaml train/val directories do not exist")
            if yaml_path_value and normalize_path(yaml_path_value) != normalize_path(out):
                err("dataset.yaml path does not point at this dataset directory")
        if not training and "AUTO-PRELABEL CANDIDATE" not in text:
            err("dataset.yaml is missing the candidate-only warning comment")

    rows = manifest.get("images")
    if not isinstance(rows, list) or not rows:
        err("manifest images must be a non-empty list")
        rows = []

    # optional flat CSV must hold the same core fields
    csv_path = out / "manifest.csv"
    if csv_path.is_file():
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            csv_rows = list(csv.DictReader(handle))
        if len(csv_rows) != len(rows):
            err(f"manifest.csv has {len(csv_rows)} rows but manifest.json has {len(rows)}")
        by_id = {str(r.get("sample_id")): r for r in csv_rows}
        for row in rows:
            flat = by_id.get(str(row.get("sample_id")))
            if flat is None:
                err(f"row {row.get('sample_id')} missing from manifest.csv")
                continue
            for key in ("split", "source", "group_id", "sha256", "dhash64"):
                if str(flat.get(key)) != str(row.get(key)):
                    err(f"manifest.csv mismatch for {row.get('sample_id')} field {key}")
            if training:
                for key in ("annotation_status", "is_ground_truth", "human_verified"):
                    if str(flat.get(key)) != str(row.get(key)):
                        err(f"manifest.csv mismatch for {row.get('sample_id')} field {key} "
                            "(train mode requires human_confirmed everywhere)")
    else:
        err("manifest.csv missing")

    expected_images: dict[str, set[str]] = {"train": set(), "val": set()}
    expected_labels: dict[str, set[str]] = {"train": set(), "val": set()}
    seen_ids: set[str] = set()
    seen_sha: dict[str, str] = {}
    group_split: dict[str, set[str]] = {}

    for i, row in enumerate(rows):
        missing = [key for key in MANIFEST_FIELDS if key not in row]
        if missing:
            err(f"row {i}: missing manifest fields {missing}")
            continue
        sid = str(row["sample_id"])
        split = str(row["split"])
        if sid in seen_ids:
            err(f"duplicate sample_id: {sid}")
        seen_ids.add(sid)
        if split not in ("train", "val"):
            err(f"{sid}: invalid split {split!r}")
            continue
        if row["annotation_status"] != expected_annotation:
            err(f"{sid}: annotation_status is not {expected_annotation!r} (mode={mode})")
        if row["is_ground_truth"] is not expected_ground_truth:
            err(f"{sid}: is_ground_truth must be {expected_ground_truth} (mode={mode})")
        if training and row.get("human_verified") is not True:
            err(f"{sid}: training mode requires per-row human_verified=True")
        if not row.get("source"):
            err(f"{sid}: empty source")
        if not row.get("group_id"):
            err(f"{sid}: empty group_id")
        group_split.setdefault(str(row["group_id"]), set()).add(split)

        image_path = (out / str(row["image_path"])).resolve()
        label_path = (out / str(row["label_path"])).resolve()
        for path, label in ((image_path, "image"), (label_path, "label")):
            try:
                path.relative_to(out)
            except ValueError:
                err(f"{sid}: {label} path escapes dataset directory")
        if image_path.parent != (out / "images" / split).resolve():
            err(f"{sid}: image is not inside images/{split}")
        if label_path.parent != (out / "labels" / split).resolve():
            err(f"{sid}: label is not inside labels/{split}")
        if image_path.name != f"{sid}.jpg":
            err(f"{sid}: image filename does not match sample_id")
        if label_path.name != f"{sid}.txt":
            err(f"{sid}: label filename does not match sample_id")
        if image_path.parent == out / "images" / split:
            expected_images[split].add(image_path.name)
        if label_path.parent == out / "labels" / split:
            expected_labels[split].add(label_path.name)
        if not image_path.is_file():
            err(f"{sid}: image missing: {image_path}")
            continue
        if not label_path.is_file():
            err(f"{sid}: label missing: {label_path}")
            continue

        actual_sha = sha256_file(image_path)
        if actual_sha != row["sha256"]:
            err(f"{sid}: image sha256 mismatch")
        with Image.open(image_path) as image:
            actual_dh = dhash_image(image)
            actual_w, actual_h = image.size
        if dhash_hex(actual_dh) != str(row["dhash64"]):
            err(f"{sid}: image dhash64 mismatch")
        if int(row.get("width", actual_w)) != actual_w or int(row.get("height", actual_h)) != actual_h:
            err(f"{sid}: image width/height mismatch")
        if sha256_file(label_path) != row["label_sha256"]:
            err(f"{sid}: label sha256 mismatch")
        label_lines = [line for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if len(label_lines) != int(row["num_boxes"]):
            err(f"{sid}: num_boxes mismatch")
        for line in label_lines:
            parts = line.split()
            if len(parts) != 5:
                err(f"{sid}: malformed YOLO line: {line!r}")
                break
            try:
                cls = int(parts[0])
                coords = [float(v) for v in parts[1:]]
            except ValueError:
                err(f"{sid}: non-numeric YOLO line: {line!r}")
                break
            if not 0 <= cls < 10 or any(not 0.0 <= v <= 1.0 for v in coords):
                err(f"{sid}: YOLO value out of range: {line!r}")
                break

        if actual_sha in seen_sha:
            err(f"{sid}: duplicate SHA256 also used by {seen_sha[actual_sha]}")
        seen_sha[actual_sha] = sid

        if check_holdout:
            if holdout is None:
                err("holdout check requested but no holdout index supplied")
                break
            try:
                src_dh = int(str(row["source_dhash64"]), 16)
                out_dh = int(str(row["dhash64"]), 16)
            except ValueError:
                err(f"{sid}: invalid dhash64 value")
                continue
            project_root = Path(str(manifest.get("project_root", ""))) if manifest.get("project_root") else SCRIPT_DIR.parent
            src_path = Path(str(row["source_path"]))
            if not src_path.is_absolute():
                src_path = project_root / src_path
            for label, kwargs in (
                ("source", dict(path=src_path, sha256=str(row["source_sha256"]), dhash=src_dh)),
                ("output", dict(sha256=actual_sha, dhash=out_dh)),
            ):
                match = holdout.check(**kwargs)
                if match is not None:
                    err(f"{sid}: holdout overlap ({label} {match.kind}: {match.source} {match.detail})")

    for group_id, splits in group_split.items():
        if len(splits) > 1:
            err(f"group {group_id} spans both splits: {sorted(splits)}")

    # Directory contents must be exactly the manifest's files.
    for split in ("train", "val"):
        for kind, expected in (("images", expected_images[split]), ("labels", expected_labels[split])):
            folder = out / kind / split
            if not folder.is_dir():
                err(f"missing directory: {folder}")
                continue
            actual = {p.name for p in folder.iterdir() if p.is_file()}
            if actual != expected:
                extra = sorted(actual - expected)[:5]
                missing = sorted(expected - actual)[:5]
                err(f"{kind}/{split} directory != manifest (extra={extra}, missing={missing})")
    if not expected_images["train"] or not expected_images["val"]:
        err("both train and val must contain at least one image")

    counts = {
        "mode": mode,
        "manifest_rows": len(rows),
        "train_images": len(expected_images["train"]),
        "val_images": len(expected_images["val"]),
        "groups": len(group_split),
        "unique_sha256": len(seen_sha),
        "errors": len(errors),
    }
    return errors, counts


def validate_training_dataset(out_dir: str | Path, holdout: HoldoutIndex | None = None,
                              check_holdout: bool = True) -> tuple[list[str], dict]:
    """Strict training gate: only human-confirmed GT may pass."""
    return validate_dataset(out_dir, holdout=holdout, check_holdout=check_holdout, mode="train")


# ---------------------------------------------------------------------------
# Self-test: temporary project + all three holdout flavours + writer/validator
# ---------------------------------------------------------------------------

def self_test() -> list[str]:
    failures: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    with tempfile.TemporaryDirectory(prefix="prelabel_guard_selftest_") as tmp_name:
        root = Path(tmp_name)
        project, holdout = _make_fixture(root)

        # --- holdout index content --------------------------------------
        summary = holdout.summary()
        check(summary["path_count"] >= 4, f"holdout paths too small: {summary}")
        check(len(summary["missing_holdout_files"]) == 0, f"missing holdout files: {summary['missing_holdout_files']}")
        # strict train must not be a holdout; val/test must be.
        strict = root / "strict_v2"
        val_p = strict / "images" / "val" / "base_fixture_val.jpg"
        test_p = strict / "images" / "test" / "base_fixture_test.jpg"
        train_p = strict / "images" / "train" / "base_fixture_train.jpg"
        check(holdout.check(path=val_p) is not None, "strict val image was not rejected by path")
        check(holdout.check(path=test_p) is not None, "strict test image was not rejected by path")
        check(holdout.check(path=train_p) is None, "strict train image was incorrectly placed in holdout")

        # path match
        m = holdout.check(path=project / "data" / "web_raw" / "web_hold.jpg")
        check(m is not None and m.kind == "path", "holdout CSV path was not rejected")
        # sha match at a new path
        import shutil
        copy_sha = root / "copied_web_hold.jpg"
        shutil.copyfile(project / "data" / "web_raw" / "web_hold.jpg", copy_sha)
        rec_copy = make_record(copy_sha, "external")
        m = holdout.check(path=copy_sha, sha256=rec_copy.sha256, dhash=rec_copy.dhash)
        check(m is not None and m.kind == "sha256", f"holdout SHA copy not rejected: {m}")
        # dHash-only match: same pixels, different bytes/encoding, new path
        near = root / "reencoded_web_hold.jpg"
        with Image.open(project / "data" / "web_raw" / "web_hold.jpg") as im:
            im.convert("RGB").save(near, quality=55)
        rec_near = make_record(near, "external")
        check(rec_near.sha256 != rec_copy.sha256, "fixture re-encode did not change sha256")
        m = holdout.check(path=near, sha256=rec_near.sha256, dhash=rec_near.dhash)
        check(m is not None and m.kind == "dhash64", f"holdout dHash near-copy not rejected: {m}")
        # unrelated candidate accepted
        unrelated = root / "unrelated.jpg"
        _make_image(unrelated, 77)
        rec_ok = make_record(unrelated, "external")
        check(holdout.check(path=unrelated, sha256=rec_ok.sha256, dhash=rec_ok.dhash) is None,
              "unrelated candidate was rejected by holdout")

        # --- grouping + split -------------------------------------------
        recs = [
            CandidateRecord(Path("a.jpg"), "external", "a" * 64, 0x0000000000000000),
            CandidateRecord(Path("a_copy.jpg"), "web_raw", "a" * 64, 0x0000000000000000),
            CandidateRecord(Path("b.jpg"), "external", "b" * 64, 0x0000000000000001),
            CandidateRecord(Path("c.jpg"), "external", "c" * 64, 0x0000000000000003),
            CandidateRecord(Path("d.jpg"), "synth", "d" * 64, 0x0F0F0F0F0F0F0F0F),
            CandidateRecord(Path("e.jpg"), "synth", "e" * 64, 0xAAAA5555AAAA5555),
        ]
        groups = assign_group_ids(recs, dup_distance=2)
        check(len(groups) == 3, f"expected 3 dHash/SHA groups, got {len(groups)}")
        print_groups = {tuple(sorted(i for i in members)) for members in groups.values()}
        check(any(set(members) == {0, 1, 2, 3} for members in groups.values()),
              f"expected a/b near group of 4, got {print_groups}")
        kept, dropped = dedupe_groups(recs, groups)
        check(len(kept) == len(groups) and len(dropped) == len(recs) - len(groups),
              "dedupe_groups must keep one representative per group")
        counts = assign_grouped_split(kept, seed=20261204, val_fraction=0.34)
        check(counts["train"] > 0 and counts["val"] > 0, f"split empty: {counts}")
        splits_by_group: dict[str, set[str]] = {}
        for rec in kept:
            splits_by_group.setdefault(rec.group_id, set()).add(rec.split)
        check(all(len(v) == 1 for v in splits_by_group.values()), "group spans train and val")

        # --- writer + validator positive path ---------------------------
        out = root / "candidate_out"
        for split in ("train", "val"):
            (out / "images" / split).mkdir(parents=True)
            (out / "labels" / split).mkdir(parents=True)
        rows = []
        for i, seed in enumerate([31, 32, 33]):
            split = "train" if i < 2 else "val"
            img = out / "images" / split / f"sample_{i}.jpg"
            _make_image(img, seed)
            label = out / "labels" / split / f"sample_{i}.txt"
            label.write_text("0 0.500000 0.500000 0.250000 0.250000\n" if i == 0 else "", encoding="utf-8")
            # re-open after save to hash exact written bytes
            with Image.open(img) as im:
                w, h = im.size
                dh = dhash_image(im)
            raw = img.read_bytes()
            rows.append({
                "sample_id": f"sample_{i}", "split": split,
                "annotation_status": ANNOTATION_STATUS, "is_ground_truth": False,
                "source": "external", "source_path": f"data/external/sample_{i}.jpg",
                "group_id": f"g_test_{i}", "sha256": hashlib.sha256(raw).hexdigest(),
                "dhash64": dhash_hex(dh), "source_sha256": hashlib.sha256(raw).hexdigest(),
                "source_dhash64": dhash_hex(dh), "image_path": f"images/{split}/sample_{i}.jpg",
                "label_path": f"labels/{split}/sample_{i}.txt",
                "label_sha256": sha256_file(label), "num_boxes": 1 if i == 0 else 0,
                "width": w, "height": h,
            })
        (out / "dataset.yaml").write_text(
            "# AUTO-PRELABEL CANDIDATE ONLY — NOT HUMAN GROUND TRUTH\n"
            f"path: {out.resolve().as_posix()}\ntrain: images/train\nval: images/val\nnames:\n  0: person\n",
            encoding="utf-8",
        )
        manifest = {
            "schema_version": "2.0", "artifact_kind": ARTIFACT_KIND,
            "annotation_status": ANNOTATION_STATUS, "is_ground_truth": False,
            "human_verified": False, "project_root": str(project),
            # 让 train_detector 的 gate 在临时 fixture 上也能重建同一 holdout
            # （优先于 SAFETY_STRICT_V2_ROOT / 默认路径）。
            "holdout": {"max_dhash_hamming": 2, "strict_v2_root": str(strict)},
            "images": rows,
        }
        write_candidate_manifest(out, manifest, rows)
        errors, counts = validate_dataset(out, holdout=holdout, check_holdout=True)
        check(not errors, f"valid fixture failed validation: {errors[:5]}")

        # --- validator negative path: a raw holdout copy must be caught ---
        bad_out = root / "bad_out"
        shutil.copytree(out, bad_out)
        bad_img = project / "data" / "web_raw" / "web_hold.jpg"
        target = bad_out / "images" / "train" / "sample_0.jpg"
        shutil.copyfile(bad_img, target)
        bad_manifest = json.loads((bad_out / "manifest.json").read_text(encoding="utf-8"))
        bad_manifest["images"][0]["sha256"] = sha256_file(target)
        bad_manifest["images"][0]["source_sha256"] = sha256_file(target)
        bad_manifest["images"][0]["dhash64"] = dhash_hex(dhash_file(target))
        bad_manifest["images"][0]["source_dhash64"] = dhash_hex(dhash_file(target))
        (bad_out / "manifest.json").write_text(json.dumps(bad_manifest, ensure_ascii=False), encoding="utf-8")
        errors, _ = validate_dataset(bad_out, holdout=holdout, check_holdout=True)
        check(any("holdout overlap" in e for e in errors), "validator did not catch a holdout copy")

        # --- training mode: candidate is refused; human_confirmed passes ---
        train_errors, _ = validate_dataset(out, holdout=holdout, check_holdout=True, mode="train")
        check(any("human_confirmed" in e for e in train_errors),
              "candidate dataset was not rejected by validator in train mode")
        check(any("training mode requires per-row human_verified" in e for e in train_errors),
              "candidate rows without human_verified were not rejected in train mode")

        def _repoint_yaml(directory: Path, old_path: str, new_path: str) -> None:
            yaml_file = directory / "dataset.yaml"
            yaml_text = yaml_file.read_text(encoding="utf-8")
            yaml_file.write_text(yaml_text.replace(old_path, new_path), encoding="utf-8")

        confirmed_out = root / "confirmed_gt_out"
        shutil.copytree(out, confirmed_out)
        _repoint_yaml(confirmed_out, out.resolve().as_posix(), confirmed_out.resolve().as_posix())
        confirmed_manifest = json.loads((confirmed_out / "manifest.json").read_text(encoding="utf-8"))
        confirmed_manifest.update({
            "annotation_status": TRAIN_ANNOTATION_STATUS,
            "is_ground_truth": True,
            "human_verified": True,
        })
        for row in confirmed_manifest["images"]:
            row["annotation_status"] = TRAIN_ANNOTATION_STATUS
            row["is_ground_truth"] = True
            row["human_verified"] = True
        (confirmed_out / "manifest.json").write_text(
            json.dumps(confirmed_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        with (confirmed_out / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(confirmed_manifest["images"][0]))
            writer.writeheader()
            writer.writerows(confirmed_manifest["images"])
        errors, _ = validate_dataset(confirmed_out, holdout=holdout, check_holdout=True, mode="train")
        check(not errors, f"valid human_confirmed fixture failed train validation: {errors[:8]}")

        # one unconfirmed row must fail the whole training dataset
        unverified_out = root / "unverified_gt_out"
        shutil.copytree(confirmed_out, unverified_out)
        _repoint_yaml(unverified_out, confirmed_out.resolve().as_posix(), unverified_out.resolve().as_posix())
        unverified_manifest = json.loads((unverified_out / "manifest.json").read_text(encoding="utf-8"))
        unverified_manifest["images"][0].pop("human_verified", None)
        (unverified_out / "manifest.json").write_text(
            json.dumps(unverified_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        errors, _ = validate_dataset(unverified_out, holdout=holdout, check_holdout=True, mode="train")
        check(any("human_verified" in e for e in errors),
              "partially confirmed dataset was not rejected in train mode")

        # train == val (same directory) must fail even with confirmed fields
        same_out = root / "same_split_out"
        shutil.copytree(confirmed_out, same_out)
        _repoint_yaml(same_out, confirmed_out.resolve().as_posix(), same_out.resolve().as_posix())
        same_yaml = (same_out / "dataset.yaml").read_text(encoding="utf-8")
        (same_out / "dataset.yaml").write_text(
            same_yaml.replace("\nval: images/val\n", "\nval: images/train\n"), encoding="utf-8")
        errors, _ = validate_dataset(same_out, holdout=holdout, check_holdout=True, mode="train")
        check(any("same directory" in e for e in errors),
              "train==val was not rejected by train validator")

        # train_detector's gate must refuse candidate and accept confirmed GT
        import importlib
        train_detector = importlib.import_module("train_detector")
        gate_refused = False
        try:
            train_detector.gate_training_data(out)
        except train_detector.GateError as exc:
            gate_refused = "validator rejected" in str(exc) or "human_confirmed" in str(exc)
        check(gate_refused, "train_detector gate did not reject the candidate dataset")
        try:
            _gate_dir, _gate_counts, gate_sha = train_detector.gate_training_data(confirmed_out)
            check(len(gate_sha) == 64, "train_detector gate did not return manifest sha256")
            check(_gate_counts.get("mode") == "train", "train_detector gate did not run validator in train mode")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"train_detector gate rejected a valid confirmed GT fixture: {exc}")

        # --- non-empty output directory must be refused ------------------
        sys.path.insert(0, str(SCRIPT_DIR))
        prelabel = importlib.import_module("prelabel_dataset")
        refused = False
        try:
            prelabel.check_output_dir(out)
        except SystemExit:
            refused = True
        check(refused, "non-empty output directory was not refused")
        refused_legacy = False
        try:
            prelabel.check_output_dir(prelabel.LEGACY_OUT)
        except SystemExit:
            refused_legacy = True
        check(refused_legacy, "legacy data/detect output directory was not refused")

    return failures


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate auto-prelabel candidate manifest or human-confirmed GT manifest")
    parser.add_argument("--dataset-dir", default=None)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--mode", choices=VALID_MODES, default="candidate",
                        help="candidate = auto-prelabel guard; train = human-confirmed GT only")
    parser.add_argument("--no-holdout-check", action="store_true",
                        help="structural checks only (not for acceptance)")
    args = parser.parse_args()

    if args.self_test:
        failures = self_test()
        if failures:
            print("SELF-TEST FAILED")
            for item in failures:
                print(" -", item)
            return 1
        print("SELF-TEST OK")
        return 0

    if not args.dataset_dir:
        parser.error("--dataset-dir is required (or use --self-test)")
    out = Path(args.dataset_dir)
    holdout = None
    if not args.no_holdout_check:
        manifest_path = out / "manifest.json"
        if not manifest_path.is_file():
            print(f"FAIL: no manifest.json in {out}")
            return 1
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        root = Path(str(manifest.get("project_root", SCRIPT_DIR.parent)))
        holdout_cfg = manifest.get("holdout")
        if not isinstance(holdout_cfg, dict):
            holdout_cfg = {}
        max_distance = int(holdout_cfg.get("max_dhash_hamming", 2))
        strict_root = holdout_cfg.get("strict_v2_root") or None
        try:
            holdout = build_default_holdout_index(
                root, max_distance=max_distance, strict_v2_root=strict_root)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL: cannot build holdout index: {exc}")
            return 1
    errors, counts = validate_dataset(
        out, holdout=holdout, check_holdout=not args.no_holdout_check, mode=args.mode)
    print(json.dumps({"dataset_dir": str(out), **counts, "ok": not errors}, ensure_ascii=False))
    if errors:
        print(f"FAIL: {len(errors)} validation error(s)")
        for item in errors[:30]:
            print(" -", item)
        return 1
    if args.mode == "train":
        print("OK: human_confirmed GT + manifest + hashes + disjoint group-pure train/val + no holdout overlap")
    else:
        print("OK: manifest + hashes + disjoint group-pure train/val + no holdout overlap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

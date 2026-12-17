"""半自动预标（candidate）：用 YOLO-World 给实验室图预打框，清洗后写入带 manifest 的新目录。

2026-12-18 数据入口修复
-----------------------
旧版会直接写 ``data/detect/{images,labels}``、不清空旧文件，而且产出的
``dataset.yaml`` 里 ``train: images`` 与 ``val: images`` 是同一个目录，
同时把冻结的 test / dev 图（web_raw、synth、Commons 等）也卷进了预标池。
本版改为：

* 先建 holdout 索引（路径 / SHA256 / 64-bit dHash），命中即拒绝；
* 同一 SHA256 或 dHash 距离 ``--dup-distance`` 内的图归为一组，整组只留
  一个代表，组不能再跨 train/val；
* 只允许写入新的（或空的）版本目录，禁止覆盖非空旧目录，也禁止写旧的
  ``data/detect``；
* 产出 ``manifest.json`` / ``manifest.csv``（含 sha256、dhash64、source、
  group_id、split 等），并明确标记为自动预标 candidate，不等于人工 GT。

产出（默认 ``data/prelabel_candidates/v1``）：
  images/{train,val}/*.jpg
  labels/{train,val}/*.txt        YOLO 格式（class cx cy w h，归一化）
  qc/qc_sheet_*.jpg               抽检拼图（带框）
  manifest.json                   rich manifest（含 holdout / config / counts）
  manifest.csv                    每图一行：sha256, dhash64, source, group_id, split...
  rejected.jsonl                  被 holdout 拒绝或作为重复组员丢弃的输入
  dataset.yaml                    train / val 指向两个不同目录（candidate only）

用法：
  python scripts/prelabel_dataset.py --plan-only          # 只看过滤/分组结果
  python scripts/prelabel_dataset.py --out data/prelabel_candidates/v1 --limit 12
  python scripts/prelabel_dataset.py --out data/prelabel_candidates/v2

注意：自动预标只写 candidate，不能当作人工 ground truth 汇报指标。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT = SCRIPT_DIR.parent
sys.path.insert(0, str(PROJECT / "src"))
sys.path.insert(0, str(SCRIPT_DIR))

from prelabel_clean import clean  # noqa: E402
from prelabel_guard import (  # noqa: E402
    ANNOTATION_STATUS,
    ARTIFACT_KIND,
    assign_group_ids,
    assign_grouped_split,
    build_default_holdout_index,
    dedupe_groups,
    dhash_file,
    dhash_hex,
    make_record,
    sha256_file,
    write_candidate_manifest,
)

DEFAULT_OUT = PROJECT / "data" / "prelabel_candidates" / "v1"
LEGACY_OUT = PROJECT / "data" / "detect"
WEIGHTS = Path(r"D:\XHHinfo\relate-sandbox\weights\yolov8s-worldv2.pt")
COCO_WEIGHTS = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
SEED = 20261204

CLASSES = ["person", "goggles", "gloves", "lab coat", "reagent bottle",
           "beaker", "flask", "bunsen burner", "heating mantle", "spill"]

PROMPTS = {
    "person": ["person"],
    "goggles": ["goggles", "safety goggles", "protective eyewear"],
    "gloves": ["glove", "latex gloves", "laboratory gloves"],
    "lab coat": ["lab coat", "white coat"],
    "reagent bottle": ["reagent bottle", "chemical bottle", "bottle"],
    "beaker": ["beaker"],
    "flask": ["flask", "erlenmeyer flask", "round bottom flask"],
    "bunsen burner": ["bunsen burner", "gas burner"],
    "heating mantle": ["heating mantle", "hot plate"],
    "spill": ["spill", "puddle", "liquid on the floor"],
}


def collect_images() -> list[tuple[Path, str]]:
    """Return [(path, source)] from the editable candidate pools.

    Holdout filtering and limitation happen later: ``--limit`` must select from
    surviving, de-duplicated candidates, not from raw inputs that may all be
    excluded.
    """
    files: list[tuple[Path, str]] = []
    for sub in ("external", "web_raw", "synth"):
        folder = PROJECT / "data" / sub
        if folder.exists():
            for pattern in ("*.jpg", "*.png"):
                files += [(p, sub) for p in folder.rglob(pattern)]
    files.sort(key=lambda pair: (str(pair[0]).lower(), pair[1]))
    return files


def _relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _safe_stem(stem: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_")[:40] or "image"


def _reject_payload(path: Path, source: str, reason: str, *, rec=None,
                    match=None, extra: dict | None = None) -> dict:
    payload = {
        "stage": "holdout" if reason.startswith("holdout_") else "dedupe",
        "reason": reason,
        "source": source,
        "source_path": _relative(path),
        "sha256": rec.sha256 if rec is not None else None,
        "dhash64": rec.dhash64 if rec is not None else None,
    }
    if match is not None:
        payload["matched_holdout"] = match.source
        payload["matched_detail"] = match.detail
    if extra:
        payload.update(extra)
    return payload


def check_output_dir(path: Path) -> None:
    """Fail closed unless ``path`` is a new/empty directory (never legacy)."""
    resolved = path.resolve(strict=False)
    legacy = LEGACY_OUT.resolve(strict=False)
    if resolved == legacy:
        raise SystemExit(
            f"refusing to write legacy output directory: {path}. "
            "Use a fresh --out such as data/prelabel_candidates/v1."
        )
    if path.exists():
        if not path.is_dir():
            raise SystemExit(f"output path exists and is not a directory: {path}")
        if any(path.iterdir()):
            raise SystemExit(
                f"refusing to write non-empty output directory: {path}. "
                "Pick a new --out (for example .../v2); old artifacts are never overwritten."
            )
    # Never mix outputs into the candidate input pools.
    for sub in ("external", "web_raw", "synth"):
        src = (PROJECT / "data" / sub).resolve(strict=False)
        if resolved == src or src in resolved.parents:
            raise SystemExit(f"refusing to write inside candidate input directory: {resolved}")


def _write_rejected(out: Path, rejected: list[dict]) -> None:
    with (out / "rejected.jsonl").open("w", encoding="utf-8") as handle:
        for row in rejected:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _summarize_rejected(rejected: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rejected:
        counts[row["reason"]] = counts.get(row["reason"], 0) + 1
    return dict(sorted(counts.items()))


def _write_dataset_yaml(out: Path) -> str:
    # train and val are deliberately two different directories.
    text = "\n".join([
        "# AUTO-PRELABEL CANDIDATE ONLY — NOT HUMAN GROUND TRUTH",
        "# Generated by scripts/prelabel_dataset.py; review before any training.",
        f"path: {out.resolve().as_posix()}",
        "train: images/train",
        "val: images/val",
        "names:",
        *[f"  {i}: {c}" for i, c in enumerate(CLASSES)],
    ]) + "\n"
    (out / "dataset.yaml").write_text(text, encoding="utf-8")
    return text


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Auto-prelabel lab images into a NEW candidate directory with a leakage-guarded manifest."
    )
    parser.add_argument("--out", default=None,
                        help=f"new/empty output directory (default: {DEFAULT_OUT})")
    parser.add_argument("--limit", type=int, default=None,
                        help="limit kept candidate representatives AFTER holdout filtering and dedupe")
    parser.add_argument("--conf", type=float, default=0.18)
    parser.add_argument("--weights", default=str(WEIGHTS))
    parser.add_argument("--qc", type=int, default=12)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--val-fraction", type=float, default=0.15)
    parser.add_argument("--hash-distance", type=int, default=2,
                        help="reject candidate if its dHash Hamming distance to any holdout is <= this")
    parser.add_argument("--dup-distance", type=int, default=2,
                        help="group/merge candidates whose dHash Hamming distance is <= this")
    parser.add_argument("--plan-only", action="store_true",
                        help="build holdout index, filter/group candidates, print summary, write NOTHING")
    args = parser.parse_args()

    out = Path(args.out) if args.out else DEFAULT_OUT
    if not args.plan_only:
        check_output_dir(out)

    # ---- 1) frozen holdout index: path + SHA256 + dHash -----------------
    try:
        holdout = build_default_holdout_index(PROJECT, max_distance=args.hash_distance)
    except FileNotFoundError as exc:
        raise SystemExit(
            f"holdout index unavailable ({exc}); refusing to prelabel without leakage guard"
        )

    # ---- 2) filter candidate pool ---------------------------------------
    raw = collect_images()
    accepted = []
    dropped_holdout: list[dict] = []
    for path, source in raw:
        # path check first (cheap); hash checks follow for same-content copies.
        match = holdout.check(path=path)
        if match is not None:
            dropped_holdout.append(_reject_payload(path, source, f"holdout_{match.kind}", match=match))
            continue
        rec = make_record(path, source)
        match = holdout.check(path=path, sha256=rec.sha256, dhash=rec.dhash)
        if match is not None:
            dropped_holdout.append(
                _reject_payload(path, source, f"holdout_{match.kind}", rec=rec, match=match)
            )
            continue
        accepted.append(rec)

    # ---- 3) near-duplicate groups -> one representative -> grouped split -
    groups = assign_group_ids(accepted, dup_distance=args.dup_distance)
    kept, duplicates = dedupe_groups(accepted, groups)
    duplicates_limited = []
    if args.limit is not None:
        duplicates_limited = kept[args.limit:]
        kept = kept[:args.limit]

    rejected = list(dropped_holdout)
    for rec in duplicates:
        rejected.append(_reject_payload(
            rec.path, rec.source, "duplicate_in_group", rec=rec,
            extra={"group_id": rec.group_id, "duplicate_of_sha256": rec.duplicate_of},
        ))
    for rec in duplicates_limited:
        rejected.append(_reject_payload(
            rec.path, rec.source, "not_selected_due_to_limit", rec=rec,
            extra={"group_id": rec.group_id},
        ))

    split_error = ""
    try:
        split_counts = assign_grouped_split(kept, seed=args.seed, val_fraction=args.val_fraction)
    except ValueError as exc:
        split_error = str(exc)
        split_counts = {"train": 0, "val": 0}

    summary = {
        "artifact_kind": ARTIFACT_KIND,
        "annotation_status": ANNOTATION_STATUS,
        "is_ground_truth": False,
        "out": str(out),
        "raw_candidates": len(raw),
        "accepted_before_dedupe": len(accepted),
        "groups_before_dedupe": len(groups),
        "kept_representatives": len(kept),
        "duplicates_dropped": len(duplicates),
        "dropped_due_to_limit": len(duplicates_limited),
        "holdout_rejected": len(dropped_holdout),
        "rejected_by_reason": _summarize_rejected(rejected),
        "split_counts": split_counts,
        "split_error": split_error,
        "holdout": holdout.summary(),
    }
    if args.plan_only:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return

    if split_error:
        raise SystemExit(
            f"cannot build disjoint train/val from kept candidates: {split_error}. "
            "Nothing was written. Inspect with --plan-only or add non-duplicate candidates."
        )
    if not kept:
        raise SystemExit(
            "no candidates survived the holdout/dedupe guard; nothing was written. "
            "Do not disable the guard; add new, independently sourced candidate images instead."
        )

    # Directory was checked empty above; create it only after planning succeeded.
    out.mkdir(parents=True, exist_ok=True)
    for split in ("train", "val"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)
    (out / "qc").mkdir(parents=True, exist_ok=True)

    # ---- 4) run the detector; write candidate images + YOLO txt ----------
    from ultralytics import YOLO

    detector = YOLO(args.weights)
    detector.set_classes([p for prompts in PROMPTS.values() for p in prompts])

    person_detector = None
    if COCO_WEIGHTS.exists():
        person_detector = YOLO(str(COCO_WEIGHTS))
        print("人物框由 COCO 检测器补充")
    else:
        print("没找到 COCO 权重，人物框只用开放词表模型")

    # stable sample ids: group hash prefix + sanitised original filename
    used_ids: set[str] = set()
    sample_ids: dict[int, str] = {}
    for rec in kept:
        base = f"{rec.group_id[2:14]}_{_safe_stem(rec.path.stem)}"
        sid, suffix = base, 2
        while sid in used_ids:
            sid = f"{base}_{suffix}"
            suffix += 1
        used_ids.add(sid)
        sample_ids[id(rec)] = sid

    stats = {c: 0 for c in CLASSES}
    qc_thumbs = []
    rows: list[dict] = []
    for index, rec in enumerate(kept, 1):
        with Image.open(rec.path) as opened:
            image = opened.convert("RGB")
        width, height = image.size
        det = detector(image, conf=args.conf, verbose=False)[0]

        raw_boxes = []
        for box in det.boxes:
            label = det.names[int(box.cls)]
            canon = next((cls for cls, prompts in PROMPTS.items() if label in prompts), None)
            if canon is None:
                continue
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            raw_boxes.append((x1, y1, x2, y2, float(box.conf), canon))

        # 人物交给 COCO 检测器补：开放词表模型在合成图上会漏人，
        # 而人是头部复核的入口，漏了后面全白搭。
        if person_detector is not None:
            for box in person_detector(image, conf=0.25, verbose=False, classes=[0])[0].boxes:
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
                raw_boxes.append((x1, y1, x2, y2, float(box.conf) + 0.2, "person"))

        lines = []
        for x1, y1, x2, y2, _score, canon in clean(raw_boxes, width, height):
            w, h = (x2 - x1) / width, (y2 - y1) / height
            lines.append(f"{CLASSES.index(canon)} {(x1 + x2) / 2 / width:.6f} "
                         f"{(y1 + y2) / 2 / height:.6f} {w:.6f} {h:.6f}")
            stats[canon] += 1

        sid = sample_ids[id(rec)]
        split = rec.split
        image_rel = f"images/{split}/{sid}.jpg"
        label_rel = f"labels/{split}/{sid}.txt"
        image.save(out / image_rel, quality=95)
        (out / label_rel).write_text("\n".join(lines), encoding="utf-8")

        # Read back what was actually written: manifest hashes describe output.
        final_sha = sha256_file(out / image_rel)
        final_dh = dhash_file(out / image_rel)
        final_match = holdout.check(sha256=final_sha, dhash=final_dh)
        if final_match is not None:
            raise SystemExit(
                f"post-save holdout hit for {sid}: {final_match.kind} ({final_match.source}); "
                "output directory is incomplete and must not be used. Choose a new --out after investigation."
            )

        rows.append({
            "sample_id": sid,
            "split": split,
            "annotation_status": ANNOTATION_STATUS,
            "is_ground_truth": False,
            "source": rec.source,
            "source_path": _relative(rec.path),
            "group_id": rec.group_id,
            "sha256": final_sha,
            "dhash64": dhash_hex(final_dh),
            "source_sha256": rec.sha256,
            "source_dhash64": rec.dhash64,
            "image_path": image_rel,
            "label_path": label_rel,
            "label_sha256": sha256_file(out / label_rel),
            "num_boxes": len(lines),
            "width": width,
            "height": height,
        })

        if index <= args.qc:
            thumb = image.copy()
            thumb.thumbnail((480, 480))
            draw = ImageDraw.Draw(thumb)
            for line in lines:
                cls, cx, cy, w, h = line.split()
                cx, cy = float(cx) * thumb.width, float(cy) * thumb.height
                w, h = float(w) * thumb.width, float(h) * thumb.height
                draw.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                               outline="red", width=2)
                draw.text((max(0, cx - w / 2 + 2), max(0, cy - h / 2 + 2)),
                          CLASSES[int(cls)][:12], fill="yellow")
            qc_thumbs.append(thumb)

    for sheet in range(0, len(qc_thumbs), 12):
        grid = Image.new("RGB", (480 * 3, 480 * 4), "black")
        for i, thumb in enumerate(qc_thumbs[sheet:sheet + 12]):
            grid.paste(thumb, (480 * (i % 3), 480 * (i // 3)))
        grid.save(out / "qc" / f"qc_sheet_{sheet // 12 + 1}.jpg", quality=88)

    dataset_yaml = _write_dataset_yaml(out)
    _write_rejected(out, rejected)

    manifest = {
        "schema_version": "2.0",
        "artifact_kind": ARTIFACT_KIND,
        "annotation_status": ANNOTATION_STATUS,
        "is_ground_truth": False,
        "human_verified": False,
        "warning": (
            "自动预标 candidate，不是人工 GT；只能作为弱标签/半监督候选，"
            "不得作为人工标注指标或真实检出率口径。训练前必须人工复核。"
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project_root": str(PROJECT),
        "out_dir": str(out.resolve()),
        "generator": "scripts/prelabel_dataset.py",
        "classes": CLASSES,
        "config": {
            "out": str(out),
            "conf": args.conf,
            "weights": args.weights,
            "coco_person_weights": str(COCO_WEIGHTS) if person_detector is not None else None,
            "qc": args.qc,
            "seed": args.seed,
            "val_fraction": args.val_fraction,
            "holdout_dhash_hamming": args.hash_distance,
            "duplicate_dhash_hamming": args.dup_distance,
            "limit": args.limit,
        },
        "holdout": holdout.summary(),
        "input_pool": {"raw_candidates": len(raw), "directories": ["data/external", "data/web_raw", "data/synth"]},
        "split_policy": {
            "unit": "group_id (same SHA256 or dHash Hamming <= duplicate threshold)",
            "train": "images/train",
            "val": "images/val",
            "same_directory": False,
            "group_ids_disjoint": True,
        },
        "dedupe_policy": "one representative per group; other members are in rejected.jsonl",
        "counts": {
            "raw_candidates": len(raw),
            "accepted_before_dedupe": len(accepted),
            "groups_before_dedupe": len(groups),
            "kept_representatives": len(kept),
            "train": split_counts["train"],
            "val": split_counts["val"],
            "duplicates_dropped": len(duplicates),
            "dropped_due_to_limit": len(duplicates_limited),
            "holdout_rejected": len(dropped_holdout),
        },
        "rejected_by_reason": _summarize_rejected(rejected),
        "box_counts": stats,
        "dataset_yaml_sha256": hashlib.sha256(dataset_yaml.encode("utf-8")).hexdigest(),
        "manifest_csv": "manifest.csv",
        "rejected_jsonl": "rejected.jsonl",
    }
    write_candidate_manifest(out, manifest, rows)

    print(json.dumps({
        "out": str(out),
        "kept": len(kept),
        "split_counts": split_counts,
        "holdout_rejected": len(dropped_holdout),
        "duplicates_dropped": len(duplicates),
        "dropped_due_to_limit": len(duplicates_limited),
        "annotation_status": ANNOTATION_STATUS,
        "manifest": str(out / "manifest.json"),
    }, ensure_ascii=False, indent=2))
if __name__ == "__main__":
    main()

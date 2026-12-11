#!/usr/bin/env python3
"""Mine YOLO hard samples from the validation split only.

The script runs the promoted YOLO and the previous YOLO on val, computes val-only
AP@50, selects low-confidence/conflicting/missed/generic-vessel/duplicate cases,
and writes a review manifest plus annotated contact sheets. Test images are never
read for inference or added to the candidate set.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v3_balanced\data.yaml")
DEFAULT_WEIGHTS = PROJECT_ROOT / "models" / "lab_items_yolo.pt"
DEFAULT_COMPARE_WEIGHTS = Path(
    r"D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26n\weights\best.pt"
)
DEFAULT_SUMMARY = PROJECT_ROOT / "reports" / "lab_yolo_final" / "summary.json"
DEFAULT_OUT = PROJECT_ROOT / "reports" / "hard_samples"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
GENERIC_VESSEL_LABELS = {"vessel", "generic vessel", "generic_vessel"}
FOCUS_CLASSES = {
    "sand_core_funnel",
    "narrow_mouth_bottle",
    "pear_shaped_separatory_funnel",
    "spatula",
}
REASON_WEIGHTS = {
    "missed_detection": 6,
    "cross_model_conflict": 5,
    "generic_vessel_conflict": 5,
    "duplicate_box": 4,
    "low_iou_match": 3,
    "low_confidence": 2,
    "low_ap_class": 3,
}
CLASS_WEIGHTS = {
    "sand_core_funnel": 12,
    "narrow_mouth_bottle": 9,
    "pear_shaped_separatory_funnel": 9,
    "spatula": 9,
    "vessel": 2,
}
PRIORITY_ORDER = {"P0": 0, "P1": 1, "P2": 2}


def _json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _norm_label(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


def _is_generic(label: str) -> bool:
    return _norm_label(label) in GENERIC_VESSEL_LABELS


def _iou(a: Iterable[float], b: Iterable[float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    inter = max(0.0, min(ax2, bx2) - max(ax1, bx1)) * max(
        0.0, min(ay2, by2) - max(ay1, by1)
    )
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _round_box(box: Iterable[float]) -> list[float]:
    return [round(float(value), 1) for value in box]


def _resolve_dataset(data_yaml: Path) -> tuple[Path, list[str], dict[str, Path]]:
    import yaml

    payload = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    root = Path(payload.get("path", "."))
    if not root.is_absolute():
        candidates = [data_yaml.parent / root, data_yaml.parent]
        root = next(
            (candidate for candidate in candidates if (candidate / "images" / "val").is_dir()),
            candidates[0],
        )
    root = root.resolve()
    raw_names = payload.get("names", [])
    if isinstance(raw_names, dict):
        names = [str(raw_names[index]) for index in range(len(raw_names))]
    else:
        names = [str(name) for name in raw_names]
    splits: dict[str, Path] = {}
    for split in ("train", "val", "test"):
        value = payload.get(split)
        if value:
            path = Path(value)
            splits[split] = (path if path.is_absolute() else root / path).resolve()
    return root, names, splits


def _list_images(directory: Path) -> list[Path]:
    return sorted(
        path.resolve()
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTS
    )


def _load_ground_truth(
    label_path: Path, width: int, height: int, names: list[str]
) -> list[dict[str, Any]]:
    if not label_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(
        label_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        parts = line.split()
        if len(parts) < 5:
            continue
        try:
            class_id = int(parts[0])
            x, y, w, h = (float(value) for value in parts[1:5])
        except ValueError:
            continue
        if not 0 <= class_id < len(names) or not all(
            math.isfinite(value) for value in (x, y, w, h)
        ):
            continue
        if w <= 0 or h <= 0:
            continue
        box = [
            max(0.0, (x - w / 2) * width),
            max(0.0, (y - h / 2) * height),
            min(float(width), (x + w / 2) * width),
            min(float(height), (y + h / 2) * height),
        ]
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        rows.append(
            {
                "class_id": class_id,
                "class": names[class_id],
                "bbox_xyxy": _round_box(box),
                "source_line": line_number,
            }
        )
    return rows


def _predict_split(
    model: Any,
    images: list[Path],
    *,
    label: str,
    conf: float,
    imgsz: int,
    device: str,
    batch_size: int,
    nms_iou: float,
) -> tuple[dict[Path, list[dict[str, Any]]], dict[Path, tuple[int, int]]]:
    predictions: dict[Path, list[dict[str, Any]]] = {}
    sizes: dict[Path, tuple[int, int]] = {}
    started = time.monotonic()
    for start in range(0, len(images), batch_size):
        batch = images[start : start + batch_size]
        results = model.predict(
            [str(path) for path in batch],
            conf=conf,
            iou=nms_iou,
            imgsz=imgsz,
            device=device,
            batch=len(batch),
            max_det=300,
            verbose=False,
        )
        for result in results:
            path = Path(result.path).resolve()
            height, width = (int(value) for value in result.orig_shape)
            sizes[path] = (height, width)
            rows: list[dict[str, Any]] = []
            result_names = getattr(result, "names", {}) or {}
            for box in getattr(result, "boxes", []) or []:
                try:
                    class_id = int(box.cls[0])
                    confidence = float(box.conf[0])
                    xyxy = [float(value) for value in box.xyxy[0].tolist()]
                except Exception:
                    continue
                if len(xyxy) != 4 or not all(math.isfinite(value) for value in xyxy):
                    continue
                if xyxy[2] <= xyxy[0] or xyxy[3] <= xyxy[1]:
                    continue
                rows.append(
                    {
                        "class_id": class_id,
                        "class": str(result_names.get(class_id, class_id)),
                        "confidence": round(confidence, 4),
                        "bbox_xyxy": _round_box(xyxy),
                    }
                )
            predictions[path] = rows
        done = min(start + batch_size, len(images))
        if done % 200 == 0 or done == len(images):
            elapsed = time.monotonic() - started
            print(
                f"[{label}] {done}/{len(images)} images, {elapsed:.1f}s",
                flush=True,
            )
    return predictions, sizes


def _compute_val_ap50(
    images: list[Path],
    ground_truth: dict[Path, list[dict[str, Any]]],
    predictions: dict[Path, list[dict[str, Any]]],
    names: list[str],
) -> dict[str, float | None]:
    """Compute all-point AP@50 from val predictions, without touching test."""
    aps: dict[str, float | None] = {}
    for class_id, class_name in enumerate(names):
        gt_objects: list[list[Any]] = []
        detections: list[tuple[float, int, list[float]]] = []
        for image_index, image in enumerate(images):
            for gt in ground_truth[image]:
                if gt["class_id"] == class_id:
                    gt_objects.append([image_index, gt["bbox_xyxy"], False])
            for detection in predictions[image]:
                if detection["class_id"] == class_id:
                    detections.append(
                        (
                            detection["confidence"],
                            image_index,
                            detection["bbox_xyxy"],
                        )
                    )
        if not gt_objects:
            aps[class_name] = None
            continue
        detections.sort(key=lambda row: row[0], reverse=True)
        true_positives: list[int] = []
        false_positives: list[int] = []
        for _, image_index, box in detections:
            best_index = -1
            best_iou = 0.0
            for index, (gt_image, gt_box, used) in enumerate(gt_objects):
                if used or gt_image != image_index:
                    continue
                value = _iou(box, gt_box)
                if value > best_iou:
                    best_iou = value
                    best_index = index
            if best_iou >= 0.5 and best_index >= 0:
                gt_objects[best_index][2] = True
                true_positives.append(1)
                false_positives.append(0)
            else:
                true_positives.append(0)
                false_positives.append(1)
        cumulative_tp = 0
        cumulative_fp = 0
        previous_recall = 0.0
        ap = 0.0
        for tp, fp in zip(true_positives, false_positives):
            cumulative_tp += tp
            cumulative_fp += fp
            recall = cumulative_tp / len(gt_objects)
            precision = cumulative_tp / max(1, cumulative_tp + cumulative_fp)
            ap += (recall - previous_recall) * precision
            previous_recall = recall
        aps[class_name] = round(ap, 6)
    return aps


def _suggestions(reasons: set[str], classes: set[str]) -> list[str]:
    suggestions: list[str] = []
    ordered_classes = sorted(classes)
    class_text = ", ".join(ordered_classes[:4])
    if "missed_detection" in reasons:
        suggestions.append(
            f"Review existing {class_text} boxes; add missing/occluded instances and verify box boundaries."
        )
    if "low_iou_match" in reasons:
        suggestions.append(
            f"Check localization of {class_text}; tighten boxes and include partial/oblique views."
        )
    if "low_confidence" in reasons:
        suggestions.append(
            f"Adjudicate borderline {class_text} predictions and label visually similar negatives."
        )
    if "cross_model_conflict" in reasons:
        suggestions.append(
            f"Manually resolve model disagreement for {class_text}; add side-by-side confusing-class examples."
        )
    if "generic_vessel_conflict" in reasons:
        suggestions.append(
            "Replace generic vessel with the specific class where identifiable; remove overlapping generic boxes."
        )
    if "duplicate_box" in reasons:
        suggestions.append("Remove duplicate boxes and enforce one box per physical object.")
    if "low_ap_class" in reasons:
        suggestions.append(
            f"Collect more {class_text} images with varied scale, angle, lighting and background."
        )
    return suggestions[:8]


def _build_candidates(
    images: list[Path],
    dataset_root: Path,
    ground_truth: dict[Path, list[dict[str, Any]]],
    current: dict[Path, list[dict[str, Any]]],
    previous: dict[Path, list[dict[str, Any]]],
    val_ap50: dict[str, float | None],
    names: list[str],
    args: argparse.Namespace,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    class_order = {name: index for index, name in enumerate(names)}
    for image in images:
        gt_rows = ground_truth[image]
        current_rows = current[image]
        previous_rows = previous[image]
        issues: list[dict[str, Any]] = []

        def add_issue(
            reason: str,
            class_name: str,
            *,
            confidence: float | None = None,
            bbox: list[float] | None = None,
            **details: Any,
        ) -> None:
            issue: dict[str, Any] = {"reason": reason, "class": class_name}
            if confidence is not None:
                issue["confidence"] = round(float(confidence), 4)
            if bbox is not None:
                issue["bbox_xyxy"] = _round_box(bbox)
            issue.update(details)
            issues.append(issue)

        for detection in current_rows:
            if detection["confidence"] < args.low_conf:
                add_issue(
                    "low_confidence",
                    detection["class"],
                    confidence=detection["confidence"],
                    bbox=detection["bbox_xyxy"],
                    runtime_threshold=args.low_conf,
                )

        for gt in gt_rows:
            matches = [
                (_iou(gt["bbox_xyxy"], detection["bbox_xyxy"]), detection)
                for detection in current_rows
                if detection["class"] == gt["class"]
            ]
            best_iou, best_detection = max(matches, key=lambda row: row[0], default=(0.0, None))
            if best_iou < args.match_iou:
                add_issue(
                    "missed_detection",
                    gt["class"],
                    bbox=gt["bbox_xyxy"],
                    best_iou=round(best_iou, 4),
                    ground_truth_line=gt["source_line"],
                )
            elif best_iou < 0.5 and best_detection is not None:
                add_issue(
                    "low_iou_match",
                    gt["class"],
                    confidence=best_detection["confidence"],
                    bbox=best_detection["bbox_xyxy"],
                    ground_truth_bbox=_round_box(gt["bbox_xyxy"]),
                    best_iou=round(best_iou, 4),
                )

        for detection in current_rows:
            if not previous_rows:
                continue
            best_iou, comparison = max(
                ((_iou(detection["bbox_xyxy"], row["bbox_xyxy"]), row) for row in previous_rows),
                key=lambda row: row[0],
            )
            if (
                comparison is not None
                and best_iou >= args.conflict_iou
                and comparison["class"] != detection["class"]
                and comparison["confidence"] >= 0.10
            ):
                add_issue(
                    "cross_model_conflict",
                    detection["class"],
                    confidence=detection["confidence"],
                    bbox=detection["bbox_xyxy"],
                    comparison_class=comparison["class"],
                    comparison_confidence=comparison["confidence"],
                    comparison_bbox=_round_box(comparison["bbox_xyxy"]),
                    iou=round(best_iou, 4),
                )

        for comparison in previous_rows:
            if comparison["confidence"] < 0.15:
                continue
            same_class = [
                _iou(comparison["bbox_xyxy"], detection["bbox_xyxy"])
                for detection in current_rows
                if detection["class"] == comparison["class"]
            ]
            if same_class and max(same_class) >= args.match_iou:
                continue
            best_iou, current_match = max(
                (
                    (_iou(comparison["bbox_xyxy"], detection["bbox_xyxy"]), detection)
                    for detection in current_rows
                ),
                key=lambda row: row[0],
                default=(0.0, None),
            )
            comparison_ap = val_ap50.get(comparison["class"])
            is_weak = comparison["class"] in FOCUS_CLASSES or (
                comparison_ap is not None and comparison_ap < args.low_ap
            )
            if not is_weak:
                continue
            if current_match is not None and best_iou >= args.conflict_iou:
                add_issue(
                    "cross_model_conflict",
                    comparison["class"],
                    confidence=comparison["confidence"],
                    bbox=comparison["bbox_xyxy"],
                    current_class=current_match["class"],
                    current_confidence=current_match["confidence"],
                    current_bbox=_round_box(current_match["bbox_xyxy"]),
                    iou=round(best_iou, 4),
                )
            elif current_match is None or best_iou < 0.20:
                add_issue(
                    "cross_model_conflict",
                    comparison["class"],
                    confidence=comparison["confidence"],
                    bbox=comparison["bbox_xyxy"],
                    current_class=None,
                    note="previous model only",
                )

        for generic in (row for row in current_rows if _is_generic(row["class"])):
            conflicts: list[dict[str, Any]] = []
            for detection in current_rows:
                value = _iou(generic["bbox_xyxy"], detection["bbox_xyxy"])
                if not _is_generic(detection["class"]) and value >= args.conflict_iou:
                    conflicts.append(
                        {
                            "source": "current",
                            "class": detection["class"],
                            "confidence": detection["confidence"],
                            "bbox_xyxy": _round_box(detection["bbox_xyxy"]),
                            "iou": round(value, 4),
                        }
                    )
            for comparison in previous_rows:
                value = _iou(generic["bbox_xyxy"], comparison["bbox_xyxy"])
                if (
                    not _is_generic(comparison["class"])
                    and value >= args.conflict_iou
                    and comparison["confidence"] >= 0.10
                ):
                    conflicts.append(
                        {
                            "source": "previous",
                            "class": comparison["class"],
                            "confidence": comparison["confidence"],
                            "bbox_xyxy": _round_box(comparison["bbox_xyxy"]),
                            "iou": round(value, 4),
                        }
                    )
            for gt in gt_rows:
                value = _iou(generic["bbox_xyxy"], gt["bbox_xyxy"])
                if not _is_generic(gt["class"]) and value >= args.match_iou:
                    conflicts.append(
                        {
                            "source": "ground_truth",
                            "class": gt["class"],
                            "bbox_xyxy": _round_box(gt["bbox_xyxy"]),
                            "iou": round(value, 4),
                        }
                    )
            if conflicts:
                add_issue(
                    "generic_vessel_conflict",
                    generic["class"],
                    confidence=generic["confidence"],
                    bbox=generic["bbox_xyxy"],
                    conflicts=conflicts[:4],
                )

        for index, detection in enumerate(current_rows):
            for comparison in current_rows[index + 1 :]:
                value = _iou(detection["bbox_xyxy"], comparison["bbox_xyxy"])
                if detection["class"] != comparison["class"] or value < args.duplicate_iou:
                    continue
                lower = detection if detection["confidence"] <= comparison["confidence"] else comparison
                higher = comparison if lower is detection else detection
                add_issue(
                    "duplicate_box",
                    lower["class"],
                    confidence=lower["confidence"],
                    bbox=lower["bbox_xyxy"],
                    duplicate_of={
                        "confidence": higher["confidence"],
                        "bbox_xyxy": _round_box(higher["bbox_xyxy"]),
                    },
                    iou=round(value, 4),
                )

        focus_gt = {gt["class"] for gt in gt_rows if gt["class"] in FOCUS_CLASSES}
        if not issues and not focus_gt:
            continue
        involved_classes = {gt["class"] for gt in gt_rows} | {
            detection["class"] for detection in current_rows
        }
        for class_name in sorted(involved_classes):
            ap = val_ap50.get(class_name)
            if class_name in FOCUS_CLASSES or (ap is not None and ap < args.low_ap):
                add_issue("low_ap_class", class_name, val_ap50=ap, focus=class_name in FOCUS_CLASSES)

        reasons = {issue["reason"] for issue in issues}
        issue_counts = Counter(issue["reason"] for issue in issues)
        classes = {issue["class"] for issue in issues} | {gt["class"] for gt in gt_rows}
        relevant_current = [
            detection for detection in current_rows if detection["class"] in classes
        ]
        relevant_previous = [
            detection for detection in previous_rows if detection["class"] in classes
        ]
        confidence = max(
            [detection["confidence"] for detection in relevant_current]
            + [detection["confidence"] for detection in relevant_previous]
            + [0.0]
        )
        if any(class_name in FOCUS_CLASSES for class_name in classes):
            priority = "P0"
        elif reasons & {"cross_model_conflict", "generic_vessel_conflict", "missed_detection"}:
            priority = "P1"
        else:
            priority = "P2"
        score = sum(REASON_WEIGHTS.get(reason, 1) for reason in reasons)
        score += sum(CLASS_WEIGHTS.get(class_name, 0) for class_name in classes)
        score += len(issues)
        candidates.append(
            {
                "image": image.relative_to(dataset_root).as_posix(),
                "image_path": str(image),
                "split": "val",
                "training_candidate": True,
                "requires_manual_review": True,
                "classes": sorted(classes, key=lambda name: class_order.get(name, 999)),
                "confidence": round(confidence, 4),
                "priority": priority,
                "score": score,
                "reasons": sorted(reasons),
                "issue_counts": dict(issue_counts),
                "issue_total": len(issues),
                "issues": issues,
                "ground_truth": gt_rows,
                "current_detections": current_rows,
                "previous_detections": previous_rows,
                "suggested_annotations": _suggestions(reasons, classes),
            }
        )
    return candidates


def _select_candidates(
    candidates: list[dict[str, Any]], max_items: int
) -> list[dict[str, Any]]:
    ranked = sorted(candidates, key=lambda item: (-item["score"], item["image"]))
    selected: list[dict[str, Any]] = []
    selected_images: set[str] = set()

    def add(item: dict[str, Any]) -> None:
        if len(selected) >= max_items or item["image"] in selected_images:
            return
        selected.append(item)
        selected_images.add(item["image"])

    focus_taken = 0
    for item in ranked:
        if set(item["classes"]) & FOCUS_CLASSES:
            add(item)
            focus_taken += 1
            if focus_taken >= 120 or len(selected) >= max_items:
                break
    for reason, quota in (
        ("generic_vessel_conflict", 40),
        ("cross_model_conflict", 40),
        ("missed_detection", 40),
        ("low_confidence", 40),
        ("duplicate_box", 20),
        ("low_iou_match", 20),
    ):
        taken = 0
        for item in ranked:
            if reason in item["reasons"]:
                add(item)
                taken += 1
                if taken >= quota or len(selected) >= max_items:
                    break
    for item in ranked:
        if len(selected) >= max_items:
            break
        add(item)
    selected.sort(
        key=lambda item: (
            PRIORITY_ORDER[item["priority"]],
            -item["score"],
            item["image"],
        )
    )
    for index, item in enumerate(selected, start=1):
        item["id"] = f"HS{index:04d}"
    return selected


def _count_labels(label_dir: Path, names: list[str]) -> tuple[Counter, Counter]:
    instances: Counter = Counter()
    images: Counter = Counter()
    if not label_dir.is_dir():
        return instances, images
    for label_path in label_dir.glob("*.txt"):
        seen: set[int] = set()
        for line in label_path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if not parts:
                continue
            try:
                class_id = int(parts[0])
            except ValueError:
                continue
            if not 0 <= class_id < len(names):
                continue
            instances[class_id] += 1
            seen.add(class_id)
        for class_id in seen:
            images[class_id] += 1
    return instances, images


def _make_data_plan(
    names: list[str],
    train_images: Counter,
    val_ap50: dict[str, float | None],
    selected: list[dict[str, Any]],
) -> dict[str, Any]:
    selected_by_class: Counter = Counter()
    generic_conflicts = 0
    for item in selected:
        selected_by_class.update(set(item["classes"]))
        generic_conflicts += sum(
            issue["reason"] == "generic_vessel_conflict" for issue in item["issues"]
        )
    policy = {
        "sand_core_funnel": (
            "P0",
            120,
            "User-flagged weakest class with a small training pool; prioritize real sand-core funnel variants.",
        ),
        "narrow_mouth_bottle": (
            "P0",
            80,
            "Low AP and frequent bottle/vessel confusion; add narrow-neck and label-obscured views.",
        ),
        "pear_shaped_separatory_funnel": (
            "P0",
            80,
            "Confused with separatory_funnel; add pear-body, stopcock and oblique examples.",
        ),
        "spatula": (
            "P0",
            100,
            "Thin/small object with few training images; add varied scale, orientation and backgrounds.",
        ),
        "vessel": (
            "P0",
            0,
            "Generic vessel is over-represented; do not add more generic labels. Audit and relabel conflicts.",
        ),
        "culture_dish": (
            "P1",
            60,
            "Secondary low-AP class; add stacks, empty/filled dishes and translucent edges.",
        ),
        "centrifuge_tube": (
            "P1",
            50,
            "Poor localization/AP; add racks, tilted tubes and small-scale examples.",
        ),
        "dropper": (
            "P2",
            30,
            "Add dropper/pipette confusers and bulb/no-bulb variants.",
        ),
        "volumetric_flask": (
            "P2",
            20,
            "Add narrow-neck and partial-occlusion hard examples rather than more generic scenes.",
        ),
        "screw_top_glass_bottle": (
            "P2",
            20,
            "Add cap/body confusers and reagent-bottle lookalikes.",
        ),
        "beaker": (
            "P2",
            20,
            "Add pouring marks, transparency and vessel-confusion hard negatives.",
        ),
    }
    rows: list[dict[str, Any]] = []
    for class_name in names:
        if class_name not in policy:
            continue
        priority, recommended, rationale = policy[class_name]
        class_id = names.index(class_name)
        rows.append(
            {
                "class": class_name,
                "priority": priority,
                "val_ap50": val_ap50.get(class_name),
                "train_images": int(train_images[class_id]),
                "selected_hard_images": int(selected_by_class[class_name]),
                "recommended_new_images": recommended,
                "recommended_label_audits": max(200, generic_conflicts)
                if class_name == "vessel"
                else int(selected_by_class[class_name]),
                "rationale": rationale,
            }
        )
    rows.sort(key=lambda row: (PRIORITY_ORDER[row["priority"]], row["val_ap50"] if row["val_ap50"] is not None else 1.0, row["class"]))
    return {
        "test_images_used": False,
        "total_recommended_new_images": sum(row["recommended_new_images"] for row in rows),
        "total_recommended_label_audits": sum(row["recommended_label_audits"] for row in rows),
        "classes": rows,
    }


def _make_class_stats(
    names: list[str],
    train_instances: Counter,
    train_images: Counter,
    val_instances: Counter,
    val_images: Counter,
    val_ap50: dict[str, float | None],
    candidates: list[dict[str, Any]],
    selected: list[dict[str, Any]],
    plan: dict[str, Any],
) -> list[dict[str, Any]]:
    plan_by_class = {row["class"]: row for row in plan["classes"]}
    scanned_issues: dict[str, Counter] = defaultdict(Counter)
    selected_issues: dict[str, Counter] = defaultdict(Counter)
    selected_images: Counter = Counter()
    for item in candidates:
        for issue in item["issues"]:
            scanned_issues[issue["class"]][issue["reason"]] += 1
    for item in selected:
        selected_images.update(set(item["classes"]))
        for issue in item["issues"]:
            selected_issues[issue["class"]][issue["reason"]] += 1
    rows: list[dict[str, Any]] = []
    for class_id, class_name in enumerate(names):
        plan_row = plan_by_class.get(class_name, {})
        rows.append(
            {
                "class": class_name,
                "train_instances": int(train_instances[class_id]),
                "train_images": int(train_images[class_id]),
                "val_instances": int(val_instances[class_id]),
                "val_images": int(val_images[class_id]),
                "val_ap50": val_ap50.get(class_name),
                "scanned_issue_counts": dict(scanned_issues[class_name]),
                "selected_hard_images": int(selected_images[class_name]),
                "selected_issue_counts": dict(selected_issues[class_name]),
                "priority": plan_row.get("priority"),
                "recommended_new_images": plan_row.get("recommended_new_images", 0),
            }
        )
    return rows


def _load_font(size: int, bold: bool = False) -> Any:
    from PIL import ImageFont

    for name in ("arialbd.ttf" if bold else "arial.ttf", "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _make_contact_sheets(
    selected: list[dict[str, Any]], out: Path, args: argparse.Namespace
) -> tuple[int, dict[str, Any]]:
    from PIL import Image, ImageDraw

    sheet_dir = out / "contact_sheets"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    for stale in sheet_dir.glob("page_*.png"):
        stale.unlink()
    per_page = args.sheet_cols * args.sheet_rows
    thumb_w = args.thumb
    image_h = int(thumb_w * 0.75)
    header_h = 66
    legend_h = 34
    cell_h = header_h + image_h
    font = _load_font(13)
    small = _load_font(11)
    bold = _load_font(15, bold=True)
    colors = {
        "ground_truth": (0, 220, 255),
        "previous": (255, 165, 0),
        "current": (50, 220, 90),
    }
    priority_colors = {"P0": (150, 35, 45), "P1": (35, 75, 140), "P2": (55, 55, 65)}
    index: dict[str, Any] = {}
    page_count = 0
    for page_start in range(0, len(selected), per_page):
        page_items = selected[page_start : page_start + per_page]
        page_count += 1
        sheet = Image.new(
            "RGB",
            (thumb_w * args.sheet_cols, legend_h + cell_h * args.sheet_rows),
            (248, 248, 250),
        )
        draw = ImageDraw.Draw(sheet)
        draw.rectangle([0, 0, sheet.width, legend_h], fill=(28, 32, 40))
        draw.text(
            (10, 9),
            f"Page {page_count}  |  cyan=GT  orange=previous YOLO  green=current YOLO",
            font=font,
            fill=(255, 255, 255),
        )
        page_index: list[str] = []
        for cell_index, item in enumerate(page_items):
            row, col = divmod(cell_index, args.sheet_cols)
            x0 = col * thumb_w
            y0 = legend_h + row * cell_h
            draw.rectangle(
                [x0, y0, x0 + thumb_w - 1, y0 + header_h - 1],
                fill=priority_colors[item["priority"]],
            )
            title = f"{item['id']} {item['priority']}  {Path(item['image']).name}"
            draw.text((x0 + 6, y0 + 5), title[:58], font=bold, fill=(255, 255, 255))
            reason_text = ", ".join(item["reasons"])
            draw.text((x0 + 6, y0 + 27), reason_text[:72], font=small, fill=(255, 255, 255))
            class_text = ", ".join(item["classes"])
            draw.text((x0 + 6, y0 + 45), class_text[:72], font=small, fill=(235, 235, 235))
            try:
                with Image.open(item["image_path"]) as source:
                    image = source.convert("RGB")
            except Exception as exc:
                image = Image.new("RGB", (thumb_w, image_h), (230, 230, 230))
                ImageDraw.Draw(image).text((8, 8), f"IMAGE ERROR: {exc}", font=small, fill="red")
            scale = min((thumb_w - 12) / image.width, (image_h - 10) / image.height)
            resized = image.resize(
                (max(1, int(image.width * scale)), max(1, int(image.height * scale)))
            )
            paste_x = x0 + (thumb_w - resized.width) // 2
            paste_y = y0 + header_h + (image_h - resized.height) // 2
            sheet.paste(resized, (paste_x, paste_y))
            draw = ImageDraw.Draw(sheet)

            def draw_box(box: list[float], color: tuple[int, int, int], text: str) -> None:
                x1 = paste_x + box[0] * scale
                y1 = paste_y + box[1] * scale
                x2 = paste_x + box[2] * scale
                y2 = paste_y + box[3] * scale
                draw.rectangle([x1, y1, x2, y2], outline=color, width=2)
                if text:
                    draw.text((x1 + 2, max(y0 + header_h, y1 - 13)), text[:42], font=small, fill=color)

            for gt in item["ground_truth"]:
                draw_box(gt["bbox_xyxy"], colors["ground_truth"], gt["class"])
            for detection in sorted(
                item["previous_detections"], key=lambda row: row["confidence"], reverse=True
            )[:10]:
                draw_box(
                    detection["bbox_xyxy"],
                    colors["previous"],
                    f"{detection['class']} {detection['confidence']:.2f}",
                )
            for detection in sorted(
                item["current_detections"], key=lambda row: row["confidence"], reverse=True
            )[:10]:
                draw_box(
                    detection["bbox_xyxy"],
                    colors["current"],
                    f"{detection['class']} {detection['confidence']:.2f}",
                )
            draw.rectangle(
                [x0, y0, x0 + thumb_w - 1, y0 + cell_h - 1],
                outline=(190, 190, 198),
                width=1,
            )
            item["contact_sheet"] = f"contact_sheets/page_{page_count:03d}.png"
            item["contact_sheet_cell"] = cell_index + 1
            page_index.append(item["id"])
        sheet_path = sheet_dir / f"page_{page_count:03d}.png"
        sheet.save(sheet_path, "PNG")
        index[f"page_{page_count:03d}.png"] = page_index
    _json_write(out / "contact_sheet_index.json", index)
    return page_count, index


def _manifest_item(item: dict[str, Any]) -> dict[str, Any]:
    issues_by_reason: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for issue in item["issues"]:
        if len(issues_by_reason[issue["reason"]]) < 8:
            issues_by_reason[issue["reason"]].append(issue)
    output = dict(item)
    output["issues"] = [
        issue for reason in sorted(issues_by_reason) for issue in issues_by_reason[reason]
    ]
    output["current_detections"] = sorted(
        item["current_detections"], key=lambda row: row["confidence"], reverse=True
    )[:20]
    output["previous_detections"] = sorted(
        item["previous_detections"], key=lambda row: row["confidence"], reverse=True
    )[:20]
    output["ground_truth"] = item["ground_truth"][:30]
    output["full_evidence"] = "val_predictions.jsonl"
    return output


def _write_summary_md(
    out: Path,
    manifest: dict[str, Any],
    class_stats: list[dict[str, Any]],
    plan: dict[str, Any],
    page_count: int,
) -> None:
    stats_by_class = {row["class"]: row for row in class_stats}
    lines = [
        "# YOLO hard-sample mining",
        "",
        "## Scope",
        "",
        f"- Split scanned: **val only** ({manifest['counts']['val_images']} images).",
        f"- Test images scanned or added as candidates: **{manifest['counts']['test_images_in_candidates']}**.",
        f"- Candidate images before cap: **{manifest['counts']['candidate_images_before_cap']}**.",
        f"- Selected hard samples: **{manifest['counts']['selected_hard_samples']}**.",
        f"- Contact-sheet pages: **{page_count}**.",
        "- Low-AP priority is computed from val predictions; test metrics are not used for image selection.",
        "",
        "## Selected issue counts",
        "",
        "| Reason | Count |",
        "| --- | ---: |",
    ]
    lines.extend(
        f"| {reason} | {count} |"
        for reason, count in manifest["counts"]["selected_issue_counts"].items()
    )
    lines.extend(
        [
            "",
            "## Top selected classes",
            "",
            ", ".join(
                f"{class_name}={count}"
                for class_name, count in list(
                    manifest["counts"]["selected_class_distribution"].items()
                )[:15]
            ),
            "",
            "## Selected class distribution and next-round plan",
        "",
        "| Class | Priority | Selected hard images | Val AP@50 | Train images | Suggested new images | Label audits |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for row in plan["classes"]:
        stat = stats_by_class[row["class"]]
        ap = "n/a" if row["val_ap50"] is None else f"{row['val_ap50']:.3f}"
        lines.append(
            f"| {row['class']} | {row['priority']} | {stat['selected_hard_images']} | {ap} | "
            f"{stat['train_images']} | {row['recommended_new_images']} | {row['recommended_label_audits']} |"
        )
    lines.extend(
        [
            "",
            f"Total recommended new images: **{plan['total_recommended_new_images']}**.",
            "",
            "## Artifacts",
            "",
            "- `manifest.json`: selected images, classes, confidences, reasons and annotation suggestions.",
            "- `contact_sheets/page_XXX.png`: annotated review sheets (GT/previous/current boxes).",
            "- `class_stats.json`: per-class train/val counts, val AP and issue counts.",
            "- `data_plan.json`: prioritized data collection and label-audit plan.",
            "- `val_predictions.jsonl`: full val-only inference evidence.",
            "- `scan_summary.json`: scan counts and safety checks.",
            "",
        ]
    )
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Mine YOLO hard samples from val only")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--compare-weights", type=Path, default=DEFAULT_COMPARE_WEIGHTS)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--conf", type=float, default=0.05)
    parser.add_argument("--low-conf", type=float, default=0.25)
    parser.add_argument("--match-iou", type=float, default=0.25)
    parser.add_argument("--conflict-iou", type=float, default=0.35)
    parser.add_argument("--duplicate-iou", type=float, default=0.50)
    parser.add_argument("--low-ap", type=float, default=0.75)
    parser.add_argument("--max-items", type=int, default=320)
    parser.add_argument("--limit", type=int, default=0, help="Smoke-test only: scan the first N val images")
    parser.add_argument("--sheet-cols", type=int, default=3)
    parser.add_argument("--sheet-rows", type=int, default=4)
    parser.add_argument("--thumb", type=int, default=420)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.batch <= 0 or args.max_items <= 0 or args.sheet_cols <= 0 or args.sheet_rows <= 0:
        raise ValueError("batch/max-items/sheet dimensions must be positive")
    if not 0 < args.conf < args.low_conf < 1:
        raise ValueError("require 0 < conf < low-conf < 1")
    if abs(_iou([0, 0, 1, 1], [0, 0, 1, 1]) - 1.0) > 1e-9:
        raise AssertionError("IoU self-check failed")

    data_yaml = args.data.resolve()
    weights = args.weights.resolve()
    compare_weights = args.compare_weights.resolve()
    summary_path = args.summary.resolve()
    out = args.out.resolve()
    allowed_out = (PROJECT_ROOT / "reports" / "hard_samples").resolve()
    if out != allowed_out:
        raise ValueError(f"--out must be {allowed_out}")
    for path in (data_yaml, weights, compare_weights):
        if not path.is_file():
            raise FileNotFoundError(path)
    dataset_root, names, splits = _resolve_dataset(data_yaml)
    if "val" not in splits or "train" not in splits:
        raise ValueError("data YAML must define train and val")
    if "test" in splits and splits["val"] == splits["test"]:
        raise ValueError("val and test must be different directories")
    if not splits["val"].is_dir() or not splits["train"].is_dir():
        raise FileNotFoundError("train/val image directory not found")
    out.mkdir(parents=True, exist_ok=True)

    from ultralytics import YOLO

    images = _list_images(splits["val"])
    if args.limit > 0:
        images = images[: args.limit]
    if not images:
        raise RuntimeError(f"No val images found in {splits['val']}")
    print(f"Scanning {len(images)} val images; test is excluded.", flush=True)
    current_model = YOLO(str(weights))
    current, sizes = _predict_split(
        current_model,
        images,
        label="current",
        conf=args.conf,
        imgsz=args.imgsz,
        device=args.device,
        batch_size=args.batch,
        nms_iou=0.70,
    )
    del current_model
    previous_model = YOLO(str(compare_weights))
    previous, previous_sizes = _predict_split(
        previous_model,
        images,
        label="previous",
        conf=args.conf,
        imgsz=args.imgsz,
        device=args.device,
        batch_size=args.batch,
        nms_iou=0.70,
    )
    del previous_model
    sizes.update(previous_sizes)

    from PIL import Image

    ground_truth: dict[Path, list[dict[str, Any]]] = {}
    for image in images:
        if image not in sizes:
            with Image.open(image) as opened:
                width, height = opened.size
            sizes[image] = (height, width)
        height, width = sizes[image]
        label_path = dataset_root / "labels" / "val" / f"{image.stem}.txt"
        ground_truth[image] = _load_ground_truth(label_path, width, height, names)
        current.setdefault(image, [])
        previous.setdefault(image, [])

    val_ap50 = _compute_val_ap50(images, ground_truth, current, names)
    candidates = _build_candidates(
        images,
        dataset_root,
        ground_truth,
        current,
        previous,
        val_ap50,
        names,
        args,
    )
    selected = _select_candidates(candidates, args.max_items)
    test_dir = splits.get("test")
    test_candidates = (
        sum(1 for item in selected if test_dir is not None and Path(item["image_path"]).is_relative_to(test_dir))
        if test_dir is not None
        else 0
    )
    if test_candidates:
        raise AssertionError("Test leakage guard failed")

    train_instances, train_images = _count_labels(dataset_root / "labels" / "train", names)
    val_instances, val_images = _count_labels(dataset_root / "labels" / "val", names)
    plan = _make_data_plan(names, train_images, val_ap50, selected)
    class_stats = _make_class_stats(
        names,
        train_instances,
        train_images,
        val_instances,
        val_images,
        val_ap50,
        candidates,
        selected,
        plan,
    )

    with (out / "val_predictions.jsonl").open("w", encoding="utf-8") as handle:
        for image in images:
            handle.write(
                json.dumps(
                    {
                        "image": image.relative_to(dataset_root).as_posix(),
                        "split": "val",
                        "ground_truth": ground_truth[image],
                        "current_detections": current[image],
                        "previous_detections": previous[image],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    page_count, _ = _make_contact_sheets(selected, out, args)
    reason_counts = Counter(
        issue["reason"] for item in selected for issue in item["issues"]
    )
    class_distribution = Counter(
        class_name for item in selected for class_name in set(item["classes"])
    )
    reference_summary = {}
    if summary_path.is_file():
        try:
            reference_summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            reference_summary = {}
    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source": {
            "data_yaml": str(data_yaml),
            "dataset_root": str(dataset_root),
            "split": "val",
            "current_weights": str(weights),
            "comparison_weights": str(compare_weights),
            "comparison_model": "previous lab_yolo26n best.pt",
            "reference_summary": str(summary_path),
            "test_used_for_inference": False,
            "low_ap_source": "computed from val predictions only",
        },
        "selection": {
            "conf_floor": args.conf,
            "low_confidence_threshold": args.low_conf,
            "match_iou": args.match_iou,
            "conflict_iou": args.conflict_iou,
            "duplicate_iou": args.duplicate_iou,
            "low_ap_threshold": args.low_ap,
            "max_items": args.max_items,
            "focus_classes": sorted(FOCUS_CLASSES),
            "current_nms_iou": 0.70,
            "previous_nms_iou": 0.70,
        },
        "counts": {
            "val_images": len(images),
            "test_images_scanned": 0,
            "test_images_in_candidates": test_candidates,
            "candidate_images_before_cap": len(candidates),
            "selected_hard_samples": len(selected),
            "selected_issue_counts": dict(reason_counts),
            "selected_class_distribution": dict(class_distribution.most_common()),
            "contact_sheet_pages": page_count,
        },
        "items": [_manifest_item(item) for item in selected],
    }
    _json_write(out / "manifest.json", manifest)
    _json_write(out / "class_stats.json", class_stats)
    _json_write(out / "data_plan.json", plan)
    _json_write(
        out / "scan_summary.json",
        {
            "val_images": len(images),
            "val_label_files": len(list((dataset_root / "labels" / "val").glob("*.txt"))),
            "current_prediction_count": sum(len(rows) for rows in current.values()),
            "previous_prediction_count": sum(len(rows) for rows in previous.values()),
            "candidate_images_before_cap": len(candidates),
            "selected_hard_samples": len(selected),
            "test_images_scanned": 0,
            "test_images_in_candidates": test_candidates,
            "val_ap50": val_ap50,
            "reference_summary_metrics": reference_summary.get("test_metrics", {}),
        },
    )
    _write_summary_md(out, manifest, class_stats, plan, page_count)
    print(
        f"Done: {len(selected)} hard samples from {len(candidates)} candidates; "
        f"{page_count} contact-sheet pages.",
        flush=True,
    )
    print(f"Manifest: {out / 'manifest.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

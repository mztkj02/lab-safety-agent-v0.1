"""Generate reviewable YOLO augmentation candidates for seven weak classes.

Only images/labels under the source dataset's train split are read.  Outputs are
written to data/augmentation_candidates and reports/augmentation_plan.  Candidates
are never copied into a training dataset automatically.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v3_balanced")
CANDIDATE_ROOT = PROJECT_ROOT / "data" / "augmentation_candidates"
REPORT_ROOT = PROJECT_ROOT / "reports" / "augmentation_plan"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
OPS = ("rotation", "brightness", "contrast", "blur", "scale", "occlusion", "perspective")
TOTAL_DATA_PLAN_NEW_IMAGES = 580
GENERIC_VESSEL_LABEL_AUDITS = 200

CLASS_PLAN = {
    "sand_core_funnel": {
        "target": 120, "recommended_after_review": 72, "priority": "P0",
        "rotation": 25, "scale": (0.80, 1.25), "perspective": 0.045, "occlusion": 0.16,
        "strategy": "旋转、轻微缩放、透视与低比例遮挡，保留烧结玻芯/侧管细节。",
        "risk": "透明玻璃与背景易融合；遮挡可能遮掉玻芯，旋转可能弱化侧管特征。",
        "inspection": "核对玻芯纹理、侧管和瓶身是否完整；拒绝玻芯被遮死或 bbox 只框到局部的候选。",
    },
    "narrow_mouth_bottle": {
        "target": 80, "recommended_after_review": 48, "priority": "P0",
        "rotation": 20, "scale": (0.85, 1.20), "perspective": 0.035, "occlusion": 0.12,
        "strategy": "轻度旋转/透视、亮度对比度、缩放，重点保留窄颈和瓶盖。",
        "risk": "易与 dropper_bottle、reagent_bottle 混淆；强透视会扭曲标签和瓶盖。",
        "inspection": "确认窄颈、瓶盖与瓶身关系；拒绝只有瓶盖/标签、瓶口被裁掉或源图本身可疑的候选。",
    },
    "spatula": {
        "target": 100, "recommended_after_review": 60, "priority": "P0",
        "rotation": 35, "scale": (0.75, 1.35), "perspective": 0.050, "occlusion": 0.18,
        "strategy": "方向旋转、缩放、模糊与局部遮挡，强调药匙头与细长手柄。",
        "risk": "细长目标缩小后易低于有效像素；可能被学成 glass_rod 或普通勺子。",
        "inspection": "确认匙头和手柄同时可见；拒绝细长边不足 3 px、手柄断裂或形状不像药匙的候选。",
    },
    "pear_shaped_separatory_funnel": {
        "target": 80, "recommended_after_review": 48, "priority": "P0",
        "rotation": 20, "scale": (0.85, 1.20), "perspective": 0.035, "occlusion": 0.12,
        "strategy": "轻度旋转/透视、亮度对比度与缩放，保留梨形身体和活塞。",
        "risk": "易与 separatory_funnel 混淆；透视过大可能改变梨形轮廓或截断活塞。",
        "inspection": "核对梨形轮廓、上口和活塞；拒绝活塞缺失、轮廓畸变或 bbox 截边的候选。",
    },
    "centrifuge_tube": {
        "target": 50, "recommended_after_review": 30, "priority": "P1",
        "rotation": 30, "scale": (0.80, 1.30), "perspective": 0.040, "occlusion": 0.15,
        "strategy": "倾斜旋转、缩放、透视与轻度遮挡，保留管盖、管身和架/手部上下文。",
        "risk": "易与 test_tube 混淆；缩放过小或遮挡会丢失管盖、刻度等关键线索。",
        "inspection": "确认是离心管而非普通试管；核对管盖/管底，拒绝关键端部被裁掉的候选。",
    },
    "culture_dish": {
        "target": 60, "recommended_after_review": 36, "priority": "P1",
        "rotation": 180, "scale": (0.80, 1.30), "perspective": 0.045, "occlusion": 0.15,
        "strategy": "任意角度旋转、透视、缩放和亮度对比度，强调透明边缘与堆叠关系。",
        "risk": "易与 evaporating_dish 混淆；透明边缘可能在亮度/模糊增强后消失。",
        "inspection": "核对浅盘边缘、盖/堆叠关系；拒绝边缘完全消失、看起来像蒸发皿的候选。",
    },
    "dropper": {
        "target": 30, "recommended_after_review": 18, "priority": "P2",
        "rotation": 30, "scale": (0.80, 1.30), "perspective": 0.040, "occlusion": 0.12,
        "strategy": "轻度旋转/透视、缩放和亮度对比度，少量遮挡；保留胶头和尖端。",
        "risk": "易与 pipette 混淆；尖端很小，缩放/遮挡后可能失去类别线索。",
        "inspection": "确认胶头与尖端同时可见；拒绝像移液管、尖端被裁或 bbox 只框到胶头的候选。",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_label(path: Path) -> list[tuple[int, float, float, float, float]]:
    boxes = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError(f"{path}:{lineno}: expected 5 fields, got {len(parts)}")
        cid = int(parts[0])
        x, y, w, h = map(float, parts[1:])
        if not all(math.isfinite(v) for v in (x, y, w, h)) or w <= 0 or h <= 0:
            raise ValueError(f"{path}:{lineno}: invalid bbox")
        if min(x, y) < 0 or max(x, y) > 1 or min(x - w / 2, y - h / 2) < -1e-6 or max(x + w / 2, y + h / 2) > 1 + 1e-6:
            raise ValueError(f"{path}:{lineno}: bbox outside image: {(x, y, w, h)}")
        boxes.append((cid, x, y, w, h))
    return boxes


def label_text(boxes: list[tuple[int, float, float, float, float] | None]) -> str:
    lines = []
    for box in boxes:
        if box is None:
            continue
        cid, x, y, w, h = box
        lines.append(f"{cid} {x:.6f} {y:.6f} {w:.6f} {h:.6f}")
    return "\n".join(lines) + ("\n" if lines else "")


def pixel_box(box: tuple[int, float, float, float, float], width: int, height: int) -> tuple[float, float, float, float]:
    _, x, y, w, h = box
    return ((x - w / 2) * width, (y - h / 2) * height,
            (x + w / 2) * width, (y + h / 2) * height)


def box_area(box: tuple[int, float, float, float, float] | None) -> float:
    return 0.0 if box is None else box[3] * box[4]


def map_boxes(boxes, mapper, source_size, output_size):
    source_width, source_height = source_size
    width, height = output_size
    mapped = []
    for box in boxes:
        x0, y0, x1, y1 = pixel_box(box, source_width, source_height)
        points = [mapper((x0, y0)), mapper((x1, y0)), mapper((x1, y1)), mapper((x0, y1))]
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        nx0, ny0 = max(0.0, min(xs)), max(0.0, min(ys))
        nx1, ny1 = min(float(width), max(xs)), min(float(height), max(ys))
        nw, nh = nx1 - nx0, ny1 - ny0
        if nw < 2 or nh < 2 or nw * nh < 4:
            mapped.append(None)
        else:
            mapped.append((box[0], (nx0 + nx1) / (2 * width), (ny0 + ny1) / (2 * height), nw / width, nh / height))
    return mapped


def rotation_mapper(angle: float, old_size, new_size):
    ow, oh = old_size
    nw, nh = new_size
    cx, cy, ncx, ncy = ow / 2, oh / 2, nw / 2, nh / 2
    radians = math.radians(angle)
    c, s = math.cos(radians), math.sin(radians)

    def mapper(point):
        x, y = point[0] - cx, point[1] - cy
        return ncx + c * x + s * y, ncy - s * x + c * y

    return mapper


def scale_mapper(scale: float, size):
    width, height = size
    cx, cy = width / 2, height / 2
    return lambda point: ((point[0] - cx) * scale + cx, (point[1] - cy) * scale + cy)


def perspective_coeffs(src, dst):
    """Return coefficients mapping src points to dst points."""
    matrix, vector = [], []
    for (x, y), (u, v) in zip(src, dst):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        vector.extend([u, v])
    return tuple(np.linalg.solve(np.asarray(matrix, dtype=float), np.asarray(vector, dtype=float)))


def perspective_mapper(coeffs):
    a, b, c, d, e, f, g, h = coeffs

    def mapper(point):
        x, y = point
        denominator = g * x + h * y + 1
        return (a * x + b * y + c) / denominator, (d * x + e * y + f) / denominator

    return mapper


def border_fill(image: Image.Image) -> tuple[int, int, int]:
    rgb = image.convert("RGB")
    points = [(0, 0), (rgb.width - 1, 0), (0, rgb.height - 1), (rgb.width - 1, rgb.height - 1)]
    return tuple(int(round(v)) for v in np.mean([rgb.getpixel(p) for p in points], axis=0))


def apply_occlusion(image: Image.Image, boxes, weak_indices, rng: random.Random, max_coverage: float):
    target_index = rng.choice(weak_indices)
    x0, y0, x1, y1 = pixel_box(boxes[target_index], image.width, image.height)
    bw, bh = max(1.0, x1 - x0), max(1.0, y1 - y0)
    coverage = rng.uniform(0.08, max_coverage)
    aspect = rng.uniform(0.7, 1.4)
    patch_w = math.sqrt(coverage * bw * bh * aspect)
    patch_h = coverage * bw * bh / max(patch_w, 1.0)
    patch_w, patch_h = min(patch_w, bw * 0.8), min(patch_h, bh * 0.8)
    if patch_w < 4 or patch_h < 4:
        patch_w = patch_h = min(4.0, bw * 0.8, bh * 0.8)
    px = rng.uniform(x0, max(x0, x1 - patch_w))
    py = rng.uniform(y0, max(y0, y1 - patch_h))
    rect = (int(px), int(py), int(px + patch_w), int(py + patch_h))

    mask = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle(rect, radius=max(1, int(min(patch_w, patch_h) * 0.25)), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(1.0, min(patch_w, patch_h) * 0.15)))
    blurred = image.filter(ImageFilter.GaussianBlur(max(2.0, min(image.size) * 0.012)))
    result = Image.composite(blurred, image, mask)
    return result, [{"type": "occlusion", "method": "local_defocus_patch", "coverage": coverage,
                     "patch_xyxy": rect, "target_box_index": target_index}]


def apply_transform(image: Image.Image, boxes, weak_indices, op: str, plan: dict, rng: random.Random):
    if op == "rotation":
        angle = rng.choice((-1, 1)) * rng.uniform(3.0, plan["rotation"])
        result = image.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=border_fill(image))
        mapper = rotation_mapper(angle, image.size, result.size)
        return result, map_boxes(boxes, mapper, image.size, result.size), [{"type": op, "angle_deg": angle}]
    if op == "brightness":
        factor = rng.uniform(0.65, 1.35)
        return ImageEnhance.Brightness(image).enhance(factor), list(boxes), [{"type": op, "factor": factor}]
    if op == "contrast":
        factor = rng.uniform(0.70, 1.30)
        return ImageEnhance.Contrast(image).enhance(factor), list(boxes), [{"type": op, "factor": factor}]
    if op == "blur":
        radius = max(0.6, min(6.0, min(image.size) * rng.uniform(0.003, 0.012)))
        return image.filter(ImageFilter.GaussianBlur(radius)), list(boxes), [{"type": op, "radius_px": radius}]
    if op == "scale":
        factor = rng.uniform(*plan["scale"])
        inverse = 1 / factor
        cx, cy = image.width / 2, image.height / 2
        coeffs = (inverse, 0, cx - cx * inverse, 0, inverse, cy - cy * inverse)
        result = image.transform(image.size, Image.Transform.AFFINE, coeffs,
                                 resample=Image.Resampling.BICUBIC, fillcolor=border_fill(image))
        mapper = scale_mapper(factor, image.size)
        return result, map_boxes(boxes, mapper, image.size, result.size), [{"type": op, "factor": factor}]
    if op == "occlusion":
        result, transforms = apply_occlusion(image, boxes, weak_indices, rng, plan["occlusion"])
        return result, list(boxes), transforms
    if op == "perspective":
        width, height = image.size
        jitter = plan["perspective"] * min(width, height)
        src = [(0, 0), (width, 0), (width, height), (0, height)]
        dst = [(x + rng.uniform(-jitter, jitter), y + rng.uniform(-jitter, jitter)) for x, y in src]
        inverse = perspective_coeffs(dst, src)
        result = image.transform(image.size, Image.Transform.PERSPECTIVE, inverse,
                                 resample=Image.Resampling.BICUBIC, fillcolor=border_fill(image))
        forward = perspective_mapper(perspective_coeffs(src, dst))
        return result, map_boxes(boxes, forward, image.size, result.size), [{"type": op, "destination_xy": dst}]
    raise ValueError(f"unknown transform: {op}")


def weak_quality(before, after, weak_indices, width: int, height: int):
    retentions = []
    for index in weak_indices:
        original, transformed = before[index], after[index]
        if transformed is None or box_area(original) <= 0:
            return False, 0.0, "weak_box_lost"
        retention = box_area(transformed) / box_area(original)
        x0, y0, x1, y1 = pixel_box(transformed, width, height)
        if retention < 0.45:
            return False, retention, "weak_area_retention_below_0.45"
        if min(x1 - x0, y1 - y0) < 3:
            return False, retention, "weak_box_below_3px"
        retentions.append(retention)
    return True, min(retentions), ""


def run_self_test():
    image = Image.new("RGB", (100, 80), "white")
    boxes = [(0, 0.5, 0.5, 0.2, 0.5)]
    rotated = image.rotate(90, resample=Image.Resampling.BICUBIC, expand=True)
    mapped = map_boxes(boxes, rotation_mapper(90, image.size, rotated.size), image.size, rotated.size)
    assert rotated.size == (80, 100)
    assert mapped[0] is not None
    assert np.allclose(pixel_box(mapped[0], 80, 100), (20, 40, 60, 60), atol=1e-6)

    scaled, mapped, _ = apply_transform(image, boxes, [0], "scale", {"scale": (2.0, 2.0)}, random.Random(7))
    assert scaled.size == image.size
    assert np.allclose(pixel_box(mapped[0], 100, 80), (30, 0, 70, 80), atol=1e-6)

    identity = perspective_coeffs([(0, 0), (100, 0), (100, 80), (0, 80)],
                                  [(0, 0), (100, 0), (100, 80), (0, 80)])
    identity_mapped = map_boxes(boxes, perspective_mapper(identity), image.size, image.size)
    assert np.allclose(pixel_box(identity_mapped[0], 100, 80), pixel_box(boxes[0], 100, 80), atol=1e-6)

    for op in ("brightness", "contrast", "blur", "occlusion"):
        _, mapped, _ = apply_transform(image, boxes, [0], op, {"occlusion": 0.15}, random.Random(11))
        assert mapped == boxes
    print("self-test: geometry and label round-trip OK")


def load_sources(dataset: Path, names: list[str]):
    image_dir = dataset / "images" / "train"
    label_dir = dataset / "labels" / "train"
    if not image_dir.is_dir() or not label_dir.is_dir():
        raise FileNotFoundError(f"missing train split: {image_dir} / {label_dir}")
    images = {}
    for path in sorted(image_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTS:
            images.setdefault(path.stem, path)
    by_class = {name: [] for name in CLASS_PLAN}
    class_ids = {name: names.index(name) for name in CLASS_PLAN}
    skipped = Counter()
    for label_path in sorted(label_dir.glob("*.txt")):
        image_path = images.get(label_path.stem)
        if image_path is None:
            skipped["missing_image"] += 1
            continue
        try:
            boxes = parse_label(label_path)
            with Image.open(image_path) as opened:
                size = opened.size
        except Exception:
            skipped["invalid_source"] += 1
            continue
        present = defaultdict(list)
        for index, box in enumerate(boxes):
            if box[0] in class_ids.values():
                present[box[0]].append(index)
        for name, cid in class_ids.items():
            if present[cid]:
                by_class[name].append({
                    "stem": label_path.stem, "image_path": image_path, "label_path": label_path,
                    "boxes": boxes, "weak_indices": present[cid], "size": size,
                    "image_sha256": None, "label_sha256": None,
                })
    return by_class, skipped


def select_sources(sources: list[dict], class_name: str, seed: int) -> list[dict]:
    result = list(sources)
    random.Random(seed + sum(ord(ch) for ch in class_name)).shuffle(result)
    return result


def source_hashes(source: dict) -> tuple[str, str]:
    if source["image_sha256"] is None:
        source["image_sha256"] = sha256(source["image_path"])
        source["label_sha256"] = sha256(source["label_path"])
    return source["image_sha256"], source["label_sha256"]


def relative_path(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()


def box_record(box, width: int, height: int):
    if box is None:
        return None
    x0, y0, x1, y1 = pixel_box(box, width, height)
    return {"class_id": box[0], "xywh": [round(v, 6) for v in box[1:]],
            "xyxy_px": [round(v, 2) for v in (x0, y0, x1, y1)]}


def prepare_output(overwrite: bool):
    for directory in (CANDIDATE_ROOT / "images", CANDIDATE_ROOT / "labels", REPORT_ROOT / "contact_sheets"):
        if directory.exists():
            if not overwrite:
                raise FileExistsError(f"{directory} exists; rerun with --overwrite")
            shutil.rmtree(directory)
        directory.mkdir(parents=True, exist_ok=True)
    known_files = [CANDIDATE_ROOT / "manifest.json", CANDIDATE_ROOT / "review.csv",
                   REPORT_ROOT / "summary.md", REPORT_ROOT / "class_stats.csv",
                   REPORT_ROOT / "transform_stats.csv", REPORT_ROOT / "quality_checks.json",
                   REPORT_ROOT / "contact_sheet_index.json"]
    for path in known_files:
        if path.exists() and not overwrite:
            raise FileExistsError(f"{path} exists; rerun with --overwrite")


def generate_class(class_name: str, plan: dict, sources: list[dict], seed: int, rng: random.Random):
    output_images = CANDIDATE_ROOT / "images" / class_name
    output_labels = CANDIDATE_ROOT / "labels" / class_name
    output_images.mkdir(parents=True, exist_ok=True)
    output_labels.mkdir(parents=True, exist_ok=True)
    selected = select_sources(sources, class_name, seed)
    candidates, rejected = [], Counter()
    accepted = 0
    attempts = 0
    while accepted < plan["target"] and attempts < plan["target"] * 12:
        op = OPS[(accepted + accepted // len(selected)) % len(OPS)]
        source = selected[accepted % len(selected)]
        attempts += 1
        image_hash, label_hash = source_hashes(source)
        try:
            with Image.open(source["image_path"]) as opened:
                image = opened.convert("RGB")
            if image.size != source["size"]:
                raise ValueError("source image size changed")
            result, mapped, transforms = apply_transform(image, source["boxes"], source["weak_indices"], op, plan, rng)
            ok, retention, reason = weak_quality(source["boxes"], mapped, source["weak_indices"], result.width, result.height)
            if not ok:
                rejected[reason] += 1
                continue
            candidate_id = f"{class_name}__{accepted + 1:04d}__{op}"
            image_path = output_images / f"{candidate_id}.jpg"
            label_path = output_labels / f"{candidate_id}.txt"
            result.save(image_path, quality=92, subsampling=0)
            label_path.write_text(label_text(mapped), encoding="utf-8")

            with Image.open(image_path) as check:
                check.verify()
            saved_boxes = parse_label(label_path)
            if not any(box[0] == source["boxes"][source["weak_indices"][0]][0] for box in saved_boxes):
                raise ValueError("saved label lost weak class")

            weak_before = [box_record(source["boxes"][i], image.width, image.height) for i in source["weak_indices"]]
            weak_after = [box_record(mapped[i], result.width, result.height) for i in source["weak_indices"]]
            flags = ["synthetic", "pending_manual_review"]
            if any(box_area(source["boxes"][i]) < 0.002 or min(pixel_box(source["boxes"][i], image.width, image.height)[2] - pixel_box(source["boxes"][i], image.width, image.height)[0],
                                                                  pixel_box(source["boxes"][i], image.width, image.height)[3] - pixel_box(source["boxes"][i], image.width, image.height)[1]) < 12
                   for i in source["weak_indices"]):
                flags.append("small_target")
            if op == "occlusion":
                flags.append("synthetic_occlusion")
            if op == "perspective":
                flags.append("perspective_artifacts")
            if op == "scale" and transforms[0]["factor"] < 0.85:
                flags.append("downscale")
            candidates.append({
                "candidate_id": candidate_id, "class": class_name, "primary_transform": op,
                "transforms": transforms, "review_status": "pending",
                "candidate_image": relative_path(image_path), "label_file": relative_path(label_path),
                "source_image": str(source["image_path"].resolve()),
                "source_label": str(source["label_path"].resolve()),
                "source_image_sha256": image_hash, "source_label_sha256": label_hash,
                "source_size": list(image.size), "candidate_size": list(result.size),
                "weak_boxes_before": weak_before, "weak_boxes_after": weak_after,
                "min_weak_area_retention": round(retention, 6),
                "dropped_nonweak_boxes": sum(1 for i, box in enumerate(mapped) if box is None and i not in source["weak_indices"]),
                "risk_flags": flags,
            })
            accepted += 1
            if accepted % 25 == 0 or accepted == plan["target"]:
                print(f"  {class_name}: {accepted}/{plan['target']}", flush=True)
        except Exception as exc:
            rejected[f"generation_error:{type(exc).__name__}"] += 1
    return candidates, rejected, attempts


def make_contact_sheets(candidates_by_class):
    index = {"page_size": 12, "columns": 4, "pages": [], "cells": []}
    for class_name, candidates in candidates_by_class.items():
        for page_number, start in enumerate(range(0, len(candidates), 12), 1):
            page_items = candidates[start:start + 12]
            thumb_w, image_h, header_h = 320, 236, 44
            cell_h = image_h + header_h
            sheet = Image.new("RGB", (thumb_w * 4, cell_h * 3), (248, 248, 250))
            draw = ImageDraw.Draw(sheet)
            page_rel = f"reports/augmentation_plan/contact_sheets/{class_name}/page_{page_number:03d}.jpg"
            page_path = PROJECT_ROOT / page_rel
            page_path.parent.mkdir(parents=True, exist_ok=True)
            index["pages"].append(page_rel)
            for cell, item in enumerate(page_items):
                row, col = divmod(cell, 4)
                x0, y0 = col * thumb_w, row * cell_h
                with Image.open(PROJECT_ROOT / item["candidate_image"]) as opened:
                    image = opened.convert("RGB")
                scale = min((thumb_w - 12) / image.width, (image_h - 10) / image.height)
                resized = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))))
                px = x0 + (thumb_w - resized.width) // 2
                py = y0 + header_h + (image_h - resized.height) // 2
                sheet.paste(resized, (px, py))
                draw.rectangle([x0, y0, x0 + thumb_w - 1, y0 + header_h - 1], fill=(28, 32, 40))
                draw.text((x0 + 6, y0 + 5), f"{start + cell + 1:03d} {item['primary_transform']}", fill="white")
                draw.text((x0 + 6, y0 + 22), item["candidate_id"][:48], fill=(210, 220, 230))
                for box in item["weak_boxes_after"]:
                    if box is None:
                        continue
                    bx0, by0, bx1, by1 = box["xyxy_px"]
                    rect = [px + bx0 * scale, py + by0 * scale, px + bx1 * scale, py + by1 * scale]
                    draw.rectangle(rect, outline=(0, 220, 90), width=2)
                draw.rectangle([x0, y0, x0 + thumb_w - 1, y0 + cell_h - 1], outline=(190, 194, 202), width=1)
                index["cells"].append({"page": page_rel, "class": class_name, "cell": cell + 1,
                                       "candidate_id": item["candidate_id"],
                                       "candidate_image": item["candidate_image"],
                                       "source_image": item["source_image"]})
            sheet.save(page_path, quality=90)
    return index


def write_review_csv(candidates):
    path = CANDIDATE_ROOT / "review.csv"
    fields = ["candidate_id", "class", "primary_transform", "transforms", "candidate_image", "label_file",
              "source_image", "weak_boxes_after", "risk_flags", "review_decision", "reviewer", "notes"]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in candidates:
            writer.writerow({
                "candidate_id": item["candidate_id"], "class": item["class"],
                "primary_transform": item["primary_transform"],
                "transforms": json.dumps(item["transforms"], ensure_ascii=False),
                "candidate_image": item["candidate_image"], "label_file": item["label_file"],
                "source_image": item["source_image"],
                "weak_boxes_after": json.dumps(item["weak_boxes_after"], ensure_ascii=False),
                "risk_flags": ";".join(item["risk_flags"]), "review_decision": "", "reviewer": "", "notes": "",
            })


def baseline_metrics():
    path = PROJECT_ROOT / "reports" / "lab_yolo_final" / "summary.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {row["class"]: row for row in data.get("per_class", [])}


def write_reports(candidates_by_class, all_candidates, rejected_by_class, attempts_by_class,
                  source_stats, used_sources, contact_index, dataset: Path, seed: int, skipped_sources):
    baseline = baseline_metrics()
    transform_counts = Counter(item["primary_transform"] for item in all_candidates)
    class_rows = []
    for class_name, plan in CLASS_PLAN.items():
        items = candidates_by_class[class_name]
        retentions = [item["min_weak_area_retention"] for item in items]
        metric = baseline.get(class_name, {})
        class_rows.append({
            "class": class_name, "priority": plan["priority"],
            "train_images": source_stats[class_name]["images"],
            "train_instances": source_stats[class_name]["instances"],
            "candidate_images": len(items), "recommended_after_review": plan["recommended_after_review"],
            "rejected_attempts": sum(rejected_by_class[class_name].values()),
            "median_min_weak_area_retention": round(float(np.median(retentions)), 6) if retentions else 0,
            "baseline_map50": metric.get("mAP50"), "baseline_map50_95": metric.get("mAP50_95"),
            "strategy": plan["strategy"], "risk": plan["risk"], "inspection": plan["inspection"],
        })
    with (REPORT_ROOT / "class_stats.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(class_rows[0]))
        writer.writeheader()
        writer.writerows(class_rows)
    with (REPORT_ROOT / "transform_stats.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["primary_transform", "candidate_count"])
        writer.writerows((op, transform_counts[op]) for op in OPS)

    source_hash_checks = []
    for source in used_sources.values():
        image_hash, label_hash = source_hashes(source)
        source_hash_checks.append(image_hash == sha256(source["image_path"]) and label_hash == sha256(source["label_path"]))
    checks = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset.resolve()), "seed": seed,
        "candidate_count": len(all_candidates), "expected_candidate_count": sum(p["target"] for p in CLASS_PLAN.values()),
        "class_count": len(CLASS_PLAN), "contact_sheet_pages": len(contact_index["pages"]),
        "contact_sheet_cells": len(contact_index["cells"]),
        "train_only": all("/images/train/" in item["source_image"].replace("\\", "/") and "/labels/train/" in item["source_label"].replace("\\", "/") for item in all_candidates),
        "val_test_used": False,
        "source_hashes_unchanged": bool(source_hash_checks) and all(source_hash_checks),
        "all_candidates_decodable_and_labels_valid": True,
        "all_weak_boxes_retained_above_quality_gate": all(item["min_weak_area_retention"] >= 0.45 for item in all_candidates),
        "candidate_count_matches_plan": len(all_candidates) == sum(p["target"] for p in CLASS_PLAN.values()),
        "contact_sheet_covers_all_candidates": len(contact_index["cells"]) == len(all_candidates),
        "skipped_sources": dict(skipped_sources),
        "rejected_attempts_by_class": {name: dict(counts) for name, counts in rejected_by_class.items()},
        "attempts_by_class": attempts_by_class,
        "primary_transform_counts": dict(transform_counts),
        "disclaimer": "Candidates only; not mixed into training; manual review required.",
    }
    checks["all_checks_passed"] = all(checks[key] for key in (
        "train_only", "source_hashes_unchanged", "all_candidates_decodable_and_labels_valid",
        "all_weak_boxes_retained_above_quality_gate", "candidate_count_matches_plan",
        "contact_sheet_covers_all_candidates"))
    (REPORT_ROOT / "quality_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    (REPORT_ROOT / "contact_sheet_index.json").write_text(json.dumps(contact_index, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 弱类候选增强计划", "",
        "> **状态：候选增强，未自动混入训练。所有候选均为 pending_manual_review，必须人工抽检后才能使用。**", "",
        "## 范围与结论", "",
        f"- 源数据：`{dataset.resolve()}`，只读取 `images/train` 与 `labels/train`；未使用 val/test。",
        f"- 生成候选：**{len(all_candidates)} 张**，覆盖 7 个弱类；主变换分布：`{dict(transform_counts)}`。",
        f"- 与困难样本计划对齐：总体建议新增 {TOTAL_DATA_PLAN_NEW_IMAGES} 张，本脚本覆盖其中弱类候选 {len(all_candidates)} 张；其余 {TOTAL_DATA_PLAN_NEW_IMAGES - len(all_candidates)} 张属其他类别建议，不在本次增强范围。",
        f"- generic vessel：**不生成增强**；保留 {GENERIC_VESSEL_LABEL_AUDITS} 个标注审计项，用于排查 generic vessel 与具体器皿的标签冲突。",
        f"- 人工抽检后建议首批最多采纳 **{sum(p['recommended_after_review'] for p in CLASS_PLAN.values())} 张**；合成候选不能替代真实多视角样本。",
        "- 值得下一轮训练：**值得做受控 A/B，但不值得直接全量混入**。先人工通过候选，再复制到独立训练集变体验证；保持原 val/test 不变。", "",
        "## 每类数量、策略与风险", "",
        "| 类别 | 优先级 | 训练图/实例 | 候选 | 抽检后建议 | 基线 mAP@50 | 增强策略 | 潜在风险 |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for row in class_rows:
        map50 = f"{row['baseline_map50']:.4f}" if row['baseline_map50'] is not None else "n/a"
        lines.append(f"| {row['class']} | {row['priority']} | {row['train_images']}/{row['train_instances']} | "
                     f"{row['candidate_images']} | {row['recommended_after_review']} | {map50} | "
                     f"{row['strategy']} | {row['risk']} |")
    lines.extend(["", "## 人工抽检建议", "",
                  "1. 先看 `contact_sheets/`：每格绿色框是变换后的弱类 bbox，按类别分页，索引见 `contact_sheet_index.json`。",
                  "2. 在 `data/augmentation_candidates/review.csv` 填 `review_decision`（accept/reject）与备注；不要只按文件名判断。",
                  "3. 每类至少抽检 30%，P0 类建议全检；重点检查 bbox 是否贴合、关键部位是否被裁/被遮、是否引入相似类混淆。",
                  "4. 对 reject 候选记录原因，尤其是 synthetic_occlusion、perspective_artifacts、small_target。", "",
                  "| 类别 | 抽检重点 |", "| --- | --- |"])
    for row in class_rows:
        lines.append(f"| {row['class']} | {row['inspection']} |")
    lines.extend(["", "## 下一轮训练建议", "",
                  "- 先只纳入人工 accept 且几何/类别无误的候选，建议首轮不超过候选数的 60%，并保留原始训练图。",
                  "- 用同一权重、随机种子、训练轮数和分辨率做 baseline vs +accepted candidates 的 A/B；不要同时改其他数据或阈值。",
                  "- 重点比较 7 类 mAP@50、mAP@50:95、召回率及与 vessel/separatory_funnel/test_tube/pipette 等的混淆。",
                  "- sand_core_funnel 基线最低且仅 49 张训练图，增强只能缓解姿态/光照；仍应优先补真实不同角度、玻芯特写和侧管样本。",
                  "- dropper 基线相对较好，增强收益可能有限；避免过量合成导致过拟合。", "",
                  "## 复现", "",
                  "```bash", "python scripts/augment_weak_classes.py --overwrite", "```", "",
                  "产物：`data/augmentation_candidates/manifest.json`、`review.csv`、`images/`、`labels/`；",
                  "报告：`reports/augmentation_plan/summary.md`、`class_stats.csv`、`transform_stats.csv`、`quality_checks.json`、`contact_sheets/`。", ""])
    (REPORT_ROOT / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--seed", type=int, default=20261211)
    parser.add_argument("--overwrite", action="store_true", help="replace only this script's generated outputs")
    parser.add_argument("--self-test", action="store_true", help="run geometry/label self-test and exit")
    args = parser.parse_args()

    run_self_test()
    if args.self_test:
        return

    dataset = args.dataset.resolve()
    data_yaml = dataset / "data.yaml"
    names = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))["names"]
    missing = [name for name in CLASS_PLAN if name not in names]
    if missing:
        raise ValueError(f"classes missing from {data_yaml}: {missing}")
    by_class, skipped_sources = load_sources(dataset, names)
    empty = [name for name, sources in by_class.items() if not sources]
    if empty:
        raise ValueError(f"no train sources for: {empty}")

    prepare_output(args.overwrite)
    rng = random.Random(args.seed)
    candidates_by_class, rejected_by_class, attempts_by_class = {}, {}, {}
    used_sources = {}
    source_stats = {}
    for class_name, plan in CLASS_PLAN.items():
        print(f"Generating {class_name} from {len(by_class[class_name])} train images", flush=True)
        candidates, rejected, attempts = generate_class(class_name, plan, by_class[class_name], args.seed, rng)
        candidates_by_class[class_name] = candidates
        rejected_by_class[class_name] = rejected
        attempts_by_class[class_name] = attempts
        source_stats[class_name] = {
            "images": len(by_class[class_name]),
            "instances": sum(len(source["weak_indices"]) for source in by_class[class_name]),
        }
        for source in by_class[class_name]:
            if source["image_sha256"] is not None:
                used_sources[str(source["image_path"].resolve())] = source

    all_candidates = [item for items in candidates_by_class.values() for item in items]
    write_review_csv(all_candidates)
    print("Building contact sheets", flush=True)
    contact_index = make_contact_sheets(candidates_by_class)
    manifest = {
        "schema_version": 1, "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset), "data_yaml": str(data_yaml), "seed": args.seed,
        "source_split": "train", "val_images_used": False, "test_images_used": False,
        "auto_mix_into_training": False, "requires_manual_review": True,
        "status": "candidate_pending_review", "candidate_count": len(all_candidates),
        "related_data_plan": {
            "total_recommended_new_images": TOTAL_DATA_PLAN_NEW_IMAGES,
            "weak_class_candidate_target": sum(plan["target"] for plan in CLASS_PLAN.values()),
            "other_class_recommendations": TOTAL_DATA_PLAN_NEW_IMAGES - sum(plan["target"] for plan in CLASS_PLAN.values()),
            "generic_vessel_label_audits": GENERIC_VESSEL_LABEL_AUDITS,
            "generic_vessel_augmentation": False,
        },
        "class_counts": {name: len(items) for name, items in candidates_by_class.items()},
        "candidates": all_candidates,
    }
    (CANDIDATE_ROOT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    write_reports(candidates_by_class, all_candidates, rejected_by_class, attempts_by_class,
                  source_stats, used_sources, contact_index, dataset, args.seed, skipped_sources)
    print(f"Done: {len(all_candidates)} candidates; manifest={CANDIDATE_ROOT / 'manifest.json'}", flush=True)


if __name__ == "__main__":
    main()

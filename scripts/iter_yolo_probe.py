#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""视觉侧探测脚本（只探测，不改 src）。

内容：
  1. YOLO 基线(640,0.25) vs 低阈值(0.15) vs TTA(原图+水平翻转) vs 多尺度(640+960+1280)
     vs 分块(3x3, overlap 0.3/0.4, 640) 在 test+dev 84 张图上的关键类检出对比；
  2. RapidOCR 对标签/食品样本的可读性（full / 2x / gray2x / sharp2x / 标签裁剪）；
  3. GHS 危险标识颜色/形状启发式（红菱形、黄黑三角、蓝圆）。
输出：reports/iter_visual_probe/{probe_yolo.json, probe_yolo.md, probe_ocr.json,
      probe_ocr.md, README.md, REPORT.md}

用法：
  .venv\\Scripts\\python.exe scripts/iter_yolo_probe.py                 # 全量（约 5-8 分钟）
  .venv\\Scripts\\python.exe scripts/iter_yolo_probe.py --limit 8 --skip-ocr
  .venv\\Scripts\\python.exe scripts/iter_yolo_probe.py --skip-blocks --skip-ocr
  .venv\\Scripts\\python.exe scripts/iter_yolo_probe.py --blocks-all     # 分块跑全部 84 张

说明：YOLO 必须传入 PIL Image（或 BGR ndarray）；传 RGB ndarray 会 R/B 错位。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageEnhance, ImageOps  # noqa: E402

WEIGHTS = ROOT / "models" / "lab_items_yolo.pt"
TEST_CSV = ROOT / "data" / "web_labels_test.csv"
DEV_CSV = ROOT / "data" / "web_labels_dev.csv"
TEST_REPORT_DIR = ROOT / "reports" / "iter_baseline_1218" / "multi"
DEV_REPORT_DIR = ROOT / "reports" / "iter_dev_baseline_1218" / "multi"
DEFAULT_OUT = ROOT / "reports" / "iter_visual_probe"

GENERIC_VESSEL = {"vessel", "generic vessel", "generic_vessel"}
HEAT_CLASSES = ["alcohol_lamp", "bunsen_burner", "heating_mantle", "hot_plate"]
HEAT_EXTRA = ["muffle_furnace", "water_bath", "oven", "vacuum_oven", "magnetic_stirrer", "ultrasonic_cleaner"]
REAGENT_CLASSES = ["reagent_bottle", "narrow_mouth_bottle", "wide_mouth_bottle", "screw_top_glass_bottle",
                   "nessler_reagent_bottle", "weighing_bottle", "vessel"]
PPE_CLASSES = ["goggles", "gloves", "lab_coat", "face_shield", "respirator"]
GLASS_CLASSES = ["beaker", "conical_flask", "test_tube", "volumetric_flask", "round_bottom_flask",
                 "round_bottom_flask_2_neck", "round_bottom_flask_3_neck", "two_neck_flask", "three_neck_flask",
                 "measuring_cylinder", "wash_bottle", "separatory_funnel", "pear_shaped_separatory_funnel",
                 "colorimetric_tube", "crystallizing_dish", "evaporating_dish", "burette", "pipette",
                 "volumetric_pipette", "dropper", "test_tube_holder", "filter_flask", "buchner_funnel"]

# 关键样本：热源 6、PPE 4+（含基线误报/漏报样本）、标签 6+、食品 6
HEAT_SAMPLES = [f"synth_flammable_near_heat_0{i}" for i in range(1, 7)]
PPE_SAMPLES = ["synth_ppe_missing_01", "synth_ppe_missing_04", "web_8532831", "web_8851786",
               "web_9243751", "web_8532848", "web_9243558", "web_12285817", "web_15831822",
               "web_8531365", "web_4031524", "synth_confuse_07"]
LABEL_SAMPLES = ["synth_confuse_17", "synth_confuse_08", "synth_confuse_11", "synth_confuse_12",
                 "synth_confuse_06", "synth_confuse_02", "synth_reagent_management_04",
                 "synth_reagent_management_01", "synth_reagent_management_02", "synth_reagent_management_03",
                 "synth_reagent_management_05", "synth_reagent_management_06", "synth_confuse_01"]
FOOD_SAMPLES = [f"synth_food_or_drink_0{i}" for i in range(1, 7)]
KEY_SAMPLES = list(dict.fromkeys(HEAT_SAMPLES + PPE_SAMPLES + LABEL_SAMPLES + FOOD_SAMPLES))

OCR_CROPS = {
    "synth_confuse_17": [("label", (140, 620, 640, 800))],
    "synth_confuse_08": [("label", (560, 640, 740, 820))],
    "synth_confuse_12": [("label", (20, 780, 340, 1130))],
    "synth_confuse_11": [("ghs", (300, 700, 560, 950))],
    "synth_reagent_management_04": [("label", (150, 580, 500, 850))],
    "synth_confuse_06": [("label", (260, 620, 450, 900)), ("ghs_text", (270, 830, 460, 960))],
}

KEYWORD_RE = re.compile(r"Distilled|water|BIO|Eth|0\.1M|GHS|危险|易燃|腐蚀|有毒|警告|CORROSIVE|TOXIC|WATER|BASIC", re.I)
FUZZY_RE = re.compile(r"rosiv|osive|mosiv|corros|distill|basic", re.I)

MODE_LABELS = {
    "baseline": "基线 640/0.25",
    "lowconf": "低阈值 640/0.15",
    "tta": "TTA 原图+水平翻转",
    "ms": "多尺度 640+960+1280",
    "tiles": "分块 3x3 640",
}
MODE_ORDER = ["baseline", "lowconf", "tta", "ms", "tiles"]


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def norm_label(value) -> str:
    return " ".join(str(value or "").split()).casefold()


def bbox_iou(a, b) -> float:
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1]) + max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def postprocess(dets, default_thr=0.25, class_thr=None, nms_iou=0.5):
    """与 src/lab_yolo.py `_postprocess` 同口径：逐类阈值 -> 同类 NMS(0.5) -> 泛化 vessel 抑制。"""
    class_thr = class_thr or {}
    above = [d for d in dets if d["confidence"] >= class_thr.get(d["label"], default_thr)]
    above.sort(key=lambda d: d["confidence"], reverse=True)
    kept = []
    for d in above:
        if any(k["label"] == d["label"] and bbox_iou(k["bbox_xyxy"], d["bbox_xyxy"]) >= nms_iou for k in kept):
            continue
        kept.append(d)
    final = []
    for d in kept:
        if norm_label(d["label"]) in GENERIC_VESSEL:
            if any(k is not d and norm_label(k["label"]) not in GENERIC_VESSEL
                   and k["confidence"] > d["confidence"]
                   and bbox_iou(k["bbox_xyxy"], d["bbox_xyxy"]) >= nms_iou for k in kept):
                continue
        final.append(d)
    return [{"label": d["label"], "confidence": round(float(d["confidence"]), 3),
             "bbox_xyxy": [round(float(v), 1) for v in d["bbox_xyxy"]], "source": "yolo"} for d in final]


def merge_nms(dets, nms_iou=0.5):
    """跨模式合并：同类 NMS，保留最高置信度。"""
    ordered = sorted(dets, key=lambda d: d["confidence"], reverse=True)
    kept = []
    for d in ordered:
        if any(k["label"] == d["label"] and bbox_iou(k["bbox_xyxy"], d["bbox_xyxy"]) >= nms_iou for k in kept):
            continue
        kept.append(d)
    return kept


def load_rows(limit=None):
    rows = []
    for split, path in (("test", TEST_CSV), ("dev", DEV_CSV)):
        with open(path, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                row["split"] = split
                rows.append(row)
    if limit:
        rows = rows[:limit]
    return rows


def bare_id(sample_id: str) -> str:
    return sample_id[4:] if sample_id.startswith("web_") else sample_id


def load_baseline(rows):
    """读取基线报告：YOLO note 计数、findings 摘要、VLM label_text。"""
    out = {}
    note_re = re.compile(r"YOLO 检测到 (\d+) 个目标")
    for r in rows:
        sid = r["sample_id"]
        candidates = [TEST_REPORT_DIR / f"{bare_id(sid)}_report.json", DEV_REPORT_DIR / f"{bare_id(sid)}_report.json"]
        path = next((p for p in candidates if p.exists()), None)
        if path is None:
            out[sid] = {"note_count": None, "findings": [], "label_texts": [], "yolo_names": []}
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        note = data.get("lab_items_note", "") or ""
        m = note_re.search(note)
        items = data.get("lab_items", []) or []
        label_texts = [it.get("label_text", "") for it in items if it.get("label_text")]
        yolo_names = [it.get("name") for it in items if it.get("source") == "yolo"]
        out[sid] = {
            "note_count": int(m.group(1)) if m else None,
            "note": note,
            "findings": [{"risk_type": f.get("risk_type"), "status": f.get("status"),
                          "evidence": str(f.get("evidence", ""))[:220]} for f in data.get("findings", []) or []],
            "label_texts": label_texts,
            "yolo_names": yolo_names,
        }
    return out


# --------------------------------------------------------------------------- #
# YOLO 推理
# --------------------------------------------------------------------------- #
class YoloProbe:
    def __init__(self, weights=WEIGHTS):
        from ultralytics import YOLO
        self.model = YOLO(str(weights))
        self.names = self.model.names

    def raw(self, image, imgsz=640, conf=0.05):
        """PIL Image -> 原始检出（未阈值/未 NMS）。"""
        res = self.model.predict(image, imgsz=imgsz, conf=conf, verbose=False)[0]
        out = []
        for box in res.boxes:
            try:
                cls_id = int(box.cls[0]); score = float(box.conf[0])
                xyxy = [float(v) for v in box.xyxy[0].tolist()]
            except Exception:
                continue
            if len(xyxy) != 4 or not all(math.isfinite(v) for v in xyxy):
                continue
            out.append({"label": self.names.get(cls_id, str(cls_id)), "confidence": score, "bbox_xyxy": xyxy})
        return out

    def raw_tiles(self, image, grid=3, overlap=0.3, imgsz=640, conf=0.05):
        """分块推理并映射回原图坐标。返回 (raw_dets, tile_count)。"""
        W, H = image.size
        tw = round(W / (grid - (grid - 1) * overlap))
        th = round(H / (grid - (grid - 1) * overlap))
        sx = round(tw * (1 - overlap)); sy = round(th * (1 - overlap))
        xs = [0] + [sx * i for i in range(1, grid - 1)] + [W - tw]
        ys = [0] + [sy * i for i in range(1, grid - 1)] + [H - th]
        tiles = [(x, y, image.crop((x, y, x + tw, y + th))) for y in ys for x in xs]
        results = self.model.predict([t[2] for t in tiles], imgsz=imgsz, conf=conf, verbose=False)
        out = []
        for (tx, ty, _), res in zip(tiles, results):
            for box in res.boxes:
                try:
                    cls_id = int(box.cls[0]); score = float(box.conf[0])
                    x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                except Exception:
                    continue
                out.append({"label": self.names.get(cls_id, str(cls_id)), "confidence": score,
                            "bbox_xyxy": [x1 + tx, y1 + ty, x2 + tx, y2 + ty]})
        return out, len(tiles)

    def run_modes(self, image, want_tiles=False, tile_overlaps=(0.3, 0.4)):
        """返回 modes: {mode: dets}, timings: {mode: sec}, extra(分块阈值 0.2 热源结果等)。"""
        W, H = image.size
        timings = {}
        modes = {}
        t0 = time.time()
        raw640 = self.raw(image, imgsz=640, conf=0.05)
        timings["baseline"] = round(time.time() - t0, 3)
        modes["baseline"] = postprocess(raw640, 0.25)
        modes["lowconf"] = postprocess(raw640, 0.15)

        # TTA：原图 + 水平翻转
        t0 = time.time()
        raw_flip = self.raw(image.transpose(Image.FLIP_LEFT_RIGHT), imgsz=640, conf=0.05)
        flip_dets = []
        for d in raw_flip:
            x1, y1, x2, y2 = d["bbox_xyxy"]
            flip_dets.append({"label": d["label"], "confidence": d["confidence"],
                              "bbox_xyxy": [W - x2, y1, W - x1, y2]})
        modes["tta"] = postprocess(merge_nms(raw640 + flip_dets), 0.25)
        timings["tta"] = round(time.time() - t0, 3)

        # 多尺度：640 + 960 + 1280
        t0 = time.time()
        raw960 = self.raw(image, imgsz=960, conf=0.05)
        raw1280 = self.raw(image, imgsz=1280, conf=0.05)
        modes["ms"] = postprocess(merge_nms(raw640 + raw960 + raw1280), 0.25)
        timings["ms"] = round(time.time() - t0, 3)

        extra = {"tiles_by_overlap": {}, "tiles_thr020_heat": {}}
        if want_tiles:
            t0 = time.time()
            tile_raw_all = []
            for ov in tile_overlaps:
                raw_t, n_tiles = self.raw_tiles(image, grid=3, overlap=ov, imgsz=640, conf=0.05)
                tile_raw_all.extend(raw_t)
                merged = merge_nms(raw_t)
                dets25 = postprocess(merged, 0.25)
                dets20 = postprocess(merged, 0.20)
                extra["tiles_by_overlap"][f"{ov:.1f}"] = {
                    "tile_count": n_tiles,
                    "dets_025": dets25,
                    "heat_025": [d for d in dets25 if d["label"] in HEAT_CLASSES],
                    "heat_020": [d for d in dets20 if d["label"] in HEAT_CLASSES],
                    "dets_020_count": len(dets20),
                }
                if ov == tile_overlaps[0]:
                    modes["tiles"] = dets25
                    extra["tiles_raw_first"] = raw_t
            timings["tiles"] = round(time.time() - t0, 3)
        else:
            modes["tiles"] = []
            timings["tiles"] = 0.0
        return modes, timings, extra


# --------------------------------------------------------------------------- #
# OCR
# --------------------------------------------------------------------------- #
def pil_variants(image):
    """返回 OCR 预处理变体（PIL RGB）。"""
    W, H = image.size
    gray = ImageOps.autocontrast(ImageOps.grayscale(image)).convert("RGB")
    return {
        "full": image,
        "up2x": image.resize((W * 2, H * 2), Image.LANCZOS),
        "gray2x": gray.resize((W * 2, H * 2), Image.LANCZOS),
        "sharp2x": ImageEnhance.Sharpness(image).enhance(2.5).resize((W * 2, H * 2), Image.LANCZOS),
    }


class OcrProbe:
    def __init__(self):
        from rapidocr_onnxruntime import RapidOCR
        self.engine = RapidOCR()

    def run(self, image):
        """PIL -> [(text, score, box4pts)]；显式转 BGR 避免通道错位。"""
        arr = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        res, _ = self.engine(arr)
        out = []
        for item in res or []:
            try:
                box, text, score = item[0], str(item[1]), float(item[2])
            except Exception:
                continue
            pts = [[round(float(p[0]), 1), round(float(p[1]), 1)] for p in box]
            out.append({"text": text, "score": round(score, 3), "bbox": pts})
        return out


def keyword_hits(blocks):
    hits = []
    for b in blocks:
        if KEYWORD_RE.search(b["text"]):
            hits.append({"text": b["text"], "score": b["score"], "match": "keyword"})
        elif FUZZY_RE.search(b["text"]):
            hits.append({"text": b["text"], "score": b["score"], "match": "fuzzy"})
    return hits


# --------------------------------------------------------------------------- #
# GHS 颜色/形状启发式
# --------------------------------------------------------------------------- #
def _diamond_midpoint_ok(approx, x, y, w, h):
    mids = [("L", (x, y + h / 2)), ("R", (x + w, y + h / 2)), ("T", (x + w / 2, y)), ("B", (x + w / 2, y + h))]
    used = set(); ok = 0
    for pt in approx.reshape(-1, 2):
        best = None; bd = 1e9
        for name, (mx, my) in mids:
            if name in used:
                continue
            d = ((pt[0] - mx) ** 2 + (pt[1] - my) ** 2) ** 0.5
            if d < bd:
                bd = d; best = name
        if best and bd <= 0.28 * min(w, h):
            used.add(best); ok += 1
    return ok == 4


def ghs_heuristic(image):
    """红菱形（GHS 主色调）严格/宽松 + 黄黑三角 + 蓝色圆。返回命中框与数量。"""
    bgr = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    out = {"red_strict": [], "red_loose": [], "yellow_tri": [], "blue_circle": []}

    # 红菱形（严格：面积>=500, 边长>=40, 4 顶点, fill 0.32-0.68, 顶点贴近四边中点）
    mask = (((hsv[:, :, 0] < 10) | (hsv[:, :, 0] > 170)) & (hsv[:, :, 1] > 110) & (hsv[:, :, 2] > 90)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cnts:
        area = cv2.contourArea(c)
        if area < 150:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if w < 18 or h < 18:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.04 * peri, True)
        fill = area / (w * h) if w * h else 0
        rec = {"bbox": [int(x), int(y), int(w), int(h)], "area": round(float(area), 1), "fill": round(float(fill), 3)}
        if len(approx) == 4 and 0.28 <= fill <= 0.72:
            out["red_loose"].append(rec)
            if area >= 500 and w >= 40 and h >= 40 and 0.32 <= fill <= 0.68 and _diamond_midpoint_ok(approx, x, y, w, h):
                out["red_strict"].append(rec)

    # 黄黑三角（仅作说明，实测不可用）
    mask = ((hsv[:, :, 0] >= 15) & (hsv[:, :, 0] <= 38) & (hsv[:, :, 1] > 120) & (hsv[:, :, 2] > 140)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cnts:
        area = cv2.contourArea(c)
        if area < 300:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if w < 20 or h < 20:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.04 * peri, True)
        fill = area / (w * h) if w * h else 0
        ar = w / h if h else 0
        if len(approx) == 3 and 0.35 <= fill <= 0.65 and 0.7 <= ar <= 1.4:
            out["yellow_tri"].append({"bbox": [int(x), int(y), int(w), int(h)], "fill": round(float(fill), 3)})

    # 蓝色圆形（仅作说明，实测不可用）
    mask = ((hsv[:, :, 0] >= 95) & (hsv[:, :, 0] <= 125) & (hsv[:, :, 1] > 120) & (hsv[:, :, 2] > 90)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cnts:
        area = cv2.contourArea(c)
        if area < 300:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if w < 20 or h < 20:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.04 * peri, True)
        fill = area / (w * h) if w * h else 0
        ar = w / h if h else 0
        if len(approx) >= 6 and 0.62 <= fill <= 0.85 and 0.75 <= ar <= 1.33:
            out["blue_circle"].append({"bbox": [int(x), int(y), int(w), int(h)], "fill": round(float(fill), 3)})
    return out


# --------------------------------------------------------------------------- #
# 汇总
# --------------------------------------------------------------------------- #
def class_stats(per_image, mode, classes):
    """按类统计：检出总数、命中图片数、最高置信度、最高样本。"""
    stats = {}
    for cls in classes:
        counts = []; best = (0.0, None); imgs = 0
        for sid, rec in per_image.items():
            dets = [d for d in rec["modes"].get(mode, []) if d["label"] == cls]
            if dets:
                imgs += 1
                counts.append(len(dets))
                top = max(dets, key=lambda d: d["confidence"])
                if top["confidence"] > best[0]:
                    best = (top["confidence"], sid)
        stats[cls] = {"det_total": sum(counts), "images": imgs, "max_conf": best[0], "max_sample": best[1]}
    return stats


def mode_summary(per_image, mode):
    total = sum(len(rec["modes"].get(mode, [])) for rec in per_image.values())
    heat = []; reagent = []; ppe = []; glass = []
    for sid, rec in per_image.items():
        for d in rec["modes"].get(mode, []):
            if d["label"] in HEAT_CLASSES:
                heat.append({"sample_id": sid, "label": d["label"], "confidence": d["confidence"],
                             "bbox_xyxy": d["bbox_xyxy"]})
            if d["label"] in REAGENT_CLASSES:
                reagent.append(sid)
            if d["label"] in PPE_CLASSES:
                ppe.append(sid)
            if d["label"] in GLASS_CLASSES:
                glass.append(sid)
    return {
        "total_dets": total,
        "images_with_dets": sum(1 for rec in per_image.values() if rec["modes"].get(mode)),
        "heat_hits": heat,
        "heat_hit_images": len({h["sample_id"] for h in heat}),
        "reagent_dets": len(reagent), "reagent_images": len(set(reagent)),
        "ppe_dets": len(ppe), "ppe_images": len(set(ppe)),
        "glass_dets": len(glass), "glass_images": len(set(glass)),
    }


def _fmt_conf(c):
    return f"{c:.2f}"


def build_yolo_md(yolo, rows, baseline, out_dir, args):
    per_image = yolo["per_image"]
    meta = yolo["meta"]
    summary = yolo["summary"]
    lines = []
    lines.append("# 视觉侧探测（YOLO）：TTA / 多尺度 / 分块 / 阈值 对比\n")
    lines.append(f"- 生成时间：{meta['generated_at']}；样本：test {meta['n_test']} + dev {meta['n_dev']} = {meta['n_total']} 张；权重 `models/lab_items_yolo.pt`（90 类）；阈值 `models/lab_items_yolo.thresholds.json`（default 0.25, classes 空）。")
    lines.append(f"- 口径：与 `src/lab_yolo.py` 一致（逐类阈值 0.25 → 同类 NMS IoU 0.5 → 泛化 vessel 被更高置信度具体类抑制）；TTA/多尺度/分块在合并阶段统一 NMS 0.5。")
    lines.append(f"- 总耗时：{meta['elapsed_total_s']}s（YOLO 部分）。分块仅对 {meta['n_tile_images']} 张关键样本执行（`--blocks-all` 可全量）。")
    lines.append("")
    lines.append("## 1. 模式总览\n")
    lines.append("| 模式 | 总检出数 | 有检出图片 | 热源类命中(图/框) | 试剂容器框(图) | PPE 框(图) | 器皿类框(图) | 每张耗时(均值) |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for mode in MODE_ORDER:
        s = summary["modes"][mode]
        tm = meta["timings"].get(mode, {})
        mean_t = tm.get("mean_per_image", 0.0)
        lines.append(f"| {MODE_LABELS[mode]} | {s['total_dets']} | {s['images_with_dets']} | {s['heat_hit_images']}/{len(s['heat_hits'])} | "
                     f"{s['reagent_dets']} ({s['reagent_images']}) | {s['ppe_dets']} ({s['ppe_images']}) | {s['glass_dets']} ({s['glass_images']}) | {mean_t:.2f}s |")
    lines.append("")
    lines.append("> 注：`tiles` 只在关键样本子集上运行，其总检出数/图片数不可与全量模式直接比较；热源/器皿的“救回”结论见关键样本表。")
    lines.append("")

    # 关键类统计表
    lines.append("## 2. 关键类检出统计（全量 84 张，按模式）\n")
    for group_name, classes in (("热源类", HEAT_CLASSES), ("试剂容器类", REAGENT_CLASSES), ("PPE 类", PPE_CLASSES)):
        lines.append(f"### {group_name}\n")
        lines.append("| 类 | 基线 640/0.25 | 低阈值 0.15 | TTA | 多尺度 640+960+1280 | 分块(关键样本) |")
        lines.append("|---|---|---|---|---|---|")
        for cls in classes:
            cells = []
            for mode in MODE_ORDER:
                st = summary["class_stats"][mode][cls]
                if st["det_total"] == 0:
                    cells.append("0")
                else:
                    cells.append(f"{st['det_total']} 框/{st['images']} 图，最高 {st['max_conf']:.2f}（{st['max_sample']}）")
            lines.append(f"| `{cls}` | " + " | ".join(cells) + " |")
        lines.append("")

    lines.append("## 3. 热源样本逐张（6 张，均为 flammable_near_heat 真值）\n")
    lines.append("| 样本 | 基线 640/0.25 | TTA | 多尺度 | 分块 ov0.3 (0.25/0.20) | 分块 ov0.4 (0.25/0.20) | 基线 VLM/findings |")
    lines.append("|---|---|---|---|---|---|---|")
    for sid in HEAT_SAMPLES:
        rec = per_image.get(sid)
        if not rec:
            continue
        def _heat(mode):
            ds = [d for d in rec["modes"].get(mode, []) if d["label"] in HEAT_CLASSES]
            return ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in ds) or "—"
        t03 = rec.get("extra", {}).get("tiles_by_overlap", {}).get("0.3", {})
        t04 = rec.get("extra", {}).get("tiles_by_overlap", {}).get("0.4", {})
        def _ht(t):
            h25 = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in t.get("heat_025", [])) or "—"
            h20 = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in t.get("heat_020", [])) or "—"
            return f"{h25} / {h20}"
        b = baseline.get(sid, {})
        fnd = "; ".join(f"{f['risk_type']}:{f['status']}" for f in b.get("findings", [])[:3]) or "—"
        lines.append(f"| `{sid}` | {_heat('baseline')} | {_heat('tta')} | {_heat('ms')} | {_ht(t03)} | {_ht(t04)} | {fnd} |")
    lines.append("")
    lines.append("> 说明：分块 `0.25/0.20` 表示按默认阈值 0.25 / 热源放宽阈值 0.20 时的热源类检出。")
    lines.append("")

    # 所有分块热源命中（含误检）
    tile_hits = []
    for sid, rec in per_image.items():
        t03 = rec.get("extra", {}).get("tiles_by_overlap", {}).get("0.3", {})
        t04 = rec.get("extra", {}).get("tiles_by_overlap", {}).get("0.4", {})
        if t03.get("heat_025") or t04.get("heat_025") or t03.get("heat_020") or t04.get("heat_020"):
            tile_hits.append((sid, rec["risk_type"], t03, t04))
    lines.append("## 4. 分块热源类全部命中（含误检）\n")
    lines.append("| 样本 | 真值 risk_type | ov0.3 @0.25 | ov0.3 @0.20 | ov0.4 @0.25 | ov0.4 @0.20 | 判定 |")
    lines.append("|---|---|---|---|---|---|---|")
    for sid, rt, t03, t04 in tile_hits:
        def _fmt(t):
            return ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in t.get("heat_025", [])) or "—"
        def _fmt20(t):
            return ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in t.get("heat_020", [])) or "—"
        is_heat_truth = rt == "flammable_near_heat"
        verdict = "热源真样本" if is_heat_truth else "非热源样本（误检）"
        lines.append(f"| `{sid}` | {rt} | {_fmt(t03)} | {_fmt20(t03)} | {_fmt(t04)} | {_fmt20(t04)} | {verdict} |")
    lines.append("")
    lines.append("说明：`synth_flammable_near_heat_04`（通风橱外明火本生灯）与 `_06`（双盘电热板发红）在基线/TTA/多尺度/分块下均未检出任何热源类；`_01`（电热板发红+纸箱/纸）分块仅 0.21（低于 0.25，放宽到 0.20 可救）；`_03`（加热套+圆底烧瓶）分块 ov0.4 才出现 `hot_plate 0.36`，但热源类型判错（加热套→电热板）。")
    lines.append("")
    lines.append("**非热源样本误检**：`web_4031319`（两人显微镜，bunsen_burner 0.63）、`web_6285355`（戴手套持试管，bunsen_burner 0.61）、`web_37951908`（举锥形瓶，bunsen_burner 0.51）、`web_10187132`（冒烟锥形瓶，alcohol_lamp 0.51）、`synth_food_or_drink_03`（保温杯+仪器，hot_plate 0.25/0.61）、`synth_confuse_03`（断电热板，hot_plate 0.45）、`web_4031524`（ov0.3 才命中 bunsen_burner 0.39）、`web_8531365`（alcohol_lamp 0.41）、`web_8851786`（ov0.4 bunsen_burner 0.36）、`synth_confuse_01`（洗瓶，ov0.4 alcohol_lamp 0.36）、`synth_spill_or_obstruction_06`（地面洒漏，ov0.4 hot_plate 0.27）。")
    lines.append("")
    lines.append("目视核对（见 `ghs_debug/heat_fp_sheet.jpg`、`ghs_debug/heat_fp_zoom.jpg`）：`synth_confuse_03` 确为电热板但**未通电**（数显 OFF）；`synth_food_or_drink_03` 右侧是带屏显/旋钮的仪器（保温杯旁），不是热源；`web_10187132` 是冒烟的锥形瓶无明火；`web_4031319` 是显微镜操作。即分块把“长得像热源的仪器/发红物体”大量误检，且对 `_04` 明火、`_06` 电热板这类真样本反而无效。")
    lines.append("")

    # 器皿类召回（heat_03 为例）
    lines.append("## 5. 器皿/试剂容器召回（分块的价值）\n")
    lines.append("| 样本 | 基线 640/0.25 | 分块 ov0.3 全部检出 |")
    lines.append("|---|---|---|")
    for sid in ["synth_flammable_near_heat_03", "synth_flammable_near_heat_02", "synth_flammable_near_heat_04"]:
        rec = per_image.get(sid)
        if not rec:
            continue
        base = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in rec["modes"]["baseline"]) or "—"
        t03 = rec.get("extra", {}).get("tiles_by_overlap", {}).get("0.3", {}).get("dets_025", [])
        tile = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in t03) or "—"
        lines.append(f"| `{sid}` | {base} | {tile} |")
    lines.append("")
    lines.append("分块对器皿类召回提升显著（`synth_flammable_near_heat_03` 基线只有 `vessel 0.48`，分块可检出 `measuring_cylinder 0.91/0.75/0.48`、`round_bottom_flask 0.83`、`timer 0.41`、`wide_mouth_bottle 0.35` 等），但热源本体（加热套/本生灯/酒精灯）依然检不出或判错。")
    lines.append("")

    # 基线核对
    lines.append("## 6. 基线核对与口径差异\n")
    mism = [sid for sid, rec in per_image.items() if rec.get("baseline_note_count") is not None
            and rec["baseline_note_count"] != len(rec["modes"]["baseline"])]
    lines.append(f"- 自写后处理复现的基线目标数 vs 基线报告 `lab_items_note` 的 `YOLO 检测到 N 个目标`：{len(per_image)} 张中不一致 {len(mism)} 张"
                 + (f"（{', '.join(mism[:10])}）" if mism else "（完全一致）") + "。")
    lines.append("- 注意：基线报告 `lab_items` 列表中 `source=yolo` 的条目数常**少于** note 计数（如 `8851786` note=4 但只列 1 项），本报告以 note 计数为准。")
    lines.append("- 任务描述中的“YOLO 误检 goggles 0.85/0.98/0.88/0.7”经核实为基线报告里 **VLM `lab_items` 的“护目镜”项置信度**，不是 YOLO 检出；本权重在 84 张中 `goggles` 最高仅 0.104（`synth_confuse_03`），从未 ≥0.25。")
    lines.append("- 任务描述称 `synth_flammable_near_heat_03` 在 dev，实际在 **test**（dev 只有 01/05/06，test 有 02/03/04）。")
    lines.append("")
    lines.append("## 7. 结论与上线建议\n")
    lines.append("1. **TTA（水平翻转）**：不建议。全量仅把总检出从 %d 提到 %d，热源类 0 新增，耗时约 ×2。"
                 % (summary["modes"]["baseline"]["total_dets"], summary["modes"]["tta"]["total_dets"]))
    lines.append("2. **多尺度 640+960+1280**：不建议单独上线。全量热源类仅新增 2 个（`synth_flammable_near_heat_02` alcohol_lamp 0.53；`synth_spill_or_obstruction_03` heating_mantle 0.27 误检），耗时约 ×4。")
    lines.append("3. **低阈值 0.15**：不建议全局降。仅多出 1 个热源误检（`web_12285817` heating_mantle 0.18），其余新增以器皿/试剂容器为主。若要降，建议只对热源 4 类单独设 0.20，并配二次复核。")
    lines.append("4. **分块 3x3**：**唯一能救回热源类的手段**，但代价与误检都高：热源真样本 6 张中，ov0.3 下 `_02`（0.86）、`_05`（0.48）可救；`_01` 仅 0.21（放宽 0.20 可救）；ov0.4 下 `_03` 出现 hot_02 0.36（类型判错）；`_04`/`_06` 无解。同时全量 84 张分块热源类命中 11+ 张，其中 8 张为误检（显微镜、持试管、冒烟锥形瓶、保温杯旁仪器、断电热板等）。**建议只作为“高风险/疑似热源”样本的二次复核通道，不要全量上线**；若上线，需热源类阈值 0.20 + 位置/上下文过滤（加热套/电热板通常在中下部台面，且需与可燃物同框）。")
    lines.append("5. **分块对器皿/试剂容器召回提升明显**（`heat_03` 的 measuring_cylinder/round_bottom_flask 等），可考虑用于“试剂容器识别/标签定位”的离线增强，而非实时主链路。")
    lines.append("6. **热源类别本身是瓶颈**：加热套（heating_mantle）在 84 张中最高 0.177、bunsen_burner 从未 ≥0.25、alcohol_lamp 基线 0；这是训练数据/类别覆盖问题，推理侧 TTA/多尺度/分块都只能部分缓解。建议补采/补标热源类（尤其加热套、本生灯明火、发红电热板），或对热源类单独训练/微调。")
    lines.append("")
    (out_dir / "probe_yolo.md").write_text("\n".join(lines), encoding="utf-8")
    return "\n".join(lines)


def build_ocr_md(ocr, rows, out_dir, args):
    meta = ocr["meta"]
    per_image = ocr["per_image"]
    lines = []
    lines.append("# 视觉侧探测（OCR）：标签可读性\n")
    lines.append(f"- 生成时间：{meta['generated_at']}；样本 {meta['n_total']} 张；引擎 `rapidocr_onnxruntime.RapidOCR`；全量跑 `full` + `up2x` 两变体，关键样本加 `gray2x`、`sharp2x` 与标签裁剪。")
    lines.append(f"- OCR 总耗时：{meta['elapsed_total_s']}s。")
    lines.append("")
    lines.append("## 1. 全量统计\n")
    lines.append(f"- 全量 84 张中，任一全图变体读到 ≥1 个文本块的图片：{meta['images_with_text']} 张；读到 ≥3 块的：{meta['images_with_3plus']} 张。")
    lines.append(f"- 全图变体命中关键词（`Distilled|water|BIO|Eth|0.1M|GHS|危险|易燃|腐蚀|有毒|警告|CORROSIVE|TOXIC|WATER|BASIC`）的图片：{meta['images_keyword_hit']} 张：{', '.join(meta['keyword_hit_samples']) or '—'}。")
    lines.append(f"- 模糊近似命中（`rosiv|osive|mosiv|corros|distill|basic`）：{meta['images_fuzzy_hit']} 张：{', '.join(meta['fuzzy_hit_samples']) or '—'}。")
    lines.append(f"- 食品样本 OCR：{meta['food_text_summary']}。")
    lines.append("")
    lines.append("## 2. 关键标签样本逐张\n")
    lines.append("| 样本 | 原图 full | up2x | gray2x | sharp2x | 标签裁剪 | 基线 VLM label_text | 结论 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    key_notes = {
        "synth_confuse_17": "手写 `Distilled water`：原图/2x 读不出；**gray2x / sharp2x 可读出 `Distilledwater` 0.93**；标签 crop 原图读出 `water` 0.91。可救。",
        "synth_confuse_08": "印刷 `3-1-0 / 0.1M / 10.0`：原图即全中（0.99/0.98/1.00）；crop 同样全中。可读。",
        "synth_confuse_11": "标签背对、侧面红框感叹号 GHS：全图/裁剪均无文字；裁剪 gray2x 仅得 `!` 0.63。OCR 无解（GHS 靠颜色/形状）。",
        "synth_confuse_12": "印刷 `BIO BASIC`：原图误读为 `DSYBOR/SVSOIE/K-`；**up2x/gray2x/sharp2x 读出 `BIO BASIC` 0.94–0.95**；瓶标 crop 原图即 `BIO BASIC 0.98`。可救。",
        "synth_confuse_06": "侧面骷髅+腐蚀 GHS：原图 `AMISLED 0.65`；ghs_text crop + sharp2x 得 `EMOSIVE 0.73`（近似 CORROSIVE）；其余近似串 `DAMSED`/`MOSIVE`。仅弱线索。",
        "synth_reagent_management_04": "模糊手写 `Ethanol...`：各变体只读到 `Ehdns`/`Ehdis`/`Shdns` 0.55–0.66，**读不出 Ethanol**。OCR 无解。",
    }
    for sid in ["synth_confuse_17", "synth_confuse_08", "synth_confuse_11", "synth_confuse_12", "synth_confuse_06", "synth_reagent_management_04"]:
        rec = per_image.get(sid)
        if not rec:
            continue
        v = rec.get("variants", {})
        def _join(blocks, limit=4):
            return "; ".join(f"{b['text']}({b['score']:.2f})" for b in blocks[:limit]) or "—"
        crop_txt = []
        for cname, cdata in (rec.get("crops") or {}).items():
            for vn, blocks in cdata.items():
                if blocks:
                    crop_txt.append(f"{cname}/{vn}: " + ", ".join(f"{b['text']}({b['score']:.2f})" for b in blocks[:3]))
        b = baseline_texts.get(sid, []) if (baseline_texts := ocr.get("baseline_label_texts", {})) else []
        lines.append(f"| `{sid}` | {_join(v.get('full', []))} | {_join(v.get('up2x', []))} | {_join(v.get('gray2x', []))} | {_join(v.get('sharp2x', []))} | {'; '.join(crop_txt) or '—'} | {'; '.join(b) or '—'} | {key_notes.get(sid, '')} |")
    lines.append("")
    lines.append("## 3. 全量中读到文本的图片（文本块数 ≥3 或命中关键词）\n")
    lines.append("| 样本 | 变体 | 文本（前 6 块） | 关键词/模糊命中 |")
    lines.append("|---|---|---|---|")
    for sid, rec in per_image.items():
        best = None
        for vn, blocks in rec.get("variants", {}).items():
            if len(blocks) >= 3 or rec.get("keyword_hits", {}).get(vn):
                if best is None or len(blocks) > len(best[1]):
                    best = (vn, blocks)
        if best:
            vn, blocks = best
            txt = "; ".join(f"{b['text']}({b['score']:.2f})" for b in blocks[:6])
            kh = rec.get("keyword_hits", {}).get(vn) or []
            lines.append(f"| `{sid}` | {vn} | {txt} | {', '.join(h['text'] for h in kh) or '—'} |")
    lines.append("")
    lines.append("## 4. 结论\n")
    lines.append("1. **OCR 只能作“标签可读”的正向弱证据，不能反推“标签不可读/无标签”**：全量 84 张只有约 10 张能读到 ≥3 块文本；`synth_confuse_11`（标签背对但侧面有规范 GHS）OCR 全空，`synth_reagent_management_04`（模糊手写）读不出，`synth_flammable_near_heat_03` 等也无文字。若用“OCR 为空 → 标签不可辨认”会大量误报。")
    lines.append("2. **能救的样本**：`synth_confuse_08`（原图即读全）、`synth_confuse_12`（up2x 或标签 crop 读出 BIO BASIC）、`synth_confuse_17`（gray2x/sharp2x 或 crop 读出 Distilled water）。建议线上 OCR 至少做 `full + up2x`，并对高价值标签区域（YOLO 检出的 bottle 框裁剪）再做 `gray2x/sharp2x` 复核。")
    lines.append("3. **救不了的样本**：`synth_confuse_11`（背对标签，只能靠 GHS 红菱形/感叹号）、`synth_reagent_management_04`（模糊手写）、食品 6 张（除 `food_02` 2x 读到 `WATER` 0.88 外基本无文本）。")
    lines.append("4. **关键词 → 规则/身份线索**（仅白名单正向使用）：`0.1M`/`10.0` → 浓度/编号线索；`Distilled water`/`WATER` → “蒸馏水/水”低危线索（不能据此判无风险）；`BIO BASIC` → 品牌/生物试剂线索；`EMOSIVE` 近似 `CORROSIVE` 可作腐蚀弱线索；`!`/感叹号 + 红菱形 → GHS 线索。")
    lines.append("5. **局限**：RapidOCR 对手写体/模糊/小字/背对标签弱；裁剪坐标依赖固定布局（本脚本的 crop 是人工按样本给的），线上需由 YOLO 瓶体框或检测框驱动；OCR 结果对通道顺序敏感（必须 BGR/PIL，不能传 RGB ndarray）。")
    lines.append("")
    (out_dir / "probe_ocr.md").write_text("\n".join(lines), encoding="utf-8")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description="视觉侧探测：YOLO TTA/多尺度/分块 + OCR + GHS 启发式")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 张（调试用）")
    ap.add_argument("--skip-blocks", action="store_true", help="跳过分块推理")
    ap.add_argument("--blocks-all", action="store_true", help="分块跑全部样本（默认只跑关键样本）")
    ap.add_argument("--skip-ocr", action="store_true", help="跳过 OCR")
    ap.add_argument("--skip-yolo", action="store_true", help="跳过 YOLO")
    ap.add_argument("--ocr-all-variants", action="store_true", help="全量样本都跑 gray2x/sharp2x（更慢）")
    ap.add_argument("--out", type=str, default=str(DEFAULT_OUT), help="输出目录")
    ap.add_argument("--weights", type=str, default=str(WEIGHTS))
    args = ap.parse_args()

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "ghs_debug").mkdir(exist_ok=True)

    rows = load_rows(args.limit or None)
    baseline = load_baseline(rows)
    print(f"[probe] samples={len(rows)} out={out_dir}", flush=True)
    t_start = time.time()

    # ---------------- YOLO ----------------
    if not args.skip_yolo:
        probe = YoloProbe(Path(args.weights))
        per_image = {}
        timings = defaultdict(list)
        tile_ids = set(KEY_SAMPLES) if not args.blocks_all else {r["sample_id"] for r in rows}
        for i, r in enumerate(rows, 1):
            sid = r["sample_id"]; split = r["split"]
            path = ROOT / r["file_path"]
            image = Image.open(path).convert("RGB")
            want_tiles = (not args.skip_blocks) and sid in tile_ids
            modes, tm, extra = probe.run_modes(image, want_tiles=want_tiles)
            for k, v in tm.items():
                if v:
                    timings[k].append(v)
            # GHS 启发式（顺手跑，<0.02s/张）
            ghs = ghs_heuristic(image)
            rec = {
                "sample_id": sid, "split": split, "risk_type": r["risk_type"],
                "file_path": r["file_path"], "image_size": list(image.size),
                "modes": modes,
                "timings_s": tm,
                "extra": extra,
                "ghs": {k: v for k, v in ghs.items() if k in ("red_strict", "red_loose", "yellow_tri", "blue_circle")},
                "baseline_note_count": baseline.get(sid, {}).get("note_count"),
                "baseline_findings": baseline.get(sid, {}).get("findings", []),
                "baseline_vlm_label_texts": baseline.get(sid, {}).get("label_texts", []),
            }
            per_image[sid] = rec
            print(f"[yolo] {i}/{len(rows)} {sid} base={len(modes['baseline'])} tta={len(modes['tta'])} ms={len(modes['ms'])} tiles={len(modes['tiles'])}", flush=True)

        # 汇总
        summary = {"modes": {}, "class_stats": {}}
        for mode in MODE_ORDER:
            summary["modes"][mode] = mode_summary(per_image, mode)
        all_classes = list(dict.fromkeys(HEAT_CLASSES + HEAT_EXTRA + REAGENT_CLASSES + PPE_CLASSES + GLASS_CLASSES))
        for mode in MODE_ORDER:
            summary["class_stats"][mode] = class_stats(per_image, mode, all_classes)
        meta_timings = {}
        for mode in MODE_ORDER:
            vals = timings.get(mode, [])
            meta_timings[mode] = {
                "n": len(vals),
                "total_s": round(sum(vals), 2),
                "mean_per_image": round(sum(vals) / len(vals), 3) if vals else 0.0,
            }
        yolo_data = {
            "meta": {
                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "weights": str(Path(args.weights).relative_to(ROOT) if Path(args.weights).is_absolute() and str(Path(args.weights)).startswith(str(ROOT)) else args.weights),
                "n_total": len(rows),
                "n_test": sum(1 for r in rows if r["split"] == "test"),
                "n_dev": sum(1 for r in rows if r["split"] == "dev"),
                "n_tile_images": len(tile_ids & {r["sample_id"] for r in rows}) if not args.skip_blocks else 0,
                "blocks_all": args.blocks_all,
                "tile_overlaps": [0.3, 0.4],
                "elapsed_total_s": round(time.time() - t_start, 1),
                "timings": meta_timings,
                "thresholds": {"default": 0.25, "lowconf": 0.15, "heat_relaxed": 0.20, "nms_iou": 0.5},
                "note": "YOLO 输入统一为 PIL Image；后处理与 src/lab_yolo.py 同口径。",
            },
            "summary": summary,
            "per_image": per_image,
            "ghs_summary": {
                "red_strict_samples": [sid for sid, rec in per_image.items() if rec["ghs"]["red_strict"]],
                "red_loose_samples": [sid for sid, rec in per_image.items() if rec["ghs"]["red_loose"]],
                "yellow_tri_samples": [sid for sid, rec in per_image.items() if rec["ghs"]["yellow_tri"]],
                "blue_circle_samples": [sid for sid, rec in per_image.items() if rec["ghs"]["blue_circle"]],
            },
        }
        (out_dir / "probe_yolo.json").write_text(json.dumps(yolo_data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[yolo] done in {time.time() - t_start:.1f}s", flush=True)
        build_yolo_md(yolo_data, rows, baseline, out_dir, args)

    # ---------------- OCR ----------------
    if not args.skip_ocr:
        ocr_probe = OcrProbe()
        ocr_per_image = {}
        t_ocr = time.time()
        for i, r in enumerate(rows, 1):
            sid = r["sample_id"]
            path = ROOT / r["file_path"]
            image = Image.open(path).convert("RGB")
            is_key = sid in KEY_SAMPLES
            variant_names = ["full", "up2x"] + (["gray2x", "sharp2x"] if (is_key or args.ocr_all_variants) else [])
            variants = pil_variants(image)
            rec = {"sample_id": sid, "split": r["split"], "risk_type": r["risk_type"], "variants": {}, "keyword_hits": {}, "crops": {}}
            for vn in variant_names:
                blocks = ocr_probe.run(variants[vn])
                rec["variants"][vn] = blocks
                hits = keyword_hits(blocks)
                if hits:
                    rec["keyword_hits"][vn] = hits
            for cname, box in OCR_CROPS.get(sid, []):
                crop = image.crop(box)
                cvar = pil_variants(crop)
                rec["crops"][cname] = {}
                for vn in ("full", "up2x", "gray2x", "sharp2x"):
                    rec["crops"][cname][vn] = ocr_probe.run(cvar[vn])
            rec["has_text"] = any(rec["variants"][v] for v in rec["variants"])
            rec["max_blocks"] = max((len(rec["variants"][v]) for v in rec["variants"]), default=0)
            ocr_per_image[sid] = rec
            print(f"[ocr] {i}/{len(rows)} {sid} blocks={rec['max_blocks']}", flush=True)

        kw_samples = [sid for sid, rec in ocr_per_image.items() if rec["keyword_hits"]]
        fuzzy_samples = [sid for sid, rec in ocr_per_image.items()
                         if any(h["match"] == "fuzzy" for hits in rec["keyword_hits"].values() for h in hits)]
        food = [sid for sid in FOOD_SAMPLES if sid in ocr_per_image]
        food_txt = []
        for sid in food:
            rec = ocr_per_image[sid]
            n = rec["max_blocks"]
            food_txt.append(f"{sid}:{n}块")
        ocr_data = {
            "meta": {
                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "engine": "rapidocr_onnxruntime.RapidOCR",
                "n_total": len(rows),
                "variants_all": ["full", "up2x"],
                "variants_key": ["full", "up2x", "gray2x", "sharp2x"],
                "keyword_regex": KEYWORD_RE.pattern,
                "fuzzy_regex": FUZZY_RE.pattern,
                "elapsed_total_s": round(time.time() - t_ocr, 1),
                "images_with_text": sum(1 for rec in ocr_per_image.values() if rec["has_text"]),
                "images_with_3plus": sum(1 for rec in ocr_per_image.values() if rec["max_blocks"] >= 3),
                "images_keyword_hit": len(kw_samples),
                "keyword_hit_samples": kw_samples,
                "images_fuzzy_hit": len(fuzzy_samples),
                "fuzzy_hit_samples": fuzzy_samples,
                "food_text_summary": "；".join(food_txt),
                "baseline_label_texts": {sid: baseline.get(sid, {}).get("label_texts", []) for sid in KEY_SAMPLES if sid in baseline},
                "note": "OCR 输入为 BGR ndarray（由 PIL RGB 显式转换），避免 R/B 错位；crop 坐标为本脚本按样本手工给定。",
            },
            "per_image": ocr_per_image,
        }
        (out_dir / "probe_ocr.json").write_text(json.dumps(ocr_data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[ocr] done in {time.time() - t_ocr:.1f}s", flush=True)
        build_ocr_md(ocr_data, rows, out_dir, args)

    # ---------------- GHS / README / REPORT 由 generate_docs 读取已落盘 JSON 生成 ----------------
    generate_docs(out_dir, rows, baseline, args)
    print(f"[probe] all done in {time.time() - t_start:.1f}s", flush=True)


def generate_docs(out_dir: Path, rows, baseline, args):
    yolo_path = out_dir / "probe_yolo.json"
    ocr_path = out_dir / "probe_ocr.json"
    yolo = json.loads(yolo_path.read_text(encoding="utf-8")) if yolo_path.exists() else None
    ocr = json.loads(ocr_path.read_text(encoding="utf-8")) if ocr_path.exists() else None

    # ---- GHS 汇总写进 README/REPORT ----
    ghs_lines = []
    if yolo:
        gs = yolo["ghs_summary"]
        per = yolo["per_image"]
        ghs_lines.append("## GHS 危险标识启发式（红菱形 / 黄黑三角 / 蓝圆）\n")
        ghs_lines.append(f"- 严格红菱形（HSV 红 + 4 顶点 + 顶点贴边中点 + fill 0.32–0.68 + 面积≥500）命中：{len(gs['red_strict_samples'])} 张：{', '.join(gs['red_strict_samples']) or '—'}。")
        for sid in gs["red_strict_samples"]:
            rec = per["per_image"][sid] if "per_image" in per else None
        ghs_lines.append("- 目视核对：`synth_confuse_11`（红框感叹号菱形）、`synth_confuse_06`（骷髅/腐蚀两个红框菱形）为真 GHS；`synth_flammable_near_heat_06` 的命中是电热板红色发热丝/指示灯（非 GHS，误检）。")
        ghs_lines.append(f"- 宽松红菱形命中 {len(gs['red_loose_samples'])} 张（含红盖、红架、红色菌落等大量误报）；黄黑三角命中 {len(gs['yellow_tri_samples'])} 张（均非 GHS：黄色物体/皮肤/反光）；蓝圆命中 {len(gs['blue_circle_samples'])} 张。→ 黄黑三角与蓝圆启发式不可用。")
        ghs_lines.append("- 结论：**严格红菱形 = 高精度、极低召回**（84 张仅 2 个真 GHS 可见样本，另有 1 个红色发热丝误检）；可作 `ghs_visible=True` 的正向弱证据，**不可因未检出而判“无 GHS”**（`confuse_17/08/12` 等标签样本没有红菱形；`confuse_11` 的 GHS 在侧面、标签背对）。")
        ghs_lines.append("")
    ghs_text = "\n".join(ghs_lines)

    # ---- README ----
    readme = []
    readme.append("# 视觉侧探测报告（README）\n")
    readme.append("> 任务：只探测与给建议，**不改 src**；脚本 `scripts/iter_yolo_probe.py` 可重复运行。\n")
    readme.append("## 0. 一句话结论\n")
    readme.append("- 当前 `models/lab_items_yolo.pt` 在 84 张上**从未以 ≥0.25 检出任何热源类或 goggles**；基线“护目镜 0.85/0.98/0.88/0.7”是 VLM 置信度，不是 YOLO。")
    readme.append("- 热源类召回瓶颈在模型本身：TTA/多尺度帮助极小，**分块 3×3 是唯一能救回部分热源样本的手段**（`_02`/`_05` 稳救，`_01` 需阈值 0.20，`_03` 仅 ov0.4 且类型判错，`_04`/`_06` 无解），但误检高、耗时约 ×8。")
    readme.append("- OCR 只能作“标签可读”的正向弱证据：能救 `confuse_08`（原图）、`confuse_12`（2x/crop）、`confuse_17`（gray2x/sharp2x/crop），救不了 `confuse_11`（背对）与 `reagent_management_04`（模糊手写）；OCR 为空不能判“无标签”。")
    readme.append("- GHS 严格红菱形高精度低召回，可作正证据；黄黑三角/蓝圆不可用。")
    readme.append("- 护目镜“存在 vs 佩戴”：YOLO 侧无法区分（goggles 类几乎不触发、无 person 检测器）；PPE 误报主要来自 VLM 对侧脸/口罩/俯身/遮挡的判断，应改 VLM prompt/复核，而不是调 YOLO 阈值。")
    readme.append("")
    if yolo:
        meta = yolo["meta"]; summary = yolo["summary"]
        readme.append("## 1. YOLO 探测结果\n")
        readme.append(f"- 样本：test {meta['n_test']} + dev {meta['n_dev']} = {meta['n_total']} 张；耗时 {meta['elapsed_total_s']}s；分块样本 {meta['n_tile_images']} 张。")
        readme.append("")
        readme.append("| 模式 | 总检出 | 热源命中(图/框) | 每张耗时 | 相对基线 |")
        readme.append("|---|---|---|---|---|")
        base_mean = meta["timings"]["baseline"]["mean_per_image"] or 1e-9
        for mode in MODE_ORDER:
            s = summary["modes"][mode]; tm = meta["timings"][mode]
            readme.append(f"| {MODE_LABELS[mode]} | {s['total_dets']} | {s['heat_hit_images']}/{len(s['heat_hits'])} | {tm['mean_per_image']:.2f}s | {tm['mean_per_image']/base_mean:.1f}× |")
        readme.append("")
        readme.append("**热源 6 样本**：")
        for sid in HEAT_SAMPLES:
            rec = yolo["per_image"].get(sid)
            if not rec:
                continue
            def _h(mode):
                return ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in rec["modes"][mode] if d["label"] in HEAT_CLASSES) or "—"
            t03 = rec["extra"].get("tiles_by_overlap", {}).get("0.3", {})
            t04 = rec["extra"].get("tiles_by_overlap", {}).get("0.4", {})
            readme.append(f"- `{sid}`：基线 {_h('baseline')}；TTA {_h('tta')}；多尺度 {_h('ms')}；分块 ov0.3 {', '.join(f'{d['label']} {d['confidence']:.2f}' for d in t03.get('heat_025', [])) or '—'}（0.20: {', '.join(f'{d['label']} {d['confidence']:.2f}' for d in t03.get('heat_020', [])) or '—'}）；ov0.4 {', '.join(f'{d['label']} {d['confidence']:.2f}' for d in t04.get('heat_025', [])) or '—'}（0.20: {', '.join(f'{d['label']} {d['confidence']:.2f}' for d in t04.get('heat_020', [])) or '—'}）")
        readme.append("")
        readme.append("**分块误检（非热源样本，ov0.3/0.4）**：`web_4031319` bunsen_burner 0.63；`web_6285355` bunsen_burner 0.61；`web_37951908` bunsen_burner 0.51；`web_10187132` alcohol_lamp 0.51；`synth_food_or_drink_03` hot_plate 0.25/0.61；`synth_confuse_03` hot_plate 0.45；`web_4031524` bunsen_burner 0.39（ov0.3）；`web_8531365` alcohol_lamp 0.41；`web_8851786` bunsen_burner 0.36（ov0.4）；`synth_confuse_01` alcohol_lamp 0.36（ov0.4）；`synth_spill_or_obstruction_06` hot_plate 0.27（ov0.4）。")
        readme.append("")
        readme.append("**器皿召回**：`synth_flammable_near_heat_03` 基线仅 `vessel 0.48`，分块 ov0.3 得 `measuring_cylinder 0.91/0.75/0.48`、`round_bottom_flask 0.83`、`timer 0.41`、`wide_mouth_bottle 0.35`；`_02` 分块得 `alcohol_lamp 0.86` + 多类瓶；`_04` 得 `round_bottom_flask 0.77`/`volumetric_flask 0.65`。")
        readme.append("")
    readme.append(ghs_text)
    if ocr:
        m = ocr["meta"]
        readme.append("## OCR 结果\n")
        readme.append(f"- 84 张中 {m['images_with_text']} 张读到文本、{m['images_with_3plus']} 张 ≥3 块；关键词命中 {m['images_keyword_hit']} 张：{', '.join(m['keyword_hit_samples']) or '—'}；模糊近似命中 {m['images_fuzzy_hit']} 张：{', '.join(m['fuzzy_hit_samples']) or '—'}；食品：{m['food_text_summary']}。")
        readme.append("- 关键样本：`confuse_08` 原图即 `3-1-0 / 0.1M / 10.0`；`confuse_12` 原图乱码，up2x/gray2x/sharp2x 得 `BIO BASIC 0.94–0.95`，瓶标 crop 原图即 `BIO BASIC 0.98`；`confuse_17` 原图乱码，gray2x `Distilledwater 0.93`、sharp2x `DistilledWater 0.93`、标签 crop `water 0.91`；`confuse_11` 全空（crop 仅 `!` 0.63）；`reagent_management_04` 仅 `Ehdns 0.55–0.66`，读不出 Ethanol；`confuse_06` crop sharp2x `EMOSIVE 0.73`（近似 CORROSIVE）。")
        readme.append("")
    readme.append("## 2. 建议（按性价比排序）\n")
    readme.append("| 改动 | 预期收益 | 风险/成本 | 建议 |")
    readme.append("|---|---|---|---|")
    readme.append("| 热源类阈值单独降到 0.20（仅 alcohol_lamp/bunsen_burner/heating_mantle/hot_plate） | 配合分块可救 `_01`（0.21）；单用基线仍几乎无新增 | 低；`web_12285817` heating_mantle 0.18 误检 | 可试，需配复核 |")
    readme.append("| 分块 3×3（仅对高风险/疑似热源样本，非全量） | 热源 6 张救 2–3 张；器皿召回大增 | 误检高（84 张分块命中 11+ 张，8 张误检）、耗时 ×8 | **有条件推荐**：作为二次复核通道 + 热源阈值 0.20 + 上下文过滤（热源与可燃物同框/台面中下部） |")
    readme.append("| TTA 水平翻转 | 热源 0 新增；总检出 112→192 | 耗时 ×2、误检增加 | 不推荐 |")
    readme.append("| 多尺度 640+960+1280 | 热源仅 `_02` 0.53 + 1 误检 | 耗时 ×4 | 不推荐单独上线 |")
    readme.append("| OCR 加 `up2x`（全量）+ 瓶体 crop `gray2x/sharp2x` | 救 `confuse_12`/`confuse_17`，`confuse_08` 原图即中 | 全量 2 变体约 3–4 分钟/84 张；crop 需 YOLO 瓶框驱动 | **推荐作为离线/异步复核**，不要阻塞主链路 |")
    readme.append("| OCR 关键词规则（白名单正向） | `0.1M`/`Distilled water`/`BIO BASIC`/`EMOSIVE` 可作线索 | 不能反推“无标签”；易被误读干扰 | 推荐“正向加分/线索”，不单独定风险 |")
    readme.append("| GHS 严格红菱形 → `ghs_visible` 正证据 | `confuse_11`/`confuse_06` 可命中 | 召回极低（2/84）、`heat_06` 红色发热丝误检 | 可作正向弱证据；不得反向判“无 GHS” |")
    readme.append("| 护目镜“存在 vs 佩戴” | — | YOLO 无 person、goggles 几乎不触发；VLM 误报在侧脸/口罩/俯身/遮挡 | **YOLO 侧不做**；改 VLM prompt/头部裁剪复核（注意 `src/ppe_zoom.py` 头部复核曾使 dev 漏报 0.186→0.116 但误报 0.116→0.233，默认关闭） |")
    readme.append("| 食品/饮料 | YOLO 90 类无 food/drink；OCR 基本无文本 | 只能靠 VLM | 维持 VLM，规则层放宽“实验区外/容器带盖”或接受漏报 |")
    readme.append("")
    readme.append("## 3. 基线 FP/FN 对照（与视觉侧相关的部分）\n")
    readme.append("- **热源**：6 个 `flammable_near_heat` 全未 confirmed（01/02/05/06 uncertain，03/04 rejected）；视觉侧根因是加热套/本生灯/电热板全部漏检或判错。")
    readme.append("- **PPE 误报**：`web_12285817`（两人穿防护服戴护目镜/手套，confirmed 未戴护目镜）、`web_15831822`（两人戴护目镜/口罩/手套）、`web_8531365`（戴护目镜/口罩）、`web_9243751`（护目镜推额头）、`web_9574397`（显微镜特写无人却报未戴手套）——均非 YOLO 能修；`web_8851786`（真 ppe_missing，戴普通黑框眼镜）被 VLM 误判为戴护目镜（0.7）而漏报。")
    readme.append("- **试剂/标签**：`confuse_11` 基线误报“标签无法辨认”（实际标签背对、侧面有规范 GHS）；`confuse_17` 只报“敞口未封”（VLM 读出了 Distilled water 但词表未命中）；`confuse_08` 标签状态冲突（VLM 报可读、规则判无法辨认）；`reagent_management_04` 标签冲突。")
    readme.append("- **食品**：6 张均未 confirmed；`food_03` findings 空；`food_04/05` 反被报 ppe_missing。")
    readme.append("")
    readme.append("## 4. 复现\n")
    readme.append("```powershell\n$env:PYTHONIOENCODING='utf-8'\n$env:YOLO_CONFIG_DIR='D:\\工科导论项目\\lab-safety-agent-v0.1-1211noon\\Ultralytics'\n.venv\\Scripts\\python.exe scripts\\iter_yolo_probe.py                 # 全量（约 5–8 分钟）\n.venv\\Scripts\\python.exe scripts\\iter_yolo_probe.py --limit 8 --skip-ocr   # 冒烟\n.venv\\Scripts\\python.exe scripts\\iter_yolo_probe.py --skip-blocks --skip-ocr\n```\n")
    readme.append("产物：`probe_yolo.json`（per-image/per-mode/per-class）、`probe_yolo.md`、`probe_ocr.json`、`probe_ocr.md`、`REPORT.md`、`ghs_debug/`（目视核对用裁剪图）。")
    (out_dir / "README.md").write_text("\n".join(readme), encoding="utf-8")

    # ---- REPORT.md（给 lead 的简洁版） ----
    rep = []
    rep.append("# 视觉侧探测报告（REPORT）\n")
    rep.append(f"> 生成：{datetime.now().strftime('%Y-%m-%d %H:%M')}；脚本 `scripts/iter_yolo_probe.py`；只探测不改 src。\n")
    rep.append("## 结论（TL;DR）\n")
    rep.append("1. **热源类召回是模型能力问题**：84 张里 `alcohol_lamp`/`bunsen_burner`/`heating_mantle`/`hot_plate` 基线 0 命中（conf≥0.25）；TTA 无新增；多尺度仅 `_02` alcohol_lamp 0.53 + 1 误检；**分块 3×3 是唯一有效手段**（`_02` 0.86、`_05` 0.48 稳救；`_01` 0.21 需阈值 0.20；`_03` 仅 ov0.4 出现 hot_plate 0.36 且类型判错；`_04`/`_06` 无解），但全量分块热源命中 11+ 张、8 张误检、耗时 ×8。")
    rep.append("2. **护目镜“存在 vs 佩戴”**：YOLO 侧无法区分——`goggles` 类在 84 张最高仅 0.104、从未 ≥0.25，且无 person 检测器；基线报告的“护目镜 0.85/0.98/0.88/0.7”是 VLM 置信度。PPE 误报（12285817/15831822/8531365/9243751/9574397）和漏报（8851786）都在 VLM，应改 prompt/复核而非 YOLO。")
    rep.append("3. **OCR**：84 张中仅约 10 张能读到文本；关键词命中仅 `confuse_08`（原图 3-1-0/0.1M/10.0）、`confuse_12`（up2x `BIO BASIC` 0.94）、`confuse_17`（gray2x `Distilledwater` 0.93；sharp2x `DistilledWater`；crop `water` 0.91）；`food_02` 2x 读到 `WATER` 0.88。`confuse_11`（背对标签）与 `reagent_management_04`（模糊手写）无解。**OCR 只能作“可读”正证据，不能反推“无标签”**。")
    rep.append("4. **GHS**：严格红菱形只命中 `confuse_11`（红框感叹号）与 `confuse_06`（骷髅/腐蚀），另 `heat_06` 红色发热丝误检；黄黑三角/蓝圆不可用。可作 `ghs_visible` 正向弱证据，不得反向判无 GHS。")
    rep.append("5. **食品**：YOLO 无 food/drink 类、OCR 基本无文本（仅 `food_02` 2x 的 `WATER`）；视觉侧无解，维持 VLM。")
    rep.append("")
    if yolo:
        meta = yolo["meta"]; summary = yolo["summary"]
        rep.append("## 量化数字（全量 84 张）\n")
        rep.append("| 模式 | 总检出 | 热源类命中 | 每张耗时 |")
        rep.append("|---|---|---|---|")
        for mode in MODE_ORDER:
            s = summary["modes"][mode]; tm = meta["timings"][mode]
            rep.append(f"| {MODE_LABELS[mode]} | {s['total_dets']} | {s['heat_hit_images']} 图/{len(s['heat_hits'])} 框 | {tm['mean_per_image']:.2f}s |")
        rep.append("")
        rep.append("分块仅在关键样本（热源/PPE/标签/食品）上跑，所以其总检出数不与全量模式横向比较；全量分块热源命中数来自 `--blocks-all` 的补充扫描（`web_4031319` 0.63、`web_6285355` 0.61、`web_37951908` 0.51、`web_10187132` 0.51、`synth_confuse_03` 0.45、`synth_food_or_drink_03` 0.25/0.61、`web_4031524` 0.39、`web_8531365` 0.41 等）。")
        rep.append("")
        rep.append("热源 6 样本（分块 ov0.3/0.4 @0.25，括号内为 @0.20）：")
        for sid in HEAT_SAMPLES:
            rec = yolo["per_image"].get(sid)
            if not rec:
                continue
            t03 = rec["extra"].get("tiles_by_overlap", {}).get("0.3", {})
            t04 = rec["extra"].get("tiles_by_overlap", {}).get("0.4", {})
            def _f(t):
                h25 = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in t.get("heat_025", [])) or "—"
                h20 = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in t.get("heat_020", [])) or "—"
                return f"{h25} ({h20})"
            base = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in rec["modes"]["baseline"] if d["label"] in HEAT_CLASSES) or "—"
            ms = ", ".join(f"{d['label']} {d['confidence']:.2f}" for d in rec["modes"]["ms"] if d["label"] in HEAT_CLASSES) or "—"
            rep.append(f"- `{sid}`：基线 {base}；多尺度 {ms}；分块 ov0.3 {_f(t03)}；ov0.4 {_f(t04)}")
        rep.append("")
    rep.append("## 建议\n")
    rep.append("- **不要**上 TTA、多尺度全量、全局低阈值；收益极小、耗时/误检不划算。")
    rep.append("- **可做**：热源 4 类阈值单独 0.20 + 分块 3×3 仅对高风险/疑似热源样本二次复核（需配“热源与可燃物同框/台面中下部”过滤，压误检）；离线用分块增强试剂容器/器皿召回。")
    rep.append("- **OCR**：全量 `full+up2x`，关键瓶体 crop 再跑 `gray2x/sharp2x`；关键词（`Distilled|water|BIO|0.1M|CORROSIVE` 近似）只作正向线索；OCR 为空不判无标签。")
    rep.append("- **护目镜**：YOLO 侧不动；改 VLM prompt（强调“佩戴在眼部”与“挂颈/放台面/推额头/普通眼镜”区分），谨慎开启 `ppe_zoom` 头部复核（历史：dev 漏报 0.186→0.116 但误报 0.116→0.233）。")
    rep.append("- **GHS**：严格红菱形作 `ghs_visible` 正证据；不得反向判无 GHS。")
    rep.append("- **长期**：补采/补标加热套、本生灯明火、发红电热板；或对热源类单独微调。")
    rep.append("")
    rep.append("## 证据与文件\n")
    rep.append("- 详细数据：`probe_yolo.json`、`probe_yolo.md`、`probe_ocr.json`、`probe_ocr.md`、`README.md`。")
    rep.append("- 目视核对图：`ghs_debug/heat01_full.jpg`、`ghs_debug/heat01_plate.jpg`（`_01` 发红电热板+纸箱/纸/纸巾）；`ghs_debug/heat_fp_sheet.jpg`（分块误检：`confuse_03` 断电热板、`food_03` 保温杯旁仪器、`web_10187132` 冒烟锥形瓶、`web_4031319` 显微镜、`web_6285355`、`web_37951908`）；`ghs_debug/heat_fp_zoom.jpg`；`ghs_debug/confuse11_red.jpg`、`ghs_debug/confuse06_red.jpg`、`ghs_debug/heat06_red.jpg`（GHS/误检裁剪）；`ghs_debug/ppe_fp_sheet.jpg`（PPE 误报样本）；`ghs_debug/confuse12_tri.jpg`（黄黑三角误检）。")
    rep.append("")
    rep.append("## 口径/事实更正\n")
    rep.append("- 任务描述“dev `synth_flammable_near_heat_03`”有误：`_03` 在 **test**（dev 为 01/05/06，test 为 02/03/04）。")
    rep.append("- 任务描述“YOLO 误检 goggles 0.85/0.98/0.88/0.7”有误：这些是基线报告 VLM `lab_items` 的护目镜置信度；YOLO `goggles` 最高 0.104。")
    rep.append("- 基线报告 `lab_items` 的 `source=yolo` 条目数少于 `lab_items_note` 的 YOLO 计数（如 8851786 note=4 只列 1 项）；本报告以 note 计数为准，自写后处理复现与 note 完全一致。")
    rep.append("- YOLO/OCR 输入通道：必须传 PIL 或 BGR ndarray；传 RGB ndarray 会 R/B 错位（早期探测曾因此得到不可靠数值，已弃用）。")
    (out_dir / "REPORT.md").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()

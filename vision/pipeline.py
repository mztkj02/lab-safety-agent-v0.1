"""YOLO + Mirage + 中文 OCR 联合感知流水线。

一张图进去，输出：
  annotated.jpg   YOLO 精确框（绿）+ Mirage 掩码（青）+ 中文 OCR（红）+ Mirage 文字（黄）
  result.json     YOLO 检测 + Mirage 结构化理解 + RapidOCR 文字 + 融合结果 + 运行参数
  report.md       中文报告，可直接用于工科导论展示

用法:
  python pipeline.py 图片路径 [--out 输出目录] [--conf 0.25]
  python pipeline.py 目录路径 --batch          # 批量：模型只加载一次

依赖: onnxruntime, numpy, pillow, cactus-compute, rapidocr-onnxruntime
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from yolo_onnx import YoloOnnx  # noqa: E402
from ocr_cn import CnOcr, has_cjk  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_YOLO = r"D:\XHHinfo\models\yolov8n.onnx"
MIN_SHORT_SIDE = 32          # below this, semantic output is not trustworthy
MAX_DETECTIONS = 300         # hard cap, keeps a silly --conf from exploding


def err(msg):
    """Errors go to stderr so `2>` can capture them."""
    print(msg, file=sys.stderr)


# ---------------------------------------------------------------- helpers
def iou_xyxy(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    ua = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    ub = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    return inter / (ua + ub - inter + 1e-9)


def mirage_bbox_to_xyxy(bb, w, h):
    """Mirage uses a 0-1000 scale relative to the image."""
    return [bb[0] / 1000.0 * w, bb[1] / 1000.0 * h, bb[2] / 1000.0 * w, bb[3] / 1000.0 * h]


def get_font(size):
    for p in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_image(path):
    """Open an image robustly: EXIF-rotated, RGB, and with a clear error if bad."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)   # honour phone-photo orientation
        return np.array(im.convert("RGB"))


def draw_all(rgb, yolo_dets, mirage, path_out, ocr_blocks=None):
    img = Image.fromarray(rgb).convert("RGB")
    W, H = img.size
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    font = get_font(max(13, W // 45))
    lw = max(3, W // 320)          # 3 px floor: thinner lines die in JPEG chroma subsampling

    # Mirage masks: translucent fill + thin outline
    for o in mirage.get("objects", []):
        mask = o.get("mask") or []
        if len(mask) < 6:
            continue
        pts = [(mask[i] / 1000.0 * W, mask[i + 1] / 1000.0 * H) for i in range(0, len(mask) - 1, 2)]
        d.polygon(pts, fill=(0, 200, 255, 55), outline=(0, 200, 255, 150))

    # YOLO boxes: solid + Chinese label
    for det in yolo_dets:
        x1, y1, x2, y2 = det["bbox_xyxy"]
        d.rectangle([x1, y1, x2, y2], outline=(0, 255, 90, 255), width=lw)
        label = f"{det['name_cn']} {det['score']:.2f}"
        tw = d.textlength(label, font=font)
        ty = max(0, y1 - font.size - 4)
        d.rectangle([x1, ty, x1 + tw + 8, ty + font.size + 5], fill=(0, 160, 60, 210))
        d.text((x1 + 4, ty + 1), label, font=font, fill=(255, 255, 255, 255))

    # Mirage text: yellow boxes (low-confidence reference only)
    for t in mirage.get("text", []):
        bb = t.get("bbox") or []
        if len(bb) != 4:
            continue
        x1, y1, x2, y2 = mirage_bbox_to_xyxy(bb, W, H)
        d.rectangle([x1, y1, x2, y2], outline=(255, 220, 0, 255), width=lw)
        s = t.get("string", "")
        if s:
            d.text((x1 + 2, max(0, y1 - font.size - 3)), s, font=font,
                   fill=(255, 220, 0, 255), stroke_width=2, stroke_fill=(0, 0, 0, 220))

    # RapidOCR text: red boxes (authoritative, handles Chinese)
    for t in ocr_blocks or []:
        box = t.get("box")
        if not box or len(box) != 4:
            continue
        x1, y1, x2, y2 = box
        d.rectangle([x1, y1, x2, y2], outline=(255, 60, 60, 255), width=lw)
        s = t.get("text", "")
        if s:
            d.text((x1 + 2, min(H - font.size, y2 + 2)), s, font=font,
                   fill=(255, 90, 90, 255), stroke_width=2, stroke_fill=(0, 0, 0, 230))

    out = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    out.save(path_out, quality=95, subsampling=0)
    return path_out


def fmt_counter(items):
    """['人','人','领带'] -> '人 ×2、领带'"""
    if not items:
        return ""
    c = Counter(items)
    parts = []
    for name, n in c.most_common():
        parts.append(f"{name} ×{n}" if n > 1 else name)
    return "、".join(parts)


def obj_name(objs, regions, ref):
    """Mirage refers to objects by 1-based index; regions continue that numbering.

    So the lookup table is objects first, then regions.
    """
    names = [o.get("name") for o in objs] + [r.get("name") for r in regions]
    try:
        idx = int(ref) - 1
        if 0 <= idx < len(names) and names[idx]:
            return names[idx]
    except (TypeError, ValueError):
        pass
    return f"物体 {ref}"


def flat_desc(d):
    """Flatten a possibly nested attribute dict into 'k=v、k2=v2'."""
    out = []
    for k, v in d.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                out.append(f"{k2}={v2}")
        elif isinstance(v, (list, tuple)):
            out.append(f"{k}={'/'.join(str(x) for x in v)}")
        elif v not in (None, ""):
            out.append(f"{k}={v}")
    return "、".join(out)


def build_report(img_path, yolo_dets, mirage, fusion, timing, W, H, params,
                 ocr_blocks=None, ocr_available=True):
    scene = mirage.get("scene", {}) or {}
    objs = mirage.get("objects", []) or []
    regions = mirage.get("regions", []) or []
    events = mirage.get("events", []) or []
    texts = mirage.get("text", []) or []
    rels = mirage.get("relations", []) or []

    lines = []
    lines.append("# 图像理解报告（YOLO + Mirage + RapidOCR）\n")
    lines.append(f"- 图片：`{Path(img_path).name}`  （{W}×{H}）")
    lines.append(f"- 参数：conf={params['conf']}，threads={params['threads']}，"
                 f"YOLO 模型=`{Path(params['yolo_model']).name}`")
    lines.append(f"- YOLO 检测耗时：{timing['yolo_s']:.2f} s")
    lines.append(f"- Mirage 理解耗时：{timing['mirage_s']:.2f} s")
    lines.append(f"- 中文 OCR 耗时：{timing['ocr_s']:.2f} s")
    lines.append("")

    # 可信度提示：图太小或内容过简时，语义结果不可信
    warn = []
    if min(W, H) < MIN_SHORT_SIDE:
        warn.append(f"图像过小（{W}×{H}，短边 < {MIN_SHORT_SIDE} px），语义结果不可信")
    if len(objs) == 0 and len(regions) == 0 and len(yolo_dets) == 0:
        warn.append("未识别出任何目标，图像内容可能过于简单或非常规")
    if warn:
        lines.append("> ⚠️ **可信度提示**：" + "；".join(warn) + "\n")

    lines.append("## 一、场景概述（Mirage）\n")
    kv = [
        ("场景类型", scene.get("setting")),
        ("地点", scene.get("location")),
        ("地面", scene.get("surface")),
        ("背景", scene.get("background")),
        ("光照", scene.get("lighting")),
        ("天气", scene.get("weather")),
        ("时间", scene.get("time_of_day")),
        ("天空", scene.get("sky")),
        ("氛围", scene.get("atmosphere")),
    ]
    got = [(k, v) for k, v in kv if v]
    if got:
        for k, v in got:
            lines.append(f"- {k}：{v}")
    else:
        lines.append("- （未识别出场景字段）")
    lines.append("")

    lines.append("## 二、目标检测（YOLO，COCO 80 类）\n")
    if yolo_dets:
        lines.append("| 类别 | 中文 | 置信度 | 位置 (x1,y1,x2,y2) |")
        lines.append("|---|---|---|---|")
        for det in yolo_dets:
            x1, y1, x2, y2 = det["bbox_xyxy"]
            lines.append(f"| {det['name']} | {det['name_cn']} | {det['score']:.3f} | "
                         f"({x1:.0f},{y1:.0f},{x2:.0f},{y2:.0f}) |")
    else:
        lines.append("（未检出 YOLO 已知类别）")
    lines.append("")

    lines.append("## 三、语义属性与关系（Mirage）\n")
    if objs:
        for o in objs:
            desc = o.get("description") or {}
            ds = "、".join(f"{k}={v}" for k, v in desc.items()) if desc else "无属性"
            lines.append(f"- **{o.get('name', '?')}**（{o.get('position', '?')}，"
                         f"置信度 {o.get('score', 0):.2f}）：{ds}")
    else:
        lines.append("（Mirage 未识别出独立物体）")
    lines.append("")

    if regions:
        lines.append("### 区域（regions）\n")
        for r in regions:
            bits = flat_desc({k: v for k, v in r.items() if k not in ("id", "name")})
            lines.append(f"- **{r.get('name', '?')}**" + (f"：{bits}" if bits else ""))
        lines.append("")

    if rels:
        lines.append("### 空间关系\n")
        for r in rels:
            lines.append(f"- {obj_name(objs, regions, r.get('subject'))} "
                         f"—{r.get('predicate')}→ {obj_name(objs, regions, r.get('object'))}")
        lines.append("")

    if events:
        lines.append("### 动作与事件\n")
        for e in events:
            actor = e.get("actor")
            action = e.get("action")
            if actor is not None and action:
                extra = flat_desc({k: v for k, v in e.items()
                                   if k not in ("actor", "action")})
                lines.append(f"- {obj_name(objs, regions, actor)} —{action}→"
                             + (f"（{extra}）" if extra else ""))
            else:
                bits = flat_desc({k: v for k, v in e.items() if k != "id"})
                lines.append(f"- {bits if bits else e}")
        lines.append("")

    lines.append("## 四、图内文字\n")
    good_ocr = [b for b in (ocr_blocks or []) if b.get("text")]
    if good_ocr:
        lines.append("### 中文 / 通用文字（RapidOCR，权威）\n")
        lines.append("| 文字 | 置信度 | 位置 |")
        lines.append("|---|---|---|")
        for b in good_ocr:
            box = b.get("box") or [0, 0, 0, 0]
            lines.append(f"| {b['text']} | {b.get('score', 0):.2f} | "
                         f"({box[0]},{box[1]},{box[2]},{box[3]}) |")
        cjk = [b["text"] for b in good_ocr if has_cjk(b["text"])]
        lines.append("")
        if cjk:
            lines.append(f"其中含中文 **{len(cjk)}** 处：" + "、".join(f"「{t}」" for t in cjk[:10]))
        else:
            lines.append("其中未检出中文（本图可能没有中文内容）。")
    elif ocr_blocks and ocr_blocks[0].get("error"):
        lines.append(f"（OCR 引擎报错：{ocr_blocks[0]['error']}）")
    elif not ocr_available:
        lines.append("（中文 OCR 引擎未加载，跳过）")
    else:
        lines.append("（未检出文字）")
    lines.append("")

    if texts:
        lines.append("### 拉丁文字（Mirage，低置信度参考）\n")
        low = [t for t in texts if t.get("score", 0) < 0.6]
        for t in texts:
            lines.append(f"- 「{t.get('string', '')}」（置信度 {t.get('score', 0):.2f}）")
        if low:
            lines.append("")
            lines.append(f"> {len(low)} 处置信度低于 0.60。Mirage 的 OCR 只认拉丁字母且容易漏字，"
                         "上表 RapidOCR 的结果更可靠；此处保留用于交叉核对。")
        lines.append("")

    lines.append("## 五、多模型融合\n")
    lines.append(f"- YOLO 精确检出 **{len(yolo_dets)}** 个目标")
    lines.append(f"- Mirage 识别 **{len(objs)}** 个物体、**{len(regions)}** 个区域、"
                 f"**{len(texts)}** 处文字、**{len(rels)}** 条关系、**{len(events)}** 个动作")
    lines.append(f"- RapidOCR 读出 **{len(good_ocr)}** 处文字"
                 f"（其中中文 **{len([b for b in good_ocr if has_cjk(b['text'])])}** 处）")
    lines.append(f"- YOLO 与 Mirage 吻合（IoU ≥ 0.30）**{len(fusion['matched'])}** 项")
    if fusion["matched"]:
        lines.append("")
        lines.append("| YOLO 类别 | Mirage 名称 | IoU | Mirage 属性 |")
        lines.append("|---|---|---|---|")
        for m in fusion["matched"]:
            lines.append(f"| {m['yolo']} | {m['mirage']} | {m['iou']:.2f} | {m['attrs']} |")
    if fusion["yolo_only"]:
        lines.append("")
        lines.append(f"仅 YOLO 检出：{fmt_counter(fusion['yolo_only'])}")
    if fusion["mirage_only"]:
        lines.append("")
        lines.append(f"仅 Mirage 识别：{fmt_counter(fusion['mirage_only'])}")
    lines.append("")

    lines.append("## 六、方法与局限\n")
    lines.append("- **YOLO**：COCO 80 类闭集检测，框准、可计数，但说不出"
                 "「为什么」「什么关系」「上面写了什么」，也无法识别训练集外的类别。")
    lines.append("- **Mirage**：51.3M 参数、22MB、2-bit 量化的开放词表视觉模型，一次推理同时给出"
                 "场景描述、物体属性、像素掩码、OCR、空间关系；但置信度普遍偏低，掩码边缘较粗。")
    lines.append("- **RapidOCR**：PP-OCRv4 的 ONNX 版，中英混排都能读，是文字识别的主力。"
                 "Mirage 自带的 OCR 只支持拉丁字母，仅作交叉核对。")
    lines.append("- **融合方式**：以 YOLO 的框为主干保证精度，用 Mirage 补齐语义层（场景、属性、关系），"
                 "文字识别交给 RapidOCR。三者各管一段，互补而非替代。")
    lines.append("")
    reasoning = (mirage.get("reasoning") or "").strip()
    if reasoning:
        lines.append("### Mirage 推理轨迹（原文，供核对，可能含错误推断）\n")
        lines.append(f"> {reasoning}")
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- core
def process_one(img_path, yolo, vision, ocr, out_dir, params, W=None, H=None):
    """Run the full pipeline for one image. Raises on unrecoverable input errors."""
    rgb = load_image(img_path)
    H, W = rgb.shape[:2]

    t0 = time.time()
    yolo_dets = yolo.detect(rgb, conf=params["conf"])
    t_yolo = time.time() - t0

    t1 = time.time()
    mirage = vision.describe(str(img_path))
    t_mirage = time.time() - t1

    t2 = time.time()
    ocr_blocks = ocr.read(rgb) if (ocr and ocr.available and params.get("ocr", True)) else []
    t_ocr = time.time() - t2

    # fusion
    matched, yolo_only, mirage_only = [], [], []
    mobjs = mirage.get("objects", []) or []
    mobj_boxes = []
    for o in mobjs:
        bb = o.get("bbox") or []
        mobj_boxes.append(mirage_bbox_to_xyxy(bb, W, H) if len(bb) == 4 else None)

    used_m = set()
    for det in yolo_dets:
        best_i, best_iou = -1, 0.0
        for i, mb in enumerate(mobj_boxes):
            if mb is None or i in used_m:
                continue
            v = iou_xyxy(det["bbox_xyxy"], mb)
            if v > best_iou:
                best_iou, best_i = v, i
        if best_i >= 0 and best_iou >= 0.30:
            used_m.add(best_i)
            mo = mobjs[best_i]
            desc = mo.get("description") or {}
            matched.append({
                "yolo": det["name_cn"],
                "yolo_en": det["name"],
                "yolo_score": det["score"],
                "mirage": mo.get("name", "?"),
                "mirage_score": mo.get("score", 0),
                "iou": round(best_iou, 3),
                "attrs": "、".join(f"{k}={v}" for k, v in desc.items()) or "-",
            })
        else:
            yolo_only.append(det["name_cn"])
    for i, mo in enumerate(mobjs):
        if i not in used_m:
            mirage_only.append(mo.get("name", "?"))

    fusion = {"matched": matched, "yolo_only": yolo_only, "mirage_only": mirage_only}
    timing = {"yolo_s": t_yolo, "mirage_s": t_mirage, "ocr_s": t_ocr}

    out_dir.mkdir(parents=True, exist_ok=True)
    ann = draw_all(rgb, yolo_dets, mirage, str(out_dir / "annotated.jpg"), ocr_blocks)

    result = {
        "image": os.path.abspath(str(img_path)),
        "size": {"width": W, "height": H},
        "params": params,
        "timing": {k: round(v, 3) for k, v in timing.items()},
        "yolo": yolo_dets,
        "mirage": mirage,
        "ocr": {
            "engine": "rapidocr-onnxruntime" if (ocr and ocr.available) else None,
            "available": bool(ocr and ocr.available),
            "blocks": ocr_blocks,
            "text": "\n".join(b["text"] for b in ocr_blocks if b.get("text")),
            "has_cjk": any(has_cjk(b.get("text", "")) for b in ocr_blocks),
        },
        "fusion": fusion,
    }
    with open(out_dir / "result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    report = build_report(img_path, yolo_dets, mirage, fusion, timing, W, H, params,
                          ocr_blocks=ocr_blocks,
                          ocr_available=bool(ocr and ocr.available))
    (out_dir / "report.md").write_text(report, encoding="utf-8")

    return {
        "out_dir": str(out_dir), "annotated": ann, "W": W, "H": H,
        "n_yolo": len(yolo_dets), "n_mirage": len(mobjs),
        "n_matched": len(matched), "yolo_only": len(yolo_only),
        "mirage_only": len(mirage_only),
        "n_ocr": len([b for b in ocr_blocks if b.get("text")]),
        "n_cjk": len([b for b in ocr_blocks if has_cjk(b.get("text", ""))]),
        "t_yolo": t_yolo, "t_mirage": t_mirage,
    }


def default_out_dir(img_path, root=None):
    """Include the extension so bus.jpg and bus.png don't overwrite each other."""
    root = root or (HERE / "out")
    return Path(root) / Path(img_path).name


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    ap = argparse.ArgumentParser(
        description="YOLO + Mirage 联合图像理解流水线",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("image", help="图片路径，或目录（配合 --batch）")
    ap.add_argument("--out", default=None, help="输出根目录；单图时直接作为该图输出目录")
    ap.add_argument("--batch", action="store_true", help="把 image 当目录，批量处理其中所有图片")
    ap.add_argument("--conf", type=float, default=0.25, help="YOLO 置信度阈值，需在 (0,1] 内")
    ap.add_argument("--yolo", default=DEFAULT_YOLO, help="YOLOv8 ONNX 模型路径")
    ap.add_argument("--threads", type=int, default=8, help="CPU 线程数")
    ap.add_argument("--no-ocr", action="store_true", help="跳过中文 OCR（更快）")
    ap.add_argument("--ocr-min-score", type=float, default=0.50,
                    help="OCR 置信度下限，需在 [0,1] 内")
    args = ap.parse_args()

    # ---- validate arguments up front, with readable errors (no tracebacks)
    cpu = os.cpu_count() or 4
    if not (0.0 < args.conf <= 1.0):
        err(f"ERROR: --conf 必须在 (0, 1] 区间内，收到 {args.conf}")
        return 2
    if args.threads < 1:
        err(f"ERROR: --threads 必须 ≥ 1，收到 {args.threads}")
        return 2
    if args.threads > cpu:
        err(f"WARN: --threads {args.threads} 超过本机 CPU 核数 {cpu}，已夹取为 {cpu}")
        args.threads = cpu
    if not (0.0 <= args.ocr_min_score <= 1.0):
        err(f"ERROR: --ocr-min-score 必须在 [0, 1] 区间内，收到 {args.ocr_min_score}")
        return 2
    if not os.path.exists(args.yolo):
        err(f"ERROR: YOLO 模型不存在: {args.yolo}")
        return 2
    if not os.path.exists(args.image):
        err(f"ERROR: 输入路径不存在: {args.image}")
        return 2

    params = {
        "conf": args.conf,
        "threads": args.threads,
        "yolo_model": os.path.abspath(args.yolo),
        "ocr": not args.no_ocr,
        "ocr_min_score": args.ocr_min_score,
    }

    # ---- collect work list
    if args.batch:
        if not os.path.isdir(args.image):
            err(f"ERROR: --batch 需要目录，收到文件: {args.image}")
            return 2
        exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
        files = sorted(p for p in Path(args.image).iterdir()
                       if p.is_file() and p.suffix.lower() in exts)
        if not files:
            err(f"ERROR: 目录中没有可处理的图片: {args.image}")
            return 2
    else:
        if not os.path.isfile(args.image):
            err(f"ERROR: 输入不是文件: {args.image}")
            return 2
        # Fail fast on undecodable input, with the same clean treatment as
        # "file not found" -- a truncated or fake image is a usage error.
        try:
            load_image(args.image)
        except Exception as e:
            err(f"ERROR: 图片无法解码: {args.image}（{type(e).__name__}: {e}）")
            return 2
        files = [Path(args.image)]

    # ---- load models once
    try:
        yolo = YoloOnnx(args.yolo, threads=args.threads)
    except Exception as e:
        err(f"ERROR: YOLO 模型加载失败: {e}")
        return 2
    try:
        import cactus
        cactus.set_threads(args.threads)
        vision = cactus.Mirage()
    except Exception as e:
        err(f"ERROR: Mirage 加载失败: {e}")
        return 2

    ocr = None
    if params["ocr"]:
        try:
            ocr = CnOcr(min_score=args.ocr_min_score, threads=args.threads)
            if not ocr.available:
                err(f"WARN: 中文 OCR 加载失败，继续但不做文字识别（{ocr.load_error}）")
        except Exception as e:
            err(f"WARN: 中文 OCR 初始化异常，继续但不做文字识别（{e}）")
            ocr = None

    # ---- run
    ok, failed = 0, []
    for f in files:
        try:
            if args.out and args.batch:
                out_dir = Path(args.out) / f.name
            elif args.out:
                out_dir = Path(args.out)
            else:
                out_dir = default_out_dir(f)
            if out_dir.exists() and out_dir.is_file():
                err(f"ERROR: 输出路径是文件而非目录: {out_dir}")
                failed.append((f.name, "输出路径是文件"))
                continue
            r = process_one(f, yolo, vision, ocr, out_dir, params)
            print(f"OUT_DIR: {r['out_dir']}")
            print(f"ANNOTATED: {r['annotated']}")
            print(f"JSON: {Path(r['out_dir']) / 'result.json'}")
            print(f"REPORT: {Path(r['out_dir']) / 'report.md'}")
            print(f"YOLO: {r['n_yolo']} dets in {r['t_yolo']:.2f}s")
            print(f"MIRAGE: {r['n_mirage']} objects in {r['t_mirage']:.2f}s")
            print(f"OCR: {r['n_ocr']} blocks ({r['n_cjk']} with CJK)")
            print(f"MATCHED: {r['n_matched']}  YOLO_ONLY: {r['yolo_only']}  "
                  f"MIRAGE_ONLY: {r['mirage_only']}")
            ok += 1
        except Exception as e:
            err(f"ERROR: 处理失败 {f.name}: {type(e).__name__}: {e}")
            failed.append((f.name, f"{type(e).__name__}: {e}"))

    if len(files) > 1:
        print(f"\nBATCH: {ok} ok, {len(failed)} failed, total {len(files)}")
        for name, why in failed:
            print(f"  FAILED {name}: {why}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python
"""Zero-shot probe: COCO-pretrained RF-DETR (Nano/Small) evaluated on the strict_v2 *val* split.

Why this exists: the lab taxonomy (90 classes: beaker, burette, fume_hood, ...) has an empty
intersection with COCO's 80 names, so a name-matched zero-shot mAP is 0 by construction. The
informative reading is class-agnostic: if the COCO-pretrained detector already localises lab
objects, a short fine-tune only has to learn *naming*; if it cannot even localise them, the
head has to learn everything.

Val only. The test split is not exported to COCO at all, so it cannot be touched here.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import best_f1_point, coco_eval, pr_at_threshold  # noqa: E402

NATIVE_RES = {"nano": 384, "small": 512}


def build_model(kind: str, resolution: int, num_classes: int):
    from rfdetr import RFDETRNano, RFDETRSmall

    cls = {"nano": RFDETRNano, "small": RFDETRSmall}[kind]
    kw = dict(num_classes=num_classes, device="cuda")
    if resolution:
        kw["resolution"] = resolution
    return cls(**kw)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coco", default=r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco")
    ap.add_argument("--model", default="nano", choices=sorted(NATIVE_RES))
    ap.add_argument("--resolution", type=int, default=0, help="0 = variant default")
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="debug: only first N val images")
    ap.add_argument("--threshold", type=float, default=0.001)
    ap.add_argument("--latency-n", type=int, default=50)
    ap.add_argument("--out-dir", default=r"D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\rfdetr_ab")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    valid_dir = Path(args.coco) / "valid"
    gt_path = valid_dir / "_annotations.coco.json"
    gt = json.loads(gt_path.read_text(encoding="utf-8"))

    from rfdetr.assets.coco_classes import COCO_CLASSES

    lab_names = [c["name"] for c in gt["categories"]]
    name2lab = {n: i + 1 for i, n in enumerate(lab_names)}

    images = gt["images"]
    if args.limit:
        images = images[: args.limit]

    res = args.resolution or NATIVE_RES[args.model]
    print(f"[zeroshot] model={args.model} resolution={res} images={len(images)}", flush=True)

    model = build_model(args.model, res, num_classes=len(lab_names))
    inner = getattr(model.model, "model", None)  # ModelContext -> LWDETR nn.Module
    if hasattr(inner, "eval"):
        inner.eval()

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    name_matched: list[dict] = []   # detections whose COCO name also exists in the lab taxonomy
    agnostic: list[dict] = []       # every detection, collapsed to one category
    coco_hist: Counter = Counter()
    t0 = time.perf_counter()

    for i in range(0, len(images), args.batch):
        chunk = images[i : i + args.batch]
        paths = [str(valid_dir / im["file_name"]) for im in chunk]
        dets = model.predict(paths, threshold=args.threshold, include_source_image=False)
        if not isinstance(dets, list):
            dets = [dets]
        for im, det in zip(chunk, dets):
            for box, score, cid in zip(det.xyxy, det.confidence, det.class_id):
                x1, y1, x2, y2 = (float(v) for v in box)
                w, h = x2 - x1, y2 - y1
                if w <= 0 or h <= 0:
                    continue
                coco_name = COCO_CLASSES.get(int(cid) + 1)
                if coco_name:
                    coco_hist[coco_name] += 1
                agnostic.append(
                    {"image_id": im["id"], "category_id": 1, "bbox": [x1, y1, w, h], "score": float(score)}
                )
                lab_id = name2lab.get(coco_name) if coco_name else None
                if lab_id is not None:
                    name_matched.append(
                        {"image_id": im["id"], "category_id": lab_id, "bbox": [x1, y1, w, h], "score": float(score)}
                    )
        if (i // args.batch) % 100 == 0:
            print(f"  {min(i + args.batch, len(images))}/{len(images)}  {time.perf_counter() - t0:.1f}s", flush=True)

    infer_s = time.perf_counter() - t0
    peak_gb = torch.cuda.max_memory_allocated() / 1e9
    ms_img = infer_s / max(len(images), 1) * 1000
    print(f"[zeroshot] {infer_s:.1f}s = {ms_img:.0f} ms/img @bs{args.batch}; peak VRAM {peak_gb:.2f} GB", flush=True)
    print(f"[zeroshot] name-matched detections: {len(name_matched)} / {len(agnostic)}", flush=True)

    metrics = {
        "model": args.model,
        "resolution": res,
        "split": "val",
        "weights": "COCO-pretrained (rf-detr-*-coco)",
        "class_matched_mAP50": None,
        "class_matched_note": "COCO names vs lab names intersection is empty -> name-matched zero-shot mAP is 0 by construction",
        "class_agnostic": coco_eval(gt_path, agnostic, class_agnostic=True, per_class=False),
        "class_agnostic_best_f1": best_f1_point(gt_path, agnostic),
        "class_agnostic_pr_at_0.25": pr_at_threshold(gt_path, agnostic, conf=0.25),
        "top_coco_classes_predicted": coco_hist.most_common(15),
        f"latency_ms_per_img_bs{args.batch}": round(ms_img, 2),
        "peak_vram_gb": round(peak_gb, 3),
        "num_val_images": len(images),
        "test_evaluated": False,
    }
    metrics["class_matched_mAP50"] = 0.0 if not name_matched else coco_eval(gt_path, name_matched).get("mAP50")

    n_lat = min(args.latency_n, len(images))
    if n_lat:
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        for im in images[:n_lat]:
            model.predict([str(valid_dir / im["file_name"])], threshold=0.5, include_source_image=False)
        torch.cuda.synchronize()
        metrics["latency_ms_per_img_bs1"] = round((time.perf_counter() - t0) / n_lat * 1000, 2)

    (out_dir / f"zeroshot_{args.model}_{res}.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

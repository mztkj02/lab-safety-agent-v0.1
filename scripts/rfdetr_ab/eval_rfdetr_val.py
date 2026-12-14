#!/usr/bin/env python
"""Score a fine-tuned RF-DETR checkpoint on strict_v2 val with pycocotools (same protocol as YOLO).

Also reports deployment-relevant latency (batch 1) and peak VRAM, plus per-class AP.

val only; the COCO export has no test split.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coco_metrics import best_f1_point, coco_eval, pr_at_threshold  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--model", default="nano", choices=["nano", "small", "medium", "large"])
    ap.add_argument("--resolution", type=int, default=512)
    ap.add_argument("--coco", default=r"D:\XHHinfo\datasets\lab-yolo\rfdetr_ab\strict_v2_coco")
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--threshold", type=float, default=0.001)
    ap.add_argument("--latency-n", type=int, default=60)
    ap.add_argument("--tag", default="finetuned")
    ap.add_argument("--out-dir", default=r"D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\rfdetr_ab")
    args = ap.parse_args()

    from rfdetr import RFDETRNano, RFDETRSmall, RFDETRMedium, RFDETRLarge

    valid_dir = Path(args.coco) / "valid"
    gt_path = valid_dir / "_annotations.coco.json"
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    names = [c["name"] for c in gt["categories"]]
    images = gt["images"]
    paths = [str(valid_dir / im["file_name"]) for im in images]

    cls = {"nano": RFDETRNano, "small": RFDETRSmall, "medium": RFDETRMedium, "large": RFDETRLarge}[args.model]
    model = cls(num_classes=len(names), device="cuda", resolution=args.resolution, pretrain_weights=args.weights)
    inner = getattr(model.model, "model", None)
    if hasattr(inner, "eval"):
        inner.eval()
    print(f"[eval] {args.weights} model={args.model} res={args.resolution} images={len(images)}", flush=True)

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    preds: list[dict] = []
    t0 = time.perf_counter()
    for i in range(0, len(images), args.batch):
        chunk_paths = paths[i : i + args.batch]
        chunk = images[i : i + args.batch]
        dets = model.predict(chunk_paths, threshold=args.threshold, include_source_image=False)
        if not isinstance(dets, list):
            dets = [dets]
        for im, det in zip(chunk, dets):
            for box, score, cid in zip(det.xyxy, det.confidence, det.class_id):
                x1, y1, x2, y2 = (float(v) for v in box)
                w, h = x2 - x1, y2 - y1
                if w <= 0 or h <= 0:
                    continue
                preds.append(
                    {
                        "image_id": im["id"],
                        "category_id": int(cid) + 1,
                        "bbox": [x1, y1, w, h],
                        "score": float(score),
                    }
                )
        if (i // args.batch) % 100 == 0:
            print(f"  {min(i + args.batch, len(images))}/{len(images)} {time.perf_counter() - t0:.1f}s", flush=True)
    infer_s = time.perf_counter() - t0
    peak_gb = torch.cuda.max_memory_allocated() / 1e9
    print(f"[eval] {infer_s:.1f}s ({infer_s / len(images) * 1000:.0f} ms/img @bs{args.batch}), peak VRAM {peak_gb:.2f} GB", flush=True)

    metrics = {
        "tag": args.tag,
        "weights": args.weights,
        "model": args.model,
        "resolution": args.resolution,
        "split": "val",
        "coco_protocol": "pycocotools bbox, maxDets=[1,10,100]",
        "overall": coco_eval(gt_path, preds),
        "best_f1": best_f1_point(gt_path, preds),
        "pr_at_0.25": pr_at_threshold(gt_path, preds, conf=0.25),
        f"latency_ms_per_img_bs{args.batch}": round(infer_s / len(images) * 1000, 2),
        "peak_vram_gb": round(peak_gb, 3),
        "num_val_images": len(images),
        "num_predictions": len(preds),
        "test_evaluated": False,
    }

    n_lat = min(args.latency_n, len(paths))
    if n_lat:
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        for p in paths[:n_lat]:
            model.predict([p], threshold=0.25, include_source_image=False)
        torch.cuda.synchronize()
        metrics["latency_ms_per_img_bs1"] = round((time.perf_counter() - t0) / n_lat * 1000, 2)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"eval_{args.tag}.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "overall"}, ensure_ascii=False, indent=2))
    print("overall:", json.dumps({k: v for k, v in metrics["overall"].items() if k != "per_class"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

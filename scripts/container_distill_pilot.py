#!/usr/bin/env python3
"""Pseudo-box distillation pilot: COCO-s -> single-class 'container' student, stratified 26 train / 11 held-out dev.
Teacher = V2 proposal pool boxes (COCO n/s/m/l + YW l/m), NOT human boxes. Evaluation vs user scene counts on held-out.
Pilot only; not accuracy/mAP/acceptance; no blind/default; weights/dataset stay in D:\XHHinfo\tmp.
"""
from __future__ import annotations
import csv, json, os, shutil, time
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports/fusion"; TMP = Path(r"D:\XHHinfo\tmp\container_distill_r729")
DATASET = TMP / "dataset"; OUT = F / "container_distill_pilot.json"; MD = F / "container_distill_pilot.md"


def main():
    import torch
    from ultralytics import YOLO
    d = json.loads((F / "a3_bbox_proposals_v2.json").read_text(encoding="utf-8")); by = {x["contact_index"]: x for x in d["per_image"] if x["gtC"] is not None}
    buckets = defaultdict(list)
    for x in by.values():
        gt = x["gtC"]; b = "0" if gt == 0 else ("1-3" if gt <= 3 else ("4-10" if gt <= 10 else ">10")); buckets[b].append(x["contact_index"])
    val, train = [], []
    for b in sorted(buckets):
        ids = sorted(buckets[b], key=lambda s: int(s.replace("#", "")))
        for i, cid in enumerate(ids):
            (val if i % 4 == 0 else train).append(cid)
    print("split train", len(train), train, "val", len(val), val, flush=True)
    for sub in ("images/train", "images/val", "labels/train", "labels/val"): (DATASET / sub).mkdir(parents=True, exist_ok=True)
    def write_split(ids, split):
        for cid in ids:
            x = by[cid]; src = ROOT / "data/real_ehs_curated" / x["image"]; shutil.copy2(src, DATASET / "images" / split / x["image"])
            lines = []
            for p in x["proposals"]:
                x1, y1, x2, y2 = p["xyxy"]; W, H = x["width"], x["height"]
                cx = ((x1 + x2) / 2) / W; cy = ((y1 + y2) / 2) / H; bw = max(0.0, (x2 - x1) / W); bh = max(0.0, (y2 - y1) / H)
                if bw > 0.001 and bh > 0.001: lines.append(f"0 {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            (DATASET / "labels" / split / (Path(x["image"]).stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    write_split(train, "train"); write_split(val, "val")
    yaml_path = DATASET / "data.yaml"; yaml_path.write_text(f"path: {DATASET.as_posix()}\ntrain: images/train\nval: images/val\nnames:\n  0: container\n", encoding="utf-8")
    base = TMP / "coco_yolo11s.pt" if not Path(r"D:\XHHinfo\tmp\coco_yolo11s.pt").exists() else Path(r"D:\XHHinfo\tmp\coco_yolo11s.pt")
    t0 = time.time(); model = YOLO(str(base)); torch.set_num_threads(10)
    res = model.train(data=str(yaml_path), epochs=40, imgsz=640, batch=8, device="cpu", workers=0, seed=0, deterministic=True, patience=20, project=str(TMP / "runs"), name="student40", exist_ok=True, plots=False, verbose=False)
    train_s = round(time.time() - t0, 1); best = TMP / "runs" / "student40" / "weights" / "best.pt"; last = TMP / "runs" / "student40" / "weights" / "last.pt"
    print("trained", train_s, "best exists", best.exists(), flush=True)
    smodel = YOLO(str(best if best.exists() else last))
    # baseline boxes from COCO-s@640 (saved in imgsz probe)
    img_w = json.loads((F / "a3_coco_s_imgsz_probe.json").read_text(encoding="utf-8"))["results"]["640"]["per_image_boxes"]
    def scene_metrics(predmap, gtmap):
        rows = []
        for cid in gtmap:
            gt = gtmap[cid]; pr = predmap[cid]; rows.append({"contact_index": cid, "gt": gt, "pred": pr, "tp": min(gt, pr), "fp": max(0, pr - gt), "fn": max(0, gt - pr)})
        tp = sum(r["tp"] for r in rows); fp = sum(r["fp"] for r in rows); fn = sum(r["fn"] for r in rows); G = sum(r["gt"] for r in rows); P = sum(r["pred"] for r in rows)
        pos = [r for r in rows if r["gt"] > 0]; zero = [r for r in rows if r["gt"] == 0]
        return {"tp": tp, "fp": fp, "fn": fn, "gt": G, "pred": P, "precision": round(tp / P, 4) if P else None, "recall": round(tp / G, 4), "f1": round(2 * tp / (2 * tp + fp + fn), 4) if tp else None, "anyhit_pos": f"{sum(1 for r in pos if r['pred'] > 0)}/{len(pos)}", "zero_gt_fp_imgs": f"{sum(1 for r in zero if r['pred'] > 0)}/{len(zero)}", "per_image": rows}
    gtmap = {cid: by[cid]["gtC"] for cid in val}
    pred_student = {}; lat = []
    for cid in val:
        x = by[cid]; p = ROOT / "data/real_ehs_curated" / x["image"]; t1 = time.perf_counter(); r = smodel.predict(str(p), conf=.25, imgsz=640, device="cpu", verbose=False)[0]; lat.append((time.perf_counter() - t1) * 1000)
        pred_student[cid] = len(r.boxes) if r.boxes is not None else 0
    pred_base = {cid: len(img_w.get(by[cid]["image"], [])) for cid in val}
    pred_teacher = {cid: len(by[cid]["proposals"]) for cid in val}
    out = {"schema": "container-distill-pilot-v1", "scope": "PSEUDO-LABEL distillation pilot; not gold/acceptance; teacher V2 boxes; 26 train / 11 held-out dev; user scene counts for held-out evaluation; single split; no blind; no default.", "teacher": "V2 proposals (COCO n/s/m/l + YW l/m; NMS0.5; no lab_items)", "split": {"train": train, "val": val, "bucket_val_counts": {b: sum(1 for c in val if (by[c]['gtC'] == 0 and b == '0') or (b == '1-3' and 1 <= by[c]['gtC'] <= 3) or (b == '4-10' and 4 <= by[c]['gtC'] <= 10) or (b == '>10' and by[c]['gtC'] > 10)) for b in ('0', '1-3', '4-10', '>10')}}, "train_config": {"base": str(base), "epochs": 40, "imgsz": 640, "batch": 8, "device": "cpu", "seed": 0, "deterministic": True, "patience": 20, "train_seconds": train_s}, "student_latency_ms": {"mean": round(sum(lat) / len(lat), 1), "median": round(sorted(lat)[len(lat) // 2], 1)}, "heldout": {"student_container": scene_metrics(pred_student, gtmap), "coco_s640_baseline": scene_metrics(pred_base, gtmap), "v2_teacher": scene_metrics(pred_teacher, gtmap)}, "limits": ["PSEUDO labels: teacher boxes not human-verified; no object GT; not mAP/accuracy.", "Only 11 held-out images (8 positive, 3 zero), one split, 40 epochs CPU; noisy.", "Training on V2 teacher boxes derived from same 37 dev GT images/prompt selection; held-out is within-dev, not independent test.", "No blind_v1/v2, no default/pipeline changes; weights in tmp."]}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 容器伪标签蒸馏 pilot（COCO-s→单类学生；26训练/11留出dev）", "", "- 教师=V2提案框（COCO n/s/m/l+YW l/m；非人工框）；学生从COCO-s微调40epoch CPU imgsz640 batch8；留出11张用你的人工场景容器数评student vs COCO-s基线 vs V2教师。", "- **伪标签、单split、n=11、post-hoc dev，非验收/非mAP/非金标**；权重/数据在tmp。", "", "| 方法 | TP/FP/FN | P | R | F1 | anyhit | 零GT出框 |", "|---|---:|---:|---:|---:|---|---|"]
    for name in ("student_container", "coco_s640_baseline", "v2_teacher"):
        m = out["heldout"][name]; md.append(f"| {name} | {m['tp']}/{m['fp']}/{m['fn']} | {m['precision']} | {m['recall']*100:.2f}% | {m['f1']} | {m['anyhit_pos']} | {m['zero_gt_fp_imgs']} |")
    md += ["", f"- 学生推理 mean {out['student_latency_ms']['mean']}ms/median {out['student_latency_ms']['median']}ms（CPU，n=11）；训练{train_s}s；split train={len(train)} val={len(val)}：{val}；逐图在json。", "- 结论：看学生是否在留出集上优于基线/接近教师；若未明显优于COCO-s基线→蒸馏无收益，回退到现有轻量模型；无论结果均非验收。"]
    MD.write_text("\n".join(md) + "\n", encoding="utf-8"); print("WROTE", OUT.name, MD.name); print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'per_image'} for k, v in out["heldout"].items()}, ensure_ascii=False)); print("lat", out["student_latency_ms"])


if __name__ == "__main__":
    main()

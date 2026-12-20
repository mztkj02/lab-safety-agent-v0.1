"""Exploratory evaluation of container pilot v6 on independent-source bbox pilot r782 (15 holdout r781 images).
GT = Kimi Code pre-annotated `container` boxes (NOT human-confirmed); exploratory only, NOT acceptance.
"""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "reports" / "fusion" / "independent_bbox_pilot_r782"
WEIGHTS = Path(r"D:\XHHinfo\tmp\container_pilot_v6_r767\runs\v6_n512_b2\weights\best.pt")
OUT = ROOT / "reports" / "fusion"


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def main():
    from ultralytics import YOLO
    import torch
    torch.set_num_threads(4)
    merged = json.loads((PILOT / "merged_boxes_r782.json").read_text(encoding="utf-8"))["items"]
    model = YOLO(str(WEIGHTS))
    recs = []
    total_gt = 0
    for m in merged:
        gt = [b["xyxy"] for b in m["boxes"] if b["label"] == "container"]
        total_gt += len(gt)
        res = model.predict(source=str(ROOT / m["image"]), imgsz=512, conf=0.001, iou=0.7, device="cpu", verbose=False, max_det=300, workers=0)[0]
        preds = []
        if res.boxes is not None and len(res.boxes) > 0:
            xy = res.boxes.xyxy.cpu().numpy().tolist(); cf = res.boxes.conf.cpu().numpy().tolist()
            preds = [{"xyxy": [float(v) for v in bb], "conf": float(c)} for bb, c in zip(xy, cf)]
        recs.append({"sample_id": m["sample_id"], "gt_boxes": len(gt), "preds": preds, "gt": gt})
    # greedy matching sorted by confidence
    allp = []
    for ri, r in enumerate(recs):
        for p in r["preds"]: p["img"] = ri
        allp.extend(r["preds"])
    allp.sort(key=lambda p: -p["conf"])
    used = {ri: set() for ri in range(len(recs))}; tps = []; fps = []
    for p in allp:
        r = recs[p["img"]]; best = 0.0; bi = -1
        for gi, g in enumerate(r["gt"]):
            if gi in used[p["img"]]: continue
            v = iou(p["xyxy"], g)
            if v > best: best = v; bi = gi
        if bi >= 0 and best >= 0.5:
            used[p["img"]].add(bi); tps.append(p); p["tp"] = True
        else:
            fps.append(p); p["tp"] = False
    # AP50 all-point interpolation
    tp = 0; fp = 0; pr = []
    for p in allp:
        if p.get("tp"): tp += 1
        else: fp += 1
        rec = tp / total_gt if total_gt else 0.0; prec = tp / (tp + fp) if (tp + fp) else 0.0
        pr.append((rec, prec))
    # precision envelope from right
    env = [0.0] * len(pr); mx = 0.0
    for i in range(len(pr) - 1, -1, -1):
        mx = max(mx, pr[i][1]); env[i] = mx
    ap = 0.0; prev_r = 0.0
    for (rec, _), p in zip(pr, env):
        ap += (rec - prev_r) * p; prev_r = rec
    def at_conf(th):
        sel = [p for p in allp if p["conf"] >= th]
        # recompute greedy matching restricted to sel by confidence
        used2 = {ri: set() for ri in range(len(recs))}; tp2 = 0; fp2 = 0
        for p in sel:
            r = recs[p["img"]]; best = 0.0; bi = -1
            for gi, g in enumerate(r["gt"]):
                if gi in used2[p["img"]]: continue
                v = iou(p["xyxy"], g)
                if v > best: best = v; bi = gi
            if bi >= 0 and best >= 0.5: used2[p["img"]].add(bi); tp2 += 1
            else: fp2 += 1
        prec = tp2 / (tp2 + fp2) if (tp2 + fp2) else None; rec = tp2 / total_gt if total_gt else 0.0
        return {"conf_threshold": th, "tp": tp2, "fp": fp2, "preds": len(sel), "precision": None if prec is None else round(prec, 4), "recall": round(rec, 4)}
    out = {"schema": "container-pilot-v6-on-independent-bbox-pilot-r782-exploratory-v1", "weights": str(WEIGHTS), "model_config": {"imgsz": 512, "conf": 0.001, "iou": 0.7, "device": "cpu"}, "n_images": len(recs), "gt_container_boxes": total_gt, "pred_container_total_conf_ge_0.001": len(allp), "gt_source": "Kimi Code pre-annotated container boxes (NOT human-confirmed; AI draft)", "image_source": "independent holdout r781 15-image bbox pilot; NOT in container v6 training (A3 17 dev images)", "ap50": round(ap, 4), "at_conf": {"0.001": at_conf(0.001), "0.05": at_conf(0.05), "0.25": at_conf(0.25), "0.5": at_conf(0.5)}, "per_image": [{"sample_id": r["sample_id"], "gt_containers": r["gt_boxes"], "preds_ge_0.25": sum(1 for p in r["preds"] if p["conf"] >= 0.25), "matched_gt_iou50": len(used[recs.index(r)])} for r in recs], "limits": ["EXPLORATORY ONLY, NOT ACCEPTANCE: GT = Kimi AI preannotation (not human-confirmed), n=15 images, 71 boxes; pilot model trained on only 17 A3 dev images.", "Only container class evaluated; heat_source not in this model; mAP not comparable to formal test.", "Shows signal of v6 on new-source images, not an independent human-gold test."]}
    (OUT / "container_pilot_v6_on_independent_bbox_pilot_r782.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 容器pilot v6 在独立bbox pilot r782上的探索性评估（非验收）", "", f"- 权重：container_pilot_v6_r767 best.pt（只在A3 17图dev训练；这15张holdout r781未参与训练）。", f"- GT：Kimi Code预标注container框（**非人工确认**，AI草稿）；n=15图，**{total_gt}容器框**。", f"- **AP50 = {round(ap,4)}**；预测总数(conf≥0.001)={len(allp)}。", "", "| conf阈值 | TP | FP | preds | Precision | Recall |", "|---|---:|---:|---:|---:|---:|"]
    for k, v in out["at_conf"].items():
        md.append(f"| {k} | {v['tp']} | {v['fp']} | {v['preds']} | {v['precision']} | {v['recall']} |")
    md += ["", "- 逐图：", "| sample | GT容器 | 预测≥0.25 | 匹配GT(IoU≥0.5) |", "|---|---:|---:|---:|"]
    for x in out["per_image"]: md.append(f"| {x['sample_id']} | {x['gt_containers']} | {x['preds_ge_0.25']} | {x['matched_gt_iou50']} |")
    md += ["", "- **不是验收**：GT是Kimi预标注、未人工确认；15图pilot；模型只17图训练；只有container类；结果仅诊断v6在新来源上的信号（预计很低，符合之前mAP50 .306）。"]
    (OUT / "container_pilot_v6_on_independent_bbox_pilot_r782.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"ap50": out["ap50"], "gt": total_gt, "preds": len(allp), "at": out["at_conf"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

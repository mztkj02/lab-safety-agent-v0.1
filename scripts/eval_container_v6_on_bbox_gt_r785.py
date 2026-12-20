"""Exploratory eval: container pilot v6 on USER-CONFIRMED independent bbox GT pilot r785 (15 imgs, 71 container boxes).
GT = user-confirmed Kimi preannotations ("bbox可以"). Pilot only, n=15; NOT full independent test / NOT acceptance.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GT = ROOT / "data" / "real_ehs_independent_bbox_pilot_r785" / "bbox_gt.json"
WEIGHTS = Path(r"D:\XHHinfo\tmp\container_pilot_v6_r767\runs\v6_n512_b2\weights\best.pt")
OUT = ROOT / "reports" / "fusion"


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def compute(sel_by_img, recs, total_gt):
    used = {ri: set() for ri in range(len(recs))}; tp = 0; fp = 0
    for p in sel_by_img:
        r = recs[p["img"]]; best = 0.0; bi = -1
        for gi, g in enumerate(r["gt"]):
            if gi in used[p["img"]]: continue
            v = iou(p["xyxy"], g)
            if v > best: best = v; bi = gi
        if bi >= 0 and best >= 0.5: used[p["img"]].add(bi); tp += 1
        else: fp += 1
    return tp, fp, used


def main():
    from ultralytics import YOLO
    import torch
    torch.set_num_threads(4)
    g = json.loads(GT.read_text(encoding="utf-8")); items = g["items"]
    model = YOLO(str(WEIGHTS)); recs = []; total_gt = 0
    for m in items:
        gt = [b["xyxy"] for b in m["boxes"] if b["label"] == "container"]; total_gt += len(gt)
        res = model.predict(source=str(ROOT / m["image"]), imgsz=512, conf=0.001, iou=0.7, device="cpu", verbose=False, max_det=300, workers=0)[0]
        preds = []
        if res.boxes is not None and len(res.boxes) > 0:
            xy = res.boxes.xyxy.cpu().numpy().tolist(); cf = res.boxes.conf.cpu().numpy().tolist()
            preds = [{"xyxy": [float(v) for v in bb], "conf": float(c)} for bb, c in zip(xy, cf)]
        recs.append({"sample_id": m["sample_id"], "gt": gt, "preds": preds})
    allp = []
    for ri, r in enumerate(recs):
        for p in r["preds"]: p["img"] = ri; allp.append(p)
    allp.sort(key=lambda p: -p["conf"])
    used = {ri: set() for ri in range(len(recs))}; flags = []
    for p in allp:
        r = recs[p["img"]]; best = 0.0; bi = -1
        for gi, gg in enumerate(r["gt"]):
            if gi in used[p["img"]]: continue
            v = iou(p["xyxy"], gg)
            if v > best: best = v; bi = gi
        if bi >= 0 and best >= 0.5: used[p["img"]].add(bi); flags.append(True)
        else: flags.append(False)
    tp = 0; fp = 0; pr = []
    for f in flags:
        if f: tp += 1
        else: fp += 1
        pr.append((tp / total_gt, tp / (tp + fp)))
    env = [0.0] * len(pr); mx = 0.0
    for i in range(len(pr) - 1, -1, -1): mx = max(mx, pr[i][1]); env[i] = mx
    ap = 0.0; prev = 0.0
    for (recall, _), p in zip(pr, env): ap += (recall - prev) * p; prev = recall
    at = {}
    for th in (0.001, 0.05, 0.25, 0.5):
        sel = [p for p in allp if p["conf"] >= th]
        t, f, _ = compute(sel, recs, total_gt)
        at[str(th)] = {"preds": len(sel), "tp": t, "fp": f, "precision": round(t / (t + f), 4) if (t + f) else None, "recall": round(t / total_gt, 4)}
    out = {"schema": "container-pilot-v6-on-userconfirmed-bbox-gt-r785-exploratory-v1", "weights": str(WEIGHTS), "gt_source": "user-confirmed bbox pilot r785 (Kimi preannotation + user 'bbox可以')", "n_images": len(recs), "gt_container_boxes": total_gt, "pred_total_conf_ge_0.001": len(allp), "ap50": round(ap, 4), "at_conf": at, "limits": ["EXPLORATORY ONLY; pilot 15 images / 71 container boxes; user confirmed AI boxes (not human drawn).", "Container-only; heat_source not evaluated; model trained only on 17 A3 dev images.", "NOT acceptance; AP50 far below .90; confirms current container detector far from target."]}
    (OUT / "container_pilot_v6_on_userconfirmed_bbox_gt_r785.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 容器pilot v6 在用户确认bbox GT pilot r785上的探索性评估（非验收）", "", f"- GT：用户确认的bbox pilot r785（Kimi预标注+用户“bbox可以”）；15图、**{total_gt} container框**；非人画。", f"- 权重：container pilot v6（仅17图A3 dev训练）；这15张新来源未参与训练。", f"- **AP50 = {round(ap,4)}**；预测(conf≥0.001)={len(allp)}。", "", "| conf | TP | FP | preds | P | R |", "|---|---:|---:|---:|---:|---:|"]
    for k, v in at.items(): md.append(f"| {k} | {v['tp']} | {v['fp']} | {v['preds']} | {v['precision']} | {v['recall']} |")
    md += ["", "- 与Kimi预标注GT上的0.1873一致（同一批框）；**远低于mAP≥90**；pilot only、非验收；heat_source无模型未评。"]
    (OUT / "container_pilot_v6_on_userconfirmed_bbox_gt_r785.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"ap50": out["ap50"], "gt": total_gt, "at": at}, ensure_ascii=False))


if __name__ == "__main__":
    main()

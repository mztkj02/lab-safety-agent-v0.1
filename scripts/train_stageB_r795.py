"""r795 Stage B: fine-tune from Stage A best on clean new-domain 90 images (DeepSeek-annotated + A3 human GT), then evaluate on user-confirmed bbox pilot r785 (15 imgs; 71 container + 23 heat boxes)."""
from __future__ import annotations
import json, shutil, time
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
WORK = Path(r"D:\XHHinfo\tmp\yolo_train_r795")
OUT = ROOT / "reports/fusion"
GT = ROOT / "data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json"


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def ap50_for_class(recs, cls):
    total = sum(len(r["gt"][cls]) for r in recs)
    allp = []
    for ri, r in enumerate(recs):
        for p in r["preds"]:
            if p["cls"] == cls: allp.append({**p, "img": ri})
    allp.sort(key=lambda p: -p["conf"])
    used = {ri: set() for ri in range(len(recs))}; flags = []
    for p in allp:
        r = recs[p["img"]]; best = 0.0; bi = -1
        for gi, gg in enumerate(r["gt"][cls]):
            if gi in used[p["img"]]: continue
            v = iou(p["xyxy"], gg)
            if v > best: best = v; bi = gi
        if bi >= 0 and best >= 0.5: used[p["img"]].add(bi); flags.append(True)
        else: flags.append(False)
    tp = 0; fp = 0; pr = []
    for f in flags:
        if f: tp += 1
        else: fp += 1
        pr.append((tp / total if total else 0.0, tp / (tp + fp) if tp + fp else 0.0))
    env = [0.0] * len(pr); mx = 0.0
    for i in range(len(pr) - 1, -1, -1): mx = max(mx, pr[i][1]); env[i] = mx
    ap = 0.0; prev = 0.0
    for (rec, _), p in zip(pr, env): ap += (rec - prev) * p; prev = rec
    at = {}
    for th in (0.001, 0.05, 0.25, 0.5):
        sel = [p for p in allp if p["conf"] >= th]; used2 = {ri: set() for ri in range(len(recs))}; t2 = 0; f2 = 0
        for p in sel:
            r = recs[p["img"]]; best = 0.0; bi = -1
            for gi, gg in enumerate(r["gt"][cls]):
                if gi in used2[p["img"]]: continue
                v = iou(p["xyxy"], gg)
                if v > best: best = v; bi = gi
            if bi >= 0 and best >= 0.5: used2[p["img"]].add(bi); t2 += 1
            else: f2 += 1
        at[str(th)] = {"preds": len(sel), "tp": t2, "fp": f2, "precision": round(t2 / (t2 + f2), 4) if (t2 + f2) else None, "recall": round(t2 / total, 4) if total else None}
    return {"gt_boxes": total, "preds_total": len(allp), "ap50": round(ap, 4), "at_conf": at}


def main():
    from ultralytics import YOLO
    import torch
    torch.cuda.set_device(0)
    stageA = Path(r"D:\XHHinfo\tmp\yolo_train_r791\runs\stageA_base\weights\best.pt")
    if not stageA.exists():
        raise FileNotFoundError(f"Stage A best missing: {stageA}")
    m = YOLO(str(stageA))
    t0 = time.time()
    m.train(data=str(WORK / "clean/data.yaml"), epochs=20, imgsz=640, batch=8, device=0, workers=0,
            project=str(WORK / "runs"), name="stageB_clean", exist_ok=True, patience=10, seed=0,
            deterministic=True, amp=True, cache=False, plots=False, verbose=True, cos_lr=True, lr0=0.002)
    best = WORK / "runs/stageB_clean/weights/best.pt"
    res = {"schema": "train-stageB-clean-r795-v1", "stageA_base": str(stageA), "stageB_best": str(best) if best.exists() else None, "train_seconds": round(time.time() - t0, 1), "epochs": 20, "lr0": 0.002}
    if best.exists():
        shutil.copyfile(best, WORK / "best_yolo2_r795.pt")
        # evaluate on user-confirmed bbox pilot r785
        mm = YOLO(str(best)); gt = json.loads(GT.read_text(encoding="utf-8")); recs = []
        for it in gt["items"]:
            r = mm.predict(source=str(ROOT / it["image"]), imgsz=640, conf=0.001, iou=0.7, device=0, verbose=False, max_det=300, workers=0)[0]
            preds = []
            if r.boxes is not None and len(r.boxes) > 0:
                xy = r.boxes.xyxy.cpu().numpy().tolist(); cf = r.boxes.conf.cpu().numpy().tolist(); cl = r.boxes.cls.cpu().numpy().tolist()
                preds = [{"xyxy": [float(v) for v in b], "conf": float(c), "cls": int(k)} for b, c, k in zip(xy, cf, cl)]
            recs.append({"sample_id": it["sample_id"], "gt": {0: [b["xyxy"] for b in it["boxes"] if b["label"] == "container"], 1: [b["xyxy"] for b in it["boxes"] if b["label"] == "heat_source"]}, "preds": preds})
        c = ap50_for_class(recs, 0); h = ap50_for_class(recs, 1)
        res["pilot_r785"] = {"n_images": len(recs), "container": c, "heat_source": h, "mAP50_2class_mean": round((c["ap50"] + h["ap50"]) / 2, 4)}
        res["limits"] = ["GT = user-confirmed bbox pilot r785 (15 imgs; Kimi preannotation + user 'bbox可以'); pilot only, not full independent test.", "Training = Stage A base_ public curated + Stage B fine-tune on clean new-domain (DeepSeek-annotated 73 imgs + A3 human 17).", "NOT acceptance; pilot only; heat boxes few; report both classes honestly."]
    (OUT / "train_stageB_r795.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("STAGE_B_DONE", json.dumps(res.get("pilot_r785", {}), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

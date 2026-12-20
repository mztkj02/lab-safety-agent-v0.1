"""Evaluate existing large lab models on user-confirmed bbox GT pilot r785 (15 imgs, 71 container boxes).
Class-agnostic mapping of container-type classes -> container; AP50 greedy IoU>=0.5.
Exploratory diagnostics only; NOT acceptance.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GT = ROOT / "data" / "real_ehs_independent_bbox_pilot_r785" / "bbox_gt.json"
OUT = ROOT / "reports" / "fusion"
LAB_CONTAINER = ["beaker", "conical_flask", "round_bottom_flask", "round_bottom_flask_2_neck", "round_bottom_flask_3_neck", "two_neck_flask", "three_neck_flask", "volumetric_flask", "filter_flask", "reagent_bottle", "narrow_mouth_bottle", "wide_mouth_bottle", "screw_top_glass_bottle", "nessler_reagent_bottle", "dropper_bottle", "wash_bottle", "weighing_bottle", "measuring_cylinder", "measuring_cup", "test_tube", "centrifuge_tube", "colorimetric_tube", "vessel"]
CHEMEQ_CONTAINER = ["beaker", "conical_flask", "round_bottom_flask", "round_bottom_flask_2_neck", "round_bottom_flask_3_neck", "volumetric_flask", "reagent_bottle", "nessler_reagent_bottle", "wash_bottle", "weighing_bottle", "measuring_cylinder", "test_tube"]
COCO_CONTAINER = ["bottle", "wine glass", "cup", "vase"]


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def evaluate(weights, names_keep, imgsz=640):
    from ultralytics import YOLO
    g = json.loads(GT.read_text(encoding="utf-8")); recs = []; total_gt = 0
    model = YOLO(str(weights)); keep_ids = {int(k) for k, v in model.names.items() if v in names_keep}
    for m in g["items"]:
        gt = [b["xyxy"] for b in m["boxes"] if b["label"] == "container"]; total_gt += len(gt)
        res = model.predict(source=str(ROOT / m["image"]), imgsz=imgsz, conf=0.001, iou=0.7, device="cpu", verbose=False, max_det=300, workers=0, agnostic_nms=True)[0]
        preds = []
        if res.boxes is not None and len(res.boxes) > 0:
            xy = res.boxes.xyxy.cpu().numpy().tolist(); cf = res.boxes.conf.cpu().numpy().tolist(); cl = res.boxes.cls.cpu().numpy().tolist()
            for bb, c, k in zip(xy, cf, cl):
                if int(k) in keep_ids: preds.append({"xyxy": [float(v) for v in bb], "conf": float(c), "cls": model.names[int(k)]})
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
        sel = [p for p in allp if p["conf"] >= th]; used2 = {ri: set() for ri in range(len(recs))}; t2 = 0; f2 = 0
        for p in sel:
            r = recs[p["img"]]; best = 0.0; bi = -1
            for gi, gg in enumerate(r["gt"]):
                if gi in used2[p["img"]]: continue
                v = iou(p["xyxy"], gg)
                if v > best: best = v; bi = gi
            if bi >= 0 and best >= 0.5: used2[p["img"]].add(bi); t2 += 1
            else: f2 += 1
        at[str(th)] = {"preds": len(sel), "tp": t2, "fp": f2, "precision": round(t2 / (t2 + f2), 4) if (t2 + f2) else None, "recall": round(t2 / total_gt, 4)}
    return {"weights": str(weights), "imgsz": imgsz, "classes_kept": sorted(names_keep), "n_images": len(recs), "gt_container_boxes": total_gt, "pred_total": len(allp), "ap50": round(ap, 4), "at_conf": at}


def main():
    import torch
    torch.set_num_threads(4)
    out = {"schema": "large-lab-models-on-userconfirmed-bbox-gt-r785-v1", "gt_source": "user-confirmed bbox pilot r785 (15 imgs, 71 container boxes; Kimi preannotation + user 'bbox可以')", "results": []}
    specs = [("lab_items_yolo", ROOT / "models/lab_items_yolo.pt", LAB_CONTAINER), ("chemeq25_yolo11n", ROOT / "models/chemeq25_yolo11n.pt", CHEMEQ_CONTAINER), ("yolo11n_coco", ROOT / "models/yolo11n.pt", COCO_CONTAINER)]
    for name, w, cls in specs:
        try:
            r = evaluate(w, cls, imgsz=640); r["model_name"] = name; out["results"].append(r); print(name, "AP50", r["ap50"], "preds", r["pred_total"], "at.25", r["at_conf"]["0.25"])
        except Exception as e:
            print(name, "ERR", type(e).__name__, str(e)[:120]); out["results"].append({"model_name": name, "error": type(e).__name__ + ": " + str(e)[:200]})
    out["limits"] = ["EXPLORATORY ONLY: 15-image user-confirmed bbox pilot; container class mapped from multiple model classes (class-agnostic union); NOT full independent test/acceptance.", "Old large models were trained on weak/pseudo or COCO labels; different class sets; not directly comparable to v6.", "Shows whether previous large models perform better than v6 (0.1873) on the same new-source pilot."]
    (OUT / "large_lab_models_on_userconfirmed_bbox_gt_r785.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 旧的大模型在用户确认bbox GT pilot r785上的探索性评估（非验收）", "", "- GT：用户确认bbox pilot r785（15图，71容器框；Kimi预标注+用户“bbox可以”）。", "- 类别映射：各模型容器类→container（class-agnostic合并，agnostic NMS；imgsz640；conf0.001）。", "", "| 模型 | AP50 | preds | conf.25 P | conf.25 R |", "|---|---:|---:|---:|---:|"]
    for r in out["results"]:
        if "error" in r: md.append(f"| {r['model_name']} | ERR | | | |"); continue
        a = r["at_conf"]["0.25"]; md.append(f"| {r['model_name']} | {r['ap50']} | {r['pred_total']} | {a['precision']} | {a['recall']} |")
    md += ["", "- 对照：pilot v6（17图训练）在同一个GT上 AP50=0.1873。", "- 说明：旧大模型训练图多但类/标签弱；此表看它们在新来源pilot上的真实表现；仍非验收。"]
    (OUT / "large_lab_models_on_userconfirmed_bbox_gt_r785.md").write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

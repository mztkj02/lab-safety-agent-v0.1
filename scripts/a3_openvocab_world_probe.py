#!/usr/bin/env python3
"""A3 open-vocab zero-shot pilot: YOLO-World v2 small on 43 numerically-labeled realEHS dev images.

Local weights only (no model-service API, no training, no threshold tuning, no blind).
Weight: D:/XHHinfo/tmp/yolov8s-worldv2.pt downloaded via gh-proxy; recorded sha256.
"""
from __future__ import annotations
import csv, hashlib, json, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FUS = ROOT / "reports/fusion"
WEIGHT = Path(r"D:\XHHinfo\tmp\yolov8s-worldv2.pt")
SRC_URL = "https://gh-proxy.com/https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8s-worldv2.pt"
OUT_JSON = FUS / "a3_openvocab_world_probe.json"
OUT_MD = FUS / "a3_openvocab_world_probe.md"

CONTAINER_CLASSES = ["reagent bottle", "glass bottle", "chemical bottle", "beaker", "flask", "test tube", "graduated cylinder"]
HEAT_CLASSES = ["alcohol lamp", "hot plate", "heating mantle", "bunsen burner"]
CLASSES = CONTAINER_CLASSES + HEAT_CLASSES
C_IDS = set(range(len(CONTAINER_CLASSES)))
H_IDS = set(range(len(CONTAINER_CLASSES), len(CLASSES)))
BUCKETS = [(0, 0), (1, 3), (4, 10), (11, 10**9)]


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def nms_cross_class(dets, thr=0.5):
    kept = []
    for d in sorted(dets, key=lambda x: -x["conf"]):
        if all(iou(d["xyxy"], k["xyxy"]) < thr for k in kept):
            kept.append(d)
    return kept


def metrics(rows, key):
    tp = sum(r[key]["tp"] for r in rows); fp = sum(r[key]["fp"] for r in rows); fn = sum(r[key]["fn"] for r in rows)
    gt = tp + fn; pred = tp + fp
    pos = [r for r in rows if r[f"gt_{key}"] > 0]
    return {"images_evaluated": len(rows), "gt_total": gt, "pred_total": pred, "tp": tp, "fp": fp, "fn": fn,
            "precision": round(tp / pred, 4) if pred else None, "recall": round(tp / gt, 4) if gt else None,
            "f1": round(2 * tp / (2 * tp + fp + fn), 4) if tp else None,
            "positive_images": len(pos), "any_hit_images": sum(1 for r in pos if r[key]["pred"] > 0),
            "zero_gt_fp_images": sum(1 for r in rows if r[f"gt_{key}"] == 0 and r[key]["pred"] > 0),
            "zero_gt_fp_count": sum(r[key]["fp"] for r in rows if r[f"gt_{key}"] == 0)}


def main():
    from ultralytics import YOLOWorld
    rows = list(csv.DictReader((FUS / "a3_labeling_filled.csv").open(encoding="utf-8-sig")))
    # numeric rows: container_numeric OR heat_numeric; selection same as lane eval (43)
    sel = []
    for r in rows:
        c_ok = (r.get("container_count_gt") or "").isdigit(); h_ok = (r.get("heat_source_count_gt") or "").isdigit()
        if c_ok or h_ok:
            p = ROOT / r["image_path"]
            if p.exists():
                sel.append((r, p, c_ok, h_ok))
    assert len(sel) == 43, len(sel)
    img_sha = hashlib.sha256(WEIGHT.read_bytes()).hexdigest() if WEIGHT.exists() else None
    t0 = time.time(); model = YOLOWorld(str(WEIGHT)); load_s = round(time.time() - t0, 3)
    model.set_classes(CLASSES)
    names = {int(k): v for k, v in model.names.items()}
    per_image, t_inf = [], 0.0
    for r, p, c_ok, h_ok in sel:
        t1 = time.time()
        res = model.predict(str(p), conf=0.25, imgsz=640, device="cpu", verbose=False)[0]
        t_inf += time.time() - t1
        dets = []
        if res.boxes is not None and len(res.boxes):
            for c, cf, xy in zip(res.boxes.cls.tolist(), res.boxes.conf.tolist(), res.boxes.xyxy.tolist()):
                ci = int(c)
                dets.append({"cls": names[ci], "cls_id": ci, "conf": round(float(cf), 4), "xyxy": [round(float(x), 1) for x in xy], "group": "container" if ci in C_IDS else "heat"})
        cd = nms_cross_class([d for d in dets if d["group"] == "container"], 0.5)
        hd = nms_cross_class([d for d in dets if d["group"] == "heat"], 0.5)
        gt_c = float(r["container_count_gt"]) if c_ok else None
        gt_h = float(r["heat_source_count_gt"]) if h_ok else None
        prow = {"contact_index": r["contact_index"], "image_id": r["image_id"], "image": p.name, "gt_container": gt_c, "gt_heat": gt_h,
                "approx_container": r.get("annotation_status") == "approx_user_wechat",
                "detections_raw_n": len(dets), "detections_container_nms_n": len(cd), "detections_heat_nms_n": len(hd),
                "dets_container": cd, "dets_heat": hd}
        if gt_c is not None:
            pred = len(cd); prow["gt_key_container"] = gt_c; prow["container"] = {"pred": pred, "tp": min(pred, int(gt_c)), "fp": max(0, pred - int(gt_c)), "fn": max(0, int(gt_c) - pred)}
        if gt_h is not None:
            pred = len(hd); prow["gt_key_heat"] = gt_h; prow["heat"] = {"pred": pred, "tp": min(pred, int(gt_h)), "fp": max(0, pred - int(gt_h)), "fn": max(0, int(gt_h) - pred)}
        # generic gt_<key> for metrics helper
        prow["gt_container"] = gt_c if gt_c is not None else None
        prow["gt_heat"] = gt_h if gt_h is not None else None
        per_image.append(prow)
    # build rows for metrics: helper expects gt_container / gt_heat numeric and container/heat dicts
    crows = [dict(r, gt_container=r["gt_container"]) for r in per_image if "container" in r]
    hrows = [dict(r, gt_heat=r["gt_heat"]) for r in per_image if "heat" in r]
    # rename helper expected keys: r['gt_'+key] => gt_container/gt_heat already set above; fix container rows: rename container->container stays
    # metrics helper uses r['gt_container'] and r['container']; good.
    mc = metrics([dict(r, gt_container=r["gt_container"]) for r in crows], "container")
    mh = metrics([dict(r, gt_heat=r["gt_heat"]) for r in hrows], "heat")
    # buckets on container rows
    buckets = []
    for lo, hi in BUCKETS:
        g = [r for r in crows if lo <= r["gt_container"] <= hi]
        tp = sum(r["container"]["tp"] for r in g); gt = sum(r["gt_container"] for r in g); pred = sum(r["container"]["pred"] for r in g)
        buckets.append({"bucket": f"{lo}-{hi if hi < 10**8 else '+'}", "images": len(g), "gt": gt, "pred": pred, "tp": tp, "recall": round(tp / gt, 4) if gt else None})
    raw_count = Counter(d["cls"] for r in per_image for d in (r["dets_container"] + r["dets_heat"]))
    out = {"schema": "a3-openvocab-world-probe-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "task": "task-64 A3 open-vocab YOLO-World v2 small zero-shot pilot",
           "scope": "43 numeric-label realEHS dev images (37 container/43 heat; 7 approx container rows included); non-blind dev, scene-count coarse only, NOT bbox mAP/acceptance; no training, no threshold tuning, no blind_v1/v2, no default change.",
           "weight": {"path": str(WEIGHT), "source_url": SRC_URL, "bytes": WEIGHT.stat().st_size if WEIGHT.exists() else None, "sha256": img_sha, "model": "YOLOWorld yolov8s-worldv2.pt", "ultralytics": "8.4.226"},
           "config": {"classes": CLASSES, "container_classes": CONTAINER_CLASSES, "heat_classes": HEAT_CLASSES, "conf": 0.25, "imgsz": 640, "device": "cpu", "iou_ultralytics": 0.7, "cross_class_nms_iou": 0.5, "max_det": 300},
           "load_seconds": load_s, "inference_seconds_total": round(t_inf, 2), "metrics": {"container": mc, "heat": mh}, "buckets_container": buckets, "raw_class_counts": dict(raw_count), "per_image": per_image}
    # pre-registered go/no-go (error analysis): container R>=60% AND bucket4-10>=50%; heat>=5/10; zero-gt FP<=1; sampled box validity>=80% (not measurable here without object GT -> fail-closed not assessed)
    b410 = next(b for b in buckets if b["bucket"] == "4-10")["recall"]
    go_checks = {"container_recall>=0.60": mc["recall"] is not None and mc["recall"] >= 0.60, "bucket_4_10_recall>=0.50": b410 is not None and b410 >= 0.50, "heat_hits>=5_of_10": mh["tp"] >= 5, "zero_gt_container_fp<=1": mc["zero_gt_fp_count"] <= 1, "sampled_box_validity>=0.80": None}
    out["go_checks"] = go_checks; out["go_decision"] = "GO" if all(v is True for v in go_checks.values()) else "NO-GO"
    out["limits"] = ["Open-vocab prompt/class wording and model size sensitive; only yolov8s-worldv2 small tested; default conf0.25 no tuning; single run CPU.", "Scene-count coarse eval (TP=min(pred,gt)); no object-level GT boxes; no bbox IoU/mAP; 7 approximate container GT rows; non-blind dev single-label; not acceptance.", "No training; weights downloaded locally via gh-proxy; no model-service API; no blind_v1/v2; no defaults changed."]
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# A3 开放词表 YOLO-World v2 small 全43图零样本试点（Lead直接跑，零API）", "",
             f"- 权重：`yolov8s-worldv2.pt` {out['weight']['bytes']} bytes sha256 `{img_sha}`（下载URL {SRC_URL}）；ultralytics8.4.226；conf0.25/imgsz640/CPU；classes={CLASSES}；容器跨类框IoU≥0.5贪心NMS；未调阈值/未训练/不碰blind/默认。",
             f"- 时间：加载{load_s}s、43图总推理{t_inf:.1f}s；范围：43数值图（37容器/43热源；7≈容器计入）。",
             "", "## 结果（场景计数粗评，TP=min(pred,gt)，非bbox mAP/验收）", "",
             f"- 容器：TP **{mc['tp']}** / FP {mc['fp']} / FN {mc['fn']}（GT {mc['gt_total']}，pred {mc['pred_total']}）→ P {mc['precision']} / **R {mc['recall']*100:.2f}%** / F1 {mc['f1']}；any-hit {mc['any_hit_images']}/{mc['positive_images']}；零GT出框 {mc['zero_gt_fp_images']}图/{mc['zero_gt_fp_count']}框。",
             f"- 热源：TP **{mh['tp']}** / FP {mh['fp']} / FN {mh['fn']}（GT {mh['gt_total']}）→ R {mh['recall']*100:.2f}%；any-hit {mh['any_hit_images']}/{mh['positive_images']}；零热源出框 {mh['zero_gt_fp_images']}图/{mh['zero_gt_fp_count']}框。",
             "- 桶（容器）：" + "；".join(f"{b['bucket']}: {b['tp']}/{b['gt']}={b['recall']*100:.2f}%" if b['recall'] is not None else f"{b['bucket']}: n/a" for b in buckets),
             "- 原始检测类计数：" + json.dumps(dict(raw_count), ensure_ascii=False),
             "", "## 预注册 Go/No-Go（来自错误分析）", "", "```json", json.dumps(out["go_checks"], ensure_ascii=False, indent=2), "```", f"**{out['go_decision']}**（sampled_box_validity 无对象GT不可测→保守未通过）", "",
             "## 边界", *["- " + x for x in out["limits"]], "",
             "## 逐图摘要", "| # | image | gtC | predC | gtH | predH |", "|---|---|---:|---:|---:|---:|"]
    for r in per_image:
        lines.append(f"| {r['contact_index']} | {r['image'][:34]} | {r['gt_container'] if r['gt_container'] is not None else '-'} | {r['detections_container_nms_n']} | {r['gt_heat'] if r['gt_heat'] is not None else '-'} | {r['detections_heat_nms_n']} |")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("WROTE", OUT_JSON.name, OUT_MD.name, "GO", out["go_decision"]); print("container", mc); print("heat", mh); print("buckets", buckets); print("raw", dict(raw_count))


if __name__ == "__main__":
    main()

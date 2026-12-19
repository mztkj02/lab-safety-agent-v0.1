#!/usr/bin/env python3
"""Stronger COCO proxy (YOLO11 s/m/l) on 43 A3 numeric realEHS images + extended teacher box pool NMS sweep.
Local only; post-hoc dev; no bbox GT; no acceptance; no blind/default/training.
"""
from __future__ import annotations
import csv, hashlib, json, sys, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports/fusion"; sys.path.insert(0, str(ROOT / "scripts"))
import a3_container_recall_baseline as base  # noqa: E402
WEIGHTS = {"s": Path(r"D:\XHHinfo\tmp\coco_yolo11s.pt"), "m": Path(r"D:\XHHinfo\tmp\coco_yolo11m.pt"), "l": Path(r"D:\XHHinfo\tmp\coco_yolo11l.pt")}


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3]); inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def nms(boxes, thr=0.5):
    cl = []
    for b in sorted(boxes, key=lambda d: -d["conf"]):
        if all(iou(b["xyxy"], c["xyxy"]) < thr for c in cl):
            cl.append(b)
    return cl


def metrics(predmap, gtmap):
    tp = sum(min(gt, predmap[name]) for name, gt in gtmap.items()); fp = sum(max(0, predmap[name] - gt) for name, gt in gtmap.items()); fn = sum(max(0, gt - predmap[name]) for name, gt in gtmap.items()); G = sum(gtmap.values()); P = sum(predmap[name] for name in gtmap)
    out = {"images": len(gtmap), "gt": G, "pred": P, "tp": tp, "fp": fp, "fn": fn, "precision": round(tp / P, 4) if P else None, "recall": round(tp / G, 4), "f1": round(2 * tp / (2 * tp + fp + fn), 4) if tp else None, "anyhit_pos_images": sum(1 for name, gt in gtmap.items() if gt > 0 and predmap[name] > 0), "positive_images": sum(1 for gt in gtmap.values() if gt > 0), "zero_gt_fp_images": sum(1 for name, gt in gtmap.items() if gt == 0 and predmap[name] > 0), "zero_gt_fp_count": sum(predmap[name] for name, gt in gtmap.items() if gt == 0), "buckets": []}
    for lo, hi in [(0, 0), (1, 3), (4, 10), (11, 10**9)]:
        g = [(name, gt) for name, gt in gtmap.items() if lo <= gt <= hi]; gtp = sum(min(gt, predmap[name]) for name, gt in g); ggt = sum(gt for _, gt in g); gpred = sum(predmap[name] for name, _ in g)
        out["buckets"].append({"bucket": f"{lo}-{hi if hi < 10**8 else '+'}", "images": len(g), "gt": ggt, "pred": gpred, "tp": gtp, "recall": round(gtp / ggt, 4) if ggt else None})
    return out


def main():
    rows = [r for r in csv.DictReader((F / "a3_labeling_filled.csv").open(encoding="utf-8-sig")) if (r.get("container_count_gt") or "").isdigit()]
    gtmap = {Path(r["image_path"]).name: int(r["container_count_gt"]) for r in rows}; assert len(gtmap) == 37
    paths = {Path(r["image_path"]).name: ROOT / r["image_path"] for r in rows}
    out = {"schema": "a3-coco-large-proxy-probe-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "scope": "43 A3 numeric realEHS dev images (37 container GT=241, 7 approx); COCO proxy classes bottle/cup/wine glass; conf0.25 imgsz640 CPU; local only; post-hoc; scene-count coarse; no bbox GT/mAP; not acceptance; no blind/default/training.", "weights": {}, "single_lane": {}, "extended_pool_nms": {}}
    from ultralytics import YOLO
    cocolane = {}
    for tag, wp in WEIGHTS.items():
        if not wp.exists():
            out["weights"][tag] = {"missing": str(wp)}; print("missing", tag, flush=True); continue
        t0 = time.time(); model = YOLO(str(wp)); load_s = round(time.time() - t0, 2); t_inf = 0.0; raw = Counter(); dets_by = {}
        for name, p in paths.items():
            t1 = time.time(); res = model.predict(str(p), conf=0.25, imgsz=640, device="cpu", verbose=False)[0]; t_inf += time.time() - t1
            boxes = []
            if res.boxes is not None and len(res.boxes):
                for c, cf, xy in zip(res.boxes.cls.tolist(), res.boxes.conf.tolist(), res.boxes.xyxy.tolist()):
                    nm = str(res.names[int(c)])
                    if nm not in base.COCO_PROXY: continue
                    raw[nm] += 1; boxes.append({"xyxy": [round(float(x), 1) for x in xy], "conf": round(float(cf), 4), "cls": nm, "source": "coco_" + tag})
            dets_by[name] = boxes; cocolane[name] = len(nms(boxes, 0.5))
        sm = metrics(cocolane, gtmap)
        out["weights"][tag] = {"file": wp.name, "bytes": wp.stat().st_size, "sha256": hashlib.sha256(wp.read_bytes()).hexdigest(), "load_s": load_s, "inference_s": round(t_inf, 2)}
        out["single_lane"][tag] = {"metrics": sm, "raw_counts": dict(raw), "per_image_boxes": dets_by}
        print("COCO", tag, sm, flush=True)
    # extended pool: raw boxes from base ensemble json + large probe extras + new COCO s/m/l boxes
    basep = json.loads((F / "a3_bbox_proposals.json").read_text(encoding="utf-8")); large = json.loads((F / "a3_openvocab_world_large_probe.json").read_text(encoding="utf-8"))
    pool = {x["image"]: list(x["raw_boxes"]) for x in basep["per_image"]}
    for key in ("l:broad_bottle", "m:lab_terms", "m:broad_bottle"):
        for x in large["results"][key]["per_image"]:
            pool.setdefault(x["image"], []).extend([{"xyxy": d["xyxy"], "conf": d["conf"], "cls": d["cls"], "source": key} for d in x["dets_container"]])
    for tag, rec in out["single_lane"].items():
        for name, boxes in rec["per_image_boxes"].items():
            pool.setdefault(name, []).extend(boxes)
    # only container-row images for metrics; pool covers all43
    for thr in (0.5, 0.6, 0.7, 0.8, 0.9):
        pm = {name: len(nms(pool[name], thr)) for name in gtmap}
        sm = metrics(pm, gtmap); out["extended_pool_nms"][str(thr)] = sm; print("POOL", thr, sm, flush=True)
    # choose best recall point (post-hoc diagnostic only)
    best = max(out["extended_pool_nms"].items(), key=lambda kv: kv[1]["recall"]); out["best_posthoc"] = {"thr": best[0], **best[1]}
    (F / "a3_coco_large_proxy_probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 更强COCO proxy (YOLO11 s/m/l) 43图容器评估 + 全teacher框池NMS扫描（Lead本地跑，零API）", "", "- 范围：37容器GT图(GT241，7≈)；COCO代理类 bottle/cup/wine glass；conf0.25/imgsz640/CPU；跨类NMS0.5单lane；本地/零训练/不碰blind/默认；post-hoc dev、场景计数粗评、无bbox GT/非验收。", "", "## 单lane", "| 权重 | sha16 | TP | FP | FN | P | R | F1 | anyhit | 零GT图/框 | 桶(1-3/4-10/>10) |", "|---|---|---:|---:|---:|---:|---:|---:|---|---|---|"]
    for tag, r in out["single_lane"].items():
        m = r["metrics"]; w = out["weights"][tag]; b = m["buckets"]
        md.append(f"| {tag} | {w['sha256'][:16]} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | {m['recall']*100:.2f}% | {m['f1']} | {m['anyhit_pos_images']}/{m['positive_images']} | {m['zero_gt_fp_images']}图/{m['zero_gt_fp_count']}框 | {b[1]['recall']*100:.1f}/{b[2]['recall']*100:.1f}/{b[3]['recall']*100:.1f}% |")
    md += ["", "## 全teacher框池（COCO n/s/m/l + lab_items + YW l:lab_terms/l:broad/m:lab_terms/m:broad）NMS扫描（post-hoc诊断）", "| IoU | pred | TP | FP | FN | P | R | F1 | anyhit | 零GT图/框 | 桶(1-3/4-10/>10) |", "|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|"]
    for thr, m in out["extended_pool_nms"].items():
        b = m["buckets"]
        md.append(f"| {thr} | {m['pred']} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | {m['recall']*100:.2f}% | {m['f1']} | {m['anyhit_pos_images']}/{m['positive_images']} | {m['zero_gt_fp_images']}图/{m['zero_gt_fp_count']}框 | {b[1]['recall']*100:.1f}/{b[2]['recall']*100:.1f}/{b[3]['recall']*100:.1f}% |")
    md += [f"- 最佳post-hoc recall: thr {best[0]} -> R{best[1]['recall']*100:.2f}%，仍<60% Go线；高阈值叠框可能重复，不是验收。", "- 权重在仓外tmp；未入库权重；逐图框在json。"]
    (F / "a3_coco_large_proxy_probe.md").write_text("\n".join(md) + "\n", encoding="utf-8"); print("WROTE")


if __name__ == "__main__":
    main()

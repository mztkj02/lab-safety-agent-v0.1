#!/usr/bin/env python3
"""Box-level container proposal ensemble + per-image numbered proposals for human bbox mini-sheet.
Sources: COCO proxy yolo11n (bottle/cup/wine glass), lab_items_yolo container boxes, YOLO-World v2 large lab_terms boxes.
Local only; no API/tuning/blind. Post-hoc dev analysis; no acceptance.
"""
from __future__ import annotations
import csv, json, sys, time
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports/fusion"; sys.path.insert(0, str(ROOT / "scripts"))
import a3_container_recall_baseline as base  # noqa: E402


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3]); inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def cluster_nms(boxes, thr):
    # boxes: list dict with xyxy, conf, source, cls
    ordered = sorted(boxes, key=lambda d: -d["conf"]); clusters = []
    for b in ordered:
        hit = None
        for c in clusters:
            if iou(b["xyxy"], c["rep"]["xyxy"]) >= thr:
                hit = c; break
        if hit is None:
            clusters.append({"rep": b, "members": [b]})
        else:
            hit["members"].append(b)
        # merge with any cluster? greedy simple
    return clusters


def main():
    rows = list(csv.DictReader((F / "a3_labeling_filled.csv").open(encoding="utf-8-sig")))
    sel = []
    for r in rows:
        co = (r.get("container_count_gt") or "").isdigit(); he = (r.get("heat_source_count_gt") or "").isdigit()
        if co or he:
            p = ROOT / r["image_path"]; assert p.exists(), p
            sel.append((r, p, co, he))
    assert len(sel) == 43
    yw = json.loads((F / "a3_openvocab_world_large_probe.json").read_text(encoding="utf-8"))["results"]["l:lab_terms"]["per_image"]
    yw_by = {x["image"]: x["dets_container"] for x in yw}
    from ultralytics import YOLO
    t0 = time.time(); mc = YOLO(str(ROOT / "models/yolo11n.pt")); lc = YOLO(str(ROOT / "models/lab_items_yolo.pt")); load_s = round(time.time() - t0, 2)
    out = {"schema": "a3-bbox-proposal-ensemble-v1", "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds"),
           "scope": "43 A3 numeric-label realEHS dev images; post-hoc box-level ensemble; scene-count coarse only; no bbox GT; NOT acceptance; no API/blind/default/training.", "weights": {"coco": "models/yolo11n.pt", "lab_items": "models/lab_items_yolo.pt", "yw": "D:/XHHinfo/tmp/yolov8l-worldv2.pt"},
           "config": {"conf": 0.25, "imgsz": 640, "device": "cpu", "merge_nms_iou": 0.5, "yw_prompt_set": "lab_terms"}, "load_s": load_s, "per_image": [], "metrics": {}, "buckets": []}
    all_metrics = {}
    raw_store = {}
    sweep_thresholds = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
    for r, p, co, he in sel:
        boxes = []
        for src, model in (("coco", mc), ("lab_items", lc)):
            res = model.predict(str(p), conf=0.25, imgsz=640, device="cpu", verbose=False)[0]
            if res.boxes is not None:
                for c, cf, xy in zip(res.boxes.cls.tolist(), res.boxes.conf.tolist(), res.boxes.xyxy.tolist()):
                    nm = str(res.names[int(c)])
                    if src == "coco" and nm not in base.COCO_PROXY: continue
                    if src == "lab_items" and base.yolo_group(nm) != "container": continue
                    boxes.append({"xyxy": [round(float(x), 1) for x in xy], "conf": round(float(cf), 4), "cls": nm, "source": src})
        for d in yw_by.get(p.name, []):
            boxes.append({"xyxy": d["xyxy"], "conf": float(d["conf"]), "cls": d["cls"], "source": "yw_l"})
        clusters = cluster_nms(boxes, 0.5)
        props = []
        for i, c in enumerate(sorted(clusters, key=lambda z: (-z["rep"]["conf"], z["rep"]["xyxy"][1], z["rep"]["xyxy"][0])), 1):
            members = c["members"]; bysrc = Counter(m["source"] for m in members); bycls = Counter(m["cls"] for m in members)
            props.append({"box_id": i, "xyxy": c["rep"]["xyxy"], "conf": c["rep"]["conf"], "cls": c["rep"]["cls"], "sources": sorted(bysrc), "n_members": len(members), "member_classes": dict(bycls)})
        raw_store[p.name] = boxes
        detail = {"contact_index": r["contact_index"], "image": p.name, "width": int(r["width"]), "height": int(r["height"]), "gtC": int(r["container_count_gt"]) if co else None, "gtH": int(r["heat_source_count_gt"]) if he else None, "approx": r.get("annotation_status") == "approx_user_wechat", "raw_boxes_by_source": dict(Counter(b["source"] for b in boxes)), "n_after_nms": len(props), "proposals": props, "raw_boxes": boxes}
        out["per_image"].append(detail)
        if co:
            gt = int(r["container_count_gt"]); pred = len(props); all_metrics[r["contact_index"]] = (gt, pred)
    crows = out["per_image"]
    crows = [x for x in crows if x["gtC"] is not None]
    tp = sum(min(x["gtC"], x["n_after_nms"]) for x in crows); fp = sum(max(0, x["n_after_nms"] - x["gtC"]) for x in crows); fn = sum(max(0, x["gtC"] - x["n_after_nms"]) for x in crows); gt = sum(x["gtC"] for x in crows); pred = sum(x["n_after_nms"] for x in crows)
    out["metrics"]["container"] = {"images": len(crows), "gt": gt, "pred": pred, "tp": tp, "fp": fp, "fn": fn, "precision": round(tp / pred, 4) if pred else None, "recall": round(tp / gt, 4), "f1": round(2 * tp / (2 * tp + fp + fn), 4) if tp else None, "anyhit_pos_images": sum(1 for x in crows if x["gtC"] > 0 and x["n_after_nms"] > 0), "positive_images": sum(1 for x in crows if x["gtC"] > 0), "zero_gt_fp_images": sum(1 for x in crows if x["gtC"] == 0 and x["n_after_nms"] > 0), "zero_gt_fp_count": sum(max(0, x["n_after_nms"] - x["gtC"]) for x in crows if x["gtC"] == 0)}
    for lo, hi in [(0, 0), (1, 3), (4, 10), (11, 10**9)]:
        g = [x for x in crows if lo <= x["gtC"] <= hi]; gtp = sum(min(x["gtC"], x["n_after_nms"]) for x in g); ggt = sum(x["gtC"] for x in g); gpred = sum(x["n_after_nms"] for x in g)
        out["buckets"].append({"bucket": f"{lo}-{hi if hi < 10**8 else '+'}", "images": len(g), "gt": ggt, "pred": gpred, "tp": gtp, "recall": round(gtp / ggt, 4) if ggt else None})
    # post-hoc NMS threshold sensitivity (primary remains 0.5 above)
    sweep = {}
    for thr in sweep_thresholds:
        rows_t = []
        for x in out["per_image"]:
            if x["gtC"] is None:
                continue
            n = len(cluster_nms(raw_store[x["image"]], thr))
            rows_t.append((x["gtC"], n))
        stp = sum(min(g, n) for g, n in rows_t); sfp = sum(max(0, n - g) for g, n in rows_t); sfn = sum(max(0, g - n) for g, n in rows_t)
        sgt = sum(g for g, _ in rows_t); spred = sum(n for _, n in rows_t)
        sb = []
        for lo, hi in [(0, 0), (1, 3), (4, 10), (11, 10**9)]:
            g = [(gg, nn) for gg, nn in rows_t if lo <= gg <= hi]
            gt2 = sum(gg for gg, _ in g); tp2 = sum(min(gg, nn) for gg, nn in g)
            sb.append({"bucket": f"{lo}-{hi if hi < 10**8 else '+'}", "gt": gt2, "tp": tp2, "recall": round(tp2 / gt2, 4) if gt2 else None})
        sweep[str(thr)] = {"pred": spred, "tp": stp, "fp": sfp, "fn": sfn, "precision": round(stp / spred, 4) if spred else None, "recall": round(stp / sgt, 4), "f1": round(2 * stp / (2 * stp + sfp + sfn), 4) if stp else None, "anyhit_pos_images": sum(1 for gg, nn in rows_t if gg > 0 and nn > 0), "zero_gt_fp_images": sum(1 for gg, nn in rows_t if gg == 0 and nn > 0), "zero_gt_fp_count": sum(nn for gg, nn in rows_t if gg == 0), "buckets": sb}
    out["nms_threshold_sensitivity_posthoc"] = sweep
    # select mini-sheet shortlist: small gt 2..5, prop count not huge, prefer higher min(prec-ish)
    short = []
    for x in crows:
        if 2 <= x["gtC"] <= 5 and x["n_after_nms"] <= 12:
            short.append({"contact_index": x["contact_index"], "image": x["image"], "gtC": x["gtC"], "n_props": x["n_after_nms"], "hit_possible": min(x["gtC"], x["n_after_nms"]), "approx": x["approx"]})
    out["shortlist_for_human_bbox"] = short
    (F / "a3_bbox_proposals.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# A3 容器框级ensemble提案 + 人审小联系表候选（Lead本地跑，零API）", "",
          "- 来源：COCO代理(yolo11n bottle/cup/wine glass)、lab_items container组、YOLO-World v2 large lab_terms框；conf0.25/imgsz640/CPU；跨源贪心NMS IoU0.5；**无对象级GT框，场景计数粗评仅用于排序，不是bbox mAP/验收**。",
          f"- 容器37图：NMS后唯一框 pred {pred}；TP(计数) {tp}/GT{gt} → R {tp/gt*100:.2f}%；FP计数 {fp}；anyhit {out['metrics']['container']['anyhit_pos_images']}/{out['metrics']['container']['positive_images']}；零GT FP {out['metrics']['container']['zero_gt_fp_images']}图/or {out['metrics']['container']['zero_gt_fp_count']}框；桶：" + "；".join(f"{b['bucket']} {b['tp']}/{b['gt']}={b['recall']*100:.2f}%" if b['recall'] is not None else f"{b['bucket']} n/a" for b in out["buckets"]),
          "- **意义**：这是第一次把三模型框做NMS级并集（但仍无GT框验证框质量/重复框是否真同一物体；FP计数为pred-gt差，可能含重复框）。",
          "", "## 人审bbox小联系表候选（gt 2–5且NMS提案≤12）", "| # | image | 你标GT容器 | NMS框数 | 可能覆盖TP上限 | ≈近似 |", "|---|---|---:|---:|---:|---|"]
    for s in short: md.append(f"| {s['contact_index']} | {s['image'][:38]} | {s['gtC']} | {s['n_props']} | {s['hit_possible']} | {'Y' if s['approx'] else ''} |")
    md += ["", "完整每图编号框/坐标/来源在 `a3_bbox_proposals.json`；下一步生成带框联系表发用户确认框是否为容器，得到对象级GT框后用于微调/评估。", "- 边界：非盲dev；无对象级GT，故只给计数级/覆盖上限；7≈GT；未跑blind_v1/v2；未改默认/权重/阈值。"]
    md += ["", "## Post-hoc NMS阈值敏感性（仅诊断，主结果仍0.5）", "", "| IoU | pred | TP | FP | FN | P | R | F1 | anyhit | 零GT图/框 | 1–3桶 | 4–10桶 | >10桶 |", "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|"]
    for thr, s in sweep.items():
        b1 = s["buckets"][1]["recall"]; b2 = s["buckets"][2]["recall"]; b3 = s["buckets"][3]["recall"]
        md.append(f"| {thr} | {s['pred']} | {s['tp']} | {s['fp']} | {s['fn']} | {s['precision']} | {s['recall']*100:.2f}% | {s['f1']} | {s['anyhit_pos_images']}/26 | {s['zero_gt_fp_images']}图/{s['zero_gt_fp_count']}框 | {b1*100:.1f}% | {b2*100:.1f}% | {b3*100:.1f}% |")
    md += ["- 阈值高→保留更多重叠框→TP上升但FP也升；低→合并更多→FP降TP可能降。任何单点均只是post-hoc dev诊断，按Go线（R≥60%、4–10≥50%）判断后决定是否继续，不据此改默认/不宣称验收。"]
    (F / "a3_bbox_proposals.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("metrics", out["metrics"]["container"]); print("buckets", out["buckets"]); print("shortlist", short)


if __name__ == "__main__":
    main()

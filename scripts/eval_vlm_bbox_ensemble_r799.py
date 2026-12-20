"""Evaluate DeepSeek VLM bbox 3-pass ensemble on user-confirmed bbox pilot r785 (15 imgs; exploratory).
container = v3 container-only primary + v2*.6 + v1*.6 (dedupe IoU>=.5); heat = v2 primary + v1*.7.
WARNING: weights chosen on same pilot -> exploratory, not independent acceptance.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "reports/fusion/vlm_bbox_pilot15_r798"


def load(fn): return {x["sample_id"]: x for x in json.loads((OUT / fn).read_text(encoding="utf-8"))["items"]}


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def ap_for(gt, merged, cls):
    recs = []
    for it in gt["items"]:
        sid = it["sample_id"]
        recs.append({"sid": sid,
                     "gt": [b["xyxy"] for b in it["boxes"] if (b["label"] == "container") == (cls == 0)],
                     "preds": [{"xyxy": b["xyxy"], "conf": b["confidence"]} for b in merged[sid]["boxes"] if (b["label"] == "container") == (cls == 0)]})
    total = sum(len(r["gt"]) for r in recs); allp = []
    for ri, r in enumerate(recs):
        for p in r["preds"]: allp.append({**p, "img": ri})
    allp.sort(key=lambda p: -p["conf"]); used = {ri: set() for ri in range(len(recs))}; flags = []; tpc = 0
    for p in allp:
        r = recs[p["img"]]; best = 0.0; bi = -1
        for gi, g in enumerate(r["gt"]):
            if gi in used[p["img"]]: continue
            v = iou(p["xyxy"], g)
            if v > best: best = v; bi = gi
        if bi >= 0 and best >= 0.5: used[p["img"]].add(bi); flags.append(True); tpc += 1
        else: flags.append(False)
    tp = fp = 0; pr = []
    for f in flags:
        tp += 1 if f else 0; fp += 0 if f else 1
        pr.append((tp / total if total else 0.0, tp / (tp + fp) if tp + fp else 0.0))
    env = [0.0] * len(pr); mx = 0.0
    for i in range(len(pr) - 1, -1, -1): mx = max(mx, pr[i][1]); env[i] = mx
    ap = 0.0; prev = 0.0
    for (rec, _), p in zip(pr, env): ap += (rec - prev) * p; prev = rec
    return {"ap50": round(ap, 4), "tp": tpc, "gt": total, "preds": len(allp), "recall": round(tpc / total, 4) if total else None}


def main():
    gt = json.loads((ROOT / "data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json").read_text(encoding="utf-8"))
    v1 = load("boxes.json"); v2 = load("boxes_v2.json"); v3 = load("boxes_v3_container.json")
    def conv(src, name):
        return {sid: [{"xyxy": b["xyxy"], "conf": float(b.get("confidence", .5)), "cls": 0 if b["label"] == "container" else 1, "src": name} for b in it.get("boxes", [])] for sid, it in src.items()}
    p1 = conv(v1, "v1"); p2 = conv(v2, "v2"); p3 = conv(v3, "v3")
    merged = {}
    for it in gt["items"]:
        sid = it["sample_id"]; cs = []; hs = []
        for src, mult in [(p3, 1.0), (p2, .6), (p1, .6)]:
            for pb in src[sid]:
                if pb["cls"] != 0: continue
                if any(iou(pb["xyxy"], q["xyxy"]) >= .5 for q in cs): continue
                cs.append({**pb, "conf": min(1.0, pb["conf"] * mult)})
        for src, mult in [(p2, 1.0), (p1, .7)]:
            for pb in src[sid]:
                if pb["cls"] != 1: continue
                if any(iou(pb["xyxy"], q["xyxy"]) >= .5 for q in hs): continue
                hs.append({**pb, "conf": min(1.0, pb["conf"] * mult)})
        merged[sid] = {"sample_id": sid, "boxes": [{"label": "container" if x["cls"] == 0 else "heat_source", "xyxy": x["xyxy"], "confidence": round(x["conf"], 4), "source_pass": x["src"]} for x in cs + hs]}
    (OUT / "ensemble_boxes_pilot15.json").write_text(json.dumps({"schema": "vlm-bbox-ensemble-pilot15-r799-v1", "not_gold": True, "purpose": "diagnostic_only_not_training", "method": "container=v3 final + v2*.6 + v1*.6 dedupe(IoU>=.5); heat=v2 + v1*.7", "n": 15, "items": list(merged.values()), "limits": ["Weights chosen on same pilot15; exploratory NOT independent acceptance."]}, ensure_ascii=False, indent=2), encoding="utf-8")
    c = ap_for(gt, merged, 0); h = ap_for(gt, merged, 1); res = {"schema": "vlm-bbox-ensemble-eval-pilot15-r799", "n_images": 15, "gt_source": "user-confirmed bbox pilot r785 (Kimi preannotation + user bbox可以)", "method": "VLM(DeepSeek) 3 blind passes: v3-container final + v2 + v1 ensemble", "container": c, "heat_source": h, "mAP50_2class_mean": round((c["ap50"] + h["ap50"]) / 2, 4), "limits": ["Exploratory pilot15; weights selected on same pilot -> optimistic / test-set tuning risk; NOT independent acceptance.", "Only 15 images / 71 container +23 heat boxes; user-confirmed AI boxes, not human-drawn.", "DeepSeek VLM direct boxes (large-model path), NOT YOLO mAP; hard acceptance still not met.", "Need independent larger holdout/user-confirmed set to confirm 80%."]}
    (OUT / "ensemble_eval_pilot15.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# VLM三路标框融合 · pilot15 探索性评估（r799，最终v3重算）", "", f"- 方法：DeepSeek VLM三遍；容器=v3最终版主+v2*.6+v1*.6（IoU≥.5去重）；热源=v2主+v1*.7。", f"- **容器 AP50 {c['ap50']*100:.2f}%**（TP {c['tp']}/{c['gt']}，recall {c['recall']*100:.1f}%）", f"- **热源 AP50 {h['ap50']*100:.2f}%**（TP {h['tp']}/{h['gt']}）", f"- **2类mAP50 {res['mAP50_2class_mean']*100:.2f}%**", "", "## 边界", "- pilot仅15图（你确认的Kim预标注框，非人画）；融合权重在同pilot上选→探索性、偏乐观，不是独立验收。", "- 大模型VLM直接标框，不是YOLO mAP；硬验收（mAP≥90、漏报<10%等）仍未达到。"]
    (OUT / "ensemble_eval_pilot15.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

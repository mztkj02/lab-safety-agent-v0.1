"""r800: 独立确认 —— 在未参与调参的扩大56张（r786 AI框，非用户确认）上评 VLM bbox v3 容器 AP50。
用法: python scripts/eval_vlm_bbox_expand56_r800.py [--v3-dir reports/fusion/vlm_bbox_expand56_r800]
只当独立诊断（GT 是 AI 框、未用户确认、非验收）。
"""
from __future__ import annotations
import argparse, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GT56 = ROOT / "reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json"


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def ap50(recs, cls):
    total = sum(len(r["gt"][cls]) for r in recs); allp = []
    for ri, r in enumerate(recs):
        for p in r["preds"]:
            if p["cls"] == cls: allp.append({**p, "img": ri})
    allp.sort(key=lambda p: -p["conf"]); used = {ri: set() for ri in range(len(recs))}; flags = []; tpc = 0
    for p in allp:
        r = recs[p["img"]]; best = 0.0; bi = -1
        for gi, g in enumerate(r["gt"][cls]):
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
    ap = argparse.ArgumentParser(); ap.add_argument("--v3-dir", default="reports/fusion/vlm_bbox_expand56_r800"); ap.add_argument("--out", default="reports/fusion/vlm_bbox_expand56_r800/score_v3_container.json")
    a = ap.parse_args(); d = ROOT / a.v3_dir
    parts = []
    for p in sorted(d.glob("v3_part*.json")):
        x = json.loads(p.read_text(encoding="utf-8-sig")); parts.extend(x["items"])
        print(p.name, len(x["items"]))
    gt = json.loads(GT56.read_text(encoding="utf-8"))
    by = {x["sample_id"]: x for x in parts}
    missing = [it["sample_id"] for it in gt["items"] if it["sample_id"] not in by]
    print("parts items", len(parts), "missing", len(missing), missing[:5])
    recs = []
    for it in gt["items"]:
        sid = it["sample_id"]; pr = by.get(sid, {}).get("boxes", [])
        recs.append({"sid": sid,
                     "gt": {0: [b["xyxy"] for b in it["boxes"] if b["label"] == "container"], 1: [b["xyxy"] for b in it["boxes"] if b["label"] == "heat_source"]},
                     "preds": [{"xyxy": b["xyxy"], "conf": float(b.get("confidence", 0.5)), "cls": 0 if b["label"] == "container" else 1} for b in pr]})
    c = ap50(recs, 0); h = ap50(recs, 1)
    res = {"schema": "vlm-bbox-expand56-eval-r800", "n_images": len(recs), "missing": missing, "gt": "merged_boxes_r786 (56 imgs, 439 container + 4 heat; AI boxes, NOT user-confirmed, NOT gold)", "preds": "VLM v3 container-only 4 passes (CommandCode DS V4.1 Flash)", "container": c, "heat_source": h, "limits": ["Independent confirmation set (not used for tuning), but GT is AI boxes not user-confirmed and not human-drawn.", "v3 container-only: heat predictions absent → heat numbers meaningless here.", "Diagnostic only, not acceptance."]}
    (ROOT / a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

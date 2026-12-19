#!/usr/bin/env python3
"""Larger YOLO-World v2 (m/l) open-vocab prompt pilot on 43 numeric-label A3 realEHS dev images.
Local only; no API service, no training, no threshold tuning, no blind. Post-hoc prompt sensitivity follow-up.
"""
from __future__ import annotations
import csv, hashlib, json, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from ultralytics import YOLOWorld

ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "reports/fusion"
TMP = Path(r"D:\XHHinfo\tmp")
OUT_JSON = F / "a3_openvocab_world_large_probe.json"
OUT_MD = F / "a3_openvocab_world_large_probe.md"
WEIGHTS = {"m": TMP / "yolov8m-worldv2.pt", "l": TMP / "yolov8l-worldv2.pt"}
SETS = {
    "lab_terms": ["laboratory glassware", "chemical container", "reagent container", "storage bottle", "bottle", "jar", "beaker", "flask", "alcohol lamp", "hot plate"],
    "broad_bottle": ["bottle", "jar", "vial", "glass bottle", "plastic bottle", "beaker", "flask", "test tube", "cylinder", "alcohol lamp", "hot plate", "burner", "flame"],
}
HEAT_KEYS = ("lamp", "plate", "mantle", "burner", "flame")


def iou(a, b):
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1]); x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def nms(dets, thr=0.5):
    kept = []
    for d in sorted(dets, key=lambda x: -x["conf"]):
        if all(iou(d["xyxy"], k["xyxy"]) < thr for k in kept):
            kept.append(d)
    return kept


def summarize(rows):
    c = [r for r in rows if r["gtC"] is not None]; h = [r for r in rows if r["gtH"] is not None]
    tp = sum(r["tpC"] for r in c); fp = sum(r["fpC"] for r in c); fn = sum(r["fnC"] for r in c); gt = sum(r["gtC"] for r in c); pred = sum(r["predC"] for r in c)
    htp = sum(r["tpH"] for r in h); hfp = sum(r["fpH"] for r in h); hfn = sum(r["fnH"] for r in h); hgt = sum(r["gtH"] for r in h); hpred = sum(r["predH"] for r in h)
    buckets = []
    for lo, hi in [(0, 0), (1, 3), (4, 10), (11, 10**9)]:
        g = [r for r in c if lo <= r["gtC"] <= hi]; gtp = sum(r["tpC"] for r in g); ggt = sum(r["gtC"] for r in g); gpred = sum(r["predC"] for r in g)
        buckets.append({"bucket": f"{lo}-{hi if hi < 10**8 else '+'}", "images": len(g), "gt": ggt, "pred": gpred, "tp": gtp, "recall": round(gtp / ggt, 4) if ggt else None})
    return {"container": {"images": len(c), "gt": gt, "pred": pred, "tp": tp, "fp": fp, "fn": fn, "precision": round(tp / pred, 4) if pred else None, "recall": round(tp / gt, 4), "f1": round(2 * tp / (2 * tp + fp + fn), 4) if tp else None, "anyhit_pos_images": sum(1 for r in c if r["gtC"] > 0 and r["predC"] > 0), "positive_images": sum(1 for r in c if r["gtC"] > 0), "zero_gt_fp_images": sum(1 for r in c if r["gtC"] == 0 and r["predC"] > 0), "zero_gt_fp_count": sum(max(0, r["predC"] - r["gtC"]) for r in c if r["gtC"] == 0)}, "heat": {"images": len(h), "gt": hgt, "pred": hpred, "tp": htp, "fp": hfp, "fn": hfn, "recall": round(htp / hgt, 4), "anyhit_pos_images": sum(1 for r in h if r["gtH"] > 0 and r["predH"] > 0), "positive_images": sum(1 for r in h if r["gtH"] > 0)}, "buckets": buckets}


def main():
    rows = list(csv.DictReader((F / "a3_labeling_filled.csv").open(encoding="utf-8-sig")))
    sel = []
    for r in rows:
        co = (r.get("container_count_gt") or "").isdigit(); he = (r.get("heat_source_count_gt") or "").isdigit()
        if co or he:
            sel.append((r, ROOT / r["image_path"], co, he))
    assert len(sel) == 43
    out = {"schema": "a3-openvocab-world-large-probe-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "task": "post-hoc larger-model follow-up to task-64; NOT preregistered; no acceptance",
           "scope": "43 numeric-label A3 realEHS dev images; post-hoc prompt sets chosen after seeing s-model prompt sensitivity; non-blind dev; scene-count coarse; no blind/default/training/API.", "weights": {}, "results": {}}
    for tag, wp in WEIGHTS.items():
        if not wp.exists():
            out["weights"][tag] = {"path": str(wp), "missing": True}; continue
        sha = hashlib.sha256(wp.read_bytes()).hexdigest(); t0 = time.time(); model = YOLOWorld(str(wp)); load_s = round(time.time() - t0, 2)
        out["weights"][tag] = {"path": str(wp), "bytes": wp.stat().st_size, "sha256": sha, "load_s": load_s, "model": wp.name}
        for setname, classes in SETS.items():
            model.set_classes(classes); names = {int(k): v for k, v in model.names.items()}; t_inf = 0.0; raw = Counter(); per = []
            for r, p, co, he in sel:
                t1 = time.time(); res = model.predict(str(p), conf=0.25, imgsz=640, device="cpu", verbose=False)[0]; t_inf += time.time() - t1
                dets = []
                if res.boxes is not None and len(res.boxes):
                    for c, cf, xy in zip(res.boxes.cls.tolist(), res.boxes.conf.tolist(), res.boxes.xyxy.tolist()):
                        cl = names[int(c)]; raw[cl] += 1; dets.append({"cls": cl, "conf": round(float(cf), 4), "xyxy": [round(float(x), 1) for x in xy], "group": "heat" if any(k in cl for k in HEAT_KEYS) else "container"})
                cd = nms([d for d in dets if d["group"] == "container"]); hd = nms([d for d in dets if d["group"] == "heat"])
                gtC = int(r["container_count_gt"]) if co else None; gtH = int(r["heat_source_count_gt"]) if he else None
                predC = len(cd); predH = len(hd)
                per.append({"contact_index": r["contact_index"], "image": p.name, "gtC": gtC, "predC": predC, "tpC": min(predC, gtC) if gtC is not None else 0, "fpC": max(0, predC - gtC) if gtC is not None else 0, "fnC": max(0, gtC - predC) if gtC is not None else 0, "gtH": gtH, "predH": predH, "tpH": min(predH, gtH) if gtH is not None else 0, "fpH": max(0, predH - gtH) if gtH is not None else 0, "fnH": max(0, gtH - predH) if gtH is not None else 0, "dets_container": cd, "dets_heat": hd})
            sm = summarize(per)
            # go checks vs error analysis line
            b410 = next(b for b in sm["buckets"] if b["bucket"] == "4-10")["recall"]
            checks = {"container_recall>=0.60": sm["container"]["recall"] >= 0.60, "bucket_4_10_recall>=0.50": b410 is not None and b410 >= 0.50, "heat_hits>=5_of_10": sm["heat"]["tp"] >= 5, "zero_gt_container_fp<=1": sm["container"]["zero_gt_fp_count"] <= 1, "sampled_box_validity>=0.80": None}
            res_out = {"classes": classes, "raw_counts": dict(raw), "metrics": sm, "go_checks": checks, "go_decision": "GO" if all(v is True for v in checks.values()) else "NO-GO", "inference_seconds_total": round(t_inf, 2), "per_image": per}
            out["results"][f"{tag}:{setname}"] = res_out
            print(f"== {tag}:{setname} C {sm['container']} H {sm['heat']} buckets {sm['buckets']} -> {res_out['go_decision']} raw {dict(raw)}", flush=True)
            # checkpoint
            OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# YOLO-World v2 medium/large 开放词表 43图 post-hoc扩试（Lead本地跑，零API）", "", "- 说明：post-hoc后续试验；prompt sets由s-model诊断后选定，**非预注册/非验收**；conf0.25/imgsz640/CPU/跨类IoU0.5 NMS；43数值图（37容器/43热源；7≈）；不碰blind/默认/训练。", ""]
    for k, r in out["results"].items():
        c = r["metrics"]["container"]; h = r["metrics"]["heat"]
        lines += [f"## {k} — **{r['go_decision']}**", f"- 容器 TP{c['tp']}/FP{c['fp']}/FN{c['fn']} GT{c['gt']} → P{c['precision']} **R{c['recall']*100:.2f}%** F1 {c['f1']}；anyhit {c['anyhit_pos_images']}/{c['positive_images']}；零GT {c['zero_gt_fp_images']}图/{c['zero_gt_fp_count']}框", f"- 热源 TP{h['tp']}/FN{h['fn']} GT{h['gt']} → R{h['recall']*100:.2f}% anyhit {h['anyhit_pos_images']}/{h['positive_images']}", "- 桶：" + "；".join(f"{b['bucket']} {b['tp']}/{b['gt']}={b['recall']*100:.2f}%" if b['recall'] is not None else f"{b['bucket']} n/a" for b in r["metrics"]["buckets"]), "- raw：" + json.dumps(r["raw_counts"], ensure_ascii=False), ""]
    lines += ["- 边界：dev标签选prompt的post-hoc；n43非盲单标；场景计数粗评非bbox mAP；即使GO也只开下一轮独立验证，不直接改默认/不宣称收益。"]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("WROTE", OUT_JSON.name, OUT_MD.name)


if __name__ == "__main__":
    main()

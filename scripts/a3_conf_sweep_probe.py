#!/usr/bin/env python3
"""Zero-API confidence sweep for A3 local detector weights on the same 10 non-blind images.

No GT labels here: reports raw detection counts/classes only; lower confidence is NOT recall.
"""
from __future__ import annotations

import gc
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "reports/fusion/a3_container_recall_baseline.json"
OUT_JSON = ROOT / "reports/fusion/a3_conf_sweep_probe.json"
OUT_MD = ROOT / "reports/fusion/a3_conf_sweep_probe.md"
WEIGHTS = ["models/lab_items_yolo.pt", "models/chemeq25_yolo11n.pt"]
CONFS = [0.25, 0.15, 0.10]
MIN_AVAIL_GB = float(os.environ.get("A3_MIN_AVAIL_GB", "1.0"))


def main():
    src = json.loads(BASE.read_text(encoding="utf-8"))
    images = src.get("images_selected") or []
    out = {"schema": "a3-conf-sweep-probe-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "scope": "Read-only local YOLO confidence sweep on same 10 non-blind A3 images; no GT, no blind_v1, no tuning claim; counts/classes only.",
           "weights": {}, "blocks": []}
    for rel in WEIGHTS:
        w = ROOT / rel
        avail = round(psutil.virtual_memory().available / 1024 ** 3, 2)
        if not w.exists():
            out["blocks"].append({"weights": rel, "reason": "missing"}); continue
        if avail < MIN_AVAIL_GB:
            out["blocks"].append({"weights": rel, "reason": "low_memory", "avail_gb": avail}); continue
        try:
            from ultralytics import YOLO
            t0 = time.time(); model = YOLO(str(w)); load_s = time.time() - t0
        except Exception as exc:
            out["blocks"].append({"weights": rel, "reason": f"load_error:{type(exc).__name__}:{str(exc)[:180]}"}); continue
        lane = {"weights": rel, "load_s": round(load_s, 2), "confs": {}}
        for conf in CONFS:
            images_out = []
            for im in images:
                p = Path(im["path"])
                if not p.exists():
                    images_out.append({"name": im["name"], "error": "missing_image"}); continue
                try:
                    t0 = time.time(); res = model.predict(str(p), conf=conf, verbose=False); dt = time.time() - t0
                    dets = []
                    for r in res:
                        names = getattr(r, "names", {}) or {}
                        boxes = getattr(r, "boxes", None)
                        if boxes is None:
                            continue
                        for i in range(len(boxes)):
                            cid = int(boxes.cls[i].item()); cf = float(boxes.conf[i].item())
                            dets.append({"cls": str(names.get(cid, cid)), "conf": round(cf, 3)})
                    images_out.append({"name": im["name"], "source": im.get("source"), "n": len(dets), "dets": dets[:40], "time_s": round(dt, 2)})
                except Exception as exc:
                    images_out.append({"name": im["name"], "error": f"{type(exc).__name__}:{str(exc)[:160]}"})
            lane["confs"][str(conf)] = images_out
        out["weights"][rel] = lane
        try:
            del model
        except Exception:
            pass
        gc.collect()
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# A3 本地检测权重置信度扫描探针（零API只读）", "",
          f"- 日期：{out['generated_at']}；同一组10张非盲A3图；conf=0.25(默认)/0.15/0.10；iou默认；**没有GT标注，框多≠召回高，也不代表可以调阈值达标；未碰blind_v1**", ""]
    if out["blocks"]:
        md += ["## 阻塞"] + [f"- {b}" for b in out["blocks"]] + [""]
    for rel, lane in out["weights"].items():
        md += [f"## {rel}", "", f"- load_s={lane['load_s']}；各 conf 总框数/有框图数：", ""]
        for conf, imgs in lane["confs"].items():
            total = sum(x.get("n", 0) for x in imgs)
            nonempty = sum(1 for x in imgs if x.get("n", 0) > 0)
            md.append(f"- **conf={conf}**：总框 {total}，有框图 {nonempty}/10")
            md.append("  - " + "；".join(f"{x['name'].split('_')[0]}_{x['name'].split('_')[1] if '_' in x['name'] else ''}={x.get('n','ERR')}" for x in imgs))
        md.append("")
        md += ["| conf | 真实EHS 6图逐图框数 | synth 4图框数 | 全部类别 top |", "|---|---|---|---|"]
        for conf, imgs in lane["confs"].items():
            real = [f"{x['name'][:7]}:{x.get('n','ERR')}" for x in imgs if x.get("source") == "real_ehs_curated"]
            syn = [f"{x['name']}:{x.get('n','ERR')}" for x in imgs if x.get("source") != "real_ehs_curated"]
            classes = {}
            for x in imgs:
                for d in x.get("dets") or []:
                    classes[d["cls"]] = classes.get(d["cls"], 0) + 1
            top = ", ".join(f"{k}×{v}" for k, v in sorted(classes.items(), key=lambda kv: -kv[1])[:10])
            md.append(f"| {conf} | {' '.join(real)} | {' '.join(syn)} | {top} |")
    md += ["", "## 结论边界", "- 低 conf 只说明候选框变多；必须用人工容器/热源标注才算 recall/FPR，当前无标注禁止宣称改善；本探针未改默认阈值/规则/权重。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT), "blocks", out["blocks"])
    for rel, lane in out["weights"].items():
        for conf, imgs in lane["confs"].items():
            print(rel, conf, "boxes", sum(x.get("n", 0) for x in imgs), "nonempty", sum(1 for x in imgs if x.get("n", 0) > 0))


if __name__ == "__main__":
    main()

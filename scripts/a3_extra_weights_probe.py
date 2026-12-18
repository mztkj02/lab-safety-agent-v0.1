#!/usr/bin/env python3
"""Zero-API read-only probe: alternate local weights (chemeq25 / heinsight) on same A3 non-blind images."""
from __future__ import annotations

import gc
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "reports/fusion/a3_container_recall_baseline.json"
OUT_JSON = ROOT / "reports/fusion/a3_extra_weights_probe.json"
OUT_MD = ROOT / "reports/fusion/a3_extra_weights_probe.md"
WEIGHTS = ["models/chemeq25_yolo11n.pt", "models/heinsight_chemical.pt"]
MIN_AVAIL_GB = float(os.environ.get("A3_MIN_AVAIL_GB", "1.0"))


def main():
    src = json.loads(BASE.read_text(encoding="utf-8"))
    images = src.get("images_selected") or []
    out = {"schema": "a3-extra-weights-probe-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "scope": "Read-only local YOLO probes on the same 10 non-blind A3 images, default Ultralytics conf/iou; no blind_v1; no tuning; not an accuracy claim.",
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
        lane = {"weights": rel, "load_s": round(load_s, 2), "images": []}
        for im in images:
            p = Path(im["path"])
            if not p.exists():
                lane["images"].append({"name": im["name"], "error": "missing_image"}); continue
            try:
                t0 = time.time(); res = model.predict(str(p), verbose=False); dt = time.time() - t0
                dets = []
                for r in res:
                    names = getattr(r, "names", {}) or {}
                    boxes = getattr(r, "boxes", None)
                    if boxes is None:
                        continue
                    for i in range(len(boxes)):
                        cls_id = int(boxes.cls[i].item()); conf = float(boxes.conf[i].item())
                        dets.append({"cls": str(names.get(cls_id, cls_id)), "conf": round(conf, 3)})
                lane["images"].append({"name": im["name"], "source": im.get("source"), "n": len(dets),
                                       "dets": dets[:30], "time_s": round(dt, 2)})
            except Exception as exc:
                lane["images"].append({"name": im["name"], "error": f"{type(exc).__name__}:{str(exc)[:160]}"})
        out["weights"][rel] = lane
        try:
            del model
        except Exception:
            pass
        gc.collect()
        out["avail_gb_after_" + Path(rel).stem] = round(psutil.virtual_memory().available / 1024 ** 3, 2)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# A3 额外本地权重探针（chemeq25 / heinsight，零API只读）", "",
             f"- 日期：{out['generated_at']}；分支1218noon；同一组A3 10张非盲图；Ultralytics 默认conf/iou；**未调阈值、未碰blind_v1、非准确率**", ""]
    if out["blocks"]:
        lines += ["## 阻塞"] + [f"- {b}" for b in out["blocks"]] + [""]
    for rel, lane in out["weights"].items():
        lines += [f"## {rel}", "", f"- load_s={lane['load_s']}；10图总框数={sum(x.get('n',0) for x in lane['images'])}；有效推理图={sum(1 for x in lane['images'] if 'n' in x)}/10", "",
                  "| image | n | dets(top) |", "|---|---:|---|"]
        for x in lane["images"]:
            dets = "、".join(f"{d['cls']}:{d['conf']}" for d in (x.get("dets") or [])[:6])
            lines.append(f"| {x['name']} | {x.get('n', 'ERR')} | {dets or ('ERR ' + str(x.get('error','')) if x.get('error') else '—')} |")
        lines.append("")
    lines += ["## 结论边界", "- 只读看这些权重是否值得作为A3容器候选生成器；类别名称/语义与真实风险-容器映射需人工核，不把模型输出当GT；非热源active证据。", "- 若真实EHS图仍漏/误检，则支持A3结论：需真实标注/数据/开放词表训练，不能靠换权重蒙。" ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT))
    for rel, lane in out["weights"].items():
        print(rel, "images", len(lane["images"]), "boxes", sum(x.get("n", 0) for x in lane["images"]))
    print("blocks", out["blocks"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Independent read-only recheck of ChemEq25 test metrics with existing weights.

No training, no threshold tuning, no split edits, no overwrite of original reports.
Runs Ultralytics val on (a) full clean test (445 images) and (b) near-duplicate-excluded test (396).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ROOT / "models/chemeq25_yolo11n.pt"
CASES = [
    ("full_clean_test", ROOT / "data/chemeq25_v3_clean/data.yaml", "test"),
    ("nodup_test", ROOT / "data/chemeq25_v3_clean_test_nodup/data.yaml", "test"),
]
OUT_JSON = ROOT / "reports/fusion/chemeq25_independent_test_recheck.json"
OUT_MD = ROOT / "reports/fusion/chemeq25_independent_test_recheck.md"


def main():
    out = {"schema": "chemeq25-independent-test-recheck-v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "weights": str(WEIGHTS.relative_to(ROOT)), "scope": "Read-only Ultralytics val on existing clean test splits; no training/tuning/split edits; CPU; not end-to-end risk acceptance.",
           "avail_gb_start": round(psutil.virtual_memory().available / 1024 ** 3, 2), "cases": {}, "blocks": []}
    if not WEIGHTS.exists():
        out["blocks"].append({"reason": "missing_weights"}); OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"); return
    try:
        from ultralytics import YOLO
    except Exception as exc:
        out["blocks"].append({"reason": f"import_error:{type(exc).__name__}:{str(exc)[:200]}"}); OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"); return
    model = None
    for name, data, split in CASES:
        if not data.exists():
            out["blocks"].append({"case": name, "reason": "missing_data_yaml"}); continue
        try:
            t0 = time.time()
            if model is None:
                model = YOLO(str(WEIGHTS))
            res = model.val(data=str(data), split=split, imgsz=640, batch=16, device="cpu", workers=0, verbose=False, plots=False,
                            project=str(Path(os.environ.get("TEMP", "D:/XHHinfo/tmp")) / "chemeq25_recheck"), name=name, exist_ok=True)
            rd = {str(k): (float(v) if isinstance(v, (int, float)) else v) for k, v in (getattr(res, "results_dict", {}) or {}).items()}
            case = {"data_yaml": str(data.relative_to(ROOT)), "split": split, "elapsed_s": round(time.time() - t0, 2), "results_dict": rd}
            for key in ("speed", "nt_per_class", "confusion_matrix", "ap_class_index"):
                val = getattr(res, key, None)
                if key == "speed" and isinstance(val, dict):
                    case["speed_ms"] = val
                elif key == "ap_class_index":
                    case["ap_class_index_len"] = len(val) if val is not None else None
            out["cases"][name] = case
            print(name, "metrics", {k: rd.get(k) for k in rd if "mAP" in k or "precision" in k or "recall" in k}, "elapsed", case["elapsed_s"])
        except Exception as exc:
            out["blocks"].append({"case": name, "reason": f"val_error:{type(exc).__name__}:{str(exc)[:260]}"}); print("ERR", name, exc)
    out["avail_gb_end"] = round(psutil.virtual_memory().available / 1024 ** 3, 2)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# ChemEq25 独立 test 复算（用既有权重，只读）", "",
          f"- 日期：{out['generated_at']}；权重 `{out['weights']}`；`{out['scope']}`", ""]
    if out["blocks"]:
        md += ["## 阻塞/失败"] + [f"- {b}" for b in out["blocks"]] + [""]
    for name, c in out["cases"].items():
        rd = c.get("results_dict", {})
        md += [f"## {name}", "", f"- data: `{c['data_yaml']}` split=`{c['split']}`；elapsed_s={c['elapsed_s']}", "",
               "| metric | value |", "|---|---:|"]
        for k, v in rd.items():
            if any(x in k.lower() for x in ("map", "precision", "recall", "fitness")):
                md.append(f"| {k} | {v} |")
        md.append("")
    md += ["## 口径与边界",
           "- 只读复算，不改权重/数据划分/阈值；不是训练，不涉及 blind_v1；与原始 `reports/chemeq25_v3/SUMMARY.md` 对照，差异需以实际输出为准（CPU/Ultralytics版本/batch可能带来小数差）。",
           "- 即使复现，也只是 **25类化学器材检测子目标**；不等于90类总体检测、风险规则、VLM、事件链或误报控制达标。"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT), OUT_MD.relative_to(ROOT), "blocks", out["blocks"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Parallel ThreadPool latency small-test for V2 teacher models on 10 A3 images (local CPU)."""
import csv, json, statistics, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import torch
root = Path(__file__).resolve().parents[1]; f = root / "reports/fusion"
rows = [r for r in csv.DictReader((f / "a3_labeling_filled.csv").open(encoding="utf-8-sig")) if (r.get("container_count_gt") or "").isdigit()][:10]
from ultralytics import YOLO, YOLOWorld
models = {"coco_n": YOLO(str(root / "models/yolo11n.pt")), "coco_s": YOLO(r"D:\XHHinfo\tmp\coco_yolo11s.pt"), "coco_m": YOLO(r"D:\XHHinfo\tmp\coco_yolo11m.pt"), "coco_l": YOLO(r"D:\XHHinfo\tmp\coco_yolo11l.pt")}
yw = YOLOWorld(r"D:\XHHinfo\tmp\yolov8l-worldv2.pt"); yw.set_classes(["laboratory glassware", "chemical container", "reagent container", "storage bottle", "bottle", "jar", "beaker", "flask", "alcohol lamp", "hot plate"]); models["yw_l"] = yw
warm = str(root / rows[0]["image_path"]); torch.set_num_threads(4)
for m in models.values():
    m.predict(warm, conf=.25, imgsz=640, device="cpu", verbose=False)

def one(k, p):
    res = models[k].predict(p, conf=.25, imgsz=640, device="cpu", verbose=False)[0]
    return k, len(res.boxes) if res.boxes is not None else 0

def sm(v):
    return {"n": len(v), "median_ms": round(statistics.median(v), 1), "mean_ms": round(statistics.mean(v), 1), "p95_ms": round(sorted(v)[int(.95 * (len(v) - 1))], 1), "fps_if_sequential": round(1000 / statistics.mean(v), 3)}

seq, par, par_each = [], [], []
for r in rows:
    p = str(root / r["image_path"])
    t0 = time.perf_counter(); [m.predict(p, conf=.25, imgsz=640, device="cpu", verbose=False) for m in models.values()]; seq.append((time.perf_counter() - t0) * 1000)
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=5) as ex:
        outs = list(ex.map(lambda k: one(k, p), models.keys()))
    par.append((time.perf_counter() - t0) * 1000); par_each.append({k: n for k, n in outs})
out = {"scope": "10 representative A3 images; CPU; models preloaded one process; torch.set_num_threads(4); conf.25/imgsz640; excludes decode/guard/gateway/rules/IO; detection-only; not full pipeline/acceptance", "sequential_default_threads_prev": {"mean_ms": 902.8, "median_ms": 856.7, "p95_ms": 934.3, "fps": 1.108}, "same_threads_sequential": sm(seq), "parallel_5_models_threadpool": sm(par), "parallel_det_counts": par_each}
print(json.dumps(out, ensure_ascii=False, indent=1))
(f / "a3_v2_parallel_fps_benchmark.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
ps, pp = sm(seq), sm(par)
lines = ["# V2 ensemble 并行推理延迟小试（10图CPU，模型预加载）", "", "- 同进程 ThreadPool 5模型并行；torch.set_num_threads(4)；conf.25/imgsz640 CPU；10代表性A3图；纯predict不含解码/guard/rules/IO；检测only，非完整流式验收。", "", "| mode | median ms | mean ms | p95 ms | FPS |", "|---|---:|---:|---:|---:|", "| 顺序(默认线程,上轮) | 856.7 | 902.8 | 934.3 | 1.108 |", f"| 顺序(4线程) | {ps['median_ms']} | {ps['mean_ms']} | {ps['p95_ms']} | {ps['fps_if_sequential']} |", f"| 5模型并行(ThreadPool) | {pp['median_ms']} | {pp['mean_ms']} | {pp['p95_ms']} | {pp['fps_if_sequential']} |", "", "- 若并行mean仍需>500–600ms，加上全链后余量有限/不足→仍仅离线/异步proposal；需另测全流式（解码+5检测+guard/gateway/rules+输出）才能声称≥1FPS（本轮未测）。"]
(f / "a3_v2_parallel_fps_benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

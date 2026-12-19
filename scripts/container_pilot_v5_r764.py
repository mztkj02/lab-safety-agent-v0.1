"""Low-memory container fine-tune pilot v3 (diagnostic only).

Train: human_only_12 images, human-confirmed boxes (36) only.
Val: Kimi-reviewed 5 images, Kimi-AI-reviewed confirmed boxes (17) only.
Val is AI-reviewed, accepted V2 proposals -> NOT independent/human gold/acceptance.
Single process, CPU, batch=2, imgsz=512, workers=0, threads=4, yolo11n init.
"""
from __future__ import annotations
import json, os, shutil, sys, time, traceback
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")
ROOT = Path(__file__).resolve().parents[1]
TMP = Path(r"D:\XHHinfo\tmp\container_pilot_v5_r764")
F = ROOT / "reports" / "fusion"


def write_report(payload):
    (F / "container_pilot_v5_r764.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [f"# 容器微调 pilot v5（r764确认框诊断）", "",
          f"- **状态：{payload.get('status')}**；仅诊断，非独立/非人工GT/非验收；不采用/不改默认。",
          f"- train=human_only_12 图确认框（人工36+r764确认A3=37） {payload.get('data',{}).get('train_boxes')} 框/{payload.get('data',{}).get('train_images')}图；val=Kimi-reviewed 5 图的确认框（Kimi复核17+用户r764确认A6=18；非独立/非人工全标）。",
          f"- 配置：{json.dumps(payload.get('config',{}), ensure_ascii=False)}", ""]
    if payload.get("metrics"):
        m = payload["metrics"]
        md += ["## 结果（val=Kimi5 确认框18框（17 Kimi复核+A6用户确认）；非独立/非验收）", "",
               f"- mAP50={m.get('map50')}；mAP50-95={m.get('map')}；P={m.get('precision')}；R={m.get('recall')}",
               f"- 训练epochs完成={payload.get('epochs_completed')}；耗时s={payload.get('elapsed_s')}；best权重={payload.get('best_weights')}", ""]
    if payload.get("error"):
        md += ["## 错误/未训练原因", "```", str(payload["error"])[:1200], "```", ""]
    md += ["## 边界", "- 训练图=12张确认框37（人工36+r764用户确认AI框A3）；val=5张确认框18（Kimi复核17+r764用户确认AI框A6）；非随机/非独立/仍有提案循环；非人工全标gold。",
           "- 本轮唯一模型；结果仅表示该小样本配置的拟合/泛化信号；不能证明真实域mAP≥90%，不能当验收；负结果/不稳健则不采用、不改默认。",
           "- 与旧pilot2（val20框 human、COCO-s .8942）不可直接比较；baseline未在本轮同val重跑（yolo11n COCO类不匹配），故不报不兼容baseline。",
           "- 内存：启动前检查空闲RAM；batch2/imgsz512/workers0/threads4单进程；未并行其他训练。"]
    (F / "container_pilot_v5_r764.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main():
    payload = {"schema": "container-pilot-v5-r764-v1", "generated_at": "2026-12-20T04:25:00+08:00", "status": "starting", "adopted": False, "default_change": False, "acceptance": False}
    try:
        import psutil
        vm = psutil.virtual_memory()
        free_gb = vm.available / 1024**3
        payload["ram_free_gb_start"] = round(free_gb, 2)
        # safety: low-memory config only; if really low (<1.0GB) abort
        if free_gb < 1.0:
            payload["status"] = "aborted_low_memory"
            payload["error"] = f"free RAM {free_gb:.2f}GB < 1.0GB safety threshold; no training run"
            write_report(payload); print(payload["error"]); return
        gt = json.loads((F / "a3_object_gt_v4.json").read_text(encoding="utf-8"))
        from PIL import Image
        TMP.mkdir(parents=True, exist_ok=True)
        ds = TMP / "dataset"
        for split in ("train", "val"):
            for sub in ("images", "labels"):
                d = ds / sub / split
                if d.exists(): shutil.rmtree(d)
                d.mkdir(parents=True, exist_ok=True)
        counts = {"train": 0, "val": 0}; boxes = {"train": 0, "val": 0}; ids = {"train": [], "val": []}
        for im in gt["per_image"]:
            split = "train" if im.get("provenance_group") == "human_only_12" else "val"
            src = ROOT / im["image_path"]
            with Image.open(src) as pil:
                W, H = pil.size
            name = f"{im['contact_index'].lstrip('#')}_{Path(im['image']).name}"
            shutil.copy2(src, ds / "images" / split / name)
            lines = []
            for b in list(im.get("confirmed_boxes", [])) + list(im.get("human_confirmed_ai_boxes", [])):
                x1, y1, x2, y2 = map(float, b["xyxy"])
                x1, x2 = max(0, min(W, x1)), max(0, min(W, x2)); y1, y2 = max(0, min(H, y1)), max(0, min(H, y2))
                if x2 <= x1 or y2 <= y1: continue
                cx, cy, w, h = (x1 + x2) / 2 / W, (y1 + y2) / 2 / H, (x2 - x1) / W, (y2 - y1) / H
                lines.append(f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
            (ds / "labels" / split / (Path(name).stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
            counts[split] += 1; boxes[split] += len(lines); ids[split].append(im["contact_index"])
        yaml = ds / "data.yaml"
        yaml.write_text(f"path: {ds.as_posix()}\ntrain: images/train\nval: images/val\nnames:\n  0: container\n", encoding="utf-8")
        payload["data"] = {"train_images": counts["train"], "train_boxes": boxes["train"], "train_ids": ids["train"], "val_images": counts["val"], "val_boxes": boxes["val"], "val_ids": ids["val"], "train_source": "human_only_12 confirmed_boxes (human36) + human_confirmed_ai_boxes (A3=1) =37; r764", "val_source": "kimi_reviewed_5 confirmed_boxes (Kimi17) + human_confirmed_ai_boxes (A6=1) =18; not independent/human gold"}
        cfg = {"model": "models/yolo11n.pt", "optimizer": "AdamW", "lr0": 0.001, "epochs": 20, "patience": 5, "batch": 2, "imgsz": 512, "device": "cpu", "workers": 0, "threads": 4, "seed": 0, "deterministic": True, "amp": False, "close_mosaic": 5}
        payload["config"] = cfg
        import torch
        torch.set_num_threads(4)
        from ultralytics import YOLO
        model = YOLO(str(ROOT / cfg["model"]))
        t0 = time.time()
        res = model.train(data=str(yaml), epochs=cfg["epochs"], patience=cfg["patience"], imgsz=cfg["imgsz"], batch=cfg["batch"], device=cfg["device"], workers=cfg["workers"], project=str(TMP / "runs"), name="v5_n512_b2", exist_ok=True, seed=cfg["seed"], deterministic=cfg["deterministic"], optimizer=cfg["optimizer"], lr0=cfg["lr0"], lrf=0.01, close_mosaic=cfg["close_mosaic"], amp=False, plots=False, verbose=False)
        elapsed = time.time() - t0
        payload["elapsed_s"] = round(elapsed, 1)
        # best weights
        best = TMP / "runs" / "v5_n512_b2" / "weights" / "best.pt"
        payload["best_weights"] = str(best) if best.exists() else None
        payload["epochs_completed"] = int(getattr(res, "epoch", 0)) + 1 if res is not None and hasattr(res, "epoch") else None
        if best.exists():
            model2 = YOLO(str(best))
        else:
            model2 = model
        m = model2.val(data=str(yaml), imgsz=cfg["imgsz"], batch=cfg["batch"], device="cpu", workers=0, plots=False, verbose=False)
        b = m.box
        payload["metrics"] = {"map50": round(float(b.map50), 4), "map": round(float(b.map), 4), "precision": round(float(b.mp), 4), "recall": round(float(b.mr), 4), "val_boxes": int(boxes["val"]), "val_images": int(counts["val"])}
        payload["val_predictions_debug"] = {"ap50": [round(float(x), 4) for x in getattr(b, "ap50", [])], "p": [round(float(x), 4) for x in getattr(b, "p", [])], "r": [round(float(x), 4) for x in getattr(b, "r", [])]}
        payload["status"] = "completed_diagnostic_only"
        payload["verdict"] = "DIAGNOSTIC_ONLY_NOT_ACCEPTANCE"
        payload["limits"] = ["Train 12 imgs/37 boxes (human36 + r764-confirmed AI A3); val 5 imgs/18 boxes (Kimi17 + r764-confirmed AI A6); circular/non-random; not human gold; not independent; not acceptance.", "Single config; no baseline rerun on same val.", "Do not adopt weights/default; requires much larger human object GT + independent test."]
    except Exception as e:
        payload["status"] = "failed_or_aborted"
        payload["error"] = f"{type(e).__name__}: {e}\n" + traceback.format_exc()[-1500:]
    try:
        payload["ram_free_gb_end"] = round(psutil.virtual_memory().available / 1024**3, 2)
    except Exception:
        pass
    write_report(payload)
    print(json.dumps({k: payload.get(k) for k in ("status", "ram_free_gb_start", "ram_free_gb_end", "data", "metrics", "elapsed_s", "error")}, ensure_ascii=False)[:1400])


if __name__ == "__main__":
    main()

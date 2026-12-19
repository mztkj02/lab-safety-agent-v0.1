"""Container fine-tune pilot v4 (diagnostic): human12 + UPC21 AI-weak boxes -> val Kimi5.

Train: human_only_12 confirmed boxes (36) + real_ehs_upc_2025 Kimi container boxes
with certainty=yes & confidence in {high,med} (100 boxes / 20 images).
Val: kimi_reviewed_5 confirmed boxes (17) — same as v3; Kimi AI-reviewed, circular,
not independent/human gold. Compare v4 vs v3 (human12 only) under same config.
"""
from __future__ import annotations
import json, os, shutil, time, traceback
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4"); os.environ.setdefault("MKL_NUM_THREADS", "4")
ROOT = Path(__file__).resolve().parents[1]; TMP = Path(r"D:\XHHinfo\tmp\container_pilot_v4_r755"); F = ROOT / "reports" / "fusion"


def write_report(payload):
    (F / "container_pilot_v4_r755.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 容器微调 pilot v4（human12 + UPC21 AI弱框 → Kimi5 val；诊断；r755）", "",
          f"- **状态：{payload.get('status')}**；仅诊断，非独立/非人工GT/非验收；不采用/不改默认。",
          f"- train：human_only_12 人工确认框 + real_ehs_upc_2025 中 `certainty=yes & confidence high/med` 的 Kimi AI容器框；val=Kimi5 Kimi复核确认框（同v3）。",
          f"- 数据：{json.dumps(payload.get('data',{}), ensure_ascii=False)[:600]}",
          f"- 配置：{json.dumps(payload.get('config',{}), ensure_ascii=False)}", ""]
    if payload.get("metrics"):
        m = payload["metrics"]
        md += ["## 结果（val Kimi5 17框；诊断）", "", f"- **mAP50={m.get('map50')} / mAP50-95={m.get('map')} / P={m.get('precision')} / R={m.get('recall')}**",
               f"- elapsed_s={payload.get('elapsed_s')}；epochs={payload.get('epochs_completed')}；best={payload.get('best_weights')}", ""]
    if payload.get("error"):
        md += ["## 错误", "```", str(payload["error"])[:1200], "```", ""]
    md += ["## 对照/边界", "- 同配置v3（仅human12 36框）val：mAP50 .3473 / P.1121 / R.5882；v4增加20图100个Kimi AI弱框（高/中置信确定），看是否改善。",
           "- val仍是Kimi5 AI复核/V2接受循环（17框），非独立/非人工GT；不能当验收；训练所用UPC框AI弱标签含误差/域差；单配置诊断。",
           "- 负结果或不稳健不采用；不改默认/阈值/blind；需更多人工真实EHS对象框+独立test。"]
    (F / "container_pilot_v4_r755.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main():
    payload = {"schema": "container-pilot-v4-r755-v1", "generated_at": "2026-12-20T01:45:00+08:00", "status": "starting", "adopted": False, "default_change": False, "acceptance": False}
    try:
        import psutil, torch
        from PIL import Image
        from ultralytics import YOLO
        payload["ram_free_gb_start"] = round(psutil.virtual_memory().available / 1024**3, 2)
        if payload["ram_free_gb_start"] < 1.3:
            payload["status"] = "aborted_low_memory"; payload["error"] = f"free RAM {payload['ram_free_gb_start']}GB <1.3GB"; write_report(payload); print(payload["error"]); return
        TMP.mkdir(parents=True, exist_ok=True); ds = TMP / "dataset"
        for split in ("train", "val"):
            for sub in ("images", "labels"):
                d = ds / sub / split
                if d.exists(): shutil.rmtree(d)
                d.mkdir(parents=True, exist_ok=True)
        counts = {"train": 0, "val": 0}; boxes = {"train": 0, "val": 0}; ids = {"train": [], "val": []}

        def add(split, name, src, xyxy_list):
            with Image.open(src) as pil: W, H = pil.size
            shutil.copy2(src, ds / "images" / split / name)
            lines = []
            for x1, y1, x2, y2 in xyxy_list:
                x1, x2 = max(0, min(W, float(x1))), max(0, min(W, float(x2))); y1, y2 = max(0, min(H, float(y1))), max(0, min(H, float(y2)))
                if x2 <= x1 or y2 <= y1: continue
                lines.append(f"0 {(x1+x2)/2/W:.6f} {(y1+y2)/2/H:.6f} {(x2-x1)/W:.6f} {(y2-y1)/H:.6f}")
            (ds / "labels" / split / (Path(name).stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
            counts[split] += 1; boxes[split] += len(lines); ids[split].append(name)

        gt = json.loads((F / "a3_object_gt_v3_ai_boxes.json").read_text(encoding="utf-8"))
        for im in gt["per_image"]:
            split = "train" if im.get("provenance_group") == "human_only_12" else "val"
            src = ROOT / im["image_path"]; name = f"{im['contact_index'].lstrip('#')}_{Path(im['image']).name}"
            add(split, name, src, [b["xyxy"] for b in im.get("confirmed_boxes", [])])
        upc = json.loads((F / "kimi_upc2025_container_heat_bboxes_r754.json").read_text(encoding="utf-8"))
        upc_added = 0
        for x in upc["images"]:
            boxes_sel = [o for o in x["objects"] if o["kind"] == "container" and o["certainty"] == "yes" and o["confidence"] in ("high", "med")]
            if not boxes_sel: continue
            src = ROOT / "data" / "real_ehs_upc_2025" / x["source_filename"]
            if not src.exists(): src = ROOT / x.get("image", x["source_filename"])
            add("train", f"upc_{Path(x['source_filename']).stem}.png", src, [o["bbox_xyxy"] for o in boxes_sel]); upc_added += 1
        payload["data"] = {"train_images": counts["train"], "train_boxes": boxes["train"], "val_images": counts["val"], "val_boxes": boxes["val"], "human_train_images": 12, "human_train_boxes": 36, "upc_ai_weak_images": upc_added, "upc_ai_weak_boxes": boxes["train"] - 36, "val_source": "Kimi5 Kimi-AI-reviewed confirmed boxes (17; same as v3; circular/non-independent)"}
        cfg = {"model": "models/yolo11n.pt", "optimizer": "AdamW", "lr0": 0.001, "epochs": 20, "patience": 5, "batch": 2, "imgsz": 512, "device": "cpu", "workers": 0, "threads": 4, "seed": 0, "deterministic": True, "amp": False, "close_mosaic": 5}
        payload["config"] = cfg
        yaml = ds / "data.yaml"; yaml.write_text(f"path: {ds.as_posix()}\ntrain: images/train\nval: images/val\nnames:\n  0: container\n", encoding="utf-8")
        torch.set_num_threads(4)
        model = YOLO(str(ROOT / cfg["model"]))
        t0 = time.time()
        model.train(data=str(yaml), epochs=cfg["epochs"], patience=cfg["patience"], imgsz=cfg["imgsz"], batch=cfg["batch"], device=cfg["device"], workers=cfg["workers"], project=str(TMP / "runs"), name="v4_n512_b2", exist_ok=True, seed=cfg["seed"], deterministic=cfg["deterministic"], optimizer=cfg["optimizer"], lr0=cfg["lr0"], lrf=0.01, close_mosaic=cfg["close_mosaic"], amp=False, plots=False, verbose=False)
        payload["elapsed_s"] = round(time.time() - t0, 1)
        best = TMP / "runs" / "v4_n512_b2" / "weights" / "best.pt"; payload["best_weights"] = str(best) if best.exists() else None
        rp = TMP / "runs" / "v4_n512_b2" / "results.csv"
        if rp.exists(): payload["epochs_completed"] = max(0, len(rp.read_text(encoding="utf-8").splitlines()) - 1)
        m = (YOLO(str(best)) if best.exists() else model).val(data=str(yaml), imgsz=cfg["imgsz"], batch=cfg["batch"], device="cpu", workers=0, plots=False, verbose=False)
        b = m.box
        payload["metrics"] = {"map50": round(float(b.map50), 4), "map": round(float(b.map), 4), "precision": round(float(b.mp), 4), "recall": round(float(b.mr), 4), "val_boxes": int(boxes["val"]), "val_images": int(counts["val"])}
        payload["status"] = "completed_diagnostic_only"; payload["verdict"] = "DIAGNOSTIC_ONLY_NOT_ACCEPTANCE"
        payload["limits"] = ["Train adds UPC21 Kimi AI weak boxes (100 high/med yes containers) to human12 36 boxes; train boxes AI weak may contain errors/domain shift.", "Val Kimi5 17 boxes AI-reviewed V2 accepted; circular/non-random; not human gold/independent/acceptance.", "Single config; compare v3 (human12 only) mAP50 .3473/P.1121/R.5882 on same val; no adoption.", "Need human real-EHS object boxes + independent test for mAP>=90% acceptance."]
    except Exception as e:
        payload["status"] = "failed_or_aborted"; payload["error"] = f"{type(e).__name__}: {e}\n" + traceback.format_exc()[-1500:]
    try:
        import psutil; payload["ram_free_gb_end"] = round(psutil.virtual_memory().available / 1024**3, 2)
    except Exception: pass
    write_report(payload)
    print(json.dumps({k: payload.get(k) for k in ("status", "ram_free_gb_start", "ram_free_gb_end", "data", "metrics", "elapsed_s", "epochs_completed", "error")}, ensure_ascii=False)[:1600])


if __name__ == "__main__":
    main()

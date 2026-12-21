"""r788: map unified_v13_clean_weak2 (90 classes) to 2-class container/heat_source,
train YOLO11n on RTX 5070, evaluate on user-confirmed bbox pilot r785.
Training labels are OLD WEAK labels (auxiliary/training only, NOT GT). Holdout r785 not used for training.
"""
from __future__ import annotations
import json, os, shutil, time
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
SRC = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v13_clean_weak2")
WORK = Path(r"D:\XHHinfo\tmp\yolo2class_r788")
DATASET = WORK / "dataset"
OUT = ROOT / "reports" / "fusion"
CONTAINER = ["beaker", "centrifuge_tube", "colorimetric_tube", "conical_flask", "dropper_bottle", "filter_flask", "measuring_cup", "measuring_cylinder", "narrow_mouth_bottle", "nessler_reagent_bottle", "reagent_bottle", "round_bottom_flask", "round_bottom_flask_2_neck", "round_bottom_flask_3_neck", "screw_top_glass_bottle", "test_tube", "three_neck_flask", "two_neck_flask", "vessel", "volumetric_flask", "wash_bottle", "weighing_bottle", "wide_mouth_bottle"]
HEAT = ["alcohol_lamp", "bunsen_burner", "heating_mantle", "hot_plate", "water_bath"]


def get_names():
    names = []
    for ln in (SRC / "data.yaml").read_text(encoding="utf-8").splitlines():
        if ln.strip().startswith("- "): names.append(ln.strip()[2:])
    return names


def main():
    names = get_names(); idx = {n: i for i, n in enumerate(names)}
    cmap = {idx[n]: 0 for n in CONTAINER if n in idx}; hmap = {idx[n]: 1 for n in HEAT if n in idx}; mp = {**cmap, **hmap}
    stats = {"mapping_container": len(cmap), "mapping_heat": len(hmap), "classes_ignored": len(names) - len(mp)}
    if WORK.exists():
        for sub in ("images", "labels"):
            shutil.rmtree(DATASET / sub, ignore_errors=True)
    for split in ("train", "val"):
        (DATASET / "images" / split).mkdir(parents=True, exist_ok=True); (DATASET / "labels" / split).mkdir(parents=True, exist_ok=True)
        imgs = sorted((SRC / "images" / split).glob("*")); empty = 0; used = 0; boxes = Counter()
        for p in imgs:
            lab = SRC / "labels" / split / (p.stem + ".txt")
            out = []
            if lab.exists():
                for ln in lab.read_text(encoding="utf-8", errors="ignore").splitlines():
                    z = ln.split()
                    if len(z) < 5: continue
                    try: ci = int(float(z[0]))
                    except: continue
                    if ci in mp: out.append(f"{mp[ci]} " + " ".join(z[1:5])); boxes[mp[ci]] += 1
            if not out:
                empty += 1; continue
            dst = DATASET / "images" / split / p.name
            try: os.link(p, dst)
            except Exception: shutil.copyfile(p, dst)
            (DATASET / "labels" / split / (p.stem + ".txt")).write_text("\n".join(out) + "\n", encoding="utf-8"); used += 1
        stats[split] = {"src_images": len(imgs), "used_images": used, "empty_dropped": empty, "boxes": dict(boxes)}
    (DATASET / "data.yaml").write_text(f"path: {DATASET}\ntrain: images/train\nval: images/val\nnames:\n  0: container\n  1: heat_source\n", encoding="utf-8")
    # pilot r785 dataset for evaluation (user-confirmed bbox GT; not training)
    gt = json.loads((ROOT / "data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json").read_text(encoding="utf-8"))
    PD = WORK / "pilot_r785"; (PD / "images").mkdir(parents=True, exist_ok=True); (PD / "labels").mkdir(parents=True, exist_ok=True)
    for it in gt["items"]:
        src = ROOT / it["image"]; dst = PD / "images" / src.name
        try: os.link(src, dst)
        except Exception: shutil.copyfile(src, dst)
        ls = []
        for b in it["boxes"]:
            if b["label"] not in ("container", "heat_source"): continue
            w = it["width"]; h = it["height"]; x1, y1, x2, y2 = b["xyxy"]; cx = ((x1 + x2) / 2) / w; cy = ((y1 + y2) / 2) / h; bw = (x2 - x1) / w; bh = (y2 - y1) / h
            ls.append(f"{0 if b['label']=='container' else 1} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
        (PD / "labels" / (src.stem + ".txt")).write_text("\n".join(ls) + "\n", encoding="utf-8")
    (PD / "data.yaml").write_text(f"path: {PD}\ntrain: images\nval: images\nnames:\n  0: container\n  1: heat_source\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False), flush=True)
    (WORK / "dataset_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    # train
    from ultralytics import YOLO
    import torch
    torch.cuda.set_device(0)
    model = YOLO(str(ROOT / "models/yolo11n.pt"))
    t0 = time.time()
    res = model.train(data=str(DATASET / "data.yaml"), epochs=20, imgsz=640, batch=8, device=0, workers=0, project=str(WORK / "runs"), name="yolo11n_v13_2class_640", exist_ok=True, patience=8, seed=0, deterministic=True, amp=True, cache=False, plots=False, verbose=True)
    train_s = round(time.time() - t0, 1)
    best = WORK / "runs" / "yolo11n_v13_2class_640" / "weights" / "best.pt"
    out = {"schema": "train-2class-v13-r788-v1", "status": "completed_training_only_weak_labels_not_acceptance", "dataset": stats, "config": {"base": "models/yolo11n.pt", "epochs": 20, "imgsz": 640, "batch": 8, "device": 0, "workers": 0, "patience": 8}, "train_seconds": train_s, "best": str(best) if best.exists() else None, "train_labels_note": "OLD WEAK labels from unified_v13_clean_weak2 remapped; NOT human GT; holdout r785 not in training; train exact SHA overlap with r785 = 0 (checked separately)."}
    # copy best to stable tmp path
    if best.exists():
        shutil.copyfile(best, WORK / "best_yolo11n_v13_2class.pt")
    # evaluate on user-confirmed bbox pilot r785 (val)
    if best.exists():
        try:
            m2 = YOLO(str(best)); vr = m2.val(data=str(PD / "data.yaml"), imgsz=640, batch=8, device=0, workers=0, project=str(WORK / "runs"), name="eval_pilot_r785", exist_ok=True, verbose=False)
            out["pilot_r785_eval"] = {"map50": float(getattr(vr.box, "map50", None) or 0), "map": float(getattr(vr.box, "map", None) or 0), "ap50_per_class": {m2.names[i]: round(float(v), 4) for i, v in enumerate(getattr(vr.box, "ap50", []))}, "metrics_keys": [k for k in ("map50", "map", "mp", "mr") if hasattr(vr.box, k)]}
        except Exception as e:
            out["pilot_r785_eval_error"] = type(e).__name__ + ": " + str(e)[:300]
    else:
        out["pilot_r785_eval_error"] = "best.pt missing"
    (OUT / "train_2class_v13_r788.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# r788 2类检测器训练（v13旧弱标签→container/heat_source；YOLO11n RTX5070）", "", f"- 状态：{out['status']}；训练耗时{train_s}s；best：{out['best']}", f"- 数据：{json.dumps(stats, ensure_ascii=False)}", f"- pilot r785 eval：{json.dumps(out.get('pilot_r785_eval', out.get('pilot_r785_eval_error')), ensure_ascii=False)}", "- 边界：旧弱标签训练，非人工GT/非验收；holdout r785未进训练；最终需在用户确认bbox test上按预注册口径评。"]
    (OUT / "train_2class_v13_r788.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("DONE", json.dumps(out.get("pilot_r785_eval", out.get("pilot_r785_eval_error")), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

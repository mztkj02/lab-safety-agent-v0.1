"""r795: build 2-class (0 container, 1 heat_source) training sets.
A) base_ public curated sources from v13 (base_cald/base_ctg/base_hein/base_chemeq only; NO web_web/cand_).
B) new-domain clean annotations: DeepSeek batch01-08 + wave2 parts, only images with boxes; plus A3 human GT v5.
No holdout r785 images included. Training only; not GT/acceptance.
"""
from __future__ import annotations
import json, os, shutil
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
V13 = Path(r"D:\XHHinfo\datasets\lab-yolo\unified_v13_clean_weak2")
ANN = ROOT / "reports/fusion/clean_bbox_annotation_r789"
WORK = Path(r"D:\XHHinfo\tmp\yolo_train_r795")
CONTAINER = ["beaker", "centrifuge_tube", "colorimetric_tube", "conical_flask", "dropper_bottle", "filter_flask", "measuring_cup", "measuring_cylinder", "narrow_mouth_bottle", "nessler_reagent_bottle", "reagent_bottle", "round_bottom_flask", "round_bottom_flask_2_neck", "round_bottom_flask_3_neck", "screw_top_glass_bottle", "test_tube", "three_neck_flask", "two_neck_flask", "vessel", "volumetric_flask", "wash_bottle", "weighing_bottle", "wide_mouth_bottle"]
HEAT = ["alcohol_lamp", "bunsen_burner", "heating_mantle", "hot_plate", "water_bath"]


def link(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists(): dst.unlink()
    try: os.link(src, dst)
    except Exception: shutil.copyfile(src, dst)


def yolo_line(xyxy, w, h, cls):
    x1, y1, x2, y2 = [float(v) for v in xyxy]
    x1 = max(0, min(w, x1)); x2 = max(0, min(w, x2)); y1 = max(0, min(h, y1)); y2 = max(0, min(h, y2))
    if x2 <= x1 or y2 <= y1: return None
    return f"{cls} {((x1+x2)/2)/w:.6f} {((y1+y2)/2)/h:.6f} {(x2-x1)/w:.6f} {(y2-y1)/h:.6f}"


def main():
    if WORK.exists(): shutil.rmtree(WORK)
    names = [ln.strip()[2:] for ln in (V13 / "data.yaml").read_text(encoding="utf-8").splitlines() if ln.strip().startswith("- ")]
    idx = {n: i for i, n in enumerate(names)}
    mp = {idx[n]: 0 for n in CONTAINER if n in idx}; mp.update({idx[n]: 1 for n in HEAT if n in idx})
    # A. base curated
    bstat = {}
    for split in ("train", "val"):
        used = 0; bc = Counter()
        for p in (V13 / "images" / split).glob("base_*"):
            lab = V13 / "labels" / split / (p.stem + ".txt"); out = []
            if lab.exists():
                for ln in lab.read_text(encoding="utf-8", errors="ignore").splitlines():
                    z = ln.split()
                    if len(z) < 5: continue
                    try: ci = int(float(z[0]))
                    except ValueError: continue
                    if ci in mp: out.append(f"{mp[ci]} " + " ".join(z[1:5])); bc[mp[ci]] += 1
            if not out: continue
            link(p, WORK / "base/images" / split / p.name)
            (WORK / "base/labels" / split / (p.stem + ".txt")).parent.mkdir(parents=True, exist_ok=True)
            (WORK / "base/labels" / split / (p.stem + ".txt")).write_text("\n".join(out) + "\n", encoding="utf-8"); used += 1
        bstat[split] = {"images": used, "boxes": dict(bc)}
    (WORK / "base/data.yaml").write_text(f"path: {WORK/'base'}\ntrain: images/train\nval: images/val\nnames:\n  0: container\n  1: heat_source\n", encoding="utf-8")
    # B. new-domain clean annotations (only items with boxes)
    nstat = {"files": [], "images": 0, "boxes": Counter(), "empty_skipped": 0}
    img_map = {}
    for rp in list(ANN.glob("batch_*.json")) + list((ANN / "wave2").glob("batch_w2_*.json")) + list((ANN / "wave3").glob("batch_w3_*.json")) + list((ANN / "wave4").glob("batch_w4_*.json")) + list((ANN / "wave5").glob("batch_w5_*.json")):
        try: rd = json.loads(rp.read_text(encoding="utf-8"))
        except Exception: continue
        for ri in rd.get("items", []):
            if ri.get("sample_id") and ri.get("image"): img_map[ri["sample_id"]] = ri["image"]
    files = sorted((ANN / "parts").glob("batch_*_boxes.json")) + sorted((ANN / "wave2").glob("batch_w2_*_boxes.json")) + sorted((ANN / "wave3").glob("batch_w3_*_boxes.json")) + sorted((ANN / "wave4").glob("batch_w4_*_boxes.json")) + sorted((ANN / "wave5").glob("batch_w5_*_boxes.json"))
    for fp in files:
        try: d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception: continue
        nstat["files"].append(fp.name)
        for it in d.get("items", []):
            boxes = it.get("boxes") or []
            if not boxes: nstat["empty_skipped"] += 1; continue
            sid = it["sample_id"]; img = None
            for cand in [it.get("image"), img_map.get(sid)]:
                if cand and (ROOT / cand).exists(): img = ROOT / cand; break
            if img is None: continue
            from PIL import Image
            w, h = Image.open(img).size
            lines = []; c = Counter()
            for b in boxes:
                if b.get("label") not in ("container", "heat_source"): continue
                ln = yolo_line(b["xyxy"], w, h, 0 if b["label"] == "container" else 1)
                if ln: lines.append(ln); c[b["label"]] += 1
            if not lines: continue
            dst = WORK / "clean/images/train" / img.name
            if dst.exists(): dst = WORK / "clean/images/train" / f"{sid}_{img.name}"
            link(img, dst)
            lp = WORK / "clean/labels/train" / (dst.stem + ".txt"); lp.parent.mkdir(parents=True, exist_ok=True); lp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            nstat["images"] += 1; nstat["boxes"].update(c)
    # C. A3 human GT v5 (17 images, 70 boxes)
    a3 = json.loads((ROOT / "reports/fusion/a3_object_gt_v5.json").read_text(encoding="utf-8"))
    a3stat = {"images": 0, "boxes": 0}
    for it in a3["per_image"]:
        img = ROOT / it["image_path"]
        if not img.exists(): continue
        boxes = list(it.get("confirmed_boxes") or []) + list(it.get("human_confirmed_ai_boxes") or [])
        from PIL import Image
        w, h = Image.open(img).size; lines = []
        for b in boxes:
            xy = b.get("xyxy") or b.get("bbox")
            if not xy or len(xy) != 4: continue
            ln = yolo_line(xy, w, h, 0)
            if ln: lines.append(ln)
        if not lines: continue
        dst = WORK / "clean/images/train" / f"a3_{it['contact_index'].replace('#','')}_{img.name}"; link(img, dst)
        lp = WORK / "clean/labels/train" / (dst.stem + ".txt"); lp.parent.mkdir(parents=True, exist_ok=True); lp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        a3stat["images"] += 1; a3stat["boxes"] += len(lines)
    nstat["boxes"] = dict(nstat["boxes"])
    (WORK / "stats.json").write_text(json.dumps({"base": bstat, "clean_annotations": nstat, "a3_human": a3stat}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"base": bstat, "clean": nstat, "a3": a3stat}, ensure_ascii=False))


if __name__ == "__main__":
    main()

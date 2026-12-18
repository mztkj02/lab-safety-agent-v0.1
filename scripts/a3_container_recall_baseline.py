"""A3 容器级本地检出基线（task-46，只读）。

用仓内现有本地权重（models/lab_items_yolo.pt、models/yolo11n.pt COCO）与
RapidOCR 在非盲真实 EHS dev 图（data/real_ehs_curated）+ 少量 synth 图上跑
一次只读推理，统计每图容器/热源/其他对象数、置信度、耗时、内存。
保护：不读任何 blind 目录；不调网络/云 API；不改 src/ 与权重；
每步前检查可用内存，低于阈值即停并如实记录；加载/推理超预算记录阻塞。
输出仅 reports/fusion/a3_container_recall_baseline.json。
"""
from __future__ import annotations

import gc
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "fusion" / "a3_container_recall_baseline.json"

MIN_AVAIL_GB = float(os.environ.get("A3_MIN_AVAIL_GB", "1.6"))  # 默认1.6；可用env谨慎覆盖，低于阈值跳过并记录
LOAD_BUDGET_S = 120.0     # 模型加载时间预算（lead 要求 >2min 即停）
INFER_BUDGET_S = 30.0     # 单图推理时间预算

REAL = [
    "ehs_001_nefu_20240914_p03_000.jpeg",
    "ehs_005_nefu_20240914_p03_007.jpeg",
    "ehs_017_nefu_20250708_p03_001.jpeg",
    "ehs_027_nefu_20250929_p03_002.jpeg",
    "ehs_033_shu_2023_06_p02_002.jpeg",
    "ehs_037_upc_mechatronic_2025_p02_008.jpeg",
]
SYNTH = [
    "synth_flammable_near_heat_02.jpg",
    "synth_flammable_near_heat_04.jpg",
    "synth_reagent_management_02.jpg",
    "synth_reagent_management_05.jpg",
]

CONTAINER = {
    "beaker", "conical_flask", "round_bottom_flask", "round_bottom_flask_2_neck",
    "round_bottom_flask_3_neck", "volumetric_flask", "filter_flask", "three_neck_flask",
    "two_neck_flask", "test_tube", "centrifuge_tube", "colorimetric_tube", "reagent_bottle",
    "narrow_mouth_bottle", "wide_mouth_bottle", "dropper_bottle", "wash_bottle",
    "screw_top_glass_bottle", "nessler_reagent_bottle", "weighing_bottle",
    "measuring_cylinder", "measuring_cup", "crystallizing_dish", "evaporating_dish",
    "culture_dish", "desiccator", "vessel", "separatory_funnel",
    "pear_shaped_separatory_funnel", "crucible", "sharps_container", "burette",
    "dropper", "pipette", "volumetric_pipette",
}
HEAT = {
    "alcohol_lamp", "bunsen_burner", "hot_plate", "heating_mantle", "water_bath",
    "oven", "vacuum_oven", "muffle_furnace", "autoclave", "uv_lamp", "magnetic_stirrer",
}
COCO_PROXY = {"bottle", "cup", "wine glass"}

LABEL_KW = re.compile(
    "酒精|乙醇|丙酮|硫酸|盐酸|硝酸|磷酸|氢氧|高锰|重铬|甲苯|乙醚|石油醚|乙酸|甲醇"
    "|钠|钾|危险|易燃|腐蚀|有毒|氧化剂|还原剂"
)


def avail_gb() -> float:
    return psutil.virtual_memory().available / 1e9


def rss_mb() -> float:
    return psutil.Process().memory_info().rss / 1e6


def assert_not_blind(path: Path) -> None:
    for part in path.parts:
        if "blind" in part.lower():
            raise RuntimeError(f"refusing to read blind path: {path}")


def pick_images() -> list[dict]:
    items = []
    for name, src in [(n, "real_ehs_curated") for n in REAL] + [
        (n, "synth") for n in SYNTH
    ]:
        p = ROOT / "data" / src / name
        assert_not_blind(p)
        if p.is_file():
            items.append({"name": name, "source": src, "path": str(p), "exists": True})
        else:
            items.append({"name": name, "source": src, "path": str(p), "exists": False})
    return items


def run_ocr_lane(images: list[dict], report: dict) -> None:
    t0 = time.perf_counter()
    try:
        from rapidocr_onnxruntime import RapidOCR
    except Exception as exc:  # 依赖缺失如实记录
        report["blocks"].append({"lane": "ocr", "stage": "import", "error": repr(exc)})
        return
    if avail_gb() < MIN_AVAIL_GB:
        report["blocks"].append({"lane": "ocr", "stage": "preload", "avail_gb": round(avail_gb(), 2), "reason": "low memory"})
        return
    try:
        eng = RapidOCR()
    except Exception as exc:
        report["blocks"].append({"lane": "ocr", "stage": "load", "error": repr(exc)})
        return
    report["lanes"]["ocr"] = {"load_s": round(time.perf_counter() - t0, 2), "load_rss_mb": round(rss_mb(), 1), "images": []}
    for it in images:
        if not it["exists"]:
            continue
        if avail_gb() < MIN_AVAIL_GB:
            report["blocks"].append({"lane": "ocr", "stage": "image", "image": it["name"], "reason": "low memory, lane stopped"})
            break
        t1 = time.perf_counter()
        try:
            res, _ = eng(it["path"])
        except Exception as exc:
            report["lanes"]["ocr"]["images"].append({"name": it["name"], "error": repr(exc)})
            continue
        boxes = res or []
        confs = [float(b[2]) for b in boxes if len(b) > 2]
        texts = [str(b[1]) for b in boxes if len(b) > 1]
        joined = "".join(texts)
        report["lanes"]["ocr"]["images"].append({
            "name": it["name"], "source": it["source"], "n_boxes": len(boxes),
            "mean_conf": round(sum(confs) / len(confs), 3) if confs else None,
            "max_conf": round(max(confs), 3) if confs else None,
            "label_hits": sorted(set(LABEL_KW.findall(joined))),
            "text_preview": joined[:80],
            "time_s": round(time.perf_counter() - t1, 2),
            "rss_mb_after": round(rss_mb(), 1),
        })
    del eng
    gc.collect()


def yolo_group(cls_name: str) -> str:
    if cls_name in CONTAINER:
        return "container"
    if cls_name in HEAT:
        return "heat"
    return "other"


def run_yolo_lane(images: list[dict], report: dict, key: str, weights: Path,
                  keep: set[str] | None, note: str) -> None:
    t0 = time.perf_counter()
    if avail_gb() < MIN_AVAIL_GB:
        report["blocks"].append({"lane": key, "stage": "preload", "avail_gb": round(avail_gb(), 2), "reason": "low memory"})
        return
    try:
        from ultralytics import YOLO
    except Exception as exc:
        report["blocks"].append({"lane": key, "stage": "import", "error": repr(exc)})
        return
    try:
        model = YOLO(str(weights))
    except Exception as exc:
        report["blocks"].append({"lane": key, "stage": "load", "error": repr(exc)})
        return
    load_s = time.perf_counter() - t0
    if load_s > LOAD_BUDGET_S:
        report["blocks"].append({"lane": key, "stage": "load", "load_s": round(load_s, 1), "reason": "exceeded 120s budget"})
        del model
        gc.collect()
        return
    lane = {"weights": weights.name, "note": note, "load_s": round(load_s, 2),
            "load_rss_mb": round(rss_mb(), 1), "images": []}
    for it in images:
        if not it["exists"]:
            continue
        if avail_gb() < MIN_AVAIL_GB:
            report["blocks"].append({"lane": key, "stage": "image", "image": it["name"], "reason": "low memory, lane stopped"})
            break
        t1 = time.perf_counter()
        try:
            results = model.predict(it["path"], imgsz=640, conf=0.25, device="cpu",
                                    verbose=False, save=False)
        except Exception as exc:
            lane["images"].append({"name": it["name"], "error": repr(exc)})
            continue
        dt = time.perf_counter() - t1
        if dt > INFER_BUDGET_S:
            report["blocks"].append({"lane": key, "stage": "image", "image": it["name"], "time_s": round(dt, 1), "reason": "over per-image budget"})
        dets = []
        names = results[0].names
        boxes = results[0].boxes
        if boxes is not None:
            for b in boxes:
                cls_name = names[int(b.cls)]
                if keep is not None and cls_name not in keep:
                    continue
                dets.append({"cls": cls_name, "conf": round(float(b.conf), 3),
                             "group": yolo_group(cls_name) if keep is None else "proxy_container"})
        groups: dict[str, int] = {}
        for d in dets:
            groups[d["group"]] = groups.get(d["group"], 0) + 1
        lane["images"].append({
            "name": it["name"], "source": it["source"], "n": len(dets),
            "groups": groups, "dets": dets, "time_s": round(dt, 2),
            "avail_gb_before_next": round(avail_gb(), 2), "rss_mb_after": round(rss_mb(), 1),
        })
    report["lanes"][key] = lane
    del model
    gc.collect()


def main() -> int:
    images = pick_images()
    report = {
        "task": "task-46 A3 container-level local detection baseline",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "branch": None,
        "protection": {
            "blind_v1_touched": False, "cloud_api_called": False,
            "src_or_weights_modified": False, "read_only_inference": True,
        },
        "inventory": {
            "weights": {p.name: round(p.stat().st_size / 1e6, 2) for p in (ROOT / "models").glob("*.pt")},
            "avail_gb_start": round(avail_gb(), 2), "total_gb": round(psutil.virtual_memory().total / 1e9, 2),
            "cuda": False,
        },
        "images_selected": images,
        "lanes": {},
        "blocks": [],
        "notes": [],
    }
    try:
        import torch
        report["inventory"]["torch"] = torch.__version__
        report["inventory"]["cuda"] = bool(torch.cuda.is_available())
    except Exception as exc:
        report["blocks"].append({"lane": "env", "stage": "torch", "error": repr(exc)})
    try:
        import ultralytics
        report["inventory"]["ultralytics"] = ultralytics.__version__
    except Exception as exc:
        report["blocks"].append({"lane": "env", "stage": "ultralytics", "error": repr(exc)})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    report["notes"].append(f"mem avail before OCR lane: {round(avail_gb(), 2)}GB rss {round(rss_mb(), 1)}MB")
    run_ocr_lane(images, report)
    report["notes"].append(f"mem avail after OCR lane: {round(avail_gb(), 2)}GB rss {round(rss_mb(), 1)}MB")
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf-8")  # 中途落盘，防中断丢数据

    run_yolo_lane(images, report, "lab_items_yolo", ROOT / "models" / "lab_items_yolo.pt", None,
                  "仓内自训 90+ 类实验室物品模型")
    report["notes"].append(f"mem avail after lab_items lane: {round(avail_gb(), 2)}GB rss {round(rss_mb(), 1)}MB")
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf-8")

    run_yolo_lane(images, report, "yolo11n_coco_proxy", ROOT / "models" / "yolo11n.pt", COCO_PROXY,
                  "COCO 预训练，仅统计 bottle/cup/wine glass 作容器代理")
    report["notes"].append(f"mem avail end: {round(avail_gb(), 2)}GB rss {round(rss_mb(), 1)}MB")
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps({"out": str(OUT), "blocks": len(report["blocks"]),
                      "lanes": list(report["lanes"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

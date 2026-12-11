#!/usr/bin/env python3
"""Evaluate local YOLOv8s-Worldv2 as a 90-class supplement to YOLO26m.

Protocol:
  * all weights, including the CLIP text encoder, must already exist locally;
  * val compares English, Chinese and bilingual prompts plus NMM/WBF/confidence rerank;
  * test is touched once only after a val candidate passes the pre-declared stability gate;
  * every reported table uses the same 90-class namespace from data.yaml.

Example:
  python scripts/evaluate_worldv2.py --device 0
"""

from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import platform
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch
import ultralytics
from ultralytics.nn.autobackend import AutoBackend
from ultralytics.utils import SETTINGS, ops

from evaluate_yolo_ensemble import (
    DEFAULT_DATA,
    DEFAULT_M,
    PROJECT,
    bbox_iou_one,
    build_validator,
    compact,
    evaluate_records,
    names_list,
    numpy_nms,
    pred_to_numpy,
    rank_candidate,
    resolve_dataset,
    sha256_file,
    stable_gain,
    wbf,
    write_json,
)

DEFAULT_WORLD = Path(r"D:\XHHinfo\relate-sandbox\weights\yolov8s-worldv2.pt")
DEFAULT_OUT = PROJECT / "reports" / "worldv2"
CLIP_NAME = "ViT-B/32"
CLIP_SHA256 = "40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af"
CACHE_VERSION = 2
NMM_MATCH_IOU = 0.55
WBF_M_WEIGHT = 0.65
WBF_MATCH_IOU = 0.55
RERANK_IOU = 0.55

ZH_NAMES = {
    "alcohol_lamp": "酒精灯",
    "analytical_balance": "分析天平",
    "autoclave": "高压灭菌锅",
    "beaker": "烧杯",
    "biosafety_cabinet": "生物安全柜",
    "buchner_funnel": "布氏漏斗",
    "bunsen_burner": "本生灯",
    "burette": "滴定管",
    "burette_stand": "滴定管架",
    "calorimeter": "量热计",
    "centrifuge": "离心机",
    "centrifuge_tube": "离心管",
    "chromatography_column": "色谱柱",
    "clean_bench": "超净工作台",
    "colorimetric_tube": "比色管",
    "conical_flask": "锥形瓶",
    "crucible": "坩埚",
    "crucible_tongs": "坩埚钳",
    "crystallizing_dish": "结晶皿",
    "culture_dish": "培养皿",
    "desiccator": "干燥器",
    "dropper": "滴管",
    "dropper_bottle": "滴瓶",
    "evaporating_dish": "蒸发皿",
    "eyewash": "洗眼器",
    "face_shield": "防护面罩",
    "filter_flask": "抽滤瓶",
    "fire_blanket": "灭火毯",
    "fire_extinguisher": "灭火器",
    "first_aid_kit": "急救箱",
    "fume_hood": "通风柜",
    "funnel": "漏斗",
    "glass_rod": "玻璃棒",
    "gloves": "手套",
    "goggles": "护目镜",
    "heating_mantle": "加热套",
    "hot_plate": "电热板",
    "inoculating_loop": "接种环",
    "lab_coat": "实验服",
    "lab_jack": "实验室升降台",
    "magnetic_stirrer": "磁力搅拌器",
    "measuring_cup": "量杯",
    "measuring_cylinder": "量筒",
    "mechanical_balance": "机械天平",
    "microscope": "显微镜",
    "mortar_pestle": "研钵和研杵",
    "muffle_furnace": "马弗炉",
    "narrow_mouth_bottle": "细口瓶",
    "nessler_reagent_bottle": "奈斯勒试剂瓶",
    "oven": "烘箱",
    "pear_shaped_separatory_funnel": "梨形分液漏斗",
    "ph_meter": "pH计",
    "pipette": "移液管",
    "powder_funnel": "粉末漏斗",
    "precision_balance": "精密天平",
    "reagent_bottle": "试剂瓶",
    "respirator": "呼吸防护器",
    "retort_stand": "铁架台",
    "rotary_evaporator": "旋转蒸发仪",
    "round_bottom_flask": "圆底烧瓶",
    "round_bottom_flask_2_neck": "两口圆底烧瓶",
    "round_bottom_flask_3_neck": "三口圆底烧瓶",
    "rubber_suction_bulb": "橡胶洗耳球",
    "safety_shower": "紧急喷淋装置",
    "sand_core_funnel": "砂芯漏斗",
    "screw_top_glass_bottle": "螺旋盖玻璃瓶",
    "separatory_funnel": "分液漏斗",
    "shaker": "摇床",
    "sharps_container": "锐器盒",
    "spatula": "药匙",
    "spectrophotometer": "分光光度计",
    "test_tube": "试管",
    "test_tube_brush": "试管刷",
    "test_tube_holder": "试管夹",
    "thermometer": "温度计",
    "three_neck_flask": "三口烧瓶",
    "timer": "计时器",
    "two_neck_flask": "两口烧瓶",
    "ultrasonic_cleaner": "超声波清洗器",
    "uv_lamp": "紫外灯",
    "vacuum_oven": "真空烘箱",
    "vacuum_pump": "真空泵",
    "vessel": "容器",
    "volumetric_flask": "容量瓶",
    "volumetric_pipette": "容量移液管",
    "vortex_mixer": "涡旋混合器",
    "wash_bottle": "洗瓶",
    "water_bath": "水浴锅",
    "weighing_bottle": "称量瓶",
    "wide_mouth_bottle": "广口瓶",
}


def fmt(value: float | None, digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def prompt_set(names: list[str]) -> dict[str, list[str]]:
    missing = sorted(set(names) - set(ZH_NAMES))
    extra = sorted(set(ZH_NAMES) - set(names))
    if missing or extra:
        raise ValueError(f"Prompt mapping mismatch: missing={missing}, extra={extra}")
    en = [f"a photograph of {name.replace('_', ' ')} in a chemistry laboratory" for name in names]
    zh = [f"化学实验室中的{ZH_NAMES[name]}" for name in names]
    return {"en": en, "zh": zh}


def prompt_digest(prompts: dict[str, list[str]]) -> str:
    payload = json.dumps(prompts, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def ensure_local_clip(world_weight: Path) -> Path:
    clip_path = world_weight.parent / "clip" / f"{CLIP_NAME.replace('/', '-')}.pt"
    if not clip_path.is_file():
        raise FileNotFoundError(f"Local CLIP weights are required; refusing to download: {clip_path}")
    actual = sha256_file(clip_path)
    if actual != CLIP_SHA256:
        raise RuntimeError(f"Local CLIP checksum mismatch: {clip_path} ({actual})")
    SETTINGS["weights_dir"] = str(world_weight.parent)
    return clip_path


def compute_text_features(
    names: list[str],
    modes: list[str],
    device: torch.device,
    world_weight: Path,
    out_dir: Path,
) -> tuple[dict[str, torch.Tensor], str, Path]:
    prompts = prompt_set(names)
    digest = prompt_digest(prompts)
    cache_path = out_dir / f"text_features_{digest[:16]}.pt"
    needed = set(modes)
    if "bilingual" in needed:
        needed.update({"en", "zh"})
    if cache_path.exists():
        cached = torch.load(cache_path, map_location="cpu", weights_only=True)
        if set(cached) >= needed and all(cached[m].shape == (1, len(names), 512) for m in needed):
            print(f"[cache] text features: {cache_path.name}", flush=True)
            return {mode: cached[mode] for mode in modes}, digest, cache_path

    clip_path = ensure_local_clip(world_weight)
    from ultralytics.nn.text_model import CLIP

    print(f"[prompts] encoding with local CLIP: {clip_path}", flush=True)
    clip_model = CLIP(CLIP_NAME, device=device)
    encoded: dict[str, torch.Tensor] = {}
    with torch.inference_mode():
        for mode in ("en", "zh"):
            if mode not in needed:
                continue
            tokens = clip_model.tokenize(prompts[mode])
            feats = clip_model.encode_text(tokens).detach().float().cpu()
            encoded[mode] = feats.reshape(1, len(names), -1)
        if "bilingual" in needed:
            feats = encoded["en"] + encoded["zh"]
            feats = feats / feats.norm(p=2, dim=-1, keepdim=True)
            encoded["bilingual"] = feats
    del clip_model
    gc.collect()
    if device.type == "cuda":
        torch.cuda.empty_cache()
    torch.save(encoded, cache_path)
    return {mode: encoded[mode] for mode in modes}, digest, cache_path


def inference_signature(
    args: argparse.Namespace,
    data: dict[str, Any],
    model_hash: str,
    model_kind: str,
    prompt_mode: str | None = None,
    text_digest: str | None = None,
) -> str:
    payload = {
        "cache_version": CACHE_VERSION,
        "data_yaml": data["yaml_file"],
        "data_yaml_sha256": sha256_file(Path(data["yaml_file"])),
        "model_kind": model_kind,
        "model_sha256": model_hash,
        "prompt_mode": prompt_mode,
        "text_digest": text_digest,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "workers": args.workers,
        "conf": args.conf,
        "iou": args.iou,
        "max_det": args.max_det,
        "device": str(args.device),
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def load_cache(path: Path, signature: str) -> list[dict[str, Any]] | None:
    if not path.exists():
        return None
    import pickle

    with path.open("rb") as handle:
        payload = pickle.load(handle)
    if payload.get("metadata", {}).get("inference_signature") != signature:
        return None
    print(f"[cache] {path.name}: {len(payload['records'])} images", flush=True)
    return payload["records"]


def save_cache(path: Path, signature: str, split: str, records: list[dict[str, Any]]) -> None:
    import pickle

    payload = {
        "metadata": {"inference_signature": signature, "split": split, "images": len(records)},
        "records": records,
    }
    tmp_path = path.with_suffix(".tmp")
    with tmp_path.open("wb") as handle:
        pickle.dump(payload, handle, protocol=pickle.HIGHEST_PROTOCOL)
    tmp_path.replace(path)


def run_predictions(
    split: str,
    data: dict[str, Any],
    args: argparse.Namespace,
    out_dir: Path,
    backend: AutoBackend,
    names: list[str],
    pred_key: str,
    cache_path: Path,
    signature: str,
) -> list[dict[str, Any]]:
    cached = load_cache(cache_path, signature)
    if cached is not None:
        return cached
    print(f"[predict] {split} {pred_key}: {len(names)} classes", flush=True)
    validator = build_validator(
        data, split, out_dir / "_work" / f"{split}_{pred_key}", args,
        dict(enumerate(names)), args.batch,
    )
    records: list[dict[str, Any]] = []
    started = time.perf_counter()
    with torch.inference_mode():
        for batch_idx, batch in enumerate(validator.dataloader):
            batch = validator.preprocess(batch)
            validator.end2end = getattr(backend, "end2end", False)
            outputs = validator.postprocess(backend(batch["img"]))
            for si, pred in enumerate(outputs):
                info = validator._prepare_batch(si, batch)
                target_boxes = info["bboxes"].clone()
                if len(target_boxes):
                    target_boxes = ops.scale_boxes(info["imgsz"], target_boxes, info["ori_shape"], info["ratio_pad"])
                image_path = Path(info["im_file"])
                relpath = image_path.resolve().relative_to(data["path"].resolve()).as_posix()
                fold = int(hashlib.sha256(relpath.encode("utf-8")).hexdigest()[:8], 16) % 2
                records.append({
                    "path": str(image_path),
                    "relpath": relpath,
                    "shape": tuple(int(x) for x in info["ori_shape"]),
                    "fold": fold,
                    "target": {
                        "bboxes": target_boxes.detach().float().cpu().numpy(),
                        "cls": info["cls"].detach().long().cpu().numpy(),
                    },
                    pred_key: pred_to_numpy(validator.scale_preds(pred, info)),
                })
            if batch_idx % 20 == 0 or batch_idx + 1 == len(validator.dataloader):
                elapsed = time.perf_counter() - started
                print(f"[predict] {split} {pred_key}: {len(records)} images, {elapsed:.1f}s", flush=True)
    save_cache(cache_path, signature, split, records)
    del validator
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return records


def predict_medium(
    split: str,
    data: dict[str, Any],
    args: argparse.Namespace,
    out_dir: Path,
    names: list[str],
    model_hash: str,
) -> list[dict[str, Any]]:
    signature = inference_signature(args, data, model_hash, "yolo26m")
    cache_path = out_dir / f"{split}_medium.pkl"
    cached = load_cache(cache_path, signature)
    if cached is not None:
        return cached
    backend = AutoBackend(str(args.m), device=args.device, fp16=False, verbose=False)
    try:
        return run_predictions(split, data, args, out_dir, backend, names, "m", cache_path, signature)
    finally:
        del backend
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def world_backend(
    args: argparse.Namespace,
    features: torch.Tensor,
    names: list[str],
) -> AutoBackend:
    backend = AutoBackend(str(args.world), device=args.device, fp16=False, verbose=False)
    if not hasattr(backend.model, "txt_feats") or not hasattr(backend.model, "model"):
        raise RuntimeError("Loaded Worldv2 checkpoint does not expose WorldModel.txt_feats")
    backend.model.txt_feats = features.to(backend.device)
    backend.model.model[-1].nc = len(names)
    backend.model.names = dict(enumerate(names))
    backend.model.clip_model = None
    backend.names = dict(enumerate(names))
    return backend


def predict_world(
    split: str,
    data: dict[str, Any],
    args: argparse.Namespace,
    out_dir: Path,
    names: list[str],
    model_hash: str,
    text_digest: str,
    features: dict[str, torch.Tensor],
    prompt_mode: str,
) -> list[dict[str, Any]]:
    signature = inference_signature(args, data, model_hash, "worldv2", prompt_mode, text_digest)
    cache_path = out_dir / f"{split}_world_{prompt_mode}.pkl"
    cached = load_cache(cache_path, signature)
    if cached is not None:
        return cached
    backend = world_backend(args, features[prompt_mode], names)
    try:
        return run_predictions(split, data, args, out_dir, backend, names, "w", cache_path, signature)
    finally:
        del backend
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def merge_records(medium: list[dict[str, Any]], world: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(medium) != len(world):
        raise ValueError(f"Prediction count mismatch: medium={len(medium)}, world={len(world)}")
    world_by_path = {record["relpath"]: record["w"] for record in world}
    if set(world_by_path) != {record["relpath"] for record in medium}:
        raise ValueError("Medium and Worldv2 prediction paths do not match")
    return [{**record, "w": world_by_path[record["relpath"]]} for record in medium]


def empty_pred() -> dict[str, np.ndarray]:
    return {
        "bboxes": np.empty((0, 4), dtype=np.float32),
        "conf": np.empty((0,), dtype=np.float32),
        "cls": np.empty((0,), dtype=np.int64),
    }


def nmm(
    medium: dict[str, np.ndarray],
    world: dict[str, np.ndarray],
    match_iou: float = NMM_MATCH_IOU,
    max_det: int = 300,
) -> dict[str, np.ndarray]:
    """Class-aware non-maximum merging: confidence-weighted boxes, max cluster score."""
    if not len(medium["conf"]) and not len(world["conf"]):
        return empty_pred()
    entries: list[tuple[float, int, int, np.ndarray, int]] = []
    for model_idx, pred in enumerate((medium, world)):
        for box, conf, cls in zip(pred["bboxes"], pred["conf"], pred["cls"]):
            entries.append((float(conf), model_idx, int(cls), box, len(entries)))
    entries.sort(key=lambda row: (-row[0], row[1], row[4]))
    clusters: list[dict[str, Any]] = []
    for conf, model_idx, cls, box, _ in entries:
        chosen = None
        for cluster in clusters:
            if cluster["cls"] != cls or model_idx in cluster["models"]:
                continue
            if any(bbox_iou_one(box, item[3]) >= match_iou for item in cluster["items"]):
                chosen = cluster
                break
        if chosen is None:
            clusters.append({"cls": cls, "models": {model_idx}, "items": [(conf, model_idx, cls, box)]})
        else:
            chosen["models"].add(model_idx)
            chosen["items"].append((conf, model_idx, cls, box))
    boxes, confidences, classes = [], [], []
    for cluster in clusters:
        items = cluster["items"]
        weights = np.array([item[0] for item in items], dtype=np.float64)
        box = np.average(np.stack([item[3] for item in items]), axis=0, weights=weights)
        boxes.append(box)
        confidences.append(max(item[0] for item in items))
        classes.append(cluster["cls"])
    if not boxes:
        return empty_pred()
    result = {
        "bboxes": np.asarray(boxes, dtype=np.float32),
        "conf": np.asarray(confidences, dtype=np.float32),
        "cls": np.asarray(classes, dtype=np.int64),
    }
    order = np.argsort(-result["conf"], kind="stable")
    return {key: value[order][:max_det] for key, value in result.items()}


def confidence_rerank(
    medium: dict[str, np.ndarray],
    world: dict[str, np.ndarray],
    match_iou: float = RERANK_IOU,
    max_det: int = 300,
) -> dict[str, np.ndarray]:
    combined = {
        key: np.concatenate((medium[key], world[key]), axis=0)
        for key in ("bboxes", "conf", "cls")
    }
    return {key: value[:max_det] for key, value in numpy_nms(combined, 0.0, match_iou).items()}


def fuse(method: str, medium: dict[str, np.ndarray], world: dict[str, np.ndarray], max_det: int) -> dict[str, np.ndarray]:
    if method == "nmm":
        return nmm(medium, world, NMM_MATCH_IOU, max_det)
    if method == "wbf":
        return wbf(medium, world, WBF_M_WEIGHT, WBF_MATCH_IOU, max_det=max_det)
    if method == "rerank":
        return confidence_rerank(medium, world, RERANK_IOU, max_det)
    raise ValueError(method)


def evaluate_candidate(records: list[dict[str, Any]], pred_key: str, names: list[str]) -> dict[str, Any]:
    return {
        "full": evaluate_records(records, pred_key, names),
        "half0": evaluate_records([r for r in records if r["fold"] == 0], pred_key, names),
        "half1": evaluate_records([r for r in records if r["fold"] == 1], pred_key, names),
    }


def candidate_row(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "label": candidate["label"],
        "prompt_mode": candidate["prompt_mode"],
        "method": candidate["method"],
        "params": candidate["params"],
        "stable": candidate["stable"],
        "stability_delta": candidate["stability_delta"],
        "full": compact(candidate["full"]),
        "half0": compact(candidate["half0"]),
        "half1": compact(candidate["half1"]),
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def runtime_columns(runtime: dict[str, Any]) -> str:
    return (
        f"| {fmt(runtime['gpu_inference_ms_p50'], 2)} | {fmt(runtime['gpu_inference_ms_p95'], 2)} "
        f"| {fmt(runtime['pipeline_ms_p50'], 2)} | {fmt(runtime['pipeline_ms_p95'], 2)} "
        f"| {fmt(runtime['peak_allocated_mib'], 1)} | {fmt(runtime['peak_reserved_mib'], 1)} |"
    )


def benchmark(
    label: str,
    data: dict[str, Any],
    args: argparse.Namespace,
    out_dir: Path,
    names: list[str],
    features: dict[str, torch.Tensor],
    prompt_mode: str,
    method: str | None,
) -> dict[str, Any]:
    print(f"[benchmark] {label}", flush=True)
    validator = build_validator(
        data, "val", out_dir / "_work" / f"benchmark_{label}", args,
        dict(enumerate(names)), 1,
    )
    medium_backend = AutoBackend(str(args.m), device=args.device, fp16=False, verbose=False)
    world = None
    if method is not None or label.startswith("world"):
        world = world_backend(args, features[prompt_mode], names)
    cuda = validator.device.type == "cuda"
    if cuda:
        torch.cuda.reset_peak_memory_stats()

    def run_batch(batch: dict[str, Any]) -> float:
        batch = validator.preprocess(batch)
        predictions: list[dict[str, np.ndarray]] = []
        events: list[tuple[torch.cuda.Event, torch.cuda.Event]] = []
        backends = []
        if method is None and not label.startswith("world"):
            backends = [medium_backend]
        elif method is None:
            backends = [world]
        else:
            backends = [medium_backend, world]
        for backend in backends:
            validator.end2end = getattr(backend, "end2end", False)
            if cuda:
                start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
                start.record()
            raw = backend(batch["img"])
            if cuda:
                end.record()
                events.append((start, end))
            predictions.append(pred_to_numpy(validator.postprocess(raw)[0]))
        if method is not None:
            fuse(method, predictions[0], predictions[1], args.max_det)
        if cuda:
            torch.cuda.synchronize()
            return float(sum(start.elapsed_time(end) for start, end in events))
        return 0.0

    iterator = iter(validator.dataloader)
    for _ in range(min(10, len(validator.dataloader))):
        run_batch(next(iterator))
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    gpu_times: list[float] = []
    pipeline_times: list[float] = []
    for _ in range(min(args.runtime_images, len(validator.dataloader))):
        batch = next(iterator)
        began = time.perf_counter()
        gpu_ms = run_batch(batch)
        pipeline_times.append((time.perf_counter() - began) * 1000.0)
        gpu_times.append(gpu_ms)
    result = {
        "label": label,
        "images": len(pipeline_times),
        "device": str(validator.device),
        "gpu_inference_ms_p50": float(np.median(gpu_times)) if cuda else None,
        "gpu_inference_ms_p95": float(np.percentile(gpu_times, 95)) if cuda else None,
        "pipeline_ms_p50": float(np.median(pipeline_times)),
        "pipeline_ms_p95": float(np.percentile(pipeline_times, 95)),
        "pipeline_ms_mean": float(np.mean(pipeline_times)),
        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 1024**2 if cuda else None,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 1024**2 if cuda else None,
        "note": "pipeline includes preprocess, inference, NMS and fusion; image decode and one-time CLIP prompt encoding are excluded",
    }
    del iterator, validator, medium_backend, world
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return result


def metric_row(label: str, metrics: dict[str, Any]) -> str:
    return (
        f"| {label} | {fmt(metrics['map50'])} | {fmt(metrics['map5095'])} | {fmt(metrics['precision'])} "
        f"| {fmt(metrics['recall'])} | {fmt(metrics['micro_precision_conf025'])} | {fmt(metrics['micro_recall_conf025'])} |"
    )


def write_val_markdown(
    path: Path,
    variants: dict[str, dict[str, Any]],
    candidates: list[dict[str, Any]],
    runtime: dict[str, dict[str, Any]],
    selected: dict[str, Any],
    stable: bool,
) -> None:
    lines = [
        "# YOLOv8s-Worldv2 补充检测器评估 — val",
        "",
        "主表统一为 data.yaml 的 90 类；Worldv2 使用本地 CLIP ViT-B/32 生成文本嵌入，不下载任何权重。",
        "Precision/Recall 为 Ultralytics 最大 F1 工作点；fixed-0.25 为 conf≥0.25、同类 NMS IoU=0.5 的微平均口径。",
        "",
        "## 单模型（90 类）",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P | fixed-0.25 R |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        metric_row("YOLO26m", variants["m"]),
    ]
    for mode in ("en", "zh", "bilingual"):
        if f"world_{mode}" in variants:
            lines.append(metric_row(f"Worldv2 {mode}", variants[f"world_{mode}"]))
    lines += [
        "",
        "## 融合候选（90 类）",
        "",
        "NMM：同类聚类、置信度加权坐标、簇内最高置信度；WBF：m 权重 0.65、匹配 IoU 0.55；"
        "置信度重排：两模型拼接后按置信度排序并做同类 NMS IoU 0.55。",
        "",
        "| 候选 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 R | 稳定 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for candidate in candidates:
        full = candidate["full"]
        lines.append(
            f"| {candidate['label']} | {fmt(full['map50'])} | {fmt(full['map5095'])} | {fmt(full['precision'])} "
            f"| {fmt(full['recall'])} | {fmt(full['micro_recall_conf025'])} | {'是' if candidate['stable'] else '否'} |"
        )
    lines += [
        "",
        f"稳定门控：{'通过' if stable else '未通过'}。要求 ΔmAP@50≥0.002、ΔRecall≥0.002、ΔPrecision≥-0.005，"
        "且两个按路径哈希固定的 val 半集 ΔmAP@50、ΔRecall、fixed-0.25 ΔRecall 均不为负；"
        "整体 fixed-0.25 ΔRecall 也不为负。",
        f"当前选中（稳定优先，否则仅作诊断）：{selected['label']}。",
        "",
        "## GPU 延迟与显存（val 固定图基准）",
        "",
        "| 方案 | GPU p50 ms | GPU p95 ms | 管线 p50 ms | 管线 p95 ms | peak allocated MiB | peak reserved MiB |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label in ("m", "world", "nmm", "wbf", "rerank"):
        if label in runtime:
            lines.append(f"| {label} " + runtime_columns(runtime[label]))
    lines += ["", "管线含预处理、推理、NMS、融合；不含图片解码和一次性 CLIP 文本编码。", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_per_class_csv(path: Path, names: list[str], variants: dict[str, dict[str, Any]]) -> None:
    rows = []
    for name in names:
        row = {"class": name, "instances": variants["m"]["per_class"][name]["instances"], "m_ap50": variants["m"]["per_class"][name]["ap50"]}
        for mode in ("en", "zh", "bilingual"):
            for method in ("world", "nmm", "wbf", "rerank"):
                key = f"{method}_{mode}"
                if key in variants:
                    row[f"{key}_ap50"] = variants[key]["per_class"][name]["ap50"]
        rows.append(row)
    write_csv(path, rows)


def write_summary(
    path: Path,
    val_variants: dict[str, dict[str, Any]],
    candidates: list[dict[str, Any]],
    selected: dict[str, Any],
    stable: bool,
    test_payload: dict[str, Any] | None,
    runtime: dict[str, dict[str, Any]],
    best_fusion: dict[str, Any],
    worth: bool,
) -> None:
    if worth:
        if selected["method"] == "single":
            conclusion = "值得继续接入验证：Worldv2 单模型在 val 稳定超过 YOLO26m，且一次性 test 确认通过；但本任务定位为补充检测器，替换主模型前仍需独立复核。"
        else:
            conclusion = f"值得作为补充检测器接入：推荐 {selected['method']}，val 稳定收益且一次性 test 确认通过。"
    elif stable:
        conclusion = "暂不值得接入：val 有稳定收益，但一次性 test 确认未达到预设非劣/增益条件。"
    else:
        conclusion = "不值得接入：val 未出现稳定收益，按协议未运行 test。"
    lines = [
        "# YOLOv8s-Worldv2 补充检测器评估结论",
        "",
        f"**{conclusion}**",
        "",
        "## val 主结果（90 类）",
        "",
        "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P | fixed-0.25 R |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        metric_row("YOLO26m", val_variants["m"]),
    ]
    for mode in ("en", "zh", "bilingual"):
        key = f"world_{mode}"
        if key in val_variants:
            lines.append(metric_row(f"Worldv2 {mode}", val_variants[key]))
    for candidate in candidates:
        if candidate["label"] in {best_fusion["label"], selected["label"]}:
            lines.append(metric_row(candidate["label"], candidate["full"]))
    lines += [
        "",
        f"最佳融合诊断候选：{best_fusion['label']}，mAP@50={best_fusion['full']['map50']:.4f}，"
        f"Recall={best_fusion['full']['recall']:.4f}，稳定={'是' if best_fusion['stable'] else '否'}。",
        f"选中候选：{selected['label']}；val 稳定门控={'通过' if stable else '未通过'}。",
        "",
        "## test 确认",
        "",
    ]
    if test_payload is None or test_payload.get("status") != "ran":
        lines.append("未运行；val 未通过稳定收益门控，test 未用于补救或重新选参。")
    else:
        lines += [
            "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P | fixed-0.25 R |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            metric_row("YOLO26m", test_payload["variants"]["m"]),
            metric_row(selected["label"], test_payload["variants"][selected["label"]]),
            "",
            f"test 预设确认规则：{'通过' if test_payload['test_confirmed'] else '未通过'}。test 未参与参数选择。",
        ]
    lines += [
        "",
        "## GPU 延迟与显存（val 基准）",
        "",
        "| 方案 | GPU p50 ms | GPU p95 ms | 管线 p50 ms | 管线 p95 ms | peak allocated MiB |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label in ("m", "world", "nmm", "wbf", "rerank"):
        if label in runtime:
            item = runtime[label]
            lines.append(
                f"| {label} | {fmt(item['gpu_inference_ms_p50'], 2)} | {fmt(item['gpu_inference_ms_p95'], 2)} "
                f"| {fmt(item['pipeline_ms_p50'], 2)} | {fmt(item['pipeline_ms_p95'], 2)} | {fmt(item['peak_allocated_mib'], 1)} |"
            )
    lines += ["", "## 接入建议", ""]
    if worth and selected["method"] != "single":
        lines += [
            f"1. 保留 YOLO26m 为 90 类主检测器，Worldv2 仅作为第二意见；使用本次 val 冻结的 {selected['method']} 参数。",
            "2. 两模型先各自做同类 NMS，融合后最多保留 300 框；类别必须按 data.yaml 名称/索引对齐。",
            "3. 重新校准业务逐类阈值，并回归误报、漏检和风险规则；Worldv2 失败时回退到 YOLO26m。",
        ]
    elif worth:
        lines += [
            "1. Worldv2 单模型已显示稳定收益，可进入独立复核；但不要仅凭本实验直接替换 YOLO26m。",
            "2. 复核需覆盖部署设备时延、显存、提示词固化和端到端风险规则。",
        ]
    else:
        lines += [
            "1. 继续使用 YOLO26m 单模型，不把 Worldv2 或融合路径接入生产。",
            f"2. 若继续试验，优先复查 {best_fusion['label']} 的误报/置信度分布，但当前它未通过稳定门控。",
            "3. 降低漏检应优先补 YOLO26m 弱类与长尾数据；只有在新的 val 预声明实验稳定后，才考虑新的独立 test。",
        ]
    lines += [
        "",
        "## 风险",
        "",
        "- Worldv2 是零样本开放词汇模型，未在本 90 类上微调；英文提示、中文提示和中英平均的收益可能不同。",
        "- OpenAI CLIP 的中文文本嵌入质量有限，中英平均可能稀释英文语义；提示词固化和版本管理是接入前提。",
        "- 融合增加第二次推理、显存与 CPU 融合开销；本机 RTX 5070 Laptop 数据不能直接替代部署设备。",
        "- 两模型可能共享 COCO 预训练偏差，错误相关性会削弱融合收益；WBF/NMM 的置信度分布也不同于单模型。",
        "- val 在 3 种提示模式和多融合方法中选参，存在过拟合风险；test 只做一次确认，仍有抽样不确定性。",
        "- Precision/Recall 是最大 F1 工作点，不等同于当前逐类阈值；fixed-0.25 仅作补充判断。",
        "- 检测级 mAP/Recall 不等于端到端风险漏报率；接入前仍需跑风险规则回归。",
        "- 时延统计不含一次性 CLIP 文本编码；部署必须缓存 90 类文本嵌入，并保留本地 CLIP 权重。",
        "",
        "## 复现",
        "",
        "```bash",
        f"python scripts/evaluate_worldv2.py --device 0 --data \"{DEFAULT_DATA}\" --m \"{DEFAULT_M}\" --world \"{DEFAULT_WORLD}\" --out \"{DEFAULT_OUT}\"",
        "```",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def self_test() -> None:
    assert len(ZH_NAMES) == 90
    names = list(ZH_NAMES)
    prompts = prompt_set(names)
    assert len(prompts["en"]) == len(prompts["zh"]) == 90
    a = {"bboxes": np.array([[0, 0, 10, 10]], dtype=np.float32), "conf": np.array([0.9], dtype=np.float32), "cls": np.array([0], dtype=np.int64)}
    b = {"bboxes": np.array([[0, 0, 10, 10]], dtype=np.float32), "conf": np.array([0.8], dtype=np.float32), "cls": np.array([0], dtype=np.int64)}
    assert len(nmm(a, b)["conf"]) == 1
    assert abs(float(nmm(a, b)["conf"][0]) - 0.9) < 1e-6
    assert len(confidence_rerank(a, b)["conf"]) == 1
    assert len(wbf(a, b, 0.65, 0.55)["conf"]) == 1
    b["cls"] = np.array([1])
    assert len(nmm(a, b)["conf"]) == 2
    assert len(confidence_rerank(a, b)["conf"]) == 2
    b["cls"] = np.array([0])
    toy = [{"relpath": "toy.jpg", "fold": 0, "m": a, "target": {
        "bboxes": np.array([[0, 0, 10, 10]], dtype=np.float32), "cls": np.array([0], dtype=np.int64),
    }}]
    metrics = evaluate_records(toy, "m", ["beaker"])
    assert abs(metrics["map50"] - 1.0) < 1e-6
    assert abs(metrics["recall"] - 1.0) < 1e-6
    print("self-test: OK")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--m", type=Path, default=DEFAULT_M)
    parser.add_argument("--world", type=Path, default=DEFAULT_WORLD)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--device", default="0")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--workers", type=int, default=0)
    parser.add_argument("--conf", type=float, default=0.001)
    parser.add_argument("--iou", type=float, default=0.7)
    parser.add_argument("--max-det", type=int, default=300)
    parser.add_argument("--runtime-images", type=int, default=100)
    parser.add_argument("--prompt-modes", nargs="+", choices=("en", "zh", "bilingual"), default=["en", "zh", "bilingual"])
    parser.add_argument("--skip-runtime", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.self_test:
        self_test()
        return
    for path in (args.data, args.m, args.world):
        if not path.is_file():
            raise FileNotFoundError(path)
    ensure_local_clip(args.world)
    if not 0.0 < args.conf < 1.0 or not 0.0 < args.iou < 1.0:
        raise ValueError("conf and iou must be in (0, 1)")
    if str(args.device).isdigit() and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is unavailable; use a CUDA-enabled Torch environment")

    args.out = args.out.resolve()
    args.data = args.data.resolve()
    args.m = args.m.resolve()
    args.world = args.world.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    data = resolve_dataset(args.data)
    names = names_list(data["names"])
    if len(names) != 90:
        raise ValueError(f"Expected 90 classes, found {len(names)}")
    m_hash, world_hash = sha256_file(args.m), sha256_file(args.world)
    device = torch.device(f"cuda:{args.device}" if str(args.device).isdigit() else args.device)
    features, text_digest, feature_path = compute_text_features(names, args.prompt_modes, device, args.world, args.out)
    prompts = prompt_set(names)
    write_json(args.out / "prompts.json", {
        "text_digest": text_digest,
        "clip": {"name": CLIP_NAME, "sha256": CLIP_SHA256, "path": str(args.world.parent / "clip" / f"{CLIP_NAME.replace('/', '-')}.pt")},
        "classes": [{"class": name, "en": prompts["en"][i], "zh": prompts["zh"][i]} for i, name in enumerate(names)],
    })

    metadata = {
        "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "python": sys.version,
        "platform": platform.platform(),
        "torch": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "ultralytics": ultralytics.__version__,
        "device_requested": args.device,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "data_yaml": str(args.data),
        "data_yaml_sha256": sha256_file(args.data),
        "dataset_root": str(data["path"]),
        "m_weights": str(args.m),
        "m_sha256": m_hash,
        "world_weights": str(args.world),
        "world_sha256": world_hash,
        "classes": len(names),
        "prompt_modes": args.prompt_modes,
        "text_digest": text_digest,
        "text_features": str(feature_path),
        "imgsz": args.imgsz,
        "batch": args.batch,
        "workers": args.workers,
        "conf": args.conf,
        "base_nms_iou": args.iou,
        "max_det": args.max_det,
        "fusion": {"nmm_match_iou": NMM_MATCH_IOU, "wbf_m_weight": WBF_M_WEIGHT, "wbf_match_iou": WBF_MATCH_IOU, "rerank_iou": RERANK_IOU},
        "protocol": "val selects prompt/fusion; test runs once only after stable val gain",
        "offline": "all detector and CLIP weights verified locally; no downloads",
    }
    write_json(args.out / "run_metadata.json", metadata)

    print("[val] predicting YOLO26m", flush=True)
    medium_val = predict_medium("val", data, args, args.out, names, m_hash)
    baseline = evaluate_candidate(medium_val, "m", names)
    val_variants: dict[str, dict[str, Any]] = {"m": baseline["full"]}
    candidates: list[dict[str, Any]] = []
    for mode in args.prompt_modes:
        print(f"[val] predicting Worldv2 {mode}", flush=True)
        world_val = predict_world("val", data, args, args.out, names, world_hash, text_digest, features, mode)
        records = merge_records(medium_val, world_val)
        world_metrics = evaluate_candidate(records, "w", names)
        val_variants[f"world_{mode}"] = world_metrics["full"]
        single = {
            "label": f"world_{mode}", "prompt_mode": mode, "method": "single", "params": {},
            **world_metrics,
        }
        single["stable"], single["stability_delta"] = stable_gain(single, baseline)
        candidates.append(single)
        for method in ("nmm", "wbf", "rerank"):
            print(f"[val] {method} {mode}", flush=True)
            fused = [{**record, "fused": fuse(method, record["m"], record["w"], args.max_det)} for record in records]
            metrics = evaluate_candidate(fused, "fused", names)
            label = f"{method}_{mode}"
            val_variants[label] = metrics["full"]
            candidate = {
                "label": label, "prompt_mode": mode, "method": method,
                "params": {"match_iou": NMM_MATCH_IOU} if method == "nmm" else (
                    {"m_weight": WBF_M_WEIGHT, "match_iou": WBF_MATCH_IOU} if method == "wbf" else {"match_iou": RERANK_IOU}
                ),
                **metrics,
            }
            candidate["stable"], candidate["stability_delta"] = stable_gain(candidate, baseline)
            candidates.append(candidate)

    stable_candidates = [candidate for candidate in candidates if candidate["stable"]]
    selected = max(stable_candidates or candidates, key=rank_candidate)
    stable = bool(stable_candidates)
    fusion_candidates = [candidate for candidate in candidates if candidate["method"] != "single"]
    best_fusion = max(fusion_candidates, key=rank_candidate)
    selection = {
        "selected": {"label": selected["label"], "prompt_mode": selected["prompt_mode"], "method": selected["method"], "params": selected["params"]},
        "stable_val_gain": stable,
        "selection_rule": "prefer stable candidates, then max mAP50:95/mAP50/Recall/Precision; if none stable, selection is diagnostic only",
        "best_fusion_diagnostic": {"label": best_fusion["label"], "stable": best_fusion["stable"], "metrics": compact(best_fusion["full"])},
        "stability_delta_vs_m": selected["stability_delta"],
        "test_confirmation_rule": {"delta_map50_min": 0.0, "delta_recall_min": 0.0, "delta_precision_min": -0.01, "delta_map5095_min": -0.005},
        "text_digest": text_digest,
        "m_sha256": m_hash,
        "world_sha256": world_hash,
    }
    selection["selection_fingerprint"] = hashlib.sha256(json.dumps(selection, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    write_json(args.out / "val_selection.json", selection)

    runtime: dict[str, dict[str, Any]] = {}
    if not args.skip_runtime:
        runtime["m"] = benchmark("m", data, args, args.out, names, features, selected["prompt_mode"], None)
        runtime["world"] = benchmark("world", data, args, args.out, names, features, selected["prompt_mode"], None)
        for method in ("nmm", "wbf", "rerank"):
            runtime[method] = benchmark(method, data, args, args.out, names, features, selected["prompt_mode"], method)
        write_json(args.out / "runtime.json", runtime)

    write_json(args.out / "val_results.json", {
        "split": "val",
        "images": len(medium_val),
        "variants": val_variants,
        "candidates": [candidate_row(candidate) for candidate in candidates],
        "selected": selection["selected"],
        "stable_val_gain": stable,
        "runtime": runtime,
    })
    write_val_markdown(args.out / "val_results.md", val_variants, candidates, runtime, selected, stable)
    write_per_class_csv(args.out / "val_per_class.csv", names, val_variants)
    write_csv(args.out / "val_results.csv", [
        {"variant": label, **compact(metrics)} for label, metrics in val_variants.items()
    ])

    test_path = args.out / "test_results.json"
    test_payload: dict[str, Any] | None = None
    if not stable:
        reason = "val did not meet the pre-declared stability gate; test was not touched"
        test_payload = {"split": "test", "status": "not_run", "reason": reason, "selection_fingerprint": selection["selection_fingerprint"]}
        write_json(test_path, test_payload)
        (args.out / "test_results.md").write_text("# test 确认\n\n**未运行。** " + reason + "。test 不用于补救或重新选择提示或融合参数。\n", encoding="utf-8")
    else:
        if test_path.exists():
            previous = json.loads(test_path.read_text(encoding="utf-8"))
            if previous.get("status") == "ran" and previous.get("selection_fingerprint") != selection["selection_fingerprint"]:
                raise RuntimeError("Refusing to reuse test after the val-selected configuration changed")
            if previous.get("status") == "ran" and previous.get("selection_fingerprint") == selection["selection_fingerprint"]:
                test_payload = previous
        if test_payload is None:
            print("[test] stable val gate passed; running the single confirmation", flush=True)
            medium_test = predict_medium("test", data, args, args.out, names, m_hash)
            world_test = predict_world("test", data, args, args.out, names, world_hash, text_digest, features, selected["prompt_mode"])
            records = merge_records(medium_test, world_test)
            test_variants: dict[str, dict[str, Any]] = {"m": evaluate_records(records, "m", names)}
            mode = selected["prompt_mode"]
            test_variants[f"world_{mode}"] = evaluate_records(records, "w", names)
            for method in ("nmm", "wbf", "rerank"):
                fused = [{**record, "fused": fuse(method, record["m"], record["w"], args.max_det)} for record in records]
                test_variants[f"{method}_{mode}"] = evaluate_records(fused, "fused", names)
            selected_metrics = test_variants[selected["label"]]
            base_metrics = test_variants["m"]
            delta = {
                "map50": selected_metrics["map50"] - base_metrics["map50"],
                "map5095": selected_metrics["map5095"] - base_metrics["map5095"],
                "precision": selected_metrics["precision"] - base_metrics["precision"],
                "recall": selected_metrics["recall"] - base_metrics["recall"],
            }
            rule = selection["test_confirmation_rule"]
            confirmed = (
                delta["map50"] >= rule["delta_map50_min"]
                and delta["recall"] >= rule["delta_recall_min"]
                and delta["precision"] >= rule["delta_precision_min"]
                and delta["map5095"] >= rule["delta_map5095_min"]
            )
            test_payload = {
                "split": "test", "status": "ran", "images": len(records),
                "selection_fingerprint": selection["selection_fingerprint"], "selected": selection["selected"],
                "variants": test_variants, "delta_selected_minus_m": delta, "test_confirmed": confirmed,
                "runtime_reference": "val benchmark; test was not used for timing parameter selection",
            }
            write_json(test_path, test_payload)
            test_rows = [{"variant": label, **compact(metrics)} for label, metrics in test_variants.items()]
            write_csv(args.out / "test_results.csv", test_rows)
            lines = [
                "# YOLOv8s-Worldv2 补充检测器评估 — test", "",
                "test 仅在 val 稳定门控通过后运行一次，未参与提示或融合参数选择。", "",
                "| 方案 | mAP@50 | mAP@50:95 | Precision | Recall | fixed-0.25 P | fixed-0.25 R |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
            for label, metrics in test_variants.items():
                lines.append(metric_row(label, metrics))
            lines += ["", f"预设确认规则：{'通过' if confirmed else '未通过'}。", ""]
            (args.out / "test_results.md").write_text("\n".join(lines), encoding="utf-8")

    worth = bool(stable and test_payload and test_payload.get("status") == "ran" and test_payload.get("test_confirmed"))
    write_summary(args.out / "summary.md", val_variants, candidates, selected, stable, test_payload, runtime, best_fusion, worth)
    metadata["finished_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    metadata["stable_val_gain"] = stable
    metadata["test_status"] = "not_run" if not stable else ("passed" if worth else "failed")
    metadata["worth_integrating"] = worth
    metadata["selected"] = selection["selected"]
    write_json(args.out / "run_metadata.json", metadata)
    print("\n".join((args.out / "summary.md").read_text(encoding="utf-8").splitlines()[:14]), flush=True)
    print(f"[done] results: {args.out}", flush=True)


if __name__ == "__main__":
    main()

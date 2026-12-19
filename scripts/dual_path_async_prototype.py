#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dual-path async prototype (fast detector + slow high-accuracy worker) on real videos.

PROTOTYPE / SHADOW BENCHMARK ONLY. It is not the default streaming runtime and it
does not modify any default, benchmark or blind artifacts. The detector is COCO-s
(yolo11s) used as a proxy; no accuracy / recall / precision claims are made here.

Design (one run per scenario):
  * reader thread  : reads a real mp4 and releases frames at the native source PTS
                     (real-time pacing), pushing into a bounded fast inbox with
                     drop-oldest (latest-wins).
  * fast path      : main thread, COCO-s @640 every processed frame, HIGH process
                     priority, 10 torch threads (OS-scheduled over available cores).
  * slow path      : a dedicated spawn worker PROCESS at BELOW_NORMAL priority,
                     containing one `slow-accuracy-worker` thread that owns a
                     separate YOLO instance and runs full frame + 2x2 overlapping
                     tiles sequentially. Triggered by interval and/or scene change.
                     Fast side publishes the keyframe into a latest-only shared
                     memory slot using a NON-BLOCKING lock (skip+count if busy);
                     it never waits for slow results and never joins the worker
                     until after the fast loop has finished.
  * evidence       : every worker-processed slow job is returned with frame index,
                     PTS, trigger, per-tile detections, boxes mapped to original
                     coordinates with tile provenance, timings and the fast
                     same-frame result. Non-completed slow jobs carry a
                     fast-only fallback record.

Usage:
  .venv/Scripts/python.exe scripts/dual_path_async_prototype.py
  .venv/Scripts/python.exe scripts/dual_path_async_prototype.py --max-frames 30 --skip-stress \
      --out-json D:/XHHinfo/tmp/dualpath_debug.json --out-md D:/XHHinfo/tmp/dualpath_debug.md
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import platform
import queue
import statistics
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VIDEOS = [
    "data/web_video/video_spill_persist.mp4",
    "data/web_video/video_ppe_persist.mp4",
    "data/web_video/video_food_transient.mp4",
]
DEFAULT_WEIGHTS = r"D:\XHHinfo\tmp\coco_yolo11s.pt"
DEFAULT_OUT_JSON = ROOT / "reports" / "fusion" / "dual_path_async_prototype.json"
DEFAULT_OUT_MD = ROOT / "reports" / "fusion" / "dual_path_async_prototype.md"
SCHEMA = "dual_path_async_prototype.v1"
SLOW_THREAD_NAME = "slow-accuracy-worker"

TILE_OVERLAP_RATIO = 0.10
TILE_NAMES = ["full", "tile_r0c0", "tile_r0c1", "tile_r1c0", "tile_r1c1"]


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def _stats(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    """Descriptive stats (in ms unless caller names otherwise)."""
    vals = sorted(float(v) for v in values if v is not None and math.isfinite(float(v)))
    if not vals:
        return {"n": 0}
    n = len(vals)

    def pct(p: float) -> float:
        pos = (n - 1) * p
        lo, hi = int(math.floor(pos)), int(math.ceil(pos))
        if lo == hi:
            return vals[lo]
        return vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)

    return {
        "n": n,
        "mean_ms": round(statistics.fmean(vals), 2),
        "p50_ms": round(pct(0.50), 2),
        "p95_ms": round(pct(0.95), 2),
        "min_ms": round(vals[0], 2),
        "max_ms": round(vals[-1], 2),
    }


def _r(x: float, nd: int = 2) -> float:
    return round(float(x), nd)


def _parse_cores(text: Optional[str]) -> Optional[List[int]]:
    if not text:
        return None
    out: List[int] = []
    for part in str(text).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


def _split_cores(avail: Sequence[int], fast_count: Optional[int]) -> Tuple[List[int], List[int]]:
    avail = sorted(avail)
    if len(avail) < 2:
        return list(avail), list(avail)
    if fast_count is None:
        fast_count = max(1, int(round(len(avail) * 2.0 / 3.0)))
    fast_count = max(1, min(len(avail) - 1, fast_count))
    return list(avail[:fast_count]), list(avail[fast_count:])


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _set_priority(level: str) -> Optional[int]:
    """Set this process' scheduling priority (prototype scheduling isolation)."""
    try:
        proc = psutil.Process()
        table = {
            "high": getattr(psutil, "HIGH_PRIORITY_CLASS", 128),
            "above_normal": getattr(psutil, "ABOVE_NORMAL_PRIORITY_CLASS", 32768),
            "normal": getattr(psutil, "NORMAL_PRIORITY_CLASS", 32),
            "below_normal": getattr(psutil, "BELOW_NORMAL_PRIORITY_CLASS", 16384),
            "low": getattr(psutil, "IDLE_PRIORITY_CLASS", 64),
        }
        if level in table:
            val = table[level]
        else:
            # POSIX fallback: nice values
            val = {"normal": 0, "above_normal": -5, "high": -10, "below_normal": 5, "low": 10}.get(level, 0)
        proc.nice(val)
        return int(val)
    except Exception:  # noqa: BLE001
        return None


def _video_meta(path: Path) -> Dict[str, Any]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open video: {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    declared = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    n = 0
    while True:
        ok, _frame = cap.read()
        if not ok:
            break
        n += 1
    cap.release()
    if fps <= 0:
        raise RuntimeError(f"invalid fps for {path}: {fps}")
    return {
        "path": str(path),
        "filename": path.name,
        "video_key": path.stem,
        "fps": round(fps, 4),
        "frame_count": n,
        "declared_frame_count": declared,
        "duration_s": round(n / fps, 3),
        "width": w,
        "height": h,
    }


def _scene_gray(frame: np.ndarray) -> np.ndarray:
    """Cheap 64x48 gray thumbnail for the fast-path scene-change heuristic."""
    small = cv2.resize(frame, (64, 48), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)


# --------------------------------------------------------------------------- #
# Detector / box helpers
# --------------------------------------------------------------------------- #
def _boxes_from_result(res: Any) -> List[Dict[str, Any]]:
    """Raw YOLO boxes in the coordinate space of the image that was predicted."""
    boxes = getattr(res, "boxes", None)
    if boxes is None:
        return []
    try:
        xyxy = boxes.xyxy.tolist()
        confs = boxes.conf.tolist()
        clss = boxes.cls.tolist()
    except Exception:  # noqa: BLE001 - malformed empty result
        return []
    names = getattr(res, "names", {}) or {}
    out: List[Dict[str, Any]] = []
    for i, bb in enumerate(xyxy):
        cid = int(clss[i])
        cname = names.get(cid, str(cid)) if isinstance(names, dict) else str(cid)
        out.append(
            {
                "class_name": str(cname),
                "confidence": _r(confs[i], 4),
                "bbox": [_r(v, 1) for v in bb],
            }
        )
    return out


def _iou_xyxy(a: Sequence[float], b: Sequence[float]) -> float:
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _nms_class_agnostic(boxes: List[Dict[str, Any]], iou_thr: float = 0.5) -> List[Dict[str, Any]]:
    """Greedy NMS used ONLY to report a union box count; no accuracy meaning."""
    if len(boxes) <= 1:
        return list(boxes)
    order = sorted(range(len(boxes)), key=lambda i: boxes[i]["confidence"], reverse=True)
    kept: List[int] = []
    for i in order:
        if all(_iou_xyxy(boxes[i]["bbox"], boxes[k]["bbox"]) <= iou_thr for k in kept):
            kept.append(i)
    return [boxes[i] for i in kept]


def _load_model_and_warmup(
    weights: str,
    imgsz: int,
    conf: float,
    threads: int,
    cores: Optional[Sequence[int]],
    tag: str,
) -> Tuple[Any, Dict[str, Any]]:
    """Load YOLO in the current process and pin affinity/threads BEFORE warmup."""
    import torch
    from ultralytics import YOLO

    aff_before = None
    aff_after = None
    try:
        aff_before = list(psutil.Process().cpu_affinity())
    except Exception:  # noqa: BLE001
        pass
    if cores:
        psutil.Process().cpu_affinity(list(cores))
    torch.set_num_threads(int(threads))
    cv2.setNumThreads(1)
    try:
        aff_after = list(psutil.Process().cpu_affinity())
    except Exception:  # noqa: BLE001
        pass
    t_load = time.perf_counter()
    model = YOLO(weights)
    load_ms = (time.perf_counter() - t_load) * 1000.0
    t_warm = time.perf_counter()
    model.predict(
        np.zeros((480, 640, 3), dtype=np.uint8),
        imgsz=int(imgsz),
        conf=float(conf),
        verbose=False,
        device="cpu",
    )
    warm_ms = (time.perf_counter() - t_warm) * 1000.0
    # Ultralytics' select_device() resets torch threads on the first predict;
    # set our intended count again AFTER warmup so the measured run uses it.
    torch.set_num_threads(int(threads))
    info = {
        "tag": tag,
        "pid": os.getpid(),
        "cpu_affinity_before": aff_before,
        "cpu_affinity_after": aff_after,
        "torch_num_threads": int(torch.get_num_threads()),
        "torch_num_threads_requested": int(threads),
        "load_ms": round(load_ms, 1),
        "warmup_ms": round(warm_ms, 1),
    }
    return model, info


# --------------------------------------------------------------------------- #
# Slow worker (spawn process; dedicated slow-accuracy-worker thread)
# --------------------------------------------------------------------------- #
def _slow_worker_main(cfg: Dict[str, Any]) -> None:
    """Entry point of the isolated slow worker process."""
    import gc as _gc
    import traceback as _tb

    from multiprocessing import shared_memory
    import torch
    from ultralytics import YOLO

    error_q = cfg["error_q"]
    ready = cfg["ready"]
    try:
        try:
            psutil.Process().cpu_affinity(list(cfg["slow_cores"]))
        except Exception:  # noqa: BLE001
            pass
        slow_prio = _set_priority(str(cfg.get("slow_priority", "below_normal")))
        aff = list(psutil.Process().cpu_affinity())
        torch.set_num_threads(int(cfg["slow_threads"]))
        cv2.setNumThreads(1)
        t_load = time.perf_counter()
        model = YOLO(cfg["weights"])
        load_ms = (time.perf_counter() - t_load) * 1000.0
        t_warm = time.perf_counter()
        model.predict(
            np.zeros((480, 640, 3), dtype=np.uint8),
            imgsz=int(cfg["imgsz"]),
            conf=float(cfg["conf"]),
            verbose=False,
            device="cpu",
        )
        warm_ms = (time.perf_counter() - t_warm) * 1000.0
        # select_device() inside the first predict resets torch threads; restore ours.
        torch.set_num_threads(int(cfg["slow_threads"]))
        shm = shared_memory.SharedMemory(name=cfg["shm_name"])
        shape = tuple(int(v) for v in cfg["shape"])
        shared_arr = np.ndarray(shape, dtype=np.uint8, buffer=shm.buf)
        local_frame = np.empty(shape, dtype=np.uint8)
        worker_info = {
            "pid": os.getpid(),
            "thread_name": SLOW_THREAD_NAME,
            "cpu_affinity": aff,
            "torch_num_threads": int(torch.get_num_threads()),
            "model_load_ms": round(load_ms, 1),
            "warmup_ms": round(warm_ms, 1),
            "device": "cpu",
            "priority_class": slow_prio,
            "priority_requested": str(cfg.get("slow_priority", "below_normal")),
        }
        ready.set()

        def _loop() -> None:
            lock = cfg["lock"]
            seq = cfg["seq"]
            meta_idx = cfg["meta_idx"]
            meta_pts = cfg["meta_pts"]
            meta_scene = cfg["meta_scene"]
            meta_reason = cfg["meta_reason"]
            meta_submitted_wall = cfg["meta_submitted_wall"]
            producer_done = cfg["producer_done"]
            result_q = cfg["result_q"]
            last_seq = 0
            prev_seq = 0
            while True:
                job: Optional[Dict[str, Any]] = None
                copy_ms = 0.0
                if lock.acquire(timeout=0.25):
                    try:
                        s = int(seq.value)
                        if s != last_seq:
                            tc0 = time.perf_counter()
                            np.copyto(local_frame, shared_arr)
                            copy_ms = (time.perf_counter() - tc0) * 1000.0
                            job = {
                                "seq": s,
                                "frame_idx": int(meta_idx.value),
                                "pts_s": float(meta_pts.value),
                                "scene_diff": float(meta_scene.value),
                                "reason_bits": int(meta_reason.value),
                                "submitted_wall": float(meta_submitted_wall.value),
                            }
                            last_seq = s
                    finally:
                        lock.release()
                if job is not None:
                    job["superseded_gap"] = int(job["seq"] - prev_seq - 1)
                    job["frame_copy_ms"] = copy_ms
                    res = _run_slow_job(model, local_frame, cfg, job)
                    res["kind"] = "slow_result"
                    res["job_seq"] = job["seq"]
                    res["frame_idx"] = job["frame_idx"]
                    res["pts_s"] = job["pts_s"]
                    res["scene_diff"] = job["scene_diff"]
                    res["reason_bits"] = job["reason_bits"]
                    res["reason"] = _reason_text(job["reason_bits"])
                    res["submitted_wall"] = job["submitted_wall"]
                    res["superseded_gap"] = job["superseded_gap"]
                    res["frame_copy_ms"] = job["frame_copy_ms"]
                    res["worker_pid"] = worker_info["pid"]
                    res["worker_thread_name"] = SLOW_THREAD_NAME
                    res["worker_affinity"] = worker_info["cpu_affinity"]
                    res["worker_torch_threads"] = worker_info["torch_num_threads"]
                    res["worker_priority"] = worker_info["priority_class"]
                    res["worker_received_wall"] = job.get("received_wall")
                    result_q.put(res)
                    prev_seq = job["seq"]
                    continue
                if producer_done.is_set() and int(seq.value) == last_seq:
                    break
                time.sleep(0.003)
            try:
                result_q.close()
                result_q.join_thread()
            except Exception:  # noqa: BLE001
                pass

        th = threading.Thread(target=_loop, name=SLOW_THREAD_NAME)
        th.start()
        th.join()
        try:
            del shared_arr
            _gc.collect()
            shm.close()
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        tb = _tb.format_exc()
        try:
            error_q.put({"kind": "worker_init_error", "traceback": tb})
            error_q.close()
            error_q.join_thread()
        except Exception:  # noqa: BLE001
            pass
        sys.exit(1)


def _reason_text(bits: int) -> str:
    parts = []
    if bits & 1:
        parts.append("interval")
    if bits & 2:
        parts.append("scene_change")
    return "+".join(parts) if parts else "unknown"


def _tile_specs(frame: np.ndarray) -> List[Dict[str, Any]]:
    """Full frame plus 2x2 tiles with 10% overlap (overlap on min(H, W))."""
    h, w = frame.shape[:2]
    ov = int(round(TILE_OVERLAP_RATIO * min(h, w)))
    mx, my = w // 2, h // 2
    specs = [
        {"name": "full", "origin": (0, 0), "crop": frame},
        {"name": "tile_r0c0", "origin": (0, 0), "crop": frame[0 : my + ov, 0 : mx + ov]},
        {"name": "tile_r0c1", "origin": (mx - ov, 0), "crop": frame[0 : my + ov, mx - ov : w]},
        {"name": "tile_r1c0", "origin": (0, my - ov), "crop": frame[my - ov : h, 0 : mx + ov]},
        {"name": "tile_r1c1", "origin": (mx - ov, my - ov), "crop": frame[my - ov : h, mx - ov : w]},
    ]
    for s in specs:
        ch, cw = s["crop"].shape[:2]
        s["shape"] = [int(cw), int(ch)]
    return specs


def _run_slow_job(model: Any, frame: np.ndarray, cfg: Dict[str, Any], job: Dict[str, Any]) -> Dict[str, Any]:
    """Sequential full + 2x2 tile COCO-s@640 detection for one keyframe."""
    h, w = frame.shape[:2]
    specs = _tile_specs(frame)
    budget_ms = float(cfg["slow_timeout_s"]) * 1000.0
    names = getattr(model, "names", {}) or {}
    t0 = time.perf_counter()
    started_wall = time.time()
    per_tile_ms: Dict[str, float] = {}
    tile_counts: Dict[str, int] = {}
    tile_status: Dict[str, str] = {}
    all_boxes: List[Dict[str, Any]] = []
    status = "completed"
    timed_out = False
    tiles_completed = 0

    for ti, spec in enumerate(specs):
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if elapsed_ms > budget_ms:
            status = "timeout"
            timed_out = True
            tile_status[spec["name"]] = "skipped_budget"
            break
        ct = time.perf_counter()
        res = model.predict(
            np.ascontiguousarray(spec["crop"]),
            imgsz=int(cfg["imgsz"]),
            conf=float(cfg["conf"]),
            verbose=False,
            device="cpu",
        )[0]
        raw = _boxes_from_result(res)
        ms = (time.perf_counter() - ct) * 1000.0
        per_tile_ms[spec["name"]] = round(ms, 2)
        tile_counts[spec["name"]] = len(raw)
        tile_status[spec["name"]] = "done"
        ox, oy = spec["origin"]
        tw, th = spec["shape"]
        for b in raw:
            bb = b["bbox"]
            x1 = min(max(bb[0] + ox, 0.0), float(w))
            y1 = min(max(bb[1] + oy, 0.0), float(h))
            x2 = min(max(bb[2] + ox, 0.0), float(w))
            y2 = min(max(bb[3] + oy, 0.0), float(h))
            all_boxes.append(
                {
                    "class_name": b["class_name"],
                    "confidence": b["confidence"],
                    "bbox": [_r(x1, 1), _r(y1, 1), _r(x2, 1), _r(y2, 1)],
                    "provenance": {
                        "source_tile": spec["name"],
                        "tile_index": ti,
                        "tile_origin_xy": [int(ox), int(oy)],
                        "tile_size_wh": [int(tw), int(th)],
                    },
                }
            )
        tiles_completed += 1

    total_ms = (time.perf_counter() - t0) * 1000.0
    finished_wall = time.time()
    if not timed_out and total_ms > budget_ms:
        status = "timeout"
        timed_out = True
    union_nms = _nms_class_agnostic(all_boxes, 0.5) if all_boxes else []
    return {
        "status": status,
        "excluded_from_coverage": status != "completed",
        "timeout_budget_ms": round(budget_ms, 2),
        "tiles_attempted": tiles_completed,
        "tile_status": tile_status,
        "per_tile_ms": per_tile_ms,
        "tile_detections": tile_counts,
        "detections_count_raw": len(all_boxes),
        "union_nms50_count": len(union_nms),
        "boxes": all_boxes if status == "completed" else [],
        "partial_boxes": all_boxes if status != "completed" else [],
        "slow_detect_ms": round(total_ms, 2),
        "worker_started_wall": started_wall,
        "worker_finished_wall": finished_wall,
        "_received_wall": time.time(),
    }


# --------------------------------------------------------------------------- #
# Fast path
# --------------------------------------------------------------------------- #
def _fast_reader(
    video_path: Path,
    fast_q: "queue.Queue[Optional[Dict[str, Any]]]",
    store: Dict[str, Any],
    max_frames: int,
) -> None:
    """Read source frames and release them at native PTS (real-time pacing)."""
    cap = cv2.VideoCapture(str(video_path))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps <= 0:
        fps = 10.0
    t0 = time.perf_counter()
    store["reader_start_perf"] = t0
    idx = 0
    try:
        while max_frames <= 0 or idx < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            target = t0 + idx / fps
            delay = target - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            item = {
                "frame_idx": idx,
                "pts_s": idx / fps,
                "frame": frame,
                "arrived_perf": time.perf_counter(),
                "arrived_wall": time.time(),
            }
            while True:
                try:
                    fast_q.put_nowait(item)
                    break
                except queue.Full:
                    try:
                        old = fast_q.get_nowait()
                        store["fast_dropped"] += 1
                        store["dropped_frames"].append(int(old["frame_idx"]))
                    except queue.Empty:
                        pass
            idx += 1
    finally:
        cap.release()
        store["frames_decoded"] = idx
        store["reader_end_perf"] = time.perf_counter()
        try:
            fast_q.put(None)
        except Exception:  # noqa: BLE001
            pass


def _fast_predict(model: Any, frame: np.ndarray, imgsz: int, conf: float) -> Tuple[List[Dict[str, Any]], float]:
    t0 = time.perf_counter()
    res = model.predict(frame, imgsz=int(imgsz), conf=float(conf), verbose=False, device="cpu")[0]
    ms = (time.perf_counter() - t0) * 1000.0
    return _boxes_from_result(res), ms


def _classes_of(boxes: List[Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for b in boxes:
        out[b["class_name"]] = out.get(b["class_name"], 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


# --------------------------------------------------------------------------- #
# Scenario runner
# --------------------------------------------------------------------------- #
def run_scenario(
    video_meta: Dict[str, Any],
    scenario: Dict[str, Any],
    fast_model: Any,
    args: argparse.Namespace,
    fast_cores: List[int],
    slow_cores: List[int],
) -> Dict[str, Any]:
    import multiprocessing as mp
    from multiprocessing import shared_memory

    video_path = Path(video_meta["path"])
    fps = float(video_meta["fps"])
    width, height = int(video_meta["width"]), int(video_meta["height"])
    is_dual = scenario["kind"] == "dual"
    max_frames = int(args.max_frames or 0)
    expected_frames = int(min(video_meta["frame_count"], max_frames) if max_frames > 0 else video_meta["frame_count"])

    store: Dict[str, Any] = {
        "fast_dropped": 0,
        "dropped_frames": [],
        "frames_decoded": 0,
        "reader_start_perf": None,
        "reader_end_perf": None,
    }
    fast_q: "queue.Queue[Optional[Dict[str, Any]]]" = queue.Queue(maxsize=int(args.fast_queue_size))

    # ------------------------------------------------------------------ slow setup
    proc = None
    shm = None
    slot: Optional[Dict[str, Any]] = None
    ctx = None
    result_q = None
    error_q = None
    worker_info: Dict[str, Any] = {}
    worker_ready_ms: Optional[float] = None
    if is_dual:
        ctx = mp.get_context("spawn")
        shm_name = f"dualslot_{os.getpid()}_{int(time.time() * 1000)}"
        shm = shared_memory.SharedMemory(create=True, size=width * height * 3, name=shm_name)
        frame_slot = np.ndarray((height, width, 3), dtype=np.uint8, buffer=shm.buf)
        lock = ctx.Lock()
        seq = ctx.Value("i", 0)
        meta_idx = ctx.Value("i", -1)
        meta_pts = ctx.Value("d", 0.0)
        meta_scene = ctx.Value("d", -1.0)
        meta_reason = ctx.Value("i", 0)
        meta_submitted_wall = ctx.Value("d", 0.0)
        producer_done = ctx.Event()
        result_q = ctx.Queue()
        error_q = ctx.Queue()
        ready = ctx.Event()
        cfg = {
            "shm_name": shm_name,
            "shape": (height, width, 3),
            "weights": args.weights,
            "imgsz": int(args.imgsz),
            "conf": float(args.conf),
            "slow_timeout_s": float(scenario["slow_timeout_s"]),
            "slow_threads": int(args.slow_threads),
            "slow_cores": list(slow_cores),
            "slow_priority": str(args.slow_priority),
            "lock": lock,
            "seq": seq,
            "meta_idx": meta_idx,
            "meta_pts": meta_pts,
            "meta_scene": meta_scene,
            "meta_reason": meta_reason,
            "meta_submitted_wall": meta_submitted_wall,
            "producer_done": producer_done,
            "result_q": result_q,
            "error_q": error_q,
            "ready": ready,
        }
        t_worker = time.perf_counter()
        proc = ctx.Process(target=_slow_worker_main, args=(cfg,), name="slow-worker-process", daemon=True)
        proc.start()
        deadline = time.time() + float(args.worker_start_timeout_s)
        ready_ok = False
        err_text = ""
        while time.time() < deadline:
            if ready.wait(0.2):
                ready_ok = True
                break
            if not proc.is_alive():
                try:
                    err_text = str(error_q.get_nowait())
                except Exception:  # noqa: BLE001
                    err_text = f"exitcode={proc.exitcode}"
                break
        if not ready_ok:
            if proc.is_alive():
                proc.terminate()
                proc.join(2)
            raise RuntimeError(f"slow worker failed to start: {err_text or 'timeout'}")
        worker_ready_ms = round((time.perf_counter() - t_worker) * 1000.0, 1)
        slot = {
            "lock": lock,
            "seq": seq,
            "arr": frame_slot,
            "meta_idx": meta_idx,
            "meta_pts": meta_pts,
            "meta_scene": meta_scene,
            "meta_reason": meta_reason,
            "meta_submitted_wall": meta_submitted_wall,
            "submit_copy_ms": [],
            "rejected_busy": 0,
            "submitted": 0,
            "triggers": 0,
            "submission_log": [],
        }
        worker_info = {
            "isolation": "separate spawn worker process, dedicated thread '%s'" % SLOW_THREAD_NAME,
            "slow_cores": list(slow_cores),
            "slow_threads": int(args.slow_threads),
            "worker_ready_ms": worker_ready_ms,
            "process_pid": proc.pid,
            "priority_class": None,
            "priority_requested": str(args.slow_priority),
        }

    def drain_results(raw_results: List[Dict[str, Any]]) -> int:
        n = 0
        if result_q is None:
            return 0
        while True:
            try:
                r = result_q.get_nowait()
            except Exception:  # noqa: BLE001 - queue.Empty / pipe closed
                break
            raw_results.append(r)
            n += 1
        return n

    def submit_slow(frame: np.ndarray, frame_idx: int, pts: float, flags: int, scene_diff: Optional[float]) -> None:
        assert slot is not None
        slot["triggers"] += 1
        t0 = time.perf_counter()
        got = slot["lock"].acquire(False)
        if not got:
            slot["rejected_busy"] += 1
            return
        try:
            np.copyto(slot["arr"], frame)
            slot["meta_idx"].value = int(frame_idx)
            slot["meta_pts"].value = float(pts)
            slot["meta_scene"].value = float(scene_diff) if scene_diff is not None else -1.0
            slot["meta_reason"].value = int(flags)
            slot["meta_submitted_wall"].value = float(time.time())
            new_seq = int(slot["seq"].value) + 1
            slot["seq"].value = new_seq
            slot["submitted"] += 1
            slot["submission_log"].append(
                {
                    "seq": new_seq,
                    "frame_idx": int(frame_idx),
                    "pts_s": _r(pts, 3),
                    "reason": _reason_text(flags),
                    "scene_diff": _r(scene_diff, 2) if scene_diff is not None else None,
                }
            )
        finally:
            slot["lock"].release()
        slot["submit_copy_ms"].append((time.perf_counter() - t0) * 1000.0)

    # ------------------------------------------------------------------ run
    sys_cpu_before = _safe_cpu_percent()
    reader = threading.Thread(
        target=_fast_reader,
        args=(video_path, fast_q, store, max_frames),
        name="fast-reader",
        daemon=True,
    )
    reader.start()

    raw_results: List[Dict[str, Any]] = []
    fast_per_frame: List[Dict[str, Any]] = []
    fast_by_frame: Dict[int, Dict[str, Any]] = {}
    detect_ms_list: List[float] = []
    queue_wait_list: List[float] = []
    total_detections = 0
    frames_with_det = 0
    max_queue_depth = 0
    fast_first_start_perf: Optional[float] = None
    fast_end_perf: Optional[float] = None
    fast_end_wall: Optional[float] = None
    prev_gray: Optional[np.ndarray] = None
    last_scene_trigger_pts: Optional[float] = None
    last_interval_tick = -1
    interval_s = scenario.get("interval_s")
    scene_thr = scenario.get("scene_threshold")
    scene_min_gap = float(scenario.get("scene_min_gap_s") or 0.5)

    while True:
        try:
            item = fast_q.get(timeout=5.0)
        except queue.Empty:
            if not reader.is_alive() and fast_q.empty():
                break
            continue
        if item is None:
            break
        frame = item["frame"]
        idx = int(item["frame_idx"])
        pts = float(item["pts_s"])
        t_start = time.perf_counter()
        if fast_first_start_perf is None:
            fast_first_start_perf = t_start
        queue_wait_ms = (t_start - float(item["arrived_perf"])) * 1000.0
        boxes, detect_ms = _fast_predict(fast_model, frame, args.imgsz, args.conf)
        t_done = time.perf_counter()
        fast_end_perf = t_done
        fast_end_wall = time.time()
        n_boxes = len(boxes)
        classes = _classes_of(boxes)
        total_detections += n_boxes
        if n_boxes:
            frames_with_det += 1
        detect_ms_list.append(detect_ms)
        queue_wait_list.append(queue_wait_ms)
        rec = {
            "frame_idx": idx,
            "pts_s": _r(pts, 3),
            "detect_ms": _r(detect_ms, 2),
            "queue_wait_ms": _r(queue_wait_ms, 2),
            "box_count": n_boxes,
            "classes": classes,
        }
        fast_per_frame.append(rec)
        fast_by_frame[idx] = {
            "frame_idx": idx,
            "pts_s": _r(pts, 3),
            "box_count": n_boxes,
            "classes": classes,
            "boxes": boxes,
            "detect_ms": _r(detect_ms, 2),
        }
        # ---- trigger decision (cheap, computed on fast path) ----------------
        gray = _scene_gray(frame)
        scene_diff: Optional[float] = None
        flags = 0
        if prev_gray is not None:
            scene_diff = float(np.mean(np.abs(gray - prev_gray)))
        prev_gray = gray
        if is_dual:
            if scene_thr is not None and scene_diff is not None and scene_diff >= float(scene_thr):
                if last_scene_trigger_pts is None or (pts - last_scene_trigger_pts) >= scene_min_gap - 1e-9:
                    flags |= 2
                    last_scene_trigger_pts = pts
            if interval_s:
                tick = int((pts + 0.5 / fps + 1e-6) // float(interval_s))
                if tick > last_interval_tick:
                    flags |= 1
                    last_interval_tick = tick
            if flags:
                submit_slow(frame, idx, pts, flags, scene_diff)
        drain_results(raw_results)
        try:
            qsize = fast_q.qsize()
            if qsize > max_queue_depth:
                max_queue_depth = qsize
        except Exception:  # noqa: BLE001
            pass

    # Fast loop is over. Only NOW do we touch the slow worker for shutdown.
    reader.join(timeout=2.0)
    reader_alive_at_end = reader.is_alive()
    slow_worker_alive_at_fast_end: Optional[bool] = None
    join_ms: Optional[float] = None
    worker_shutdown_timed_out = False
    if is_dual and proc is not None:
        assert slot is not None and result_q is not None
        slow_worker_alive_at_fast_end = bool(proc.is_alive())
        producer_done.set()
        jt0 = time.perf_counter()
        deadline = time.time() + float(args.worker_join_timeout_s)
        while proc.is_alive() and time.time() < deadline:
            drain_results(raw_results)
            time.sleep(0.01)
        if proc.is_alive():
            worker_shutdown_timed_out = True
            proc.terminate()
            proc.join(2)
        else:
            proc.join(1.0)
        join_ms = round((time.perf_counter() - jt0) * 1000.0, 1)
        # drain whatever is left after the worker is gone
        for _ in range(5):
            if drain_results(raw_results) == 0:
                break
            time.sleep(0.02)
        try:
            result_q.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            error_q.close()
        except Exception:  # noqa: BLE001
            pass
    sys_cpu_after = _safe_cpu_percent()

    # ------------------------------------------------------------------ fast summary
    frames_decoded = int(store["frames_decoded"])
    frames_processed = len(fast_per_frame)
    frames_dropped = int(store["fast_dropped"])
    run_wall_s = float((fast_end_perf or time.perf_counter()) - (store["reader_start_perf"] or time.perf_counter()))
    active_s = float((fast_end_perf or time.perf_counter()) - (fast_first_start_perf or fast_end_perf or time.perf_counter()))
    fast_fps = frames_processed / run_wall_s if run_wall_s > 0 else 0.0
    fast_fps_active = frames_processed / active_s if active_s > 0 else 0.0
    fast_summary = {
        "model": "COCO-s / yolo11s proxy; imgsz=%d, conf=%s, device=cpu" % (args.imgsz, args.conf),
        "frames_decoded": frames_decoded,
        "frames_processed": frames_processed,
        "frames_dropped": frames_dropped,
        "drop_rate": round(frames_dropped / frames_decoded, 4) if frames_decoded else 0.0,
        "dropped_frame_indices": list(store["dropped_frames"]),
        "fast_fps": round(fast_fps, 3),
        "fast_fps_active_span": round(fast_fps_active, 3),
        "fast_run_wall_s": round(run_wall_s, 4),
        "fast_active_span_s": round(active_s, 4),
        "detect_ms": _stats(detect_ms_list),
        "queue_wait_ms": _stats(queue_wait_list),
        "fast_queue_max_depth": max_queue_depth,
        "total_detections": total_detections,
        "frames_with_detections": frames_with_det,
        "all_frames_processed": frames_processed == frames_decoded,
        "processed_over_source_frames_ratio": round(frames_processed / expected_frames, 4) if expected_frames else None,
        "per_frame_detections": fast_per_frame,
    }

    # ------------------------------------------------------------------ slow summary
    slow_summary: Optional[Dict[str, Any]] = None
    slow_evidence: List[Dict[str, Any]] = []
    if is_dual:
        assert slot is not None
        by_seq: Dict[int, Dict[str, Any]] = {}
        for r in raw_results:
            if isinstance(r, dict) and r.get("kind") == "slow_result":
                by_seq[int(r["job_seq"])] = r
        results = [by_seq[k] for k in sorted(by_seq)]
        if results:
            worker_info["priority_class"] = results[0].get("worker_priority")
        submitted = int(slot["submitted"])
        triggers = int(slot["triggers"])
        rejected_busy = int(slot["rejected_busy"])
        processed = len(results)
        completed = [r for r in results if r.get("status") == "completed"]
        timeouts = [r for r in results if r.get("status") == "timeout"]
        failed = [r for r in results if r.get("status") not in ("completed", "timeout")]
        dropped = submitted - processed
        submission_map = {int(j["seq"]): j for j in slot["submission_log"]}
        processed_seqs = set(by_seq.keys())
        dropped_jobs = [j for j in slot["submission_log"] if int(j["seq"]) not in processed_seqs]
        if worker_shutdown_timed_out:
            # worker did not drain; anything unprocessed is counted below.
            pass
        completed_pts = sorted(float(r["pts_s"]) for r in completed)
        duration_s = frames_decoded / fps if fps else float(video_meta["duration_s"])
        cov_interval = float(scenario.get("interval_s") or 1.0)
        n_ticks = max(1, int(round(duration_s / cov_interval)))
        ticks = [i * cov_interval for i in range(n_ticks)]
        tol = cov_interval / 2.0
        covered_ticks = [t for t in ticks if any(abs(p - t) <= tol + 1e-6 for p in completed_pts)]
        uncovered_ticks = [t for t in ticks if not any(abs(p - t) <= tol + 1e-6 for p in completed_pts)]
        # union of forward windows [pts, pts + interval), clipped to [0, duration]
        windows = sorted(
            (max(0.0, p), min(duration_s, p + cov_interval)) for p in completed_pts if p < duration_s
        )
        merged_len = 0.0
        cur_s: Optional[float] = None
        cur_e: Optional[float] = None
        for ws, we in windows:
            if ws >= we:
                continue
            if cur_s is None:
                cur_s, cur_e = ws, we
            elif ws <= (cur_e or 0.0) + 1e-9:
                cur_e = max(cur_e or 0.0, we)
            else:
                merged_len += (cur_e or 0.0) - cur_s
                cur_s, cur_e = ws, we
        if cur_s is not None and cur_e is not None:
            merged_len += cur_e - cur_s
        # gaps between completed pts, including start/end boundaries
        pts_with_edges = sorted([0.0, duration_s] + [p for p in completed_pts if 0.0 <= p <= duration_s])
        gaps = [pts_with_edges[i + 1] - pts_with_edges[i] for i in range(len(pts_with_edges) - 1)]
        max_gap = max(gaps) if gaps else duration_s
        tile_totals = {name: 0 for name in TILE_NAMES}
        for r in completed:
            for name, cnt in (r.get("tile_detections") or {}).items():
                tile_totals[name] = tile_totals.get(name, 0) + int(cnt)
        finished_after_fast_end = 0
        if fast_end_wall is not None:
            finished_after_fast_end = sum(1 for r in results if float(r.get("worker_finished_wall", 0.0)) > fast_end_wall)
        queue_wait_ms_vals = [
            max(0.0, (float(r["worker_started_wall"]) - float(r["submitted_wall"])) * 1000.0) for r in results
        ]
        slow_detect_completed = [float(r["slow_detect_ms"]) for r in completed]
        slow_total_completed = [
            max(0.0, (float(r["worker_finished_wall"]) - float(r["worker_started_wall"])) * 1000.0) for r in completed
        ]
        non_completed = [r for r in results if r.get("status") != "completed"]
        slow_summary = {
            "isolation": worker_info,
            "submitted": submitted,
            "triggers": triggers,
            "submit_rejected_busy": rejected_busy,
            "processed_by_worker": processed,
            "completed": len(completed),
            "timeout": len(timeouts),
            "failed": len(failed),
            "dropped_superseded": dropped,
            "dropped_jobs": dropped_jobs,
            "completed_ratio_of_submitted": round(len(completed) / submitted, 4) if submitted else None,
            "worker_processed_ratio_of_submitted": round(processed / submitted, 4) if submitted else None,
            "invariant_submitted_eq_processed_plus_dropped": submitted == processed + dropped,
            "invariant_processed_eq_completed_plus_timeout_plus_failed": processed == len(completed) + len(timeouts) + len(failed),
            "coverage": {
                "definition": {
                    "source_duration_s": round(duration_s, 3),
                    "interval_s": cov_interval,
                    "expected_ticks": n_ticks,
                    "tick_tolerance_s": round(tol, 3),
                    "tick_coverage": "tick t covered iff any completed slow job at pts within +/- interval/2 of t",
                    "union_window_coverage": "union of [pts, pts+interval) clipped to [0,duration] divided by duration",
                    "max_gap_s": "largest gap between consecutive completed slow pts including 0 and duration boundaries",
                },
                "covered_ticks": len(covered_ticks),
                "uncovered_ticks_s": [round(t, 3) for t in uncovered_ticks],
                "source_time_coverage_ratio": round(len(covered_ticks) / n_ticks, 4) if n_ticks else 0.0,
                "union_window_coverage_ratio": round(merged_len / duration_s, 4) if duration_s else 0.0,
                "max_gap_s": round(max_gap, 3),
                "completed_pts_s": [round(p, 3) for p in completed_pts],
            },
            "slow_detect_ms_completed": _stats(slow_detect_completed),
            "slow_worker_total_ms_completed": _stats(slow_total_completed),
            "queue_wait_ms_all": _stats(queue_wait_ms_vals),
            "submit_copy_ms": _stats(slot["submit_copy_ms"]),
            "tile_detection_totals_completed": tile_totals,
            "fallback_events": len(non_completed),
            "fallback_policy": "non-completed slow job (timeout/failed) => use fast same-frame result",
            "slow_worker_alive_at_fast_end": slow_worker_alive_at_fast_end,
            "slow_jobs_finished_after_fast_end": finished_after_fast_end,
            "slow_shutdown_join_ms": join_ms,
            "slow_shutdown_timed_out": bool(worker_shutdown_timed_out),
            "fast_waited_on_slow": False,
            "fast_join_after_loop_only": True,
            "reader_alive_at_end": bool(reader_alive_at_end),
        }

        # ---------------- evidence chain (one record per worker-processed job)
        for r in results:
            seq = int(r["job_seq"])
            idx = int(r["frame_idx"])
            pts = float(r["pts_s"])
            sub = submission_map.get(seq, {})
            fb = fast_by_frame.get(idx)
            fast_ev = (
                {
                    "available": True,
                    "frame_idx": idx,
                    "pts_s": _r(pts, 3),
                    "box_count": fb["box_count"],
                    "classes": fb["classes"],
                    "boxes": fb["boxes"],
                    "detect_ms": fb["detect_ms"],
                }
                if fb is not None
                else {"available": False, "frame_idx": idx, "pts_s": _r(pts, 3)}
            )
            status = r.get("status", "failed")
            fallback = None
            if status != "completed":
                fallback = {
                    "policy": "fast_only_same_frame",
                    "trigger": status,
                    "fast_same_frame_result": fast_ev,
                }
            ev = {
                "job_seq": seq,
                "trigger": {
                    "frame_idx": idx,
                    "pts_s": _r(pts, 3),
                    "reason": sub.get("reason", r.get("reason")),
                    "scene_change_diff": sub.get("scene_diff"),
                    "submitted_wall": _r(float(r.get("submitted_wall", 0.0)), 3),
                },
                "frame": {
                    "frame_idx": idx,
                    "pts_s": _r(pts, 3),
                    "shape_hwc": [height, width, 3],
                    "tile_layout": "full + 2x2 crops; overlap=10% of min(H,W); sequential",
                },
                "status": status,
                "excluded_from_slow_coverage": status != "completed",
                "worker": {
                    "pid": r.get("worker_pid"),
                    "thread_name": r.get("worker_thread_name"),
                    "cpu_affinity": r.get("worker_affinity"),
                    "torch_num_threads": r.get("worker_torch_threads"),
                    "started_wall": _r(float(r.get("worker_started_wall", 0.0)), 3),
                    "finished_wall": _r(float(r.get("worker_finished_wall", 0.0)), 3),
                    "slow_detect_ms": r.get("slow_detect_ms"),
                    "per_tile_ms": r.get("per_tile_ms"),
                    "tile_status": r.get("tile_status"),
                    "tiles_attempted": r.get("tiles_attempted"),
                    "timeout_budget_ms": r.get("timeout_budget_ms"),
                },
                "queue": {
                    "submitted_seq": seq,
                    "superseded_gap_before_this_job": r.get("superseded_gap"),
                    "queue_wait_ms": _r(max(0.0, (float(r.get("worker_started_wall", 0.0)) - float(r.get("submitted_wall", 0.0))) * 1000.0), 2),
                    "worker_frame_copy_ms": _r(float(r.get("frame_copy_ms", 0.0)), 2),
                },
                "tile_detections": r.get("tile_detections"),
                "detections_count_raw": r.get("detections_count_raw"),
                "union_nms50_count": r.get("union_nms50_count"),
                "boxes": r.get("boxes") if status == "completed" else [],
                "partial_boxes": r.get("partial_boxes") if status != "completed" else [],
                "provenance": {
                    "detector": "COCO-s (yolo11s) proxy",
                    "weights": args.weights,
                    "imgsz": int(args.imgsz),
                    "conf": float(args.conf),
                    "device": "cpu",
                    "box_coordinate_space": "original video frame pixels [x1,y1,x2,y2]",
                    "tiles": [
                        {"source_tile": "full", "tile_index": 0, "tile_origin_xy": [0, 0], "tile_size_wh": [width, height]},
                        {"source_tile": "tile_r0c0", "tile_index": 1, "tile_origin_xy": [0, 0]},
                        {"source_tile": "tile_r0c1", "tile_index": 2, "tile_origin_xy": [width // 2 - int(round(0.10 * min(height, width))), 0]},
                        {"source_tile": "tile_r1c0", "tile_index": 3, "tile_origin_xy": [0, height // 2 - int(round(0.10 * min(height, width)))]},
                        {"source_tile": "tile_r1c1", "tile_index": 4, "tile_origin_xy": [width // 2 - int(round(0.10 * min(height, width))), height // 2 - int(round(0.10 * min(height, width)))]},
                    ],
                    "union_nms50": "class-agnostic greedy IoU 0.5 on all raw boxes; for union count only",
                },
                "fast_same_frame": fast_ev,
                "fallback": fallback,
            }
            slow_evidence.append(ev)

    run = {
        "video": video_meta["path"],
        "video_key": video_meta["video_key"],
        "video_meta": {
            "fps": fps,
            "frame_count": int(video_meta["frame_count"]),
            "decoded_frames_this_run": frames_decoded,
            "duration_s": round(frames_decoded / fps, 3) if fps else 0.0,
            "width": width,
            "height": height,
        },
        "scenario": scenario["name"],
        "scenario_kind": scenario["kind"],
        "scenario_config": {
            k: v
            for k, v in scenario.items()
            if k not in ("name", "kind")
        },
        "system_cpu_percent_before": sys_cpu_before,
        "system_cpu_percent_after": sys_cpu_after,
        "fast_end_wall": _r(fast_end_wall, 3) if fast_end_wall is not None else None,
        "fast": fast_summary,
        "slow": slow_summary,
        "slow_evidence": slow_evidence,
        "comparison_vs_fast_only": None,
    }

    # ------------------------------------------------------------------ cleanup
    if shm is not None:
        try:
            slot["arr"] = None  # drop numpy view so buffer can be closed
            del frame_slot
            gc.collect()
        except Exception:  # noqa: BLE001
            pass
        try:
            shm.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            shm.unlink()
        except Exception:  # noqa: BLE001
            pass
    return run


def _safe_cpu_percent() -> Optional[float]:
    try:
        return round(float(psutil.cpu_percent(interval=0.2)), 1)
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------- #
# Comparison / summary / markdown
# --------------------------------------------------------------------------- #
def compare_runs(base: Dict[str, Any], other: Dict[str, Any]) -> Dict[str, Any]:
    b, o = base["fast"], other["fast"]
    fps_ratio = o["fast_fps"] / b["fast_fps"] if b["fast_fps"] > 0 else None
    p50_b = b["detect_ms"].get("p50_ms")
    p50_o = o["detect_ms"].get("p50_ms")
    criteria = {
        "other_processed_all_source_frames": bool(o["all_frames_processed"]),
        "other_fps_ge_1": bool(o["fast_fps"] >= 1.0),
        "other_fps_ge_90pct_baseline": bool(o["fast_fps"] >= 0.90 * b["fast_fps"]),
        "other_processed_frames_ge_baseline": bool(o["frames_processed"] >= b["frames_processed"]),
        "other_drop_rate_le_baseline_plus_1pp": bool(o["drop_rate"] <= b["drop_rate"] + 0.01),
    }
    return {
        "baseline_scenario": base["scenario"],
        "other_scenario": other["scenario"],
        "fast_fps_baseline": b["fast_fps"],
        "fast_fps_other": o["fast_fps"],
        "fast_fps_delta": round(o["fast_fps"] - b["fast_fps"], 3),
        "fast_fps_ratio_other_over_baseline": round(fps_ratio, 4) if fps_ratio is not None else None,
        "frames_processed_baseline": b["frames_processed"],
        "frames_processed_other": o["frames_processed"],
        "frames_dropped_baseline": b["frames_dropped"],
        "frames_dropped_other": o["frames_dropped"],
        "drop_rate_baseline": b["drop_rate"],
        "drop_rate_other": o["drop_rate"],
        "detect_p50_ms_baseline": p50_b,
        "detect_p50_ms_other": p50_o,
        "detect_p50_ms_delta": round(p50_o - p50_b, 2) if p50_b is not None and p50_o is not None else None,
        "criteria": criteria,
        "verdict_no_material_degradation": all(criteria.values()),
        "note": "prototype thresholds only (FPS>=1, FPS>=90% of fast-only, processed not lower, drop no worse than +1pp); not acceptance/accuracy",
    }


def build_summary(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    fast_only = [r for r in runs if r["scenario"] == "fast_only"]
    dual = [r for r in runs if r["scenario"] == "dual_async"]
    by_key = {(r["video_key"], r["scenario"]): r for r in runs}
    out: Dict[str, Any] = {
        "n_runs": len(runs),
        "videos": sorted({r["video_key"] for r in runs}),
        "all_runs_fast_fps_ge_1": all(r["fast"]["fast_fps"] >= 1.0 for r in runs),
        "fast_only": {},
        "dual_async": {},
        "stress": {},
    }
    for r in fast_only:
        f = r["fast"]
        out["fast_only"][r["video_key"]] = {
            "frames_processed": f["frames_processed"],
            "frames_decoded": f["frames_decoded"],
            "frames_dropped": f["frames_dropped"],
            "drop_rate": f["drop_rate"],
            "fast_fps": f["fast_fps"],
            "detect_p50_ms": f["detect_ms"].get("p50_ms"),
        }
    for r in dual:
        f, s = r["fast"], r["slow"]
        out["dual_async"][r["video_key"]] = {
            "frames_processed": f["frames_processed"],
            "frames_decoded": f["frames_decoded"],
            "frames_dropped": f["frames_dropped"],
            "drop_rate": f["drop_rate"],
            "fast_fps": f["fast_fps"],
            "detect_p50_ms": f["detect_ms"].get("p50_ms"),
            "slow_submitted": s["submitted"],
            "slow_completed": s["completed"],
            "slow_timeout": s["timeout"],
            "slow_failed": s["failed"],
            "slow_dropped_superseded": s["dropped_superseded"],
            "slow_source_time_coverage_ratio": s["coverage"]["source_time_coverage_ratio"],
            "slow_union_window_coverage_ratio": s["coverage"]["union_window_coverage_ratio"],
            "slow_detect_p50_ms": s["slow_detect_ms_completed"].get("p50_ms"),
            "slow_worker_alive_at_fast_end": s["slow_worker_alive_at_fast_end"],
            "slow_jobs_finished_after_fast_end": s["slow_jobs_finished_after_fast_end"],
        }
    for r in runs:
        if r["scenario"] not in ("fast_only", "dual_async"):
            f, s = r["fast"], r["slow"] or {}
            out["stress"][f"{r['video_key']}::{r['scenario']}"] = {
                "fast_fps": f["fast_fps"],
                "fast_processed": f["frames_processed"],
                "fast_dropped": f["frames_dropped"],
                "slow_submitted": s.get("submitted"),
                "slow_completed": s.get("completed"),
                "slow_timeout": s.get("timeout"),
                "slow_dropped_superseded": s.get("dropped_superseded"),
                "fallback_events": s.get("fallback_events"),
                "source_time_coverage_ratio": (s.get("coverage") or {}).get("source_time_coverage_ratio"),
                "verdict_no_material_degradation": (r.get("comparison_vs_fast_only") or {}).get("verdict_no_material_degradation"),
            }
    out["all_dual_async_no_material_degradation"] = all(
        (r.get("comparison_vs_fast_only") or {}).get("verdict_no_material_degradation") for r in dual
    )
    out["all_dual_async_fast_fps_ge_1"] = all(r["fast"]["fast_fps"] >= 1.0 for r in dual)
    return out


def _f(x: Any, nd: int = 2) -> str:
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return f"{float(x):.{nd}f}"
    return str(x)


def _pct(x: Any, nd: int = 1) -> str:
    if x is None:
        return "n/a"
    return f"{100.0 * float(x):.{nd}f}%"


def build_markdown(payload: Dict[str, Any]) -> str:
    env = payload["environment"]
    cfg = payload["config"]
    videos = payload["videos"]
    runs = payload["runs"]
    summary = payload["summary"]
    lines: List[str] = []
    A = lines.append

    A("# 快慢双路异步原型实测（dual-path async prototype）")
    A("")
    A(f"- 生成时间：{payload['generated_at']}；脚本：`scripts/dual_path_async_prototype.py`；原始数据：`reports/fusion/dual_path_async_prototype.json`。")
    A("- **定位：原型 / 影子基准，不是默认 streaming runtime，不是精度、验收或默认配置结论。** 检测器仅用 COCO-s（yolo11s）作 proxy；本脚本只测检测/调度时序与证据链，不改默认/benchmark/blind，不做 accuracy 声称。")
    A(f"- 真实数据：{len(videos)} 段 `data/web_video/*.mp4` 项目真实视频，各 12.0s / 120 帧 / 10 fps / 1024×768（原生时间戳节奏实时喂帧）；每段都跑 `fast_only` 基线与 `dual_async`，并在 `{payload['config']['stress_video']}` 上追加 burst 压力与 timeout 注入两个调度压力场景。")
    A(f"- 运行环境：CPU only（torch {env['torch']} CPU build，CUDA available={env['torch_cuda_available']}），{env['logical_cpus']} 逻辑核；默认调度隔离 = 全核 {cfg['fast']['cores']} 时间共享，快路 {cfg['fast']['threads']} torch 线程 + 进程优先级 `{cfg['fast']['priority_requested']}`（class {cfg['fast']['priority_class']}，HIGH），慢路 worker {cfg['slow']['threads']} torch 线程 + 优先级 `{cfg['slow']['priority_requested']}`（class {cfg['slow']['priority_class'] if cfg['slow'].get('priority_class') is not None else 'below_normal/best-effort'}，低于快路，best-effort）。同机运行采样 CPU {env.get('system_cpu_percent_before')}% → {env.get('system_cpu_percent_after')}%。")
    A("")

    # ---- headline numbers
    A("## 0. 一眼结果（实测）")
    A("")
    for v in videos:
        key = v["video_key"]
        fo = summary["fast_only"].get(key)
        du = summary["dual_async"].get(key)
        if fo and du:
            A(
                f"- **{key}**（{v['duration_s']}s/{v['frame_count']}帧）：fast-only 处理 {fo['frames_processed']}/{fo['frames_decoded']}、drop {fo['frames_dropped']}、{_f(fo['fast_fps'])} FPS；dual-async 快路处理 {du['frames_processed']}/{du['frames_decoded']}、drop {du['frames_dropped']}、{_f(du['fast_fps'])} FPS（Δ {_f(du['fast_fps'] - fo['fast_fps'], 2)}）；慢路提交 {du['slow_submitted']} / 完成 {du['slow_completed']} / 超时 {du['slow_timeout']} / 失败 {du['slow_failed']} / 被覆盖丢 {du['slow_dropped_superseded']}，源时间覆盖率 {_pct(du['slow_source_time_coverage_ratio'])}（union 窗口 {_pct(du['slow_union_window_coverage_ratio'])}），慢路 detect p50 {_f(du['slow_detect_p50_ms'])} ms。"
            )
    st = summary.get("stress", {})
    for sk, sv in st.items():
        A(
            f"- **{sk}**：快路 {sv['fast_processed']} 帧 / drop {sv['fast_dropped']} / {_f(sv['fast_fps'])} FPS；慢路提交 {sv['slow_submitted']}、完成 {sv['slow_completed']}、超时 {sv['slow_timeout']}、被覆盖丢 {sv['slow_dropped_superseded']}、回退 {sv['fallback_events']}、源时间覆盖率 {_pct(sv['source_time_coverage_ratio'])}；快路无实质退化判定={_f(sv['verdict_no_material_degradation'])}。"
        )
    A(
        f"- 汇总：全部 {summary['n_runs']} 个场景快路 FPS≥1 = **{_f(summary['all_runs_fast_fps_ge_1'])}**；`dual_async` 三视频快路无实质退化 = **{_f(summary['all_dual_async_no_material_degradation'])}**。判定阈值是原型自定（见 §2），不是验收。"
    )
    A("")

    # ---- config
    A("## 1. 配置与设计（原型）")
    A("")
    A(f"- 检测器：`{env['weights']}`（sha256 `{env['weights_sha256'][:16]}…`），COCO-s / yolo11s，`imgsz={cfg['imgsz']}`，`conf={cfg['conf']}`，device=cpu；快路每帧 1 次 predict；慢路每关键帧顺序 predict 5 次（full + 2×2 切块，切块重叠 10% of min(H,W)，切块框映射回原图坐标）。")
    A(f"- 读帧：reader 线程按源视频 FPS/PTS 实时释放帧（10fps/100ms），写入有界 fast inbox（容量 {cfg['fast']['queue_size']}，满则丢最旧，latest-wins）；快路主线程逐帧检测。该实时节奏模拟是为了得到有意义的 fast drop/FPS；不是直接读文件尽量快，也不是项目默认 runtime 的整条链。")
    A("- 慢路触发：关键帧 = 每 1.0s（按源 PTS tick）+ 场景变化（快路顺带算 64×48 灰度平均绝对差，阈值 6.0/255，最小间隔 0.5s 去抖）；两种条件可同时命中，记为 `interval+scene_change`。每段视频的慢路配置见各 run 的 `scenario_config`。")
    A("- 慢路调度：最新帧队列容量 1（共享内存槽 + 非阻塞锁 acquire(False)）；worker 正在算时新关键帧覆盖未取走的旧槽，旧任务记为 `dropped_superseded`。慢路带 `slow_timeout_s` 预算，在 tile 之间检查；超时/失败不产生 completed，回退用**同帧快路结果**（证据里带 `fallback`）。")
    A(f"- 隔离设计：快路 = 主进程主线程（+ reader 线程），{cfg['fast']['threads']} torch 线程，进程优先级 `{cfg['fast']['priority_requested']}`（HIGH，class={cfg['fast']['priority_class']}）；慢路 = 独立 **spawn worker 进程**（PID 见各 run，{cfg['slow']['threads']} torch 线程，优先级 `{cfg['slow']['priority_requested']}`，BELOW_NORMAL best-effort），进程内再起专用线程 `{SLOW_THREAD_NAME}` 单线程循环持有独立 YOLO 实例。默认两者都可用全部 CPU 核（{cfg['fast']['cores']}），靠 **进程优先级 + 独立进程/线程池** 隔离：快路高优先级线程可抢占慢路，慢路只吃快路剩余算力；**不是**同进程线程共享模型/线程池。快路只做一次非阻塞共享内存 memcpy 发布关键帧（锁忙则跳过并计 `submit_rejected_busy`），从不等待慢路结果；`producer_done` + join 只在快路循环结束后发生，且不计入 fast FPS。")
    A("- 证据链：每个 worker 处理过的慢路 job 在 JSON `slow_evidence` 中有：`frame_idx` / `pts_s` / 触发原因与 scene_diff / 每 tile 检测数与耗时 / 全部框（原图坐标 + `source_tile` / tile origin / tile 大小 provenance）/ 并集 NMS50 框数 / worker 时间戳与 detect 耗时 / 排队等待 / **同帧快路结果（框、类别、数量、detect ms）**；非 completed 的 job 带回退记录。")
    A("")
    A("视频：")
    A("")
    A("| 视频 | fps | 帧数 | 时长 s | 分辨率 |")
    A("|---|---:|---:|---:|---|")
    for v in videos:
        A(f"| {v['filename']} | {v['fps']} | {v['frame_count']} | {v['duration_s']} | {v['width']}×{v['height']} |")
    A("")

    # ---- fast table
    A("## 2. 快路实测（fast path）")
    A("")
    A("`fast_fps = fast_processed / (reader_start → 最后一帧快路检测结束)`；`fast_fps_active_span` 为第一帧快路开始→最后一帧结束；drop 由 reader 入队时被挤出的帧计数。")
    A("")
    A("| 视频 | 场景 | 解码帧 | 快路处理 | 快路丢帧(丢率) | fast FPS | 活跃span FPS | detect p50/p95/max ms | 队列等待 p95 ms | ≥1FPS |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in runs:
        f = r["fast"]
        A(
            f"| {r['video_key']} | {r['scenario']} | {f['frames_decoded']} | {f['frames_processed']} | {f['frames_dropped']} ({_pct(f['drop_rate'])}) | {_f(f['fast_fps'])} | {_f(f['fast_fps_active_span'])} | {_f(f['detect_ms'].get('p50_ms'))} / {_f(f['detect_ms'].get('p95_ms'))} / {_f(f['detect_ms'].get('max_ms'))} | {_f(f['queue_wait_ms'].get('p95_ms'))} | {_f(f['fast_fps'] >= 1.0)} |"
        )
    A("")
    fo_p50 = [v["detect_p50_ms"] for v in summary["fast_only"].values() if v.get("detect_p50_ms") is not None]
    du_p50 = [v["detect_p50_ms"] for v in summary["dual_async"].values() if v.get("detect_p50_ms") is not None]
    p50_deltas = [
        r["comparison_vs_fast_only"]["detect_p50_ms_delta"]
        for r in runs
        if r.get("comparison_vs_fast_only") and r["scenario"] == "dual_async" and r["comparison_vs_fast_only"].get("detect_p50_ms_delta") is not None
    ]
    A(f"- 说明：本原型的快路只含解码/读帧 + COCO-s@640 检测（不含 tracker、rules、gateway、sensor/VLM、输出等整链开销）；本机 fast-only detect p50 约 {_f(min(fo_p50) if fo_p50 else None, 1)}–{_f(max(fo_p50) if fo_p50 else None, 1)} ms，dual_async 下约 {_f(min(du_p50) if du_p50 else None, 1)}–{_f(max(du_p50) if du_p50 else None, 1)} ms（增加 {_f(min(p50_deltas) if p50_deltas else None, 1)}–{_f(max(p50_deltas) if p50_deltas else None, 1)} ms；慢路并发占用剩余算力/内存带宽的代价），都低于 10fps 到达间隔 100ms，因此实测 120/120 帧、drop 0、快路 FPS 约 10.0（见上表）。之前 r724 整链影子 benchmark 的 COCO-s@640 `~9.3 FPS / drop ~6–7%`（90 帧）包含整条 streaming 链与别的负载/设置，这里不是同一个测量口径，不能直接对比或声称复现了那个数字；这里更快的快路正是本原型真实测到的结果。")
    A("")

    # ---- comparison table
    A("## 3. 同视频对比：fast-only 基线 vs 双路异步（以及压力场景）")
    A("")
    A("| 视频 | 对照场景 | FPS 基线→对照 (Δ) | 处理帧 基线→对照 | 丢帧 基线→对照 | detect p50 基线→对照 (ms) | 处理全帧 | ≥1FPS | FPS≥90%基线 | 丢帧不差于基线+1pp | 判定 |")
    A("|---|---|---:|---:|---:|---:|---|---|---|---|---|")
    for r in runs:
        c = r.get("comparison_vs_fast_only")
        if not c:
            continue
        cr = c["criteria"]
        A(
            f"| {r['video_key']} | {c['other_scenario']}（vs {c['baseline_scenario']}） | {_f(c['fast_fps_baseline'])}→{_f(c['fast_fps_other'])} ({c['fast_fps_delta']:+.2f}) | {c['frames_processed_baseline']}→{c['frames_processed_other']} | {c['frames_dropped_baseline']}→{c['frames_dropped_other']} | {_f(c['detect_p50_ms_baseline'])}→{_f(c['detect_p50_ms_other'])} ({c['detect_p50_ms_delta']:+.2f}) | {_f(cr['other_processed_all_source_frames'])} | {_f(cr['other_fps_ge_1'])} | {_f(cr['other_fps_ge_90pct_baseline'])} | {_f(cr['other_drop_rate_le_baseline_plus_1pp'])} | **{_f(c['verdict_no_material_degradation'])}** |"
        )
    A("")
    A("- 判定是原型预算阈值：处理全部源帧、FPS≥1、FPS≥90% 同视频 fast-only、处理帧数不低于基线、丢率不高于基线+1pp。它只说明本机本原型在实时 10fps 喂帧下双路没有拖慢快路；**不是**验收、也不是跨机器/跨负载的 SLA 承诺。")
    A("- **判定不含 detect p50**：dual_async 的逐帧 detect p50 实测由基线约 42–49 ms 升到约 57–59 ms（+8–16 ms，约 +17–38%，见上表）；即快路吞吐/FPS/丢帧/处理帧数未退化，但单帧检测延迟有约 8–16ms 的并发代价，仍远低于 100ms 帧预算、不导致丢帧。如实列出，不把 p50 退步隐藏。")
    A("")

    # ---- slow table
    A("## 4. 慢路异步实测（slow worker）")
    A("")
    A("| 视频 | 场景 | 触发 | 提交 | 完成 | 超时 | 失败 | 被覆盖丢 | 槽忙拒 | 完成/提交 | 源时间覆盖率(±半间隔取点) | union窗口覆盖率 | 最大间隔 s | 慢路 detect p50/p95 ms (completed) | 排队等待 p50/p95 ms (all) | 回退 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in runs:
        s = r.get("slow")
        if not s:
            continue
        cov = s["coverage"]
        A(
            f"| {r['video_key']} | {r['scenario']} | {s['triggers']} | {s['submitted']} | {s['completed']} | {s['timeout']} | {s['failed']} | {s['dropped_superseded']} | {s['submit_rejected_busy']} | {_f(s['completed_ratio_of_submitted'], 3)} | {_pct(cov['source_time_coverage_ratio'])} | {_pct(cov['union_window_coverage_ratio'])} | {_f(cov['max_gap_s'], 2)} | {_f(s['slow_detect_ms_completed'].get('p50_ms'))} / {_f(s['slow_detect_ms_completed'].get('p95_ms'))} | {_f(s['queue_wait_ms_all'].get('p50_ms'))} / {_f(s['queue_wait_ms_all'].get('p95_ms'))} | {s['fallback_events']} |"
        )
    A("")
    A("口径（避免把 coverage 读成 accuracy）：")
    A("- `提交` = 快路成功写入 latest-only 槽的关键帧数；`触发` = 命中 interval/scene 的次数；槽被 worker 短暂占用导致非阻塞 acquire 失败时记 `槽忙拒`，不阻塞快路。`提交 = worker 处理数 + 被覆盖丢`（JSON 有 invariant 布尔）；`worker 处理数 = 完成 + 超时 + 失败`。被覆盖丢的 job 明细在 JSON `slow.dropped_jobs`（seq/frame/pts/reason）。")
    A("- `源时间覆盖率`：在源时长内按 `slow_interval_s` 取期望 tick（正常 0,1,…,11 共 12 个；burst 0.2s 共 60 个），若存在 completed 慢路 job 的 pts 在 ±interval/2 内则覆盖；覆盖率 = 覆盖 tick/总 tick。")
    A("- `union窗口覆盖率`：把每个 completed 慢路 job 视为覆盖 `[pts, pts+interval)`（截到源时长）后取并集 / 源时长。`最大间隔` = completed pts 排序后连同 0、duration 边界的最大 gap。")
    A("- `慢路 detect p50/p95` 只统计 completed job 的 5 tile 顺序检测总耗时（含切块拷贝/ultralytics 预处理，不含排队等待）；`排队等待` = worker 开始检测 − 快路提交时间，统计所有 worker 处理过的 job（含 timeout）。慢路只做检测、不做规则/精度评估；框数只是调度/证据，不是准确率。")
    A("")

    # ---- evidence chain
    A("## 5. 证据链（快路同帧 + 慢路每 job + 时间/帧）")
    A("")
    normal_dual = [r for r in runs if r["scenario"] == "dual_async"]
    for r in normal_dual:
        s = r["slow"]
        ev = r["slow_evidence"]
        A(f"### {r['video_key']} — dual_async 慢路 {len(ev)} 个 worker 处理 job（completed {s['completed']}）")
        A("")
        A("| job seq | frame_idx | pts s | 触发 | 快路同帧框数 | 慢路各 tile 框数 full/TL/TR/BL/BR | raw 框 | union NMS50 | 慢路 detect ms | worker 完成晚于快路结束 | 状态 |")
        A("|---:|---:|---:|---|---:|---|---:|---:|---:|---|---|")
        fast_end_wall = r.get("fast_end_wall")
        for e in ev:
            t = e["tile_detections"] or {}
            tile_str = "/".join(str(t.get(n, "-")) for n in TILE_NAMES)
            fast_n = e["fast_same_frame"].get("box_count")
            late = "yes" if (fast_end_wall is not None and float(e["worker"].get("finished_wall", 0)) > float(fast_end_wall)) else "no"
            A(
                f"| {e['job_seq']} | {e['frame']['frame_idx']} | {_f(e['trigger']['pts_s'])} | {e['trigger']['reason']} | {fast_n} | {tile_str} | {e['detections_count_raw']} | {e['union_nms50_count']} | {_f(e['worker'].get('slow_detect_ms'))} | {late} | {e['status']} |"
            )
        A("")
        A("（完整 worker 起止 wall time、per-tile ms、框 provenance、fast 同帧框都在 JSON；表格只做一览。`worker 完成晚于快路结束` 逐 job 比较 worker finished_wall 与快路最后一帧检测结束 wall；该 run 的汇总数见 `slow.slow_jobs_finished_after_fast_end`。）")
        A("")

    if normal_dual:
        sample_run = normal_dual[0]
        evs = [e for e in sample_run["slow_evidence"] if e["status"] == "completed"]
        if evs:
            e = evs[min(1, len(evs) - 1)]
            trimmed = {
                "job_seq": e["job_seq"],
                "trigger": e["trigger"],
                "frame": e["frame"],
                "status": e["status"],
                "worker": {k: e["worker"].get(k) for k in ("pid", "thread_name", "slow_detect_ms", "per_tile_ms", "tile_status")},
                "queue": e["queue"],
                "tile_detections": e["tile_detections"],
                "detections_count_raw": e["detections_count_raw"],
                "union_nms50_count": e["union_nms50_count"],
                "boxes_first_3": e["boxes"][:3],
                "fast_same_frame": {
                    "frame_idx": e["fast_same_frame"].get("frame_idx"),
                    "pts_s": e["fast_same_frame"].get("pts_s"),
                    "box_count": e["fast_same_frame"].get("box_count"),
                    "classes": e["fast_same_frame"].get("classes"),
                    "boxes_first_3": (e["fast_same_frame"].get("boxes") or [])[:3],
                },
                "fallback": e["fallback"],
            }
            A(f"**证据链样例（{sample_run['video_key']} dual_async 的 job seq {e['job_seq']}；完整 25+ 字段与全部框见 JSON `slow_evidence`）：**")
            A("")
            A("```json")
            A(json.dumps(trimmed, ensure_ascii=False, indent=1))
            A("```")
            A("")

    # ---- isolation evidence
    A("## 6. 隔离/非阻塞证据（实测）")
    A("")
    A("| 视频 | 场景 | slow worker PID | worker 就绪 ms | 快路结束时 worker 仍存活 | 快路结束后完成的慢 job | 快路结束后 join ms | 慢路 shutdown 超时 | 快路提交 memcpy max ms | 槽忙拒 |")
    A("|---|---|---:|---:|---|---:|---:|---|---:|---:|")
    for r in runs:
        s = r.get("slow")
        if not s:
            continue
        iso = s["isolation"]
        sc = s.get("submit_copy_ms", {})
        A(
            f"| {r['video_key']} | {r['scenario']} | {iso.get('process_pid')} | {_f(iso.get('worker_ready_ms'), 1)} | {_f(s['slow_worker_alive_at_fast_end'])} | {s['slow_jobs_finished_after_fast_end']} | {_f(s['slow_shutdown_join_ms'], 1)} | {_f(s['slow_shutdown_timed_out'])} | {_f(sc.get('max_ms'))} | {s['submit_rejected_busy']} |"
        )
    A("")
    A("- 读法：所有场景 `快路结束时 worker 仍存活`=true，且 `join ms` 是**快路循环结束后**为收尾等待的时间（**未计入** fast FPS）；burst 压力场景有 1 个慢 job 在快路结束后完成，直接说明快路没有等它。普通场景慢 job 因关键帧节奏 1s 且慢路 ~0.32s 在快路结束前已做完，但 worker 仍存活等待 producer_done，fast 循环期间从未 join/wait 慢路（`fast_waits_on_slow=false`）。`快路提交 memcpy max ms` 是快路发布关键帧到共享槽的一次 memcpy+元数据写入耗时（实测 ≤1.01ms）；锁忙时直接跳过不等待（submit_rejected_busy=0）。")
    A(f"- 说明：慢路用的是独立进程（内含专用 worker 线程）+ 低优先级，比“同进程慢线程”更强地避免 GIL 与 torch/OpenMP 线程池共享；调度上让快路 HIGH priority、慢路 BELOW_NORMAL，快路线程就绪时 OS 优先调度快路（同一时刻快路约 {cfg['fast']['threads']} 线程忙 ~45–55ms/100ms，慢路 {cfg['slow']['threads']} 线程在其余核心/时段运行）。本原型也支持 `--fast-cores/--slow-cores` 硬切核，但默认的共享全核+优先级在本次共享负载机器上实测更稳（硬切 16/8 核时慢路易被其它负载饿死，反而拖累快路）。")
    A("")

    # ---- stress scenarios
    A("## 7. 压力/降级验证（burst latest-wins；timeout 注入回退）")
    A("")
    stress_runs = [r for r in runs if r["scenario"] not in ("fast_only", "dual_async")]
    for r in stress_runs:
        s = r["slow"]
        f = r["fast"]
        cov = s["coverage"]
        A(f"### {r['video_key']} — {r['scenario']}（配置：{json.dumps(r['scenario_config'], ensure_ascii=False)}）")
        A("")
        A(f"- 慢路：触发 {s['triggers']}，提交 {s['submitted']}，worker 处理 {s['processed_by_worker']}，completed {s['completed']}，timeout {s['timeout']}，failed {s['failed']}，被覆盖丢 {s['dropped_superseded']}，槽忙拒 {s['submit_rejected_busy']}，完成/提交 {_f(s['completed_ratio_of_submitted'], 3)}，源时间覆盖率 {_pct(cov['source_time_coverage_ratio'])}，union 覆盖率 {_pct(cov['union_window_coverage_ratio'])}，最大间隔 {_f(cov['max_gap_s'], 2)}s，回退事件 {s['fallback_events']}。")
        A(f"- 快路：处理 {f['frames_processed']}/{f['frames_decoded']}、drop {f['frames_dropped']}、{_f(f['fast_fps'])} FPS、detect p50 {_f(f['detect_ms'].get('p50_ms'))} ms；相对同视频 fast-only 无实质退化判定 = {_f((r.get('comparison_vs_fast_only') or {}).get('verdict_no_material_degradation'))}。")
        if s["dropped_jobs"]:
            dj = s["dropped_jobs"]
            A(f"- 被覆盖丢弃明细（seq/frame/pts/reason，前 8 条）：`{json.dumps(dj[:8], ensure_ascii=False)}`；全部 {len(dj)} 条见 JSON `slow.dropped_jobs`。")
        if s["fallback_events"]:
            fes = [e for e in r["slow_evidence"] if e["fallback"]]
            if fes:
                e0 = next((e for e in fes if (e["fallback"]["fast_same_frame_result"].get("box_count") or 0) > 0), fes[0])
                A(f"- 回退样例：job seq {e0['job_seq']}，frame {e0['frame']['frame_idx']} / pts {e0['trigger']['pts_s']}，慢路状态 `{e0['status']}`（budget {_f(e0['worker'].get('timeout_budget_ms'))} ms，实际 {_f(e0['worker'].get('slow_detect_ms'))} ms，只尝试 {e0['worker'].get('tiles_attempted')} 个 tile）；`fallback.policy={e0['fallback']['policy']}`，回退到快路同帧框数 {e0['fallback']['fast_same_frame_result'].get('box_count')}。")
        A("")

    # ---- limitations
    A("## 8. 边界与限制")
    A("")
    for lim in payload["limits"]:
        A(f"- {lim}")
    A("")
    A("## 9. 复现")
    A("")
    A("```powershell")
    A(f"cd {ROOT}")
    A(".venv/Scripts/python.exe scripts/dual_path_async_prototype.py")
    A("```")
    A("")
    A("脚本默认只写 `reports/fusion/dual_path_async_prototype.json` 与 `.md`；不改默认/benchmark/blind，不 git commit。")
    A("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description="Dual-path async prototype benchmark on real videos (prototype only).")
    ap.add_argument("--videos", nargs="*", default=DEFAULT_VIDEOS, help="video paths relative to repo root or absolute")
    ap.add_argument("--weights", default=DEFAULT_WEIGHTS)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--fast-threads", type=int, default=10)
    ap.add_argument("--slow-threads", type=int, default=8)
    ap.add_argument("--fast-priority", default="high", choices=["normal", "above_normal", "high"])
    ap.add_argument("--slow-priority", default="below_normal", choices=["below_normal", "normal", "above_normal", "low"])
    ap.add_argument("--fast-cores", default=None, help="e.g. 0-15 for a hard partition; default = all available cores + HIGH priority")
    ap.add_argument("--slow-cores", default=None, help="e.g. 16-23 for a hard partition; default = all available cores + BELOW_NORMAL priority")
    ap.add_argument("--fast-queue-size", type=int, default=8)
    ap.add_argument("--max-frames", type=int, default=0, help="0 = all frames")
    ap.add_argument("--slow-interval-s", type=float, default=1.0)
    ap.add_argument("--scene-threshold", type=float, default=6.0, help="mean abs diff on 64x48 gray (0-255 scale); <=0 disables")
    ap.add_argument("--scene-min-gap-s", type=float, default=0.5)
    ap.add_argument("--slow-timeout-s", type=float, default=2.0)
    ap.add_argument("--stress-video", default=None, help="video filename/key for burst+timeout stress; default first video")
    ap.add_argument("--skip-stress", action="store_true")
    ap.add_argument("--stress-interval-s", type=float, default=0.2)
    ap.add_argument("--timeout-inject-s", type=float, default=0.08)
    ap.add_argument("--worker-start-timeout-s", type=float, default=120.0)
    ap.add_argument("--worker-join-timeout-s", type=float, default=60.0)
    ap.add_argument("--out-json", default=str(DEFAULT_OUT_JSON))
    ap.add_argument("--out-md", default=str(DEFAULT_OUT_MD))
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

    started_wall = time.time()
    weights = Path(args.weights)
    if not weights.is_file():
        ap.error(f"weights not found: {weights}")
    videos = []
    for v in args.videos:
        p = Path(v)
        if not p.is_absolute():
            p = ROOT / p
        if not p.is_file():
            ap.error(f"video not found: {p}")
        videos.append(p)

    # CPU/affinity plan
    avail_cores = list(psutil.Process().cpu_affinity())
    fast_cores = _parse_cores(args.fast_cores)
    slow_cores = _parse_cores(args.slow_cores)
    if fast_cores is None and slow_cores is None:
        # Default: time-sharing over all cores, isolated by process priority
        # (fast HIGH, slow BELOW_NORMAL). A hard core partition can be passed
        # explicitly with --fast-cores/--slow-cores.
        fast_cores, slow_cores = list(avail_cores), list(avail_cores)
    elif fast_cores is None:
        assert slow_cores is not None
        fast_cores = [c for c in avail_cores if c not in set(slow_cores)]
    elif slow_cores is None:
        assert fast_cores is not None
        slow_cores = [c for c in avail_cores if c not in set(fast_cores)]
    fast_cores = [c for c in fast_cores if c in avail_cores] or list(avail_cores)
    slow_cores = [c for c in slow_cores if c in avail_cores] or list(avail_cores)
    fast_threads = max(1, min(int(args.fast_threads), len(fast_cores) or 1))
    slow_threads = max(1, min(int(args.slow_threads), len(slow_cores) or 1))

    stress_video_key = args.stress_video
    if stress_video_key is None and videos:
        stress_video_key = videos[0].name

    print(f"[dualpath] loading fast model on cores {fast_cores}, torch threads {fast_threads}", flush=True)
    fast_priority_class = _set_priority(args.fast_priority)
    fast_model, fast_model_info = _load_model_and_warmup(
        str(weights), args.imgsz, args.conf, fast_threads, fast_cores, "fast-main"
    )
    print(f"[dualpath] fast model ready: {fast_model_info}", flush=True)

    env = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": psutil.cpu_count(logical=True),
        "physical_cpus": psutil.cpu_count(logical=False),
        "available_affinity": avail_cores,
        "torch": None,
        "torch_cuda_available": None,
        "ultralytics": None,
        "opencv": cv2.__version__,
        "numpy": np.__version__,
        "psutil": psutil.__version__,
        "weights": str(weights),
        "weights_sha256": _sha256(weights),
        "fast_model": fast_model_info,
        "system_cpu_percent_before": _safe_cpu_percent(),
        "system_cpu_percent_after": None,
        "gpu_used": False,
        "fast_priority_requested": args.fast_priority,
        "fast_priority_class": fast_priority_class,
    }
    try:
        import torch

        env["torch"] = torch.__version__
        env["torch_cuda_available"] = bool(torch.cuda.is_available())
    except Exception:  # noqa: BLE001
        pass
    try:
        import ultralytics

        env["ultralytics"] = getattr(ultralytics, "__version__", None)
    except Exception:  # noqa: BLE001
        pass

    videos_meta = [_video_meta(p) for p in videos]
    scenarios_all = [
        {
            "name": "fast_only",
            "kind": "fast_only",
            "interval_s": None,
            "scene_threshold": None,
            "scene_min_gap_s": None,
            "slow_timeout_s": None,
        },
        {
            "name": "dual_async",
            "kind": "dual",
            "interval_s": float(args.slow_interval_s),
            "scene_threshold": float(args.scene_threshold) if args.scene_threshold and args.scene_threshold > 0 else None,
            "scene_min_gap_s": float(args.scene_min_gap_s),
            "slow_timeout_s": float(args.slow_timeout_s),
        },
    ]
    if not args.skip_stress and stress_video_key:
        scenarios_all.append(
            {
                "name": "dual_async_burst_stress",
                "kind": "dual",
                "interval_s": float(args.stress_interval_s),
                "scene_threshold": None,
                "scene_min_gap_s": None,
                "slow_timeout_s": float(args.slow_timeout_s),
            }
        )
        scenarios_all.append(
            {
                "name": "dual_async_timeout_injection",
                "kind": "dual",
                "interval_s": float(args.slow_interval_s),
                "scene_threshold": float(args.scene_threshold) if args.scene_threshold and args.scene_threshold > 0 else None,
                "scene_min_gap_s": float(args.scene_min_gap_s),
                "slow_timeout_s": float(args.timeout_inject_s),
            }
        )

    runs: List[Dict[str, Any]] = []
    for vmeta in videos_meta:
        stress_this = stress_video_key in (vmeta["filename"], vmeta["video_key"])
        for sc in scenarios_all:
            if sc["name"] in ("dual_async_burst_stress", "dual_async_timeout_injection") and not stress_this:
                continue
            print(f"[dualpath] running {vmeta['video_key']} :: {sc['name']} ...", flush=True)
            t0 = time.perf_counter()
            run = run_scenario(vmeta, sc, fast_model, args, fast_cores, slow_cores)
            run["run_wall_s"] = round(time.perf_counter() - t0, 2)
            runs.append(run)
            f, s = run["fast"], run.get("slow")
            msg = f"[dualpath]   done in {run['run_wall_s']}s: fast {f['frames_processed']}/{f['frames_decoded']} drop {f['frames_dropped']} fps {f['fast_fps']} p50 {f['detect_ms'].get('p50_ms')}ms"
            if s:
                msg += f" | slow submitted {s['submitted']} completed {s['completed']} timeout {s['timeout']} failed {s['failed']} dropped {s['dropped_superseded']} cov {s['coverage']['source_time_coverage_ratio']} detect_p50 {s['slow_detect_ms_completed'].get('p50_ms')}ms"
            print(msg, flush=True)

    # comparisons vs same-video fast_only
    by_key = {(r["video_key"], r["scenario"]): r for r in runs}
    for r in runs:
        if r["scenario"] != "fast_only":
            base = by_key.get((r["video_key"], "fast_only"))
            if base is not None:
                r["comparison_vs_fast_only"] = compare_runs(base, r)

    summary = build_summary(runs)
    env["system_cpu_percent_after"] = _safe_cpu_percent()
    applied_slow_priority = next(
        (
            r["slow"]["isolation"].get("priority_class")
            for r in runs
            if r.get("slow") and r["slow"]["isolation"].get("priority_class") is not None
        ),
        None,
    )

    payload = {
        "schema": SCHEMA,
        "title": "Dual-path async prototype: fast COCO-s@640 every frame + asynchronous slow full+2x2 tiled COCO-s worker (prototype only)",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": "PROTOTYPE / shadow benchmark on real project videos; not the default streaming runtime; detection-only timing & scheduling evidence; no accuracy/validation/acceptance claims.",
        "disclaimer": [
            "Prototype only: no default runtime, benchmark, blind, policy or model files were modified.",
            "COCO-s (yolo11s) is a proxy detector for dual-path scheduling; no accuracy/recall/precision claims here; slow path is not a VLM and not a sensor.",
            "Fast path here = real-time reader pacing + COCO-s@640 detection only; it is not the full product chain, so its FPS is not comparable one-to-one with earlier full-chain shadow benchmarks.",
            "No API calls, no network, no training; real local videos only.",
        ],
        "environment": env,
        "config": {
            "weights": str(weights),
            "weights_sha256": env["weights_sha256"],
            "imgsz": int(args.imgsz),
            "conf": float(args.conf),
            "fast": {
                "threads": fast_threads,
                "cores": fast_cores,
                "priority_requested": args.fast_priority,
                "priority_class": fast_priority_class,
                "core_policy": "all available cores, HIGH priority; OS preempts lower-priority slow worker",
                "queue_size": int(args.fast_queue_size),
                "queue_policy": "drop_oldest / latest_wins",
                "reader_pacing": "native source PTS real-time (10fps -> one frame released per 100ms)",
                "execution": "main thread; reader on a helper thread",
                "model": "COCO-s yolo11s proxy",
            },
            "slow": {
                "isolation": "separate spawn worker process + dedicated slow-accuracy-worker thread; independent YOLO instance",
                "threads": slow_threads,
                "cores": slow_cores,
                "priority_requested": args.slow_priority,
                "priority_class": applied_slow_priority,
                "core_policy": "all available cores at BELOW_NORMAL priority (best-effort, yields to fast path)",
                "tile_layout": "full + 2x2 overlapping tiles; overlap = 10% of min(H,W); sequential predict",
                "tile_names": TILE_NAMES,
                "queue": "latest-only shared-memory slot (capacity 1); non-blocking acquire; overwritten pending jobs counted dropped_superseded; busy skip counted submit_rejected_busy",
                "timeout": "slow_timeout_s budget checked between tiles; non-completed => fast-only same-frame fallback",
                "trigger": "interval tick and/or scene-change heuristic; scene diff = mean abs diff of 64x48 gray (0-255) with min-gap debounce",
            },
            "scenarios": scenarios_all,
            "stress_video": stress_video_key,
        },
        "videos": videos_meta,
        "runs": runs,
        "summary": summary,
        "limits": [
            "原型，不是默认 streaming runtime，也未改默认/benchmark/blind；快路只含真实视频读帧 + COCO-s@640 检测，不含跟踪/规则/gateway/传感器/慢 VLM 等整链，因此其 FPS 不能和此前 r724/r728 整链影子 benchmark 直接对齐；此处不声称复现 9.3FPS/drop~6%。",
            "检测器是 COCO-s proxy；本报告不测也不声称 accuracy / recall / precision / 验收；慢路全图+2×2 的框只是调度证据与相对框数，不是检测精度结论。",
            "真实视频仅 3 段各 12s/120帧/10fps/1024×768 的项目素材，原生实时节奏由脚本按 PTS 睡眠模拟（不是真实摄像头/网络流，不覆盖 jitter、丢包、backpressure、重连）；单次 run 无重复、无置信区间，同机 24 核共享可能有其他负载（记录了前后 CPU 采样）。",
            "快路本机 detect p50 约 40–65ms < 100ms 帧间隔，因此实测 drop 0%、FPS≈10；若换更慢机器/更高帧率/加整链开销，drop 会上升，快路仍由队列 drop-oldest 保实时，但本报告不能保证那种情况下仍≥1FPS。",
            "慢路隔离用的是独立 worker 进程（内含专用线程）+ 低优先级（BELOW_NORMAL）；默认与快路共享全部 CPU 核，靠 OS 优先级调度隔离（快路 HIGH），不是硬切核。没有测同进程线程共享 torch 线程池的弱隔离对比，不能从本报告推断线程共享模式也不拖慢快路；高优先级保护只在本机共享负载下实测，不保证跨机器或面对更高优先级外部负载时同样成立。",
            "场景变化是 64×48 灰度平均绝对差阈值 6.0（0–255）+ 0.5s 去抖的启发式；在这些视频的大运动段会触发较密关键帧；阈值/去抖是原型参数，未调优、不通用。",
            "slow timeout 只在 tile 之间检查，不能抢占单个 predict（最坏超预算约一个 tile 的时间）；0.08s 注入场景故意让大多数关键帧回退到快路同帧结果，只验证预算/降级路径，不代表生产配置。",
            "慢路 coverage 是调度时间覆盖（tick ±interval/2 / 并集窗口），不是风险事件召回或安全覆盖；未完成/被丢弃关键帧只回退快路，没有 slow 高精度结果。",
            "fast_only 基线与 dual_async 是同一脚本顺序单次 run；10/8 线程、HIGH/BELOW_NORMAL 优先级、全核共享是本机原型选择，做过少量 30 帧试跑选型（见 limits：16/8、12/8、10/8 等，未做完整跨配置扫描）；共享负载下慢路 detect 明显高于空闲微基准（~250ms），CPU 抖动会带来噪声，判定阈值（FPS≥1、≥90% 基线、丢率 +1pp 内）仅用于原型比较，不是 SLA 或验收。",
        ],
    }

    md = build_markdown(payload)
    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    if not args.no_write:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        out_md.write_text(md, encoding="utf-8")
        print(f"[dualpath] wrote {out_json}", flush=True)
        print(f"[dualpath] wrote {out_md}", flush=True)

    print(json.dumps({"summary": summary, "elapsed_s": round(time.time() - started_wall, 1)}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

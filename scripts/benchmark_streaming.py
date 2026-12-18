#!/usr/bin/env python3
"""Benchmark the bounded streaming runtime on project and synthetic videos.

Real YOLO runs use a local weights file only; nothing is downloaded.  The
synthetic case uses color segmentation and synthetic sensor events, so its
events validate orchestration/tracking, not real-world detection accuracy.
The scripted PPE sequence uses ground-truth PPE labels with a real person
detector; it validates tracking/rules, not PPE recognition accuracy.
Slow VLM/OCR/chemical tasks are deliberately simulated sleeps unless a caller
replaces them; no API key or model service is required.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from streaming import StreamingAnalyzer  # noqa: E402
from tracking import TrackingEngine, load_tracking_config  # noqa: E402


PROJECT_GROUND_TRUTH_EVENTS = {"video_ppe_persist": {"ppe_missing"}}


def _local_yolo_weights(explicit: Optional[str]) -> Optional[Path]:
    if explicit:
        path = Path(explicit)
        if not path.is_file():
            raise FileNotFoundError(f"YOLO weights not found: {path}")
        return path
    candidates = [
        ROOT / "models" / "yolo11n.pt",
        ROOT.parent.parent / "models" / "yolov8n.pt",
        ROOT / "models" / "lab_items_yolo.pt",
    ]
    return next((path for path in candidates if path.is_file()), None)


class RealYoloDetector:
    """Ultralytics adapter; the model stays in the fast worker thread."""

    def __init__(self, weights: Path, imgsz: int = 640, conf: float = 0.25):
        from ultralytics import YOLO

        self.weights = Path(weights)
        self.imgsz = imgsz
        self.conf = conf
        self.model = YOLO(str(self.weights))
        self.class_names = dict(getattr(self.model, "names", {}) or {})

    def warmup(self) -> float:
        import numpy as np

        started = time.perf_counter()
        self.model.predict(np.zeros((480, 640, 3), dtype=np.uint8), imgsz=self.imgsz, conf=self.conf, verbose=False)
        return time.perf_counter() - started

    def __call__(self, frame_bgr: Any) -> List[Dict[str, Any]]:
        results = self.model.predict(frame_bgr, imgsz=self.imgsz, conf=self.conf, verbose=False)
        rows: List[Dict[str, Any]] = []
        for result in results:
            names = getattr(result, "names", {}) or {}
            for box in getattr(result, "boxes", []) or []:
                try:
                    class_id = int(box.cls[0])
                    rows.append({
                        "class_name": names.get(class_id, self.class_names.get(class_id, str(class_id))),
                        "bbox": [float(value) for value in box.xyxy[0].tolist()],
                        "confidence": float(box.conf[0]),
                    })
                except Exception:  # noqa: BLE001 - one malformed box is not a detector failure
                    continue
        return rows


class SequencePpeGroundTruthDetector:
    """Add known PPE labels to a person detector for the scripted benchmark video."""

    def __init__(self, detector: Any, ppe_start_seconds: float = 3.0):
        self.detector = detector
        self.ppe_start_seconds = ppe_start_seconds

    def detect_frame(self, frame: Any) -> List[Dict[str, Any]]:
        raw = self.detector(frame.image) if callable(self.detector) else self.detector.detect(frame.image)
        rows = [dict(row) for row in raw or []]
        missing = frame.timestamp >= self.ppe_start_seconds
        for row in rows:
            if str(row.get("class_name") or "").strip().casefold() == "person":
                row["ppe_missing"] = ("goggles",) if missing else ()
                row["ppe_source"] = "benchmark_ground_truth"
        return rows


class SyntheticColorDetector:
    """Ground-truth color segmentation for the generated benchmark video only."""

    def __init__(self):
        import cv2
        import numpy as np

        self.cv2 = cv2
        self.np = np
        self.ranges = {
            "person": [((35, 70, 50), (95, 255, 255))],
            "obstacle": [((85, 90, 60), (125, 255, 255))],
            "smoke": [((125, 45, 45), (175, 255, 255))],
            "flame": [((0, 120, 100), (25, 255, 255)), ((170, 120, 100), (179, 255, 255))],
        }

    def __call__(self, frame_bgr: Any) -> List[Dict[str, Any]]:
        hsv = self.cv2.cvtColor(frame_bgr, self.cv2.COLOR_BGR2HSV)
        rows: List[Dict[str, Any]] = []
        for label, ranges in self.ranges.items():
            mask = None
            for lower, upper in ranges:
                current = self.cv2.inRange(hsv, self.np.asarray(lower, dtype=self.np.uint8), self.np.asarray(upper, dtype=self.np.uint8))
                mask = current if mask is None else self.cv2.bitwise_or(mask, current)
            contours, _ = self.cv2.findContours(mask, self.cv2.RETR_EXTERNAL, self.cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                if self.cv2.contourArea(contour) < 30:
                    continue
                x, y, width, height = self.cv2.boundingRect(contour)
                rows.append({
                    "class_name": label,
                    "bbox": [float(x), float(y), float(x + width), float(y + height)],
                    "confidence": 0.97,
                })
        return rows


class SimulatedSlowTask:
    """A bounded stand-in used only to exercise scheduling and isolation."""

    def __init__(self, name: str, delay_seconds: float):
        self.name = name
        self.delay_seconds = delay_seconds
        self.calls = 0
        self._lock = threading.Lock()

    def __call__(self, image: Any, context: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self.calls += 1
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        return {"status": "simulated", "task": self.name, "frame_index": context["frame_index"]}


class SyntheticSensorProvider:
    """Synthetic alarms aligned to the generated video timeline."""

    def __call__(self, frame: Any) -> List[Dict[str, Any]]:
        timestamp = frame.timestamp
        if 2.0 <= timestamp < 4.0:
            return [{
                "sensor_id": "synth-gas", "type": "gas_alarm", "value": "alarm", "unit": "",
                "timestamp": frame.observed_at.isoformat(), "zone": "bench", "severity": "high", "quality": 1.0,
            }]
        if 6.0 <= timestamp < 8.0:
            return [{
                "sensor_id": "synth-temp", "type": "temperature", "value": 85.0, "unit": "C",
                "timestamp": frame.observed_at.isoformat(), "zone": "bench", "severity": "high", "quality": 1.0,
            }]
        return []


def generate_synthetic_video(path: Path, *, seconds: float = 12.0, fps: int = 15) -> Dict[str, Any]:
    import cv2
    import numpy as np

    path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 640, 480
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"cannot create synthetic video: {path}")
    total = int(seconds * fps)
    try:
        for index in range(total):
            timestamp = index / fps
            image = np.full((height, width, 3), 32, dtype=np.uint8)
            person_x = int(40 + (width - 120) * index / max(1, total - 1))
            cv2.rectangle(image, (person_x - 18, 70), (person_x + 18, 170), (40, 180, 40), -1)
            if 4.0 <= timestamp < 10.0:
                cv2.rectangle(image, (285, 315), (355, 405), (180, 120, 30), -1)
            if 2.0 <= timestamp < 4.0:
                cv2.circle(image, (120, 270), 38, (120, 40, 120), -1)
            if 6.0 <= timestamp < 8.0:
                cv2.circle(image, (520, 270), 30, (0, 80, 255), -1)
            writer.write(image)
    finally:
        writer.release()
    return {
        "path": str(path), "seconds": seconds, "fps": fps, "frames": total,
        "size": [width, height],
        "events": {"smoke": [2.0, 4.0], "flame": [6.0, 8.0], "obstacle": [4.0, 10.0]},
        "note": "synthetic color segments and synthetic sensors; not a detection-accuracy benchmark",
    }


class ResourceSampler:
    def __init__(self, interval: float = 0.1):
        self.interval = interval
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._samples: List[Dict[str, Any]] = []
        self._process = None
        self._torch = None
        self._gpu_available = False
        self._start_error = ""
        try:
            import psutil

            self._process = psutil.Process()
            self._process.cpu_percent(None)
        except Exception as exc:  # noqa: BLE001
            self._start_error = f"psutil unavailable: {exc}"
        try:
            import torch

            self._torch = torch
            self._gpu_available = bool(torch.cuda.is_available())
        except Exception:  # noqa: BLE001
            self._torch = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="benchmark-resources", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            sample: Dict[str, Any] = {"at": time.time()}
            if self._process is not None:
                try:
                    sample["cpu_rss_bytes"] = self._process.memory_info().rss
                    sample["process_cpu_percent"] = self._process.cpu_percent(None)
                except Exception:  # noqa: BLE001
                    pass
            if self._gpu_available and self._torch is not None:
                try:
                    sample["gpu_allocated_bytes"] = self._torch.cuda.memory_allocated()
                    sample["gpu_reserved_bytes"] = self._torch.cuda.memory_reserved()
                except Exception:  # noqa: BLE001
                    pass
            self._samples.append(sample)
            self._stop.wait(self.interval)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def stats(self) -> Dict[str, Any]:
        def summary(key: str) -> Dict[str, Any]:
            values = [float(row[key]) for row in self._samples if key in row]
            if not values:
                return {"available": False}
            return {
                "available": True,
                "average": round(statistics.mean(values), 3),
                "peak": round(max(values), 3),
                "samples": len(values),
            }

        return {
            "cpu_memory": summary("cpu_rss_bytes"),
            "process_cpu_percent": summary("process_cpu_percent"),
            "gpu_memory": summary("gpu_allocated_bytes") if self._gpu_available else {
                "available": False, "reason": "CUDA unavailable in this process",
            },
            "gpu_reserved": summary("gpu_reserved_bytes") if self._gpu_available else {"available": False},
            "error": self._start_error,
        }


def _percentile(values: Sequence[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _tracking_engine() -> TrackingEngine:
    return TrackingEngine(config=load_tracking_config(ROOT / "configs" / "tracking.json"))


def _validate_case(name: str, stats: Dict[str, Any], args: argparse.Namespace, synthetic_sensors: bool) -> Dict[str, bool]:
    counters = stats["counters"]
    validation = {
        "source_ok": not stats["source_error"],
        "frames_nonzero": stats["frames_processed"] > 0,
        "detector_ok": counters.get("detector_status_ok", 0) == stats["frames_processed"],
        "tracking_ok": counters.get("tracking_status_ok", 0) == stats["frames_processed"],
        "target_1fps": stats["target_1fps_met"],
        "slow_path_ok": args.no_slow or (
            counters.get("slow_scheduled", 0) > 0
            and counters.get("slow_completed", 0) == counters.get("slow_scheduled", 0)
            and counters.get("slow_errors", 0) == 0
        ),
    }
    if synthetic_sensors:
        expected = {"smoke_detected", "flame_detected", "gas_exposure", "overheating", "spill_or_obstruction"}
        validation["synthetic_ground_truth_events"] = expected.issubset(set(stats["events_by_type"]))
    expected_project = PROJECT_GROUND_TRUTH_EVENTS.get(name)
    if expected_project:
        missing = sorted(expected_project - set(stats["events_by_type"]))
        validation["project_ground_truth_events"] = not missing
        stats["missing_expected_events"] = missing
    return validation


def run_case(
    name: str,
    video: Path,
    *,
    detector: Any,
    detector_label: str,
    out_dir: Path,
    args: argparse.Namespace,
    synthetic_sensors: bool,
) -> Dict[str, Any]:
    slow_tasks = {}
    if not args.no_slow:
        for task_name in ("vlm", "ocr", "chemical_phase"):
            slow_tasks[task_name] = SimulatedSlowTask(task_name, args.slow_delay_ms / 1000.0)
    analyzer = StreamingAnalyzer(
        detector,
        tracker=_tracking_engine(),
        sensor_provider=SyntheticSensorProvider() if synthetic_sensors else None,
        config={
            "queue": {"max_frames": args.queue_size},
            "slow_path": {
                "max_workers": args.slow_workers,
                "max_pending": args.slow_pending,
                "cooldown_seconds": args.slow_cooldown_s,
                "tasks": list(slow_tasks),
            },
            "keyframes": {"interval_seconds": args.keyframe_interval_s, "scene_diff_threshold": 2.5},
        },
        scenario="chemistry_lab",
        **slow_tasks,
    )
    sampler = ResourceSampler()
    sampler.start()
    started = time.perf_counter()
    try:
        analyzer.run(
            video, duration=args.duration or None, max_frames=args.max_frames or None,
            realtime=args.realtime,
        )
        analyzer.close()
    finally:
        sampler.stop()
    wall_seconds = time.perf_counter() - started
    stats = analyzer.stats()
    stats.update({
        "case": name,
        "video": str(video),
        "detector": detector_label,
        "synthetic_sensors": synthetic_sensors,
        "slow_tasks": "simulated sleeps" if slow_tasks else "disabled",
        "benchmark_wall_seconds": round(wall_seconds, 6),
        "pacing": "realtime" if args.realtime else "as_fast_as_possible",
        "resources": sampler.stats(),
        "config": analyzer.config,
    })
    validation = _validate_case(name, stats, args, synthetic_sensors)
    stats["validation"] = validation
    stats["benchmark_passed"] = all(validation.values())
    destination = out_dir / f"{name}.json"
    destination.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[{name}] frames={stats['frames_processed']} fps={stats['analysis_fps']:.3f} "
        f"p50={stats['latency_ms']['p50']:.2f}ms p95={stats['latency_ms']['p95']:.2f}ms "
        f"drop={stats['queue']['drop_rate']:.1%} events={stats['event_count']} "
        f"validation={'PASS' if stats['benchmark_passed'] else 'FAIL'}"
    )
    return stats


def _mb(value: Dict[str, Any]) -> str:
    if not value.get("available"):
        return "n/a"
    return f"{value['peak'] / 1024 / 1024:.1f}"


def write_markdown(summary: Dict[str, Any], path: Path) -> None:
    lines = [
        "# Streaming benchmark",
        "",
        f"- Generated: {summary['generated_at']}",
        f"- Overall: **{summary['status']}** (includes source/detector/tracker/slow-path and synthetic ground-truth checks)",
        f"- Pacing: **{summary['cases'][0]['pacing'] if summary['cases'] else 'n/a'}**",
        "- Fast latency is capture-to-fast-result; slow tasks are asynchronous and reported separately.",
        "- Project-video events use real local YOLO. Synthetic events/sensors validate orchestration only.",
        "- video_ppe_persist uses benchmark ground-truth PPE labels; YOLO only supplies person boxes.",
        "",
        "| Case | Detector | Frames | Analysis FPS | p50 ms | p95 ms | Queue max | Drop rate | Events | RSS peak MiB | GPU peak MiB | ≥1 FPS |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in summary["cases"]:
        lines.append(
            f"| {row['case']} | {row['detector']} | {row['frames_processed']} | {row['analysis_fps']:.3f} "
            f"| {row['latency_ms']['p50']:.2f} | {row['latency_ms']['p95']:.2f} | {row['queue']['max']} "
            f"| {row['queue']['drop_rate']:.1%} | {row['event_count']} | {_mb(row['resources']['cpu_memory'])} "
            f"| {_mb(row['resources']['gpu_memory'])} | {'PASS' if row['target_1fps_met'] else 'FAIL'} |"
        )
    lines.extend([
        "", "## Slow-path scheduling", "",
        "| Case | Scheduled | Completed | Rejected | Cooldown skipped | Slow p95 ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for row in summary["cases"]:
        counters = row["counters"]
        lines.append(
            f"| {row['case']} | {counters.get('slow_scheduled', 0)} | {counters.get('slow_completed', 0)} "
            f"| {counters.get('slow_rejected', 0)} | {counters.get('slow_cooldown_skipped', 0)} "
            f"| {row['slow_latency_ms']['p95']:.2f} |"
        )
    lines.extend(["", "## Raw artifacts", ""])
    for row in summary["cases"]:
        lines.append(f"- `{row['case']}.json`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", action="append", default=[], help="project video; repeatable")
    parser.add_argument("--synthetic", action="store_true", help="also generate/run the synthetic video")
    parser.add_argument("--detector", choices=["auto", "yolo", "synthetic", "none"], default="auto")
    parser.add_argument("--weights", default="", help="local YOLO .pt path; no downloads")
    parser.add_argument("--out", default=str(ROOT / "reports" / "streaming" / "benchmark"))
    pacing = parser.add_mutually_exclusive_group()
    pacing.add_argument("--realtime", dest="realtime", action="store_true", help="pace file reads to source time (default)")
    pacing.add_argument("--no-realtime", dest="realtime", action="store_false", help="decode as fast as possible for saturation testing")
    parser.set_defaults(realtime=True)
    parser.add_argument("--duration", type=float, default=0.0, help="source-seconds limit; 0 = full video")
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument("--queue-size", type=int, default=2)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--slow-delay-ms", type=float, default=40.0)
    parser.add_argument("--slow-workers", type=int, default=2)
    parser.add_argument("--slow-pending", type=int, default=4)
    parser.add_argument("--slow-cooldown-s", type=float, default=2.0)
    parser.add_argument("--keyframe-interval-s", type=float, default=5.0)
    parser.add_argument("--no-slow", action="store_true")
    parser.add_argument("--synthetic-seconds", type=float, default=12.0)
    parser.add_argument("--synthetic-fps", type=int, default=15)
    args = parser.parse_args(argv)
    if args.duration < 0 or args.max_frames < 0 or args.queue_size <= 0:
        parser.error("duration/max-frames must be non-negative and queue-size positive")
    if args.slow_workers <= 0 or args.slow_pending <= 0 or args.slow_delay_ms < 0 or args.slow_cooldown_s < 0:
        parser.error("slow-worker limits must be positive and delays/cooldowns non-negative")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    project_videos = [Path(item) for item in args.video]
    if not project_videos and not args.synthetic:
        project_videos = sorted((ROOT / "data" / "web_video").glob("*.mp4"))
        args.synthetic = True

    yolo_weights = _local_yolo_weights(args.weights) if args.detector in {"auto", "yolo"} else None
    yolo_detector = RealYoloDetector(yolo_weights, imgsz=args.imgsz, conf=args.conf) if yolo_weights else None
    warmup_seconds = yolo_detector.warmup() if yolo_detector else 0.0
    synthetic_detector = SyntheticColorDetector() if args.detector in {"auto", "synthetic"} else None

    cases: List[Dict[str, Any]] = []
    for video in project_videos:
        if not video.is_file():
            raise FileNotFoundError(video)
        if args.detector == "none":
            detector, label = None, "none (explicit degradation)"
        elif args.detector == "synthetic":
            detector, label = synthetic_detector, "synthetic color segmentation (not real accuracy)"
        elif yolo_detector is not None:
            detector, label = yolo_detector, f"real ultralytics YOLO ({yolo_weights.name})"
        else:
            detector, label = None, "unavailable (no local weights)"
        if video.stem in PROJECT_GROUND_TRUTH_EVENTS and detector is not None:
            detector = SequencePpeGroundTruthDetector(detector)
            label += " + benchmark GT PPE labels"
        cases.append(run_case(
            video.stem, video, detector=detector, detector_label=label,
            out_dir=out_dir, args=args, synthetic_sensors=False,
        ))

    synthetic_meta: Optional[Dict[str, Any]] = None
    if args.synthetic:
        synthetic_video = out_dir / "generated" / "synthetic_stream.mp4"
        synthetic_meta = generate_synthetic_video(
            synthetic_video, seconds=args.synthetic_seconds, fps=args.synthetic_fps
        )
        if args.detector == "none":
            detector, label = None, "none (explicit degradation)"
        elif synthetic_detector is not None:
            detector, label = synthetic_detector, "synthetic color segmentation (not real accuracy)"
        else:
            detector, label = None, "unavailable"
        cases.append(run_case(
            "synthetic_stream", synthetic_video, detector=detector, detector_label=label,
            out_dir=out_dir, args=args, synthetic_sensors=True,
        ))

    status = "passed" if cases and all(row["benchmark_passed"] for row in cases) else "failed"
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "target": "analysis_fps >= 1.0 plus source/detector/tracker/slow-path checks; synthetic ground-truth events required",
        "latency_definition": "frame captured_at to completion of detector + ByteTrack + rules + sensor fusion; slow path excluded",
        "pacing": "realtime" if args.realtime else "as_fast_as_possible",
        "yolo_weights": str(yolo_weights) if yolo_weights else None,
        "yolo_warmup_seconds_excluded": round(warmup_seconds, 6),
        "synthetic_video": synthetic_meta,
        "cases": cases,
        "limitations": [
            "Default runs pace file reads to source time to emulate a live camera; --no-realtime is a saturation/backpressure test.",
            "Slow VLM/OCR/chemical tasks are simulated sleeps; benchmark does not measure model accuracy or real VLM latency.",
            "Synthetic detector/sensor events are not evidence of real person/smoke/flame recognition.",
            "video_ppe_persist uses ground-truth PPE labels; it validates person detection plus tracking/rules, not PPE recognition accuracy.",
            "GPU memory is reported only when CUDA is available in the benchmark process.",
        ],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(summary, out_dir / "README.md")
    print(f"[benchmark] {status}; artifacts: {out_dir}")
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

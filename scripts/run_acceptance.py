#!/usr/bin/env python3
"""Run a local, offline detector/tracker/rules/sensor acceptance check.

Outputs a run manifest, per-frame evidence JSONL, event JSON, metrics and a
rollback pointer to the previous passing run. No model or network calls are
made unless a local Ultralytics weights file is explicitly available.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

os.environ.setdefault("YOLO_OFFLINE", "True")
os.environ.setdefault("ULTRALYTICS_OFFLINE", "True")

from benchmark_streaming import RealYoloDetector, SequencePpeGroundTruthDetector  # noqa: E402
from streaming import StreamFrame, StreamingAnalyzer  # noqa: E402
from tracking import TrackingEngine, load_tracking_config  # noqa: E402


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    temporary.replace(path)


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _parse_time(value: str) -> datetime:
    text = str(value or "").strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("observed-at must include a timezone")
    return parsed.astimezone(timezone.utc)


def _input_manifest(path: Path) -> Dict[str, Any]:
    if path.is_file():
        return {
            "path": str(path.resolve()),
            "kind": "video",
            "files": [{"path": str(path.resolve()), "bytes": path.stat().st_size, "sha256": _sha256_file(path)}],
        }
    files = sorted(item for item in path.iterdir() if item.is_file() and item.suffix.casefold() in IMAGE_SUFFIXES)
    if not files:
        raise ValueError(f"no images found in directory: {path}")
    rows = [{"path": str(item.resolve()), "bytes": item.stat().st_size, "sha256": _sha256_file(item)} for item in files]
    aggregate = hashlib.sha256(json.dumps(rows, sort_keys=True).encode("utf-8")).hexdigest()
    return {"path": str(path.resolve()), "kind": "image_directory", "files": rows, "aggregate_sha256": aggregate}


def _image_frames(directory: Path, fps: float, observed_at: datetime) -> Iterable[StreamFrame]:
    import cv2
    import numpy as np

    files = sorted(item for item in directory.iterdir() if item.is_file() and item.suffix.casefold() in IMAGE_SUFFIXES)
    if not files:
        raise ValueError(f"no images found in directory: {directory}")
    for index, path in enumerate(files):
        buffer = np.fromfile(str(path), dtype=np.uint8)
        image = cv2.imdecode(buffer, cv2.IMREAD_COLOR) if buffer.size else None
        if image is None:
            raise ValueError(f"cannot decode image: {path}")
        timestamp = index / fps
        yield StreamFrame(index, image, timestamp, observed_at + timedelta(seconds=timestamp))


class EvidenceDetector:
    def __init__(self, detector: Any, records: List[Dict[str, Any]]):
        self.detector = detector
        self.records = records

    def detect_frame(self, frame: StreamFrame) -> List[Dict[str, Any]]:
        detect_frame = getattr(self.detector, "detect_frame", None)
        if callable(detect_frame):
            raw = detect_frame(frame)
        elif callable(self.detector):
            raw = self.detector(frame.image)
        else:
            raw = self.detector.detect(frame.image)
        rows = [dict(row) for row in raw or []]
        self.records.append({"frame_index": frame.index, "timestamp": frame.timestamp, "detections": rows})
        return rows


class EvidenceSensorProvider:
    def __init__(self, rows: Sequence[Dict[str, Any]], observed_at: datetime, window_seconds: float):
        self.rows = list(rows)
        self.observed_at = observed_at
        self.window_seconds = window_seconds
        self.records: List[Dict[str, Any]] = []

    def _timestamp(self, row: Dict[str, Any]) -> datetime:
        value = row.get("timestamp")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return self.observed_at + timedelta(seconds=float(value))
        return _parse_time(str(value or ""))

    def __call__(self, frame: StreamFrame) -> List[Dict[str, Any]]:
        selected = []
        for row in self.rows:
            if abs((self._timestamp(row) - frame.observed_at).total_seconds()) <= self.window_seconds:
                selected.append(dict(row))
        self.records.append({"frame_index": frame.index, "timestamp": frame.timestamp, "sensors": selected})
        return selected


class EvidenceAnalyzer(StreamingAnalyzer):
    def __init__(self, *args, **kwargs):
        self.frame_evidence: List[Dict[str, Any]] = []
        super().__init__(*args, **kwargs)

    def process_frame(self, frame: StreamFrame):
        result = super().process_frame(frame)
        self.frame_evidence.append(result.to_dict())
        return result


def _load_sensor_rows(path: Optional[Path]) -> List[Dict[str, Any]]:
    if path is None:
        return []
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_number}: sensor row must be an object")
        rows.append(value)
    return rows


def _status_counts(stats: Dict[str, Any], stage: str) -> Dict[str, int]:
    prefix = f"{stage}_status_"
    return {key[len(prefix):]: value for key, value in stats.get("counters", {}).items() if key.startswith(prefix)}


def _unwrap_detector(detector: Any) -> Any:
    while isinstance(detector, SequencePpeGroundTruthDetector):
        detector = detector.detector
    return detector


def evaluate_gates(
    stats: Dict[str, Any],
    expected_events: Sequence[str],
    *,
    min_fps: float,
    max_drop_rate: float,
    max_p95_ms: float,
    require_sensor: bool,
) -> Dict[str, bool]:
    frames = int(stats.get("frames_processed") or 0)
    counters = stats.get("counters") or {}
    return {
        "source_ok": not stats.get("source_error"),
        "frames_nonzero": frames > 0,
        "detector_ok": counters.get("detector_status_ok", 0) == frames,
        "tracker_ok": counters.get("tracking_status_ok", 0) == frames,
        "fps": float(stats.get("analysis_fps") or 0.0) >= min_fps,
        "drop_rate": float((stats.get("queue") or {}).get("drop_rate") or 0.0) <= max_drop_rate,
        "p95_latency": max_p95_ms <= 0 or float((stats.get("latency_ms") or {}).get("p95") or 0.0) <= max_p95_ms,
        "expected_events": set(expected_events).issubset(set(stats.get("events_by_type") or {})),
        "sensor": not require_sensor or counters.get("fusion_status_ok", 0) == frames,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="local video file or image directory")
    parser.add_argument("--out", default=str(ROOT / "reports" / "acceptance"), help="acceptance output root")
    parser.add_argument("--run-id", default="", help="optional run directory name")
    parser.add_argument("--weights", default=str(ROOT / "models" / "yolo11n.pt"), help="local YOLO weights")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--expect-event", action="append", default=[], help="required risk_type; repeatable")
    parser.add_argument("--gt-ppe-start", type=float, default=None, help="benchmark-only PPE label start in source seconds")
    parser.add_argument("--sensor-jsonl", default="", help="optional local sensor JSONL")
    parser.add_argument("--sensor-window", type=float, default=30.0)
    parser.add_argument("--require-sensor", action="store_true")
    parser.add_argument("--min-fps", type=float, default=1.0)
    parser.add_argument("--max-drop-rate", type=float, default=0.25)
    parser.add_argument("--max-p95-ms", type=float, default=0.0, help="0 disables the latency gate")
    parser.add_argument("--fps", type=float, default=10.0, help="image-directory source FPS")
    parser.add_argument("--queue-size", type=int, default=2)
    parser.add_argument("--duration", type=float, default=0.0)
    parser.add_argument("--max-frames", type=int, default=0)
    parser.add_argument("--observed-at", default="", help="timezone-aware ISO timestamp for source time zero")
    parser.add_argument("--realtime", dest="realtime", action="store_true")
    parser.add_argument("--no-realtime", dest="realtime", action="store_false")
    parser.set_defaults(realtime=True)
    return parser


def run_acceptance(
    args: argparse.Namespace,
    *,
    detector_factory: Optional[Callable[..., Any]] = None,
    tracker_factory: Optional[Callable[..., Any]] = None,
) -> Tuple[int, Path, Dict[str, Any]]:
    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(input_path)
    if not input_path.is_file() and not input_path.is_dir():
        raise ValueError("input must be a video file or image directory")
    if args.fps <= 0 or args.queue_size <= 0 or args.sensor_window < 0:
        raise ValueError("fps/queue-size must be positive and sensor-window non-negative")
    if args.min_fps < 0 or not 0 <= args.max_drop_rate <= 1 or args.max_p95_ms < 0:
        raise ValueError("invalid pass/fail thresholds")
    if args.gt_ppe_start is not None and args.gt_ppe_start < 0:
        raise ValueError("gt-ppe-start must be non-negative")

    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", run_id):
        raise ValueError("run-id may contain only letters, digits, dot, underscore and dash")
    run_dir = out_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    last_pass_path = out_root / "last_pass.json"
    previous = _read_json(last_pass_path) or {}
    rollback = {"previous_pass": previous.get("manifest"), "previous_events": previous.get("events")}

    run_started_at = datetime.now(timezone.utc)
    observed_at = _parse_time(args.observed_at) if args.observed_at else run_started_at
    input_evidence = _input_manifest(input_path)
    sensor_path = Path(args.sensor_jsonl) if args.sensor_jsonl else None
    if sensor_path is not None and not sensor_path.is_file():
        raise FileNotFoundError(sensor_path)
    sensor_rows = _load_sensor_rows(sensor_path)

    detector_records: List[Dict[str, Any]] = []
    if detector_factory is None:
        weights = Path(args.weights)
        if not weights.is_file():
            raise FileNotFoundError(f"local YOLO weights not found: {weights}")
        detector = RealYoloDetector(weights, imgsz=args.imgsz, conf=args.conf)
    else:
        weights = None
        detector = detector_factory(args)
    if args.gt_ppe_start is not None:
        detector = SequencePpeGroundTruthDetector(detector, ppe_start_seconds=args.gt_ppe_start)
    detector = EvidenceDetector(detector, detector_records)

    if tracker_factory is None:
        tracking_config_path = ROOT / "configs" / "tracking.json"
        tracker = TrackingEngine(config=load_tracking_config(tracking_config_path))
    else:
        tracking_config_path = None
        tracker = tracker_factory()
    sensor_provider = EvidenceSensorProvider(sensor_rows, observed_at, args.sensor_window) if sensor_path else None
    analyzer = EvidenceAnalyzer(
        detector,
        tracker=tracker,
        sensor_provider=sensor_provider,
        config={
            "queue": {"max_frames": args.queue_size},
            "slow_path": {"tasks": []},
            "runtime": {"source_fps": max(1, int(round(args.fps)))},
        },
        observation_start=observed_at,
    )
    source = input_path if input_path.is_file() else _image_frames(input_path, args.fps, observed_at)
    try:
        stats = analyzer.run(
            source,
            duration=args.duration or None,
            max_frames=args.max_frames or None,
            realtime=args.realtime,
        )
    finally:
        analyzer.close()

    sensor_required = args.require_sensor or sensor_path is not None
    gates = evaluate_gates(
        stats,
        args.expect_event,
        min_fps=args.min_fps,
        max_drop_rate=args.max_drop_rate,
        max_p95_ms=args.max_p95_ms,
        require_sensor=sensor_required,
    )
    status = "passed" if all(gates.values()) else "failed"
    events_path = run_dir / "events.json"
    evidence_path = run_dir / "evidence.jsonl"
    _write_json(events_path, {
        "event_count": stats["event_count"],
        "events_by_type": stats["events_by_type"],
        "events": stats["events"],
    })

    detector_by_frame = {row["frame_index"]: row for row in detector_records}
    sensor_by_frame = {row["frame_index"]: row for row in (sensor_provider.records if sensor_provider else [])}
    with evidence_path.open("w", encoding="utf-8") as handle:
        for result in analyzer.frame_evidence:
            index = result["frame_index"]
            row = {
                "frame_index": index,
                "timestamp": result["timestamp"],
                "latency_ms": result["latency_ms"],
                "detector": {
                    "status": result["detector_status"],
                    "detections": detector_by_frame.get(index, {}).get("detections", []),
                },
                "tracker": {"status": result["tracking_status"], "tracks": result["tracks"]},
                "rules": {"events": result["events"]},
                "sensor": {
                    "status": result["fusion_status"],
                    "events": sensor_by_frame.get(index, {}).get("sensors", []),
                },
            }
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    base_detector = _unwrap_detector(detector.detector)
    detector_classes = sorted(str(value) for value in getattr(base_detector, "class_names", {}).values())
    manifest: Dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "status": status,
        "started_at": run_started_at.isoformat(),
        "source_time_zero": observed_at.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "input": input_evidence,
        "detector": {
            "backend": type(base_detector).__name__,
            "weights": str(weights.resolve()) if weights else None,
            "weights_sha256": _sha256_file(weights) if weights else None,
            "class_names": detector_classes,
            "gt_ppe_start_seconds": args.gt_ppe_start,
            "status_counts": _status_counts(stats, "detector"),
            "calls": stats["counters"].get("detector_calls", 0),
        },
        "tracker": {
            "config": str(tracking_config_path.resolve()) if tracking_config_path else "injected",
            "config_sha256": _sha256_file(tracking_config_path) if tracking_config_path else None,
            "status_counts": _status_counts(stats, "tracking"),
            "frames_with_tracks": stats["counters"].get("frames_with_tracks", 0),
        },
        "rules": {
            "expected_events": sorted(set(args.expect_event)),
            "events_by_type": stats["events_by_type"],
            "event_count": stats["event_count"],
        },
        "sensor": {
            "provider": str(sensor_path.resolve()) if sensor_path else "unavailable",
            "provider_sha256": _sha256_file(sensor_path) if sensor_path else None,
            "rows": len(sensor_rows),
            "required": sensor_required,
            "status_counts": _status_counts(stats, "fusion"),
        },
        "metrics": {
            "frames_processed": stats["frames_processed"],
            "analysis_fps": stats["analysis_fps"],
            "latency_ms": stats["latency_ms"],
            "queue": stats["queue"],
        },
        "gates": gates,
        "artifacts": {
            "events": {"path": str(events_path.resolve()), "sha256": _sha256_file(events_path)},
            "evidence": {"path": str(evidence_path.resolve()), "sha256": _sha256_file(evidence_path)},
        },
        "rollback_pointer": rollback,
        "degradations": stats["degradations"],
    }
    manifest_path = run_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    rollback.update({"current_run": str(manifest_path.resolve()), "current_status": status})
    _write_json(run_dir / "rollback_pointer.json", rollback)
    _write_json(out_root / "rollback_pointer.json", rollback)
    if status == "passed":
        _write_json(last_pass_path, {
            "manifest": str(manifest_path.resolve()),
            "events": str(events_path.resolve()),
            "accepted_at": manifest["finished_at"],
        })
    print(
        f"[acceptance] {status}; run={run_dir} fps={stats['analysis_fps']:.3f} "
        f"frames={stats['frames_processed']} events={stats['event_count']}"
    )
    return (0 if status == "passed" else 1), manifest_path, manifest


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        code, _, _ = run_acceptance(args)
    except (OSError, ValueError, json.JSONDecodeError) as err:
        print(f"[acceptance] error: {err}", file=sys.stderr)
        return 2
    return code


if __name__ == "__main__":
    raise SystemExit(main())

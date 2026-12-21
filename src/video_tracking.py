"""Independent sequential video tracking path.

This module intentionally does not use the sparse image pipeline. It decodes a
video frame by frame, calls an external detector, and feeds every frame to
``TrackingEngine``. The detector owns model loading; this module never downloads
weights and does not assume any particular detector class list.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Union

from tracking import TrackingEngine


Detector = Callable[[Any], Any]


def _write_output(output_path: Optional[Union[str, Path]], payload: Mapping[str, Any]) -> None:
    if output_path is None:
        return
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _unavailable(
    video_path: Union[str, Path],
    output_path: Optional[Union[str, Path]],
    reason: str,
    *,
    frames_processed: int = 0,
    events: Optional[list[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    payload = {
        "status": "unavailable",
        "video": str(video_path),
        "frames_processed": frames_processed,
        "track_ids": [],
        "events": events or [],
        "reason": reason,
    }
    _write_output(output_path, payload)
    return payload


def run_video_tracking(
    video_path: Union[str, Path],
    detector: Optional[Detector],
    output_path: Optional[Union[str, Path]] = None,
    *,
    config: Optional[Union[Mapping[str, Any], str, Path]] = None,
    config_path: Optional[Union[str, Path]] = None,
    engine: Optional[TrackingEngine] = None,
) -> Dict[str, Any]:
    """Track every decoded frame and write RiskFinding-shaped event JSON.

    ``detector(frame_bgr)`` must return detection mappings/objects understood by
    ``TrackingEngine.update`` (``bbox``, ``class_name``/``label``, ``confidence``,
    optional ``ppe_missing``). Supplying ``engine`` is primarily useful for tests;
    otherwise a real lazy-loaded Supervision + ByteTrack engine is constructed.
    """
    if not callable(detector):
        return _unavailable(video_path, output_path, "detector callable is required")

    try:
        import cv2
    except ImportError as exc:
        return _unavailable(video_path, output_path, f"missing dependency: {exc}")

    path = Path(video_path)
    if not path.is_file():
        return _unavailable(video_path, output_path, f"video not found: {path}")

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        return _unavailable(video_path, output_path, f"cannot open video: {path}")

    # 从引擎构造开始就要受 try/finally 保护：配置非法、probe 失败或 reset 抛错时，
    # 已打开的 VideoCapture 也必须 release（否则相机连接/FD 泄漏）。
    tracking_engine = None
    fps = 0.0
    frame_index = 0
    events: list[Dict[str, Any]] = []
    track_ids: set[Union[int, str]] = set()
    failure = ""

    try:
        tracking_engine = engine or TrackingEngine(config=config, config_path=config_path)
        probe = tracking_engine.probe()
        if probe.status != "ok":
            return _unavailable(video_path, output_path, f"tracking backend unavailable: {probe.reason}")

        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0.0:
            fps = 30.0

        tracking_engine.reset()
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            height, width = frame.shape[:2]
            timestamp = float(capture.get(cv2.CAP_PROP_POS_MSEC) or 0.0) / 1000.0
            if timestamp <= 0.0:
                timestamp = frame_index / fps
            try:
                detections = detector(frame)
                result = tracking_engine.update(
                    detections,
                    timestamp=timestamp,
                    frame_size=(width, height),
                )
            except Exception as exc:  # noqa: BLE001 - external detector failure is explicit
                failure = f"detector failed at frame {frame_index}: {exc}"
                break
            if result.status != "ok":
                failure = f"tracking failed at frame {frame_index}: {result.reason}"
                break
            for track in result.tracks:
                if track.get("track_id") is not None:
                    track_ids.add(track["track_id"])
            for event in result.events:
                events.append({
                    "frame_index": frame_index,
                    "timestamp": timestamp,
                    **event.to_event_dict(),
                })
            frame_index += 1
    finally:
        capture.release()
        if tracking_engine is not None:
            try:
                tracking_engine.reset()
            except Exception:  # noqa: BLE001 - 清理失败不能掩盖真实结果/异常
                pass

    if not failure and frame_index == 0:
        failure = "no frames decoded"
    payload: Dict[str, Any] = {
        "status": "unavailable" if failure else "ok",
        "video": str(path),
        "frames_processed": frame_index,
        "fps": fps,
        "track_ids": sorted(track_ids, key=str),
        "events": events,
        "reason": failure,
    }
    try:
        _write_output(output_path, payload)
    except OSError as exc:
        payload["status"] = "unavailable"
        payload["reason"] = f"cannot write event JSON: {exc}"
    return payload

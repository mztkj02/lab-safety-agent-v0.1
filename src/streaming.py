"""Bounded fast/slow video analysis built on the existing tracking and fusion code.

Fast path (every processed frame): external detector -> ByteTrack -> zone rules ->
sensor fusion.  Slow path (keyframes/candidates only): injected VLM/OCR/chemical
phase callables, with cooldown and a bounded pending-job count.

The reader never waits for inference: a full frame queue drops its oldest frame.
Missing detectors/models/sensors are reported as unavailable; this module never
invents person, smoke, flame, or sensor observations.
"""
from __future__ import annotations

import copy
import json
import math
import queue
import re
import threading
import time
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Deque, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from sensor_fusion import _parse_timestamp, fuse_events
from tracking import TrackingEngine, _normalise_rows


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "streaming.json"
DEFAULT_TRACKING_CONFIG_PATH = PROJECT_ROOT / "configs" / "tracking.json"
_STOP = object()
#: 慢路径单个 callable（VLM/OCR/chemical_phase）的默认超时；<=0/None 关闭超时。
DEFAULT_SLOW_TASK_TIMEOUT_S = 120.0
#: event_sink 队列的默认上限；0 表示不设上限（旧行为）。满了丢新事件并计数/降级。
DEFAULT_EVENT_QUEUE_MAXSIZE = 10000


class _SlowTaskTimeout(TimeoutError):
    """单个慢任务调用超过 slow_path.task_timeout_seconds。"""


class _SlowTaskCancelled(RuntimeError):
    """close() 主动放弃仍在等待的慢任务（daemon 辅助线程可能仍存活到它自己返回）。"""


def _positive_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _nonnegative_float(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite non-negative number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite non-negative number") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a finite non-negative number")
    return number


def _merge(default: Mapping[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    result = dict(default)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(result.get(key), Mapping):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_streaming_config(path: Optional[str | Path] = None) -> Dict[str, Any]:
    """Load and validate streaming config; a mapping can be merged by the caller."""
    config_path = DEFAULT_CONFIG_PATH if path is None else Path(path)
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("streaming config must be a JSON object")
    return payload


def _validate_config(payload: Mapping[str, Any]) -> Dict[str, Any]:
    config = dict(payload)
    queue = config.get("queue")
    keyframes = config.get("keyframes")
    slow = config.get("slow_path")
    events = config.get("events")
    sensors = config.get("sensor_fusion")
    runtime = config.get("runtime")
    for name, value in (
        ("queue", queue), ("keyframes", keyframes), ("slow_path", slow),
        ("events", events), ("sensor_fusion", sensors), ("runtime", runtime),
    ):
        if not isinstance(value, Mapping):
            raise ValueError(f"{name} must be an object")
    if queue.get("policy") != "latest_wins":
        raise ValueError("queue.policy must be 'latest_wins'")
    _positive_int("queue.max_frames", queue.get("max_frames", 2))
    _nonnegative_float("keyframes.interval_seconds", keyframes.get("interval_seconds", 5.0))
    _nonnegative_float("keyframes.scene_diff_threshold", keyframes.get("scene_diff_threshold", 2.5))
    _positive_int("slow_path.max_workers", slow.get("max_workers", 2))
    _positive_int("slow_path.max_pending", slow.get("max_pending", 2))
    _nonnegative_float("slow_path.cooldown_seconds", slow.get("cooldown_seconds", 10.0))
    slow_timeout = slow.get("task_timeout_seconds", DEFAULT_SLOW_TASK_TIMEOUT_S)
    if slow_timeout is not None:
        _nonnegative_float("slow_path.task_timeout_seconds", slow_timeout)
    tasks = slow.get("tasks", ["vlm", "ocr", "chemical_phase"])
    if not isinstance(tasks, list) or any(task not in {"vlm", "ocr", "chemical_phase"} for task in tasks):
        raise ValueError("slow_path.tasks contains an unknown task")
    _nonnegative_float("events.dedup_window_seconds", events.get("dedup_window_seconds", 30.0))
    classes = events.get("detector_event_classes", ["smoke", "flame"])
    if not isinstance(classes, list) or any(not str(item).strip() for item in classes):
        raise ValueError("events.detector_event_classes must be a list of non-empty names")
    sink_maxsize = events.get("sink_queue_maxsize", DEFAULT_EVENT_QUEUE_MAXSIZE)
    if isinstance(sink_maxsize, bool) or not isinstance(sink_maxsize, int) or sink_maxsize < 0:
        raise ValueError("events.sink_queue_maxsize must be a non-negative integer")
    _nonnegative_float("sensor_fusion.time_window_seconds", sensors.get("time_window_seconds", 30.0))
    _nonnegative_float("sensor_fusion.alarm_cooldown_seconds", sensors.get("alarm_cooldown_seconds", 60.0))
    _nonnegative_float("runtime.duration_seconds", runtime.get("duration_seconds", 0.0))
    _positive_int("runtime.source_fps", runtime.get("source_fps", 30))
    return config


def _status_rank(value: Any) -> int:
    return {"rejected": 0, "simulated": 1, "uncertain": 2, "candidate": 3, "confirmed": 4}.get(
        str(value or "").strip().casefold(), 0
    )


def _severity_rank(value: Any) -> int:
    return {"uncertain": 0, "low": 1, "medium": 2, "high": 3}.get(str(value or "").strip().casefold(), 0)


def _percentile(values: Sequence[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _later_timestamp(existing: Any, incoming: Any) -> Any:
    """ST-03: 事件时间字段只增不减；解析失败时退回字符串比较。"""
    if incoming is None or incoming == "":
        return existing
    if existing is None or existing == "":
        return incoming
    try:
        return incoming if _parse_timestamp(incoming) >= _parse_timestamp(existing) else existing
    except (TypeError, ValueError, OverflowError):
        return incoming if str(incoming) > str(existing) else existing


_URL_USERINFO_RE = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*://)([^\s/@:]+)(?::[^\s/@]*)?@")


_URL_SENSITIVE_QUERY_RE = re.compile(
    r"(?i)([?&](?:token|pass|password|pwd|key|api_key|apikey|access_token|secret|sig|signature|auth)=)([^&#\s]+)"
)


def _redact_url_credentials(text: Any) -> str:
    """ST-04 + R2-STREAM-02: 错误文本/ stats 里不要把 userinfo 或 ?token=/&pass= 原样带出去。"""
    out = _URL_USERINFO_RE.sub(r"\1***:***@", str(text))
    return _URL_SENSITIVE_QUERY_RE.sub(r"\1***", out)


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        try:
            return _jsonable(to_dict())
        except Exception:  # noqa: BLE001
            pass
    return repr(value)


def _frame_signature(image: Any) -> Any:
    """Return a small grayscale signature, or None when image libraries are absent."""
    try:
        import cv2
        import numpy as np

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        return cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA)
    except Exception:  # noqa: BLE001 - signature is an optimization, not evidence
        try:
            import numpy as np

            array = np.asarray(image)
            if array.ndim == 3:
                array = array.mean(axis=2)
            return array[:: max(1, array.shape[0] // 32), :: max(1, array.shape[1] // 32)][:32, :32]
        except Exception:  # noqa: BLE001
            return None


def _scene_diff(left: Any, right: Any) -> float:
    if left is None or right is None or getattr(left, "shape", None) != getattr(right, "shape", None):
        return float("inf")
    try:
        import numpy as np

        return float(np.abs(left.astype(np.float32) - right.astype(np.float32)).mean())
    except Exception:  # noqa: BLE001
        return float("inf")


@dataclass
class StreamFrame:
    """One owned BGR frame plus source-time and UTC observation time."""

    index: int
    image: Any
    timestamp: float
    observed_at: datetime
    captured_at: float = field(default_factory=time.perf_counter)

    def __post_init__(self) -> None:
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("observed_at must be timezone-aware")


@dataclass
class FrameResult:
    frame_index: int
    timestamp: float
    latency_ms: float
    detector_status: str
    tracking_status: str
    fusion_status: str
    tracks: List[Dict[str, Any]] = field(default_factory=list)
    events: List[Dict[str, Any]] = field(default_factory=list)
    slow_scheduled: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "frame_index": self.frame_index,
            "timestamp": self.timestamp,
            "latency_ms": self.latency_ms,
            "detector_status": self.detector_status,
            "tracking_status": self.tracking_status,
            "fusion_status": self.fusion_status,
            "tracks": self.tracks,
            "events": self.events,
            "slow_scheduled": self.slow_scheduled,
        }


class LatestFrameQueue:
    """A bounded FIFO whose overflow policy is always newest-wins."""

    def __init__(self, max_frames: int):
        self.max_frames = _positive_int("max_frames", max_frames)
        self._queue: queue.Queue[Any] = queue.Queue(maxsize=self.max_frames)
        self._lock = threading.RLock()
        self._closed = False
        self._produced = 0
        self._dropped = 0
        self._current_frames = 0
        self._max_length = 0
        self._length_sum = 0
        self._samples = 0

    def _sample(self) -> None:
        with self._lock:
            length = self._current_frames
            self._max_length = max(self._max_length, length)
            self._length_sum += length
            self._samples += 1

    def offer(self, frame: Any, *, count: bool = True) -> bool:
        """Never wait for the consumer.  A full queue loses its oldest frame."""
        with self._lock:
            if count:
                self._produced += 1
                if self._closed:
                    self._dropped += 1
                    return False
            try:
                self._queue.put_nowait(frame)
            except queue.Full:
                try:
                    oldest = self._queue.get_nowait()
                    if oldest is not _STOP:
                        self._current_frames -= 1
                    self._dropped += 1
                except queue.Empty:
                    pass
                try:
                    self._queue.put_nowait(frame)
                except queue.Full:
                    self._dropped += 1
                    return False
            if count:
                self._current_frames += 1
            self._sample()
            return True

    def get(self, timeout: float = 0.2) -> Any:
        item = self._queue.get(timeout=timeout)
        with self._lock:
            if item is not _STOP:
                self._current_frames -= 1
        self._sample()
        return item

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self.offer(_STOP, count=False)

    def discard_pending(self, current: Any = _STOP) -> int:
        with self._lock:
            count = 1 if current is not _STOP else 0
            while True:
                try:
                    item = self._queue.get_nowait()
                except queue.Empty:
                    break
                if item is not _STOP:
                    count += 1
            self._current_frames = 0
            self._dropped += count
            return count

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "capacity": self.max_frames,
                "current": self._current_frames,
                "max": self._max_length,
                "average": round(self._length_sum / self._samples, 4) if self._samples else 0.0,
                "produced": self._produced,
                "dropped": self._dropped,
                "drop_rate": round(self._dropped / self._produced, 6) if self._produced else 0.0,
                "policy": "latest_wins",
                "producer_blocks_on_full": False,
            }


class StreamingAnalyzer:
    """Run one camera/video/iterable source with isolated reader and slow workers."""

    def __init__(
        self,
        detector: Optional[Callable[[Any], Any]],
        *,
        config: Optional[Mapping[str, Any]] = None,
        config_path: Optional[str | Path] = None,
        tracker: Optional[TrackingEngine] = None,
        vlm: Optional[Callable[[Any, Dict[str, Any]], Any]] = None,
        ocr: Optional[Callable[[Any, Dict[str, Any]], Any]] = None,
        chemical_phase: Optional[Callable[[Any, Dict[str, Any]], Any]] = None,
        sensor_provider: Optional[Callable[[StreamFrame], Sequence[Any]]] = None,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        observation_start: Optional[datetime] = None,
        scenario: str = "chemistry_lab",
        clock: Callable[[], float] = time.perf_counter,
    ):
        if (
            detector is not None
            and not callable(detector)
            and not callable(getattr(detector, "detect", None))
            and not callable(getattr(detector, "detect_frame", None))
        ):
            raise TypeError("detector must be callable or expose detect(frame)")
        for name, task in (("vlm", vlm), ("ocr", ocr), ("chemical_phase", chemical_phase)):
            if task is not None and not callable(task):
                raise TypeError(f"{name} must be callable")
        if sensor_provider is not None and not callable(sensor_provider):
            raise TypeError("sensor_provider must be callable")
        if event_sink is not None and not callable(event_sink):
            raise TypeError("event_sink must be callable")
        if not callable(clock):
            raise TypeError("clock must be callable")

        defaults = load_streaming_config(DEFAULT_CONFIG_PATH)
        file_overrides = load_streaming_config(config_path) if config_path is not None else {}
        self.config = _validate_config(_merge(_merge(defaults, file_overrides), config or {}))
        self.detector = detector
        self.tracker = tracker or TrackingEngine(config_path=DEFAULT_TRACKING_CONFIG_PATH)
        self.vlm = vlm
        self.ocr = ocr
        self.chemical_phase = chemical_phase
        self.sensor_provider = sensor_provider
        self.event_sink = event_sink
        self.scenario = scenario
        self._clock = clock
        self._observation_start = observation_start or datetime.now(timezone.utc)
        if self._observation_start.tzinfo is None or self._observation_start.utcoffset() is None:
            raise ValueError("observation_start must be timezone-aware")

        queue_config = self.config["queue"]
        self._queue = LatestFrameQueue(queue_config["max_frames"])
        slow_config = self.config["slow_path"]
        slow_timeout = slow_config.get("task_timeout_seconds", DEFAULT_SLOW_TASK_TIMEOUT_S)
        self._slow_task_timeout_s: Optional[float] = (
            None if slow_timeout is None or float(slow_timeout) <= 0 else float(slow_timeout)
        )
        self._executor = ThreadPoolExecutor(
            max_workers=slow_config["max_workers"], thread_name_prefix="stream-slow"
        )
        self._tasks = {"vlm": vlm, "ocr": ocr, "chemical_phase": chemical_phase}
        self._enabled_tasks = set(slow_config["tasks"])
        self._event_classes = {str(item).strip().casefold() for item in self.config["events"]["detector_event_classes"]}

        self._lock = threading.RLock()
        self._slow_lock = threading.Lock()
        self._counter_lock = threading.Lock()
        self._stop = threading.Event()
        self._slow_abort = threading.Event()
        self._started = False
        self._closed = False
        self._realtime = False
        self._started_at = 0.0
        self._finished_at = 0.0
        self._reader_thread: Optional[threading.Thread] = None
        self._worker_thread: Optional[threading.Thread] = None
        self._source_error = ""

        self._last_signature: Any = None
        self._last_keyframe_timestamp: Optional[float] = None
        self._last_slow_at: Dict[str, float] = {}
        self._slow_pending = 0
        self._recent_visual_events: Deque[Dict[str, Any]] = deque(maxlen=256)
        self._events: Deque[Dict[str, Any]] = deque(maxlen=1000)
        self._event_index: Dict[str, Dict[str, Any]] = {}
        self._last_event_at: Dict[str, float] = {}
        self._slow_results: Deque[Dict[str, Any]] = deque(maxlen=100)
        self._event_seq = 0
        self._degradations: Dict[str, str] = {}
        self._latencies_ms: Deque[float] = deque(maxlen=10000)
        self._slow_latencies_ms: Deque[float] = deque(maxlen=1000)
        self._counters: Counter[str] = Counter()
        self._event_sink_maxsize = int(
            self.config["events"].get("sink_queue_maxsize", DEFAULT_EVENT_QUEUE_MAXSIZE)
        )
        self._event_queue: queue.Queue[tuple[Optional[Dict[str, Any]], Optional[threading.Event]]] = (
            queue.Queue(maxsize=self._event_sink_maxsize)
            if self._event_sink_maxsize > 0
            else queue.Queue()
        )
        self._event_state_lock = threading.Lock()
        self._event_closed = False
        self._event_thread: Optional[threading.Thread] = None
        if self.event_sink is not None:
            self._event_thread = threading.Thread(target=self._event_loop, name="stream-events", daemon=True)
            self._event_thread.start()

    # ------------------------------------------------------------ lifecycle

    def start(
        self,
        source: Any,
        *,
        duration: Optional[float] = None,
        max_frames: Optional[int] = None,
        realtime: bool = False,
    ) -> "StreamingAnalyzer":
        if self._started:
            raise RuntimeError("a StreamingAnalyzer instance accepts only one source")
        if self._closed:
            raise RuntimeError("analyzer is closed")
        duration = self.config["runtime"]["duration_seconds"] if duration is None else _nonnegative_float("duration", duration)
        max_frames = max_frames or 0
        if max_frames and (isinstance(max_frames, bool) or not isinstance(max_frames, int) or max_frames <= 0):
            raise ValueError("max_frames must be a positive integer")
        self._started = True
        self._realtime = bool(realtime)
        self._started_at = self._clock()
        self._worker_thread = threading.Thread(target=self._worker_loop, name="stream-fast", daemon=True)
        self._reader_thread = threading.Thread(
            target=self._reader_loop, args=(source, duration, max_frames, realtime), name="stream-reader", daemon=True
        )
        self._worker_thread.start()
        self._reader_thread.start()
        return self

    def wait(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        if not self._started:
            raise RuntimeError("start() must be called first")
        self._worker_thread.join(timeout)
        if self._worker_thread.is_alive():
            raise TimeoutError("fast worker did not stop before timeout")
        self._reader_thread.join(timeout)
        if self._reader_thread.is_alive():
            raise TimeoutError("reader did not stop before timeout")
        return self.stats()

    def run(
        self, source: Any, *, duration: Optional[float] = None, max_frames: Optional[int] = None,
        realtime: bool = False,
    ) -> Dict[str, Any]:
        return self.start(source, duration=duration, max_frames=max_frames, realtime=realtime).wait()

    def stop(self) -> None:
        self._stop.set()
        self._queue.close()

    def flush_events(self, timeout: Optional[float] = None) -> None:
        """Wait until all previously queued event-sink callbacks have finished."""
        with self._event_state_lock:
            if (
                self._event_closed or self._event_thread is None
                or not self._event_thread.is_alive()
            ):
                return
            barrier = threading.Event()
            try:
                self._event_queue.put((None, barrier), timeout=timeout)
            except queue.Full:
                raise TimeoutError("event dispatcher queue full before flush timeout")
        if not barrier.wait(timeout):
            raise TimeoutError("event dispatcher did not flush before timeout")

    def close(self) -> None:
        if self._closed:
            return
        self.stop()
        if self._started:
            if threading.current_thread() is self._worker_thread:
                raise RuntimeError("close() cannot run inside the fast worker thread")
            # Do not reset the tracker or shut down the slow executor while the
            # fast worker can still submit/emit. A stuck detector makes close wait.
            self._worker_thread.join()
            self._reader_thread.join(timeout=1.0)
        # r896 ST-01: 不再无限等挂死的慢任务；等待中的慢调用立刻放弃，
        # 排队中的慢任务在 _call_slow_task 开头看到 abort 直接取消。
        self._slow_abort.set()
        self._executor.shutdown(wait=True)
        if self._event_thread is not None:
            with self._event_state_lock:
                if threading.current_thread() is self._event_thread:
                    raise RuntimeError("close() cannot run inside the event dispatcher thread")
                self._event_closed = True
                try:
                    self._event_queue.put_nowait((None, None))
                except queue.Full:
                    # R2-STREAM-01：sink 卡住且队列满时，阻塞 put 会让 close 永久挂死。
                    # 关闭时未送达事件本来就只能丢 → 清空队列再放哨兵。
                    try:
                        while True:
                            _dropped = self._event_queue.get_nowait()
                            # R7-A-02：被丢的可能有并发 flush_events() 的 barrier，必须 set 否则永久挂。
                            if (isinstance(_dropped, tuple) and len(_dropped) == 2
                                    and _dropped[0] is None and _dropped[1] is not None):
                                try:
                                    _dropped[1].set()
                                except Exception:  # noqa: BLE001
                                    pass
                    except queue.Empty:
                        pass
                    try:
                        self._event_queue.put_nowait((None, None))
                    except queue.Full:
                        pass
            self._event_thread.join(timeout=2.0)
            if self._event_thread.is_alive():
                # R7-A-03：close 已超时返回 → 之后不再把排队事件交给 event_sink。
                self._event_abandoned = True
        try:
            self.tracker.reset()
        except Exception:  # noqa: BLE001 - shutdown must still complete
            pass
        self._closed = True

    def __enter__(self) -> "StreamingAnalyzer":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # ------------------------------------------------------------ reader / worker isolation

    def _event_loop(self) -> None:
        while True:
            try:
                row, barrier = self._event_queue.get(timeout=0.1)
            except queue.Empty:
                if self._event_closed:  # R2-STREAM-01：哨兵没入队也能在关闭后退出
                    break
                continue
            if row is None:
                if barrier is not None:
                    barrier.set()
                    continue
                break
            if getattr(self, "_event_abandoned", False):
                if barrier is not None:
                    barrier.set()
                break
            try:
                self.event_sink(row)
            except Exception as exc:  # noqa: BLE001 - sink failures are visible but non-fatal
                self._degrade("event_sink", f"{type(exc).__name__}: {exc}")
            finally:
                if barrier is not None:
                    barrier.set()

    def _reader_loop(self, source: Any, duration: float, max_frames: int, realtime: bool) -> None:
        capture = None
        try:
            if isinstance(source, (str, Path)) and str(source).strip().isdigit():
                source = int(str(source).strip())
            if isinstance(source, bool):
                raise TypeError("camera source must be an integer, not bool")
            if isinstance(source, int) or isinstance(source, (str, Path)):
                try:
                    import cv2
                except Exception as exc:  # noqa: BLE001
                    raise RuntimeError(f"video/camera source requires opencv-python: {exc}") from exc
                target = source if isinstance(source, int) else str(source)
                if isinstance(source, (str, Path)) and "://" not in str(source) and not Path(source).is_file():
                    raise FileNotFoundError(f"video not found: {_redact_url_credentials(source)}")
                capture = cv2.VideoCapture(target)
                if not capture.isOpened():
                    raise RuntimeError(f"cannot open video/camera source: {_redact_url_credentials(source)}")
                if isinstance(source, int):
                    try:
                        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    except Exception:  # noqa: BLE001
                        pass
                fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
                if fps <= 0:
                    fps = float(self.config["runtime"]["source_fps"])
                wall_started = self._clock()
                pace_origin: Optional[float] = None
                index = 0
                while not self._stop.is_set():
                    ok, image = capture.read()
                    if not ok:
                        break
                    source_timestamp = float(capture.get(cv2.CAP_PROP_POS_MSEC) or 0.0) / 1000.0
                    if source_timestamp <= 0:
                        source_timestamp = index / fps
                    if isinstance(source, int):
                        if duration > 0 and self._clock() - wall_started >= duration:
                            break
                        observed_at = datetime.now(timezone.utc)
                    else:
                        if duration > 0 and source_timestamp >= duration:
                            break
                        observed_at = self._observation_start + timedelta(seconds=source_timestamp)
                        if realtime:
                            if pace_origin is None:
                                pace_origin = source_timestamp
                            delay = wall_started + (source_timestamp - pace_origin) - self._clock()
                            if delay > 0:
                                self._stop.wait(delay)
                    self._queue.offer(StreamFrame(index, image, source_timestamp, observed_at))
                    index += 1
                    if max_frames and index >= max_frames:
                        break
                return

            if isinstance(source, (str, bytes)) or not hasattr(source, "__iter__"):
                raise TypeError("source must be a video path, camera index, or iterable of frames")
            fps = float(self.config["runtime"]["source_fps"])
            wall_started = self._clock()
            pace_origin: Optional[float] = None
            # R2-STREAM-03：迭代源 next() 可能永久阻塞 → daemon feeder + 有界队列，reader 可被 stop 打断。
            _iter_q: "queue.Queue[Any]" = queue.Queue(maxsize=1)
            _iter_done = threading.Event()
            _iter_stop = threading.Event()  # R7-A-01：限额/结束要停 feeder，不能继续预取
            _iter_credit = threading.Semaphore(0)  # R8-A-02：reader 要一项才拉一项（零预取）
            _iter_err: List[BaseException] = []
            _iter_limited = False

            def _feed_iter() -> None:
                _it = iter(source)
                try:
                    while not self._stop.is_set() and not _iter_stop.is_set():
                        if not _iter_credit.acquire(timeout=0.1):
                            continue
                        if self._stop.is_set() or _iter_stop.is_set():
                            break
                        try:
                            _item = next(_it)
                        except StopIteration:
                            break
                        while not self._stop.is_set() and not _iter_stop.is_set():
                            try:
                                _iter_q.put(_item, timeout=0.1)
                                break
                            except queue.Full:
                                continue
                except BaseException as exc:  # noqa: BLE001
                    _iter_err.append(exc)
                finally:
                    _iter_done.set()

            threading.Thread(target=_feed_iter, name="stream-iter-feeder", daemon=True).start()
            index = 0
            _want = False
            try:
                while not self._stop.is_set():
                    if not _want:
                        _iter_credit.release()
                        _want = True
                    try:
                        item = _iter_q.get(timeout=0.1)
                    except queue.Empty:
                        if _iter_done.is_set():
                            break
                        continue
                    _want = False
                    if isinstance(item, StreamFrame):
                        frame = item
                    else:
                        timestamp = index / fps
                        frame = StreamFrame(index, item, timestamp, self._observation_start + timedelta(seconds=timestamp))
                    index += 1
                    if realtime:
                        if pace_origin is None:
                            pace_origin = frame.timestamp
                        delay = wall_started + (frame.timestamp - pace_origin) - self._clock()
                        if delay > 0:
                            self._stop.wait(delay)
                    self._queue.offer(frame)
                    if max_frames and index >= max_frames:
                        _iter_limited = True
                        break
                    if duration > 0 and frame.timestamp >= duration:
                        _iter_limited = True
                        break
                if _iter_err and not _iter_limited:
                    raise _iter_err[0]
            finally:
                # R8-A-05：异常路径也要停 feeder（之前只在正常 break 后 set）
                _iter_stop.set()
        except Exception as exc:  # noqa: BLE001 - source failures are explicit degraded results
            self._source_error = _redact_url_credentials(f"{type(exc).__name__}: {exc}")
            self._degrade("source", self._source_error)
        finally:
            if capture is not None:
                capture.release()
            self._queue.close()

    def _worker_loop(self) -> None:
        try:
            while True:
                try:
                    item = self._queue.get(timeout=0.2)
                except queue.Empty:
                    if self._stop.is_set():
                        break
                    continue
                if item is _STOP:
                    break
                if self._stop.is_set():
                    self._queue.discard_pending(item)
                    break
                try:
                    self.process_frame(item)
                except Exception as exc:  # noqa: BLE001 - one bad frame must not kill the stream
                    self._count("frame_errors")
                    self._degrade("frame_worker", f"{type(exc).__name__}: {exc}")
        finally:
            self._finished_at = self._clock()

    # ------------------------------------------------------------ fast path

    def process_frame(self, frame: StreamFrame) -> FrameResult:
        self._count("frames_processed")
        rows: List[Dict[str, Any]] = []
        detector_status = "ok"
        if self.detector is None:
            detector_status = "unavailable"
            self._degrade("detector", "no detector injected; person/smoke/flame observations are unavailable")
        else:
            try:
                self._count("detector_calls")
                detect_frame = getattr(self.detector, "detect_frame", None)
                if callable(detect_frame):
                    raw = detect_frame(frame)
                else:
                    raw = self.detector(frame.image) if callable(self.detector) else self.detector.detect(frame.image)
                rows = _normalise_rows(raw, require_track_id=False)
            except Exception as exc:  # noqa: BLE001 - external detector failure is explicit
                detector_status = "error"
                self._count("detector_errors")
                self._degrade("detector", f"{type(exc).__name__}: {exc}")

        tracking_status = "unavailable"
        tracks: List[Dict[str, Any]] = []
        track_events: List[Any] = []
        if detector_status == "ok":
            try:
                shape = getattr(frame.image, "shape", ())
                frame_size = (int(shape[1]), int(shape[0])) if len(shape) >= 2 else None
                self._count("tracker_calls")
                tracking = self.tracker.update(rows, timestamp=frame.observed_at, frame_size=frame_size)
                tracking_status = tracking.status
                tracks = tracking.tracks
                track_events = tracking.events
                if tracks:
                    self._count("frames_with_tracks")
                if tracking.status != "ok":
                    self._degrade("tracking", tracking.reason)
            except Exception as exc:  # noqa: BLE001
                tracking_status = "error"
                self._count("tracker_errors")
                self._degrade("tracking", f"{type(exc).__name__}: {exc}")

        current_visuals: List[Dict[str, Any]] = []
        emitted: List[Dict[str, Any]] = []
        for event in track_events:
            row = event.to_event_dict()
            row.update({
                "event_id": f"track:{frame.index}:{event.event_type}:{event.track_id}:{event.zone}",
                "type": event.event_type,
                "value": event.event_type,
                "timestamp": frame.observed_at.isoformat(),
                "timestamp_quality": "provided",
                "timestamp_quality_score": 1.0,
                "zone": event.zone,
                "source": "tracking",
                "quality": event.confidence,
                "status": "candidate",
                "evidence": row.get("evidence", ""),
                "_dedup_key": f"track:{event.track_id}:{event.event_type}:{event.zone}",
            })
            current_visuals.append(row)
            emitted.extend(self._emit_event(row))

        for row in rows:
            class_name = str(row.get("class_name") or "").strip()
            if class_name.casefold() not in self._event_classes:
                continue
            visual = {
                "event_id": f"detector:{frame.index}:{class_name}:{row.get('bbox')}",
                "type": f"detector_{class_name.casefold()}",
                "risk_type": f"{class_name.casefold()}_detected",
                "value": class_name,
                "timestamp": frame.observed_at.isoformat(),
                "timestamp_quality": "provided",
                "timestamp_quality_score": 1.0,
                "zone": "unknown",
                "severity": "uncertain",
                "source": "detector",
                "quality": float(row.get("confidence") or 0.0),
                "status": "candidate",
                "evidence": f"detector observed {class_name}; not a confirmed fire/smoke assessment",
                "confidence": float(row.get("confidence") or 0.0),
                "bbox": list(row.get("bbox") or []),
                "_dedup_key": f"detector:{class_name.casefold()}:unknown",
            }
            current_visuals.append(visual)
            emitted.extend(self._emit_event(visual))

        sensor_rows: List[Any] = []
        fusion_status = "unavailable"
        fusion: Dict[str, Any] = {"status": "unavailable", "reason": "no sensor provider injected"}
        if self.sensor_provider is None:
            self._degrade("sensors", "no sensor provider injected; sensor fusion is unavailable")
        else:
            try:
                self._count("sensor_calls")
                sensor_rows = list(self.sensor_provider(frame) or [])
                window = float(self.config["sensor_fusion"]["time_window_seconds"])
                fresh_sensors: List[Any] = []
                stale_sensors = 0
                for sensor in sensor_rows:
                    if isinstance(sensor, Mapping):
                        raw_timestamp = sensor.get("timestamp")
                        if raw_timestamp is None:
                            raw_timestamp = sensor.get("observed_at")
                        if raw_timestamp is None:
                            raw_timestamp = sensor.get("time")
                        if raw_timestamp is None:
                            raw_timestamp = ""
                    else:
                        raw_timestamp = getattr(sensor, "timestamp", "")
                    try:
                        sensor_at = _parse_timestamp(raw_timestamp)
                    except (TypeError, ValueError):
                        # Keep malformed rows so fuse_events reports the schema error explicitly.
                        fresh_sensors.append(sensor)
                        continue
                    if abs((sensor_at - frame.observed_at).total_seconds()) <= window:
                        fresh_sensors.append(sensor)
                    else:
                        stale_sensors += 1
                sensor_rows = fresh_sensors
                if stale_sensors:
                    self._count("stale_sensor_events_ignored", stale_sensors)
                cutoff = frame.observed_at - timedelta(seconds=window)
                with self._lock:
                    recent = [row for row in self._recent_visual_events if row.get("_dt", frame.observed_at) >= cutoff]
                    self._recent_visual_events = deque(recent, maxlen=256)
                    visuals = current_visuals + [dict(row) for row in recent]
                fusion = fuse_events(
                    visuals,
                    sensor_rows,
                    time_window_seconds=window,
                    alarm_cooldown_seconds=float(self.config["sensor_fusion"]["alarm_cooldown_seconds"]),
                )
                fusion_status = "ok"
                self._count("fusion_calls")
                for risk in fusion.get("inferred_risks", []):
                    row = {
                        **risk,
                        "event_id": f"fusion:{frame.index}:{risk.get('rule_id')}:{risk.get('risk_type')}:{risk.get('zone')}",
                        "type": risk.get("risk_type", "sensor_fusion"),
                        "risk_type": risk.get("risk_type", "sensor_fusion"),
                        "timestamp": frame.observed_at.isoformat(),
                        "timestamp_quality": "provided",
                        "timestamp_quality_score": 1.0,
                        "source": "sensor_fusion",
                        "quality": float(risk.get("confidence") or 0.0),
                        "evidence": "; ".join(risk.get("missing_evidence") or []) or risk.get("recommended_check", ""),
                        "_dedup_key": f"fusion:{risk.get('rule_id')}:{risk.get('risk_type')}:{risk.get('zone')}",
                    }
                    emitted.extend(self._emit_event(row))
            except Exception as exc:  # noqa: BLE001 - malformed sensor data must not become a normal reading
                fusion_status = "error"
                fusion = {"status": "error", "reason": f"{type(exc).__name__}: {exc}"}
                self._count("fusion_errors")
                self._degrade("sensors", fusion["reason"])

        signature = _frame_signature(frame.image)
        candidate = bool(track_events) or any(
            str(row.get("class_name") or "").casefold() in self._event_classes for row in rows
        ) or any(str(row.get("severity")) == "high" for row in fusion.get("inferred_risks", []))
        scheduled = self._maybe_schedule_slow(frame, signature, candidate, sensor_rows, tracks)
        latency_ms = max(0.0, (self._clock() - frame.captured_at) * 1000.0)
        with self._lock:
            self._latencies_ms.append(latency_ms)
        self._count(f"detector_status_{detector_status}")
        self._count(f"tracking_status_{tracking_status}")
        self._count(f"fusion_status_{fusion_status}")
        return FrameResult(
            frame.index, frame.timestamp, latency_ms, detector_status, tracking_status,
            fusion_status, tracks, emitted, scheduled,
        )

    def _maybe_schedule_slow(
        self,
        frame: StreamFrame,
        signature: Any,
        candidate: bool,
        sensor_rows: Sequence[Any],
        tracks: Sequence[Mapping[str, Any]],
    ) -> List[str]:
        keyframes = self.config["keyframes"]
        first = self._last_signature is None
        diff = _scene_diff(self._last_signature, signature) if self._last_signature is not None else float("inf")
        periodic = (
            self._last_keyframe_timestamp is None
            or frame.timestamp - self._last_keyframe_timestamp >= float(keyframes["interval_seconds"])
        )
        keyframe = first or candidate or periodic or diff > float(keyframes["scene_diff_threshold"])
        self._last_signature = signature
        if keyframe:
            self._last_keyframe_timestamp = frame.timestamp
        if not keyframe:
            return []

        scheduled: List[str] = []
        now = self._clock()
        cooldown = float(self.config["slow_path"]["cooldown_seconds"])
        max_pending = int(self.config["slow_path"]["max_pending"])
        context = {
            "frame_index": frame.index,
            "timestamp": frame.timestamp,
            "observed_at": frame.observed_at.isoformat(),
            "scenario": self.scenario,
            "candidate": candidate,
            "sensor_events": list(sensor_rows),
            "tracks": list(tracks),
        }
        for name in ("vlm", "ocr", "chemical_phase"):
            task = self._tasks[name]
            if name not in self._enabled_tasks:
                continue
            if task is None:
                self._degrade(name, f"no {name} callable injected; slow task unavailable")
                continue
            with self._slow_lock:
                if self._slow_pending >= max_pending:
                    self._count("slow_rejected")
                    self._count(f"slow_rejected_{name}")
                    continue
                if name in self._last_slow_at and now - self._last_slow_at[name] < cooldown:
                    self._count("slow_cooldown_skipped")
                    continue
                self._last_slow_at[name] = now
                self._slow_pending += 1
                self._count("slow_scheduled")
                self._count(f"slow_scheduled_{name}")
            try:
                task_context = copy.deepcopy(context)
                self._executor.submit(self._run_slow, name, task, frame, task_context)
            except Exception as exc:  # noqa: BLE001 - shutdown/submit failure must not leak a pending slot
                with self._slow_lock:
                    self._slow_pending -= 1
                    self._last_slow_at.pop(name, None)
                self._count("slow_scheduled", -1)
                self._count(f"slow_scheduled_{name}", -1)
                self._count("slow_errors")
                self._count(f"slow_errors_{name}")
                self._degrade(name, f"slow task submit failed: {type(exc).__name__}: {exc}")
                continue
            scheduled.append(name)
        return scheduled

    def _run_slow(
        self, name: str, task: Callable[[Any, Dict[str, Any]], Any], frame: StreamFrame, context: Dict[str, Any]
    ) -> None:
        started = self._clock()
        try:
            result = self._call_slow_task(name, task, frame.image, context)
            with self._lock:
                self._slow_results.append({
                    "task": name,
                    "frame_index": frame.index,
                    "timestamp": frame.timestamp,
                    "result": _jsonable(result),
                })
            for row in self._finding_rows(result):
                visual = self._finding_to_visual(row, frame, name)
                if visual is None:
                    continue
                if visual["status"] != "simulated":
                    with self._lock:
                        self._recent_visual_events.append(visual)
                self._emit_event(visual)
            self._count("slow_completed")
            self._count(f"slow_completed_{name}")
        except _SlowTaskTimeout as exc:
            self._count("slow_timeouts")
            self._count(f"slow_timeouts_{name}")
            self._count("slow_errors")
            self._count(f"slow_errors_{name}")
            self._degrade(name, f"timeout: {exc}")
        except _SlowTaskCancelled:
            self._count("slow_cancelled")
            self._count(f"slow_cancelled_{name}")
        except Exception as exc:  # noqa: BLE001 - slow model failure must not affect the fast path
            self._count("slow_errors")
            self._count(f"slow_errors_{name}")
            self._degrade(name, f"{type(exc).__name__}: {exc}")
        finally:
            with self._lock:
                self._slow_latencies_ms.append((self._clock() - started) * 1000.0)
            with self._slow_lock:
                self._slow_pending -= 1

    def _call_slow_task(
        self, name: str, task: Callable[[Any, Dict[str, Any]], Any], image: Any, context: Dict[str, Any]
    ) -> Any:
        """调慢任务并等待它完成/超时/被 close 取消。

        r896 ST-01：ThreadPoolExecutor 不能杀掉已经在跑的 callable。把真正调用放进
        daemon 辅助线程，supervisor（executor 的线程）只做有限等待；超时/close 后
        supervisor 退出并把 _slow_pending 归还，挂死调用不会永久卡死慢路径。
        """
        if self._slow_abort.is_set():
            raise _SlowTaskCancelled()
        timeout = self._slow_task_timeout_s
        done = threading.Event()
        box: Dict[str, Any] = {}

        def target() -> None:
            try:
                box["value"] = task(image, context)
            except BaseException as exc:  # noqa: BLE001 - 交回 supervisor 走原有异常分支
                box["exc"] = exc
            finally:
                done.set()

        helper = threading.Thread(
            target=target, name=f"stream-slow-call-{name}", daemon=True
        )
        helper.start()
        deadline = None if timeout is None else time.monotonic() + float(timeout)
        while True:
            if done.is_set():
                break
            if self._slow_abort.is_set():
                raise _SlowTaskCancelled()
            if deadline is None:
                if done.wait(0.05):
                    break
            else:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise _SlowTaskTimeout(f"{name} timed out after {timeout}s")
                if done.wait(min(remaining, 0.05)):
                    break
        if "exc" in box:
            raise box["exc"]
        return box.get("value")

    @staticmethod
    def _finding_rows(result: Any) -> List[Any]:
        rows = getattr(result, "findings", None)
        if rows is None and isinstance(result, Mapping):
            rows = result.get("findings", result.get("events", []))
        if rows is None and isinstance(result, (list, tuple)):
            rows = result
        return list(rows or [])

    @staticmethod
    def _finding_to_visual(row: Any, frame: StreamFrame, source: str) -> Optional[Dict[str, Any]]:
        if hasattr(row, "to_dict"):
            row = row.to_dict()
        if not isinstance(row, Mapping):
            return None
        risk_type = str(row.get("risk_type") or row.get("type") or row.get("event_type") or "").strip()
        if not risk_type:
            return None
        status = str(row.get("status") or "candidate").strip().casefold()
        if status == "rejected":
            return None
        if status not in {"confirmed", "uncertain", "rejected", "simulated", "candidate"}:
            status = "uncertain"
        raw_confidence = row.get("confidence", row.get("quality", 0.0))
        if isinstance(raw_confidence, bool):
            confidence = 0.0
        else:
            try:
                confidence = float(raw_confidence)
            except (TypeError, ValueError):
                confidence = 0.0
        if not math.isfinite(confidence):
            confidence = 0.0
        confidence = max(0.0, min(1.0, confidence))
        severity = str(row.get("severity") or "uncertain").strip().casefold()
        if severity not in {"low", "medium", "high", "uncertain"}:
            severity = "uncertain"
        if status == "simulated":
            # Simulated observations may be retained for audit, never as strong fusion evidence.
            severity = "uncertain"
            confidence = 0.0
        zone = str(row.get("location") or row.get("zone") or "unknown")
        return {
            "event_id": f"{source}:{frame.index}:{risk_type}:{zone}",
            "type": risk_type,
            "risk_type": risk_type,
            "value": row.get("evidence", ""),
            "timestamp": frame.observed_at.isoformat(),
            "timestamp_quality": "provided",
            "timestamp_quality_score": 1.0,
            "zone": zone,
            "severity": severity,
            "source": source,
            "quality": confidence,
            "status": status,
            "evidence": str(row.get("evidence") or ""),
            "confidence": confidence,
            "_dt": frame.observed_at,
            "_dedup_key": f"{source}:{risk_type}:{zone}:{row.get('track_id', '')}",
        }

    # ------------------------------------------------------------ events / metrics

    def _emit_event(self, row: Mapping[str, Any]) -> List[Dict[str, Any]]:
        key = str(row.get("_dedup_key") or row.get("event_id") or row.get("type") or "event")
        now = self._clock()
        window = float(self.config["events"]["dedup_window_seconds"])
        sink_row: Optional[Dict[str, Any]] = None
        with self._lock:
            cutoff = now - window
            expired = [event_key for event_key, seen_at in self._last_event_at.items() if seen_at < cutoff]
            for event_key in expired:
                self._last_event_at.pop(event_key, None)
                self._event_index.pop(event_key, None)
            previous = self._last_event_at.get(key)
            existing = self._event_index.get(key)
            if existing is not None and previous is not None and now - previous < window:
                incoming = {name: value for name, value in row.items() if not str(name).startswith("_")}
                upgraded = (
                    _status_rank(incoming.get("status")) > _status_rank(existing.get("status"))
                    or (
                        _status_rank(incoming.get("status")) == _status_rank(existing.get("status"))
                        and _severity_rank(incoming.get("severity")) > _severity_rank(existing.get("severity"))
                    )
                )
                count = int(existing.get("count", 1)) + 1
                newest_seen = _later_timestamp(existing.get("last_seen_at"), row.get("timestamp"))
                newest_ts = _later_timestamp(existing.get("timestamp"), incoming.get("timestamp"))
                existing["last_seen_at"] = newest_seen
                existing["count"] = count
                self._last_event_at[key] = now
                if not upgraded:
                    return []
                event_id = existing["event_id"]
                first_seen_at = existing["first_seen_at"]
                existing.update(incoming)
                existing.update({
                    "event_id": event_id, "first_seen_at": first_seen_at,
                    "last_seen_at": newest_seen, "timestamp": newest_ts, "count": count,
                })
                self._count("event_upgrades")
                sink_row = dict(existing)
            else:
                self._event_seq += 1
                public = {name: value for name, value in row.items() if not str(name).startswith("_")}
                public.update({
                    "event_id": f"evt_{self._event_seq:06d}",
                    "first_seen_at": row.get("timestamp", ""),
                    "last_seen_at": row.get("timestamp", ""),
                    "count": 1,
                })
                self._events.append(public)
                self._event_index[key] = public
                self._last_event_at[key] = now
                self._count("events_emitted")
                sink_row = dict(public)
            if self.event_sink is not None:
                # Enqueue while holding the event lock so dispatcher order matches update order.
                try:
                    self._event_queue.put_nowait((sink_row, None))
                except queue.Full:
                    # ST-02: 有界队列满了丢新事件（不阻塞 fast worker / 不丢 flush barrier）。
                    self._count("events_dropped")
                    self._count("event_sink_queue_full")
                    self._degrade(
                        "event_sink",
                        f"queue full (maxsize={self._event_sink_maxsize}); dropped new event",
                    )
        return [sink_row]

    def _count(self, name: str, amount: int = 1) -> None:
        with self._counter_lock:
            self._counters[name] += amount

    def _degrade(self, component: str, reason: str) -> None:
        with self._lock:
            self._degradations.setdefault(component, reason)

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            elapsed = max(0.0, (self._finished_at or self._clock()) - self._started_at) if self._started_at else 0.0
            latencies = list(self._latencies_ms)
            slow_latencies = list(self._slow_latencies_ms)
            with self._counter_lock:
                counters = dict(self._counters)
            processed = int(counters.get("frames_processed", 0))
            with self._slow_lock:
                slow_pending = self._slow_pending
            events = list(self._events)
            event_types = Counter(str(row.get("risk_type") or row.get("type") or "unknown") for row in events)
            fps = processed / elapsed if elapsed > 0 else 0.0
            return {
                "status": "degraded" if self._degradations or self._source_error else "ok",
                "source_error": _redact_url_credentials(self._source_error),
                "elapsed_seconds": round(elapsed, 6),
                "pacing": "realtime" if self._realtime else "as_fast_as_possible",
                "analysis_fps": round(fps, 6),
                "target_1fps_met": bool(processed and fps >= 1.0),
                "frames_processed": processed,
                "latency_ms": {
                    "p50": round(_percentile(latencies, 0.50), 3),
                    "p95": round(_percentile(latencies, 0.95), 3),
                    "max": round(max(latencies, default=0.0), 3),
                },
                "slow_latency_ms": {
                    "p50": round(_percentile(slow_latencies, 0.50), 3),
                    "p95": round(_percentile(slow_latencies, 0.95), 3),
                    "max": round(max(slow_latencies, default=0.0), 3),
                },
                "queue": self._queue.stats(),
                "event_count": len(events),
                "event_sink_queue_depth": self._event_queue.qsize(),
                "event_sink_queue_maxsize": self._event_sink_maxsize,
                "events_by_type": dict(event_types),
                "events": events,
                "slow_results": list(self._slow_results),
                "counters": counters,
                "degradations": {
                    key: _redact_url_credentials(value) for key, value in self._degradations.items()
                },
                "workers": {
                    "reader_thread": self._reader_thread.name if self._reader_thread else None,
                    "fast_thread": self._worker_thread.name if self._worker_thread else None,
                    "slow_threads": int(self.config["slow_path"]["max_workers"]),
                    "slow_pending": slow_pending,
                },
            }

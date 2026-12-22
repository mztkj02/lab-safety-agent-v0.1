"""Video tracking and deterministic zone rules.

The module deliberately has no import-time dependency on Supervision or Trackers.
Call ``TrackingEngine.probe()`` or ``update()`` to load them; missing packages and
backend failures become ``status=\"unavailable\"`` rather than breaking a pipeline.
No detector, weights, or model files are downloaded here.
"""
from __future__ import annotations

import importlib
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from numbers import Integral
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from zone_registry import ZoneRegistry, get_default_registry


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "tracking.json"
EVENT_TYPES = (
    "restricted_area_entry",
    "zone_dwell",
    "path_obstruction",
    "exit_blocked",
    "persistent_ppe_missing",
)
_RISK_TYPE_BY_EVENT = {
    "restricted_area_entry": "spill_or_obstruction",
    "zone_dwell": "spill_or_obstruction",
    "path_obstruction": "spill_or_obstruction",
    "exit_blocked": "spill_or_obstruction",
    "persistent_ppe_missing": "ppe_missing",
}
_SEVERITY_BY_EVENT = {
    "restricted_area_entry": "high",
    "zone_dwell": "medium",
    "path_obstruction": "medium",
    "exit_blocked": "high",
    "persistent_ppe_missing": "medium",
}
_BYTE_TRACK_OPTIONS = {
    "lost_track_buffer",
    "frame_rate",
    "track_activation_threshold",
    "minimum_consecutive_frames",
    "minimum_iou_threshold",
    "high_conf_det_threshold",
}
_EPSILON = 1e-9


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value or "").strip().casefold() in {"1", "true", "yes", "on"}


def _finite_number(value: Any, name: str, minimum: float = 0.0, maximum: Optional[float] = None) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number) or number < minimum or (maximum is not None and number > maximum):
        raise ValueError(f"{name} is out of range: {value!r}")
    return number


def _timestamp(value: Union[str, datetime, int, float]) -> Tuple[float, str]:
    if isinstance(value, bool):
        raise ValueError("timestamp must not be bool")
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        seconds = _finite_number(value, "timestamp")
        parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        parsed = datetime.fromisoformat(text)
    else:
        raise ValueError("timestamp must be Unix seconds or a timezone-aware ISO 8601 value")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include a timezone")
    parsed = parsed.astimezone(timezone.utc)
    return parsed.timestamp(), parsed.isoformat()


def _iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()


def _bbox(value: Any) -> Optional[Tuple[float, float, float, float]]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        coordinates = tuple(float(item) for item in value)
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(item) for item in coordinates):
        return None
    if coordinates[2] <= coordinates[0] or coordinates[3] <= coordinates[1]:
        return None
    return coordinates  # type: ignore[return-value]


def _track_id(value: Any) -> Optional[Union[int, str]]:
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, Integral):
        number = int(value)
        return number if number >= 0 else None
    if isinstance(value, str) and value.strip():
        text = value.strip()
        return None if text == "-1" else text
    return None


def _row_value(row: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(row, Mapping) and name in row:
            return row[name]
        if hasattr(row, name):
            return getattr(row, name)
    return default


def _missing_ppe(value: Any) -> Tuple[str, ...]:
    if value is None or value is False:
        return ()
    if value is True:
        return ("unspecified",)
    if isinstance(value, str):
        return tuple(item.strip() for item in value.split(",") if item.strip())
    if isinstance(value, Mapping):
        return tuple(str(key) for key, missing in value.items() if missing is False or str(missing).casefold() in {"missing", "false", "no"})
    if isinstance(value, (list, tuple, set)):
        return tuple(str(item) for item in value if str(item).strip())
    return ()


def _normalise_rows(raw: Any, require_track_id: bool = True) -> List[Dict[str, Any]]:
    if raw is None:
        return []
    if hasattr(raw, "xyxy"):
        boxes = raw.xyxy
        confidences = getattr(raw, "confidence", None)
        class_ids = getattr(raw, "class_id", None)
        tracker_ids = getattr(raw, "tracker_id", None)
        data = getattr(raw, "data", None) or {}
        class_names = data.get("class_name") if isinstance(data, Mapping) else None
        ppe_values = data.get("ppe_missing") if isinstance(data, Mapping) else None
        rows = []
        for index, box in enumerate(boxes):
            class_name = class_names[index] if class_names is not None else None
            if not class_name and class_ids is not None:
                class_name = f"class_{class_ids[index]}"
            rows.append({
                "track_id": tracker_ids[index] if tracker_ids is not None else None,
                "class_name": class_name,
                "bbox": box,
                "confidence": confidences[index] if confidences is not None else 1.0,
                "ppe_missing": ppe_values[index] if ppe_values is not None else None,
            })
        raw = rows
    elif isinstance(raw, Mapping):
        raw = raw.get("detections", raw.get("results", raw))
        if isinstance(raw, Mapping):
            raw = [raw]

    if raw is None or isinstance(raw, (str, bytes)):
        return []
    try:
        source = list(raw)
    except TypeError:
        source = [raw]

    normalised: List[Dict[str, Any]] = []
    positions: Dict[Union[int, str], int] = {}
    for row in source:
        track_id = _track_id(_row_value(row, "track_id", "tracker_id", "id"))
        class_name = _row_value(row, "class", "class_name", "label", "name")
        box = _bbox(_row_value(row, "bbox", "bbox_xyxy", "xyxy"))
        try:
            confidence = _finite_number(
                _row_value(row, "confidence", "score", default=1.0),
                "confidence", 0.0, 1.0,
            )
        except ValueError:
            continue
        if (require_track_id and track_id is None) or box is None or class_name is None or not str(class_name).strip():
            continue
        item = {
            "track_id": track_id,
            "class_name": str(class_name).strip(),
            "bbox": box,
            "confidence": confidence,
            "ppe_missing": _missing_ppe(_row_value(row, "ppe_missing", "missing_ppe")),
        }
        if track_id is None:
            normalised.append(item)
            continue
        previous_index = positions.get(track_id)
        if previous_index is None:
            positions[track_id] = len(normalised)
            normalised.append(item)
        elif item["confidence"] > normalised[previous_index]["confidence"]:
            normalised[previous_index] = item
    return normalised


def _point_on_segment(x: float, y: float, start: Tuple[float, float], end: Tuple[float, float]) -> bool:
    ax, ay = start
    bx, by = end
    cross = (x - ax) * (by - ay) - (y - ay) * (bx - ax)
    if abs(cross) > _EPSILON:
        return False
    return min(ax, bx) - _EPSILON <= x <= max(ax, bx) + _EPSILON and min(ay, by) - _EPSILON <= y <= max(ay, by) + _EPSILON


def _point_in_polygon(x: float, y: float, polygon: Sequence[Tuple[float, float]]) -> bool:
    inside = False
    previous = polygon[-1]
    for current in polygon:
        if _point_on_segment(x, y, previous, current):
            return True
        x1, y1 = previous
        x2, y2 = current
        if (y1 > y) != (y2 > y):
            crossing_x = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < crossing_x:
                inside = not inside
        previous = current
    return inside


def _polygon_area(polygon: Sequence[Tuple[float, float]]) -> float:
    if len(polygon) < 3:
        return 0.0
    return abs(sum(
        polygon[index][0] * polygon[(index + 1) % len(polygon)][1]
        - polygon[(index + 1) % len(polygon)][0] * polygon[index][1]
        for index in range(len(polygon))
    )) / 2.0


def _clip_polygon(
    polygon: Sequence[Tuple[float, float]],
    axis: int,
    bound: float,
    keep_greater: bool,
) -> List[Tuple[float, float]]:
    if not polygon:
        return []
    output: List[Tuple[float, float]] = []
    previous = polygon[-1]
    previous_inside = previous[axis] >= bound if keep_greater else previous[axis] <= bound
    for current in polygon:
        current_inside = current[axis] >= bound if keep_greater else current[axis] <= bound
        if current_inside != previous_inside:
            denominator = current[axis] - previous[axis]
            ratio = (bound - previous[axis]) / denominator if denominator else 0.0
            output.append((
                previous[0] + ratio * (current[0] - previous[0]),
                previous[1] + ratio * (current[1] - previous[1]),
            ))
        if current_inside:
            output.append(current)
        previous = current
        previous_inside = current_inside
    return output


def _bbox_zone_coverage(
    bbox: Tuple[float, float, float, float],
    polygon: Sequence[Tuple[float, float]],
) -> float:
    """Exact rectangle/polygon intersection area divided by polygon area."""
    zone_area = _polygon_area(polygon)
    if zone_area <= 0.0:
        return 0.0
    x1, y1, x2, y2 = bbox
    clipped = list(polygon)
    for axis, bound, keep_greater in ((0, x1, True), (0, x2, False), (1, y1, True), (1, y2, False)):
        clipped = _clip_polygon(clipped, axis, bound, keep_greater)
        if not clipped:
            return 0.0
    return max(0.0, min(1.0, _polygon_area(clipped) / zone_area))


@dataclass(frozen=True)
class TrackEvent:
    """One deterministic event; ``class_name`` is serialized as ``class``."""

    track_id: Union[int, str]
    class_name: str
    bbox: Tuple[float, float, float, float]
    zone: str
    entered_at: str
    duration: float
    event_type: str
    confidence: float

    def __post_init__(self) -> None:
        track_id = _track_id(self.track_id)
        if track_id is None:
            raise ValueError("track_id must be a non-negative integer or non-empty string")
        class_name = str(self.class_name or "").strip()
        zone = str(self.zone or "").strip()
        box = _bbox(self.bbox)
        if not class_name or not zone:
            raise ValueError("class_name and zone must be non-empty")
        if box is None:
            raise ValueError("bbox must be finite xyxy with positive area")
        if self.event_type not in EVENT_TYPES:
            raise ValueError(f"unknown event_type: {self.event_type!r}")
        _, entered_at = _timestamp(self.entered_at)
        object.__setattr__(self, "track_id", track_id)
        object.__setattr__(self, "class_name", class_name)
        object.__setattr__(self, "bbox", box)
        object.__setattr__(self, "zone", zone)
        object.__setattr__(self, "entered_at", entered_at)
        object.__setattr__(self, "duration", _finite_number(self.duration, "duration"))
        object.__setattr__(self, "confidence", _finite_number(self.confidence, "confidence", 0.0, 1.0))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "track_id": self.track_id,
            "class": self.class_name,
            "bbox": list(self.bbox),
            "zone": self.zone,
            "entered_at": self.entered_at,
            "duration": self.duration,
            "event_type": self.event_type,
            "confidence": self.confidence,
        }

    def to_risk_finding(self, risk_type: Optional[str] = None) -> Any:
        """Adapt to the existing report model without importing it at module load."""
        from models import RiskFinding

        selected_risk_type = str(risk_type or _RISK_TYPE_BY_EVENT[self.event_type]).strip()
        if not selected_risk_type:
            raise ValueError("risk_type must be non-empty")
        facts = {
            "event_type": self.event_type,
            "class": self.class_name,
            "track_id": self.track_id,
            "bbox": list(self.bbox),
            "zone": self.zone,
            "entered_at": self.entered_at,
            "duration": self.duration,
        }
        return RiskFinding(
            risk_type=selected_risk_type,
            severity=_SEVERITY_BY_EVENT[self.event_type],
            evidence=(
                f"{self.event_type}: track={self.track_id}, zone={self.zone}, "
                f"duration={self.duration:.3f}s"
            ),
            location=self.zone,
            time_range=f"{self.entered_at} (+{self.duration:.3f}s)",
            confidence=self.confidence,
            status="candidate",
            rule_id="TRACK-" + self.event_type.upper().replace("_", "-"),
            rule_status="triggered",
            rule_facts=facts,
            bbox=list(self.bbox),
            track_id=self.track_id,
            instance_id=f"{self.class_name}-{self.track_id}",
            temporal_note=f"持续 {self.duration:.3f} 秒",
        )

    def to_event_dict(self, risk_type: Optional[str] = None) -> Dict[str, Any]:
        """Return a RiskFinding-shaped dict accepted by ``EventStore.import_report``."""
        payload = self.to_risk_finding(risk_type=risk_type).to_dict()
        payload.update({
            "event_type": self.event_type,
            "class": self.class_name,
            "zone": self.zone,
            "duration": self.duration,
            "entered_at": self.entered_at,
            "created_at": self.entered_at,
        })
        return payload

    @classmethod
    def from_dict(cls, row: Mapping[str, Any]) -> "TrackEvent":
        if not isinstance(row, Mapping):
            raise TypeError("track event must be an object")
        values = dict(row)
        if "class_name" not in values and "class" in values:
            values["class_name"] = values.pop("class")
        try:
            return cls(**{key: values[key] for key in (
                "track_id", "class_name", "bbox", "zone", "entered_at", "duration", "event_type", "confidence",
            )})
        except TypeError as exc:
            raise ValueError(f"invalid track event: {exc}") from exc


@dataclass
class TrackingResult:
    status: str
    tracks: List[Dict[str, Any]] = field(default_factory=list)
    events: List[TrackEvent] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "tracks": self.tracks,
            "events": [event.to_dict() for event in self.events],
            "reason": self.reason,
        }


@dataclass(frozen=True)
class _Rule:
    event_type: str
    enabled: bool
    classes: frozenset[str]
    min_confidence: float
    min_duration_seconds: float
    min_area_ratio: float
    cooldown_seconds: float
    dedup_window_seconds: float


@dataclass(frozen=True)
class _Zone:
    name: str
    polygon: Tuple[Tuple[float, float], ...]
    rules: Tuple[str, ...]
    coordinates: str = "pixel"
    reference_size: Optional[Tuple[float, float]] = None


@dataclass
class _ZoneState:
    entered_at: float
    ppe_since: Optional[float] = None
    # restricted_area_entry 是边沿事件：条件首次全部满足时只尝试一次（即使被
    # dedup/cooldown 抑制也算尝试过），避免同一段停留内冷却结束后又误报。
    entry_reported: bool = False


@dataclass
class _TrackState:
    class_name: str
    bbox: Tuple[float, float, float, float]
    confidence: float
    last_seen: float
    zones: Dict[str, _ZoneState] = field(default_factory=dict)


def load_tracking_config(path: Optional[Union[str, Path]] = None) -> Dict[str, Any]:
    config_path = Path(path or DEFAULT_CONFIG_PATH)
    payload = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError("tracking config must be a JSON object")
    return payload


def _frame_size(value: Any) -> Optional[Tuple[float, float]]:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("frame_size must be a (width, height) pair")
    return (
        _finite_number(value[0], "frame_size.width", 0.001),
        _finite_number(value[1], "frame_size.height", 0.001),
    )


def _scaled_polygon(zone: _Zone, frame_size: Optional[Tuple[float, float]]) -> Tuple[Tuple[float, float], ...]:
    if frame_size is None:
        if zone.coordinates not in {"pixel", "absolute"}:
            raise ValueError(f"frame_size is required for zone {zone.name} with {zone.coordinates} coordinates")
        return zone.polygon
    width, height = frame_size
    if zone.coordinates == "normalized":
        return tuple((x * width, y * height) for x, y in zone.polygon)
    if zone.coordinates == "reference" and zone.reference_size is not None:
        reference_width, reference_height = zone.reference_size
        return tuple((
            x * width / reference_width,
            y * height / reference_height,
        ) for x, y in zone.polygon)
    return zone.polygon


class _SupervisionByteTrack:
    """Adapt normalized detector rows to Supervision Detections + ByteTrack."""

    def __init__(self, supervision: Any, tracker: Any):
        self.supervision = supervision
        self.tracker = tracker

    def reset(self) -> None:
        # R3-FUS-01：底层 ByteTrackTracker 有 reset()，旧 wrapper 没转发 → reset 后时间戳仍卡旧值。
        inner = getattr(self.tracker, "reset", None)
        if callable(inner):
            inner()

    def update(self, rows: Sequence[Mapping[str, Any]], timestamp: float) -> List[Dict[str, Any]]:
        numpy = importlib.import_module("numpy")
        count = len(rows)
        if count:
            ppe = numpy.empty(count, dtype=object)
            ppe[:] = [row.get("ppe_missing", ()) for row in rows]
            detections = self.supervision.Detections(
                xyxy=numpy.asarray([row["bbox"] for row in rows], dtype=numpy.float32),
                confidence=numpy.asarray([row["confidence"] for row in rows], dtype=numpy.float32),
                class_id=numpy.zeros(count, dtype=int),
                data={
                    "class_name": numpy.asarray([row["class_name"] for row in rows]),
                    "ppe_missing": ppe,
                },
            )
        else:
            detections = self.supervision.Detections.empty()
        tracked = self.tracker.update(detections, timestamp=timestamp)
        if not hasattr(tracked, "xyxy"):
            return list(tracked or [])
        tracker_ids = getattr(tracked, "tracker_id", None)
        confidences = getattr(tracked, "confidence", None)
        data = getattr(tracked, "data", None) or {}
        class_names = data.get("class_name") if isinstance(data, Mapping) else None
        ppe_values = data.get("ppe_missing") if isinstance(data, Mapping) else None
        output = []
        for index, box in enumerate(tracked.xyxy):
            output.append({
                "track_id": tracker_ids[index] if tracker_ids is not None else None,
                "class_name": class_names[index] if class_names is not None else "unknown",
                "bbox": box,
                "confidence": confidences[index] if confidences is not None else 1.0,
                "ppe_missing": ppe_values[index] if ppe_values is not None else None,
            })
        return output


class TrackingEngine:
    """Stateful per-video tracker and zone-rule evaluator.

    ``update(detections, timestamp, frame_size=(width, height))`` accepts
    mappings/objects with ``bbox``, ``class_name`` (or ``label``), ``confidence``
    and optional ``ppe_missing``. ``frame_size`` is required for normalized or
    reference-size zones. A fake tracker can be injected with ``tracker=...``;
    it must expose ``update(rows, timestamp=...)`` and return rows containing
    ``track_id``.
    """

    def __init__(
        self,
        config: Optional[Union[Mapping[str, Any], str, Path]] = None,
        *,
        tracker: Any = None,
        config_path: Optional[Union[str, Path]] = None,
        zone_registry: Optional[ZoneRegistry] = None,
    ):
        if isinstance(config, (str, Path)):
            payload = load_tracking_config(config)
        elif config is not None:
            if not isinstance(config, Mapping):
                raise TypeError("config must be a mapping or JSON path")
            payload = dict(config)
        else:
            payload = load_tracking_config(config_path)
        self.config = payload
        self._zone_registry = zone_registry if zone_registry is not None else get_default_registry()
        self.enabled = _as_bool(payload.get("enabled", True))
        self.classes = self._string_set(payload.get("classes", ["person", "smoke", "flame"]), "classes")
        self.min_confidence = _finite_number(payload.get("min_confidence", 0.25), "min_confidence", 0.0, 1.0)
        self.state_ttl_seconds = _finite_number(payload.get("state_ttl_seconds", 2.0), "state_ttl_seconds")
        tracker_config = payload.get("tracker", {})
        if not isinstance(tracker_config, Mapping):
            raise ValueError("tracker config must be an object")
        if str(tracker_config.get("algorithm", "bytetrack")).casefold() != "bytetrack":
            raise ValueError("only the bytetrack tracker is supported")
        self._tracker_options: Dict[str, Any] = {}
        for key in _BYTE_TRACK_OPTIONS:
            if key not in tracker_config:
                continue
            if key in {"lost_track_buffer", "minimum_consecutive_frames"}:
                value = _finite_number(tracker_config[key], key, 1 if key == "minimum_consecutive_frames" else 0)
                self._tracker_options[key] = int(value)
            elif key == "frame_rate":
                self._tracker_options[key] = _finite_number(tracker_config[key], key, 0.001)
            else:
                self._tracker_options[key] = _finite_number(tracker_config[key], key, 0.0, 1.0)

        defaults = {
            "min_confidence": self.min_confidence,
            "min_duration_seconds": 0.0,
            "min_area_ratio": 0.0,
            "cooldown_seconds": 30.0,
            "dedup_window_seconds": 30.0,
        }
        raw_rules = payload.get("rules", {})
        if not isinstance(raw_rules, Mapping):
            raise ValueError("rules must be an object")
        unknown_rules = set(raw_rules) - set(EVENT_TYPES)
        if unknown_rules:
            raise ValueError(f"unknown rule types: {sorted(unknown_rules)}")
        self._rules: Dict[str, _Rule] = {}
        for event_type in EVENT_TYPES:
            raw_rule = raw_rules.get(event_type, {})
            if not isinstance(raw_rule, Mapping):
                raise ValueError(f"rule {event_type} must be an object")
            values = {**defaults, **raw_rule}
            self._rules[event_type] = _Rule(
                event_type=event_type,
                enabled=_as_bool(values.get("enabled", True)),
                classes=self._string_set(values.get("classes", self.classes), f"{event_type}.classes"),
                min_confidence=_finite_number(values["min_confidence"], f"{event_type}.min_confidence", 0.0, 1.0),
                min_duration_seconds=_finite_number(values["min_duration_seconds"], f"{event_type}.min_duration_seconds"),
                min_area_ratio=_finite_number(values["min_area_ratio"], f"{event_type}.min_area_ratio", 0.0, 1.0),
                cooldown_seconds=_finite_number(values["cooldown_seconds"], f"{event_type}.cooldown_seconds"),
                dedup_window_seconds=_finite_number(values["dedup_window_seconds"], f"{event_type}.dedup_window_seconds"),
            )

        raw_zones = payload.get("zones", [])
        if not isinstance(raw_zones, list):
            raise ValueError("zones must be a list")
        self._zones: Dict[str, _Zone] = {}
        for raw_zone in raw_zones:
            if not isinstance(raw_zone, Mapping):
                raise ValueError("each zone must be an object")
            raw_name = str(raw_zone.get("name") or "").strip()
            zone_id, zone_confidence = self._zone_registry.normalize_location(raw_name)
            registered = self._zone_registry.get(zone_id) if zone_confidence else None
            name = zone_id if zone_confidence else raw_name
            polygon_raw = raw_zone.get("polygon")
            coordinates = str(raw_zone.get("coordinates", "pixel")).strip().casefold()
            reference_raw = raw_zone.get("reference_size")
            if polygon_raw is None and registered is not None:
                polygon_raw = [list(point) for point in registered.polygon]
                coordinates = str(raw_zone.get("coordinates", registered.coordinates)).strip().casefold()
                reference_raw = raw_zone.get("reference_size", registered.reference_size)
            if not name or name in self._zones:
                raise ValueError("zone names must be non-empty and unique")
            if not isinstance(polygon_raw, list) or len(polygon_raw) < 3:
                raise ValueError(f"zone {name} needs a polygon with at least three points")
            if reference_raw is not None and coordinates not in {"pixel", "absolute", "reference"}:
                raise ValueError(f"zone {name} reference_size cannot be combined with {coordinates} coordinates")
            if reference_raw is not None:
                coordinates = "reference"
            if coordinates not in {"pixel", "absolute", "normalized", "reference"}:
                raise ValueError(f"zone {name} has unknown coordinates mode: {coordinates}")
            reference_size = None
            if coordinates == "reference":
                if not isinstance(reference_raw, (list, tuple)) or len(reference_raw) != 2:
                    raise ValueError(f"zone {name} reference_size must be a width/height pair")
                reference_size = (
                    _finite_number(reference_raw[0], f"{name}.reference_size.width", 0.001),
                    _finite_number(reference_raw[1], f"{name}.reference_size.height", 0.001),
                )
            polygon = []
            for point in polygon_raw:
                if not isinstance(point, (list, tuple)) or len(point) != 2:
                    raise ValueError(f"zone {name} polygon points must be xy pairs")
                maximum = 1.0 if coordinates == "normalized" else None
                polygon.append((
                    _finite_number(point[0], f"{name}.polygon.x", 0.0, maximum),
                    _finite_number(point[1], f"{name}.polygon.y", 0.0, maximum),
                ))
            rules = raw_zone.get("rules", [])
            if not isinstance(rules, list) or any(rule not in self._rules for rule in rules):
                raise ValueError(f"zone {name} rules contain an unknown event type")
            if len(set(rules)) != len(rules):
                raise ValueError(f"zone {name} rules must be unique")
            self._zones[name] = _Zone(
                name, tuple(polygon), tuple(rules), coordinates, reference_size,
            )

        self._tracker = tracker
        self._backend_error = ""
        self._states: Dict[Union[int, str], _TrackState] = {}
        self._last_emitted: Dict[Tuple[Union[int, str], str, str], float] = {}

    @staticmethod
    def _string_set(value: Any, name: str) -> frozenset[str]:
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, (list, tuple, set, frozenset)):
            raise ValueError(f"{name} must be a list of class names")
        items = frozenset(str(item).strip().casefold() for item in value if str(item).strip())
        if not items:
            raise ValueError(f"{name} must not be empty")
        return items

    def _get_tracker(self) -> Any:
        if self._tracker is not None:
            return self._tracker
        if self._backend_error:
            raise RuntimeError(self._backend_error)
        try:
            supervision = importlib.import_module("supervision")
            trackers = importlib.import_module("trackers")
            tracker_class = getattr(trackers, "ByteTrackTracker", None)
            if tracker_class is None:
                raise ImportError("trackers.ByteTrackTracker is unavailable")
            self._tracker = _SupervisionByteTrack(supervision, tracker_class(**self._tracker_options))
            return self._tracker
        except Exception as exc:  # noqa: BLE001 - optional backend must not break callers
            self._backend_error = f"missing dependency or unavailable tracking backend: {exc}"
            raise RuntimeError(self._backend_error) from exc

    def probe(self) -> TrackingResult:
        if not self.enabled:
            return TrackingResult(status="unavailable", reason="disabled")
        try:
            self._get_tracker()
        except RuntimeError as exc:
            return TrackingResult(status="unavailable", reason=str(exc))
        return TrackingResult(status="ok", reason="ready")

    def reset(self) -> None:
        self._states.clear()
        self._last_emitted.clear()
        reset = getattr(self._tracker, "reset", None)
        if callable(reset):
            reset()

    def update(
        self,
        detections: Any,
        timestamp: Union[str, datetime, int, float],
        frame_size: Optional[Tuple[int, int]] = None,
    ) -> TrackingResult:
        if not self.enabled:
            return TrackingResult(status="unavailable", reason="disabled")
        try:
            now, _ = _timestamp(timestamp)
        except (TypeError, ValueError, OverflowError, OSError) as exc:
            return TrackingResult(status="unavailable", reason=f"invalid timestamp: {exc}")
        try:
            size = _frame_size(frame_size)
            polygons = {name: _scaled_polygon(zone, size) for name, zone in self._zones.items()}
        except (TypeError, ValueError) as exc:
            return TrackingResult(status="unavailable", reason=f"invalid frame geometry: {exc}")
        try:
            tracker = self._get_tracker()
        except RuntimeError as exc:
            return TrackingResult(status="unavailable", reason=str(exc))

        try:
            rows = _normalise_rows(detections, require_track_id=False)
            rows = [
                row for row in rows
                if row["class_name"].casefold() in self.classes
                and row["confidence"] + _EPSILON >= self.min_confidence
            ]
            tracked_rows = _normalise_rows(tracker.update(rows, timestamp=now))
        except Exception as exc:  # noqa: BLE001 - tracker failures are an explicit degraded result
            return TrackingResult(status="unavailable", reason=f"tracking failed: {exc}")

        cutoff = now - max(
            (max(rule.cooldown_seconds, rule.dedup_window_seconds) for rule in self._rules.values()),
            default=0.0,
        )
        self._last_emitted = {key: value for key, value in self._last_emitted.items() if value >= cutoff}
        self._states = {
            track_id: state for track_id, state in self._states.items()
            if now - state.last_seen <= self.state_ttl_seconds + _EPSILON
        }

        events: List[TrackEvent] = []
        tracks: List[Dict[str, Any]] = []
        for row in tracked_rows:
            track_id = row["track_id"]
            state = self._states.get(track_id)
            if state is None or state.class_name.casefold() != row["class_name"].casefold():
                state = _TrackState(row["class_name"], row["bbox"], row["confidence"], now)
                self._states[track_id] = state
            else:
                state.class_name = row["class_name"]
                state.bbox = row["bbox"]
                state.confidence = row["confidence"]
                state.last_seen = now

            center_x = (state.bbox[0] + state.bbox[2]) / 2.0
            center_y = (state.bbox[1] + state.bbox[3]) / 2.0
            center_inside = {
                name for name, polygon in polygons.items()
                if _point_in_polygon(center_x, center_y, polygon)
            }
            # PPE zones describe a fixed area; full-body boxes need overlap rather than a center point.
            ppe_overlap_inside = set()
            for name, zone in self._zones.items():
                if "persistent_ppe_missing" not in zone.rules:
                    continue
                if _bbox_zone_coverage(state.bbox, polygons[name]) > _EPSILON:
                    ppe_overlap_inside.add(name)
            area_rule_types = {"path_obstruction", "exit_blocked"}
            inside = []
            area_inside = set()
            for name, zone in self._zones.items():
                if name in center_inside:
                    inside.append(name)
                    continue
                if zone.rules and all(event_type in area_rule_types for event_type in zone.rules):
                    coverage = _bbox_zone_coverage(state.bbox, polygons[name])
                    enabled_rules = [self._rules[event_type] for event_type in zone.rules if self._rules[event_type].enabled]
                    if coverage > _EPSILON and any(
                        coverage + _EPSILON >= rule.min_area_ratio for rule in enabled_rules
                    ):
                        inside.append(name)
                        area_inside.add(name)
            # A PPE zone reached only by bbox overlap is tracked for PPE only.
            for name in ppe_overlap_inside:
                if name not in inside:
                    inside.append(name)
            for name in list(state.zones):
                if name not in inside:
                    del state.zones[name]
            for name in inside:
                if name not in state.zones:
                    state.zones[name] = _ZoneState(entered_at=now)

            for zone_name, zone_state in state.zones.items():
                zone = self._zones[zone_name]
                for event_type in zone.rules:
                    rule = self._rules[event_type]
                    if event_type == "persistent_ppe_missing":
                        if zone_name not in center_inside and zone_name not in ppe_overlap_inside:
                            continue
                    elif zone_name not in center_inside and zone_name not in area_inside:
                        continue
                    if event_type == "restricted_area_entry" and zone_state.entry_reported:
                        continue
                    if not rule.enabled or state.class_name.casefold() not in rule.classes:
                        continue
                    if state.confidence + _EPSILON < rule.min_confidence:
                        continue
                    if rule.min_area_ratio > 0.0:
                        coverage = _bbox_zone_coverage(state.bbox, polygons[zone_name])
                        if coverage + _EPSILON < rule.min_area_ratio:
                            continue
                    if event_type == "persistent_ppe_missing":
                        if row["ppe_missing"]:
                            if zone_state.ppe_since is None:
                                zone_state.ppe_since = now
                            started_at = zone_state.ppe_since
                        else:
                            zone_state.ppe_since = None
                            continue
                    else:
                        started_at = zone_state.entered_at
                    duration = max(0.0, now - started_at)
                    if duration + _EPSILON < rule.min_duration_seconds:
                        continue
                    event = TrackEvent(
                        track_id=track_id,
                        class_name=state.class_name,
                        bbox=state.bbox,
                        zone=zone_name,
                        entered_at=_iso(started_at),
                        duration=duration,
                        event_type=event_type,
                        confidence=state.confidence,
                    )
                    emitted = self._emit(event, rule, now)
                    if event_type == "restricted_area_entry":
                        # 条件已全部满足；无论 _emit 是否因 dedup/cooldown 返回
                        # None，这次进入都已被处理，不在此后停留中再补发。
                        zone_state.entry_reported = True
                    if emitted is not None:
                        events.append(emitted)

            zone_details = [
                {
                    "zone": name,
                    "entered_at": _iso(zone_state.entered_at),
                    "duration": max(0.0, now - zone_state.entered_at),
                }
                for name, zone_state in state.zones.items()
            ]
            tracks.append({
                "track_id": track_id,
                "class": state.class_name,
                "bbox": list(state.bbox),
                "confidence": state.confidence,
                "zone": zone_details[0]["zone"] if zone_details else None,
                "entered_at": zone_details[0]["entered_at"] if zone_details else None,
                "duration": zone_details[0]["duration"] if zone_details else 0.0,
                "zones": zone_details,
            })

        return TrackingResult(status="ok", tracks=tracks, events=events)

    def _emit(self, event: TrackEvent, rule: _Rule, now: float) -> Optional[TrackEvent]:
        key = (event.track_id, event.event_type, event.zone)
        previous = self._last_emitted.get(key)
        window = max(rule.dedup_window_seconds, rule.cooldown_seconds)
        if previous is not None and now - previous < window - _EPSILON:
            return None
        self._last_emitted[key] = now
        return event

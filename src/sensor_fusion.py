"""视觉不可见风险的确定性融合骨架。

只处理调用方显式提供的事件，不读取摄像头、不调用模型、不连接 MQTT。
传感器高危报警是独立证据：视觉正常或缺失只能让它保持 ``uncertain``，
不能把 ``severity=high`` 降级。时间/区域不匹配的事件只保留为观测事实，
不互相佐证。
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from importlib import import_module
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Union

from zone_registry import ZoneRegistry, get_default_registry


SEVERITIES = {"low", "medium", "high", "uncertain"}
MIN_FUSION_QUALITY = 0.7
MIN_FUSION_TIME_QUALITY = 0.7
MAX_UNCERTAIN_CONFIDENCE = 0.49
# Only a confirmed visual conclusion is strong corroboration. candidate /
# warning / analyzed / simulated / unknown are weaker, not confirmation-grade.
_STRONG_VISUAL_STATUSES = frozenset({"confirmed"})
RAPID_RISE_C_PER_MIN = 5.0
DEFAULT_ALARM_COOLDOWN_SECONDS = 60.0

DEFAULT_SCENE_MODEL = {
    "fume_hood": {"temperature_limit_c": 60.0, "gas_monitoring_expected": True},
    "bench": {"temperature_limit_c": 70.0, "gas_monitoring_expected": False},
    "storage": {"temperature_limit_c": 35.0, "gas_monitoring_expected": True},
}
DEFAULT_ZONE_PROFILE = {"temperature_limit_c": 60.0, "gas_monitoring_expected": False}

_GAS_TYPES = {
    "gas", "gas_detector", "gas_alarm", "gas_sensor", "voc", "co", "co2", "h2s", "nh3", "o2",
    "气体", "气体报警", "气体检测", "可燃气体", "有毒气体",
}
_TEMP_TYPES = {"temperature", "temp", "temperature_sensor", "温度", "温度传感器"}
_TYPE_ALIASES = {
    "gas_detector": "gas", "gas_alarm": "gas", "gas_sensor": "gas",
    "temp": "temperature", "温度": "temperature", "温度传感器": "temperature",
    "气体": "gas", "气体报警": "gas", "气体检测": "gas", "可燃气体": "gas", "有毒气体": "gas",
}
_NORMAL_VISUAL_TYPES = {"normal", "no_anomaly", "safe", "normal_scene", "正常", "无异常"}
_GENERIC_VISUAL_TYPES = {"visual_anomaly", "anomaly", "异常", "visual"}
_GAS_VISUAL_CUES = ("gas", "leak", "spill", "smoke", "fume", "vapor", "雾气", "泄漏", "气体", "烟雾", "洒漏")
_HEAT_VISUAL_CUES = ("heat", "hot", "overheat", "fire", "smoke", "热源", "加热", "过热", "火灾", "冒烟")
_ACTIVE_HEAT_CUES = ("正在加热", "加热中", "正在燃烧", "燃烧中", "明火", "发红", "工作中", "active")
_ALARM_VALUES = {"alarm", "alarm_on", "high", "triggered", "true", "1", "报警", "报警中", "超限", "危险"}
_LIFECYCLE_ALIASES = {
    "active": "active", "ack": "acknowledged", "acknowledged": "acknowledged",
    "resolved": "resolved", "clear": "resolved", "normal": "resolved",
    "活跃": "active", "报警中": "active", "已确认": "acknowledged", "确认": "acknowledged",
    "已解除": "resolved", "解除": "resolved", "恢复正常": "resolved",
}


def _norm(value: Any) -> str:
    return str(value or "").strip().casefold()


def _normalize_zone(value: Any, registry: Optional[ZoneRegistry] = None) -> str:
    selected = registry if registry is not None else get_default_registry()
    zone_id, confidence = selected.normalize_location(value)
    if confidence:
        return zone_id
    return re.sub(r"[\s_\-]+", " ", _norm(value)).strip()


def _zones_match(left: Any, right: Any) -> bool:
    """Only the same registered zone ID can corroborate another event."""
    left_key = _norm(left)
    right_key = _norm(right)
    return left_key not in {"", "unknown"} and left_key == right_key


def _parse_timestamp(value: Union[str, datetime, int, float]) -> datetime:
    if isinstance(value, bool):
        raise ValueError("timestamp 不能是布尔值")
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise ValueError("timestamp 必须是有限 Unix 秒数")
        parsed = datetime.fromtimestamp(value, tz=timezone.utc)
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        parsed = datetime.fromisoformat(text)
    else:
        raise ValueError("timestamp 必须为带时区 ISO 8601 字符串、datetime 或 Unix 秒数")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp 必须带时区，避免跨传感器时间错配")
    return parsed.astimezone(timezone.utc)


def _quality(value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError("quality 不能是布尔值")
    number = float(value)
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise ValueError("quality 必须在 [0, 1] 范围内")
    return number


def _sensor_kind(event_type: Any) -> str:
    normalized = _norm(event_type).replace("-", "_").replace(" ", "_")
    return _TYPE_ALIASES.get(normalized, normalized)


@dataclass(frozen=True)
class SensorEvent:
    """统一传感器事件；timestamp 在构造时规范化为 UTC ISO 8601。"""

    sensor_id: str
    type: str
    value: Any
    unit: str
    timestamp: Union[str, datetime, int, float]
    zone: str
    severity: str = "uncertain"
    source: str = "sensor"
    quality: float = 1.0
    lifecycle: str = "active"
    alarm_id: str = ""
    sample_id: str = ""

    def __post_init__(self) -> None:
        for name in ("sensor_id", "type", "zone"):
            value = str(getattr(self, name) or "").strip()
            if not value:
                raise ValueError(f"{name} 不能为空")
            object.__setattr__(self, name, value)
        object.__setattr__(self, "unit", str(self.unit or "").strip())
        severity = _norm(self.severity)
        if severity not in SEVERITIES:
            raise ValueError(f"未知 severity: {self.severity!r}")
        object.__setattr__(self, "severity", severity)
        source = str(self.source or "sensor").strip()
        object.__setattr__(self, "source", source)
        object.__setattr__(self, "quality", _quality(self.quality))
        lifecycle = _norm(self.lifecycle) or "active"
        object.__setattr__(self, "lifecycle", _LIFECYCLE_ALIASES.get(lifecycle, lifecycle))
        object.__setattr__(self, "alarm_id", str(self.alarm_id or "").strip())
        object.__setattr__(self, "sample_id", str(self.sample_id or "").strip())
        object.__setattr__(self, "timestamp", _parse_timestamp(self.timestamp).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, row: Mapping[str, Any]) -> "SensorEvent":
        if not isinstance(row, Mapping):
            raise TypeError("传感器事件必须是对象")
        fields = (
            "sensor_id", "type", "value", "unit", "timestamp", "zone", "severity", "source", "quality",
            "lifecycle", "alarm_id", "sample_id",
        )
        try:
            return cls(**{key: row[key] for key in fields if key in row})
        except TypeError as exc:
            raise ValueError(f"传感器事件缺少字段或字段类型错误: {exc}") from exc


def _sensor_row(event: Union[SensorEvent, Mapping[str, Any]], index: int, registry: ZoneRegistry) -> Dict[str, Any]:
    raw = event.to_dict() if isinstance(event, SensorEvent) else event
    sensor = event if isinstance(event, SensorEvent) else SensorEvent.from_dict(event)
    zone, zone_confidence = registry.normalize_location(sensor.zone)
    lifecycle = _norm(
        raw.get("lifecycle") or raw.get("status") or raw.get("state") or "active"
    )
    return {
        "event_id": f"sensor_{index + 1}:{sensor.sensor_id}",
        "kind": "sensor",
        **sensor.to_dict(),
        "zone_raw": sensor.zone,
        "zone": zone,
        "zone_normalized": zone,
        "zone_confidence": zone_confidence,
        "lifecycle": _LIFECYCLE_ALIASES.get(lifecycle, lifecycle or "active"),
        "alarm_id": str(raw.get("alarm_id") or raw.get("event_id") or ""),
        "sample_id": str(raw.get("sample_id") or ""),
        "_dt": _parse_timestamp(sensor.timestamp),
    }


def _visual_row(event: Any, index: int, registry: ZoneRegistry) -> Dict[str, Any]:
    if isinstance(event, Mapping):
        raw = dict(event)
    elif callable(getattr(event, "to_dict", None)):
        raw = dict(event.to_dict())
    else:
        raise TypeError("视觉事件必须是对象或带有 to_dict() 的对象")

    timestamp_raw = raw.get("timestamp")
    if timestamp_raw is None:
        timestamp_raw = raw.get("observed_at")
    if timestamp_raw is None:
        timestamp_raw = raw.get("time")
    if timestamp_raw is None:
        timestamp_raw = ""
    timestamp_issue = ""
    try:
        parsed = _parse_timestamp(timestamp_raw)
        timestamp = parsed.isoformat()
    except (TypeError, ValueError) as exc:
        parsed = None
        timestamp = str(timestamp_raw or "")
        timestamp_issue = f"视觉事件 {index + 1} 时间缺失或无效，未参与时间关联: {exc}"

    timestamp_quality = _norm(raw.get("timestamp_quality") or ("provided" if timestamp_raw else "missing"))
    quality_defaults = {
        "explicit": 1.0, "metadata": 0.9, "exif": 0.9, "provided": 1.0,
        "fallback_mtime": 0.2, "missing": 0.0,
    }
    try:
        timestamp_quality_score = _quality(
            raw.get("timestamp_quality_score", quality_defaults.get(timestamp_quality, 0.0))
        )
        timestamp_quality_issue = ""
    except (TypeError, ValueError) as exc:
        timestamp_quality_score = 0.0
        timestamp_quality_issue = f"视觉事件 {index + 1} 时间质量无效，按 0 处理: {exc}"
    if parsed is not None and timestamp_quality == "fallback_mtime":
        timestamp_issue = (
            f"视觉事件 {index + 1} 观测时间回退到文件 mtime，时间关联质量不足，不能确认融合风险"
        )

    zone_raw = str(raw.get("zone") or raw.get("location") or raw.get("area") or "unknown")
    zone, zone_confidence = registry.normalize_location(zone_raw)
    zone_issue = "" if zone != "unknown" else f"视觉事件 {index + 1} 区域未知，未参与区域关联"
    try:
        quality = _quality(raw.get("quality", raw.get("confidence", 0.0)))
        quality_issue = ""
    except (TypeError, ValueError) as exc:
        quality = 0.0
        quality_issue = f"视觉事件 {index + 1} 质量无效，按 0 处理: {exc}"

    severity = _norm(raw.get("severity"))
    if severity not in SEVERITIES:
        severity = "uncertain"
    event_type = str(raw.get("type") or raw.get("risk_type") or raw.get("category") or "visual_anomaly")
    source = str(raw.get("source") or ("vlm" if raw.get("source_image") else "visual"))
    return {
        "event_id": str(raw.get("event_id") or raw.get("id") or f"visual_{index + 1}"),
        "kind": "visual",
        "type": event_type,
        "value": raw.get("value", raw.get("risk_type") or raw.get("evidence") or ""),
        "unit": "",
        "timestamp": timestamp,
        "timestamp_quality": timestamp_quality,
        "timestamp_quality_score": timestamp_quality_score,
        "zone_raw": zone_raw,
        "zone": zone,
        "zone_normalized": zone,
        "zone_confidence": zone_confidence,
        "severity": severity,
        "source": source,
        "quality": quality,
        "status": _norm(raw.get("status") or "uncertain"),
        "evidence": str(raw.get("evidence") or raw.get("observation") or ""),
        "_dt": parsed,
        "_raw": raw,
        "_issues": [
            issue for issue in (
                timestamp_issue, zone_issue, quality_issue, timestamp_quality_issue,
            ) if issue
        ],
    }


def _public(row: Mapping[str, Any]) -> Dict[str, Any]:
    return {key: value for key, value in row.items() if not key.startswith("_")}


def _is_alarm(sensor: Mapping[str, Any]) -> bool:
    if sensor["severity"] == "high":
        return True
    value = sensor.get("value")
    if isinstance(value, bool):
        return value
    return _norm(value) in _ALARM_VALUES


def _is_visual_candidate(visual: Mapping[str, Any]) -> bool:
    kind = _sensor_kind(visual["type"])
    return kind not in _NORMAL_VISUAL_TYPES and visual.get("status") != "rejected"


def _visual_support(
    sensor: Mapping[str, Any],
    visuals: Sequence[Mapping[str, Any]],
    window: float,
    cues: Sequence[str],
) -> List[Dict[str, Any]]:
    """返回同区同时窗内的相关视觉线索；强线索还需质量和状态支持。"""
    matched: List[Dict[str, Any]] = []
    for visual in visuals:
        if sensor["_dt"] is None or visual["_dt"] is None:
            continue
        if not _zones_match(sensor["zone"], visual["zone"]):
            continue
        if abs((sensor["_dt"] - visual["_dt"]).total_seconds()) > window:
            continue
        if not _is_visual_candidate(visual):
            continue
        text = _norm(f"{visual['type']} {visual.get('value')} {visual.get('evidence')}")
        kind = _sensor_kind(visual["type"])
        relevant = kind in _GENERIC_VISUAL_TYPES or any(cue in text for cue in cues)
        if not relevant:
            continue
        strong = (
            visual["quality"] >= MIN_FUSION_QUALITY
            and visual.get("timestamp_quality_score", 1.0) >= MIN_FUSION_TIME_QUALITY
            and visual.get("status") in _STRONG_VISUAL_STATUSES
            and visual["severity"] != "uncertain"
        )
        matched.append({**visual, "_strong": strong})
    return matched


def _best_visual(matches: Sequence[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
    if not matches:
        return None
    return max(matches, key=lambda row: (row["_strong"], row["quality"]))


def _temperature_c(value: Any, unit: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    normalized = _norm(unit).replace(" ", "")
    if normalized in {"°c", "℃", "c", "celsius", "摄氏"}:
        return number
    if normalized in {"k", "kelvin"}:
        return number - 273.15
    if normalized in {"°f", "℉", "f", "fahrenheit", "华氏"}:
        return (number - 32.0) * 5.0 / 9.0
    return None


def _scene_profile(
    zone: str,
    scene_model: Optional[Mapping[str, Mapping[str, Any]]],
    registry: Optional[ZoneRegistry] = None,
) -> Dict[str, Any]:
    registry = registry if registry is not None else get_default_registry()
    profiles = {
        key: {**DEFAULT_ZONE_PROFILE, **value}
        for key, value in DEFAULT_SCENE_MODEL.items()
    }
    for registered in registry.zones:
        base = profiles.get(registered.zone_type, DEFAULT_ZONE_PROFILE)
        profiles[registered.zone_id] = {**base, **registered.sensor_profile}
    if scene_model is not None:
        if not isinstance(scene_model, Mapping):
            raise TypeError("scene_model 必须是区域配置对象")
        for zone_key, profile in scene_model.items():
            if not isinstance(profile, Mapping):
                raise TypeError(f"scene_model[{zone_key!r}] 必须是对象")
            key = _normalize_zone(zone_key, registry)
            base = profiles.get(key, DEFAULT_ZONE_PROFILE)
            profiles[key] = {**base, **profile}
    zone_key = _normalize_zone(zone, registry)
    selected = profiles.get(zone_key)
    if selected is None:
        registered = registry.get(zone_key)
        if registered is not None:
            selected = profiles.get(registered.zone_type)
    profile = dict(selected or DEFAULT_ZONE_PROFILE)
    try:
        profile["temperature_limit_c"] = float(profile["temperature_limit_c"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"区域 {zone!r} 的 temperature_limit_c 必须是数字") from exc
    if not math.isfinite(profile["temperature_limit_c"]):
        raise ValueError(f"区域 {zone!r} 的 temperature_limit_c 必须是有限数")
    profile["gas_monitoring_expected"] = bool(profile.get("gas_monitoring_expected"))
    return profile


def _temperature_trend(sensor: Mapping[str, Any], sensors: Sequence[Mapping[str, Any]], window: float) -> Dict[str, Any]:
    history = []
    for other in sensors:
        if other is sensor or _sensor_kind(other["type"]) != "temperature":
            continue
        if other["sensor_id"] != sensor["sensor_id"] or not _zones_match(other["zone"], sensor["zone"]):
            continue
        if other["_dt"] is None or sensor["_dt"] is None:
            continue
        delta = (sensor["_dt"] - other["_dt"]).total_seconds()
        if not 0 < delta <= window:
            continue
        value = _temperature_c(other.get("value"), other.get("unit"))
        if value is not None:
            history.append((other["_dt"], value, other["event_id"]))
    if not history:
        return {"readings": 1, "direction": "unknown", "delta_c": None, "rate_c_per_minute": None}
    history.sort(key=lambda row: row[0])
    first, last = history[0], sensor
    first_value, last_value = first[1], _temperature_c(last.get("value"), last.get("unit"))
    if last_value is None:
        return {"readings": len(history) + 1, "direction": "unknown", "delta_c": None, "rate_c_per_minute": None}
    minutes = (last["_dt"] - first[0]).total_seconds() / 60.0
    delta = last_value - first_value
    rate = delta / minutes if minutes > 0 else 0.0
    direction = "rising" if delta > 0 else "falling" if delta < 0 else "stable"
    return {
        "readings": len(history) + 1,
        "direction": direction,
        "delta_c": round(delta, 3),
        "rate_c_per_minute": round(rate, 3),
        "evidence_ids": [first[2], *(row[2] for row in history[1:]), last["event_id"]],
    }


def _risk(
    rule_id: str,
    risk_type: str,
    severity: str,
    status: str,
    confidence: float,
    zone: str,
    evidence_ids: Sequence[str],
    missing: Sequence[str],
    recommended_check: str,
    **extra: Any,
) -> Dict[str, Any]:
    confidence = max(0.0, min(1.0, confidence))
    if status == "uncertain":
        confidence = min(confidence, MAX_UNCERTAIN_CONFIDENCE)
    return {
        "rule_id": rule_id,
        "risk_type": risk_type,
        "severity": severity,
        "status": status,
        "confidence": round(confidence, 3),
        "zone": zone,
        "evidence_ids": list(dict.fromkeys(evidence_ids)),
        "missing_evidence": list(dict.fromkeys(missing)),
        "recommended_check": recommended_check,
        **extra,
    }


def _support_missing(matches: Sequence[Mapping[str, Any]], visual_label: str) -> List[str]:
    if not matches:
        return [f"同区域同时间窗内缺少{visual_label}佐证"]
    if not any(row["_strong"] for row in matches):
        return [f"{visual_label}线索质量或状态不足，不能确认融合风险"]
    return []


def _gas_risk(sensor: Mapping[str, Any], visuals: Sequence[Mapping[str, Any]], window: float) -> Optional[Dict[str, Any]]:
    if not _is_alarm(sensor):
        return None
    matches = _visual_support(sensor, visuals, window, _GAS_VISUAL_CUES)
    best = _best_visual(matches)
    missing = _support_missing(matches, "视觉异常")
    if sensor["quality"] < MIN_FUSION_QUALITY:
        missing.append("气体报警传感器质量不足，需现场复测")
    confirmed = bool(best and best["_strong"] and sensor["quality"] >= MIN_FUSION_QUALITY)
    evidence = [sensor["event_id"], *(row["event_id"] for row in matches)]
    return _risk(
        "HF-GAS-001", "gas_exposure", "high", "confirmed" if confirmed else "uncertain",
        min(sensor["quality"], best["quality"] if best else 1.0), sensor["zone"], evidence, missing,
        "立即停止作业、撤离人员并通风；按气体种类核对 SDS/应急程序，使用现场仪器复测。",
        time_delta_seconds=(abs((best["_dt"] - sensor["_dt"]).total_seconds()) if best else None),
    )


def _heat_is_active(visual: Mapping[str, Any]) -> bool:
    active = visual["_raw"].get("active")
    if isinstance(active, bool):
        return active
    text = _norm(f"{visual['type']} {visual.get('value')} {visual.get('evidence')}")
    return any(cue in text for cue in _ACTIVE_HEAT_CUES)


def _temperature_risk(
    sensor: Mapping[str, Any],
    visuals: Sequence[Mapping[str, Any]],
    sensors: Sequence[Mapping[str, Any]],
    window: float,
    limit_c: float,
) -> Optional[Dict[str, Any]]:
    value_c = _temperature_c(sensor.get("value"), sensor.get("unit"))
    alarm = _is_alarm(sensor)
    over_limit = value_c is not None and value_c >= limit_c
    trend = _temperature_trend(sensor, sensors, window)
    rapid_rise = (
        trend["rate_c_per_minute"] is not None
        and trend["rate_c_per_minute"] >= RAPID_RISE_C_PER_MIN
        and value_c is not None
        and value_c >= limit_c * 0.8
    )
    if not (alarm or over_limit or rapid_rise):
        return None

    matches = _visual_support(sensor, visuals, window, _HEAT_VISUAL_CUES)
    active_matches = [row for row in matches if _heat_is_active(row)]
    best = _best_visual(active_matches)
    missing: List[str] = []
    if value_c is None:
        missing.append("温度读数或单位无效，需检查传感器")
    if sensor["quality"] < MIN_FUSION_QUALITY:
        missing.append("温度传感器质量不足，需校准或复测")
    if not (alarm or over_limit):
        missing.append("温度尚未达到绝对阈值，快速上升仅作为线索")
    if matches and not active_matches:
        missing.append("视觉热源未确认处于工作状态")
    missing.extend(_support_missing(active_matches, "工作热源"))
    confirmed = bool(
        best and best["_strong"] and sensor["quality"] >= MIN_FUSION_QUALITY
        and value_c is not None and (alarm or over_limit)
    )
    evidence = [sensor["event_id"], *(row["event_id"] for row in active_matches)]
    if rapid_rise:
        evidence.extend(trend.get("evidence_ids", []))
    return _risk(
        "HF-TEMP-001" if alarm or over_limit else "HF-TEMP-TREND-001",
        "overheating" if alarm or over_limit else "temperature_rising",
        "high" if alarm or over_limit else "medium",
        "confirmed" if confirmed else "uncertain",
        min(sensor["quality"], best["quality"] if best else 1.0), sensor["zone"], evidence, missing,
        "停止加热并切断热源电源，确认温度恢复；检查通风、载荷和温度传感器校准。",
        observed_temperature_c=round(value_c, 3) if value_c is not None else None,
        temperature_limit_c=limit_c,
        time_delta_seconds=(abs((best["_dt"] - sensor["_dt"]).total_seconds()) if best else None),
        time_series=trend,
    )


def _generic_high_risk(sensor: Mapping[str, Any], visuals: Sequence[Mapping[str, Any]], window: float) -> Optional[Dict[str, Any]]:
    if not _is_alarm(sensor) or _sensor_kind(sensor["type"]) in (_GAS_TYPES | _TEMP_TYPES):
        return None
    matches = _visual_support(sensor, visuals, window, _GAS_VISUAL_CUES + _HEAT_VISUAL_CUES)
    missing = _support_missing(matches, "视觉异常")
    missing.append("传感器类型或报警含义需人工确认")
    if sensor["quality"] < MIN_FUSION_QUALITY:
        missing.append("报警传感器质量不足，需现场复测")
    return _risk(
        "HF-SENSOR-HIGH-001", "sensor_high_alarm", "high", "uncertain",
        sensor["quality"], sensor["zone"], [sensor["event_id"], *(row["event_id"] for row in matches)], missing,
        "按传感器类型执行对应应急程序，优先现场复核；视觉未见异常不能取消报警。",
    )


def _visual_only_risk(visual: Mapping[str, Any], *,
                      has_sensor_events: bool = False) -> Optional[Dict[str, Any]]:
    if not _is_visual_candidate(visual):
        return None
    severity = visual["severity"] if visual["severity"] in {"low", "medium", "high"} else "uncertain"
    missing = (
        "未提供传感器事件，无法验证视觉不可见风险"
        if not has_sensor_events
        else "未关联到同区同时窗传感器事件，无法验证视觉不可见风险"
    )
    return _risk(
        "HF-VISUAL-ONLY-001", "visual_inferred_risk", severity, "uncertain",
        visual["quality"], visual["zone"], [visual["event_id"]],
        [missing, *visual.get("_issues", [])],
        "人工复核视觉异常，并补充气体、温度等传感器数据。",
        visual_type=visual["type"],
    )


def _select_alarm_sensors(
    sensors: Sequence[Mapping[str, Any]], cooldown_seconds: float,
    alarm_like: Optional[Callable[[Mapping[str, Any]], bool]] = None,
) -> List[Mapping[str, Any]]:
    """同一传感器/区域/类型的报警只生成一次，解除后冷却期内不重报。"""
    selected: List[Mapping[str, Any]] = []
    states: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for sensor in sorted(sensors, key=lambda row: row["_dt"]):
        key = (
            sensor["sensor_id"], sensor["zone_normalized"], _sensor_kind(sensor["type"]),
        )
        state = states.setdefault(key, {"status": "resolved", "resolved_at": None})
        lifecycle = sensor.get("lifecycle", "active")
        if lifecycle == "resolved":
            state["status"] = "resolved"
            state["resolved_at"] = sensor["_dt"]
            continue
        if not (alarm_like(sensor) if alarm_like is not None else _is_alarm(sensor)):
            # 普通温度读数仍要全部保留，否则会破坏温升趋势计算。
            selected.append(sensor)
            continue
        if state["status"] == "active":
            continue
        resolved_at = state.get("resolved_at")
        if (
            resolved_at is not None
            and (sensor["_dt"] - resolved_at).total_seconds() < cooldown_seconds
        ):
            continue
        selected.append(sensor)
        state["status"] = "active"
        state["resolved_at"] = None
    return selected


def fuse_events(
    visual_events: Sequence[Any],
    sensor_events: Sequence[Union[SensorEvent, Mapping[str, Any]]],
    *,
    time_window_seconds: float = 30.0,
    scene_model: Optional[Mapping[str, Mapping[str, Any]]] = None,
    alarm_cooldown_seconds: float = DEFAULT_ALARM_COOLDOWN_SECONDS,
    zone_registry: Optional[ZoneRegistry] = None,
) -> Dict[str, Any]:
    """按统一 zone_id、绝对时间差不超过窗口关联视觉与传感器事件。

    视觉事件接受 dict 或 ``RiskFinding``；``RiskFinding.location`` 作为区域，
    调用方须补充 ``timestamp``（现有核心类型没有该字段）。报警按 lifecycle
    去重，并在 resolved 后应用 cooldown。返回观测事实与推断风险分离的 JSON 可序列化字典。
    """
    registry = zone_registry if zone_registry is not None else get_default_registry()
    window = float(time_window_seconds)
    if not math.isfinite(window) or window < 0:
        raise ValueError("time_window_seconds 必须是非负有限数")
    cooldown = float(alarm_cooldown_seconds)
    if not math.isfinite(cooldown) or cooldown < 0:
        raise ValueError("alarm_cooldown_seconds 必须是非负有限数")
    visuals = [_visual_row(event, index, registry) for index, event in enumerate(visual_events)]
    sensors = [_sensor_row(event, index, registry) for index, event in enumerate(sensor_events)]
    def _alarm_like(sensor: Mapping[str, Any]) -> bool:
        # R3-FUS-02：数值超限温度（severity=medium）也要进同一个告警去重状态机。
        if _is_alarm(sensor):
            return True
        if _sensor_kind(sensor["type"]) in _TEMP_TYPES:
            limit = _scene_profile(sensor["zone"], scene_model, registry)["temperature_limit_c"]
            value_c = _temperature_c(sensor.get("value"), sensor.get("unit"))
            return value_c is not None and value_c >= limit
        return False

    risk_sensors = _select_alarm_sensors(sensors, cooldown, alarm_like=_alarm_like)
    risks: List[Dict[str, Any]] = []
    missing: List[str] = [issue for row in visuals for issue in row.get("_issues", [])]

    for sensor in risk_sensors:
        profile = _scene_profile(sensor["zone"], scene_model, registry)
        kind = _sensor_kind(sensor["type"])
        if kind in _GAS_TYPES:
            risk = _gas_risk(sensor, visuals, window)
        elif kind in _TEMP_TYPES:
            risk = _temperature_risk(sensor, visuals, sensors, window, profile["temperature_limit_c"])
        else:
            risk = _generic_high_risk(sensor, visuals, window)
        if risk:
            risks.append(risk)
            missing.extend(risk["missing_evidence"])

    if not sensors:
        missing.append("未提供传感器事件，视觉推断无法覆盖视觉不可见风险")
    elif not visuals and any(_is_alarm(sensor) for sensor in risk_sensors):
        missing.append("未提供视觉事件，传感器报警缺少现场视觉佐证")

    associated_visuals = {event_id for risk in risks for event_id in risk["evidence_ids"]}
    for visual in visuals:
        if sensors and visual["event_id"] not in associated_visuals:
            missing.append(f"视觉事件 {visual['event_id']} 未关联到同区同时窗传感器，未参与融合")
        # Visual anomalies must not vanish just because some benign (or
        # unrelated) sensor event exists. Any visual not already bound to a
        # sensor-backed risk stays as its own uncertain visual-only risk.
        if visual["event_id"] not in associated_visuals:
            risk = _visual_only_risk(visual, has_sensor_events=bool(sensors))
            if risk is not None:
                risks.append(risk)

    # R3-FUS-03：视觉和传感器都要参与（没有 visual 时传感器区域的 gas_monitoring_expected 也要查）
    for zone in dict.fromkeys(
        [v["zone"] for v in visuals] + [s["zone"] for s in sensors]
    ):
        if zone == "unknown":
            continue
        if _scene_profile(zone, scene_model, registry)["gas_monitoring_expected"]:
            has_gas = any(
                _zones_match(sensor["zone"], zone) and _sensor_kind(sensor["type"]) in _GAS_TYPES
                for sensor in sensors
            )
            if not has_gas:
                missing.append(f"区域 {zone} 配置为应有气体监测，但未提供气体传感器事件")

    confidence = max((risk["confidence"] for risk in risks), default=0.0)
    return {
        "observed_facts": [_public(row) for row in visuals] + [_public(row) for row in sensors],
        "inferred_risks": risks,
        "confidence": confidence,
        "missing_evidence": list(dict.fromkeys(missing)),
        "recommended_check": list(dict.fromkeys(risk["recommended_check"] for risk in risks)),
    }


class MQTTAdapter:
    """可选 MQTT 接线骨架：构造时不导入 paho、不连接、不下载任何内容。"""

    def __init__(self) -> None:
        self._client = None

    @staticmethod
    def availability() -> Dict[str, Any]:
        try:
            import_module("paho.mqtt.client")
        except ImportError:
            return {"available": False, "status": "unavailable", "reason": "缺少可选依赖 paho-mqtt"}
        return {"available": True, "status": "available", "reason": ""}

    def connect(self, host: str, port: int = 1883, client_id: str = "lab-safety-agent") -> Dict[str, Any]:
        """显式连接；调用方决定何时连接。骨架不自动订阅或启动网络循环。"""
        status = self.availability()
        if not status["available"]:
            return status
        if not str(host or "").strip():
            return {"available": True, "status": "unavailable", "reason": "host 不能为空"}
        try:
            mqtt = import_module("paho.mqtt.client")
            client = mqtt.Client(client_id=client_id)
            client.connect(str(host).strip(), int(port), keepalive=60)
        except Exception as exc:
            return {"available": True, "status": "error", "reason": f"{type(exc).__name__}: {exc}"}
        self._client = client
        return {"available": True, "status": "connected", "reason": ""}

    def disconnect(self) -> Dict[str, Any]:
        if self._client is None:
            return {"available": True, "status": "disconnected", "reason": "尚未连接"}
        self._client.disconnect()
        self._client = None
        return {"available": True, "status": "disconnected", "reason": ""}

    @staticmethod
    def decode_message(topic: str, payload: Union[str, bytes]) -> SensorEvent:
        """把显式收到的 JSON 消息转为 SensorEvent；缺失字段由 schema 拒绝。"""
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8")
        try:
            row = json.loads(payload)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("MQTT payload 必须是合法 JSON") from exc
        if not isinstance(row, dict):
            raise ValueError("MQTT payload 必须是 JSON 对象")
        row.setdefault("source", f"mqtt:{topic}")
        return SensorEvent.from_dict(row)

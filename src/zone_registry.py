"""Uniform zone identifiers for tracking, sensors and VLM locations.

The registry is deliberately standard-library only.  Location normalisation is
conservative: unregistered, negated or ambiguous text stays ``unknown``.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set, Tuple, Union


UNKNOWN_ZONE_ID = "unknown"
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "zones.json"
_ZONE_ID_RE = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*\Z")
#: 英文否定词带边界；中文多字否定词在「匹配到的区域词」之前一小段里才算数（W3-MISC-05）。
_NEGATIVE_RE = re.compile(
    r"(?<![a-z0-9])(?:other|different|outside|not|except|excluding|another|non|no|without)(?![a-z0-9])"
    r"|不是|并非|不在|未在|除了|除外|其他|别的|不同|另一个|另外一个|没在"
)
#: 单字/短词否定（无/非/没有）只在紧邻区域提及之前才算：
#: 「通风橱1，无异常」「非常靠近实验台2」不能因为一个无/非字就被打成 unknown。
_NEGATIVE_TAIL_RE = re.compile(r"(?:没有在|没有|没在|无|非)\s*$")
_NEGATION_WINDOW = 16


def _negated_before(text: str, start: int) -> bool:
    """start 之前的同一小句里是否在否定这个区域提及（W3-MISC-05）。"""
    window = text[max(0, start - _NEGATION_WINDOW):start]
    for separator in "，,。.;；!！?？\n":
        window = window.rsplit(separator, 1)[-1]
    for m in _NEGATIVE_RE.finditer(window):
        if m.group(0).strip().lower() in {"no", "without"}:
            # R4-EL-01 + R5-A-02：no/without 只在紧贴区域词之前才算否定；
            # 要遍历所有否定词（"no risk without bench 1" 的 without 是紧邻的）。
            if window[m.end():].strip() == "":
                return True
            continue
        return True
    return bool(_NEGATIVE_TAIL_RE.search(window))
_UNKNOWN_RE = re.compile(
    r"(?<![a-z0-9])(?:unknown|none|null|n/?a|unregistered|不确定|未知|无法确定|无区域)(?![a-z0-9])",
    re.IGNORECASE,
)
#: 中文没有空格，不能沿用 _UNKNOWN_RE 的 (?:^|\s)…(?:\s|$) 边界：
#: 「不确定在通风橱1」「不清楚是否在通风橱1」同样必须判 unknown（W3-MISC-01）。
_UNKNOWN_CJK_RE = re.compile(
    r"不确定|不清楚|未知|无法确定|无法判断|难以确认|难以确定|说不准|无区域"
)
_CHINESE_NUMBER_RE = re.compile(r"([零〇一二三四五六七八九十]+)号")
_CHINESE_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


_CHINESE_DIGIT_CHARS = "零〇一二三四五六七八九"


def _chinese_number(value: str) -> str:
    """把规范中文数字转成阿拉伯数字；不规范（如「十十」）原样返回，不能崩（W3-MISC-06）。"""
    if any(char not in _CHINESE_DIGIT_CHARS for char in value.replace("十", "")):
        return value
    if "十" in value:
        if value.count("十") != 1:
            return value
        tens, ones = value.split("十", 1)
        if len(tens) > 1 or len(ones) > 1:
            return value
        number = (_CHINESE_DIGITS[tens] if tens else 1) * 10
        if ones:
            number += _CHINESE_DIGITS[ones]
        return str(number)
    return "".join(str(_CHINESE_DIGITS[char]) for char in value)


def _prepare_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    text = _CHINESE_NUMBER_RE.sub(lambda match: f"{_chinese_number(match.group(1))}号", text)
    text = re.sub(r"[_\-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _compact(value: str) -> str:
    return re.sub(r"[\s_\-]+", "", value)


def _has_number(value: str) -> bool:
    return bool(re.search(r"\d", value) or re.search(r"[零〇一二三四五六七八九十]", value))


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


@dataclass(frozen=True)
class Zone:
    zone_id: str
    name: str
    aliases: Tuple[str, ...]
    room: str
    zone_type: str
    polygon: Tuple[Tuple[float, float], ...]
    coordinates: str
    reference_size: Optional[Tuple[float, float]]
    sensor_topic: str
    camera_id: str
    sensor_profile: Mapping[str, Any]


class ZoneRegistry:
    """Validated zone definitions plus conservative location normalisation."""

    def __init__(self, zones: Iterable[Zone] = ()):
        self._zones: Dict[str, Zone] = {}
        for zone in zones:
            if zone.zone_id in self._zones:
                raise ValueError(f"duplicate zone_id: {zone.zone_id}")
            self._zones[zone.zone_id] = zone
        self._ids: Dict[str, Set[str]] = {}
        self._names: Dict[str, Set[str]] = {}
        self._aliases: Dict[str, Set[str]] = {}
        for zone in self._zones.values():
            self._ids.setdefault(_compact(zone.zone_id), set()).add(zone.zone_id)
            self._names.setdefault(_compact(_prepare_text(zone.name)), set()).add(zone.zone_id)
            for alias in zone.aliases:
                key = _compact(_prepare_text(alias))
                if key:
                    self._aliases.setdefault(key, set()).add(zone.zone_id)

    @classmethod
    def load(cls, path: Optional[Union[str, Path]] = None) -> "ZoneRegistry":
        config_path = Path(path or DEFAULT_CONFIG_PATH)
        if not config_path.exists():
            return cls()
        payload = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(payload, Mapping):
            raise ValueError("zone config must be a JSON object")
        raw_zones = payload.get("zones")
        if not isinstance(raw_zones, list):
            raise ValueError("zone config zones must be a list")
        return cls(cls._zone_from_mapping(row, index) for index, row in enumerate(raw_zones))

    @staticmethod
    def _zone_from_mapping(row: Any, index: int) -> Zone:
        if not isinstance(row, Mapping):
            raise ValueError(f"zones[{index}] must be an object")
        zone_id = str(row.get("zone_id") or "").strip()
        if not _ZONE_ID_RE.fullmatch(zone_id):
            raise ValueError(f"zones[{index}].zone_id must be lower snake_case")
        name = str(row.get("name") or "").strip()
        if not name:
            raise ValueError(f"zone {zone_id} name must be non-empty")
        aliases_raw = row.get("aliases", [])
        if not isinstance(aliases_raw, list) or any(not isinstance(alias, str) or not alias.strip() for alias in aliases_raw):
            raise ValueError(f"zone {zone_id} aliases must be a list of non-empty strings")
        aliases = tuple(dict.fromkeys(alias.strip() for alias in aliases_raw))
        coordinates = str(row.get("coordinates") or ("reference" if row.get("reference_size") else "pixel")).strip().casefold()
        if coordinates not in {"pixel", "absolute", "normalized", "reference"}:
            raise ValueError(f"zone {zone_id} has unknown coordinates mode: {coordinates}")
        reference_raw = row.get("reference_size")
        reference_size = None
        if reference_raw is not None:
            if not isinstance(reference_raw, (list, tuple)) or len(reference_raw) != 2:
                raise ValueError(f"zone {zone_id} reference_size must be a width/height pair")
            reference_size = (
                _finite_number(reference_raw[0], f"{zone_id}.reference_size.width", 0.001),
                _finite_number(reference_raw[1], f"{zone_id}.reference_size.height", 0.001),
            )
        if coordinates == "reference" and reference_size is None:
            raise ValueError(f"zone {zone_id} reference coordinates require reference_size")
        polygon_raw = row.get("polygon")
        if not isinstance(polygon_raw, list) or len(polygon_raw) < 3:
            raise ValueError(f"zone {zone_id} needs a polygon with at least three points")
        maximum = 1.0 if coordinates == "normalized" else None
        polygon = []
        for point in polygon_raw:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise ValueError(f"zone {zone_id} polygon points must be xy pairs")
            polygon.append((
                _finite_number(point[0], f"{zone_id}.polygon.x", 0.0, maximum),
                _finite_number(point[1], f"{zone_id}.polygon.y", 0.0, maximum),
            ))
        sensor_profile = row.get("sensor_profile", {})
        if not isinstance(sensor_profile, Mapping):
            raise ValueError(f"zone {zone_id} sensor_profile must be an object")
        return Zone(
            zone_id=zone_id,
            name=name,
            aliases=aliases,
            room=str(row.get("room") or "").strip(),
            zone_type=str(row.get("type") or "").strip(),
            polygon=tuple(polygon),
            coordinates=coordinates,
            reference_size=reference_size,
            sensor_topic=str(row.get("sensor_topic") or "").strip(),
            camera_id=str(row.get("camera_id") or "").strip(),
            sensor_profile=dict(sensor_profile),
        )

    @property
    def zones(self) -> Tuple[Zone, ...]:
        return tuple(self._zones.values())

    def get(self, zone_id: str) -> Optional[Zone]:
        return self._zones.get(str(zone_id or "").strip())

    def __contains__(self, zone_id: object) -> bool:
        return isinstance(zone_id, str) and zone_id in self._zones

    def __len__(self) -> int:
        return len(self._zones)

    def normalize_location(self, text: Any) -> Tuple[str, float]:
        prepared = _prepare_text(text)
        if not prepared or _UNKNOWN_RE.search(prepared) or _UNKNOWN_CJK_RE.search(prepared):
            return UNKNOWN_ZONE_ID, 0.0
        compact = _compact(prepared)
        # W3-MISC-07：id/name/alias 三个索引先取并集再判歧义，不能按顺序短路。
        exact: Dict[str, float] = {}
        for index, confidence in ((self._ids, 1.0), (self._names, 0.98), (self._aliases, 0.95)):
            for zone_id in index.get(compact, set()):
                exact[zone_id] = max(exact.get(zone_id, 0.0), confidence)
        if len(exact) == 1:
            zone_id, confidence = next(iter(exact.items()))
            return zone_id, confidence
        if len(exact) > 1:
            return UNKNOWN_ZONE_ID, 0.0

        matches: List[Tuple[int, int, str]] = []
        negated_spans: List[Tuple[int, int]] = []
        numbered_text = _has_number(prepared)
        for zone in self._zones.values():
            for alias in zone.aliases:
                alias_text = _prepare_text(alias)
                if not alias_text or (numbered_text and not _has_number(alias_text)):
                    continue
                start_char = alias_text[0]
                end_char = alias_text[-1]
                prefix = r"(?<![a-z0-9])" if start_char.isascii() and start_char.isalnum() else ""
                suffix = r"(?![a-z0-9])" if end_char.isascii() and end_char.isalnum() else ""
                pattern = re.compile(prefix + re.escape(alias_text) + suffix)
                for match in pattern.finditer(prepared):
                    # W3-MISC-05：否定只在它紧邻这个区域提及之前时才算，不能全句扫一个「无/非」。
                    if _negated_before(prepared, match.start()):
                        negated_spans.append((match.start(), match.end()))
                        continue
                    matches.append((match.start(), match.end(), zone.zone_id))
        if negated_spans:
            # R4-EL-01：「no fume hood 1」里被否定的长别名要连同重叠的短别名(hood 1)一起丢。
            matches = [m for m in matches
                       if not any(m[0] < e and s < m[1] for s, e in negated_spans)]
        span_ids: Dict[Tuple[int, int], Set[str]] = {}
        for start, end, zone_id in matches:
            span_ids.setdefault((start, end), set()).add(zone_id)
        if any(len(zone_ids) > 1 for zone_ids in span_ids.values()):
            return UNKNOWN_ZONE_ID, 0.0
        selected: List[Tuple[int, int, str]] = []
        for match in sorted(matches, key=lambda item: (item[1] - item[0], item[0]), reverse=True):
            if any(match[0] < kept[1] and kept[0] < match[1] for kept in selected):
                continue
            selected.append(match)
        zone_ids = {match[2] for match in selected}
        if len(zone_ids) == 1:
            return next(iter(zone_ids)), 0.85
        return UNKNOWN_ZONE_ID, 0.0


@lru_cache(maxsize=1)
def get_default_registry() -> ZoneRegistry:
    return ZoneRegistry.load(DEFAULT_CONFIG_PATH)


def normalize_location(text: Any, registry: Optional[ZoneRegistry] = None) -> Tuple[str, float]:
    selected = registry if registry is not None else get_default_registry()
    return selected.normalize_location(text)


__all__ = [
    "DEFAULT_CONFIG_PATH",
    "UNKNOWN_ZONE_ID",
    "Zone",
    "ZoneRegistry",
    "get_default_registry",
    "normalize_location",
]

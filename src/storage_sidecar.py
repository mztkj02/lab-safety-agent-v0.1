"""Validation and additive-fact conversion for structured storage sidecars."""

import copy
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union


SCHEMA_VERSION = "storage-sidecar-v1"
TRI_STATE_FIELDS = (
    "chemical_reagent_present",
    "co_storage_observed",
    "same_storage_zone",
    "mixed_storage_observed",
    "segregation_visible",
    "disordered_accumulation_observed",
    "bagged_containers_mixed",
    "zone_visibility_sufficient",
)

OBSERVATION_FIELDS = frozenset({
    "observation_id", "source", "check_type", "source_image", "frame_id", "zone",
    "subject_instance_ids", *TRI_STATE_FIELDS, "per_container_labels", "evidence",
    "uncertainty", "confidence", "identity_verified", "hazard_class", "inventory_id",
    "candidate_conclusion",
})

UNKNOWN_LOCATIONS = frozenset({
    "unknown", "unclear", "unspecified", "n/a", "na", "n.a.", "not available",
    "not_applicable", "无法确定", "无法判断", "看不清", "不可见", "未知", "不详",
    "未知区域", "未知位置", "未知地点",
})


class SidecarError(ValueError):
    """A sidecar is not safe to use as structured reasoning input."""


def normalize_tri_state(value: Any = None) -> Union[bool, str]:
    """Return only JSON booleans or ``"unknown"``; never coerce text or numbers."""
    if value is None or value == "unknown":
        return "unknown"
    if type(value) is bool:
        return value
    raise SidecarError("tri-state value must be true, false, null, or 'unknown'")


def _source_image(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SidecarError("source_image must be a non-empty string")
    return value.strip()


def _bbox_number(value: Any) -> Union[int, float]:
    if type(value) not in (int, float):
        raise SidecarError("zone.bbox_xyxy must contain only finite numbers")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise SidecarError("zone.bbox_xyxy must contain only finite numbers") from exc
    if not math.isfinite(number):
        raise SidecarError("zone.bbox_xyxy must contain only finite numbers")
    rounded = round(number, 6)
    return int(rounded) if rounded.is_integer() else rounded


def _reject_unknown_observation_fields(obs: Mapping[str, Any]) -> None:
    unknown = sorted(set(obs) - OBSERVATION_FIELDS)
    if unknown:
        raise SidecarError(f"unsupported observation fields: {unknown}")


def _image_sha(value: Any, field: str = "image_sha256") -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
        raise SidecarError(f"{field} must be a 64-character hex string")
    return value.lower()


def observation_id(
    image_sha256: str,
    zone: Mapping[str, Any],
    subject_instance_ids: Iterable[str] = (),
) -> str:
    """Build the stable ID defined by the storage-sidecar-v1 schema."""
    if not isinstance(zone, Mapping):
        raise SidecarError("zone must be an object")
    try:
        anchor = {
            "location": zone["location"],
            "bbox_xyxy": list(zone["bbox_xyxy"]),
        }
    except (KeyError, TypeError) as exc:
        raise SidecarError("zone requires location and bbox_xyxy") from exc
    payload = {
        "schema": SCHEMA_VERSION,
        "image_sha256": _image_sha(image_sha256),
        "source": "storage_precheck",
        "check_type": "storage",
        "zone": {
            "location": anchor["location"],
            "bbox_xyxy": [_bbox_number(value) for value in anchor["bbox_xyxy"]],
        },
        "subject_instance_ids": sorted(subject_instance_ids),
    }
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return "obs_" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def _positive_int(value: Any, field: str) -> int:
    if type(value) is not int or value <= 0:
        raise SidecarError(f"{field} must be a positive integer")
    return value


def _image_size(image_size: Sequence[Any]) -> Tuple[int, int]:
    if (isinstance(image_size, (str, bytes)) or not isinstance(image_size, Sequence)
            or len(image_size) != 2):
        raise SidecarError("image_size must contain width and height")
    return (
        _positive_int(image_size[0], "image_size width"),
        _positive_int(image_size[1], "image_size height"),
    )


def _subject_ids(value: Any) -> List[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise SidecarError("subject_instance_ids must be an array of strings")
    return sorted(value)


def _zone(value: Any, width: int, height: int) -> Dict[str, Any]:
    if not isinstance(value, Mapping):
        raise SidecarError("zone must be an object")
    location = value.get("location")
    if not isinstance(location, str) or not location.strip():
        raise SidecarError("zone.location must be a non-empty string")
    normalized_location = location.strip().casefold()
    if (
        normalized_location in UNKNOWN_LOCATIONS
        or normalized_location.startswith("unknown")
        or "未知" in normalized_location
    ):
        raise SidecarError("zone.location must identify a visible region")
    bbox = value.get("bbox_xyxy")
    if not isinstance(bbox, list) or len(bbox) != 4:
        raise SidecarError("zone.bbox_xyxy must be a four-number array")
    bbox = [_bbox_number(number) for number in bbox]
    x1, y1, x2, y2 = bbox
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
        raise SidecarError("zone.bbox_xyxy is outside the image or has invalid corners")
    return {"location": location.strip(), "bbox_xyxy": bbox}


def _normalize_observation(
    raw: Any,
    image_sha256: str,
    source_image: str,
    width: int,
    height: int,
    index: int,
) -> Dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise SidecarError(f"observations[{index}] must be an object")
    obs = copy.deepcopy(dict(raw))
    try:
        _reject_unknown_observation_fields(obs)
        if obs.get("source") != "storage_precheck":
            raise SidecarError("source must be 'storage_precheck'")
        if obs.get("check_type") != "storage":
            raise SidecarError("check_type must be 'storage'")
        obs["source_image"] = _source_image(obs.get("source_image"))
        if obs["source_image"] != source_image:
            raise SidecarError("observation source_image does not match the sidecar")
        frame_id = obs.get("frame_id")
        if frame_id is not None and not isinstance(frame_id, str):
            raise SidecarError("frame_id must be a string or null")
        obs["frame_id"] = frame_id
        obs["zone"] = _zone(obs.get("zone"), width, height)
        obs["subject_instance_ids"] = _subject_ids(obs.get("subject_instance_ids", []))
        expected_id = observation_id(image_sha256, obs["zone"], obs["subject_instance_ids"])
        if not isinstance(obs.get("observation_id"), str) or obs["observation_id"] != expected_id:
            raise SidecarError(f"observation_id must be deterministic ({expected_id})")
        for field in TRI_STATE_FIELDS:
            obs[field] = normalize_tri_state(obs.get(field))
        if not isinstance(obs.get("per_container_labels", []), list):
            raise SidecarError("per_container_labels must be an array")
        obs["per_container_labels"] = copy.deepcopy(obs.get("per_container_labels", []))
        for field in ("evidence", "uncertainty"):
            if not isinstance(obs.get(field, ""), str):
                raise SidecarError(f"{field} must be a string")
            obs[field] = obs.get(field, "")
        confidence = obs.get("confidence")
        try:
            _conf_ok = (type(confidence) in (int, float)
                        and math.isfinite(confidence) and 0 <= confidence <= 1)
        except OverflowError:  # R2-AUX-04：超大整数 confidence 不能逃出 SidecarError 契约
            _conf_ok = False
        if not _conf_ok:
            raise SidecarError("confidence must be a finite number between 0 and 1")
        obs["identity_verified"] = normalize_tri_state(obs.get("identity_verified"))
        for field in ("hazard_class", "inventory_id"):
            if obs.get(field) is not None and not isinstance(obs[field], str):
                raise SidecarError(f"{field} must be a string or null")
            obs[field] = obs.get(field)
    except SidecarError as exc:
        raise SidecarError(f"observations[{index}]: {exc}") from exc
    return obs


def load_sidecar(
    path: Union[str, Path], expected_image_sha: str, image_size: Sequence[Any]
) -> List[Dict[str, Any]]:
    """Load and validate one sidecar, rejecting the whole file on any error."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SidecarError(f"cannot read sidecar: {exc}") from exc
    if not isinstance(data, Mapping):
        raise SidecarError("sidecar root must be an object")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise SidecarError(f"schema_version must be '{SCHEMA_VERSION}'")
    image_sha256 = _image_sha(data.get("image_sha256"))
    if image_sha256 != _image_sha(expected_image_sha, "expected_image_sha"):
        raise SidecarError("image_sha256 does not match the expected image")
    if data.get("sidecar_id") != "ssc_" + image_sha256[:16]:
        raise SidecarError("sidecar_id does not match image_sha256")
    source_image = _source_image(data.get("source_image"))
    width = _positive_int(data.get("image_width"), "image_width")
    height = _positive_int(data.get("image_height"), "image_height")
    if (width, height) != _image_size(image_size):
        raise SidecarError("sidecar image dimensions do not match image_size")
    raw_observations = data.get("observations")
    if not isinstance(raw_observations, list):
        raise SidecarError("observations must be an array")
    observations: List[Dict[str, Any]] = []
    seen_ids = set()
    for index, raw in enumerate(raw_observations):
        obs = _normalize_observation(raw, image_sha256, source_image, width, height, index)
        if obs["observation_id"] in seen_ids:
            raise SidecarError(f"duplicate observation_id: {obs['observation_id']}")
        seen_ids.add(obs["observation_id"])
        observations.append(obs)
    return observations


def observation_to_fact(
    facts: Mapping[str, Any],
    observations: Optional[Any] = None,
    *,
    image_sha256: str,
    source_image: str,
    image_size: Sequence[Any],
) -> Dict[str, Any]:
    """Return facts with validated storage observations added, never overwriting input.

    The single-observation shorthand ``observation_to_fact(obs, ...)`` is only
    accepted when the first argument actually looks like an observation. Calling
    ``observation_to_fact(facts, None)`` is an error, not an implicit reset.
    """
    if observations is None:
        if not isinstance(facts, Mapping) or not any(
            key in facts for key in ("source", "check_type", "zone")
        ):
            raise SidecarError("observations is required")
        observations = [facts]
        facts = {}
    if not isinstance(facts, Mapping):
        raise SidecarError("facts must be an object")
    if "storage_observations" in facts:
        raise SidecarError("facts.storage_observations already exists; refusing to overwrite it")
    expected_sha = _image_sha(image_sha256)
    source_image = _source_image(source_image)
    if facts.get("source_image") not in (None, source_image):
        raise SidecarError("facts.source_image does not match source_image")
    width, height = _image_size(image_size)
    if isinstance(observations, Mapping):
        observations = [observations]
    try:
        rows = list(observations)
    except TypeError as exc:
        raise SidecarError("observations must be an observation or an iterable of observations") from exc
    normalized: List[Dict[str, Any]] = []
    seen_ids = set()
    for index, raw in enumerate(rows):
        obs = _normalize_observation(raw, expected_sha, source_image, width, height, index)
        if obs["observation_id"] in seen_ids:
            raise SidecarError(f"duplicate observation_id: {obs['observation_id']}")
        seen_ids.add(obs["observation_id"])
        normalized.append(obs)
    result = copy.deepcopy(dict(facts))
    result["storage_observations"] = normalized
    return result


def sidecar_summary(observations: Iterable[Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Count complete/unknown/confirmed values and completeness for each tri-state field."""
    rows = list(observations)
    if any(not isinstance(row, Mapping) for row in rows):
        raise SidecarError("observations must contain only objects")
    total = len(rows)
    summary: Dict[str, Dict[str, Any]] = {}
    for field in TRI_STATE_FIELDS:
        values = [normalize_tri_state(row.get(field)) for row in rows]
        complete = sum(value is True or value is False for value in values)
        summary[field] = {
            "total": total,
            "complete": complete,
            "unknown": values.count("unknown"),
            "confirmed": sum(value is True for value in values),
            "complete_rate": complete / total if total else 0.0,
        }
    return summary

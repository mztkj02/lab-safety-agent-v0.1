"""Small, controlled storage-precheck pilot runner (candidate-only, shadow-only).

Purpose
-------
Run a dedicated vision precheck on at most three real reagent/storage images,
strictly validate the model's structured output against ``storage-precheck-output-v1``,
mechanically assemble a ``storage-sidecar-v1`` file (runner-owned IDs and image
binding), validate it with the existing ``load_sidecar`` adapter, and evaluate
it with ``evaluate_storage_shadow``.

This is a PILOT:
* it is not 189-sample additive acceptance and not a cutover;
* it does not sign a manifest, verify provenance, or create a release;
* it does not modify src/, configs/, the main pipeline, or blind_v1;
* it never writes or prints the API key.

Default images are three real EHS reagent-cabinet photos from
``data/real_ehs_curated`` that are neither in the 19-sample ``real_ehs`` dev
subset nor in ``data/real_ehs_blind_v1`` (the runner also enforces the blind_v1
guard by content hash).

Usage:
    .venv\\Scripts\\python.exe scripts/storage_precheck_pilot.py --dry-run
    .venv\\Scripts\\python.exe scripts/storage_precheck_pilot.py
    .venv\\Scripts\\python.exe scripts/storage_precheck_pilot.py --image data/real_ehs_curated/ehs_013_nefu_20240914_p04_017.jpeg
"""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import io
import json
import math
import mimetypes
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from PIL import Image  # noqa: E402

from llm import OpenAICompatibleVisionLLM, load_llm_settings  # noqa: E402
from reagent_storage_rules import RULE_ID, evaluate_storage_shadow  # noqa: E402
from storage_sidecar import (  # noqa: E402
    SCHEMA_VERSION as SIDECAR_SCHEMA_VERSION,
    TRI_STATE_FIELDS,
    UNKNOWN_LOCATIONS,
    SidecarError,
    load_sidecar,
    observation_id,
    observation_to_fact,
    sidecar_summary,
)

RUNNER_VERSION = "storage-precheck-pilot-0.1"
PROMPT_VERSION = "storage-precheck-pilot-v1"
OUTPUT_SCHEMA_VERSION = "storage-precheck-output-v1"
MANIFEST_SCHEMA_VERSION = "storage-pilot-run-manifest-v1"

DEFAULT_IMAGES = (
    "data/real_ehs_curated/ehs_013_nefu_20240914_p04_017.jpeg",
    "data/real_ehs_curated/ehs_022_nefu_20250708_p04_015.jpeg",
    "data/real_ehs_curated/ehs_001_nefu_20240914_p03_000.jpeg",
)

MAX_IMAGES = 3

STATUS_VALUES = ("completed", "insufficient_evidence", "refused")
LABEL_STATUS_VALUES = ("present", "missing", "detached", "illegible", "unknown")
UNKNOWN_REASON_VALUES = (
    "occluded", "out_of_frame", "blur", "too_small", "ambiguous_visual",
    "ambiguous_relation", "not_assessed", "refused", "other",
)
UNKNOWN_FIELDS = (
    "chemical_reagent_present", "co_storage_observed", "same_storage_zone",
    "mixed_storage_observed", "segregation_visible",
    "disordered_accumulation_observed", "bagged_containers_mixed",
    "zone_visibility_sufficient", "identity_verified",
)

# The dedicated raw output schema (storage-precheck-output-v1) from
# reports/fusion/storage_provenance_design.md section 3. It is written into
# every run directory and hashed into the manifest.
OUTPUT_SCHEMA: Dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "storage-precheck-output-v1",
    "type": "object",
    "additionalProperties": False,
    "required": ["schema_version", "status", "observations", "uncertainty"],
    "properties": {
        "schema_version": {"const": "storage-precheck-output-v1"},
        "status": {"enum": ["completed", "insufficient_evidence", "refused"]},
        "observations": {
            "type": "array",
            "items": {"$ref": "#/$defs/observation"},
        },
        "uncertainty": {"type": "string"},
    },
    "allOf": [
        {
            "if": {
                "properties": {"status": {"enum": ["insufficient_evidence", "refused"]}}
            },
            "then": {
                "properties": {
                    "observations": {"maxItems": 0},
                    "uncertainty": {"minLength": 1},
                }
            },
        }
    ],
    "$defs": {
        "tri": {"enum": [True, False, "unknown"]},
        "bbox": {
            "type": "array",
            "minItems": 4,
            "maxItems": 4,
            "items": {"type": "integer"},
            "prefixItems": [
                {"type": "integer", "minimum": 0},
                {"type": "integer", "minimum": 0},
                {"type": "integer", "minimum": 1},
                {"type": "integer", "minimum": 1},
            ],
        },
        "unknownField": {"enum": list(UNKNOWN_FIELDS)},
        "unknownReason": {"enum": list(UNKNOWN_REASON_VALUES)},
        "label": {
            "type": "object",
            "additionalProperties": False,
            "required": ["label_status", "confidence"],
            "properties": {
                "label_status": {"enum": list(LABEL_STATUS_VALUES)},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            },
        },
        "observation": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "zone",
                "subject_instance_ids",
                "chemical_reagent_present",
                "co_storage_observed",
                "same_storage_zone",
                "mixed_storage_observed",
                "segregation_visible",
                "disordered_accumulation_observed",
                "bagged_containers_mixed",
                "zone_visibility_sufficient",
                "per_container_labels",
                "evidence",
                "uncertainty",
                "unknown_reasons",
                "confidence",
                "identity_verified",
                "hazard_class",
                "inventory_id",
            ],
            "properties": {
                "zone": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["location", "bbox_xyxy"],
                    "properties": {
                        "location": {"type": "string", "minLength": 1},
                        "bbox_xyxy": {"$ref": "#/$defs/bbox"},
                    },
                },
                "subject_instance_ids": {
                    "type": "array",
                    "uniqueItems": True,
                    "items": {"type": "string", "minLength": 1, "pattern": "^\\S+$"},
                },
                "chemical_reagent_present": {"$ref": "#/$defs/tri"},
                "co_storage_observed": {"$ref": "#/$defs/tri"},
                "same_storage_zone": {"$ref": "#/$defs/tri"},
                "mixed_storage_observed": {"$ref": "#/$defs/tri"},
                "segregation_visible": {"$ref": "#/$defs/tri"},
                "disordered_accumulation_observed": {"$ref": "#/$defs/tri"},
                "bagged_containers_mixed": {"$ref": "#/$defs/tri"},
                "zone_visibility_sufficient": {"$ref": "#/$defs/tri"},
                "per_container_labels": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/label"},
                },
                "evidence": {"type": "string"},
                "uncertainty": {"type": "string"},
                "unknown_reasons": {
                    "type": "object",
                    "propertyNames": {"$ref": "#/$defs/unknownField"},
                    "additionalProperties": {"$ref": "#/$defs/unknownReason"},
                },
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "identity_verified": {"$ref": "#/$defs/tri"},
                "hazard_class": {"type": ["string", "null"]},
                "inventory_id": {"type": ["string", "null"]},
            },
        },
    },
}

OBSERVATION_REQUIRED = (
    "zone",
    "subject_instance_ids",
    "chemical_reagent_present",
    "co_storage_observed",
    "same_storage_zone",
    "mixed_storage_observed",
    "segregation_visible",
    "disordered_accumulation_observed",
    "bagged_containers_mixed",
    "zone_visibility_sufficient",
    "per_container_labels",
    "evidence",
    "uncertainty",
    "unknown_reasons",
    "confidence",
    "identity_verified",
    "hazard_class",
    "inventory_id",
)

PROMPT_TEMPLATE = """你是专用 storage 预检视觉模型（版本 storage-precheck-pilot-v1）。只依据本次输入的图片中直接可见的证据，判断试剂/容器在存放区域内的共存与混放关系；不要依据文件名、常识、历史标签、旧报告或示例库存猜测，不要输出最终风险结论，不要推断化学配伍禁忌、泄漏或危险类别。

输入图片：宽 {width} 像素，高 {height} 像素；像素坐标原点在左上角，x 向右、y 向下。不要使用 0-1000 归一化坐标。

只输出一个严格合法的 JSON 对象：不要 Markdown 代码围栏，不要前后解释，不要输出 JSON 以外的任何文字。顶层必须恰好包含且只包含以下 4 个字段：
- "schema_version": 固定字符串 "storage-precheck-output-v1"
- "status": "completed" | "insufficient_evidence" | "refused"
  - "completed"：图片可见且能给出至少一个区域观察（部分字段可为 "unknown"）；若图中没有可用的试剂/试剂柜存放区域，也可用 "completed" + observations 为空数组 + uncertainty 说明。
  - "insufficient_evidence"：图片太模糊、遮挡严重或不是可判断的实验室存放场景，无法形成可用观察；observations 必须为 []，uncertainty 非空。
  - "refused"：你拒绝完成该任务；observations 必须为 []，uncertainty 非空。
- "observations": 观察数组；status 不是 "completed" 时必须为空数组 []。默认只给 1 个最清晰的存放区域观察；只有明显多个独立存放区域时才给多个（最多 3 个），并保持总输出简洁以适应输出 token 上限。
- "uncertainty": 字符串；status 非 "completed" 或存在 unknown 字段时必须说明缺什么。

每个 observation 必须恰好包含且只包含以下 18 个字段（禁止出现 observation_id、source、check_type、source_image、frame_id、image_sha256、run_id、model、status 等额外字段；这些由 runner 生成）：
1. "zone": 对象，恰好包含 {"location": 可定位的中文区域描述（例如 "上层左侧"、"柜内下层托盘"；不得写 unknown、未知、看不清、N/A 等不可定位描述），"bbox_xyxy": [x1, y1, x2, y2]}。bbox 必须是 4 个整数像素坐标，满足 0 <= x1 < x2 <= {width}、0 <= y1 < y2 <= {height}，框住你描述的区域（柜格/层/托盘/成组容器）。越界、小数或 x1>=x2、y1>=y2 都会导致整图拒收。
2. "subject_instance_ids": 必须是空数组 []（本次没有提供任何实例 ID，不要编造 inst_ 或其它 ID）。
3. "chemical_reagent_present": 该区域是否有明确可见的化学试剂容器（试剂瓶/试剂桶/标签明确的试剂包装；普通杂物、食品、水杯、空玻璃器皿不算）。
4. "co_storage_observed": 该区域是否直接可见两个及以上容器（或容器组）共同存放；不能只凭“图里有几个瓶子”推断。
5. "same_storage_zone": 这些容器是否位于同一层、同一托盘、同一柜格或明确同一存放区域；仅仅出现在同一张图不算。
6. "mixed_storage_observed": 该区域是否直接可见试剂容器与其它容器/物品未按类别分开放置（例如试剂瓶与塑料袋、杂瓶、生活容器等混在一起）；仅“同柜”不等于混放。
7. "segregation_visible": 是否有可见的隔板、托盘、独立柜格等把类别隔开；无法看清或无法判断时必须用 "unknown"，不能把“没看见隔板”直接当作 false，除非该区域可见性充分且确实没有隔离。
8. "disordered_accumulation_observed": 是否直接看见密集堆叠、挤压或堆积；只是容器数量多不算。
9. "bagged_containers_mixed": 是否直接看见袋装的试剂/容器与其它容器在同一区域混放；只看见一个空塑料袋或普通袋子不算。
10. "zone_visibility_sufficient": 对该区域的支持证据是否足够充分（不要求整柜每个面都检查）。
11. "per_container_labels": 数组；只记录独立标签事实，元素必须恰好为 {"label_status": "present"|"missing"|"detached"|"illegible"|"unknown", "confidence": 0到1的数字}；没有看到独立标签时用 []。标签字段不参与也不决定任何 storage 关系字段。
12. "evidence": 字符串；用中文简洁描述直接可见的证据（有哪些容器/物品、在哪个区域、如何混放/堆积/袋装），不要写化学名称、配伍禁忌或泄漏结论。
13. "uncertainty": 字符串；只要存在任何 "unknown" 的决策字段，必须说明看不清/被遮挡/不确定的是什么；否则可为空字符串。
14. "unknown_reasons": 对象；上面的 8 个决策字段（chemical_reagent_present、co_storage_observed、same_storage_zone、mixed_storage_observed、segregation_visible、disordered_accumulation_observed、bagged_containers_mixed、zone_visibility_sufficient）中，任何值为字符串 "unknown" 的字段都必须在这里以该字段名为 key 给出原因；非 "unknown" 的字段不得出现在这里。原因只能取以下英文枚举之一："occluded"、"out_of_frame"、"blur"、"too_small"、"ambiguous_visual"、"ambiguous_relation"、"not_assessed"、"refused"、"other"。"identity_verified" 若为 "unknown" 也可以在此给出原因。
15. "confidence": 0 到 1 之间的数字，表示你对该 observation 整体判断的置信度。
16. "identity_verified": 化学身份是否已核实；通常填字符串 "unknown"。只有图中证据确实足以核验具体化学物质时才可填 true/false。
17. "hazard_class": 字符串或 null；通常填 null（未核验身份不得填写危险类别）。
18. "inventory_id": 字符串或 null；本次没有库存注册表，必须填 null。

三态字段（第 3-10 项和第 16 项）只能取 JSON 布尔 true、JSON 布尔 false 或字符串 "unknown" 三者之一；不得用 null、数字、字符串 "true"/"false"、中文或其它文本代替。只有直接可见证据充分时才填 true/false；被遮挡、模糊、超出画面、太小或无法判断关系时填 "unknown"。unknown 不是 false，也不是 true。

示例骨架（仅示意字段结构，不是答案，不要把占位词原样输出；请按图片真实可见内容填写）：
{"schema_version":"storage-precheck-output-v1","status":"completed","observations":[],"uncertainty":""}

请现在只输出符合上述契约的 JSON 对象。"""


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha_file(path: Path) -> str:
    return _sha_bytes(path.read_bytes())


def _write_json(path: Path, value: Any, *, canonical: bool = False) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if canonical:
        data = _canonical_bytes(value)
    else:
        data = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    path.write_bytes(data)
    return _sha_bytes(data)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _redact(text: str, api_key: str = "") -> str:
    if api_key:
        text = text.replace(api_key, "[REDACTED_KEY]")
    text = re.sub(r"(?i)(authorization\s*[:=]\s*bearer\s+)\S+", r"\1[REDACTED]", text)
    text = re.sub(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{8,}\b", "Bearer [REDACTED]", text)
    text = re.sub(r"\bsk-[A-Za-z0-9_\-]{8,}\b", "[REDACTED]", text)
    return text


def _safe_error(exc: BaseException, api_key: str = "") -> Dict[str, Any]:
    text = _redact(str(exc), api_key)
    match = re.search(r"HTTP (\d{3})", text)
    retried = re.search(r"已重试\s*(\d+)\s*次", text)
    return {
        "type": type(exc).__name__,
        "message": text[:2000],
        "http_status": int(match.group(1)) if match else None,
        "provider_attempts_reported": int(retried.group(1)) if retried else None,
        "rate_limited": bool(match and match.group(1) == "429"),
    }


def _failure_reason_from_error(err: Dict[str, Any]) -> str:
    status = err.get("http_status")
    if status == 429:
        return "provider_rate_limited_429"
    if status in (401, 403):
        return f"provider_auth_or_access_denied_{status}"
    if status is not None:
        return f"provider_http_{status}"
    message = str(err.get("message", "")).lower()
    if "timed out" in message or "timeout" in message:
        return "provider_timeout_or_network_error"
    return "provider_call_failed"


def _git_info() -> Dict[str, Any]:
    def run(*args: str) -> Optional[str]:
        try:
            proc = subprocess.run(
                ["git", *args], cwd=str(ROOT), capture_output=True, text=True, timeout=15
            )
            if proc.returncode != 0:
                return None
            return proc.stdout.strip()
        except Exception:
            return None

    return {
        "branch": run("branch", "--show-current"),
        "head": run("rev-parse", "HEAD"),
        "tracked_dirty": bool(run("status", "--porcelain", "--untracked-files=no")),
    }


def _safe_config(settings: Mapping[str, Any]) -> Dict[str, Any]:
    parsed = urlparse(str(settings.get("base_url") or ""))
    return {
        "base_url_host": parsed.hostname,
        "base_url_scheme": parsed.scheme,
        "model": settings.get("model"),
        "image_format": settings.get("image_format"),
        "has_api_key": bool(settings.get("api_key")),
    }


def _media_type_from_format(fmt: Optional[str], path: Path) -> str:
    if fmt:
        known = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}
        if fmt.upper() in known:
            return known[fmt.upper()]
    return mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def _load_image_context(path_value: Path) -> Dict[str, Any]:
    resolved = path_value if path_value.is_absolute() else (ROOT / path_value)
    resolved = resolved.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"image not found: {path_value}")
    data = resolved.read_bytes()
    if not data:
        raise ValueError(f"image is empty: {path_value}")
    with Image.open(io.BytesIO(data)) as image:
        width, height = image.size
        fmt = image.format
        image.load()
    if width <= 0 or height <= 0:
        raise ValueError(f"invalid image dimensions: {path_value}")
    try:
        source_image = resolved.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        source_image = resolved.as_posix()
    return {
        "absolute_path": resolved,
        "source_image": source_image,
        "data": data,
        "image_sha256": _sha_bytes(data),
        "image_width": int(width),
        "image_height": int(height),
        "image_byte_length": len(data),
        "media_type": _media_type_from_format(fmt, resolved),
        "decoded_format": fmt,
    }


def _blind_v1_hashes() -> Tuple[set, int]:
    directory = ROOT / "data" / "real_ehs_blind_v1"
    if not directory.is_dir():
        return set(), 0
    hashes = set()
    count = 0
    for path in directory.rglob("*"):
        if path.is_file():
            hashes.add(_sha_file(path))
            count += 1
    return hashes, count


def _is_tri(value: Any) -> bool:
    return value is True or value is False or value == "unknown"


def _is_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _location_is_unknown(location: str) -> bool:
    normalized = location.strip().casefold()
    return (
        normalized in UNKNOWN_LOCATIONS
        or normalized.startswith("unknown")
        or "未知" in normalized
    )


def validate_raw_payload(
    payload: Any, width: int, height: int
) -> Tuple[List[str], List[str]]:
    """Validate storage-precheck-output-v1 plus provenance cross-checks.

    Returns ``(errors, warnings)``. Error strings start with ``schema:`` or
    ``cross:`` so a rejection can say which layer failed. No error is repaired
    and no value is coerced.
    """
    errors: List[str] = []
    warnings: List[str] = []
    if not isinstance(payload, dict):
        return ["schema: root must be a JSON object"], warnings

    root_required = {"schema_version", "status", "observations", "uncertainty"}
    missing = sorted(root_required - set(payload))
    extra = sorted(set(payload) - root_required)
    if missing:
        errors.append(f"schema: root missing fields {missing}")
    if extra:
        errors.append(f"schema: root has unsupported fields {extra}")
    if payload.get("schema_version") != OUTPUT_SCHEMA_VERSION:
        errors.append("schema: schema_version must be 'storage-precheck-output-v1'")
    status = payload.get("status")
    if status not in STATUS_VALUES:
        errors.append(f"schema: status must be one of {list(STATUS_VALUES)}")
    observations = payload.get("observations")
    if not isinstance(observations, list):
        errors.append("schema: observations must be an array")
        observations = []
    if not isinstance(payload.get("uncertainty"), str):
        errors.append("schema: uncertainty must be a string")
    if status in ("insufficient_evidence", "refused"):
        if observations:
            errors.append("schema: observations must be empty when status is not completed")
        if isinstance(payload.get("uncertainty"), str) and not payload["uncertainty"].strip():
            errors.append("schema: uncertainty must be non-empty when status is not completed")
    if len(observations) > 3:
        errors.append("cross: at most 3 observations are allowed in this pilot")

    if not isinstance(observations, list):
        return errors[:40], warnings

    for index, obs in enumerate(observations):
        prefix = f"observations[{index}]"
        if not isinstance(obs, dict):
            errors.append(f"schema: {prefix} must be an object")
            continue
        missing = sorted(set(OBSERVATION_REQUIRED) - set(obs))
        extra = sorted(set(obs) - set(OBSERVATION_REQUIRED))
        if missing:
            errors.append(f"schema: {prefix} missing fields {missing}")
        if extra:
            errors.append(f"schema: {prefix} has unsupported fields {extra}")

        zone = obs.get("zone")
        if not isinstance(zone, dict):
            errors.append(f"schema: {prefix}.zone must be an object")
        else:
            if set(zone) != {"location", "bbox_xyxy"}:
                errors.append(f"schema: {prefix}.zone must contain exactly location and bbox_xyxy")
            location = zone.get("location")
            if not isinstance(location, str) or not location.strip():
                errors.append(f"schema: {prefix}.zone.location must be a non-empty string")
            elif _location_is_unknown(location):
                errors.append(f"cross: {prefix}.zone.location must identify a visible region")
            bbox = zone.get("bbox_xyxy")
            if not isinstance(bbox, list) or len(bbox) != 4:
                errors.append(f"schema: {prefix}.zone.bbox_xyxy must be a four-number array")
            elif any(type(value) is not int for value in bbox):
                errors.append(f"schema: {prefix}.zone.bbox_xyxy values must be integers")
            else:
                x1, y1, x2, y2 = bbox
                if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
                    errors.append(
                        f"cross: {prefix}.zone.bbox_xyxy {bbox} is outside the {width}x{height} image or has invalid corners"
                    )

        subject_ids = obs.get("subject_instance_ids")
        if not isinstance(subject_ids, list) or any(
            not isinstance(item, str) or not item.strip() or re.search(r"\s", item)
            for item in subject_ids
        ):
            errors.append(f"schema: {prefix}.subject_instance_ids must be an array of non-empty strings without whitespace")
        elif subject_ids:
            errors.append(
                f"cross: {prefix}.subject_instance_ids must be [] in this pilot (no instance registry is supplied)"
            )
        elif len(set(subject_ids)) != len(subject_ids):
            errors.append(f"schema: {prefix}.subject_instance_ids must be unique")

        for field in TRI_STATE_FIELDS:
            if not _is_tri(obs.get(field)):
                errors.append(f"schema: {prefix}.{field} must be true, false, or 'unknown'")
        if not _is_tri(obs.get("identity_verified")):
            errors.append(f"schema: {prefix}.identity_verified must be true, false, or 'unknown'")

        labels = obs.get("per_container_labels")
        if not isinstance(labels, list):
            errors.append(f"schema: {prefix}.per_container_labels must be an array")
        else:
            for label_index, label in enumerate(labels):
                lprefix = f"{prefix}.per_container_labels[{label_index}]"
                if not isinstance(label, dict):
                    errors.append(f"schema: {lprefix} must be an object")
                    continue
                if set(label) != {"label_status", "confidence"}:
                    errors.append(f"schema: {lprefix} must contain exactly label_status and confidence")
                if label.get("label_status") not in LABEL_STATUS_VALUES:
                    errors.append(f"schema: {lprefix}.label_status is not an allowed enum value")
                conf = label.get("confidence")
                if not _is_number(conf) or not 0 <= conf <= 1:
                    errors.append(f"schema: {lprefix}.confidence must be a number in [0, 1]")

        for field in ("evidence", "uncertainty"):
            if not isinstance(obs.get(field), str):
                errors.append(f"schema: {prefix}.{field} must be a string")

        unknown_reasons = obs.get("unknown_reasons")
        if not isinstance(unknown_reasons, dict):
            errors.append(f"schema: {prefix}.unknown_reasons must be an object")
            unknown_reasons = {}
        else:
            for key, reason in unknown_reasons.items():
                if key not in UNKNOWN_FIELDS:
                    errors.append(f"schema: {prefix}.unknown_reasons has unsupported field '{key}'")
                if reason not in UNKNOWN_REASON_VALUES:
                    errors.append(f"schema: {prefix}.unknown_reasons['{key}'] is not an allowed reason")

        unknown_decision_fields = [
            field for field in TRI_STATE_FIELDS if obs.get(field) == "unknown"
        ]
        for field in unknown_decision_fields:
            if field not in unknown_reasons:
                errors.append(
                    f"cross: {prefix}.{field} is 'unknown' but unknown_reasons has no entry for it"
                )
        for key in unknown_reasons:
            if obs.get(key) != "unknown":
                errors.append(
                    f"cross: {prefix}.unknown_reasons has '{key}' but that field is not 'unknown'"
                )
        # ``identity_verified`` defaults to "unknown" in this pilot (no
        # identity registry is provided), so it must not by itself force a
        # non-empty uncertainty/unknown reason. The eight decision fields do.
        any_unknown = bool(unknown_decision_fields)
        obs_uncertainty = obs.get("uncertainty")
        if any_unknown and isinstance(obs_uncertainty, str) and not obs_uncertainty.strip():
            errors.append(
                f"cross: {prefix}.uncertainty must be non-empty when a field is 'unknown'"
            )

        confidence = obs.get("confidence")
        if not _is_number(confidence) or not 0 <= confidence <= 1:
            errors.append(f"schema: {prefix}.confidence must be a number in [0, 1]")
        for field in ("hazard_class", "inventory_id"):
            value = obs.get(field)
            if value is not None and not isinstance(value, str):
                errors.append(f"schema: {prefix}.{field} must be a string or null")
        if obs.get("identity_verified") is not True and (
            obs.get("hazard_class") is not None or obs.get("inventory_id") is not None
        ):
            warnings.append(
                f"{prefix}: hazard_class/inventory_id present while identity_verified is not true; "
                "they are ignored by storage shadow and do not establish identity"
            )
        if len(errors) >= 40:
            errors.append("cross: validation stopped after 40 errors")
            break
    return errors, warnings


def build_sidecar(
    payload: Mapping[str, Any],
    context: Mapping[str, Any],
    *,
    run_id: str,
    created_at: str,
    model_name: str,
) -> Tuple[Dict[str, Any], List[str]]:
    """Mechanically map a validated raw payload to storage-sidecar-v1.

    The runner supplies only identity/source constants and runner-computed
    image context/observation IDs. Visual fields are copied from the payload;
    ``unknown_reasons`` is validated raw-only metadata and is not a sidecar
    observation field.
    """
    image_sha = str(context["image_sha256"])
    source_image = str(context["source_image"])
    zone_events = []
    built: List[Dict[str, Any]] = []
    seen_ids = set()
    for raw_obs in payload["observations"]:
        zone = {
            "location": raw_obs["zone"]["location"].strip(),
            "bbox_xyxy": [int(value) for value in raw_obs["zone"]["bbox_xyxy"]],
        }
        subject_ids = list(raw_obs["subject_instance_ids"])
        obs_identifier = observation_id(image_sha, zone, subject_ids)
        if obs_identifier in seen_ids:
            zone_events.append(f"duplicate deterministic observation_id: {obs_identifier}")
        seen_ids.add(obs_identifier)
        observation: Dict[str, Any] = {
            "observation_id": obs_identifier,
            "source": "storage_precheck",
            "check_type": "storage",
            "source_image": source_image,
            "frame_id": None,
            "zone": zone,
            "subject_instance_ids": subject_ids,
        }
        for field in TRI_STATE_FIELDS:
            observation[field] = raw_obs[field]
        observation.update({
            "per_container_labels": copy.deepcopy(raw_obs["per_container_labels"]),
            "evidence": raw_obs["evidence"],
            "uncertainty": raw_obs["uncertainty"],
            "confidence": raw_obs["confidence"],
            "identity_verified": raw_obs["identity_verified"],
            "hazard_class": raw_obs["hazard_class"],
            "inventory_id": raw_obs["inventory_id"],
        })
        built.append(observation)
    sidecar = {
        "schema_version": SIDECAR_SCHEMA_VERSION,
        "sidecar_id": "ssc_" + image_sha[:16],
        "source_image": source_image,
        "image_sha256": image_sha,
        "image_width": int(context["image_width"]),
        "image_height": int(context["image_height"]),
        "produced_by": {
            "agent": "dedicated_storage_precheck_pilot",
            "model": model_name,
            "run_id": run_id,
            "created_at": created_at,
        },
        "observations": built,
    }
    return sidecar, zone_events


def _render_image_url(data: bytes, media_type: str, image_format: str) -> str:
    encoded = base64.b64encode(data).decode("ascii")
    if image_format == "base64":
        return encoded
    return f"data:{media_type};base64,{encoded}"


def _relative_to_run(path: Path, run_dir: Path) -> str:
    return path.relative_to(run_dir).as_posix()


def _write_rejection(run_dir: Path, item_id: str, record: Mapping[str, Any]) -> Tuple[str, str]:
    path = run_dir / "rejections" / f"{item_id}.json"
    digest = _write_json(path, record)
    return _relative_to_run(path, run_dir), digest


def _aggregate_summary(items: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    field_totals: Dict[str, Dict[str, Any]] = {
        field: {"total": 0, "complete": 0, "unknown": 0, "confirmed": 0, "complete_rate": 0.0}
        for field in TRI_STATE_FIELDS
    }
    status_counts = {"valid": 0, "rejected": 0, "no_observation": 0}
    reasons: Dict[str, int] = {}
    valid_observations = 0
    shadow_candidates = 0
    shadow_confirmed = 0
    provider_success = 0
    for item in items:
        status = str(item.get("status"))
        if status in status_counts:
            status_counts[status] += 1
        if status != "valid":
            reason = str(item.get("reason") or "unknown")
            reasons[reason] = reasons.get(reason, 0) + 1
        provider_success += int(item.get("provider_successful_http_calls") or 0)
        if status == "valid":
            valid_observations += int(item.get("adapter_validation", {}).get("observation_count") or 0)
            summary = item.get("field_summary") or {}
            for field in TRI_STATE_FIELDS:
                row = summary.get(field, {})
                for key in ("total", "complete", "unknown", "confirmed"):
                    field_totals[field][key] += int(row.get(key) or 0)
            shadow_candidates += int(item.get("shadow", {}).get("candidate_count") or 0)
            shadow_confirmed += int(item.get("shadow", {}).get("confirmed_observation_count") or 0)
    for field in TRI_STATE_FIELDS:
        total = field_totals[field]["total"]
        field_totals[field]["complete_rate"] = (
            field_totals[field]["complete"] / total if total else 0.0
        )
    total_cells = sum(row["total"] for row in field_totals.values())
    complete_cells = sum(row["complete"] for row in field_totals.values())
    unknown_cells = sum(row["unknown"] for row in field_totals.values())
    confirmed_cells = sum(row["confirmed"] for row in field_totals.values())
    return {
        "attempted_images": len(items),
        "provider_successful_http_calls": provider_success,
        "status_counts": status_counts,
        "valid_sidecars": status_counts["valid"],
        "valid_observations": valid_observations,
        "rejected_items": status_counts["rejected"],
        "no_observation_items": status_counts["no_observation"],
        "rejection_or_no_observation_reasons": reasons,
        "shadow_candidates": shadow_candidates,
        "shadow_confirmed_observations": shadow_confirmed,
        "field_completeness": field_totals,
        "overall": {
            "total_tri_state_cells": total_cells,
            "complete_cells": complete_cells,
            "unknown_cells": unknown_cells,
            "confirmed_cells": confirmed_cells,
            "complete_rate": (complete_cells / total_cells) if total_cells else None,
        },
    }


def _process_item(
    *,
    index: int,
    context: Mapping[str, Any],
    run_dir: Path,
    run_id: str,
    created_at: str,
    llm: Optional[OpenAICompatibleVisionLLM],
    llm_error: Optional[Dict[str, Any]],
    requested_model: Optional[str],
    image_format: str,
    max_tokens: int,
    api_key_redaction_source: str,
) -> Dict[str, Any]:
    item_id = f"item_{index:02d}_{context['image_sha256'][:8]}"
    item: Dict[str, Any] = {
        "item_id": item_id,
        "ordinal": index,
        "source_image": context["source_image"],
        "source_image_sha256": context["image_sha256"],
        "input_image_sha256": context["image_sha256"],
        "image_sha256": context["image_sha256"],
        "image_width": context["image_width"],
        "image_height": context["image_height"],
        "image_byte_length": context["image_byte_length"],
        "media_type": context["media_type"],
        "requested_model": requested_model,
        "status": None,
        "stage": None,
        "reason": None,
        "provider_successful_http_calls": 0,
    }
    prompt_rendered = (
        PROMPT_TEMPLATE.replace("{width}", str(context["image_width"]))
        .replace("{height}", str(context["image_height"]))
    )
    rendered_path = run_dir / "prompts" / f"{item_id}.txt"
    rendered_bytes = prompt_rendered.encode("utf-8")
    rendered_path.parent.mkdir(parents=True, exist_ok=True)
    rendered_path.write_bytes(rendered_bytes)
    item["rendered_prompt_path"] = _relative_to_run(rendered_path, run_dir)
    item["rendered_prompt_sha256"] = _sha_bytes(rendered_bytes)

    def fail(
        *,
        status: str,
        stage: str,
        reason: str,
        errors: Optional[List[str]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        item.update({"status": status, "stage": stage, "reason": reason})
        if errors:
            item["errors"] = errors
        if extra:
            item.update(extra)
        record: Dict[str, Any] = {
            "outcome": status,
            "stage": stage,
            "reason": reason,
            "item_id": item_id,
            "source_image": context["source_image"],
            "input_image_sha256": context["image_sha256"],
            "image_width": context["image_width"],
            "image_height": context["image_height"],
            "requested_model": requested_model,
            "returned_model": item.get("returned_model"),
            "errors": errors or [],
            "error": item.get("error"),
            "recorded_at": _utc_now(),
        }
        if item.get("provider_response_id"):
            record["provider_response_id"] = item["provider_response_id"]
        if item.get("raw_response_path"):
            record["raw_response_path"] = item["raw_response_path"]
            record["raw_response_sha256"] = item.get("raw_response_sha256")
        if item.get("raw_content_path"):
            record["raw_content_path"] = item["raw_content_path"]
            record["raw_content_sha256"] = item.get("raw_content_sha256")
        if item.get("structured_payload_path"):
            record["structured_payload_path"] = item["structured_payload_path"]
            record["structured_payload_sha256"] = item.get("structured_payload_sha256")
        if item.get("invalid_sidecar") is not None:
            record["invalid_sidecar"] = item.pop("invalid_sidecar")
        path_rel, digest = _write_rejection(run_dir, item_id, record)
        item["rejection_path"] = path_rel
        item["rejection_sha256"] = digest
        return item

    if llm is None:
        err = llm_error or {"type": "ConfigurationError", "message": "model client unavailable"}
        item["error"] = err
        reason = "missing_api_key" if err.get("type") == "MissingAPIKey" else "model_client_unavailable"
        return fail(status="rejected", stage="configuration", reason=reason, errors=[err.get("message", "")])

    url = _render_image_url(context["data"], context["media_type"], image_format)
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": prompt_rendered},
            {"type": "image_url", "image_url": {"url": url}},
        ],
    }]
    before_calls = int(getattr(llm, "calls", 0))
    started = time.time()
    try:
        response = llm._post(messages)
    except Exception as exc:  # noqa: BLE001 - failures must be recorded, never faked
        elapsed_ms = int((time.time() - started) * 1000)
        err = _safe_error(exc, api_key_redaction_source)
        item["error"] = err
        item["elapsed_ms"] = elapsed_ms
        return fail(
            status="rejected",
            stage="provider_call",
            reason=_failure_reason_from_error(err),
            errors=[err["message"]],
        )
    elapsed_ms = int((time.time() - started) * 1000)
    after_calls = int(getattr(llm, "calls", 0))
    item["elapsed_ms"] = elapsed_ms
    item["provider_successful_http_calls"] = max(0, after_calls - before_calls)

    raw_path = run_dir / "raw" / f"{item_id}.provider-response.json"
    raw_sha = _write_json(raw_path, response)
    item["raw_response_path"] = _relative_to_run(raw_path, run_dir)
    item["raw_response_sha256"] = raw_sha

    if not isinstance(response, dict):
        return fail(
            status="rejected",
            stage="provider_response",
            reason="provider_response_not_object",
            errors=["provider response root is not a JSON object"],
        )

    returned_model = response.get("model") if isinstance(response.get("model"), str) else None
    item["returned_model"] = returned_model
    item["provider_response_id"] = response.get("id")
    item["provider_system_fingerprint"] = response.get("system_fingerprint")
    item["provider_usage"] = response.get("usage") if isinstance(response.get("usage"), dict) else None
    if returned_model is None:
        item["returned_model_missing"] = True
    elif requested_model and returned_model != requested_model:
        return fail(
            status="rejected",
            stage="provider_response",
            reason="model_mismatch",
            errors=[f"requested model {requested_model!r} != returned model {returned_model!r}"],
        )

    try:
        content = response["choices"][0]["message"].get("content")
    except (KeyError, IndexError, TypeError, AttributeError):
        return fail(
            status="rejected",
            stage="provider_response",
            reason="provider_response_shape_error",
            errors=["choices[0].message.content is missing"],
        )
    if content is None:
        content = ""
    if not isinstance(content, str):
        return fail(
            status="rejected",
            stage="provider_response",
            reason="content_not_string",
            errors=["choices[0].message.content is not a string"],
        )
    content_bytes = content.encode("utf-8")
    content_path = run_dir / "raw" / f"{item_id}.content.txt"
    content_path.write_bytes(content_bytes)
    item["raw_content_path"] = _relative_to_run(content_path, run_dir)
    item["raw_content_sha256"] = _sha_bytes(content_bytes)
    if not content.strip():
        return fail(
            status="rejected",
            stage="content_parse",
            reason="empty_content",
            errors=["provider content is empty"],
        )

    # Strictly parse the whole content: markdown fences / prose are rejected.
    try:
        payload = json.loads(content.strip())
    except json.JSONDecodeError as exc:
        return fail(
            status="rejected",
            stage="content_parse",
            reason="non_json_or_wrapped_content",
            errors=[f"content is not a strict JSON document: {exc}"],
        )
    if not isinstance(payload, dict):
        return fail(
            status="rejected",
            stage="content_parse",
            reason="payload_not_object",
            errors=["parsed JSON root is not an object"],
        )
    payload_path = run_dir / "payload" / f"{item_id}.structured.json"
    payload_sha = _write_json(payload_path, payload, canonical=True)
    item["structured_payload_path"] = _relative_to_run(payload_path, run_dir)
    item["structured_payload_sha256"] = payload_sha

    errors, warnings = validate_raw_payload(
        payload, context["image_width"], context["image_height"]
    )
    item["raw_validation"] = {"passed": not errors, "errors": errors, "warnings": warnings}
    if errors:
        schema_only = all(error.startswith("schema:") for error in errors)
        return fail(
            status="rejected",
            stage="raw_validation",
            reason="raw_schema_invalid" if schema_only else "raw_cross_validation_failed",
            errors=errors,
        )

    status = payload["status"]
    if status == "refused":
        return fail(
            status="rejected",
            stage="model_status",
            reason="model_refused",
            errors=[str(payload.get("uncertainty") or "model returned status=refused")],
        )
    if status == "insufficient_evidence":
        return fail(
            status="no_observation",
            stage="model_status",
            reason="insufficient_evidence",
            errors=[str(payload.get("uncertainty") or "model returned insufficient_evidence")],
        )
    if not payload["observations"]:
        return fail(
            status="no_observation",
            stage="model_status",
            reason="completed_with_zero_observations",
            errors=[str(payload.get("uncertainty") or "model returned no observations")],
        )

    model_name = returned_model or requested_model or ""
    sidecar, duplicate_errors = build_sidecar(
        payload, context, run_id=run_id, created_at=created_at, model_name=model_name
    )
    if duplicate_errors:
        return fail(
            status="rejected",
            stage="sidecar_build",
            reason="duplicate_observation_id",
            errors=duplicate_errors,
        )
    sidecar_bytes = _canonical_bytes(sidecar)
    sidecar_sha = _sha_bytes(sidecar_bytes)
    candidate_dir = run_dir / "sidecars" / item_id
    candidate_dir.mkdir(parents=True, exist_ok=True)
    candidate_path = candidate_dir / f".candidate-{sidecar_sha}.json"
    candidate_path.write_bytes(sidecar_bytes)

    try:
        loaded = load_sidecar(
            candidate_path,
            expected_image_sha=context["image_sha256"],
            image_size=(context["image_width"], context["image_height"]),
        )
    except SidecarError as exc:
        error_text = _redact(str(exc), api_key_redaction_source)
        item["invalid_sidecar"] = sidecar
        try:
            candidate_path.unlink()
        except OSError:
            pass
        return fail(
            status="rejected",
            stage="sidecar_adapter_validation",
            reason="sidecar_adapter_rejected",
            errors=[error_text],
        )

    final_path = candidate_dir / f"{sidecar_sha}.json"
    candidate_path.replace(final_path)
    item["sidecar_path"] = _relative_to_run(final_path, run_dir)
    item["sidecar_sha256"] = sidecar_sha
    item["adapter_validation"] = {
        "passed": True,
        "observation_count": len(loaded),
        "observation_ids": [obs["observation_id"] for obs in loaded],
        "observation_content_sha256": {
            obs["observation_id"]: _sha_bytes(_canonical_bytes(obs)) for obs in loaded
        },
        "image_sha256": context["image_sha256"],
        "image_size": [context["image_width"], context["image_height"]],
        "source_image": context["source_image"],
    }
    item["observation_ids"] = [obs["observation_id"] for obs in loaded]
    item["warnings"] = warnings

    try:
        facts = observation_to_fact(
            {},
            loaded,
            image_sha256=context["image_sha256"],
            source_image=context["source_image"],
            image_size=(context["image_width"], context["image_height"]),
        )
        shadow = evaluate_storage_shadow(
            facts,
            image_sha256=context["image_sha256"],
            source_image=context["source_image"],
            image_size=(context["image_width"], context["image_height"]),
        )
    except Exception as exc:  # noqa: BLE001
        error_text = _redact(str(exc), api_key_redaction_source)
        item["invalid_sidecar"] = sidecar
        try:
            final_path.unlink()
        except OSError:
            pass
        return fail(
            status="rejected",
            stage="shadow_evaluation",
            reason="shadow_evaluation_failed",
            errors=[error_text],
        )

    shadow_path = run_dir / "shadow" / f"{item_id}.json"
    shadow_sha = _write_json(shadow_path, shadow)
    item["shadow_path"] = _relative_to_run(shadow_path, run_dir)
    item["shadow_sha256"] = shadow_sha
    if shadow.get("sidecar_valid") is not True:
        item["invalid_sidecar"] = sidecar
        try:
            final_path.unlink()
        except OSError:
            pass
        return fail(
            status="rejected",
            stage="shadow_evaluation",
            reason="shadow_adapter_revalidation_failed",
            errors=[str(error) for error in shadow.get("errors", [])] or ["shadow sidecar_valid is not true"],
        )

    item["shadow"] = {
        "mode": shadow.get("mode"),
        "rule_id": shadow.get("rule_id"),
        "sidecar_present": shadow.get("sidecar_present"),
        "sidecar_valid": shadow.get("sidecar_valid"),
        "confidence_calibration": shadow.get("confidence_calibration"),
        "observation_count": len(shadow.get("observations", [])),
        "candidate_count": len(shadow.get("candidates", [])),
        "confirmed_observation_count": sum(
            1 for row in shadow.get("observations", []) if row.get("status") == "confirmed"
        ),
        "not_confirmed_observation_count": sum(
            1 for row in shadow.get("observations", []) if row.get("status") != "confirmed"
        ),
        "candidate_observation_ids": [
            row.get("observation_id") for row in shadow.get("candidates", [])
        ],
    }
    item["field_summary"] = shadow["field_completeness"]
    item["status"] = "valid"
    item["stage"] = "completed"
    item["reason"] = None

    # The request used the fixed byte snapshot; confirm the source file did not
    # change underneath the run before calling the binding valid.
    try:
        current_sha = _sha_file(context["absolute_path"])
    except OSError:
        current_sha = None
    item["source_file_sha_after_call"] = current_sha
    item["input_hash_stable_during_run"] = current_sha == context["image_sha256"]
    if not item["input_hash_stable_during_run"]:
        item["warnings"].append("source file hash changed during run; binding only covers the fixed in-memory snapshot")
    return item


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Controlled small-batch storage precheck pilot (candidate/shadow only; never prints keys)."
    )
    parser.add_argument(
        "--image", action="append", default=None,
        help="image path (repeatable, at most 3; defaults to three real EHS reagent-cabinet photos)",
    )
    parser.add_argument(
        "--out-dir", default="reports/fusion/storage_pilot",
        help="output root (default: reports/fusion/storage_pilot)",
    )
    parser.add_argument("--run-id", default=None, help="optional explicit run id (must not already exist)")
    parser.add_argument("--max-retries", type=int, default=2, help="LLM client max_retries for non-429 errors")
    parser.add_argument("--rate-limit-retries", type=int, default=2, help="LLM client extra 429 retries")
    parser.add_argument("--sleep-between", type=float, default=1.5, help="seconds between image requests")
    parser.add_argument(
        "--max-tokens", type=int, default=1024,
        help="completion max_tokens; GLM-4V-Flash accepts only [1,1024]; 0 keeps env/default",
    )
    parser.add_argument("--dry-run", action="store_true", help="validate image paths/hashes/config only; no model calls or writes")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    images = list(args.image) if args.image else list(DEFAULT_IMAGES)
    if not images:
        raise SystemExit("no images selected")
    if len(images) > MAX_IMAGES:
        raise SystemExit(f"this pilot allows at most {MAX_IMAGES} images; got {len(images)}")

    contexts = [_load_image_context(Path(value)) for value in images]
    hashes = [ctx["image_sha256"] for ctx in contexts]
    if len(set(hashes)) != len(hashes):
        raise SystemExit("duplicate image content in selected images; refusing to process the same bytes twice")
    blind_hashes, blind_count = _blind_v1_hashes()
    for ctx in contexts:
        if ctx["image_sha256"] in blind_hashes or "real_ehs_blind_v1" in ctx["absolute_path"].parts:
            raise SystemExit(
                f"refusing blind_v1 image {ctx['source_image']} (pilot must not run blind_v1)"
            )

    settings = load_llm_settings()
    config = _safe_config(settings)
    print(
        "[pilot] config: host={host} model={model} has_key={has_key} image_format={fmt}".format(
            host=config["base_url_host"], model=config["model"],
            has_key=config["has_api_key"], fmt=config["image_format"],
        )
    )
    print(f"[pilot] scope: max_images={MAX_IMAGES} blind_v1_hashes_checked={blind_count} (excluded)")
    for index, ctx in enumerate(contexts, 1):
        print(
            f"[pilot] image {index}/{len(contexts)}: {ctx['source_image']} "
            f"sha256={ctx['image_sha256']} size={ctx['image_width']}x{ctx['image_height']} "
            f"bytes={ctx['image_byte_length']} media={ctx['media_type']}"
        )
    if args.dry_run:
        print("[pilot] dry-run only; no model request made and no files written")
        return 0

    run_id = args.run_id or (
        "sp-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    )
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = (ROOT / out_dir).resolve()
    run_dir = out_dir / "runs" / run_id
    if run_dir.exists():
        raise SystemExit(f"run directory already exists; refusing to overwrite immutable run: {run_dir}")
    for sub in ("raw", "payload", "sidecars", "shadow", "rejections", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    created_at = _utc_now()
    git_info = _git_info()
    prompt_template_bytes = PROMPT_TEMPLATE.encode("utf-8")
    (run_dir / "prompts" / "prompt_template.txt").write_bytes(prompt_template_bytes)
    schema_path = run_dir / "output-schema.json"
    schema_sha = _write_json(schema_path, OUTPUT_SCHEMA, canonical=True)
    output_schema_sha = _sha_bytes(_canonical_bytes(OUTPUT_SCHEMA))
    prompt_template_sha = _sha_bytes(prompt_template_bytes)

    api_key = str(settings.get("api_key") or "")
    llm: Optional[OpenAICompatibleVisionLLM] = None
    llm_error: Optional[Dict[str, Any]] = None
    if not api_key:
        llm_error = {"type": "MissingAPIKey", "message": "no API key configured in .env/configs"}
    else:
        try:
            llm = OpenAICompatibleVisionLLM(
                max_retries=args.max_retries, rate_limit_retries=args.rate_limit_retries
            )
            if args.max_tokens and args.max_tokens > 0:
                llm.max_tokens = args.max_tokens
        except Exception as exc:  # noqa: BLE001
            llm_error = _safe_error(exc, api_key)
            llm = None

    requested_model = config["model"]
    if llm is not None:
        requested_model = llm.model
        image_format = llm.image_format
        max_attempts = max(llm.max_retries + 1, 2) + llm.rate_limit_retries
        request_parameters = {
            "temperature": _env_float("SAFETY_LLM_TEMPERATURE", 0.0),
            "response_format_requested": "json_object",
            "response_format_fallback_note": "OpenAICompatibleVisionLLM._post may retry once without response_format on HTTP 400; not separately observable here",
            "max_tokens": llm.max_tokens or None,
            "reasoning_effort": llm.reasoning_effort or None,
            "timeout_seconds": llm.timeout,
            "max_retries": llm.max_retries,
            "rate_limit_retries": llm.rate_limit_retries,
            "max_attempts_per_item_for_429_or_transient": max_attempts,
        }
    else:
        image_format = config["image_format"]
        request_parameters = {
            "temperature": None,
            "response_format_requested": "json_object",
            "max_tokens": args.max_tokens or None,
            "max_retries": args.max_retries,
            "rate_limit_retries": args.rate_limit_retries,
        }

    manifest: Dict[str, Any] = {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "pilot_only": True,
        "acceptance_scope": "storage_precheck_pilot_only__not_189_additive__not_cutover",
        "provenance_status": "unsigned_pilot_candidate_only__not_provenance_verified__not_released",
        "signature": None,
        "release_status": "not_released",
        "run_id": run_id,
        "created_at": created_at,
        "finished_at": None,
        "run_status": "in_progress",
        "runner": {
            "agent": "dedicated_storage_precheck_pilot",
            "runner_version": RUNNER_VERSION,
            "runner_source_sha256": _sha_file(Path(__file__).resolve()),
            "code_commit": git_info.get("head"),
            "git_branch": git_info.get("branch"),
            "tracked_worktree_dirty": git_info.get("tracked_dirty"),
            "python_version": sys.version.split()[0],
            "project_root": str(ROOT),
        },
        "model": {
            "protocol": "openai_compatible_chat_completions",
            "provider_host": config["base_url_host"],
            "base_url_scheme": config["base_url_scheme"],
            "requested": requested_model,
            "returned_models_observed": [],
            "revision": None,
            "system_fingerprints_observed": [],
            "reproducibility_limited": True,
            "reproducibility_note": "provider exposes an alias/model name, not an immutable model revision; manifest is unsigned",
            "has_api_key": config["has_api_key"],
        },
        "prompt": {
            "version": PROMPT_VERSION,
            "template_sha256": prompt_template_sha,
            "template_path": "prompts/prompt_template.txt",
        },
        "output_schema": {
            "version": OUTPUT_SCHEMA_VERSION,
            "schema_sha256": output_schema_sha,
            "path": _relative_to_run(schema_path, run_dir),
        },
        "sidecar_schema": {
            "version": SIDECAR_SCHEMA_VERSION,
            "adapter_source": "src/storage_sidecar.py",
            "adapter_source_sha256": _sha_file(SRC / "storage_sidecar.py"),
            "rule_source": "src/reagent_storage_rules.py",
            "rule_source_sha256": _sha_file(SRC / "reagent_storage_rules.py"),
            "rule_id": RULE_ID,
            "rule_mode": "shadow_only",
        },
        "dependency_sha256": {
            "src/llm.py": _sha_file(SRC / "llm.py"),
            "src/storage_sidecar.py": _sha_file(SRC / "storage_sidecar.py"),
            "src/reagent_storage_rules.py": _sha_file(SRC / "reagent_storage_rules.py"),
        },
        "request_parameters": request_parameters,
        "image_format": image_format,
        "scope_guards": {
            "max_images": MAX_IMAGES,
            "blind_v1_hashes_checked": blind_count,
            "selected_images_in_blind_v1": False,
            "main_pipeline_invoked": False,
            "src_modified": False,
            "git_commit_made": False,
            "api_key_stored": False,
            "api_key_printed": False,
            "signed_manifest": False,
            "release_created": False,
        },
        "config_safe": config,
        "items": [],
        "summary": None,
    }
    manifest_path = run_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    print(f"[pilot] run_id={run_id} out={run_dir}")

    for index, ctx in enumerate(contexts, 1):
        item = _process_item(
            index=index,
            context=ctx,
            run_dir=run_dir,
            run_id=run_id,
            created_at=created_at,
            llm=llm,
            llm_error=llm_error,
            requested_model=requested_model,
            image_format=image_format,
            max_tokens=args.max_tokens,
            api_key_redaction_source=api_key,
        )
        manifest["items"].append(item)
        manifest["summary"] = _aggregate_summary(manifest["items"])
        returned = item.get("returned_model")
        if returned and returned not in manifest["model"]["returned_models_observed"]:
            manifest["model"]["returned_models_observed"].append(returned)
        fp = item.get("provider_system_fingerprint")
        if fp and fp not in manifest["model"]["system_fingerprints_observed"]:
            manifest["model"]["system_fingerprints_observed"].append(fp)
        _write_json(manifest_path, manifest)
        print(
            f"[pilot] item {index}/{len(contexts)} {item['item_id']} -> status={item['status']} "
            f"reason={item['reason']} obs={item.get('adapter_validation', {}).get('observation_count', 0)} "
            f"candidates={item.get('shadow', {}).get('candidate_count', 0)} elapsed_ms={item.get('elapsed_ms')}"
        )
        if index < len(contexts) and args.sleep_between > 0:
            time.sleep(args.sleep_between)

    manifest["finished_at"] = _utc_now()
    manifest["summary"] = _aggregate_summary(manifest["items"])
    if manifest["summary"]["valid_sidecars"] == len(contexts):
        manifest["run_status"] = "completed_all_valid"
    elif manifest["summary"]["valid_sidecars"] > 0:
        manifest["run_status"] = "completed_partial"
    else:
        manifest["run_status"] = "completed_no_valid_sidecar"
    _write_json(manifest_path, manifest)
    summary_path = run_dir / "summary.json"
    _write_json(summary_path, {
        "run_id": run_id,
        "manifest_path": "manifest.json",
        "manifest_sha256": _sha_file(manifest_path),
        "pilot_only": True,
        "provenance_status": manifest["provenance_status"],
        "summary": manifest["summary"],
    })
    summary = manifest["summary"]
    print(
        f"[pilot] done run_status={manifest['run_status']} attempted={summary['attempted_images']} "
        f"valid_sidecars={summary['valid_sidecars']} valid_obs={summary['valid_observations']} "
        f"candidates={summary['shadow_candidates']} rejected={summary['rejected_items']} "
        f"no_observation={summary['no_observation_items']} "
        f"overall_complete_rate={summary['overall']['complete_rate']}"
    )
    print(f"[pilot] manifest={manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

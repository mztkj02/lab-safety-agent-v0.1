"""A1-D shadow prototype: second-opinion crop -> local OCR -> trusted ocr_label rule reentry.

Second opinion (or caller) proposes crop boxes for existing base-facts items; this module
crops the *original* image (bounds checked, never clamped), runs a caller-provided local OCR
reader, converts only readable text with sufficient confidence into append-only `ocr` facts
(source=`ocr_label`), then feeds them through ``second_opinion_facts_bridge.apply_rule_reentry``
with the existing deterministic rule engine.

Safety boundaries:
- shadow_only, default off, never writes pipeline/default policy;
- fail-closed: invalid/out-of-bounds crop, unknown item, OCR error/timeout/low confidence,
  placeholder text -> no facts, base finding copy returned unchanged;
- default allow_rule_upgrade=False -> even a stronger rule candidate is reported but NOT adopted;
- never writes finding fields from OCR; only risk rules can produce a finding;
- never confirms labels by "no OCR text": absence of text is NOT proof of missing label.
"""
from __future__ import annotations

import copy
import hashlib
import math
from collections.abc import Mapping, Sequence
from typing import Any, Callable, Dict, List, Optional, Tuple

from risk_rules import evaluate_risk
from second_opinion_facts_bridge import apply_rule_reentry

MODE = "shadow_only"
PROVIDER = "local_crop_ocr"
OCR_SOURCE = "ocr_label"
DEFAULT_MIN_CONF = 0.7
MAX_CROPS = 4
MAX_TEXT_CHARS = 160
MAX_TEXT_LINES = 8

#: OCR tokens that do not constitute readable label text (placeholders/UI noise).
_PLACEHOLDER_TOKENS = (
    "无法辨认", "看不清", "不清晰", "模糊", "不可读", "无法读取", "unknown", "n/a", "none", "null",
    "无法识别", "不能辨认", "无标签", "空白", "未识别",
)
_PLACEHOLDER_TOKEN_SET = frozenset(token.casefold() for token in _PLACEHOLDER_TOKENS)
_PLACEHOLDER_TRIM = " .,;:!?，。；：！？…—-_()（）[]【】{}<>\"'"


def _load_image(image: Any) -> Tuple[Any, Optional[str]]:
    """Return (PIL RGB image, error). Never mutates caller image."""
    try:
        from PIL import Image
    except Exception as exc:  # noqa: BLE001
        return None, f"pillow_import_error:{type(exc).__name__}"
    try:
        if isinstance(image, (str, bytes)) or hasattr(image, "__fspath__"):
            with Image.open(image) as im:
                return im.convert("RGB"), None
        if hasattr(image, "convert"):
            return image.convert("RGB"), None
        return None, "unsupported_image_type"
    except Exception as exc:  # noqa: BLE001
        return None, f"image_open_error:{type(exc).__name__}"


def _item_ids(base_facts: Mapping[str, Any]) -> Dict[str, Any]:
    items = base_facts.get("items") if isinstance(base_facts.get("items"), list) else []
    out: Dict[str, Any] = {}
    for idx, row in enumerate(items):
        if not isinstance(row, Mapping):
            continue
        item_id = str(row.get("id") or row.get("item_id") or row.get("name") or f"item_{idx}").strip()
        if item_id and item_id not in out:
            out[item_id] = row
    return out


def _as_float(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _normalize_pixel_bbox(req: Mapping[str, Any], width: int, height: int) -> Tuple[Optional[Tuple[float, float, float, float]], str]:
    """Validate crop bbox; fail closed on out-of-bounds / non-finite / degenerate boxes."""
    bbox_xyxy = req.get("bbox_xyxy")
    bbox_legacy = req.get("bbox")
    bbox_norm = req.get("bbox_norm_xyxy")
    requested_space = str(req.get("bbox_space") or "").strip().lower()
    if requested_space == "norm_xyxy" and bbox_norm is not None:
        raw, space = bbox_norm, "norm_xyxy"
    elif bbox_xyxy is not None:
        raw, space = bbox_xyxy, (requested_space or "pixel_xyxy")
    elif bbox_legacy is not None:
        raw, space = bbox_legacy, (requested_space or "pixel_xyxy")
    elif bbox_norm is not None:
        raw, space = bbox_norm, "norm_xyxy"
    else:
        raw, space = None, (requested_space or "pixel_xyxy")
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        return None, "bbox_invalid"
    vals = [_as_float(v) for v in raw]
    if any(v is None for v in vals):
        return None, "bbox_nonfinite"
    x1, y1, x2, y2 = vals  # type: ignore[misc]
    if space not in ("pixel_xyxy", "norm_xyxy"):
        return None, "bbox_space_unknown"
    if space == "norm_xyxy":
        x1, x2 = x1 * width, x2 * width
        y1, y2 = y1 * height, y2 * height
    if not (x2 > x1 and y2 > y1):
        return None, "bbox_empty_or_inverted"
    if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
        return None, "bbox_out_of_bounds"
    # Require at least a small readable crop; no clamping/guessing.
    if (x2 - x1) < 2 or (y2 - y1) < 2:
        return None, "bbox_too_small"
    return (float(x1), float(y1), float(x2), float(y2)), ""


def _normalize_ocr_result(result: Any, min_confidence: float) -> Tuple[List[Dict[str, Any]], Dict[str, int], Optional[str]]:
    """Normalize RapidOCR-like rows into accepted readable lines; fail closed on malformed outputs."""
    raw_rows: Any = result
    if isinstance(result, Mapping):
        if isinstance(result.get("lines"), list):
            raw_rows = result["lines"]
        elif result.get("text") is not None:
            raw_rows = [result]
        elif result.get("error") is not None:
            return [], {}, f"ocr_reader_error:{str(result.get('error'))[:120]}"
        else:
            return [], {}, "ocr_result_unrecognized"
    if raw_rows is None:
        return [], {}, None
    if not isinstance(raw_rows, (list, tuple)):
        return [], {}, "ocr_result_not_list"
    accepted: List[Dict[str, Any]] = []
    rejected = {"placeholder": 0, "low_confidence": 0, "invalid": 0, "too_long": 0}
    for row in raw_rows:
        text: Any = None; conf_raw: Any = None
        if isinstance(row, Mapping):
            text = row.get("text", row.get("label_text", row.get("ocr_text")))
            conf_raw = row.get("confidence", row.get("conf", row.get("score")))
        elif isinstance(row, (list, tuple)):
            if len(row) >= 3 and isinstance(row[1], str):
                text, conf_raw = row[1], row[2]
            elif len(row) == 2:
                text, conf_raw = row[0], row[1]
        if not isinstance(text, str) or not text.strip():
            rejected["invalid"] += 1; continue
        if isinstance(conf_raw, bool) or not isinstance(conf_raw, (int, float)):
            rejected["invalid"] += 1; continue
        conf = _as_float(conf_raw)
        if conf is None or not (0.0 <= conf <= 1.0):
            rejected["invalid"] += 1; continue
        clean = " ".join(text.split()).strip()
        if len(clean) > MAX_TEXT_CHARS:
            rejected["too_long"] += 1; continue
        if clean.casefold().strip(_PLACEHOLDER_TRIM) in _PLACEHOLDER_TOKEN_SET:
            rejected["placeholder"] += 1; continue
        if conf < min_confidence:
            rejected["low_confidence"] += 1; continue
        accepted.append({"text": clean, "confidence": float(conf)})
    if not accepted:
        return [], rejected, None
    return accepted[:MAX_TEXT_LINES], rejected, None


def _fallback(base_finding: Any, reason: str, *, requests: List[Dict[str, Any]], blocked: List[str], extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    out = {"mode": MODE, "provider": PROVIDER, "applied": False, "finding": copy.deepcopy(base_finding),
           "rule_finding": None, "ocr_facts": [], "requests": requests, "blocked_reasons": list(blocked),
           "audit": {"reason": reason, "rule_authoritative": False, "applied": False}}
    if extra:
        out.update(copy.deepcopy(extra))
    return out


def run_crop_ocr_reentry(base_finding: Any, base_facts: Any, crop_requests: Sequence[Mapping[str, Any]], *,
                         image: Any, ocr_reader: Callable[[Any], Any],
                         evaluator: Callable[[Mapping[str, Any]], Any] = evaluate_risk,
                         ocr_interpreter: Optional[Callable[[str], Mapping[str, Any]]] = None,
                         min_confidence: float = DEFAULT_MIN_CONF,
                         allow_rule_upgrade: bool = False,
                         max_crops: int = MAX_CROPS) -> Dict[str, Any]:
    """Run crop->OCR->rule reentry in shadow mode; input objects are never mutated."""
    requests: List[Dict[str, Any]] = []
    if not isinstance(base_facts, Mapping):
        return _fallback(base_finding, "invalid_base_facts", requests=requests, blocked=["invalid_base_facts"])
    if not callable(ocr_reader):
        return _fallback(base_finding, "ocr_reader_not_callable", requests=requests, blocked=["ocr_reader_not_callable"])
    if not callable(evaluator):
        return _fallback(base_finding, "evaluator_not_callable", requests=requests, blocked=["evaluator_not_callable"])
    if isinstance(min_confidence, bool) or not isinstance(min_confidence, (int, float)) or not (0.0 <= float(min_confidence) <= 1.0):
        return _fallback(base_finding, "invalid_min_confidence", requests=requests, blocked=["invalid_min_confidence"])
    min_conf = float(min_confidence)
    if not isinstance(crop_requests, (list, tuple)):
        return _fallback(base_finding, "crop_requests_not_list", requests=requests, blocked=["crop_requests_not_list"])
    img, err = _load_image(image)
    if img is None:
        return _fallback(base_finding, f"image_unavailable:{err}", requests=requests, blocked=["image_unavailable"])
    width, height = img.size
    items = _item_ids(base_facts)
    existing_ocr_ids = {str(r.get("id")) for r in (base_facts.get("ocr") or []) if isinstance(r, Mapping) and r.get("id")} if isinstance(base_facts.get("ocr"), list) else set()
    accepted_rows: List[Dict[str, Any]] = []
    for idx, req in enumerate(crop_requests):
        entry: Dict[str, Any] = {"request_index": idx, "status": "rejected", "reason": "", "item_id": None,
                                 "bbox_pixel_xyxy": None, "ocr_attempted": False, "ocr_lines": [], "rejected_lines": {}}
        if idx >= max(0, int(max_crops)):
            entry["reason"] = "max_crops_exceeded"; requests.append(entry); continue
        if not isinstance(req, Mapping):
            entry["reason"] = "request_not_mapping"; requests.append(entry); continue
        item_id = str(req.get("item_id") or req.get("container_id") or "").strip()
        entry["item_id"] = item_id
        if not item_id or item_id not in items:
            entry["reason"] = "unknown_item_id"; requests.append(entry); continue
        bbox, why = _normalize_pixel_bbox(req, width, height)
        if bbox is None:
            entry["reason"] = why; requests.append(entry); continue
        entry["bbox_pixel_xyxy"] = [round(v, 2) for v in bbox]
        # deterministic row id; avoid collision with existing facts
        digest = hashlib.sha1(f"{item_id}|{entry['bbox_pixel_xyxy']}".encode("utf-8")).hexdigest()[:10]
        row_id = "so2_ocr_" + digest
        if row_id in existing_ocr_ids:
            entry["reason"] = "ocr_id_collision"; requests.append(entry); continue
        try:
            crop = img.crop((int(math.floor(bbox[0])), int(math.floor(bbox[1])), int(math.ceil(bbox[2])), int(math.ceil(bbox[3]))))
            entry["ocr_attempted"] = True
            raw_res = ocr_reader(crop)
        except TimeoutError:
            entry["reason"] = "ocr_timeout"; requests.append(entry); continue
        except Exception as exc:  # noqa: BLE001 - reader failure -> no facts
            entry["reason"] = f"ocr_error:{type(exc).__name__}"; requests.append(entry); continue
        lines, rejected, norm_err = _normalize_ocr_result(raw_res, min_conf)
        entry["rejected_lines"] = rejected
        if norm_err:
            entry["reason"] = norm_err; requests.append(entry); continue
        if not lines:
            # Absence of readable OCR text does NOT prove a missing/illegible label.
            entry["reason"] = "no_readable_ocr_text"; requests.append(entry); continue
        text = " | ".join(line["text"] for line in lines)[:MAX_TEXT_CHARS]
        confidence = round(min(line["confidence"] for line in lines), 3)
        row = {"id": row_id, "item_id": item_id, "label_text": text, "source": OCR_SOURCE,
               "confidence": confidence, "ocr_crop_bbox_xyxy": entry["bbox_pixel_xyxy"],
               "ocr_engine": PROVIDER}
        # Hazard/name interpretation is NOT guessed from OCR text: optional explicit callback
        # must supply a strict whitelisted mapping; default None adds label_text only.
        interpreted: Dict[str, str] = {}
        if callable(ocr_interpreter):
            try:
                raw_interp = ocr_interpreter(text)
                if isinstance(raw_interp, Mapping):
                    for key in ("name", "hazard_class"):
                        val = raw_interp.get(key)
                        if isinstance(val, str) and val.strip():
                            interpreted[key] = val.strip()[:80]
            except Exception:  # noqa: BLE001 - interpreter failure -> only raw OCR text
                interpreted = {}
        if interpreted:
            row.update(interpreted)
            row["ocr_interpreter"] = "caller_supplied"
        accepted_rows.append(row)
        existing_ocr_ids.add(row_id)
        entry.update({"status": "accepted", "reason": "", "ocr_lines": lines,
                      "ocr_text_chars": len(text), "ocr_confidence": confidence, "ocr_fact_id": row_id,
                      "interpreted_fields": sorted(interpreted)})
        requests.append(entry)
    if not accepted_rows:
        return _fallback(base_finding, "no_ocr_facts", requests=requests, blocked=["no_ocr_facts"],
                         extra={"audit": {"reason": "no OCR facts accepted; base finding unchanged", "rule_authoritative": False, "applied": False}})
    patch = {"ocr": copy.deepcopy(accepted_rows)}
    reentry = apply_rule_reentry(base_finding, base_facts, patch, evaluator=evaluator,
                                 allow_rule_upgrade=allow_rule_upgrade)
    return {"mode": MODE, "provider": PROVIDER, "applied": bool(reentry.get("applied")),
            "finding": reentry.get("finding"), "rule_finding": reentry.get("rule_finding"),
            "audit": reentry.get("audit"), "blocked_reasons": list(reentry.get("blocked_reasons") or []),
            "ocr_facts": accepted_rows, "requests": requests, "rule_authoritative": bool((reentry.get("audit") or {}).get("rule_authoritative")),
            "allow_rule_upgrade": bool(allow_rule_upgrade)}


class RapidOCRCropReader:
    """Optional local OCR adapter (RapidOCR on an in-memory PIL crop); lazy-loads engine."""

    def __init__(self) -> None:
        self._engine = None

    def __call__(self, crop: Any) -> Any:
        from rapidocr_onnxruntime import RapidOCR
        import numpy as np
        if self._engine is None:
            self._engine = RapidOCR()
        arr = np.asarray(crop.convert("RGB")) if hasattr(crop, "convert") else crop
        res, _ = self._engine(arr)
        return res or []


__all__ = ["MODE", "PROVIDER", "OCR_SOURCE", "DEFAULT_MIN_CONF", "MAX_CROPS", "MAX_TEXT_CHARS",
           "run_crop_ocr_reentry", "RapidOCRCropReader"]

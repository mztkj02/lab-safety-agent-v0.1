"""Exact-geometry enrichment for findings from existing structured facts.

No guessing: only match an existing instance id to a real numeric bbox already in
``facts.items`` (or, for future producers, ppe_checks/spills/obstructions by id).
Does not infer geometry from free-text location strings or filenames.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any, Dict, Iterable, List, Mapping, Tuple

SOURCE = "evidence_geometry:exact_facts_item"


def _number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def valid_bbox(value: Any) -> bool:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return False
    if not all(_number(v) for v in value):
        return False
    return value[2] > value[0] and value[3] > value[1]


def _first_box(row: Mapping[str, Any]) -> Any:
    box = row.get("bbox_xyxy")
    if valid_bbox(box):
        return list(box)
    box = row.get("bbox")
    if valid_bbox(box):
        return list(box)
    return None


def _row_dict(finding: Any) -> Dict[str, Any]:
    if isinstance(finding, Mapping):
        return deepcopy(dict(finding))
    if hasattr(finding, "to_dict"):
        return deepcopy(finding.to_dict())
    raise TypeError("finding must be a mapping or RiskFinding")


def enrich_findings_from_facts(findings: Iterable[Any], facts: Mapping[str, Any]) -> Dict[str, Any]:
    """Return copies with exact-instance bbox links; never mutate inputs.

    Result: {findings, provenance, enriched_count, unresolved_count, facts_available}
    ``provenance`` entries record source object id/name/box hashless fields.
    """
    facts = facts if isinstance(facts, Mapping) else {}
    items = facts.get("items") if isinstance(facts.get("items"), list) else []
    by_key: Dict[str, Mapping[str, Any]] = {}
    for row in items:
        if not isinstance(row, Mapping):
            continue
        for key in ("instance_id", "id"):
            if row.get(key) not in (None, ""):
                by_key.setdefault(str(row[key]), row)

    out: List[Dict[str, Any]] = []
    provenance: List[Dict[str, Any]] = []
    enriched = unresolved = 0
    for raw in findings:
        f = _row_dict(raw)
        existing = _first_box(f)
        if existing is not None:
            out.append(f)
            continue
        inst = str(f.get("instance_id") or "")
        item = by_key.get(inst) if inst else None
        box = _first_box(item) if isinstance(item, Mapping) else None
        if box is not None:
            f["bbox"] = box
            f.setdefault("bbox_xyxy", list(box))
            f["geometry_source"] = SOURCE
            enriched += 1
            provenance.append({
                "instance_id": inst,
                "risk_type": f.get("risk_type"),
                "rule_id": f.get("rule_id"),
                "bbox": box,
                "source": SOURCE,
                "matched_item": {"id": item.get("id"), "instance_id": item.get("instance_id"), "name": item.get("name")},
            })
        else:
            unresolved += 1
        out.append(f)
    return {
        "findings": out,
        "provenance": provenance,
        "enriched_count": enriched,
        "unresolved_count": unresolved,
        "facts_available": bool(facts),
    }


__all__ = ["SOURCE", "valid_bbox", "enrich_findings_from_facts"]

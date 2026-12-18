"""Shadow-only evaluation of validated structured storage observations."""

import copy
from typing import Any, Dict, List, Mapping, Sequence, Tuple, Union

from storage_sidecar import TRI_STATE_FIELDS, SidecarError, observation_to_fact, sidecar_summary


RULE_ID = "RR-REAGENT-STORAGE-001"
REQUIRED_TRUE = (
    "zone_visibility_sufficient",
    "chemical_reagent_present",
    "co_storage_observed",
    "same_storage_zone",
    "mixed_storage_observed",
)
ACCUMULATION_FIELDS = (
    "disordered_accumulation_observed",
    "bagged_containers_mixed",
)


def _invalid_records(raw: Any, error: str) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    return [
        {
            "observation_id": row.get("observation_id") if isinstance(row, Mapping) else None,
            "status": "invalid",
            "candidate": False,
            "failed_conditions": ["sidecar_validation"],
            "unknown_fields": [],
            "errors": [error],
        }
        for row in raw
    ]


def _candidate(observation: Mapping[str, Any]) -> Dict[str, Any]:
    relation_values = {field: observation[field] for field in TRI_STATE_FIELDS}
    chain = [{
        "fact": "专用 storage 预检结构化关系观察",
        "source": "storage_precheck",
        "value": {
            "observation_id": observation["observation_id"],
            "source_image": observation["source_image"],
            "frame_id": observation.get("frame_id"),
            "zone": copy.deepcopy(observation["zone"]),
            "subject_instance_ids": list(observation.get("subject_instance_ids", [])),
            "check_type": "storage",
            "relations": relation_values,
            "confidence": observation["confidence"],
            "evidence": observation.get("evidence", ""),
            "uncertainty": observation.get("uncertainty", ""),
        },
    }]
    return {
        "risk_type": "reagent_management",
        "rule_id": RULE_ID,
        "matched_rule_ids": [RULE_ID],
        "rule_ids": [RULE_ID],
        "status": "confirmed",
        "severity": "medium",
        "confidence": observation["confidence"],
        "evidence": "结构化预检确认可见未分类混放/存放不当（shadow-only）。",
        "evidence_chain": chain,
        "location": observation["zone"]["location"],
        "uncertainty": "",
        "recommendation": "复核该区域并按化学品分类分区要求整理。",
        "needs_human_review": False,
        "source_image": observation["source_image"],
        "instance_id": "",
        "track_id": "",
        "bbox_xyxy": copy.deepcopy(observation["zone"]["bbox_xyxy"]),
        "observation_id": observation["observation_id"],
        "shadow_only": True,
        "claim_scope": "visible_mixed_storage_only",
    }


def _evaluate_valid(observation: Mapping[str, Any]) -> Tuple[Dict[str, Any], Union[Dict[str, Any], None]]:
    conditions = {
        "trusted_storage_precheck": observation.get("source") == "storage_precheck",
        "storage_check_type": observation.get("check_type") == "storage",
        **{field: observation.get(field) is True for field in REQUIRED_TRUE},
        "segregation_visible_false": observation.get("segregation_visible") is False,
        "accumulation_or_bagged": any(observation.get(field) is True for field in ACCUMULATION_FIELDS),
    }
    unknown_fields = [field for field in REQUIRED_TRUE if observation.get(field) == "unknown"]
    if observation.get("segregation_visible") == "unknown":
        unknown_fields.append("segregation_visible")
    if not conditions["accumulation_or_bagged"]:
        unknown_fields.extend(
            field for field in ACCUMULATION_FIELDS if observation.get(field) == "unknown"
        )
    failed = [name for name, passed in conditions.items() if not passed]
    confirmed = not failed
    record = {
        "observation_id": observation["observation_id"],
        "source_image": observation["source_image"],
        "zone": copy.deepcopy(observation["zone"]),
        "status": "confirmed" if confirmed else "not_confirmed",
        "candidate": confirmed,
        "failed_conditions": failed,
        "unknown_fields": unknown_fields,
        "errors": [],
    }
    return record, _candidate(observation) if confirmed else None


def evaluate_storage_shadow(
    facts: Mapping[str, Any],
    *,
    image_sha256: str,
    source_image: str,
    image_size: Sequence[Any],
) -> Dict[str, Any]:
    """Return would-be findings and audit records without changing pipeline output.

    Every observation is re-admitted through ``observation_to_fact`` with the
    current image context. Any invalid record or duplicate ID rejects the batch.
    """
    present = isinstance(facts, Mapping) and "storage_observations" in facts
    result: Dict[str, Any] = {
        "mode": "shadow_only",
        "rule_id": RULE_ID,
        "sidecar_present": present,
        "sidecar_valid": None,
        "confidence_calibration": "pending_dev_no_threshold_applied",
        "observations": [],
        "candidates": [],
        "errors": [],
        "field_completeness": sidecar_summary([]),
    }
    if not present:
        return result

    raw = facts["storage_observations"]
    try:
        base_facts = dict(facts)
        base_facts.pop("storage_observations")
        validated = observation_to_fact(
            base_facts,
            raw,
            image_sha256=image_sha256,
            source_image=source_image,
            image_size=image_size,
        )["storage_observations"]
    except SidecarError as exc:
        error = str(exc)
        result.update({
            "sidecar_valid": False,
            "observations": _invalid_records(raw, error),
            "errors": [error],
        })
        return result

    result["sidecar_valid"] = True
    result["field_completeness"] = sidecar_summary(validated)
    for observation in validated:
        record, candidate = _evaluate_valid(observation)
        result["observations"].append(record)
        if candidate is not None:
            result["candidates"].append(candidate)
    return result

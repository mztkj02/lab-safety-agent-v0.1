"""Risk coverage policy r778: coverage-gap types must abstain / route to human review.

Pure functions; no mutation of inputs; used by server post-processing after PPE exemption.
- covered/covered_weak: auto_positive_allowed True, coverage_status recorded.
- ppe_missing: policy_waived (already gated by r773 high-risk toggle); auto allowed when present.
- food_or_drink / container_bulging: coverage_gap -> auto_decision_allowed False,
  needs_human_review True, coverage_gap True.
- registered sensor-fusion risk types: known but outside visual coverage policy;
  status "sensor_fusion", auto_positive_allowed False, not coverage_gap/unmapped.
- unmapped/unknown risk_type: auto_decision_allowed False, needs_human_review True.
"""
from __future__ import annotations
import copy
import json
from pathlib import Path
from typing import Any, Mapping

from risk_registry import SENSOR_FUSION_RISK_TYPES

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "risk_coverage_policy_r778.json"
POLICY_TAG = "risk_coverage_policy_r778"
_SENSOR_FUSION_COVERAGE = {
    "status": "sensor_fusion",
    "auto_positive_allowed": False,
    "action": "use_sensor_fusion_gate",
}


def load_policy(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else DEFAULT_CONFIG
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = str(p)
    return d


def coverage_for(risk_type: Any, policy: Mapping[str, Any] | None = None) -> dict[str, Any]:
    pol = dict(policy) if policy is not None else load_policy()
    types = pol.get("types", {})
    if isinstance(risk_type, str) and risk_type in types:
        c = dict(types[risk_type]); c["risk_type"] = risk_type; c["known_type"] = True
        return c
    if isinstance(risk_type, str) and risk_type in SENSOR_FUSION_RISK_TYPES:
        c = dict(_SENSOR_FUSION_COVERAGE)
        c["risk_type"] = risk_type
        c["known_type"] = True
        return c
    u = dict(pol.get("unknown_type_behavior", {})); u["risk_type"] = risk_type; u["known_type"] = False
    return u


def apply_coverage_to_findings(findings: Any, policy: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Annotate findings with coverage metadata; gap/unmapped findings forced to human review.

    Returns copies; never mutates inputs. Does not remove findings.
    """
    if not isinstance(findings, (list, tuple)):
        raise TypeError("findings must be list/tuple")
    pol = dict(policy) if policy is not None else load_policy()
    out: list[dict[str, Any]] = []; gap: list[dict[str, Any]] = []; counts: dict[str, int] = {}
    for item in findings:
        if not isinstance(item, Mapping):
            out.append(item); continue
        f = copy.deepcopy(dict(item))
        rt = f.get("risk_type")
        cov = coverage_for(rt, pol)
        status = cov.get("status", "unmapped")
        allowed = bool(cov.get("auto_positive_allowed", False))
        is_gap = status == "coverage_gap"
        is_unmapped = status == "unmapped"
        f["coverage_status"] = status
        f["auto_decision_allowed"] = allowed
        f["coverage_gap"] = bool(is_gap or is_unmapped)
        if is_gap:
            f["coverage_action"] = "human_review_abstain"
            f["needs_human_review"] = True
            f["abstain_reason"] = "coverage_gap_insufficient_real_labeled_evidence"
            gap.append({"risk_type": rt, "sample_id": f.get("sample_id"), "status": status})
        elif is_unmapped:
            f["coverage_action"] = "human_review"
            f["needs_human_review"] = True
            gap.append({"risk_type": rt, "sample_id": f.get("sample_id"), "status": status})
        elif status == "sensor_fusion":
            f["coverage_action"] = "use_sensor_fusion_gate"
        elif allowed:
            f["coverage_action"] = "auto_allowed"
        counts[status] = counts.get(status, 0) + 1
        out.append(f)
    return {
        "policy": POLICY_TAG,
        "findings": out,
        "coverage_gap_findings": gap,
        "coverage_gap_count": len(gap),
        "auto_decision_allowed_count": sum(1 for f in out if isinstance(f, Mapping) and f.get("auto_decision_allowed") is True),
        "counts_by_status": counts,
        "gap_types": [t for t, c in (pol.get("types") or {}).items() if c.get("status") == "coverage_gap"],
        "synthetic_allowed_as_real_gold": bool((pol.get("synthetic") or {}).get("allowed_as_real_gold", False)),
    }

"""PPE exemption policy r773 (user decision: PPE missing waived unless user marks high-risk experiment).

Pure, deterministic, no auto-confirm, no mutation of inputs.
- `experiment_risk_level` is USER-ENTERED; image/AI may never set it to high.
- high -> ppe_missing kept (existing status/risk_types unchanged).
- low/medium/unknown/missing/invalid -> ppe_missing waived (removed from risk_types); if no
  remaining core7 risk types, visual_status becomes "no".
"""
from __future__ import annotations
import copy
import json
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = ROOT / "config" / "ppe_exemption_policy_r773.json"
POLICY_TAG = "ppe_exemption_policy_r773"
VALID_LEVELS = ("unknown", "low", "medium", "high")


def load_policy(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else DEFAULT_CONFIG_PATH
    data = json.loads(p.read_text(encoding="utf-8"))
    data["_path"] = str(p)
    return data


def normalize_experiment_risk(value: Any) -> str:
    """Normalize user-entered experiment risk level. Unknown/invalid -> 'unknown' (waived)."""
    if value is None:
        return "unknown"
    s = str(value).strip().lower()
    if s in VALID_LEVELS:
        return s
    return "unknown"


def apply_ppe_exemption(visual_status: str, risk_types: list[str] | tuple[str, ...], experiment_risk_level: Any = None, *, policy: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return a new decision dict; never mutates inputs.

    visual_status: yes/partial/no. risk_types: core7 list. experiment_risk_level: user-entered.
    """
    if visual_status not in ("yes", "partial", "no"):
        raise ValueError(f"invalid visual_status: {visual_status!r}")
    if not isinstance(risk_types, (list, tuple)):
        raise TypeError("risk_types must be list/tuple")
    cleaned = []
    for t in risk_types:
        if not isinstance(t, str):
            raise TypeError("risk_types entries must be strings")
        if t not in cleaned:
            cleaned.append(t)
    level = normalize_experiment_risk(experiment_risk_level)
    out = copy.deepcopy({"visual_status": visual_status, "risk_types": cleaned})
    has_ppe = "ppe_missing" in cleaned
    if not has_ppe:
        out.update({"experiment_risk_level": level, "ppe_waived": False, "ppe_counted": False, "policy": POLICY_TAG, "reason": "no_ppe_claim", "user_input_required": False, "authoritative_level": "not_applicable"})
        return out
    if level == "high":
        # user marked high-risk -> PPE missing counts; keep status/types
        out.update({"experiment_risk_level": level, "ppe_waived": False, "ppe_counted": True, "policy": POLICY_TAG, "reason": "ppe_missing_counts_high_risk_user_marked", "user_input_required": False, "authoritative_level": "high_user_entered"})
        return out
    remaining = [t for t in cleaned if t != "ppe_missing"]
    new_status = visual_status
    if not remaining:
        new_status = "no"
    out.update({"visual_status": new_status, "risk_types": remaining, "experiment_risk_level": level, "ppe_waived": True, "ppe_counted": False, "policy": POLICY_TAG, "reason": "ppe_exempt_unless_user_marks_high_risk", "user_input_required": True, "authoritative_level": level})
    return out


def is_high_risk_user_marked(experiment_risk_level: Any) -> bool:
    return normalize_experiment_risk(experiment_risk_level) == "high"


def apply_ppe_exemption_to_findings(findings: Any, experiment_risk_level: Any = None, *, policy: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Apply the r773 PPE exemption to a list of finding dicts (e.g. pipeline report findings).

    - Only findings with risk_type == 'ppe_missing' are affected.
    - high (user-marked) -> all findings kept unchanged.
    - otherwise -> ppe_missing findings are moved to exempted_findings and removed from findings.
    - Never mutates input findings; returns copies.
    - `experiment_risk_level` is user-entered (high/low/medium/unknown); never inferred from image.
    """
    if not isinstance(findings, (list, tuple)):
        raise TypeError("findings must be list/tuple")
    level = normalize_experiment_risk(experiment_risk_level)
    kept: list[dict[str, Any]] = []
    exempted: list[dict[str, Any]] = []
    for item in findings:
        if not isinstance(item, Mapping):
            kept.append(item)
            continue
        f = copy.deepcopy(dict(item))
        if f.get("risk_type") == "ppe_missing":
            res = apply_ppe_exemption("yes", ["ppe_missing"], "high" if is_high_risk_user_marked(level) else "unknown", policy=policy)
            if res["ppe_waived"]:
                f["ppe_exempted"] = True
                f["ppe_exemption_policy"] = POLICY_TAG
                f["ppe_exemption_reason"] = "ppe_exempt_unless_user_marks_high_risk"
                f["experiment_risk_level"] = level
                exempted.append(f)
                continue
        kept.append(f)
    return {
        "findings": kept,
        "exempted_findings": exempted,
        "high_risk_experiment": is_high_risk_user_marked(level),
        "experiment_risk_level": level,
        "policy": POLICY_TAG,
        "original_findings_count": len(findings),
        "returned_findings_count": len(kept),
        "exempted_count": len(exempted),
        "user_input_required": any(isinstance(x, Mapping) and x.get("risk_type") == "ppe_missing" for x in findings) and not is_high_risk_user_marked(level),
    }

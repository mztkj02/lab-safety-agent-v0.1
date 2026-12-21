"""Labware label exemption policy r781 (user: unlabeled in-experiment glassware is normal).

- In-experiment glassware (Erlenmeyer flask, beaker, test tube, vial, round-bottom flask,
  graduated cylinder, etc.) without labels -> exempt only when in_experiment is True
  (NOT reagent_management risk); False/None/other -> human review, never exempt.
- Reagent storage containers/bottles/cabinet stock: missing/illegible label + clearly visible
  -> reagent label risk; readable -> no label issue; otherwise human review.
- Ambiguous vessels (wash bottle, reagent reservoir, instrument bottle, stoppered bottle,
  waste bottle, unknown) -> human review (humanistic default: do not auto-flag).
Pure; no mutation; no auto-confirmation.
"""
from __future__ import annotations
import copy, json
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "labware_label_policy_r781.json"
POLICY_TAG = "labware_label_policy_r781"


def load_policy(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else DEFAULT_CONFIG
    d = json.loads(p.read_text(encoding="utf-8")); d["_path"] = str(p); return d


def classify_labware(vessel_type: Any = None, *, in_experiment: Any = None, label_state: Any = None, label_visibility: Any = None, policy: Mapping[str, Any] | None = None) -> dict[str, Any]:
    pol = dict(policy) if policy is not None else load_policy()
    vt = str(vessel_type or "unknown").strip().lower()
    exp = {str(x).lower() for x in pol.get("in_experiment_glassware", [])}
    sto = {str(x).lower() for x in pol.get("storage_reagent_containers", [])}
    ls = None if label_state is None else str(label_state).strip().lower()
    lv = None if label_visibility is None else str(label_visibility).strip().lower()
    out = {"vessel_type": vt, "in_experiment": in_experiment, "label_state": ls, "label_visibility": lv, "policy": POLICY_TAG}
    if vt in exp:
        if in_experiment is True:
            out.update({"decision": "exempt_no_risk", "risk_type": None, "reason": "unlabeled_in_experiment_glassware_is_normal", "auto_positive_allowed": False})
            return out
        out.update({"decision": "human_review", "risk_type": None, "reason": "in_experiment_flag_missing_or_false_not_exempt"})
        return out
    if vt in sto:
        if ls in ("missing", "illegible") and lv == "clearly_visible":
            out.update({"decision": "reagent_label_risk", "risk_type": "reagent_management", "reason": "storage_reagent_container_label_missing_or_illegible_clearly_visible"})
            return out
        if ls == "readable":
            out.update({"decision": "no_label_issue", "risk_type": None, "reason": "storage_label_readable"})
            return out
        out.update({"decision": "human_review", "risk_type": None, "reason": "storage_label_uncertain"})
        return out
    out.update({"decision": "human_review", "risk_type": None, "reason": "ambiguous_vessel_or_in_use_reservoir_humanistic_default"})
    return out


def apply_labware_policy_to_claim(sample_id: str, risk_types: list[str] | tuple[str, ...], vessel_type: Any, *, in_experiment: Any = None, label_state: Any = None, label_visibility: Any = None, gold_status: str | None = None, policy: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return a review record for a reagent_management claim under r781; never mutates inputs."""
    if not isinstance(risk_types, (list, tuple)):
        raise TypeError("risk_types must be list/tuple")
    types = list(risk_types); res = classify_labware(vessel_type, in_experiment=in_experiment, label_state=label_state, label_visibility=label_visibility, policy=policy)
    rec = {"sample_id": sample_id, "risk_types": types, "gold_status": gold_status, "classification": res}
    if "reagent_management" not in types:
        rec.update({"action": "not_reagent", "new_risk_types": types, "new_status": gold_status}); return rec
    if res["decision"] == "exempt_no_risk":
        new_types = [t for t in types if t != "reagent_management"]
        rec.update({"action": "exempt_reagent_to_no" if not new_types else "strip_reagent_only", "new_risk_types": new_types, "new_status": "no" if not new_types else gold_status})
    elif res["decision"] == "reagent_label_risk":
        rec.update({"action": "keep_reagent_risk_under_storage_label_rule", "new_risk_types": types, "new_status": gold_status})
    elif res["decision"] == "no_label_issue":
        new_types = [t for t in types if t != "reagent_management"]
        rec.update({"action": "no_label_issue", "new_risk_types": new_types, "new_status": "no" if not new_types else gold_status})
    else:
        rec.update({"action": "human_review", "new_risk_types": types, "new_status": gold_status})
    return rec

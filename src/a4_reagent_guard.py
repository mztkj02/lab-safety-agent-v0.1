"""A4 reagent-management candidate guard prototype (r778).

NOT wired into production. Pure, deterministic decision function built from
Kimi r751 structured fields observed on normal30 dev:
  - ordinary_glassware is True -> drop (no reagent risk)
  - ordinary_glassware is False and label_state in {missing, illegible}
    and label_visibility == clearly_visible -> risk (reagent_management)
  - otherwise -> human_review (insufficient structured evidence)

normal30 post-hoc replay (dev only, NOT independent validation): TP3 / FP0 / human7 / TN18.
Must be validated on an untouched independent set before any production use.
"""
from __future__ import annotations
from typing import Any, Mapping

GUARD_NAME = "a4_reagent_slot_guard_v0"
ORDINARY_TRUE_TOKENS = (True, "true", "True", "1", "yes")
ORDINARY_FALSE_TOKENS = (False, "false", "False", "0", "no")


def _norm_bool(v: Any):
    if v in ORDINARY_TRUE_TOKENS:
        return True
    if v in ORDINARY_FALSE_TOKENS:
        return False
    return None


def guard_reagent_slot(slot: Mapping[str, Any] | None = None, *, ordinary_glassware: Any = None, label_state: Any = None, label_visibility: Any = None) -> dict[str, Any]:
    """Decide a reagent_management candidate slot from structured fields.

    Accepts either a slot mapping or explicit keyword fields. Returns:
      {"decision": "drop"|"risk"|"human_review", "risk_type": "reagent_management"|None,
       "reason": str, "guard": GUARD_NAME}
    """
    if slot is not None:
        if not isinstance(slot, Mapping):
            raise TypeError("slot must be a mapping or None")
        ordinary_glassware = slot.get("ordinary_glassware") if ordinary_glassware is None else ordinary_glassware
        label_state = slot.get("label_state") if label_state is None else label_state
        label_visibility = slot.get("label_visibility") if label_visibility is None else label_visibility
    ordinary = _norm_bool(ordinary_glassware)
    ls = None if label_state is None else str(label_state).strip().lower()
    lv = None if label_visibility is None else str(label_visibility).strip().lower()
    if ordinary is True:
        return {"decision": "drop", "risk_type": None, "reason": "ordinary_glassware_true", "guard": GUARD_NAME}
    if ordinary is False and ls in ("missing", "illegible") and lv == "clearly_visible":
        return {"decision": "risk", "risk_type": "reagent_management", "reason": "label_missing_or_illegible_clearly_visible", "guard": GUARD_NAME}
    return {"decision": "human_review", "risk_type": None, "reason": "insufficient_structured_fields", "guard": GUARD_NAME}


def apply_guard_to_candidates(candidates: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Apply guard to a list of candidate dicts.

    Each candidate should contain `reagent_slot` (mapping) OR flat fields
    ordinary_glassware/label_state/label_visibility. Returns copies with `guard` appended.
    """
    if not isinstance(candidates, list):
        raise TypeError("candidates must be a list")
    out = []; counts = {"drop": 0, "risk": 0, "human_review": 0}
    for c in candidates:
        if not isinstance(c, Mapping):
            raise TypeError("candidate must be mapping")
        slot = c.get("reagent_slot") if isinstance(c.get("reagent_slot"), Mapping) else c
        r = guard_reagent_slot(slot)
        item = dict(c); item["guard"] = r; out.append(item); counts[r["decision"]] += 1
    return {"guard": GUARD_NAME, "counts": counts, "candidates": out, "production_wired": False}

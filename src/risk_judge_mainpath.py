"""Pure VLM-mainpath risk judge (r746/r773/r778/r781/r783).

The primary input is one VLM-v2 item (``predicted_risk_types``,
``prediction_status``, ``auto_decision_allowed``, ``evidence`` and optional
``per_type_checks``).  A single ``risk_type`` claim or a ``predictions`` list is
also accepted.  ``auto_candidate`` is only a routing label, never a confirmed
finding.  No model calls, I/O, thresholds or input mutation are performed here.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

CORE7 = (
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
)
GAP_TYPES = frozenset({"food_or_drink", "container_bulging"})
LABWARE = frozenset({
    "erlenmeyer_flask", "beaker", "test_tube", "vial", "round_bottom_flask",
    "graduated_cylinder", "watch_glass", "condenser", "reaction_flask",
    "centrifuge_tube",
})
STORAGE = frozenset({
    "reagent_bottle", "amber_reagent_bottle", "stock_bottle", "storage_bottle",
    "reagent_cabinet_stock", "shelf_bottle",
})
AMBIGUOUS_VESSELS = frozenset({
    "wash_bottle", "reagent_reservoir", "instrument_bottle", "fplc_bottle",
    "hplc_bottle", "stoppered_bottle", "waste_bottle", "unknown",
})
_VISIBLE_SPILL = (
    "visible_liquid_or_leak", "visible_liquid", "visible_spill", "liquid_visible",
    "mercury_beads", "visible_mercury_beads", "leaking",
)
_DAMAGE = (
    "broken", "chipped", "cracked", "shattered", "glassware_broken",
    "broken_glassware", "broken_thermometer", "thermometer_broken",
    "container_broken", "damaged_container",
)


def _text(value: Any) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def _auto_allowed(row: Mapping[str, Any]) -> bool:
    """auto_decision_allowed 必须显式是布尔 True 才放行（缺省沿用旧默认允许）。

    r896 PIPE-06：原来的 ``x is not False`` 会把 0 / None / "" / "false" 都当允许；
    下游 wiring 还有一道严格 bool 门，但直接调 judge_risks 的调用方会 fail-open。
    """
    if "auto_decision_allowed" not in row:
        return True
    return row.get("auto_decision_allowed") is True


def _true(facts: Mapping[str, Any], names: Sequence[str]) -> bool:
    return any(facts.get(name) is True for name in names)


def _evidence(claim: Mapping[str, Any], risk_type: str) -> str:
    checks = claim.get("per_type_checks")
    check = checks.get(risk_type, "") if isinstance(checks, Mapping) else ""
    return " ".join(str(claim.get(k, "")) for k in ("evidence", "observation", "description")) + " " + str(check)


def _claims(vlm: Any) -> tuple[list[dict[str, Any]], bool, bool]:
    """Return (claims, valid_input, forced_abstain_for_candidate_free_input)."""
    if isinstance(vlm, Mapping) and isinstance(vlm.get("predictions"), (list, tuple)):
        base = dict(vlm)
        rows = base.pop("predictions")
    elif isinstance(vlm, Mapping):
        base = {}
        rows = [vlm]
    elif isinstance(vlm, (list, tuple)):
        base = {}
        rows = vlm
    else:
        return [], False, True

    claims: list[dict[str, Any]] = []
    valid = True
    forced_abstain = False
    for raw in rows:
        if not isinstance(raw, Mapping):
            valid = False
            continue
        row = dict(base)
        row.update(raw)
        types = row.get("predicted_risk_types", row.get("risk_types"))
        if types is None and row.get("risk_type") is not None:
            types = [row.get("risk_type")]
        if types is None:
            types = []
        if not isinstance(types, (list, tuple)):
            valid = False
            continue
        status = str(row.get("prediction_status", row.get("visual_status", row.get("status", ""))) or "").lower()
        auto = _auto_allowed(row)
        if not types:
            if not auto or status == "abstain":
                forced_abstain = True
            continue
        if status == "no":
            valid = False
            continue
        for risk_type in types:
            claim = dict(row)
            claim["risk_type"] = risk_type
            claims.append(claim)
    return claims, valid, forced_abstain


def _facts(claim: Mapping[str, Any], extra: Mapping[str, Any] | None, risk_type: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(extra, Mapping):
        out.update({k: v for k, v in extra.items() if not isinstance(v, Mapping) or k not in CORE7})
        typed = extra.get(risk_type)
        if isinstance(typed, Mapping):
            out.update(typed)
    for key in ("detections", "facts"):
        value = claim.get(key)
        if isinstance(value, Mapping):
            out.update(value)
    out.update(claim)
    return out


def _status(claim: Mapping[str, Any], risk_type: str) -> str:
    per_type = claim.get("per_type_status", claim.get("per_type"))
    value: Any = None
    if isinstance(per_type, Mapping):
        value = per_type.get(risk_type)
        if isinstance(value, Mapping):
            value = value.get("status")
    value = value or claim.get("prediction_status", claim.get("visual_status", claim.get("status")))
    status = str(value or "yes").lower()
    # R2-MP-04：per_type_status[rt]="abstain" 必须保持 abstain（顶层 yes 也不能当 partial 自动放行）。
    return status


def _reagent_decision(facts: Mapping[str, Any], evidence: str, requested_auto: bool) -> tuple[str, str]:
    vessel = _text(facts.get("vessel_type", facts.get("object_type")))
    label = _text(facts.get("label_state", facts.get("label_status")))
    visibility = _text(facts.get("label_visibility"))
    low = evidence.lower()
    if vessel in LABWARE or facts.get("ordinary_glassware") is True or (
        any(x in low for x in ("在用器皿", "实验进行中", "in-experiment glassware", "in experiment glassware"))
        and any(x in low for x in ("无标", "未贴标", "unlabeled", "without label"))
    ):
        return "suppressed", "r781_in_experiment_labware_unlabeled_is_normal"
    if vessel in AMBIGUOUS_VESSELS:
        return "human_review", "r781_ambiguous_or_in_use_vessel_requires_review"
    if label in {"readable", "intact", "valid", "present", "clear", "labeled", "normal"}:
        return "suppressed", "r746_reagent_label_readable"
    if vessel in STORAGE or facts.get("storage_context") is True or facts.get("in_cabinet") is True:
        if visibility in {"distant", "far", "cabinet_unclear", "inside_cabinet_unclear", "unclear", "unknown"}:
            return "human_review", "r746_r781_storage_label_not_clearly_visible"
        if label in {"missing", "absent", "illegible", "damaged", "detached", "unreadable"}:
            return "auto_candidate", "r781_storage_label_missing_damaged_or_illegible"
        if label in {"readable", "intact", "valid", "present", "clear", "labeled", "normal"}:
            return "suppressed", "r746_reagent_label_not_defective"
        if label:
            # R2-MP-03：detached/back_facing/unknown/unclear 等不是“标签没问题”。
            return "human_review", "r746_reagent_label_state_unclear_requires_review"
        return ("auto_candidate" if requested_auto else "human_review"), "r781_vlm_storage_claim_without_structured_label_facts"
    return ("auto_candidate" if requested_auto else "human_review"), "r781_vlm_reagent_claim_context_not_rewritten"


def judge_risks(vlm: Any, *, facts: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Judge one VLM item without side effects.

    Returns exactly the mainpath routing contract: ``decision``, ``risk_types``,
    ``per_type`` (``status``/``decision``/``reasons``), top-level ``reasons`` and
    ``requires_human``.  A clean negative (including an only-waived PPE claim) is
    ``auto_candidate`` with an empty ``risk_types`` list.  Gap-only or unreadable
    input abstains; mixed automatic and non-automatic labels require human review.
    """
    claims, valid, forced_abstain = _claims(vlm)
    entries: dict[str, dict[str, Any]] = {}
    reasons: list[str] = []
    # R2-MP-01：按 claim 记录逐条判定。per_type 是按 risk_type 聚合的（一个 suppressed +
    # 一个 auto 会合并成 human_review/auto），wiring 不能拿聚合结果回填每一条 finding。
    claim_outcomes: list[dict[str, Any]] = []

    def reason(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    requested_auto = True  # 每个 claim 在循环里重设；add() 用它兜底所有 auto 分支

    def add(risk_type: str, status: str, decision: str, code: str) -> str:
        if status not in {"yes", "partial"}:
            status = "partial"
        # r896 PIPE-06：无论上游（spill / packaging_damage / reagent storage 缺失）哪个
        # 分支产出了 auto_candidate，只要调用方没显式允许 auto，就一律降为人审。
        if decision == "auto_candidate" and not requested_auto:
            decision = "human_review"
            reason("auto_decision_not_allowed")
        reason(code)
        if risk_type not in entries:
            entries[risk_type] = {"status": status, "decision": decision, "reasons": [code]}
        else:
            entry = entries[risk_type]
            if risk_type != "spill_or_obstruction" and status == "yes":
                entry["status"] = "yes"
            decisions = {entry["decision"], decision}
            entry["decision"] = decisions.pop() if len(decisions) == 1 else "human_review"
            if code not in entry["reasons"]:
                entry["reasons"].append(code)
        return decision

    for claim in claims:
        raw_type = claim.get("risk_type")
        risk_type = _text(raw_type)
        status = _status(claim, risk_type)
        original_status = str(claim.get("prediction_status", claim.get("status", "")) or "").lower()
        requested_auto = _auto_allowed(claim)
        if status == "abstain":
            d = add(risk_type, "partial", "abstain", "vlm_per_type_abstain")
            claim_outcomes.append({"risk_type": risk_type, "decision": d,
                                   "reasons": ["vlm_per_type_abstain"]})
            continue
        if risk_type not in CORE7 or status not in {"yes", "partial"}:
            valid = False
            reason("abstain_unknown_risk_type_or_status")
            claim_outcomes.append({"risk_type": risk_type, "decision": "suppressed",
                                   "reasons": ["abstain_unknown_risk_type_or_status"]})
            continue
        f = _facts(claim, facts, risk_type)
        evidence = _evidence(claim, risk_type)

        # r773: this VLM mainpath never emits PPE; the separate GUI high-risk
        # toggle remains outside this pure v2 rubric.
        if risk_type == "ppe_missing":
            reason("r773_ppe_missing_waived")
            claim_outcomes.append({"risk_type": risk_type, "decision": "waived",
                                   "reasons": ["r773_ppe_missing_waived"]})
            continue
        if risk_type == "food_or_drink" and (
            f.get("utensils_only") is True or f.get("food_or_drink_present") is False
        ):
            reason("r783_utensils_without_food_or_drink_not_risk")
            claim_outcomes.append({"risk_type": risk_type, "decision": "suppressed",
                                   "reasons": ["r783_utensils_without_food_or_drink_not_risk"]})
            continue
        if risk_type == "food_or_drink" and f.get("in_reagent_cabinet") is True:
            risk_type = "reagent_management"
            reason("r746_food_in_reagent_cabinet_routed_to_reagent")
        if risk_type == "packaging_damage" and (
            _true(f, ("puffy_bag", "obvious_bulge", "severe_deformation"))
        ):
            risk_type = "container_bulging"
            reason("r746_bulging_routed_out_of_packaging")

        if risk_type in GAP_TYPES:
            if risk_type == "container_bulging" and _true(f, ("slight_dent", "natural_wrinkle")):
                reason("r746_slight_dent_or_natural_wrinkle_excluded")
                claim_outcomes.append({"risk_type": risk_type, "decision": "suppressed",
                                       "reasons": ["r746_slight_dent_or_natural_wrinkle_excluded"]})
            else:
                d = add(risk_type, status, "abstain", "r778_coverage_gap_" + risk_type)
                claim_outcomes.append({"risk_type": risk_type, "decision": d,
                                       "reasons": ["r778_coverage_gap_" + risk_type]})
            continue
        if original_status == "abstain":
            d = add(risk_type, status, "abstain", "vlm_unjudgeable_abstain")
            claim_outcomes.append({"risk_type": risk_type, "decision": d,
                                   "reasons": ["vlm_unjudgeable_abstain"]})
            continue
        if risk_type == "reagent_management":
            decision, code = _reagent_decision(f, evidence, requested_auto)
            if decision == "suppressed":
                reason(code)
                claim_outcomes.append({"risk_type": risk_type, "decision": "suppressed",
                                       "reasons": [code]})
            else:
                d = add(risk_type, status, decision, code)
                claim_outcomes.append({"risk_type": risk_type, "decision": d, "reasons": [code]})
            continue
        if risk_type == "spill_or_obstruction":
            if _true(f, ("old_stain", "bio_cabinet_brown_residue")):
                d = add(risk_type, "partial", "human_review", "r746_old_stain_or_residue_requires_review")
                claim_outcomes.append({"risk_type": risk_type, "decision": d,
                                       "reasons": ["r746_old_stain_or_residue_requires_review"]})
            elif any(name in f for name in _VISIBLE_SPILL) and not _true(f, _VISIBLE_SPILL):
                d = add(risk_type, "partial", "human_review", "spill_not_visible_requires_review")
                claim_outcomes.append({"risk_type": risk_type, "decision": d,
                                       "reasons": ["spill_not_visible_requires_review"]})
            else:
                # r783: visible liquid/mercury is sufficient; aisle blockage is not required.
                _code = "r783_visible_spill_or_mercury_partial_without_blockage_requirement"
                d = add(risk_type, "partial", "auto_candidate", _code)
                claim_outcomes.append({"risk_type": risk_type, "decision": d, "reasons": [_code]})
            continue
        if risk_type == "packaging_damage":
            if _true(f, ("crease", "label_damage_only")) and not _true(f, _DAMAGE):
                reason("r746_crease_or_label_damage_only_excluded")
                claim_outcomes.append({"risk_type": risk_type, "decision": "suppressed",
                                       "reasons": ["r746_crease_or_label_damage_only_excluded"]})
                continue
            low = evidence.lower()
            specific_text = any(x in low for x in ("chipped", "broken", "cracked", "shattered", "缺口", "碎裂", "破裂", "裂纹", "破碎")) and any(
                x in low for x in ("beaker", "glass", "thermometer", "container", "烧杯", "玻璃", "温度计", "容器", "瓶")
            )
            if _true(f, _DAMAGE) or f.get("empty") is True or specific_text:
                _code = "r783_broken_chipped_glassware_thermometer_container_partial_even_empty"
                d = add(risk_type, "partial", "auto_candidate", _code)
                claim_outcomes.append({"risk_type": risk_type, "decision": d, "reasons": [_code]})
            else:
                d = add(risk_type, status, "auto_candidate" if requested_auto else "human_review",
                        "r746_packaging_vlm_candidate")
                claim_outcomes.append({"risk_type": risk_type, "decision": d,
                                       "reasons": ["r746_packaging_vlm_candidate"]})
            continue
        d = add(risk_type, status, "auto_candidate" if requested_auto else "human_review",
                "vlm_prediction_mapped_" + risk_type)
        claim_outcomes.append({"risk_type": risk_type, "decision": d,
                               "reasons": ["vlm_prediction_mapped_" + risk_type]})

    if not valid:
        reason("abstain_malformed_or_unjudgeable_vlm_input")
    if forced_abstain and not claims:
        reason("abstain_vlm_candidate_free_unjudgeable")
    decisions = {entry["decision"] for entry in entries.values()}
    if not entries:
        decision = "abstain" if forced_abstain or not valid else "auto_candidate"
        if decision == "auto_candidate":
            reason("no_retained_risk_candidate")
    elif "human_review" in decisions or (not valid) or ("auto_candidate" in decisions and "abstain" in decisions):
        decision = "human_review"
    elif decisions == {"abstain"}:
        decision = "abstain"
    else:
        decision = "auto_candidate"
    if forced_abstain and decision == "auto_candidate":
        # R2-MP-05：同输入既有 forced_abstain 行又有 auto 行时不能只报 auto_candidate。
        decision = "human_review"
        reason("abstain_mixed_with_auto_requires_human")
    return {
        "decision": decision,
        "risk_types": list(entries),
        "per_type": entries,
        "reasons": reasons,
        "requires_human": decision != "auto_candidate",
        "claim_outcomes": claim_outcomes,
    }


__all__ = ["CORE7", "GAP_TYPES", "judge_risks"]

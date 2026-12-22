"""Executable, config-driven shadow gate for the user-confirmed r746 risk policy.

SHADOW ONLY. This module never changes the default pipeline, never emits a confirmed
finding (``confirmed_findings`` is always 0), and never mutates the input policy or
candidate mapping. It is a pure decision function for the 7 user-confirmed risk
types. Missing/ambiguous evidence is routed to human review (fail closed).

Public API
----------
evaluate_candidate(policy, candidate, context=None) -> dict
evaluate_candidates(policy, candidates, context=None) -> dict

Decision values: ``risk_candidate`` | ``human_review`` | ``suppressed``.
"""
from __future__ import annotations

import copy
import math
from typing import Any, Mapping, Sequence

try:  # package import (src.risk_policy_gate)
    from .risk_policy_profile import effective_policy_hash, get_rule, load_policy
except ImportError:  # pragma: no cover - direct sys.path usage
    from risk_policy_profile import effective_policy_hash, get_rule, load_policy

SCHEMA = "risk-policy-gate-v1"
RISK = "risk_candidate"
HUMAN = "human_review"
SUPPRESSED = "suppressed"
DECISIONS = (RISK, HUMAN, SUPPRESSED)

RISK_TYPES = (
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
)


def _result(
    risk_type: str,
    decision: str,
    reasons: Sequence[str],
    evidence_used: Mapping[str, Any],
    policy_hash: str,
    *,
    routed_risk_type: str | None = None,
    audit: Sequence[str] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    if decision not in DECISIONS:
        raise ValueError(f"invalid decision {decision!r}")
    out: dict[str, Any] = {
        "schema": SCHEMA,
        "risk_type": risk_type,
        "routed_risk_type": routed_risk_type or risk_type,
        "decision": decision,
        "reasons": list(reasons),
        "evidence_used": dict(evidence_used),
        "policy_hash": policy_hash,
        "audit": list(audit or []),
        "shadow_only": True,
        "confirmed": False,
        "confirmed_findings": 0,
    }
    if error:
        out["error"] = error
    return out


def _bool_field(c: Mapping[str, Any], name: str) -> bool | None:
    v = c.get(name)
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    return None  # malformed -> unknown, fail closed downstream


def _policy_decision(value: Any) -> str:
    """Translate a profile decision-policy value into a gate decision.

    The profile validates risk/normal/human_review everywhere a *_policy value
    is accepted; the gate must honor all three instead of treating "risk" as
    suppressed. Unknown values fail closed to human review.
    """
    if value == "risk":
        return RISK
    if value == "normal":
        return SUPPRESSED
    return HUMAN


# ---------------------------------------------------------------------------
# per-type evaluators: (policy, candidate, rule_params, policy_hash, audit) -> dict
# ---------------------------------------------------------------------------
def _eval_ppe(policy, c, p, ph, audit):
    rt = "ppe_missing"
    if c.get("case_006") is True:
        pol = p.get("case_006", "normal")
        return _result(rt, _policy_decision(pol), [f"case_006_user_exception_{pol}"],
                       {"case_006": True, "present_ppe": c.get("present_ppe")}, ph, audit=audit)
    scene = c.get("scene_mode") or c.get("applies")
    if scene in set(p.get("exemptions", [])):
        return _result(rt, SUPPRESSED, [f"exempt_scene:{scene}"], {"scene_mode": scene, "exemptions": list(p.get("exemptions", []))}, ph, audit=audit)
    hands_on = _bool_field(c, "hands_on_at_bench")
    if hands_on is None:
        if scene == p.get("applies"):
            hands_on = True
        else:
            return _result(rt, HUMAN, ["ppe_work_context_unknown"], {"scene_mode": scene}, ph, audit=audit)
    if hands_on is False:
        return _result(rt, SUPPRESSED, ["not_hands_on_at_bench"], {"hands_on_at_bench": False}, ph, audit=audit)
    present = c.get("present_ppe")
    if present is None:
        present = c.get("worn_ppe")
    if present is None and isinstance(c.get("missing_ppe"), (list, tuple, set)):
        present = [x for x in p.get("required_ppe", []) if x not in set(c["missing_ppe"])]
    if present is None:
        return _result(rt, HUMAN, ["ppe_presence_unknown"], {"hands_on_at_bench": True}, ph, audit=audit)
    if isinstance(present, str):
        # R2-SRC-RULES-07：逗号串可显式归一化；其它字符串不能 set() 拆成字符集。
        present = [x.strip() for x in present.split(",") if x.strip()]
    if not isinstance(present, (list, tuple, set)) or any(not isinstance(x, str) for x in present):
        return _result(rt, HUMAN, ["ppe_presence_malformed"], {"hands_on_at_bench": True}, ph, audit=audit)
    present_set = set(present)
    required = list(p.get("required_ppe", []))
    missing = [x for x in required if x not in present_set]
    ev = {"hands_on_at_bench": True, "present_ppe": sorted(map(str, present_set)), "required_ppe": required, "missing_ppe": missing}
    if missing:
        return _result(rt, RISK, ["hands_on_at_bench_and_missing_required_ppe:" + ",".join(missing)], ev, ph, audit=audit)
    return _result(rt, SUPPRESSED, ["hands_on_at_bench_all_required_ppe_present"], ev, ph, audit=audit)


def _eval_reagent(policy, c, p, ph, audit):
    rt = "reagent_management"
    ordinary = _bool_field(c, "ordinary_glassware")
    teaching = _bool_field(c, "teaching_display")
    if p.get("require_nonordinary_or_non_teaching", True) and (ordinary is True or teaching is True):
        return _result(rt, SUPPRESSED, ["ordinary_glassware_or_teaching_display_excluded"], {"ordinary_glassware": ordinary, "teaching_display": teaching}, ph, audit=audit)
    visibility = c.get("label_visibility")
    label_state = c.get("label_state")
    in_cabinet = _bool_field(c, "in_cabinet")
    defects = set(p.get("close_visible_label_defects", ["missing", "damaged", "illegible"]))
    ev = {"label_state": label_state, "label_visibility": visibility, "in_cabinet": in_cabinet, "ordinary_glassware": ordinary, "teaching_display": teaching}
    # Distant / unclear cabinet label -> human review (policy value normally human_review)
    if visibility in {"distant", "far", "cabinet_unclear", "inside_cabinet_unclear", "unclear", "unknown"}:
        pol = p.get("distant_or_cabinet_unclear_label_policy", "human_review")
        return _result(rt, _policy_decision(pol), [f"label_not_close_or_unclear:{visibility}"], ev, ph, audit=audit)
    # Clearly visible unlabeled bottle inside a cabinet counts per user 2A.
    if in_cabinet is True and label_state in defects:
        if p.get("clearly_visible_unlabeled_bottle_in_cabinet", True) is True:
            return _result(rt, RISK, ["clearly_visible_unlabeled_or_defective_label_in_cabinet"], ev, ph, audit=audit)
        return _result(rt, HUMAN, ["cabinet_bottle_excluded_by_policy"], ev, ph, audit=audit)
    if visibility in {"close", "clearly_visible", "near", "visible"} and label_state in defects:
        return _result(rt, RISK, [f"close_visible_label_defect:{label_state}"], ev, ph, audit=audit)
    if label_state in {"intact", "readable", "valid"}:
        return _result(rt, SUPPRESSED, ["label_intact_or_readable"], ev, ph, audit=audit)
    if ordinary is None and teaching is None and (label_state is None or visibility is None):
        return _result(rt, HUMAN, ["reagent_label_or_context_unknown"], ev, ph, audit=audit)
    return _result(rt, HUMAN, ["reagent_evidence_incomplete"], ev, ph, audit=audit)


def _active_heat(c, p):
    """Return (active, reason, used) for user 3B (residual heat within window counts)."""
    window = float(p.get("residual_heat_active_window_s", 15))
    win_txt = str(int(window)) if window.is_integer() else f"{window:g}"
    active_option = p.get("active_option", "B")
    heat_active = _bool_field(c, "heat_active")
    residual = _bool_field(c, "residual_heat")
    age = c.get("last_heat_off_age_s")
    used = {"heat_active": heat_active, "residual_heat": residual, "last_heat_off_age_s": age,
            "residual_heat_active_window_s": window, "active_option": active_option}
    if heat_active is True:
        return True, "heat_active_true", used
    if active_option == "A":
        # Option A: only a currently active source counts; residual heat is not active.
        if heat_active is False:
            return False, "no_active_heat_option_A", used
        return None, "heat_activity_unknown_option_A", used
    if residual is True:
        if isinstance(age, (int, float)) and not isinstance(age, bool) and math.isfinite(float(age)) and float(age) >= 0:
            if age <= window:
                return True, f"residual_heat_within_{win_txt}s", used
            return False, f"residual_heat_older_than_{win_txt}s", used
        # R2-SRC-RULES-06：NaN/Inf/负年龄/字符串都是未知，不能当“已超过窗口” suppress。
        return None, "residual_heat_age_unknown", used
    if heat_active is False and residual in (False, None):
        return False, "no_active_heat", used
    return None, "heat_activity_unknown", used


def _eval_flammable(policy, c, p, ph, audit):
    rt = "flammable_near_heat"
    active, why, used = _active_heat(c, p)
    require_active = p.get("require_active_heat_source", True) is not False
    used = {**used, "require_active_heat_source": require_active}
    if active is None and require_active:
        return _result(rt, HUMAN, [why], used, ph, audit=audit)
    if active is False and require_active:
        return _result(rt, SUPPRESSED, [why], used, ph, audit=audit)
    # distinct identifiable flammable
    flam = _bool_field(c, "distinct_flammable")
    unknown_liquid = _bool_field(c, "unknown_liquid") is True
    require_flammable = p.get("require_distinct_identifiable_flammable", True) is not False
    unknown_liquid_counts = p.get("unknown_liquid_counts_as_flammable", False) is True
    heat_only_counts = p.get("heat_source_only_counts", False) is True
    used = {**used, "distinct_flammable": flam, "unknown_liquid": unknown_liquid}
    if require_flammable:
        if unknown_liquid and not unknown_liquid_counts:
            if flam is None:
                return _result(rt, HUMAN, [why, "flammable_identity_unknown"], used, ph, audit=audit)
            return _result(rt, SUPPRESSED, [why, "no_distinct_identifiable_flammable"], used, ph, audit=audit)
        if flam is False and not (unknown_liquid and unknown_liquid_counts) and not heat_only_counts:
            return _result(rt, SUPPRESSED, [why, "no_distinct_identifiable_flammable"], used, ph, audit=audit)
        if flam is None and not (unknown_liquid and unknown_liquid_counts):
            return _result(rt, HUMAN, [why, "flammable_identity_unknown"], used, ph, audit=audit)
    # proximity / same bench / barrier
    same_bench = _bool_field(c, "same_bench")
    dist = c.get("distance_cm")
    barrier = _bool_field(c, "no_barrier")
    require_same_bench = p.get("require_same_bench", True) is not False
    require_no_barrier = p.get("require_no_barrier", True) is not False
    used2 = {**used, "same_bench": same_bench, "distance_cm": dist, "no_barrier": barrier,
             "require_same_bench": require_same_bench, "require_no_barrier": require_no_barrier}
    if require_same_bench and same_bench is False:
        return _result(rt, SUPPRESSED, [why, "not_same_bench"], used2, ph, audit=audit)
    _dist_ok = isinstance(dist, (int, float)) and not isinstance(dist, bool) and math.isfinite(float(dist)) and float(dist) >= 0
    if dist is not None and not _dist_ok:
        # R2-SRC-RULES-05：NaN/负/字符串距离是非法空间事实，fail-closed 到人审。
        return _result(rt, HUMAN, [why, "distance_invalid_requires_review"], used2, ph, audit=audit)
    if _dist_ok and float(dist) > float(p.get("same_bench_max_distance_cm", 50.0)):
        return _result(rt, SUPPRESSED, [why, "distance_exceeds_same_bench_threshold"], used2, ph, audit=audit)
    if dist is None and require_same_bench:
        return _result(rt, HUMAN, [why, "distance_unknown_requires_review"], used2, ph, audit=audit)
    if require_no_barrier and barrier is False:
        return _result(rt, SUPPRESSED, [why, "effective_barrier_present"], used2, ph, audit=audit)
    if (require_same_bench and same_bench is None) or (require_no_barrier and barrier is None):
        return _result(rt, HUMAN, [why, "same_bench_or_barrier_unknown"], used2, ph, audit=audit)
    return _result(rt, RISK, [why, "active_heat_and_distinct_flammable_same_bench_no_barrier"], used2, ph, audit=audit)


def _eval_food(policy, c, p, ph, audit):
    rt = "food_or_drink"
    state = c.get("state")
    in_reagent = _bool_field(c, "in_reagent_cabinet")
    ev = {"state": state, "in_reagent_cabinet": in_reagent, "empty_packaging": c.get("empty_packaging")}
    if in_reagent is True:
        target = p.get("food_in_reagent_cabinet_risk_type", "reagent_management")
        return _result(rt, RISK, ["food_in_reagent_cabinet_routed"], ev, ph, routed_risk_type=target, audit=audit + [f"route:{rt}->{target}"])
    if c.get("empty_packaging") is True:
        pol = p.get("empty_or_packaging_only_policy", "human_review")
        return _result(rt, _policy_decision(pol), ["empty_or_packaging_only"], ev, ph, audit=audit)
    if state in set(p.get("qualifying_states", ["opened", "consumed", "exposed"])):
        return _result(rt, RISK, [f"food_or_drink_state:{state}"], ev, ph, audit=audit)
    if state in {"unopened", "sealed", "closed", "intact"}:
        return _result(rt, SUPPRESSED, [f"food_or_drink_{state}_excluded"], ev, ph, audit=audit)
    return _result(rt, HUMAN, ["food_or_drink_state_unknown"], ev, ph, audit=audit)


def _eval_spill(policy, c, p, ph, audit):
    rt = "spill_or_obstruction"
    liquid = _bool_field(c, "visible_liquid_or_leak")
    block = _bool_field(c, "blocks_aisle_or_exit")
    old = _bool_field(c, "old_stain")
    residue = _bool_field(c, "bio_cabinet_brown_residue")
    texture = _bool_field(c, "reflection_shadow_texture")
    tray = _bool_field(c, "liquid_contained_in_tray")
    ev = {"visible_liquid_or_leak": liquid, "blocks_aisle_or_exit": block, "old_stain": old,
          "bio_cabinet_brown_residue": residue, "reflection_shadow_texture": texture,
          "liquid_contained_in_tray": tray}
    if texture is True and p.get("reflection_shadow_texture_counts", False) is not True:
        return _result(rt, SUPPRESSED, ["reflection_shadow_texture_excluded"], ev, ph, audit=audit)
    if tray is True and p.get("liquid_contained_in_tray_counts", False) is not True:
        return _result(rt, SUPPRESSED, ["liquid_contained_in_tray_excluded"], ev, ph, audit=audit)
    if texture is True or tray is True:
        liquid = True  # policy explicitly counts this as visible liquid
    if p.get("visible_liquid_or_leak_counts", True) is False:
        liquid = False
    if p.get("blocks_aisle_or_exit_counts", True) is False:
        block = False
    if old is True or residue is True:
        if old is True:
            pol = p.get("old_stain_policy", "human_review")
        else:
            pol = p.get("bio_cabinet_brown_residue_policy", "human_review")
        return _result(rt, _policy_decision(pol), ["old_stain_or_bio_cabinet_residue_policy"], ev, ph, audit=audit)
    if liquid is True and block is True:
        return _result(rt, RISK, ["visible_liquid_or_leak_and_aisle_or_exit_blocked"], ev, ph, audit=audit)
    if liquid is True and block is False:
        # Policy text is ambiguous between "or" and both; conservative shadow route.
        return _result(rt, HUMAN, ["spill_without_clear_aisle_or_exit_block_requires_review"], ev, ph, audit=audit)
    if liquid is False and block is True:
        return _result(rt, HUMAN, ["pure_obstruction_without_liquid_not_in_current_A_auto_risk"], ev, ph, audit=audit)
    if liquid is False and block is False:
        return _result(rt, SUPPRESSED, ["no_visible_liquid_and_no_block"], ev, ph, audit=audit)
    return _result(rt, HUMAN, ["spill_obstruction_evidence_unknown"], ev, ph, audit=audit)


def _eval_packaging(policy, c, p, ph, audit):
    rt = "packaging_damage"
    rupture = _bool_field(c, "rupture")
    breach = _bool_field(c, "barrier_breach")
    exposed = _bool_field(c, "content_exposed")
    puffy = _bool_field(c, "puffy_bag")
    ev = {"rupture": rupture, "barrier_breach": breach, "content_exposed": exposed, "puffy_bag": puffy}
    if puffy is True:
        target = p.get("puffy_bag_risk_type", "container_bulging")
        return _result(rt, RISK, ["puffy_bag_routed_to_container_bulging"], ev, ph, routed_risk_type=target, audit=audit + [f"route:{rt}->{target}"])
    rupture_required = p.get("rupture_required", True) is not False
    barrier_required = p.get("barrier_breach_or_content_exposed_required", True) is not False
    rupture_ok = rupture is True or not rupture_required
    barrier_ok = breach is True or exposed is True or not barrier_required
    positive = rupture is True or breach is True or exposed is True
    if positive and rupture_ok and barrier_ok:
        return _result(rt, RISK, ["packaging_rupture_plus_barrier_breach_or_content_exposed"], ev, ph, audit=audit)
    minor_fields = (
        ("crease", "crease_counts"), ("stale", "stale_counts"),
        ("label_damage_only", "label_damage_only_counts"),
        ("exterior_box_only", "exterior_box_only_counts"),
    )
    excluded = [key for key, param in minor_fields
                if c.get(key) is True and p.get(param, False) is not True]
    if excluded:
        return _result(rt, SUPPRESSED, ["packaging_exclusion_or_no_rupture"], ev, ph, audit=audit)
    counted = [key for key, param in minor_fields
               if c.get(key) is True and p.get(param, False) is True]
    if counted:
        return _result(rt, RISK, [f"packaging_{counted[0]}_counts_by_policy"], ev, ph, audit=audit)
    if rupture_required and rupture is False:
        return _result(rt, SUPPRESSED, ["packaging_exclusion_or_no_rupture"], ev, ph, audit=audit)
    if rupture is True and barrier_required and breach is False and exposed is False:
        return _result(rt, SUPPRESSED, ["rupture_without_barrier_breach_or_content_exposed"], ev, ph, audit=audit)
    return _result(rt, HUMAN, ["packaging_evidence_incomplete"], ev, ph, audit=audit)


def _eval_bulging(policy, c, p, ph, audit):
    rt = "container_bulging"
    bulge = _bool_field(c, "obvious_bulge")
    deform = _bool_field(c, "severe_deformation")
    dent = _bool_field(c, "slight_dent")
    wrinkle = _bool_field(c, "natural_wrinkle")
    occluded = _bool_field(c, "occluded")
    ev = {"obvious_bulge": bulge, "severe_deformation": deform, "slight_dent": dent, "natural_wrinkle": wrinkle, "occluded": occluded}
    if _bool_field(c, "commons035_frame") is True:
        pol = p.get("commons035_frame_policy", "human_review")
        return _result(rt, _policy_decision(pol), [f"commons035_frame_policy:{pol}"], ev, ph, audit=audit)
    if occluded is True:
        pol = p.get("unclear_or_occluded_policy", "human_review")
        return _result(rt, _policy_decision(pol), ["bulging_occluded_or_unclear"], ev, ph, audit=audit)
    scope = p.get("applies_to", "any_container_or_sealed_package")
    if scope != "any_container_or_sealed_package":
        kind = c.get("container_kind") or c.get("container_type")
        if not isinstance(kind, str) or not kind.strip():
            if c.get("reagent_or_chemical_container") is True or c.get("reagent_container") is True:
                kind = "reagent_container"
            elif c.get("sealed_package") is True:
                kind = "sealed_package"
        kind_key = str(kind or "").strip().lower().replace(" ", "_")
        if not kind_key:
            return _result(rt, HUMAN, ["bulging_container_scope_unknown"], ev, ph, audit=audit)
        reagent_scopes = {"reagent", "reagent_container", "chemical", "chemical_container",
                          "reagent_or_chemical_container", "试剂", "试剂容器", "化学容器"}
        sealed_scopes = {"sealed_package", "sealed_packages", "sealed_package_only",
                         "密封包装", "密封袋"}
        if scope == "reagent_or_chemical_containers_only" and kind_key not in reagent_scopes:
            return _result(rt, SUPPRESSED, [f"bulging_scope_excluded:{kind_key}"], ev, ph, audit=audit)
        if scope == "sealed_packages_only" and kind_key not in sealed_scopes:
            return _result(rt, SUPPRESSED, [f"bulging_scope_excluded:{kind_key}"], ev, ph, audit=audit)
    bulge_counts = p.get("obvious_bulge_counts", True) is not False
    deform_counts = p.get("severe_deformation_counts", True) is not False
    dent_counts = p.get("slight_dent_counts", False) is True
    wrinkle_counts = p.get("natural_wrinkle_counts", False) is True
    if ((bulge is True and bulge_counts) or (deform is True and deform_counts)
            or (dent is True and dent_counts) or (wrinkle is True and wrinkle_counts)):
        return _result(rt, RISK, ["obvious_bulge_or_severe_deformation"], ev, ph, audit=audit)
    if dent is True or wrinkle is True:
        return _result(rt, SUPPRESSED, ["slight_dent_or_natural_wrinkle_excluded"], ev, ph, audit=audit)
    return _result(rt, HUMAN, ["bulging_evidence_unknown"], ev, ph, audit=audit)


_EVALUATORS = {
    "ppe_missing": _eval_ppe,
    "reagent_management": _eval_reagent,
    "flammable_near_heat": _eval_flammable,
    "food_or_drink": _eval_food,
    "spill_or_obstruction": _eval_spill,
    "packaging_damage": _eval_packaging,
    "container_bulging": _eval_bulging,
}


def evaluate_candidate(policy: Mapping[str, Any], candidate: Mapping[str, Any], context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate one candidate against the user-tunable policy (shadow only)."""
    rt = str(candidate.get("risk_type", "")) if isinstance(candidate, Mapping) else ""
    audit = ["shadow_only=true", "confirmed_findings=0"]
    try:
        if not isinstance(policy, Mapping) or not isinstance(candidate, Mapping):
            raise TypeError("policy and candidate must be mappings")
        ph = effective_policy_hash(policy)
        if rt not in _EVALUATORS:
            return _result(rt or "unknown", HUMAN, ["unknown_or_missing_risk_type_fail_closed"], {"risk_type": rt}, ph, audit=audit)
        rule = get_rule(policy, rt)
        params = copy.deepcopy(rule.get("params", {}))
        merged = dict(candidate)
        if context:
            for k, v in context.items():
                # R2-SRC-RULES-04：candidate 的 null 占位不能挡住 context 的真实观察。
                if k not in merged or merged[k] is None:
                    merged[k] = copy.deepcopy(v)
        if rule.get("user_editable") is False:
            return _result(rt, HUMAN, ["rule_not_user_editable_fail_closed"], {"rule": rt}, ph, audit=audit)
        res = _EVALUATORS[rt](policy, merged, params, ph, audit)
        res["policy_version"] = policy.get("version")
        res["policy_revision"] = policy.get("revision")
        return res
    except Exception as exc:  # fail closed: never auto-confirm on malformed input
        try:
            ph = effective_policy_hash(policy) if isinstance(policy, Mapping) else "invalid_policy"
        except Exception:
            ph = "invalid_policy"
        return _result(rt or "unknown", HUMAN, ["gate_exception_fail_closed"], {"error": type(exc).__name__}, ph, audit=audit + ["fail_closed"], error=str(exc)[:200])


def evaluate_candidates(policy: Mapping[str, Any], candidates: Sequence[Mapping[str, Any]], context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate a sequence of candidates; always reports confirmed_findings=0."""
    results = [evaluate_candidate(policy, c, context) for c in candidates]
    summary = {k: sum(1 for r in results if r["decision"] == k) for k in DECISIONS}
    try:
        ph = effective_policy_hash(policy)
    except Exception:
        ph = "invalid_policy"
    return {
        "schema": SCHEMA + "-batch",
        "policy_hash": ph,
        "n_candidates": len(results),
        "summary": summary,
        "results": results,
        "confirmed_findings": 0,
        "auto_confirm_allowed": False,
        "shadow_only": True,
    }


def main(argv: Sequence[str] | None = None) -> int:  # tiny CLI for interactive checks
    import argparse
    import json
    ap = argparse.ArgumentParser(description="Shadow policy gate: evaluate a candidate JSON against the user-tunable r746 policy.")
    ap.add_argument("--policy", default=None)
    ap.add_argument("--candidate-json", default=None, help="JSON object or list of candidate objects")
    ap.add_argument("--show-policy-hash", action="store_true",
                    help="print the effective policy hash and exit; no candidate is required")
    args = ap.parse_args(argv)
    policy = load_policy(args.policy) if args.policy else load_policy()
    if args.show_policy_hash:
        print(effective_policy_hash(policy))
        return 0
    if args.candidate_json is None:
        ap.error("--candidate-json is required unless --show-policy-hash is used")
    payload = json.loads(args.candidate_json)
    if isinstance(payload, list):
        out = evaluate_candidates(policy, payload)
    else:
        out = evaluate_candidate(policy, payload)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

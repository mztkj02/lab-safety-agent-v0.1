"""B1e compact facts → facts_v2_guard → facts_patch → apply_rule_reentry 影子适配器（task-45）。

链路：先把 B1e 紧凑输出（{inv,cls} 或原始字符串）交给 guard_facts_response 归一化，
再把其中「强证据且被 CLASS 检查绑定」的对象映射进 risk_rules 可接受的 facts_patch，
最后经 second_opinion_facts_bridge.apply_rule_reentry(evaluator=evaluate_risk) 观察规则
是否会权威升级。默认 off：allow_rule_upgrade=False、只读影子，不改 pipeline、不调模型。

Fail-closed 纪律：
- guard 非 ok（截断/空/解析失败）→ 不产 patch、不重入；
- evidence_missing / unsupported_properties 的对象一律排除并留原因，不送规则；
- 只对 SUPPORTED_RISK_TYPES 中「B1e compact 真有对应字段」的 risk_type 运行规则。
  ppe_missing / flammable_near_heat / packaging_damage / container_bulging（及未知
  risk_type）所需事实不在 compact schema 中：直接 outcome='adapter_unsupported_risk_type'
  + unsupported_reason，不产 patch、不调 evaluator，不拿 no_rule_candidate 冒充规则结论；
- 只映射规则已有词汇表中的字段；来源固定标 "second_opinion_vlm"，不伪装
  label_precheck/structured_fact 等 TRUSTED 来源，不编造 identity/hazard/active；
- label_check_complete 恒为 False（通用第二意见无法证明所有可见面已查且 OCR 已执行）；
- reagent_checks 行显式带 check_type="second_opinion_vlm"，避免落入
  _precheck_trusted 的 {"ppe","label","reagent"} 专用预检白名单而绕过信任门。
"""
from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from typing import Any, Callable, Dict, List, Optional

from facts_v2_guard import guard_facts_response
from risk_rules import evaluate_risk
from second_opinion_facts_bridge import apply_rule_reentry

MODE = "shadow_only"
#: 固定的第二意见来源标记；不在 risk_rules 的任何 TRUSTED_* 集合内。
SOURCE_TAG = "second_opinion_vlm"
PATCH_PREFIX = "so2_"
_GUARD_SCHEMA = "facts-v2-guard-v1"

#: guard category → risk_rules items 的行话（仅用规则认识的既有词；未知→中性 inert）。
CATEGORY_KIND = {
    "container": "container",
    "glassware": "glassware",
    "equipment": "equipment",
    "heat_source": "heat_source",
    "paper_textile": "paper",
    "food_drink": "food_or_drink",
    "spill_or_mark": "spill",
    "furniture": "furniture",
    "person": "person",
    "other": "other_object",
}
#: 中性中文显示名，避开 FOOD_NAMES/HEAT_NAMES/试剂线索词，不注入身份或危险语义。
CATEGORY_NAME = {
    "container": "未命名容器",
    "glassware": "未命名器皿",
    "equipment": "未命名设备",
    "heat_source": "热源候选对象",
    "paper_textile": "可燃材料候选",
    "food_drink": "疑似饮食对象",
    "spill_or_mark": "疑似液迹对象",
    "furniture": "未命名家具",
    "person": "未命名人员",
    "other": "未命名对象",
}
#: guard 标签状态 → 规则 label_status 行话；只保留有对应词汇的映射。
LABEL_STATUS = {
    "readable": "present",
    "illegible": "illegible",
    "absent": "missing",
    "back_or_occluded": "back_facing",
}
_LABEL_CUE_FIELDS = ("evidence", "observation", "name", "label_text")

#: risk_type whose required rule facts can actually be mapped from the B1e compact guard.
#: ppe_missing / flammable_near_heat / packaging_damage / container_bulging are deliberately
#: absent: compact facts has no ppe_checks / package_checks / container_checks and no
#: active/identity/hazard_class/distance fields, so mapping them would mean inventing facts.
SUPPORTED_RISK_TYPES = frozenset({"reagent_management", "spill_or_obstruction", "food_or_drink"})

#: Rationale for the unsupported risk types (also used as the explicit outcome reason).
UNSUPPORTED_RISK_TYPE_REASONS = {
    "ppe_missing": "B1e compact facts 没有 ppe_checks 字段（visible/face_visible/hands_visible/body_visible、goggles/gloves/coat、chemical_handling/task_type）；category=person 不等于 PPE 缺失事实",
    "flammable_near_heat": "B1e compact facts 没有 active/verified_identity/hazard_class/distance_cm/distance_verified/same_surface/protective_barrier 字段；flags heat/comb 不足以证明规则前提",
    "packaging_damage": "B1e compact facts 没有 package_checks 字段（packaging_intact/sterile_barrier_broken/contents_exposed）",
    "container_bulging": "B1e compact facts 没有 container_checks 字段（bulging/deformed）",
}


def _unsupported_risk_type_reason(risk_type: Any) -> str:
    rt = str(risk_type or "")
    known = UNSUPPORTED_RISK_TYPE_REASONS.get(rt)
    if known:
        return f"adapter_unsupported_risk_type:{rt}: {known}"
    return (f"adapter_unsupported_risk_type:{rt}: "
            f"no verified B1e compact fact mapping for this risk_type; supported={sorted(SUPPORTED_RISK_TYPES)}")


_EXCLUDED_OUTCOMES = {
    "guard_rejected": True,
    "no_bound_candidates": True,
    "all_candidates_excluded": True,
    "empty_patch": True,
    "adapter_unsupported_risk_type": True,
    "guard_blocked_conclusion_field_leak": True,
    "guard_needs_human_review": True,
}


def normalize_facts_input(
    facts_input: Any,
    *,
    finish_reason: str = "stop",
    risk_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """接受 B1e 原始字符串 / compact {inv,cls} 字典 / 已归一化 guard 结果，统一为 guard 结果。"""
    if isinstance(facts_input, Mapping) and facts_input.get("schema") == _GUARD_SCHEMA:
        return copy.deepcopy(dict(facts_input))
    if isinstance(facts_input, str):
        content: Any = facts_input
    elif isinstance(facts_input, Mapping):
        content = json.dumps(dict(facts_input), ensure_ascii=False)
    else:
        content = ""
    return guard_facts_response(content, finish_reason=finish_reason, risk_types=risk_types)


def _exclusion_reason(obj: Mapping[str, Any]) -> str:
    if obj.get("evidence_missing"):
        return "evidence_missing"
    unsupported = obj.get("unsupported_properties")
    if unsupported:
        return "unsupported_properties:" + ",".join(str(x) for x in unsupported)
    return ""


def _base_risk_type(base_finding: Any) -> str:
    if isinstance(base_finding, Mapping):
        return str(base_finding.get("risk_type") or "")
    return str(getattr(base_finding, "risk_type", "") or "")


def build_facts_patch(guard_result: Mapping[str, Any], risk_type: str) -> Dict[str, Any]:
    """把 guard 归一化结果中被 risk_type 绑定的强证据对象映射成 facts_patch + 完整审计。"""
    audit: Dict[str, Any] = {
        "mode": MODE,
        "source": SOURCE_TAG,
        "guard_status": str(guard_result.get("status") or ""),
        "guard_reason": str(guard_result.get("reason") or ""),
        "guard_violations": {k: int(v) for k, v in dict(guard_result.get("violations") or {}).items()},
        "needs_human_review": bool(guard_result.get("needs_human_review")),
        "risk_type": risk_type,
        "binding": None,
        "excluded_objects": [],
        "outcome": "",
        "unsupported_reason": "",
        "patch": {},
    }
    if audit["guard_status"] != "ok":
        audit["outcome"] = "guard_rejected"
        return audit
    viol = guard_result.get("violations")
    if isinstance(viol, Mapping) and viol.get("conclusion_field_leak"):
        # Same isolation intent as gateway D_BLOCKED: a VLM output that smuggled verdict/
        # status/findings must not be fed to the rule evaluator, even for an allowed type.
        audit["outcome"] = "guard_blocked_conclusion_field_leak"
        return audit
    if risk_type not in SUPPORTED_RISK_TYPES:
        # Do not fabricate the missing facts (PPE values, distance, packaging/container checks).
        # Fail with a distinct outcome so callers cannot read no_rule_candidate as a rule verdict.
        audit["outcome"] = "adapter_unsupported_risk_type"
        audit["unsupported_reason"] = _unsupported_risk_type_reason(risk_type)
        return audit
    cell = (guard_result.get("class_checks") or {}).get(risk_type)
    if not isinstance(cell, Mapping) or cell.get("state") != "candidate_objects":
        audit["outcome"] = "no_bound_candidates"
        return audit
    inv_by_id = {str(o.get("id")): o for o in guard_result.get("inventory") or [] if isinstance(o, Mapping)}
    valid_ids = [str(x) for x in cell.get("valid_object_ids") or []]
    audit["binding"] = {
        "candidate_ids": [str(x) for x in cell.get("object_ids") or []],
        "valid_object_ids": valid_ids,
        "dangling_object_ids": [str(x) for x in cell.get("dangling_object_ids") or []],
        "binding_missing": bool(cell.get("binding_missing")),
        "weak_evidence": bool(cell.get("weak_evidence")),
    }
    items: List[Dict[str, Any]] = []
    label_rows: List[Dict[str, Any]] = []
    for oid in valid_ids:
        obj = inv_by_id.get(oid)
        if obj is None:
            audit["excluded_objects"].append({"id": oid, "reason": "missing_object_reference"})
            continue
        why = _exclusion_reason(obj)
        if why:
            audit["excluded_objects"].append({
                "id": oid, "reason": why, "label": str(obj.get("label") or ""),
                "flags": list(obj.get("flags") or []),
            })
            continue
        category = str(obj.get("category") or "other")
        kind = CATEGORY_KIND.get(category, "other_object")
        conf = obj.get("confidence")
        conf = float(conf) if isinstance(conf, (int, float)) and not isinstance(conf, bool) else 0.5
        row: Dict[str, Any] = {
            "id": PATCH_PREFIX + oid,
            "instance_id": oid,
            "kind": kind,
            "name": CATEGORY_NAME.get(category, "未命名对象"),
            "location": str(obj.get("region") or "unknown"),
            "confidence": conf,
            "source": SOURCE_TAG,
            "evidence": str(obj.get("evidence") or "")[:240],
        }
        bb = obj.get("bb")
        if isinstance(bb, (list, tuple)) and len(bb) == 4:
            row["bbox_norm_xyxy"] = [float(x) for x in bb]
        flags = set(obj.get("flags") or [])
        # flags 只落到规则已有字段，且永不写能单独触发 confirmed 的关键事实。
        if "liq" in flags and kind == "spill":
            row["liquid_visible"] = True  # 不写 bounded/reflection_only → 规则只能给 uncertain
        if "heat" in flags:
            row["evidence"] = row["evidence"]  # 热源是否工作只由规则从证据文本判读，不自造 active
        if "comb" in flags and kind in {"paper", "other_object"}:
            pass  # 纸/织物类别本身即规则的可燃材料词表，不额外声明 hazard_class
        label = str(obj.get("label") or "")
        label_status = LABEL_STATUS.get(label, "")
        if label_status and risk_type == "reagent_management":
            label_rows.append({
                "id": PATCH_PREFIX + "label-" + oid,
                "item_id": PATCH_PREFIX + oid,
                "label_status": label_status,
                "label_check_complete": False,
                "check_type": SOURCE_TAG,
                "source": SOURCE_TAG,
                "confidence": conf,
                "evidence": str(obj.get("evidence") or "")[:240],
            })
        items.append(row)
    patch: Dict[str, Any] = {}
    if items:
        patch["items"] = items
    if label_rows:
        patch["reagent_checks"] = label_rows
    audit["patch"] = patch
    audit["outcome"] = "patch_built" if patch else (
        "all_candidates_excluded" if audit["excluded_objects"] else "empty_patch"
    )
    return audit


def _classify_fallback(result: Mapping[str, Any]) -> str:
    reasons = [str(r) for r in result.get("blocked_reasons") or []]
    if "no_rule_candidate" in reasons:
        return "no_rule_candidate"
    if "patch_no_new_facts" in reasons:
        return "reentry_no_new_facts"
    if "rule_upgrade_disabled" in reasons:
        return "rule_upgrade_disabled"
    if any(r.startswith("status_not_adoptable:") for r in reasons):
        return "rule_candidate_not_adoptable"
    if any(r.startswith("id_collision") or r.startswith("forbidden_nested_field") for r in reasons):
        return "patch_validation_failed"
    return "reentry_fallback"


def run_rule_reentry_shadow(
    base_finding: Any,
    base_facts: Any,
    facts_input: Any,
    *,
    risk_type: Optional[str] = None,
    evaluator: Callable[[Mapping[str, Any]], Any] = evaluate_risk,
    allow_rule_upgrade: bool = False,
    finish_reason: str = "stop",
    risk_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """端到端影子链路：B1e facts → guard → facts_patch → apply_rule_reentry，永不改输入。"""
    target_type = risk_type or _base_risk_type(base_finding)
    guard = normalize_facts_input(facts_input, finish_reason=finish_reason, risk_types=risk_types)
    audit = build_facts_patch(guard, target_type)
    outcome = audit["outcome"]
    reentry: Optional[Dict[str, Any]] = None
    rule_summary: Optional[Dict[str, Any]] = None
    applied = False
    if outcome not in _EXCLUDED_OUTCOMES and guard.get("needs_human_review"):
        # R3-FACT-05：guard 已标人审（违规/弱证据/dangling）却仍拼出了 patch → 不能权威升级。
        outcome = "guard_needs_human_review"
    elif outcome not in _EXCLUDED_OUTCOMES:
        base_facts_arg = dict(base_facts) if isinstance(base_facts, Mapping) else {}
        reentry = apply_rule_reentry(
            base_finding, base_facts_arg, copy.deepcopy(audit["patch"]),
            evaluator=evaluator, allow_rule_upgrade=allow_rule_upgrade,
        )
        applied = bool(reentry.get("applied"))
        outcome = "rule_upgrade_applied" if applied else _classify_fallback(reentry)
        rule_row = reentry.get("rule_finding")
        if isinstance(rule_row, Mapping):
            rule_summary = {
                "rule_id": str(rule_row.get("rule_id") or ""),
                "status": str(rule_row.get("status") or ""),
                "severity": str(rule_row.get("severity") or ""),
                "confidence": rule_row.get("confidence"),
                "evidence": str(rule_row.get("evidence") or ""),
            }
    bridge_audit = reentry.get("audit") if isinstance(reentry, Mapping) else None
    return {
        "mode": MODE,
        "outcome": outcome,
        "applied": applied,
        "risk_type": target_type,
        "patch_keys": sorted(audit["patch"].keys()),
        "patched_object_ids": [r["id"] for r in audit["patch"].get("items") or []],
        "excluded_objects": audit["excluded_objects"],
        "binding": audit["binding"],
        "guard": {
            "status": audit["guard_status"],
            "reason": audit["guard_reason"],
            "violations": audit["guard_violations"],
            "needs_human_review": audit["needs_human_review"],
            "risk_candidates": list(guard.get("risk_candidates") or []),
        },
        "blocked_reasons": [str(r) for r in (reentry or {}).get("blocked_reasons") or []],
        "bridge_reason": str((bridge_audit or {}).get("reason") or ""),
        "rule_authoritative": bool((bridge_audit or {}).get("rule_authoritative")),
        "rule": rule_summary,
        "unsupported_reason": str(audit.get("unsupported_reason") or ""),
        "supported_risk_types": sorted(SUPPORTED_RISK_TYPES),
    }


__all__ = [
    "MODE", "SOURCE_TAG", "PATCH_PREFIX", "CATEGORY_KIND", "CATEGORY_NAME", "LABEL_STATUS",
    "SUPPORTED_RISK_TYPES", "UNSUPPORTED_RISK_TYPE_REASONS",
    "normalize_facts_input", "build_facts_patch", "run_rule_reentry_shadow",
]

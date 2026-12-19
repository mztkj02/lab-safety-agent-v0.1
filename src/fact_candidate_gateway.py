"""事实候选出口网关（A5/A8/A4 语义误报 shadow 接线）——默认 OFF，纯函数，零 API。

输入一份 facts_v2_guard 归一化结果（可选第二模型 guard 结果做 A4 分歧），为每个
risk_candidate 生成 decision。**任何路径都绝不直接 confirmed，绝不产出 confirmed finding**：
弱证据 / binding_missing / unsupported_properties / evidence_missing / guard violations /
整体 needs_human_review / A4 分歧 → human_review（Tier3/进一步核实）；即使强候选也只给
rule_reentry_required + verification_required（下游规则仍走可信门/仲裁），不是结论。
默认关闭 → no-op，不改输入、不建队列、不 confirmed。可调用 A5 route_sample / A8
build_triage_queue / A4 from_facts_v2 取路由与人审队列；任一外部依赖不可用时降级为自算字段而不崩。
接线边界与零 API 回放见 reports/fusion/fact_candidate_gateway_shadow.md。
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Mapping, Optional

SCHEMA = "fact-candidate-gateway.v1"

# 候选处置（decision）集合；CONFIRMED 仅用于断言，任何路径都不会赋值给 decision。
D_ABSTAIN = "abstain"
D_NO_CANDIDATE = "no_candidate"
D_HUMAN = "human_review"
D_REENTRY = "rule_reentry_required"
D_BLOCKED = "blocked"
D_DISABLED = "disabled_noop"
D_DONE = "candidates_processed"
_FORBIDDEN = frozenset({"confirmed", "confirm", "is_risk", "verdict"})

DEFAULT_CFG: Dict[str, Any] = {
    "enabled": False,        # 默认 off → no-op
    "a4_enabled": True,      # 提供 second_guard_result 时做 A4 分歧
    "a4_candidate_union": False,  # 默认 off：即使提供 second，也只在主候选上标分歧，不并集第二独有候选
    "a5_enabled": True,      # 取 A5 路由建议（仅建议，不执行）
    "a8_enabled": True,      # 生成 A8 人审队列
    "trigger_policy": "B",   # A5 trigger 口径
    "max_items": 20,         # A8 队列上限
    "sample_id": "fact_candidate_gateway",
}


def _flag(v: Any, default: bool = False) -> bool:
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() in {"1", "true", "on", "yes", "enabled", "shadow", "shadow_only"}
    return bool(v)


def _merge_cfg(cfg: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    c = dict(DEFAULT_CFG)
    if isinstance(cfg, Mapping):
        for k in c:
            if k in cfg and cfg[k] is not None:
                c[k] = cfg[k]
    c["enabled"] = _flag(cfg.get("enabled") if isinstance(cfg, Mapping) else None, False) \
        or str((cfg or {}).get("mode", "")).strip().lower() in {"shadow", "shadow_only", "on", "enabled"}
    return c


def _count(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0


def _candidate_signals(guard: Mapping[str, Any], rt: str, by_id: Dict[str, Mapping[str, Any]]) -> List[str]:
    """弱证据类信号（决定 human_review vs 强候选）；只读，不改 guard。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else None
    cell = cell if isinstance(cell, Mapping) else {}
    reasons: List[str] = []
    if cell.get("binding_missing"):
        reasons.append("binding_missing")
    if cell.get("weak_evidence"):
        reasons.append("weak_evidence")
    if cell.get("state") == "unable_to_check":
        reasons.append("state_unable_to_check")
    for oid in cell.get("valid_object_ids") or []:
        obj = by_id.get(str(oid)) or {}
        if obj.get("evidence_missing"):
            reasons.append("evidence_missing")
        if obj.get("unsupported_properties"):
            reasons.append("unsupported_properties")
    return list(dict.fromkeys(reasons))


def _semantic_basis_reasons(rt: str, guard: Mapping[str, Any],
                            by_id: Dict[str, Mapping[str, Any]]) -> List[str]:
    """候选必须绑到至少一个能支撑该 risk_type 的可见事实；仅“器皿盛液”不算 reagent 风险依据。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else None
    cell = cell if isinstance(cell, Mapping) else {}
    objs = [by_id[str(o)] for o in (cell.get("valid_object_ids") or []) if str(o) in by_id]
    if not objs:
        return []  # binding_missing 已由 _candidate_signals 处理

    def ev_of(o: Mapping[str, Any]) -> str:
        return str(o.get("evidence") or "")

    def has_any(words: tuple) -> bool:
        return any(w in ev_of(o) for o in objs for w in words)

    if rt == "reagent_management":
        risk_labels = {"absent", "illegible", "back_or_occluded"}
        ok = any(str(o.get("label") or "") in risk_labels for o in objs)
        if not ok:
            return ["candidate_basis_missing:reagent_label_risk_fact"]
    elif rt == "flammable_near_heat":
        heat = any("heat" in (o.get("flags") or []) for o in objs)
        comb = any("comb" in (o.get("flags") or []) for o in objs)
        if not (heat and comb):
            return ["candidate_basis_missing:heat_and_combustible_facts"]
    elif rt == "spill_or_obstruction":
        ok = any("liq" in (o.get("flags") or []) or o.get("category") == "spill_or_mark"
                 or any(w in ev_of(o) for w in ("洒", "漏", "障碍", "堆放", "堵塞", "挡")) for o in objs)
        if not ok:
            return ["candidate_basis_missing:spill_or_obstruction_fact"]
    elif rt == "ppe_missing":
        ok = any(o.get("category") == "person" or any(w in ev_of(o) for w in ("护目镜", "手套", "实验服", "口罩", "未戴", "未穿")) for o in objs)
        if not ok:
            return ["candidate_basis_missing:ppe_person_or_ppe_fact"]
    elif rt == "food_or_drink":
        ok = any(o.get("category") == "food_drink" or any(w in ev_of(o) for w in ("饮料", "食品", "食物", "水瓶", "零食", "娃哈哈")) for o in objs)
        if not ok:
            return ["candidate_basis_missing:food_drink_fact"]
    elif rt in ("packaging_damage", "container_bulging"):
        ok = any(o.get("category") == "container" or any(w in ev_of(o) for w in ("破损", "鼓胀", "膨胀", "变形", "泄漏", "渗", "裂")) for o in objs)
        if not ok:
            return ["candidate_basis_missing:container_damage_fact"]
    return []


def _category_consistency_reasons(rt: str, guard: Mapping[str, Any],
                                  by_id: Dict[str, Mapping[str, Any]]) -> List[str]:
    """候选类型需与所绑对象类别一致：纸卷/设备上的“标签缺失”不能充当 reagent 候选依据。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else None
    cell = cell if isinstance(cell, Mapping) else {}
    objs = [by_id[str(o)] for o in (cell.get("valid_object_ids") or []) if str(o) in by_id]
    if not objs:
        return []
    if rt == "reagent_management":
        risk_labels = {"absent", "illegible", "back_or_occluded"}
        has_label_risk = any(str(o.get("label") or "") in risk_labels for o in objs)
        has_container_label_risk = any(
            str(o.get("label") or "") in risk_labels and str(o.get("category") or "") in {"container", "glassware"}
            for o in objs
        )
        if has_label_risk and not has_container_label_risk:
            return ["candidate_category_mismatch:reagent_label_not_on_container"]
    return []


def _a4_divergence(guard: Mapping[str, Any], second: Any) -> Dict[str, str]:
    """用 A4 from_facts_v2 比较两份 guard 结果的 cls 槽位 → rt 状态；不可用则返回空表。"""
    if not isinstance(second, Mapping):
        return {}
    try:
        from claim_disagreement import from_facts_v2  # 惰性：A4 不可用不影响核心
        res = from_facts_v2(guard, second)
    except Exception:
        return {}
    out: Dict[str, str] = {}
    slots = res.get("slots") if isinstance(res, Mapping) else None
    for sid, cell in (slots or {}).items():
        if isinstance(sid, str) and sid.startswith("cls:") and isinstance(cell, Mapping):
            out[sid[4:]] = str(cell.get("status", ""))
    return out


def _route_advice(guard: Mapping[str, Any], stubs: List[Mapping[str, Any]], c: Dict[str, Any]) -> Dict[str, Any]:
    """调用 A5 route_sample 仅取路由建议；失败降级为自算 tiers，不崩、不执行任何调用。"""
    if not c["a5_enabled"]:
        return {"source": "off", "tiers": [], "reason_codes": []}
    sample = {"sample_id": c["sample_id"], "findings": stubs}
    try:
        from selective_escalation import EscalationConfig, route_sample
        cfg = EscalationConfig(enabled=True, trigger_policy=str(c.get("trigger_policy", "B")))
        plan = route_sample(sample, cfg).to_dict()
        return {"source": "a5", "tiers": plan.get("tiers", []),
                "reason_codes": plan.get("reason_codes", []),
                "escalate": plan.get("escalate"), "abstain": plan.get("abstain"),
                "human_review": plan.get("human_review")}
    except Exception:
        tiers = ["tier0"] + (["tier3"] if stubs else [])
        return {"source": "degraded", "tiers": tiers,
                "reason_codes": ["weak_evidence" if stubs else "no_candidates"],
                "escalate": bool(stubs), "abstain": False, "human_review": bool(stubs)}


def _triage(stubs: List[Mapping[str, Any]], c: Dict[str, Any]) -> Dict[str, Any]:
    """调用 A8 build_triage_queue 生成人审队列（queue/ranks）；失败降级为自算队列，不崩。"""
    if not stubs:
        return {"source": "off" if not c["a8_enabled"] else "empty", "enabled": False, "queue": [], "ranks": []}
    if not c["a8_enabled"]:
        return {"source": "off", "enabled": False, "queue": [], "ranks": []}
    try:
        from human_triage import build_triage_queue
        res = build_triage_queue(copy.deepcopy(stubs), max_items=int(c.get("max_items", 20)),
                                 cfg={"enabled": True, "mode": "shadow", "max_items": int(c.get("max_items", 20))})
        queue = res.get("queue", []) if isinstance(res, Mapping) else []
        return {"source": "a8", "enabled": bool(res.get("enabled")) if isinstance(res, Mapping) else True,
                "queue": queue, "ranks": [int(i.get("rank", 0)) for i in queue if isinstance(i, Mapping)],
                "candidates": res.get("candidates"), "truncated": res.get("truncated")}
    except Exception:
        queue = [{"rank": r, "risk_type": s.get("risk_type"), "needs_human_review": True,
                  "status": s.get("status")} for r, s in enumerate(stubs, start=1)]
        return {"source": "degraded", "enabled": True, "queue": queue,
                "ranks": [i["rank"] for i in queue], "candidates": len(stubs), "truncated": 0}


def _stub(rt: str, guard: Mapping[str, Any], by_id: Dict[str, Mapping[str, Any]],
          reasons: List[str], viol: List[str]) -> Dict[str, Any]:
    """候选 → A8/A5 可见的 uncertain stub；带 evidence_caveat=guard 弱证据原因；不改动输入。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else {}
    confs = [by_id[str(o)].get("confidence", 0.0) for o in (cell or {}).get("valid_object_ids", [])
             if str(o) in by_id]
    caveat = "、".join(reasons + [f"guard_violations:{k}" for k in viol]) or "候选需进一步核实"
    return {"risk_type": rt, "instance_id": f"guard-cand:{rt}", "status": "uncertain",
            "severity": "uncertain", "confidence": round(max(confs), 4) if confs else 0.0,
            "needs_human_review": True, "evidence_caveat": caveat,
            "disagreement": "a4_divergence" if "a4_divergence" in reasons else "",
            "source": "fact_candidate_gateway"}


def gate_fact_candidates(guard_result: Any, second_guard_result: Any = None, *,
                         cfg: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """语义误报/候选出口网关。返回每候选 decision + A5 路由建议 + A8 人审队列。默认 off → no-op。"""
    c = _merge_cfg(cfg)
    out: Dict[str, Any] = {
        "schema": SCHEMA, "enabled": bool(c["enabled"]), "guard_status": "", "decision": "",
        "candidates": [], "summary": {"by_decision": {}, "by_risk_type": {}, "by_reason": {},
                                      "candidates_total": 0, "human_review": 0,
                                      "rule_reentry_required": 0, "blocked": 0,
                                      "second_model_used": False, "confirmed_findings": 0},
        "triage": {"source": "off", "enabled": False, "queue": [], "ranks": []},
        "route": {"source": "off", "tiers": [], "reason_codes": []},
        "invariants": {"confirmed_emitted": False, "inputs_modified": False},
        "notes": [],
    }
    if not c["enabled"]:
        out["decision"] = D_DISABLED
        out["notes"].append("gateway default-off: pass-through no-op, no candidate decisions, never confirmed")
        return out

    g = guard_result if isinstance(guard_result, Mapping) else None
    out["guard_status"] = str((g or {}).get("status", ""))
    if g is None or out["guard_status"] != "ok":
        out["decision"] = D_ABSTAIN
        out["summary"]["by_decision"] = {D_ABSTAIN: 1}
        out["notes"].append(f"guard status={out['guard_status'] or 'missing'} → abstain (never default to normal)")
        return out

    second = second_guard_result if isinstance(second_guard_result, Mapping) else None
    second_ok = second is not None and str(second.get("status") or "") == "ok"
    union_on = bool(c["a4_candidate_union"])
    union_second = second if (union_on and second_ok) else None
    primary_cands = [str(x) for x in (g.get("risk_candidates") or [])]
    second_cands = [str(x) for x in (second.get("risk_candidates") or [])] if union_second is not None else []
    union_extra = [rt for rt in second_cands if rt not in primary_cands] if union_second is not None else []
    if not primary_cands and not union_extra:
        out["decision"] = D_NO_CANDIDATE
        out["summary"]["by_decision"] = {D_NO_CANDIDATE: 1}
        out["notes"].append("guard ok but no risk_candidates → no_candidate")
        return out

    inv = g.get("inventory") if isinstance(g.get("inventory"), list) else []
    by_id = {str(o.get("id")): o for o in inv if isinstance(o, Mapping)}
    viol = g.get("violations") if isinstance(g.get("violations"), Mapping) else {}
    active_viol = [str(k) for k, v in viol.items() if _count(v)]
    global_human = bool(g.get("needs_human_review"))
    # Invalid/non-ok second guard is not a usable second opinion: ignore it for A4 too
    # (never let a failed parse manufacture divergence against the primary).
    usable_second = second if second_ok else None
    a4 = _a4_divergence(g, usable_second) if (usable_second is not None and c["a4_enabled"]) else {}
    out["summary"]["second_model_used"] = bool(a4)
    if second is not None and not a4 and c["a4_enabled"]:
        out["notes"].append("A4 unavailable/empty → divergence treated as no extra signal (still never confirmed)")
    if union_on:
        out["candidate_union"] = True
        out["summary"]["union_second_only_candidates"] = len(union_extra)
        if second is not None and not second_ok:
            out["notes"].append("a4_candidate_union enabled but second guard not ok → union skipped (primary only)")
        if union_extra:
            out["summary"]["second_model_used"] = True
            out["notes"].append(f"A4 candidate union: +{len(union_extra)} second-only candidate types → human_review (never confirmed)")

    stubs: List[Dict[str, Any]] = []
    work: List[tuple] = [(rt, "primary", g, by_id, viol, active_viol, global_human) for rt in primary_cands]
    if union_extra and union_second is not None:
        inv2 = union_second.get("inventory") if isinstance(union_second.get("inventory"), list) else []
        by_id2 = {str(o.get("id")): o for o in inv2 if isinstance(o, Mapping)}
        viol2 = union_second.get("violations") if isinstance(union_second.get("violations"), Mapping) else {}
        active_viol2 = [str(k) for k, v in viol2.items() if _count(v)]
        global_human2 = bool(union_second.get("needs_human_review"))
        work.extend((rt, "second_only", union_second, by_id2, viol2, active_viol2, global_human2) for rt in union_extra)
    for rt, origin, src_guard, src_by_id, src_viol, src_active_viol, src_global_human in work:
        local = _candidate_signals(src_guard, rt, src_by_id)
        basis_missing = _semantic_basis_reasons(rt, src_guard, src_by_id)
        category_mismatch = _category_consistency_reasons(rt, src_guard, src_by_id)
        diverge = a4.get(rt.lower(), "") in {"differ", "only_a", "only_b", "missing"}
        # A4 divergence always routes to human_review. A second-only candidate is never
        # allowed to become a strong reentry candidate: if A4 is unavailable/missing it
        # still gets second_source_only_unverified -> human_review.
        origin_reasons: List[str] = (["a4_divergence"] if diverge else [])
        if origin == "second_only" and not diverge:
            origin_reasons.append("second_source_only_unverified")
        reasons = list(dict.fromkeys(
            local
            + basis_missing
            + category_mismatch
            + (["guard_needs_human_review"] if src_global_human else [])
            + ([f"guard_violations:{k}" for k in src_active_viol] if src_active_viol else [])
            + origin_reasons))
        if "conclusion_field_leak" in src_active_viol:
            decision = D_BLOCKED          # 模型泄露结论字段 → 隔离，不处理为结论
        elif reasons:
            decision = D_HUMAN            # 弱证据/违规/分歧 → 人审 / Tier3 / 进一步核实
        else:
            decision = D_REENTRY          # 强候选 → 仅待核实/规则重入，绝不 confirmed
        cand = {
            "risk_type": rt, "decision": decision,
            "verification_required": True, "confirmed": False,
            "weak_signals": local + basis_missing + category_mismatch, "a4_status": a4.get(rt.lower(), "") if a4 else "",
            "guard_violations": src_active_viol, "needs_human_review": src_global_human,
            "reasons": reasons, "tier_hint": ("quarantine" if decision == D_BLOCKED
                                              else "tier3" if decision == D_HUMAN else "tier2"),
            "candidate_origin": origin, "source_guard": ("second" if origin == "second_only" else "primary"),
        }
        out["candidates"].append(cand)
        s = out["summary"]
        s["by_decision"][decision] = s["by_decision"].get(decision, 0) + 1
        s["by_risk_type"][rt] = s["by_risk_type"].get(rt, 0) + 1
        for r in reasons:
            s["by_reason"][r] = s["by_reason"].get(r, 0) + 1
        s["candidates_total"] += 1
        if decision == D_HUMAN:
            s["human_review"] += 1
            stubs.append(_stub(rt, src_guard, src_by_id, reasons, src_active_viol))
        elif decision == D_REENTRY:
            s["rule_reentry_required"] += 1
        else:
            s["blocked"] += 1

    out["route"] = _route_advice(g, stubs, c)
    out["triage"] = _triage(stubs, c)
    out["decision"] = D_DONE
    _enforce(out)
    return out


def _enforce(out: Dict[str, Any]) -> None:
    """不变式校验：任何候选都不得是 confirmed/带结论字段；违规 → 强制降级为 human_review。"""
    confirmed = 0
    for cand in out["candidates"]:
        d = str(cand.get("decision", ""))
        if d in _FORBIDDEN or cand.get("confirmed") is True:
            cand["decision"] = D_HUMAN
            cand["confirmed"] = False
            cand.setdefault("reasons", []).append("confirmed_blocked_by_invariant")
            cand["tier_hint"] = "tier3"
            confirmed += 1
    out["invariants"]["confirmed_emitted"] = confirmed > 0
    out["summary"]["confirmed_findings"] = 0  # 网关永不产出 confirmed finding


__all__ = ["gate_fact_candidates", "DEFAULT_CFG", "SCHEMA",
           "D_ABSTAIN", "D_NO_CANDIDATE", "D_HUMAN", "D_REENTRY", "D_BLOCKED"]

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
import math
from typing import Any, Dict, List, Mapping, Optional, Tuple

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
    # Every boolean switch goes through _flag: string "false"/"0"/"off"/"no" etc.
    # must never enable a feature by Python truthiness (BUG-1 fix). `mode` keeps
    # its historical alias for `enabled` only.
    mode = str(cfg.get("mode", "") if isinstance(cfg, Mapping) else "").strip().lower()
    c["enabled"] = _flag(c.get("enabled"), False) or mode in {"shadow", "shadow_only", "on", "enabled"}
    for key in ("a4_enabled", "a4_candidate_union", "a5_enabled", "a8_enabled"):
        c[key] = _flag(c.get(key), bool(DEFAULT_CFG[key]))
    return c


def _count(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0


_VALID_CELL_STATES = frozenset({"candidate_objects", "checked_not_found", "unable_to_check"})
_ALLOWED_DECISIONS = frozenset({D_HUMAN, D_REENTRY, D_BLOCKED})

#: risk types with an actual semantic-basis branch + facts vocabulary in this gateway.
#: Unknown / differently-cased names fail closed instead of silently skipping the basis gate.
_KNOWN_RISK_TYPES = frozenset({
    "ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
    "spill_or_obstruction", "packaging_damage", "container_bulging",
})


def _valid_object_ids(cell: Any) -> List[Any]:
    """Return valid_object_ids only when it is a real list/tuple (malformed guard safe)."""
    raw = cell.get("valid_object_ids") if isinstance(cell, Mapping) else None
    return list(raw) if isinstance(raw, (list, tuple)) else []


def _risk_candidates(guard: Any) -> Tuple[bool, List[str]]:
    """Validate ``risk_candidates``: list/tuple of non-empty str, dedup preserving order.

    Anything else (a bare string, dict, set, None, mixed/empty entries) is malformed
    and fails closed as ``(False, [])`` — never iterate a string character-by-character.
    """
    if not isinstance(guard, Mapping):
        return False, []
    raw = guard.get("risk_candidates")
    if not isinstance(raw, (list, tuple)):
        return False, []
    items: List[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            return False, []
        items.append(item)
    return True, list(dict.fromkeys(items))


def _usable_second(second: Any) -> bool:
    """A second guard is usable for A4/union only when it is a substantive ok guard.

    Requirements: ``status == "ok"``; ``class_checks`` is a non-empty Mapping whose
    cells are all Mapping with a valid state; ``risk_candidates`` is a valid
    list/tuple of str. Missing/empty/malformed second guards are ignored completely
    (never manufacture only_a divergence or second-only candidates from them).
    """
    if not isinstance(second, Mapping):
        return False
    if str(second.get("status") or "") != "ok":
        return False
    cls = second.get("class_checks")
    if not isinstance(cls, Mapping) or not cls:
        return False
    for rt, cell in cls.items():
        if not isinstance(rt, str) or not rt.strip():
            return False
        if not isinstance(cell, Mapping):
            return False
        if str(cell.get("state") or "") not in _VALID_CELL_STATES:
            return False
    ok, _ = _risk_candidates(second)
    return ok


def _candidate_signals(guard: Mapping[str, Any], rt: str, by_id: Dict[str, Mapping[str, Any]]) -> List[str]:
    """弱证据类信号（决定 human_review vs 强候选）；只读，不改 guard。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else None
    reasons: List[str] = []
    if not isinstance(cell, Mapping) or not cell:
        # R3-FACT-04：guard 自称候选但没有 class_checks cell → 不能拿最强档 rule_reentry。
        reasons.append("class_check_missing")
        cell = {}
    elif cell.get("state") != "candidate_objects":
        reasons.append("state_not_candidate")
    elif not _valid_object_ids(cell):
        reasons.append("binding_missing")
    if cell.get("binding_missing"):
        reasons.append("binding_missing")
    if cell.get("weak_evidence"):
        reasons.append("weak_evidence")
    if cell.get("state") == "unable_to_check":
        reasons.append("state_unable_to_check")
    for oid in _valid_object_ids(cell):
        obj = by_id.get(str(oid)) or {}
        if obj.get("evidence_missing"):
            reasons.append("evidence_missing")
        # Defense in depth: persisted/hand-built guards may carry a wrong evidence_missing
        # flag or omit it; an object with no visible basis is never a strong candidate.
        if not str(obj.get("evidence") or obj.get("ev") or "").strip():
            reasons.append("evidence_missing")
        if obj.get("unsupported_properties"):
            reasons.append("unsupported_properties")
    return list(dict.fromkeys(reasons))


def _semantic_basis_reasons(rt: str, guard: Mapping[str, Any],
                            by_id: Dict[str, Mapping[str, Any]]) -> List[str]:
    """候选必须绑到至少一个能支撑该 risk_type 的可见事实；仅“器皿盛液”不算 reagent 风险依据。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else None
    cell = cell if isinstance(cell, Mapping) else {}
    objs = [by_id[str(o)] for o in _valid_object_ids(cell) if str(o) in by_id]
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
        # category=person only says a person exists; require an actual missing-PPE fact.
        ppe_words = ("护目镜", "手套", "实验服", "口罩", "防护镜", "防护用品", "防护装备")
        missing_words = ("未戴", "未穿", "没戴", "没穿", "没有戴", "没有穿", "未佩戴", "未配戴",
                         "没有佩戴", "没佩戴", "未使用", "没使用", "没有使用", "缺少", "缺失",
                         "不戴", "不穿", "没有护目镜", "没有手套", "没有实验服", "无护目镜",
                         "无手套", "无实验服")
        ok = any(any(w in ev_of(o) for w in ppe_words) and
                 any(w in ev_of(o) for w in missing_words) for o in objs)
        if not ok:
            return ["candidate_basis_missing:ppe_person_or_ppe_fact"]
    elif rt == "food_or_drink":
        # category=food_drink alone is the model's assertion, not an observed food fact.
        food_words = ("饮料", "食品", "食物", "水瓶", "零食", "娃哈哈", "奶茶", "矿泉水",
                      "水杯", "咖啡", "牛奶", "果汁", "水果", "面包", "饭盒", "奶茶杯")
        ok = any(w in ev_of(o) for o in objs for w in food_words)
        if not ok:
            return ["candidate_basis_missing:food_drink_fact"]
    elif rt in ("packaging_damage", "container_bulging"):
        # category=container alone says nothing about damage/bulging.
        damage_words = ("破损", "鼓胀", "膨胀", "变形", "泄漏", "渗", "裂", "凹陷",
                        "凸起", "内容物暴露", "包装损坏", "包装不完整", "开封", "受潮", "污染")
        ok = any(w in ev_of(o) for o in objs for w in damage_words)
        if not ok:
            return ["candidate_basis_missing:container_damage_fact"]
    return []


def _category_consistency_reasons(rt: str, guard: Mapping[str, Any],
                                  by_id: Dict[str, Mapping[str, Any]]) -> List[str]:
    """候选类型需与所绑对象类别一致：纸卷/设备上的“标签缺失”不能充当 reagent 候选依据。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else None
    cell = cell if isinstance(cell, Mapping) else {}
    objs = [by_id[str(o)] for o in _valid_object_ids(cell) if str(o) in by_id]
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
        try:
            limit = max(0, int(c.get("max_items", 20)))
        except (TypeError, ValueError):
            limit = 20
        limited = stubs[:limit]
        queue = [{"rank": r, "risk_type": s.get("risk_type"), "needs_human_review": True,
                  "status": s.get("status")} for r, s in enumerate(limited, start=1)]
        return {"source": "degraded", "enabled": True, "queue": queue,
                "ranks": [i["rank"] for i in queue], "candidates": len(limited),
                "truncated": max(0, len(stubs) - len(limited))}


def _stub(rt: str, guard: Mapping[str, Any], by_id: Dict[str, Mapping[str, Any]],
          reasons: List[str], viol: List[str]) -> Dict[str, Any]:
    """候选 → A8/A5 可见的 uncertain stub；带 evidence_caveat=guard 弱证据原因；不改动输入。"""
    cell = guard.get("class_checks", {}).get(rt) if isinstance(guard.get("class_checks"), Mapping) else {}
    cell = cell if isinstance(cell, Mapping) else {}
    confs = []
    for o in _valid_object_ids(cell):
        obj = by_id.get(str(o))
        conf = obj.get("confidence", 0.0) if isinstance(obj, Mapping) else None
        try:  # R3-FACT-08：超大整数 float() 会 OverflowError
            _ok_conf = isinstance(conf, (int, float)) and not isinstance(conf, bool) and math.isfinite(float(conf))
        except OverflowError:
            _ok_conf = False
        if _ok_conf:
            confs.append(float(conf))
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
        "invariants": {"confirmed_emitted": False, "confirmed_downgraded": 0,
                       "inputs_modified": False},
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

    # BUG-3 fix: risk_candidates must be a list/tuple of non-empty str; malformed
    # primary guards fail closed (abstain), never iterate a string by characters.
    primary_valid, primary_cands = _risk_candidates(g)
    if not primary_valid:
        out["decision"] = D_ABSTAIN
        out["summary"]["by_decision"] = {D_ABSTAIN: 1}
        out["notes"].append(
            "guard status=ok but risk_candidates malformed (not list/tuple of non-empty str) → abstain (fail-closed)"
        )
        return out

    second = second_guard_result if isinstance(second_guard_result, Mapping) else None
    # BUG-2 fix: non-ok, empty ({} / no class_checks) or malformed second guards are not
    # a usable second opinion. Ignore them for BOTH A4 and union (no fake only_a).
    second_usable = _usable_second(second)
    second_cands: List[str] = []
    if second_usable:
        _, second_cands = _risk_candidates(second)
    union_on = bool(c["a4_candidate_union"])
    union_second = second if (union_on and second_usable) else None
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
    # Invalid/non-ok/empty second guard is not a usable second opinion: ignore it for
    # A4 too (never let a failed parse or empty guard manufacture divergence).
    a4 = _a4_divergence(g, second) if (second_usable and c["a4_enabled"]) else {}
    out["summary"]["second_model_used"] = bool(a4)
    if second is not None and not a4 and c["a4_enabled"]:
        out["notes"].append("A4 unavailable/empty → divergence treated as no extra signal (still never confirmed)")
    if union_on:
        out["candidate_union"] = True
        out["summary"]["union_second_only_candidates"] = len(union_extra)
        if second is not None and not second_usable:
            out["notes"].append(
                "a4_candidate_union enabled but second guard not ok/usable (empty or invalid) → union skipped (primary only)"
            )
        if union_extra:
            out["summary"]["second_model_used"] = True
            out["notes"].append(f"A4 candidate union: +{len(union_extra)} second-only candidate types → human_review (never confirmed)")

    work: List[tuple] = [(rt, "primary", g, by_id, viol, active_viol, global_human) for rt in primary_cands]
    if union_extra and union_second is not None:
        inv2 = union_second.get("inventory") if isinstance(union_second.get("inventory"), list) else []
        by_id2 = {str(o.get("id")): o for o in inv2 if isinstance(o, Mapping)}
        viol2 = union_second.get("violations") if isinstance(union_second.get("violations"), Mapping) else {}
        active_viol2 = [str(k) for k, v in viol2.items() if _count(v)]
        global_human2 = bool(union_second.get("needs_human_review"))
        work.extend((rt, "second_only", union_second, by_id2, viol2, active_viol2, global_human2) for rt in union_extra)
    # Metadata keeps the original guard context for post-enforcement stub building.
    cand_meta: Dict[int, tuple] = {}
    for rt, origin, src_guard, src_by_id, src_viol, src_active_viol, src_global_human in work:
        local = _candidate_signals(src_guard, rt, src_by_id)
        basis_missing = _semantic_basis_reasons(rt, src_guard, src_by_id)
        category_mismatch = _category_consistency_reasons(rt, src_guard, src_by_id)
        unknown_rt = [] if rt in _KNOWN_RISK_TYPES else [f"unknown_risk_type:{rt}"]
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
            + unknown_rt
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
            "weak_signals": local + basis_missing + category_mismatch + unknown_rt, "a4_status": a4.get(rt.lower(), "") if a4 else "",
            "guard_violations": src_active_viol, "needs_human_review": src_global_human,
            "reasons": reasons, "tier_hint": ("quarantine" if decision == D_BLOCKED
                                              else "tier3" if decision == D_HUMAN else "tier2"),
            "candidate_origin": origin, "source_guard": ("second" if origin == "second_only" else "primary"),
        }
        out["candidates"].append(cand)
        cand_meta[id(cand)] = (rt, src_guard, src_by_id, src_active_viol)
        s = out["summary"]
        s["by_decision"][decision] = s["by_decision"].get(decision, 0) + 1
        s["by_risk_type"][rt] = s["by_risk_type"].get(rt, 0) + 1
        for r in reasons:
            s["by_reason"][r] = s["by_reason"].get(r, 0) + 1
        s["candidates_total"] += 1
        if decision == D_HUMAN:
            s["human_review"] += 1
        elif decision == D_REENTRY:
            s["rule_reentry_required"] += 1
        else:
            s["blocked"] += 1

    out["decision"] = D_DONE
    # BUG-4 fix: enforce the invariant BEFORE route/triage are built, then derive
    # stubs from the final (possibly downgraded) human_review candidates only.
    # Normal public inputs never violate, so behaviour there is unchanged.
    _enforce(out)
    stubs: List[Dict[str, Any]] = []
    for cand in out["candidates"]:
        if cand.get("decision") != D_HUMAN:
            continue
        meta = cand_meta.get(id(cand))
        if meta is not None:
            rt, src_guard, src_by_id, src_active_viol = meta
            stubs.append(_stub(rt, src_guard, src_by_id,
                               list(cand.get("reasons") or []), src_active_viol))
    out["route"] = _route_advice(g, stubs, c)
    out["triage"] = _triage(stubs, c)
    return out


def _has_forbidden_conclusion(cand: Mapping[str, Any]) -> bool:
    """Any forbidden conclusion field/value (``_FORBIDDEN``) on a candidate?

    ``confirmed`` is allowed only as the literal ``False``; any other value
    (True/1/0/"true"/"false"/None/...) or an extra key confirm/is_risk/verdict
    (case-insensitive) is a violation. BUG-4 fix.
    """
    for key in cand:
        lk = str(key).strip().lower()
        if lk not in _FORBIDDEN:
            continue
        if key == "confirmed":
            if cand.get(key) is not False:
                return True
        else:
            return True
    return False


def _enforce(out: Dict[str, Any]) -> None:
    """不变式校验（幂等）：任何候选都不得 confirmed/带禁止结论字段；违规 → human_review。

    - 仅允许 ``decision ∈ {human_review, rule_reentry_required, blocked}`` 且
      ``confirmed`` 为字面量 ``False``、无 confirm/is_risk/verdict 等结论字段。
      违规候选 → decision=human_review、confirmed=False、剥离禁止字段、补
      ``confirmed_blocked_by_invariant`` / tier3 / needs_human_review=True。
    - 从最终候选重算 summary 的 by_decision/by_risk_type/by_reason/
      candidates_total/human_review/rule_reentry_required/blocked（账目一致）。
    - invariants 分设：``confirmed_emitted`` 经本函数后恒 False（没有 confirmed
      被输出）；``confirmed_downgraded`` 累计被拦截降级的候选数（重复调用不再
      增加，幂等）。``confirmed_findings`` 恒 0。
    - 直接调用只维护 candidates/summary/invariants，不重建已有 route/triage；
      ``gate_fact_candidates`` 会在 route/triage 之前调用本函数，并用最终 human
      候选重建 stubs 后再生成 route/triage，因此 public 流程三者一致。
    """
    inv = out.get("invariants")
    if not isinstance(inv, dict):
        inv = {}
        out["invariants"] = inv
    try:
        prev_downgraded = int(inv.get("confirmed_downgraded", 0) or 0)
    except (TypeError, ValueError):
        prev_downgraded = 0

    candidates = out.get("candidates")
    if not isinstance(candidates, list):
        candidates = []
        out["candidates"] = candidates
    downgraded = 0
    for idx, cand in enumerate(candidates):
        if not isinstance(cand, dict):
            # A non-dict candidate cannot be inspected safely -> conservative placeholder.
            candidates[idx] = {
                "risk_type": "", "decision": D_HUMAN, "verification_required": True,
                "confirmed": False, "reasons": ["confirmed_blocked_by_invariant"],
                "needs_human_review": True, "tier_hint": "tier3",
            }
            downgraded += 1
            continue
        decision = cand.get("decision")
        if decision in _ALLOWED_DECISIONS and not _has_forbidden_conclusion(cand):
            cand.setdefault("confirmed", False)
            continue
        cand["decision"] = D_HUMAN
        cand["confirmed"] = False
        for key in list(cand.keys()):
            if key == "confirmed":
                continue
            if str(key).strip().lower() in _FORBIDDEN:
                cand.pop(key, None)
        cand["verification_required"] = True
        cand["needs_human_review"] = True
        cand["tier_hint"] = "tier3"
        reasons = cand.get("reasons")
        if isinstance(reasons, tuple):
            reasons = list(reasons)
        elif not isinstance(reasons, list):
            reasons = []
        if "confirmed_blocked_by_invariant" not in reasons:
            reasons.append("confirmed_blocked_by_invariant")
        cand["reasons"] = reasons
        downgraded += 1

    # Recompute candidate accounting from final decisions. Idempotent: a second
    # call sees no violations and rebuilds identical counters.
    if candidates:
        s = out.get("summary")
        if not isinstance(s, dict):
            s = {}
            out["summary"] = s
        by_decision: Dict[str, int] = {}
        by_risk: Dict[str, int] = {}
        by_reason: Dict[str, int] = {}
        for cand in candidates:
            if not isinstance(cand, Mapping):
                continue
            d = str(cand.get("decision", ""))
            by_decision[d] = by_decision.get(d, 0) + 1
            rt = str(cand.get("risk_type", ""))
            by_risk[rt] = by_risk.get(rt, 0) + 1
            reasons = cand.get("reasons")
            if isinstance(reasons, (list, tuple)):
                for r in reasons:
                    key = str(r)
                    by_reason[key] = by_reason.get(key, 0) + 1
        s["by_decision"] = by_decision
        s["by_risk_type"] = by_risk
        s["by_reason"] = by_reason
        s["candidates_total"] = len(candidates)
        s["human_review"] = by_decision.get(D_HUMAN, 0)
        s["rule_reentry_required"] = by_decision.get(D_REENTRY, 0)
        s["blocked"] = by_decision.get(D_BLOCKED, 0)
    s = out.get("summary")
    if not isinstance(s, dict):
        s = {}
        out["summary"] = s
    s["confirmed_findings"] = 0

    inv["confirmed_emitted"] = False  # after enforcement nothing confirmed exists
    inv["confirmed_downgraded"] = prev_downgraded + downgraded
    inv.setdefault("inputs_modified", False)


__all__ = ["gate_fact_candidates", "DEFAULT_CFG", "SCHEMA",
           "D_ABSTAIN", "D_NO_CANDIDATE", "D_HUMAN", "D_REENTRY", "D_BLOCKED"]

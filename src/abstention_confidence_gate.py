"""置信门 + 弃权上报原型（shadow-only，纯函数，零 API，绝不输出 confirmed）。

背景（reports/fusion/prompt_clean_v2_postmortem.md）：
- clean v2 的 4 个 gateway 候选槽里 3 个只由 ``conf=0.5`` 的对象支撑，但 gateway 全判
  ``rule_reentry_required``；guard 不查 conf。
- 021/042 的 risk_candidates 为空，但 ppe_missing / reagent_management 是
  ``unable_to_check``；gateway 只看空候选就判 ``no_candidate``（human_review=0）。

本模块在**现有 gateway 结果之上**做两层只读增强，不修改 guard/gateway，不写 finding，
不写队列，不调用任何 API，不接默认管线：
1. 候选置信门（Gate 1）：gateway 候选绑定到 ``guard.class_checks[rt].valid_object_ids`` →
   inventory 对象的 confidence。只要至少一个绑定对象 confidence >=
   ``min_candidate_confidence``（默认 0.7）就走原 gateway decision；否则全部严格低于阈值时
   升为 ``human_review`` 并追加 reason ``candidate_supported_only_by_low_confidence``。
   已有 weak/a4 等 reasons 全部保留，human_review / blocked 永不降级，任何路径不产生
   confirmed；禁止的 gateway decision（confirmed/verdict 等）一律改成 human_review。
2. 无候选弃权上报（Gate 2）：guard.status == ok 且无候选时，任一 class_check 为
   ``unable_to_check`` → ``frame_decision = no_candidate_with_abstention``，
   ``abstention_classes`` 列出全部 unable 类（排序），``human_review_required = True``；
   全部 ``checked_not_found`` 且 guard 无 ``needs_human_review``/violations → 真正干净的
   ``no_candidate``。guard 明确 needs_human_review 或有 violations（例如 B1f GLM ehs_044）
   的无候选帧即便全 checked 也标 ``no_candidate_guard_flagged`` + 人审，绝不冒充 clean；
   其他不一致（缺/未知 class state、candidate_objects 却无候选）同样 fail-closed。
3. 其余 fail-closed：guard 非 ok / gateway decision 为 abstain 或 blocked → 保留更严的
   abstain/blocked；gateway 缺失、disabled、候选与 guard 不一致 → 由 guard risk_candidates
   保守生成 human_review 候选（绝不冒用 rule_reentry_required）。

返回值（新 dict，不共享输入可变对象）::

    {
      "schema": "abstention-confidence-gate.v1",
      "min_candidate_confidence": 0.7,
      "guard_status": "ok" | ...,
      "guard_needs_human_review": bool,
      "guard_violations": [...],            # 仅活跃 violation 名
      "gateway_enabled": bool,
      "gateway_decision_original": str | None,
      "frame_decision": "rule_reentry_required" | "human_review_required"
                      | "no_candidate" | "no_candidate_with_abstention"
                      | "no_candidate_guard_flagged" | "abstain" | "blocked",
      "frame_reasons": [...],               # 导致人审/弃权/告警的原因（干净 no_candidate 为空）
      "candidates": [{
          "risk_type", "decision", "reason", "reasons", "a4_status",
          "original_decision", "confidence_support", "low_confidence_only",
          "bound_object_ids", "confidences", "confidence_records",
          "max_confidence", "any_high_confidence", "confidence_threshold",
          "needs_human_review", "confirmed": False, "verification_required": True,
          "tier_hint",
      }, ...],
      "abstention_classes": [...],          # 所有帧都列出 unable 类（排序）；Gate 2 据此升级
      "class_states": {risk_type: state},
      "human_review_required": bool,
      "confirmed_findings": 0,
      "summary": {...},
      "invariants": {...},
      "notes": [...],
    }

口径边界：这只是离线 shadow 回放/建议，不是准确率或 FPR 评估，不改 gateway/default、
不碰 blind、不接入任何管线。置信门只是把可疑候选升级为人审，不声称候选为真或为假。
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Mapping, Optional, Tuple

SCHEMA = "abstention-confidence-gate.v1"
DEFAULT_MIN_CANDIDATE_CONFIDENCE = 0.7

# 候选 decision（与 fact_candidate_gateway 的常量同值，避免 import 依赖/循环）
D_HUMAN = "human_review"
D_REENTRY = "rule_reentry_required"
D_BLOCKED = "blocked"
D_ABSTAIN = "abstain"

# 帧级 decision
F_REENTRY = "rule_reentry_required"
F_HUMAN = "human_review_required"
F_NO_CANDIDATE = "no_candidate"
F_NO_CANDIDATE_ABSTENTION = "no_candidate_with_abstention"
F_NO_CANDIDATE_GUARD_FLAGGED = "no_candidate_guard_flagged"
F_ABSTAIN = "abstain"
F_BLOCKED = "blocked"

REASON_LOW_CONFIDENCE = "candidate_supported_only_by_low_confidence"
REASON_NO_VALID_OBJECTS = "candidate_no_valid_objects_kept_human"
REASON_INCOMPLETE_CONFIDENCE = "candidate_confidence_evidence_incomplete"
REASON_CONFIRMED_BLOCKED = "confirmed_blocked_by_invariant"
REASON_UNRECOGNIZED_DECISION = "gateway_candidate_decision_unrecognized"
REASON_GATEWAY_MISSING = "gateway_missing_conservative_human"
REASON_GATEWAY_DISABLED = "gateway_disabled_conservative_human"
REASON_GATEWAY_MISMATCH = "gateway_candidate_mismatch_fail_closed"
REASON_GUARD_NOT_OK = "guard_not_ok_fail_closed"
REASON_GATEWAY_ABSTAIN = "gateway_abstain_fail_closed"
REASON_GATEWAY_BLOCKED = "gateway_blocked_fail_closed"

_FORBIDDEN_DECISIONS = frozenset({"confirmed", "confirm", "confirmed_finding", "is_risk", "verdict"})
_ALLOWED_CANDIDATE_DECISIONS = frozenset({D_HUMAN, D_REENTRY, D_BLOCKED})
_REENTRY_ESCALATION_REASONS = frozenset({REASON_LOW_CONFIDENCE, REASON_NO_VALID_OBJECTS,
                                         REASON_INCOMPLETE_CONFIDENCE})
_FALLBACK_REASON = {
    D_HUMAN: "gateway_human_review",
    D_REENTRY: "gateway_rule_reentry_required",
    D_BLOCKED: "gateway_blocked",
}
_TIER_HINT = {D_HUMAN: "tier3", D_REENTRY: "tier2", D_BLOCKED: "quarantine"}


# --------------------------------------------------------------------------- #
# 基础工具（全部只读，不修改入参）
# --------------------------------------------------------------------------- #
def _validate_threshold(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("min_candidate_confidence must be a number in [0, 1]")
    f = float(value)
    if f != f or f < 0.0 or f > 1.0:  # NaN / out of range
        raise ValueError("min_candidate_confidence must be a finite number in [0, 1]")
    return f


def _confidence_number(value: Any) -> Optional[float]:
    """只接受有限数值（bool 不算数值）；其余一律视为 unknown（不当作高置信）。"""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        if f == f and f not in (float("inf"), float("-inf")):
            return f
    return None


def _flag(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "on", "yes", "enabled", "shadow", "shadow_only"}
    return bool(value)


def _active_count(value: Any) -> int:
    """guard.violations 既可能是计数也可能是列表/bool；只判断是否有活跃项。"""
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)):
        return 1 if value > 0 else 0
    if isinstance(value, (list, tuple, dict, set)):
        return 1 if len(value) > 0 else 0
    if isinstance(value, str):
        return 1 if value.strip() else 0
    return 1 if value else 0


def _dedupe(items: List[str]) -> List[str]:
    return list(dict.fromkeys(str(x) for x in items))


def _gateway_enabled(gateway: Any) -> bool:
    """判断 gateway_result 是否是一次已启用的 gateway 输出。缺失/disabled → False。"""
    if not isinstance(gateway, Mapping):
        return False
    if str(gateway.get("decision") or "") == "disabled_noop":
        return False
    if "enabled" in gateway and not _flag(gateway.get("enabled")):
        return False
    return True


# --------------------------------------------------------------------------- #
# 候选槽置信证据
# --------------------------------------------------------------------------- #
def candidate_confidence_evidence(guard_result: Any, risk_type: str, *,
                                  min_candidate_confidence: float = DEFAULT_MIN_CANDIDATE_CONFIDENCE
                                  ) -> Dict[str, Any]:
    """只读收集一个 risk_type 候选槽绑定的对象 confidence 及支撑强度。

    绑定来源严格是 ``guard.class_checks[risk_type].valid_object_ids``，再到
    ``guard.inventory`` 按 id 查 ``confidence``。不读 raw/parsed，不猜绑定。
    """
    thr = _validate_threshold(min_candidate_confidence)
    g = guard_result if isinstance(guard_result, Mapping) else {}
    cc = g.get("class_checks") if isinstance(g.get("class_checks"), Mapping) else {}
    cell = cc.get(risk_type) if isinstance(cc, Mapping) else None
    cell = cell if isinstance(cell, Mapping) else {}
    raw_ids = cell.get("valid_object_ids")
    raw_ids = raw_ids if isinstance(raw_ids, (list, tuple)) else []
    # 保留顺序并去重（同一对象重复引用只算一次）
    ids: List[str] = []
    for x in raw_ids:
        sid = str(x)
        if sid not in ids:
            ids.append(sid)
    inventory = g.get("inventory") if isinstance(g.get("inventory"), (list, tuple)) else []
    by_id: Dict[str, Mapping[str, Any]] = {}
    for obj in inventory:
        if isinstance(obj, Mapping) and obj.get("id") is not None:
            by_id[str(obj.get("id"))] = obj

    confidences: List[Optional[float]] = []
    records: List[Dict[str, Any]] = []
    for oid in ids:
        obj = by_id.get(oid)
        raw_conf = None
        if obj is not None:
            raw_conf = obj.get("confidence", obj.get("conf"))
        conf = _confidence_number(raw_conf)
        confidences.append(conf)
        records.append({"object_id": oid, "found": obj is not None, "confidence": conf})

    resolved = [c for c in confidences if c is not None]
    high_ids = [oid for oid, c in zip(ids, confidences) if c is not None and c >= thr]
    any_high = bool(high_ids)
    all_resolved_low = bool(ids) and len(resolved) == len(ids) and all(c < thr for c in resolved)
    if any_high:
        support = "high"
    elif not ids:
        support = "no_valid_objects"
    elif all_resolved_low:
        support = "low_only"
    else:
        support = "evidence_incomplete"  # 有绑定 id 但 inventory 缺失/conf 非数值

    return {
        "risk_type": str(risk_type),
        "valid_object_ids": list(ids),
        "confidences": list(confidences),
        "confidence_records": records,
        "max_confidence": max(resolved) if resolved else None,
        "min_confidence": min(resolved) if resolved else None,
        "any_high_confidence": any_high,
        "all_low_confidence": all_resolved_low,
        "low_confidence_only": all_resolved_low,
        "high_confidence_object_ids": high_ids,
        "confidence_support": support,
        "min_candidate_confidence": thr,
    }


# --------------------------------------------------------------------------- #
# 候选构建（Gate 1 / fail-closed / 禁止 confirmed）
# --------------------------------------------------------------------------- #
def _orig_decision(raw: Mapping[str, Any]) -> Tuple[str, str, bool]:
    """返回 (kind, display, forbidden)。kind ∈ human/reentry/blocked/forbidden/unknown/missing。"""
    decision_raw = raw.get("decision")
    text = "" if decision_raw is None else str(decision_raw)
    confirmed_flag = raw.get("confirmed") is True
    if confirmed_flag or text in _FORBIDDEN_DECISIONS:
        return "forbidden", "invalid_forbidden_decision", True
    if text in _ALLOWED_CANDIDATE_DECISIONS:
        return text, text, False
    if not text:
        return "missing", "missing", False
    return "unknown", "invalid_unrecognized_decision", False


def _raw_reasons(raw: Mapping[str, Any]) -> List[str]:
    rr = raw.get("reasons")
    out: List[str] = []
    if isinstance(rr, (list, tuple)):
        out.extend(str(x) for x in rr)
    elif rr:
        out.append(str(rr))
    return _dedupe([x for x in out if x])


def _build_candidate(rt: str, raw: Mapping[str, Any], g: Mapping[str, Any], thr: float, *,
                     fail_closed_reason: Optional[str] = None) -> Dict[str, Any]:
    ev = candidate_confidence_evidence(g, rt, min_candidate_confidence=thr)
    orig_reasons = _raw_reasons(raw)
    kind, display, forbidden = _orig_decision(raw)
    gate_reasons: List[str] = []
    override = False
    decision = ""

    if fail_closed_reason:
        # 帧级 fail-closed（guard 非 ok / gateway abstain|blocked / gateway 缺失或不一致）
        gate_reasons.append(str(fail_closed_reason))
        if kind == D_BLOCKED:
            decision = D_BLOCKED
        else:
            decision = D_HUMAN
            override = kind not in (D_HUMAN, D_BLOCKED)
    elif kind in _ALLOWED_CANDIDATE_DECISIONS:
        # 正常 Gate 1
        if ev["any_high_confidence"]:
            decision = kind  # 任一绑定对象 >= 阈值 → 保留原 gateway decision
        else:
            if ev["confidence_support"] == "low_only":
                gate_reasons.append(REASON_LOW_CONFIDENCE)
            elif ev["confidence_support"] == "no_valid_objects":
                gate_reasons.append(REASON_NO_VALID_OBJECTS)
            else:
                gate_reasons.append(REASON_INCOMPLETE_CONFIDENCE)
            if kind == D_BLOCKED:
                decision = D_BLOCKED       # blocked 是更严隔离，不降级
            elif kind == D_HUMAN:
                decision = D_HUMAN         # 原 human 保留 + 追加低置信 reason
            else:
                decision = D_HUMAN         # reentry 且无高置信支撑 → 至少人审
                override = True

    # 禁止的/未知的原始 decision 优先 fail-closed 到 human_review（绝不确认/不外泄 confirmed）
    if forbidden:
        gate_reasons.insert(0, REASON_CONFIRMED_BLOCKED)
        decision = D_HUMAN
        override = True
    elif kind in ("unknown", "missing"):
        gate_reasons.insert(0, REASON_UNRECOGNIZED_DECISION)
        decision = D_HUMAN
        override = True

    reasons = _dedupe(orig_reasons + gate_reasons)
    if override and gate_reasons:
        primary = gate_reasons[0]
    elif orig_reasons:
        primary = orig_reasons[0]
    elif gate_reasons:
        primary = gate_reasons[0]
    else:
        primary = _FALLBACK_REASON.get(decision, "gateway_decision_kept")
    needs_human = decision in (D_HUMAN, D_BLOCKED)

    return {
        "risk_type": str(rt),
        "decision": decision,
        "reason": primary,
        "reasons": reasons,
        "a4_status": "" if raw.get("a4_status") is None else str(raw.get("a4_status")),
        "original_decision": display,
        "gateway_reasons": orig_reasons,
        "confidence_support": ev["confidence_support"],
        "low_confidence_only": ev["low_confidence_only"],
        "bound_object_ids": ev["valid_object_ids"],
        "confidences": ev["confidences"],
        "confidence_records": ev["confidence_records"],
        "max_confidence": ev["max_confidence"],
        "any_high_confidence": ev["any_high_confidence"],
        "confidence_threshold": thr,
        "needs_human_review": needs_human,
        "human_review_required": needs_human,
        "confirmed": False,
        "verification_required": True,
        "tier_hint": _TIER_HINT.get(decision, "tier3"),
    }


def _guard_conservative_specs(guard_risk_candidates: List[str], reason: str) -> List[Dict[str, Any]]:
    """gateway 缺失/禁用/不一致时，由 guard risk_candidates 保守生成 human 候选输入。"""
    out: List[Dict[str, Any]] = []
    for rt in guard_risk_candidates:
        out.append({
            "risk_type": rt,
            "decision": D_HUMAN,
            "reasons": [reason],
            "a4_status": "",
            "confirmed": False,
            "_fail_closed_reason": reason,
        })
    return out


# --------------------------------------------------------------------------- #
# 主入口
# --------------------------------------------------------------------------- #
def apply_confidence_and_abstention(guard_result: Any, gateway_result: Any = None, *,
                                    min_candidate_confidence: float = DEFAULT_MIN_CANDIDATE_CONFIDENCE
                                    ) -> Dict[str, Any]:
    """在 gateway 结果之上应用候选置信门 + unable 弃权上报，返回增强审计 dict。

    纯函数：不修改 guard_result / gateway_result（先 deepcopy，输出全新对象），
    不写 finding/队列，不调用 API；任何路径 ``confirmed_findings == 0`` 且不存在
    ``confirmed=True`` 或禁止的 candidate decision。
    """
    thr = _validate_threshold(min_candidate_confidence)

    # 先深拷贝，之后只读副本、只构造新对象；保证输入不被修改且输出不共享入参可变对象
    g: Mapping[str, Any] = copy.deepcopy(guard_result) if isinstance(guard_result, Mapping) else {}
    gw_in: Optional[Mapping[str, Any]] = (
        copy.deepcopy(gateway_result) if isinstance(gateway_result, Mapping) else None
    )
    notes: List[str] = []
    if not isinstance(guard_result, Mapping):
        notes.append("guard_result missing/not a mapping → fail-closed abstain")
    if gateway_result is not None and gw_in is None:
        notes.append("gateway_result not a mapping → treated as missing")

    g_status = str(g.get("status") or "")
    g_ok = g_status == "ok"
    guard_nh = bool(g.get("needs_human_review"))
    violations_value = g.get("violations")
    active_viol: List[str] = []
    if isinstance(violations_value, Mapping):
        active_viol = sorted(str(k) for k, v in violations_value.items() if _active_count(v))
    elif isinstance(violations_value, (list, tuple, set)):
        # 历史/上游形状漂移：list[str] 是活跃 violation 名，不得当空。
        active_viol = sorted({str(v) for v in violations_value if _active_count(v)})
        if violations_value and not active_viol:
            active_viol = ["violations_malformed"]
    elif violations_value not in (None, False, 0, ""):
        active_viol = ["violations_malformed"]
    cc = g.get("class_checks") if isinstance(g.get("class_checks"), Mapping) else {}
    class_states: Dict[str, str] = {}
    for rt, cell in cc.items():
        if isinstance(cell, Mapping):
            class_states[str(rt)] = str(cell.get("state") or "")
        else:
            # 非 Mapping 的 class_check 不能静默跳过；用哨兵状态让 Gate 2
            # 不可能把剩余 checked_not_found 当成 clean。
            class_states[str(rt)] = "__invalid_class_check__"
    unable_classes = sorted(rt for rt, state in class_states.items() if state == "unable_to_check")
    guard_risk_raw = g.get("risk_candidates") if isinstance(g.get("risk_candidates"), (list, tuple)) else []
    guard_risk_candidates = _dedupe([str(x) for x in guard_risk_raw])

    gw_present = gw_in is not None
    gw_enabled = _gateway_enabled(gw_in)
    gw_decision_raw = str(gw_in.get("decision") or "") if isinstance(gw_in, Mapping) else ""
    gw_cands_raw: List[Mapping[str, Any]] = []
    if isinstance(gw_in, Mapping) and isinstance(gw_in.get("candidates"), (list, tuple)):
        gw_cands_raw = [c for c in gw_in.get("candidates") if isinstance(c, Mapping)]
    if gw_present and not gw_enabled:
        notes.append("gateway disabled_noop → not treated as authoritative; candidates handled conservatively")

    guard_flag_reasons: List[str] = []
    if guard_nh:
        guard_flag_reasons.append("guard_needs_human_review")
    for k in active_viol:
        guard_flag_reasons.append(f"guard_violations:{k}")

    frame_decision = ""
    frame_reasons: List[str] = []
    candidates: List[Dict[str, Any]] = []
    human_required = False

    # --------------------------- 0) guard 非 ok：fail-closed ---------------------------
    if not g_ok:
        frame_decision = F_BLOCKED if (gw_enabled and gw_decision_raw == "blocked") else F_ABSTAIN
        base = [f"guard_status_not_ok:{g_status or 'missing'}", REASON_GUARD_NOT_OK]
        if frame_decision == F_BLOCKED:
            base.append(REASON_GATEWAY_BLOCKED)
        candidates = [
            _build_candidate(str(c.get("risk_type") or ""), c, g, thr,
                             fail_closed_reason=REASON_GUARD_NOT_OK)
            for c in gw_cands_raw
        ]
        frame_reasons = _dedupe(base + guard_flag_reasons
                               + [r for c in candidates if c["needs_human_review"] for r in c["reasons"]])
        human_required = True
        notes.append("guard status not ok → fail-closed abstain/blocked; no confirmation")

    # ------------- 1) guard ok 且 gateway decision 明确为 abstain / blocked -------------
    elif gw_enabled and gw_decision_raw in (D_ABSTAIN, D_BLOCKED):
        if gw_decision_raw == D_BLOCKED:
            frame_decision = F_BLOCKED
            fail_reason = REASON_GATEWAY_BLOCKED
        else:
            frame_decision = F_ABSTAIN
            fail_reason = REASON_GATEWAY_ABSTAIN
        candidates = [
            _build_candidate(str(c.get("risk_type") or ""), c, g, thr,
                             fail_closed_reason=fail_reason)
            for c in gw_cands_raw
        ]
        frame_reasons = _dedupe([fail_reason] + guard_flag_reasons
                               + [r for c in candidates if c["needs_human_review"] for r in c["reasons"]])
        human_required = True
        notes.append(f"gateway decision={gw_decision_raw} → fail-closed preserve, no confirmation")

    else:
        # ---------------- 2) 正常候选路径 / 保守候选路径 ----------------
        specs: List[Tuple[str, Mapping[str, Any], Optional[str]]] = []
        gateway_unrecognized = False
        candidate_set_mismatch = False

        def _add_guard_only_specs(present: set) -> None:
            """不一致时，guard 提到但 gateway 漏掉的候选也要保守补成 human。"""
            for raw in _guard_conservative_specs(
                    [rt for rt in guard_risk_candidates if rt not in present],
                    REASON_GATEWAY_MISMATCH):
                specs.append((str(raw["risk_type"]), raw, raw["_fail_closed_reason"]))

        if gw_enabled and gw_decision_raw not in ("", "candidates_processed", "no_candidate"):
            gateway_unrecognized = True
            notes.append(f"gateway decision={gw_decision_raw!r} unrecognized → fail-closed human_review")
            for c in gw_cands_raw:
                specs.append((str(c.get("risk_type") or ""), c, "gateway_decision_unrecognized_fail_closed"))
            if not gw_cands_raw and guard_risk_candidates:
                for raw in _guard_conservative_specs(guard_risk_candidates,
                                                     "gateway_decision_unrecognized_fail_closed"):
                    specs.append((str(raw["risk_type"]), raw, raw["_fail_closed_reason"]))
            elif gw_cands_raw:
                gw_risks = {str(c.get("risk_type") or "") for c in gw_cands_raw}
                if gw_risks != set(guard_risk_candidates):
                    candidate_set_mismatch = True
                    notes.append("gateway candidate set != guard risk_candidates → conservative guard candidates")
                    _add_guard_only_specs(gw_risks)
        elif gw_enabled and gw_decision_raw == "no_candidate" and gw_cands_raw:
            # decision 与候选数组自相矛盾：不能落进 Gate 2 的 clean 分支把候选丢掉。
            candidate_set_mismatch = True
            notes.append("gateway decision=no_candidate but candidates non-empty → fail-closed human_review")
            gw_risks = set()
            for c in gw_cands_raw:
                rt = str(c.get("risk_type") or "")
                gw_risks.add(rt)
                kind, _display, _forbidden = _orig_decision(c)
                specs.append((rt, c, REASON_GATEWAY_MISMATCH if kind != D_HUMAN else None))
            _add_guard_only_specs(gw_risks)
        elif gw_enabled and gw_decision_raw in ("", "candidates_processed") and gw_cands_raw:
            # 正常：gateway candidates 必须与 guard.risk_candidates 集合一致；否则
            # 未被 guard 授权的候选（或漏掉的候选）一律 fail-closed 到 human。
            gw_risks = {str(c.get("risk_type") or "") for c in gw_cands_raw}
            mismatch = gw_risks != set(guard_risk_candidates)
            if mismatch:
                candidate_set_mismatch = True
                notes.append("gateway candidate set != guard risk_candidates → fail-closed human_review")
            for c in gw_cands_raw:
                rt = str(c.get("risk_type") or "")
                kind, _display, _forbidden = _orig_decision(c)
                fc_next = REASON_GATEWAY_MISMATCH if (mismatch and kind != D_HUMAN) else None
                specs.append((rt, c, fc_next))
            if mismatch:
                _add_guard_only_specs(gw_risks)
        elif gw_enabled and gw_decision_raw in ("", "candidates_processed", "no_candidate") \
                and not gw_cands_raw and guard_risk_candidates:
            # gateway 说没候选 / 没给候选，但 guard 有 risk_candidates → 不一致，保守人审
            notes.append("guard risk_candidates non-empty but gateway produced no usable candidates "
                         "→ conservative human_review from guard candidates")
            for raw in _guard_conservative_specs(guard_risk_candidates, REASON_GATEWAY_MISMATCH):
                specs.append((str(raw["risk_type"]), raw, raw["_fail_closed_reason"]))
        elif not gw_enabled and guard_risk_candidates:
            reason = REASON_GATEWAY_DISABLED if gw_present else REASON_GATEWAY_MISSING
            notes.append("no usable gateway result for guard risk_candidates "
                         "→ conservative human_review (never assume rule_reentry_required)")
            for raw in _guard_conservative_specs(guard_risk_candidates, reason):
                specs.append((str(raw["risk_type"]), raw, raw["_fail_closed_reason"]))
        elif gw_enabled and gw_decision_raw == "no_candidate" and not guard_risk_candidates:
            specs = []
        elif gw_enabled and gw_decision_raw == "candidates_processed" and not gw_cands_raw \
                and not guard_risk_candidates:
            notes.append("gateway decision=candidates_processed but no candidates and guard has none → treated as no-candidate")

        if specs:
            candidates = [
                _build_candidate(rt, raw, g, thr, fail_closed_reason=fc_next)
                for rt, raw, fc_next in specs
            ]
            if candidate_set_mismatch:
                for candidate in candidates:
                    if REASON_GATEWAY_MISMATCH not in candidate["reasons"]:
                        candidate["reasons"] = _dedupe(
                            candidate["reasons"] + [REASON_GATEWAY_MISMATCH]
                        )
            guard_flagged = bool(guard_nh or active_viol)
            if gateway_unrecognized:
                frame_decision = F_HUMAN
            else:
                any_human = any(c["needs_human_review"] for c in candidates)
                frame_decision = F_HUMAN if (any_human or guard_flagged) else F_REENTRY
            frame_reasons = _dedupe(
                guard_flag_reasons
                + [r for c in candidates if c["needs_human_review"] for r in c["reasons"]]
            )
            human_required = bool(
                any(c["needs_human_review"] for c in candidates) or guard_flagged
            )
            if frame_decision == F_HUMAN and not human_required:
                # gateway_decision_unrecognized_fail_closed 的候选必然是 human；保险
                human_required = True
        else:
            # ---------------- 3) Gate 2：guard ok 且没有任何候选 ----------------
            if gateway_unrecognized:
                # R2-AUX-01：gateway decision 是禁止/未识别值（confirmed/verdict/bogus）且没有任何
                # 候选时，旧代码直接落进 Gate 2 的 clean no_candidate，把 fail-closed 丢了。
                frame_decision = F_HUMAN
                human_required = True
                r = ["gateway_decision_unrecognized_fail_closed"] + list(guard_flag_reasons)
            elif unable_classes:
                frame_decision = F_NO_CANDIDATE_ABSTENTION
                human_required = True
                r = [f"unable_to_check:{','.join(unable_classes)}"] + guard_flag_reasons
            elif class_states and all(s == "checked_not_found" for s in class_states.values()) \
                    and not guard_nh and not active_viol:
                frame_decision = F_NO_CANDIDATE
                human_required = False
                r = []
            elif class_states and all(s == "checked_not_found" for s in class_states.values()):
                # 全 checked 但 guard 自己 needs_human / 有 violations → 不能冒充 clean
                frame_decision = F_NO_CANDIDATE_GUARD_FLAGGED
                human_required = True
                r = list(guard_flag_reasons)
                notes.append("guard ok with no candidates and all classes checked_not_found, but guard "
                             "needs_human_review/violations are active → guard_flagged (not clean)")
            else:
                # 缺 class_checks / 未知状态 / candidate_objects 却无候选 → 不一致 fail-closed
                frame_decision = F_NO_CANDIDATE_GUARD_FLAGGED
                human_required = True
                r = list(guard_flag_reasons)
                if not class_states:
                    r.append("class_checks_missing")
                for rt, state in sorted(class_states.items()):
                    if state not in ("checked_not_found", "unable_to_check"):
                        r.append(f"class_state_unexpected:{rt}={state or 'missing'}")
                notes.append("no candidates but class_checks are incomplete/inconsistent → fail-closed guard_flagged")
            frame_reasons = _dedupe(r)

    # --------------------------- 汇总 + 不变式 ---------------------------
    by_decision: Dict[str, int] = {}
    for c in candidates:
        by_decision[c["decision"]] = by_decision.get(c["decision"], 0) + 1
    low_only = sum(1 for c in candidates if c["low_confidence_only"])
    low_escalated = sum(
        1 for c in candidates
        if c["low_confidence_only"] and c["original_decision"] == D_REENTRY and c["decision"] == D_HUMAN
    )
    low_already_human = sum(
        1 for c in candidates
        if c["low_confidence_only"] and c["original_decision"] == D_HUMAN and c["decision"] == D_HUMAN
    )
    support_counts: Dict[str, int] = {}
    for c in candidates:
        key = c["confidence_support"]
        support_counts[key] = support_counts.get(key, 0) + 1

    # 不变式校验（代码构造保证；若失败直接抛错而不是产出可疑结果）
    no_forbidden = all(c["decision"] not in _FORBIDDEN_DECISIONS and c["confirmed"] is False
                       for c in candidates)
    human_not_downgraded = all(
        not (c["original_decision"] == D_HUMAN and c["decision"] != D_HUMAN) for c in candidates
    )
    blocked_preserved = all(
        not (c["original_decision"] == D_BLOCKED and c["decision"] != D_BLOCKED) for c in candidates
    )
    reentry_escalations = [
        c for c in candidates
        if c["original_decision"] == D_REENTRY and c["decision"] != D_REENTRY
    ]
    reentry_escalations_explained = all(
        c["decision"] == D_HUMAN
        and (any(r in _REENTRY_ESCALATION_REASONS for r in c["reasons"])
             or any("fail_closed" in r or r == REASON_GUARD_NOT_OK or r == REASON_CONFIRMED_BLOCKED
                    or r == REASON_UNRECOGNIZED_DECISION for r in c["reasons"]))
        for c in reentry_escalations
    )
    if not (no_forbidden and human_not_downgraded and blocked_preserved and reentry_escalations_explained):
        raise AssertionError("abstention confidence gate invariant violation")
    if human_required != bool(frame_decision in (F_HUMAN, F_NO_CANDIDATE_ABSTENTION,
                                                  F_NO_CANDIDATE_GUARD_FLAGGED, F_ABSTAIN, F_BLOCKED)):
        # 允许候选帧已全部 human 的情况与上面一致；不一致说明汇总有 bug
        raise AssertionError("human_review_required inconsistent with frame_decision")

    summary: Dict[str, Any] = {
        "candidates_total": len(candidates),
        "by_decision": by_decision,
        "human_review_candidates": by_decision.get(D_HUMAN, 0),
        "rule_reentry_candidates": by_decision.get(D_REENTRY, 0),
        "blocked_candidates": by_decision.get(D_BLOCKED, 0),
        "low_confidence_only": low_only,
        "escalated_to_human_by_confidence": low_escalated,
        "low_confidence_already_human": low_already_human,
        "confidence_support_counts": support_counts,
        "abstention_classes_total": len(unable_classes),
        "human_review_required": bool(human_required),
        "confirmed_findings": 0,
    }
    invariants: Dict[str, Any] = {
        "confirmed_findings_zero": True,
        "confirmed_emitted": False,
        "no_forbidden_candidate_decision": bool(no_forbidden),
        "human_review_not_downgraded": bool(human_not_downgraded),
        "blocked_not_downgraded": bool(blocked_preserved),
        "reentry_escalations_explained": bool(reentry_escalations_explained),
        "inputs_modified": False,
        "shadow_replay_only": True,
        "confidence_threshold": thr,
    }
    return {
        "schema": SCHEMA,
        "min_candidate_confidence": thr,
        "guard_status": g_status,
        "guard_needs_human_review": guard_nh,
        "guard_violations": list(active_viol),
        "gateway_enabled": bool(gw_enabled),
        "gateway_decision_original": (gw_decision_raw or None) if gw_present else None,
        "frame_decision": frame_decision,
        "frame_reasons": list(frame_reasons),
        "candidates": candidates,
        "abstention_classes": list(unable_classes),
        "class_states": dict(class_states),
        "human_review_required": bool(human_required),
        "confirmed_findings": 0,
        "summary": summary,
        "invariants": invariants,
        "notes": _dedupe(notes),
    }


__all__ = [
    "SCHEMA", "DEFAULT_MIN_CANDIDATE_CONFIDENCE",
    "apply_confidence_and_abstention", "candidate_confidence_evidence",
    "REASON_LOW_CONFIDENCE", "REASON_NO_VALID_OBJECTS", "REASON_INCOMPLETE_CONFIDENCE",
    "D_HUMAN", "D_REENTRY", "D_BLOCKED", "D_ABSTAIN",
    "F_REENTRY", "F_HUMAN", "F_NO_CANDIDATE", "F_NO_CANDIDATE_ABSTENTION",
    "F_NO_CANDIDATE_GUARD_FLAGGED", "F_ABSTAIN", "F_BLOCKED",
]

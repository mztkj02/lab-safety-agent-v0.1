"""Autonomous risk shadow pipeline (shadow-only, pure function, zero API).

目标
----
把已有组件（``facts_v2_guard`` -> ``fact_candidate_gateway`` ->
``abstention_confidence_gate``）的输出，投影成一个可审计的**整帧风险影子报告**
与路由决策。本模块只做编排/投影/审计，不重新实现置信门或候选网关：

    guard_result + gateway_result
        -> abstention_confidence_gate.apply_confidence_and_abstention(...)
        -> 候选级映射 (auto_candidate / human_review_required)
        -> 帧级路由 (auto_candidate / human_review_required /
                      no_candidate_with_abstention / no_candidate)

边界（硬约束）
--------------
* shadow-only：``mode == "shadow_only"``，默认链路不调用本模块，不改任何默认。
* 绝不确认：``confirmed_findings`` 恒为 0，``auto_confirm_allowed`` 恒为 False，
  任何候选的 ``confirmed`` 恒为 False；不写 finding/队列/账本/文件。
* 不修改入参：先 deepcopy 再交给 gate；输出全部是新对象。
* fail-closed：入参不是 mapping、阈值非法、gate 抛异常/返回畸形、内部投影异常，
  一律返回 ``frame_decision="human_review_required"``、带 error + abstention_class，
  ``confirmed_findings=0``。
* 不调用任何 API、模型、网络、子进程；只读传入的 guard/gateway 结果。
* 禁止字段零泄漏：guard/gateway 原对象不整体进入输出；候选按白名单投影；
  ``frame_meta`` 递归过滤 confirmed/finding/secret/token 等敏感键。

候选映射规则
------------
仅当 gate 投影出的候选同时满足
    ``decision == "rule_reentry_required"`` 且 ``any_high_confidence is True``
才映射为 ``auto_candidate``；其余（human_review / 低置信 / 无有效对象 /
blocked / 未知 / 伪造的 confirmed 等）一律 ``human_review_required``。
这只是影子路由标签，不是确认；``auto_candidate`` 仍然 ``confirmed=False``、
``verification_required=True``，需要下游快慢双路/人审/账本另行处理。

帧级优先级
----------
1. 任一候选为 ``human_review_required`` -> ``human_review_required``；
2. gate 的 fail-closed 帧（abstain/blocked/guard_flagged/无候选 human）或明示人审
   -> ``human_review_required``；
3. 无候选且 abstention -> ``no_candidate_with_abstention``；
4. 有 auto 候选且无 human 候选 -> ``auto_candidate``；
5. 干净无候选 -> ``no_candidate``；
6. 其余不一致状态 -> fail-closed ``human_review_required``。

该模块不接默认、不产生 finding、不是验收结论。
"""
from __future__ import annotations

import copy
import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

try:  # pytest（conftest 把 src 加入 sys.path）下与现有模块同对象
    import abstention_confidence_gate  # type: ignore
except ImportError:  # pragma: no cover - 以 src.xxx 包方式导入时
    from src import abstention_confidence_gate  # type: ignore

SHADOW_SCHEMA = "autonomous-risk-shadow.v1"
SHADOW_VERSION = "1.0"
SCHEMA = SHADOW_SCHEMA
VERSION = SHADOW_VERSION
MODE = "shadow_only"

FRAME_AUTO_CANDIDATE = "auto_candidate"
FRAME_HUMAN_REVIEW_REQUIRED = "human_review_required"
FRAME_NO_CANDIDATE_WITH_ABSTENTION = "no_candidate_with_abstention"
FRAME_NO_CANDIDATE = "no_candidate"
FRAME_DECISIONS = (
    FRAME_AUTO_CANDIDATE,
    FRAME_HUMAN_REVIEW_REQUIRED,
    FRAME_NO_CANDIDATE_WITH_ABSTENTION,
    FRAME_NO_CANDIDATE,
)

CANDIDATE_AUTO = "auto_candidate"
CANDIDATE_HUMAN = "human_review_required"
CANDIDATE_DECISIONS = (CANDIDATE_AUTO, CANDIDATE_HUMAN)

# gate 的常量只读镜像（避免本模块 import gateway/facts_v2_guard 等重依赖）
_GATE_D_REENTRY = "rule_reentry_required"
_GATE_F_REENTRY = "rule_reentry_required"
_GATE_F_HUMAN = "human_review_required"
_GATE_F_NO_CANDIDATE = "no_candidate"
_GATE_F_ABSTENTION = "no_candidate_with_abstention"
_GATE_F_GUARD_FLAGGED = "no_candidate_guard_flagged"
_GATE_F_ABSTAIN = "abstain"
_GATE_F_BLOCKED = "blocked"
_KNOWN_GATE_FRAMES = frozenset({
    _GATE_F_REENTRY,
    _GATE_F_HUMAN,
    _GATE_F_NO_CANDIDATE,
    _GATE_F_ABSTENTION,
    _GATE_F_GUARD_FLAGGED,
    _GATE_F_ABSTAIN,
    _GATE_F_BLOCKED,
})
_GATE_FAIL_CLOSED_FRAMES = frozenset({
    _GATE_F_ABSTAIN,
    _GATE_F_BLOCKED,
    _GATE_F_HUMAN,
    _GATE_F_GUARD_FLAGGED,
})

_DECISION_POLICY = (
    "auto_candidate iff gate_candidate.decision == 'rule_reentry_required' "
    "and gate_candidate.any_high_confidence is True; otherwise human_review_required"
)
_PRECEDENCE = (
    "any human_review_required candidate > gate fail-closed/abstention > "
    "any auto_candidate > clean no_candidate; inconsistent -> human_review_required"
)

# 仅用于过滤 frame_meta 的敏感/禁止键（小写子串匹配）
_FORBIDDEN_FIELD_MARKERS = (
    "confirmed",
    "finding",
    "auto_confirm",
    "secret",
    "password",
    "api_key",
    "apikey",
    "cookie",
    "credential",
    "token",
)
_FORBIDDEN_DECISION_MARKERS = ("confirmed", "confirm", "finding", "is_risk", "verdict")


# --------------------------------------------------------------------------- #
# 基础工具（全部只读/新对象；无 IO）
# --------------------------------------------------------------------------- #
def _str_list(value: Any) -> List[str]:
    """把 gate 输出的 list/tuple 字段安全转成字符串列表（其余类型 -> []）。"""
    if isinstance(value, (list, tuple)):
        return [str(x) for x in value if x is not None]
    return []


def _dedupe_str(items: Sequence[Any]) -> List[str]:
    out: List[str] = []
    seen = set()
    for item in items:
        text = "" if item is None else str(item)
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _json_safe(value: Any, depth: int = 0) -> Any:
    """把窄范围证据值转成 JSON 安全的新对象（有深度与长度上限）。"""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if depth >= 4:
        return str(value)[:300]
    if isinstance(value, Mapping):
        return {str(k): _json_safe(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v, depth + 1) for v in value]
    return str(value)[:300]


def _is_forbidden_meta_key(key: str) -> bool:
    low = key.lower()
    return any(marker in low for marker in _FORBIDDEN_FIELD_MARKERS)


def _sanitize_meta(value: Any, depth: int = 0) -> Any:
    """深拷贝 frame_meta，并递归丢弃 confirmed/finding/secret/token 等键。"""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if depth >= 6:
        # Never stringify containers here: str(dict/list) would include keys
        # (and values) that the recursive forbidden-key filter has not seen.
        return "<max-depth>"
    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for k, v in value.items():
            sk = str(k)
            if _is_forbidden_meta_key(sk):
                continue
            out[sk] = _sanitize_meta(v, depth + 1)
        return out
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_meta(v, depth + 1) for v in value]
    return str(value)[:300]


def _safe_decision_label(raw: Any, default: str = "missing") -> str:
    """gate 的 decision 标签防御性投影：禁止的 confirmation 字样绝不外泄。"""
    if raw is None:
        return default
    text = str(raw)
    if not text:
        return default
    low = text.lower()
    if any(marker in low for marker in _FORBIDDEN_DECISION_MARKERS):
        return "invalid_forbidden_decision"
    return text[:100]


def _is_valid_threshold(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    number = float(value)
    return math.isfinite(number) and 0.0 <= number <= 1.0


def _count_by(values: Sequence[str]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts


# --------------------------------------------------------------------------- #
# 证据与候选投影
# --------------------------------------------------------------------------- #
def _collect_object_evidence(guard: Any, risk_type: str, bound_ids: Sequence[str]) -> Dict[str, Any]:
    """只读收集绑定对象证据槽：object id / bbox / conf / 标签 / guard class state。"""
    guard_map: Mapping[str, Any] = guard if isinstance(guard, Mapping) else {}
    inventory = guard_map.get("inventory")
    inventory = inventory if isinstance(inventory, (list, tuple)) else []
    by_id: Dict[str, Mapping[str, Any]] = {}
    for item in inventory:
        if isinstance(item, Mapping) and item.get("id") is not None:
            by_id[str(item.get("id"))] = item

    objects: List[Dict[str, Any]] = []
    bboxes: Dict[str, Any] = {}
    for oid in bound_ids:
        obj = by_id.get(oid)
        rec: Dict[str, Any] = {"object_id": oid, "found": obj is not None}
        if obj is not None:
            bbox = obj.get("bbox", obj.get("bb"))
            rec["bbox"] = _json_safe(bbox) if bbox is not None else None
            bboxes[oid] = rec["bbox"]
            for key in ("confidence", "conf", "label", "category", "class_name", "flags", "state"):
                if key in obj:
                    rec[key] = _json_safe(obj.get(key))
            if "confidence" not in rec and "conf" in obj:
                rec["confidence"] = _json_safe(obj.get("conf"))
        objects.append(rec)

    class_checks = guard_map.get("class_checks")
    class_checks = class_checks if isinstance(class_checks, Mapping) else {}
    cell = class_checks.get(risk_type)
    cell = cell if isinstance(cell, Mapping) else {}
    class_state = str(cell.get("state") or "")
    return {
        "bound_object_ids": list(bound_ids),
        "objects": objects,
        "bboxes": bboxes,
        "class_state": class_state,
    }


def _project_candidate(
    gate_candidate: Mapping[str, Any],
    gate_out: Mapping[str, Any],
    guard_copy: Any,
) -> Dict[str, Any]:
    """把一个 gate 候选投影为影子候选（白名单字段；confirmed 永远 False）。"""
    risk_type = str(gate_candidate.get("risk_type") or "")
    raw_gate_decision = gate_candidate.get("decision")
    exact_reentry = (str(raw_gate_decision or "") == _GATE_D_REENTRY)
    any_high = gate_candidate.get("any_high_confidence") is True
    gate_decision = (
        _GATE_D_REENTRY if exact_reentry else _safe_decision_label(raw_gate_decision)
    )

    if exact_reentry and any_high:
        out_decision = CANDIDATE_AUTO
        rule = "rule_reentry_required + any_high_confidence=True -> shadow auto_candidate (not confirmed)"
        mapping_reason = "shadow_rule_reentry_required_with_high_confidence"
    else:
        out_decision = CANDIDATE_HUMAN
        if not exact_reentry:
            rule = "gate decision is not rule_reentry_required -> shadow human_review_required"
            mapping_reason = "shadow_candidate_decision_not_auto_eligible"
        else:
            rule = "rule_reentry_required without any_high_confidence -> shadow human_review_required"
            mapping_reason = "shadow_no_high_confidence_support"

    bound_ids = _str_list(gate_candidate.get("bound_object_ids"))
    raw_confidences = gate_candidate.get("confidences")
    confidences = _json_safe(raw_confidences) if isinstance(raw_confidences, (list, tuple)) else []
    max_conf = _json_safe(gate_candidate.get("max_confidence"))
    gate_reasons = _str_list(gate_candidate.get("reasons"))
    reasons = _dedupe_str(gate_reasons + [mapping_reason])

    obj_evidence = _collect_object_evidence(guard_copy, risk_type, bound_ids)
    gate_invariants = gate_out.get("invariants")
    gate_invariants = gate_invariants if isinstance(gate_invariants, Mapping) else {}
    evidence: Dict[str, Any] = {
        "objects": obj_evidence["objects"],
        "bboxes": obj_evidence["bboxes"],
        "bound_object_ids": obj_evidence["bound_object_ids"],
        "class_state": obj_evidence["class_state"],
        "guard_flags": {
            "needs_human_review": gate_out.get("guard_needs_human_review") is True,
            "violations": _str_list(gate_out.get("guard_violations")),
            "guard_risk_candidates": _str_list(
                guard_copy.get("risk_candidates") if isinstance(guard_copy, Mapping) else []
            ),
            "class_state": obj_evidence["class_state"],
        },
        "gate_reasons": list(gate_reasons),
        "gateway_reasons": _str_list(gate_candidate.get("gateway_reasons")),
        "confidence_records": _json_safe(gate_candidate.get("confidence_records"))
        if isinstance(gate_candidate.get("confidence_records"), (list, tuple))
        else [],
        "source": {
            "gate_schema": str(gate_out.get("schema") or ""),
            "gate_frame_decision": str(gate_out.get("frame_decision") or ""),
            "gateway_decision_original": _json_safe(gate_out.get("gateway_decision_original")),
            "guard_status": str(gate_out.get("guard_status") or ""),
            "gate_confirmed_emitted": gate_invariants.get("confirmed_emitted") is True,
        },
    }

    candidate_audit = [
        {
            "step": "gate_candidate",
            "detail": {
                "risk_type": risk_type,
                "gate_decision": gate_decision,
                "confidence_support": str(gate_candidate.get("confidence_support") or ""),
                "any_high_confidence": any_high,
                "max_confidence": max_conf,
            },
        },
        {
            "step": "map_candidate_decision",
            "detail": {"output_decision": out_decision, "rule": rule},
        },
        {
            "step": "bind_evidence",
            "detail": {
                "bound_object_ids": list(bound_ids),
                "objects_found": sum(1 for o in obj_evidence["objects"] if o.get("found")),
                "bbox_count": len(obj_evidence["bboxes"]),
                "class_state": obj_evidence["class_state"],
            },
        },
        {
            "step": "shadow_confirmed_guard",
            "detail": {"confirmed": False, "shadow_only": True, "verification_required": True},
        },
    ]

    return {
        "risk_type": risk_type,
        "decision": out_decision,
        "gate_decision": gate_decision,
        "original_decision": _safe_decision_label(gate_candidate.get("original_decision")),
        "gate_reason": _json_safe(gate_candidate.get("reason")),
        "reasons": reasons,
        "bound_object_ids": bound_ids,
        "confidences": confidences,
        "max_confidence": max_conf,
        "any_high_confidence": any_high,
        "confidence_support": str(gate_candidate.get("confidence_support") or ""),
        "confidence_threshold": _json_safe(gate_candidate.get("confidence_threshold")),
        "low_confidence_only": gate_candidate.get("low_confidence_only") is True,
        "needs_human_review": out_decision == CANDIDATE_HUMAN,
        "verification_required": True,
        "tier_hint": str(
            gate_candidate.get("tier_hint") or ("tier2" if out_decision == CANDIDATE_AUTO else "tier3")
        ),
        "a4_status": str(gate_candidate.get("a4_status") or ""),
        "gateway_reasons": _str_list(gate_candidate.get("gateway_reasons")),
        "confidence_records": _json_safe(gate_candidate.get("confidence_records"))
        if isinstance(gate_candidate.get("confidence_records"), (list, tuple))
        else [],
        "evidence": evidence,
        "audit": candidate_audit,
        "confirmed": False,
    }


# --------------------------------------------------------------------------- #
# 输出构造
# --------------------------------------------------------------------------- #
def _empty_summary() -> Dict[str, Any]:
    return {
        "candidates_total": 0,
        "auto_candidates": 0,
        "human_review_candidates": 0,
        "by_decision": {CANDIDATE_AUTO: 0, CANDIDATE_HUMAN: 0},
        "by_gate_decision": {},
        "abstention_classes_total": 0,
        "frame_decision": FRAME_HUMAN_REVIEW_REQUIRED,
        "human_review_required": True,
        "confirmed_findings": 0,
    }


def _fail_closed_output(
    error_code: str,
    error_message: str,
    *,
    frame_meta: Any,
    audit_trail: Sequence[Mapping[str, Any]],
    error_type: Optional[str] = None,
) -> Dict[str, Any]:
    """fail-closed 统一出口：human_review_required + error + abstention class。"""
    trail: List[Dict[str, Any]] = [dict(step) for step in audit_trail]
    trail.append({
        "step": "fail_closed",
        "status": "fail_closed",
        "detail": {"error_code": error_code, "error_type": error_type or error_code},
    })
    trail.append({
        "step": "shadow_invariants",
        "status": "ok",
        "detail": {
            "shadow_only": True,
            "confirmed_findings": 0,
            "auto_confirm_allowed": False,
            "confirmed_emitted": False,
        },
    })
    summary = _empty_summary()
    summary["abstention_classes_total"] = 1
    return {
        "schema": SHADOW_SCHEMA,
        "version": SHADOW_VERSION,
        "schema_version": SHADOW_VERSION,
        "mode": MODE,
        "shadow_only": True,
        "auto_confirm_allowed": False,
        "confirmed_findings": 0,
        "confirmed": False,
        "confirmed_emitted": False,
        "frame_decision": FRAME_HUMAN_REVIEW_REQUIRED,
        "human_review_required": True,
        "candidates": [],
        "abstention_classes": [error_code],
        "frame_reasons": [error_code],
        "summary": summary,
        "source_decisions": {
            "gate_schema": None,
            "gate_frame_decision": None,
            "gate_frame_reasons": [],
            "gate_human_review_required": True,
            "gateway_enabled": None,
            "gateway_decision_original": None,
            "guard_status": None,
            "guard_needs_human_review": None,
            "guard_violations": [],
            "min_candidate_confidence": None,
            "gate_notes": [],
            "gate_invariants": {},
            "fail_closed": True,
            "error_code": error_code,
        },
        "frame_meta": _sanitize_meta(frame_meta),
        "audit_trail": trail,
        "error": {
            "code": error_code,
            "type": error_type or error_code,
            "message": str(error_message)[:300],
        },
        "fail_closed": True,
    }


# --------------------------------------------------------------------------- #
# 主入口
# --------------------------------------------------------------------------- #
def run_autonomous_risk_shadow(
    guard_result: Any,
    gateway_result: Any = None,
    *,
    min_candidate_confidence: float = 0.7,
    frame_meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """运行一次自主风险影子编排（纯函数、shadow-only、零 API、绝不确认）。

    参数
    ----
    guard_result : 现有 facts_v2_guard 的结果（Mapping）；原对象不会被修改。
    gateway_result : 现有 fact_candidate_gateway 的结果（Mapping 或 None）。
    min_candidate_confidence : 传给 abstention_confidence_gate 的候选置信阈值。
    frame_meta : 可选帧级元数据（纯审计用，深拷贝并过滤禁止/敏感键）。

    返回
    ----
    新 dict：schema/version、frame_decision、candidates、human_review_required、
    abstention_classes、confirmed_findings=0、auto_confirm_allowed=False、
    audit_trail、source_decisions、frame_meta、error 等。
    """
    trail: List[Dict[str, Any]] = [{
        "step": "receive_inputs",
        "status": "ok",
        "detail": {
            "guard_type": type(guard_result).__name__,
            "gateway_type": type(gateway_result).__name__,
            "has_frame_meta": frame_meta is not None,
        },
    }]

    # --- 1) 入参形状校验：非 mapping 一律 fail-closed（不调用 gate） -----------
    if not isinstance(guard_result, Mapping):
        trail.append({
            "step": "validate_inputs",
            "status": "failed",
            "detail": {"reason": "guard_result must be a mapping"},
        })
        return _fail_closed_output(
            "malformed_guard_input",
            "guard_result must be a mapping",
            frame_meta=frame_meta,
            audit_trail=trail,
            error_type="MalformedInput",
        )
    if gateway_result is not None and not isinstance(gateway_result, Mapping):
        trail.append({
            "step": "validate_inputs",
            "status": "failed",
            "detail": {"reason": "gateway_result must be a mapping or None"},
        })
        return _fail_closed_output(
            "malformed_gateway_input",
            "gateway_result must be a mapping or None",
            frame_meta=frame_meta,
            audit_trail=trail,
            error_type="MalformedInput",
        )

    # --- 2) 深拷贝工作副本（不修改入参；gate 也只看到副本） -------------------
    try:
        guard_copy = copy.deepcopy(guard_result)
        gateway_copy = copy.deepcopy(gateway_result) if gateway_result is not None else None
    except Exception as exc:  # noqa: BLE001 - fail-closed 边界
        trail.append({
            "step": "validate_inputs",
            "status": "failed",
            "detail": {"reason": "inputs could not be deep-copied"},
        })
        return _fail_closed_output(
            "input_copy_error",
            f"{type(exc).__name__}: {exc}",
            frame_meta=frame_meta,
            audit_trail=trail,
            error_type=type(exc).__name__,
        )
    trail.append({
        "step": "validate_inputs",
        "status": "ok",
        "detail": {
            "summary": "inputs validated as mappings; working copies are deep copies",
            "guard_copied": True,
            "gateway_copied": gateway_copy is not None,
        },
    })

    # --- 3) 阈值校验（gate 同样校验；这里提前给出明确 fail-closed 码） ---------
    if not _is_valid_threshold(min_candidate_confidence):
        trail.append({
            "step": "validate_threshold",
            "status": "failed",
            "detail": {"reason": "min_candidate_confidence must be a finite number in [0, 1]"},
        })
        return _fail_closed_output(
            "invalid_min_candidate_confidence",
            "min_candidate_confidence must be a finite number in [0, 1]",
            frame_meta=frame_meta,
            audit_trail=trail,
            error_type="InvalidThreshold",
        )
    threshold = float(min_candidate_confidence)

    # --- 4) 调用现有置信门（唯一外部组件调用；其余不调用） --------------------
    try:
        gate_out = abstention_confidence_gate.apply_confidence_and_abstention(
            guard_copy, gateway_copy, min_candidate_confidence=threshold
        )
        if not isinstance(gate_out, Mapping):
            raise TypeError("abstention_confidence_gate returned a non-mapping")
        gate_frame = str(gate_out.get("frame_decision") or "")
        gate_candidates_raw = gate_out.get("candidates")
        if gate_frame not in _KNOWN_GATE_FRAMES:
            raise ValueError(f"unrecognized gate frame_decision: {gate_frame!r}")
        if not isinstance(gate_candidates_raw, (list, tuple)):
            raise TypeError("gate candidates must be a list/tuple")
        gate_confirmed = gate_out.get("confirmed_findings")
        if gate_confirmed not in (0, None):
            raise ValueError("gate reported non-zero confirmed_findings")
        gate_abstention = _dedupe_str(_str_list(gate_out.get("abstention_classes")))
    except Exception as exc:  # noqa: BLE001 - gate 任何异常都 fail-closed
        trail.append({
            "step": "confidence_and_abstention_gate",
            "status": "exception",
            "detail": {"error_type": type(exc).__name__, "message": str(exc)[:200]},
        })
        return _fail_closed_output(
            "gate_exception",
            f"{type(exc).__name__}: {exc}",
            frame_meta=frame_meta,
            audit_trail=trail,
            error_type=type(exc).__name__,
        )

    trail.append({
        "step": "confidence_and_abstention_gate",
        "status": "ok",
        "detail": {
            "gate_schema": str(gate_out.get("schema") or ""),
            "gate_frame_decision": gate_frame,
            "gate_candidates_total": len(gate_candidates_raw),
            "gate_abstention_classes": list(gate_abstention),
            "min_candidate_confidence": threshold,
        },
    })

    # --- 5) 候选投影 + 证据槽 + 帧级路由（内部任何异常 -> fail-closed） --------
    try:
        candidates: List[Dict[str, Any]] = []
        for idx, gate_candidate in enumerate(gate_candidates_raw):
            if not isinstance(gate_candidate, Mapping):
                trail.append({
                    "step": "map_candidates",
                    "status": "failed",
                    "detail": {"reason": f"gate candidate #{idx} is not a mapping"},
                })
                return _fail_closed_output(
                    "malformed_gate_candidate",
                    f"gate candidate #{idx} is not a mapping",
                    frame_meta=frame_meta,
                    audit_trail=trail,
                    error_type="MalformedGateOutput",
                )
            candidates.append(_project_candidate(gate_candidate, gate_out, guard_copy))

        any_human_cand = any(c["decision"] == CANDIDATE_HUMAN for c in candidates)
        any_auto_cand = any(c["decision"] == CANDIDATE_AUTO for c in candidates)
        gate_human = gate_out.get("human_review_required") is True

        abstention = list(gate_abstention)
        if not abstention and gate_frame in _GATE_FAIL_CLOSED_FRAMES and (
            not candidates or gate_frame in (_GATE_F_ABSTAIN, _GATE_F_GUARD_FLAGGED)
        ):
            abstention = [f"gate_fail_closed:{gate_frame}"]

        # 帧级优先级（见模块 docstring）；不一致状态 fail-closed 到 human。
        if any_human_cand:
            frame_decision = FRAME_HUMAN_REVIEW_REQUIRED
            frame_rule = "any human_review_required candidate wins"
        elif gate_frame in _GATE_FAIL_CLOSED_FRAMES:
            frame_decision = FRAME_HUMAN_REVIEW_REQUIRED
            frame_rule = f"gate fail-closed frame: {gate_frame}"
        elif not candidates and (gate_frame == _GATE_F_ABSTENTION or abstention):
            frame_decision = FRAME_NO_CANDIDATE_WITH_ABSTENTION
            frame_rule = "no candidates + gate abstention classes -> no_candidate_with_abstention"
        elif (any_auto_cand and not any_human_cand
              and gate_frame == _GATE_F_REENTRY):
            frame_decision = FRAME_AUTO_CANDIDATE
            frame_rule = "all candidates auto_candidate and gate frame rule_reentry_required"
        elif not candidates and gate_frame == _GATE_F_NO_CANDIDATE and not gate_human and not abstention:
            frame_decision = FRAME_NO_CANDIDATE
            frame_rule = "clean gate no_candidate without abstention"
        else:
            frame_decision = FRAME_HUMAN_REVIEW_REQUIRED
            frame_rule = "inconsistent/unrecognized gate state -> fail-closed human_review_required"

        if gate_human and frame_decision in (FRAME_AUTO_CANDIDATE, FRAME_NO_CANDIDATE):
            frame_decision = FRAME_HUMAN_REVIEW_REQUIRED
            frame_rule = "gate human_review_required=True overrides auto/no_candidate"

        human_required = frame_decision in (
            FRAME_HUMAN_REVIEW_REQUIRED,
            FRAME_NO_CANDIDATE_WITH_ABSTENTION,
        ) or gate_human

        n_auto = sum(1 for c in candidates if c["decision"] == CANDIDATE_AUTO)
        n_human = sum(1 for c in candidates if c["decision"] == CANDIDATE_HUMAN)

        gate_frame_reasons = _str_list(gate_out.get("frame_reasons"))
        if frame_decision == FRAME_HUMAN_REVIEW_REQUIRED:
            frame_reasons = _dedupe_str(
                gate_frame_reasons
                + [r for c in candidates if c["decision"] == CANDIDATE_HUMAN for r in c["reasons"]]
                + ([f"gate_frame_fail_closed:{gate_frame}"]
                   if gate_frame in _GATE_FAIL_CLOSED_FRAMES and not any_human_cand else [])
                + (["shadow_fail_closed_inconsistent_state"]
                   if not candidates and gate_frame not in _GATE_FAIL_CLOSED_FRAMES else [])
            )
            if not frame_reasons:
                frame_reasons = ["shadow_human_review_required"]
        elif frame_decision == FRAME_NO_CANDIDATE_WITH_ABSTENTION:
            frame_reasons = _dedupe_str(
                gate_frame_reasons + [f"abstention:{name}" for name in abstention]
            )
            if not frame_reasons:
                frame_reasons = ["shadow_abstention_without_candidates"]
        elif frame_decision == FRAME_AUTO_CANDIDATE:
            frame_reasons = _dedupe_str(
                gate_frame_reasons + ["shadow_auto_candidate_only_not_confirmed"]
            )
        else:
            frame_reasons = list(gate_frame_reasons)

        summary = {
            "candidates_total": len(candidates),
            "auto_candidates": n_auto,
            "human_review_candidates": n_human,
            "by_decision": {CANDIDATE_AUTO: n_auto, CANDIDATE_HUMAN: n_human},
            "by_gate_decision": _count_by([c["gate_decision"] for c in candidates]),
            "abstention_classes_total": len(abstention),
            "frame_decision": frame_decision,
            "human_review_required": human_required,
            "confirmed_findings": 0,
        }

        gate_invariants = gate_out.get("invariants")
        gate_invariants = (
            {str(k): _json_safe(v) for k, v in gate_invariants.items()}
            if isinstance(gate_invariants, Mapping) else {}
        )
        source_decisions: Dict[str, Any] = {
            "gate_schema": str(gate_out.get("schema") or ""),
            "gate_frame_decision": gate_frame,
            "gate_frame_reasons": list(gate_frame_reasons),
            "gate_human_review_required": gate_human,
            "gateway_enabled": gate_out.get("gateway_enabled") is True,
            "gateway_decision_original": _json_safe(gate_out.get("gateway_decision_original")),
            "guard_status": str(gate_out.get("guard_status") or ""),
            "guard_needs_human_review": gate_out.get("guard_needs_human_review") is True,
            "guard_violations": _str_list(gate_out.get("guard_violations")),
            "min_candidate_confidence": threshold,
            "gate_notes": _str_list(gate_out.get("notes")),
            "gate_invariants": gate_invariants,
            "fail_closed": False,
        }

        trail.append({
            "step": "map_candidates",
            "status": "ok",
            "detail": {
                "candidates_total": len(candidates),
                "auto_candidates": n_auto,
                "human_review_candidates": n_human,
                "policy": _DECISION_POLICY,
            },
        })
        trail.append({
            "step": "resolve_frame_decision",
            "status": "ok",
            "detail": {
                "frame_decision": frame_decision,
                "rule": frame_rule,
                "precedence": _PRECEDENCE,
                "abstention_classes": list(abstention),
                "human_review_required": human_required,
            },
        })

        # 输出前自检：任何不变式破坏 -> fail-closed（不返回可疑结果）
        invariants_ok = (
            frame_decision in FRAME_DECISIONS
            and all(c["confirmed"] is False for c in candidates)
            and all(c["decision"] in CANDIDATE_DECISIONS for c in candidates)
            and not (n_auto > 0 and n_human > 0 and frame_decision != FRAME_HUMAN_REVIEW_REQUIRED)
        )
        if not invariants_ok:
            trail.append({
                "step": "shadow_invariants",
                "status": "failed",
                "detail": "shadow output invariant violated",
            })
            return _fail_closed_output(
                "shadow_invariant_violation",
                "shadow output invariant violated",
                frame_meta=frame_meta,
                audit_trail=trail,
                error_type="InvariantError",
            )

        trail.append({
            "step": "shadow_invariants",
            "status": "ok",
            "detail": {
                "shadow_only": True,
                "confirmed_findings": 0,
                "auto_confirm_allowed": False,
                "confirmed_emitted": False,
                "all_candidates_confirmed_false": True,
                "all_candidate_decisions_allowed": True,
                "frame_decision_allowed": True,
            },
        })
    except Exception as exc:  # noqa: BLE001 - 投影/路由任何异常都 fail-closed
        trail.append({
            "step": "map_candidates",
            "status": "exception",
            "detail": {"error_type": type(exc).__name__, "message": str(exc)[:200]},
        })
        return _fail_closed_output(
            "shadow_processing_exception",
            f"{type(exc).__name__}: {exc}",
            frame_meta=frame_meta,
            audit_trail=trail,
            error_type=type(exc).__name__,
        )

    return {
        "schema": SHADOW_SCHEMA,
        "version": SHADOW_VERSION,
        "schema_version": SHADOW_VERSION,
        "mode": MODE,
        "shadow_only": True,
        "auto_confirm_allowed": False,
        "confirmed_findings": 0,
        "confirmed": False,
        "confirmed_emitted": False,
        "frame_decision": frame_decision,
        "human_review_required": human_required,
        "candidates": candidates,
        "abstention_classes": abstention,
        "frame_reasons": frame_reasons,
        "summary": summary,
        "source_decisions": source_decisions,
        "frame_meta": _sanitize_meta(frame_meta),
        "audit_trail": trail,
        "error": None,
        "fail_closed": False,
    }


__all__ = [
    "SHADOW_SCHEMA",
    "SHADOW_VERSION",
    "SCHEMA",
    "VERSION",
    "MODE",
    "FRAME_AUTO_CANDIDATE",
    "FRAME_HUMAN_REVIEW_REQUIRED",
    "FRAME_NO_CANDIDATE_WITH_ABSTENTION",
    "FRAME_NO_CANDIDATE",
    "FRAME_DECISIONS",
    "CANDIDATE_AUTO",
    "CANDIDATE_HUMAN",
    "run_autonomous_risk_shadow",
]

"""A2 主动取证 facts → 确定性 risk_rules 规则重入 evaluator（严格 shadow 原型，默认 off）。

用途：作为 ``active_evidence.run_active_evidence(..., evaluator=...)`` 的 evaluator，
把 active_evidence 产出的 facts_patch（``facts`` 或 ``observed`` 形态）安全映射为
risk_rules 事实，交给现有确定性 ``evaluate_risk``，仅当规则本身产出合格 RR-* 结论时
才返回 ``rule_authoritative=True`` + ``result``，由 active_evidence.apply_rule_reentry
写回 finding 副本；本模块不写 finding、不新增 finding、不调模型/API。

信任模型（关键）：
- facts_patch 是 active_evidence 里的 LLM 观察；本模块只接受带
  ``source="active_evidence"`` 及匹配 ``finding_ref`` 的封装，但**不把 A2 当可信预检**：
  - 通用规则事实里所有行的 ``source`` 一律中和为 ``active_evidence``，
    ``check_type`` 一律中和为 ``a2_visible_observation``（risk_rules 的
    label/reagent/ppe/package/container 专用预检信任门不会为它放行）；
  - 通用事实禁止注入场景/身份/距离/登记表上下文（items、inventory、ocr、relations、
    distances、chemical_equalities、zones、scene_description 等）——这些只能来自
    finding.rule_facts 或调用方显式传入的 base_facts；
  - compact reagent 事实只能生成 untrusted reagent_check：规则至多给 uncertain，
    本模块不采纳（不把"通用 VLM 看到标签模糊"升级成 confirmed）；
  - compact spill 事实只映射正向观察；液体缺 bounded/reflection_only 只能 uncertain；
    障碍物需 base_facts 中独立的场景/物品上下文交叉印证，A2 自己的 evidence 不能自证。

权威门（全部通过才 rule_authoritative=True）：
1. finding 的 rule_id 是 RULE_CARDS 中的 RR-* 且 risk_type 一致；
2. 规则候选与 finding 同 risk_type 且同 rule_id（apply_rule_reentry 不改 rule_id，
   跨规则结论不能借用旧 rule_id 写回）；
3. 候选：status ∈ {confirmed, warning}、severity ∈ {low, medium, high}、confidence∈[0,1]、
   confirmed 且 confidence>=0.7、evidence 非空、evidence_chain 非空且全为对象、
   rule_id 在 RULE_CARDS 且 risk_type 一致；
4. 归因：merged(base+A2 facts) 的候选必须严格强于 base_facts 单独跑出的同规则候选，
   避免把 base 既有结论算作 A2 证据的功劳；
5. 只升不降：候选在 status/severity/confidence 上不得弱于原 finding，且至少一项严格更强。
   更弱/相同 → 不采纳（降级纠偏不属本原型，仍由既有证据规则/仲裁/人审处理）。

Fail-closed：空/非映射/未知字段/禁止结论字段/缺 confidence/非法枚举/内部或与 base 冲突/
缺 item 或歧义 item/untrusted/规则异常/规则返回非列表/候选畸形/非法字段 → 抛错或返回
``rule_authoritative=False``，fallback 映射不含 ``result`` 及顶层 status/severity/confidence。

本模块默认 off、未被任何现有 pipeline/config 引用；只有显式传入 evaluator 才生效。
纯读：不修改 finding / facts_patch / base_facts，不写文件，不调用网络。
"""
from __future__ import annotations

import copy
import hashlib
import math
import re
from collections.abc import Mapping
from typing import Any, Callable, Dict, List, Optional, Tuple

from risk_rules import MIN_FACT_CONFIDENCE, RULE_CARDS, evaluate_risk

MODE = "shadow_only"
DEFAULT_ENABLED = False
SOURCE_TAG = "active_evidence"
EVALUATOR_SOURCE = "active_evidence:rule_evaluator"
A2_CHECK_TYPE = "a2_visible_observation"

_RR_RE = re.compile(r"^RR-[A-Z0-9][A-Z0-9-]*$")
_ADOPTABLE = {"confirmed", "warning"}
_VALID_SEVERITIES = {"low", "medium", "high"}
_STATUS_RANK = {"rejected": 0, "candidate": 1, "analyzed": 1, "uncertain": 1, "warning": 2, "confirmed": 3}
_BASE_STATUSES = set(_STATUS_RANK)
_SEVERITY_RANK = {"uncertain": 0, "low": 1, "medium": 2, "high": 3}
_EPS = 1e-9

#: 规则事实里绝不允许由 A2 patch 携带的结论/仲裁字段（facts 内任意层级）。
_FORBIDDEN_NESTED = {
    "status", "severity", "risk_type", "rule_id", "rule_ids", "matched_rule_ids", "verdict",
    "evidence_chain", "recommendation", "needs_human_review", "arbitration", "review_verdict",
    "rule_status", "applied", "rule_authoritative", "finding", "findings", "result", "reentry",
}
#: A2 patch 允许观测的通用 risk_rules 事实（仅检查/观察类，不含上下文与身份类）。
_GENERIC_KEYS_RAW = {
    "spills", "obstructions", "reagent_checks", "reagent_prechecks", "reagent_precheck",
    "ppe_checks", "ppe_precheck", "package_checks", "container_checks",
}
_PRE_KEYS = {"ppe_precheck": ("ppe_checks", "people"), "reagent_precheck": ("reagent_prechecks", "containers")}
_CANONICAL = {
    "spills": "spills", "obstructions": "obstructions", "reagent_checks": "reagent_checks",
    "reagent_prechecks": "reagent_prechecks", "reagent_precheck": "reagent_prechecks",
    "ppe_checks": "ppe_checks", "ppe_precheck": "ppe_checks",
    "package_checks": "package_checks", "container_checks": "container_checks",
}
#: 已知 risk_rules facts 键，但只能来自可信 base_facts；由 A2 patch 注入 → 明确 fail-closed。
_DISALLOWED_GENERIC_KEYS = {
    "items", "ocr", "inventory", "relations", "distances", "chemical_equalities", "zones",
    "scene_zone", "scene_description", "source_image", "reagent_rechecked",
}
#: A2 compact 字段（v2 prompt 约定）。
_COMPACT_FIELDS = {
    "label_status", "label_text", "visible_evidence", "confidence",
    "liquid_or_spill_visible", "obstruction_visible", "blocks_path",
}
_COMPACT_REAGENT_KEYS = {"label_status", "label_text", "visible_evidence", "confidence"}
_COMPACT_SPILL_KEYS = {
    "liquid_or_spill_visible", "obstruction_visible", "blocks_path", "visible_evidence", "confidence",
}
_COMPACT_GENERIC_KEYS = {"visible_evidence", "confidence"}
_ALL_KNOWN_FACT_KEYS = _GENERIC_KEYS_RAW | _DISALLOWED_GENERIC_KEYS | _COMPACT_FIELDS
_LABEL_STATUS = {
    "present": "present", "readable": "present", "clear": "present",
    "missing": "missing", "detached": "missing",
    "illegible": "illegible", "unreadable": "illegible",
    "back_or_occluded": "back_or_occluded", "back_facing": "back_or_occluded",
    "back": "back_or_occluded", "occluded": "back_or_occluded",
    "unknown": "unknown",
}
_PLACEHOLDER_LABEL_TEXT = {
    "", "无", "none", "null", "unknown", "未知", "无法辨认", "不清楚", "不清晰", "模糊", "看不清",
    "无法读取", "标签内容无法辨认", "标签模糊无法辨认", "标签内容不清晰", "标签不清晰",
    "字迹模糊", "字迹无法辨认", "不可读", "无法识别", "n/a", "na", "-", "—",
}
_VALUE_UNKNOWN = "unknown"


class _Reject(Exception):
    """内部 fail-closed 信号：携带稳定 reason_code、诊断 detail 与可选审计。"""

    def __init__(
        self,
        reason: str,
        detail: str = "",
        *,
        blocked: Optional[List[str]] = None,
        candidate: Optional[Dict[str, Any]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.detail = detail
        self.blocked = list(blocked or [reason])
        self.candidate = candidate
        self.extra = extra or {}


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _readable_text(value: Any) -> str:
    """把 A2 常见占位文本视作空；返回可读标签文字（独立于 risk_rules 私有助手）。"""
    if not isinstance(value, str):
        return ""
    text = value.strip()
    normalized = text.lower()
    if normalized in _PLACEHOLDER_LABEL_TEXT:
        return ""
    if any(cue in normalized for cue in ("无法辨认", "看不清", "不清晰", "模糊", "无法读取", "未知")):
        return ""
    return text


def _valid_confidence(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(float(value))
        and 0.0 <= float(value) <= 1.0
    )


def _find_forbidden(value: Any, path: str = "") -> str:
    if isinstance(value, Mapping):
        for key, item in value.items():
            child = f"{path}.{key}" if path else str(key)
            if str(key) in _FORBIDDEN_NESTED:
                return child
            hit = _find_forbidden(item, child)
            if hit:
                return hit
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            hit = _find_forbidden(item, f"{path}[{index}]")
            if hit:
                return hit
    return ""


def _row_id(row: Mapping[str, Any]) -> str:
    for key in ("id", "check_id"):
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _item_id(row: Mapping[str, Any], index: int) -> str:
    """与 risk_rules._item_id 同口径（不 import 私有函数）。"""
    return str(row.get("id") or row.get("item_id") or row.get("name") or f"item_{index}").strip()


def _base_items(base: Mapping[str, Any]) -> List[Tuple[str, Mapping[str, Any]]]:
    raw = base.get("items")
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise _Reject("invalid_base_facts:items_not_list", "base_facts['items'] 必须是对象列表")
    out: List[Tuple[str, Mapping[str, Any]]] = []
    for index, row in enumerate(raw):
        if not isinstance(row, Mapping):
            raise _Reject("invalid_base_facts:item_not_mapping", f"base_facts['items'][{index}] 必须是对象")
        out.append((_item_id(row, index), row))
    return out


def _base_item_ids(base: Mapping[str, Any]) -> set:
    return {item_id for item_id, _ in _base_items(base)}


def _base_state(finding: Mapping[str, Any]) -> Tuple[str, str, float]:
    """解析原 finding 的强度基线；仅用于"只升不降"门，不作为规则事实。"""
    status = _norm(finding.get("status"))
    severity = _norm(finding.get("severity")) or "uncertain"
    if status not in _BASE_STATUSES:
        raise _Reject("invalid_finding:status", f"finding.status={finding.get('status')!r} 不在已知状态集")
    if severity not in _SEVERITY_RANK:
        raise _Reject("invalid_finding:severity", f"finding.severity={finding.get('severity')!r} 非法")
    raw_conf = finding.get("confidence")
    if raw_conf is None:
        conf = 0.0
    elif _valid_confidence(raw_conf):
        conf = round(float(raw_conf), 3)
    else:
        raise _Reject("invalid_finding:confidence", f"finding.confidence={raw_conf!r} 非法")
    return status, severity, conf


def _fallback(
    reason: str,
    *,
    state: Mapping[str, Any],
    detail: str = "",
    blocked: Optional[List[str]] = None,
    candidate: Optional[Dict[str, Any]] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    audit: Dict[str, Any] = {
        "mode": MODE,
        "source": EVALUATOR_SOURCE,
        "enabled": DEFAULT_ENABLED,
        "rule_authoritative": False,
        "reason_code": reason,
        "detail": detail,
        "patch_form": state.get("patch_form", ""),
        "fact_shape": state.get("fact_shape", ""),
        "finding_rule_id": state.get("rule_id", ""),
        "base_source": state.get("base_source", ""),
        "blocked_reasons": list(blocked or [reason]),
    }
    if candidate is not None:
        audit["rule_candidate"] = copy.deepcopy(candidate)
    if state.get("facts_meta"):
        audit["facts_meta"] = copy.deepcopy(state["facts_meta"])
    if extra:
        audit.update(copy.deepcopy(extra))
    return {"rule_authoritative": False, "reason_code": reason, "audit": audit}


def _assess(row: Mapping[str, Any], risk_type: str, rule_id: str) -> Dict[str, Any]:
    """候选质量门（对齐 second_opinion_facts_bridge 的口径，且要求同 rule_id）。"""
    reasons: List[str] = []
    rid = row.get("rule_id")
    rid_ok = isinstance(rid, str) and bool(_RR_RE.match(rid.strip()))
    if not rid_ok:
        reasons.append("rule_id_not_rr")
    if not isinstance(rid, str) or rid.strip() not in RULE_CARDS:
        reasons.append("unknown_rule_id")
    elif RULE_CARDS[rid.strip()].get("risk_type") != risk_type:
        reasons.append("rule_card_risk_type_mismatch")
    if str(rid or "").strip() != rule_id:
        reasons.append("rule_id_mismatch")
    if row.get("risk_type") != risk_type:
        reasons.append("risk_type_mismatch")
    status = _norm(row.get("status"))
    severity = _norm(row.get("severity"))
    if status not in _ADOPTABLE:
        reasons.append(f"status_not_adoptable:{status or 'empty'}")
    if severity not in _VALID_SEVERITIES:
        reasons.append(f"invalid_severity:{severity or 'empty'}")
    raw_conf = row.get("confidence")
    conf_ok = _valid_confidence(raw_conf)
    conf = round(float(raw_conf), 3) if conf_ok else 0.0
    if not conf_ok:
        reasons.append("invalid_confidence")
    elif status == "confirmed" and conf < MIN_FACT_CONFIDENCE:
        reasons.append("low_confidence")
    chain = row.get("evidence_chain")
    chain_ok = isinstance(chain, list) and len(chain) > 0 and all(isinstance(e, Mapping) for e in chain)
    if not chain_ok:
        reasons.append("invalid_evidence_chain")
    evidence = row.get("evidence")
    if not isinstance(evidence, str) or not evidence.strip():
        reasons.append("empty_evidence")
    summary = {
        "rule_id": str(rid or ""),
        "risk_type": str(row.get("risk_type") or ""),
        "status": status,
        "severity": severity,
        "confidence": conf if conf_ok else raw_conf,
        "evidence": str(evidence or "")[:200],
        "evidence_chain_len": len(chain) if isinstance(chain, list) else 0,
        "reasons": list(reasons),
    }
    return {
        "ok": not reasons,
        "reasons": reasons,
        "status": status,
        "severity": severity,
        "confidence": conf,
        "strength": (_STATUS_RANK.get(status, 0), _SEVERITY_RANK.get(severity, 0), conf),
        "row": dict(row),
        "summary": summary,
    }


def _call_rule_engine(rule_evaluator: Callable[[Mapping[str, Any]], Any], facts: Mapping[str, Any], stage: str) -> List[Any]:
    try:
        raw = rule_evaluator(copy.deepcopy(facts))
    except Exception as exc:  # noqa: BLE001 - 任何规则异常都 fail-closed
        raise _Reject(
            "rule_eval_error",
            f"rule evaluator 在 {stage} 阶段抛 {type(exc).__name__}: {str(exc)[:180]}",
            extra={"rule_stage": stage},
        )
    if not isinstance(raw, (list, tuple)):
        raise _Reject(
            "invalid_rule_output",
            f"rule evaluator 在 {stage} 阶段返回 {type(raw).__name__}，需要 list/tuple",
            extra={"rule_stage": stage},
        )
    return list(raw)


def _select_adoptable(raw_list: List[Any], risk_type: str, rule_id: str) -> Dict[str, Any]:
    same_rt = [r for r in raw_list if isinstance(r, Mapping) and r.get("risk_type") == risk_type]
    if not same_rt:
        raise _Reject("no_rule_candidate", f"重入未返回 risk_type={risk_type!r} 的规则候选")
    matching = [r for r in same_rt if str(r.get("rule_id") or "").strip() == rule_id]
    if not matching:
        valid_other = [
            r for r in same_rt
            if isinstance(r.get("rule_id"), str) and _RR_RE.match(r["rule_id"].strip())
            and r["rule_id"].strip() in RULE_CARDS
            and RULE_CARDS[r["rule_id"].strip()].get("risk_type") == risk_type
        ]
        if valid_other:
            other_id = str(valid_other[0].get("rule_id")).strip()
            raise _Reject(
                f"rule_id_mismatch:{other_id}",
                f"规则只给出 {other_id}，与原 finding.rule_id={rule_id} 不同；不跨规则写回",
                extra={"returned_rule_ids": sorted({str(r.get("rule_id") or "") for r in same_rt})},
            )
        a = _assess(same_rt[0], risk_type, rule_id)
        bad = [r for r in a["reasons"] if r != "rule_id_mismatch"] or a["reasons"]
        raise _Reject(f"rule_candidate_invalid:{bad[0]}", "；".join(a["reasons"]), candidate=a["summary"],
                      blocked=[f"rule_candidate_invalid:{r}" for r in bad])
    assessed = [_assess(r, risk_type, rule_id) for r in matching]
    valid = [a for a in assessed if a["ok"]]
    if not valid:
        ordered = sorted(assessed, key=lambda a: (len(a["reasons"]), [-x for x in a["strength"]]))
        best = ordered[0]
        reasons = best["reasons"]
        status_reasons = [r for r in reasons if r.startswith("status_not_adoptable:")]
        if status_reasons:
            code = "rule_candidate_not_adoptable:" + status_reasons[0].split(":", 1)[1]
        else:
            code = "rule_candidate_invalid:" + reasons[0]
        raise _Reject(code, "；".join(reasons), candidate=best["summary"], blocked=[f"rule_candidate_invalid:{r}" for r in reasons])
    best = max(valid, key=lambda a: (a["strength"], len(a["row"].get("evidence_chain") or [])))
    return best


def _evaluate_generic(
    facts: Mapping[str, Any], base: Mapping[str, Any], state: Dict[str, Any], rule_evaluator: Callable[[Mapping[str, Any]], Any],
) -> Mapping[str, Any]:
    bad_keys = sorted(k for k in facts if k in _DISALLOWED_GENERIC_KEYS)
    if bad_keys:
        raise _Reject(
            f"disallowed_generic_field:{bad_keys[0]}",
            "A2 patch 不能注入场景/身份/距离/登记表上下文；这些只能来自 base_facts（finding.rule_facts 或显式上下文）",
            blocked=[f"disallowed_generic_field:{k}" for k in bad_keys],
        )
    per_key: Dict[str, List[Any]] = {}
    for key, raw in facts.items():
        if key in _PRE_KEYS:
            canon, inner = _PRE_KEYS[key]
            if isinstance(raw, Mapping):
                extra = [k for k in raw if k != inner]
                if extra:
                    raise _Reject(f"invalid_field:{key}.{extra[0]}", f"{key} 只允许 {inner} 列表")
                raw = raw.get(inner)
            if not isinstance(raw, list):
                raise _Reject(f"invalid_type:{key}", f"{key} 必须是对象列表或 {{{inner!r}: [...]}}")
        else:
            canon = _CANONICAL[key]
            if not isinstance(raw, list):
                raise _Reject(f"invalid_type:{key}", f"{key} 必须是对象列表")
        per_key.setdefault(canon, []).extend(raw)

    # 只有 reagent 检查行需要校验 item 引用；其它通用事实不在这里提前校验 base.items，
    # 让 rules 引擎在 merged 阶段自行拒绝畸形 base facts（fail-closed 为 rule_eval_error）。
    needs_item_ids = any(canon in ("reagent_checks", "reagent_prechecks") for canon in per_key)
    item_ids = _base_item_ids(base) if needs_item_ids else set()
    additions: Dict[str, List[Dict[str, Any]]] = {}
    for canon in sorted(per_key):
        rows_in = per_key[canon]
        if not rows_in:
            continue
        base_rows_raw = base.get(canon)
        if base_rows_raw is not None and not isinstance(base_rows_raw, list):
            raise _Reject(f"invalid_base_facts:{canon}_not_list", f"base_facts[{canon!r}] 必须是对象列表")
        base_rows: List[Any] = list(base_rows_raw or [])
        if canon == "ppe_checks":
            raw_pre = base.get("ppe_precheck")
            if isinstance(raw_pre, Mapping):
                raw_pre = raw_pre.get("people")
            if isinstance(raw_pre, list):
                base_rows.extend(raw_pre)
        if canon == "reagent_prechecks":
            raw_pre = base.get("reagent_precheck")
            if isinstance(raw_pre, Mapping):
                raw_pre = raw_pre.get("containers")
            if isinstance(raw_pre, list):
                base_rows.extend(raw_pre)
        base_ids: Dict[str, List[Mapping[str, Any]]] = {}
        for b in base_rows:
            if isinstance(b, Mapping):
                bid = _row_id(b)
                if bid:
                    base_ids.setdefault(bid, []).append(b)
        seen_here: Dict[str, Dict[str, Any]] = {}
        keep: List[Dict[str, Any]] = []
        for index, raw_row in enumerate(rows_in):
            if not isinstance(raw_row, Mapping):
                raise _Reject(f"invalid_type:{canon}[{index}]", f"{canon}[{index}] 必须是对象")
            row = copy.deepcopy(dict(raw_row))
            rid = _row_id(row)
            if not rid:
                raise _Reject(f"missing_row_id:{canon}[{index}]", f"{canon} 行需要非空字符串 id 以便去重/冲突检查")
            row["id"] = rid
            _sanitize_row(canon, row)
            if rid in seen_here:
                if seen_here[rid] == row:
                    continue
                raise _Reject(f"conflict:patch_conflict:{canon}:{rid}", "同一 patch 内同 id 行内容冲突")
            seen_here[rid] = row
            if rid in base_ids:
                if any(b == row for b in base_ids[rid]):
                    continue  # 与 base 完全一致：dedupe，不算新事实
                raise _Reject(f"conflict:id_collision:{canon}:{rid}", "A2 patch 行 id 与 base_facts 冲突（不允许覆盖旧事实）")
            if any(b == row for b in base_rows):
                continue
            if canon in ("reagent_checks", "reagent_prechecks"):
                target = str(row.get("item_id") or row.get("container_id") or "").strip()
                if not target:
                    raise _Reject(f"missing_item_reference:{canon}:{rid}", "A2 reagent 检查行必须显式 item_id/container_id")
                if target not in item_ids:
                    raise _Reject(f"missing_item:{canon}:{target}", f"reagent 检查引用的 item {target!r} 不在 base_facts.items")
            keep.append(row)
        if keep:
            additions[canon] = keep
    if not additions:
        raise _Reject("no_new_facts", "A2 通用事实与 base_facts 全部重复/为空，不把旧事实当新证据")
    merged = _append_rows(base, additions)
    state["facts_meta"] = {
        "generic_keys": sorted(additions),
        "patched_row_ids": [f"{c}:{r['id']}" for c in sorted(additions) for r in additions[c]],
        "provenance_neutralized": True,
        "check_type": A2_CHECK_TYPE,
    }
    return _run_and_adopt(merged, base, state, rule_evaluator)


def _sanitize_row(canon: str, row: Dict[str, Any]) -> None:
    """中和 A2 行自称的来源/预检类型，防止绕过 risk_rules 的专用预检信任门。"""
    row["source"] = SOURCE_TAG
    for key in ("evidence_source", "identity_source", "label_check_source", "reagent_check_source"):
        if key in row:
            row[key] = SOURCE_TAG
    if canon in ("spills", "obstructions"):
        # 纯观察行不改写字段集（避免与 base 既有观察行 dedupe 时产生伪差异）；若自称预检类型则中和。
        for key in ("check_type", "label_check_type", "reagent_check_type"):
            if key in row:
                row[key] = A2_CHECK_TYPE
    else:
        # 检查行必须显式带非专用 check_type：risk_rules._link_reagent_checks 会把
        # 缺失的 check_type 默认成 "label"，从而被 _precheck_trusted 误判为专用预检。
        row["check_type"] = A2_CHECK_TYPE
        for key in ("label_check_type", "reagent_check_type"):
            if key in row:
                row[key] = A2_CHECK_TYPE
    for key in ("identity_verified", "hazard_verified", "trusted"):
        if key in row:
            row[key] = False


def _append_rows(base: Mapping[str, Any], additions: Mapping[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    merged = copy.deepcopy(dict(base))
    for canon, rows in additions.items():
        existing = merged.get(canon)
        if existing is None:
            merged[canon] = copy.deepcopy(rows)
        elif isinstance(existing, list):
            merged[canon] = copy.deepcopy(existing) + copy.deepcopy(rows)
        else:
            raise _Reject(f"invalid_base_facts:{canon}_not_list", f"base_facts[{canon!r}] 必须是对象列表")
    return merged


def _resolve_target_item(base: Mapping[str, Any], finding: Mapping[str, Any], item_id: Optional[str]) -> str:
    items = _base_items(base)
    explicit: List[Tuple[str, str]] = []
    if isinstance(item_id, str) and item_id.strip():
        explicit.append(("item_id", item_id.strip()))
    elif item_id is not None:
        raise _Reject("invalid_item_id", "item_id 参数必须是非空字符串")
    for key in ("target_item_id", "item_id", "container_id"):
        value = finding.get(key)
        if isinstance(value, str) and value.strip():
            explicit.append((f"finding.{key}", value.strip()))
    for name, hint in explicit:
        for target_id, row in items:
            if hint in {target_id, str(row.get("id") or "").strip(), str(row.get("item_id") or "").strip(), str(row.get("name") or "").strip()}:
                return target_id
        raise _Reject(f"missing_item:{name}={hint}", f"指定的目标容器 {hint!r} 不在 base_facts.items")
    soft = finding.get("instance_id")
    if isinstance(soft, str) and soft.strip():
        for target_id, row in items:
            if soft.strip() in {target_id, str(row.get("id") or "").strip(), str(row.get("item_id") or "").strip()}:
                return target_id
    if len(items) == 1:
        return items[0][0]
    if not items:
        raise _Reject("missing_item:no_items", "compact reagent facts 需要 base_facts.items 中有目标容器；A2 不凭空造 item")
    raise _Reject("ambiguous_target_item", f"base_facts 有 {len(items)} 个 item，需显式 item_id/finding.target_item_id 指定目标")


def _base_label_conflict(base_item: Mapping[str, Any], a2_status: str, a2_text: str) -> str:
    if base_item.get("label_check_conflict") is True:
        return "label_check_conflict"
    base_status = _LABEL_STATUS.get(_norm(base_item.get("label_status")), _norm(base_item.get("label_status")))
    base_text = _readable_text(base_item.get("label_text"))
    base_positive = base_status in {"present", "readable", "clear"} or bool(base_text)
    base_negative = base_status in {"missing", "detached", "illegible", "unreadable"}
    a2_negative = a2_status in {"missing", "illegible"}
    if a2_negative and base_positive:
        return "base_label_positive"
    if a2_status == "present" and base_negative:
        return "base_label_negative"
    if a2_status == "missing" and base_item.get("ghs_visible") is True:
        return "base_ghs_visible"
    if a2_text and base_text and a2_text != base_text:
        return "label_text_mismatch"
    return ""


def _evaluate_compact_reagent(
    facts: Mapping[str, Any], finding: Mapping[str, Any], base: Mapping[str, Any],
    state: Dict[str, Any], item_id: Optional[str], rule_evaluator: Callable[[Mapping[str, Any]], Any],
) -> Mapping[str, Any]:
    extra = sorted(set(facts) - _COMPACT_REAGENT_KEYS)
    if extra:
        raise _Reject(f"invalid_field:{extra[0]}", f"reagent compact facts 不接受字段 {extra[0]!r}")
    if "label_status" not in facts:
        raise _Reject("missing_label_status", "reagent compact facts 缺 label_status")
    raw_status = facts.get("label_status")
    if not isinstance(raw_status, str):
        raise _Reject("invalid_type:label_status", "label_status 必须是字符串枚举")
    a2_status = _LABEL_STATUS.get(_norm(raw_status))
    if a2_status is None:
        raise _Reject("invalid_label_status", f"label_status={raw_status!r} 不在 A2 枚举")
    raw_text = facts.get("label_text", "")
    if not isinstance(raw_text, str):
        raise _Reject("invalid_type:label_text", "label_text 必须是字符串")
    raw_evidence = facts.get("visible_evidence")
    if not isinstance(raw_evidence, str) or not raw_evidence.strip():
        raise _Reject("missing_visible_evidence", "reagent compact facts 需要非空 visible_evidence（可见依据）")
    evidence = raw_evidence.strip()[:400]
    if "confidence" not in facts or not _valid_confidence(facts.get("confidence")):
        raise _Reject("invalid_confidence", f"confidence={facts.get('confidence')!r} 必须是 [0,1] 有限数值")
    conf = round(float(facts["confidence"]), 3)
    a2_text = _readable_text(raw_text.strip()[:160])
    if a2_status in {"missing", "illegible"} and a2_text:
        raise _Reject("conflict:label_status_vs_label_text", f"label_status={a2_status} 与可读 label_text 冲突")
    if a2_status == "unknown":
        raise _Reject("label_status_unknown", "A2 标签状态为 unknown，不能作为正面或负面事实")
    target_id = _resolve_target_item(base, finding, item_id)
    target_item = next(row for tid, row in _base_items(base) if tid == target_id)
    # 先判与 base 既有标签事实的冲突，再处理「present 无正面违规」；
    # 否则 A2 报 present 会掩盖 base 明确 missing / 标签文本不一致等冲突。
    why = _base_label_conflict(target_item, a2_status, a2_text)
    if why:
        raise _Reject(f"conflict_with_base_facts:{why}", f"A2 标签观察与 base_facts 目标容器既有标签事实冲突：{why}")
    if a2_status == "present":
        raise _Reject("label_status_present_no_violation", "A2 报告标签可读；标签规则无正面 RR 候选可权威采纳（不据此降级）")
    digest = hashlib.sha1(f"{state['rule_id']}|{target_id}|{a2_status}".encode("utf-8")).hexdigest()[:10]
    row: Dict[str, Any] = {
        "id": f"ae_label_{digest}",
        "item_id": target_id,
        "label_status": a2_status,
        # A2 只看裁剪图、未做全可见面+OCR 的完整标签检查：不得声明 complete。
        "label_check_complete": False,
        "confidence": conf,
        "evidence": evidence,
        "source": SOURCE_TAG,
        "check_type": A2_CHECK_TYPE,
    }
    if a2_text:
        row["label_text"] = a2_text[:120]
    raw_existing = base.get("reagent_checks")
    if raw_existing is not None and not isinstance(raw_existing, list):
        raise _Reject("invalid_base_facts:reagent_checks_not_list", "base_facts['reagent_checks'] 必须是对象列表")
    existing = list(raw_existing or [])
    # 与 base 中任何既有 reagent 检查行 id 冲突时 fail-closed（不覆盖）。
    base_check_rows: List[Mapping[str, Any]] = [b for b in existing if isinstance(b, Mapping)]
    raw_pre = base.get("reagent_prechecks")
    if isinstance(raw_pre, list):
        base_check_rows.extend(b for b in raw_pre if isinstance(b, Mapping))
    raw_pre2 = base.get("reagent_precheck")
    if isinstance(raw_pre2, Mapping):
        raw_pre2 = raw_pre2.get("containers")
    if isinstance(raw_pre2, list):
        base_check_rows.extend(b for b in raw_pre2 if isinstance(b, Mapping))
    for b in base_check_rows:
        if _row_id(b) == row["id"]:
            raise _Reject(f"conflict:id_collision:reagent_checks:{row['id']}", "A2 生成的标签检查行与 base 既有检查行 id 冲突")
    additions = {"reagent_checks": [row]}
    merged = _append_rows(base, additions)
    state["facts_meta"] = {
        "compact_shape": "reagent_label",
        "label_status": a2_status,
        "target_item_id": target_id,
        "label_check_complete": False,
        "check_trust_gate": "untrusted_active_evidence",
        "mapped_rows": [f"reagent_checks:{row['id']}"],
    }
    return _run_and_adopt(merged, base, state, rule_evaluator)


def _spill_flag(facts: Mapping[str, Any], key: str) -> Any:
    if key not in facts:
        return _VALUE_UNKNOWN
    value = facts[key]
    if isinstance(value, bool):
        return value
    if value == _VALUE_UNKNOWN:
        return _VALUE_UNKNOWN
    raise _Reject(f"invalid_spill_flag:{key}", f"{key}={value!r} 必须是 true/false/'unknown'")


def _evaluate_compact_spill(
    facts: Mapping[str, Any], finding: Mapping[str, Any], base: Mapping[str, Any],
    state: Dict[str, Any], item_id: Optional[str], rule_evaluator: Callable[[Mapping[str, Any]], Any],
) -> Mapping[str, Any]:
    extra = sorted(set(facts) - _COMPACT_SPILL_KEYS)
    if extra:
        raise _Reject(f"invalid_field:{extra[0]}", f"spill compact facts 不接受字段 {extra[0]!r}")
    if not any(k in facts for k in ("liquid_or_spill_visible", "obstruction_visible", "blocks_path")):
        raise _Reject("missing_spill_facts", "spill compact facts 缺 liquid_or_spill_visible/obstruction_visible/blocks_path")
    raw_evidence = facts.get("visible_evidence")
    if not isinstance(raw_evidence, str) or not raw_evidence.strip():
        raise _Reject("missing_visible_evidence", "spill compact facts 需要非空 visible_evidence（可见依据）")
    evidence = raw_evidence.strip()[:400]
    if "confidence" not in facts or not _valid_confidence(facts.get("confidence")):
        raise _Reject("invalid_confidence", f"confidence={facts.get('confidence')!r} 必须是 [0,1] 有限数值")
    conf = round(float(facts["confidence"]), 3)
    liquid = _spill_flag(facts, "liquid_or_spill_visible")
    obstruction = _spill_flag(facts, "obstruction_visible")
    blocks = _spill_flag(facts, "blocks_path")
    if blocks is True and obstruction is not True:
        raise _Reject(
            "conflict:blocks_path_without_obstruction",
            f"blocks_path=true 但 obstruction_visible={obstruction!r}，阻塞声明缺少可见障碍物事实",
        )
    additions: Dict[str, List[Dict[str, Any]]] = {}
    meta_rows: List[str] = []
    if liquid is True:
        digest = hashlib.sha1(f"{state['rule_id']}|liquid|{evidence}|{conf}".encode("utf-8")).hexdigest()[:10]
        liquid_row = {
            "id": f"ae_spill_{digest}", "kind": "liquid_spill", "liquid_visible": True,
            "confidence": conf, "evidence": evidence, "source": SOURCE_TAG,
        }
        additions["spills"] = [liquid_row]
        meta_rows.append(f"spills:{liquid_row['id']}")
    if obstruction is True:
        digest = hashlib.sha1(f"{state['rule_id']}|obstruction|{evidence}|{conf}".encode("utf-8")).hexdigest()[:10]
        obs_row: Dict[str, Any] = {
            "id": f"ae_obstruction_{digest}", "kind": "obstruction", "obstructs": True,
            "confidence": conf, "evidence": evidence, "source": SOURCE_TAG,
        }
        if blocks is True:
            obs_row["blocks_path"] = True
        elif blocks is False:
            obs_row["blocks_path"] = False
        additions["obstructions"] = [obs_row]
        meta_rows.append(f"obstructions:{obs_row['id']}")
    if not additions:
        raise _Reject(
            "no_positive_observation",
            f"A2 spill facts 无正向观察（liquid={liquid!r}, obstruction={obstruction!r}, blocks_path={blocks!r}）；未知/否定不足以重判",
        )
    for canon, rows in additions.items():
        existing = base.get(canon)
        if existing is not None and not isinstance(existing, list):
            raise _Reject(f"invalid_base_facts:{canon}_not_list", f"base_facts[{canon!r}] 必须是对象列表")
        for row in rows:
            for b in existing or []:
                if isinstance(b, Mapping) and _row_id(b) == row["id"]:
                    if b == row:
                        raise _Reject("no_new_facts", "A2 生成的观察行与 base 完全重复")
                    raise _Reject(f"conflict:id_collision:{canon}:{row['id']}", "A2 观察行 id 与 base 冲突")
    merged = _append_rows(base, additions)
    state["facts_meta"] = {
        "compact_shape": "spill_obstruction",
        "liquid_or_spill_visible": liquid,
        "obstruction_visible": obstruction,
        "blocks_path": blocks,
        "mapped_rows": meta_rows,
        "check_trust_gate": "rule_gates_corroboration_required_for_obstruction",
    }
    return _run_and_adopt(merged, base, state, rule_evaluator)


def _evaluate_compact(
    facts: Mapping[str, Any], finding: Mapping[str, Any], base: Mapping[str, Any],
    state: Dict[str, Any], item_id: Optional[str], rule_evaluator: Callable[[Mapping[str, Any]], Any],
) -> Mapping[str, Any]:
    risk_type = state["risk_type"]
    if risk_type == "reagent_management":
        return _evaluate_compact_reagent(facts, finding, base, state, item_id, rule_evaluator)
    if risk_type == "spill_or_obstruction":
        return _evaluate_compact_spill(facts, finding, base, state, item_id, rule_evaluator)
    extra = sorted(set(facts) - _COMPACT_GENERIC_KEYS)
    if extra:
        raise _Reject(f"invalid_field:{extra[0]}", f"{risk_type} compact facts 只允许 visible_evidence/confidence，不支持 {extra[0]!r}")
    if not isinstance(facts.get("visible_evidence"), str) or not facts["visible_evidence"].strip():
        raise _Reject("missing_visible_evidence", f"{risk_type} compact facts 需要非空 visible_evidence")
    if "confidence" not in facts or not _valid_confidence(facts.get("confidence")):
        raise _Reject("invalid_confidence", f"confidence={facts.get('confidence')!r} 必须是 [0,1] 有限数值")
    raise _Reject(
        "insufficient_structured_facts",
        f"risk_type={risk_type} 的 A2 compact facts 只有可见证据文本+confidence，没有规则可消费的结构化槽位；不使用自由文本推断结论",
    )


def _run_and_adopt(
    merged: Mapping[str, Any], base: Mapping[str, Any], state: Dict[str, Any],
    rule_evaluator: Callable[[Mapping[str, Any]], Any],
) -> Dict[str, Any]:
    """调用确定性规则，做质量/归因/只升不降门，返回 rule_authoritative 映射。"""
    finding = state["finding"]
    risk_type, rule_id = state["risk_type"], state["rule_id"]
    base_status, base_severity, base_conf = state["base_state"]
    base_strength = (_STATUS_RANK[base_status], _SEVERITY_RANK[base_severity], base_conf)

    raw_merged = _call_rule_engine(rule_evaluator, merged, "merged")
    best = _select_adoptable(raw_merged, risk_type, rule_id)
    cand_strength = best["strength"]
    cand_summary = best["summary"]

    baseline_info: Optional[Dict[str, Any]] = None
    baseline_strength: Optional[Tuple[int, int, float]] = None
    # 归因门：base_facts 单独跑规则的同规则候选不能与 merged 相同/更强。
    # base 为空时不存在「既有结论」，不执行 baseline 阶段（否则自定义规则桩在空输入上
    # 返回固定候选会被误判为 base 既有结论，从而把 A2 证据的功劳归给空 base）。
    if base:
        raw_base = _call_rule_engine(rule_evaluator, base, "baseline")
        same_rt_base = [r for r in raw_base if isinstance(r, Mapping) and r.get("risk_type") == risk_type
                        and str(r.get("rule_id") or "").strip() == rule_id]
        if same_rt_base:
            assessed_base = [_assess(r, risk_type, rule_id) for r in same_rt_base]
            valid_base = [a for a in assessed_base if a["ok"]]
            baseline_summary = max(valid_base, key=lambda a: a["strength"])["summary"] if valid_base else assessed_base[0]["summary"]
            baseline_info = baseline_summary
            if valid_base:
                baseline_strength = max(a["strength"] for a in valid_base)
    if baseline_strength is not None and not (cand_strength > baseline_strength):
        raise _Reject(
            "rule_candidate_not_attributable_to_patch",
            "merged 规则候选相对 base_facts 单独评估无严格提升；不能把 base 既有结论算作 A2 新事实的权威改判",
            candidate=cand_summary,
            extra={"baseline_rule_candidate": baseline_info},
        )

    # 只升不降门：规则候选不得弱于原 finding，且必须至少一项严格更强。
    sr, vr, conf = cand_strength
    bsr, bvr, bconf = base_strength
    weaker = sr < bsr or vr < bvr or conf < bconf - _EPS
    if weaker:
        raise _Reject(
            "rule_candidate_weaker",
            f"规则候选 {cand_strength} 弱于原 finding {base_strength}；本原型只升不降",
            candidate=cand_summary,
        )
    if sr == bsr and vr == bvr and abs(conf - bconf) <= _EPS:
        raise _Reject(
            "rule_candidate_no_change",
            "规则候选与原 finding 的 status/severity/confidence 完全一致，没有可权威写回的变更",
            candidate=cand_summary,
        )
    row = best["row"]
    result: Dict[str, Any] = {
        "rule_id": str(row.get("rule_id") or "").strip(),
        "risk_type": risk_type,
        "status": best["status"],
        "severity": best["severity"],
        "confidence": conf,
        "evidence": str(row.get("evidence") or "").strip(),
        "uncertainty": str(row.get("uncertainty") or ""),
    }
    before = {"status": base_status, "severity": base_severity, "confidence": base_conf}
    after = {"status": result["status"], "severity": result["severity"], "confidence": result["confidence"]}
    audit: Dict[str, Any] = {
        "mode": MODE,
        "source": EVALUATOR_SOURCE,
        "enabled": DEFAULT_ENABLED,
        "rule_authoritative": True,
        "reason_code": "rule_authoritative",
        "detail": f"确定性规则 {result['rule_id']} 基于 A2 facts 重入产出合格且严格更强的候选；规则为唯一判定者",
        "patch_form": state.get("patch_form", ""),
        "fact_shape": state.get("fact_shape", ""),
        "finding_rule_id": rule_id,
        "base_source": state.get("base_source", ""),
        "rule_id": result["rule_id"],
        "risk_type": risk_type,
        "before": before,
        "after": after,
        "upgrade": True,
        "attributable_to_patch": True,
        "baseline_rule_candidate": baseline_info,
        "rule_candidate": {**cand_summary, "reasons": []},
        "facts_meta": copy.deepcopy(state.get("facts_meta") or {}),
    }
    return {"rule_authoritative": True, "reason_code": "rule_authoritative", "result": result, "audit": audit}


def _validate_envelope(
    facts_patch: Any, finding: Mapping[str, Any], state: Dict[str, Any],
) -> Tuple[str, Dict[str, Any]]:
    if not isinstance(facts_patch, Mapping):
        raise _Reject("invalid_envelope", "facts_patch 必须是映射（active_evidence 的 payload）")
    if not facts_patch:
        raise _Reject("empty_facts_patch", "facts_patch 为空")
    if facts_patch.get("source") != SOURCE_TAG:
        raise _Reject("untrusted_source", f"facts_patch.source={facts_patch.get('source')!r} 不是 active_evidence；不受信")
    request_id = facts_patch.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        raise _Reject("missing_request_id", "facts_patch 缺非空 request_id")
    has_facts, has_obs = "facts" in facts_patch, "observed" in facts_patch
    if has_facts and has_obs:
        raise _Reject("conflict:ambiguous_envelope", "facts 与 observed 同时出现，语义不明确")
    if not has_facts and not has_obs:
        raise _Reject("missing_facts_payload", "facts_patch 缺 facts 或 observed/evidence")
    allowed = {"finding_ref", "request_id", "source"} | ({"facts"} if has_facts else {"observed", "evidence"})
    unknown = sorted(k for k in facts_patch if k not in allowed)
    if unknown:
        raise _Reject(
            f"invalid_field:{unknown[0]}", f"facts_patch 顶层字段 {unknown[0]!r} 不被允许",
            blocked=[f"invalid_field:{k}" for k in unknown],
        )
    if "finding_ref" not in facts_patch:
        raise _Reject("missing_finding_ref", "facts_patch 缺 finding_ref")
    ref = facts_patch.get("finding_ref")
    if not isinstance(ref, Mapping):
        raise _Reject("invalid_finding_ref", "finding_ref 必须是对象")
    ref_rule, ref_type = str(ref.get("rule_id") or ""), str(ref.get("risk_type") or "")
    if ref_rule != state["rule_id"] or ref_type != state["risk_type"]:
        # 不在封装层直接拒收：先按 finding_ref 声称的规则身份评估 facts；
        # 若事实确实只让 ref 规则产出合格候选，则报 rule_id_mismatch:<候选规则>（不跨规则写回）；
        # 否则仍是 finding_ref 与 finding / 事实不一致的封装冲突。
        state["finding_ref_mismatch"] = (ref_rule, ref_type)
    if "index" in ref:
        index = ref.get("index")
        if isinstance(index, bool) or not isinstance(index, int) or index < 0:
            raise _Reject("invalid_finding_ref:index", "finding_ref.index 必须是非负整数")
    if has_facts:
        state["patch_form"] = "facts"
        facts = facts_patch.get("facts")
        if not isinstance(facts, Mapping):
            raise _Reject("invalid_facts_type", "facts 必须是对象")
        if not facts:
            raise _Reject("empty_facts", "facts 为空对象")
        facts = copy.deepcopy(dict(facts))
        path = _find_forbidden(facts)
        if path:
            raise _Reject(f"forbidden_field:{path}", "facts 内出现结论/仲裁/规则权威字段，整包拒收")
        return "facts", facts
    state["patch_form"] = "observed"
    observed = facts_patch.get("observed")
    if not (isinstance(observed, bool) or observed == _VALUE_UNKNOWN):
        raise _Reject("invalid_observed", f"observed={observed!r} 必须是 true/false/'unknown'")
    if "evidence" not in facts_patch:
        raise _Reject("missing_evidence", "observed 形态需要 evidence")
    if observed is not True:
        raise _Reject("observation_not_positive", f"observed={observed!r} 不提供可重判的正向结构化事实")
    evidence = facts_patch.get("evidence")
    if not isinstance(evidence, Mapping) or not evidence:
        raise _Reject("unstructured_observation", "observed=true 只接受非空结构化 evidence 映射；字符串/列表证据不映射为规则事实")
    facts = copy.deepcopy(dict(evidence))
    path = _find_forbidden(facts)
    if path:
        # observed 证据封装：结论字段可能嵌在 evidence 的行列表里，诊断只报字段名（fail-closed 不变）。
        leaf = path.rsplit(".", 1)[-1].split("[", 1)[0]
        raise _Reject(f"forbidden_field:{leaf}", "observed.evidence 内出现结论/仲裁/规则权威字段，整包拒收")
    return "observed", facts


def _dispatch_facts(
    facts: Mapping[str, Any], finding: Mapping[str, Any], base: Mapping[str, Any],
    state: Dict[str, Any], item_id: Optional[str], rule_evaluator: Callable[[Mapping[str, Any]], Any],
) -> Mapping[str, Any]:
    """按 facts 形态分发到 compact/generic 评估；调用前 state 已带 finding_ref 规则身份。"""
    keys = set(facts)
    unknown = sorted(keys - _ALL_KNOWN_FACT_KEYS)
    if unknown:
        raise _Reject(f"invalid_field:{unknown[0]}", f"facts 顶层字段 {unknown[0]!r} 未知")
    compact_any = bool(keys & _COMPACT_FIELDS)
    generic_any = bool(keys & _GENERIC_KEYS_RAW)
    other_known = bool(keys & _DISALLOWED_GENERIC_KEYS)
    if compact_any and (generic_any or other_known):
        raise _Reject("conflict:mixed_fact_shapes", "A2 compact 字段与通用 risk_rules facts 混用，语义不明确")
    if generic_any or other_known:
        state["fact_shape"] = "generic"
        return _evaluate_generic(facts, base, state, rule_evaluator)
    state["fact_shape"] = "compact"
    return _evaluate_compact(facts, finding, base, state, item_id, rule_evaluator)


def _evaluate_ref_mismatch(
    facts: Mapping[str, Any], finding: Mapping[str, Any], base: Mapping[str, Any],
    state: Dict[str, Any], item_id: Optional[str], rule_evaluator: Callable[[Mapping[str, Any]], Any],
) -> Dict[str, Any]:
    """finding_ref 与 finding 不一致时的 fail-closed 判定（绝不跨规则写回）。

    - 按 finding_ref 声称的规则身份评估 facts；若规则确实给出同 rule_id 的合格候选，
      报 ``rule_id_mismatch:<候选 rule_id>`` 并携带 rule_candidate 供审计；
    - 否则（ref 规则无法从 facts 得到合格候选 / 候选仍是别的规则）报
      ``conflict:finding_ref_mismatch``。
    """
    orig_rule_id, orig_risk_type = state["rule_id"], state["risk_type"]
    ref_rule_id, ref_risk_type = state["finding_ref_mismatch"]
    state["rule_id"], state["risk_type"] = ref_rule_id, ref_risk_type
    detail = (
        f"facts_patch.finding_ref=({ref_rule_id!r},{ref_risk_type!r}) 与 "
        f"finding=({orig_rule_id!r},{orig_risk_type!r}) 不一致"
    )
    audit_extra = {
        "finding_rule_id": orig_rule_id,
        "finding_risk_type": orig_risk_type,
        "payload_rule_id": ref_rule_id,
        "payload_risk_type": ref_risk_type,
    }
    try:
        out = _dispatch_facts(facts, finding, base, state, item_id, rule_evaluator)
    except _Reject as exc:
        raise _Reject(
            "conflict:finding_ref_mismatch",
            detail + f"；按 finding_ref 规则评估 facts 未得到可归因于该规则的合格候选（{exc.reason}）",
            candidate=exc.candidate,
            extra={**audit_extra, "ref_stage_reason": exc.reason},
        ) from exc
    result = out.get("result") if isinstance(out, Mapping) else None
    cand_id = str(result.get("rule_id") or "").strip() if isinstance(result, Mapping) else ""
    if isinstance(out, Mapping) and out.get("rule_authoritative") is True and cand_id == ref_rule_id:
        audit = out.get("audit") if isinstance(out.get("audit"), Mapping) else {}
        raise _Reject(
            f"rule_id_mismatch:{cand_id}",
            detail + f"；事实只让 {cand_id} 产出合格候选，但与原 finding.rule_id={orig_rule_id!r} 不同，禁止跨规则写回",
            candidate=copy.deepcopy(audit.get("rule_candidate")) if isinstance(audit.get("rule_candidate"), Mapping) else None,
            extra={**audit_extra, "returned_rule_ids": sorted({cand_id})},
        )
    raise _Reject(
        "conflict:finding_ref_mismatch",
        detail + "；facts 不能由 finding_ref 声称的规则权威采纳",
        extra=audit_extra,
    )


def _evaluate(
    finding: Any,
    facts_patch: Any,
    *,
    base_facts: Any,
    item_id: Optional[str],
    rule_evaluator: Callable[[Mapping[str, Any]], Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    # ---- finding 结构校验（只取 rule_id/risk_type/强度基线；不从 finding 取事实结论）
    if isinstance(finding, Mapping):
        f: Dict[str, Any] = copy.deepcopy(dict(finding))
    else:
        to_dict = getattr(finding, "to_dict", None)
        data = to_dict() if callable(to_dict) else None
        if not isinstance(data, Mapping):
            raise _Reject("invalid_finding", "finding 必须是映射或提供 to_dict() 的对象")
        f = copy.deepcopy(dict(data))
    raw_rid = f.get("rule_id")
    state["rule_id"] = str(raw_rid or "").strip()
    state["finding"] = f
    if not isinstance(raw_rid, str) or not _RR_RE.match(raw_rid.strip()):
        raise _Reject("invalid_finding:rule_id_not_rr", f"finding.rule_id={raw_rid!r} 不是 RR-*，不接受非规则 finding")
    rule_id = raw_rid.strip()
    if rule_id not in RULE_CARDS:
        raise _Reject("invalid_finding:unknown_rule_id", f"finding.rule_id={rule_id!r} 不在 RULE_CARDS")
    raw_rt = f.get("risk_type")
    if not isinstance(raw_rt, str) or not raw_rt.strip():
        raise _Reject("invalid_finding:missing_risk_type", "finding.risk_type 缺失")
    risk_type = raw_rt.strip()
    state["risk_type"] = risk_type
    if RULE_CARDS[rule_id].get("risk_type") != risk_type:
        raise _Reject("invalid_finding:rule_card_risk_type_mismatch", f"finding risk_type={risk_type!r} 与规则卡不一致")
    state["base_state"] = _base_state(f)
    if not callable(rule_evaluator):
        raise _Reject("rule_evaluator_not_callable", "rule_evaluator 必须可调用")
    if item_id is not None and not isinstance(item_id, str):
        raise _Reject("invalid_item_id", "item_id 参数必须是非空字符串")

    # ---- base_facts 只读解析与深拷贝
    if base_facts is not None:
        if not isinstance(base_facts, Mapping):
            raise _Reject("invalid_base_facts", "base_facts 必须是映射")
        base = copy.deepcopy(dict(base_facts))
        state["base_source"] = "argument" if base else "empty"
    else:
        rf = f.get("rule_facts")
        if rf is None:
            base = {}
            state["base_source"] = "empty"
        elif not isinstance(rf, Mapping):
            raise _Reject("invalid_base_facts", "finding.rule_facts 必须是映射")
        else:
            base = copy.deepcopy(dict(rf))
            state["base_source"] = "finding.rule_facts" if base else "empty"

    # ---- facts_patch 封装/白名单校验
    _, facts = _validate_envelope(facts_patch, f, state)
    if state.get("finding_ref_mismatch"):
        return _evaluate_ref_mismatch(facts, f, base, state, item_id, rule_evaluator)
    return _dispatch_facts(facts, f, base, state, item_id, rule_evaluator)


def evaluate_active_evidence(
    finding: Any,
    facts_patch: Any,
    *,
    base_facts: Any = None,
    item_id: Optional[str] = None,
    rule_evaluator: Callable[[Mapping[str, Any]], Any] = evaluate_risk,
) -> Dict[str, Any]:
    """A2 facts_patch → 确定性 risk_rules 的 evaluator（严格 shadow；可直接传给 run_active_evidence）。

    返回映射：成功 ``{rule_authoritative: True, reason_code, result:{rule_id,risk_type,status,
    severity,confidence,evidence,uncertainty}, audit}``；其余任何情况 ``rule_authoritative``
    为 False 且不含 ``result``/顶层 status/severity/confidence。从不抛异常给调用方（fail-closed）。
    """
    state: Dict[str, Any] = {"patch_form": "", "fact_shape": "", "rule_id": "", "base_source": ""}
    try:
        return _evaluate(finding, facts_patch, base_facts=base_facts, item_id=item_id,
                         rule_evaluator=rule_evaluator, state=state)
    except _Reject as exc:
        return _fallback(exc.reason, state=state, detail=exc.detail, blocked=exc.blocked,
                         candidate=exc.candidate, extra=exc.extra)
    except Exception as exc:  # noqa: BLE001 - 任何内部异常都 fail-closed，不向 active_evidence 抛出
        return _fallback(f"evaluator_internal_error:{type(exc).__name__}", state=state,
                         detail=str(exc)[:200])


def make_rule_evaluator(
    base_facts: Optional[Mapping[str, Any]] = None,
    *,
    item_id: Optional[str] = None,
    rule_evaluator: Callable[[Mapping[str, Any]], Any] = evaluate_risk,
) -> Callable[[Any, Any], Dict[str, Any]]:
    """构造绑定 base_facts/item_id 的 evaluator 闭包，签名 ``(finding, facts_patch) -> mapping``。

    适用于 run_active_evidence 同批 findings 共享一份 base_facts，或需要显式指定上下文/目标
    容器时；不传 base_facts 时每个 finding 优先用其 ``rule_facts``（见 evaluate_active_evidence）。
    """
    if base_facts is not None and not isinstance(base_facts, Mapping):
        raise TypeError("base_facts 必须是映射或 None")
    if item_id is not None and not isinstance(item_id, str):
        raise TypeError("item_id 必须是字符串或 None")

    def evaluator(finding: Any, facts_patch: Any) -> Dict[str, Any]:
        return evaluate_active_evidence(
            finding, facts_patch, base_facts=base_facts, item_id=item_id, rule_evaluator=rule_evaluator,
        )

    evaluator.__name__ = "active_evidence_rule_evaluator"
    evaluator.mode = MODE  # type: ignore[attr-defined]
    evaluator.enabled = DEFAULT_ENABLED  # type: ignore[attr-defined]
    return evaluator


__all__ = [
    "A2_CHECK_TYPE",
    "DEFAULT_ENABLED",
    "EVALUATOR_SOURCE",
    "MODE",
    "SOURCE_TAG",
    "evaluate_active_evidence",
    "make_rule_evaluator",
]

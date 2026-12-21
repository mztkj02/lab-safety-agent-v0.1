"""focused/第二意见 facts-only → 风险规则重入桥接器（shadow_only，默认不接 pipeline）。
模型只提供结构化 facts，不能写 finding 字段；唯一有权改判的是 evaluate_risk（或注入
evaluator）对 merged facts 给出的 RR-* 规则 finding。只有 rule_authoritative 且不弱于原结论
时才采纳规则升级，其余回退原 finding 副本并留审计。纯函数，不改 base_finding/base_facts。
"""
from __future__ import annotations
import copy
import re
from collections.abc import Mapping
from typing import Any, Callable, Dict, List
from models import RiskFinding
from risk_rules import MIN_FACT_CONFIDENCE, RULE_CARDS, evaluate_risk
MODE, SOURCE, AUDIT_KEY, _EPS = "shadow_only", "second_opinion:rule_reentry", "second_opinion_rule_reentry", 1e-9
_RR = re.compile(r"^RR-[A-Z0-9][A-Z0-9-]*$")
_STATUS_RANK = {"rejected": 0, "candidate": 1, "uncertain": 1, "warning": 2, "confirmed": 3}
_SEV_RANK = {"uncertain": 0, "low": 1, "medium": 2, "high": 3}
_LIST_KEYS = ("items", "ocr", "inventory", "relations", "distances", "chemical_equalities", "ppe_checks",
              "reagent_checks", "reagent_prechecks", "spills", "obstructions", "package_checks", "container_checks")
_PRE_INNER = {"ppe_precheck": "people", "reagent_precheck": "containers"}
_SCALAR_KEYS = {"scene_zone": str, "scene_description": str, "source_image": str, "reagent_rechecked": bool}
_FORBIDDEN_NESTED = {"status", "severity", "risk_type", "rule_id", "rule_ids", "matched_rule_ids", "verdict",
                     "evidence_chain", "recommendation", "needs_human_review", "arbitration",
                     "review_verdict", "rule_status", "applied"}
_STATE_FIELDS = ("status", "severity", "confidence", "rule_id", "rule_status", "review_verdict", "needs_human_review", "uncertainty")
def _copy_finding(raw: Any) -> RiskFinding:
    if isinstance(raw, RiskFinding): return copy.deepcopy(raw)
    if isinstance(raw, Mapping): return RiskFinding.from_dict(copy.deepcopy(dict(raw)))
    raise TypeError("base_finding 必须是 RiskFinding 或映射")
def _snapshot(finding: RiskFinding) -> Dict[str, Any]:
    return {key: copy.deepcopy(getattr(finding, key, None)) for key in _STATE_FIELDS}
def _norm(value: Any) -> str: return str(value or "").strip().lower()
def _base_rows(base_facts, key):
    raw = base_facts.get(key)
    if key in _PRE_INNER and isinstance(raw, Mapping): raw = raw.get(_PRE_INNER[key])
    return raw if isinstance(raw, list) else []
def _row_key(list_key, row):
    if list_key in ("relations", "distances"):
        left, right = str(row.get("left_id") or "").strip(), str(row.get("right_id") or "").strip()
        return f"pair:{left}|{right}" if left and right else None
    for field in ("id", "item_id", "person_id", "container_id", "check_id"):
        value = row.get(field)
        if isinstance(value, str) and value.strip(): return value.strip()
    return None
def _find_forbidden(value):
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key in _FORBIDDEN_NESTED: return str(key)
            hit = _find_forbidden(item)
            if hit: return hit
    elif isinstance(value, (list, tuple)):
        for item in value:
            hit = _find_forbidden(item)
            if hit: return hit
    return ""
def _validate_rows(key, raw, base_facts):
    """逐行校验并做 append-only 冲突检查；返回 (可追加的新行, 错误列表)。"""
    if not isinstance(raw, list): return [], [f"invalid_type:{key}"]
    base_rows = _base_rows(base_facts, key)
    base_by_key = {rid: row for row in base_rows if isinstance(row, Mapping) for rid in [_row_key(key, row)] if rid}
    patch_by_key, rows, errors = {}, [], []
    for index, row in enumerate(raw):
        if not isinstance(row, Mapping):
            errors.append(f"invalid_row:{key}[{index}]"); continue
        row = copy.deepcopy(dict(row))
        bad = _find_forbidden(row)
        if bad:
            errors.append(f"forbidden_nested_field:{key}[{index}].{bad}"); continue
        rid = _row_key(key, row)
        if rid and rid in patch_by_key:
            if patch_by_key[rid] != row: errors.append(f"patch_conflict:{key}:{rid}")
            continue
        if rid and rid in base_by_key:
            if base_by_key[rid] != row: errors.append(f"id_collision:{key}:{rid}")  # 覆盖原 item：拒收
            continue  # 完全相同的旧事实 dedupe，不重复 append
        if not rid and any(row == old for old in base_rows): continue
        if rid: patch_by_key[rid] = row
        rows.append(row)
    return rows, errors
def _validate_patch(patch, base_facts):
    """返回 (clean_patch, accepted_keys, added_keys, errors)；任何错误整包拒收。"""
    if not isinstance(patch, Mapping): return {}, [], [], ["facts_patch_not_mapping"]
    if not patch: return {}, [], [], ["empty_facts_patch"]
    allowed = set(_LIST_KEYS) | set(_PRE_INNER) | set(_SCALAR_KEYS) | {"zones"}
    errors = [f"invalid_field:{key}" for key in patch if key not in allowed]
    if errors: return {}, [], [], errors
    clean, accepted, added = {}, [], []
    for key, raw in patch.items():
        accepted.append(key)
        if key in _LIST_KEYS or key in _PRE_INNER:
            if key in _PRE_INNER and isinstance(raw, Mapping):
                extra = [name for name in raw if name != _PRE_INNER[key]]
                if extra:
                    errors.append(f"invalid_field:{key}.{extra[0]}"); continue
                raw = raw.get(_PRE_INNER[key])
            rows, errs = _validate_rows(key, raw, base_facts)
            errors.extend(errs)
            if rows: clean[key] = rows; added.append(key)
        elif key == "zones":
            base_zones = base_facts.get("zones") if isinstance(base_facts.get("zones"), Mapping) else {}
            if not isinstance(raw, Mapping): errors.append("invalid_type:zones"); continue
            patch_zones = {}
            for zkey, zval in raw.items():
                if not isinstance(zkey, str) or not isinstance(zval, str):
                    errors.append("invalid_type:zones"); break
                if zkey in base_zones:
                    if base_zones[zkey] != zval: errors.append(f"zone_override:{zkey}")
                else: patch_zones[zkey] = zval
            if patch_zones: clean[key] = patch_zones; added.append(key)
        else:  # 标量：只允许补缺，不允许覆盖原值
            want = _SCALAR_KEYS[key]
            if not isinstance(raw, want):
                errors.append(f"invalid_type:{key}"); continue
            old, absent = base_facts.get(key), key not in base_facts
            if want is str and old in (None, ""): absent = True
            if not absent:
                if old != raw or type(old) is not type(raw): errors.append(f"scalar_override:{key}")
                continue
            if want is str and not raw: continue
            clean[key] = raw; added.append(key)
    if errors: return {}, [], [], errors
    return clean, accepted, added, []
def _merge_facts(base_facts, clean):
    merged = copy.deepcopy(dict(base_facts))
    for key, value in clean.items():
        old = merged.get(key)
        if key in _LIST_KEYS:
            merged[key] = (list(old) if isinstance(old, list) else []) + copy.deepcopy(value)
        elif key in _PRE_INNER:
            inner = _PRE_INNER[key]
            if isinstance(old, Mapping):
                existing = old.get(inner) if isinstance(old.get(inner), list) else []
                merged[key] = {**copy.deepcopy(dict(old)), inner: list(existing) + copy.deepcopy(value)}
            else:
                merged[key] = (list(old) if isinstance(old, list) else []) + copy.deepcopy(value)
        elif key == "zones":
            merged["zones"] = {**(old if isinstance(old, Mapping) else {}), **copy.deepcopy(value)}
        else:
            merged[key] = copy.deepcopy(value)
    return merged
def _assess(row, risk_type):
    rid, chain, conf = row.get("rule_id"), row.get("evidence_chain"), row.get("confidence")
    chain_ok = isinstance(chain, list) and bool(chain) and all(isinstance(e, Mapping) for e in chain)
    auth = isinstance(rid, str) and bool(_RR.match(rid)) and chain_ok
    status, severity = _norm(row.get("status")), _norm(row.get("severity"))
    conf_ok = not isinstance(conf, bool) and isinstance(conf, (int, float)) and 0 <= float(conf) <= 1
    q = []
    if not auth: q.append("not_rule_authoritative")
    elif rid not in RULE_CARDS: q.append("unknown_rule_id")
    elif RULE_CARDS[rid].get("risk_type") != risk_type: q.append("rule_card_risk_type_mismatch")
    if status not in ("confirmed", "warning"): q.append(f"status_not_adoptable:{status or 'empty'}")
    if severity not in ("low", "medium", "high"): q.append(f"invalid_severity:{severity or 'empty'}")
    if not conf_ok: q.append("invalid_confidence")
    elif status == "confirmed" and float(conf) < MIN_FACT_CONFIDENCE: q.append("low_confidence")
    if not str(row.get("evidence") or "").strip(): q.append("empty_evidence")
    return {"row": dict(row), "authoritative": auth, "quality": q, "status": status, "severity": severity,
            "confidence": float(conf) if conf_ok else 0.0}
def _chain_union(base_chain, rule_chain):
    merged = []
    for entry in list(base_chain or []) + list(rule_chain or []):
        entry = copy.deepcopy(entry)
        if entry not in merged: merged.append(entry)  # 原链在前；规则链完整并入，完全重复项只留一份
    return merged
def _fallback(base, before, reasons, *, reason="", facts_patch_keys=None, rule_id="",
              rule_authoritative=False, rule_finding=None):
    audit = {"source": SOURCE, "rule_id": rule_id, "before": before, "after": copy.deepcopy(before),
             "reason": reason or "; ".join(reasons), "facts_patch_keys": list(facts_patch_keys or []),
             "rule_authoritative": bool(rule_authoritative), "applied": False}
    out = {"mode": MODE, "applied": False, "finding": copy.deepcopy(base), "audit": audit,
           "blocked_reasons": list(reasons)}
    if rule_finding is not None: out["rule_finding"] = copy.deepcopy(rule_finding)
    return out

def apply_rule_reentry(base_finding: Any, base_facts: Any, facts_patch: Any, *,
                       evaluator: Callable[[Mapping[str, Any]], Any] = evaluate_risk,
                       allow_rule_upgrade: bool = True) -> Dict[str, Any]:
    """把第二意见的结构化 facts 喂回规则引擎；仅采纳 rule_authoritative 的规则升级。
    输出 ``{mode, applied, finding, rule_finding?, audit, blocked_reasons?}``。不修改任何输入；
    fallback 时 finding 是原样副本（状态/evidence_chain/arbitration 均不动），审计只在
    audit 与 blocked_reasons；applied 时新 finding.arbitration 追加命名空间审计记录。
    """
    base = _copy_finding(base_finding); before = _snapshot(base)
    if not isinstance(base_facts, Mapping):
        return _fallback(base, before, ["invalid_base_facts"], reason="base_facts 必须是对象")
    if not callable(evaluator):
        return _fallback(base, before, ["evaluator_not_callable"], reason="evaluator 不可调用")
    clean, accepted, added, errors = _validate_patch(facts_patch, base_facts)
    if errors:
        return _fallback(base, before, errors, reason="facts_patch 安全校验失败，整包拒收：" + "; ".join(errors))
    if not added:
        return _fallback(base, before, ["patch_no_new_facts"], facts_patch_keys=accepted,
                         reason="facts_patch 没有带来新事实（与旧事实重复或为空），不重入")
    merged = _merge_facts(base_facts, clean)
    try: raw_findings = evaluator(copy.deepcopy(merged))
    except TimeoutError:
        return _fallback(base, before, ["evaluator_timeout"], facts_patch_keys=accepted, reason=f"{SOURCE}: evaluator 超时，回退原 finding")
    except Exception as exc:  # noqa: BLE001 - 回调任何异常都只回退
        return _fallback(base, before, ["evaluator_error"], facts_patch_keys=accepted,
                         reason=f"{SOURCE}: evaluator 异常 {type(exc).__name__}: {exc}，回退原 finding")
    if not isinstance(raw_findings, (list, tuple)):
        return _fallback(base, before, ["evaluator_non_list"], facts_patch_keys=accepted,
                         reason=f"{SOURCE}: evaluator 返回非规则候选列表，回退原 finding")
    assessed = [_assess(r, base.risk_type) for r in raw_findings
                if isinstance(r, Mapping) and r.get("risk_type") == base.risk_type]
    adoptable = [i for i in assessed if i["authoritative"] and not i["quality"]]
    any_auth = any(i["authoritative"] for i in assessed)
    if not adoptable:
        if not assessed:
            reasons, detail = ["no_rule_candidate"], f"{SOURCE}: 重入未返回同一 risk_type 候选，回退原 finding"
        else:
            reasons = sorted({code for i in assessed for code in i["quality"]}) or ["rule_candidate_not_adoptable"]
            detail = f"{SOURCE}: 无权威且质量合格的规则候选（" + ", ".join(reasons) + "），回退原 finding"
        return _fallback(base, before, reasons, reason=detail, facts_patch_keys=accepted,
                         rule_id=str(assessed[0]["row"].get("rule_id") or "") if assessed else "",
                         rule_authoritative=any_auth, rule_finding=assessed[0]["row"] if assessed else None)
    cand = max(adoptable, key=lambda i: (_STATUS_RANK[i["status"]], _SEV_RANK[i["severity"]],
                                         i["confidence"], len(i["row"].get("evidence_chain") or [])))
    row, rid = cand["row"], str(cand["row"].get("rule_id"))
    base_status, base_sev, base_conf = _norm(base.status), _norm(base.severity), float(base.confidence or 0.0)
    sr, vr = _STATUS_RANK.get(cand["status"], 0), _SEV_RANK[cand["severity"]]
    upgrade = sr > _STATUS_RANK.get(base_status, 0) or vr > _SEV_RANK.get(base_sev, 0) or cand["confidence"] > base_conf + _EPS
    weaker = sr < _STATUS_RANK.get(base_status, 0) or vr < _SEV_RANK.get(base_sev, 0) or cand["confidence"] < base_conf - _EPS
    if weaker:
        return _fallback(base, before, ["rule_candidate_weaker"], facts_patch_keys=accepted, rule_id=rid, rule_authoritative=True, rule_finding=row,
                         reason=f"{SOURCE}: 规则候选 {rid} 比原结论弱，桥接器只升级/刷新，回退原 finding")
    if upgrade and allow_rule_upgrade is not True:
        return _fallback(base, before, ["rule_upgrade_disabled"], facts_patch_keys=accepted, rule_id=rid, rule_authoritative=True, rule_finding=row,
                         reason=f"{SOURCE}: 规则候选 {rid} 需要升级但 allow_rule_upgrade=False，回退原 finding")
    new = copy.deepcopy(base)
    new.status, new.severity, new.confidence = cand["status"], cand["severity"], cand["confidence"]
    new.rule_status, new.rule_id = cand["status"], rid
    new.evidence, new.uncertainty = str(row.get("evidence") or ""), str(row.get("uncertainty") or "")
    new.recommendation = str(row.get("recommendation") or new.recommendation or "")
    candidate_location = str(row.get("location") or "").strip()
    if candidate_location and candidate_location.casefold() not in {"unknown", "未知"}:
        new.location = candidate_location
    elif not str(new.location or "").strip():
        new.location = candidate_location or "unknown"
    new.source_image = new.source_image or str(row.get("source_image") or "")
    if isinstance(row.get("needs_human_review"), bool): new.needs_human_review = row["needs_human_review"]
    elif cand["status"] == "confirmed": new.needs_human_review = False
    new.rule_ids = list(dict.fromkeys([*(base.rule_ids or []), rid, *(row.get("matched_rule_ids") or [])]))
    new.evidence_chain = _chain_union(base.evidence_chain, row.get("evidence_chain"))
    new.rule_facts = copy.deepcopy(merged)
    same = (_snapshot(new) == before and new.evidence == base.evidence and new.rule_ids == base.rule_ids and new.evidence_chain == base.evidence_chain
            and new.recommendation == base.recommendation and new.location == base.location and new.source_image == base.source_image)
    if same:
        return _fallback(base, before, ["rule_candidate_no_change"], facts_patch_keys=accepted, rule_id=rid, rule_authoritative=True, rule_finding=row,
                         reason=f"{SOURCE}: 规则候选 {rid} 与原 finding 完全一致，无需改动")
    reason = (f"{SOURCE}: rule_id={rid} 基于新增结构化事实 reentry 判为 {cand['status']}（status {base_status}->{cand['status']}, "
              f"severity {base_sev}->{cand['severity']}, confidence {base_conf}->{cand['confidence']}），规则为唯一判定者")
    after = _snapshot(new)
    audit = {"source": SOURCE, "rule_id": rid, "before": before, "after": after, "reason": reason, "facts_patch_keys": accepted,
             "added_fact_keys": added, "rule_authoritative": True, "applied": True, "upgrade": upgrade}
    prior = copy.deepcopy(dict(base.arbitration or {}))
    if "post_arbitration" in prior and "prior_post_arbitration" not in prior: prior["prior_post_arbitration"] = prior["post_arbitration"]
    if "input" not in prior: prior["input"] = {k: v for k, v in base.to_dict().items() if k != "arbitration"}
    prior[AUDIT_KEY] = {**copy.deepcopy(audit), "blocked_reasons": [], "fallback": False}
    prior["post_arbitration"] = {"source": SOURCE, "action": "rule_reentry_upgrade" if upgrade else "rule_reentry_refresh", "rule_id": rid,
                                 "before": before, "after": after, "reason": reason, "needs_human_review": bool(new.needs_human_review)}
    new.arbitration = prior
    return {"mode": MODE, "applied": True, "finding": new, "rule_finding": copy.deepcopy(row), "audit": audit}

__all__ = ["MODE", "SOURCE", "apply_rule_reentry"]

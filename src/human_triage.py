"""A8 人机协同分诊队列原型（默认 off，纯函数；不调 API、不改 state）。
输入 RiskFinding / finding dict / findings 列表 / 含 findings 的 report dict，全程 deepcopy。
priority_score = severity_weight × evidence_gap × risk_type_weight × confidence_factor × trigger_multiplier；
evidence_gap = clamp(base + uncertain/warning/boundary/uncertainty_text/evidence_missing/conflict, max)，
confidence_factor = confidence_inverse_base + (1 - confidence)；只产出待审队列，公式/预算/启用清单见报告。
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any, Mapping, Optional

from models import RiskFinding

SCHEMA_VERSION = "human_triage.v1"
VERDICT_ALLOWLIST = ("confirm", "downgrade", "reject", "uncertain")
_VERDICT_ALIASES = {"confirm": "confirm", "confirmed": "confirm", "downgrade": "downgrade",
                    "downgraded": "downgrade", "reject": "reject", "rejected": "reject", "uncertain": "uncertain"}
DEFAULT_MAX_ITEMS = 20
DEFAULT_CONFIG = {
    "enabled": False, "max_items": DEFAULT_MAX_ITEMS, "low_confidence_threshold": 0.85,
    "severity_weights": {"high": 3.0, "medium": 2.0, "uncertain": 1.5, "low": 1.0},
    "default_severity_weight": 1.0, "default_risk_type_weight": 1.0, "confidence_inverse_base": 1.0,
    "risk_type_weights": {"flammable_near_heat": 1.5, "chemical_reaction": 1.4, "electrical": 1.3,
                          "reagent_management": 1.2, "ppe_missing": 1.2, "spill_or_obstruction": 1.1},
    "evidence_gap": {"base": 1.0, "uncertain": 0.5, "warning": 0.25, "boundary": 0.5,
                     "uncertainty_text": 0.25, "evidence_missing": 0.25, "conflict": 0.5, "max": 2.5},
    "trigger_multipliers": {"conflict": 1.3, "boundary": 1.15, "needs_human_review": 1.1},
}
_CONFLICT_KEYS = ("disagreement", "conflict", "conflict_note", "conflicts")
_BOUNDARY_KEYS = ("evidence_caveat", "evidence_boundary", "evidence_limit")
_EMPTY_EVIDENCE = {"", "unknown", "none", "n/a", "na", "null"}
_MASK_RULES = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "<email>"), (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "<phone>"),
    (re.compile(r"\b\d{6,}\b"), "<id>"), (re.compile(r"\b(?:https?|ftp)://\S+"), "<url>"),
    (re.compile(r"(?:[A-Za-z]:[\\/]|/)(?:[^\s，,;；]+)"), "<path>"),
]

def _flag(v, default=False):
    if v is None: return default
    if isinstance(v, bool): return v
    if isinstance(v, (int, float)): return v != 0
    return v.strip().lower() in {"1", "true", "on", "yes", "enabled", "shadow", "shadow_only"} if isinstance(v, str) else bool(v)
def _text(v): return v.strip() if isinstance(v, str) else ""
def _nonempty(v): return bool(v.strip()) if isinstance(v, str) else bool(v)
def _get(o, k, d=None): return o.get(k, d) if isinstance(o, Mapping) else getattr(o, k, d)

def _resolve_cfg(cfg):
    merged = copy.deepcopy(DEFAULT_CONFIG)
    for key in list(merged):
        if isinstance(cfg, Mapping) and key in cfg and cfg[key] is not None:
            v, old = cfg[key], merged[key]
            merged[key] = {**old, **copy.deepcopy(dict(v))} if isinstance(old, Mapping) and isinstance(v, Mapping) else copy.deepcopy(v)
    return merged

def _is_enabled(cfg):
    if not isinstance(cfg, Mapping): return False
    mode = str(cfg.get("mode", "")).strip().lower()
    return _flag(cfg.get("enabled"), False) or mode in {"shadow", "shadow_only", "on", "enabled"}
def _confidence(v):
    try: n = float(v)
    except (TypeError, ValueError): return 0.0
    return min(1.0, max(0.0, n)) if math.isfinite(n) else 0.0

def _conflict_codes(f):
    codes = ["conflict_disagreement"] if any(_nonempty(_get(f, k)) for k in _CONFLICT_KEYS) else []
    audit = _get(f, "arbitration")
    nested = audit if isinstance(audit, Mapping) else {}
    opinion = nested.get("review_opinion")
    nested_hit = any(_nonempty(nested.get(k)) for k in _CONFLICT_KEYS) or (
        isinstance(opinion, Mapping) and any(_nonempty(opinion.get(k)) for k in ("conflict", "disagreement")))
    if nested_hit and not codes: codes.append("conflict_disagreement")
    analysis, final = _text(_get(f, "analysis_severity")).lower(), _text(_get(f, "severity")).lower()
    if analysis and analysis != "uncertain" and final and analysis != final: codes.append("conflict_severity_mismatch")
    return codes

def _has_boundary(f):
    if any(_nonempty(_get(f, k)) for k in _BOUNDARY_KEYS): return True
    reason = _text(_get(f, "human_review_reason")).lower()
    if reason in {"evidence_boundary", "evidence_limit", "boundary"} or "evidence_boundary" in reason: return True
    if any(isinstance(src, Mapping) and any(_nonempty(src.get(k)) for k in ("evidence_boundary", "evidence_limit", "boundary")) for src in (_get(f, n) for n in ("arbitration", "rule_facts"))): return True
    u = _text(_get(f, "uncertainty")).lower()
    return "证据边界" in u or "evidence_boundary" in u or "evidence_limit" in u

def _candidate_reasons(f, threshold):
    status, conf, reasons = _text(_get(f, "status")).lower(), _confidence(_get(f, "confidence")), []
    if status == "uncertain": reasons.append("status_uncertain")
    elif status == "warning": reasons.append("status_warning")
    elif status == "confirmed" and conf < threshold: reasons.append("low_confidence")
    reasons.extend(_conflict_codes(f))
    if _has_boundary(f): reasons.append("evidence_boundary")
    if _flag(_get(f, "needs_human_review"), False): reasons.append("needs_human_review_flag")
    return reasons

def _skip_reason(f):
    status = _text(_get(f, "status")).lower()
    if status == "confirmed": return "confirmed_high_confidence"
    return {"candidate": "status_candidate_not_reviewed", "analyzed": "status_analyzed_not_reviewed", "rejected": "status_rejected", "simulated": "status_simulated_not_eligible"}.get(status, "not_candidate")

def _mask(v, limit=28):
    t = " ".join(_text(v).split())
    for pat, rep in _MASK_RULES: t = pat.sub(rep, t)
    return (t[:limit] + "…") if len(t) > limit else (t or "unknown")
def _evidence_hint(f, rt):
    ev = _text(_get(f, "evidence"))
    return (f"核对 {rt or 'unknown'} 的原始证据；位置 {_mask(_get(f, 'location'), 24)}；时间 {_mask(_get(f, 'time_range'), 20)}；"
            f"证据={'present' if ev.lower() not in _EMPTY_EVIDENCE else 'missing'}；来源 {_mask(_get(f, 'source_image'), 24)}")

def _dedupe_key(f):
    explicit = _text(_get(f, "finding_id")) or _text(_get(f, "id"))
    if explicit: return ("id", explicit)
    rt, iid = _text(_get(f, "risk_type")), _text(_get(f, "instance_id"))
    if iid: return ("instance", rt, iid)
    return ("content", rt, _text(_get(f, "evidence")), _text(_get(f, "location")), _text(_get(f, "source_image")))

def _iter_findings(source):
    if isinstance(source, Mapping) and "findings" not in source:
        if "risk_type" in source: return [source]
        raise TypeError("dict input must be a finding or a report dict with 'findings'")
    if isinstance(source, Mapping):
        items = source.get("findings")
        if items is None: return []
        if not isinstance(items, (list, tuple)): raise TypeError("report['findings'] must be a list or tuple")
        return list(items)
    if isinstance(source, RiskFinding): return [source]
    try: return [] if source is None else list(source)
    except TypeError as exc: raise TypeError("findings must be a finding, a report dict, or an iterable of findings") from exc

def _score(rec, cfg):
    reasons, gap_cfg, raw = rec["reasons"], cfg["evidence_gap"], rec["raw"]
    gap = float(gap_cfg["base"]) + sum(float(gap_cfg[key]) for key, hit in (
        ("uncertain", "status_uncertain" in reasons), ("warning", "status_warning" in reasons), ("boundary", "evidence_boundary" in reasons),
        ("uncertainty_text", bool(_text(_get(raw, "uncertainty")))),
        ("evidence_missing", _text(_get(raw, "evidence")).lower() in _EMPTY_EVIDENCE)) if hit)
    conflict = any(code.startswith("conflict_") for code in reasons)
    gap = min(gap + (float(gap_cfg["conflict"]) if conflict else 0.0), float(gap_cfg["max"]))
    mult = 1.0
    for key, hit in (("conflict", conflict), ("boundary", "evidence_boundary" in reasons), ("needs_human_review", "needs_human_review_flag" in reasons)):
        mult *= float(cfg["trigger_multipliers"][key]) if hit else 1.0
    sw = float(cfg["severity_weights"].get(rec["severity"], cfg["default_severity_weight"]))
    rw = float(cfg["risk_type_weights"].get(rec["risk_type"], cfg["default_risk_type_weight"]))
    cf = float(cfg["confidence_inverse_base"]) + (1.0 - rec["confidence"])
    rec["breakdown"].update({"severity_weight": sw, "risk_type_weight": rw, "evidence_gap": round(gap, 4), "confidence_factor": round(cf, 4), "trigger_multiplier": round(mult, 4)})
    rec["score"] = round(sw * gap * rw * cf * mult, 4)

def _queue_item(rec, rank):
    return {"rank": rank, "finding_ref": rec["ref"], "risk_type": rec["risk_type"], "instance_id": rec["instance_id"], "priority_score": rec["score"],
            "reasons": list(rec["reasons"]), "needs_human_review": True, "evidence_hint": rec["hint"], "redacted": True, "status": rec["status"],
            "severity": rec["severity"], "confidence": rec["confidence"], "score_breakdown": dict(rec["breakdown"]), "source_index": rec["index"]}
def _skip_item(rec, reason):
    return {"finding_ref": rec["ref"], "risk_type": rec["risk_type"], "instance_id": rec["instance_id"],
            "reason": reason, "source_index": rec["index"], "redacted": True}
def _disabled_result():
    return {"enabled": False, "schema_version": SCHEMA_VERSION, "queue": [], "skipped": [], "total_findings": 0, "candidates": 0,
            "queued": 0, "truncated": 0, "deduplicated": 0, "budget": {"max_items": 0, "used": 0, "remaining": 0}}

def build_triage_queue(findings, *, max_items: Optional[int] = None, cfg: Optional[Mapping[str, Any]] = None) -> dict:
    """构建人审分诊队列；默认 off 返回 enabled=False 的空队列。纯函数，不写 state。"""
    if not _is_enabled(cfg): return _disabled_result()
    config = _resolve_cfg(cfg)
    raw_max = config.get("max_items", DEFAULT_MAX_ITEMS) if max_items is None else max_items
    if isinstance(raw_max, bool) or not isinstance(raw_max, int) or raw_max < 0:
        raise ValueError("max_items must be a non-negative integer")
    items = _iter_findings(copy.deepcopy(findings))
    threshold = float(config.get("low_confidence_threshold", 0.85))
    records, skipped = [], []
    for index, raw in enumerate(items):
        if not isinstance(raw, (Mapping, RiskFinding)):
            skipped.append({"finding_ref": f"finding:{index}", "risk_type": "", "instance_id": "", "reason": "unsupported_item", "source_index": index, "redacted": True}); continue
        rt, iid = _text(_get(raw, "risk_type")), _text(_get(raw, "instance_id"))
        explicit = _text(_get(raw, "finding_id")) or _text(_get(raw, "id"))
        reasons = _candidate_reasons(raw, threshold)
        rec = {"index": index, "raw": raw, "key": _dedupe_key(raw), "ref": explicit or f"finding:{index}", "risk_type": rt, "instance_id": iid,
               "status": _text(_get(raw, "status")).lower(), "severity": _text(_get(raw, "severity")).lower(), "confidence": round(_confidence(_get(raw, "confidence")), 4),
               "reasons": reasons, "breakdown": {}, "score": 0.0, "hint": _evidence_hint(raw, rt), "skip_reason": "" if reasons else _skip_reason(raw)}
        if reasons: _score(rec, config)
        records.append(rec)
    groups = {}
    for rec in records: groups.setdefault(rec["key"], []).append(rec)
    candidates = []
    for group in groups.values():
        eligible = [r for r in group if not r["skip_reason"]]
        primary = max(eligible, key=lambda r: (r["score"], -r["index"])) if eligible else group[0]
        if eligible:
            candidates.append(primary)
            skipped.extend(_skip_item(r, f"duplicate_of:{primary['ref']}") for r in group if r is not primary)
        else:
            skipped.append(_skip_item(primary, primary["skip_reason"]))
            skipped.extend(_skip_item(r, f"duplicate_of:{primary['ref']}") for r in group[1:])
    candidates.sort(key=lambda r: (-r["score"], r["index"]))  # 稳定：同分按输入顺序
    queue = [_queue_item(r, rank) for rank, r in enumerate(candidates[:raw_max], start=1)]
    return {"enabled": True, "schema_version": SCHEMA_VERSION, "queue": queue, "skipped": skipped,
            "total_findings": len(items), "candidates": len(candidates), "queued": len(queue),
            "truncated": len(candidates) - len(queue), "deduplicated": sum(1 for s in skipped if s["reason"].startswith("duplicate_of:")),
            "budget": {"max_items": raw_max, "used": len(queue), "remaining": raw_max - len(queue)}}

def record_verdict(item, verdict, reviewer, note, at):
    """生成待回写裁决事件；仅返回数据，不修改 item / finding / state。非法输入抛 ValueError。"""
    if not isinstance(item, Mapping): raise ValueError("item must be a triage queue item mapping")
    ref = _text(item.get("finding_ref"))
    if not ref: raise ValueError("item.finding_ref is required")
    normalized = _VERDICT_ALIASES.get(_text(verdict).lower())
    if normalized is None: raise ValueError(f"verdict must be one of {VERDICT_ALLOWLIST}")
    if not isinstance(reviewer, str) or not reviewer.strip(): raise ValueError("reviewer must be a non-empty string")
    if not isinstance(note, str): raise ValueError("note must be a string")
    if isinstance(at, bool) or not isinstance(at, (str, int, float)) or not str(at).strip():
        raise ValueError("at must be a non-empty timestamp string or number")
    return {"schema_version": SCHEMA_VERSION, "event_type": "human_triage_verdict", "pending_writeback": True, "applied": False,
            "finding_ref": ref, "risk_type": _text(item.get("risk_type")), "instance_id": _text(item.get("instance_id")),
            "verdict": normalized, "reviewer": reviewer.strip(), "note": note.strip(), "at": at.strip() if isinstance(at, str) else at,
            "redacted": bool(item.get("redacted", True))}

def summarize_triage(result):
    """汇总队列长度、截断/去重数、风险类型/原因分布与分数统计；不改变 result。"""
    data = result if isinstance(result, Mapping) else {}
    queue = [x for x in data.get("queue", []) if isinstance(x, Mapping)] if isinstance(data.get("queue"), list) else []
    skipped = [x for x in data.get("skipped", []) if isinstance(x, Mapping)] if isinstance(data.get("skipped"), list) else []
    by_risk, by_status, by_reason, skipped_by_reason, scores = {}, {}, {}, {}, []
    for item in queue:
        risk, status = _text(item.get("risk_type")) or "unknown", _text(item.get("status")) or "unknown"
        by_risk[risk] = by_risk.get(risk, 0) + 1; by_status[status] = by_status.get(status, 0) + 1
        for code in item.get("reasons") if isinstance(item.get("reasons"), list) else []:
            by_reason[str(code)] = by_reason.get(str(code), 0) + 1
        try: scores.append(float(item.get("priority_score")))
        except (TypeError, ValueError): pass
    for item in skipped:
        reason = _text(item.get("reason")) or "unknown"
        skipped_by_reason[reason] = skipped_by_reason.get(reason, 0) + 1
    budget, candidates = (data.get("budget") if isinstance(data.get("budget"), Mapping) else {}), int(data.get("candidates", len(queue) + int(data.get("truncated", 0) or 0)) or 0)
    return {"enabled": bool(data.get("enabled", False)), "schema_version": SCHEMA_VERSION,
            "total_findings": int(data.get("total_findings", len(queue) + len(skipped)) or 0), "candidates": candidates,
            "queued": len(queue), "skipped": len(skipped), "truncated": int(data.get("truncated", max(0, candidates - len(queue))) or 0),
            "deduplicated": int(data.get("deduplicated", 0) or 0), "budget_max": int(budget.get("max_items", 0) or 0),
            "budget_used": len(queue), "by_risk_type": dict(sorted(by_risk.items())), "by_status": dict(sorted(by_status.items())),
            "by_reason": dict(sorted(by_reason.items())), "skipped_by_reason": dict(sorted(skipped_by_reason.items())),
            "needs_human_review": sum(1 for x in queue if x.get("needs_human_review") is True),
            "avg_priority_score": round(sum(scores) / len(scores), 4) if scores else 0.0,
            "top_priority_score": round(max(scores), 4) if scores else 0.0, "top_ref": _text(queue[0].get("finding_ref")) if queue else None}

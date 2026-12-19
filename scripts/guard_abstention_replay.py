#!/usr/bin/env python3
"""零 API、只读回放：对 3 份已有 raw_responses 应用「候选置信门 + unable 弃权上报」原型。

数据（全部只读，绝不调用网络/模型/API，不写任何文件）：
  1. reports/fusion/prompt_clean_v2_normal_fp_pilot_work/raw_responses.json  (4 正常) + pilot JSON
  2. reports/fusion/a4_independent_vision_dev_probe_work/raw_responses.json   (8, B1f 独立) + pilot JSON
  3. reports/fusion/dev_prompt_guard_shadow_work/raw_responses.json           (8, B1f GLM) + shadow JSON

每帧按仓库当前源码重算（不使用 raw 里可能由旧版 guard 生成的存档 guard）：
  guard   = facts_v2_guard.guard_facts_response(raw, finish_reason='stop', risk_types=RISK_TYPES)
  gateway = fact_candidate_gateway.gate_fact_candidates(guard, cfg={'enabled': True})
  after   = abstention_confidence_gate.apply_confidence_and_abstention(guard, gateway, ...)
并记录 before（gateway 原始结果）→ after（置信门/弃权上报增强后）的逐帧变化、候选槽
confidence（绑定对象 id / conf / max / low_only）、tokens、延迟（沿用源 pilot JSON，缺失则标
unavailable）、confirmed_findings=0 不变式与输入未修改校验。

边界：这是 shadow-only 的离线回放建议，不是准确率/FPR/召回验收；不改 gateway、不接默认
管线、不碰 blind_v1/v2、不写 config/数据；脚本本身不写文件（输出到 stdout）。

用法:
  python scripts/guard_abstention_replay.py            # 可读摘要 + counts
  python scripts/guard_abstention_replay.py --json     # 完整逐帧 before/after JSON
  python scripts/guard_abstention_replay.py --min-confidence 0.7
"""
from __future__ import annotations

import argparse
import copy
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from facts_v2_guard import guard_facts_response  # noqa: E402
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402
from abstention_confidence_gate import (  # noqa: E402
    DEFAULT_MIN_CANDIDATE_CONFIDENCE,
    D_BLOCKED,
    D_HUMAN,
    D_REENTRY,
    F_ABSTAIN,
    F_BLOCKED,
    F_HUMAN,
    F_NO_CANDIDATE,
    F_NO_CANDIDATE_ABSTENTION,
    F_NO_CANDIDATE_GUARD_FLAGGED,
    F_REENTRY,
    REASON_CONFIRMED_BLOCKED,
    REASON_GATEWAY_ABSTAIN,
    REASON_GATEWAY_BLOCKED,
    REASON_INCOMPLETE_CONFIDENCE,
    REASON_LOW_CONFIDENCE,
    REASON_NO_VALID_OBJECTS,
    REASON_UNRECOGNIZED_DECISION,
    apply_confidence_and_abstention,
    candidate_confidence_evidence,
)

DEFAULT_RISK_TYPES = (
    "ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
    "spill_or_obstruction", "packaging_damage", "container_bulging",
)
_FORBIDDEN_DECISIONS = {"confirmed", "confirm", "confirmed_finding", "is_risk", "verdict"}
FUSION = ROOT / "reports" / "fusion"


def _load_risk_types() -> List[str]:
    """与 B1f 脚本一致：读 configs/strategy_current.json 的 risk_types（只读；缺失则用归档 7 类）。"""
    p = ROOT / "configs" / "strategy_current.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        rts = [str(x) for x in (data.get("risk_types") or [])]
        if rts:
            return rts
    except Exception:
        pass
    return list(DEFAULT_RISK_TYPES)


RISK_TYPES = _load_risk_types()

DATASETS: List[Dict[str, Any]] = [
    {
        "name": "clean_v2_normal",
        "label": "clean v2 normal（DeepSeek deepseek-v4.1-flash, temp0; 4 张用户确认正常）",
        "raw": FUSION / "prompt_clean_v2_normal_fp_pilot_work" / "raw_responses.json",
        "pilot": FUSION / "prompt_clean_v2_normal_fp_pilot.json",
    },
    {
        "name": "a4_independent_b1f",
        "label": "A4 独立 B1f（DeepSeek deepseek-v4.1-flash, temp0; 4 正例 + 4 正常）",
        "raw": FUSION / "a4_independent_vision_dev_probe_work" / "raw_responses.json",
        "pilot": FUSION / "a4_independent_vision_dev_probe.json",
    },
    {
        "name": "glm_b1f_shadow",
        "label": "GLM B1f shadow（zhipu glm-4v-flash, temp0; 4 正例 + 4 正常）",
        "raw": FUSION / "dev_prompt_guard_shadow_work" / "raw_responses.json",
        "pilot": FUSION / "dev_prompt_guard_shadow.json",
    },
]


# --------------------------------------------------------------------------- #
# 回放入口 / 源元数据
# --------------------------------------------------------------------------- #
def replay_guard_raw(raw: Any, finish_reason: str = "stop",
                     risk_types: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """单帧 raw → 当前 guard + 已启用 gateway（纯本地，零 API）。"""
    rts = list(risk_types) if risk_types is not None else list(RISK_TYPES)
    guard = guard_facts_response(raw, finish_reason=finish_reason, risk_types=rts)
    gateway = gate_fact_candidates(guard, cfg={"enabled": True})
    return {"guard": guard, "gateway": gateway}


def _load_source_meta(pilot_path: Path) -> Dict[str, Dict[str, Any]]:
    """读取源 pilot/shadow JSON 的 samples → {sample_id: 元数据}；缺失返回空表（标 unavailable）。"""
    out: Dict[str, Dict[str, Any]] = {}
    if not pilot_path.is_file():
        return out
    try:
        data = json.loads(pilot_path.read_text(encoding="utf-8"))
    except Exception:
        return out
    samples = data.get("samples")
    if not isinstance(samples, list):
        return out
    for s in samples:
        if not isinstance(s, Mapping) or s.get("sample_id") is None:
            continue
        sid = str(s.get("sample_id"))
        usage = s.get("usage") if isinstance(s.get("usage"), Mapping) else {}
        details = usage.get("completion_tokens_details")
        details = details if isinstance(details, Mapping) else {}
        stored_cands = None
        if isinstance(s.get("risk_candidates"), list):
            stored_cands = [str(x) for x in s.get("risk_candidates")]
        elif isinstance(s.get("candidates"), list):
            stored_cands = [str(x) for x in s.get("candidates")]
        elif isinstance(s.get("guard"), Mapping) and isinstance(s.get("guard", {}).get("risk_candidates"), list):
            stored_cands = [str(x) for x in s.get("guard", {}).get("risk_candidates")]
        out[sid] = {
            "group": s.get("group"),
            "reference": s.get("reference"),
            "usage": dict(usage),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
            "reasoning_tokens": details.get("reasoning_tokens"),
            "elapsed_ms": s.get("elapsed_ms"),
            "finish_reason": s.get("finish_reason"),
            "http_status": s.get("http_status"),
            "stored_risk_candidates": stored_cands,
        }
    return out


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if f == f else None


def _num_int(v: Any) -> Optional[int]:
    f = _num(v)
    if f is None:
        return None
    return int(f) if f.is_integer() else None


def _walk_confirmed_true(node: Any) -> List[Any]:
    """递归查找 confirmed/confirmed_emitted/confirmed_findings == True（任何泄漏都算）。"""
    hits: List[Any] = []
    if isinstance(node, Mapping):
        for k, v in node.items():
            if k in {"confirmed", "confirmed_emitted", "confirmed_findings"} and v is True:
                hits.append({"key": str(k), "value": True})
            hits.extend(_walk_confirmed_true(v))
    elif isinstance(node, (list, tuple)):
        for item in node:
            hits.extend(_walk_confirmed_true(item))
    return hits


def _forbidden_decisions(node: Any) -> List[str]:
    """递归查找候选里禁止的 decision（confirmed/verdict 等）或 confirmed=True。"""
    hits: List[str] = []
    if isinstance(node, Mapping):
        dec = node.get("decision")
        if isinstance(dec, str) and dec in _FORBIDDEN_DECISIONS:
            hits.append(dec)
        if node.get("confirmed") is True:
            hits.append("confirmed=true")
        for v in node.values():
            hits.extend(_forbidden_decisions(v))
    elif isinstance(node, (list, tuple)):
        for item in node:
            hits.extend(_forbidden_decisions(item))
    return hits


def _before_candidate(guard: Mapping[str, Any], c: Mapping[str, Any], thr: float) -> Dict[str, Any]:
    rt = str(c.get("risk_type") or "")
    ev = candidate_confidence_evidence(guard, rt, min_candidate_confidence=thr)
    reasons = c.get("reasons") if isinstance(c.get("reasons"), (list, tuple)) else []
    return {
        "risk_type": rt,
        "decision": str(c.get("decision") or ""),
        "reasons": [str(x) for x in reasons],
        "a4_status": "" if c.get("a4_status") is None else str(c.get("a4_status")),
        "bound_object_ids": ev["valid_object_ids"],
        "confidences": ev["confidences"],
        "max_confidence": ev["max_confidence"],
        "confidence_support": ev["confidence_support"],
        "low_confidence_only": ev["low_confidence_only"],
        "confirmed": c.get("confirmed") is True,
    }


def replay_entry(entry: Mapping[str, Any], meta: Optional[Mapping[str, Any]] = None, *,
                 min_candidate_confidence: float = DEFAULT_MIN_CANDIDATE_CONFIDENCE) -> Dict[str, Any]:
    """回放单帧 raw entry（含 raw/parsed/guard 的存档 dict）→ before/after + 逐帧不变式。"""
    thr = float(min_candidate_confidence)
    raw = entry.get("raw") if isinstance(entry, Mapping) else None
    meta = meta or {}
    # 源 finish_reason 若为截断类，按截断 fail-closed；本批 3 份源全为 stop。
    src_finish = meta.get("finish_reason") if isinstance(meta, Mapping) else None
    finish_for_guard = src_finish if str(src_finish or "").lower() in {"length", "max_tokens", "truncated"} else "stop"

    replay = replay_guard_raw(raw, finish_reason=finish_for_guard, risk_types=RISK_TYPES)
    guard, gateway = replay["guard"], replay["gateway"]
    guard_snap, gateway_snap = copy.deepcopy(guard), copy.deepcopy(gateway)
    after = apply_confidence_and_abstention(guard, gateway, min_candidate_confidence=thr)

    # ---- before：gateway 原始决策（尚未消费置信门 / unable 弃权） ----
    gw_cands = [c for c in (gateway.get("candidates") or []) if isinstance(c, Mapping)]
    before_cands = [_before_candidate(guard, c, thr) for c in gw_cands]
    unable_before = sorted(
        rt for rt, cell in (guard.get("class_checks") or {}).items()
        if isinstance(cell, Mapping) and str(cell.get("state") or "") == "unable_to_check"
    )
    gw_human_slots = sum(1 for c in gw_cands if str(c.get("decision") or "") in {D_HUMAN, D_BLOCKED})
    gw_reentry_slots = sum(1 for c in gw_cands if str(c.get("decision") or "") == D_REENTRY)
    gw_frame_human = bool(gateway.get("decision") in {"abstain", "blocked"} or gw_human_slots > 0)
    guard_nh = bool(guard.get("needs_human_review"))
    before = {
        "gateway_decision": gateway.get("decision"),
        "gateway_enabled": bool(gateway.get("enabled")),
        "guard_status": guard.get("status"),
        "guard_needs_human_review": guard_nh,
        "guard_violations": dict(guard.get("violations") or {}),
        "guard_risk_candidates": [str(x) for x in (guard.get("risk_candidates") or [])],
        "gateway_human_review_candidates": gw_human_slots,
        "gateway_rule_reentry_candidates": gw_reentry_slots,
        "gateway_human_review_required": gw_frame_human,
        "human_review_required": bool(gw_frame_human or guard_nh),
        "candidates": before_cands,
        "abstention_classes": unable_before,
        # 旧 gateway 的静默空隙：no_candidate + 有 unable 类
        "no_candidate_unable_gap": bool(gateway.get("decision") == "no_candidate" and unable_before),
    }

    stored_guard = entry.get("guard") if isinstance(entry, Mapping) and isinstance(entry.get("guard"), Mapping) else None
    stored_guard_summary = None
    if stored_guard is not None:
        stored_guard_summary = {
            "schema": stored_guard.get("schema"),
            "status": stored_guard.get("status"),
            "risk_candidates": [str(x) for x in (stored_guard.get("risk_candidates") or [])],
        }

    # ---- 逐帧不变式 ----
    inputs_unmodified = bool(guard == guard_snap and gateway == gateway_snap)
    confirmed_zero = after.get("confirmed_findings") == 0
    confirmed_true_hits = _walk_confirmed_true(after)
    forbidden_hits = _forbidden_decisions(after.get("candidates") or [])
    human_downgraded = [
        c for c in after.get("candidates") or []
        if c.get("original_decision") == D_HUMAN and c.get("decision") != D_HUMAN
    ]
    blocked_downgraded = [
        c for c in after.get("candidates") or []
        if c.get("original_decision") == D_BLOCKED and c.get("decision") != D_BLOCKED
    ]
    reentry_changed = [
        c for c in after.get("candidates") or []
        if c.get("original_decision") == D_REENTRY and c.get("decision") != D_REENTRY
    ]
    reentry_explained = all(
        c.get("decision") == D_HUMAN
        and bool(set(c.get("reasons") or []) - set(c.get("gateway_reasons") or []))
        for c in reentry_changed
    )
    frame_invariants = {
        "confirmed_findings_zero": bool(confirmed_zero),
        "no_confirmed_true": not confirmed_true_hits,
        "no_forbidden_candidate_decision": not forbidden_hits,
        "inputs_unmodified": inputs_unmodified,
        "human_review_not_downgraded": not human_downgraded,
        "blocked_not_downgraded": not blocked_downgraded,
        "reentry_change_only_with_added_gate_reason": bool(reentry_explained),
        "confirmed_true_hits": confirmed_true_hits,
        "forbidden_decision_hits": forbidden_hits,
    }

    tokens = {
        "prompt_tokens": _num_int(meta.get("prompt_tokens")),
        "completion_tokens": _num_int(meta.get("completion_tokens")),
        "total_tokens": _num_int(meta.get("total_tokens")),
        "reasoning_tokens": _num_int(meta.get("reasoning_tokens")),
        "source": "pilot_json" if meta else "unavailable",
    }
    return {
        "sample_id": None,  # 由调用方填
        "group": meta.get("group") if isinstance(meta, Mapping) else None,
        "reference": meta.get("reference") if isinstance(meta, Mapping) else None,
        "source_meta_available": bool(meta),
        "tokens": tokens,
        "elapsed_ms": _num(meta.get("elapsed_ms")) if isinstance(meta, Mapping) else None,
        "source_finish_reason": src_finish if isinstance(meta, Mapping) else None,
        "source_http_status": meta.get("http_status") if isinstance(meta, Mapping) else None,
        "replay_finish_reason": finish_for_guard,
        "guard_status": guard.get("status"),
        "guard_needs_human_review": guard_nh,
        "guard_violations": dict(guard.get("violations") or {}),
        "guard_schema": guard.get("schema"),
        "stored_guard": stored_guard_summary,
        "recomputed_matches_stored_risk_candidates": (
            sorted([str(x) for x in (guard.get("risk_candidates") or [])])
            == sorted(stored_guard_summary["risk_candidates"])
            if stored_guard_summary is not None else None
        ),
        "before": before,
        "after": after,
        "invariants": frame_invariants,
    }


def _sum_present(values: Sequence[Optional[int]]) -> Optional[int]:
    present = [v for v in values if isinstance(v, (int, float))]
    return int(sum(present)) if present else None


def _aggregate_dataset(frames: List[Dict[str, Any]]) -> Dict[str, Any]:
    def count(items: Sequence[Any]) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for x in items:
            key = str(x)
            out[key] = out.get(key, 0) + 1
        return dict(sorted(out.items()))

    before_cands = [c for f in frames for c in f["before"]["candidates"]]
    after_cands = [c for f in frames for c in f["after"]["candidates"]]
    before_human = [f for f in frames if f["before"]["human_review_required"]]
    after_human = [f for f in frames if f["after"]["human_review_required"]]

    after_orig_kind = {}
    for c in after_cands:
        orig = c.get("original_decision")
        after_orig_kind[(orig, c.get("decision"))] = after_orig_kind.get((orig, c.get("decision")), 0) + 1
    transition = {
        "reentry_to_human_low_confidence": sum(
            1 for c in after_cands
            if c.get("original_decision") == D_REENTRY and c.get("decision") == D_HUMAN
            and c.get("low_confidence_only") is True
        ),
        "reentry_to_human_other_fail_closed": sum(
            1 for c in after_cands
            if c.get("original_decision") == D_REENTRY and c.get("decision") == D_HUMAN
            and c.get("low_confidence_only") is not True
        ),
        "reentry_kept": sum(
            1 for c in after_cands
            if c.get("original_decision") == D_REENTRY and c.get("decision") == D_REENTRY
        ),
        "human_kept": sum(
            1 for c in after_cands
            if c.get("original_decision") == D_HUMAN and c.get("decision") == D_HUMAN
        ),
        "human_downgraded": sum(
            1 for c in after_cands
            if c.get("original_decision") == D_HUMAN and c.get("decision") != D_HUMAN
        ),
        "blocked_kept": sum(
            1 for c in after_cands
            if c.get("original_decision") == D_BLOCKED and c.get("decision") == D_BLOCKED
        ),
        "blocked_downgraded": sum(
            1 for c in after_cands
            if c.get("original_decision") == D_BLOCKED and c.get("decision") != D_BLOCKED
        ),
    }

    lat = [f["elapsed_ms"] for f in frames if isinstance(f.get("elapsed_ms"), (int, float))]
    latency = {
        "n": len(lat),
        "sum_ms": round(sum(lat), 2) if lat else None,
        "mean_ms": round(sum(lat) / len(lat), 2) if lat else None,
        "median_ms": round(statistics.median(lat), 2) if lat else None,
        "min_ms": min(lat) if lat else None,
        "max_ms": max(lat) if lat else None,
        "source": "pilot_json" if lat else "unavailable",
    }
    tokens = {
        "frames_with_usage": sum(1 for f in frames if f["tokens"]["total_tokens"] is not None),
        "prompt_tokens": _sum_present([f["tokens"]["prompt_tokens"] for f in frames]),
        "completion_tokens": _sum_present([f["tokens"]["completion_tokens"] for f in frames]),
        "total_tokens": _sum_present([f["tokens"]["total_tokens"] for f in frames]),
        "reasoning_tokens": _sum_present([f["tokens"]["reasoning_tokens"] for f in frames]),
        "source": "pilot_json" if any(f["tokens"]["total_tokens"] is not None for f in frames) else "unavailable",
    }

    before_counts = {
        "frames": len(frames),
        "guard_ok_frames": sum(1 for f in frames if f["before"]["guard_status"] == "ok"),
        "guard_needs_human_review_frames": sum(
            1 for f in frames if f["before"]["guard_needs_human_review"]),
        "guard_violation_frames": sum(
            1 for f in frames if any(v for v in (f["before"]["guard_violations"] or {}).values())),
        "gateway_decision_counts": count(f["before"]["gateway_decision"] for f in frames),
        "candidate_frames": sum(1 for f in frames if f["before"]["candidates"]),
        "candidates_total": len(before_cands),
        "candidate_by_decision": count(c["decision"] for c in before_cands),
        "gateway_human_review_frames": sum(
            1 for f in frames if f["before"]["gateway_human_review_required"]),
        "gateway_human_review_candidate_slots": sum(
            f["before"]["gateway_human_review_candidates"] for f in frames),
        "gateway_rule_reentry_candidate_slots": sum(
            f["before"]["gateway_rule_reentry_candidates"] for f in frames),
        "human_review_required_frames": len(before_human),
        "no_candidate_frames": sum(1 for f in frames if not f["before"]["candidates"]),
        "no_candidate_with_unable_gap_frames": sum(
            1 for f in frames if f["before"]["no_candidate_unable_gap"]),
        "candidate_slot_confidence_support": count(
            c["confidence_support"] for c in before_cands),
        "candidate_slots_low_confidence_only": sum(
            1 for c in before_cands if c["low_confidence_only"]),
        "a4_divergence_or_a4_status_slots": sum(
            1 for c in before_cands
            if "a4_divergence" in (c.get("reasons") or []) or c.get("a4_status")),
        "confirmed_findings": 0,
        "confirmed_true_count": sum(
            1 for f in frames for _ in _walk_confirmed_true(f["before"])),
    }
    after_counts = {
        "frames": len(frames),
        "frame_decision_counts": count(f["after"]["frame_decision"] for f in frames),
        "candidate_frames": sum(1 for f in frames if f["after"]["candidates"]),
        "candidates_total": len(after_cands),
        "candidate_by_decision": count(c["decision"] for c in after_cands),
        "human_review_candidate_slots": sum(
            1 for c in after_cands if c["decision"] == D_HUMAN),
        "rule_reentry_candidate_slots": sum(
            1 for c in after_cands if c["decision"] == D_REENTRY),
        "blocked_candidate_slots": sum(
            1 for c in after_cands if c["decision"] == D_BLOCKED),
        "candidate_slot_confidence_support": count(
            c["confidence_support"] for c in after_cands),
        "candidate_slots_low_confidence_only": sum(
            1 for c in after_cands if c["low_confidence_only"]),
        "escalated_to_human_by_confidence": sum(
            f["after"]["summary"]["escalated_to_human_by_confidence"] for f in frames),
        "low_confidence_already_human": sum(
            f["after"]["summary"]["low_confidence_already_human"] for f in frames),
        "transition": transition,
        "human_review_required_frames": len(after_human),
        "rule_reentry_only_frames": sum(
            1 for f in frames if f["after"]["frame_decision"] == F_REENTRY
            and not f["after"]["human_review_required"]),
        "no_candidate_clean_frames": sum(
            1 for f in frames if f["after"]["frame_decision"] == F_NO_CANDIDATE),
        "no_candidate_with_abstention_frames": sum(
            1 for f in frames if f["after"]["frame_decision"] == F_NO_CANDIDATE_ABSTENTION),
        "no_candidate_guard_flagged_frames": sum(
            1 for f in frames if f["after"]["frame_decision"] == F_NO_CANDIDATE_GUARD_FLAGGED),
        "abstain_frames": sum(
            1 for f in frames if f["after"]["frame_decision"] == F_ABSTAIN),
        "blocked_frames": sum(
            1 for f in frames if f["after"]["frame_decision"] == F_BLOCKED),
        "abstention_frames": sum(1 for f in frames if f["after"]["abstention_classes"]),
        "abstention_classes_total_on_flagged_frames": sum(
            len(f["after"]["abstention_classes"]) for f in frames
            if f["after"]["frame_decision"] == F_NO_CANDIDATE_ABSTENTION),
        "abstention_classes_surfaced_total": sum(
            len(f["after"]["abstention_classes"]) for f in frames),
        "a4_divergence_or_a4_status_slots_preserved": sum(
            1 for c in after_cands if "a4_divergence" in (c.get("reasons") or []) or c.get("a4_status")),
        "confirmed_findings": 0,
        "confirmed_true_count": sum(
            1 for f in frames for _ in _walk_confirmed_true(f["after"])),
        "forbidden_decision_count": sum(
            1 for f in frames for _ in _forbidden_decisions(f["after"].get("candidates") or [])),
    }
    invariants = {
        "all_frames_confirmed_findings_zero": all(
            f["invariants"]["confirmed_findings_zero"] for f in frames),
        "no_confirmed_true_any_frame": all(f["invariants"]["no_confirmed_true"] for f in frames),
        "no_forbidden_candidate_decision_any_frame": all(
            f["invariants"]["no_forbidden_candidate_decision"] for f in frames),
        "inputs_unmodified_all_frames": all(f["invariants"]["inputs_unmodified"] for f in frames),
        "human_review_not_downgraded_all_frames": all(
            f["invariants"]["human_review_not_downgraded"] for f in frames),
        "blocked_not_downgraded_all_frames": all(
            f["invariants"]["blocked_not_downgraded"] for f in frames),
        "reentry_change_only_with_added_gate_reason": all(
            f["invariants"]["reentry_change_only_with_added_gate_reason"] for f in frames),
        "shadow_replay_only": True,
        "network_calls": 0,
        "files_written_by_script": 0,
    }
    return {
        "token_usage": tokens,
        "latency": latency,
        "before_counts": before_counts,
        "after_counts": after_counts,
        "invariants": invariants,
    }


def replay_dataset(dataset: Mapping[str, Any], *,
                   min_candidate_confidence: float = DEFAULT_MIN_CANDIDATE_CONFIDENCE
                   ) -> Dict[str, Any]:
    raw_path = Path(dataset["raw"])
    pilot_path = Path(dataset["pilot"])
    raw_all = json.loads(raw_path.read_text(encoding="utf-8"))
    meta_all = _load_source_meta(pilot_path)
    frames: List[Dict[str, Any]] = []
    for sid, entry in raw_all.items():
        if not isinstance(entry, Mapping):
            continue
        fr = replay_entry(entry, meta_all.get(str(sid)), min_candidate_confidence=min_candidate_confidence)
        fr["sample_id"] = str(sid)
        frames.append(fr)
    return {
        "name": dataset["name"],
        "label": dataset["label"],
        "raw_source": str(raw_path.relative_to(ROOT)).replace("\\", "/"),
        "pilot_source": str(pilot_path.relative_to(ROOT)).replace("\\", "/") if pilot_path.is_file() else None,
        "source_meta_available": bool(meta_all),
        "frames": frames,
        "counts": _aggregate_dataset(frames),
        "notes": [
            "guard/gateway 按仓库当前源码从 raw 重算；raw 内存档 guard 仅作对照，不直接用于回放。",
            "tokens/延迟沿用源 pilot JSON 的 sample.usage / elapsed_ms；缺失字段标 null/unavailable。",
            "shadow-only 回放：不是准确率/FPR/召回验收；不改 gateway/default/blind/config。",
        ],
    }


def replay_all(*, min_candidate_confidence: float = DEFAULT_MIN_CANDIDATE_CONFIDENCE) -> Dict[str, Any]:
    datasets = [replay_dataset(d, min_candidate_confidence=min_candidate_confidence) for d in DATASETS]
    total_frames = sum(len(d["frames"]) for d in datasets)
    all_frames = [f for d in datasets for f in d["frames"]]
    # 跨数据集汇总（尤其 confirmed0 / 不变式）
    overall = {
        "frames": total_frames,
        "confirmed_findings": 0,
        "confirmed_true_count": sum(1 for f in all_frames for _ in _walk_confirmed_true(f["after"])),
        "forbidden_decision_count": sum(
            1 for f in all_frames for _ in _forbidden_decisions(f["after"].get("candidates") or [])),
        "all_invariants_hold": all(all(d["counts"]["invariants"][k] for k in (
            "all_frames_confirmed_findings_zero", "no_confirmed_true_any_frame",
            "no_forbidden_candidate_decision_any_frame", "inputs_unmodified_all_frames",
            "human_review_not_downgraded_all_frames", "blocked_not_downgraded_all_frames",
            "reentry_change_only_with_added_gate_reason")) for d in datasets),
    }
    return {
        "schema": "abstention-confidence-gate-replay.v1",
        "replay_time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "shadow_readonly_zero_api",
        "min_candidate_confidence": float(min_candidate_confidence),
        "risk_types": list(RISK_TYPES),
        "risk_types_source": "configs/strategy_current.json (read-only) or archived fallback",
        "datasets": datasets,
        "overall": overall,
        "boundary": [
            "只读回放已有 raw_responses + pilot JSON；未调用网络/模型/API，未写任何文件（输出仅 stdout）。",
            "不改 gateway/guard/默认管线/配置/数据/测试（本脚本仅 import 原型与现有 guard/gateway）；不碰 blind_v1/v2。",
            "仅验证置信门/弃权上报在 3 份 dev/shadow raw 上的 before→after 行为与不变式；n 小、非盲、非验收，不宣称准确率/FPR/召回变化。",
        ],
    }


# --------------------------------------------------------------------------- #
# 可读输出
# --------------------------------------------------------------------------- #
def _fmt_tokens(t: Mapping[str, Any]) -> str:
    if t.get("total_tokens") is None:
        return "unavailable"
    s = f"p={t.get('prompt_tokens')}/c={t.get('completion_tokens')}/t={t.get('total_tokens')}"
    if t.get("reasoning_tokens") is not None:
        s += f"/r={t.get('reasoning_tokens')}"
    return s


def format_text(result: Mapping[str, Any]) -> str:
    lines: List[str] = []
    lines.append(f"# guard_abstention_confidence replay (shadow-only, zero API, {result['replay_time_utc']})")
    lines.append(f"min_candidate_confidence={result['min_candidate_confidence']} risk_types={result['risk_types']}")
    for ds in result["datasets"]:
        c = ds["counts"]
        lines.append("")
        lines.append(f"===== {ds['name']} — {ds['label']} =====")
        lines.append(f"raw={ds['raw_source']} pilot={ds['pilot_source']} frames={c['before_counts']['frames']}")
        lines.append(f"tokens={c['token_usage']}")
        lines.append(f"latency={c['latency']}")
        lines.append("-- per frame (before gateway → after gate) --")
        for f in ds["frames"]:
            b, a = f["before"], f["after"]
            bc = "; ".join(
                f"{x['risk_type']}:{x['decision']}[conf={x['confidences']},max={x['max_confidence']},"
                f"support={x['confidence_support']}]"
                for x in b["candidates"]
            ) or "-"
            ac = "; ".join(
                f"{x['risk_type']}:{x['decision']}[conf={x['confidences']},low_only={x['low_confidence_only']},"
                f"reason={x['reason']}]"
                for x in a["candidates"]
            ) or "-"
            lines.append(
                f"  {f['sample_id']} | {f['group']} | tok={_fmt_tokens(f['tokens'])} ms={f['elapsed_ms']} "
                f"| guard={f['guard_status']}/nh={f['guard_needs_human_review']}/viol={f['guard_violations']} "
                f"| BEFORE gw={b['gateway_decision']} cands=({bc}) human_req={b['human_review_required']}/{b['gateway_human_review_required']} "
                f"| AFTER frame={a['frame_decision']} cands=({ac}) abst={a['abstention_classes']} "
                f"human_req={a['human_review_required']} confirmed={a['confirmed_findings']}"
            )
        lines.append("-- counts.before --")
        lines.append(json.dumps(c["before_counts"], ensure_ascii=False, indent=2, sort_keys=True))
        lines.append("-- counts.after --")
        lines.append(json.dumps(c["after_counts"], ensure_ascii=False, indent=2, sort_keys=True))
        lines.append("-- invariants --")
        lines.append(json.dumps(c["invariants"], ensure_ascii=False, indent=2, sort_keys=True))
    lines.append("")
    lines.append("-- overall --")
    lines.append(json.dumps(result["overall"], ensure_ascii=False, indent=2, sort_keys=True))
    lines.append("-- boundary --")
    for b in result["boundary"]:
        lines.append(f"- {b}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Zero-API read-only replay of confidence gate + abstention reporting")
    parser.add_argument("--json", action="store_true", help="print full per-frame before/after JSON to stdout")
    parser.add_argument("--min-confidence", type=float, default=DEFAULT_MIN_CANDIDATE_CONFIDENCE,
                        help="minimum bound-object confidence for a candidate slot (default 0.7)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    result = replay_all(min_candidate_confidence=args.min_confidence)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

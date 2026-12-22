"""mainpath wiring r884 — 把规则判官 / 三态决策 / 告警防抖 / 失败人审 接进在线 analyze。

接了什么（见 reports/fusion/qa/WIRING_MAINPATH_r884.md）：
1. **失败不再静默**：非 mock 模式下 `analysis_errors` 非空 → 追加一条 ``analysis_failed``
   伪 finding（status=uncertain, needs_human_review=True, human_review_reason=analysis_failed,
   source=analysis_error）→ 随 import_report 进 events 表与复核队列；响应带 analysis_errors。
2. **规则判官（risk_judge_mainpath.judge_risks）作为决策层**：对每条 finding 构造 claim
   （auto 资格来自在线 coverage/PPE/可信门；status 非 confirmed 一律不得 auto），跑 judge，
   每条 finding 标注 ``frame_decision`` / ``decision`` / ``decision_reasons`` / ``judge_decision``
   / ``routing``。判官 waived/suppressed 的条目不会被删，而是保守地转人审（或 ppe 按在线门）。
3. **三态**：``auto_candidate`` / ``human_review_required`` / ``no_candidate``。
   auto_candidate **不是 confirmed**：不改 finding.status，不设 confirmed，只作路由标签。
4. **告警防抖**：同一 camera 连续 ``alert_debounce_frames``（默认 2；高风险可 1 帧）帧
   auto_candidate → 产生 shadow 告警候选（pending_human_confirmation，不自动确认）；
   用户开启 ``notify_enabled`` 并填写 webhook 时，``alert_triggered`` 会经后台队列 POST
   一条仅摘要的通知（PREFS-01），投递结果写入 ``alerts.jsonl`` / ``notifications.jsonl``。
   状态落 ``reports/alerts_r884/state.json``，候选落 ``alerts.jsonl``，并写进响应。
5. **偏好读取**：若 ``src/preferences.py`` 已落盘，读 human_review_enabled /
   alert_debounce_frames / high_risk_immediate；读不到用默认（True / 2 / False）。
   环境变量 SAFETY_HUMAN_REVIEW_ENABLED / SAFETY_ALERT_DEBOUNCE_FRAMES 可覆盖（测试/回滚）。

没接什么：完整 MainpathOrchestrator replay 状态机（逐帧 track 时间线、rollback、AlertEscalation
的 reminder/ack/reopen）仍是离线原型；这里只接「决策 + 写 event + 防抖告警候选」最小主链。
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

try:  # 包内
    from .risk_judge_mainpath import CORE7, judge_risks
    from .shadow_evidence_store import alert_record_digest
except ImportError:  # src/ 在 sys.path
    from risk_judge_mainpath import CORE7, judge_risks  # type: ignore[no-redef]
    from shadow_evidence_store import alert_record_digest  # type: ignore[no-redef]

SCHEMA = "mainpath-wiring-r884-v1"
AUTO = "auto_candidate"
HUMAN = "human_review_required"
NONE = "no_candidate"
SUPPRESSED = "suppressed"
ANALYSIS_FAILED = "analysis_failed"
ALERT_SCHEMA = "alert-candidate-r884-v1"
STATE_SCHEMA = "alert-debounce-r884-v1"

DEFAULT_DEBOUNCE_FRAMES = 2
DEFAULT_HIGH_RISK_IMMEDIATE = False
DEFAULT_HUMAN_REVIEW_ENABLED = True

_CORE7 = set(CORE7)

# r895：wire_analysis 每次请求都会 new AlertDebouncer，实例锁互不排斥（r891-C/r893）。
# 同一 state.json 路径在进程内共用一把锁，保证 _load()→改→_save() 原子。
_DEBOUNCE_LOCKS: Dict[str, threading.Lock] = {}
_DEBOUNCE_LOCKS_GUARD = threading.Lock()


def _shared_debounce_lock(state_path: Path) -> threading.Lock:
    key = os.path.normcase(os.path.abspath(str(state_path)))
    with _DEBOUNCE_LOCKS_GUARD:
        lock = _DEBOUNCE_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _DEBOUNCE_LOCKS[key] = lock
        return lock


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return bool(value)
    raw = str(value).strip().lower()
    if raw in {"1", "true", "yes", "on", "y"}:
        return True
    if raw in {"0", "false", "no", "off", "n"}:
        return False
    return default


# ---------------------------------------------------------------------------
# 偏好（可选依赖 src/preferences.py；读不到就用默认）
# ---------------------------------------------------------------------------


def load_preferences() -> Dict[str, Any]:
    """尽量读 prefs-cost-r885 落盘的 preferences；任何异常都退回空 dict（默认值生效）。"""
    for module_name in ("preferences_r885", "preferences"):
        try:
            module = __import__(module_name)
        except Exception:
            continue
        for name in ("load", "load_preferences", "get_preferences", "load_prefs", "read_preferences"):
            fn = getattr(module, name, None)
            if callable(fn):
                try:
                    value = fn()
                    if isinstance(value, Mapping):
                        return dict(value)
                except Exception:
                    continue
        for name in ("PREFERENCES", "DEFAULTS", "DEFAULT_PREFERENCES"):
            value = getattr(module, name, None)
            if isinstance(value, Mapping):
                return dict(value)
    return {}


def effective_prefs(overrides: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    prefs = load_preferences()
    env = os.environ
    out = {
        "human_review_enabled": _bool(
            env.get("SAFETY_HUMAN_REVIEW_ENABLED"),
            _bool(prefs.get("human_review_enabled"), DEFAULT_HUMAN_REVIEW_ENABLED),
        ),
        "alert_debounce_frames": DEFAULT_DEBOUNCE_FRAMES,
        "high_risk_immediate": _bool(prefs.get("high_risk_immediate"), DEFAULT_HIGH_RISK_IMMEDIATE),
        "notify_enabled": _bool(prefs.get("notify_enabled"), False),
        "notify_webhook": str(prefs.get("notify_webhook") or ""),
        "source": "defaults" if not prefs else "preferences",
    }
    try:
        out["alert_debounce_frames"] = max(1, int(prefs.get("alert_debounce_frames", DEFAULT_DEBOUNCE_FRAMES)))
    except (TypeError, ValueError):
        out["alert_debounce_frames"] = DEFAULT_DEBOUNCE_FRAMES
    if str(env.get("SAFETY_ALERT_DEBOUNCE_FRAMES") or "").strip().isdigit():
        out["alert_debounce_frames"] = max(1, int(str(env["SAFETY_ALERT_DEBOUNCE_FRAMES"]).strip()))
    if isinstance(overrides, Mapping):
        if overrides.get("human_review_enabled") is not None:
            out["human_review_enabled"] = _bool(overrides["human_review_enabled"], out["human_review_enabled"])
        if overrides.get("alert_debounce_frames") is not None:
            try:
                out["alert_debounce_frames"] = max(1, int(overrides["alert_debounce_frames"]))
            except (TypeError, ValueError):
                pass
        if overrides.get("high_risk_immediate") is not None:
            out["high_risk_immediate"] = _bool(overrides["high_risk_immediate"], out["high_risk_immediate"])
        if overrides.get("notify_enabled") is not None:
            out["notify_enabled"] = _bool(overrides["notify_enabled"], out["notify_enabled"])
        if overrides.get("notify_webhook") is not None:
            hook = overrides["notify_webhook"]
            out["notify_webhook"] = hook if isinstance(hook, str) else ""
    return out


# ---------------------------------------------------------------------------
# 失败人审事件
# ---------------------------------------------------------------------------


def build_analysis_failed_finding(
    errors: Sequence[Any],
    *,
    routing: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """非 mock 的分析失败兜底伪 finding（analysis_failed / llm_error）。"""
    errs = [str(e).strip() for e in (errors or []) if str(e).strip()]
    brief = "；".join(errs)
    if len(brief) > 1500:
        brief = brief[:1497] + "…"
    routing_s = compact_routing(routing)
    return {
        "finding_id": "analysis_failed",
        "risk_type": ANALYSIS_FAILED,
        "severity": "high",
        "evidence": "本次分析未完成（模型调用失败/超时/限流或内部错误），不能当作「未发现风险」。错误：" + brief,
        "location": "整帧",
        "time_range": "unknown",
        "confidence": 0.0,
        "recommendation": "不要据此判定现场安全。请检查模型配置与网络后重试，或人工直接复核原始图片/视频。",
        "uncertainty": "模型未成功返回结论；该条是 r884 失败兜底事件，不是视觉风险结论。",
        "status": "uncertain",
        "source_image": "",
        "rule_ids": [],
        "case_ids": [],
        "rule_id": "analysis_failed_r884",
        "needs_human_review": True,
        "human_review_reason": "analysis_failed",
        "human_review_prompt": "本次模型调用失败，未形成视觉结论。请人工查看原图，或修复模型后重试。",
        "analysis_failed": True,
        "error_kind": "llm_error",
        "source": "analysis_error",
        "coverage_status": "analysis_failed",
        "coverage_gap": False,
        "auto_decision_allowed": False,
        "frame_decision": HUMAN,
        "decision": HUMAN,
        "decision_reasons": ["analysis_failed", "llm_error"],
        "auto_confirm": False,
        "confirmed": False,
        "routing": routing_s,
        "analysis_errors": errs,
    }


# ---------------------------------------------------------------------------
# 判官 + 三态
# ---------------------------------------------------------------------------


def _dedupe(items: Iterable[Any]) -> List[Any]:
    out: List[Any] = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def _prefs_human_review_gate(decision: Mapping[str, Any], human_review_enabled: bool) -> Dict[str, Any]:
    """PREFS-13：human_review gate 单一来源 = preferences_r885.apply_human_review_gate。

    函数内 import（而不是模块顶部别名）保证测试可 monkeypatch 到真实调用；同时
    兼容 ``src`` 目录直接加入 sys.path 和包内相对导入两种方式。
    """
    try:
        from .preferences_r885 import apply_human_review_gate
    except ImportError:  # src/ 在 sys.path
        from preferences_r885 import apply_human_review_gate
    return apply_human_review_gate(decision, {"human_review_enabled": bool(human_review_enabled)})


def _prefs_effective_debounce_frames(
    base_frames: int, high_risk_immediate: bool, high_risk: bool
) -> int:
    """PREFS-13：防抖所需帧数单一来源 = preferences_r885.effective_debounce_frames。"""
    try:
        from .preferences_r885 import effective_debounce_frames
    except ImportError:  # src/ 在 sys.path
        from preferences_r885 import effective_debounce_frames
    return int(effective_debounce_frames(
        {"alert_debounce_frames": int(base_frames), "high_risk_immediate": bool(high_risk_immediate)},
        high_risk=bool(high_risk),
    ))


def _claim_for(finding: Mapping[str, Any], index: int) -> Dict[str, Any]:
    status = str(finding.get("status") or "").strip().lower()
    auto_gate = bool(
        finding.get("auto_decision_allowed") is True
        and status == "confirmed"
        and not finding.get("needs_human_review")
    )
    facts = finding.get("rule_facts")
    if not isinstance(facts, Mapping):
        facts = {}
    return {
        "candidate_id": str(finding.get("finding_id") or finding.get("rule_id") or f"f{index}")[:80],
        "risk_type": str(finding.get("risk_type") or "").strip(),
        "source": str(finding.get("source") or "online_pipeline"),
        "prediction_status": "yes" if status == "confirmed" else "partial",
        "auto_decision_allowed": bool(auto_gate),
        "confidence": finding.get("confidence"),
        "evidence": str(finding.get("evidence") or ""),
        "facts": dict(facts),
    }


def _gate_reasons(finding: Mapping[str, Any]) -> List[str]:
    status = str(finding.get("status") or "").strip().lower()
    reasons: List[str] = []
    if finding.get("coverage_gap") or str(finding.get("coverage_status") or "") in {"coverage_gap", "unmapped"}:
        reasons.append("coverage_gate_human_review")
    if finding.get("needs_human_review"):
        reasons.append("upstream_needs_human_review")
    if status == "uncertain":
        reasons.append("upstream_uncertain")
    elif status == "warning":
        reasons.append("upstream_warning_not_confirmed")
    elif status != "confirmed":
        reasons.append(f"status_not_confirmed:{status or 'unknown'}")
    if finding.get("auto_decision_allowed") is not True:
        reasons.append("auto_decision_not_allowed")
    return reasons


def judge_and_annotate(
    findings: Sequence[Mapping[str, Any]],
    *,
    mode: str = "api",
    human_review_enabled: bool = True,
) -> Dict[str, Any]:
    """对 finding 列表跑规则判官并标注三态。**不修改入参**，返回新列表。"""
    simulated = str(mode or "").strip().lower() == "mock"
    out: List[Dict[str, Any]] = []
    claims: List[Dict[str, Any]] = []
    claim_positions: List[int] = []
    judge_raw: Dict[str, Any] = {"decision": None, "risk_types": [], "per_type": {}, "reasons": [], "requires_human": None}
    judge_error = ""

    if simulated:
        # 模拟结果永远不能当作可自动确认的结论；但也不改动 upstream 的 needs_human_review 语义
        # （r864/OLD 测试断言 mock 下 summary.needs_human_review 保持原值）。
        for finding in findings:
            f2 = dict(finding)
            rt = str(f2.get("risk_type") or "")
            status = str(f2.get("status") or "").strip().lower()
            if status == "rejected":
                f2.update({"frame_decision": SUPPRESSED, "decision": SUPPRESSED,
                           "decision_reasons": ["upstream_rejected"], "auto_confirm": False, "confirmed": False})
            elif rt == ANALYSIS_FAILED:
                f2.update({"frame_decision": HUMAN, "decision": HUMAN,
                           "decision_reasons": ["analysis_failed"], "auto_confirm": False, "confirmed": False})
            else:
                reasons = ["mock_simulated_output_not_confirmable"]
                if f2.get("needs_human_review"):
                    reasons.append("upstream_needs_human_review")
                f2.update({"frame_decision": HUMAN, "decision": HUMAN, "decision_reasons": reasons,
                           "judge_decision": "mock_not_judged", "judge_reasons": [],
                           "auto_confirm": False, "confirmed": False})
            out.append(f2)
        decision = HUMAN if any(f.get("frame_decision") == HUMAN for f in out) else NONE
        reasons = ["mock_simulated_output_not_confirmable"] if decision == HUMAN else ["no_risk_candidates"]
        human_review_gate = None
        if decision == HUMAN:
            # PREFS-13：gate 判定与 gate 记录都来自 preferences_r885.apply_human_review_gate，
            # 这里只按它返回的结果同步各 finding（不再自写 enabled/applied 规则）。
            gated = _prefs_human_review_gate(
                {"frame_decision": decision, "decision": decision, "reasons": list(reasons),
                 "human_review_required": True},
                human_review_enabled,
            )
            human_review_gate = gated.get("human_review_gate")
            if gated.get("frame_decision") == "record_only":
                marker = "human_review_disabled:record_only"
                for f2 in out:
                    if f2.get("frame_decision") == HUMAN:
                        f2["frame_decision"] = "record_only"
                        f2["decision"] = "record_only"
                        f2["record_only"] = True
                        f2["decision_reasons"] = _dedupe(list(f2.get("decision_reasons") or []) + [marker])
                decision = "record_only"
                reasons = list(gated.get("reasons") or [])
        return {
            "findings": out, "decision": decision, "decision_reasons": reasons,
            "counts": _decision_counts(out),
            "judge": {"called": False, "mode": "mock", "decision": None, "reasons": ["mock_not_judged"],
                      "risk_types": [], "per_type": {}, "claims": 0, "error": ""},
            "human_review_gate": human_review_gate,
        }

    # ---- 真实模式：先收集 claim，再一次性过规则判官 ----
    for index, finding in enumerate(findings):
        f2 = dict(finding)
        rt = str(f2.get("risk_type") or "").strip()
        status = str(f2.get("status") or "").strip().lower()
        if rt == ANALYSIS_FAILED:
            f2.update({
                "frame_decision": HUMAN, "decision": HUMAN, "decision_reasons": ["analysis_failed", "llm_error"],
                "judge_decision": "not_judged_analysis_failed", "auto_decision_allowed": False,
                "auto_confirm": False, "confirmed": False,
            })
            out.append(f2)
            continue
        if status == "rejected":
            f2.update({"frame_decision": SUPPRESSED, "decision": SUPPRESSED,
                       "decision_reasons": ["upstream_rejected"], "auto_confirm": False, "confirmed": False})
            out.append(f2)
            continue
        claims.append(_claim_for(f2, index))
        out.append(f2)
        claim_positions.append(len(out) - 1)

    if claims:
        try:
            judge_raw = judge_risks(claims)
        except Exception as exc:  # noqa: BLE001 - 判官异常必须 fail-closed 到人审
            judge_error = f"{type(exc).__name__}: {exc}"[:200]
            judge_raw = {"decision": "human_review", "risk_types": [], "per_type": {},
                         "reasons": ["judge_error"], "requires_human": True}

    per_type = judge_raw.get("per_type") if isinstance(judge_raw.get("per_type"), Mapping) else {}
    judge_reasons_all = [str(r) for r in (judge_raw.get("reasons") or [])]
    claim_outcomes = judge_raw.get("claim_outcomes") if isinstance(judge_raw.get("claim_outcomes"), list) else None

    for claim_index, (claim, pos) in enumerate(zip(claims, claim_positions)):
        f2 = out[pos]
        rt = claim["risk_type"]
        gates = _gate_reasons(f2)
        auto_gate = bool(claim.get("auto_decision_allowed"))
        # R2-MP-01：优先用 judge 的逐 claim 结果。per_type 是同 risk_type 的聚合，
        # 把聚合 entry 回填给每一条会把被 suppressed 的同类 finding 带飞成 auto。
        claim_outcome = None
        if claim_outcomes is not None and claim_index < len(claim_outcomes):
            _co = claim_outcomes[claim_index]
            if isinstance(_co, Mapping):
                claim_outcome = _co
        if claim_outcome is not None:
            _cd = str(claim_outcome.get("decision") or "")
            entry = None if _cd in ("suppressed", "waived") else {
                "decision": _cd,
                "reasons": [str(x) for x in (claim_outcome.get("reasons") or [])],
            }
        else:
            entry = per_type.get(rt) if isinstance(per_type.get(rt), Mapping) else None
        if judge_error:
            # R2-MP-02：判官异常时必须全部 fail-closed 到人审；旧代码在 entry is None 时
            # 对 ppe_missing 走 waived 分支仍可能 auto_candidate。
            judge_decision = "judge_error"
            jr = ["judge_error"]
            decision = HUMAN
            reasons = list(jr) + list(gates) + ["judge_failed_closed"]
            entry = None
            reasons = _dedupe(reasons)
            f2["frame_decision"] = decision
            f2["decision"] = decision
            f2["decision_reasons"] = reasons
            f2["judge_decision"] = judge_decision
            f2["judge_reasons"] = jr
            f2["auto_confirm"] = False
            f2["confirmed"] = False
            if human_review_enabled:
                f2["mainpath_human_review"] = True
                if not str(f2.get("human_review_reason") or "").strip():
                    f2["human_review_reason"] = reasons[0] if reasons else "mainpath_human_review_required"
            continue
        if entry is not None:
            jd = str(entry.get("decision") or "")
            jr = [str(x) for x in (entry.get("reasons") or [])]
            if jd == "auto_candidate" and auto_gate and not gates:
                decision = AUTO
                reasons = jr or ["vlm_prediction_mapped_" + rt]
            else:
                decision = HUMAN
                reasons = list(jr) or ["judge_requires_human_review"]
                if jd == "auto_candidate" and not (auto_gate and not gates):
                    reasons.append("online_gate_disallows_auto")
                if jd == "abstain":
                    reasons.append("judge_abstain")
                reasons.extend(gates)
            judge_decision = jd
        elif rt == "ppe_missing":
            # r773：判官对 ppe_missing 一律 waived（由在线 high_risk_experiment 开关管）；
            # 在线已过 PPE 豁免门，这里沿用在线门：允许 auto 的才 auto，否则人审。
            judge_decision = "waived"
            jr = ["r773_ppe_missing_waived"]
            if auto_gate and not gates:
                decision = AUTO
                reasons = jr
            else:
                decision = HUMAN
                reasons = jr + (gates or ["online_gate_disallows_auto"])
        elif rt in _CORE7:
            # 判官 suppressed（例如试剂标签可读 / 在用器皿未贴标）→ 与在线 finding 冲突，交人审。
            judge_decision = "suppressed"
            jr = [f"judge_suppressed_or_waived_{rt}"]
            decision = HUMAN
            reasons = jr + (["judge_disagrees_with_online_finding", "online_gate_disallows_auto"] + gates)
        else:
            judge_decision = "not_in_core7"
            jr = ["risk_type_outside_mainpath_core7"]
            decision = HUMAN
            reasons = jr + (gates or ["unmapped_risk_type"])

        reasons = _dedupe(reasons)
        f2["frame_decision"] = decision
        f2["decision"] = decision
        f2["decision_reasons"] = reasons
        f2["judge_decision"] = judge_decision
        f2["judge_reasons"] = jr
        f2["auto_confirm"] = False
        f2["confirmed"] = False
        if decision == HUMAN and human_review_enabled:
            # 保留 upstream needs_human_review 的原义（r864 旧断言 / 摘要口径不被改写）；
            # 用 mainpath_human_review + human_review_reason 让判官判人审的条目进复核队列。
            f2["mainpath_human_review"] = True
            if not str(f2.get("human_review_reason") or "").strip():
                f2["human_review_reason"] = reasons[0] if reasons else "mainpath_human_review_required"

    live = [f for f in out if f.get("frame_decision") in (AUTO, HUMAN, NONE)]
    if any(f.get("frame_decision") == HUMAN for f in live):
        decision = HUMAN
    elif any(f.get("frame_decision") == AUTO for f in live):
        decision = AUTO
    else:
        decision = NONE

    reasons: List[str] = []
    if decision == HUMAN:
        for f in live:
            if f.get("frame_decision") == HUMAN:
                reasons.extend(str(r) for r in (f.get("decision_reasons") or []))
        reasons = _dedupe(reasons) or ["human_review_required"]
    elif decision == AUTO:
        for f in live:
            reasons.extend(str(r) for r in (f.get("decision_reasons") or []))
        reasons = _dedupe(reasons + ["all_candidates_auto_only_after_gate"])
    else:
        reasons = ["no_risk_candidate"] + (["judge:" + str(judge_raw.get("decision") or "none")] if claims or judge_error else [])
    reasons.append("frame_route:" + decision)

    # ---- 人工复核 gate：PREFS-13 起调用 preferences_r885.apply_human_review_gate（唯一来源）----
    # human_review_enabled=false 时 human_review_required → record_only
    # （只记录、不入队、不告警、绝不自动升级为 auto_candidate）。本文件只负责把
    # prefs 的帧级结论同步到各 finding / reasons，不再自写 enabled/applied 规则。
    human_review_gate = None
    if decision == HUMAN:
        base_reasons = [r for r in reasons if not str(r).startswith("frame_route:")]
        gated = _prefs_human_review_gate(
            {"frame_decision": decision, "decision": decision, "reasons": base_reasons,
             "human_review_required": True},
            human_review_enabled,
        )
        human_review_gate = gated.get("human_review_gate")
        if gated.get("frame_decision") == "record_only":
            marker = "human_review_disabled:record_only"
            for f2 in out:
                if f2.get("frame_decision") == HUMAN:
                    f2["frame_decision"] = "record_only"
                    f2["decision"] = "record_only"
                    f2["record_only"] = True
                    f2["needs_human_review"] = False
                    f2["mainpath_human_review"] = True
                    f2["decision_reasons"] = _dedupe(list(f2.get("decision_reasons") or []) + [marker])
            reasons = [marker] + base_reasons + ["frame_route:record_only"]
            decision = "record_only"
    return {
        "findings": out, "decision": decision, "decision_reasons": _dedupe(reasons),
        "counts": _decision_counts(out),
        "judge": _judge_brief(judge_raw, len(claims), judge_error),
        "human_review_gate": human_review_gate,
    }


def _decision_counts(findings: Sequence[Mapping[str, Any]]) -> Dict[str, int]:
    counts = {AUTO: 0, HUMAN: 0, NONE: 0, SUPPRESSED: 0, "record_only": 0, "analysis_failed": 0}
    for f in findings:
        if f.get("risk_type") == ANALYSIS_FAILED:
            counts["analysis_failed"] += 1
            # r896 P2-PIPE-09：analysis_failed 是独立类别，不是 HUMAN 的又一次计数。
            # 否则 1 条失败伪 finding 会让 counts 合计 = 2（各 bucket 必须互斥）。
            continue
        key = str(f.get("frame_decision") or "")
        if key in counts:
            counts[key] += 1
    return counts


def _judge_brief(judge_raw: Mapping[str, Any], n_claims: int, error: str) -> Dict[str, Any]:
    return {
        "called": bool(n_claims),
        "mode": "risk_judge_mainpath.judge_risks",
        "decision": judge_raw.get("decision"),
        "risk_types": list(judge_raw.get("risk_types") or []),
        "reasons": [str(r) for r in (judge_raw.get("reasons") or [])],
        "requires_human": judge_raw.get("requires_human"),
        "per_type": judge_raw.get("per_type") or {},
        "claims": n_claims,
        "error": error,
    }


# ---------------------------------------------------------------------------
# 告警防抖（shadow only：只落候选，不发真实通知、不自动确认）
# ---------------------------------------------------------------------------

UPLOAD_SCOPE_PREFIX = "upload:"


def upload_debounce_camera(report_id: str) -> str:
    """r895：未显式给 camera_id 的单次上传用独立防抖 scope（不再共享 'default'）。"""
    rid = str(report_id or "").strip()
    if not rid:
        return "default"
    scope = UPLOAD_SCOPE_PREFIX + rid
    if len(scope) > 120:
        scope = UPLOAD_SCOPE_PREFIX + hashlib.sha1(rid.encode("utf-8")).hexdigest()[:32]
    return scope


class AlertDebouncer:
    """按 camera 记连续 auto_candidate 帧；达到阈值 → 写 shadow 告警候选。

    持久化：``<base_dir>/state.json``（每 camera 的 streak/active/last_report_id）与
    ``<base_dir>/alerts.jsonl``（只追加）。线程安全：同一 state.json 路径的所有实例
    共用一把进程内锁（r895），state 原子替换。

    ``observe`` 的 ``content_hash`` / ``independent`` 用来排除「同一帧重复送审 / 缓存命中 /
    neardup 合并帧」：这些帧不涨 streak（也不 reset），避免 1 次独立判定被凑成连续 2 帧。
    """

    def __init__(self, base_dir: str | os.PathLike[str], debounce_frames: int = DEFAULT_DEBOUNCE_FRAMES):
        self.base_dir = Path(base_dir)
        self.state_path = self.base_dir / "state.json"
        self.alerts_path = self.base_dir / "alerts.jsonl"
        self.debounce_frames = max(1, int(debounce_frames))
        self._lock = _shared_debounce_lock(self.state_path)

    def _load(self) -> Dict[str, Any]:
        if not self.state_path.exists():
            return {"schema": STATE_SCHEMA, "cameras": {}}
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("cameras"), dict):
                return data
        except (OSError, json.JSONDecodeError, ValueError):
            pass
        return {"schema": STATE_SCHEMA, "cameras": {}, "recovered_from_corrupt": True}

    def _save(self, state: Mapping[str, Any]) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.state_path)

    def recent_alerts(self, limit: int = 20) -> List[Dict[str, Any]]:
        if not self.alerts_path.exists():
            return []
        rows: List[Dict[str, Any]] = []
        try:
            for line in self.alerts_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(item, dict):
                    rows.append(item)
        except OSError:
            return []
        return rows[-max(1, int(limit)):]

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            state = self._load()
            alerts = self.recent_alerts(50)
        return {"schema": STATE_SCHEMA, "debounce_frames": self.debounce_frames,
                "cameras": state.get("cameras") or {}, "alerts": alerts}

    def observe(
        self,
        *,
        camera_id: str = "default",
        report_id: str = "",
        decision: str = NONE,
        risk_types: Sequence[str] = (),
        high_risk: bool = False,
        debounce_frames: Optional[int] = None,
        high_risk_immediate: bool = False,
        now: Optional[str] = None,
        content_hash: str = "",
        independent: bool = True,
    ) -> Dict[str, Any]:
        camera = str(camera_id or "default").strip()[:120] or "default"
        report = str(report_id or "").strip()
        decision = str(decision or NONE)
        base_frames = max(1, int(debounce_frames if debounce_frames is not None else self.debounce_frames))
        # PREFS-13：所需帧数只由 preferences_r885.effective_debounce_frames 决定；
        # 这里不再复写 `1 if (high_risk_immediate and high_risk) else base_frames`。
        required = _prefs_effective_debounce_frames(base_frames, high_risk_immediate, high_risk)
        now_iso = now or _now_iso()
        risk_types = sorted({str(x) for x in (risk_types or []) if str(x).strip()})
        frame_hash = str(content_hash or "").strip()[:128]
        is_independent = _bool(independent, True)
        with self._lock:
            state = self._load()
            cameras = state.setdefault("cameras", {})
            cam = cameras.get(camera)
            if not isinstance(cam, dict):
                cam = {"streak": 0, "alert_active": False, "active_alert_id": None,
                       "last_report_id": "", "last_decision": "", "last_ts": ""}
            prev_streak = int(cam.get("streak") or 0)
            prev_active = bool(cam.get("alert_active"))

            def _unchanged(*, duplicate: bool, independent_evidence: bool,
                           idempotent: bool = False) -> Dict[str, Any]:
                """r895：不改变 streak 的返回（幂等重试 / 同帧重复 / 非独立帧）。"""
                return {
                    "camera_id": camera, "report_id": report, "decision": decision,
                    "required_frames": required, "consecutive_auto_frames": prev_streak,
                    "previous_streak": prev_streak, "alert_active": prev_active,
                    "alert_triggered": False, "alert_id": cam.get("active_alert_id"),
                    "alert_triggered_this_frame": False,
                    "alert_candidate_after_debounce": prev_active,
                    "alert_status": "pending_human_confirmation" if prev_active else None,
                    "record_digest": str(cam.get("active_alert_digest") or "") if prev_active else "",
                    "state": "alert_candidate" if prev_active else ("accumulating" if prev_streak else "reset"),
                    "high_risk_immediate": bool(high_risk_immediate), "shadow_only": True,
                    "idempotent": idempotent, "counted": False, "duplicate_frame": duplicate,
                    "evidence_independent": independent_evidence, "content_hash": frame_hash,
                }

            if report and cam.get("last_report_id") == report:
                # 同一报告重复提交（重试/幂等）：不重复计帧、不重复告警
                return _unchanged(duplicate=True, independent_evidence=False, idempotent=True)
            if not is_independent:
                # 缓存命中 / neardup 合并帧沿用上一份判定，不是新证据：不涨 streak、也不 reset
                # （否则会打断正在累计的同一条判定链）。
                return _unchanged(duplicate=True, independent_evidence=False)
            if decision == AUTO and frame_hash and frame_hash == str(cam.get("last_frame_hash") or "") \
                    and prev_streak > 0:
                # 不同 report_id 但内容哈希与上一张已计 auto 帧相同 = 同一帧重复送审，只算 1 次。
                return _unchanged(duplicate=True, independent_evidence=False)
            # r896 PIPE-05：streak 必须按「本轮出现的风险类型并集」连续，不能把两个
            # 无关风险各自的一次 auto 拼成 2 帧。空 risk_types 的旧调用方按通配保留
            # 原行为（如 test_debounce_r895 里只测 hash/clock、不传类型的用例）。
            prev_types = {str(x) for x in (cam.get("streak_risk_types") or []) if str(x).strip()}
            current_types = set(risk_types)
            if decision == AUTO:
                if prev_streak > 0 and current_types and prev_types and current_types.isdisjoint(prev_types):
                    streak = 1  # 新类型序列从本帧开始
                    streak_types = sorted(current_types)
                else:
                    streak = prev_streak + 1
                    streak_types = sorted(prev_types | current_types) if prev_streak > 0 else sorted(current_types)
            else:
                streak = 0
                streak_types = []
            alert_active = bool(decision == AUTO and streak >= required)
            triggered = bool(alert_active and not prev_active)
            alert_id = cam.get("active_alert_id") if alert_active else None
            alert_digest = ""
            if triggered:
                # R11-EVAL-09：秒级时间 + 默认 report="" 同秒两次触发会撞 ID → 加随机 uuid 保证唯一
                alert_id = "ALERT-" + hashlib.sha1(
                    f"{camera}|{report}|{now_iso}|{uuid.uuid4().hex}".encode("utf-8")
                ).hexdigest()[:12]
                record = {
                    "schema": ALERT_SCHEMA,
                    "alert_id": alert_id,
                    "camera_id": camera,
                    "report_id": report,
                    "risk_types": streak_types,
                    "status": "pending_human_confirmation",
                    "confirmed": False,
                    "confirmed_findings": 0,
                    "auto_confirm": False,
                    "shadow_only": True,
                    "created_at": now_iso,
                    "consecutive_auto_frames": streak,
                    "required_frames": required,
                    "high_risk_immediate": bool(high_risk_immediate),
                    "content_hash": frame_hash,
                    "note": "r884 防抖告警候选：待人工确认，不自动确认；仅用户开启 notify_enabled 后异步发送摘要 webhook。",
                }
                # EA-08: the ledger run record stores this digest; later alert row edits
                # no longer verify against the immutable run evidence.
                alert_digest = alert_record_digest(record)
                self.base_dir.mkdir(parents=True, exist_ok=True)
                with self.alerts_path.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            elif alert_active:
                alert_digest = str(cam.get("active_alert_digest") or "")
            if not alert_active:
                alert_id = None
            cam.update({
                "streak": streak, "alert_active": alert_active, "active_alert_id": alert_id,
                "active_alert_digest": alert_digest if alert_active else None,
                "last_report_id": report or cam.get("last_report_id") or "",
                "last_decision": decision, "last_ts": now_iso,
                "high_risk_immediate": bool(high_risk_immediate),
                "last_frame_hash": frame_hash if decision == AUTO else "",
                "streak_risk_types": streak_types,
            })
            cameras[camera] = cam
            state["schema"] = STATE_SCHEMA
            state["updated_at"] = now_iso
            self._save(state)
        return {
            "camera_id": camera, "report_id": report, "decision": decision,
            "risk_types": streak_types,
            "required_frames": required, "consecutive_auto_frames": streak,
            "previous_streak": prev_streak,
            "alert_active": alert_active, "alert_triggered": triggered,
            "alert_triggered_this_frame": triggered,
            "alert_candidate_after_debounce": alert_active,
            "alert_id": alert_id,
            "alert_status": "pending_human_confirmation" if alert_active else None,
            "record_digest": alert_digest if alert_active else "",
            "state": "alert_candidate" if alert_active else ("accumulating" if streak else "reset"),
            "high_risk_immediate": bool(high_risk_immediate), "shadow_only": True,
            "idempotent": False, "counted": bool(decision == AUTO), "duplicate_frame": False,
            "evidence_independent": True, "content_hash": frame_hash,
        }


# ---------------------------------------------------------------------------
# routing 摘要
# ---------------------------------------------------------------------------


def compact_routing(dispatch: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """把 report.config.dispatch（完整 routing_log）压成响应/事件里的小摘要。"""
    if not isinstance(dispatch, Mapping) or not dispatch:
        return {}
    logs = dispatch.get("routing_log") if isinstance(dispatch.get("routing_log"), list) else []
    calls = []
    for log in logs:
        if not isinstance(log, Mapping):
            continue
        attempts = log.get("attempts") if isinstance(log.get("attempts"), list) else []
        calls.append({
            "task": log.get("task"),
            "chosen": log.get("chosen"),
            "model_used": log.get("chosen"),
            "mode": log.get("mode") or "dispatch",
            "attempts": len(attempts),
            "tried": [a.get("backend") for a in attempts if isinstance(a, Mapping)],
            "error_kinds": [a.get("error_kind") or "ok" for a in attempts if isinstance(a, Mapping)],
            "fallback_used": bool(log.get("fallback_used")),
            "fallback": log.get("fallback"),
            "latency_s": log.get("total_latency_s"),
            "reason": log.get("reason"),
        })
    return {
        "enabled": bool(dispatch.get("enabled", True)),
        "policy": dispatch.get("policy"),
        "policy_hint": dispatch.get("policy_hint"),
        "configured_model": dispatch.get("configured_model"),
        "model_used": dispatch.get("model_used"),
        "calls": len(calls),
        "attempts_total": dispatch.get("attempts_total", sum(c["attempts"] for c in calls)),
        "fallback_used": bool(dispatch.get("fallback_used")),
        "fallback": dispatch.get("fallback"),
        "failed_calls": dispatch.get("failed_calls", 0),
        "total_latency_s": dispatch.get("total_latency_s"),
        "candidate_order": list(dispatch.get("candidate_order") or []),
        "call_log": calls,
    }


def _build_routing(payload: Mapping[str, Any], *, force_mock: bool, has_api_key: Optional[bool]) -> Dict[str, Any]:
    config = payload.get("config") if isinstance(payload.get("config"), Mapping) else {}
    dispatch = config.get("dispatch") if isinstance(config.get("dispatch"), Mapping) else None
    mode = str(payload.get("mode") or "mock")
    simulated = mode.strip().lower() == "mock"
    if dispatch and dispatch.get("enabled"):
        routing = compact_routing(dispatch)
        routing.update({
            "schema": SCHEMA + "-routing",
            "mode": mode,
            "simulated": simulated,
            "configured": True,
            "explicit_mock": bool(force_mock),
            "source": "dispatcher_r880",
        })
        # 顶层也用完整 routing_log 便于事后审计（体积可接受；不含 prompt/key/图片）
        routing["routing_log"] = dispatch.get("routing_log") or []
        routing["excluded"] = dispatch.get("excluded") or []
        routing["model_options"] = dispatch.get("model_options") or []
        routing["notes"] = dispatch.get("notes") or {}
        errs_present = [str(e).strip() for e in (payload.get("analysis_errors") or []) if str(e).strip()]
        if errs_present and not simulated:
            # 有 analysis_errors（可能是非调度类内部错误）→ 顶层路由兜底也必须指向人审
            routing["fallback"] = routing.get("fallback") or "human_review"
            routing["ok"] = False
            routing["analysis_failed"] = True
        return routing
    if simulated:
        unconfigured = bool(not force_mock and not has_api_key)
        return {
            "schema": SCHEMA + "-routing",
            "enabled": False, "mode": "mock", "simulated": True,
            "configured": bool(has_api_key), "explicit_mock": bool(force_mock),
            "unconfigured": unconfigured, "policy": None,
            "model_used": None,
            "configured_model": (config.get("model") if isinstance(config, Mapping) else None),
            "calls": 0, "attempts_total": 0, "fallback_used": False, "fallback": None,
            "call_log": [], "routing_log": [],
            "reason": (
                "请求显式 mock=true：本次为演示模式，未调用真实模型" if force_mock else
                "未配置 API Key，本次回落到演示(mock)模式：结果不是真实识别，不能当作安全结论"
                if unconfigured else "mock 模式：未调用真实模型"
            ),
        }
    model = config.get("model") if isinstance(config, Mapping) else None
    return {
        "schema": SCHEMA + "-routing",
        "enabled": False, "mode": mode, "simulated": False,
        "configured": bool(has_api_key), "explicit_mock": False,
        "policy": None, "model_used": model, "configured_model": model,
        "calls": 0, "attempts_total": 0, "fallback_used": False, "fallback": None,
        "call_log": [], "routing_log": [],
        "source": "direct_llm",
        "reason": "未启用调度器（SAFETY_MODEL_DISPATCH=0）：旧单模型直连路径",
    }


def _refresh_summary(payload: Dict[str, Any], *, simulated: bool, errors: Sequence[str]) -> None:
    findings = payload.get("findings")
    if not isinstance(findings, list):
        return
    summary = payload.get("summary")
    if not isinstance(summary, dict):
        summary = {}
        payload["summary"] = summary
    by_status: Dict[str, int] = {}
    by_severity: Dict[str, int] = {}
    for f in findings:
        if not isinstance(f, Mapping):
            continue
        st = str(f.get("status") or "")
        sv = str(f.get("severity") or "")
        if st:
            by_status[st] = by_status.get(st, 0) + 1
        if sv:
            by_severity[sv] = by_severity.get(sv, 0) + 1
    effective = sum(1 for f in findings if isinstance(f, Mapping) and str(f.get("status") or "") in
                    {"confirmed", "simulated", "uncertain"})
    summary.update({
        "total": sum(1 for f in findings if isinstance(f, Mapping)),
        "effective": effective,
        "by_status": by_status,
        "by_severity": by_severity,
        "high_risk": sum(1 for f in findings if isinstance(f, Mapping) and f.get("severity") == "high"),
        "needs_human_review": sum(1 for f in findings if isinstance(f, Mapping) and f.get("needs_human_review")),
        "analysis_failed": bool(errors) and not simulated,
        "analysis_error_count": len(errors),
    })


# ---------------------------------------------------------------------------
# 总入口：server /api/analyze 调用
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# PREFS-01：真实 alert_triggered → 后台 webhook 摘要通知 + 告警审计
# ---------------------------------------------------------------------------
_NOTIFY_QUEUE: Any = None
_NOTIFY_QUEUE_LOCK = threading.Lock()
NOTIFY_AUDIT_SCHEMA = "alert-notification-r885-v1"


def _notification_queue() -> Any:
    """Lazily create the process-wide AsyncNotifier (optional import)."""
    global _NOTIFY_QUEUE
    with _NOTIFY_QUEUE_LOCK:
        if _NOTIFY_QUEUE is None:
            from notifier_r885 import AsyncNotifier

            _NOTIFY_QUEUE = AsyncNotifier()
        return _NOTIFY_QUEUE


def wait_for_notifications(timeout: float = 5.0) -> bool:
    """Wait for accepted notification jobs (tests / graceful shutdown only)."""
    queue_obj = _NOTIFY_QUEUE
    if queue_obj is None:
        return True
    return bool(queue_obj.wait_idle(timeout))


def _notify_audit_result(result: Any) -> Dict[str, Any]:
    """Keep only delivery-result fields (never the webhook URL / credential)."""
    if not isinstance(result, Mapping):
        return {"ok": False, "status": "error", "reason": "invalid_notify_result", "host": ""}
    out: Dict[str, Any] = {
        "ok": bool(result.get("ok")), "status": str(result.get("status") or "error"),
        "attempted": bool(result.get("attempted")), "host": str(result.get("host") or ""),
    }
    for key in ("reason", "http_status", "error", "format"):
        if key in result:
            out[key] = result.get(key)
    if isinstance(out.get("error"), str):
        out["error"] = out["error"][:500]
    return out


def _record_notification_result(alerts_dir: Any, alert_id: str, report_id: str,
                                 camera_id: str, result: Any) -> None:
    """Patch the alert record (alerts.jsonl) and append notifications.jsonl."""
    base = Path(alerts_dir)
    audit = _notify_audit_result(result)
    try:
        with _shared_debounce_lock(base / "state.json"):
            base.mkdir(parents=True, exist_ok=True)
            record = {
                "schema": NOTIFY_AUDIT_SCHEMA, "alert_id": str(alert_id or ""),
                "report_id": str(report_id or ""), "camera_id": str(camera_id or ""),
                "recorded_at": _now_iso(), "notification": audit,
            }
            with (base / "notifications.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            alerts_path = base / "alerts.jsonl"
            try:
                lines = alerts_path.read_text(encoding="utf-8").splitlines()
            except OSError:
                return
            changed = False
            out_lines: List[str] = []
            for line in lines:
                try:
                    row = json.loads(line)
                except (json.JSONDecodeError, ValueError):
                    out_lines.append(line)
                    continue
                if isinstance(row, dict) and row.get("alert_id") == alert_id:
                    row["notification"] = audit
                    changed = True
                    out_lines.append(json.dumps(row, ensure_ascii=False, sort_keys=True))
                else:
                    out_lines.append(line)
            if not changed:
                return
            fd, tmp_name = tempfile.mkstemp(prefix=".alerts.", suffix=".tmp", dir=str(base))
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write("\n".join(out_lines) + "\n")
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp_name, alerts_path)
            finally:
                try:
                    if os.path.exists(tmp_name):
                        os.remove(tmp_name)
                except OSError:
                    pass
    except OSError:
        return


def _notification_summary(alert: Mapping[str, Any], report_id: Any) -> Dict[str, Any]:
    """Summary-only webhook event: no evidence, no bbox, no image path, no URL."""
    types = [str(t) for t in (alert.get("risk_types") or []) if str(t).strip()]
    frames = alert.get("consecutive_auto_frames")
    return {
        "title": "LabScope 告警：待人工确认",
        "message": (f"连续 {frames} 帧自动候选达到阈值；风险类型：{', '.join(types) or '未标注'}。"
                    "这是待人工确认的告警候选（未自动确认），请人工复核。"),
        "risk_type": ", ".join(types) or "unknown",
        "risk_types": types,
        "report_id": str(report_id or ""),
        "alert_id": str(alert.get("alert_id") or ""),
    }


def _enqueue_alert_notification(alert: Dict[str, Any], payload: Mapping[str, Any],
                                prefs: Mapping[str, Any], alerts_dir: Any) -> None:
    """On a real alert_triggered with notify_enabled=true, queue one summary POST."""
    if not alert.get("alert_triggered") or prefs.get("notify_enabled") is not True:
        return
    alert_id = str(alert.get("alert_id") or "")
    report_id = str(payload.get("report_id") or alert.get("report_id") or "")
    camera_id = str(alert.get("camera_id") or "")
    if not alert_id or alerts_dir is None:
        return
    event = _notification_summary(alert, report_id)
    notify_prefs = {"notify_enabled": True, "notify_webhook": prefs.get("notify_webhook") or ""}

    def _done(result: Any) -> None:
        _record_notification_result(alerts_dir, alert_id, report_id, camera_id, result)

    try:
        accepted = bool(_notification_queue().submit(event, notify_prefs, callback=_done))
    except Exception as exc:  # noqa: BLE001 - notification must not break analysis
        alert["notification"] = {"status": "error", "reason": "notification_enqueue_failed",
                                 "error": type(exc).__name__}
        return
    if accepted:
        alert["notification"] = {"status": "queued", "alert_id": alert_id}
    else:
        alert["notification"] = {"status": "dropped", "reason": "notification_queue_full"}
        _record_notification_result(alerts_dir, alert_id, report_id, camera_id,
                                    {"ok": False, "status": "dropped", "reason": "notification_queue_full"})


def wire_analysis(
    payload: Dict[str, Any],
    *,
    force_mock: bool = False,
    has_api_key: Optional[bool] = None,
    camera_id: Optional[str] = None,
    alerts_dir: Optional[str | os.PathLike[str]] = None,
    preferences: Optional[Mapping[str, Any]] = None,
    now: Optional[str] = None,
    content_hash: str = "",
    independent: bool = True,
) -> Dict[str, Any]:
    """就地补全 payload：analysis_failed 事件 + 判官三态 + routing + 告警防抖 + summary。

    返回新增字段的摘要（便于测试直接断言）；payload 本身也被更新（服务端随后落盘/入库）。
    ``camera_id`` 为空（默认）时按 report_id 派生独立 upload scope（r895）；显式给的 camera_id
    （视频/监控多帧）继续共享同一防抖 streak。``content_hash``/``independent`` 透传给
    AlertDebouncer，避免同帧重复/缓存/合并帧被重复计帧。
    """
    if not isinstance(payload, dict):
        raise TypeError("payload 必须是 dict")
    prefs = effective_prefs(preferences)
    mode = str(payload.get("mode") or "mock")
    simulated = mode.strip().lower() == "mock"
    errors = [str(e).strip() for e in (payload.get("analysis_errors") or []) if str(e).strip()]
    payload["analysis_errors"] = errors
    findings = payload.get("findings")
    if not isinstance(findings, list):
        findings = []
        payload["findings"] = findings
    routing = _build_routing(payload, force_mock=force_mock, has_api_key=has_api_key)

    # 1) 失败不再静默：非 mock 且有 analysis_errors → analysis_failed 伪 finding（幂等）
    failed_added = False
    if errors and not simulated:
        existing_failed = next(
            (f for f in findings if isinstance(f, Mapping) and f.get("risk_type") == ANALYSIS_FAILED),
            None,
        )
        if existing_failed is None:
            findings.append(build_analysis_failed_finding(errors, routing=routing))
            failed_added = True
        elif isinstance(existing_failed, dict) and not existing_failed.get("analysis_failed"):
            # r896 PIPE-02：pipeline 现在也会先落一条精简版 analysis_failed（给 CLI 用，
            # dataclass 字段装不下 analysis_failed/source/coverage_* 等审计键）。到这里用
            # 权威的 build_analysis_failed_finding 补全，避免在线路径丢掉这些字段。
            existing_failed.update(build_analysis_failed_finding(errors, routing=routing))
            # server 的 apply_coverage_to_findings() 在 wire_analysis 之前跑，会把这个
            # 精简版当成 unknown risk_type 记进 coverage_gap_findings。权威字段已恢复
            # coverage_status=analysis_failed / coverage_gap=False，这里同步撤掉那条
            # 过期的 coverage_gap 记录，避免 payload 的计数与新字段自相矛盾。
            gap_rows = payload.get("coverage_gap_findings")
            if isinstance(gap_rows, list):
                kept = [
                    row for row in gap_rows
                    if not (isinstance(row, Mapping) and row.get("risk_type") == ANALYSIS_FAILED)
                ]
                removed = len(gap_rows) - len(kept)
                if removed:
                    payload["coverage_gap_findings"] = kept
                    for _target in (payload, payload.get("summary")):
                        if isinstance(_target, dict) and isinstance(_target.get("coverage_gap_count"), int):
                            _target["coverage_gap_count"] = max(0, _target["coverage_gap_count"] - removed)
                    payload["coverage_gap_flagged"] = bool(payload.get("coverage_gap_count"))

    # 2) 规则判官 + 三态
    judged = judge_and_annotate(findings, mode=mode, human_review_enabled=prefs["human_review_enabled"])
    annotated = judged["findings"]
    # 3) 每条 finding 带 routing 摘要（写进 finding_json → EventStore 事件可追查）
    for f in annotated:
        if isinstance(f, dict):
            f["routing"] = compact_routing_from_routing(routing)
    payload["findings"] = annotated
    decision = judged["decision"]
    reasons = judged["decision_reasons"]
    scope_camera = str(camera_id or "").strip() or upload_debounce_camera(str(payload.get("report_id") or ""))

    # 4) 告警防抖（仅真实模式 + auto_candidate；mock 永不触发）
    alert: Dict[str, Any] = {}
    if not simulated and decision == AUTO and alerts_dir is not None:
        try:
            auto_risks = sorted({str(f.get("risk_type")) for f in annotated
                                 if isinstance(f, Mapping) and f.get("frame_decision") == AUTO and f.get("risk_type")})
            high_risk = any(isinstance(f, Mapping) and f.get("frame_decision") == AUTO and f.get("severity") == "high"
                            for f in annotated)
            debouncer = AlertDebouncer(alerts_dir, prefs["alert_debounce_frames"])
            alert = debouncer.observe(
                camera_id=scope_camera, report_id=str(payload.get("report_id") or ""), decision=decision,
                risk_types=auto_risks, high_risk=high_risk,
                debounce_frames=prefs["alert_debounce_frames"],
                high_risk_immediate=prefs["high_risk_immediate"], now=now,
                content_hash=content_hash, independent=independent,
            )
        except Exception as exc:  # noqa: BLE001 - R2-MP-06：auto 分支告警状态写失败不能炸掉主响应
            alert = {"error": f"{type(exc).__name__}: {exc}"[:200], "alert_active": False, "alert_triggered": False}
    elif not simulated and alerts_dir is not None and decision != AUTO:
        # 非 auto 帧：重置该 camera 的 streak（仅在已有状态时写；避免 mock/失败测试污染状态目录）
        try:
            probe = AlertDebouncer(alerts_dir, prefs["alert_debounce_frames"])
            state = probe._load()  # noqa: SLF001 - 同仓库内部协作
            if scope_camera in (state.get("cameras") or {}):
                alert = probe.observe(
                    camera_id=scope_camera, report_id=str(payload.get("report_id") or ""),
                    decision=decision, debounce_frames=prefs["alert_debounce_frames"],
                    high_risk_immediate=prefs["high_risk_immediate"], now=now,
                    content_hash=content_hash, independent=independent,
                )
        except Exception as exc:  # noqa: BLE001 - 告警状态写失败不能影响主响应
            alert = {"error": f"{type(exc).__name__}: {exc}"[:200], "alert_active": False, "alert_triggered": False}

    # 4b) PREFS-01：真实 trigger 才通知；仅摘要、后台队列、结果写告警审计
    _enqueue_alert_notification(alert, payload, prefs, alerts_dir)

    # 5) 汇总字段 + 响应块
    payload["routing"] = routing
    payload["decision"] = decision
    payload["frame_decision"] = decision
    payload["decision_reasons"] = reasons
    payload["analysis_failed"] = bool(errors) and not simulated
    payload["simulated"] = simulated
    payload["llm_unconfigured"] = bool(simulated and not force_mock and not has_api_key)
    payload["mainpath"] = {
        "schema": SCHEMA,
        "decision": decision,
        "reasons": reasons,
        "counts": judged["counts"],
        "judge": judged["judge"],
        "human_review_gate": judged.get("human_review_gate"),
        "human_review_enabled": bool(prefs["human_review_enabled"]),
        "preferences": {"alert_debounce_frames": prefs["alert_debounce_frames"],
                        "high_risk_immediate": prefs["high_risk_immediate"],
                        "notify_enabled": bool(prefs.get("notify_enabled")),
                        "source": prefs["source"]},
        "debounce_scope": scope_camera,
        "alert": alert,
        "alert_candidate_after_debounce": bool(alert.get("alert_active")) if alert else False,
        "alert_triggered_this_frame": bool(alert.get("alert_triggered")) if alert else False,
        "confirmed": False,
        "auto_confirm": False,
        "mode": mode,
        "shadow_alert_only": True,
    }
    _refresh_summary(payload, simulated=simulated, errors=errors)
    payload["summary"]["decision"] = decision
    if alert:
        payload["summary"]["alert_candidate"] = bool(alert.get("alert_active"))
    public_prefs = {key: value for key, value in prefs.items() if key != "notify_webhook"}
    public_prefs["notify_webhook_configured"] = bool(prefs.get("notify_webhook"))
    return {
        "routing": routing, "decision": decision, "decision_reasons": reasons,
        "mainpath": payload["mainpath"], "failed_finding_added": failed_added,
        "alert": alert, "preferences": public_prefs,
    }


def compact_routing_from_routing(routing: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """事件里的 routing 摘要（从完整 routing 块再压一层，避免每个 event 重复完整日志）。"""
    if not isinstance(routing, Mapping) or not routing:
        return {}
    return {
        "mode": routing.get("mode"),
        "source": routing.get("source"),
        "provider": routing.get("provider"),
        "policy": routing.get("policy"),
        "policy_hint": routing.get("policy_hint"),
        "configured_model": routing.get("configured_model"),
        "model_used": routing.get("model_used"),
        "calls": routing.get("calls"),
        "attempts_total": routing.get("attempts_total"),
        "fallback_used": routing.get("fallback_used"),
        "fallback": routing.get("fallback"),
        "failed_calls": routing.get("failed_calls"),
        "candidate_order": routing.get("candidate_order"),
        "call_log": routing.get("call_log"),
        "reason": routing.get("reason"),
    }


def build_run_record(payload: Mapping[str, Any], report_id: str, routing: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """检测级账本（同一哈希链）里的一笔 run 级记录：含决策 / routing / 逐条 finding 摘要。"""
    findings = payload.get("findings") if isinstance(payload.get("findings"), list) else []
    alert = payload.get("mainpath", {}).get("alert") if isinstance(payload.get("mainpath"), Mapping) else None
    alert_brief = None
    if isinstance(alert, Mapping) and alert:
        alert_brief = {
            "alert_active": bool(alert.get("alert_active")),
            "alert_triggered": bool(alert.get("alert_triggered")),
            "alert_id": alert.get("alert_id"),
            "camera_id": alert.get("camera_id"),
            "risk_types": alert.get("risk_types"),
            "record_digest": alert.get("record_digest"),
            "consecutive_auto_frames": alert.get("consecutive_auto_frames"),
            "required_frames": alert.get("required_frames"),
            "notification": alert.get("notification"),
            "shadow_only": True,
        }
    return {
        "record_type": "analysis_run_r884",
        "schema": "analysis-run-evidence-r884-v1",
        "report_id": str(report_id or ""),
        "sample_id": payload.get("sample_id"),
        "generated_at": payload.get("generated_at"),
        "strategy_version": payload.get("strategy_version"),
        "mode": payload.get("mode"),
        "decision": payload.get("decision"),
        "decision_reasons": list(payload.get("decision_reasons") or []),
        "analysis_failed": bool(payload.get("analysis_failed")),
        "analysis_error_count": len(payload.get("analysis_errors") or []),
        "findings_total": len([f for f in findings if isinstance(f, Mapping)]),
        "findings": [
            {
                "risk_type": f.get("risk_type"),
                "severity": f.get("severity"),
                "status": f.get("status"),
                "frame_decision": f.get("frame_decision"),
                "needs_human_review": bool(f.get("needs_human_review")),
                "auto_decision_allowed": f.get("auto_decision_allowed"),
                "confidence": f.get("confidence"),
            }
            for f in findings if isinstance(f, Mapping)
        ],
        "routing": compact_routing_from_routing(routing or payload.get("routing")),
        "alert": alert_brief,
        "note": "detection-level run entry appended by r884 wiring; same hash chain as human-review mirrors",
    }


def append_run_evidence(
    store: Any,
    record: Mapping[str, Any],
    *,
    max_retries: int = 3,
) -> Dict[str, Any]:
    """往已存在的 ShadowEvidenceStore 哈希链追加一条 run 级记录。

    与 ``append_run`` 同语义（同一 ``ledger.jsonl`` / 同一 verify 规则），但不要求
    orchestrator 的 human_review_queue 结构，也不新增第二个 store。并发冲突时重读重试。
    """
    try:
        from autonomous_risk_orchestrator import EvidenceLedger  # 局部导入
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"ledger_helper_unavailable: {type(exc).__name__}: {exc}"[:200]}
    last_error = "append_failed"
    for attempt in range(max(1, int(max_retries))):
        try:
            existing, _info = store.load_ledger(recover_tail=False)
            ledger = EvidenceLedger(existing)
            entry = ledger.append(dict(record))
            res = store.append_ledger_entry(entry)
            if res.get("ok"):
                return {
                    "ok": True,
                    "index": res.get("index", entry.get("index")),
                    "record_hash": entry.get("record_hash"),
                    "prev_hash": entry.get("prev_hash"),
                    "idempotent": bool(res.get("idempotent")),
                    "record_type": record.get("record_type"),
                }
            last_error = str(res.get("error") or "append_failed")
            if last_error != "non_contiguous_or_prev_hash_mismatch":
                return {"ok": False, "error": last_error}
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"[:200]
        import time as _time
        _time.sleep(0.02 * (attempt + 1))
    return {"ok": False, "error": last_error}


__all__ = [
    "SCHEMA", "AUTO", "HUMAN", "NONE", "SUPPRESSED", "ANALYSIS_FAILED", "ALERT_SCHEMA", "STATE_SCHEMA",
    "AlertDebouncer", "upload_debounce_camera", "UPLOAD_SCOPE_PREFIX",
    "build_analysis_failed_finding", "judge_and_annotate", "wire_analysis",
    "compact_routing", "compact_routing_from_routing", "load_preferences", "effective_prefs",
    "build_run_record", "append_run_evidence",
    "NOTIFY_AUDIT_SCHEMA", "wait_for_notifications",
]
